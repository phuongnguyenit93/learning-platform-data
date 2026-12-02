# Kiểm tra tổng tài nguyên của toàn project trên một host

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Xác định chính xác **tất cả container thuộc một Docker Compose project đang chạy trên cùng Docker Engine**, bao gồm các replica được scale và những one-off containers còn hoạt động.
- Phân biệt **mức sử dụng đo được** (CPU %, RAM đang dùng, PIDs, Net I/O, Block I/O) với **giới hạn cấu hình** (`cpus`, `mem_limit`, `pids_limit`), **reservation**, **dung lượng đĩa đã dùng** và **khả năng chịu tải của host**.
- Dùng `docker compose stats --no-stream`, `docker compose stats --aggregate --no-stream` khi CLI hỗ trợ, và `docker stats` để quan sát mức tài nguyên của project thay vì chỉ một container.
- Dùng `docker compose ps`, `config`, `top`, `volumes`, `docker inspect`, `docker info` và `docker system df -v` để bổ sung dữ liệu về replicas, giới hạn thực thi và disk footprint.
- Ước tính ngân sách khi scale `N` replicas: tổng hạn mức CPU/RAM/PIDs theo từng service, phần dự phòng cho OS/Docker, database, các project khác và spike.
- Nhận diện sai lầm thường gặp: cộng `MEM %`, cho rằng tổng `mem_limit` là RAM đã cấp phát, coi `NET I/O` là bandwidth hiện thời hoặc xem `docker system df` là số liệu của riêng một project.
- Thực hành stack Compose ba service (Nginx, Redis, worker) trên một Docker host, scale worker lên ba replica và so sánh **tổng giới hạn lý thuyết** với **thống kê thực tế**.
- Đưa ra quy trình kiểm tra trước khi scale/đưa vào CI, xử lý OOM, CPU throttling, tiến trình/PIDs, disk đầy, contention và sự khác biệt Docker Desktop/remote context.

Bài thuộc chương **Quy mô và tài nguyên**, module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn dùng Docker Compose để khai báo, vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo; xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố lúc chạy.

**Bài toán chính:** khi một project có nhiều service và nhiều replica chạy trên **một host**, không thể chỉ xem RAM/CPU của một container rồi kết luận host còn đủ tài nguyên. Phải xác định đúng container thuộc project, cộng các chỉ số tương thích, đối chiếu với giới hạn và với **mọi workload khác đang chia sẻ host**. Compose là công cụ vận hành local/một Docker Engine trong bối cảnh bài này; nó **không tự tạo bộ lập lịch tài nguyên đa host**.

## 1. “Tổng tài nguyên” gồm những con số khác nhau

Cụm “project dùng bao nhiêu tài nguyên?” cần được làm rõ ngay từ đầu.

| Nhóm chỉ số | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Sử dụng tức thời** | Ngay thời điểm đo, container đang sử dụng bao nhiêu CPU, RAM, PIDs? | CPU 12%, memory 92 MiB, PIDs 11. |
| **Giới hạn container** | Một container được phép dùng nhiều nhất bao nhiêu RAM, CPU quota hoặc PIDs? | `mem_limit: 192m`, `cpus: "0.50"`, `pids_limit: 128`. |
| **Ngân sách toàn project** | Với số replica hiện tại, tổng các giới hạn cấu hình là bao nhiêu? | 5 containers, 1,75 CPU core-equivalents, 608 MiB RAM limits. |
| **Reservation/ưu tiên** | Hệ thống đã khai báo yêu cầu tối thiểu hay trọng số ưu tiên nào? | `mem_reservation`, CPU shares, `deploy.resources.reservations`. |
| **Sức chứa host/daemon** | Docker Engine thấy bao nhiêu CPU, RAM, swap và disk? | `docker info`, công cụ OS, Docker Desktop VM. |
| **Tồn trữ trên đĩa** | Images, writable layers, volumes và logs dùng bao nhiêu dung lượng? | `docker system df -v`, kiểm tra data directory. |
| **Lưu lượng/I/O** | Container đã đọc/ghi bao nhiêu byte qua network/block device? | `NET I/O`, `BLOCK I/O` trong stats. |
| **Nhu cầu peak** | Khi chạy nhiều request/job, hệ thống sẽ dùng bao nhiêu? | Peak RAM của mỗi worker cao hơn mức idle. |

**Không nên cộng các đại lượng khác loại.** Ví dụ: 120 MiB RAM đang dùng + 256 MiB RAM limit không tạo ra một chỉ số có ý nghĩa. Một container có RAM limit 256 MiB nhưng hiện chỉ dùng 45 MiB thì không nhất thiết đã chiếm 256 MiB RAM vật lý.

Tương tự, CPU % trong `docker stats` là số đo sử dụng CPU trong khoảng lấy mẫu; `cpus: "0.50"` là trần CPU time theo quota. Chúng không cùng đơn vị nếu chưa quy đổi và xác định thời gian đo.

### 1.1. Hai tổng số cần ghi riêng trong báo cáo

Một báo cáo tốt cho project nên có:

- **Actual usage snapshot**: tổng CPU % đo được, tổng working-set-like memory theo CLI, tổng PIDs và bảng theo service/replica tại thời điểm lấy mẫu.
- **Configured maximum / capacity budget**: tổng `mem_limit`, `cpus` và `pids_limit` từ cấu hình/runtime của các containers hiện có, cùng tỷ lệ so với năng lực Docker host.

Đặt cạnh nhau giúp nhận ra:

- Project **đang dùng ít nhưng được phép bùng lên lớn**.
- Project **đang gần giới hạn** dù host còn dư.
- Tổng container limits **lớn hơn sức chứa host** (overcommit), có rủi ro khi tải tăng đồng thời.
- Tài nguyên tiêu thụ nằm ở images/volumes/logs chứ không chỉ RAM.

### 1.2. Giới hạn một Docker host

Trong bài này, một Docker host nghĩa là **một Docker Engine/daemon đích**. Hàng loạt Compose projects có thể dùng cùng daemon. Nếu Docker CLI trên laptop kết nối đến remote Docker context, host cần đo là **máy chạy daemon từ xa**, không phải laptop đang gõ lệnh.

Docker Desktop dùng VM/backend để chạy Linux containers: số CPU/RAM daemon nhìn thấy có thể khác cấu hình phần cứng của máy vật lý. Chỉ đọc Task Manager/Activity Monitor của host mà không xem thông tin VM/daemon có thể gây hiểu nhầm.

## 2. Bước đầu tiên: xác định đúng project và tập container

Không thể tính tổng đáng tin cậy khi không biết **đang cộng những container nào**.

### 2.1. Xác nhận Docker context và Compose project

Trong thư mục chứa Compose file:

```bash
docker context show
docker version
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose ps -a
```

Ý nghĩa:

- `docker context show` xác nhận CLI đang nói chuyện với Docker Engine nào.
- `docker compose config` resolve model sau khi áp dụng file `-f` và biến nội suy; **không** cho biết số replica thực đang chạy.
- `docker compose ps -a` cho biết container đang chạy **và** đã dừng được Compose nhận diện trong project. Để đo CPU/RAM hiện tại, tập chạy thực tế mới có giá trị.
- `config --services` liệt kê service definitions, không phải số containers.
- `config --volumes` liệt kê logical top-level named volume names, không phải kích thước của chúng.

Nếu dùng lệnh có `-p <project>` hoặc `-f <file>`, **phải nhất quán trong tất cả các lệnh đo**; nếu không sẽ vô tình thống kê project khác.

### 2.2. Số service khác số container

Ví dụ project có ba service nhưng scale worker thành ba replica:

```text
project: resource-project-lab
│
├── web       -> 1 container
├── cache     -> 1 container
└── worker    -> 3 containers
                   │
                   ├── worker replica 1
                   ├── worker replica 2
                   └── worker replica 3

Tổng service definitions = 3
Tổng containers chạy    = 5
```

Cộng `mem_limit` của một worker **một lần** sẽ đánh giá thiếu; phải nhân số replica thực tế. Ngược lại, nếu worker chỉ chạy hai trong ba replica vì một container crash, **actual usage** chỉ tính hai container đang chạy; **planning budget** vẫn phải tính đủ ba replicas dự kiến khi chúng phục hồi.

### 2.3. Docker labels phân định project

Compose thường gắn labels chuẩn lên containers, ví dụ:

- `com.docker.compose.project`: tên project.
- `com.docker.compose.service`: tên service.
- `com.docker.compose.container-number`: định danh replica tương ứng.

Trên Docker host có thể đối chiếu:

```bash
docker ps \
  --filter "label=com.docker.compose.project=resource-project-lab" \
  --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
```

Đây là **lệnh minh họa với project tên `resource-project-lab`** trong lab mục 6. Khi dùng project thật, thay đúng tên project.

Không chỉ lọc container theo chuỗi `web`/`redis` trong tên: hai project có thể có service tên giống nhau. Labels và các lệnh `docker compose ps` trong đúng project đáng tin cậy hơn so với tự đoán tên container.

### 2.4. Các container dễ bị bỏ sót

Khi đối soát tổng mức tài nguyên, chú ý:

- **Scale replicas** bằng `docker compose up --scale worker=N`.
- **One-off containers** từ `docker compose run` còn chạy, có thể dùng cùng project label nhưng không có trong mô hình service count bạn ước tính.
- **Orphan containers** còn lại từ file Compose cũ khi đổi service name/file; chúng có thể vẫn dùng RAM/CPU.
- **Profile services** đang được kích hoạt như debug, migration, tests hoặc tooling.
- **Stopped containers** không tiêu thụ CPU/RAM runtime nhưng có thể giữ writable filesystem, logs hoặc metadata.
- **Containers ngoài project** vẫn dùng tài nguyên của cùng host.

`docker compose ps -a` và `docker ps -a --filter label=...` giúp phát hiện những container không còn như dự tính. Không mặc định xóa orphan khi chưa biết chúng thuộc ai hoặc còn dữ liệu nào.

## 3. Dùng `docker compose stats` để đo toàn project

Docker Compose có lệnh thống kê tài nguyên:

```bash
docker compose stats
```

Lệnh này stream các chỉ số của những container thuộc project hiện tại. Để lấy **một snapshot** dễ ghi vào báo cáo:

```bash
docker compose stats --no-stream
```

Trong Docker Compose CLI hiện có, tài liệu Docker còn mô tả tùy chọn:

```bash
docker compose stats --aggregate --no-stream
```

`--aggregate` hiển thị **một dòng cho mỗi project**, tổng hợp resource usage từ các containers của project; tùy chọn này hỗ trợ các dạng output `table` và `json`. Khi chỉ xem project hiện tại, đây thường là cách nhanh nhất để lấy **số tổng trong thời điểm đó**.

Để in JSON nếu CLI hỗ trợ:

```bash
docker compose stats --aggregate --no-stream --format json
```

**Kiểm tra phiên bản thực tế:** vì CLI và backend có thể khác nhau giữa developer và runner, hãy chạy:

```bash
docker compose version
docker compose stats --help
```

Nếu `--aggregate` không xuất hiện, dùng `docker compose stats --no-stream` rồi tổng hợp theo cùng nguyên tắc, hoặc dùng `docker stats` cho tập container IDs thuộc project. Không cần nâng cấp daemon giữa một phiên production chỉ để có flag mới.

### 3.1. Các cột cơ bản và cách đọc

Ví dụ **số giả định để luyện đọc**, không phải kết quả lab:

| Container | CPU % | MEM USAGE / LIMIT | MEM % | NET I/O | BLOCK I/O | PIDs |
| --- | ---: | --- | ---: | --- | --- | ---: |
| cache-1 | 8.0% | 55 MiB / 192 MiB | 28,6% | 20 MB / 18 MB | 3 MB / 12 MB | 7 |
| web-1 | 3.0% | 22 MiB / 128 MiB | 17,2% | 10 MB / 10 MB | 1 MB / 0 MB | 6 |
| worker-1 | 10.0% | 15 MiB / 96 MiB | 15,6% | 2 MB / 1 MB | 0 MB / 0 MB | 3 |
| worker-2 | 5.0% | 16 MiB / 96 MiB | 16,7% | 2 MB / 1 MB | 0 MB / 0 MB | 3 |
| worker-3 | 8.0% | 16 MiB / 96 MiB | 16,7% | 2 MB / 1 MB | 0 MB / 0 MB | 3 |
| **Tổng snapshot** | **34.0%** | **124 MiB đang dùng** | **Không cộng %** | **Cần giải thích phạm vi** | **Không phải disk capacity** | **22** |

Các số chỉ phục vụ minh họa.

- `CPU %` là tỷ lệ sử dụng trong khoảng mẫu theo cách Docker tính, không phải “34% của host” nếu host có nhiều lõi.
- `MEM USAGE / LIMIT` có **tử số usage** và **mẫu số memory limit**; cộng usage đúng đơn vị sẽ cho một ước lượng tổng memory theo cách Docker CLI báo.
- `MEM %` là tỷ lệ **của container**, thường so với memory limit của chính container. **Không cộng 28,6% + 17,2% + ...** để lấy “phần trăm RAM host”.
- `PIDs` bao gồm tiến trình và **kernel threads** được container tạo ra; không giống số dòng tiến trình từ `ps`.
- `NET I/O` và `BLOCK I/O` thể hiện byte đã chuyển theo counter của container, **không** trực tiếp là tốc độ mỗi giây hay dung lượng dữ liệu còn nằm trên đĩa.

### 3.2. Đặc điểm CPU % trên máy nhiều lõi

`docker stats` có thể hiển thị CPU usage vượt **100%** cho một container chạy nhiều lõi (trên runtime/Linux phù hợp). Một giá trị khoảng 200% tương đương mức CPU time của **khoảng hai lõi đang bận trong cửa sổ đo**, không đồng nghĩa đã “dùng 200% sức chứa host”.

Ví dụ nếu Docker host nhìn thấy 8 CPU logic:

- Tổng project CPU usage khoảng 400% theo thang “100% mỗi lõi” tương ứng khoảng bốn lõi đang bận.
- Đó là khoảng 50% năng lực danh nghĩa 8 CPU logic **nếu** toàn bộ lõi có hiệu năng/quota tương đương.
- Không suy luận chính xác latency hoặc scheduling chỉ từ CPU%; những project khác, CPU throttling, SMT, CPU affinity và host contention có thể thay đổi kết quả.

Khi cần báo cáo, viết **“tổng CPU% theo Docker stats”** và tách khỏi **“tỷ lệ CPU host”** đã quy đổi.

### 3.3. Memory usage và cache

Docker Docs ghi rõ trên Linux, Docker CLI có thể hiển thị memory usage **đã trừ một phần cache** theo cgroup:

- cgroup v1: các trường cache như `total_inactive_file`.
- cgroup v2: trường `inactive_file`.

Vì vậy số memory trong `docker stats` **không nhất thiết trùng** với raw cgroup usage, RSS của một process hoặc biểu đồ OS. Nếu trộn số liệu từ CLI, Engine API, cAdvisor/Prometheus và host `free`, hãy ghi rõ **định nghĩa metric**, tránh cộng các bộ số có cách tính khác nhau.

Việc tổng memory usage của containers **không bằng** tổng RAM host đã dùng là bình thường: kernel, Docker Engine, page cache, logs, network buffers và các containers khác vẫn tiêu thụ tài nguyên.

### 3.4. Net I/O và Block I/O không phải tốc độ hoặc kích thước dữ liệu

`NET I/O` là các counter truyền/nhận; để ước lượng throughput, cần **hai thời điểm đo** và tính delta theo thời gian:

```text
Network receive rate ≈
   (RX_bytes_time_2 - RX_bytes_time_1) / elapsed_seconds
```

Nếu container A gửi dữ liệu tới container B **trong cùng project**, cùng một byte có thể xuất hiện ở TX của A và RX của B. Cộng tất cả RX+TX rồi gọi là **tổng lưu lượng ra internet** sẽ bị **đếm lặp** cho traffic nội bộ.

`BLOCK I/O` phản ánh hoạt động đọc/ghi block device theo metric runtime; nó **không phải** tổng kích thước named volume, không cho biết filesystem còn bao nhiêu dung lượng và không đồng nghĩa chỉ số IOPS/latency. Để biết disk footprint, dùng nhóm công cụ riêng ở mục 9.

Nguồn: [Docker Compose stats](https://docs.docker.com/reference/cli/docker/compose/stats/), [Docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/) và [Docker runtime metrics](https://docs.docker.com/engine/containers/runmetrics/).

## 4. Từ chỉ số từng container sang ngân sách toàn project

Giới hạn được khai báo cho **mỗi container của service**, nên khi scale, tổng ngưỡng lý thuyết thay đổi theo số replica.

Gọi:

- `n_i`: số replicas dự kiến của service `i` trên host.
- `cpu_i`: CPU quota mỗi container của service `i`, theo đơn vị core-equivalents.
- `mem_i`: memory limit mỗi container, quy về MiB hoặc bytes.
- `pids_i`: PIDs limit mỗi container.

Khi mọi container có giới hạn hữu hạn và cùng đơn vị:

\[
C_{\text{limits}} = \sum_{i=1}^{S} n_i \times cpu_i
\]

\[
M_{\text{limits}} = \sum_{i=1}^{S} n_i \times mem_i
\]

\[
P_{\text{limits}} = \sum_{i=1}^{S} n_i \times pids_i
\]

**Đây là tổng giới hạn cấu hình**, không phải tài nguyên đã thực sự được cấp phát hay usage hiện tại. `P_{\text{limits}}` cũng **không tự tạo** một project-level PIDs cgroup: mỗi container có giới hạn riêng và host còn các giới hạn hệ thống khác.

### 4.1. Ví dụ số học năm container

Giả sử mô hình:

| Service | Replicas trên host | CPU limit/container | RAM limit/container | PIDs limit/container |
| --- | ---: | ---: | ---: | ---: |
| `cache` | 1 | 0,50 core | 192 MiB | 128 |
| `web` | 1 | 0,50 core | 128 MiB | 64 |
| `worker` | 3 | 0,25 core | 96 MiB | 32 |
| **Tổng ngân sách giới hạn** | **5** | **1,75 core** | **608 MiB** | **288** |

Phép tính:

```text
CPU limits = 1*0.50 + 1*0.50 + 3*0.25 = 1.75 cores
RAM limits = 1*192  + 1*128  + 3*96   = 608 MiB
PIDs limits = 1*128  + 1*64   + 3*32   = 288 tasks
```

Nếu host cho Docker sử dụng 2 vCPU logic và 1 GiB RAM, bảng trên chỉ cho biết **các giới hạn danh nghĩa cộng lại** là 1,75 CPU và 608 MiB; host vẫn cần bộ nhớ/CPU cho kernel, daemon, log processing, page cache và những project khác.

Nếu host có các project A, B khác đang dùng 1 GiB RAM, đừng nhìn 608 MiB rồi khẳng định project mới sẽ an toàn trên host chỉ có 1 GiB. **Ngân sách project không thay thế capacity planning toàn host.**

### 4.2. Khi service không có giới hạn

Nếu `web` không khai báo `mem_limit` (và runtime cũng không áp đặt giới hạn), **đừng** cộng “host RAM” làm quota của web rồi kết luận tổng budget khổng lồ hoặc đã cấp phát. Hãy ghi:

```text
web: memory limit = UNBOUNDED/NOT SET (theo cấu hình/runtime)
Tổng finite limits = tổng các service có limit
Tổng maximum project = chưa có cận trên hữu hạn ở mức container
```

Tương tự, thiếu `cpus` không có nghĩa CPU usage bằng 0. Container có thể dùng nhiều lõi khi host rảnh. Khi muốn kiểm soát spike và ước tính sức chứa, cần có giới hạn/observability hoặc đặc trưng tải thực tế.

### 4.3. Reservation không giống limit

Theo Compose Deploy Specification:

- `limits` nhằm giới hạn mức được phép sử dụng.
- `reservations` mô tả tài nguyên cần đảm bảo/đặt trước trên nền tảng hỗ trợ.
- Trên Docker Engine local không có scheduler đa host để **đảm bảo host luôn còn RAM tương ứng cho mọi container** chỉ vì bạn khai báo một reservation.

Vì vậy, đừng cộng `mem_reservation` rồi báo “đã đặt chỗ vật lý chắc chắn”. Hãy kiểm tra cách CLI/backend chuyển cấu hình vào cgroups và quan sát thực tế. Đặc biệt:

- `mem_limit` tương ứng memory cap (trong phạm vi runtime hỗ trợ).
- `mem_reservation` thường là soft/relative constraint trong Docker Engine, không phải kho RAM bị khóa riêng cho container.
- `cpu_shares` hoặc CPU weight mang tính **phân chia ưu tiên khi tranh chấp**, không phải CPU capacity được cấp cứng.
- `cpus` đặt quota CPU time, không làm host có thêm vCPU.

### 4.4. Một mục tiêu capacity đơn giản

Ví dụ giả định Docker host có **4 vCPU và 4 GiB RAM khả dụng cho daemon**, hãy **dành headroom** cho OS, kernel, cache, logging, thời điểm restart đồng loạt và project khác. Một phương án kế hoạch nội bộ có thể là:

```text
Docker daemon nhìn thấy:       4 vCPU, 4096 MiB
Headroom chủ động (ví dụ):     1024 MiB
Ngân sách phần còn lại:        3072 MiB
Project A finite memory caps:   608 MiB
Project B finite memory caps:  1024 MiB
Project C chưa đặt mem_limit:  KHÔNG THỂ suy ra max hữu hạn
```

Số headroom 1024 MiB **chỉ là ví dụ minh họa**, không phải khuyến nghị cứng cho mọi hệ thống. Với database có page cache/WAL lớn, burst load, Docker Desktop hoặc máy CI chia sẻ, cần đo peak và dự phòng phù hợp. Nếu một service không có hạn mức, chỉ cộng các giới hạn hữu hạn chưa phải kết luận đủ capacity.

## 5. Đặt giới hạn tài nguyên trong Compose và kiểm tra hiệu lực

### 5.1. Các trường service đơn giản

Ví dụ:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "while :; do sleep 10; done"]
    cpus: "0.25"
    mem_limit: 96m
    pids_limit: 32
```

- `cpus` là số CPU core-equivalents mà container có thể sử dụng theo quota, ví dụ `"0.25"`.
- `mem_limit` là memory cap; đơn vị `m` trong Docker memory syntax tương ứng MiB trong hệ Linux điển hình.
- `pids_limit` giới hạn số kernel tasks (tiến trình/threads) mà container có thể tạo, **không** phải số dòng trong `docker top`.
- Đây là limits **cho một container**, không tự nhân hay chia theo `--scale`. Nếu chạy 3 workers, ba container đều nhận cấu hình tương ứng.

Không đặt `pids_limit` hoặc `mem_limit` quá thấp chỉ vì thấy hiện tại idle: service có thể cần fork/thread pool hoặc memory spike khi start/reload, và bị lỗi ngoài ý muốn.

### 5.2. Cú pháp `deploy.resources`

Compose Deploy Specification còn hỗ trợ cấu trúc:

```yaml
services:
  worker:
    image: alpine:3.20
    deploy:
      resources:
        limits:
          cpus: "0.25"
          memory: 96M
          pids: 32
        reservations:
          cpus: "0.10"
          memory: 32M
```

Đây là **một cách khai báo khác**. Không cần khai báo đồng thời `mem_limit` và `deploy.resources.limits.memory` với giá trị trái nhau. Compose Specification yêu cầu các thuộc tính có cùng ý nghĩa phải **nhất quán** khi cùng được đặt.

Cần kiểm tra Docker Compose/Engine cụ thể có hỗ trợ/chuyển các trường này vào runtime như dự kiến hay không. Đừng suy từ YAML hợp lệ rằng mọi giới hạn/đặt trước đều đã được thực thi ở Docker host.

### 5.3. Kiểm tra model và runtime riêng

Trước khi chạy:

```bash
docker compose config --quiet
docker compose config
```

Sau khi container `worker` đã running, có thể đọc các giá trị Engine HostConfig trong **Docker Engine Linux**:

```bash
docker inspect \
  --format 'MemoryBytes={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' \
  "$(docker compose ps -q worker)"
```

Đoạn trên chỉ phù hợp khi **chỉ có một worker container**. Sau khi scale nhiều replicas, `docker compose ps -q worker` có thể trả nhiều IDs, cần inspect từng container riêng; đừng truyền cả danh sách IDs có dòng xuống vào một tham số shell rồi xem output lỗi là bằng chứng resource limit chưa áp dụng.

Trong lab mục 6 sẽ đo `cache` hoặc `web` vì mỗi service đó chỉ có **một container**, tránh nhập nhằng.

**Cảnh báo:** `HostConfig.Memory` là số bytes, `NanoCpus` là nano-CPUs, `PidsLimit` là giá trị giới hạn runtime. Giá trị `0` hoặc không hiện phù hợp có thể có nghĩa **không giới hạn bằng cơ chế đó**, hoặc quota được thể hiện qua trường/cgroup khác. Khi cần chắc chắn, kiểm tra `docker inspect` đầy đủ và cgroups/daemon OS tương ứng.

### 5.4. Memory OOM và CPU throttling

- Khi container vượt memory limit thực thi, kernel/runtime có thể kết thúc process do **OOM**, dẫn tới container exit/restart tùy policy.
- `docker stats` cung cấp snapshot RAM; một spike ngắn có thể gây OOM **giữa hai lần lấy mẫu**, nên không thể dựa vào một bảng stats thấp để phủ nhận OOM.
- CPU quota có thể khiến container bị **throttled** dù host còn CPU cho process khác; hiệu ứng thường là tăng latency, hàng đợi dài hoặc throughput thấp.
- `cpus: "0.25"` **không** có nghĩa mỗi request chỉ được dùng 25% của một lõi liên tục trong mọi thời điểm; Linux scheduling theo quota/cgroup periods có thể tạo burst/throttle.
- Reservation và soft limits không nên bị coi là cách “khóa tài nguyên chắc chắn” cho từng service trong một host đang overcommitted.

Theo dõi exit code, `OOMKilled`, kernel/cgroup events và metrics theo thời gian thay vì kết luận từ một snapshot.

Nguồn: [Docker Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/), [Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/), [Docker runtime metrics](https://docs.docker.com/engine/containers/runmetrics/).

## 6. Bài thực hành: kiểm tra toàn bộ project có 5 containers trên một host

Lab dùng **một Docker Compose project**, gồm:

- `web`: một Nginx để xem HTTP và thống kê tài nguyên web.
- `cache`: một Redis có named volume và healthcheck để xem mức dùng RAM/disk.
- `worker`: một ứng dụng shell rất nhẹ; scale thành ba replicas để quan sát tổng tăng theo số container.

Các giới hạn đều nhỏ và workload chủ yếu **idle**, nên không phải bài stress test CPU/RAM. Mục tiêu là **tập hợp đúng containers** và đọc đúng metrics trước khi làm capacity planning.

### 6.1. Điều kiện an toàn

Yêu cầu:

1. Docker Compose plugin và Docker Engine/Desktop đang chạy **Linux containers**.
2. Có thể pull `nginx:stable-alpine`, `redis:7-alpine` và `alpine:3.20`.
3. Docker Engine có ít nhất vài trăm MiB RAM trống cho lab; không chạy trên host gần OOM hoặc chứa dữ liệu quan trọng mà chưa được kiểm tra.
4. Host TCP port `18080` chưa bị sử dụng.
5. Chạy trong thư mục **riêng**, không ghép nhầm với Compose project thật.

Không sử dụng quyền `privileged`, Docker socket mount, secret thật hay image không rõ nguồn. Lab chỉ mở cổng HTTP trên `127.0.0.1` của host, không mở Redis ra LAN.

Cấu trúc:

```text
resource-project-lab/
└── compose.yaml
```

### 6.2. Tệp `compose.yaml`

```yaml
name: resource-project-lab

services:
  cache:
    image: redis:7-alpine
    command:
      - redis-server
      - --appendonly
      - "yes"
      - --maxmemory
      - 48mb
      - --maxmemory-policy
      - allkeys-lru
    volumes:
      - redis_data:/data
    cpus: "0.50"
    mem_limit: 192m
    pids_limit: 128
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
    cpus: "0.50"
    mem_limit: 128m
    pids_limit: 64

  worker:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "while :; do sleep 10; done"]
    cpus: "0.25"
    mem_limit: 96m
    pids_limit: 32

volumes:
  redis_data:
```

**Giải thích từng phần:**

| Thuộc tính | Lý do trong lab |
| --- | --- |
| `name: resource-project-lab` | Dùng một tên project rõ để lọc đúng labels và tránh đụng project khác. |
| `cache` + named volume `redis_data` | Redis AOF có thể ghi dữ liệu bền vững; minh họa rằng disk footprint tồn tại ngoài mức RAM container. |
| `--maxmemory 48mb` | Giới hạn **memory Redis quản lý cho dữ liệu/key** theo Redis, **khác** `mem_limit: 192m` của container. |
| `cache.healthcheck` | Đánh giá Redis `PING` hoạt động; không bảo đảm mọi lệnh hoặc I/O disk luôn đúng. |
| `web.ports` | Chỉ publish HTTP trên host loopback `127.0.0.1:18080` để kiểm tra cục bộ. |
| `worker.command` | Giữ worker còn chạy với vòng ngủ nhẹ, không tạo tải CPU giả lớn. |
| `cpus`, `mem_limit`, `pids_limit` | Đặt **giới hạn per-container** để tính toán sau khi scale. |
| Không khai báo `container_name` | Cho phép Docker Compose tạo nhiều replicas của `worker` mà không đụng tên container cố định. |
| `redis_data` top-level | Tách dữ liệu bền vững khỏi writable layer của container. |

**Phân biệt hai giới hạn bộ nhớ Redis:** Redis `--maxmemory 48mb` kiểm soát chính sách quản lý key/value theo cơ chế Redis; memory thực của Redis process còn overhead, allocator, kết nối, AOF buffers... Vì vậy `--maxmemory` **không thay** Docker `mem_limit`, và không được cộng hai giá trị 48 MB + 192 MiB như hai khoản “đã dùng”.

### 6.3. Bước 1 — Xác minh đầu vào

Từ thư mục `resource-project-lab`:

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose config
```

Kỳ vọng có ba service `cache`, `web`, `worker` và một named volume `redis_data`. Các giá trị limits ở `config` cần phù hợp với YAML đã viết.

**Đừng nhầm validation cấu hình với cấp tài nguyên thực tế:** `config --quiet` thành công không chắc Docker daemon có đủ RAM, image tải thành công hoặc backend đã thực thi đầy đủ các limits.

### 6.4. Bước 2 — Xem sức chứa daemon trước khi khởi động

Trên Bash, thông tin có thể lấy từ Docker Engine:

```bash
docker info --format \
  'NCPU={{.NCPU}} MemTotalBytes={{.MemTotal}} DockerRootDir={{.DockerRootDir}}'
```

Giải thích:

- `NCPU` là CPU logic mà **daemon nhìn thấy**.
- `MemTotalBytes` là tổng memory được daemon báo, theo bytes.
- `DockerRootDir` cho biết nơi lưu dữ liệu Engine theo ngữ cảnh; trên Docker Desktop có thể nằm **bên trong VM** chứ không phải đường dẫn dễ truy cập từ host OS.

Lệnh này **không đo memory đang trống ngay lúc đó**. Cần công cụ hệ điều hành/VM metrics để biết host pressure, swap, filesystem usage và workloads khác. Trên máy remote, lệnh trả thông tin **daemon đích**, không phải máy chạy CLI.

Kiểm tra những project/container khác đang dùng cùng host:

```bash
docker compose ls
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
```

Hai lệnh này có phạm vi khác nhau: `docker compose ls` liệt kê projects Compose, còn `docker ps` liệt kê running containers Docker Engine biết, kể cả containers không do Compose tạo.

### 6.5. Bước 3 — Chạy ba worker replicas

```bash
docker compose up -d --scale worker=3
docker compose ps
docker compose ps -a
```

Kỳ vọng có năm container đang chạy: một `web`, một `cache` và ba `worker`. Redis có healthcheck; nếu chưa healthy ngay, xem `docker compose ps` và `docker compose logs cache` rồi kiểm tra lại, không cố tạo thêm replicas để “sửa” Redis.

**Quan trọng:** lệnh `--scale worker=3` là cấu hình quy mô cho **lượt up**. Nếu lần sau gọi `up` theo model mặc định mà không chỉ định scale, cần kiểm tra số replicas mong muốn đã được giữ hay bị thay đổi theo cách Compose áp dụng cấu hình; trong CI hãy làm scale count **tường minh**.

Quan sát tất cả containers của project bằng label:

```bash
docker ps \
  --filter "label=com.docker.compose.project=resource-project-lab" \
  --format 'table {{.Names}}\t{{.Status}}'
```

Lưu ý container names do Compose sinh có thể khác theo phiên bản hoặc cấu hình tương thích. Dùng nhãn project/service thay vì tự đặt giả định về hậu tố chính xác.

### 6.6. Bước 4 — Kiểm tra HTTP và Redis, không tạo tải nặng

Trên host local có `curl`:

```bash
curl --fail --silent --show-error http://127.0.0.1:18080/
```

Kỳ vọng Nginx trả trang mặc định. Nếu dùng PowerShell có alias `curl`, có thể dùng `curl.exe`.

Redis không cần publish host port:

```bash
docker compose exec -T cache redis-cli ping
docker compose exec -T cache redis-cli SET lab:resource-check hello
docker compose exec -T cache redis-cli GET lab:resource-check
```

Kỳ vọng `PONG`, `OK`, `hello`. Một số lệnh có thể ghi AOF vào `/data` trên named volume. Đây là **tải nhỏ để quan sát**, không phải phép benchmark tốc độ Redis hay dung lượng tối đa của host.

### 6.7. Bước 5 — Đo từng container và tổng project

Đo một snapshot:

```bash
docker compose stats --no-stream
```

Sau đó thử số tổng theo CLI hỗ trợ:

```bash
docker compose stats --aggregate --no-stream
```

Nếu cần lưu dữ liệu dạng máy đọc được:

```bash
docker compose stats --aggregate --no-stream --format json
```

Kỳ vọng `--aggregate` có một dòng/tập dữ liệu mô tả **tổng usage của project**, còn `stats --no-stream` cho số liệu theo từng container để truy ra service nào tiêu thụ chính.

Ghi lại thời điểm và bối cảnh đo:

```text
Project: resource-project-lab
Docker context: [giá trị docker context show]
Expected replicas: web=1, cache=1, worker=3
Actual running containers: [kết quả ps]
Snapshot time: [thời điểm lấy số]
CPU% tổng theo stats: [số quan sát]
Memory usage tổng: [số quan sát]
PIDs tổng: [số quan sát]
```

**Không điền số lượng sử dụng giả định của bảng mục 3 vào báo cáo thật.** Con số phụ thuộc host OS, image, version, thời điểm đo, caching và background activity.

### 6.8. Bước 6 — Đối chiếu với ngân sách giới hạn

Từ `compose.yaml` và số replicas thực:

| Service | Số container | CPU limit tổng | RAM limit tổng | PIDs limit tổng |
| --- | ---: | ---: | ---: | ---: |
| `cache` | 1 | 0,50 core | 192 MiB | 128 |
| `web` | 1 | 0,50 core | 128 MiB | 64 |
| `worker` | 3 | 0,75 core | 288 MiB | 96 |
| **Toàn project** | **5** | **1,75 core** | **608 MiB** | **288** |

Báo cáo cần có **hai hàng riêng**:

- **Usage thực tế**: đọc từ `docker compose stats --aggregate --no-stream`.
- **Limits tổng**: đọc từ `config`/`inspect` và nhân đúng replicas.

Nếu tổng usage idle thấp hơn 608 MiB là bình thường; **608 MiB không phải RAM Docker đã cấp phát trước**. Nếu CPU usage idle gần 0%, không thể kết luận các limits đủ cho production peak. Cần load test được phê duyệt và có kiểm soát.

### 6.9. Bước 7 — Kiểm tra giới hạn đã đến runtime

Vì `cache` chỉ có một container, trên Bash:

```bash
cache_id="$(docker compose ps -q cache)"

docker inspect \
  --format 'MemoryBytes={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' \
  "$cache_id"
```

Với `mem_limit: 192m` và `cpus: "0.50"` trên Docker Engine Linux có hỗ trợ, ví dụ số tương ứng có thể là:

```text
MemoryBytes=201326592 NanoCpus=500000000 PidsLimit=128
```

Đây chỉ là **kỳ vọng cho runtime/quota theo Docker memory units**, không phải lệnh tạo giới hạn; số thực tế cần lấy từ Engine. `NanoCpus=500000000` tương đương quota 0,5 CPU. `MemoryBytes` là bytes, không phải MiB.

Trên PowerShell, tránh dùng shell command substitution dạng Bash:

```powershell
$cacheId = docker compose ps -q cache
docker inspect --format 'MemoryBytes={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' $cacheId
```

Nếu giá trị không khớp `config`, xác minh container đã **recreate** sau khi sửa limits, Docker context có đúng, phiên bản Compose/Engine có hỗ trợ và có cấu hình override `-f` khác tác động hay không. `docker compose restart` không nhất thiết áp dụng thay đổi cấu hình tài nguyên cho container cũ.

### 6.10. Bước 8 — Đọc process tree và PIDs

```bash
docker compose top
docker compose stats --no-stream
```

`docker compose top` hiển thị tiến trình của services, còn cột `PIDs` trong stats có thể tính **cả kernel threads**. Vì vậy tổng số dòng trong `top` không nhất thiết bằng tổng PIDs.

Nếu số PIDs tăng bất thường khi worker lặp, điều tra process/threads leak, subprocess không được reap hoặc thư viện tạo nhiều worker threads; đừng chỉ tăng `pids_limit` mà không hiểu nguyên nhân.

### 6.11. Bước 9 — Dung lượng Redis và toàn Docker daemon

```bash
docker compose volumes
docker compose exec -T cache du -sh /data
docker system df
docker system df -v
```

Ý nghĩa:

- `docker compose volumes` liệt kê volumes mà Compose nhận diện trong project, giúp tìm đúng tên.
- `du -sh /data` bên trong Redis container ước lượng dữ liệu tại mount path trong namespace của container; có thể khác cách Docker tính dung lượng vật lý khi có sparse files, filesystems, driver hoặc shared blocks.
- `docker system df` và `docker system df -v` là thống kê **toàn Docker daemon**, gồm images, containers và volumes **của nhiều project**. Không được ghi tổng daemon vào mục “disk usage của project resource-project-lab” nếu host đang có dự án khác.
- Image layers có thể **chia sẻ** giữa nhiều containers/projects. Không nhân size của image Nginx/Redis với số replicas như cách tính memory limit.

Cần kiểm tra Docker root filesystem và host/VM capacity riêng; `docker system df` cho biết mức lưu trữ Docker quản lý, **không** thay được chỉ số “còn bao nhiêu GiB trên filesystem”.

### 6.12. Bước 10 — So sánh trước và sau scale

Chạy lần lượt, lấy stats sau khi hệ thống ổn định:

```bash
docker compose up -d --scale worker=1
docker compose ps
docker compose stats --aggregate --no-stream

docker compose up -d --scale worker=3
docker compose ps
docker compose stats --aggregate --no-stream
```

Bảng ngân sách theo quy mô:

| Worker replicas | Số container tổng | CPU limits tổng | RAM limits tổng | PIDs limits tổng |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 3 | 1,25 cores | 416 MiB | 224 |
| 3 | 5 | 1,75 cores | 608 MiB | 288 |
| 5 | 7 | 2,25 cores | 800 MiB | 352 |

Dòng 5 replicas là **bài toán dự đoán**, không phải bước bắt buộc phải chạy. Không tạo thêm replicas chỉ để điền đủ bảng nếu host đang thiếu RAM/CPU.

Khi worker trong lab chỉ `sleep`, số CPU/RAM **sử dụng thực tế** có thể tăng rất ít khi thêm replicas. Đó không phải lỗi phép đo; nó minh họa rằng **limits và usage khác nhau**. Với worker xử lý job thật, usage và queue latency còn phụ thuộc tải/độ song song, không thể suy ra từ ví dụ idle.

### 6.13. Dọn lab mà vẫn bảo vệ dữ liệu

```bash
docker compose down
```

`down` mặc định dừng/gỡ containers và network của project, **giữ named volume** `redis_data`. Dữ liệu Redis AOF của lab có thể còn cho lần `up` sau.

Chỉ nếu bạn **chủ động muốn xóa** dữ liệu demo, đã xác nhận đúng Docker context và project:

```bash
# CẢNH BÁO: lệnh này có thể xóa named volume redis_data của project.
docker compose down -v
```

Không dùng `docker system prune --volumes` hay `docker volume prune` như bước dọn thường xuyên khi Docker daemon đang chứa dữ liệu của nhiều project khác. Một tài liệu quản trị project nên phân biệt **stop containers**, **remove project resources** và **xóa dữ liệu bền vững**.

## 7. Khi chưa có `--aggregate`: dùng số liệu từng container

Trên Compose CLI cũ không hỗ trợ `--aggregate`, vẫn có thể đo theo project:

```bash
docker compose stats --no-stream
```

Hoặc lấy danh sách IDs thuộc project và truyền cho `docker stats`.

### 7.1. Ví dụ Bash an toàn với tập ID của project

```bash
#!/usr/bin/env bash
set -eu

ids="$(docker compose ps -q)"

if [ -n "$ids" ]; then
  # IDs không chứa khoảng trắng, nhưng danh sách được tách thành arguments.
  # shellcheck disable=SC2086
  docker stats --no-stream $ids
else
  echo "Không có container đang chạy thuộc Compose project hiện tại"
fi
```

Mã được trình bày để người học có thể chạy trên Bash/Linux/WSL; **không** phù hợp nguyên xi với Windows PowerShell. `docker compose ps -q` sẽ dựa trên **Compose project hiện tại**, nên cần chạy trong đúng thư mục, dùng đúng `-p`/`-f` nếu có.

Cách hiển thị/bao gồm các container đã dừng hoặc orphan phụ thuộc tùy chọn `ps` và phiên bản; để tính **usage hiện tại**, chỉ tập container **running** mới có dữ liệu CPU/RAM. Dùng `docker compose ps -a` để audit container dừng riêng.

### 7.2. Dùng Go template cho từng container

```bash
docker compose stats --no-stream \
  --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.PIDs}}'
```

Docker docs có hỗ trợ tùy chọn `--format`, nhưng các field Go template cụ thể và cách format có thể khác giữa `docker compose stats` và `docker stats` tùy CLI version. Nếu custom template không được phiên bản của bạn hỗ trợ, dùng `--format json` hoặc bảng mặc định; **không** làm pipeline phụ thuộc vào output chỉ đẹp cho người đọc khi chưa kiểm thử format.

Một cách ổn định cho `docker stats` theo Docker CLI reference:

```bash
docker stats --no-stream \
  --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.PIDs}}' \
  "$(docker compose ps -q cache)"
```

Ở ví dụ cuối, `cache` là service chỉ có một container. Với nhiều IDs, dùng danh sách arguments như mục 7.1.

### 7.3. Nếu muốn tự viết trình tổng hợp trong CI

Không nhất thiết phải parse các chuỗi `"55MiB / 192MiB"` bằng phép tách dấu cách. Một công cụ tổng hợp đáng tin cậy nên:

1. **Chọn đúng project** bằng Compose project labels, không bằng prefix container name.
2. Enumerate **running container IDs** và ghi timestamp/daemon context.
3. Lấy số liệu dạng **máy đọc được** qua Engine API hoặc output JSON của CLI được phiên bản hỗ trợ.
4. Normalize về **bytes**, **nano-/core-equivalent CPU** và **task count** trước khi cộng.
5. Không cộng trực tiếp `MEM %`, không dùng một số `CPU %` ngẫu nhiên làm peak.
6. Kiểm tra containers có thể **start/stop/recreate ngay giữa hai bước lấy mẫu**; ghi nhận sample race, retry khi cần.
7. Để thống kê network throughput, dùng delta counters có cùng container ID và chú ý reset sau recreate.
8. Ghi cả hạn mức runtime và số usage (hai nhóm độc lập).
9. Lưu metrics/anomaly ngắn hạn theo policy, không đưa secrets/PII từ logs vào báo cáo.

Khi CLI đã hỗ trợ `docker compose stats --aggregate`, nên ưu tiên dùng chức năng đã có để giảm rủi ro tự viết parser sai đơn vị. Với monitoring dài hạn, dùng Prometheus/cAdvisor/Engine API và dashboard có mô hình đo nhất quán thay vì chụp một snapshot duy nhất.

## 8. Đối chiếu project với sức chứa host và các project khác

### 8.1. Tổng project không phải tổng host

Ví dụ cùng daemon chạy:

```text
Docker Engine (1 host)
├── project resource-project-lab
│   ├── cache
│   ├── web
│   └── worker ×3
├── project analytics
│   ├── worker ×4
│   └── db
├── project ci-run-17
│   ├── tests
│   └── redis
└── container standalone (không thuộc Compose project)
```

`docker compose stats --aggregate` trong thư mục lab **không báo** mức sử dụng của `analytics`, `ci-run-17` hoặc container standalone. Muốn lập kế hoạch khả năng chịu tải **host**, phải xem các workload này cùng với host OS.

Nếu CLI hỗ trợ, có thể sử dụng:

```bash
docker compose stats --all-projects --aggregate --no-stream
```

Theo CLI reference, `--all-projects` hiển thị containers của **mọi Compose projects** theo project, và `--aggregate` tổng hợp từng project; các tùy chọn này áp dụng với output `table`/`json`. Tuy nhiên nó vẫn **không bao gồm mọi tài nguyên ngoài Docker hoặc container standalone như một Compose project**. Dùng `docker stats --no-stream` để nhìn mọi running containers và OS metrics để nhìn host.

**Phân biệt:** `docker compose ls` cho danh sách Compose projects nhưng **không phải** báo cáo RAM/CPU. `docker system df` cho disk toàn daemon nhưng **không phải** CPU/RAM của host.

### 8.2. Docker host và VM có sức chứa khác

- **Linux Docker Engine native**: cgroups sử dụng tài nguyên kernel/host Linux, nhưng vẫn có Docker daemon, hệ thống log và các process ngoài Docker.
- **Docker Desktop trên Windows/macOS**: Linux containers chạy qua VM/backend; CPU/RAM mà daemon nhìn thấy có thể do Settings/VM/WSL limits áp đặt.
- **Docker context từ xa**: `docker info` và `docker stats` phản ánh **server Docker Engine**, không phải laptop.
- **Rootless Docker**: khả năng áp dụng resource limits phụ thuộc cgroup delegation/controller, có thể khác môi trường rootful.
- **Windows containers**: một số cột như `MEM %` hoặc `PIDs` trong Docker CLI có khác biệt hoặc không có; bài lab Linux không áp dụng nguyên xi.

Trước khi chốt sức chứa, ghi lại **Docker Engine version, Compose version, OS/cgroup mode, Docker context và khả năng tài nguyên của daemon**. Cùng một Compose file có thể không tạo ra kết quả đo giống nhau trên mọi nền tảng.

### 8.3. Nếu tổng CPU limits vượt CPU host

Giả sử daemon có 4 CPU logic nhưng bạn cấu hình tám worker với `cpus: "1.0"` mỗi worker, cộng giới hạn = 8 core-equivalents:

- Đây là **overcommit** về tổng khả năng tiêu thụ CPU đồng thời.
- Docker không nhất thiết từ chối tạo container chỉ vì tổng quota > số CPU host.
- Khi tất cả đều bận, scheduler phải chia sẻ CPU; latency và throughput có thể xấu đi, CPU time bị throttle theo quota, hàng đợi dài.
- Khi chỉ một vài worker bận, tổng usage có thể thấp và hệ thống vẫn chạy được.
- Capacity planning phải xét **concurrency/peak thực tế**, không chỉ tổng limits.

**Không đánh đồng overcommit cấu hình với lỗi tức thời.** Nó là rủi ro cần đo dưới tải phù hợp và có headroom.

### 8.4. Nếu tổng memory limits vượt RAM host

Ví dụ 8 containers × 1 GiB RAM limit trên host chỉ có 4 GiB RAM khả dụng:

- Cấu hình có thể vẫn tạo/start được vì limits không phải pre-allocation.
- Khi tất cả tăng RAM cùng lúc, host/VM có thể rơi vào memory pressure, swap, OOM hoặc kill process.
- `mem_reservation` không bảo đảm rằng một Docker Engine local đã giữ trước đủ RAM vật lý.
- Host còn overhead của OS/daemon, page cache, DB buffers, kernel và project khác.
- Nếu một container vượt **giới hạn riêng** 1 GiB, nó có thể OOM ngay cả khi host còn RAM.

**Hai sự cố khác nhau:** OOM trong container do giới hạn per-container; OOM/pressure toàn host do cộng mọi workload. Cần kiểm tra cả container `OOMKilled` và host/kernel/VM metrics.

## 9. Disk, logs, volumes và I/O: những tài nguyên không nằm trong bảng RAM

Để nói “project sử dụng tổng tài nguyên trên host”, không thể dừng ở `docker compose stats`. Một project có thể dùng RAM thấp nhưng làm Docker filesystem đầy do image layers, WAL/AOF, dữ liệu backup, logs hoặc writable layers.

### 9.1. Phân biệt bốn nhóm lưu trữ

| Nhóm | Ví dụ | Theo dõi bằng gì? | Cẩn trọng |
| --- | --- | --- | --- |
| **Image layers** | Layers của Redis/Nginx/Alpine. | `docker system df -v`, `docker image ls`. | Images có thể được chia sẻ giữa nhiều containers và projects; không nhân size image theo replicas. |
| **Container writable layer** | File tạm ứng dụng viết ngoài volume. | `docker ps --size`, `docker system df -v`. | Không nhất thiết tính đủ logs, mounted volumes hoặc filesystem khác. |
| **Volumes / bind mounts** | Redis AOF trong `redis_data`, PostgreSQL data directory. | `docker compose volumes`, `docker volume inspect`, `du` trong mount/container hoặc host nơi được phép. | `docker volume inspect` chủ yếu cho metadata/mountpoint, không tự báo dung lượng sử dụng chính xác. |
| **Container logs / daemon data** | Stdout/stderr logs, build cache, metadata Engine. | Log driver config, `docker system df`, kiểm tra filesystem/VM. | Log files có thể chiếm đĩa lớn dù app dùng ít memory; driver/backend khác nhau. |

Một replica worker dùng cùng một image có thể tăng **writable layers và logs**, nhưng không bắt Docker lưu một **bản sao đầy đủ của toàn bộ shared image layers** cho mỗi container.

### 9.2. Những lệnh kiểm tra phù hợp

Trong thư mục project lab:

```bash
docker compose volumes
docker compose exec -T cache du -sh /data

docker ps --size \
  --filter "label=com.docker.compose.project=resource-project-lab"

docker system df
docker system df -v
```

Cách giải thích:

- `du -sh /data` là kích thước logic của dữ liệu tại mount path từ trong container Redis; không nhất thiết là toàn bộ disk footprint hoặc mức byte đã ghi vật lý.
- `docker ps --size` giúp xem writable size của container; không bao gồm đầy đủ volumes/logs/shared image layers.
- `docker system df -v` báo global Docker daemon, phân biệt shared/unique image size và local volumes khi backend hỗ trợ. **Đừng gán tổng toàn daemon cho project** khi có nhiều projects.
- Với `bind mount`, dữ liệu nằm ở host path và có thể không được `docker system df` tổng hợp như local Docker-managed volume. Cần đo ở filesystem host phù hợp.

**Không có một phép cộng duy nhất hoàn hảo cho “disk usage sở hữu độc quyền bởi Compose project”** nếu nhiều project cùng dùng image layers, shared external volumes hoặc host bind directories. Hãy ghi rõ phân bổ theo ownership và phần dùng chung.

### 9.3. Kiểm tra volume mà không xóa dữ liệu

```bash
docker compose volumes
docker volume ls \
  --filter "label=com.docker.compose.project=resource-project-lab"
```

Với named volumes do Compose tạo theo project, Docker thường gắn project label. Nhưng **external volume dùng chung** có thể không có label đó; đừng hiểu “không thấy trong list” là không được mount hoặc dữ liệu đã mất.

Để xem mount thực tế của singleton service `cache`:

```bash
docker inspect \
  --format '{{json .Mounts}}' \
  "$(docker compose ps -q cache)"
```

Lệnh trả metadata về mountpoints, sources, destinations, types và quyền đọc/ghi. Không dùng đường dẫn mountpoint để tự xóa file trên host. Với Docker Desktop/remote volume drivers, mountpoint có thể không trực tiếp truy cập từ máy chạy Docker CLI.

### 9.4. Đừng nhầm `BLOCK I/O` với disk usage

Ví dụ Docker stats báo:

```text
BLOCK I/O  120MB / 80MB
```

Điều này **không** có nghĩa volume chiếm 200 MB. Đó là số byte I/O đọc/ghi theo cách Docker/cgroups đo. Có thể đọc cùng dữ liệu nhiều lần mà disk footprint không tăng; hoặc một file lớn nằm trên volume nhưng ít được đọc trong cửa sổ quan sát.

Để biết disk saturation, cần thêm metrics về device throughput, IOPS, I/O latency và filesystem free space. Các dữ liệu đó phụ thuộc Linux host/VM/volume driver, không thể suy từ một cột `BLOCK I/O`.

### 9.5. Dự phòng log và AOF/WAL

Khi worker tăng replicas:

- Số nguồn sinh log thường tăng.
- Log trong daemon có thể tăng theo throughput/job count, kể cả memory per-worker thấp.
- Redis AOF hoặc PostgreSQL WAL có thể tăng trong thời gian backup/replication/rewrite.
- Container crash/restart liên tục có thể sinh nhiều log dù tổng CPU snapshot thấp.

Cân nhắc log rotation phù hợp với log driver đã chọn và retention policy của tổ chức. **Không xóa thủ công dữ liệu trong Docker root directory hoặc volume database** để giải phóng dung lượng khi chưa hiểu tính nhất quán/backup.

### 9.6. NET I/O: traffic nội bộ và băng thông host

Giả sử worker gửi 100 MB dữ liệu tới cache **trên cùng network project**:

- Worker có thể hiển thị TX ~100 MB.
- Cache có thể hiển thị RX ~100 MB.
- Cộng TX+RX của cả hai thành **200 MB gửi qua internet** sẽ là cách hiểu sai.

Traffic nội bộ có thể vẫn tạo load cho virtual networking/kernel, nhưng nó khác với egress ra internet/bên ngoài host. Khi đánh giá network capacity, tách:

1. Container-to-container traffic trên Docker network.
2. Ingress/egress qua published ports hoặc routing ra host khác.
3. Traffic ra registry/build/pull image, không nhất thiết thuộc quá trình app đang chạy.
4. Tốc độ hiện tại tính qua delta counters cùng container ID và cùng khoảng thời gian.

Counters có thể reset khi container recreate. Khi đo peak network rate, dùng monitoring theo thời gian, không cộng mù `NET I/O` từ containers được tái tạo ở các thời điểm khác nhau.

## 10. Quy trình quyết định có thể scale trên một host hay không

### 10.1. Đừng dựa vào một snapshot idle

Một kết quả `docker compose stats --aggregate --no-stream` khi mọi worker `sleep` không phản ánh chi phí của worker xử lý 1000 jobs cùng lúc.

Đề xuất quy trình:

1. **Xác định workload**: request rate, job concurrency, database connection counts, cache hit/miss và dữ liệu.
2. **Đo baseline**: project lúc idle/traffic bình thường, theo từng service và aggregate.
3. **Đo peak có kiểm soát**: test trên môi trường riêng được phê duyệt, tăng tải từng mức; không stress production bằng vòng lặp vô hạn.
4. **Quan sát host**: CPU utilization, memory pressure, swap, disk free, I/O latency và projects khác.
5. **Quan sát ứng dụng**: response time, error rate, queue lag, retries, Redis/PostgreSQL latency và throughput.
6. **Đọc limits**: inspect `mem_limit`/`cpus`/`pids_limit` đã áp dụng; tìm throttling/OOM.
7. **Tính budget mới**: số replicas mới nhân limit và peak per replica; thêm overhead/dự phòng.
8. **Thử scale từng bước**: xác minh health, không mở cổng host trùng, không chia sẻ data directory sai.
9. **Chốt ngưỡng cảnh báo**: theo SLO/SLI thực tế; không dùng một ngưỡng CPU cố định cho mọi ứng dụng.
10. **Định kỳ đánh giá lại**: khi image, data size, config, Compose version hoặc host capacity thay đổi.

### 10.2. Từ số liệu sang quyết định

Ví dụ minh họa một báo cáo trước scale:

```text
Project: example-service
Daemon capacity: 4 vCPU, 4 GiB
Other workloads: nhiều project, peak khoảng 1.5 GiB
Current app: 2 workers, CPU usage tăng theo tải, peak memory 220 MiB/worker
Plan: tăng lên 4 workers
Per-worker memory cap: 256 MiB
Expected additional finite memory caps: 2 * 256 MiB = 512 MiB
Expected additional peak working set: khoảng 2 * 220 MiB = 440 MiB
```

**Cẩn trọng:** `220 MiB/worker` là giá trị giả định dùng để minh họa. Không dùng nó như một số tham chiếu chung cho mọi worker.

Cần so sánh thêm:

- Peak đồng thời của database/cache và các containers khác, không chỉ peak của workers.
- Host/VM RAM còn lại sau khi trừ OS/daemon/kernel/page cache cần thiết.
- CPU contention, DB connection pool, network/disk I/O và số file descriptors.
- Nếu mỗi replica có `ports` publish host port cố định, scale có thể fail do tranh cổng ngay cả khi còn RAM.
- Nếu các replicas cùng mount một data directory database theo kiểu nhiều writer, scale có thể phá dữ liệu dù ngân sách RAM/CPU đủ.

### 10.3. Công thức ước lượng tăng thêm

Khi tăng worker từ `N_old` lên `N_new` với mức per-container cố định:

\[
\Delta C_{\text{limits}} = (N_{\text{new}}-N_{\text{old}}) \times cpu_{\text{worker}}
\]

\[
\Delta M_{\text{limits}} = (N_{\text{new}}-N_{\text{old}}) \times mem_{\text{worker}}
\]

Ví dụ từ 3 lên 5 workers trong lab:

```text
Số replicas tăng = 5 - 3 = 2
CPU limits tăng  = 2 * 0.25 = 0.50 core
RAM limits tăng  = 2 * 96 MiB = 192 MiB
PIDs limits tăng = 2 * 32 = 64 tasks
```

Đây là **ngân sách tăng theo cấu hình**. Usage thực tế phụ thuộc workload, shared caches, image/runtime overhead và số worker đang xử lý công việc. Khi tính host capacity, lấy mức **dự kiến đồng thời**, không dùng quota như lời hứa mọi container sẽ tự phân chia CPU/RAM công bằng.

### 10.4. Có nên scale API, worker hay database?

- **Stateless API/worker** thường có thể scale ngang nếu không dùng fixed `container_name`/host ports và không chia sẻ file writable sai cách.
- **Database** không nên scale như worker stateless bằng `--scale db=3` rồi mount chung một data directory; replication/leader election/quorum cần thiết kế DB-specific.
- **Redis** cũng cần topology replication/cluster rõ ràng; ba container Redis độc lập không tự trở thành một cluster nhất quán.
- **Background job workers** có thể scale nếu broker xử lý phân phối, idempotency/ack, giới hạn concurrency và DB connection pools phù hợp.
- Tăng replicas có thể tăng kết nối tới DB, làm DB hoặc disk thành bottleneck trước CPU host.

**Tổng tài nguyên là điều kiện cần, không đủ.** Một host còn nhiều RAM nhưng database chỉ chịu 50 connections hoặc disk quá chậm vẫn có thể làm cả project suy giảm.

## 11. Đo tài nguyên trong CI và môi trường nhiều project

### 11.1. Mỗi job nên dùng project name riêng

Hai CI jobs cùng một Docker host có thể đều chạy service `web`, `cache` và `worker`. Nếu cùng project name, chúng có nguy cơ dùng chung containers/network/volumes. Tạo project name hợp lệ riêng cho từng job.

Ví dụ trên Bash:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

# Trong CI thực, cấp ID duy nhất; fallback dùng để thử tuần tự.
project="ci_resource_${CI_JOB_ID:-local}"

cleanup() {
  status=$?
  docker compose -p "$project" down --remove-orphans || true
  exit "$status"
}
trap cleanup EXIT

docker compose -p "$project" config --quiet
docker compose -p "$project" up -d --scale worker=3

docker compose -p "$project" ps
docker compose -p "$project" stats --no-stream

# Trên Compose CLI có hỗ trợ --aggregate:
docker compose -p "$project" stats --aggregate --no-stream
```

**Không dùng nguyên script này nếu CLI chưa hỗ trợ `--aggregate`**: khi flag không tồn tại lệnh sẽ trả lỗi; kiểm tra `docker compose stats --help` trước. Với CI song song, thay fallback `local` bằng job ID thực sự duy nhất.

Script dọn bằng `down` nhưng **không có `-v`** để tránh xóa nhầm dữ liệu. Nếu CI hoàn toàn disposable và muốn xóa named volumes của chính job, phải xác định chính sách riêng, xác minh Docker context/project và kết quả backup/artifacts trước khi dùng `-v`.

### 11.2. Lập ngân sách nhiều jobs cùng host

Giả sử một job lab dùng ngân sách RAM tối đa cấu hình 608 MiB, ba jobs chạy đồng thời trên một daemon:

```text
3 jobs × 608 MiB finite limits/job = 1824 MiB finite limits
```

Con số 1824 MiB **chưa bao gồm** OS, daemon, test process ngoài stack, build containers, cache, logs, image extraction và job khác. Nếu còn một container không giới hạn RAM, dự báo maximum host bằng phép cộng trên **không có cận trên hữu hạn**.

Với CI shared runner, có thể giới hạn số jobs Docker chạy đồng thời và cấp tài nguyên/VM phù hợp. Tăng `COMPOSE_PARALLEL_LIMIT` hoặc dùng `up --scale` không làm host có thêm RAM; chỉ thay số thao tác/container song song.

### 11.3. Lưu kết quả dưới dạng snapshot có nguồn rõ ràng

Một dòng trong report nên lưu:

| Thuộc tính | Ví dụ |
| --- | --- |
| Timestamp | 2026-11-30T12:00:00+07:00 (chỉ minh họa). |
| Docker context | Tên context từ `docker context show`. |
| Project name | `resource-project-lab` hoặc job ID. |
| Compose/Engine version | Output version tại thời điểm đo. |
| Container count | Tổng running replicas, one-off và orphans đã xác minh. |
| CPU/memory usage | Kết quả `stats --aggregate --no-stream` theo định nghĩa CLI. |
| Configured limits | Từ Compose model và `docker inspect` cho containers thực. |
| Disk footprint | Tách daemon total, volume usage/ownership và filesystem free. |
| Workload | Idle/normal/peak; kèm request rate hoặc job concurrency nếu có. |
| Khác biệt nền tảng | Native Linux, Docker Desktop, remote daemon, rootless. |

Không dùng thời điểm minh họa trên làm timestamp thực: lấy timestamp từ đồng hồ của hệ thống đo khi lập report. Trong workflow tự động, giữ metadata đủ để tái hiện chênh lệch giữa hai lần chạy.

### 11.4. Không coi aggregate là một hệ thống monitoring dài hạn

`--aggregate --no-stream` là **snapshot hữu ích**, nhưng:

- Không tự cung cấp lịch sử 24h, 7 ngày hoặc peak/p95.
- Không biết một OOM spike đã xảy ra giữa hai lần đo.
- Không biết SLO/latency của API có giảm khi CPU throttling.
- Không phân biệt rõ từng network flow đi internet hay nội bộ.
- Không phản ánh đầy đủ filesystem/free space, image layers/shared logs.

Khi cần giám sát liên tục, thu metrics bằng Engine API/cgroups và công cụ monitoring được phê duyệt; gắn labels project/service/container để drill down, theo dõi cảnh báo resource saturation và ứng dụng. Định nghĩa metric phải nhất quán để tổng không double-count.

## 12. Bảng chẩn đoán các tình huống tài nguyên thực tế

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `docker compose stats` không hiển thị gì | Không có container running trong project đang chọn; sai `-p`, `-f` hoặc Docker context. | `docker context show`, `docker compose ps -a`, `docker compose config --services`. |
| `stats --aggregate` báo unknown flag | Compose CLI chưa có chức năng tổng hợp này. | `docker compose version`, `stats --help`; dùng `stats --no-stream` và tổng hợp thủ công/Engine API. |
| Có ba services nhưng `stats` hiển thị năm containers | Một service được scale nhiều replicas. | `docker compose ps`/labels, đếm replica thật thay vì đếm service names. |
| Báo cáo project ít RAM nhưng host gần OOM | Project khác, OS/daemon/VM, kernel cache, swap hoặc container không giới hạn RAM. | `docker stats --no-stream` trên daemon và host/VM metrics; không chỉ nhìn aggregate project. |
| Cộng `MEM %` được 130% | Mỗi container tính theo memory limit riêng; cộng phần trăm khác mẫu số là sai. | Cộng usage bằng bytes/MiB rồi quy về **một** denominator host phù hợp. |
| `MEM USAGE / LIMIT` mẫu số rất lớn khi không có mem_limit | Không có memory cap hữu hạn, runtime có thể dùng mức giới hạn theo host. | Đọc `docker inspect .HostConfig.Memory`, không coi limit hiển thị là RAM được đặt trước. |
| `CPU %` tổng lớn hơn 100% | Host có nhiều CPU logic, Docker có thể báo hơn 100% theo nhiều lõi. | Đọc `docker info NCPU`, ghi đơn vị/thang đo, theo dõi CPU quota và contention. |
| CPU cao nhưng latency vẫn tốt | App dùng nhiều lõi, còn headroom/không chạm bottleneck. | Kiểm tra throughput, P95/P99 latency, saturation và CPU quota, không chỉ CPU%. |
| Host CPU còn rảnh nhưng worker rất chậm | `cpus` quota nhỏ gây throttling, hoặc I/O/DB/lock là bottleneck. | Xem `cpus`/`NanoCpus`, cgroup CPU throttling, request/DB metrics. |
| RAM snapshot thấp nhưng container bị OOM | Memory spike ngắn, startup overhead, memory limit quá thấp hoặc host pressure. | `docker compose ps -a`, `docker inspect .State.OOMKilled`, events/kernel logs, sampling thường xuyên hơn. |
| `PIDs` cao dù `top` ít processes | `PIDs` tính cả threads; app tạo nhiều threads. | `docker compose top`, container runtime process/thread metrics và cấu hình worker pool. |
| Docker không tạo worker thứ tư dù còn RAM | `container_name` cố định, host port trùng, volume conflict hoặc cấu hình khác. | `docker compose up` logs, `docker compose config` và kiểm tra port/mount constraints. |
| Nhiều workers cùng gắn DB data dir | Scale stateful service không có topology/locking phù hợp. | Dừng để đánh giá data consistency; dùng DB-specific replication hoặc một writer phù hợp. |
| `docker system df -v` lớn hơn disk của project | Nó bao gồm mọi images/volumes/containers trên daemon, kể cả shared layers/build artifacts. | Lọc theo project labels, xác định ownership, đo data mounts, không gán nhầm total. |
| Docker stats `BLOCK I/O` cao nhưng volume nhỏ | I/O là số byte đã đọc/ghi, không phải dữ liệu còn chiếm đĩa. | Dùng `du`/volume metrics và host disk space; xem throughput/latency riêng. |
| `NET I/O` cộng rất lớn trong một project | Các byte nội bộ có thể được đếm ở cả sender và receiver. | Phân loại internal vs external traffic, dùng delta counters theo thời gian. |
| Cùng một image dùng 5 containers, report disk x5 | Image layers dùng chung bị tính lặp. | Xem shared/unique image size qua `docker system df -v`; tách writable layer. |
| File logs làm Docker filesystem đầy | Log driver không rotate hoặc ứng dụng tạo log nhiều khi scale. | Kiểm tra log driver, rotation/retention và free space; tránh xóa thủ công Docker root. |
| Tăng `mem_limit` trong YAML nhưng runtime vẫn giá trị cũ | Container chưa được recreate hoặc đang dùng file override khác. | `docker compose config`, `up -d` để áp dụng, `docker inspect` xác minh. |
| Project chỉ hiện hai containers trong `ps` dù đang kỳ vọng năm | Replica bị exit/restart, hoặc scale count chưa được áp dụng. | `ps -a`, `logs`, `events` và lệnh `up --scale worker=3`. |
| `--all-projects --aggregate` vẫn thiếu ứng dụng | Ứng dụng là standalone container, không gắn Compose project labels. | `docker stats --no-stream` và `docker ps` toàn daemon. |
| Laptop còn RAM nhưng remote Docker daemon báo thiếu | Resource limit nằm ở remote host/VM, không phải laptop. | `docker context show` và `docker info` trên daemon đích. |
| Worker mới dùng ít RAM, nhưng số connections DB tăng | Mỗi replica tạo pool kết nối riêng; bottleneck là DB, không phải RAM. | Theo dõi DB connections, pool sizes, transaction latency và worker concurrency. |

### 12.1. Kiểm tra OOM mà không suy đoán từ exit code

Với singleton service `cache` của lab, trên Bash:

```bash
docker compose ps -a

cache_id="$(docker compose ps -a -q cache)"

if [ -n "$cache_id" ]; then
  docker inspect \
    --format 'OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}} RestartCount={{.RestartCount}}' \
    "$cache_id"
fi
```

Giải thích:

- `OOMKilled=true` là tín hiệu từ state của container nếu Docker ghi nhận OOM kill.
- `ExitCode=137` thường liên quan SIGKILL nhưng **không đủ một mình** để kết luận OOM; lệnh `docker kill` hoặc các nguyên nhân khác có thể tạo tình huống tương tự.
- Nếu container đã bị xóa, không thể inspect ID cũ như khi còn tồn tại. Cần log/events/monitoring đã lưu trước.
- Nếu kernel/VM ở tình trạng host-wide OOM, phải xem thêm host events/metrics; không chỉ `State.OOMKilled` của một container.

**Không chủ động gây OOM trên host đang chia sẻ dữ liệu thật** chỉ để thử lệnh trên. Lab chủ yếu dùng idle workload.

### 12.2. Kiểm tra CPU throttling theo đúng cgroup

Với Linux cgroup v2, một số hệ thống cung cấp `/sys/fs/cgroup/cpu.stat` trong container:

```bash
docker compose exec -T cache cat /sys/fs/cgroup/cpu.stat
```

Output có thể có các trường như `nr_periods`, `nr_throttled` và `throttled_usec`, giúp chẩn đoán container bị throttle bởi CPU quota. **Không hardcode** rằng mọi platform/cgroup v1/Windows đều có file và field giống nhau.

Đọc cgroup CPU throttling cùng ứng dụng latency/throughput và host CPU; đừng tăng `cpus` vô hạn nếu bottleneck thực sự là DB, disk hoặc network.

### 12.3. Khi disk đầy nhưng stats bình thường

Nếu Docker Engine báo không thể ghi dữ liệu hoặc pull image, thực hiện thứ tự:

1. Xem `docker system df -v` để hiểu images, containers, volumes và phần shared.
2. Kiểm tra filesystem/VM còn bao nhiêu dung lượng bằng công cụ host phù hợp.
3. Xem `docker compose volumes` và size của data dirs quan trọng.
4. Xem writable layers và logs, xác định project/owner.
5. Kiểm tra chiến lược backup/retention/log rotation.
6. Chỉ dọn những artifact **đã xác nhận có thể xóa**.

**Không chạy `docker system prune -a --volumes` hoặc `docker volume prune` một cách tự động trên host nhiều project**. Chúng có thể xóa volume, image hoặc cache quan trọng cho dự án khác.

## 13. Bài tập tự đánh giá

### Câu 1 — Ba service, năm containers

Một project có `web=1`, `cache=1` và `worker=3`. Mỗi worker có `mem_limit: 96m`.

**Hỏi:** vì sao không được ghi RAM limit của worker service chỉ là 96 MiB cho cả project?

**Đáp án:** Limit áp dụng **per-container**. Ba worker replicas có tổng finite memory caps **3 × 96 MiB = 288 MiB**. Khi cộng thêm `web` 128 MiB và `cache` 192 MiB trong lab, tổng là **608 MiB**. Đây vẫn không phải RAM đã được cấp phát.

### Câu 2 — CPU % tổng vượt 100%

Project có CPU usage tổng theo `stats` khoảng 210%, trên daemon có 8 CPU logic.

**Đáp án:** `210%` theo thang CPU time của Docker có thể tương đương khoảng **2,1 lõi đang bận** trong cửa sổ mẫu, không phải 210% tổng host. Để ước tính tỷ lệ năng lực host danh nghĩa, so với 8 CPU logic và hiểu giới hạn quota/SMT/scheduling.

### Câu 3 — Tổng `MEM %`

`cache` dùng 50% của limit 192 MiB; `worker` dùng 50% của limit 96 MiB. Cộng ra 100% có nghĩa toàn host đầy RAM không?

**Đáp án:** Không. Usage là 96 MiB + 48 MiB = **144 MiB**, còn hai mẫu số khác nhau. Không cộng `MEM %` để ra một con số host%; muốn tỷ lệ host, cần tổng memory usage đã chuẩn hóa so với dung lượng daemon/host phù hợp, kèm chú ý cách Docker CLI tính cache.

### Câu 4 — Hai projects trên cùng host

`docker compose stats --aggregate` trong project A báo dùng 500 MiB; host báo dùng tổng 3 GiB RAM.

**Đáp án:** Hai số không mâu thuẫn. Host còn OS, daemon, kernel cache, containers của project B, standalone containers và phần khác. Xem `docker stats` toàn daemon và metrics của host/VM. `--aggregate` project A **không** đo toàn host.

### Câu 5 — Giới hạn nhiều hơn sức chứa

Trên host 4 GiB RAM có 8 containers, mỗi container `mem_limit: 1g`. Compose vẫn start được.

**Đáp án:** Giới hạn không phải pre-allocation. Tổng maxima cao hơn host capacity là overcommit, có nguy cơ pressure/OOM khi nhiều containers cùng tăng RAM. Phải đo peak, thêm headroom/giới hạn concurrency và không dùng số idle để bảo đảm an toàn.

### Câu 6 — `docker system df -v`

Daemon có nhiều projects và `docker system df -v` báo images 10 GiB, volumes 20 GiB. Có phải project đang đo dùng 30 GiB?

**Đáp án:** Không. Lệnh này là thống kê **daemon-wide**. Images có shared layers và volumes thuộc nhiều owner; cần tách project-managed volumes, writable layers, logs và shared resources. Không gán toàn bộ cho một project.

### Câu 7 — Redis AOF và `BLOCK I/O`

Redis có `BLOCK I/O` 200 MB / 250 MB, còn `du -sh /data` báo dưới 10 MB.

**Đáp án:** Không nhất thiết có lỗi. `BLOCK I/O` là counter số byte đọc/ghi; cùng dữ liệu có thể bị ghi/đọc lại nhiều lần, AOF rewrite có thể tạo IO lớn mà footprint cuối nhỏ hơn. Disk usage phải đo riêng.

### Câu 8 — Worker idle sau scale

Scale `worker` từ 1 lên 3; CPU usage tổng gần như không thay đổi.

**Đáp án:** Hợp lý vì worker trong lab chủ yếu `sleep`. Giới hạn CPU/RAM của project **tăng theo số replica**, nhưng actual usage phụ thuộc tải. Muốn capacity planning cho worker thật, cần đo peak workload có kiểm soát.

### Câu 9 — `OOMKilled=false` nhưng exit code 137

Có thể khẳng định container không gặp bất kỳ sự cố bộ nhớ nào chỉ vì `OOMKilled=false`?

**Đáp án:** Không. Exit 137 có thể là SIGKILL từ nguyên nhân khác; metrics/host events có thể thiếu nếu container đã bị thay/xóa. Kiểm tra Docker state, kernel/VM metrics và lịch sử events/logs, không kết luận từ một trường.

### Câu 10 — Khi scale database

Database service có một named volume dữ liệu, người dùng muốn `--scale db=3` và mount cả ba vào cùng đường dẫn.

**Đáp án:** Không thể xem đây là cách scale database an toàn. Cần cơ chế replication/leader/quorum hoặc topology do database hỗ trợ, không cho nhiều independent processes cùng ghi một data directory khi không được thiết kế. Đủ RAM/CPU **không** bảo đảm nhất quán dữ liệu.

### Câu 11 — Nhầm Docker context

Laptop có 16 GiB RAM, Docker Engine nằm trên server có 4 GiB. Kết quả `docker info` cho MemTotal gần 4 GiB.

**Đáp án:** Đây là dung lượng daemon **đích**. Capacity planning cho Compose phải dựa vào server/VM của Docker Engine đang chạy, không dựa vào laptop CLI.

### Câu 12 — CI jobs cùng project

Hai CI jobs cùng dùng `-p resource-project-lab`, cả hai đều chạy `up --scale worker=3` và đo stats.

**Đáp án:** Chúng có thể nhìn/chỉnh sửa cùng một tập container và gây sai lệch đo, tranh tài nguyên hoặc dọn nhầm. Dùng project name duy nhất cho mỗi CI job và giới hạn số jobs chạy song song trên host theo ngân sách.

### Checklist hoàn thành

- Tôi xác định đúng Docker context, project name và toàn bộ running containers trước khi cộng metrics.
- Tôi phân biệt service count, replica count và one-off/orphan containers.
- Tôi biết dùng `docker compose stats --no-stream` và `--aggregate` khi CLI hỗ trợ.
- Tôi không cộng `MEM %` và không gọi memory limit là memory usage.
- Tôi hiểu `CPU %` có thể vượt 100% trên host nhiều lõi và cần biết thang đo.
- Tôi tính được tổng finite limits bằng số replica nhân limit per-container.
- Tôi kiểm tra `docker inspect` để xác nhận limits đã được áp dụng ở runtime.
- Tôi hiểu reservation không đương nhiên là RAM/CPU đã đặt trước vật lý trên một host local.
- Tôi phân biệt `NET I/O`/`BLOCK I/O` với network throughput và disk occupancy.
- Tôi biết `docker system df -v` là daemon-wide, không phải tổng disk riêng cho một project.
- Tôi biết cách xác định nguy cơ OOM, CPU throttling, PIDs exhaustion, data volume hoặc logs đầy.
- Tôi biết Docker Desktop/remote context/host OS có thể thay đổi sức chứa và số liệu.
- Tôi có thể chạy lab, scale worker, so sánh usage và limits, sau đó dọn đúng project mà không xóa nhầm dữ liệu.

## 14. Tài liệu tham khảo

- [Docker Docs — docker compose stats](https://docs.docker.com/reference/cli/docker/compose/stats/) — lệnh đo resources theo Compose project, `--no-stream`, `--aggregate`, `--all-projects` và JSON.
- [Docker Docs — docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/) — CPU %, memory usage/cache, NET/BLOCK I/O, PIDs và Go templates.
- [Docker Docs — Runtime metrics](https://docs.docker.com/engine/containers/runmetrics/) — cgroups và nguồn metrics.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/) — `cpus`, `mem_limit`, `mem_reservation`, `pids_limit`, I/O configuration.
- [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/) — `deploy.resources.limits` và `reservations`.
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/) — xác định container và services trong project.
- [Docker Docs — docker compose top](https://docs.docker.com/reference/cli/docker/compose/top/) — hiển thị tiến trình các containers.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — mô hình Compose sau khi resolve.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — `--scale`, tạo/start/recreate containers.
- [Docker Docs — docker compose volumes](https://docs.docker.com/reference/cli/docker/compose/volumes/) — liệt kê volumes của Compose project.
- [Docker Docs — docker system df](https://docs.docker.com/reference/cli/docker/system/df/) — disk usage toàn daemon, shared/unique image layers, local volumes.
- [Docker Docs — docker info](https://docs.docker.com/reference/cli/docker/system/info/) — Docker daemon và host metadata.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — dọn containers/networks, chú ý `-v` xóa named volumes.
- [Docker Docs — Memory resource constraints](https://docs.docker.com/engine/containers/resource_constraints/) — container limits, OOM, swap và giới hạn CPU.

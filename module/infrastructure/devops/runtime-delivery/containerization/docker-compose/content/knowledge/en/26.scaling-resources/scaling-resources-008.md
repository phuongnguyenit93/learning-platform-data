# Nhận diện container bị thiếu bộ nhớ hoặc bị OOM kill

> **Chương:** Quy mô và tài nguyên  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Một API đang chạy ổn định bỗng ngừng phản hồi. `docker compose ps` cho thấy container vừa thoát với mã `137`; vài giây sau nó lại `running` vì có `restart: always`. Người vận hành thường kết luận ngay: “Container bị OOM, hãy tăng RAM”. Kết luận đó có thể đúng, nhưng **exit code 137 không đủ chứng minh Out Of Memory (OOM)**. Một tiến trình bị `SIGKILL` thủ công, hoặc bị Docker buộc dừng sau khi hết thời gian chờ, cũng có thể trả cùng mã thoát.

Ở chiều ngược lại, một container có thể bị **áp lực bộ nhớ nghiêm trọng nhưng chưa chết**: ứng dụng chậm đi do reclaim, swap hoặc garbage collection; healthcheck thất bại; request timeout; một tiến trình con bị kernel OOM-kill trong khi tiến trình chính vẫn còn. Vì thế, chẩn đoán phải kết hợp **triệu chứng, giới hạn hiệu dụng, số liệu bộ nhớ, trạng thái Docker, sự kiện OOM và bằng chứng từ hệ điều hành**.

Bài học này xây dựng quy trình nhận diện theo thứ tự an toàn, phân biệt memory pressure với OOM kill, giải thích `mem_limit`/`mem_reservation`/swap trong Compose, cách đọc cgroup v1/v2 và có **lab nhỏ, giới hạn bộ nhớ** để so sánh một container bị OOM với container bị gửi SIGKILL. Lab chỉ được chạy trên Docker Engine thử nghiệm có quyền kiểm soát, **không tạo áp lực bộ nhớ không giới hạn lên host**.

## 1. Mục tiêu và điều kiện chuẩn bị

Sau bài học, bạn có thể:

1. Phân biệt **thiếu bộ nhớ**, **memory pressure**, **OOM trong cgroup** và **OOM ở mức host**.
2. Hiểu vì sao `137 = 128 + 9` thường gắn với `SIGKILL` nhưng **không đồng nghĩa chắc chắn với OOM**.
3. Đọc `docker stats`, `docker inspect .State.OOMKilled`, `.State.ExitCode`, `.RestartCount` và giới hạn trong `.HostConfig.Memory`.
4. Dùng `docker events`, `docker compose ps -a` và logs để dựng lại diễn biến một lần container chết/restart.
5. Nhận diện số liệu cgroup v2 `memory.current`, `memory.max`, `memory.events`, `memory.peak` khi được hỗ trợ; không nhầm v1 với v2.
6. Hiểu sự khác nhau giữa `mem_limit`, `mem_reservation`, `memswap_limit`, `deploy.resources`, memory của tiến trình và tổng số bản sao service.
7. Thực hành OOM có giới hạn trên **một container lab**, đối chiếu với SIGKILL thủ công, không xóa dữ liệu hoặc thay cấu hình Docker daemon.
8. Đề xuất cách xử lý: giảm memory leak, giới hạn concurrency, điều chỉnh heap, đặt limit phù hợp, tăng capacity hoặc scale hợp lý.
9. Không xem restart loop là giải pháp cho thiếu RAM; thiết kế monitoring, alert và runbook giúp phân biệt nguyên nhân.

**Chuẩn bị:** Docker Engine hoặc Docker Desktop đang chạy **Linux containers**, Docker Compose V2; quyền truy cập Docker CLI:

```bash
docker compose version
docker version
docker info --format 'OSType={{.OSType}}'
```

Lab dùng `python:3.12-alpine`. Khi Docker context trỏ tới server dùng chung, **chỉ quan sát số liệu và đọc lý thuyết**, không chạy thí nghiệm OOM trừ khi người vận hành đã cấp môi trường thử nghiệm phù hợp. Ví dụ Bash dành cho Linux/macOS/WSL/Git Bash; lệnh PowerShell khác cú pháp khi gán biến.

## 2. Các tầng giới hạn bộ nhớ: RAM host khác với RAM container

### 2.1. Container không có máy ảo RAM riêng hoàn toàn

Linux container chạy các tiến trình trên kernel Linux của máy Docker daemon. Kernel sử dụng **cgroups** để theo dõi và giới hạn tài nguyên của nhóm tiến trình. Với Docker Desktop, Linux kernel thường chạy trong một máy ảo do Docker Desktop quản lý; giới hạn và RAM thực tế của **Linux VM** có thể khác con số RAM của laptop.

```text
Laptop / server vật lý
  |
  +-- RAM, swap, kernel, các process khác
  |
  +-- Docker Engine (Linux hoặc Linux VM trên Desktop)
          |
          +-- cgroup của service api-1
          |      +-- app process
          |      +-- worker thread / child process
          |      +-- page cache, tmpfs và memory accounting
          |      +-- memory.max / memory limit nếu được áp
          |
          +-- cgroup của service api-2
          |      +-- bộ nhớ riêng cho replica thứ hai
          |
          +-- cgroup của service db-1
                 +-- PostgreSQL và các tiến trình con
```

Một service có `mem_limit: 256m` không có nghĩa Docker cấp trước 256 MiB RAM vật lý cho nó. Đây chủ yếu là **giới hạn sử dụng bộ nhớ** mà runtime/kernel áp dụng. Khi ứng dụng dùng ít hơn, phần chênh lệch không nhất thiết bị giữ riêng. Nếu host/VM thiếu RAM và nhiều container cạnh tranh, sự cố còn có thể xảy ra ở mức hệ thống dù từng container có giới hạn riêng.

### 2.2. Các tình huống khác nhau

| Tình huống | Điều xảy ra | Có chắc container bị kill? |
|---|---|---|
| **Memory usage tăng** | Ứng dụng dùng thêm heap, page cache, buffers | **Không** |
| **Memory pressure** | Kernel phải reclaim/đẩy trang ra swap; độ trễ có thể tăng | **Không** |
| **Gần hard limit** | Allocation mới có thể bị chậm hoặc thất bại; hệ thống reclaim | **Không ngay lập tức** |
| **Cgroup OOM** | Nhóm tiến trình không đáp ứng được yêu cầu bộ nhớ trong giới hạn; kernel có thể chọn process để kill | **Có thể kill một hoặc nhiều tiến trình** |
| **Host/global OOM** | Toàn máy/VM cạn nguồn tài nguyên; kernel chọn nạn nhân | **Có thể kill cả tiến trình trong container** |
| **App memory error** | Python `MemoryError`, JVM `OutOfMemoryError` hoặc allocator trả lỗi | **Không nhất thiết có SIGKILL** |
| **SIGKILL thủ công** | Người vận hành/runtime gửi signal 9 | **Có kill**, nhưng **không phải bằng chứng OOM** |

**Kết luận:** “Dùng nhiều bộ nhớ”, “được Docker báo unhealthy”, “exit 137” và “bị OOM-kill” **không phải bốn cách nói của cùng một hiện tượng**.

## 3. Docker nhìn thấy gì khi bộ nhớ cạn?

### 3.1. Trạng thái process và container

Với một process chính (PID 1) bị kernel OOM-kill, container thường chuyển sang `exited`, có thể với:

```text
State.Status     = exited
State.ExitCode   = 137
State.OOMKilled  = true
```

Nhưng các trường trên là **kết quả quan sát của Docker cho container đó**, không bao quát mọi cách một tiến trình có thể bị giết:

- Nếu kernel kill **tiến trình con** nhưng PID 1 còn chạy, container có thể vẫn ở `running` và mã thoát container **chưa thay đổi**.
- Nếu container tự restart qua restart policy, `State` có thể phản ánh lần chạy **hiện tại**, không phải toàn bộ lịch sử. Hãy kết hợp `RestartCount`, sự kiện và logs.
- Một lần kill thủ công bằng `SIGKILL` có thể trả `137` nhưng `OOMKilled=false`.
- Một ứng dụng nhận lỗi cấp phát, log `OutOfMemoryError` rồi tự thoát mã `1` vẫn là sự cố bộ nhớ ở tầng ứng dụng, dù không có cờ `OOMKilled=true`.

### 3.2. Tại sao exit code 137 không đủ kết luận?

Trên Linux, mã thoát kiểu `128 + signal` thường xuất hiện khi process kết thúc vì signal; `137 = 128 + 9` gắn với `SIGKILL`.

```text
Exit 137
    |
    +-- OOM killer chọn process làm nạn nhân?
    |
    +-- docker kill -s SIGKILL / compose kill?
    |
    +-- Docker stop hết grace period và buộc SIGKILL?
    |
    +-- Runner/host supervisor gửi SIGKILL?
    |
    +-- Kernel host OOM, không nhất thiết do cgroup limit riêng?
```

Do đó nên dùng nhận định theo mức bằng chứng:

| Bằng chứng | Giá trị chẩn đoán |
|---|---|
| `ExitCode=137` | **Chỉ cho biết kết thúc bằng SIGKILL theo quy ước**, cần điều tra thêm |
| `State.OOMKilled=true` | Bằng chứng **mạnh** Docker ghi nhận container bị OOM-kill |
| Docker event `oom` đúng container/thời điểm | Bằng chứng **mạnh** về một sự kiện OOM |
| cgroup v2 `memory.events: oom_kill` tăng | Bằng chứng kernel OOM killer có hành động trong cgroup |
| Host/kernel logs có “Killed process ...” liên quan cgroup/container | Bằng chứng bổ sung, cần đối chiếu ID/thời điểm |
| `docker stats` trước sự cố gần giới hạn | Bằng chứng hỗ trợ về memory pressure, **chưa khẳng định kill** |
| App log `MemoryError` hoặc `OutOfMemoryError` | Lỗi liên quan bộ nhớ ở tầng runtime/app; không tự chứng minh kernel kill |

Đừng kết luận “không phải OOM” chỉ vì `OOMKilled=false` trong một container đang restart liên tục: có thể sự kiện cũ đã bị thay bởi lần chạy mới, hoặc process con bị kill mà container vẫn chạy.

## 4. Bộ lệnh chẩn đoán từ ngoài container

### 4.1. Xác định đúng project và service

```bash
docker compose version
docker compose config --quiet
docker compose ps -a
docker compose logs --no-color --tail=100
```

Với hệ thống thật, phải xác định đúng Docker context, Compose project name, file `-f`/`--env-file` và service. Nếu đổi directory/project name giữa các lệnh, có thể đang inspect **container khác**.

Ví dụ lấy ID của một service có tên `api`:

```bash
docker compose ps -a -q api
```

Nếu output rỗng, service có thể không được tạo, đã bị `down` xóa hoặc bạn đang trỏ nhầm project. Không tự sử dụng một ID sao chép từ môi trường khác.

### 4.2. Kiểm tra OOM flag, exit code và restart count

Với Bash, sau khi xác định service cần điều tra:

```bash
id="$(docker compose ps -a -q api)"
test -n "$id" || { echo "Service api không có container trong project này" >&2; exit 1; }

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} memory_bytes={{.HostConfig.Memory}} memswap_total_bytes={{.HostConfig.MemorySwap}}' \
  "$id"
```

Đây là ví dụ **dành cho project có service `api`**; lab của bài sử dụng `baseline` và `oom_demo`. Trong các lệnh điều tra, thay `api` bằng service thật; nếu đang trong shell tương tác, thay đoạn `exit 1` bằng việc **dừng và kiểm tra cấu hình** để không vô tình đóng terminal.

**Diễn giải:**

- `oom=true`: Docker ghi nhận container đã bị OOM-kill ở trạng thái đang được inspect.
- `exit=137`: quá trình chính kết thúc với signal 9 theo quy ước; cần đối chiếu `oom`/events.
- `restarts=N`: số lượt restart do Docker ghi nhận; giá trị tăng có thể che sự cố lặp.
- `memory_bytes=0`: có thể là chưa đặt hard memory limit ở HostConfig, không có nghĩa container “không dùng RAM”.
- `memswap_total_bytes`: liên quan cấu hình giới hạn **RAM cộng swap**; cần xét khả năng kernel hỗ trợ accounting và effective values.

Nếu Compose service được scale nhiều replica, `docker compose ps -q SERVICE` có thể trả **nhiều ID**. Chẩn đoán từng container riêng; đừng gộp toàn bộ thành một phép `docker inspect` mà không biết kết quả nào của replica nào.

### 4.3. Xem mức dùng bộ nhớ hiện tại

```bash
docker stats --no-stream
```

Hoặc theo đúng container:

```bash
docker stats --no-stream CONTAINER_ID
```

Các cột thường gồm `MEM USAGE / LIMIT`, `MEM %`, CPU, NET I/O, BLOCK I/O, PIDs. Đây là **ảnh chụp tại thời điểm lấy mẫu**, nên một spike rất ngắn có thể đã kết thúc trước khi bạn nhìn thấy.

**Cẩn thận với số liệu:** Docker CLI trên Linux có thể điều chỉnh cách hiển thị memory usage bằng cách trừ một phần inactive file cache; cgroup `memory.current` thường phản ánh accounting rộng hơn. Vì vậy đừng yêu cầu hai số phải bằng nhau từng byte. Ngoài heap ứng dụng, kernel còn theo dõi cache, anonymous memory, tmpfs và các loại memory khác theo cgroup.

`docker stats` thường không giúp phân tích chính xác container **đã stopped**; muốn dựng lại spike trước khi chết cần metrics được thu **trước đó** (Prometheus/cAdvisor/Docker metrics/host monitoring tùy hệ thống).

### 4.4. Bắt sự kiện OOM khi tái hiện trong lab

Ở **terminal riêng**, sau khi biết container ID, có thể theo dõi:

```bash
docker events --filter event=oom --filter container=CONTAINER_ID
```

Đặt monitor trước khi gây sự cố. Nó theo dõi sự kiện OOM do Docker Engine cung cấp khi được hỗ trợ; lệnh này không tự gửi memory pressure. Nếu chạy monitor sau khi container chết, đừng kỳ vọng nó có đầy đủ lịch sử. Các hệ thống lưu logs/events tập trung có lợi hơn cho việc điều tra sự cố đã xảy ra.

## 5. `mem_limit`, `mem_reservation` và `memswap_limit` trong Compose

### 5.1. `mem_limit`: hard memory limit

```yaml
services:
  api:
    image: example/api:demo
    mem_limit: 512m
```

Ví dụ này minh họa cú pháp, không có image chạy thật. `mem_limit` yêu cầu giới hạn memory của container. Trên Docker Engine Linux hỗ trợ cgroups, khi process và memory accounting chạm ngưỡng mà kernel không thể reclaim đủ, tiến trình có thể bị OOM-kill.

**Không mặc định:** `512m` là tổng RAM vật lý đã cấp trước; nó là giới hạn/cap mà runtime cấu hình. Cần kiểm tra thông số thực tế bằng `docker inspect .HostConfig.Memory` hoặc cgroup.

### 5.2. `mem_reservation`: soft threshold, không phải quota cứng

```yaml
services:
  api:
    image: example/api:demo
    mem_reservation: 256m
    mem_limit: 512m
```

`mem_reservation` là ngưỡng mềm/định hướng xử lý memory pressure của runtime theo hỗ trợ nền tảng. Nó **không đồng nghĩa** “Docker đã dành riêng 256 MiB RAM cho service” hoặc “service chắc chắn có 256 MiB ngay cả khi host cạn bộ nhớ”.

Không dùng reservation để tính **cam kết capacity** tuyệt đối trên shared host. Hard limit, soft reservation và host capacity là ba khái niệm khác nhau.

### 5.3. `memswap_limit`: RAM + swap

```yaml
services:
  api:
    image: example/api:demo
    mem_limit: 512m
    memswap_limit: 512m
```

Trong mô hình Docker Engine Linux được hỗ trợ, `memswap_limit` là tổng dung lượng **memory và swap** có thể sử dụng. Khi đặt bằng `mem_limit`, container thường **không có thêm swap allowance** ngoài memory limit. Nếu dùng:

```yaml
mem_limit: 512m
memswap_limit: 1g
```

thì về mặt cấu hình container có thể có tới khoảng **512 MiB swap allowance** bổ sung, nếu host và kernel thực sự cung cấp swap/accounting. Swap có thể giảm khả năng kill ngay nhưng cũng gây latency rất lớn cho server nhạy cảm.

**Giới hạn:** Một số môi trường Docker Desktop/VM/kernel/rootless/swap accounting có thể hỗ trợ khác nhau; giá trị trong YAML không phải lời cam kết hiệu lực. Kiểm tra `HostConfig.MemorySwap` và cgroup, không tự bật swap hoặc thay cấu hình daemon trên runner dùng chung để “làm lab chạy được”.

### 5.4. `deploy.resources.limits.memory` và `mem_limit`

Compose Specification có:

```yaml
services:
  worker:
    image: example/worker:demo
    deploy:
      resources:
        limits:
          memory: 512M
        reservations:
          memory: 256M
```

`deploy.resources` phục vụ mô tả constraints/reservations trong mô hình deployment. Hỗ trợ hiệu lực phụ thuộc **Compose implementation, chế độ triển khai và phiên bản**. Trên local Docker Compose V2, nên kiểm chứng HostConfig/cgroup sau khi container được tạo; đừng chỉ nhìn YAML rồi khẳng định kernel đã áp limit.

Nếu đồng thời khai báo `mem_limit` và `deploy.resources.limits.memory`, giá trị phải **nhất quán** theo Compose Specification. Tránh một service có hai thông số mâu thuẫn gây khó bảo trì.

### 5.5. Memory limit không phải CPU limit

`cpus: 0.5` hoặc CPU quota/throttling có thể khiến request chậm nhưng không tự tạo OOM. Ngược lại, container dùng ít CPU vẫn có thể giữ nhiều bộ nhớ; memory leak đôi khi xảy ra khi tải đã giảm. Hãy kiểm tra memory, CPU, PIDs, I/O và runtime GC riêng biệt.

## 6. Cgroup v2/v1: xem số liệu bên trong container

### 6.1. Cgroup v2 — các file thường gặp

Trên Linux cgroup v2 với container được phép nhìn thấy đường dẫn accounting:

| File | Ý nghĩa thường gặp |
|---|---|
| `/sys/fs/cgroup/memory.current` | Bộ nhớ đang được tính cho cgroup và các descendant theo quy tắc kernel |
| `/sys/fs/cgroup/memory.max` | Hard memory limit; `max` nghĩa là không đặt hard cap ở tầng cgroup đó |
| `/sys/fs/cgroup/memory.peak` | Mức sử dụng đỉnh nếu kernel hỗ trợ |
| `/sys/fs/cgroup/memory.events` | Bộ đếm các sự kiện như `low`, `high`, `max`, `oom`, `oom_kill` |
| `/sys/fs/cgroup/memory.stat` | Phân loại anonymous memory, file cache, slab... |
| `/sys/fs/cgroup/memory.swap.max` | Giới hạn swap theo cgroup nếu được hỗ trợ |

Ví dụ **chỉ đọc** từ một container đang chạy:

```bash
docker compose exec -T baseline sh -c '
  for f in memory.current memory.max memory.peak memory.events memory.swap.max; do
    if [ -r "/sys/fs/cgroup/$f" ]; then
      echo "=== $f ==="
      cat "/sys/fs/cgroup/$f"
    fi
  done
'
```

Đây là lệnh dùng trong **lab có service `baseline`** ở phần sau. Không sửa `memory.max` thủ công bên trong container để vượt qua Compose; hãy thay model/limit bằng quy trình vận hành được kiểm soát.

### 6.2. `memory.events` và các số đếm

Ví dụ:

```text
low 0
high 0
max 17
oom 2
oom_kill 1
oom_group_kill 0
```

Giải thích có điều kiện:

- `max` có thể tăng khi mức dùng chạm/rơi vào đường xử lý hard limit, kể cả khi kernel vẫn reclaim được.
- `oom` có thể tăng khi cgroup gặp tình trạng cấp phát bộ nhớ không giải quyết được.
- `oom_kill` tăng khi một process bị OOM killer kill trong cgroup.
- Bộ đếm là **cumulative**, không mặc định tương ứng một sự kiện vừa mới xảy ra; cần so sánh **trước/sau** và biết cgroup lifetime.
- Các field có thể khác theo kernel, controller và phiên bản; không cố định tất cả môi trường phải in đúng những dòng trên.

**Quan trọng:** Sau khi container đã dừng hoặc bị xóa, không nhất thiết còn cách `exec` vào container để đọc file cgroup. Hãy dùng metrics/events đã thu lúc container còn chạy, Docker state và host/kernel logs.

### 6.3. Cgroup v1 không dùng các tên file trên

Trong cgroup v1, các đường dẫn thường là:

```text
/sys/fs/cgroup/memory/memory.usage_in_bytes
/sys/fs/cgroup/memory/memory.limit_in_bytes
/sys/fs/cgroup/memory/memory.failcnt
/sys/fs/cgroup/memory/memory.oom_control
```

Đường mount thực tế và khả năng truy cập có thể khác runtime/cgroup namespace. `memory.failcnt` đếm lần chạm giới hạn theo semantics v1, **không đồng nghĩa** số process OOM-killed. Hãy kiểm tra cgroup version trước khi chạy các lệnh quan sát.

### 6.4. Dùng `/proc` để đọc bộ nhớ một tiến trình

```bash
docker compose exec -T baseline sh -c 'grep -E "VmRSS|VmHWM|VmSize" /proc/1/status'
```

`VmRSS` là resident set size của **tiến trình PID 1**; `VmHWM` là high-water mark RSS của tiến trình. Một container có nhiều child processes, memory-mapped files, shared memory và page cache, nên không thể lấy RSS của PID 1 rồi xem đó là **toàn bộ memory cgroup**. Dùng process metrics để bổ sung cho memory cgroup, không thay thế nó.

## 7. Lab an toàn: quan sát giới hạn trước khi tái hiện OOM

### 7.1. Mục đích và ranh giới an toàn

Lab có hai service đơn giản, **không có port, volume, database, network external, secrets hoặc tác động tới dữ liệu**:

- `baseline`: Python chạy ngủ, `mem_limit: 128m`, dùng để quan sát trạng thái khỏe mạnh và làm ví dụ `SIGKILL` không phải OOM.
- `oom_demo`: Python cấp phát bộ nhớ có **giới hạn số vòng**, `mem_limit: 96m` và `memswap_limit: 96m`. Chỉ được khởi động **sau khi người học kiểm chứng limit có hiệu lực**. Service nằm trong profile `oom-lab` để không chạy theo mặc định.

**Điều kiện bắt buộc trước thí nghiệm:** Chạy trên Docker Engine/VM **thử nghiệm**, không phải daemon production/shared. Xác nhận container có hard memory limit xấp xỉ **96 MiB = 100.663.296 bytes** trước khi start. Nếu Docker không hỗ trợ limit, kiểm tra báo 0/khác mong đợi, cgroup chưa sẵn sàng hoặc host đang thiếu tài nguyên, **bỏ qua thí nghiệm OOM**, chỉ thực hiện bước quan sát.

Không dùng stress tool vô hạn, không cố tình kill Docker daemon/host, không chạy nhiều bản sao của service OOM, không đổi memory controller và không dùng `docker system prune` để dọn.

### 7.2. Cấu trúc thư mục

```text
compose-memory-oom-lab/
  compose.yaml
```

Trong Bash:

```bash
mkdir -p compose-memory-oom-lab
cd compose-memory-oom-lab
```

Trong PowerShell:

```powershell
New-Item -ItemType Directory -Force compose-memory-oom-lab
Set-Location compose-memory-oom-lab
```

### 7.3. Tạo file `compose.yaml`

```yaml
name: compose-memory-oom-lab

services:
  baseline:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import os
        import time
        print("BASELINE_READY pid=" + str(os.getpid()), flush=True)
        time.sleep(600)
    mem_reservation: 64m
    mem_limit: 128m
    restart: "no"

  oom_demo:
    image: python:3.12-alpine
    profiles: ["oom-lab"]
    mem_limit: 96m
    memswap_limit: 96m
    restart: "no"
    command:
      - python
      - -u
      - -c
      - |
        import os
        import time

        print("OOM_DEMO_STARTED pid=" + str(os.getpid()), flush=True)
        chunks = []
        # Tối đa 192 MiB, từng bước 8 MiB, không vòng lặp vô hạn.
        for mb in range(8, 193, 8):
            block = bytearray(8 * 1024 * 1024)
            # Chạm từng trang để bộ nhớ được cấp phát thực sự.
            for offset in range(0, len(block), 4096):
                block[offset] = 1
            chunks.append(block)
            print(f"ALLOCATED_MIB={mb}", flush=True)
            time.sleep(0.4)

        print("FINISHED_WITHOUT_KERNEL_OOM", flush=True)
        time.sleep(5)
```

**Giải thích thiết kế:**

- `baseline` là service mặc định, nên `docker compose up -d` **không tự chạy `oom_demo`**.
- `oom_demo` phải được chọn rõ bằng `--profile oom-lab` hoặc target tên service. Điều này giúp tránh tai nạn khi người khác chạy project để xem cấu hình.
- Vòng for cấp phát tối đa 24 khối × 8 MiB = **192 MiB payload** rồi kết thúc; không chiếm RAM host vô hạn ngay cả khi hard limit bị bỏ qua vì một lỗi môi trường. Dù vậy chỉ thực hiện khi hard limit đã được xác minh.
- Việc ghi một byte trên mỗi trang nhớ buộc các trang được resident theo cơ chế thông thường, tránh chỉ dựa trên kích thước vùng địa chỉ ảo.
- `restart: "no"` cho phép quan sát container `exited`. Nếu dùng `always`, container có thể lặp OOM nhanh và làm nhiễu bằng chứng.
- Không dùng named volume hoặc mount; `docker compose down` không gây mất dữ liệu lab có giá trị.

### 7.4. Kiểm tra cấu hình và khởi động baseline

```bash
docker compose config --quiet
docker compose --profile oom-lab config --quiet
docker compose config --services
docker compose up -d baseline
docker compose ps -a
docker compose logs --no-color --tail=20 baseline
```

Kỳ vọng `baseline` running và log có `BASELINE_READY`. `oom_demo` chưa chạy vì có profile tùy chọn.

Đọc memory limit của baseline:

```bash
baseline_id="$(docker compose ps -a -q baseline)"
docker inspect --format \
  'memory_bytes={{.HostConfig.Memory}} reservation_bytes={{.HostConfig.MemoryReservation}} status={{.State.Status}}' \
  "$baseline_id"
docker stats --no-stream "$baseline_id"
```

Kỳ vọng hard limit của baseline xấp xỉ 128 MiB, tương đương **134.217.728 bytes**. Nếu không có limit, đừng tiếp tục OOM test chỉ vì `docker compose config --quiet` không báo lỗi.

Để đọc cgroup v2/v1 có thể dùng mẫu ở phần 6. Hãy so sánh `memory.max` (nếu là cgroup v2) và `HostConfig.Memory`, đồng thời lưu ý host cgroup namespace có thể có nhiều lớp quota.

### 7.5. Chỉ **tạo**, chưa start container OOM

```bash
docker compose --profile oom-lab create oom_demo
docker compose --profile oom-lab ps -a
```

Lấy ID:

```bash
oom_id="$(docker compose --profile oom-lab ps -a -q oom_demo)"
docker inspect --format \
  'status={{.State.Status}} hard_limit_bytes={{.HostConfig.Memory}} memswap_total_bytes={{.HostConfig.MemorySwap}}' \
  "$oom_id"
```

**Điều kiện GO/NO-GO:**

| Kết quả | Quyết định |
|---|---|
| Container đã được tạo, **chưa running** | Có thể kiểm tra cấu hình tiếp |
| `HostConfig.Memory = 100663296` bytes | Đúng hard limit 96 MiB |
| `HostConfig.MemorySwap = 100663296` bytes (nếu runtime hỗ trợ) | RAM+swap limit bằng 96 MiB theo ý định lab |
| HostConfig memory = `0` hoặc không đúng; Docker báo warning unsupported | **Không chạy OOM**; kiểm tra kernel/runtime hoặc bỏ qua lab |
| Project không nằm trên daemon/VM thử nghiệm độc lập | **Không chạy OOM** |
| Host/VM đang thiếu RAM hoặc có job khác cùng dùng daemon | **Không chạy OOM** |

Nếu bạn chỉ cần học cách **nhận diện** OOM, có thể bỏ qua bước 7.6 và đi thẳng tới phần 8; không bắt buộc phải gây OOM để học chẩn đoán.

### 7.6. Tùy chọn: tạo OOM trong container đã có hard limit

**Chỉ thực hiện khi tất cả điều kiện GO ở trên đạt.** Bắt đầu monitor sự kiện OOM ở một terminal khác (thay ID):

```bash
docker events --filter event=oom --filter container=CONTAINER_ID
```

Trong terminal chính:

```bash
docker compose --profile oom-lab start oom_demo
docker compose --profile oom-lab logs --no-color --tail=80 oom_demo
docker compose --profile oom-lab ps -a
```

Lệnh `start` trả về khi container được yêu cầu khởi động; việc cấp phát xảy ra **sau đó** và thường kết thúc trong vài giây. Nếu cần xem memory usage trong lúc đang chạy, lấy mẫu `docker stats --no-stream "$oom_id"` ở terminal khác, nhưng một mẫu có thể bỏ lỡ đỉnh.

Sau khi process đã kết thúc, kiểm tra:

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} hard_limit_bytes={{.HostConfig.Memory}}' \
  "$oom_id"
```

**Trên Docker Engine Linux áp hard limit bình thường**, dự kiến process bị kernel OOM-kill trước khi cấp phát đủ 192 MiB, container thành `exited`, `ExitCode=137` và `OOMKilled=true`. Docker events có thể có sự kiện `oom`. Nếu limit/swap/host environment khác, kết quả có thể khác:

- Process gặp `MemoryError` hoặc exception rồi exit khác 0 thay vì SIGKILL.
- Runtime/host không áp được limit nên script chạy hết và in `FINISHED_WITHOUT_KERNEL_OOM`.
- `OOMKilled=false` dù có exit 137 do một tác động kill khác.
- Log kết thúc đột ngột vì SIGKILL không cho process flush/cleanup; `-u`/`flush=True` chỉ giúp tăng khả năng thấy các dòng trước khi chết.

**Không cố gắng tăng allocation lên nhiều GiB hoặc bỏ limit để ép tái hiện bằng mọi giá.** Khi kết quả không như mong đợi, ghi nhận khác biệt và điều tra effective cgroup/runtime; bài học về cơ chế vẫn áp dụng.

## 8. Phân biệt OOM với SIGKILL thủ công bằng đối chứng

Exit 137 **có thể xuất hiện mà không có OOM**. Dùng `baseline` chỉ là Python đang ngủ và không giữ dữ liệu:

```bash
docker compose up -d baseline
baseline_id="$(docker compose ps -a -q baseline)"
docker compose kill -s SIGKILL baseline
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  "$baseline_id"
```

Kỳ vọng:

```text
status=exited exit=137 oom=false
```

Thử nghiệm này **chỉ trên `baseline` của lab**, không gửi SIGKILL tới database/app thật. Nó minh họa lý do **không được nhìn `137` rồi lập tức kết luận OOM**.

Nếu muốn khởi động lại baseline:

```bash
docker compose start baseline
docker compose ps -a baseline
```

**So sánh đối chứng:**

| Thuộc tính | `oom_demo` bị OOM (trong môi trường hỗ trợ) | `baseline` bị kill thủ công |
|---|---|---|
| Exit code thường thấy | `137` | `137` |
| `State.OOMKilled` | Thường `true` | Thường `false` |
| Docker event `oom` | Có thể có | Không phát sinh chỉ từ thao tác kill |
| Memory usage gần hard limit | Thường có | Không cần |
| Nguyên nhân | Allocation chạm giới hạn mà kernel không xử lý được | Người vận hành chủ động gửi SIGKILL |

Cần ghép nhiều bằng chứng, không chỉ dựa vào một trường lẻ.

### 8.1. Thu bằng chứng rồi dọn môi trường lab

Sau khi quan sát OOM hoặc SIGKILL thủ công, **lưu kết quả inspect và logs trước khi xóa container** nếu bạn cần đối chiếu lại. Có thể đọc logs qua `docker compose --profile oom-lab logs --no-color --tail=80`, sau đó dừng monitor `docker events` ở terminal riêng bằng Ctrl+C.

Từ đúng thư mục và Docker context của bài lab:

```bash
docker compose --profile oom-lab ps -a
docker compose --profile oom-lab down
docker compose --profile oom-lab ps -a
```

Lab này không khai báo named volume hay publish port, nên `down` thường đủ để dọn các container/network do project tạo. Image `python:3.12-alpine` có thể vẫn nằm trong local image cache; không chạy `docker system prune --volumes` trên daemon dùng chung. Nếu trước đó người học đổi `name:` hoặc `-p`, phải dùng lại **đúng project name** khi cleanup; không dọn một project khác vì nhầm thư mục.

## 9. Đọc số liệu cgroup và Docker stats đúng ngữ cảnh

### 9.1. Memory usage khác address space và heap

Một ứng dụng có:

- Heap của runtime (`malloc`, Python objects, JVM heap, V8 old space).
- Native allocations, thread stacks, JIT/metaspace, direct buffers.
- Mapped files và page cache.
- Shared memory, tmpfs và bộ nhớ của child processes.
- Overhead của thư viện, HTTP request buffers, giải nén, xử lý ảnh/file.

Giới hạn cgroup không phải chỉ giới hạn **heap**. Ví dụ cấu hình JVM `-Xmx=512m` và container `mem_limit: 512m` có thể không đủ, vì JVM còn dùng bộ nhớ ngoài heap và kernel còn tính nhiều thành phần khác.

### 9.2. Memory cache có phải memory leak không?

Không mặc định. Linux dùng bộ nhớ rảnh cho page cache và có thể reclaim khi cần. Việc memory usage tăng sau khi đọc nhiều file/log hoặc query DB không tự chứng minh leak. Cần kiểm tra:

1. Có tăng **liên tục qua nhiều chu kỳ tải** dù ứng dụng đã idle và GC/reclaim diễn ra không?
2. Có tăng số object, connection, queue buffer, goroutine/thread hoặc cache không giới hạn không?
3. Có xuất hiện tăng latency, swapping, GC pause, allocation failure hay OOM events không?
4. Có phân biệt `anon` với `file` trong `memory.stat` và theo dõi working set không?
5. Có baseline theo phiên bản image, loại workload, request rate và replica count không?

Một snapshot `docker stats` có 80% MEM chưa đủ xác định leak. Dữ liệu **time series** và cách runtime quản lý heap mới giúp hiểu xu hướng.

### 9.3. Peak quan trọng hơn trung bình

Một API có mức dùng bình quân 150 MiB nhưng thỉnh thoảng tải file lớn, giải nén hoặc chạy batch có thể lên 400 MiB. Đặt `mem_limit: 256m` dựa trên trung bình có thể gây OOM dù CPU vẫn thấp.

Khi chọn limit, hãy đo **p95/p99 memory working set**, peak, GC behavior và overhead, sau đó thử trong môi trường giống production. Không có một tỷ lệ cộng headroom cố định phù hợp cho mọi app.

## 10. Restart policy và healthcheck có thể che dấu sự cố

### 10.1. Restart loop sau OOM

```yaml
services:
  api:
    image: example/api:demo
    mem_limit: 256m
    restart: unless-stopped
```

Nếu app đều chạm hard limit rồi bị kill, Docker có thể restart container theo policy. Quan sát `docker compose ps` đúng thời điểm sẽ thấy `running`, nhưng trước đó đã có nhiều lần `exit 137` hoặc `OOMKilled=true`.

Để tránh mất dấu:

```bash
docker compose ps -a
docker compose logs --no-color --timestamps --tail=200 api
docker compose ps -a -q api
```

Lấy ID rồi kiểm tra `.RestartCount` và hiệu lực memory limit. Nếu có log/metrics tập trung, đối chiếu các mốc OOM với request rate, deploy mới, GC và cache growth.

**Không dùng restart policy để “tăng RAM” hoặc chữa memory leak**. Nó có thể giúp service được khởi động lại nhưng không giải quyết nguyên nhân, thậm chí tạo restart storm và làm mất các request/job đang xử lý.

### 10.2. `unhealthy` không đồng nghĩa `OOMKilled`

Healthcheck có thể thất bại vì:

- App bị chậm do reclaim/swap/GC.
- DB hoặc broker bị down, app không phục vụ request.
- Healthcheck script tiêu thụ nhiều CPU/memory hoặc timeout quá ngắn.
- App deadlock hoặc network lỗi.

Container vẫn có thể là `running (unhealthy)`. Docker restart policy **không mặc nhiên restart chỉ vì healthcheck unhealthy**. Đừng suy OOM chỉ từ chấm đỏ healthcheck; xem `.State.OOMKilled`, memory metrics và logs.

### 10.3. Các dạng lỗi ứng dụng khi thiếu RAM

| Log/triệu chứng | Ý nghĩa có thể |
|---|---|
| `Killed` và log đột ngột ngừng | Có thể bị SIGKILL, cần tìm nguồn kill |
| Java `OutOfMemoryError: Java heap space` | JVM heap không đủ/đối tượng giữ lại nhiều; **có thể không phải kernel kill** |
| Java `Direct buffer memory` / metaspace error | Áp lực bộ nhớ ngoài heap |
| Python `MemoryError` | Không cấp phát được ở tầng runtime; kernel OOM có thể hoặc không xảy ra |
| Node.js `JavaScript heap out of memory` | V8 heap limit/đường phát triển heap; chưa chắc trúng cgroup OOM |
| SQL/database backend bị kill | Có thể chỉ child process chết trong container DB |
| HTTP 503/timeout, latency tăng | Có thể memory pressure, GC, upstream hoặc nhiều nguyên nhân khác |

Hãy phân loại đúng **runtime OOM error** và **kernel OOM kill**; hành động sửa có thể khác nhau.

## 11. Tìm nguyên nhân thiếu bộ nhớ trước khi tăng giới hạn

### 11.1. Memory leak

Ví dụ: API giữ tất cả kết quả request trong một list toàn cục, không có eviction; Redis client pool không đóng connection; worker giữ references sau mỗi job. Triệu chứng thường là memory tăng cùng thời gian chạy và **không hồi xuống khi tải ngừng**.

Cách xử lý:

- Dùng profiler của runtime, heap dump **trong môi trường được bảo vệ** nếu cần.
- Sửa ownership/lifetime của object, close resource, đặt TTL/cache size bounded.
- Giảm kích thước request/job và concurrency; xử lý streaming thay vì load cả file.
- Viết regression test với workload lặp, theo dõi trend thay vì một điểm đo.

Heap dump, stack trace và logs có thể chứa dữ liệu khách hàng; không tải chúng lên public artifact.

### 11.2. Burst/concurrency không được giới hạn

Một worker đọc 50 message cùng lúc, mỗi message giải nén 20 MiB, có thể cần bộ nhớ lớn dù không leak. Để kiểm soát:

- Giới hạn số job/request đồng thời.
- Dùng bounded queue và backpressure.
- Stream dữ liệu thay vì gom toàn bộ vào RAM.
- Giới hạn kích thước payload và decompression ratio.
- Đo peak dưới tải tương tự thực tế trước khi nâng replica/limit.

Trong hệ thống message broker, restart một worker bị OOM có thể làm message được giao lại; cần ack/idempotency phù hợp, tránh gửi lại tác vụ có side effect nhiều lần.

### 11.3. Runtime heap không khớp cgroup memory

| Runtime | Vấn đề thường gặp | Hướng đánh giá |
|---|---|---|
| JVM | Heap quá lớn so với cgroup; native memory vẫn cần chỗ | Xem `-Xmx`/MaxRAMPercentage, metaspace, threads, direct buffers |
| Node.js | V8 heap tăng, buffers/native allocations, GC chậm | Đo heap + RSS và memory limit; dùng `--max-old-space-size` có chủ đích |
| Python | Objects, cache, pandas arrays, native C extensions; memory allocator | Theo dõi RSS/tracemalloc khi phù hợp, profile số bản sao và data chunks |
| Go | Heap/GC pacing, goroutines, external allocations | Xem runtime memory limit/GC settings theo version và cgroup |
| PostgreSQL | Shared buffers + work_mem × concurrency + query memory | Kiểm tra config, query plan, connection count và memory tổng của DB |

Không điều chỉnh `-Xmx` hoặc runtime heap bằng đúng **100%** hard limit container mà không tính overhead ngoài heap. Cũng đừng tăng giới hạn mù quáng khi nguyên nhân là leak hoặc input không bounded.

### 11.4. Page cache, tmpfs và shared memory

Một ứng dụng ghi nhiều file vào `tmpfs` hoặc `/dev/shm` có thể tiêu thụ memory cgroup dù heap không tăng. Nhưng lỗi `No space left on device` tại `/dev/shm` cũng có thể do **giới hạn kích thước tmpfs**, không nhất thiết host hết RAM. Phân biệt disk, inodes, tmpfs quota và OOM cgroup qua số liệu đúng tầng.

Đừng đưa data directory database hoặc thông tin cần bền vững vào tmpfs chỉ để tránh OOM; tmpfs là bộ nhớ tạm và có thể mất khi container dừng.

## 12. Scale nhiều container: tổng mức RAM không miễn phí

`docker compose up --scale api=3` có thể tạo ba replica của service `api` khi service hỗ trợ scaling và không có `container_name` cố định hoặc host port binding xung đột.

Giả sử:

```yaml
services:
  api:
    image: example/api:demo
    mem_limit: 512m
```

Đây là ví dụ minh họa. Với 3 replica, **tổng hard-limit về lý thuyết** là xấp xỉ `3 × 512 MiB = 1,5 GiB`, chưa tính database, cache, broker, image page cache/host overhead và biến động riêng từng replica. Mỗi replica có limit riêng; tăng số replica không làm memory limit **của một request hoặc một job đơn lẻ** tăng lên.

| Quyết định scale | Có thể cải thiện | Không tự giải quyết |
|---|---|---|
| Tăng từ 1 lên 3 replica API stateless | Chia request, giảm concurrency/instance nếu có load balancing | Một request xử lý 600 MiB vẫn OOM với limit 512 MiB |
| Tăng `mem_limit` mỗi replica | Cho phép peak cao hơn trong một container | Memory leak tăng mãi, host thiếu RAM |
| Giảm concurrency worker | Giảm peak memory/worker | Throughput tổng có thể giảm |
| Chia batch lớn thành chunk nhỏ | Giảm peak cấp phát | Cần quản lý checkpoint/idempotency |
| Thêm RAM cho host/VM | Tăng tổng capacity | Không thay config cgroup hard limit đang thấp |
| Dùng nhiều host/cluster | Có thêm tổng capacity và cách ly hỏng hóc | Docker Compose local không tự làm orchestration đa host |

**Đặc biệt:** Khi scale, một service publish port host cố định như `"8080:80"` có thể xung đột nếu nhiều replica cùng cố bind cổng đó. Cần load balancer/reverse proxy và cách expose phù hợp. Không tăng replica rồi nghĩ mọi nguồn memory pressure tự biến mất.

## 13. Quy trình điều tra sự cố OOM trên stack thật

### 13.1. Bước 1: khoanh vùng theo thời điểm

Xác định lúc request lỗi, service nào restart, image/deploy version, số replica, workload và host/VM:

```bash
docker compose ps -a
docker compose logs --no-color --timestamps --tail=200
docker stats --no-stream
```

Không thay đổi memory limit trước khi thu bằng chứng nếu chưa có lý do ưu tiên khôi phục khẩn cấp. Trong incident, có thể phải giảm tải hoặc rollback theo runbook; ghi nhận thay đổi để phân tích sau.

### 13.2. Bước 2: kiểm tra bằng chứng Docker

Với **container ID chính xác của replica gặp sự cố**, xem:

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} hard_bytes={{.HostConfig.Memory}} reservation_bytes={{.HostConfig.MemoryReservation}} memswap_total_bytes={{.HostConfig.MemorySwap}}' \
  CONTAINER_ID
```

Xem logs đến sát thời điểm sự cố. Nếu container đang restart, số liệu hiện tại có thể không còn phản ánh đỉnh sử dụng trước lúc kill; dùng metrics/event history.

### 13.3. Bước 3: kiểm tra kernel/cgroup và host memory

Nếu cgroup v2 của container đang chạy:

```bash
docker compose exec -T SERVICE sh -c '
  for f in memory.current memory.max memory.peak memory.events; do
    if [ -r "/sys/fs/cgroup/$f" ]; then
      echo "=== $f ==="
      cat "/sys/fs/cgroup/$f"
    fi
  done
'
```

Lệnh này chỉ chạy được nếu image có `sh` và container còn chạy. Nếu image distroless không có shell, dùng host metrics/monitoring hoặc công cụ debug đã được cấp phép, **không thay image production bằng một image root chỉ để inspect**.

Ở host Linux có quyền phù hợp, nhật ký kernel có thể chứa OOM kill và cgroup path:

```bash
# Chỉ trên host/VM được ủy quyền, tùy quyền log kernel:
dmesg -T
```

Không mặc định `dmesg` bên trong container sẽ đọc được log host; Docker Desktop còn có Linux VM riêng. Không dùng `sudo dmesg` trên máy không được cấp quyền và không chia sẻ nguyên log kernel có thông tin nhạy cảm.

### 13.4. Bước 4: phân loại nguyên nhân

```text
Container ngừng chạy hoặc request timeout?
    |
    +-- Container EXITED?
    |      |
    |      +-- Exit 137?
    |      |      |
    |      |      +-- OOMKilled=true / oom event?
    |      |      |      -> Rất nghiêng về OOM
    |      |      |
    |      |      +-- Không có bằng chứng OOM
    |      |             -> Kiểm tra SIGKILL/stop timeout/
    |      |                runner/host event
    |      |
    |      +-- Exit khác 137?
    |             -> App error, memory exception hoặc nguyên nhân khác
    |
    +-- Container RUNNING nhưng chậm/unhealthy?
           |
           +-- docker stats / memory.current / memory.events
           +-- CPU/GC/swap/IO/pids/network và app dependencies
           +-- Child process bị kill nhưng PID 1 còn?
    |
    +-- Sau đó đối chiếu timestamp, workload và deploy diff
```

### 13.5. Bước 5: chọn hành động theo bằng chứng

| Kết luận ban đầu | Hành động ưu tiên |
|---|---|
| OOM cgroup do peak hợp lệ cao hơn limit | Tạm giảm concurrency/traffic; kiểm chứng tăng limit trong capacity host; đo lại |
| Memory leak | Rollback/fix code; profile heap/RSS; bounded cache |
| Runtime heap config vượt budget container | Điều chỉnh heap + native headroom; load test |
| Host/VM OOM toàn hệ thống | Tìm các workload cạnh tranh, giảm overcommit, tăng capacity/isolation |
| Exit 137 do `SIGKILL`/stop timeout | Sửa graceful shutdown/CI timeout; không tăng RAM vô cớ |
| `unhealthy` do GC pause hoặc swap | Profile latency/GC, điều chỉnh tải, memory/CPU và healthcheck hợp lý |
| Child process bị kill | Kiểm tra process tree và cgroup metrics, không chỉ PID 1 exit |
| OOM ở CI runner | Cấp memory phù hợp cho test runner/VM, cô lập workload, bảo vệ logs/artifacts |

Nếu phải tăng giới hạn, hãy kiểm tra lại `docker inspect`/cgroup sau khi Compose tạo/recreate container. `docker compose restart` **không tự áp dụng** sửa đổi `mem_limit` trong YAML nếu container cũ không được recreate; thường dùng `docker compose up -d` theo quy trình triển khai để áp thay đổi.

## 14. Quan sát và cảnh báo trước khi OOM xảy ra

### 14.1. Những tín hiệu nên thu theo thời gian

| Nhóm metrics | Ví dụ | Mục đích |
|---|---|---|
| Memory cgroup | current/peak/limit, events `oom`, `oom_kill` | Phát hiện gần limit, spike và kernel kill |
| Process/runtime | RSS, heap used/committed, GC pause, allocator | Tìm leak và overhead ngoài heap |
| Container lifecycle | restart count, exit code, OOMKilled, Docker events | Nối incident với container cụ thể |
| Host/VM | available memory, swap in/out, memory pressure | Phân biệt cgroup OOM với host OOM |
| Application | latency, request failures, queue depth, concurrency | Liên hệ memory với tác động người dùng |
| Deployment | image digest, commit, Compose config version | So sánh trước/sau thay đổi |

Không chỉ cảnh báo “memory > 80%” một lần. Với ứng dụng có memory cache bình thường hoặc JVM heap tự giữ, tỷ lệ phần trăm có thể cao ổn định mà không gây incident. Kết hợp **thời gian vượt ngưỡng, tốc độ tăng, khả năng reclaim, event OOM và triệu chứng ứng dụng**.

### 14.2. Alert khi có OOM-kill là tín hiệu nghiêm trọng

Một OOM kill có thể làm mất request, job đang xử lý hoặc transaction chưa commit. Monitor nên ghi:

- Container ID, service, Compose project, replica.
- Timestamp và image/version.
- Exit code/OOM flag khi có.
- Memory peak, hard limit và restart count trước/sau sự kiện.
- Correlation với requests, GC, logs và host memory.

Nếu hệ thống auto-restart, cần cảnh báo theo **số lần OOM/restart trong cửa sổ thời gian**, không chỉ trạng thái hiện tại `running`.

### 14.3. Đừng đưa secrets vào dữ liệu debug

Heap dump/process memory có thể chứa password, access tokens, request payload và dữ liệu cá nhân. `docker inspect` toàn bộ cũng có thể chứa environment có secret. Thu đúng trường cần thiết và kiểm soát quyền truy cập, retention/rotation theo chính sách.

## 15. Những nhầm lẫn phổ biến

### 15.1. “Exit 137 chắc chắn là OOM”

**Sai.** 137 thường chỉ phản ánh SIGKILL; phải ghép `OOMKilled`, event/cgroup/kernel logs và thời điểm. Đối chứng `baseline` chứng minh kill thủ công cũng có thể trả 137.

### 15.2. “Container đang chạy nên không bị OOM”

**Sai.** Restart policy có thể đã đưa container lên lại; hoặc kernel chỉ kill process con. Xem restart/event history và memory metrics.

### 15.3. “Healthcheck unhealthy sẽ khiến Docker tự restart”

**Sai theo hành vi mặc định.** Health status không tương đương process exit; restart policy không mặc nhiên restart chỉ do unhealthy.

### 15.4. “Docker stats MEM % gần 100% thì chắc chắn sẽ bị OOM”

**Không chắc.** Snapshot có thể phản ánh cache/reclaim, số liệu hiển thị khác cgroup và có thể trễ so với peak. Cần xem xu hướng, memory events và triệu chứng thực tế.

### 15.5. “`mem_reservation: 256m` là Docker dành riêng 256 MiB RAM”

**Sai.** Reservation là soft threshold/định hướng, không phải cấp phát RAM trước hoặc bảo đảm dung lượng.

### 15.6. “Cứ tăng `mem_limit` là sửa được memory leak”

**Sai.** Limit lớn hơn chỉ có thể làm lần OOM xảy ra muộn hơn. Cần xử lý nguyên nhân giữ object, concurrency, cache không bounded và memory profile.

### 15.7. “Đặt JVM `-Xmx` bằng hard limit là hợp lý”

**Thường không.** Container còn cần bộ nhớ cho native allocations, stack, metaspace, buffers và các cấu phần khác. Phải chừa headroom theo đo đạc.

### 15.8. “Scale 3 replica thì container có ba lần RAM”

**Sai.** Mỗi replica vẫn có quota/limit riêng; chỉ tổng capacity/throughput của nhiều replica có thể tăng nếu host đủ RAM, workload chia được và có load balancing.

### 15.9. “Sửa `mem_limit` rồi `docker compose restart` là xong”

**Không bảo đảm.** Restart thường stop/start container cũ, không áp model mới. Dùng quy trình `up` có recreate khi cần và kiểm chứng HostConfig.

### 15.10. “OOM event và memory.events luôn đọc được sau khi container đã xóa”

**Sai.** `docker events` cần thời gian/độ sẵn có phù hợp, còn cgroup của container có thể biến mất sau khi remove. Hãy thu metrics/events từ trước và giữ logs trước cleanup.

## 16. Bảng chẩn đoán nhanh

| Triệu chứng | Khả năng | Bằng chứng nên tìm |
|---|---|---|
| `exit=137`, `oom=true` | OOM kill cgroup/container | `memory.events`/event, hard limit, peak, kernel log |
| `exit=137`, `oom=false` | SIGKILL do thao tác, timeout hoặc host/kernel trường hợp khác | Docker events/logs, lịch CI/deploy/stop timeout |
| `exit=1`, log Python `MemoryError` | Lỗi cấp phát runtime | Python allocations, RSS, memory limit, exception |
| `exit=1`, JVM `OutOfMemoryError` | JVM heap/native OOM error | Heap config, GC, native memory và cgroup |
| `running (unhealthy)`, memory tăng | Pressure, GC hoặc upstream không ready | Stats, cgroup, healthcheck logs, latency |
| `RestartCount` tăng, service hiện running | Restart loop | Timeline events, exit history, memory peak |
| `docker stats` memory cao sau đọc file | Page cache hoặc workload hợp lệ | `memory.stat` anon/file, reclaim và xu hướng |
| OOM xảy ra ngay khi bật nhiều worker | Memory tổng hoặc concurrency tăng | Replicas × peak/limit, host capacity, queue depth |
| Test CI thất bại ngẫu nhiên trên Desktop | VM memory hạn chế hoặc workload cạnh tranh | Docker Desktop resource settings, CI timing, cgroup stats |
| API bị kill khi xử lý file lớn | Peak allocation/quá giới hạn | Max payload, decompression, streaming, limit |
| Container có hard limit 0 dù YAML khai báo | Cấu hình không áp, sai project/Compose/runtime | `docker compose config`, `HostConfig.Memory`, cgroup |
| `/dev/shm` báo full | Shm filesystem quota hoặc memory pressure | `df -h /dev/shm`, `shm_size`, cgroup metrics |

## 17. Checklist xử lý memory/OOM trước khi đóng incident

- [ ] Tôi đã kiểm tra đúng **Docker context**, Compose project, service và replica/container ID.
- [ ] Tôi không kết luận OOM chỉ từ `ExitCode=137`.
- [ ] Tôi xem `State.OOMKilled`, `RestartCount`, logs và Docker event trong khoảng thời gian sự cố.
- [ ] Tôi phân biệt **container stopped**, **process con bị kill**, **running/unhealthy** và **restart loop**.
- [ ] Tôi ghi nhận hard limit hiệu lực từ `HostConfig.Memory` hoặc cgroup, không chỉ nhìn YAML.
- [ ] Tôi hiểu `mem_reservation` là soft threshold và `memswap_limit` liên quan RAM + swap.
- [ ] Tôi xác định cgroup v1/v2 trước khi đọc `memory.*`.
- [ ] Tôi không coi `memory.events.max` hoặc `memory.failcnt` là số kill chính xác.
- [ ] Tôi đã so sánh memory usage/peak với limit và điều kiện host/VM memory pressure.
- [ ] Tôi không nhầm cache, heap, RSS của PID 1 và tổng memory accounting cgroup.
- [ ] Tôi đã kiểm tra memory/GC/threads/buffers/worker concurrency theo runtime.
- [ ] Tôi kiểm tra file lớn, payload, queue backlog và batch peak có bounded hay không.
- [ ] Tôi hiểu tăng replica có thể **tăng tổng RAM host cần**, không nâng memory limit từng replica.
- [ ] Tôi không dùng restart policy, tăng `mem_limit` vô hạn hoặc SIGKILL lặp lại để che memory leak.
- [ ] Tôi kiểm tra khả năng mất request/job và thiết kế retry/idempotency khi service OOM.
- [ ] Tôi không chạy thí nghiệm OOM trên daemon production/shared và đã xác minh hard limit trước khi thử.
- [ ] Nếu sửa Compose memory limit, tôi đã tạo/cập nhật container đúng quy trình và kiểm chứng lại limit hiệu dụng.
- [ ] Tôi có monitoring/alert cho OOM events, restart loop, memory pressure và tác động ứng dụng.
- [ ] Mọi log, memory dump và `docker inspect` được xử lý theo chính sách bảo mật, không lộ credentials.
- [ ] Tôi có bằng chứng trước/sau remediation và đã ghi rõ nguyên nhân gốc hoặc mức độ chưa chắc chắn.

**Câu hỏi tự kiểm tra**

1. Vì sao một container có exit code `137` chưa chắc bị kernel OOM-kill?
2. `State.OOMKilled=true` bổ sung điều gì so với `State.ExitCode=137`?
3. Một child process bị OOM-kill trong khi PID 1 vẫn chạy có thể tạo triệu chứng gì?
4. Tại sao `docker stats --no-stream` không đủ để chứng minh peak usage ngay trước khi container chết?
5. `mem_limit` và `mem_reservation` khác nhau thế nào?
6. `memswap_limit` bằng `mem_limit` có ý nghĩa gì khi Docker Engine/Linux hỗ trợ tính swap?
7. `memory.current`, `memory.max` và `memory.events.oom_kill` của cgroup v2 cung cấp những loại bằng chứng nào?
8. Vì sao `memory.failcnt` của cgroup v1 không thể coi là số lượng process bị OOM kill?
9. Tại sao cần xác minh `HostConfig.Memory` **trước** khi thực hiện lab tạo OOM?
10. Kết quả nào từ `baseline` bị SIGKILL cho thấy exit 137 không đủ chẩn đoán?
11. Tại sao đặt JVM `-Xmx` bằng hard memory limit có thể dẫn tới OOM?
12. Làm sao phân biệt memory leak với memory spike do 50 job xử lý song song?
13. Vì sao `restart: always` có thể làm sự cố OOM khó nhận ra nếu chỉ nhìn `docker compose ps`?
14. Khi scale service từ 1 lên 3 replica, memory limit của một replica có thay đổi không?
15. Khi sửa `mem_limit` trong YAML, vì sao cần dùng quy trình `up`/recreate thay vì chỉ `restart`?
16. Nếu container đang `unhealthy`, bạn cần bằng chứng gì trước khi kết luận thiếu RAM?

## 18. Tài liệu tham khảo chính thức và kết luận

- [Docker Engine — Resource constraints on containers](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Engine CLI — docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/)
- [Docker Engine CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker Engine CLI — docker system events](https://docs.docker.com/reference/cli/docker/system/events/)
- [Docker Engine — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Compose CLI — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Compose CLI — docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Compose CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Compose Specification — Services: mem_limit](https://docs.docker.com/reference/compose-file/services/#mem_limit)
- [Compose Specification — Services: mem_reservation](https://docs.docker.com/reference/compose-file/services/#mem_reservation)
- [Compose Specification — Services: memswap_limit](https://docs.docker.com/reference/compose-file/services/#memswap_limit)
- [Compose Specification — Deploy: resources](https://docs.docker.com/reference/compose-file/deploy/#resources)
- [Linux kernel — Control Group v2, memory controller](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory)
- [Linux kernel — Cgroup v1 memory controller](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v1/memory.html)

**Ghi nhớ:** **Thiếu bộ nhớ** có thể làm ứng dụng chậm và healthcheck thất bại trước khi có kill; **exit 137** phản ánh SIGKILL, **không đủ chứng minh OOM**. Hãy đối chiếu `OOMKilled`, Docker events, cgroup counters, `docker stats` theo thời gian, logs và giới hạn kernel đang áp. Khi cần sửa, hãy tìm nguyên nhân như memory leak, concurrency, heap/native memory hoặc host capacity trước khi tăng limit hay scale. Và nếu thực hành gây OOM, **chỉ thực hiện trên container lab có hard limit đã kiểm chứng và trên môi trường thử nghiệm cô lập**.

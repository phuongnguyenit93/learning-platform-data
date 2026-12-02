# Đối chiếu cấu hình giới hạn với số đo docker stats

Một container được khai báo `--cpus=0.5` và `--memory=256m` nhưng khi chạy `docker stats` lại chỉ thấy **CPU 8%**, **MEM 70MiB / 256MiB**. Điều đó có nghĩa Docker không áp giới hạn, hay giới hạn đã được áp nhưng ứng dụng chưa dùng hết? Tình huống ngược lại cũng phổ biến: `CPU %` chạm khoảng 50% rồi đứng yên dù tác vụ vẫn chậm; hoặc `MEM USAGE` trông thấp nhưng tiến trình bất ngờ bị OOM kill. Không thể trả lời chính xác nếu chỉ xem một ảnh chụp `docker stats`.

Bài thuộc chương **Giới hạn tài nguyên** trong mô-đun Docker. Trọng tâm là **đối chiếu những giới hạn được khai báo/áp dụng** (CPU, RAM, swap, số lượng PID/task, I/O) với **số liệu thực đo** từ Docker CLI, Docker Engine API và Linux cgroups. Bạn sẽ tự xây một workload có mức sử dụng tài nguyên có kiểm soát, tạo container bằng Docker Compose, đọc `docker stats`, kiểm chứng `docker inspect` và các bộ đếm cgroup, rồi phân biệt **chạm ngưỡng**, **bị throttling**, **OOM** và **ứng dụng không tạo đủ tải**.

Kết quả mong đợi: có thể trả lời bằng bằng chứng ba câu hỏi: **đặt giới hạn gì? runtime đã áp giới hạn đó chưa? workload thực tế sử dụng bao nhiêu và đang chịu tác động nào?** Các ví dụ dành cho Docker Engine chạy **Linux containers** với cgroup controllers phù hợp; Docker Desktop, rootless Docker, Windows containers và các môi trường điều phối có khác biệt được chỉ rõ ở phần sau.

## 1. Giới hạn cấu hình và số đo vận hành là hai loại thông tin

Một container có thể có cấu hình hard limit nhưng gần như không dùng tài nguyên. Ngược lại, container có thể tiêu thụ ít CPU trong vài giây rồi bùng tải ở thời điểm khác. Vì thế cần phân biệt:

| Loại thông tin | Ví dụ | Trả lời điều gì? |
| --- | --- | --- |
| **Requested configuration** | Compose `cpus: 0.50`, `mem_limit: 256m` | Người viết cấu hình **mong muốn** gì? |
| **Applied runtime limits** | `HostConfig.NanoCpus=500000000`, cgroup `cpu.max` | Docker/runtime và kernel **đang áp** điều gì? |
| **Instant/sample usage** | `CPU %`, `MEM USAGE` của `docker stats` | Workload **đang dùng** tài nguyên bao nhiêu tại thời điểm đo? |
| **Pressure/event counters** | `cpu.stat nr_throttled`, `memory.events oom_kill` | Workload từng **bị hạn chế hoặc thất bại** vì tài nguyên không? |
| **Application outcome** | Latency, throughput, logs, exit code | Giới hạn đó ảnh hưởng **dịch vụ** ra sao? |

```mermaid
flowchart TB
    DECL["Docker run / Compose<br/>cpus, memory, pids"] --> CONFIG["Docker Engine HostConfig"]
    CONFIG --> CG["Linux cgroups<br/>cpu.max, memory.max, pids.max"]
    CG --> PROCESS["Container processes/threads"]
    PROCESS --> STATS["docker stats<br/>CPU%, MEM USAGE, PIDS..."]
    CG --> EVENTS["cpu.stat, memory.events, pids.events"]
    PROCESS --> APP["Latency, logs, exit code"]
    STATS --> VERIFY["Đối chiếu cấu hình + số đo + tác động"]
    EVENTS --> VERIFY
    APP --> VERIFY
```

**Không lấy `docker stats` làm bằng chứng duy nhất rằng cờ cấu hình đã được áp.** Nó chủ yếu cung cấp dữ liệu sử dụng và một số giới hạn hiển thị. Kiểm chứng chính xác cần kết hợp `docker inspect` và bộ điều khiển cgroup tương ứng.

### Ví dụ diễn giải đúng

- `--cpus=0.5`, `CPU 4%`: có thể đơn giản là ứng dụng nhàn rỗi; **không phải lỗi giới hạn**.
- `--cpus=0.5`, `CPU gần 50%` dưới tải một luồng đủ mạnh: phù hợp với việc container đang dùng khoảng **nửa thời gian của một logical CPU**.
- `--memory=256m`, `MEM 80MiB / 256MiB`: workload đang sử dụng ít hơn hạn mức được báo; **không chứng minh** bộ nhớ không từng tăng vọt giữa hai lần đo.
- `PIDS 7`, `--pids-limit=64`: đang có bảy **tasks** (processes/threads theo cách Linux tính), không có nghĩa container “được đảm bảo 57 tiến trình mới” trong mọi hoàn cảnh.

## 2. Các giới hạn phổ biến và trường cấu hình tương ứng

| Tài nguyên | Lệnh `docker run` | Compose service-level | Docker inspect (`HostConfig`) | Ý nghĩa |
| --- | --- | --- | --- | --- |
| CPU quota | `--cpus=0.50` | `cpus: 0.50` | `NanoCpus` hoặc quota/period | **Hard cap** về thời lượng CPU được cấp theo kỳ |
| CPU weight | `--cpu-shares=512` | `cpu_shares: 512` | `CpuShares` | **Tỷ trọng tương đối** khi CPU tranh chấp, không phải hard cap |
| Chọn CPU | `--cpuset-cpus=0-1` | `cpuset: "0-1"` | `CpusetCpus` | Giới hạn **CPU được phép chạy**, khác tổng quota |
| Memory hard limit | `--memory=256m` | `mem_limit: 256m` | `Memory` | Hạn mức memory do kernel/cgroup kiểm soát |
| Memory soft reservation | `--memory-reservation=128m` | `mem_reservation: 128m` | `MemoryReservation` | Mức mềm liên quan áp lực tài nguyên, **không** phải hard cap |
| Memory + swap | `--memory-swap=256m` | `memswap_limit: 256m` | `MemorySwap` | Khi có `--memory`, giá trị dương là **tổng memory + swap** |
| Số PID/task | `--pids-limit=64` | `pids_limit: 64` | `PidsLimit` | Chặn tạo thêm tasks khi tới giới hạn |
| I/O rate | `--device-read-bps=...` | `blkio_config` theo hỗ trợ | `BlkioDeviceReadBps`, v.v. | Giới hạn I/O theo thiết bị, **không suy ra từ BLOCK I/O** |

Không phải mọi tùy chọn có cùng cách hoạt động trên Linux/Windows/rootless/VM. Docker Engine cần controller, quyền và kernel support tương ứng. Các trường cấu hình **không bảo đảm** kernel đã thi hành đúng nếu host bỏ qua controller hoặc tùy chọn không được hỗ trợ; đó là lý do bài này kiểm tra cả **runtime state**.

### Hard limit và soft limit khác nhau

**Hard limit** như memory cap hoặc CPU quota đặt một ngưỡng hoạt động: vượt memory có thể dẫn tới reclaim/OOM, còn vượt quota CPU dẫn tới **throttling** cho đến kỳ tiếp theo. **Soft memory reservation** và **CPU shares** chủ yếu ảnh hưởng ưu tiên/ứng xử khi có contention; không có một vạch cố định ở `docker stats` để nói rằng soft reservation đang “bị vi phạm”.

**Memory là một giới hạn không giống CPU:** CPU quá quota thường **chờ đến kỳ sau**, còn thiếu bộ nhớ nghiêm trọng có thể khiến tiến trình bị OOM kill. Không xem 50% CPU và 50% MEM là hai loại “throttling” tương đương.

## 3. Đọc đúng từng cột của `docker stats`

Lệnh:

```bash
docker stats
```

hiển thị một luồng thống kê cập nhật liên tục. Với Linux container, các cột thường gặp:

| Cột | Ý nghĩa chính | Cách đọc đúng |
| --- | --- | --- |
| `CONTAINER ID` / `NAME` | Container đang được đo | Luôn gắn số đo với **đúng ID**, tránh nhầm sau khi recreate |
| `CPU %` | Mức dùng CPU trong **khoảng thời gian lấy mẫu** | Theo quy ước hiển thị, **~100% tương đương dùng một logical CPU**; nhiều lõi có thể trên 100% |
| `MEM USAGE / LIMIT` | Mức memory Docker CLI báo / limit nhìn thấy | Linux CLI thường **trừ một phần cache**; không đồng nhất heap/RSS/cgroup raw usage |
| `MEM %` | Tỷ lệ **MEM USAGE / LIMIT** theo cách Docker CLI tính | Không phải tỷ lệ RAM toàn máy nhất thiết bị chiếm; Windows có thể không có |
| `NET I/O` | Bytes nhận/gửi được Docker tổng hợp | **Số tích lũy**, không phải tốc độ tức thời Mbps |
| `BLOCK I/O` | Bytes đọc/ghi I/O được tính cho container | **Số tích lũy**, không phải IOPS hay băng thông tức thời |
| `PIDS` | Số processes **và kernel threads/tasks** | Có thể lớn hơn số process bạn đếm bằng `ps`; Windows có thể không có |

Ví dụ **giả lập minh họa**, không phải kết quả từ máy bạn:

```text
NAME               CPU %    MEM USAGE / LIMIT      MEM %   NET I/O         BLOCK I/O        PIDS
ps009-limits-probe  49.10%   79.8MiB / 256MiB       31.2%   850B / 0B       4.2MB / 0B      6
```

Kết luận đúng là: ở một khoảng mẫu, workload sử dụng gần **0.5 CPU**, memory mà CLI báo khoảng **79.8MiB** so với limit hiển thị **256MiB**, và cgroup hiện có khoảng **sáu tasks**. **Không thể suy ra** ứng dụng chưa từng bị throttling, không có OOM hoặc không có swap chỉ từ dòng này.

### CPU % không bắt buộc ≤ 100%

Ví dụ container nhiều luồng có thể hiện `CPU 180%` trên host nhiều core nếu được phép chạy tương đương 1.8 logical CPUs. `--cpus=2` không có nghĩa Docker chỉ hiển thị tối đa 100%; dưới tải đủ mạnh, bạn có thể thấy số gần 200%. Giá trị thực tế có dao động do sampling, scheduler, quota, host load và CPU topology.

**CPU quota là trần theo thời gian, không phải yêu cầu CPU luôn đạt trần.** Khi chương trình không tạo đủ tải, CPU % sẽ thấp hơn ngưỡng.

### Memory ở Docker CLI không bằng raw `memory.current`

Trên Linux, Docker CLI tính memory sử dụng bằng cách **trừ phần file cache không hoạt động** khỏi một số đo tổng, khác với cách Docker Engine API cung cấp dữ liệu thô. Với cgroup v1/v2, các trường cache có tên khác nhau. Vì vậy:

- Không so sánh trực tiếp `MEM USAGE` CLI với `memory.current` rồi kết luận một trong hai sai.
- Không coi `MEM USAGE` là lượng **heap của riêng chương trình Python/Java/Node**.
- Không coi số đo thấp là bằng chứng không có áp lực memory hoặc không có cgroup OOM events.

Phân tích chi tiết sẽ được thực hiện ở phần **cgroup v2** và **API**.

## 4. Ba phép đối chiếu luôn nên đi cùng nhau

Khi muốn kiểm chứng Docker đang áp giới hạn, hãy thu thập ba nhóm dữ liệu trong **cùng thời điểm**:

```mermaid
flowchart LR
    C["1. Requested<br/>compose.yaml / docker run"] --> J["Đối chiếu"]
    H["2. Applied<br/>docker inspect / cgroup"] --> J
    M["3. Measured<br/>docker stats + counters"] --> J
    J --> R{"Kết luận"}
    R --> A["Limit đã áp, workload chưa dùng hết"]
    R --> B["Limit đã áp, đang bị throttling/OOM"]
    R --> D["Limit không áp hoặc môi trường không hỗ trợ"]
```

Ví dụ kiểm tra container từ một Docker CLI bất kỳ:

```bash
# Đổi CONTAINER_ID thành container thật được phép quan sát.
docker inspect --format \
  'mem={{.HostConfig.Memory}} reservation={{.HostConfig.MemoryReservation}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}' \
  CONTAINER_ID

docker stats --no-stream CONTAINER_ID
```

Trong đó:

- `HostConfig.Memory` và `HostConfig.MemoryReservation` có đơn vị **bytes**, không phải MiB.
- `NanoCpus` có đơn vị **một phần tỷ CPU**; `500000000` tương đương `0.5` CPU.
- `PidsLimit` là số lượng task được cho phép theo cấu hình.
- `docker stats --no-stream` là một lần lấy mẫu, không thay thế quan sát liên tục hoặc metric lịch sử.

Nếu cần một bản ghi dễ đưa vào bộ phân tích, có thể yêu cầu Docker CLI in JSON cho từng dòng:

```bash
docker stats --no-stream --format '{{json .}}' CONTAINER_ID
```

Giá trị trong JSON do `docker stats` tạo ra chủ yếu vẫn là **chuỗi đã được định dạng** như `"49.1%"` hoặc `"80MiB / 256MiB"`. Đây không phải dữ liệu số thô với cùng đơn vị nhất quán để nhân/chia tùy ý. Nếu muốn tính toán tự động chính xác, dùng Docker Engine API hoặc metric exporter có schema rõ, và nắm cách chuyển đổi memory/cpu theo cgroup version.

**Lưu ý:** `HostConfig` cho biết cấu hình mà Docker đang quản lý; trên Linux nên đối chiếu thêm `cpu.max`, `memory.max`, `pids.max` ở cgroup khi cần chắc chắn kernel đang enforce.

## 5. Lab chuẩn bị — tạo workload Python có CPU, RAM và threads đo được

Ta tạo một chương trình cố ý tiêu thụ **một lượng bộ nhớ cố định, một luồng CPU chạy liên tục và vài threads ngủ**. Mục tiêu là có số đo đủ dễ quan sát mà **không chạy stress test vô hạn trên host** ngoài giới hạn của container.

**Điều kiện:** Docker Engine/Compose v2 chạy Linux containers, máy thử nghiệm còn tài nguyên phù hợp và được phép tạo container có giới hạn. Lab mặc định dùng `256m` RAM cap và `0.50` CPU; không chạy cùng lúc hàng trăm bản trên daemon chia sẻ. Trên Docker Desktop, giới hạn cuối cùng còn phụ thuộc tài nguyên được cấp cho Linux VM.

Tạo thư mục:

```text
ps009-resource-lab/
├── compose.yaml
├── Dockerfile
├── probe.py
└── .dockerignore
```

### 5.1. Mã nguồn `probe.py`

```python
import json
import os
import threading
import time


ALLOCATE_MIB = int(os.environ.get("ALLOCATE_MIB", "48"))
EXTRA_THREADS = int(os.environ.get("EXTRA_THREADS", "4"))

if not (0 <= ALLOCATE_MIB <= 96):
    raise ValueError("ALLOCATE_MIB in lab must be between 0 and 96")
if not (0 <= EXTRA_THREADS <= 16):
    raise ValueError("EXTRA_THREADS in lab must be between 0 and 16")

# Chạm từng trang để memory được cam kết thay vì chỉ giữ một lời hứa cấp phát.
buffer = bytearray(ALLOCATE_MIB * 1024 * 1024)
for offset in range(0, len(buffer), 4096):
    buffer[offset] = 1

# Các thread ngủ: tạo thêm tasks nhưng gần như không dùng CPU.
threads = []
for index in range(EXTRA_THREADS):
    thread = threading.Thread(
        name=f"sleep-worker-{index}",
        target=time.sleep,
        args=(3600,),
        daemon=True,
    )
    thread.start()
    threads.append(thread)

print(json.dumps({
    "event": "started",
    "pid": os.getpid(),
    "allocated_mib": ALLOCATE_MIB,
    "extra_threads": EXTRA_THREADS,
    "time": time.time(),
}), flush=True)

# Một vòng tính toán trong main thread, tạo tải CPU liên tục nhưng có giới hạn
# bởi quota của Docker. Không mở process vô hạn, không ghi disk/network.
value = 1
last_log = time.monotonic()
while True:
    for _ in range(100000):
        value = (value * 1664525 + 1013904223) & 0xFFFFFFFF
    if time.monotonic() - last_log >= 10:
        print(json.dumps({
            "event": "heartbeat",
            "pid": os.getpid(),
            "time": time.time(),
            "checksum": value,
        }), flush=True)
        last_log = time.monotonic()
```

Chương trình chỉ thực hiện phép tính và giữ **48MiB** mảng byte mặc định. Bộ nhớ của Python runtime, allocator, page tables và thư viện nền tạo thêm overhead; vì vậy **không kỳ vọng `MEM USAGE` bằng đúng 48MiB**.

Các `sleep-worker` là **threads**, không phải các container hay process con riêng biệt. Cột `PIDS` có thể cao hơn 1 dù ứng dụng chỉ có **một PID chính**. Không dùng việc đếm process bằng `ps` để suy ra tổng số kernel tasks.

### 5.2. Dockerfile

```dockerfile
FROM python:3.13-alpine

WORKDIR /app
COPY probe.py ./probe.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001
CMD ["python", "-u", "/app/probe.py"]
```

Image không cần compiler, thư viện ngoài hay truy cập Internet khi chạy. Người dùng không đặc quyền phù hợp vì ứng dụng chỉ cấp phát memory/tính toán và in ra stdout.

File `.dockerignore`:

```dockerignore
.git
.env
.env.*
*.log
__pycache__
*.pyc
```

## 6. Khai báo giới hạn bằng Docker Compose

File `compose.yaml`:

```yaml
name: ps009-limits

services:
  probe:
    build:
      context: .
    image: ps009-resource-probe:dev
    cpus: 0.50
    mem_limit: 256m
    mem_reservation: 128m
    pids_limit: 64
    environment:
      ALLOCATE_MIB: "48"
      EXTRA_THREADS: "4"
    restart: "no"
```

Giải thích:

| Cấu hình | Ý định | Điều cần thấy khi kiểm chứng |
| --- | --- | --- |
| `cpus: 0.50` | Giới hạn CPU tương đương **0.5 logical CPU** | `NanoCpus`/cgroup quota thể hiện 0.5 CPU |
| `mem_limit: 256m` | Hard memory cap khoảng **256MiB** | `HostConfig.Memory` khoảng 268.435.456 bytes; cgroup `memory.max` phù hợp |
| `mem_reservation: 128m` | Soft reservation | `HostConfig.MemoryReservation` khoảng 134.217.728 bytes; **không phải mẫu số của MEM %** |
| `pids_limit: 64` | Không cho tạo vô hạn processes/threads | `PidsLimit=64`, cgroup `pids.max=64` khi supported |
| `restart: "no"` | Không tự restart khi process lỗi | Dễ phân biệt lỗi thử nghiệm/OOM và tiến trình mới sau restart |
| `ALLOCATE_MIB=48` | Cấp phát vừa phải | Số đo memory có nền của interpreter và cache |
| `EXTRA_THREADS=4` | Tạo threads quan sát được | `PIDS` lớn hơn một, nhưng không nhất thiết bằng năm tuyệt đối |

Đây là cách khai báo **service-level resource fields** của Compose. Trong một số nền tảng còn có `deploy.resources.limits`/`reservations`; nếu khai báo cả hai kiểu, giá trị phải **nhất quán**, và khả năng áp dụng phụ thuộc Compose/runtime/orchestrator. Bài này dùng một cách khai báo để dễ kiểm tra và không suy diễn rằng mọi hệ thống Swarm/Kubernetes đều hiểu Compose giống nhau.

### Bảng đối chiếu dự kiến của lab

| Mục tiêu khai báo | Bằng chứng runtime | Số đo cần quan sát | Kết luận đúng |
| --- | --- | --- | --- |
| `cpus: 0.50` | `NanoCpus≈500000000` hoặc `cpu.max≈50000 100000` | `CPU %` có thể gần 50% khi Python tính toán liên tục | Quota được áp; xem **`nr_throttled` tăng** để chứng minh throttling |
| `mem_limit: 256m` | `Memory=268435456` hoặc `memory.max=268435456` | `MEM USAGE / LIMIT` hiển thị mẫu số gần 256MiB | Hard limit được cấu hình; usage thấp **không** có nghĩa limit chưa áp |
| `mem_reservation: 128m` | `MemoryReservation=134217728` | Không có cột `reservation` riêng trong `docker stats` | **Không** lấy 128MiB làm hard limit hoặc làm mẫu số của MEM % |
| `pids_limit: 64` | `PidsLimit=64` hoặc `pids.max=64` | `PIDS` thường là một số nhỏ do Python có thêm threads | Không bị chạm giới hạn; kiểm tra `pids.events` nếu nghi task creation bị chặn |
| Swap theo runtime mặc định | `MemorySwap`, `memory.swap.max` nếu hỗ trợ | `docker stats MEM USAGE` không hiển thị tổng swap riêng | Không kết luận swap từ MEM %; phải đọc counter khác |

**Bảng này chỉ là kỳ vọng**, không phải các giá trị đã chạy đo trên máy người học. Kết luận cuối cùng phụ thuộc dữ liệu Docker/cgroup thực đọc được từ môi trường đang dùng.

### Build và chạy

Từ thư mục `ps009-resource-lab`:

```bash
docker compose version
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs --tail 20 probe
```

Mong đợi log `started` với `allocated_mib=48` và `extra_threads=4`. Nếu container thoát do cấu hình giới hạn không được host hỗ trợ, hãy kiểm tra `docker compose ps`, `docker compose logs` và Docker Engine diagnostics; **đừng tự thêm `--privileged`** chỉ để vượt lỗi controller.

## 7. Lab 1 — Đọc `docker stats` khi CPU bị quota

### Bước 1. Quan sát live stream

```bash
docker compose stats probe
```

Nếu phiên bản Compose đang dùng không có lệnh stats phù hợp, dùng Docker CLI:

```bash
# Lấy ID container từ Compose rồi dùng docker stats:
docker compose ps -q probe
docker stats CONTAINER_ID
```

Hãy quan sát vài chu kỳ rồi dừng stream bằng `Ctrl+C` (dừng lệnh hiển thị, **không dừng container**). Mức CPU do main thread tạo ra có thể tiến gần **50%** trong nhiều khoảng mẫu khi kernel áp `0.5 CPU` và không có những hạn chế khác.

**Kỳ vọng có điều kiện:** nếu laptop bị thiếu CPU, Docker Desktop VM có tải khác, cgroup không hỗ trợ hoặc sample còn ngắn, CPU % có thể thấp/hay dao động. Giá trị không đúng 50.00% **không mặc nhiên là lỗi**.

### Bước 2. Lấy mẫu một lần với định dạng rõ

```bash
docker stats --no-stream \
  --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.PIDs}}' \
  CONTAINER_ID
```

`--no-stream` lấy kết quả một lần; với những phiên bản Engine/API, mẫu CPU đầu tiên có thể chưa có đủ thông tin so sánh trước/sau hoặc biến động theo chu kỳ. Không dùng **một snapshot** để xác nhận ngưỡng CPU, mà hãy theo dõi live trong vài chu kỳ và kết hợp `cpu.stat`.

### Bước 3. Giải thích số đo CPU

Nếu thấy `CPU 49%`, điều đó có nghĩa workload sử dụng gần **một nửa logical CPU** trong cửa sổ lấy mẫu, phù hợp với `cpus: 0.50`. Nếu thấy `CPU 12%`, có thể workload đang bị giới hạn bởi thứ khác hoặc ứng dụng không tiêu thụ đủ CPU; cần xem container log, host load, quota và scheduler counters.

**Không chia thêm CPU % cho số lõi rồi so với `cpus`** theo cảm tính. Quy ước Docker CPU % cho phép `>100%` khi container dùng nhiều lõi. Trần của `--cpus=0.5` thông thường gần `50%` theo quy ước này, không phải “50% của tất cả CPU trên máy nhiều core”.

### Bước 4. Xác minh quota thực sự được áp

```bash
docker inspect --format \
  'NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}}' \
  CONTAINER_ID
```

Với cấu hình `cpus: 0.50`, `NanoCpus` có thể là `500000000`. Nếu Engine biểu diễn bằng quota/period thì giá trị tương đương thường là **50.000 microseconds quota / 100.000 microseconds period**.

Trong cgroup v2, xem `cpu.max` và `cpu.stat` ở phần 11 để khẳng định kernel đang giới hạn, thay vì chỉ dựa vào việc `docker inspect` hiển thị cấu hình.

## 8. Lab 2 — Đọc memory hard limit, soft reservation và MEM %

### Bước 1. Quan sát `MEM USAGE / LIMIT`

```bash
docker stats --no-stream CONTAINER_ID
```

Ví dụ có thể thấy một dòng:

```text
MEM USAGE / LIMIT     MEM %
79.8MiB / 256MiB      31.2%
```

Đây là số **minh họa**. Cột bên trái không đơn giản bằng dung lượng `bytearray` trong mã nguồn; nó còn chịu ảnh hưởng runtime, process memory, page cache và phương pháp hiển thị của Docker CLI.

### Bước 2. Đối chiếu với cấu hình Docker

```bash
docker inspect --format \
  'Memory={{.HostConfig.Memory}} MemoryReservation={{.HostConfig.MemoryReservation}} MemorySwap={{.HostConfig.MemorySwap}}' \
  CONTAINER_ID
```

Với cấu hình mẫu, giá trị kỳ vọng gần:

```text
Memory=268435456 MemoryReservation=134217728 MemorySwap=<phụ thuộc cấu hình>
```

`256m` theo Docker tương ứng khoảng **256MiB**. `mem_reservation: 128m` là một mức mềm; không phải Docker tự dừng container ngay khi usage vượt 128MiB. `MEM %` của CLI thông thường tính tương quan giữa **reported memory usage** với memory limit hiển thị, **không dùng memory reservation làm mẫu số**.

### Bước 3. Thay lượng memory của workload có kiểm soát

Trong `compose.yaml`, thay:

```yaml
environment:
  ALLOCATE_MIB: "80"
  EXTRA_THREADS: "4"
```

Áp lại service:

```bash
docker compose up -d --no-deps --force-recreate probe
docker compose logs --tail 10 probe
docker compose stats --no-stream probe
```

Workload vẫn **nằm trong giới hạn được đặt của lab**; lượng memory tiêu thụ kỳ vọng tăng so với lúc cấp 48MiB nhưng không bắt buộc tăng đúng 32MiB ở chỉ số CLI vì allocator/cache/overhead.

**Phân biệt việc recreate:** container mới có **container ID mới**, bộ đếm I/O và CPU được tính lại từ thời điểm tạo. Đừng lấy snapshot của container cũ so với container mới mà không ghi rõ ID/thời gian.

Sau lab này, có thể trả `ALLOCATE_MIB` về `48` và recreate nếu muốn giữ baseline cho các phần sau.

## 9. Lab 3 — Đối chiếu `PIDS` với processes và threads

Trong lab mặc định, Python có **một tiến trình chính** và **bốn thread ngủ**. Linux cgroup PIDs controller tính **kernel tasks**, gồm processes và threads. Vì vậy:

```bash
docker stats --no-stream --format \
  'name={{.Name}} pids={{.PIDs}}' CONTAINER_ID

docker top CONTAINER_ID
```

`docker top` thường liệt kê process theo cách của daemon/host. Một công cụ `ps` mặc định trong container cũng có thể chỉ hiện một process Python; **điều đó không mâu thuẫn** với `PIDS` hiển thị nhiều task.

Ngay chính lệnh `docker compose exec probe sh ...` cũng tạo **tiến trình chẩn đoán tạm** trong container và có thể làm `pids.current` tăng tại thời điểm đo. Vì vậy những giá trị đọc bằng `docker exec` không nhất thiết khớp từng đơn vị với mẫu `docker stats` lấy tại một thời điểm khác.

Để quan sát trực tiếp số thread mà Python có:

```bash
# /proc/1/status dùng PID 1 của container theo mặc định lab.
docker compose exec probe sh -c \
  'grep -E "^(Name|Pid|Threads):" /proc/1/status'
```

Nếu image có init process hoặc PID 1 không phải Python, điều chỉnh PID cần kiểm tra cho đúng ứng dụng; không áp dụng máy móc `/proc/1` trong mọi image.

### PIDS limit khác với CPU hoặc RAM limit

`pids_limit: 64` giới hạn khả năng tạo thêm tasks. Khi chạm trần, lời gọi tạo process/thread có thể thất bại với lỗi như `Resource temporarily unavailable`/`EAGAIN`; Docker stats không tự in “PID cap reached”. Bộ đếm `pids.events` trong cgroup v2 (nếu có) sẽ giúp nhận diện số lần không thể fork do giới hạn.

**Không thử fork bomb** để chứng minh `pids_limit`: ngay cả trong container có limit, thí nghiệm nguy hiểm có thể gây bất ổn máy chủ, stdout/log hoặc scheduler. Dùng vài thread ngủ trong lab là đủ để thấy `PIDS` không đồng nghĩa số process theo `ps`.

## 10. Xác minh khác nhau giữa `--cpus`, `--cpu-shares` và `--cpuset-cpus`

Ba cờ có ý nghĩa rất khác nhau:

| Cơ chế | Ví dụ | Kết luận đúng |
| --- | --- | --- |
| **Quota** | `--cpus=0.5` | Trần sử dụng CPU tương đương nửa logical CPU theo kỳ |
| **Relative shares** | `--cpu-shares=512` | Tỷ trọng CPU khi cạnh tranh, **không đảm bảo tối đa 50%** |
| **Affinity mask** | `--cpuset-cpus=0-1` | Chỉ được chạy trên CPU số 0 và 1 theo host numbering, **không bảo đảm chỉ dùng 0.5 CPU** |

Với CPU không bị tranh chấp, một container có CPU shares thấp vẫn có thể dùng nhiều CPU nếu quota cho phép. Ngược lại, `--cpus=0.5` có thể khiến container bị throttling **ngay cả khi host vẫn còn CPU rảnh**, vì quota của riêng cgroup đã dùng hết trong period.

Trên Linux host, cgroup v2 có `cpu.weight` cho relative shares, `cpu.max` cho quota và `cpuset.cpus.effective` cho tập CPU thực tế được phép. Giá trị của các file này có thể bị ảnh hưởng bởi **parent cgroup** hoặc cấu hình quản lý tài nguyên khác. Không suy luận số lõi vật lý chỉ từ `docker stats CPU %`.

### `--cpus=2` không phải mặc định “hai core riêng biệt”

Quota 2 CPU có nghĩa lượng CPU time tương đương hai logical CPUs theo kỳ trong điều kiện cho phép, **không khóa cứng container vào hai core cụ thể**. Muốn chọn CPU cụ thể dùng cpuset; còn yêu cầu hiệu năng ổn định cần tính thêm topology, NUMA, SMT và tải của các tiến trình khác.

## 11. Lab 4 — Đối chiếu với Linux cgroups v2

Trên nhiều bản Linux hiện nay, Docker Engine có thể chạy với **cgroup v2**. Cgroup là tầng kernel thực thi và đo tài nguyên; các file dưới `/sys/fs/cgroup` cho thấy hạn mức và bộ đếm theo controller.

**Chỉ đọc trong lab:** không dùng `echo N > /sys/fs/cgroup/...` để sửa live limit vì những thay đổi đó có thể lệch với cấu hình Docker, phá quy trình điều phối và ảnh hưởng tới tiến trình.

### Bước 1. Xác định host đang dùng cgroup nào

```bash
docker info --format \
  'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}}'
```

Trên Linux host cũng có thể kiểm tra `/sys/fs/cgroup/cgroup.controllers`. Khi cgroup v2 được mount theo cách thông dụng, bên trong container:

```bash
docker compose exec probe sh -c \
  'test -f /sys/fs/cgroup/cgroup.controllers && echo "cgroup v2" || echo "check cgroup layout"'
```

Nếu báo khác, **không giả định đường dẫn/file ví dụ sẽ tồn tại**. Với cgroup v1, các file thuộc controller có thể nằm ở những mount points khác nhau (xem phần 12).

### Bước 2. Đọc hard limits trong cgroup v2

```bash
docker compose exec probe sh -c '
  echo "cpu.max:";    cat /sys/fs/cgroup/cpu.max
  echo "memory.max:"; cat /sys/fs/cgroup/memory.max
  echo "pids.max:";   cat /sys/fs/cgroup/pids.max
'
```

Trong điều kiện host hỗ trợ và cấu hình mẫu đã được áp, các giá trị thường tương đương:

```text
cpu.max:
50000 100000
memory.max:
268435456
pids.max:
64
```

Giải thích:

- `cpu.max = 50000 100000`: quota **50.000 microseconds mỗi kỳ 100.000 microseconds**, tương đương `0.5` CPU.
- `memory.max = 268435456` bytes: memory hard limit tương đương `256MiB`.
- `pids.max = 64`: tối đa 64 kernel tasks trong cgroup theo điều kiện kế thừa.
- Nếu `cpu.max` hiện `max 100000` hoặc `memory.max` hiện `max`, controller ở **cgroup đang quan sát** không có hard limit trực tiếp; phải kiểm tra cả parent cgroup và host policy trước khi kết luận container không giới hạn.

**Không gán trực tiếp mọi số trong `/sys/fs/cgroup` cho cùng một cấp cgroup khi có cấu trúc cha/con phức tạp.** Với systemd, rootless, Kubernetes hoặc cgroup namespaces, giới hạn kế thừa từ parent có thể vẫn ràng buộc workload.

### Bước 3. Đọc usage và throttling counters

```bash
docker compose exec probe sh -c '
  echo "cpu.stat:";      cat /sys/fs/cgroup/cpu.stat
  echo "memory.current:"; cat /sys/fs/cgroup/memory.current
  echo "memory.events:";  cat /sys/fs/cgroup/memory.events
  echo "pids.current:";   cat /sys/fs/cgroup/pids.current
  echo "pids.events:";    cat /sys/fs/cgroup/pids.events
'
```

Những trường thường gặp:

| File | Trường/giá trị | Diễn giải |
| --- | --- | --- |
| `cpu.stat` | `usage_usec` | CPU time tích lũy, không phải CPU % tức thời |
| `cpu.stat` | `nr_periods` | Số scheduler periods đã được ghi nhận khi có quota |
| `cpu.stat` | `nr_throttled` | Số kỳ bị throttled do quota |
| `cpu.stat` | `throttled_usec` | Thời lượng throttling tích lũy, không phải wall-time latency một request |
| `memory.current` | Bytes | Tổng usage theo kế toán cgroup, có thể gồm cache và kernel memory |
| `memory.events` | `max`, `oom`, `oom_kill` | Bộ đếm các sự kiện áp lực/vượt ngưỡng memory/OOM |
| `pids.current` | Số | Tasks đang được tính trong cgroup |
| `pids.events` | `max` | Số lần tạo task không thành công vì chạm PIDs limit, khi file/controller hỗ trợ |

Hãy **đọc hai lần cách nhau một khoảng hợp lý** rồi so sánh chênh lệch: nếu `nr_throttled` và `throttled_usec` **tăng khi CPU đang gần trần**, đó là bằng chứng workload đang chịu tác động của CPU quota. Một giá trị cộng dồn lớn từ trước **không chứng minh vấn đề đang xảy ra ngay lúc đọc**.

### Bước 4. Đối chiếu memory cache

```bash
docker compose exec probe sh -c '
  echo "memory.stat inactive_file:"
  grep "^inactive_file " /sys/fs/cgroup/memory.stat
  echo "memory.current:"
  cat /sys/fs/cgroup/memory.current
'
```

Docker CLI trên cgroup v2 thường trừ `inactive_file` khi trình bày memory usage. Vì vậy `memory.current` có thể **cao hơn `MEM USAGE`** trong `docker stats` mà cả hai đều hợp lý theo phương pháp đo.

Nếu điều tra memory pressure, cần theo dõi thêm ứng dụng, `memory.events`, file cache, swap và những tiến trình trong cgroup; không lấy phép trừ này làm công thức bảo đảm cho mọi daemon/driver/version.

## 12. Khi host dùng cgroup v1 hoặc không hỗ trợ controllers

Cgroup v1 dùng những file/thư mục khác:

| Chỉ số | Ví dụ đường dẫn/tên của cgroup v1 | Cgroup v2 tương ứng |
| --- | --- | --- |
| CPU quota | `cpu.cfs_quota_us` | `cpu.max` |
| CPU period | `cpu.cfs_period_us` | `cpu.max` |
| CPU accounting | `cpuacct.usage` / `cpu.stat` | `cpu.stat` |
| Memory hard limit | `memory.limit_in_bytes` | `memory.max` |
| Memory usage | `memory.usage_in_bytes` | `memory.current` |
| Memory events | `memory.failcnt`/OOM-related counters | `memory.events` |
| PIDs max/current | `pids.max` / `pids.current` | `pids.max` / `pids.current` |

Các controller v1 có thể nằm ở mount path `/sys/fs/cgroup/cpu`, `/sys/fs/cgroup/memory` và `/sys/fs/cgroup/pids`, nhưng **đường dẫn thực phụ thuộc cách host mount cgroups**. Dùng `docker info` và `mount`/`/proc/self/mountinfo` để nhận biết trước khi đọc.

Một số tùy chọn CPU/memory/PIDs có thể không hoạt động như kỳ vọng trên host thiếu controller, rootless configuration chưa có cgroup delegation, kernel đặc biệt hoặc Docker Desktop backend giới hạn. **Không suy từ Compose YAML rằng mọi runtime đều enforce.**

### Windows containers

Với Windows daemon/Windows containers, Docker dùng cơ chế accounting/limit khác Linux cgroups; `docker stats` không có tất cả các cột như `MEM %`/`PIDS` của Linux và các file `/sys/fs/cgroup` không áp dụng. Bài lab dùng image Linux **không phải** quy trình kiểm thử giới hạn Windows container.

## 13. Memory + swap: vì sao stats không nói hết

`--memory` đặt hard limit cho memory; `--memory-swap` trong Docker Engine Linux, khi được cấu hình cùng `--memory`, thường biểu diễn **tổng memory + swap**, **không phải chỉ dung lượng swap riêng**.

| Cấu hình ví dụ | Ý nghĩa trong môi trường có swap support |
| --- | --- |
| `--memory=256m`, không đặt `--memory-swap` | Có thể được phép swap thêm tới mức tương đương memory limit theo mặc định Docker |
| `--memory=256m --memory-swap=256m` | Tổng memory+swap là 256MiB, tức **không có phần swap thêm** do cấu hình này |
| `--memory=256m --memory-swap=384m` | Memory cap 256MiB, tổng memory+swap tối đa 384MiB; swap tối đa 128MiB theo cấu hình |
| `--memory=256m --memory-swap=-1` | Swap không bị giới hạn bởi cờ này, phụ thuộc dung lượng host và chính sách khác |

Các kết luận phải được kiểm tra trên host có cgroup/swap accounting phù hợp. **Không nên mặc định swap luôn tồn tại trong Docker Desktop VM hoặc mọi Linux host**. Cấu hình swap không đúng có thể làm ứng dụng chậm, chứ không chỉ ảnh hưởng số đo memory.

### Cgroup v2 và swap

Những file có thể hữu ích:

```bash
docker compose exec probe sh -c '
  for f in memory.swap.max memory.swap.current; do
    if test -f "/sys/fs/cgroup/$f"; then
      printf "%s: " "$f"
      cat "/sys/fs/cgroup/$f"
    fi
  done
'
```

Trên cgroup v2, `memory.swap.max` phản ánh **giới hạn sử dụng swap riêng**, không có cùng ý nghĩa số học trực tiếp với giá trị `--memory-swap` (tổng memory+swap) của Docker CLI. Không so sánh chuỗi số ở hai nơi mà bỏ qua quy tắc chuyển đổi giữa chúng.

**MEM USAGE / LIMIT** trong `docker stats` **không phải biểu đồ memory + swap tổng hợp**. Nếu cần phân tích swap, phải quan sát các chỉ số swap/cgroup riêng và độ trễ thực của ứng dụng.

## 14. I/O và network: số tổng không phải tốc độ hay giới hạn

Cột `NET I/O` và `BLOCK I/O` là số bytes tổng hợp được đo, không có một cột chung nào nói “network đã được giới hạn tối đa 10MiB/s” hay “disk chỉ được 100 IOPS”.

Ví dụ:

```text
NET I/O   120MB / 70MB
BLOCK I/O 900MB / 140MB
```

Đây là những lượng **đã truyền/đọc/ghi được tính**, không phải traffic per second. Để ước lượng tốc độ, cần lấy **chênh lệch bộ đếm chia cho khoảng thời gian đo**, đảm bảo cùng container/cùng loại metric và hiểu cách Docker accounting. Mỗi lần recreate container, số tích lũy có thể bắt đầu lại.

Đối với I/O throttling, Linux có controller và các Docker options theo **thiết bị** như `--device-read-bps`/`--device-write-bps`, hoặc Compose `blkio_config` khi được hỗ trợ. Cgroup v2 có những file như `io.stat` và `io.max`. Tham số giới hạn I/O và số đo Docker stats **không tương ứng một-một** với tốc độ thực của một request bởi page cache, overlay filesystem và storage backend.

Với mạng, Docker port publishing/bridge/IPAM không tự cung cấp **băng thông giới hạn** chỉ từ `NET I/O`. Cần các công cụ/traffic shaping phù hợp và quyền quản trị mạng khi bài toán thực sự yêu cầu rate limit.

### Khi nào cần đo thêm?

| Vấn đề | Chỉ nhìn `docker stats` có đủ không? | Cần bổ sung |
| --- | --- | --- |
| CPU saturation | Không | `cpu.stat` throttling, CPU host, application latency |
| Memory pressure | Không | `memory.current`, `memory.events`, swap, heap/runtime metrics |
| Disk chậm | Không | I/O latency, disk utilization, device/cgroup I/O stats |
| Network chậm | Không | Request latency, retransmits, route, packet loss, bandwidth |
| Nhiều threads | Không | `/proc/<pid>/status`, thread dump, `pids.current` |
| OOM exit | Không | `docker inspect .State.OOMKilled`, exit code, kernel/cgroup events |

## 15. Lab tùy chọn — xác định OOM kill trong container thử nghiệm

**Chỉ thực hiện trên máy/runner thử nghiệm được phép, không chạy trên môi trường production hoặc daemon chia sẻ.** Bài lab cố ý yêu cầu cấp phát bộ nhớ lớn hơn hard limit của **một container được giới hạn**. Nó giúp đọc trạng thái OOM nhưng có thể tạo log lỗi, exit code khác nhau theo runtime và không cần thiết để hoàn thành lab chính.

### Bước 1. Tạo container riêng với giới hạn thấp

```bash
# Kiểm tra trước: container ps009-oom chưa tồn tại và tên không trùng.
docker ps -a --filter name=ps009-oom

# Ví dụ cố ý gây áp lực memory trong cgroup có hard limit 96MiB.
# Không thêm --rm vì cần inspect container sau khi nó thoát.
docker run --name ps009-oom \
  --memory=96m --memory-swap=96m \
  python:3.13-alpine \
  python -c 'data = bytearray(192 * 1024 * 1024); print(len(data), flush=True)'
```

Kết quả **có thể** là process bị OOM kill, hoặc interpreter báo cấp phát không thành công, hoặc runtime không hỗ trợ memory/swap constraint đã yêu cầu. Điều quan trọng không phải bắt buộc có mã lỗi 137 mà là **thu thập bằng chứng thực tế**.

### Bước 2. Đọc exit state

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom_killed={{.State.OOMKilled}}' \
  ps009-oom

docker logs ps009-oom
```

- `OOMKilled=true` là dấu hiệu Docker ghi nhận container bị OOM kill trong trường hợp tương ứng.
- `ExitCode=137` thường biểu thị process nhận SIGKILL, **không riêng OOM**; người vận hành cũng có thể gửi `kill -9` hoặc hệ thống khác có thể chấm dứt process.
- `OOMKilled=false` không phải bằng chứng không từng có sự kiện OOM ở một process con/nhóm khác; cần xem cgroup events và ứng dụng.
- `docker stats` không hiển thị diễn biến lịch sử của container đã dừng; `--all` có thể hiển thị container ngừng chạy nhưng không biến nó thành hệ thống lưu metric lịch sử.

### Bước 3. Dọn container thử nghiệm

```bash
# Chỉ xóa đúng container thử nghiệm đã tạo ở trên:
docker rm ps009-oom
```

Không áp dụng `--oom-kill-disable` hoặc đặt swap vô hạn để “khắc phục OOM”. Điều đó có thể khiến áp lực memory lan tới host và ảnh hưởng dịch vụ khác; phải điều tra memory demand, memory limit và hành vi ứng dụng trước.

## 16. Khi thay đổi giới hạn đang chạy: `docker update` và configuration drift

Docker CLI có thể cập nhật một số giới hạn resource của container đang chạy:

```bash
# CHỈ dùng cho container lab đã xác định đúng, không áp dụng production.
docker update --cpus=0.25 CONTAINER_ID
```

Kiểm tra sau khi đổi:

```bash
docker inspect --format '{{.HostConfig.NanoCpus}}' CONTAINER_ID
docker stats --no-stream CONTAINER_ID
```

Nếu workload vẫn tạo CPU liên tục, `CPU %` có thể tiến về **khoảng 25%** sau thay đổi quota. Nhưng việc quan sát một snapshot vẫn không đủ để chứng minh không bị throttling hoặc thấy ngay trần mới.

**Bẫy rất quan trọng:** `docker update` thay đổi **container runtime hiện tại**, không tự sửa `compose.yaml`. Lần sau chạy `docker compose up --force-recreate`, giới hạn được tạo lại từ YAML có thể trở về `cpus: 0.50`. Vì vậy trong pipeline phát hành, **source of truth phải là cấu hình được quản lý và kiểm chứng**, không phải một lệnh sửa tay tạm thời.

Nếu cần rollback lab về mặc định mà không để drift:

```bash
# Giữ compose.yaml với cpus: 0.50 rồi recreate:
docker compose up -d --no-deps --force-recreate probe
```

Không thay resource limit trên môi trường production nếu chưa đánh giá impact, rollback và chính sách vận hành.

## 17. Quan sát trên Docker Desktop, rootless và máy nhiều tầng giới hạn

### 17.1. Docker Desktop

Docker Desktop chạy Linux containers trong backend Linux VM. Mức RAM/CPU mà VM được cấp là **một giới hạn phía ngoài**, bên cạnh cgroup limit của từng container. Vì thế:

- `MEM USAGE / LIMIT` của container không phải luôn là cùng khái niệm với RAM đang hiển thị trong Task Manager/Activity Monitor.
- Host có thể bị tải bởi VM, hypervisor, file sharing và các container khác dù lab chỉ giới hạn 256MiB.
- Các công cụ host không nhất thiết thấy trực tiếp cgroup paths/PID của Linux VM.
- Khi so sánh giữa các máy, ghi rõ Docker Desktop/backend mode, phiên bản, số CPU/RAM cấp cho VM và platform container.

### 17.2. Rootless Docker

Rootless Docker phụ thuộc cgroup delegation và systemd/user services để có thể enforce CPU/memory/PIDs đúng cách. Trên một số host, khả năng áp giới hạn có thể bị thiếu hoặc bị từ chối. Kiểm tra `docker info`, `docker inspect` và file cgroup, không giả định cấu hình đã áp chỉ vì Compose nhận YAML.

### 17.3. Parent cgroup và orchestrator

Nếu Docker chạy dưới systemd slice có quota hoặc trong một VM/CI runner bị giới hạn, container có thể chịu **trần nhỏ hơn** giới hạn do bạn đặt. Kubernetes/Swarm có cơ chế resource reservation/scheduling riêng. Do đó khi CPU % không đạt mức kỳ vọng, ngoài container quota còn phải xem **parent cgroup, host load và platform policy**.

### 17.4. Các chỉ số có thể không có trên Windows

Lệnh `docker stats` trên Windows daemon có cột và cách accounting khác Linux. Các placeholder `.MemPerc` và `.PIDs` không được Docker CLI hỗ trợ như trên Linux; tránh dùng định dạng template Linux rồi kết luận container Windows “thiếu memory/PID”.

## 18. Quy trình chẩn đoán khi stats không khớp cấu hình

Giả sử bạn thấy `CPU 8%` dù đã khai báo `cpus: 0.50`. Hãy kiểm tra:

1. **Đúng container chưa?** `docker compose ps -q probe`; sau recreate ID có thể đổi.
2. **Đúng daemon/context chưa?** `docker context show`, Docker Desktop/remote engine?
3. **Compose YAML hiện tại là gì?** `docker compose config`; có override `-f`, profile hay env interpolation không?
4. **Limit đã áp trong HostConfig chưa?** `docker inspect` các trường `Memory`, `NanoCpus`, `PidsLimit`.
5. **Cgroup có enforce đúng không?** `cpu.max`, `memory.max`, `pids.max` và parent limits.
6. **Workload tạo đủ tải chưa?** Xem log, threads/process state, có đang đợi I/O không?
7. **Có throttling không?** `cpu.stat nr_throttled`/`throttled_usec` có tăng giữa hai thời điểm?
8. **Có memory pressure không?** `memory.events`, `memory.swap.current`, application heap/RSS.
9. **Cửa sổ thống kê có đại diện không?** Một `--no-stream` snapshot có thể bỏ qua spike.
10. **Ứng dụng có thực sự chậm/lỗi?** So latency, throughput, request errors, log và thời điểm.

### Bảng triệu chứng → bằng chứng → hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Kiểm tra | Phản ứng thích hợp |
| --- | --- | --- | --- |
| CPU % thấp hơn limit | Không đủ tải, blocked I/O, parent throttling | App metrics/logs, `cpu.stat` | Không tăng limit nếu workload nhàn rỗi |
| CPU % gần trần và latency cao | CPU quota chặn workload | `nr_throttled` tăng, request latency | Tối ưu code, điều chỉnh quota theo capacity |
| CPU % vượt 100% | Dùng nhiều logical CPUs | `HostConfig.NanoCpus`, CPU topology | Không coi đây là lỗi hiển thị mặc định |
| `--cpu-shares` thấp nhưng CPU vẫn cao | Shares không phải hard cap | Đối chiếu quota vs shares | Dùng quota nếu thật sự cần hard cap |
| MEM dùng ít hơn `mem_reservation` | Soft reservation không phải mục tiêu usage | `HostConfig.MemoryReservation` | Không coi là “thiếu memory được cấp” |
| `memory.current` lớn hơn CLI MEM USAGE | CLI trừ phần inactive file cache | `memory.stat inactive_file` | Hiểu cách tính trước khi báo lỗi |
| MEM chưa chạm 100% nhưng có OOM | Snapshot bỏ sót spike, kernel/cache accounting, OOM process | `memory.events`, Docker state, app logs | Theo dõi lịch sử và root cause |
| Container exit 137 | SIGKILL, có thể OOM hoặc nguyên nhân khác | `.State.OOMKilled`, events, logs | Không kết luận OOM từ 137 một mình |
| PIDS cao, `ps` chỉ thấy vài process | Ứng dụng có nhiều threads | `/proc/<pid>/status`, `pids.current` | Kiểm tra thread pools, không tăng limit mù quáng |
| Tạo thread/process lỗi `EAGAIN` | Chạm PIDs cap hoặc giới hạn hệ thống khác | `pids.events max`, ulimit, logs | Giảm số tasks hoặc thiết kế limit phù hợp |
| NET I/O tăng nhưng không thấy băng thông cao | Cột là bytes tích lũy | So delta/time với network tools | Dùng rate metrics riêng |
| BLOCK I/O thấp nhưng ứng dụng chậm | Latency I/O, cache, filesystem backend | Disk latency, `io.stat`, app traces | Phân tích storage thay vì chỉ tổng bytes |
| Compose đổi resource nhưng stats vẫn như cũ | Container chưa recreate/đang dùng config khác | `docker compose config`, container ID, inspect | Recreate đúng service có kiểm soát |
| Rootless/VM không áp như mong đợi | Thiếu controller/delegation/parent limit | Docker info, cgroup layout | Sửa runtime config bởi admin, không dùng privileged |
| Chỉ Windows thiếu MEM %/PIDS | Định dạng Linux không áp dụng | Docker daemon OS, stats docs | Sử dụng metric và field của Windows |

## 19. Giám sát dài hạn và chính sách chọn giới hạn

`docker stats` là công cụ **quan sát nhanh**, không phải hệ thống monitoring lịch sử đầy đủ. Một quy trình production nên ghi nhận:

- **CPU usage và throttling rate** theo thời gian, cùng latency/throughput của ứng dụng.
- **Memory working set/usage, cgroup events, OOM kills và swap** theo kernel/runtime tương ứng.
- **PIDs/tasks hiện tại, tốc độ tạo thread/process và failures** do task limit.
- **Disk I/O latency/throughput và network rates**, không chỉ cumulative counters.
- **Requested/applied limits** theo container/deployment revision.
- **Host/VM pressure và parent cgroup limit**, để phân biệt vấn đề của một container với host contention.

### Chọn CPU limit theo đo đạc, không theo một ảnh chụp

Nếu ứng dụng thường dùng 0.1 CPU nhưng có burst hợp lệ 1.0 CPU trong vài giây, đặt hard quota 0.1 CPU có thể làm tăng latency đáng kể dù CPU **trung bình ngày** thấp. Cần đo percentile của latency, workload peak, cpu throttling và mức cạnh tranh host trước khi chọn quota.

### Chọn memory limit theo peak và cấu trúc runtime

Java heap cap, Node.js V8 heap hoặc Python object heap **không đồng nhất tổng memory cgroup**. Memory còn có stacks, native libs, page cache và kernel accounting. Nếu set cgroup memory bằng đúng heap limit, ứng dụng có thể bị OOM vì phần memory ngoài heap.

Không dùng `--oom-kill-disable` như chiến lược vận hành mặc định. Hạn chế OOM kill trong container có thể chuyển rủi ro sang toàn host. Cần thiết kế memory budget, backpressure, load test và cơ chế phục hồi/healthcheck phù hợp.

### Thu thập bằng chứng trước và sau thay đổi

| Trước thay đổi | Sau thay đổi |
| --- | --- |
| Container ID/image digest/deployment revision | ID/revision mới, tránh ghép nhầm dữ liệu |
| Cấu hình CPU/RAM/PIDs/Swap | `docker inspect` và cgroup values thực tế |
| Cửa sổ CPU/MEM/PIDS, I/O và pressure events | Cửa sổ tương tự cùng tải nếu có thể |
| Latency/throughput/error rate | SLO, OOM count, throttling rate mới |
| Host/VM constraints | Xác nhận host topology/policy không đổi bất ngờ |

**Giới hạn tài nguyên là cơ chế bảo vệ và chia sẻ host, không thay thế việc tối ưu ứng dụng.** Một container bị throttling liên tục và không đạt SLO cần đánh giá lại workload, quota và capacity; không đơn thuần tìm cách “làm CPU % nhỏ hơn”.

## 20. Dọn tài nguyên lab có kiểm soát

Trong thư mục `ps009-resource-lab`, sau khi hoàn thành:

```bash
docker compose ps
docker compose down
```

Với Compose project của bài này, không có named volumes hay dữ liệu người dùng cần giữ. Lệnh `down` xóa containers/network của project; **không xóa source code trong thư mục lab**. Nếu bạn đã chạy lab OOM riêng, kiểm tra và xóa `ps009-oom` theo phần 15.

**Không chạy `docker system prune -a`, `docker volume prune` hay xóa image/container của project khác** trên daemon chia sẻ. Dọn đúng tên tài nguyên đã tạo, và nhớ rằng Docker image `ps009-resource-probe:dev` có thể còn trong local image store sau `down`.

## 21. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Một container có `--cpus=0.5` và `CPU 4%`. Có đủ bằng chứng để nói giới hạn CPU không được áp không? Cần thêm gì?

**Câu 2.** Tại sao `--cpus=2` không đồng nghĩa Docker stats phải dưới 100%?

**Câu 3.** Phân biệt CPU quota và CPU shares khi host còn nhiều CPU rảnh.

**Câu 4.** `HostConfig.NanoCpus=500000000` nghĩa là gì? Với cgroup v2, giá trị `cpu.max` nào có thể tương ứng?

**Câu 5.** Một container có `mem_limit: 256m` và `mem_reservation: 128m`. Hai giá trị khác nhau thế nào và mẫu số của `MEM %` thường là gì?

**Câu 6.** Vì sao `memory.current` có thể cao hơn `MEM USAGE` của Docker CLI trên Linux?

**Câu 7.** Cột `PIDS` là 12 nhưng `ps` chỉ thấy ba processes. Điều gì có thể giải thích?

**Câu 8.** Đã thấy `CPU 49%` ở container giới hạn 0.5 CPU. Có thể kết luận rằng ứng dụng đang bị throttling không? Cần đọc counter nào?

**Câu 9.** Cột `NET I/O 150MB / 80MB` có nghĩa đang truyền 150MB/s không? Làm sao đo rate?

**Câu 10.** Container exit 137. Vì sao phải xem `State.OOMKilled` và những bằng chứng khác?

**Câu 11.** `--memory=256m --memory-swap=384m` cho phép memory và swap thế nào khi host có swap support?

**Câu 12.** Vì sao đặt memory limit bằng đúng max heap của JVM có thể gây OOM?

**Câu 13.** Bạn chạy `docker update --cpus=0.25` nhưng Compose vẫn ghi `cpus: 0.50`. Khi recreate, điều gì có thể xảy ra?

**Câu 14.** Docker stats trên Windows container không hiện `PIDS`. Có nên kết luận PIDs limit bị bỏ qua không?

**Câu 15.** Vì sao `docker stats --no-stream` không thể chứng minh ứng dụng không có spike memory giữa các lần quan sát?

**Câu 16.** Cùng một limit trong Docker inspect nhưng `cpu.max` bên trong container không giống kỳ vọng. Bạn cần kiểm tra thêm những điều kiện nào?

**Câu 17.** Lệnh nào dùng để kiểm tra tổng số threads Python từ `/proc`? Điều gì khác PID của tiến trình chính?

**Câu 18.** Làm sao phân biệt app bị giới hạn CPU bởi Docker quota và app đang chờ I/O?

**Câu 19.** So sánh `BLOCK I/O` với giới hạn `--device-read-bps`: chúng có cùng ý nghĩa không?

**Câu 20.** Trước khi tăng memory/CPU limit production, bạn cần lưu những chứng cứ nào để đánh giá hiệu quả sau thay đổi?

### Gợi ý đáp án

1. **Không.** CPU thấp có thể do workload ít tải; kiểm tra `HostConfig.NanoCpus`, `cpu.max`, `cpu.stat` và tải ứng dụng.
2. 100% thường tương đương một logical CPU; nhiều core/threads có thể đưa số đo trên 100%.
3. CPU quota là trần theo kỳ; shares chỉ phân chia tương đối khi có contention, không giới hạn tối đa cố định.
4. `0.5` CPU. Với period 100.000µs, `cpu.max` có thể là `50000 100000`.
5. `256m` là hard memory limit, `128m` là soft reservation; `MEM %` thường dùng CLI usage chia **memory limit**.
6. Docker CLI Linux trừ một phần inactive file cache từ tổng usage; cgroup `memory.current` chưa trừ theo cách này.
7. PIDS tính cả **kernel threads**, không chỉ số process được trình xem mặc định liệt kê.
8. Chưa. Cần đọc chênh lệch `cpu.stat nr_throttled`/`throttled_usec` giữa các thời điểm và latency.
9. Không, đó là byte counters tích lũy. Rate gần đúng = chênh lệch bytes / chênh lệch thời gian.
10. 137 là SIGKILL, không riêng OOM; `OOMKilled`, cgroup `memory.events`, kernel/app logs giúp phân loại.
11. Memory hard cap 256MiB, tổng memory+swap tối đa 384MiB, suy ra tối đa 128MiB swap do cấu hình này.
12. JVM còn native memory, stacks, metaspace, page cache/kernel accounting ngoài heap.
13. Compose recreate container từ YAML, có thể trả quota về `0.50`; `docker update` không sửa file nguồn cấu hình.
14. Không. Windows có bộ metric/controller khác; kiểm tra tài liệu và runtime Windows tương ứng.
15. Snapshot chỉ phản ánh thời điểm lấy mẫu, không giữ lịch sử peak.
16. Cgroup version/mount layout, parent limits, rootless delegation, Docker Desktop VM, orchestrator policy, container ID đúng.
17. `grep "^Threads:" /proc/1/status` khi PID 1 đúng là Python server; số threads thuộc process, không phải số process.
18. Kiểm tra `cpu.stat` throttling rate, CPU usage cùng app latency, I/O wait và instrumentation runtime.
19. Không. BLOCK I/O là số bytes đã được tính; `device-read-bps` là giới hạn rate trên thiết bị.
20. Container/deployment ID, cấu hình requested/applied, CPU/MEM/PIDs, pressure/OOM/throttling counters, latency/throughput/SLO và host capacity.

## Tài liệu tham khảo chính thức

- [Docker Docs — docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): các cột CPU/MEM/PIDS/NET I/O/BLOCK I/O, `--no-stream` và khác biệt CLI memory cache.
- [Docker Docs — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): giới hạn CPU, RAM, swap, CPU shares và cpuset.
- [Docker Docs — Runtime metrics](https://docs.docker.com/engine/containers/runmetrics/): số đo container và cgroup counters.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): `cpus`, `mem_limit`, `mem_reservation`, `pids_limit` và `memswap_limit`.
- [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/): `deploy.resources.limits` và `reservations` khi nền tảng hỗ trợ.
- [Docker Docs — docker compose stats](https://docs.docker.com/reference/cli/docker/compose/stats/): stats theo service/project.
- [Docker Docs — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): đọc `HostConfig` và `State`.
- [Docker Docs — docker container update](https://docs.docker.com/reference/cli/docker/container/update/): thay đổi một số hạn mức khi container đang chạy.
- [Docker Docs — Docker Engine API container stats](https://docs.docker.com/reference/api/engine/version/v1.53/): dữ liệu thô và công thức CPU/memory.
- [Linux kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `cpu.max`, `memory.max`, `memory.events` và `pids.max`.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): giới hạn quyền và những yêu cầu cgroup delegation.

**Điểm cần nhớ:** `docker stats` trả lời **container đang dùng bao nhiêu**, không đủ để khẳng định **đang bị giới hạn như thế nào**. Đối chiếu **Compose/`docker run` → `docker inspect` → cgroups → `docker stats`/event counters → tác động ứng dụng**. CPU quota, memory hard limit, soft reservation và PID cap có ý nghĩa khác nhau; phân biệt số đo tức thời với bộ đếm tích lũy, nhất là khi gặp **throttling**, **OOM** hoặc container vừa được recreate.

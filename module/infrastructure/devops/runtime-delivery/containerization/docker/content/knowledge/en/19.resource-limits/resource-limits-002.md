# Giới hạn bộ nhớ và nhận diện tình huống OOM

Một container xử lý ảnh có thể chạy ổn trong môi trường phát triển nhưng bị kết thúc đột ngột khi triển khai. Docker báo `Exited (137)`; ứng dụng chỉ ghi được một nửa log và không kịp trả phản hồi. Có thể tiến trình đã bị Linux **Out Of Memory (OOM) killer** kết thúc do vượt giới hạn bộ nhớ, nhưng cũng có thể nó bị gửi `SIGKILL` vì lý do khác. Nếu chỉ tăng `--memory` hoặc bật `restart: always` mà không tìm nguyên nhân, sự cố có thể lặp lại và gây mất tính sẵn sàng.

Bài học thuộc chương **Giới hạn tài nguyên** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Kiến thức về memory limits và OOM kết nối Docker Engine, container lifecycle, Dockerfile, BuildKit, Compose, Linux cgroups, volume và networking với năng lực tối ưu tài nguyên, bảo mật tính sẵn sàng và điều tra lỗi vận hành. Mục tiêu là hiểu **bộ nhớ nào được tính**, cấu hình được mức giới hạn hợp lý và **thu thập bằng chứng** trước khi kết luận một container đã bị OOM.

## 1. OOM là gì, và vì sao container cần giới hạn bộ nhớ?

**Out Of Memory (OOM)** là tình trạng hệ thống hoặc một nhóm tiến trình không thể đáp ứng nhu cầu cấp phát bộ nhớ trong các điều kiện ràng buộc hiện có. Trên Linux, kernel có thể kích hoạt cơ chế OOM và kết thúc một hay nhiều tiến trình để giải phóng tài nguyên.

Có hai phạm vi quan trọng:

- **OOM trong memory cgroup:** container hoặc nhóm tiến trình bị giới hạn bởi cgroup chạm giới hạn thực thi. Kernel có thể reclaim bộ nhớ rồi chọn tiến trình để kill nếu không thể đáp ứng thêm nhu cầu.
- **OOM ở cấp host:** toàn host thiếu bộ nhớ khả dụng; hệ thống có thể chọn tiến trình để kill. Container **không có memory limit** vẫn có thể góp phần gây cạn bộ nhớ host.

Docker thường dùng **Linux cgroups** để quản lý memory của container. Image không tự bảo đảm giới hạn RAM: cùng image có thể chạy với 64 MiB ở môi trường test, 512 MiB ở production hoặc không có giới hạn cụ thể tùy cách tạo container.

```mermaid
flowchart TD
    A["Ứng dụng cấp phát bộ nhớ"] --> B["Memory cgroup accounting"]
    B --> C{"Có áp lực hoặc chạm giới hạn?"}
    C -->|Không| D["Ứng dụng tiếp tục"]
    C -->|Có| E["Reclaim page cache / giảm sử dụng"]
    E --> F{"Còn có thể cấp phát?"}
    F -->|Có| D
    F -->|Không| G["Có thể phát sinh OOM event và kill process"]
    G --> H["Tiến trình chính thoát, container có thể dừng/restart"]
    H --> I["Inspect, events, cgroup metrics và logs"]
```

**Giới hạn bộ nhớ** giúp giảm nguy cơ một workload sử dụng vô hạn RAM, bảo vệ mức độ nhất định cho các workload khác và tạo cơ sở sizing. Nhưng hạn mức quá thấp dễ làm ứng dụng bị kill; hạn mức quá cao hoặc không có hạn mức có thể khiến host chịu memory pressure, swap thrashing hoặc host-level OOM.

### Phân biệt mục tiêu hiệu năng với mục tiêu an toàn

| Mục tiêu | Cơ chế liên quan | Điều chưa được đảm bảo |
| --- | --- | --- |
| Không dùng RAM vượt một ngưỡng cgroup | Hard memory limit | Ứng dụng không bị OOM |
| Ưu tiên reclaim dưới áp lực | Memory reservation/soft threshold | Chặn cứng ở mức reservation |
| Giảm sử dụng swap | Swap limit và policy swappiness | Hoàn toàn không có I/O hoặc latency |
| Ổn định khi memory pressure | Capacity planning, retries, backpressure | Chỉ một cờ Docker là đủ |
| Chẩn đoán đúng nguyên nhân chết tiến trình | OOM state/events, cgroup counters, metrics | Exit code 137 là chứng cứ duy nhất |

## 2. Bộ nhớ container thực sự bao gồm những gì?

Cần tránh đồng nhất “memory của container” với dung lượng heap của ứng dụng.

Những nguồn tiêu thụ đáng chú ý:

1. **Anonymous memory:** heap, stack và dữ liệu được tiến trình cấp phát (Python objects, JVM heap, Go heap, native malloc).
2. **File-backed page cache:** trang dữ liệu file do kernel giữ lại để tăng tốc I/O; một phần có thể reclaim khi cần.
3. **Tmpfs và shared memory:** dữ liệu trong một số mount như `/dev/shm` hoặc `--tmpfs` có thể được tính vào sử dụng memory cgroup.
4. **Kernel memory được hạch toán:** socket buffers, page tables và các cấu trúc kernel khác trong những phiên bản/cấu hình cgroup hiện đại.
5. **Các tiến trình phụ:** worker subprocess, side process hoặc nhiều tiến trình cùng thuộc cgroup/container.

Ví dụ dịch vụ có JVM heap 256 MiB chưa chắc chỉ dùng 256 MiB. Nó còn dùng thread stacks, code cache, metaspace, direct buffers, native libraries và dữ liệu kernel/cache. Tương tự, giới hạn V8 heap của Node.js **không** tương đương toàn bộ RSS của container.

| Chỉ số | Ý nghĩa thường gặp | Hạn chế |
| --- | --- | --- |
| **RSS** | Các trang bộ nhớ thực đang resident của tiến trình | Không tự cộng đúng phần chia sẻ và mọi chi phí kernel |
| **Heap used** | Bộ nhớ mà runtime quản lý trong một heap | Không bao gồm toàn bộ native allocations |
| **Cgroup memory usage** | Bộ nhớ được kernel hạch toán cho nhóm tiến trình | Có thể gồm cache và kernel memory, tùy phiên bản |
| **Working set ước lượng** | Mức sử dụng sau khi trừ một số file cache có thể reclaim | Không phải một số bất biến hoặc bằng chính xác RSS |
| **Swap usage** | Một phần dữ liệu đã được đẩy sang swap | Phụ thuộc host và cgroup policy |
| **OOM kill count** | Số sự kiện kill do OOM theo phạm vi cgroup | Cần xác định cgroup nào và thời điểm đo |

Khi làm capacity planning, hãy đo nhiều chỉ số cùng lúc và ghi rõ cách đo, thay vì suy ra memory từ kích thước Docker image hay một snapshot `ps` duy nhất.

## 3. Memory hard limit qua `docker run --memory`

Cấu hình cơ bản:

```bash
docker run --rm \
  --memory=256m \
  alpine:3.21 \
  sh -c 'echo "memory-limited container"'
```

`--memory` (viết ngắn `-m`) đặt giới hạn bộ nhớ cứng mà Docker yêu cầu runtime/kernel thực thi cho container.

Các đơn vị CLI thường gồm `b`, `k`, `m`, `g` tùy cờ và phiên bản Docker. Ví dụ `256m` là 256 MiB theo cách biểu diễn kích thước thường dùng của Docker; giá trị hiển thị ở cgroup sẽ ở dạng byte.

```bash
docker run --rm -m 512m alpine:3.21 true
```

Với Linux cgroups được cấu hình và hỗ trợ, khi nhu cầu memory không được đáp ứng trong giới hạn này, tiến trình có thể bị OOM kill.

**Không có hard limit** không có nghĩa container được bảo đảm dùng bao nhiêu RAM cũng được: nó vẫn phụ thuộc dung lượng host, hypervisor/VM, chính sách kernel và workloads cạnh tranh.

### Quan sát cấu hình được Engine lưu

Với container còn tồn tại:

```bash
docker container inspect --format \
  'memory={{.HostConfig.Memory}} reservation={{.HostConfig.MemoryReservation}} swap={{.HostConfig.MemorySwap}}' \
  CONTAINER_NAME
```

Thay `CONTAINER_NAME` bằng tên/ID thực. Các trường thường được báo bằng byte. Một giá trị `0` ở phần cờ có thể biểu thị **không được cấu hình** theo ý nghĩa tương ứng, không thể tự suy luận bộ nhớ host thật sự vô hạn.

Không nhầm `.HostConfig.Memory` với một chỉ số **memory đang sử dụng**: đây là **cấu hình**. Khi cần usage hiện thời, dùng `docker stats` và telemetry từ cgroup.

## 4. Giới hạn mềm: `--memory-reservation` không phải hard cap

Có thể cấu hình một ngưỡng reservation:

```bash
docker run --rm \
  --memory=512m \
  --memory-reservation=384m \
  alpine:3.21 \
  sh -c 'echo "reservation and limit configured"'
```

Khái niệm:

- `--memory=512m` là giới hạn cứng.
- `--memory-reservation=384m` là ngưỡng mềm/ưu tiên quản lý bộ nhớ dưới áp lực theo cơ chế của kernel/cgroup.
- Khi không có áp lực memory, container **có thể dùng trên reservation**.
- Reservation không phải cam kết rằng Docker đã “cấp sẵn” 384 MiB RAM vật lý riêng cho container.
- Trong các cấu hình thông dụng, reservation thấp hơn hard memory limit; khi dùng cả hai cần xem hợp lệ và hiệu quả của phiên bản Docker/Kernel.

Ở cgroup v2, cơ chế như `memory.low` liên quan tới ưu tiên bảo vệ khỏi reclaim; cgroup v1 có cách thực thi khác. Không suy luận rằng mọi nền tảng Docker đều ánh xạ reservation sang một hành vi giống hệt hoặc hard-fail ngay khi vượt mức reservation.

| Tình huống | Điều kỳ vọng |
| --- | --- |
| Usage dưới reservation | Chưa chạm ngưỡng mềm |
| Usage vượt reservation nhưng dưới hard limit | Có thể tiếp tục, nhất là khi host còn dư bộ nhớ |
| Hệ thống chịu memory pressure | Kernel có thể reclaim/ưu tiên khác nhau dựa vào cgroup policy |
| Usage chạm hard limit và không reclaim đủ | Có nguy cơ OOM kill |

**Thực hành tốt:** cấu hình reservation và limit dựa trên telemetry tải thực, peak usage và chính sách chia sẻ host; không chọn reservation bằng một tỉ lệ tùy tiện rồi xem như SLA.

## 5. Swap: hiểu `--memory-swap` trước khi sử dụng

`--memory-swap` thường được hiểu sai là lượng swap riêng được cấp cho container. Trong Docker CLI trên Linux, khi dùng cùng `--memory`, giá trị này chủ yếu biểu thị **tổng ngưỡng memory + swap** được phép theo chính sách Docker, không phải chỉ lượng swap.

Ví dụ:

```bash
docker run --rm \
  --memory=256m \
  --memory-swap=256m \
  alpine:3.21 \
  true
```

Trong môi trường hỗ trợ kiểm soát swap, cấu hình trên yêu cầu **không cấp thêm dung lượng swap ngoài phần memory 256 MiB**. Nó hữu ích khi cần bài lab tái hiện OOM rõ ràng; tuy nhiên không tự ngăn mọi loại swap/host memory effect ở mọi nền tảng.

### Những trường hợp thường gặp

| `--memory` | `--memory-swap` | Ý nghĩa thông dụng |
| --- | --- | --- |
| `256m` | `256m` | Tổng memory + swap bằng 256 MiB; về cơ bản không có quota swap cộng thêm |
| `256m` | `512m` | Có thể dùng 256 MiB memory và tối đa khoảng 256 MiB swap thêm nếu host hỗ trợ |
| `256m` | `-1` | Cho phép swap không giới hạn bởi riêng cờ này, nhưng vẫn chịu giới hạn/thực tế host |
| `256m` | Không đặt hoặc đặt `0` theo semantics Docker | Trong cấu hình thông dụng có thể cho total memory + swap gấp đôi memory khi swap sẵn có |
| Không đặt | Có đặt memory-swap | Không phải cấu hình hợp lệ/ý nghĩa riêng độc lập theo mô hình Docker thường dùng |

**Giới hạn thực tế quan trọng:**

- Host/VM có thể **không có swap** dù Docker cấu hình cho phép.
- Docker Desktop, Linux rootless, phiên bản kernel và cgroup v1/v2 có thể ảnh hưởng khả năng áp dụng/quan sát swap limit.
- Swap có thể làm giảm đột biến OOM nhưng gây **latency rất cao** hoặc thrashing, nhất là với database/latency-sensitive services.
- Đừng dùng swap như cách thay thế sizing và giới hạn memory hợp lý.

### Trên cgroup v2, các file không dùng cùng đơn vị ngữ nghĩa

Ở cgroup v2, `memory.max` biểu diễn ngưỡng hard của memory theo cơ chế cgroup, còn `memory.swap.max` biểu diễn **phần swap** mà nhóm được phép dùng, không phải tổng memory + swap như cách đọc cờ Docker `--memory-swap`.

Ví dụ Docker CLI `--memory=256m --memory-swap=512m` không đồng nghĩa `memory.swap.max=512 MiB`; trong cấu hình ánh xạ thông dụng phần swap riêng là khoảng **256 MiB**. Hãy đối chiếu cấu hình, kernel metrics và hành vi thực tế, không so sánh trực tiếp số ở hai giao diện rồi kết luận lỗi.

## 6. Swappiness và hành vi khi thiếu bộ nhớ

Docker có tùy chọn `--memory-swappiness` trên những nền tảng hỗ trợ:

```bash
docker run --rm \
  --memory=256m \
  --memory-swappiness=0 \
  alpine:3.21 true
```

Giá trị swappiness (theo giao diện Docker truyền thống) ảnh hưởng xu hướng swap anonymous memory trong cơ chế được hỗ trợ; **không phải** hard memory cap và không bảo đảm ngăn mọi hoạt động swap của host.

Những quyết định nên dựa trên workload:

- API tương tác và database có yêu cầu latency cao có thể chịu ảnh hưởng nặng từ swap.
- Batch jobs có thể chấp nhận trade-off memory/swap khác nếu tổng thời gian xử lý vẫn đạt.
- Một container không thể tăng RAM vật lý hoặc swap host bằng cách thay cờ đơn giản.
- Trên cgroup v2, không nên giả định mọi kernel hỗ trợ y nguyên hành vi swappiness kiểu cgroup v1; kiểm tra Engine và kernel thực tế.

Không áp dụng các lệnh thay đổi kernel swappiness/host sysctl trên máy chia sẻ chỉ để làm một bài tập, vì điều đó tác động tới workload khác.

## 7. Nhận diện OOM: exit code 137 là dấu hiệu, không phải phán quyết

Trên Linux, khi một tiến trình bị kết thúc bằng `SIGKILL` (signal 9), Docker thường báo exit code **137** theo quy ước `128 + 9`.

Nhưng `SIGKILL` có nhiều nguyên nhân:

- Kernel OOM killer kết thúc tiến trình vì cgroup/host thiếu bộ nhớ.
- Người vận hành gọi `docker kill --signal=KILL CONTAINER`.
- Một cơ chế quản lý ngoài Docker chủ động gửi kill signal.
- Container không dừng đúng hạn sau yêu cầu stop, nên bị gửi SIGKILL theo chính sách timeout.

**Vì vậy `ExitCode=137` một mình không chứng minh OOM.**

### Quan sát các trường trạng thái Docker

```bash
docker container inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' \
  CONTAINER_NAME
```

Diễn giải:

| Bằng chứng | Gợi ý | Giới hạn |
| --- | --- | --- |
| `ExitCode=137` | Tiến trình chính bị SIGKILL trong mô hình Linux thường gặp | Có thể không do OOM |
| `State.OOMKilled=true` | Docker ghi nhận container bị OOM kill | Cần đối chiếu phiên bản, event, thời điểm và restart |
| Docker event `oom` | Có sự kiện OOM được Engine ghi nhận | Chỉ phản ánh thời điểm đang được quan sát và log/event retention |
| cgroup `oom_kill` tăng | Kernel ghi nhận OOM kill trong cgroup | Phải đọc đúng cgroup; process con hay restart có thể gây nhầm |
| Host kernel OOM log | Có bằng chứng cấp kernel về quyết định OOM | Cần quyền host, nguồn log và thời điểm chính xác |
| `docker stats` usage cao | Memory pressure có thể tăng | Một snapshot không chứng minh OOM |

`State.OOMKilled` là dấu hiệu có giá trị nhưng **không nên dùng một trường duy nhất** trong các hệ thống có restart policy, container thay mới hoặc OOM host. Mỗi lần container restart có thể thay đổi trạng thái đang quan sát; cần lấy event/log cùng thời điểm và container ID chính xác.

### Xem sự kiện OOM theo thời gian

Từ terminal giám sát **trước khi tái hiện lỗi**:

```bash
docker events \
  --filter type=container \
  --filter event=oom \
  --filter container=CONTAINER_NAME
```

Lệnh dạng streaming; kết thúc bằng Ctrl+C sau khi quan sát. Bộ lọc/định dạng event phụ thuộc Engine. **Không mặc định `docker events` chạy sau sự cố sẽ luôn tìm lại được toàn bộ lịch sử**: Docker events có phạm vi lịch sử giới hạn và không thay thế một hệ thống monitoring tập trung.

### Khi nào `OOMKilled=false` vẫn có vấn đề memory?

Tiến trình có thể thoát do:

- Ngôn ngữ/runtime tự phát hiện lỗi cấp phát và báo `MemoryError` / `OutOfMemoryError`.
- Application hoặc supervisor tự dừng khi memory đạt ngưỡng.
- Host OOM liên quan tới tiến trình khác hoặc container khác.
- Cgroup ghi nhận áp lực/reclaim nhưng chưa kill.
- Container bị restart/recreate làm mất mối liên hệ giữa trạng thái hiện tại và sự cố cũ.

Đừng chẩn đoán máy móc “false nghĩa là không liên quan memory”. Hãy kiểm tra app logs, events và metrics theo thời gian.

## 8. Quan sát memory usage qua `docker stats`

Lệnh nhanh:

```bash
docker stats
```

Quan sát một container:

```bash
docker stats --no-stream CONTAINER_NAME
```

Có thể xem `MEM USAGE / LIMIT`, `MEM %`, CPU, network I/O, block I/O và số tiến trình được Docker báo cáo. Dùng `--no-stream` để lấy snapshot, hoặc để streaming trong quá trình thực nghiệm.

**Chú ý cách tính của Docker CLI:** trên Linux, giá trị memory usage hiển thị ở CLI thường xử lý một phần cache (chẳng hạn trừ `inactive_file` theo cgroup v2 hoặc trường tương đương ở v1), trong khi Engine API/cgroup counters có thể báo số khác. Do đó:

- `docker stats` là một góc nhìn vận hành, **không nhất thiết bằng `memory.current`**.
- Mức usage thấp hơn hard limit trong snapshot không bác bỏ một OOM ngắn xảy ra giữa các lần lấy mẫu.
- Page cache có thể được reclaim, nhưng không có nghĩa toàn bộ cache luôn reclaim được ngay và miễn phí.
- `MEM %` không chứng minh runtime heap memory, và cũng không đo chất lượng garbage collection.

### Đọc giới hạn thực sự từ Docker inspect

```bash
docker container inspect --format \
  'memory_bytes={{.HostConfig.Memory}} memory_swap_bytes={{.HostConfig.MemorySwap}}' \
  CONTAINER_NAME
```

Kết hợp số đã cấu hình và số usage thực. Nếu thấy hạn mức trong inspect nhưng ứng dụng vẫn có vẻ không bị giới hạn, kiểm tra Docker Engine/platform và cgroups; **đừng chỉ dựa vào cấu hình khai báo**.

## 9. Cgroup v1 và v2: lấy bằng chứng phía kernel

Nhiều Linux hiện đại dùng **cgroup v2**, trong khi một số hệ thống cũ hoặc cấu hình đặc thù dùng **cgroup v1**. Tên file và semantics khác nhau.

### cgroup v2

Các file thường gặp tại cgroup của container:

```text
memory.current
memory.max
memory.swap.current
memory.swap.max
memory.events
memory.stat
memory.pressure
```

Đọc từ bên trong một container **đang chạy** nếu filesystem cgroup được mount và file có mặt:

```bash
docker exec CONTAINER_NAME sh -c \
  'for f in memory.current memory.max memory.swap.current memory.swap.max memory.events; do
     p="/sys/fs/cgroup/$f"
     if [ -r "$p" ]; then echo "=== $f"; cat "$p"; fi
   done'
```

Lệnh minh họa cho Linux container có shell. `scratch`/distroless có thể không có `sh`; có thể cần lấy metrics từ host, monitoring agent hoặc debug container được cấp quyền theo chính sách.

Ví dụ `memory.events` có các bộ đếm (tùy kernel):

```text
low 0
high 0
max 7
oom 2
oom_kill 1
oom_group_kill 0
```

Ý nghĩa khái quát:

- `max`: số lần nhóm đạt giới hạn và kernel phải xử lý trong đường cấp phát.
- `oom`: số lần có tình huống OOM cgroup, không phải lúc nào cũng có kill.
- `oom_kill`: số lần tiến trình bị OOM killer kết thúc trong phạm vi sự kiện liên quan.
- `oom_group_kill`: xuất hiện khi kernel/cgroup hỗ trợ group OOM kill.
- `low`/`high`: liên quan tới việc reclaim hoặc vượt ngưỡng memory protection/throttling, không tự đồng nghĩa OOM kill.

**Không dùng số `oom_kill 1` không có baseline để suy ra sự kiện vừa xảy ra.** Đo chênh lệch theo thời gian trong đúng cgroup, liên hệ container ID và logs. Khi container bị xóa, cgroup có thể bị giải phóng, nên việc đo cần thực hiện trước hoặc qua hệ thống metrics thu thập liên tục.

### cgroup v1

Một số file thường dùng:

```text
memory.usage_in_bytes
memory.limit_in_bytes
memory.failcnt
memory.oom_control
memory.stat
```

Đường dẫn trong container có thể khác với v2, chẳng hạn nằm dưới `/sys/fs/cgroup/memory/`. `memory.failcnt` **không phải** luôn là số OOM kills; nó liên quan đến số lần chạm giới hạn theo cơ chế cgroup v1.

### `free` hoặc `/proc/meminfo` có thể gây hiểu nhầm

Trong container, công cụ `free -m` hoặc `/proc/meminfo` có thể hiển thị thông tin **host/VM** chứ không trực tiếp phản ánh hard limit của cgroup. Do đó, không nên thấy “MemTotal vài GiB” rồi kết luận container không có limit 256 MiB.

Một số runtime/library có cơ chế đọc cgroup-aware limits; hãy xác minh hành vi theo version thực.

## 10. Bài thực hành A: chủ động tái hiện container OOM trong giới hạn nhỏ

Bài này tạo một ứng dụng Python cấp phát memory theo từng bước để nhận diện dấu hiệu cgroup OOM. **Chỉ chạy trên Docker Engine thử nghiệm**, không chạy trên host production dùng chung. Hard limit 64 MiB giúp giảm phạm vi ảnh hưởng, nhưng hành vi thực vẫn phụ thuộc Docker Engine, kernel/cgroup và swap support.

### Điều kiện

- Docker Engine/Docker Desktop chạy Linux containers và có thể pull `python:3.12-slim`.
- Docker CLI có quyền build/run/inspect.
- Tạo thư mục riêng `memory-lab/`. Không dùng tên container `memory-lab-oom` nếu tên đó đã thuộc workload khác.
- Không đặt volume chứa dữ liệu quan trọng vào thí nghiệm.

### Bước 1 — Tạo `allocate.py`

```python
import os
import sys
import time

mode = os.environ.get("TEST_MODE", "cgroup")

if mode == "application":
    # Bài tập này dành cho Linux: giới hạn virtual address space
    # tại process level, KHÔNG phải giới hạn cgroup của Docker.
    import resource

    limit = 64 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    print("Trying an allocation larger than RLIMIT_AS", flush=True)
    try:
        chunk = bytearray(128 * 1024 * 1024)
        print("Unexpected allocation success", len(chunk), flush=True)
        sys.exit(1)
    except MemoryError:
        print("APPLICATION_MEMORY_ERROR (caught by Python)", flush=True)
        sys.exit(12)

print("Cgroup allocation test starting", flush=True)
chunks = []
for number in range(1, 33):
    chunk = bytearray(8 * 1024 * 1024)

    # Chạm vào các trang để tránh chỉ reserve virtual address space.
    for index in range(0, len(chunk), 4096):
        chunk[index] = 1

    chunks.append(chunk)
    print(f"allocated_mib={number * 8}", flush=True)
    time.sleep(0.3)

print("Completed without a kernel OOM kill", flush=True)
```

Đoạn code giới hạn tối đa 256 MiB dữ liệu Python được cấp phát qua vòng lặp, nhưng bài thử với Docker memory limit 64 MiB dự kiến bị OOM trước mức đó khi kernel thực thi limit. **Không có gì bảo đảm luôn OOM ở cùng `allocated_mib`**: Python runtime, shared libraries, page cache và hạch toán cgroup cũng dùng memory.

Nhánh `TEST_MODE=application` cố ý dùng giới hạn **virtual address space** cho chính process và bắt `MemoryError`; nhánh này giúp phân biệt lỗi memory ở tầng ứng dụng với kernel OOM kill.

### Bước 2 — Tạo `Dockerfile`

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY allocate.py ./allocate.py

ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-u", "/app/allocate.py"]
```

Tạo `.dockerignore`:

```dockerignore
.git
.venv
__pycache__
*.pyc
.env
.env.*
*.log
```

Build image bài tập:

```bash
docker build --pull -t memory-lab:demo .
```

Tham số `--pull` yêu cầu builder kiểm tra base mới theo tag, nhưng không phải chính sách patch đầy đủ. Nếu muốn thử nghiệm tái lập nghiêm túc, pin base digest được xác minh.

### Bước 3 — Tạo container có hard limit

```bash
docker run -d \
  --name memory-lab-oom \
  --memory=64m \
  --memory-swap=64m \
  --restart=no \
  memory-lab:demo
```

Các điểm cần nhớ:

- `--memory=64m` yêu cầu hard limit 64 MiB.
- `--memory-swap=64m` yêu cầu không cấp thêm swap quota ngoài ngưỡng 64 MiB trong môi trường hỗ trợ.
- `--restart=no` tránh tự động khởi chạy lại, giúp inspect đúng sự cố.
- **Không dùng `--rm`**, vì ta cần giữ metadata container để điều tra sau khi tiến trình thoát.

Trước hoặc trong khi chạy có thể mở terminal thứ hai để quan sát:

```bash
docker stats memory-lab-oom
```

Một lần chạy có thể kết thúc rất nhanh. Nếu `docker stats` không kịp lấy mẫu, điều đó không phủ nhận OOM. Hệ thống production nên có metrics scraping liên tục để không bỏ lỡ các đỉnh ngắn.

### Bước 4 — Chờ kết thúc và đọc kết quả

```bash
docker wait memory-lab-oom
docker logs memory-lab-oom
```

Trong môi trường cgroup limit hoạt động, `docker wait` thường in:

```text
137
```

Và logs thường có các dòng gần thời điểm bị kill:

```text
Cgroup allocation test starting
allocated_mib=8
allocated_mib=16
...
```

Số dòng cuối cùng không cố định, vì tiến trình có thể bị kill trước khi flush được toàn bộ nội dung. `docker wait` trả mã thoát của container qua output, có thể dùng để phân loại nhưng phải đối chiếu trạng thái.

### Bước 5 — Đối chiếu OOMKilled và limit

```bash
docker container inspect --format \
  'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} memory={{.HostConfig.Memory}} swap={{.HostConfig.MemorySwap}}' \
  memory-lab-oom
```

Kết quả kỳ vọng trên Engine hỗ trợ:

```text
exit=137 oom=true memory=67108864 swap=67108864
```

Đây là **kết quả minh họa**, không phải cam kết trên mọi máy. Nếu `oom=false`, `exit` khác hoặc thí nghiệm hoàn tất, kiểm tra loại cgroup, môi trường rootless/Desktop, quyền và việc limit có được áp dụng hay không; không tự kết luận bài tập “phải” ra 137.

### Bước 6 — Thu thập bằng chứng trực tiếp khi cần

Để quan sát `docker events` ở lần thực hành tiếp theo, mở một terminal **trước khi chạy container**:

```bash
docker events \
  --filter type=container \
  --filter event=oom \
  --filter container=memory-lab-oom
```

Không bắt buộc phải lặp lại bài tập nếu môi trường chưa an toàn hoặc thiếu tài nguyên. Trên một hệ thống có monitoring, events/cgroup metrics được thu tự động là lựa chọn phù hợp hơn.

### Bước 7 — Dọn bài tập

Chỉ sau khi đã ghi lại logs/inspect:

```bash
docker rm memory-lab-oom
```

Không dùng `docker system prune -a` hay xóa cache/volumes của host dùng chung. Nếu muốn dọn image **riêng bài tập** sau khi không còn container tham chiếu:

```bash
docker image rm memory-lab:demo
```

## 11. Bài thực hành B: phân biệt Python `MemoryError` với Docker OOMKilled

Dùng cùng Dockerfile và `allocate.py` của bài trước. Nếu đã xóa image, build lại từ thư mục lab.

Lần này cấu hình Docker memory limit tương đối rộng, nhưng chương trình tự đặt **`RLIMIT_AS` 64 MiB** và thử cấp phát khối 128 MiB.

```bash
docker run --name memory-lab-app \
  --memory=512m \
  --memory-swap=512m \
  -e TEST_MODE=application \
  memory-lab:demo
```

Output mong đợi:

```text
Trying an allocation larger than RLIMIT_AS
APPLICATION_MEMORY_ERROR (caught by Python)
```

Kiểm tra trạng thái sau khi container kết thúc:

```bash
docker container inspect --format \
  'exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  memory-lab-app
```

Trong tình huống mong đợi:

```text
exit=12 oom=false
```

**Điểm cần học:** chương trình gặp lỗi cấp phát và tự trả exit code 12, nhưng **không có bằng chứng kernel OOM kill**. Nguyên nhân là process-level address-space limit chứ không phải hard limit 512 MiB của Docker.

`RLIMIT_AS` không tương đương container memory cgroup; một ứng dụng có thể báo `MemoryError`, `std::bad_alloc` hoặc Java `OutOfMemoryError` mà Docker không ghi `OOMKilled=true`. Ngược lại, kernel có thể kill tiến trình ngay lập tức khiến ứng dụng không kịp tạo stack trace.

Dọn container lab:

```bash
docker rm memory-lab-app
```

Trong các ngôn ngữ khác, thử nghiệm tương tự cần chọn công cụ theo runtime. Không cài đặt hoặc thay đổi ngưỡng JVM/Node.js của ứng dụng production chỉ để tái hiện một lỗi chưa được xác định.

## 12. Phân biệt OOM của container và lỗi bộ nhớ của runtime

### Java/JVM

Một Java process có thể báo:

```text
java.lang.OutOfMemoryError: Java heap space
```

khi heap vượt giới hạn của JVM, dù memory cgroup vẫn còn. Mặt khác, heap được cấu hình quá lớn so với memory limit Docker có thể khiến kernel kill JVM trước khi runtime kịp ghi thông báo rõ ràng.

Cần quan sát `-Xmx`, metaspace, native/direct memory, thread stacks, container-awareness của JVM và tổng bộ nhớ cgroup. Không đặt `-Xmx` bằng **100%** `--memory`: JVM vẫn cần overhead ngoài heap.

### Node.js

V8 có giới hạn heap riêng, có thể điều chỉnh một số trường hợp bằng `--max-old-space-size`. Khi V8 chạm giới hạn, process có thể tự abort với thông báo JavaScript heap out of memory. Nhưng Node.js còn native buffers, C++ add-ons và phần memory ngoài V8 heap. Docker OOM kill vẫn có thể xảy ra nếu tổng cgroup vượt hạn mức.

### Python

Python có thể phát sinh `MemoryError` khi allocation thất bại, nhưng Linux có thể overcommit và OOM killer kết thúc process sau khi trang nhớ được chạm thực sự. Các phần mở rộng C, NumPy-like buffers hoặc thư viện native có thể sử dụng memory khác với số liệu `tracemalloc` chỉ tính riêng đối tượng Python.

### Go

Go runtime quản lý heap và garbage collector; một giới hạn runtime như `GOMEMLIMIT` giúp định hướng quản lý memory, nhưng **không phải hard cgroup limit** và không bao gồm mọi memory mà kernel tính cho container. Các native/cgo allocations và các tình huống áp lực rất cao vẫn cần kiểm soát.

| Dấu hiệu | Có thể là | Bước xác minh |
| --- | --- | --- |
| Java `OutOfMemoryError` trong logs | JVM heap/metaspace/native memory limit | Đọc JVM options, metrics heap và Docker inspect |
| Node.js heap out of memory | V8 heap limit/runtime abort | Phân tích heap, native buffers và exit code |
| Python `MemoryError` | Process allocation thất bại | Xem traceback, RLIMIT, memory cgroup |
| Docker `oom=true`, exit 137 | Docker/kernel ghi nhận OOM kill | Events, cgroup `oom_kill`, resource usage |
| Exit 137, `oom=false` | SIGKILL ngoài OOM hoặc vấn đề ghi nhận trạng thái | Container events, host logs, orchestration |
| Memory usage tăng dài hạn | Leak, cache tăng, workload thay đổi hoặc traffic | Time-series, heap profiles, cache metrics |

## 13. Docker Compose: cấu hình memory cho service

Với Docker Compose triển khai trên Engine hỗ trợ memory resource limits, có thể đặt limit trong service configuration.

Ví dụ giả định image `example/worker:1.0` đã tồn tại:

```yaml
services:
  worker:
    image: example/worker:1.0
    mem_limit: 512m
    mem_reservation: 384m
    memswap_limit: 512m
    restart: "no"
```

Ý nghĩa:

- `mem_limit` biểu thị hard memory limit Docker Compose được yêu cầu áp dụng.
- `mem_reservation` thiết lập soft memory reservation.
- `memswap_limit` trong những phiên bản Compose hỗ trợ được dùng để kiểm soát tổng memory + swap theo semantics của Docker.
- `restart: "no"` phù hợp khi đang điều tra tình huống lỗi; production có thể dùng restart policy khác với healthcheck/alert.

**Lưu ý tương thích:** các tùy chọn Compose và cách ánh xạ xuống Docker Engine phụ thuộc Compose version, platform và loại runtime. Trước khi xem đây là cấu hình production hợp lệ, chạy:

```bash
docker compose config
```

Sau khi tạo service, xác minh limit thực:

```bash
docker compose up -d
docker compose ps
```

Và inspect một container thực tế được Compose tạo:

```bash
docker compose ps -q worker
```

```bash
docker container inspect --format \
  'memory={{.HostConfig.Memory}} reservation={{.HostConfig.MemoryReservation}} swap={{.HostConfig.MemorySwap}}' \
  CONTAINER_ID
```

Thay `CONTAINER_ID` bằng giá trị từ `docker compose ps -q worker`. Không dùng image giả định chưa tồn tại để khẳng định workflow hoạt động hoàn chỉnh.

### `deploy.resources` và ngữ cảnh triển khai

Compose specification còn có mô hình:

```yaml
services:
  worker:
    image: example/worker:1.0
    deploy:
      resources:
        limits:
          memory: 512M
        reservations:
          memory: 384M
```

Tuy nhiên hỗ trợ/thực thi `deploy` có lịch sử khác nhau giữa Docker Compose local, Docker Swarm và các phiên bản Engine/Compose. Không nên dựa vào việc YAML parse thành công như bằng chứng limit đã được áp dụng. Nếu đồng thời dùng `mem_limit` và `deploy.resources.limits.memory`, các giá trị phải nhất quán theo specification/implementation.

**Quy tắc:** phân biệt **cấu hình mong muốn** trong Compose file với **cấu hình đang thực thi** ở `docker inspect` và cgroup.

## 14. Docker Desktop, rootless và host-level limits

### Docker Desktop

Trên macOS/Windows, Linux containers thường chạy trong một môi trường Linux VM/WSL do Docker Desktop quản lý. Có thể tồn tại **ít nhất hai lớp giới hạn**:

1. Hạn mức RAM của Linux VM/WSL hoặc môi trường Docker Desktop.
2. Hạn mức cgroup của mỗi container.

Ví dụ VM được cấp ít RAM hơn tổng hạn mức của nhiều container, hệ thống vẫn có thể xảy ra memory pressure/OOM ở VM dù từng container riêng lẻ chưa chạm hard limit.

`docker stats` hiển thị số liệu theo container/Engine; việc đo RAM máy vật lý cần quan sát thêm hệ thống host, VM và thiết lập Docker Desktop. Không coi dashboard memory của Windows Task Manager/macOS Activity Monitor và `docker stats` là cùng một chỉ số.

### Rootless Docker

Một số cấu hình rootless Docker chỉ hỗ trợ memory controls đầy đủ khi có cgroup v2 và cơ chế cgroup delegation được cấu hình phù hợp. Với môi trường hạn chế, cờ resource limit có thể báo không hỗ trợ, bị bỏ qua hoặc không áp dụng như kỳ vọng.

Hãy kiểm tra:

```bash
docker info
docker version
docker container inspect CONTAINER_NAME
```

Và quan sát cgroup metrics nếu được phép. Không tự sửa cấu hình systemd/cgroup của một host chia sẻ khi chưa có quyền.

### Linux host

Nếu một host có nhiều container giới hạn mỗi container 512 MiB, tổng số limit không tự trở thành một lịch phân bổ RAM đảm bảo. Kernel còn cần memory cho host processes, filesystem cache và những thành phần khác. Khi tổng áp lực vượt RAM/swap thực tế, có thể xảy ra reclaim nặng, throttling hoặc host-level OOM.

Ngoài memory, container còn có giới hạn CPU/cgroup khác; **tăng CPU quota không trực tiếp tăng hard memory limit**. Một ứng dụng bị CPU throttling quá mức có thể tích tụ hàng đợi, giữ request lâu hơn và tăng memory pressure; vì vậy cần phân tích tương quan nhiều tài nguyên.

## 15. Vì sao không nên “tắt OOM killer” để sửa sự cố?

Docker có tùy chọn như `--oom-kill-disable` trong những cấu hình Linux hỗ trợ. Đây là cơ chế rủi ro nếu dùng không có thiết kế kỹ lưỡng: thay vì xử lý bài toán thiếu bộ nhớ, hệ thống có thể tiếp tục chịu áp lực nặng, tiến trình bị treo/không được lập lịch hiệu quả hoặc dẫn tới OOM ở phạm vi rộng hơn.

**Không dùng**:

```text
--oom-kill-disable
```

như cách mặc định ngăn mất dữ liệu hay tăng availability. Đặc biệt nguy hiểm nếu container không có hard memory limit, vì một workload có thể làm cạn tài nguyên host.

Các hướng xử lý đúng thường là:

- Điều tra vì sao memory tăng: leak, kích thước batch, caching, concurrency, traffic hoặc dependency.
- Giảm peak allocation và áp dụng backpressure, giới hạn queue/request.
- Tăng limit **có căn cứ**, dựa trên telemetry và capacity host.
- Cấu hình runtime heap/GC phù hợp memory cgroup.
- Tách batch jobs hoặc memory-heavy workloads, tránh noisy-neighbor.
- Dùng restart, healthchecks, graceful recovery và data consistency phù hợp.
- Kiểm thử ở tải thực tế trước khi phát hành.

**Restart policy không giải quyết memory leak.** Nếu ứng dụng khởi động lại và lặp lại chu kỳ tích lũy memory, hệ thống có thể rơi vào crash loop và làm giảm tính sẵn sàng.

## 16. OOM và dữ liệu: rủi ro khi tiến trình bị SIGKILL

Khi kernel OOM killer gửi SIGKILL:

- Ứng dụng **không có cơ hội bắt SIGKILL** và hoàn thành graceful shutdown theo cách thông thường.
- Các buffer chưa được flush hoặc transaction chưa commit có thể khiến trạng thái dữ liệu không như mong đợi.
- Container có restart policy có thể khởi động lại, nhưng không được tự suy luận dữ liệu trong writable layer hay volume luôn nhất quán.
- Dữ liệu ở volume sống qua container recreate theo thiết kế mount, nhưng **volume không tự bảo đảm transaction durability**.
- Nếu container được thay mới và dữ liệu chỉ lưu trong writable layer, dữ liệu đó có thể mất khi container cũ bị xóa.

Với database, ưu tiên hệ lưu trữ đã được cấu hình transaction/WAL, cơ chế backup nhất quán và kiểm thử crash recovery. Không đặt database production vào một container có memory limit quá thấp rồi tin rằng volume sẽ cứu được mọi giao dịch.

### Hạn chế tác động của OOM tới dịch vụ

| Rủi ro | Biện pháp |
| --- | --- |
| Tiến trình bị kill giữa request | Idempotency, retry có giới hạn, timeout và reconciliation |
| Task đang xử lý bị mất | Queue có acknowledgment/retry semantics và trạng thái bền vững |
| Tái khởi động liên tục | Backoff, circuit breaker, alert và root-cause analysis |
| Hỏng dữ liệu/corruption | Transactions, WAL, crash recovery và backup/restore drills |
| OOM trên toàn host | Capacity reservation, scheduling, per-service limits và monitoring |
| Dịch vụ hết memory do input bất thường | Giới hạn upload/request, validation và streaming |

Những kiểm soát này kết nối resource management với bảo mật tính sẵn sàng: một request lớn hoặc lạm dụng input có thể gây memory exhaustion và từ chối dịch vụ dù không cần khai thác quyền hệ điều hành.

## 17. Chẩn đoán từng bước khi container thoát bất thường

### Bước 1 — Xác định đúng container và thời điểm

```bash
docker context show
docker ps -a
```

Ghi lại container ID, image ID/digest, thời gian tạo, lần restart gần nhất và host Engine. Docker CLI có thể trỏ đến daemon từ xa; đọc log từ sai Engine dẫn tới kết luận sai.

### Bước 2 — Đọc trạng thái và logs

```bash
docker inspect --format \
  'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  CONTAINER_NAME

docker logs --timestamps --tail 200 CONTAINER_NAME
```

Phân biệt lỗi application, exit 137, SIGTERM, worker subprocess crash và Docker runtime error. Nếu có restart policy, trạng thái sau restart không thay được lịch sử event.

### Bước 3 — Xác nhận limits

```bash
docker inspect --format \
  'memory={{.HostConfig.Memory}} reservation={{.HostConfig.MemoryReservation}} swap={{.HostConfig.MemorySwap}}' \
  CONTAINER_NAME
```

Nếu memory limit `0`, kiểm tra host/VM/cgroup policies và orchestration settings thay vì mặc định giới hạn 256 MiB theo tài liệu triển khai.

### Bước 4 — Đọc usage trend và events

```bash
docker stats --no-stream CONTAINER_NAME
```

Nếu container đã dừng, lệnh không thể cung cấp một dòng usage hiện thời như khi đang chạy. Dùng hệ thống quan sát đã lưu memory time-series, OOM events, cgroup pressure và metrics host.

Với quyền vận hành được cho phép, có thể xem kernel logs trên host theo cơ chế tương ứng:

```bash
# Chạy trên đúng Linux host nếu có quyền và công cụ hỗ trợ:
journalctl -k
```

Không phải mọi Docker Desktop/rootless deployment đều cung cấp trực tiếp kernel logs qua shell của laptop. Không đọc log hệ thống không được cấp phép hoặc chạy các lệnh đặc quyền phá trạng thái để chẩn đoán.

### Bước 5 — Phân loại phạm vi

| Bằng chứng | Kết luận sơ bộ |
| --- | --- |
| `oom=true`, cgroup OOM event tăng cùng thời điểm | Khả năng cao memory cgroup OOM |
| Host kernel báo OOM và nhiều workload cùng bị ảnh hưởng | Cần điều tra host-level memory pressure |
| App ghi Java/Python/Node memory error, `oom=false` | Ưu tiên phân tích runtime-level memory limit |
| Exit 137, không có OOM evidence | Chưa đủ kết luận; kiểm tra kill/stop timeout/orchestrator |
| Memory tăng đều theo thời gian | Nghi leak hoặc cache/queue giữ dữ liệu; cần profile |
| Memory tăng đột biến khi một request lớn | Nghi batch allocation, payload hoặc concurrency peak |

### Bước 6 — Kiểm chứng cách sửa

Sau khi chọn hướng sửa, chạy test tải có kiểm soát với cùng image/runtime và resource limits. Kiểm tra peak usage, OOM counts, latency, throughput, error rate, restart count và dữ liệu sau crash.

Không coi việc container “chạy lại được sau khi tăng memory” là bằng chứng lỗi được xử lý triệt để; có thể chỉ trì hoãn lần OOM tiếp theo.

## 18. Những lỗi cấu hình và diễn giải thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `Exited (137)` được gắn nhãn OOM ngay | 137 là kết quả SIGKILL, không đặc thù OOM | Đọc `.State.OOMKilled`, events/cgroup logs |
| `OOMKilled=false` nhưng app báo heap error | Runtime limit nhỏ hơn cgroup limit | Kiểm tra `-Xmx`, V8 heap, RLIMIT và native memory |
| `docker stats` thấp hơn `memory.current` | Docker CLI điều chỉnh một phần page cache | Phân biệt API/cgroup/CLI metrics |
| `/proc/meminfo` hiển thị RAM host | Một số thông tin không cgroup-aware | Đọc memory.max/cgroup hoặc inspect |
| Compose YAML có `mem_limit`, container vẫn unlimited | Limit không được hỗ trợ/áp dụng bởi runtime hiện tại | Xem Compose version, `docker inspect`, kernel |
| Dùng `--memory-reservation=256m`, usage lên 400 MiB | Reservation là soft threshold | Đặt hard limit nếu cần chặn cứng |
| `--memory-swap=512m` được hiểu là 512 MiB swap thêm | Cờ thường là tổng RAM+swap | Trừ phần `--memory` để ước lượng swap thêm |
| Cấu hình cho swap nhưng usage không dùng | Host swap tắt/hạn chế hoặc kernel policy | Kiểm tra swap availability và cgroup |
| Container OOM dù JVM `-Xmx` thấp hơn limit | Non-heap/native memory và cache vẫn tiêu thụ | Profile tổng process/cgroup usage |
| OOM chỉ xảy ra trên Docker Desktop | VM memory cap hoặc competing workloads | Xem giới hạn VM và cgroup |
| Container thoát trước khi `docker stats` kịp thấy peak | Sampling interval không bắt được burst | Thu metrics liên tục và OOM events |
| Container liên tục restart vì OOM | Restart policy che lấp crash loop | Correlate restart count, memory trend và logs |
| `--oom-kill-disable` làm host chậm/treo | Đẩy áp lực memory sang phạm vi lớn hơn | Không coi cờ này là giải pháp mặc định |
| Container mất dữ liệu sau restart/recreate | Lưu vào writable layer hoặc transaction chưa bền | Volume, WAL, backup, kiểm tra lifecycle |
| Chạy nhiều containers cùng giới hạn vẫn host OOM | Tổng usage/overhead vượt capacity thật | Capacity planning và giám sát host |
| `/dev/shm` gây lỗi khác memory limit | Shared memory mount có giới hạn riêng | Xem `--shm-size`, cgroup usage, app requirement |
| OOM khi BuildKit build, không phải lúc `docker run` | Builder/VM/build step có giới hạn riêng | Chẩn đoán builder container/cgroup, không chỉ runtime image |
| Memory usage khác nhau trên ARM64 và AMD64 | Native deps, allocator, page size/hardware khác nhau | Benchmark trên đúng target platform |
| Một worker bị kill nhưng container chính còn chạy | OOM killer có thể nhắm process con | Giám sát child exits và cgroup OOM counters |

## 19. Checklist trước khi đưa memory limits vào production

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Workload có peak RAM ở mức nào? | Time-series theo traffic, batch size và concurrency |
| Giới hạn memory dựa trên gì? | Baseline idle, p95/p99, worst-case, headroom |
| Runtime heap/native memory có được tính đủ? | Heap metrics + RSS/cgroup usage |
| Reservation và hard limit đã phân biệt rõ? | Cấu hình đã được Docker inspect xác nhận |
| Swap có được host hỗ trợ và được kiểm soát? | Docker/Kernel cgroup metrics, swap availability |
| Docker Desktop/VM hay host dùng bao nhiêu RAM? | Inventory và host/VM metrics |
| Ứng dụng có xử lý memory pressure? | Backpressure, bounded queues, streaming và limits |
| Có phân biệt app MemoryError với kernel OOM? | Tests, logs, `.State.OOMKilled`, cgroup events |
| Có restart/backoff/alert phù hợp? | Runbook và thử crash loop |
| Có bảo vệ dữ liệu khi SIGKILL? | WAL/transactions, idempotency, volume và backup |
| Network/input có gây memory exhaustion? | Upload/request limits, authentication, rate limiting |
| Multi-platform image có sizing riêng? | Benchmarks trên AMD64/ARM64 đích |
| Có đủ logs/metrics để điều tra nhanh? | Memory trends, OOM event alerts, host status |
| Có cân nhắc tổng tài nguyên nhiều containers? | Capacity headroom và noisy-neighbor analysis |
| Có kiểm thử cách khắc phục? | Load test, peak memory, latency và zero unexpected OOM |
| Cấu hình có được xác minh ở runtime thực? | Compose config + `docker inspect` + cgroup |
| Có runbook khi container OOM? | Triage, rollback/restart, traffic control và follow-up |

**Không chọn limit bằng cách sao chép một giá trị từ bài blog.** Một API Python, JVM, database hoặc worker xử lý ảnh có đặc tính memory khác nhau; giới hạn cần được đo và thử trong điều kiện vận hành thật.

## 20. Câu hỏi tự kiểm tra

1. OOM ở cấp cgroup khác host-level OOM như thế nào?
2. Vì sao một container không có `--memory` vẫn có thể bị kernel kill?
3. Các thành phần ngoài ứng dụng heap nào được tính vào memory của container?
4. `--memory` và `--memory-reservation` khác nhau về hard/soft semantics ra sao?
5. Vì sao reservation không đảm bảo giữ riêng một lượng RAM vật lý cho container?
6. `--memory=256m --memory-swap=256m` có nghĩa gì trong môi trường Docker hỗ trợ swap control?
7. `--memory=256m --memory-swap=512m` cho phép khoảng bao nhiêu swap bổ sung?
8. `memory.swap.max` ở cgroup v2 có cùng ngữ nghĩa với Docker `--memory-swap` không?
9. Vì sao swappiness không thay thế memory limit?
10. Exit code 137 nói lên điều gì, và vì sao chưa đủ để kết luận OOM?
11. Docker `.State.OOMKilled=true` nên được đối chiếu với những bằng chứng nào?
12. Vì sao một lần `docker stats --no-stream` có thể bỏ qua peak usage?
13. Tại sao cgroup `memory.current` có thể khác `MEM USAGE` của Docker CLI?
14. Các trường `memory.events` như `oom` và `oom_kill` khác nhau ra sao?
15. Tại sao `/proc/meminfo` trong container có thể khiến người quan sát hiểu sai hard limit?
16. Java `OutOfMemoryError` hay Python `MemoryError` có luôn làm Docker đặt `OOMKilled=true` không?
17. Lý do gì khiến một JVM có heap 256 MiB vẫn có thể làm container 320 MiB OOM?
18. Khi Compose khai báo `mem_limit`, làm cách nào chứng minh Engine đã áp dụng?
19. Vì sao Docker Desktop có thể gây OOM ở VM ngay cả khi mỗi container chưa vượt limit?
20. Khi một process nhận SIGKILL do OOM, nó có thực hiện graceful shutdown như SIGTERM không?
21. Vì sao restart policy không xử lý được memory leak?
22. Những rủi ro nào xuất hiện khi dùng `--oom-kill-disable` không có hard limit phù hợp?
23. Trong lab Python, làm cách nào phân biệt cgroup OOM với `MemoryError` do `RLIMIT_AS`?
24. Nếu memory tăng đều 20 MiB mỗi phút, cần thu thập và kiểm tra thêm những gì?
25. Tại sao giới hạn request size, concurrency và queue length cũng là kiểm soát chống memory exhaustion?
26. Với service đa nền tảng AMD64/ARM64, tại sao cần benchmark peak memory trên cả hai?
27. Bằng chứng nào cần thu để kết luận lỗi do memory cgroup, không phải host pressure hoặc SIGKILL thủ công?
28. Trước khi tăng memory limit production, cần đánh giá tác động tới các workloads khác trên cùng host ra sao?

**Ghi nhớ:** `--memory` đặt **giới hạn cứng** cho bộ nhớ container khi kernel/cgroup hỗ trợ; `--memory-reservation` là **ngưỡng mềm**; `--memory-swap` thường chỉ **tổng memory và swap**, không phải lượng swap bổ sung. Khi thấy `Exited (137)`, cần **đối chiếu `.State.OOMKilled`, Docker events, cgroup `memory.events`, logs và time-series**, vì `SIGKILL` không đồng nghĩa chắc chắn OOM. Một lỗi `MemoryError`/`OutOfMemoryError` ở tầng runtime có thể xảy ra mà kernel chưa kill tiến trình. Hạn mức hợp lý cần gắn với **đo tải thực tế, native/heap memory, swap, headroom, bảo vệ dữ liệu, backpressure và kế hoạch vận hành**, không chỉ với một cờ `docker run`.

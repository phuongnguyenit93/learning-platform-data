# Tương tác giữa giới hạn memory, swap và cấu hình của host

Trong chương **Giới hạn tài nguyên và đọc hành vi của cgroups**, bài học này giải thích cách giới hạn bộ nhớ của container tương tác với swap và cấu hình của máy host. Trọng tâm là phân biệt memory limit với swap limit, hiểu ý nghĩa của `--memory` và `--memory-swap`, đọc các chỉ số cgroup và xác định vì sao cùng một cấu hình container có thể cho kết quả khác nhau trên hai host.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Memory limit và swap cần được cấu hình cùng với năng lực thực tế của host để bảo vệ tiến trình, tránh cạn bộ nhớ toàn máy và duy trì hiệu năng có thể dự đoán.

## 1. RAM và swap giải quyết hai vấn đề khác nhau

RAM là bộ nhớ vật lý mà CPU và hệ điều hành dùng để giữ dữ liệu đang hoạt động. Swap là vùng lưu trữ phụ trên thiết bị lưu trữ mà kernel có thể dùng để đưa một số trang bộ nhớ ít hoạt động ra khỏi RAM khi cần giải phóng bộ nhớ vật lý.

Swap giúp hệ thống có thêm không gian bộ nhớ ảo, nhưng tốc độ truy cập swap thường chậm hơn RAM rất nhiều. Nếu ứng dụng liên tục đọc/ghi các trang đã bị đẩy ra swap, hệ thống có thể bị *swap thrashing*: CPU dành nhiều thời gian chờ I/O và di chuyển trang bộ nhớ, độ trễ tăng mạnh dù tiến trình chưa bị dừng.

| Khái niệm | Vai trò | Đặc điểm vận hành |
|---|---|---|
| RAM | Giữ trang bộ nhớ đang được sử dụng | Nhanh, có dung lượng vật lý hữu hạn |
| Swap | Lưu tạm một số trang bộ nhớ khi RAM chịu áp lực | Chậm hơn RAM, phụ thuộc host có swap và kernel hỗ trợ |
| Memory limit của container | Giới hạn lượng memory cgroup được phép sử dụng | Ngăn một container chiếm quá nhiều bộ nhớ trong phạm vi cgroup |
| Swap limit của container | Giới hạn lượng swap container được phép sử dụng | Không tạo thêm swap vật lý; chỉ giới hạn phần container có thể dùng trên host |

Memory limit không phải là lượng RAM được dành riêng cho container. Nó là giới hạn trên của mức sử dụng bộ nhớ được cgroup tính cho container. Tương tự, swap limit không phải một ổ swap riêng được cấp cho container; nhiều container và tiến trình host cùng dùng tài nguyên swap của hệ thống.

```mermaid
flowchart TD
    APP[Tiến trình trong container]
    CG[Memory cgroup]
    RAM[RAM host / VM]
    SWAP[Swap host / VM]
    LIMIT[Memory limit và swap limit]
    APP --> CG
    CG --> LIMIT
    LIMIT --> RAM
    LIMIT --> SWAP
```

## 2. Vì sao phải xét cả container và host?

Container Linux dùng chung kernel với host. Cgroups giới hạn và ghi nhận mức sử dụng tài nguyên của nhóm tiến trình, nhưng phần cứng, RAM vật lý, swap device, kernel và cấu hình memory controller vẫn thuộc môi trường host.

Ví dụ, một container được cấu hình cho phép dùng tối đa 512 MiB RAM và 512 MiB swap. Cấu hình này không thể tạo ra 512 MiB swap nếu host không có swap hoặc kernel không cung cấp swap accounting cho cgroup. Nếu host đang thiếu RAM và swap vì nhiều workload khác, container cũng không thể dựa vào một phần swap độc quyền.

Các yếu tố host ảnh hưởng đến kết quả:

- Dung lượng RAM vật lý và mức sử dụng của các tiến trình khác.
- Swap đã được bật hay chưa, dung lượng còn trống và loại thiết bị chứa swap.
- Kernel có memory controller và swap accounting cho cgroup hay không.
- Host dùng cgroup v1 hay cgroup v2.
- Docker Engine, container runtime và cgroup driver có hỗ trợ các tùy chọn được yêu cầu hay không.
- Nếu chạy Docker Desktop, dung lượng RAM và swap được cấp cho Linux VM/WSL2 cũng tạo ra một giới hạn bên ngoài container.

Do đó, đọc cấu hình Docker mà không kiểm tra host và cgroup có thể dẫn đến kết luận sai về lượng memory/swap container thực sự được sử dụng.

## 3. Ý nghĩa của --memory

Tùy chọn `--memory` đặt hard limit cho bộ nhớ của container:

```bash
docker run -d \
  --name orders-api \
  --memory=512m \
  example/orders-api:1.0
```

Trong ví dụ, memory cgroup của container có giới hạn 512 MiB. Khi mức sử dụng tiến gần giới hạn, kernel có thể thu hồi page cache và các trang có thể reclaim. Nếu không thể thu hồi đủ bộ nhớ và mức sử dụng vượt giới hạn, kernel có thể kích hoạt OOM handling trong cgroup và kết thúc một hoặc nhiều tiến trình.

Memory cgroup không chỉ tính heap của ứng dụng. Tùy kernel và loại tài nguyên, mức sử dụng có thể gồm anonymous memory, page cache và một số loại kernel memory được tính vào cgroup. Với cgroup v2, có thể xem phân rã tại `memory.stat`.

### 3.1. Hard limit và soft reservation

Docker có `--memory-reservation` để đặt mức reservation mềm:

```bash
docker run -d \
  --name orders-api \
  --memory=512m \
  --memory-reservation=384m \
  example/orders-api:1.0
```

`--memory=512m` là hard limit. `--memory-reservation=384m` là ngưỡng mềm mà kernel có thể dùng làm tín hiệu khi chịu áp lực bộ nhớ; nó không bảo đảm container luôn được cấp sẵn 384 MiB và cũng không thay thế hard limit.

| Cấu hình | Ý nghĩa |
|---|---|
| `--memory=512m` | Container không được vượt hard memory limit 512 MiB |
| `--memory-reservation=384m` | Mức reservation mềm, có tác dụng khi host chịu áp lực memory và phụ thuộc kernel/runtime |
| Không đặt memory limit | Container có thể cạnh tranh memory với các workload khác cho đến khi gặp giới hạn cấp cao hơn hoặc áp lực toàn host |

Reservation nên nhỏ hơn hard limit. Không đặt reservation bằng cách hiểu rằng host đã dành riêng lượng RAM đó cho container.

## 4. Ý nghĩa đặc biệt của --memory-swap

`--memory-swap` là tùy chọn dễ gây nhầm lẫn. Giá trị của nó biểu thị **tổng memory và swap tối đa** mà container có thể dùng, không phải riêng dung lượng swap.

Ví dụ:

```bash
docker run -d \
  --name orders-api \
  --memory=512m \
  --memory-swap=768m \
  example/orders-api:1.0
```

Trong cấu hình này:

- RAM/memory limit tối đa: 512 MiB.
- Tổng memory cộng swap tối đa: 768 MiB.
- Phần swap tối đa có thể dùng: 768 - 512 = 256 MiB.

Giới hạn thực tế vẫn phụ thuộc host có swap và cgroup swap accounting hỗ trợ hay không.

### 4.1. Các trường hợp thường gặp

Giả sử `--memory=512m`:

| `--memory-swap` | Tổng memory + swap | Swap tối đa theo cấu hình | Ý nghĩa |
|---|---:|---:|---|
| `512m` | 512 MiB | 0 MiB | Không cho container dùng swap |
| `768m` | 768 MiB | 256 MiB | Cho phép thêm tối đa 256 MiB swap |
| `1g` | 1 GiB | Xấp xỉ 512 MiB | Tổng memory và swap tối đa 1 GiB |
| `-1` | Không giới hạn bởi swap cgroup ở mức container | Tùy dung lượng swap host còn khả dụng | Container có thể dùng swap host theo khả năng và policy hệ thống |
| Không khai báo | Mặc định do Docker/host quyết định | Trên host hỗ trợ swap accounting, mặc định thường cho phép lượng swap tối đa bằng memory limit | Cần kiểm tra cấu hình thực tế |

Nếu đặt `--memory-swap` bằng `--memory`, phần chênh lệch dành cho swap bằng 0. Nếu không đặt `--memory`, việc đặt `--memory-swap` riêng không tạo ra giới hạn swap hữu ích theo cách người dùng thường mong đợi; Docker yêu cầu memory limit để xác định giới hạn kết hợp.

### 4.2. Ví dụ không dùng swap

```bash
docker run -d \
  --name latency-sensitive-api \
  --memory=512m \
  --memory-swap=512m \
  example/orders-api:1.0
```

Container có hard memory limit 512 MiB và tổng memory+swap cũng là 512 MiB, nên không có phần swap bổ sung. Cách này có thể phù hợp với workload nhạy độ trễ, nhưng cũng khiến OOM xảy ra sớm hơn khi ứng dụng vượt RAM limit. Cần kiểm thử tải và đặt headroom phù hợp.

### 4.3. Ví dụ cho phép swap có kiểm soát

```bash
docker run -d \
  --name batch-worker \
  --memory=512m \
  --memory-swap=1g \
  example/batch-worker:1.0
```

Container có thể sử dụng tối đa 512 MiB memory và tổng memory+swap tối đa 1 GiB, tức tối đa khoảng 512 MiB swap ngoài memory limit. Swap là vùng dự phòng khi có áp lực memory; nó không nên được xem như phần RAM có hiệu năng tương đương.

## 5. Các tùy chọn liên quan đến swap và OOM

### 5.1. --memory-swappiness

`--memory-swappiness` nhận giá trị từ 0 đến 100 trong các cấu hình hỗ trợ, thể hiện xu hướng kernel thu hồi anonymous memory bằng swap ở cấp cgroup:

```bash
docker run -d \
  --memory=512m \
  --memory-swap=768m \
  --memory-swappiness=30 \
  example/batch-worker:1.0
```

Giá trị thấp làm kernel ít có xu hướng swap anonymous pages hơn; giá trị cao làm xu hướng swap mạnh hơn. Giá trị mặc định phụ thuộc cấu hình host và kernel. Không nhầm `swappiness` với dung lượng swap: nó điều chỉnh hành vi reclaim, không tạo thêm swap.

Hỗ trợ `--memory-swappiness` phụ thuộc cgroup version và phiên bản kernel/runtime. Cgroup v2 không cung cấp cùng giao diện per-cgroup swappiness như một số hệ thống cgroup v1; do đó không giả định tham số này được áp dụng giống nhau trên mọi host. Hãy kiểm tra `docker info`, cgroup files và tài liệu Docker Engine đang dùng.

### 5.2. --oom-kill-disable

`--oom-kill-disable` điều khiển việc vô hiệu hóa OOM killer cho container trong những cấu hình được hỗ trợ:

```bash
docker run -d \
  --memory=512m \
  --oom-kill-disable \
  example/legacy-worker:1.0
```

Không nên bật tùy chọn này như cách xử lý mặc định khi container thường xuyên hết memory. Nếu tiến trình không bị kết thúc trong tình huống OOM, container có thể bị treo hoặc làm host chịu áp lực memory nghiêm trọng. Docker khuyến nghị chỉ cân nhắc khi đã có memory limit và hiểu rõ hành vi của workload; không vô hiệu hóa OOM handling trên container không có giới hạn bộ nhớ.

### 5.3. Exit code 137 không đủ để kết luận OOM

Process bị kết thúc bằng SIGKILL thường có exit code 137 trong container. OOM killer có thể là nguyên nhân, nhưng `docker kill`, thao tác dừng cưỡng bức hoặc một công cụ khác cũng có thể gửi SIGKILL. Cần kết hợp `docker inspect`, `docker events`, log kernel và cgroup `memory.events` để xác định nguyên nhân.

## 6. Host swap phải tồn tại và được kernel hỗ trợ

Container không thể dùng swap nếu host không có swap khả dụng hoặc kernel/cgroup không hỗ trợ giới hạn và accounting cần thiết.

Trên Linux host, kiểm tra swap:

```bash
free -h
swapon --show
cat /proc/swaps
```

`free -h` hiển thị tổng, đã dùng và còn trống của RAM/swap. `swapon --show` liệt kê swap device hoặc swap file đang hoạt động. `/proc/swaps` cung cấp danh sách tương tự từ kernel.

Nếu `swapon --show` không có dòng swap, host hiện không có swap device/file đang bật. Khi đó, đặt `--memory-swap` lớn hơn `--memory` không tự tạo vùng swap cho container.

### 6.1. Kiểm tra host swappiness

Trên Linux:

```bash
sysctl vm.swappiness
cat /proc/sys/vm/swappiness
```

`vm.swappiness` là tham số của host điều chỉnh xu hướng kernel sử dụng swap trong quá trình reclaim. Nó không phải giới hạn swap riêng cho container. Thay đổi giá trị này ảnh hưởng hành vi bộ nhớ của host và nhiều workload, vì vậy cần được quản trị viên cân nhắc theo toàn hệ thống.

Không chỉnh `vm.swappiness` chỉ để khắc phục một container nếu chưa hiểu tác động lên các workload khác. Trước tiên cần xác định container có được cấp swap limit phù hợp và host còn swap hay không.

### 6.2. Swap trên thiết bị lưu trữ

Swap file hoặc swap partition nằm trên storage. Nếu thiết bị chậm hoặc đang chịu tải I/O cao, hoạt động swap có thể làm độ trễ tăng mạnh. SSD có thể hỗ trợ swap nhưng cần đánh giá latency, dung lượng trống và chính sách vận hành của host.

Không tăng swap vô hạn để bù cho việc cấp thiếu RAM. Nếu workload liên tục dùng swap, cần xem lại memory footprint, giới hạn container, số replica, memory leak và dung lượng RAM của host.

## 7. Memory cgroup v1 và v2

Docker dựa vào memory controller của cgroups để áp dụng và đo mức sử dụng bộ nhớ. Tên file và cách biểu diễn khác nhau giữa cgroup v1 và cgroup v2.

### 7.1. Cgroup v1

Trong cgroup v1, memory controller có các file thường gặp:

| File | Ý nghĩa |
|---|---|
| `memory.limit_in_bytes` | Giới hạn memory cgroup |
| `memory.usage_in_bytes` | Mức memory đang được tính cho cgroup |
| `memory.memsw.limit_in_bytes` | Giới hạn kết hợp memory và swap nếu swap accounting được bật |
| `memory.memsw.usage_in_bytes` | Mức sử dụng kết hợp memory và swap |
| `memory.failcnt` | Số lần cgroup chạm giới hạn memory |
| `memory.stat` | Thống kê chi tiết các loại memory |

Trên một số kernel cũ, swap accounting của cgroup v1 cần được bật bằng tùy chọn kernel boot phù hợp, thường được mô tả là `swapaccount=1`. Tên tùy chọn và cách bật phụ thuộc bản phân phối và kernel. Nếu controller không cung cấp file `memory.memsw.*`, không thể giả định Docker có thể áp dụng swap limit theo cách mong muốn.

### 7.2. Cgroup v2

Cgroup v2 dùng một hierarchy thống nhất và các file memory controller thường gặp:

| File | Ý nghĩa |
|---|---|
| `memory.max` | Hard limit cho memory; `max` biểu thị không đặt giới hạn ở cấp đó |
| `memory.current` | Memory hiện đang được tính cho cgroup |
| `memory.high` | Ngưỡng gây reclaim/throttle mạnh hơn trước khi đạt hard limit |
| `memory.swap.max` | Giới hạn swap riêng của cgroup |
| `memory.swap.current` | Swap hiện đang được tính cho cgroup |
| `memory.events` | Bộ đếm các sự kiện như `high`, `max`, `oom`, `oom_kill` |
| `memory.stat` | Phân rã anonymous memory, file cache và các nhóm thống kê khác |

Trong cgroup v2, `memory.max` và `memory.swap.max` là hai giới hạn riêng. Docker CLI vẫn trình bày `--memory-swap` theo semantics tổng memory+swap; Docker Engine chuyển cấu hình đó sang các giới hạn cgroup phù hợp.

### 7.3. Xác định cgroup version và driver

Trên host:

```bash
docker info --format 'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}}'
```

Trên Linux host, có thể kiểm tra filesystem cgroup:

```bash
stat -fc %T /sys/fs/cgroup
```

Kết quả `cgroup2fs` thường cho biết cgroup v2 được mount tại hierarchy đó. Hệ thống cgroup v1 có các controller mount riêng, tùy cấu hình host.

Không nên suy ra cgroup version chỉ từ phiên bản Docker. Kernel, distribution, systemd và cấu hình daemon đều có thể ảnh hưởng.

## 8. Cấu hình memory và swap bằng Docker CLI

Ví dụ cấu hình một API với hard limit 512 MiB, reservation mềm 384 MiB và tổng memory+swap 768 MiB:

```bash
docker run -d \
  --name orders-api \
  --memory=512m \
  --memory-reservation=384m \
  --memory-swap=768m \
  --memory-swappiness=30 \
  example/orders-api:1.0
```

Diễn giải:

- Hard memory limit: 512 MiB.
- Soft reservation: 384 MiB.
- Tổng memory+swap: 768 MiB.
- Swap bổ sung tối đa theo phép tính: 256 MiB.
- Swappiness: 30 nếu host/runtime hỗ trợ tham số này.

Nếu host không có swap hoặc không hỗ trợ swap accounting, giới hạn swap có thể không có hiệu lực như cấu hình kỳ vọng. Hãy xác minh bằng cgroup files và kiểm tra log/inspect.

### 8.1. Xem cấu hình container

```bash
docker inspect orders-api --format '{{json .HostConfig}}'
```

Có thể chọn các trường liên quan để output gọn hơn:

```bash
docker inspect orders-api --format 'Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}} MemoryReservation={{.HostConfig.MemoryReservation}} MemorySwappiness={{.HostConfig.MemorySwappiness}}'
```

Các giá trị dung lượng trong Docker inspect thường được biểu diễn bằng byte. `MemorySwap` là tổng memory+swap theo semantics Docker, không phải swap-only.

### 8.2. Theo dõi sử dụng

```bash
docker stats orders-api
```

`docker stats` cung cấp góc nhìn nhanh về memory usage và giới hạn container. Để hiểu chính xác swap, OOM và page cache, cần đọc thêm cgroup files trên host hoặc trong cgroup namespace của container.

## 9. Đọc cgroup memory và swap trực tiếp

### 9.1. Trên cgroup v2

Nếu container nhìn thấy cgroup v2 mount tại `/sys/fs/cgroup`, có thể kiểm tra:

```bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.swap.max
cat /sys/fs/cgroup/memory.swap.current
cat /sys/fs/cgroup/memory.events
```

Ví dụ minh họa:

```text
memory.max:          536870912
memory.current:      314572800
memory.high:         max
memory.swap.max:     268435456
memory.swap.current: 10485760
```

Diễn giải:

- `memory.max` là 512 MiB.
- `memory.current` đang dùng khoảng 300 MiB.
- `memory.swap.max` là 256 MiB.
- `memory.swap.current` đang dùng khoảng 10 MiB swap.

Đây là số liệu giả định để minh họa cách đọc; đường dẫn và giá trị thực tế phụ thuộc cgroup namespace, Docker Engine và cấu hình host. Nếu container không nhìn thấy file cgroup tương ứng, hãy kiểm tra từ host tại cgroup path của container.

### 9.2. Trên cgroup v1

Các file thường nằm trong hierarchy memory controller:

```bash
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.memsw.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.memsw.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.failcnt
```

Đường dẫn thực tế có thể nằm sâu hơn theo Docker cgroup driver và cgroup namespace. Một số host mount controller ở vị trí khác; cần kiểm tra `/proc/mounts` hoặc `findmnt -t cgroup,cgroup2` trên host khi được phép.

### 9.3. Quan sát sự kiện OOM

Trên cgroup v2, `memory.events` có thể chứa các bộ đếm:

```text
low 0
high 12
max 4
oom 1
oom_kill 1
```

Các giá trị tăng cho biết cgroup đã gặp reclaim/throttle hoặc OOM event. `oom_kill` tăng cho thấy có tiến trình bị kernel OOM killer kết thúc trong cgroup. Kết hợp số liệu này với thời điểm ứng dụng lỗi để xác định có phải memory limit gây ra sự cố hay không.

## 10. Cấu hình trong Docker Compose

Với Compose chạy cục bộ, có thể khai báo các giới hạn memory ở service:

```yaml
services:
  api:
    image: example/orders-api:1.0
    mem_limit: 512m
    mem_reservation: 384m
    memswap_limit: 768m
    mem_swappiness: 30
    oom_kill_disable: false
```

Trong Compose service-level fields:

- `mem_limit` tương ứng hard memory limit.
- `mem_reservation` tương ứng reservation mềm.
- `memswap_limit` là tổng memory+swap, không phải swap-only.
- `mem_swappiness` điều chỉnh xu hướng swap nếu engine/host hỗ trợ.
- `oom_kill_disable` điều khiển OOM killer theo khả năng của engine/kernel.

Compose Specification và các phiên bản Compose có thể hỗ trợ thêm `deploy.resources`:

```yaml
services:
  api:
    image: example/orders-api:1.0
    deploy:
      resources:
        limits:
          memory: 512M
        reservations:
          memory: 384M
```

`deploy.resources` mô tả giới hạn và reservation theo mô hình deploy của Compose Specification. Mức hỗ trợ và cách áp dụng có thể khác theo Compose implementation và nền tảng triển khai. Nếu đồng thời dùng `mem_limit` và `deploy.resources.limits.memory`, các giá trị tương ứng phải nhất quán theo yêu cầu của Compose implementation; tránh khai báo trùng với hai giá trị khác nhau.

Không phải mọi trường swap đều có biểu diễn portable trong Compose Specification. Nếu cần cấu hình chính xác swap limit cho Docker Engine cục bộ, kiểm tra hỗ trợ `memswap_limit` của phiên bản Compose đang dùng và xác minh kết quả bằng `docker inspect` cùng cgroup files.

### 10.1. Xác thực Compose config

```bash
docker compose config
docker compose up -d
docker compose ps
docker inspect <container-name> --format '{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}}'
```

Thay `<container-name>` bằng tên container thực tế. `docker compose config` kiểm tra YAML và nội suy biến; `docker inspect` xác nhận giá trị mà Docker Engine nhận được. Sau đó cần kiểm tra cgroup để xác nhận kernel đã áp dụng giới hạn tương ứng.

## 11. Docker Desktop và host Windows/macOS

Docker Desktop chạy Linux container bên trong một Linux VM hoặc môi trường Linux được quản lý bởi Docker Desktop. Container dùng kernel và cgroups của môi trường Linux đó; nó không điều khiển trực tiếp RAM vật lý của Windows/macOS.

Do đó có nhiều lớp giới hạn:

1. RAM và swap vật lý mà host Windows/macOS có.
2. RAM và swap được Docker Desktop/VM/WSL2 cấp cho môi trường Linux.
3. Giới hạn memory và swap của từng container trong cgroups.

Ví dụ, nếu Docker Desktop VM chỉ được cấp 4 GiB RAM, tổng memory của tất cả container và tiến trình Linux trong VM phải cạnh tranh trong phạm vi đó. Một container có `--memory=3g` không được bảo đảm luôn có 3 GiB vì các container khác, tiến trình daemon và kernel trong VM cũng cần memory.

Trên Docker Desktop, kiểm tra phần cấu hình tài nguyên của Docker Desktop để biết memory/swap được cấp cho môi trường Linux. Với backend WSL2, một số giới hạn VM có thể chịu ảnh hưởng cấu hình WSL trên Windows. Thay đổi cấu hình host/VM cần được áp dụng theo hướng dẫn của phiên bản Docker Desktop và WSL đang dùng.

Không nhầm swap của Windows/macOS với swap mà Linux VM nhìn thấy. Container Linux chỉ có thể dùng memory/swap mà kernel trong VM cung cấp và cho phép qua cgroup.

## 12. Khi nào container bị OOM?

OOM có thể xảy ra ở hai phạm vi khác nhau:

- **Cgroup OOM:** một container hoặc cgroup chạm memory limit của chính nó. Kernel có thể chọn process trong cgroup để kết thúc.
- **Host/VM global OOM:** toàn bộ hệ thống Linux thiếu memory đến mức kernel phải kết thúc tiến trình để bảo vệ hệ thống. Khi đó nhiều workload có thể bị ảnh hưởng, không chỉ container đã chạm limit riêng.

Một số nguyên nhân thường gặp:

- Memory limit thấp hơn peak usage thực tế.
- Ứng dụng có memory leak hoặc tải tăng đột biến.
- Page cache, buffer hoặc memory native ngoài heap tăng nhanh.
- Host/VM có ít RAM và swap hoặc đang chịu tải từ container khác.
- Swap limit bằng memory limit nên không có swap bổ sung.
- Swap tồn tại nhưng thiết bị quá chậm, gây thrashing và timeout.

### 12.1. Phân tích sự cố

Kiểm tra trạng thái container:

```bash
docker inspect orders-api --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Error={{.State.Error}}'
```

Kiểm tra sự kiện Docker:

```bash
docker events --since 30m --filter container=orders-api
```

Trên Linux host, kiểm tra kernel log:

```bash
sudo journalctl -k --since '30 minutes ago' | grep -i -E 'oom|killed process|memory cgroup'
```

Tên service, quyền đọc kernel log và công cụ lọc phụ thuộc bản phân phối. Trên Docker Desktop, cần xem log của Linux VM hoặc chẩn đoán trong Docker Desktop vì kernel log không nằm trực tiếp trong host Windows/macOS.

Kết hợp `OOMKilled`, exit code, `memory.events`, host memory/swap và log ứng dụng. Không kết luận OOM chỉ từ exit code 137.

## 13. Cân bằng memory limit, swap và hiệu năng

Không có một giá trị memory/swap phù hợp cho mọi workload. Cần đo mức sử dụng thực tế dưới tải đại diện và đặt giới hạn dựa trên peak usage, headroom, số replica và tài nguyên host.

| Loại workload | Cách cân nhắc |
|---|---|
| API nhạy độ trễ | Đặt memory limit rõ ràng; cân nhắc hạn chế swap để tránh latency tăng; cần đủ headroom để không OOM khi peak |
| Batch job | Có thể cho phép swap có giới hạn nếu workload chấp nhận độ trễ; theo dõi I/O và thời gian hoàn thành |
| Database | Cần tính cả buffer/cache nội bộ, page cache và memory ngoài heap; không dựa vào swap để thay RAM đủ lớn |
| Cache service | Đặt memory limit theo dung lượng cache và overhead; hiểu eviction policy của ứng dụng trước khi dựa vào OOM |
| Worker nhiều tiến trình | Tính tổng memory của mọi child process và native memory, không chỉ memory của process cha |

Một cấu hình có swap rộng có thể giảm OOM tức thời nhưng kéo dài trạng thái thiếu memory và làm độ trễ xấu đi. Một cấu hình không swap có thể làm workload bị OOM sớm hơn nhưng giúp hành vi latency dễ dự đoán hơn. Quyết định cần dựa trên SLO, đặc điểm ứng dụng và khả năng host.

## 14. Thực hành: kiểm tra tương tác memory và swap

Thực hiện trên máy lab Linux hoặc Docker Desktop có tài nguyên phù hợp. Không chạy bài thử tiêu thụ memory lớn trên host production.

### 14.1. Kiểm tra host

```bash
free -h
swapon --show
docker info --format 'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}}'
```

Ghi lại RAM, swap, cgroup version và driver.

### 14.2. Chạy container với memory và swap limit

```bash
docker run -d \
  --name memory-lab \
  --memory=256m \
  --memory-reservation=192m \
  --memory-swap=384m \
  alpine:3.21 sleep infinity
```

Theo phép tính cấu hình, memory hard limit là 256 MiB và tổng memory+swap là 384 MiB, nên phần swap tối đa là 128 MiB nếu host và kernel hỗ trợ.

### 14.3. Kiểm tra cấu hình được áp dụng

```bash
docker inspect memory-lab --format 'Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}} Reservation={{.HostConfig.MemoryReservation}}'
docker stats memory-lab
```

Nếu là cgroup v2 và container có mount cgroup phù hợp:

```bash
docker exec memory-lab sh -c 'cat /sys/fs/cgroup/memory.max; cat /sys/fs/cgroup/memory.swap.max; cat /sys/fs/cgroup/memory.current; cat /sys/fs/cgroup/memory.swap.current'
```

Nếu container không nhìn thấy các file này, kiểm tra cgroup từ host theo path của container và quyền truy cập. Không coi việc thiếu file trong container là bằng chứng memory limit chưa được áp dụng.

### 14.4. So sánh cấu hình không swap

Tạo container thứ hai với tổng memory+swap bằng memory limit:

```bash
docker run -d \
  --name memory-no-swap-lab \
  --memory=256m \
  --memory-swap=256m \
  alpine:3.21 sleep infinity
```

So sánh `HostConfig.MemorySwap` và `memory.swap.max` giữa hai container nếu host dùng cgroup v2. Container thứ hai không có phần swap bổ sung theo cấu hình.

### 14.5. Dọn dẹp

```bash
docker rm -f memory-lab memory-no-swap-lab
```

Thực hành này kiểm tra cấu hình và cgroup interface, không cố tình cấp phát memory để kích hoạt OOM. Muốn thử OOM cần môi trường lab cô lập và giới hạn tài nguyên rõ ràng.

## 15. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Đặt `--memory-swap` nhưng container không dùng được swap | Host không bật swap hoặc cgroup swap accounting không hỗ trợ | Kiểm tra `swapon --show`, cgroup version và file swap controller |
| Nghĩ `--memory-swap=1g` là 1 GiB swap | Nhầm tổng memory+swap với swap-only | Trừ memory limit khỏi giá trị memory-swap để tính phần swap tối đa |
| Container OOM dù host còn RAM | Cgroup memory limit riêng đã bị chạm | Kiểm tra `memory.max`, `memory.current`, `memory.events` và Docker inspect |
| Host OOM dù từng container có limit | Tổng giới hạn/usage của workload vượt khả năng host hoặc có process ngoài container | Xem memory toàn host/VM, tổng container và kernel OOM log |
| Swap tăng mạnh và ứng dụng chậm | Thiếu RAM, swappiness/reclaim và workload gây thrashing | Theo dõi swap I/O, memory pressure, giảm footprint hoặc tăng RAM |
| `--memory-swappiness` không có tác dụng | Kernel/cgroup version hoặc Docker Engine không hỗ trợ per-cgroup swappiness như cấu hình | Kiểm tra cgroup v1/v2, Docker info và cgroup interface |
| Compose khai báo limit nhưng Engine không nhận | Compose implementation/version hoặc trường cấu hình không được hỗ trợ | Chạy `docker compose config`, inspect container và kiểm tra cgroup |
| Docker Desktop container OOM khi host vẫn còn RAM | Linux VM/WSL2 đã chạm giới hạn memory được cấp | Kiểm tra cấu hình tài nguyên Docker Desktop/VM và mức sử dụng bên trong VM |
| Exit code 137 nhưng không có OOM event | Process bị SIGKILL từ thao tác khác | Kiểm tra Docker events, OOMKilled, kernel log và `memory.events` |

## 16. Nguyên tắc vận hành

- Đặt memory hard limit dựa trên đo lường peak usage và headroom, không chỉ dựa vào mức idle.
- Hiểu `--memory-swap` là tổng memory+swap; tính phần swap bằng hiệu giữa hai giới hạn.
- Kiểm tra host có swap và kernel có hỗ trợ cgroup swap accounting trước khi dựa vào swap limit.
- Phân biệt memory limit của container với RAM/swap tổng của host hoặc Docker Desktop VM.
- Theo dõi `memory.current`, `memory.swap.current`, `memory.events` và log OOM khi điều tra.
- Không dùng swap lớn để che giấu memory leak hoặc cấp thiếu RAM.
- Cân nhắc latency và hành vi ứng dụng trước khi tắt swap hoặc cho phép swap rộng.
- Không vô hiệu hóa OOM killer nếu chưa có giới hạn và thiết kế phục hồi rõ ràng.
- Kiểm tra cấu hình Compose thực tế bằng `docker inspect` và cgroup files.
- Đánh giá tổng tài nguyên của tất cả container cùng tiến trình host khi lập capacity plan.

## 17. Kết luận

Memory limit giới hạn bộ nhớ mà cgroup của container được phép sử dụng. `--memory-swap` xác định tổng memory cộng swap, nên phần swap bổ sung được tính bằng `memory-swap` trừ `memory`. Swap chỉ hoạt động khi host có swap khả dụng và kernel/cgroup hỗ trợ; nó không thay thế RAM và có thể làm tăng độ trễ nếu workload sử dụng thường xuyên.

Host quyết định phần cứng, swap device, kernel và cgroup controller; Docker Engine chuyển cấu hình container thành giới hạn cgroup; ứng dụng tạo ra mức sử dụng thực tế. Để cấu hình đúng, cần xem cả ba lớp, phân biệt cgroup v1/v2, theo dõi OOM và kiểm tra giới hạn VM trên Docker Desktop. Kết hợp đo lường, memory headroom và swap policy phù hợp giúp container hoạt động ổn định mà không đẩy host vào tình trạng thiếu bộ nhớ.

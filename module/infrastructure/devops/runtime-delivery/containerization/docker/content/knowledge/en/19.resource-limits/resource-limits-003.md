# Bộ nhớ swap và các điều kiện hỗ trợ của môi trường chạy

Một container có thể chạy ổn định khi rảnh nhưng tăng đột biến mức sử dụng bộ nhớ lúc nhận nhiều request, xử lý ảnh hoặc đọc dữ liệu lớn. Để giảm rủi ro ảnh hưởng cả Docker host, Docker Engine có những giới hạn tài nguyên như `--memory` và `--memory-swap`. Tuy nhiên, **swap không phải RAM bổ sung có tốc độ tương đương**, và việc khai báo một giới hạn swap không có nghĩa kernel, VM hoặc môi trường chạy thực sự hỗ trợ và áp dụng nó.

Điểm dễ nhầm nhất là tên tham số: **`--memory-swap` của Docker biểu diễn *tổng* giới hạn RAM và swap**, không phải chỉ dung lượng swap. Thực tế container sử dụng được bao nhiêu swap còn phụ thuộc Linux cgroups, swap/accounting được bật trên máy chạy Docker daemon, dung lượng swap khả dụng và giới hạn từ các cgroup cha.

Bài thuộc chương **Giới hạn tài nguyên** trong module Docker. Người học sẽ nắm mô hình RAM–swap, tính đúng các tổ hợp cấu hình, kiểm tra khả năng hỗ trợ trên Linux, Docker Desktop và WSL 2, theo dõi số liệu, dùng Compose và nhận biết tình huống OOM hoặc suy giảm độ trễ.

> **Phạm vi thực hành:** Ví dụ sử dụng Linux container với Docker Engine/Docker Desktop và image `busybox:1.36`, không cố tình gây OOM hoặc sửa kernel/bootloader. Lệnh shell tại máy gọi Docker viết theo Bash; trên PowerShell cần điều chỉnh. Các container bài lab có tiền tố `swap-lab-`.

## 1. Ba khái niệm phải phân biệt

**RAM** là bộ nhớ vật lý (hoặc bộ nhớ được VM cấp) mà ứng dụng dùng trong thời gian chạy. Khi thiếu RAM, Linux có thể thu hồi page cache và trong điều kiện thích hợp chuyển một số trang bộ nhớ ẩn danh (*anonymous memory pages*) sang **swap**.

**Swap** là cơ chế giúp kernel giải phóng một phần RAM bằng cách lưu trạng thái trang bộ nhớ ở nơi khác như swap partition/file hoặc cơ chế swap được host cung cấp. Dữ liệu phải được đưa trở lại RAM khi tiến trình cần truy cập, dẫn đến chi phí I/O và độ trễ. **Swap không mở rộng hiệu năng tính toán hoặc bảo đảm ứng dụng tránh OOM.**

**Memory cgroup** là cơ chế kernel theo dõi và giới hạn mức sử dụng tài nguyên của một nhóm process, được Docker Engine/runtime áp dụng cho container. Các giới hạn của container không thể vượt qua những ràng buộc chặt hơn từ kernel, cgroup cha, VM hoặc lượng tài nguyên còn khả dụng của host.

```mermaid
flowchart TD
    REQ["Application allocations<br/>trong container"] --> MEM["RAM của workload<br/>chịu giới hạn --memory"]
    MEM -->|"Có áp lực bộ nhớ"| K["Linux memory reclaim"]
    K -->|"Thu hồi page cache"| RECLAIM["Giải phóng RAM"]
    K -->|"Được phép + có swap"| SWAP["Swap của host/VM<br/>chịu giới hạn swap"]
    K -->|"Không reclaim đủ / không thể swap"| OOM["Allocation failure hoặc OOM killer"]
    SWAP -->|"Trang được truy cập lại"| MEM
    SWAP -.-> COST["Tăng latency, block I/O,<br/>nguy cơ thrashing"]
```

Một số tình huống cần nhớ:

- Container có thể dùng swap dù nó chỉ xuất hiện dưới dạng **một tiến trình** trong Docker; kernel quản lý các page của tiến trình đó theo cgroup.
- File-backed cache, anonymous pages, tmpfs/shmem và các dạng memory accounting **không hoàn toàn tương đương** nhau. Đừng dựa vào một cột `MEM USAGE` để suy chính xác số byte swap.
- Container có giới hạn RAM rõ ràng vẫn có thể bị OOM nếu không reclaim/swap đủ hoặc không có swap được kernel chấp nhận.
- Nếu **host không có swap** hoặc kernel không hỗ trợ giới hạn swap, khai báo `--memory-swap` không tự tạo swap file và không bảo đảm tăng khả năng chịu tải.

## 2. Ý nghĩa các tùy chọn Docker về bộ nhớ

| Tùy chọn | Ý nghĩa | Điều cần tránh |
| --- | --- | --- |
| `--memory` / `-m` | Giới hạn cứng đối với phần memory được kernel hạch toán cho container; nhận đơn vị `b`, `k`, `m`, `g` | Không coi là lượng RAM được đặt trước hoặc RAM luôn được bảo đảm |
| `--memory-swap` | Khi có `--memory`, đặt giới hạn **tổng RAM + swap** trong giao diện Docker | Không hiểu `--memory-swap=512m` là “thêm 512m swap” |
| `--memory-swappiness` | Điều chỉnh mức độ kernel có xu hướng swap anonymous pages trong phạm vi cgroup nếu môi trường hỗ trợ | Không nhầm với *dung lượng* swap được phép |
| `--memory-reservation` | Ngưỡng mềm để tác động đến reclaim khi host bị áp lực bộ nhớ | Không thay thế hard limit `--memory` |
| `--oom-kill-disable` | Điều chỉnh hành vi OOM killer trong một số trường hợp | Không dùng như “biện pháp chống OOM”; có thể làm host không ổn định |
| `docker stats` | Theo dõi memory, CPU, network và I/O | Cột memory không phải biểu đồ swap usage trực tiếp |

Docker yêu cầu giá trị `--memory` dương và không nhỏ hơn giới hạn tối thiểu mà Docker Engine chấp nhận (tài liệu Docker hiện nêu **6m**). Đơn vị viết `256m` và `512m` trong các ví dụ được chọn để dễ tính tỷ lệ.

**Phân biệt hard limit và soft limit:** `--memory-reservation=128m` không làm container chỉ được cấp 128 MiB; dưới điều kiện thích hợp, container vẫn có thể dùng cao hơn cho đến giới hạn cứng hoặc áp lực khác. Swap chỉ có ý nghĩa khi kernel quyết định có thể swap những trang phù hợp và nơi lưu swap tồn tại.

## 3. Công thức của --memory-swap và các trường hợp quan trọng

Đặt:

- `M`: giá trị `--memory`.
- `S`: giá trị dương của `--memory-swap` nếu đã khai báo.

Khi `S` là số dương hợp lệ, **giới hạn swap lý thuyết theo Docker = S − M**, còn tổng RAM + swap giới hạn ở `S`. Đây là giới hạn cấu hình, **không phải lời hứa host có đủ swap để container sử dụng**.

```text
Giới hạn RAM             : M
Giới hạn RAM + swap      : S
Phần swap tối đa cấu hình: S - M    (khi S là số dương >= M)
```

| `--memory` | `--memory-swap` | Hiểu theo Docker | Phần swap cấu hình |
| --- | --- | --- | --- |
| Không đặt | Không đặt | Không có giới hạn memory riêng theo cặp tùy chọn này | Theo host/cgroup cha |
| `256m` | **Không đặt** | Mặc định tổng RAM + swap có thể tới `512m` nếu host hỗ trợ swap | Có thể tới `256m` |
| `256m` | `256m` | Tổng bằng giới hạn RAM | **0**: chặn swap cho container |
| `256m` | `512m` | Tổng RAM + swap tối đa `512m` | Tối đa `256m` |
| `256m` | `768m` | Tổng RAM + swap tối đa `768m` | Tối đa `512m` |
| `256m` | `-1` | Giới hạn RAM vẫn là `256m`, swap không bị Docker chặn bởi tổng hạn mức | Tới mức host/cgroup cha thực tế cho phép |
| `256m` | `0` | Docker **bỏ qua giá trị 0**, coi như không đặt | Áp dụng mặc định khi có `--memory` |
| Không đặt | Một số dương | Không phải cấu hình hợp lệ/được định nghĩa đầy đủ cho giới hạn tổng | **Phải đặt --memory trước** |

**Cảnh báo quan trọng:** `--memory-swap=0` **không có nghĩa vô hiệu hóa swap**. Để yêu cầu không sử dụng swap, hãy đặt **cùng một giới hạn dương** cho `--memory` và `--memory-swap` (với kernel/runtime hỗ trợ). Tương tự, `--memory-swap=-1` **không có nghĩa RAM không giới hạn**: RAM vẫn chịu `--memory`, chỉ swap được phép nhiều hơn trong giới hạn tài nguyên thực tế.

### 3.1. Ba ví dụ ngắn

```bash
# A. Không sử dụng swap: RAM tối đa 256m, tổng RAM+swap cũng 256m.
docker run --rm --memory=256m --memory-swap=256m \
  busybox:1.36 echo no-container-swap

# B. Cho phép phần swap tối đa 256m nếu host có swap và hỗ trợ.
docker run --rm --memory=256m --memory-swap=512m \
  busybox:1.36 echo swap-allowed

# C. Không tự quyết giới hạn swap từ host, chỉ ràng buộc RAM.
docker run --rm --memory=256m --memory-swap=-1 \
  busybox:1.36 echo host-swap-policy
```

Các lệnh trên **không tạo áp lực bộ nhớ**, nên dòng output chỉ xác nhận container có thể được tạo/chạy với tùy chọn đã khai báo. Chúng **không chứng minh kernel thực sự swap trang**, cũng không tự chứng minh mọi giới hạn đã được thực thi nếu Docker cảnh báo về khả năng hỗ trợ.

### 3.2. Vì sao 256m + 512m không phải 768m?

Giả sử đặt `--memory=256m --memory-swap=512m`. Docker coi `512m` là **tổng**, nên phần swap thêm chỉ là `512m - 256m = 256m`. Một container có thể không dùng hết RAM, vẫn swap một số trang theo quyết định của kernel; giới hạn này là ràng buộc tổng/swap, không phải chỉ áp dụng “sau khi dùng hết đúng 256m RAM”.

## 4. Điều kiện hỗ trợ quyết định cấu hình có hiệu lực hay không

Giới hạn swap của Docker là yêu cầu gửi xuống Linux container runtime và **memory controller của kernel**, không phải một bộ nhớ ảo do Docker tự cấp riêng. Trước khi thiết kế một chính sách cần swap, phải kiểm tra **đúng Docker daemon đang chạy container**.

| Điều kiện | Nếu thiếu hoặc khác kỳ vọng |
| --- | --- |
| Linux kernel có memory cgroup và swap control/accounting phù hợp | Docker có thể cảnh báo **No swap limit support**, không áp dụng đầy đủ giới hạn |
| Host hoặc Linux VM có swap khả dụng | Dù cho phép swap bằng CLI, thực tế không có nơi để swap trang |
| Cgroup hierarchy và parent limits không chặn swap | Container có thể bị giới hạn thấp hơn tham số bạn đặt |
| Docker daemon, container runtime và kernel hỗ trợ option tương ứng | Có thể xảy ra cảnh báo, lỗi hoặc khác biệt khi dùng `--memory-swappiness` |
| Host còn đủ disk/memory, I/O không bị nghẽn | Swap nặng có thể làm độ trễ tăng rất lớn, dù chưa OOM |
| Quyền cấu hình Docker daemon/rootless/user namespace phù hợp | Một số cgroup controller không được ủy quyền hoặc không có tác dụng như mong đợi |
| Môi trường chạy Linux container | Hướng dẫn cgroup Linux không tự áp dụng cho Windows containers |

### 4.1. Kiểm tra Docker daemon, cgroup và cảnh báo

```bash
docker version
docker context show
docker info

# Trên Linux/Bash, lọc thông tin đáng quan tâm nếu cần.
docker info 2>&1 | grep -Ei 'cgroup|swap|rootless|warning'
```

Trong `docker info`, chú ý phiên bản cgroup, cgroup driver, security/rootless và cảnh báo dạng `WARNING: No swap limit support`. **Đừng kết luận chắc chắn có swap** chỉ vì không xuất hiện warning: cũng phải xác minh host có swap và kernel đang dùng các controller phù hợp.

Để lấy version cgroup qua Docker API:

```bash
docker info --format 'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}}'
```

Nếu Docker CLI kết nối daemon từ xa, các thông tin trên mô tả **daemon từ xa**, không nhất thiết là kernel và swap trên laptop đang chạy CLI. Với Docker Desktop, daemon chạy bên trong Linux VM/WSL backend; phải xét tài nguyên của lớp VM đó.

### 4.2. Kiểm tra swap của host/VM

Trên máy Linux chạy Docker daemon (không phải container bất kỳ):

```bash
free -h
cat /proc/swaps
swapon --show
```

Nếu container chạy trong Docker Desktop/WSL VM, lệnh `free` ở terminal của host macOS hoặc Windows **không phản ánh trực tiếp** giới hạn swap mà Linux kernel của Docker daemon thấy. Cần xem cấu hình VM/WSL và số liệu phía daemon.

**Không thay đổi swapfile, cgroup kernel parameters hoặc bootloader ngay trong bài lab.** Nếu thấy cảnh báo hỗ trợ, ghi nhận hệ điều hành, kernel, Docker/cgroup version và chuyển cho người quản trị môi trường. Đổi tham số GRUB/WSL hoặc bật swap trên máy dùng chung cần đánh giá rủi ro và áp dụng quy trình vận hành riêng.

### 4.3. Cgroup v1 và cgroup v2 không có cùng tên file hoặc ý nghĩa

| Quan sát | Cgroup v1 | Cgroup v2 |
| --- | --- | --- |
| Memory hard limit | `memory.limit_in_bytes` | `memory.max` |
| Giới hạn liên quan swap | `memory.memsw.limit_in_bytes` có thể thể hiện **RAM+swap** khi hỗ trợ | `memory.swap.max` giới hạn **chỉ swap** |
| Mức memory đang dùng | `memory.usage_in_bytes` | `memory.current` |
| Mức swap đang dùng | Phải diễn giải qua thống kê cgroup v1 phù hợp; không lấy nhầm một trường làm tổng/riêng | `memory.swap.current` |
| Sự kiện OOM | Các counter/notification cgroup v1 | `memory.events` (bao gồm `oom`, `oom_kill`) |
| Mức độ hỗ trợ | Phụ thuộc swap accounting và kernel configuration | Phụ thuộc memory/swap controller cùng ủy quyền cgroup |

**Rất quan trọng:** Với Docker `--memory=256m --memory-swap=512m`, trên cgroup v2 thường quan sát `memory.max=268435456` và `memory.swap.max=268435456` (256 MiB cho **riêng swap**). **Đừng báo lỗi cấu hình chỉ vì cgroup v2 hiển thị `memory.swap.max` khác 512 MiB**. Docker CLI dùng giới hạn tổng, kernel cgroup v2 dùng giới hạn swap tách riêng.

Các file pseudo-filesystem này có thể nằm ở đường dẫn khác nhau tùy cgroup namespace, chế độ runtime và kernel; không hardcode đường dẫn sâu bên dưới `/sys/fs/cgroup/docker/CONTAINER_ID` như một quy tắc chung.

## 5. Bài lab an toàn: so sánh cấu hình mà không cố tình OOM

Tạo ba container `busybox` đang chạy `sleep` để xem Docker HostConfig và cgroup. Chúng chỉ chiếm lượng bộ nhớ rất nhỏ, không cấp phát hàng trăm MiB.

### 5.1. Tạo container với ba chính sách swap

```bash
docker run -d --name swap-lab-block \
  --memory=256m --memory-swap=256m \
  busybox:1.36 sleep 3600

docker run -d --name swap-lab-limited \
  --memory=256m --memory-swap=512m \
  busybox:1.36 sleep 3600

docker run -d --name swap-lab-default \
  --memory=256m \
  busybox:1.36 sleep 3600
```

Nếu Docker báo kernel không hỗ trợ swap limit hoặc không tạo được container, **dừng tại bước đó** và đọc thông báo; không ép chạy lệnh gây áp lực bộ nhớ để cố chứng minh tính năng. Tránh dùng cùng tên với container khác đang tồn tại.

### 5.2. Đọc đúng giá trị cấu hình đã gửi cho Engine

```bash
docker inspect --format \
  'name={{.Name}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}' \
  swap-lab-block

docker inspect --format \
  'name={{.Name}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}' \
  swap-lab-limited

docker inspect --format \
  'name={{.Name}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}' \
  swap-lab-default
```

`.HostConfig.Memory` và `.HostConfig.MemorySwap` là các giá trị bytes/đặc biệt trong **cấu hình Docker của container**. Với `256m` và `512m`, giá trị bytes thường tương ứng `268435456` và `536870912`. Nếu `MemorySwap=0` ở trường hợp không chỉ định, đó có thể là **giá trị cấu hình “unset”**; **không suy ra container không được dùng swap**.

### 5.3. Đọc giới hạn kernel (Linux cgroup v2)

Trên hệ thống có **cgroup v2**, có thể kiểm tra read-only các file tương ứng từ trong container:

```bash
docker exec swap-lab-block sh -c \
  'for f in memory.max memory.swap.max memory.current memory.swap.current; do if [ -r "/sys/fs/cgroup/$f" ]; then printf "%s=" "$f"; cat "/sys/fs/cgroup/$f"; fi; done'

docker exec swap-lab-limited sh -c \
  'for f in memory.max memory.swap.max memory.current memory.swap.current; do if [ -r "/sys/fs/cgroup/$f" ]; then printf "%s=" "$f"; cat "/sys/fs/cgroup/$f"; fi; done'

docker exec swap-lab-default sh -c \
  'for f in memory.max memory.swap.max memory.current memory.swap.current; do if [ -r "/sys/fs/cgroup/$f" ]; then printf "%s=" "$f"; cat "/sys/fs/cgroup/$f"; fi; done'
```

Khi cgroup v2 được áp dụng đầy đủ, giá trị `memory.swap.max` mong đợi tương ứng:

| Container | `memory.max` | `memory.swap.max` |
| --- | --- | --- |
| `swap-lab-block` | Khoảng 256 MiB theo bytes | `0` |
| `swap-lab-limited` | Khoảng 256 MiB | Khoảng 256 MiB (phần swap riêng) |
| `swap-lab-default` | Khoảng 256 MiB | Thường khoảng 256 MiB theo mặc định Docker; cần kiểm tra hỗ trợ thật |

Đây là **kỳ vọng cấu hình**, không phải output đã đo trên máy của bạn. `memory.swap.current` nhiều khả năng là `0` vì workload `sleep` hầu như không dùng bộ nhớ. **Không bắt buộc phải thấy swap > 0 để xác minh Docker đã thiết lập giới hạn**.

Nếu các file trên không tồn tại, bạn có thể đang ở cgroup v1, namespace khác hoặc một runtime không hỗ trợ file đó. Xem `docker info` rồi chọn đường dẫn/metric phù hợp; **không tự coi “không có file” là “không có memory limit”**.

### 5.4. Quan sát mức dùng mà không gây áp lực

```bash
docker stats --no-stream swap-lab-block swap-lab-limited swap-lab-default

# Trên cgroup v2, theo dõi sự kiện OOM của container tương ứng nếu file tồn tại.
docker exec swap-lab-limited sh -c \
  'if [ -r /sys/fs/cgroup/memory.events ]; then cat /sys/fs/cgroup/memory.events; fi'
```

Lệnh `docker stats` là cách nhanh để xem memory, CPU và I/O. Tuy nhiên Docker CLI trên Linux có thể điều chỉnh cột memory để loại trừ một phần cache; nó **không hiển thị đầy đủ các chỉ số swap-in/swap-out, page fault hay memory pressure**. Muốn đánh giá swap thật sự, phải kết hợp số liệu cgroup, kernel/host và application latency.

### 5.5. Dọn lab đúng phạm vi

```bash
docker rm -f swap-lab-block swap-lab-limited swap-lab-default
```

Nếu một container không được tạo do lỗi hỗ trợ kernel, Docker có thể báo tên không tồn tại khi dọn; chỉ xóa đối tượng của lab. Không dùng `docker system prune` để dọn các container này.

## 6. --memory-swappiness: xu hướng swap khác hạn mức swap

`--memory-swappiness` nhận giá trị từ `0` đến `100` khi môi trường hỗ trợ. Đây là **tuning policy** đối với anonymous pages, không phải lượng swap bổ sung:

- `0`: Docker mô tả là tắt anonymous page swapping trong phạm vi cgroup được hỗ trợ.
- `100`: cho kernel mức độ sẵn sàng swap anonymous pages cao hơn theo chính sách tương ứng.
- Không đặt: hành vi mặc định thường được kế thừa từ host/parent policy.

Ví dụ cú pháp:

```bash
docker run --rm \
  --memory=256m --memory-swap=512m \
  --memory-swappiness=0 \
  busybox:1.36 echo configured
```

**Đừng hiểu `swappiness=0` và `--memory-swap=256m` là cùng một chính sách.** Giá trị swappiness cố điều chỉnh xu hướng thay thế trang; giới hạn tổng bằng RAM là cách yêu cầu **không có swap budget** cho container. Một số chế độ cgroup v2, rootless và runtime có thể không hỗ trợ áp dụng tham số swappiness theo cách của cgroup v1; phải **kiểm tra cảnh báo/tính năng thực tế**, không chỉ đọc `docker inspect`.

### 6.1. Nên chọn swappiness bao nhiêu?

Không có một con số đúng cho mọi workload. Cache/build tasks có thể chấp nhận swap tốt hơn API cần độ trễ thấp; database có tuning/buffer cache riêng, đôi khi cần kiểm soát swap chặt để tránh truy cập đĩa bất ngờ. Mọi thay đổi nên dựa trên workload profile, memory pressure và p95/p99 latency, được thử nghiệm trước khi triển khai.

**Không tự chọn `100` chỉ để tránh OOM**: nhiều trang bị swap có thể làm hiệu năng sụp giảm (thrashing) dù container không bị kill. Tăng RAM hoặc tối ưu memory footprint thường là giải pháp tốt hơn khi workload liên tục vượt bộ nhớ được cấp.

## 7. OOM: khi swap không đủ hoặc không hoạt động

Nếu tiến trình phân bổ bộ nhớ vượt khả năng reclaim/swap trong giới hạn kernel, một hoặc nhiều tiến trình có thể bị kernel OOM-kill. Điều này có thể biểu hiện bằng:

- Container dừng đột ngột; trong một số trường hợp exit code là `137` (SIGKILL). **Mã 137 không tự chứng minh OOM**, vì một thao tác kill cưỡng bức cũng có thể tạo cùng mã.
- `.State.OOMKilled=true` khi Docker ghi nhận OOM kill cho container, nhưng trường hợp có nhiều process hoặc OOM ở tầng host/cgroup khác cần thêm log/sự kiện.
- Trong cgroup v2, `memory.events` có thể tăng counter `oom`, `oom_kill`; `memory.swap.events` có thể báo chạm giới hạn swap hoặc thất bại cấp phát.
- Host có thể thấy áp lực bộ nhớ và swap I/O tăng, latency tăng trước khi có OOM.

Các lệnh kiểm tra khi có sự cố:

```bash
docker ps -a
docker inspect --format \
  'name={{.Name}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  CONTAINER_NAME
docker logs --tail 100 CONTAINER_NAME
docker stats --no-stream CONTAINER_NAME
```

Thay `CONTAINER_NAME` bằng tên container thật. Khi container đã dừng, `docker stats` có thể không trả số liệu; cần metrics lịch sử từ monitoring, kernel logs (nếu có quyền), OOM events, incident timeline và cgroup stats còn khả dụng.

### 7.1. Vì sao không nên tắt OOM killer?

Docker và kernel sử dụng OOM killer để giải phóng bộ nhớ khi hệ thống không thể tiếp tục cấp phát an toàn. Dùng `--oom-kill-disable` không phải cách khắc phục gốc rễ. Trong một số điều kiện, nó có thể khiến hệ thống/host mất khả năng phản ứng, tăng rủi ro lan lỗi sang workload khác. Chỉ cân nhắc dưới quy trình quản trị rõ ràng, kèm hard memory limit, giám sát và phân tích rủi ro.

**Biện pháp ưu tiên:** đo peak memory/working set, xử lý memory leak, tối ưu batching/concurrency, đặt hard limit phù hợp, kiểm soát request size, dự phòng đủ RAM host và thiết kế restart/retry/throttling hợp lý. Swap là bộ đệm có điều kiện, **không phải phương án thay thế quản trị memory**.

## 8. Docker Desktop, WSL 2, VM và môi trường remote

Một laptop có Docker Desktop không giống hoàn toàn Linux host cài Docker Engine trực tiếp. Với Linux containers, Docker Engine thường nằm trong **Linux VM hoặc WSL 2 utility VM**; swap mà container có thể sử dụng do lớp Linux đó quyết định.

| Môi trường | Swap và memory chịu chi phối bởi | Kiểm tra gì trước? |
| --- | --- | --- |
| Docker Engine trực tiếp trên Linux | Kernel Linux, swap device/file, cgroup, daemon | `docker info`, `/proc/swaps`, cgroup version/limits |
| Docker Desktop macOS/Linux/Windows dùng backend VM riêng | Tài nguyên và swap của Docker Desktop VM | Docker Desktop Settings → Resources, cấu hình VM, `docker info` |
| Docker Desktop dùng WSL 2 backend | Memory/swap của WSL 2 utility VM, thường qua cấu hình WSL ở Windows | WSL version, `.wslconfig` của Windows host, Docker info |
| Docker daemon ở máy remote | Kernel, cgroup và swap của **remote Docker host** | `docker context show`, kiểm tra daemon đích |
| Rootless Docker hoặc container trong môi trường CI lồng nhau | Mức ủy quyền cgroup, controller của parent và runner | CgroupVersion, cgroup driver, rootless, log/warnings |
| Windows container mode | Cơ chế memory/container khác Linux | Không áp nguyên file cgroup Linux vào Windows container |

Trong Docker Desktop dùng WSL 2, giới hạn `memory` và `swap` của VM có thể do cấu hình WSL quyết định thay vì thanh điều chỉnh trong Docker Desktop. Trên Docker Desktop dùng một VM khác, Settings → Resources có thể cung cấp giới hạn RAM/swap riêng. **Không suy từ UI của một nền tảng áp lên mọi nền tảng**; các phiên bản/driver có thể có giao diện và khả năng khác nhau.

### 8.1. Điều chỉnh VM không thay thế giới hạn container

Nếu Docker Desktop VM có tối đa 4 GiB RAM, điều đó giới hạn tổng tài nguyên VM, **không tự gán 4 GiB cho mỗi container như một ngân sách riêng biệt**. Ngược lại, `--memory=256m` giới hạn container theo Docker nhưng không bổ sung bộ nhớ vượt trần VM. Nếu toàn bộ VM thiếu tài nguyên, nhiều container cùng chịu ảnh hưởng.

Đừng sửa cấu hình swap của host/VM chỉ để “làm bài lab chạy được” trên máy chung. Tách **yêu cầu ứng dụng**, **ngân sách từng container**, **nguồn swap host** và **giới hạn VM** thành các hạng mục kiểm tra riêng.

## 9. Cấu hình với Docker Compose

Docker Compose có các trường liên quan đến giới hạn bộ nhớ cho service, gồm `mem_limit`, `memswap_limit`, `mem_swappiness` trong phạm vi platform/Compose implementation hỗ trợ.

Ví dụ `compose.yaml` cho workload demo nhỏ, cố ý **không cần swap**:

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    mem_limit: 256m
    memswap_limit: 256m
    # Chỉ thêm mem_swappiness nếu runtime hiện hành hỗ trợ rõ ràng.
```

Chạy trong thư mục chứa đúng file Compose lab:

```bash
docker compose config
docker compose up -d

docker inspect --format \
  'Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}}' \
  "$(docker compose ps -q worker)"

docker compose down
```

**Cách đọc:** `mem_limit=256m` ứng với hard memory limit; `memswap_limit=256m` cùng giá trị với RAM nên yêu cầu không dùng swap, nếu backend có hỗ trợ. Khi muốn cho swap 256 MiB, cấu hình `memswap_limit: 512m` cùng `mem_limit: 256m`.

Đối với `deploy.resources.limits.memory` trong Compose Deploy Specification, nếu sử dụng đồng thời với `mem_limit` phải giữ **nhất quán**, tránh phát sinh xung đột cấu hình. Hỗ trợ thực thi và validation có thể khác nhau theo Compose, Swarm hoặc platform; luôn dùng `docker compose config` và `docker inspect` để xác minh sau khi service được tạo.

### 9.1. Compose không thể tự bật swap trên host

Thêm `memswap_limit` vào Compose không tạo swapfile hoặc bật swap accounting trong kernel. Khi chuyển project sang Docker host khác, cùng file `compose.yaml` có thể cho kết quả khác nếu host không có swap hoặc không hỗ trợ tính năng.

Do đó, kèm deployment manifest nên có **minimum environment requirements**: Linux kernel/cgroup tương thích, RAM/VM quota, swap capacity, memory monitoring và cơ chế rollback khi giới hạn thực tế không đúng kỳ vọng.

## 10. Quan sát và hiệu năng: không chỉ nhìn docker stats

Để quyết định có nên cho phép swap, cần nhìn đồng thời:

| Tín hiệu | Nguồn/công cụ | Điều nó gợi ý |
| --- | --- | --- |
| Memory đang dùng và limit | `docker stats`, cgroup memory stats | Container gần hard limit hay không |
| Swap đang dùng | `memory.swap.current` trên cgroup v2, metric host/cgroup khác | Workload thực sự chuyển trang sang swap hay chưa |
| Swap limit và sự kiện vượt limit | `memory.swap.max`, `memory.swap.events` | Kernel cho phép tới đâu, có lần bị chặn swap |
| OOM events | `memory.events`, Docker state và kernel logs | Có reclaim thất bại hoặc process bị kill |
| Swap I/O, page-in/page-out | `vmstat` hoặc host observability | Áp lực swap/độ trễ do I/O |
| Memory PSI (Linux hỗ trợ) | `memory.pressure` | Tỉ lệ thời gian workload bị stall do memory pressure |
| Application latency/throughput | Metrics ứng dụng, APM, logs | Swap có làm p95/p99 tăng hoặc throughput giảm không |
| Disk/swap backing storage | Host/VM metrics | Swap có cạnh tranh I/O với database, log, image layers không |

**Ví dụ:** Container A không có OOM và dùng swap khoảng 100 MiB, nhưng endpoint p99 tăng gấp nhiều lần do page fault liên tục. Đó không phải thành công chỉ vì “container chưa bị kill”. Ngược lại, một container dùng rất ít memory có thể có `memory.swap.current=0` mặc dù swap limit được cấu hình và host có swap.

Trên Linux, Docker CLI có thể trừ inactive file cache khỏi cột memory usage, vì vậy **chênh lệch số liệu giữa `docker stats` và `memory.current` không nhất thiết là bug**. Các chỉ số phải được hiểu theo phiên bản cgroup và cách hiển thị của công cụ.

## 11. Các sai lầm và lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `--memory=256m --memory-swap=512m` được diễn giải là “512m swap” | Nhầm tổng và phần swap | Tính `512m - 256m = 256m` swap |
| Đặt `--memory-swap=0` để tắt swap | Docker coi giá trị 0 là unset | Đặt memory-swap **bằng** memory, sau đó kiểm tra cgroup |
| Cấu hình `--memory-swap=-1` nhưng swap vẫn không dùng được | Host không có swap, parent cgroup hạn chế hoặc runtime thiếu hỗ trợ | Kiểm tra host/VM swap, cgroup, warning và quyền |
| `WARNING: No swap limit support` | Kernel hoặc memory swap accounting chưa sẵn sàng | Xác minh Docker info/kernel, liên hệ quản trị host, không giả định limit có hiệu lực |
| Docker info không có warning nhưng container không swap | Có thể không có pressure, không có host swap hoặc swappiness/policy không cần swap | Xem host swap, cgroup swap current, workload và metrics lịch sử |
| Cgroup v2 hiển thị `memory.swap.max` nhỏ hơn `--memory-swap` | File cgroup v2 là **swap-only**; Docker CLI là **RAM+swap** | So sánh `S - M`, không đối chiếu nguyên số tổng |
| `free -h` trong container báo swap rất lớn | Công cụ có thể hiển thị swap của host | Không dùng `free` trong container làm kết luận về container swap allowance |
| `docker inspect MemorySwap=0` | Giá trị cấu hình unset, không phải no-swap | Xem cgroup thực, chính sách mặc định và `--memory` |
| Container exit 137 | Có thể OOM kill **hoặc** SIGKILL vì lý do khác | Kiểm tra `.State.OOMKilled`, events, kernel/app logs |
| Swap làm hệ thống rất chậm | Thrashing và disk I/O cao | Giảm áp lực memory, tối ưu workload, tăng RAM hoặc đặt swap limit phù hợp |
| `--memory-swappiness` không hoạt động như mong đợi | Controller/cgroup v2/runtime không hỗ trợ đầy đủ | Xác minh môi trường; không dùng flag để thay thế hard swap limit |
| Cấu hình trên Docker Desktop không giống Linux host | Kernel thực chạy trong VM/WSL backend | Kiểm tra tài nguyên Linux VM/WSL, Docker context và daemon |
| Compose báo xung đột resource limits | `mem_limit` không nhất quán với `deploy.resources.limits.memory` | Giữ cấu hình nhất quán, dùng `docker compose config` |
| Tmpfs tăng mà memory container bị áp lực | Tmpfs/shmem tiêu thụ memory và có thể tương tác với swap | Giới hạn tmpfs size, quan sát cgroup, tránh lưu dữ liệu quá lớn |
| Container rootless bỏ qua limit | Cgroup controller không được ủy quyền hoặc cấu hình runtime giới hạn | Kiểm tra rootless, cgroup driver/version và giới hạn từ cgroup cha |

### 11.1. Quy trình chẩn đoán có thứ tự

```mermaid
flowchart TD
    A["Memory/swap không đúng kỳ vọng"] --> B["Đọc --memory, --memory-swap và HostConfig"]
    B --> C{"Docker info có warning?"}
    C -->|"Có"| D["Kiểm tra kernel/cgroup/daemon support"]
    C -->|"Không"| E{"Host/VM có swap và controller phù hợp?"}
    E -->|"Không"| F["Thiếu tài nguyên hoặc hỗ trợ môi trường"]
    E -->|"Có"| G["Kiểm tra cgroup memory.max và memory.swap.max"]
    G --> H{"Giới hạn có đúng không?"}
    H -->|"Không"| I["Kiểm tra parent cgroup, rootless, VM và runtime"]
    H -->|"Có"| J["Xem memory.current, swap.current, events, latency"]
    J --> K["Đánh giá policy, memory footprint, capacity"]
```

## 12. Lưu ý bảo mật và vận hành swap

**Dữ liệu nhạy cảm:** Các trang memory từng chứa bí mật có thể được ghi vào swap backing storage tùy cơ chế và chính sách kernel. Không coi swap là một nơi tự động được mã hóa và xóa an toàn. Với hệ thống nhạy cảm, cần đánh giá chính sách mã hóa lưu trữ, thời hạn tồn tại swap, khả năng tạo dump, memory locking và cơ chế bảo vệ secrets thích hợp.

**Giới hạn tổng thể:** Nếu mỗi container được phép swap lớn, nhiều container đồng thời vượt RAM sẽ có thể gây áp lực lên toàn bộ host/VM, làm tăng latency và I/O. Swap quota của từng container **không đồng nghĩa swap dung lượng đó đã được bảo đảm**; lập kế hoạch tổng số container, mức peak và tài nguyên thực.

**Chọn theo yêu cầu SLO:** Với API/database cần đáp ứng nhanh, có thể muốn ngăn swap hoặc giới hạn rất chặt; với background jobs có thể cho phép swap có kiểm soát. Mọi lựa chọn phải được benchmark dưới tải thực tế, có metric và ngưỡng cảnh báo.

**Không thay đổi kernel khi chưa được phép:** Tài liệu Docker có hướng dẫn cho một số Linux host về swap accounting, nhưng đây là việc quản trị hệ điều hành và có thể đòi reboot. Với workstation, Docker Desktop, CI runners hoặc shared server, cần phối hợp người vận hành, không tự thay GRUB/WSL settings để hoàn thành một bài tập Docker.

**Kế hoạch ứng phó:** Khi cảnh báo memory pressure hoặc swap I/O kéo dài, ưu tiên giảm tải, hạ concurrency, rollback một bản phát hành gây leak hoặc tăng capacity đúng quy trình. Đừng chỉ tăng swap thêm cho đến khi hết disk.

## 13. Bài tập thực hành và câu hỏi tự kiểm tra

### 13.1. Bài tập có thể làm mà không gây OOM

1. Chạy `docker info`, ghi lại cgroup version, driver và có/không warning swap. Xác định daemon của bạn là Linux host, Docker Desktop VM/WSL hay remote host.
2. Giả sử host hỗ trợ swap: điền phần swap cho các cặp `M=256m, S=256m`; `M=256m, S=512m`; `M=256m, S=768m`.
3. Tạo ba container ở mục 5, dùng `docker inspect` ghi chính xác `Memory` và `MemorySwap`. Giải thích `MemorySwap=0` khi không cấu hình.
4. Nếu cgroup v2 có file tương ứng, đọc `memory.max` và `memory.swap.max` của mỗi container. So sánh với công thức Docker `S − M`.
5. Xem `docker stats --no-stream`, `memory.swap.current` và `memory.events`. Giải thích vì sao workload `sleep` không nhất thiết tạo ra swap usage.
6. Tạo Compose service với `mem_limit: 256m` và `memswap_limit: 256m`, kiểm tra `docker compose config` và Docker inspect, rồi dọn service.
7. Viết bảng yêu cầu môi trường cho một API nhạy latency: RAM, swap, Docker daemon, cgroup support, monitoring và ngưỡng cảnh báo.
8. So sánh rủi ro nếu đặt `--memory-swap=-1` cho 20 containers trên host ít RAM với lựa chọn không cho swap. Không cần chạy stress test trên host thật.

### 13.2. Câu hỏi suy luận

1. Vì sao `--memory-swap=512m` khi đi cùng `--memory=256m` chỉ cho phép tối đa 256m swap theo mô hình Docker?
2. `--memory-swap=0`, `--memory-swap=256m` và `--memory-swap=-1` khác nhau thế nào khi `--memory=256m`?
3. Chỉ đặt `--memory=256m` mà bỏ `--memory-swap` thì Docker áp dụng chính sách mặc định nào nếu host có swap?
4. Vì sao `memory.swap.max` trên cgroup v2 khác tổng `MemorySwap` trong Docker inspect?
5. `--memory-swappiness=0` và `--memory-swap=256m` có cùng ý nghĩa không?
6. Docker Desktop dùng WSL 2 backend: swap thực sự được cấu hình ở lớp nào? Vì sao không suy từ dung lượng swap của Windows host?
7. Vì sao container exit code `137` không tự chứng minh đã OOM?
8. `docker stats` có đủ để kết luận một container đã swap nhiều trang không? Bạn cần theo dõi thêm gì?
9. Vì sao một container có cấu hình swap cao vẫn có thể OOM hoặc chậm nghiêm trọng?
10. Với workload xử lý dữ liệu nhạy cảm, những rủi ro nào cần xét trước khi cho phép các trang memory bị swap?
11. Tại sao `memswap_limit` trong Compose không tự tạo swapfile trên Docker host?
12. Bạn sẽ xử lý ra sao nếu `docker info` hiển thị `WARNING: No swap limit support` trên một server đang chạy production?

## 14. Tóm tắt quyết định cấu hình

| Nhu cầu | Cấu hình tham khảo khi môi trường hỗ trợ | Điều kiện quyết định |
| --- | --- | --- |
| Không dùng swap cho container | `--memory=256m --memory-swap=256m` | Kernel/cgroup thực thi swap limit; còn phải theo dõi OOM |
| Cho phép một phần swap có kiểm soát | `--memory=256m --memory-swap=512m` | Host có swap, controller hỗ trợ, chấp nhận latency |
| Để Docker áp dụng mặc định khi chỉ đặt RAM | `--memory=256m` | Thường cho tối đa 256m swap nếu host có swap; **đừng nhầm là no-swap** |
| Không áp Docker swap budget hữu hạn | `--memory=256m --memory-swap=-1` | Host/VM/cgroup cha vẫn giới hạn; thận trọng với multi-tenant |
| Không cần dữ liệu persistent ở tmpfs | `--tmpfs /run/cache:size=16m` | Tmpfs tiêu thụ memory và có thể chịu swap; không thay thế cấu hình swap |

**Kết luận:** Luôn hỏi **(1) Docker nhận cấu hình gì, (2) kernel thực thi được gì, (3) host/VM có tài nguyên thật không, (4) hiệu năng ứng dụng ra sao**. Một dòng `--memory-swap` chỉ trả lời câu hỏi đầu tiên; vận hành an toàn đòi kiểm chứng cả bốn.

## Tài liệu tham khảo

- [Docker Docs — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): ý nghĩa `--memory`, `--memory-swap`, `--memory-swappiness`, cảnh báo swap support và OOM.
- [Docker Docs — Running containers](https://docs.docker.com/engine/containers/run/): runtime flags và quy tắc các tổ hợp giới hạn RAM/swap.
- [Docker Docs — Troubleshooting the Docker daemon](https://docs.docker.com/engine/daemon/troubleshoot/): kernel swap limit support và hướng dẫn quản trị hệ thống tùy Linux distribution.
- [Docker Docs — Runtime metrics](https://docs.docker.com/engine/containers/runmetrics/): thống kê bộ nhớ và cgroups khi quan sát container.
- [Docker CLI — docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): cột memory, cách CLI trừ cache và các giới hạn quan sát.
- [Docker Compose specification — memswap_limit](https://docs.docker.com/reference/compose-file/container-spec/#memswap_limit): `mem_limit`, `memswap_limit` và `mem_swappiness`.
- [Docker Desktop — Settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): giới hạn memory/swap của Docker VM và khác biệt WSL 2 backend.
- [Docker Desktop — WSL 2 backend](https://docs.docker.com/desktop/features/wsl/): cấu trúc WSL 2 và nơi Docker Engine chạy trên Windows.
- [Linux kernel — Control Group v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html): ý nghĩa `memory.max`, `memory.swap.max`, `memory.swap.current` và `memory.events`.

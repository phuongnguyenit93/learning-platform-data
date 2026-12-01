# Lab gây tải để quan sát CPU throttling, giới hạn bộ nhớ và trạng thái OOM

Trong chương **Bài thực hành tổng hợp và đánh giá năng lực nền tảng**, bài học này hướng dẫn tạo tải có kiểm soát để quan sát cách container bị giới hạn CPU, giới hạn bộ nhớ và phản ứng khi chạm ngưỡng memory limit. Người học sẽ so sánh container không giới hạn với container có CPU quota, đọc số liệu từ Docker và cgroup, tạo một tình huống vượt memory limit trong phạm vi lab, rồi phân biệt OOM kill với các nguyên nhân container dừng khác.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Lab này tập trung vào cgroups: CPU controller điều tiết thời gian CPU, memory controller giới hạn lượng bộ nhớ, và kernel ghi nhận các sự kiện reclaim/OOM để operator giải thích hành vi của workload.

## 1. Mục tiêu và kết quả cần quan sát

Sau bài thực hành, người học có thể:

- Đặt giới hạn CPU và phân biệt CPU quota với CPU shares và CPU affinity.
- Quan sát CPU throttling qua `docker stats` và cgroup `cpu.stat`.
- Đặt hard memory limit và hiểu ý nghĩa của memory reservation.
- Phân biệt memory limit với tổng giới hạn memory-plus-swap.
- Quan sát memory usage, memory events và OOM kill.
- Phân biệt trạng thái `OOMKilled`, exit code 137 và các nguyên nhân dừng container khác.
- So sánh số liệu Docker CLI, `docker inspect` và cgroup filesystem.
- Thu hồi container, image và tài nguyên lab sau khi ghi nhận kết quả.

Lab sử dụng workload ngắn, container riêng và giới hạn tài nguyên nhỏ. Không tạo áp lực bộ nhớ lên toàn host, không cố làm cạn RAM của máy và không dùng container production làm đối tượng thử nghiệm.

## 2. Cgroups điều khiển tài nguyên container

Container sử dụng các cơ chế kernel Linux như namespaces và cgroups. Namespace cô lập góc nhìn về process, network, mount và các tài nguyên khác; cgroups tổ chức process thành nhóm để theo dõi và áp dụng giới hạn tài nguyên.

Với bài này, hai controller quan trọng là:

- **CPU controller:** quy định lượng thời gian CPU một cgroup có thể sử dụng trong mỗi chu kỳ, hoặc trọng số tương đối khi cạnh tranh CPU.
- **Memory controller:** theo dõi và giới hạn memory được tính cho cgroup; khi chạm giới hạn, kernel có thể reclaim memory hoặc kích hoạt OOM handling trong cgroup.

```mermaid
flowchart TD
    DOCKER[Docker CLI / Compose]
    ENGINE[Docker Engine]
    CG[Linux cgroups]
    CPU[CPU controller: quota / weight]
    MEM[Memory controller: limit / events]
    PROC[Container processes]
    METRICS[Docker stats / inspect / cgroup files]
    DOCKER --> ENGINE --> CG
    CG --> CPU
    CG --> MEM
    CPU --> PROC
    MEM --> PROC
    PROC --> METRICS
    CPU --> METRICS
    MEM --> METRICS
```

Docker CLI là lớp giao diện cấu hình và quan sát. Các giới hạn thực tế được thực thi bởi kernel Linux nơi Docker Engine chạy. Trên Docker Desktop, Linux Engine chạy bên trong VM/WSL2, vì vậy còn có giới hạn CPU/RAM của chính VM. Container limit không thể làm VM có thêm tài nguyên so với mức được cấp cho Docker Desktop.

## 3. Chuẩn bị môi trường lab

### 3.1. Yêu cầu

- Docker Engine hoặc Docker Desktop đang hoạt động.
- Quyền chạy `docker build`, `docker run`, `docker inspect` và đọc cgroup từ container.
- Một ít dung lượng để build image lab.
- Không có workload quan trọng bị ảnh hưởng bởi thử nghiệm.

Trên Docker Desktop, mở phần Resources/Settings và kiểm tra CPU/RAM được cấp cho Linux VM. Không giảm RAM VM xuống mức quá thấp để cố tạo OOM; lab sẽ giới hạn memory ở cấp container.

Kiểm tra Docker context và phiên bản:

```bash
docker context show
docker version
docker info
```

Đảm bảo CLI đang nói chuyện với Docker Engine mong muốn, đặc biệt nếu máy có nhiều context hoặc remote engine.

### 3.2. Xây dựng image có công cụ stress-ng

Tạo thư mục lab riêng, sau đó tạo Dockerfile:

```dockerfile
FROM alpine:3.21

RUN apk add --no-cache stress-ng

ENTRYPOINT ["stress-ng"]
```

Build image:

```bash
docker build -t local/resource-lab:1.0 .
```

Image này chỉ chứa công cụ tạo tải. `stress-ng` cho phép tạo CPU worker và memory worker với thời lượng hữu hạn. Dùng image riêng giúp cài công cụ trước khi áp dụng giới hạn memory cho container thử nghiệm, tránh để thao tác cài package làm nhiễu số liệu.

Kiểm tra image:

```bash
docker image inspect local/resource-lab:1.0 --format '{{.Id}}'
docker run --rm local/resource-lab:1.0 --version
```

## 4. Ghi nhận baseline trước khi giới hạn

Baseline là kết quả khi workload chạy mà không áp dụng CPU/memory limit ở cấp container. Nó giúp so sánh tác động của giới hạn.

Chạy CPU workload ngắn:

```bash
docker run -d --name resource-baseline \
  local/resource-lab:1.0 \
  --cpu 2 --timeout 30s --metrics-brief
```

Quan sát:

```bash
docker stats resource-baseline
docker inspect resource-baseline --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}'
docker logs resource-baseline
```

`stress-ng --cpu 2` tạo hai CPU worker. Nếu host/VM có đủ CPU và không bị giới hạn ở tầng khác, mức CPU tiêu thụ có thể lớn hơn một core. Kết quả còn phụ thuộc số CPU khả dụng, scheduler và các workload khác.

Chờ workload kết thúc, sau đó lưu số liệu và xóa container:

```bash
docker wait resource-baseline
docker rm resource-baseline
```

Không dùng một con số CPU baseline làm chuẩn tuyệt đối cho máy khác. Hãy ghi CPU allocation của Docker Desktop/VM, số CPU host, thời gian chạy và điều kiện workload để so sánh có ý nghĩa.

## 5. Lab A — Quan sát CPU throttling bằng quota

### 5.1. CPU quota hoạt động như thế nào?

Trên Linux, CPU quota thường được thực thi bởi CFS bandwidth control. Kernel cấp một lượng thời gian CPU (`quota`) trong một chu kỳ (`period`). Khi nhóm process dùng hết quota của chu kỳ, các process có thể bị throttle cho đến chu kỳ tiếp theo.

Ví dụ:

- `period = 100000` microsecond (100 ms).
- `quota = 50000` microsecond (50 ms).
- Tỷ lệ quota tương đương khoảng 0,5 CPU trong dài hạn.

Docker cung cấp cách khai báo đơn giản:

```bash
docker run --cpus=0.5 ...
```

`--cpus=0.5` giới hạn tổng thời gian CPU tương đương nửa CPU, không có nghĩa container được ghim vào nửa core vật lý. Scheduler vẫn có thể chạy process trên các CPU khác nhau theo quota và affinity.

### 5.2. Phân biệt CPU quota, shares và cpuset

| Thiết lập | Ý nghĩa | Có phải hard CPU time limit? |
|---|---|---|
| `--cpus=0.5` | Giới hạn thời gian CPU tương đương 0,5 CPU | Có |
| `--cpu-quota` + `--cpu-period` | Cấu hình quota/period trực tiếp | Có |
| `--cpu-shares` | Trọng số tương đối khi các cgroup cạnh tranh CPU | Không phải hard cap độc lập |
| `--cpuset-cpus=0,1` | Chỉ cho phép chạy trên CPU được chỉ định | Không; giới hạn tập CPU, không đặt quota thời gian |

`--cpu-shares` thường chỉ thể hiện khi có contention giữa các nhóm. Không diễn giải shares là phần trăm CPU cố định. `cpuset` kiểm soát nơi process có thể chạy, còn quota kiểm soát lượng thời gian CPU trong chu kỳ.

### 5.3. Chạy workload với quota 0,5 CPU

```bash
docker run -d --name cpu-limited \
  --cpus=0.5 \
  local/resource-lab:1.0 \
  --cpu 2 --timeout 60s --metrics-brief
```

Hai worker cùng tranh quota 0,5 CPU. Container vẫn có thể chạy, nhưng throughput của workload CPU-bound bị giới hạn. Đây là điều tiết CPU; kernel không cần giết process khi quota bị dùng hết.

Trong khi container chạy, mở terminal khác:

```bash
docker stats cpu-limited
docker inspect cpu-limited --format '{{.HostConfig.NanoCpus}} {{.HostConfig.CpuQuota}} {{.HostConfig.CpuPeriod}}'
```

`docker stats` cho thấy CPU usage được lấy mẫu theo khoảng thời gian. Giá trị có thể dao động và không trực tiếp hiển thị số lần throttling.

### 5.4. Đọc cgroup CPU statistics

Với cgroup v2, các file thường nằm dưới `/sys/fs/cgroup` trong container:

```bash
docker exec cpu-limited sh -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat'
```

Các trường thường gặp trong `cpu.stat`:

| Trường | Ý nghĩa |
|---|---|
| `usage_usec` | Tổng CPU time đã dùng, đơn vị microsecond |
| `user_usec` | CPU time ở user mode |
| `system_usec` | CPU time ở kernel mode |
| `nr_periods` | Số chu kỳ quota đã được xử lý |
| `nr_throttled` | Số chu kỳ có throttling |
| `throttled_usec` | Thời gian process bị throttle tích lũy |

Tên/trường cụ thể phụ thuộc kernel và controller. Trên cgroup v1, `cpu.stat` thường có `nr_periods`, `nr_throttled` và `throttled_time` với đơn vị nanosecond cho trường thời gian.

`cpu.max` trong cgroup v2 có dạng:

```text
50000 100000
```

Hai giá trị lần lượt là quota và period. Giá trị `max 100000` biểu thị không đặt quota cứng cho cgroup đó. Đọc file thực tế thay vì giả định mọi máy có cùng số liệu.

### 5.5. Tính tỷ lệ throttling

Nếu lấy số liệu đầu và cuối:

```text
throttled_period_ratio = delta(nr_throttled) / delta(nr_periods)
```

Tỷ lệ này cho biết phần chu kỳ có throttling trong khoảng quan sát. Nó không phải phần trăm CPU bị mất và cũng không phải latency của request. Cần kết hợp với `throttled_usec`, CPU usage và throughput để hiểu tác động.

Nếu `nr_throttled` tăng trong khi workload CPU-bound chạy, đó là bằng chứng quota đang được sử dụng đến mức gây throttling. Nếu không tăng, có thể workload không đủ CPU-bound, thời gian quan sát quá ngắn hoặc giới hạn ở tầng khác.

### 5.6. So sánh không giới hạn và có giới hạn

Chạy cùng workload với các giới hạn khác nhau:

```bash
docker run --rm --cpus=1.0 local/resource-lab:1.0 \
  --cpu 2 --timeout 30s --metrics-brief

docker run --rm --cpus=0.5 local/resource-lab:1.0 \
  --cpu 2 --timeout 30s --metrics-brief

docker run --rm --cpus=0.25 local/resource-lab:1.0 \
  --cpu 2 --timeout 30s --metrics-brief
```

Ghi lại throughput/metrics từ `stress-ng`, CPU usage và cgroup throttling counters. Cùng thời lượng workload không bảo đảm cùng số operation hoàn tất vì quota khác nhau.

## 6. Lab B — Đặt memory limit và quan sát usage

### 6.1. Memory limit là giới hạn cứng

Docker `--memory` đặt giới hạn bộ nhớ tối đa mà container/cgroup được phép sử dụng theo cơ chế kernel. Khi gần chạm ngưỡng, kernel có thể reclaim page cache hoặc các trang có thể thu hồi. Nếu không thể giải phóng đủ bộ nhớ và cgroup vượt giới hạn, OOM handling có thể được kích hoạt.

Ví dụ:

```bash
docker run -d --name memory-limited \
  --memory=256m \
  local/resource-lab:1.0 \
  --vm 1 --vm-bytes 96m --vm-keep --timeout 60s --metrics-brief
```

Container được giới hạn 256 MiB; workload cố giữ một vùng memory 96 MiB. Đây là ví dụ tải nằm dưới giới hạn để quan sát usage mà không chủ động kích hoạt OOM.

Theo dõi:

```bash
docker stats memory-limited
docker inspect memory-limited --format '{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}}'
docker exec memory-limited sh -c 'cat /sys/fs/cgroup/memory.current; cat /sys/fs/cgroup/memory.max'
```

Trên cgroup v2:

- `memory.current`: memory hiện được tính cho cgroup.
- `memory.max`: hard limit; `max` nghĩa là không có giới hạn ở file này.
- `memory.high`: ngưỡng áp lực/reclaim nếu được cấu hình.
- `memory.stat`: phân rã các nhóm memory accounting.

Không phải mọi file đều có trên mọi kernel/cgroup mode. Nếu container dùng cgroup v1, tên file và accounting khác.

### 6.2. Memory reservation và hard limit

Docker có các tùy chọn khác nhau:

| Tùy chọn | Vai trò |
|---|---|
| `--memory` / `-m` | Hard memory limit |
| `--memory-reservation` | Soft reservation/pressure threshold theo hỗ trợ của runtime/kernel; không thay hard limit |
| `--memory-swap` | Tổng giới hạn memory + swap theo semantics Docker |
| `--oom-kill-disable` | Thay đổi hành vi OOM kill; không nên dùng trong lab này |

Reservation không phải lời hứa rằng kernel luôn dành sẵn đúng lượng RAM đó cho container. Hard limit mới là ngưỡng giới hạn chính cần đặt để ngăn một workload dùng hết bộ nhớ của host/VM.

## 7. Hiểu semantics của memory-plus-swap

Docker `--memory-swap` biểu thị tổng memory và swap mà container có thể sử dụng, không phải lượng swap bổ sung độc lập.

Ví dụ khi `--memory=128m`:

| Cấu hình | Ý nghĩa thường gặp trên Linux |
|---|---|
| Không chỉ định `--memory-swap` | Runtime dùng default liên quan đến memory limit và swap availability của host |
| `--memory-swap=128m` | Tổng memory + swap bằng memory limit; không có phần swap bổ sung cho container |
| `--memory-swap=256m` | Tổng memory + swap là 256 MiB, tức tối đa 128 MiB swap bổ sung ngoài 128 MiB memory |
| `--memory-swap=-1` | Cho phép swap không giới hạn theo khả năng host, nếu kernel/runtime hỗ trợ |

Khả năng swap còn phụ thuộc swap của host/VM và cấu hình kernel. Docker Desktop có thể có hành vi khác theo backend và phiên bản. Không suy luận container có swap chỉ từ cấu hình; kiểm tra runtime, cgroup và host.

Đối với lab OOM có thể đặt `--memory-swap` bằng `--memory` để không dành thêm swap cho container, giúp tình huống chạm memory limit dễ quan sát hơn. Chỉ thực hiện trên workload lab có thời lượng và mức cấp phát được kiểm soát.

## 8. Lab C — Quan sát memory pressure và OOM kill

### 8.1. Chuẩn bị giới hạn nhỏ, workload hữu hạn

Chỉ dùng container lab. Ví dụ memory limit 128 MiB, không có swap bổ sung, trong khi stress-ng thử giữ vùng memory lớn hơn giới hạn:

```bash
docker run -d --name memory-oom-lab \
  --memory=128m \
  --memory-swap=128m \
  local/resource-lab:1.0 \
  --vm 1 --vm-bytes 256m --vm-keep --timeout 45s --metrics-brief
```

Container được chạy detached để operator có thể đọc trạng thái trong lúc workload diễn ra. `--timeout 45s` giới hạn thời gian thử nghiệm nếu workload không bị OOM kill trước đó.

Không tăng workload tùy tiện hoặc chạy nhiều container OOM song song. Nếu Docker Desktop VM có ít RAM, giảm memory target và kiểm tra các workload khác trước khi bắt đầu.

### 8.2. Quan sát khi container còn chạy

```bash
docker stats memory-oom-lab
docker exec memory-oom-lab sh -c 'cat /sys/fs/cgroup/memory.current; cat /sys/fs/cgroup/memory.max; cat /sys/fs/cgroup/memory.events'
```

Trong cgroup v2, `memory.events` có thể ghi nhận:

| Trường | Ý nghĩa khái quát |
|---|---|
| `low` | Số lần memory thấp hơn ngưỡng low trong điều kiện reclaim liên quan |
| `high` | Số lần vượt `memory.high` và bị throttle/direct reclaim |
| `max` | Số lần usage tiến đến/vượt `memory.max` |
| `oom` | Số lần cgroup đi vào tình huống OOM |
| `oom_kill` | Số process bị OOM killer giết trong cgroup |
| `oom_group_kill` | Số lần OOM group kill nếu kernel hỗ trợ |

Các bộ đếm là counter tích lũy; cần ghi giá trị trước và sau để tính delta. Tên trường và tính sẵn có tùy kernel. Nếu container đã bị kill, `docker exec` không thể chạy; đọc số liệu trước khi kết thúc hoặc dùng cách quan sát từ host/cgroup tương ứng.

### 8.3. Kiểm tra trạng thái sau khi kết thúc

```bash
docker wait memory-oom-lab
docker inspect memory-oom-lab --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}'
docker logs memory-oom-lab
```

Nếu kernel OOM killer đã giết process trong container, `State.OOMKilled` có thể là `true` và exit code thường là 137 khi process nhận SIGKILL. Kết quả thực tế phụ thuộc kernel, runtime và process bị chọn.

Giữ container sau khi nó thoát để inspect; không thêm `--rm` trong lab OOM vì container sẽ bị xóa tự động khi kết thúc và mất một phần thông tin trạng thái cần quan sát.

## 9. Phân biệt OOM kill với exit code 137

Exit code 137 thường được diễn giải là `128 + 9`, tức process kết thúc do SIGKILL. Nhưng SIGKILL không chỉ đến từ OOM killer. Process cũng có thể bị kill thủ công hoặc runtime gửi SIGKILL sau khi hết stop grace period.

Để kết luận OOM, kết hợp nhiều dấu hiệu:

- `docker inspect` cho thấy `.State.OOMKilled` là `true`.
- Cgroup `memory.events` tăng `oom`/`oom_kill` trên cgroup v2, hoặc counter tương đương trên v1.
- Docker event có `oom` nếu Engine phát sự kiện tương ứng.
- Kernel log ghi nhận OOM killer và process bị chọn, nếu người vận hành có quyền xem.
- Workload đã tiến sát memory limit tại thời điểm sự cố.

Ví dụ kiểm tra Docker events:

```bash
docker events --since 10m --filter container=memory-oom-lab
```

Trên Linux host, kernel log có thể được xem bằng:

```bash
sudo journalctl -k --since '10 minutes ago' | grep -i -E 'oom|killed process|memory cgroup'
```

Không phải môi trường nào cũng cho phép container operator đọc kernel log. Trên Docker Desktop, log kernel của VM có thể cần công cụ/chẩn đoán riêng của Desktop.

| Quan sát | Kết luận phù hợp |
|---|---|
| Exit 137, `OOMKilled=true`, cgroup `oom_kill` tăng | Bằng chứng mạnh của OOM kill |
| Exit 137, `OOMKilled=false`, không có OOM event | Có thể là SIGKILL từ thao tác khác hoặc timeout; cần điều tra |
| Exit 143 | Thường là SIGTERM (`128 + 15`), ví dụ dừng có kiểm soát |
| Exit 1 hoặc mã khác | Ứng dụng/stress tool có thể đã thoát lỗi; đọc log và command result |
| Container còn `running`, memory gần limit | Chưa đủ bằng chứng OOM; tiếp tục quan sát usage/events |

## 10. Cgroup v1 và cgroup v2

Docker Engine có thể chạy trên host dùng cgroup v1 hoặc v2. Đường dẫn và tên metric khác nhau.

| Mục | cgroup v2 | cgroup v1 thường gặp |
|---|---|---|
| CPU quota | `cpu.max` | `cpu.cfs_quota_us`, `cpu.cfs_period_us` |
| CPU counters | `cpu.stat` | `cpu.stat` |
| Memory usage | `memory.current` | `memory.usage_in_bytes` |
| Memory hard limit | `memory.max` | `memory.limit_in_bytes` |
| Memory events | `memory.events` | `memory.failcnt`, `memory.oom_control` và kernel logs tùy cấu hình |

Trong container, thử:

```bash
docker exec cpu-limited sh -c 'test -f /sys/fs/cgroup/cgroup.controllers && echo cgroup-v2 || echo check-mounts'
docker exec cpu-limited sh -c 'mount | grep cgroup'
```

Một số image tối giản không có `grep` hoặc shell đầy đủ; có thể dùng container chẩn đoán khác hoặc đọc cgroup từ host. Trên cgroup v2, các controller có thể được tổ chức theo hierarchy thống nhất. Trên v1, controller thường có mount riêng.

Không hard-code đường dẫn cgroup host dựa trên một máy duy nhất. Runtime có thể dùng cgroup namespace, systemd hierarchy và đường dẫn khác nhau. Dùng `docker inspect` để xác định PID/container metadata và kiểm tra mount/cgroup thực tế trên host.

## 11. Diễn giải CPU throttling và memory pressure

### 11.1. CPU throttling không phải CPU starvation duy nhất

CPU quota có thể làm `nr_throttled` tăng, nhưng ứng dụng chậm cũng có thể do:

- Host/VM thiếu CPU hoặc contention từ workload khác.
- Process bị giới hạn bởi cpuset.
- Thread bị block I/O hoặc chờ lock.
- Scheduler contention hoặc CPU steal ở môi trường ảo hóa.
- CPU request/share thấp trong môi trường điều phối.

Để xác định quota là nguyên nhân, so sánh `cpu.max`/Docker config với `cpu.stat`, CPU usage và throughput trong cùng workload.

### 11.2. Memory usage không chỉ là heap của ứng dụng

Cgroup memory accounting có thể bao gồm anonymous memory, page cache và các loại memory kernel tính cho cgroup. Số liệu trong `docker stats` và cgroup file có thể khác cách trình bày hoặc cache accounting. Không kết luận ứng dụng leak chỉ từ một lần memory usage cao.

Theo dõi xu hướng:

- Usage tăng liên tục qua nhiều chu kỳ có thể gợi ý leak hoặc cache tăng.
- Usage tăng rồi ổn định có thể là warm-up/cache bình thường.
- `memory.events` tăng `high` cho thấy pressure/reclaim ở ngưỡng high nếu được cấu hình.
- `oom`/`oom_kill` tăng cho thấy đã xảy ra sự kiện OOM trong cgroup.

### 11.3. Memory limit và host OOM khác nhau

Container OOM xảy ra trong phạm vi cgroup bị giới hạn. Host OOM xảy ra khi hệ thống/VM tổng thể thiếu memory và kernel chọn process theo cơ chế OOM của host. Host OOM có thể ảnh hưởng nhiều workload, Docker daemon hoặc dịch vụ khác.

Mục tiêu lab là quan sát cgroup OOM bên trong container có giới hạn, không làm host OOM. Giữ đủ headroom cho hệ điều hành, Docker Engine và các workload khác.

## 12. Bài thực hành tổng hợp

### 12.1. Tạo bảng kết quả

Ghi lại các cột:

| Lần chạy | CPU limit | CPU workers | `nr_periods` delta | `nr_throttled` delta | Memory limit | Memory target | OOMKilled | Exit code |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| Baseline | Không đặt | 2 | | | Không đặt | — | | |
| CPU A | 1.0 | 2 | | | — | — | — | |
| CPU B | 0.5 | 2 | | | — | — | — | |
| CPU C | 0.25 | 2 | | | — | — | — | |
| Memory A | — | — | — | — | 256 MiB | 96 MiB | | |
| Memory B | — | — | — | — | 128 MiB | 256 MiB | | |

Điền số liệu thực tế, không sao chép số minh họa từ máy khác. Nếu cgroup v2 không cho phép đọc counters trong container, ghi cách lấy metric từ host hoặc đánh dấu metric không khả dụng.

### 12.2. Các bước chạy

1. Build `local/resource-lab:1.0`.
2. Chạy baseline CPU trong 30 giây và lưu throughput.
3. Chạy CPU quota 1.0, 0.5 và 0.25 lần lượt; ghi `cpu.stat` trước/sau.
4. Chạy memory workload 96 MiB với limit 256 MiB; quan sát usage.
5. Chạy memory workload 256 MiB với limit 128 MiB, swap tổng bằng 128 MiB và timeout 45 giây.
6. Quan sát `memory.events` nếu còn truy cập được; sau khi container kết thúc, inspect `OOMKilled`, exit code và logs.
7. So sánh kết quả, giải thích vì sao CPU throttling không nhất thiết kill process còn memory OOM có thể làm process bị kill.
8. Dọn container và image lab theo checklist.

Chạy tuần tự, chờ từng container kết thúc trước khi chạy lần tiếp theo. Không chạy nhiều stress workload đồng thời vì sẽ làm sai lệch kết quả và tăng rủi ro cho host/VM.

## 13. Checklist an toàn và kiểm soát lab

**Trước khi tạo tải**

- Xác nhận Docker context trỏ đến môi trường lab.
- Kiểm tra CPU/RAM của host hoặc Docker Desktop VM.
- Xác nhận không có workload production hoặc dữ liệu quan trọng trong container thử nghiệm.
- Build stress image trước khi áp dụng memory limit.
- Đặt timeout hữu hạn cho stress workload.
- Đặt memory limit nhỏ nhưng vẫn chừa headroom cho VM/host.
- Chạy một container tại một thời điểm.

**Trong khi quan sát**

- Dùng `docker stats` để quan sát CPU/memory.
- Đọc cgroup counters trước và sau để tính delta.
- Ghi rõ cgroup v1/v2 và kernel/runtime nếu biết.
- Dừng lab nếu host/VM có dấu hiệu thiếu tài nguyên ngoài dự kiến.
- Không dùng `--oom-kill-disable` để che giấu OOM trong lab.

**Sau khi chạy**

- Lưu exit code, `.State.OOMKilled`, logs và counters.
- Phân biệt OOM kill với SIGKILL/stop timeout.
- Xóa container đã kết thúc.
- Xóa image lab nếu không cần dùng lại.
- Xác nhận không còn stress process chạy nền.

## 14. Cleanup tài nguyên lab

Liệt kê container liên quan:

```bash
docker ps -a --filter name=resource-
docker ps -a --filter name=cpu-limited
docker ps -a --filter name=memory-limited
docker ps -a --filter name=memory-oom-lab
```

Xóa các container lab đã kết thúc:

```bash
docker rm resource-baseline cpu-limited memory-limited memory-oom-lab
```

Nếu container chưa dừng, kiểm tra trạng thái và dừng có kiểm soát trước khi xóa. Không dùng `docker rm -f` như bước mặc định.

Nếu image chỉ dùng cho lab và không còn container tham chiếu:

```bash
docker image rm local/resource-lab:1.0
```

Xác nhận:

```bash
docker ps -a
docker stats --no-stream
docker image ls local/resource-lab
```

Nếu build cache được giữ lại để dùng cho bài khác, ghi rõ quyết định đó. Không chạy `docker system prune -a --volumes` chỉ để dọn lab này vì lệnh có phạm vi toàn Docker Engine và có thể xóa tài nguyên của project khác.

## 15. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| CPU usage không đạt đúng 0,5 CPU | Workload không đủ CPU-bound, host/VM có giới hạn khác hoặc cách lấy mẫu khác nhau | Dùng nhiều CPU worker, quan sát đủ lâu và đọc `cpu.max`/`cpu.stat` |
| `nr_throttled` không tăng | Quota chưa bị dùng hết hoặc đang đọc sai cgroup | Kiểm tra `--cpus`, cgroup path, workload và thời gian quan sát |
| Container chậm nhưng không throttled | Chờ I/O, lock, CPU contention ở tầng khác hoặc cpuset | Quan sát process, I/O, CPU availability và host metrics |
| `memory.current` không tồn tại | Host/container dùng cgroup v1 hoặc cgroup mount khác | Kiểm tra cgroup version và đọc file v1 tương ứng |
| `docker exec` thất bại sau OOM | Container đã dừng | Dùng `docker inspect`, logs, events và host cgroup metrics |
| Exit code 137 nhưng `OOMKilled=false` | SIGKILL từ operator/runtime hoặc stop timeout | Kiểm tra Docker events, stop history và kernel logs |
| Memory usage thấp hơn memory target | Workload không giữ đủ memory, allocator chưa commit hoặc page reclaim | Kiểm tra stress-ng output và cgroup usage/events |
| Container OOM trước khi stress-ng bắt đầu | Memory limit quá thấp cho process/runtime overhead | Tăng limit cho lab hoặc giảm overhead; không tăng tải host |
| Docker Desktop VM bị chậm | Tổng tài nguyên container/VM quá thấp hoặc workload khác cạnh tranh | Dừng lab, kiểm tra VM resources và chạy tuần tự |
| `docker stats` không thể hiện throttling | Stats tập trung vào usage, không phải mọi cgroup counter | Đọc `cpu.stat` trực tiếp hoặc lấy metric từ host |
| Không thấy kernel log | Thiếu quyền hoặc Docker Desktop giấu log VM | Dùng `inspect`, cgroup events và công cụ chẩn đoán được hỗ trợ |

## 16. Câu hỏi tự đánh giá

1. Vì sao `--cpus=0.5` có thể làm workload chậm nhưng không nhất thiết làm container dừng?
2. `--cpu-shares` khác `--cpus` ở điểm nào?
3. `nr_throttled` tăng có chứng minh ứng dụng đang đạt throughput tối đa không? Vì sao?
4. `--memory-swap` biểu thị tổng memory+swap hay lượng swap bổ sung?
5. Khi `memory.max` bị chạm, kernel có thể thực hiện những bước nào trước khi OOM kill?
6. Vì sao exit code 137 một mình chưa đủ để kết luận OOM?
7. Trên cgroup v2, cần đọc những file nào để xác nhận CPU throttling và memory OOM events?
8. Docker Desktop VM limit ảnh hưởng thế nào đến kết quả lab container-level?

## 17. Kết luận

CPU quota điều tiết thời gian CPU mà cgroup có thể sử dụng trong mỗi chu kỳ. Khi workload dùng hết quota, process bị throttle và throughput giảm nhưng không tự động bị kill. Có thể xác nhận throttling bằng `cpu.stat`, đặc biệt là `nr_periods`, `nr_throttled` và `throttled_usec`, đồng thời đối chiếu cấu hình quota và workload.

Memory limit đặt ngưỡng cứng cho cgroup. Khi memory pressure vượt khả năng reclaim, kernel có thể kích hoạt OOM handling và giết process trong container. `memory.current`, `memory.max`, `memory.events`, `docker inspect` và kernel/runtime events cung cấp bằng chứng để xác định sự kiện. Exit code 137 chỉ cho biết process nhận SIGKILL, nên cần thêm bằng chứng OOM trước khi kết luận.

Một lab tốt dùng workload hữu hạn, giới hạn nhỏ, chạy tuần tự, ghi counters trước/sau và thu hồi tài nguyên sau khi hoàn tất. Cách làm này giúp người học hiểu cơ chế cgroups và đọc được dấu hiệu vận hành mà không gây cạn tài nguyên trên host hoặc ảnh hưởng workload khác.

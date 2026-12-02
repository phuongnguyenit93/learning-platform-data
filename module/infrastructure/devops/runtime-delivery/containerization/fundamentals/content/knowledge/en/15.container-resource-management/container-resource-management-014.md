# Thực nghiệm điều chỉnh giới hạn dưới tải và chừa tài nguyên cho host

Giới hạn CPU và bộ nhớ giúp một container không chiếm toàn bộ tài nguyên của máy chủ. Tuy nhiên, đặt giới hạn quá thấp có thể làm ứng dụng chậm, bị throttling hoặc bị kernel kết thúc vì vượt ngưỡng bộ nhớ. Đặt giới hạn quá cao cho mọi container lại khiến tổng nhu cầu có thể vượt năng lực host khi nhiều workload cùng tăng tải.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container sử dụng cgroups để giới hạn và quan sát tài nguyên. Bài học này hướng dẫn thiết lập baseline, tạo tải thử nghiệm, thay đổi giới hạn CPU/RAM, đọc chỉ số throttling và OOM, rồi chọn mức giới hạn có chừa phần tài nguyên cần thiết cho host.

## 1. Mục tiêu và nguyên tắc thực nghiệm

Một lần thử nghiệm có ý nghĩa cần trả lời được bốn câu hỏi:

1. Ứng dụng sử dụng bao nhiêu CPU và bộ nhớ ở tải bình thường?
2. Khi tăng tải, giới hạn nào bắt đầu ảnh hưởng đến latency hoặc throughput?
3. Host còn đủ CPU, RAM và khả năng I/O để vận hành Docker Engine, kernel, monitoring và workload khác không?
4. Mức giới hạn mới có thể lặp lại, quan sát và rollback được không?

Không nên chọn limit chỉ dựa vào con số phần trăm CPU hoặc RAM của một lần chạy. Hãy đo nhiều mức tải, quan sát cả ứng dụng lẫn host, rồi chọn giới hạn theo mục tiêu dịch vụ và failure budget.

~~~mermaid
flowchart TD
    A[Đo baseline ứng dụng và host] --> B[Tạo tải thử có kiểm soát]
    B --> C[Đặt CPU/RAM/PID limits]
    C --> D[Quan sát latency, throughput, throttling, OOM]
    D --> E{Host còn đủ headroom?}
    E -->|Không| F[Giảm tổng tải hoặc điều chỉnh capacity]
    E -->|Có| G{SLO ứng dụng đạt?}
    G -->|Không| H[Điều chỉnh limit hoặc tối ưu ứng dụng]
    G -->|Có| I[Ghi nhận cấu hình và kiểm chứng lại]
    H --> B
    F --> B
~~~

Thực hiện các bài thử trên môi trường development/staging hoặc host thử nghiệm. Không cố tình gây OOM hoặc CPU saturation trên máy production đang phục vụ người dùng.

## 2. Hiểu các giới hạn tài nguyên của container

Container không có CPU hay RAM riêng. Các tiến trình container dùng tài nguyên của host và chịu sự điều khiển của Linux kernel thông qua cgroups cùng các cơ chế lập lịch, bộ nhớ và I/O.

| Tài nguyên | Cơ chế thường dùng | Tác động |
|---|---|---|
| CPU | CFS quota/period, CPU shares/weight, CPU set | Giới hạn thời gian CPU hoặc mức ưu tiên tương đối |
| Memory | Memory cgroup limit, reservation/soft limit | Giới hạn bộ nhớ được tính cho cgroup; có thể kích hoạt OOM handling |
| Swap | Memory+swap limit, swappiness tùy môi trường | Kiểm soát mức sử dụng swap của workload |
| Process/PID | PID controller, `pids.max` | Hạn chế số task/process trong cgroup |
| Block I/O | I/O weight hoặc read/write bandwidth limit | Điều tiết truy cập thiết bị block khi controller/backend hỗ trợ |

Các tùy chọn Docker và khả năng áp dụng phụ thuộc hệ điều hành, kernel, cgroup version, Docker Engine và runtime. Trên Docker Desktop, container chạy trong Linux VM/backend nên số liệu bên trong container không đại diện trực tiếp cho toàn bộ Windows/macOS host.

## 3. Phân biệt CPU limit, shares và cpuset

CPU có ba nhóm cấu hình thường gặp:

| Tùy chọn | Ý nghĩa | Có phải hard cap? |
|---|---|---|
| `--cpus` | Giới hạn tổng thời gian CPU, ví dụ 1.5 CPU | Có, thông qua quota |
| `--cpu-quota` và `--cpu-period` | Cấu hình quota theo chu kỳ CFS | Có |
| `--cpu-shares` | Trọng số tương đối khi các cgroup cạnh tranh CPU | Không; không dành riêng số CPU |
| `--cpuset-cpus` | Chỉ định tập CPU logic mà container được chạy | Giới hạn tập CPU, không tự đặt quota thời gian |

Ví dụ `--cpus=1.5` cho phép container sử dụng tối đa tương đương 1.5 CPU theo chu kỳ quota. Đây không phải cam kết luôn có 1.5 CPU rảnh; host vẫn có thể bận bởi workload khác.

`--cpu-shares=512` không có nghĩa container bị giới hạn ở nửa CPU. Đây là trọng số tương đối so với cgroup khác khi chúng cùng tranh chấp CPU. Khi host còn CPU rảnh, container có thể dùng nhiều hơn tỷ lệ shares dự kiến.

`--cpuset-cpus=0-1` giới hạn container vào hai CPU logic được đánh số 0 và 1. Nếu hai CPU này cũng được workload khác sử dụng, container vẫn có thể phải chờ. Hãy xem topology host trước khi pin CPU:

~~~bash
nproc
lscpu
~~~

## 4. Giới hạn bộ nhớ và swap

Các tùy chọn Docker thường dùng:

| Tùy chọn | Ý nghĩa |
|---|---|
| `--memory` hoặc `-m` | Giới hạn memory cứng của container |
| `--memory-reservation` | Mức reservation/soft limit để kernel cân nhắc khi áp lực bộ nhớ |
| `--memory-swap` | Tổng memory + swap tối đa theo semantics Docker |
| `--memory-swappiness` | Mức ưu tiên swap trong một số môi trường Linux |
| `--oom-kill-disable` | Tắt OOM killer trong phạm vi container nếu được hỗ trợ; cần dùng rất thận trọng |

Ví dụ:

~~~bash
docker run -d --name api-lab --memory=768m --memory-reservation=512m --memory-swap=768m example/api:1.0
~~~

Ở ví dụ này, tổng memory cộng swap được giới hạn ở 768 MiB; đặt `--memory-swap` bằng `--memory` thường có nghĩa container không được dùng thêm swap ngoài giới hạn memory. Nếu bỏ `--memory-swap`, hành vi phụ thuộc cấu hình Engine và host.

`--memory-reservation` không phải phần RAM được bảo đảm cấp riêng cho container. Đây là ngưỡng mềm phục vụ xử lý áp lực bộ nhớ; hard limit vẫn do `--memory` quyết định.

Không nên tùy tiện dùng `--oom-kill-disable`. Nếu container vượt memory limit mà kernel không thể kết thúc tiến trình phù hợp, host có thể chịu áp lực bộ nhớ kéo dài. Chỉ dùng khi có thiết kế quản lý bộ nhớ và giám sát rõ ràng.

## 5. Chừa tài nguyên cho host

Host cần tài nguyên cho kernel, system service, Docker daemon, containerd, runtime, network stack, logging, monitoring, page cache và các tiến trình quản trị. Không thể cấp toàn bộ CPU/RAM cho tổng các container rồi kỳ vọng host vẫn hoạt động ổn định.

Một cách lập kế hoạch ban đầu:

~~~text
Tổng RAM vật lý
  = RAM dự kiến cho workload container
  + headroom cho host và system service
  + phần dự phòng cho dao động tải/cache
~~~

Ví dụ host có 16 GiB RAM:

| Hạng mục | Ngân sách minh họa |
|---|---:|
| Host OS, kernel, Docker Engine, monitoring | 3 GiB |
| Headroom dự phòng và dao động | 2 GiB |
| Ngân sách kế hoạch cho workload | 11 GiB |
| Tổng | 16 GiB |

Đây chỉ là ví dụ lập kế hoạch, không phải tỷ lệ phù hợp cho mọi host. Máy chạy nhiều agent, logging, database hoặc cache cần ngân sách host lớn hơn. Máy chạy workload nhỏ, ổn định có thể cần tỷ lệ khác.

Đối với CPU, cũng cần chừa năng lực cho host và tác vụ nền. Nếu host có 8 CPU logic, không nên mặc định phân bổ hard cap tổng cộng đúng 8 CPU cho container. Hãy tính đến peak concurrency, kernel work, logging, monitoring và các tác vụ quản trị.

Headroom cần được đánh giá khi nhiều container cùng đạt tải cao, không chỉ cộng các mức sử dụng trung bình. Nếu các workload có peak trùng nhau, tổng nhu cầu có thể vượt ngân sách dù mỗi container riêng lẻ thường dùng ít.

## 6. Ghi nhận baseline trước khi thay đổi

Trước khi đặt limit, lưu trạng thái host và workload ở tải bình thường:

~~~bash
docker info
docker stats --no-stream
free -h
nproc
uptime
~~~

Trên Linux host, có thể xem thêm:

~~~bash
vmstat 1 5
cat /proc/meminfo
~~~

Ghi nhận ít nhất:

- CPU host, load average và số CPU logic.
- RAM tổng, RAM available, swap và áp lực memory.
- CPU/RAM của từng container.
- Throughput, request rate, p50/p95/p99 latency.
- Error rate, timeout, restart count và health status.
- Dung lượng disk, I/O wait và log growth nếu workload ghi nhiều.

Baseline phải đại diện cho tải bình thường và có khoảng thời gian đủ dài để quan sát dao động. Một ảnh chụp duy nhất từ `docker stats` không đủ để chọn limit cho hệ thống có tải thay đổi theo giờ.

## 7. Tạo workload thử nghiệm có kiểm soát

Có thể dùng công cụ như `stress-ng` để tạo tải CPU hoặc memory trong một container lab. Nếu image lab đã cài `stress-ng`, ví dụ chạy bốn worker CPU trong 45 giây:

~~~bash
docker run --rm --name cpu-test --cpus=1 stress-image stress-ng --cpu 4 --timeout 45s --metrics-brief
~~~

Lệnh trên giả định image có sẵn `stress-ng`; image Alpine mặc định thường không có. Có thể tạo image lab riêng cài công cụ trước, hoặc dùng image thử nghiệm đã được tổ chức phê duyệt.

Khi so sánh các mức CPU, giữ nguyên số worker và thời gian test, chỉ thay limit:

~~~bash
docker run --rm --name cpu-test-1 --cpus=1 stress-image stress-ng --cpu 4 --timeout 60s --metrics-brief
docker run --rm --name cpu-test-2 --cpus=2 stress-image stress-ng --cpu 4 --timeout 60s --metrics-brief
~~~

So sánh CPU usage, throttling, thời gian hoàn tất và ảnh hưởng lên host. Không chạy nhiều bài stress song song trừ khi mục tiêu là kiểm tra tổng tải và đã đặt giới hạn an toàn.

Với memory, chọn mức allocation thấp hơn rõ rệt so với memory limit của container và theo dõi:

~~~bash
docker run --rm --name memory-test --memory=768m --memory-swap=768m stress-image stress-ng --vm 1 --vm-bytes 400m --timeout 30s --metrics-brief
~~~

Đây là bài thử có giới hạn 768 MiB và yêu cầu stress-ng cấp khoảng 400 MiB. Bộ nhớ thực tế còn gồm runtime, thư viện, page table và tiến trình khác trong container. Không tăng `--vm-bytes` sát hard limit nếu chưa có kiểm soát OOM và giám sát host.

Thực nghiệm nên có cả bài tải đại diện cho ứng dụng thật. Stress test chỉ tạo áp lực tài nguyên; nó không thay thế benchmark request, database, cache hoặc luồng nghiệp vụ.

## 8. Đặt giới hạn bằng docker run

Ví dụ chạy một API lab với CPU, memory và PID limit:

~~~bash
docker run -d --name api-lab --cpus=1.5 --memory=768m --memory-reservation=512m --memory-swap=768m --pids-limit=128 example/api:1.0
~~~

Ý nghĩa:

- `--cpus=1.5`: giới hạn tối đa tương đương 1.5 CPU.
- `--memory=768m`: hard memory limit 768 MiB.
- `--memory-reservation=512m`: ngưỡng mềm để kernel cân nhắc khi áp lực bộ nhớ.
- `--memory-swap=768m`: tổng memory + swap bằng memory limit, thường không cho container dùng thêm swap.
- `--pids-limit=128`: giới hạn số task/process trong cgroup.

Xác nhận cấu hình container:

~~~bash
docker inspect --format 'NanoCpus={{.HostConfig.NanoCpus}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}} PidsLimit={{.HostConfig.PidsLimit}}' api-lab
~~~

Giá trị inspect là cấu hình Docker ghi nhận. Để biết kernel đang áp dụng và workload thực sự dùng bao nhiêu, cần quan sát cgroups và số liệu runtime.

## 9. Điều chỉnh limit của container đang chạy

Docker hỗ trợ thay đổi một số giới hạn tài nguyên của container hiện tại bằng `docker update`, không nhất thiết phải tạo container mới:

~~~bash
docker update --cpus=1.0 --memory=640m --memory-reservation=480m --memory-swap=640m --pids-limit=128 api-lab
~~~

Sau khi cập nhật, kiểm tra lại:

~~~bash
docker inspect --format 'NanoCpus={{.HostConfig.NanoCpus}} Memory={{.HostConfig.Memory}} MemorySwap={{.HostConfig.MemorySwap}} PidsLimit={{.HostConfig.PidsLimit}}' api-lab
docker stats --no-stream api-lab
~~~

Một số thay đổi có thể bị từ chối nếu mức mới không hợp lệ, không được kernel/runtime hỗ trợ hoặc thấp hơn mức sử dụng hiện tại theo điều kiện của Engine. Nếu giảm memory limit, hãy quan sát memory usage trước và giảm theo từng bước để tránh kích hoạt OOM.

`docker update` thay đổi cấu hình runtime của container hiện tại. Để thay đổi được lưu trong cấu hình khai báo của project, cần cập nhật Compose file hoặc nguồn triển khai tương ứng. Nếu chỉ sửa container bằng lệnh update, lần recreate sau có thể tạo container theo cấu hình khai báo cũ.

## 10. Đặt giới hạn trong Docker Compose

Compose hỗ trợ các thuộc tính service để giới hạn tài nguyên trên một Engine. Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    cpus: "1.5"
    mem_limit: 768m
    mem_reservation: 512m
    memswap_limit: 768m
    pids_limit: 128
    restart: unless-stopped

  worker:
    image: example/worker:1.0
    cpus: "1.0"
    mem_limit: 512m
    mem_reservation: 256m
    pids_limit: 96
~~~

Các giá trị cần được kiểm tra theo phiên bản Compose và Docker Engine đang dùng. Có thể xem cấu hình sau khi interpolation:

~~~bash
docker compose config
~~~

Áp dụng cấu hình:

~~~bash
docker compose up -d
~~~

Kiểm tra container và số liệu:

~~~bash
docker compose ps
docker stats
~~~

Trường `deploy.resources` trong Compose Specification có ý nghĩa và mức hỗ trợ phụ thuộc implementation. Với bài thực hành local, dùng thuộc tính service được hỗ trợ bởi Compose phiên bản đang cài và xác minh bằng inspect trên container thực tế. Không suy luận rằng khai báo YAML đã được áp dụng chỉ vì `docker compose config` hiển thị nó.

## 11. Đo CPU throttling

Khi container chạm CPU quota, kernel có thể throttle tiến trình cho đến chu kỳ quota tiếp theo. Container vẫn có thể ở trạng thái running nhưng request latency tăng.

Dùng:

~~~bash
docker stats --no-stream api-lab
~~~

Để quan sát theo thời gian:

~~~bash
docker stats api-lab
~~~

Trên cgroup v2, các file thường dùng gồm:

| File | Ý nghĩa |
|---|---|
| `cpu.max` | Quota và period của CPU |
| `cpu.stat` | Thống kê usage và throttling |
| `cpu.weight` | Trọng số tương đối của cgroup |
| `cpuset.cpus.effective` | CPU thực tế được phép sử dụng |

Trong `cpu.stat`, chú ý các trường như `nr_periods`, `nr_throttled` và `throttled_usec`. Nếu số chu kỳ bị throttle tăng nhanh trong khi latency tăng và CPU limit đang thấp, workload có thể bị giới hạn CPU.

Trên cgroup v1, các file tương ứng có thể nằm trong controller CPU, ví dụ `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `cpu.stat` và `cpu.shares`.

Không chỉ nhìn CPU percentage. Một container dùng 100% của quota 1 CPU có thể đang bão hòa limit dù host tổng thể còn nhiều CPU rảnh. Đối chiếu số liệu container với CPU host, latency và throughput.

## 12. Đo memory pressure và phát hiện OOM

Theo dõi memory:

~~~bash
docker stats --no-stream api-lab
docker inspect --format '{{.State.OOMKilled}} {{.State.ExitCode}} {{.State.Status}}' api-lab
~~~

Nếu container bị dừng với exit code 137, điều đó thường có nghĩa tiến trình nhận SIGKILL; OOM là một nguyên nhân phổ biến nhưng không phải nguyên nhân duy nhất. Kiểm tra trường `OOMKilled`, Docker events và log kernel để xác nhận:

~~~bash
docker events --since=10m --filter container=api-lab
dmesg -T | grep -i -E 'oom|killed process'
~~~

Quyền đọc `dmesg` có thể bị giới hạn. Trên systemd host, có thể cần xem journal của kernel theo chính sách vận hành.

Với cgroup v2, các file hữu ích:

| File | Ý nghĩa |
|---|---|
| `memory.current` | Bộ nhớ hiện tại của cgroup |
| `memory.max` | Hard limit |
| `memory.high` | Ngưỡng gây reclaim/throttling memory pressure trước hard limit |
| `memory.events` | Bộ đếm các sự kiện như `high`, `max`, `oom`, `oom_kill` |
| `memory.stat` | Chi tiết các thành phần bộ nhớ |
| `memory.swap.current` | Swap đang dùng nếu controller hỗ trợ |

Trên cgroup v1, có thể gặp `memory.usage_in_bytes`, `memory.limit_in_bytes`, `memory.failcnt` và `memory.stat`.

Tên file và đường dẫn phụ thuộc cgroup version, mount namespace và runtime. Không giả định mọi file cgroup đều nhìn thấy từ trong container. Có thể cần kiểm tra từ host bằng đường dẫn cgroup của tiến trình.

## 13. Xác định cgroup v1 hay v2

Trên Linux host:

~~~bash
stat -fc %T /sys/fs/cgroup
cat /proc/self/cgroup
mount | grep cgroup
~~~

Kết quả filesystem type `cgroup2fs` thường cho biết cgroup v2 được mount tại `/sys/fs/cgroup`. Cgroup v1 có các controller được mount riêng hoặc theo nhóm. Cách bố trí thực tế phụ thuộc distro và cấu hình systemd.

Trên cgroup v2, controller cần được bật và phân phối qua hierarchy; không phải mọi controller đều luôn được delegate vào mọi container. Docker Engine và kernel quyết định cách cgroup được tạo. Khi không thấy file dự kiến, kiểm tra version và vị trí cgroup trước khi kết luận giới hạn không hoạt động.

## 14. Thực nghiệm theo từng vòng tải

Một ma trận thử nghiệm giúp so sánh có kiểm soát:

| Lần thử | CPU limit | Memory limit | Mục tiêu |
|---|---:|---:|---|
| A - baseline | Không đặt hard cap trong lab | Không đặt hard cap trong lab | Đo mức sử dụng và throughput nền |
| B | 2 CPU | 1 GiB | Xác định hành vi với ngân sách tương đối rộng |
| C | 1 CPU | 768 MiB | Quan sát tác động khi giảm CPU/RAM |
| D | 0.5 CPU | 512 MiB | Xác định điểm bắt đầu vi phạm latency hoặc lỗi |

Các con số là ví dụ; phải điều chỉnh theo host thử nghiệm. Không chạy baseline không giới hạn trên host chia sẻ nếu chưa có ngân sách tải và biện pháp bảo vệ.

Với mỗi lần thử:

1. Giữ nguyên image, dữ liệu, số request, concurrency và thời lượng.
2. Chỉ thay một nhóm limit mỗi lần để biết yếu tố nào gây thay đổi.
3. Chờ workload ổn định trước khi đo.
4. Ghi throughput, p95/p99 latency, error rate, CPU usage và memory peak.
5. Ghi CPU throttling, memory events, restart/OOM và số liệu host.
6. Lặp lại để tránh kết luận từ một lần chạy bất thường.

Nếu thay CPU và memory cùng lúc, không thể dễ dàng xác định thay đổi nào gây ra tác động. Thực hiện thí nghiệm một biến trước, sau đó mới thử tổ hợp cấu hình.

## 15. Ví dụ bảng kết quả và cách đọc

Giả sử một API được thử ở cùng mức request rate:

| Cấu hình | p95 latency | Error rate | CPU throttled time | Memory peak | Host available |
|---|---:|---:|---:|---:|---:|
| 2 CPU / 1 GiB | 120 ms | 0.1% | Thấp | 620 MiB | 5.2 GiB |
| 1 CPU / 768 MiB | 210 ms | 0.2% | Tăng | 650 MiB | 5.8 GiB |
| 0.5 CPU / 512 MiB | 780 ms | 3.5% | Cao | Gần limit | 6.1 GiB |

Số liệu trên chỉ minh họa cách diễn giải, không phải benchmark Docker. Cấu hình 0.5 CPU/512 MiB có thể để lại nhiều RAM hơn cho host nhưng làm ứng dụng vi phạm SLO. Cấu hình 2 CPU/1 GiB có latency tốt hơn nhưng cần xem tổng số service và peak concurrency trên host.

Không tối ưu một container bằng cách đẩy host vào tình trạng thiếu RAM. Nếu `MemAvailable` của host giảm mạnh, swap tăng hoặc kernel bắt đầu OOM kill tiến trình khác, cấu hình có thể không an toàn dù container riêng lẻ chưa vượt limit.

## 16. Tính tổng ngân sách cho nhiều container

Ví dụ host có 8 GiB RAM và dự kiến chạy ba service:

| Thành phần | Memory limit minh họa |
|---|---:|
| API | 1.5 GiB |
| Worker | 1 GiB |
| Database | 3 GiB |
| Tổng hard limit của workload | 5.5 GiB |
| Phần còn lại danh nghĩa | 2.5 GiB |

Phần còn lại 2.5 GiB phải đủ cho host, Docker Engine, monitoring, cache và biến động khác. Đây mới là phép tính sơ bộ; memory limit không có nghĩa toàn bộ lượng đó được cấp trước, và mức sử dụng thực tế thay đổi theo tải.

Khi lập kế hoạch, phân biệt:

- **Limit:** trần tối đa mà container được sử dụng.
- **Reservation/soft limit:** tín hiệu hoặc ngưỡng mềm; không phải bộ nhớ được bảo đảm.
- **Usage:** lượng tài nguyên đang sử dụng tại thời điểm đo.
- **Peak:** mức sử dụng cao nhất trong cửa sổ quan sát.
- **Headroom:** phần năng lực chưa sử dụng để hấp thụ dao động và phục vụ host.

Tổng limit có thể lớn hơn RAM vật lý nếu chấp nhận overcommit, nhưng điều đó tăng nguy cơ cạnh tranh và OOM khi nhiều container cùng đạt peak. Chỉ overcommit khi đã đo tương quan tải, hiểu hành vi reclaim/OOM và có capacity policy rõ ràng.

## 17. Đừng bỏ qua PID và I/O

Giới hạn CPU và memory không ngăn ứng dụng tạo quá nhiều process hoặc làm host cạn PID. Dùng:

~~~bash
docker run -d --name worker-lab --pids-limit=128 example/worker:1.0
~~~

Kiểm tra số process:

~~~bash
docker top worker-lab
docker inspect --format '{{.HostConfig.PidsLimit}}' worker-lab
~~~

Nếu PID limit quá thấp, ứng dụng có thể không tạo được thread/process phụ, gây lỗi khó hiểu. Chọn giới hạn dựa trên peak process/thread cộng headroom.

Với workload ghi nhiều, cần xem I/O wait, throughput và latency storage. CPU/RAM limit tốt không giúp ứng dụng nếu disk đã bão hòa. Một số driver/kernel cho phép điều tiết I/O theo weight hoặc bandwidth; hỗ trợ phụ thuộc thiết bị và cgroup controller.

## 18. Điều chỉnh limit theo dấu hiệu quan sát

| Dấu hiệu | Diễn giải có thể | Hướng điều chỉnh |
|---|---|---|
| CPU throttling tăng, latency tăng, host còn CPU rảnh | Quota container có thể quá thấp | Tăng CPU quota theo bước nhỏ hoặc tối ưu CPU-bound code |
| CPU usage thấp nhưng latency cao | Có thể chờ I/O, lock, dependency hoặc network | Điều tra bottleneck trước khi tăng CPU |
| Memory peak sát hard limit, OOM events tăng | Memory budget quá thấp hoặc có leak/cache tăng | Tìm nguyên nhân, giảm memory footprint hoặc tăng limit nếu host đủ headroom |
| Host MemAvailable thấp, swap/pressure tăng | Tổng workload gây áp lực host | Giảm concurrency/limit hoặc chuyển workload, bổ sung capacity |
| Container dùng ít RAM nhưng host vẫn thiếu RAM | Có workload khác, cache hoặc memory accounting khác | Xem toàn host và cgroup hierarchy, không chỉ một container |
| PID limit bị chạm | Tạo quá nhiều process/thread hoặc leak | Điều tra process lifecycle; điều chỉnh PID limit có kiểm soát |
| CPU shares thấp nhưng không có contention | Shares không tạo hard cap | Dùng quota nếu cần giới hạn cứng |
| Nhiều service cùng đạt peak | Tổng peak vượt ngân sách host | Giới hạn concurrency, phân bổ capacity và tăng headroom |

Tăng limit không phải lúc nào cũng là giải pháp. Nếu CPU bị dùng bởi vòng lặp vô hạn, memory tăng do leak hoặc database chậm, tăng tài nguyên chỉ trì hoãn sự cố và làm giảm headroom của host.

## 19. Quy trình thực nghiệm khuyến nghị

1. Chọn host thử nghiệm và xác định CPU/RAM/PID capacity.
2. Ghi baseline host, container và SLO ứng dụng.
3. Xác định ngân sách host cần chừa lại.
4. Chọn một workload và tạo tải có giới hạn thời gian.
5. Đặt CPU/memory/PID limits ban đầu.
6. Đo latency, throughput, CPU usage, throttling, memory peak và OOM events.
7. Thay một giới hạn theo bước nhỏ, chạy lại cùng workload.
8. Kiểm tra ảnh hưởng tới host và các container khác.
9. Chọn cấu hình đáp ứng SLO và vẫn giữ headroom.
10. Ghi cấu hình vào Compose/deployment source, lưu kết quả và kiểm tra lại sau khi recreate.

Sau khi thử nghiệm, dừng workload lab và xác nhận host trở lại trạng thái bình thường. Không để stress container hoặc cấu hình giới hạn thử nghiệm tồn tại ngoài mục đích lab.

## 20. Những nhầm lẫn cần tránh

**CPU shares là giới hạn CPU cứng.** Shares chỉ điều chỉnh tỷ trọng tương đối khi có contention; dùng quota nếu cần hard cap.

**Memory reservation là RAM được cấp trước.** Reservation là soft limit/tín hiệu cho kernel, không phải bộ nhớ bảo đảm.

**Container có 1 CPU nghĩa là được gán riêng một core.** `--cpus=1` thường là quota tương đương một CPU; muốn chọn CPU logic cụ thể dùng cpuset.

**Container không OOM thì host an toàn.** Host còn chịu áp lực từ kernel, daemon, cache và các workload khác. Một container có thể gây áp lực toàn máy nếu không có giới hạn phù hợp.

**Exit code 137 luôn là OOM.** SIGKILL có thể do nhiều nguyên nhân; xác nhận `OOMKilled`, cgroup events và kernel log.

**Tổng memory limit bằng RAM vật lý là an toàn.** Cần chừa headroom cho host và dao động tải; tổng limit bằng RAM vật lý không chừa chỗ cho hệ điều hành.

**docker stats đủ để đánh giá.** Cần kết hợp cgroup counters, ứng dụng metrics, host metrics và thời gian quan sát.

**Cấu hình docker update tự trở thành cấu hình khai báo.** Hãy cập nhật Compose/deployment source để thay đổi có thể lặp lại sau recreate.

## 21. Ghi nhớ

- Cgroups giúp giới hạn và đo tài nguyên của container; khả năng cụ thể phụ thuộc kernel, cgroup version và Engine.
- `--cpus` là CPU quota; `--cpu-shares` là trọng số tương đối; `--cpuset-cpus` chọn tập CPU logic.
- `--memory` đặt hard limit; `--memory-reservation` là ngưỡng mềm; `--memory-swap` tính tổng memory và swap theo semantics Docker.
- Dùng `docker stats`, `docker inspect`, cgroup counters và metrics ứng dụng để đo.
- CPU throttling có thể làm latency tăng dù container vẫn running.
- OOM cần được xác nhận bằng trạng thái container, memory events và log kernel; exit code 137 riêng lẻ chưa đủ kết luận.
- Chừa CPU/RAM cho host, Docker Engine, kernel, monitoring và dao động tải.
- Đánh giá peak và tương quan tải giữa các container, không chỉ dùng mức trung bình.
- Thử nghiệm một biến mỗi lần, giữ workload ổn định và lặp lại để kết quả có thể so sánh.
- Ghi cấu hình vào Compose/deployment source sau khi điều chỉnh runtime để lần triển khai sau giữ đúng giới hạn.

Điều chỉnh resource limit là bài toán cân bằng giữa SLO của ứng dụng và headroom của host. Khi đo được baseline, hiểu đúng semantics của từng limit và thử dưới tải có kiểm soát, người vận hành có thể chọn cấu hình vừa đủ cho workload mà vẫn giữ máy chủ ổn định.

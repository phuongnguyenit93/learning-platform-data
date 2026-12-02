# Chạy ứng dụng nhiều container bằng Docker Compose

## Thiết lập tài nguyên hoặc restart và kiểm tra cấu hình thực tế trên container

Docker Compose cho phép khai báo tài nguyên và chính sách khởi động lại cho từng service trong file Compose. Những thiết lập này quyết định container được giới hạn CPU, bộ nhớ, số tiến trình như thế nào và runtime xử lý ra sao khi tiến trình thoát. Sau khi triển khai, cần kiểm tra cấu hình đã được áp dụng lên container thực tế, vì file Compose trên đĩa có thể đã thay đổi trong khi container hiện tại vẫn chạy với cấu hình cũ.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Docker Compose là công cụ tổ chức các container thành ứng dụng; kiểm tra resource limit, restart policy và runtime state giúp vận hành ứng dụng ổn định, phát hiện cấu hình chưa được cập nhật và xử lý sự cố có căn cứ.

### 1. Khai báo tài nguyên theo từng service

Mỗi service có thể có giới hạn tài nguyên riêng. Các thuộc tính thường dùng gồm:

| Thuộc tính | Ý nghĩa | Tác động chính |
|---|---|---|
| `cpus` | Giới hạn lượng CPU tối đa mà container có thể sử dụng, tính theo số CPU | Container có thể bị throttling khi vượt quota |
| `mem_limit` | Giới hạn cứng bộ nhớ | Vượt giới hạn có thể dẫn tới OOM kill |
| `mem_reservation` | Mức bộ nhớ mềm/định hướng reservation | Giúp host/runtime xử lý áp lực bộ nhớ theo cơ chế hỗ trợ |
| `cpu_shares` | Trọng số CPU tương đối khi có tranh chấp | Không phải giới hạn cứng theo số core |
| `cpuset` | Tập CPU core mà container được phép chạy trên | Giới hạn vị trí chạy, không biểu thị quota tổng |
| `pids_limit` | Giới hạn số task/process trong container | Ngăn một container tạo quá nhiều tiến trình |

Ví dụ cấu hình một API và một worker:

```yaml
services:
  api:
    image: example/orders-api:1.0
    cpus: 1.50
    mem_limit: 768m
    mem_reservation: 256m
    pids_limit: 256

  worker:
    image: example/orders-worker:1.0
    cpus: 0.75
    mem_limit: 512m
    mem_reservation: 128m
    pids_limit: 128
```

Trong ví dụ, API có giới hạn CPU và bộ nhớ cao hơn worker. Các giá trị chỉ là minh họa; cần đo workload, dung lượng host và mức đồng thời trước khi đặt limit cho production.

### 2. Phân biệt CPU limit, CPU shares và CPU set

Ba thiết lập CPU giải quyết các mục tiêu khác nhau:

- `cpus` đặt giới hạn lượng CPU mà container có thể tiêu thụ trong một khoảng thời gian. Ví dụ `cpus: 1.5` tương ứng giới hạn xấp xỉ một CPU rưỡi.
- `cpu_shares` đặt trọng số tương đối khi nhiều container cạnh tranh CPU. Giá trị cao hơn có ưu tiên tương đối cao hơn khi có contention, nhưng không bảo đảm một mức CPU cố định và không phải hard limit.
- `cpuset` giới hạn container chạy trên những CPU logic cụ thể, ví dụ `"0-2"`. Nó có thể hữu ích cho workload cần affinity, nhưng cần hiểu topology CPU và cách host phân bổ.

Ví dụ:

```yaml
services:
  api:
    image: example/orders-api:1.0
    cpus: 1.50
    cpu_shares: 1024
    cpuset: "0-3"
```

Nếu chỉ đặt `cpu_shares`, container vẫn có thể dùng nhiều CPU khi host còn rảnh. Khi cần giới hạn cứng, dùng `cpus` hoặc cấu hình quota tương ứng. Nếu đặt `cpuset`, bảo đảm CPU được chỉ định tồn tại và không vô tình ép nhiều workload quan trọng vào cùng một tập core.

### 3. Memory limit và reservation

`mem_limit` là giới hạn bộ nhớ cứng của container. Khi tiến trình vượt mức bộ nhớ mà cgroup cho phép, kernel có thể kích hoạt OOM handling và kill một hoặc nhiều tiến trình trong cgroup. Container có thể thoát hoặc ứng dụng bị ảnh hưởng tùy tiến trình bị chọn và chính sách runtime.

`mem_reservation` là mức mềm, dùng làm thông tin reservation/điều phối theo khả năng nền tảng. Nó không thay thế `mem_limit` và không bảo đảm host luôn có thể cung cấp đủ bộ nhớ khi hệ thống thiếu tài nguyên.

Ví dụ:

```yaml
services:
  api:
    image: example/orders-api:1.0
    mem_reservation: 256m
    mem_limit: 1g
```

Ứng dụng có thể sử dụng dưới 1 GiB tùy workload và áp lực host; reservation 256 MiB không có nghĩa container luôn dùng đúng 256 MiB. Với JVM, cần tính cả heap, metaspace, thread stack, direct buffer và native memory; đặt heap bằng toàn bộ memory limit dễ khiến container bị OOM kill.

### 4. Giới hạn số tiến trình bằng `pids_limit`

`pids_limit` giới hạn số task mà container có thể tạo. Trên Linux, thread cũng được tính trong cơ chế PID cgroup. Giới hạn giúp bảo vệ host trước ứng dụng tạo quá nhiều process hoặc thread do lỗi, cấu hình sai hay tải bất thường.

```yaml
services:
  worker:
    image: example/worker:1.0
    pids_limit: 200
```

Nếu đạt giới hạn, thao tác tạo process/thread mới có thể thất bại, ví dụ trả lỗi `EAGAIN` hoặc thông báo tương tự tùy runtime. Không đặt giá trị quá thấp khiến ứng dụng không tạo được thread pool, subprocess hoặc tiến trình giám sát cần thiết. Hãy theo dõi workload thực tế và để lại khoảng dự phòng.

### 5. Dùng `deploy.resources` khi cần mô tả resource theo Compose Deploy Specification

Compose Specification có phần `deploy.resources` để khai báo limits và reservations:

```yaml
services:
  api:
    image: example/orders-api:1.0
    deploy:
      resources:
        limits:
          cpus: "1.50"
          memory: 768M
          pids: 256
        reservations:
          cpus: "0.25"
          memory: 256M
```

Phần `deploy` được thiết kế cho các thuộc tính triển khai và scheduler. Mức hỗ trợ cụ thể phụ thuộc Compose implementation, phiên bản và nền tảng đích. Docker Compose hiện đại có hỗ trợ nhiều resource field trong môi trường local, nhưng không nên giả định mọi trường `deploy` đều có cùng ý nghĩa trên Docker Engine standalone và Swarm.

Với Compose local, các thuộc tính service-level như `cpus`, `mem_limit`, `mem_reservation` và `pids_limit` có thể thể hiện trực tiếp ý định cấu hình. Nếu dùng `deploy.resources`, hãy xác minh bằng `docker compose config`, `docker inspect` và giá trị cgroup thực tế. Nếu khai báo đồng thời `mem_limit`/`cpus` và `deploy.resources.limits` cho cùng service, giữ các giá trị nhất quán và theo schema mà implementation hỗ trợ; tránh cấu hình trùng lặp mâu thuẫn.

Reservation không đồng nghĩa với hard limit. Trong Swarm, scheduler có thể dùng reservation để quyết định node đủ khả năng nhận task hay không. Trong môi trường Compose local, reservation không phải cam kết rằng host đã dành riêng một lượng RAM/CPU vật lý độc quyền cho container.

### 6. Thiết lập restart policy cho service

Compose hỗ trợ trường `restart` để quy định runtime xử lý container khi tiến trình kết thúc:

| Giá trị | Hành vi |
|---|---|
| `"no"` | Không tự động restart container khi tiến trình thoát; đây là giá trị mặc định |
| `always` | Luôn thử khởi động lại khi container dừng; khi daemon khởi động lại, container cũng được khởi động theo policy |
| `on-failure` | Restart khi container thoát với exit code khác `0` |
| `on-failure:N` | Restart khi thất bại, tối đa số lần retry được chỉ định |
| `unless-stopped` | Restart khi container dừng, trừ khi đã được người vận hành chủ động stop và giữ trạng thái đó |

Ví dụ:

```yaml
services:
  api:
    image: example/orders-api:1.0
    restart: unless-stopped

  migration:
    image: example/orders-migration:1.0
    restart: "no"

  worker:
    image: example/orders-worker:1.0
    restart: "on-failure:5"
```

API và worker là tiến trình phục vụ lâu dài nên có thể dùng policy restart phù hợp. Job migration chạy một lần thường không nên tự restart vô hạn; pipeline hoặc operator quyết định chạy lại sau khi xử lý lỗi.

Restart policy không thay thế health check, readiness hoặc giám sát. Một tiến trình có thể tiếp tục chạy nhưng không xử lý request; restart policy chỉ phản ứng với trạng thái thoát/dừng theo điều kiện của nó.

### 7. Phân biệt `restart` với `deploy.restart_policy`

Compose service-level `restart` là cách thông dụng cho container chạy bằng Docker Compose local. `deploy.restart_policy` thuộc phần Deploy Specification, thường được dùng trong mô hình scheduler như Swarm:

```yaml
services:
  worker:
    image: example/orders-worker:1.0
    deploy:
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
        window: 120s
```

Các thuộc tính như `condition`, `delay`, `max_attempts` và `window` mô tả chính sách restart ở cấp triển khai. Không tự động coi chúng tương đương hoàn toàn với `restart: on-failure:3` trên mọi Compose runtime. Kiểm tra nền tảng đích và implementation trước khi dựa vào các thuộc tính này.

Không cần khai báo cả hai cơ chế nếu không có yêu cầu rõ ràng. Hai policy khác nhau có thể gây khó hiểu khi chuyển cùng file Compose giữa local development và Swarm.

### 8. Restart container khác với recreate container

Đây là khác biệt quan trọng khi cập nhật file Compose:

- `docker compose restart`: dừng và khởi động lại container hiện tại. Lệnh này không tạo lại container từ cấu hình Compose mới.
- `docker compose up -d`: tạo hoặc cập nhật service; nếu cấu hình hoặc image thay đổi theo cách cần recreate, Compose sẽ thay container để áp dụng.
- `docker compose up -d --force-recreate`: yêu cầu tạo lại container ngay cả khi Compose không phát hiện thay đổi cần thiết.
- `docker compose stop` và `start`: dừng/khởi động lại container đã tạo, giữ cấu hình container hiện tại.

Ví dụ, sửa `mem_limit` trong `compose.yaml` rồi chạy `docker compose restart api` không bảo đảm limit mới được áp dụng. Cần chạy `docker compose up -d api` để Compose cập nhật container theo cấu hình mới; dùng `--force-recreate` khi muốn buộc thay container.

Trước khi recreate service có volume, hãy hiểu dữ liệu nào nằm trong named volume, bind mount hoặc writable layer. Recreate container không đồng nghĩa xóa named volume, nhưng thao tác `down -v` hoặc xóa volume có thể làm mất dữ liệu bền vững.

### 9. File Compose mẫu: resource, restart và healthcheck

Ví dụ tổng hợp cho một API và worker:

```yaml
services:
  api:
    image: example/orders-api:1.0
    ports:
      - "8080:8080"
    environment:
      APP_ENV: production
    cpus: 1.50
    mem_limit: 768m
    mem_reservation: 256m
    pids_limit: 256
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 20s

  worker:
    image: example/orders-worker:1.0
    environment:
      APP_ENV: production
    cpus: 0.75
    mem_limit: 512m
    mem_reservation: 128m
    pids_limit: 128
    restart: on-failure:5
```

Healthcheck là trạng thái sức khỏe do Docker kiểm tra theo lệnh đã khai báo. Nó không tự làm container restart chỉ vì trạng thái `unhealthy`; restart policy chủ yếu xử lý tiến trình/container dừng theo điều kiện. Nếu cần tự động phục hồi khi healthcheck thất bại nhưng process vẫn sống, cần cơ chế giám sát hoặc orchestrator phù hợp.

Trong ví dụ, `/app/healthcheck` phải tồn tại và có quyền thực thi trong image. Không giả định mọi image đều có `curl` hoặc shell; có thể dùng health endpoint/client đã được đóng gói có chủ đích.

### 10. Kiểm tra file Compose đã được hợp nhất và nội suy

Trước khi triển khai, có thể xác thực cú pháp và xem cấu hình sau khi Compose hợp nhất các file `-f`, áp dụng override và nội suy biến:

```bash
# Chỉ xác thực cấu hình, không in nội dung
docker compose config --quiet

# Liệt kê service sau khi phân tích file
docker compose config --services

# Hiển thị cấu hình đã được resolve
docker compose config
```

`docker compose config` hữu ích để kiểm tra giá trị sau khi merge và interpolation, nhưng output có thể chứa giá trị environment hoặc cấu hình nhạy cảm tùy cách khai báo. Không đưa output đầy đủ vào log CI công khai, ticket hoặc chat. `docker compose config --environment` có thể in các biến dùng cho interpolation; chỉ sử dụng trong môi trường được kiểm soát.

Kết quả `config` mô tả cấu hình Compose mà lệnh sẽ sử dụng. Nó không chứng minh container đang chạy đã được tạo từ phiên bản cấu hình đó. Muốn biết cấu hình runtime thực tế, cần kiểm tra container bằng `docker inspect` và các thông số cgroup.

### 11. Xem trạng thái service và container

Các lệnh Compose giúp xác định service nào đang chạy, đã thoát hoặc restart:

```bash
# Danh sách service/container
docker compose ps

# Bao gồm container đã dừng
docker compose ps --all

# Lấy container ID của một service
docker compose ps -q api

# Xem log gần nhất
docker compose logs --tail=100 api

# Theo dõi log trực tiếp
docker compose logs --follow api

# Xem tiến trình trong container
docker compose top api
```

`docker compose ps` cho biết trạng thái và port mapping. `docker compose logs` hỗ trợ kiểm tra lỗi startup hoặc OOM-related message từ ứng dụng/runtime. `docker compose top` cho biết tiến trình đang chạy trong service, nhưng không thay thế việc xem cgroup limit.

### 12. Kiểm tra cấu hình container bằng `docker inspect`

`docker inspect` đọc cấu hình và trạng thái container đã được tạo. Có thể lấy container ID bằng `docker compose ps -q api`, sau đó xem từng trường cụ thể:

```bash
# Lấy container ID
docker compose ps -q api

# Kiểm tra restart policy và số lần restart
docker inspect --format \
  'Restart={{.HostConfig.RestartPolicy.Name}} MaxRetry={{.HostConfig.RestartPolicy.MaximumRetryCount}} Count={{.RestartCount}}' \
  <container-id>

# Kiểm tra giới hạn bộ nhớ và CPU
docker inspect --format \
  'Memory={{.HostConfig.Memory}} MemoryReservation={{.HostConfig.MemoryReservation}} NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} PidsLimit={{.HostConfig.PidsLimit}}' \
  <container-id>

# Kiểm tra trạng thái hiện tại
docker inspect --format \
  'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Restarting={{.State.Restarting}}' \
  <container-id>
```

Các giá trị số trong `docker inspect` thường được biểu diễn theo đơn vị thấp như byte hoặc nanocpu. Ví dụ `Memory=805306368` tương ứng 768 MiB; `NanoCpus=1500000000` tương ứng 1.5 CPU. Nếu một trường là `0` hoặc `null`, có thể giới hạn đó không được đặt qua cấu hình tương ứng; cần đối chiếu với trường CPU quota/shares và runtime thực tế.

Không nên dump toàn bộ `.Config.Env` hoặc toàn bộ JSON inspect vào log vì container environment có thể chứa token, password hoặc thông tin nhạy cảm. Dùng `--format` để chỉ lấy trường không bí mật cần kiểm tra.

### 13. Kiểm tra mức sử dụng tài nguyên hiện tại bằng `docker stats`

`docker inspect` cho biết cấu hình container; `docker stats` cho biết mức sử dụng hiện tại:

```bash
# Theo dõi tất cả container
docker stats

# Chỉ xem container thuộc service api
docker stats --no-stream $(docker compose ps -q api)
```

Các cột thường gặp gồm CPU %, memory usage/limit, network I/O, block I/O và số process. Đây là số liệu tại thời điểm quan sát, không phải cấu hình limit. Một container dùng 200 MiB không có nghĩa memory limit là 200 MiB.

Để hiểu đúng:

- So sánh memory usage với memory limit để đánh giá headroom.
- Theo dõi CPU throttling nếu ứng dụng chậm dù CPU usage không đạt mức mong đợi.
- Theo dõi số process/thread khi có lỗi tạo thread hoặc subprocess.
- Quan sát xu hướng theo thời gian thay vì kết luận từ một mẫu duy nhất.
- Kết hợp metrics ứng dụng, host và cgroup để phân biệt thiếu tài nguyên với lỗi logic.

### 14. Kiểm tra cgroup limit bên trong container

Docker áp dụng resource controls thông qua cgroups trên Linux. Với hệ thống dùng cgroup v2, một số file thường gặp:

| File | Ý nghĩa |
|---|---|
| `/sys/fs/cgroup/memory.max` | Giới hạn bộ nhớ tối đa; `max` nghĩa là không đặt giới hạn tại cgroup đó |
| `/sys/fs/cgroup/memory.current` | Bộ nhớ hiện đang được tính cho cgroup |
| `/sys/fs/cgroup/cpu.max` | CPU quota và period; `max` biểu thị không có quota cứng |
| `/sys/fs/cgroup/cpu.stat` | Thống kê usage và throttling |
| `/sys/fs/cgroup/pids.max` | Giới hạn số task/process |
| `/sys/fs/cgroup/pids.current` | Số task/process hiện tại |

Có thể kiểm tra trong container nếu image có shell và quyền đọc cgroup filesystem:

```bash
docker compose exec api sh -c '
  printf "memory.max="; cat /sys/fs/cgroup/memory.max
  printf "memory.current="; cat /sys/fs/cgroup/memory.current
  printf "cpu.max="; cat /sys/fs/cgroup/cpu.max
  printf "pids.max="; cat /sys/fs/cgroup/pids.max
  printf "pids.current="; cat /sys/fs/cgroup/pids.current
'
```

Trong cgroup v2, `cpu.max` có dạng `quota period`, ví dụ `150000 100000` tương ứng quota 1.5 CPU. Nếu giá trị là `max 100000`, không có quota CPU cứng tại cgroup đó. Cgroup v1 dùng cây thư mục và tên file khác, ví dụ `memory.limit_in_bytes` hoặc `cpu.cfs_quota_us`; không áp dụng đường dẫn v2 một cách máy móc.

Một số container tối giản không có shell hoặc không mount cgroup filesystem theo cách dự kiến. Khi đó, dùng `docker inspect`, `docker stats` hoặc công cụ chẩn đoán trên host. Cgroup có thể được lồng nhiều cấp; giới hạn hiệu lực còn phụ thuộc cgroup cha và cấu hình host.

### 15. Đọc restart count và điều tra vòng lặp restart

Khi container liên tục restart, kiểm tra trạng thái và log:

```bash
docker compose ps --all
docker compose logs --tail=200 api
docker inspect --format \
  'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Restarts={{.RestartCount}} Error={{.State.Error}}' \
  <container-id>
```

Các nguyên nhân thường gặp:

- Ứng dụng thoát với exit code khác `0` do cấu hình thiếu hoặc lỗi startup.
- Tiến trình bị OOM kill vì memory limit quá thấp hoặc memory leak.
- Entrypoint hoặc command chạy xong rồi thoát, trong khi restart policy yêu cầu khởi động lại.
- Dependency chưa sẵn sàng và ứng dụng không có retry/backoff phù hợp.
- Lệnh healthcheck sai; cần nhớ trạng thái `unhealthy` không tự động đồng nghĩa container bị restart bởi restart policy.
- Image hoặc command mới gây lỗi sau khi container được recreate.

Không tăng restart count bằng cách restart thủ công liên tục trước khi thu thập log và exit state. Nếu lỗi cấu hình cố định, restart chỉ lặp lại cùng lỗi. Hãy sửa nguyên nhân, xác minh cấu hình và sau đó triển khai lại.

### 16. Thay đổi resource/restart và áp dụng lên container

Quy trình cập nhật có kiểm soát:

1. Sửa resource hoặc restart field trong file Compose.
2. Kiểm tra cú pháp và interpolation bằng `docker compose config --quiet`.
3. Xem service đang chạy và container ID hiện tại bằng `docker compose ps`.
4. Chạy `docker compose up -d <service>` để Compose áp dụng thay đổi và recreate container khi cần.
5. Nếu cần buộc recreate, dùng `docker compose up -d --force-recreate <service>`.
6. Lấy container ID mới và kiểm tra lại `.HostConfig`, restart policy và cgroup values.
7. Theo dõi log, `docker stats`, health status và ứng dụng sau khi cập nhật.

Ví dụ:

```bash
docker compose config --quiet
docker compose up -d api
docker compose ps api
docker inspect <new-container-id>
docker stats --no-stream <new-container-id>
```

Không dùng `docker compose restart` như một cách áp dụng thay đổi resource trong YAML. Lệnh đó chỉ restart container hiện có với cấu hình đã được tạo trước đó. Khi cấu hình thay đổi, cần để Compose recreate container.

### 17. Kiểm tra cấu hình thực tế mà không làm lộ secret

Compose có thể nội suy biến từ shell, `.env` hoặc các file được chỉ định. Một số lệnh hiển thị cấu hình đã resolve có thể làm lộ giá trị nhạy cảm nếu secret được truyền qua environment.

Nên ưu tiên kiểm tra trường cụ thể:

```bash
# Xác thực file Compose mà không in toàn bộ cấu hình
docker compose config --quiet

# Chỉ lấy restart policy và resource settings
docker inspect --format \
  'Restart={{.HostConfig.RestartPolicy.Name}} Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} Pids={{.HostConfig.PidsLimit}}' \
  <container-id>

# Xem resource usage hiện tại
docker stats --no-stream <container-id>
```

Tránh các thao tác sau trong terminal/log chia sẻ:

- `docker compose config` khi output có thể chứa giá trị secret đã nội suy.
- `docker inspect` không giới hạn output nếu `.Config.Env` có credential.
- `docker compose exec service env` hoặc `printenv` để dump toàn bộ environment.
- In file secret hoặc command line có token ra log CI.

Nếu cần xác minh một biến không nhạy cảm, chọn riêng key đó bằng ứng dụng hoặc công cụ kiểm tra đã được kiểm soát. Với secret, chỉ kiểm tra trạng thái như “file tồn tại”, “đọc được”, “đã cấu hình” hoặc version/reference của secret manager; không in nội dung.

### 18. Resource limit và restart policy không thay thế health/readiness

Resource limit kiểm soát mức tài nguyên container được phép sử dụng. Restart policy phản ứng khi container dừng theo điều kiện đã đặt. Healthcheck đánh giá trạng thái sức khỏe của container. Readiness ở orchestrator quyết định instance có được nhận traffic hay không. Đây là các cơ chế khác nhau.

Ví dụ:

- API bị CPU throttling nhưng process vẫn sống: restart policy không nhất thiết tác động; cần theo dõi latency và CPU metrics.
- API bị OOM kill: container thoát và restart policy có thể khởi động lại; cần tăng/điều chỉnh memory limit hoặc giảm tiêu thụ.
- Healthcheck báo `unhealthy` nhưng process vẫn chạy: Docker Compose không tự restart chỉ vì trạng thái này.
- Database chưa sẵn sàng: ứng dụng có thể retry và chưa đạt readiness, thay vì crash liên tục.

Với Compose local, healthcheck hữu ích để hiển thị trạng thái và hỗ trợ phụ thuộc service nếu dùng `depends_on` với `condition: service_healthy` trong phiên bản Compose hỗ trợ. Nó không thay thế kiểm tra lỗi ứng dụng và không tự đảm bảo phục hồi.

### 19. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể có | Hướng kiểm tra/xử lý |
|---|---|---|
| Sửa `mem_limit` nhưng container vẫn dùng giới hạn cũ | Chỉ chạy `docker compose restart` | Dùng `docker compose up -d` để recreate và kiểm tra `docker inspect` |
| CPU không vượt mức dự kiến dù host rảnh | CPU quota hoặc cpuset giới hạn | Kiểm tra `NanoCpus`, `CpuQuota`, `CpuPeriod`, `cpuset` và cgroup |
| CPU usage cao nhưng không vượt limit | CPU shares là trọng số tương đối, không phải hard limit | Dùng `cpus` nếu cần giới hạn cứng |
| Container bị OOMKilled | Memory limit thấp hoặc ứng dụng dùng quá nhiều RAM | Kiểm tra `.State.OOMKilled`, memory stats và cgroup usage |
| Worker không tạo được thread/process | `pids_limit` quá thấp | Kiểm tra `PidsLimit`, `pids.current` và nhu cầu concurrency |
| Container restart liên tục | Process thoát, cấu hình sai hoặc OOM | Xem exit code, logs, restart count và OOM state |
| Container unhealthy nhưng không restart | Healthcheck không phải restart policy | Dùng giám sát/orchestrator phù hợp hoặc sửa ứng dụng |
| `deploy.resources` không có tác dụng như mong đợi | Compose implementation/platform không hỗ trợ cùng semantics | Kiểm tra `docker compose version`, config output và container inspect |
| `docker compose config` làm lộ credential | Output chứa giá trị environment đã nội suy | Không chia sẻ output; dùng `--quiet` và inspect field chọn lọc |
| Cấu hình YAML mới không khớp container đang chạy | Container chưa được recreate | So sánh Compose config với `docker inspect`, sau đó `up -d` |

### 20. Checklist vận hành

- [ ] Đặt CPU, memory và PID limit theo workload đã đo, có khoảng dự phòng.
- [ ] Phân biệt CPU hard limit, CPU shares và CPU set.
- [ ] Hiểu `mem_reservation` không thay thế `mem_limit`.
- [ ] Chọn restart policy phù hợp với service dài hạn hoặc job chạy một lần.
- [ ] Phân biệt service-level `restart` và `deploy.restart_policy` theo nền tảng.
- [ ] Không kỳ vọng `docker compose restart` áp dụng cấu hình mới trong YAML.
- [ ] Xác thực Compose config trước khi triển khai.
- [ ] Kiểm tra trạng thái và container ID bằng `docker compose ps`.
- [ ] Kiểm tra resource/restart settings thực tế bằng `docker inspect`.
- [ ] Theo dõi mức dùng hiện tại bằng `docker stats` và cgroup metrics.
- [ ] Điều tra restart loop bằng logs, exit code, OOMKilled và RestartCount.
- [ ] Tránh dump environment, secret hoặc toàn bộ inspect/config output vào log.
- [ ] Sau khi thay đổi, xác nhận container đã recreate và cấu hình mới thực sự có hiệu lực.

Docker Compose cho phép khai báo resource limit và restart policy theo service, nhưng cấu hình trên file chỉ là đầu vào cho lần tạo container. Để biết hệ thống đang chạy với giới hạn và chính sách nào, cần đối chiếu cấu hình Compose đã resolve với `docker inspect`, cgroup và số liệu `docker stats`. Khi thay đổi tài nguyên hoặc restart behavior, hãy recreate service bằng `docker compose up -d`, xác minh container mới và theo dõi trạng thái sau triển khai; cách làm này giúp phát hiện sớm cấu hình chưa áp dụng, thiếu tài nguyên hoặc vòng lặp restart.

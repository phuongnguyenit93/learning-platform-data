# Container bị kết thúc do thiếu bộ nhớ và giới hạn tài nguyên

Một service đang trả lời HTTP bình thường rồi biến mất. `docker ps` không còn hiển thị container, còn log ứng dụng dừng đột ngột giữa một request lớn. Khi xem trạng thái, người vận hành thấy `ExitCode=137` và kết luận ngay rằng **Docker đã hết RAM**. Sau đó họ tăng `--memory` gấp bốn lần và bật `restart: always`. Container hoạt động trở lại một lúc, nhưng lỗi tái diễn, host bị thiếu tài nguyên và những dịch vụ khác cũng chậm.

Kết luận ấy quá sớm. **Exit code 137 có nghĩa tiến trình chính kết thúc do tín hiệu `SIGKILL` trong các trường hợp thông thường; nó không tự chứng minh nguyên nhân là Out-Of-Memory (OOM).** OOM có thể do giới hạn cgroup của container, do host/VM thiếu bộ nhớ hoặc do cơ chế quản lý bộ nhớ khác. Container cũng có thể bị `docker kill`, bị buộc dừng sau hết thời gian chờ, hoặc bị một thành phần điều phối gửi tín hiệu. Ngược lại, một ứng dụng báo `OutOfMemoryError` rồi tự thoát với mã 1 hoặc 134 không nhất thiết bị kernel OOM killer kết thúc.

Bài thuộc chương **Sự cố và chẩn đoán** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, đặt trong bối cảnh vận hành Docker Engine, image/container, mạng, volume, Dockerfile, BuildKit, Compose, resource limits và bảo mật chuỗi cung ứng. Mục tiêu là **thu thập bằng chứng đúng lúc, tìm nguyên nhân thay vì chỉ nhìn mã thoát, chọn giới hạn tài nguyên có kiểm soát và xác minh bản sửa không làm tăng rủi ro cho host**.

Sau bài này, người học cần có thể: đọc `.State.OOMKilled`, `.State.ExitCode`, `.RestartCount`, `docker events`; phân biệt cgroup v1/v2 và host OOM; diễn giải memory hard limit, soft reservation và swap; xây dựng lab OOM an toàn với giới hạn cấp phát; áp dụng cấu hình Compose; và lập runbook xử lý sự cố từ lúc phát hiện đến lúc xác nhận hồi phục.

## 1. Những câu hỏi đầu tiên khi một container bất ngờ dừng

Đừng lập tức tăng RAM hoặc bật restart loop. Hãy hỏi:

1. **Container thực sự đã dừng, hay chỉ không qua healthcheck?** `unhealthy` không đồng nghĩa `exited`.
2. **Tiến trình PID 1 kết thúc thế nào?** Exit code nào, do signal hay ứng dụng tự trả mã lỗi?
3. **Có bằng chứng kernel/cgroup OOM hay không?** `OOMKilled`, `oom` event, kernel logs và thời điểm tương ứng.
4. **Giới hạn nào đang áp dụng thực sự?** Memory, swap, CPU, PID, tmpfs, `/dev/shm`, ulimits.
5. **Lỗi xảy ra khi nào và sau thay đổi gì?** Deploy image mới, tăng concurrency, import dữ liệu, đổi host kernel/cgroups.
6. **Có dữ liệu cần bảo toàn không?** Named volume, database transaction, queue messages và in-flight jobs.
7. **Tại sao dịch vụ khác cùng host cũng bị ảnh hưởng?** Container OOM và host-level memory pressure có thể cùng xuất hiện.

Bốn loại bằng chứng nên ưu tiên:

| Nguồn | Câu hỏi trả lời |
| --- | --- |
| Docker container state | PID 1 đã thoát chưa, mã thoát và cờ OOMKilled thế nào? |
| Docker events và kernel/cgroup logs | Có sự kiện OOM/kill trùng thời điểm không? |
| Metrics tài nguyên theo thời gian | Memory tăng dần hay vọt đột biến, swap/CPU/host ra sao? |
| Application logs và traces | Request/job nào chạy trước lỗi, có exception, heap dump hoặc retry storm không? |

**Một nguồn đơn lẻ hiếm khi đủ.** Bằng chứng tốt là các sự kiện có timestamps khớp nhau.

## 2. Sơ đồ: từ giới hạn bộ nhớ đến tiến trình bị kết thúc

```mermaid
flowchart TD
    APP["Tiến trình ứng dụng yêu cầu bộ nhớ"] --> OS["Kernel/cgroup tính mức sử dụng"]
    OS --> LIMIT{"Giới hạn hoặc áp lực bộ nhớ?"}
    LIMIT -->|"Không"| OK["Ứng dụng tiếp tục"]
    LIMIT -->|"Có"| RECLAIM["Reclaim page cache / swap nếu khả dụng"]
    RECLAIM --> ENOUGH{"Giải phóng đủ?"}
    ENOUGH -->|"Có"| OK
    ENOUGH -->|"Không"| KILL["Có thể chọn process để OOM kill"]
    KILL --> PID{"PID 1 có chết?"}
    PID -->|"Có"| EXIT["Container thoát, có thể mã 137"]
    PID -->|"Không"| RUN["Container có thể vẫn running, child đã chết"]
    EXIT --> OBS["Docker state / events / monitoring"]
```

Đây là sơ đồ khái niệm. Linux memory management phụ thuộc kernel, loại cgroup, swap, memory accounting, priority, `memory.oom.group` và các chính sách khác. Không phải mọi lần cấp phát bộ nhớ thất bại đều dẫn tới SIGKILL; một syscall có thể trả lỗi, ứng dụng có thể bắt exception, hoặc một process khác bị chọn làm nạn nhân.

### Phân biệt các phạm vi

- **Container cgroup OOM:** workload vượt giới hạn memory hữu hiệu của cgroup; kernel có thể kill một process trong nhóm.
- **Host/VM OOM:** toàn host thiếu bộ nhớ và cơ chế reclaim không đủ; kernel có thể kill một process thuộc một hoặc nhiều containers hoặc host services.
- **Ứng dụng tự hết heap:** runtime như JVM/Node.js phát hiện vượt heap limit, ném exception hoặc abort; có thể không có kernel OOM kill.
- **Admin/orchestrator kill:** một thành phần khác gửi SIGKILL dù RAM không cạn.

Tìm đúng phạm vi trước khi thay `--memory`.

## 3. Exit code `137` thực sự có nghĩa gì?

Quy ước phổ biến khi shell/runtime biểu diễn tiến trình bị tín hiệu kết thúc:

\[
137 = 128 + 9
\]

Trong đó **9 là số hiệu `SIGKILL`** trên Linux thông thường.

```text
ExitCode = 137
    → thường là SIGKILL
    → có thể do OOM killer
    → cũng có thể do docker kill, timeout hoặc quản trị khác
```

Bảng phân biệt nhanh:

| Quan sát | Diễn giải hợp lý | Điều không được kết luận |
| --- | --- | --- |
| Exit 137, `OOMKilled=true` | Có bằng chứng mạnh Docker/Engine ghi nhận OOM kill ở container | Chưa biết vì sao usage tăng |
| Exit 137, `OOMKilled=false` | Có SIGKILL nhưng không được gắn cờ OOM ở lần inspect đó | Không thể tuyên bố chắc chắn không có host OOM |
| Exit 143 | Thường liên quan SIGTERM (`128+15`) | Không tự chứng minh graceful shutdown thành công |
| Exit 1 | Ứng dụng trả lỗi chung | Không loại trừ áp lực bộ nhớ là tác nhân gián tiếp |
| Exit 134 | Có thể liên quan `SIGABRT` (`128+6`) | Không đồng nghĩa cgroup OOM |
| `running` và `unhealthy` | PID 1 còn chạy, probe sức khỏe không đạt | Không phải bằng chứng container đã bị kill |
| `running`, child process biến mất | Có thể chỉ một tiến trình con bị kill | Không bắt buộc `.State.OOMKilled=true` |

**Phải đọc cờ OOM, logs, kernel/cgroup metrics và timeline.** Docker exit codes còn phụ thuộc entrypoint wrapper, shell và cách ứng dụng truyền mã thoát; quy ước `128 + signal` không phải mọi trường hợp đều được báo giống hệt.

## 4. Các bước điều tra ngay khi container dừng

Trước khi restart, thay image hoặc `docker compose up`, ghi lại bằng chứng hiện có.

### Xác định đúng daemon và container

```bash
docker context show
docker version
docker ps -a --no-trunc
```

`docker ps` mặc định chỉ hiện containers đang chạy. Một container `Exited` thường cần `docker ps -a` để thấy. Nếu Docker context trỏ tới remote Engine, các container bạn đang quan sát thuộc **daemon từ xa**, không mặc định là laptop.

### Xem trạng thái một container

```bash
docker container inspect CONTAINER_NAME --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
```

```bash
docker container inspect CONTAINER_NAME --format \
  'started={{.State.StartedAt}} finished={{.State.FinishedAt}} restartCount={{.RestartCount}} error={{.State.Error}}'
```

Thay `CONTAINER_NAME` bằng container ID/name thực. Ví dụ khi kernel OOM-kill PID 1 và Engine ghi nhận:

```text
status=exited exit=137 oom=true
```

**Đây là ví dụ đầu ra, không phải trạng thái của một container thực trong bài.**

### Thu logs ứng dụng

```bash
docker logs --timestamps --tail 200 CONTAINER_NAME
```

Nếu ứng dụng bị SIGKILL, **không bắt buộc có dòng log cuối thông báo “out of memory”**. SIGKILL không cho process chạy cleanup handlers. Logs cũng có thể thiếu vì buffer/logging driver hoặc container đã bị xóa.

### Vì sao cần làm trước `restart`?

Với restart policy, một container có thể được khởi động lại và `.State` ở lần kiểm tra sau phản ánh **lần chạy hiện tại**, khiến dấu vết của lần chết cũ bị che khuất. Container đã bị `--rm` xóa lại không còn để inspect. Vì vậy cần **metrics/events/logs tập trung** trong production, không chỉ thao tác thủ công khi sự cố đã qua.

## 5. Đọc cờ `OOMKilled` đúng phạm vi

Docker Engine có trường trong container state:

```bash
docker inspect --format '{{.State.OOMKilled}}' CONTAINER_NAME
```

`true` là dấu hiệu Engine ghi nhận container bị kết thúc bởi OOM killer trong trạng thái đang được inspect. `false` không phải chứng minh tuyệt đối rằng host **chưa từng** thiếu bộ nhớ hoặc child process không từng bị kill.

### Ba tình huống dễ gây nhầm

**Tình huống A — PID 1 bị kill:** container thoát; `.State.OOMKilled` có thể `true`, exit 137.

**Tình huống B — chỉ child process bị kill:** một process con trong cgroup chết, PID 1 còn chạy. Container có thể vẫn `running`; cần logs, application metrics, cgroup `oom_kill` counters và kernel logs để phát hiện.

**Tình huống C — restart loop:** process bị kill, Docker restart container theo policy. Khi bạn inspect vài phút sau, `.State.Running=true` và trạng thái có thể khác lần trước. Tăng `.RestartCount` và lịch sử sự kiện là manh mối quan trọng.

### Phân biệt với `docker kill`

Một container nhận:

```bash
docker kill --signal=KILL CONTAINER_NAME
```

cũng có thể exit 137 nhưng thường **không có sự kiện cgroup OOM tương ứng**. Đây là lệnh hủy process có chủ đích, không được chạy với container thật khi chưa có quyền. Lab đối chứng ở phần sau dùng tên/Engine thử nghiệm riêng.

## 6. Docker events: dấu vết theo thời gian

Trong lúc sự cố đang diễn ra hoặc khi tái hiện có kiểm soát:

```bash
docker events \
  --filter container=CONTAINER_NAME
```

Docker events có thể chứa các sự kiện kiểu:

```text
container start
container oom
container die
container restart
```

Định dạng/khả năng lưu trữ sự kiện phụ thuộc phiên bản, API, daemon lifecycle và thời gian truy vấn. Đừng suy luận nếu không thấy `oom` thì chắc chắn không có OOM; có thể sự kiện xảy ra trước lúc bạn bắt đầu quan sát hoặc không còn nằm trong phạm vi event history khả dụng.

### Tìm trong khoảng thời gian cụ thể

```bash
docker events \
  --since '2026-11-30T09:00:00+07:00' \
  --until '2026-11-30T09:10:00+07:00' \
  --filter container=CONTAINER_NAME
```

Hai timestamps chỉ là **ví dụ định dạng**; khi điều tra phải thay bằng khoảng thời gian thực theo múi giờ đúng, không dùng lại ngày mẫu. Nên chuẩn hóa UTC trong incident timeline.

### Khi daemon bị restart

Docker events không phải kho audit bền vững thay cho hệ giám sát tập trung. Nếu daemon hoặc host mất sẵn sàng, một số event có thể không truy hồi được. Kết hợp với kernel logs, journal, metrics và application traces.

## 7. Kernel logs và host OOM

Trên **Linux Docker host** khi có quyền đọc logs:

```bash
journalctl -k --since "1 hour ago" --no-pager
```

Hoặc:

```bash
dmesg -T
```

Trong một sự cố OOM, kernel có thể ghi thông điệp chứa:

```text
Out of memory
oom-kill
Memory cgroup out of memory
Killed process ... (python)
```

Đây là **ví dụ chuỗi cần tìm**, không phải format bảo đảm trên mọi kernel. Các thông điệp có thể nhắc PID, UID, cgroup path, RSS, memory pressure và executable name.

### Dấu hiệu phân biệt

| Nguồn | Điều cần đối chiếu |
| --- | --- |
| Kernel OOM log | Host-wide hay memory-cgroup OOM, PID bị kill và thời điểm |
| Docker state | PID 1 chết? ExitCode và OOMKilled |
| Docker events | `oom`, `die`, `restart` quanh thời điểm |
| Systemd journal | Docker/containerd, `systemd-oomd` và unit-level events |
| Metrics host | Available memory, swap, PSI, page faults, disk pressure |
| Metrics container | RSS, page cache, memory.current, OOM counters |

Một số hệ thống Linux dùng **`systemd-oomd`** hoặc cơ chế userspace OOM policy để kill process/cgroup dựa trên memory pressure. Khi đó dấu vết và cách Engine đánh dấu `OOMKilled` có thể khác kernel memcg OOM. Đừng bỏ qua **host journal** chỉ vì `.State.OOMKilled=false`.

### Giới hạn an toàn

Những logs này có thể chứa host paths, usernames và thông tin nội bộ; chỉ thu phạm vi sự cố, redaction trước khi chia sẻ. Không yêu cầu cấp `--privileged` cho container ứng dụng chỉ để đọc kernel logs.

## 8. `docker stats`: công cụ quan sát thời điểm hiện tại, không phải lịch sử

Ví dụ:

```bash
docker stats --no-stream
```

Hoặc cho một container đang chạy:

```bash
docker stats --no-stream CONTAINER_NAME
```

Các chỉ số thường gồm:

```text
CPU %
MEM USAGE / LIMIT
MEM %
NET I/O
BLOCK I/O
PIDS
```

**Phải hiểu bẫy quan sát:**

- `docker stats` hiển thị chủ yếu containers đang chạy, không cung cấp memory peak của container đã bị xóa.
- CLI có thể điều chỉnh cách hiển thị memory usage (chẳng hạn trừ một phần page cache) tùy Docker/cgroup, nên số liệu có thể **khác memory.current**.
- Sampling 1–5 giây có thể bỏ sót đỉnh cấp phát diễn ra trong vài trăm mili-giây.
- Memory usage của container không chỉ gồm heap ứng dụng: còn có kernel-accounted memory, page cache, stack, native allocations, tmpfs/shmem và các phần khác tùy cgroup.
- Host-level pressure có thể khiến tiến trình bị kill **trước khi** một lần xem `docker stats` ghi nhận chỉ số bất thường.

Trong production nên thu **time series với độ phân giải/retention phù hợp**, ghi peak, OOM counters và phân biệt application heap với tổng cgroup memory.

## 9. Cgroup: nơi kernel thực thi giới hạn bộ nhớ

Docker Linux dùng cgroups để quản lý mức sử dụng tài nguyên. Có thể gặp **cgroup v1** hoặc **cgroup v2**, tùy kernel và hệ điều hành.

Xác minh thông tin daemon:

```bash
docker info
```

Trên một số bản Engine, phần output có `Cgroup Version`, `Cgroup Driver`. Đây là thông tin của **daemon đang được kết nối**, không nhất thiết là local laptop.

### Cgroup v2: các file memory quan trọng

Trong một Linux container có cgroup v2 phù hợp, thường có:

```text
/sys/fs/cgroup/memory.current
/sys/fs/cgroup/memory.max
/sys/fs/cgroup/memory.high
/sys/fs/cgroup/memory.events
/sys/fs/cgroup/memory.stat
/sys/fs/cgroup/memory.swap.current
/sys/fs/cgroup/memory.swap.max
```

Ý nghĩa khái niệm:

| File | Ý nghĩa |
| --- | --- |
| `memory.current` | Usage được kernel accounting cho cgroup hiện tại |
| `memory.max` | Hard limit của memory; `max` có thể nghĩa là không đặt giới hạn ở cấp đó |
| `memory.high` | Ngưỡng kiểm soát/reclaim/throttling, không đồng nhất hard OOM limit |
| `memory.events` | Counters sự kiện `low`, `high`, `max`, `oom`, `oom_kill`... tùy kernel |
| `memory.events.local` | Chỉ events tại cgroup hiện tại thay vì tính gộp descendants khi được hỗ trợ |
| `memory.stat` | Chi tiết memory categories: anon, file, kernel, slab, shmem... tùy phiên bản |
| `memory.swap.max` | Swap limit **riêng** ở cgroup v2, không phải tổng RAM + swap theo Docker CLI |
| `memory.swap.current` | Swap usage được accounting theo cơ chế hỗ trợ |

`memory.events` phản ánh **counters tích lũy theo vòng đời cgroup**, không phải timestamp chi tiết của từng event. Một counter `oom_kill` tăng có giá trị khi có baseline hoặc metrics time series.

### Đọc từ container đang chạy

```bash
docker exec CONTAINER_NAME sh -c '
  if [ -f /sys/fs/cgroup/memory.current ]; then
    echo "cgroup v2"
    cat /sys/fs/cgroup/memory.current
    cat /sys/fs/cgroup/memory.max
    cat /sys/fs/cgroup/memory.events
  else
    echo "No expected cgroup v2 files at this path"
  fi
'
```

Một số image tối giản không có shell/`cat`; mount cgroup có thể khác do namespace/runtime. **Không thêm quyền host quá rộng** chỉ để truy cập counters; dùng một telemetry collector thích hợp hoặc node metrics.

## 10. Cgroup v1: khác file và cách tính

Với Linux Engine dùng cgroup v1, các file có thể nằm tại đường dẫn như:

```text
/sys/fs/cgroup/memory/memory.usage_in_bytes
/sys/fs/cgroup/memory/memory.limit_in_bytes
/sys/fs/cgroup/memory/memory.max_usage_in_bytes
/sys/fs/cgroup/memory/memory.failcnt
/sys/fs/cgroup/memory/memory.oom_control
/sys/fs/cgroup/memory/memory.stat
```

Vị trí thực có thể khác tùy mount layout, cgroup namespace và container/runtime. Một giá trị limit rất lớn có thể đại diện **không có giới hạn hữu hiệu** thay vì số RAM thực được cấp.

**Không đọc `memory.failcnt` bằng cách kết luận mọi lần tăng là một lần OOM kill.** Nó phản ánh các lần charge chạm/vượt giới hạn theo semantics cgroup v1; cần đối chiếu OOM killer evidence.

### Khác biệt thường gặp giữa v1 và v2

| Chủ đề | Cgroup v1 | Cgroup v2 |
| --- | --- | --- |
| Memory usage | `memory.usage_in_bytes` | `memory.current` |
| Memory hard limit | `memory.limit_in_bytes` | `memory.max` |
| Peak usage | `memory.max_usage_in_bytes` | Có thể có `memory.peak` ở kernel hỗ trợ |
| OOM signals | `memory.oom_control`, host logs | `memory.events` (`oom_kill`...) |
| Swap control | memsw files khi enabled | `memory.swap.max`/`.current` |
| Hierarchy | Controllers có thể ở mounts riêng | Unified hierarchy |
| Accounting | Có sai khác giữa kernel/version | Có sai khác giữa kernel/version |

Không dùng một script giả định **mọi máy** đều có `/sys/fs/cgroup/memory.max`. Kiểm tra version và mount layout trước.

## 11. Hard memory limit: `--memory`

Ví dụ Docker CLI:

```bash
docker run \
  --memory=256m \
  IMAGE
```

`--memory` đặt memory hard limit theo Docker/runtime/kernel hỗ trợ. Đơn vị như `m`/`g` cần được diễn giải theo Docker CLI; lệnh không hề cho ứng dụng “đặt sẵn 256 MB RAM”, mà đặt giới hạn được kernel áp dụng.

### Ba điểm quan trọng

1. **Hard limit là giới hạn bảo vệ**, không phải mục tiêu usage. Container không nên chạy sát limit trong tải bình thường.
2. **Tổng usage có thể vượt heap.** Page cache, native memory, thread stacks, tmpfs/shmem, mmap và runtime overhead cũng góp phần vào cgroup.
3. **Không mọi lần chạm limit đều bị kill ngay.** Kernel có thể reclaim cache, swap nếu được phép, throttle hoặc báo allocation failure tùy tình huống.

Nếu một service thường dùng 240 MiB trong giới hạn 256 MiB, chỉ cần tăng tải hoặc tạo dump/file tạm cũng có thể đẩy nó vào tình trạng thiếu bộ nhớ.

### Xác minh Engine đã nhận giới hạn

```bash
docker inspect CONTAINER_NAME --format \
  'memory={{.HostConfig.Memory}}'
```

Giá trị thường được trả bằng **bytes**. `0` thường biểu thị không đặt giới hạn hard memory qua field đó, chứ không có nghĩa container được cấp 0 bytes.

**Phải xem runtime thật**, không chỉ Dockerfile hoặc Compose YAML. Dockerfile không tự đặt một memory hard limit kiểu `--memory` cho container được chạy sau này.

## 12. Memory reservation: ngưỡng mềm, không phải kill threshold

Docker có option:

```bash
docker run \
  --memory=512m \
  --memory-reservation=384m \
  IMAGE
```

`--memory-reservation` là một **soft limit/hint** được dùng trong tình huống memory contention theo cơ chế Engine/cgroups hỗ trợ. Nó không phải một cam kết “container chỉ được dùng tối đa 384m”.

### Cách hiểu đúng

- Hard limit `--memory=512m` là ngưỡng cưỡng chế chính theo cấu hình.
- Reservation `384m` là **tín hiệu mềm**, có thể ảnh hưởng reclaim/throttle tùy kernel/cgroup mode.
- Không nên đặt reservation cao hơn hard limit khi thiết kế workload.
- Cùng một cặp tham số có thể ánh xạ vào cơ chế cgroup v1/v2 khác nhau.

Trong capacity planning, reservation **không thay** việc đo peak memory, burst capacity và toàn host pressure.

## 13. Swap: `--memory-swap` rất dễ bị hiểu sai

Docker CLI dùng `--memory-swap` theo cách diễn giải **tổng memory + swap** trong các cấu hình Linux thông dụng, khi `--memory` cũng được chỉ định.

Ví dụ:

```bash
docker run \
  --memory=256m \
  --memory-swap=256m \
  IMAGE
```

thường dùng để **không cho container sử dụng thêm swap** ngoài giới hạn RAM được đặt, trên runtime/kernel hỗ trợ cơ chế này.

Ví dụ khác:

```bash
docker run \
  --memory=256m \
  --memory-swap=512m \
  IMAGE
```

có thể cho phép tổng RAM + swap khoảng 512 MiB, tức **swap budget tương đương 256 MiB**, nếu host có swap và Engine áp đặt giới hạn đúng.

| Cấu hình Docker | Cách diễn giải thông dụng |
| --- | --- |
| `--memory=256m` không đặt `--memory-swap` | Docker có default swap behavior phụ thuộc host/kernel/config; trong Linux setup thường có thêm swap budget xấp xỉ memory limit nếu swap có |
| `--memory=256m --memory-swap=256m` | Không có swap budget bổ sung trên kernel hỗ trợ |
| `--memory=256m --memory-swap=512m` | Tổng RAM + swap đến 512m theo policy |
| `--memory-swap=-1` với memory limit | Có thể cho swap rất rộng theo host availability; rủi ro thrashing |
| `--memory-swap=0` | Không mặc định có nghĩa “disable swap”; trong Docker thường coi như unset/ignore |

**Lưu ý:** `memory.swap.max` trong cgroup v2 là **giới hạn swap riêng**, không giống trường `HostConfig.MemorySwap` của Docker CLI. Không so hai con số mà không hiểu lớp chuyển đổi.

### Vì sao swap không phải giải pháp mặc định?

- Swap có thể giúp giảm OOM cho một số workload, nhưng tăng latency đáng kể.
- Một ứng dụng cần low latency có thể gặp timeout/queue backlog dù container không bị kill.
- Host có thể không bật swap hoặc cgroup swap accounting.
- Swap thrashing ảnh hưởng các containers khác.
- Không giảm nhu cầu sửa memory leak hoặc concurrency vượt thiết kế.

**Không tắt OOM killer để “tránh kill”** khi chưa hiểu host memory pressure. `--oom-kill-disable` có thể khiến host gặp rủi ro nghiêm trọng nếu memory không được giới hạn và reclaim bị đình trệ.

## 14. CPU throttling không giống memory OOM

Với:

```bash
docker run --cpus=0.5 IMAGE
```

Docker đặt CPU quota/weight theo semantics hỗ trợ. Khi container tiêu thụ nhiều CPU, kernel thường **throttle CPU time**, chứ **không dùng CPU limit để kết thúc process bằng SIGKILL**.

Nhưng CPU throttling có thể **gián tiếp** làm tăng memory pressure:

1. Worker xử lý requests chậm.
2. Request queue tăng, objects sống lâu hơn.
3. Memory heap/buffers tăng.
4. Cgroup tiến gần hard limit.
5. Container có thể bị OOM kill.

Sơ đồ:

```mermaid
flowchart LR
    CPU["CPU quota quá thấp"] --> WAIT["Thời gian xử lý tăng"]
    WAIT --> QUEUE["Requests/jobs chờ nhiều"]
    QUEUE --> MEM["Memory/in-flight state tăng"]
    MEM --> OOM["Nguy cơ memory OOM"]
```

Vì thế một sự cố OOM có thể liên quan **CPU limit và concurrency**, nhưng không có nghĩa “CPU đã kill container”.

## 15. `--pids-limit`, ulimits và các lỗi giống thiếu RAM

Một số lỗi được mô tả là “không đủ tài nguyên” nhưng **không phải memory OOM**.

| Giới hạn | Dấu hiệu điển hình | Cách kiểm tra |
| --- | --- | --- |
| PIDs/tasks | `fork: Resource temporarily unavailable`, không tạo thread/process | `--pids-limit`, `.HostConfig.PidsLimit`, cgroup pids |
| File descriptors | `Too many open files`, lỗi accept/open | `--ulimit nofile`, `/proc/<pid>/limits` |
| Disk space | `No space left on device`, file write failures | Filesystem/inode usage, volume capacity |
| `/dev/shm` | IPC/shared-memory allocations fail | `--shm-size`, usage và memory accounting |
| Tmpfs quota | `No space left on device` trong `/tmp` | Mount size/usage, memory pressure |
| CPU quota | Request latency/timeout, throttling | CPU stats/cgroup counters |
| Network connections | Timeout/connect errors, socket exhaustion | Socket metrics, conntrack, DNS |
| Memory hard limit | Kernel OOM events, SIGKILL hoặc allocation failures | `memory.max`, events, kernel logs |

**Điều trị đúng giới hạn:** không tăng `--memory` chỉ vì app báo `Resource temporarily unavailable` khi PID budget đã chạm.

## 16. Tmpfs, `/dev/shm` và bộ nhớ ngoài heap

Một service sử dụng browser headless, database cache hoặc file xử lý dữ liệu có thể dùng nhiều shared memory hoặc tmpfs.

Ví dụ:

```bash
docker run \
  --memory=512m \
  --shm-size=128m \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m \
  IMAGE
```

`--shm-size` điều chỉnh dung lượng mount shared memory `/dev/shm` theo khả năng hỗ trợ; tmpfs `/tmp` dùng memory-backed storage với size cap.

### Tại sao tăng `/dev/shm` không phải “thêm RAM” miễn phí?

- Shared memory/tmpfs thường được account vào memory footprint của container/cgroup theo kernel/runtime.
- Một tmpfs mount có quota 128 MiB **không đặt trước sẵn 128 MiB**, nhưng dữ liệu thực ghi có thể tiêu thụ RAM.
- Container có hard memory limit 512 MiB vẫn phải chia ngân sách cho heap + native memory + page cache + shared memory + threads.
- Một tmpfs đạt quota có thể trả `ENOSPC` mà không có OOM kill.
- Cần đo cả mức sử dụng mount và memory pressure để phân biệt.

**Không dùng `--shm-size` cực lớn hoặc tmpfs không giới hạn để sửa lỗi mù quáng**, vì có thể đẩy host vào memory pressure.

## 17. Runtime language: heap limit và cgroup limit khác nhau

### Java/JVM

Ứng dụng Java dùng nhiều nguồn memory:

```text
Java heap
Metaspace
Thread stacks
Direct ByteBuffers
JNI/native allocations
Code cache
Mapped files / page cache
```

Tăng `-Xmx` đến đúng bằng `--memory` là một cách cấu hình nguy hiểm: phần ngoài heap vẫn cần memory. Với JDK hỗ trợ nhận diện containers, có thể cân nhắc `-XX:MaxRAMPercentage`, nhưng phải test trên **JDK version và workload thực**; không xem tỷ lệ là một công thức chung.

Ví dụ cấu hình minh họa:

```text
Container memory limit: 512 MiB
Java heap upper bound: 320 MiB (chỉ là giả định)
Phần còn lại: threads, metaspace, direct memory, JVM/native
```

Một `java.lang.OutOfMemoryError: Java heap space` có thể xảy ra **trước khi** cgroup OOM; ứng dụng có thể ghi stack trace và thoát với mã khác 137. Ngược lại, native memory vượt cgroup limit có thể kill JVM dù heap chưa chạm `-Xmx`.

### Node.js

V8 heap được quản lý khác với Buffer/native allocations. `--max-old-space-size` ảnh hưởng một phần heap, **không giới hạn tổng RSS của tiến trình**. Cần đo heap, external memory, `rss` và cgroup usage.

### Python

Python có object memory, native extensions, NumPy/Pillow buffers, malloc arenas và page cache. `tracemalloc` chủ yếu quan sát các allocations do Python quản lý; **không chắc bao phủ toàn bộ native allocations hoặc memory của child processes**.

### Go

Go runtime có heap/GC và các biến như `GOMEMLIMIT` trên phiên bản hỗ trợ. Đây là gợi ý/limit ở phạm vi runtime Go, **không phải hard kernel cgroup memory limit** và không bảo vệ khỏi mọi native/kernel allocations.

**Nguyên tắc:** workload memory budget phải tính **tổng memory được cgroup account**, không chỉ heap metric đẹp nhất.

## 18. Kiểm tra cấu hình giới hạn thật của container

Một lệnh read-only hữu ích:

```bash
docker inspect CONTAINER_NAME --format \
  'memory={{.HostConfig.Memory}} memorySwap={{.HostConfig.MemorySwap}} memoryReservation={{.HostConfig.MemoryReservation}} cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}'
```

Ngoài ra:

```bash
docker inspect CONTAINER_NAME --format \
  'oomKillDisable={{.HostConfig.OomKillDisable}} oomScoreAdj={{.HostConfig.OomScoreAdj}} restart={{json .HostConfig.RestartPolicy}}'
```

### Cách đọc kết quả

- Memory fields thường là bytes; không so với `MiB` mà chưa quy đổi.
- `Memory=0` thường là không đặt Docker hard memory limit ở field này.
- `MemorySwap=-1` có semantics đặc biệt liên quan swap.
- `NanoCpus` là một cách Engine ghi CPU quota, không phải % usage hiện tại.
- `PidsLimit=0` hoặc giá trị sentinel có thể mang nghĩa không đặt tùy API/runtime.
- `.HostConfig` nói về **cấu hình**, không tự chứng minh kernel áp dụng hoàn toàn đúng nếu host thiếu hỗ trợ.

Với production, kiểm tra thêm cgroup files và metrics trên host/VM đúng nơi container chạy.

## 19. Vì sao một container không có memory limit vẫn có thể bị OOM kill?

Không đặt `--memory` không có nghĩa container có vô hạn memory. Nó vẫn dùng chung tài nguyên với Docker host/VM và chịu những cgroup parent limits có thể tồn tại.

Ví dụ:

```text
Host/VM có RAM hữu hạn
  ├── Docker daemon và hệ thống
  ├── Container API A (không có hard limit)
  ├── Container worker B (không có hard limit)
  └── Database / monitoring
```

Khi tổng hoạt động vượt khả năng reclaim/swap, kernel có thể dùng host-level OOM killer. Một container không có hard limit có thể tiêu thụ gần hết RAM, khiến host rơi vào tình trạng bất ổn trước khi nạn nhân được chọn.

### Dấu hiệu host-wide OOM

- Nhiều services cùng chậm hoặc crash.
- Host logs có global OOM kill, không chỉ memcg-specific event.
- SSH/daemon/Docker API cũng có thể không phản hồi.
- Swap usage/PSI và node memory pressure tăng.
- `.State.OOMKilled` ở container bị ảnh hưởng có thể không là nguồn duy nhất hoặc không hiện đầy đủ.

**Mục tiêu memory limits là hạn chế blast radius**, nhưng limits quá thấp khiến ứng dụng tự thất bại. Phải có capacity planning cho **tổng host, daemon, monitoring, cache và bursts**.

## 20. Một quy trình điều tra theo timeline

Khi gặp sự cố, tạo timeline thay vì dán từng output rời rạc:

```text
T-15m  Release phiên bản mới hoặc workload tăng
T-05m  Memory.current / RSS tăng, CPU throttling và queue lag tăng
T-30s  Memory.events:max tăng, latency p99 tăng
T+00s  Có OOM-kill event / process exit 137
T+02s  Restart policy kích hoạt, container mới chạy
T+05s  Healthcheck healthy nhưng traffic errors còn
T+10m  Memory tăng lại nếu root cause chưa sửa
```

Đây là **timeline minh họa**, không phải dữ liệu thực.

### Cần ghi gì ở mỗi mốc?

| Thành phần | Dữ liệu |
| --- | --- |
| Deployment | Image ID/digest, commit, config diff, thời gian rollout |
| Container | ID, PID, StartedAt, FinishedAt, ExitCode, OOMKilled, RestartCount |
| Memory | Current/peak, cgroup hard limit, swap, OOM counters |
| Host | RAM available, swap, kernel OOM/systemd-oomd logs, disk pressure |
| Application | Request concurrency, batch size, data size, heap/native metrics |
| Network/DB | Connection count, queue depth, DB latency, cache misses |
| Operations | Ai/automation nào gọi stop/kill/recreate, maintenance changes |

**Timestamps phải dùng cùng múi giờ hoặc được chuẩn hóa UTC**. Nếu không, một `docker kill` do operator có thể bị nhầm với memory spike xảy ra sau đó.

## 21. Runbook khẩn cấp: giữ dữ liệu và giảm tác động

Một hướng xử lý tốt chia ba giai đoạn.

### Giai đoạn A — ổn định hệ thống

1. Xác nhận đúng Docker context/host và dịch vụ bị ảnh hưởng.
2. Giữ logs, container state và event timeline; **không xóa container trước khi thu đủ bằng chứng**.
3. Nếu host nguy cơ cạn RAM, ưu tiên bảo vệ dữ liệu/database và khả năng truy cập quản trị.
4. Hạn chế traffic hoặc batch concurrency theo cơ chế đã có; dùng load balancer/backpressure khi khả thi.
5. Nếu có HA thực, cân nhắc chuyển traffic sang replicas/hosts khỏe để có thời gian điều tra.
6. Không thực hiện thay đổi quá rộng như `docker system prune`, tắt OOM killer hoặc tăng limits toàn bộ workload cùng lúc.

### Giai đoạn B — xác định nguyên nhân

- Có `OOMKilled=true` / cgroup `oom_kill` tăng hay không?
- Kernel báo cgroup OOM hay host-level OOM?
- Có process bị operator/orchestrator SIGKILL không?
- Heap/native memory, cache, tmpfs, concurrency hoặc file mmap gây đỉnh?
- Có memory leak tăng theo thời gian hay burst dữ liệu hợp lệ?
- Có resource limit thay đổi khi Compose rollout không?
- Host cgroup/swap settings có đúng và hỗ trợ flags không?

### Giai đoạn C — sửa tối thiểu và kiểm chứng

- Với **memory leak**, sửa code/data lifecycle thay vì chỉ tăng hard limit.
- Với **burst hợp lệ**, tăng capacity hoặc điều chỉnh concurrency/batch size sau khi đo peak.
- Với **mức limit đặt sai**, sửa đúng service, không cấp thêm RAM vượt ngân sách host.
- Với **host OOM**, đánh giá toàn bộ colocated workloads và capacity/node pool.
- Với **heap limits**, cấu hình runtime để phần ngoài heap còn headroom.
- Với **tmpfs/shared memory**, sửa sizing/path theo nguyên nhân.
- Với **restart loops**, sửa nguyên nhân và giảm backoff/alert noise, không che incident bằng policy.

Trước khi đóng sự cố, phải xác minh **traffic, memory, logs, data correctness và recurrence** trong một khoảng quan sát đủ dài.

## 22. Bảng quyết định: thấy dấu hiệu nào thì làm gì?

| Quan sát | Giả thuyết ưu tiên | Kiểm tra tiếp |
| --- | --- | --- |
| Exit 137 + `OOMKilled=true` | Kernel OOM kill liên quan container | Cgroup memory/events + kernel log + workload |
| Exit 137 + `OOMKilled=false` | SIGKILL không được Docker đánh dấu OOM | Operator action, stop timeout, host oomd/kernel |
| Exit 1 + `Java heap space` | JVM heap exhaustion | Heap metrics, `-Xmx`, GC, container RSS |
| `unhealthy` nhưng `running` | Probe/dependency/performance lỗi | Health log, HTTP traffic, CPU/memory |
| `docker stats` chỉ 50% trước kill | Sample bỏ sót peak/CLI cache accounting | High-resolution metrics, cgroup peak/events |
| Cgroup `oom_kill` tăng | Có tiến trình trong cgroup bị OOM kill | PID1 hay child, kernel logs, app traces |
| Container chưa từng có `--memory` | Host/parent cgroup pressure | Host metrics, kernel global OOM |
| `No space left on device` | Disk/inodes/tmpfs quota | `df`, volume/host capacity, mount info |
| `fork` thất bại | PIDs limit/process exhaustion | `pids.current/max`, thread count |
| CPU 100% và timeout | CPU saturation/throttle | CPU quota, request backlog |
| App được restart liên tục | Restart policy che root cause | Exit events per occurrence, logs, limits |
| Memory cao sau deploy mới | Regression trong code/cache/dependency | Image digest, heap/native diff, canary |
| Host và nhiều containers cùng chết | Host-wide OOM hoặc infrastructure | Kernel journal, systemd-oomd, node telemetry |

## 23. Bài lab A: chủ động gây OOM trong container giới hạn

**Mục đích:** kiểm chứng cặp bằng chứng `ExitCode=137` và `OOMKilled=true` trên Linux Docker Engine hỗ trợ memory cgroups, bằng một chương trình **chỉ cấp phát tối đa khoảng 96 MiB**. Bài lab không chạy một “stress test vô hạn”.

### Điều kiện bắt buộc

- Sử dụng **Docker Engine/VM thử nghiệm riêng**, không dùng production/shared CI host.
- Có quyền Docker CLI và có thể pull `python:3.12-alpine`.
- Có bộ nhớ host đủ để phục vụ VM và workload lab, và cơ chế cgroup memory limits hoạt động.
- Container lab dùng `--network none` để không truy cập mạng.
- Tên `oomlab-memory` chưa được sử dụng.
- Script cấp phát giới hạn **12 khối, mỗi khối 8 MiB**, không lặp vô hạn.
- Nếu Engine không áp dụng memory limit, **không chạy tiếp**. Chúng ta tạo container trước và inspect limits rồi mới start.
- Các lệnh shell minh họa là Bash/sh. Terminal PowerShell cần điều chỉnh cách xuống dòng/quote.

**Cảnh báo:** dù có hạn mức, bài test vẫn cố tình kích hoạt OOM kill cho **container lab**. Không chạy trên host có dữ liệu quan trọng hoặc chưa kiểm tra cgroups; không vô hiệu OOM killer để “giúp bài lab chạy”.

## 24. Lab A bước 1: tạo container nhưng chưa start

Trên Linux shell của VM thử nghiệm:

```bash
docker context show
docker info
```

Tạo container với hard memory limit **64 MiB**, swap budget tương ứng (trên runtime hỗ trợ) và mã cấp phát có giới hạn:

```bash
docker create \
  --name oomlab-memory \
  --network none \
  --memory=64m \
  --memory-swap=64m \
  --pids-limit=64 \
  python:3.12-alpine \
  python -u -c '
import time

blocks = []
for index in range(12):
    blocks.append(bytearray(8 * 1024 * 1024))
    print("allocated_mib=", (index + 1) * 8, flush=True)
    time.sleep(0.2)

print("finished allocation without OOM", flush=True)
'
```

`bytearray` thường làm bộ nhớ thực được cấp phát/touch, nên khi vượt khoảng 64 MiB cgroup usage (kể cả Python runtime overhead), kernel có thể kết thúc process. Tuy nhiên **kết quả không tuyệt đối** nếu kernel/Engine/swap/cgroup không hỗ trợ áp giới hạn đúng như kỳ vọng.

**Không đặt `--rm`** ở đây để còn inspect trạng thái khi process đã thoát. `docker create` chỉ tạo container object; Python chưa chạy.

### Kiểm tra limits trước khi start

```bash
docker inspect oomlab-memory --format \
  'memory={{.HostConfig.Memory}} memorySwap={{.HostConfig.MemorySwap}} pids={{.HostConfig.PidsLimit}}'
```

Giá trị mong đợi về bytes:

```text
memory=67108864 memorySwap=67108864 pids=64
```

Nếu `memory=0`, mismatch hoặc daemon báo không có memory cgroup support, **dừng lab, không start**. `MemorySwap` được diễn giải theo Docker Linux; inspect chỉ là cấu hình, cần đảm bảo kernel thực sự enforcing limits theo môi trường VM.

## 25. Lab A bước 2: chạy có kiểm soát, rồi đọc dấu vết

Khi preflight đã đạt:

```bash
docker start -a oomlab-memory
```

Lệnh attach theo dõi stdout đến khi process exit. **Lỗi/kết thúc khác 0 là kết quả được dự kiến** của một thử nghiệm OOM. Đừng tự động retry vô hạn.

Sau khi nó dừng:

```bash
docker ps -a --filter name=oomlab-memory
```

```bash
docker inspect oomlab-memory --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}'
```

```bash
docker logs --timestamps oomlab-memory
```

Một kết quả thường gặp trên Docker Engine Linux có cgroup enforcement:

```text
status=exited exit=137 oom=true
```

Logs có thể dừng ở một mức cấp phát nhỏ hơn 96 MiB vì **cả Python interpreter và những memory allocations khác** đều được tính. Không cần thấy dòng `"finished allocation without OOM"`; nếu thấy dòng ấy, giới hạn có thể không được enforce theo dự kiến hoặc môi trường có hành vi khác — phải điều tra thay vì tuyên bố test pass.

### Đọc host kernel logs nếu được phép

Trên VM:

```bash
journalctl -k --since "10 minutes ago" --no-pager
```

Tìm dấu hiệu OOM kill trùng timestamp và process `python`. Kernel không bắt buộc luôn in mọi chi tiết theo cùng một mẫu; dùng output làm bằng chứng bổ sung.

**Không có memory log trong container không có nghĩa container không bị OOM**: SIGKILL không cho Python ghi thêm thông báo cleanup.

## 26. Lab A bước 3: kết quả và những giới hạn cần nhận diện

### Khi lab đạt

Đối chiếu:

- `.HostConfig.Memory` đã có hard limit 64 MiB.
- `.State.ExitCode` thường là 137.
- `.State.OOMKilled` thường là true.
- Docker/host có event/log tương ứng nếu được thu đúng lúc.
- Container đã dừng; image `python:3.12-alpine` vẫn nguyên vẹn.
- Không có dữ liệu host production bị gắn vào container.

### Khi lab không đạt mong đợi

| Kết quả | Điều cần kiểm tra |
| --- | --- |
| Docker báo memory limit không hỗ trợ | Linux kernel/cgroup/rootless/Desktop environment |
| Process hoàn thành 96 MiB và thoát 0 | Giới hạn không được enforce hoặc accounting khác |
| Exit 137 nhưng OOMKilled false | Có SIGKILL khác hoặc sự khác biệt runtime; xem kernel/events |
| Exit 1 vì Python exception | Lỗi trong command/runtime, chưa chứng minh kernel OOM |
| Container không tạo được | Image pull, flags, tên trùng, Docker context |
| VM mất ổn định | Cần dừng experiment, kiểm tra host capacity và cgroup safety |

**Không tăng allocation lên hàng gigabytes** để “chắc chắn có OOM” trên host chưa rõ giới hạn. Phương án an toàn là sửa cấu hình VM/cgroup và kiểm tra lại preflight.

### Dọn container lab

```bash
docker rm oomlab-memory
```

Chỉ xóa container có đúng tên và thuộc bài tập; không chạy `docker system prune` hoặc dọn những containers khác.

## 27. Bài lab B: exit 137 nhưng không phải OOM

**Mục đích:** cho người học thấy `ExitCode=137` có thể xuất hiện khi một process bị **SIGKILL chủ động**, ngay cả khi bộ nhớ không tăng.

Chỉ chạy trên Docker Engine thử nghiệm, tên `oomlab-sigkill` chưa tồn tại.

### Tạo container ngủ, có memory limit nhưng không stress memory

```bash
docker run -d \
  --name oomlab-sigkill \
  --network none \
  --memory=64m \
  --memory-swap=64m \
  alpine:3.21 \
  sh -c 'exec sleep 600'
```

`exec sleep` làm PID 1 trực tiếp chạy `sleep` sau khi shell được thay; chương trình không cố cấp phát lượng RAM lớn.

### Xác minh trạng thái chạy

```bash
docker inspect oomlab-sigkill --format \
  'status={{.State.Status}} memory={{.HostConfig.Memory}}'
```

### Gửi SIGKILL — chỉ cho container lab

```bash
docker kill --signal=KILL oomlab-sigkill
```

Đây là **lệnh kết thúc cưỡng bức** và không được áp dụng cho production service trong quá trình chẩn đoán thông thường.

Sau đó:

```bash
docker inspect oomlab-sigkill --format \
  'exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
```

Kết quả mong đợi:

```text
exit=137 oom=false
```

Giá trị `OOMKilled=false` là một khác biệt quan trọng với lab A, trên môi trường Engine ghi nhận trạng thái theo cách thông thường. Nếu khác, kiểm tra events/kernel logs và đảm bảo không có một tình huống OOM thật trùng lúc.

### Dọn

```bash
docker rm oomlab-sigkill
```

**Kết luận lab B:** `137` là **dấu hiệu về phương thức kết thúc**, không phải chẩn đoán nguyên nhân cuối cùng.

## 28. Bài lab C: khai báo giới hạn bằng Docker Compose

Một Compose service dùng giới hạn tài nguyên có thể minh họa hoàn toàn trong project thử nghiệm, không cần Dockerfile riêng.

Tạo thư mục mới, ví dụ:

```text
oom-compose-lab/
└── compose.yaml
```

Nội dung `compose.yaml`:

```yaml
name: oom-compose-lab

services:
  memory-demo:
    image: python:3.12-alpine
    network_mode: "none"
    restart: "no"
    mem_limit: 64m
    mem_reservation: 32m
    memswap_limit: 64m
    pids_limit: 64
    command:
      - python
      - -u
      - -c
      - |
        import time

        chunks = []
        for n in range(12):
            chunks.append(bytearray(8 * 1024 * 1024))
            print("allocated_mib=", (n + 1) * 8, flush=True)
            time.sleep(0.2)
```

**Mục đích của `restart: "no"`:** sau OOM, container không tự restart và che dấu state lần chạy thử. Không nên để `restart: always` trong một lab cố tình kết thúc do memory.

### Phạm vi hỗ trợ Compose

Các trường `mem_limit`, `mem_reservation`, `memswap_limit`, `pids_limit` được xử lý theo phiên bản Compose/Engine và platform tương ứng. Nếu Compose từ chối một field hoặc cgroup không hỗ trợ, **không bỏ qua lỗi và giả định limits đã có hiệu lực**. Đối chiếu `docker compose config` và Docker inspect.

Với Swarm, resource limits của service tasks dùng hệ `deploy.resources` và hành vi orchestrator; không đánh đồng local Compose với `docker stack deploy`. Ngay cả khi bản Compose hiện đại hỗ trợ một số `deploy.resources`, vẫn cần kiểm tra cấu hình runtime thực.

## 29. Lab C: chạy, xem sự kiện, thu bằng chứng

Trong thư mục chứa `compose.yaml`:

```bash
docker context show
docker compose version
docker compose config
```

Tạo service:

```bash
docker compose up -d
```

Sau một khoảng rất ngắn, nó có thể đã `Exited`; xem cả containers dừng:

```bash
docker compose ps -a
docker compose logs --timestamps memory-demo
```

Lấy ID kể cả khi đã thoát trên bản Compose hỗ trợ:

```bash
docker compose ps -a -q memory-demo
```

Thay `CONTAINER_ID` bằng kết quả thực:

```bash
docker inspect CONTAINER_ID --format \
  'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} memory={{.HostConfig.Memory}} reservation={{.HostConfig.MemoryReservation}} swap={{.HostConfig.MemorySwap}}'
```

So sánh với giới hạn trong YAML. Nếu thấy OOMKilled true, cần đối chiếu lỗi này với bài lab A. Nếu không, kiểm tra cgroup/runtime support thay vì sửa code tăng cấp phát vô giới hạn.

### Tác động của một override Compose

Nếu thêm một file dev/prod khác, Compose merge có thể thay resources hoặc restart policy. Do đó khi vận hành thực:

```bash
docker compose -f compose.yaml -f compose.prod.yaml config
```

được dùng để xem cấu hình **mong muốn** sau merge, còn `docker inspect` kiểm tra **container đã tạo**. Hai thứ có thể khác nếu container chưa được recreate sau khi sửa file.

### Dọn đúng project thử nghiệm

```bash
docker compose down
```

File demo không khai báo named volumes. Không cần `down -v`, cũng không cần prune images/cache trên Docker host.

## 30. `restart` có thể che khuất OOM và gây vòng lặp

Giả sử một service:

```yaml
services:
  api:
    image: example/api:1.0
    restart: always
    mem_limit: 256m
```

Đây là ví dụ cấu hình, image không được bảo đảm tồn tại.

Nếu mỗi lần chạy app lại tăng memory đến 256m rồi bị kill, Docker có thể **khởi động lại** theo restart policy. Monitoring nhìn thấy service đang `running` tại một thời điểm nhưng traffic liên tục bị ngắt.

### Những dấu hiệu của restart loop

- `.RestartCount` tăng.
- HTTP 502/503 hoặc connection reset theo chu kỳ.
- Log app liên tục in “starting...” rồi mất đột ngột.
- OOM events/kills tăng.
- Memory usage tăng lại nhanh sau mỗi restart.
- Readiness/healthcheck dao động.

**Không dùng restart policy làm phương pháp khắc phục memory leak.** Nó có thể là biện pháp phục hồi tạm, nhưng phải có cảnh báo khi OOM/restarts vượt ngưỡng, đồng thời xử lý root cause.

### Healthcheck không phải memory budget

Docker healthcheck xác định trạng thái sức khỏe theo probe. Nó không tự tăng giới hạn bộ nhớ, không nhất thiết tự restart một container chỉ vì `unhealthy`, và có thể không phát hiện memory leak trước khi PID 1 bị kill.

## 31. Thiết kế giới hạn phù hợp: không lấy peak bình thường làm hard limit

Một service có workload biến thiên:

```text
Idle memory
  ↓
Normal steady-state
  ↓
Burst hợp lệ
  ↓
GC/native/cache/spike
  ↓
Memory hard limit
```

Nếu hard limit quá gần steady-state, dịch vụ sẽ có ít headroom cho burst. Nếu quá cao so với host, một container lỗi có thể gây host-wide pressure.

### Quy trình sizing dựa trên đo lường

1. Xác định workload profile: concurrency, payload size, batch size và external dependencies.
2. Thu memory usage và peak trong **tải đại diện** (bao gồm khởi động/warmup).
3. Phân tích memory categories: heap, native, threads, page cache, tmpfs.
4. Cấu hình application-level heap/concurrency/batching trước khi chỉ tăng hard limit.
5. Chọn limit có **headroom** cho burst và GC, phù hợp dung lượng host.
6. Kiểm tra tổng memory budgets của tất cả containers + OS/daemon/monitoring.
7. Dùng soft reservation khi phù hợp; không xem nó là bảo đảm phân bổ RAM vật lý.
8. Kiểm thử load, OOM behavior, restart, recover và dữ liệu trong môi trường tương đương.
9. Theo dõi p95/p99 memory, OOM counters, latency và các khoảng tăng dần sau deploy.
10. Điều chỉnh sau khi có bằng chứng mới.

**Không có công thức “luôn đặt limit = heap x 1,2” đúng cho mọi runtime.** Chênh lệch ngoài heap phụ thuộc thread count, native libraries, page cache, file mmap, IO và workload.

## 32. Tăng memory limit có giải quyết được root cause không?

Ba lớp biện pháp:

| Tình huống | Biện pháp tạm thời | Biện pháp gốc |
| --- | --- | --- |
| Giới hạn 128m nhưng workload hợp lệ cần 256m | Tăng limit sau khi kiểm tra host capacity | Capacity planning và sizing |
| Memory tăng không ngừng dù traffic ổn định | Giảm concurrency/restart có kiểm soát | Sửa memory leak, cache eviction, lifecycle |
| Batch job tải dữ liệu quá lớn | Chia batch/stream, tăng headroom tạm | Thiết kế streaming/backpressure |
| OOM xuất hiện sau release mới | Rollback artifact có kiểm soát | Regression analysis và test |
| Host RAM cạn do nhiều containers | Chuyển workload/scale host, hạn chế ảnh hưởng | Scheduling và aggregate budgets |
| Tmpfs lớn hoặc `/dev/shm` tăng | Giảm dữ liệu tạm/giới hạn hợp lý | Chuyển dữ liệu bền ra storage phù hợp |
| JVM heap nhỏ nhưng container memory còn | Điều chỉnh heap trong ngân sách cgroup | Phân tích heap và GC/native |
| JVM heap sát container hard limit | Giảm heap hoặc tăng limit đúng cách | Thiết kế đủ outside-heap headroom |
| CPU throttling gây backlog | Giảm tải hoặc tăng CPU budget | Sửa concurrency, performance và autoscaling |

Một cấu hình memory limit mới nên được **review như thay đổi triển khai**, không áp dụng với lệnh ad-hoc rồi quên cập nhật Compose/source-of-truth.

### Cập nhật giới hạn của container đang chạy

Docker có khả năng cập nhật **một số** resource limits bằng `docker update` trên các platform được hỗ trợ. Nhưng không phải mọi cờ/runtime đều có thể đổi online, và việc tăng memory không tự sửa leak.

Đối với Compose, thay `mem_limit` rồi chạy `docker compose up -d` có thể gây **recreate** container tùy diff/semantics. Cần maintenance plan cho stateful services; đừng áp dụng thẳng khi đang sự cố mà không xác định impact.

## 33. Resource limits và dữ liệu: vì sao OOM có thể thành sự cố integrity?

Container OOM kill có thể cắt ngang:

- Database transaction chưa commit hoặc WAL flush.
- File upload đang ghi dở.
- JSON/state file đang được ghi đè trực tiếp.
- Message processing trước khi gửi ACK.
- Cache/index rebuild.
- Batch import và schema migration.

**SIGKILL không cho tiến trình cleanup theo quy trình bình thường.** Vì vậy hệ thống cần thiết kế recovery **trước khi** gặp OOM:

1. Dùng transactional database/WAL và backup theo chính sách.
2. Ghi file tạm + atomic rename khi đúng filesystem và phù hợp dữ liệu.
3. `fsync`/durability semantics nếu cần, hiểu giới hạn filesystem.
4. Quản lý in-flight queue jobs bằng ACK/retry/idempotency.
5. Có readiness/startup health để không nhận traffic trước khi recovery xong.
6. Kiểm tra duplicate writes hoặc partial outputs sau restart.
7. Không xóa named volumes chỉ vì container cũ bị OOM.

Một “restart tự động thành công” chỉ xác minh lifecycle, không xác minh **dữ liệu còn đúng**.

## 34. BuildKit và quá trình build cũng có thể thiếu bộ nhớ

Một lỗi “Docker out of memory” đôi khi xuất hiện **trong quá trình build image**, không phải runtime service container.

Ví dụ:

```bash
docker buildx build --progress=plain -t example/app:dev .
```

Một compiler, linker, package manager hoặc test trong bước Dockerfile `RUN` có thể dùng nhiều memory và bị kill theo giới hạn của builder/container/VM.

### Phân biệt hai đường chẩn đoán

| Runtime container OOM | Build-time OOM |
| --- | --- |
| Quan sát `docker ps -a`, `.State`, events của service container | Quan sát build logs, BuildKit worker/builder limits |
| Docker Compose service `mem_limit` có thể liên quan | Builder có thể nằm trong container BuildKit riêng hoặc driver khác |
| Exit 137 của service process | Build step `RUN` thất bại, có thể báo exit 137 hoặc kết nối builder mất |
| Sửa app concurrency/runtime limit | Sửa build concurrency, linker/compiler memory, builder capacity |
| Dữ liệu trong runtime volumes | Build cache/artifacts/context có vòng đời khác |

**Không mặc định `docker inspect api` sẽ cho biết vì sao một `docker buildx build` bị kill.** Cần xác định builder driver (`docker`, `docker-container`, remote...) và tài nguyên của nó.

### Bảo mật khi điều tra build

Build logs và environment có thể chứa secret nếu pipeline cấu hình sai. Không in toàn bộ build args/secret mounts ra issue công khai; áp dụng redaction và chính sách BuildKit secrets theo module chuỗi cung ứng.

## 35. Docker Desktop, remote Engine, rootless và OS khác

### Docker Desktop

Linux containers thường chạy trong Linux VM/WSL. `--memory` áp dụng trong phạm vi Engine/VM, còn RAM của laptop được chia cho host OS và VM. **Container OOM, Linux VM OOM và host OS memory pressure là các lớp khác nhau**.

Khi gặp sự cố trên Desktop:

- Kiểm tra Docker context và VM resource settings theo phiên bản.
- Kiểm tra container limit và VM/WSL memory budget.
- Phân biệt Docker Engine log với host OS memory monitoring.
- Xác minh dữ liệu trong volume trước khi reset/reinstall Desktop.
- Không mặc định một restart VM giữ tiến trình và tmpfs của container.

### Remote Engine

Nếu CLI trỏ tới remote host, `docker stats`, `docker inspect` và OOM state thuộc remote daemon. `journalctl -k` phải chạy trên **host Linux có quyền**, không trên laptop rồi suy luận log thuộc remote.

### Rootless Docker

Rootless Engine có user services/cgroup delegation khác nhau; một số resource flags có thể không được enforce nếu host không cấp controllers. Kiểm tra Docker Info, cgroup version, runtime support và actual counters.

### Windows containers

Các lệnh Linux `/sys/fs/cgroup`, `SIGKILL` và `NoNewPrivs` không áp dụng nguyên dạng. Windows có resource controls, isolation modes và diagnostics riêng; không chuyển lab Linux trực tiếp sang Windows containers.

## 36. Bảo mật trong chẩn đoán và phản ứng OOM

Một incident response OOM không nên tạo thêm vấn đề bảo mật.

### Tránh những hành động thường bị lạm dụng

- Không mount Docker socket vào container ứng dụng để “xem status”.
- Không chạy `--privileged` hoặc tắt seccomp/LSM chỉ để đọc memory metrics.
- Không đọc/tải heap dump chứa tokens, PII hoặc nội dung người dùng lên nơi công khai.
- Không tắt OOM killer trên host/container không có memory budget được kiểm soát.
- Không tăng `--memory-swap` vô hạn rồi để host thrash.
- Không dùng `docker system prune -a --volumes` vì container OOM.
- Không chỉnh trực tiếp cgroup files/host kernel knobs trên production khi chưa có authority/runbook.
- Không phát tán `.Config.Env` đầy đủ từ `docker inspect` vào ticket công khai.

### Chẩn đoán ít quyền hơn

Ưu tiên Docker inspect/logs/events có quyền quản trị được giới hạn; external metrics từ agent được phép; app metrics về heap/native/concurrency; cgroup counters qua collector; và một môi trường tái hiện riêng cho stress/OOM tests.

**Cần tách quyền quan sát với quyền thay đổi:** đọc `docker stats` và inspect không đòi hỏi phải xóa hay restart bất kỳ container nào.

## 37. Troubleshooting theo từng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hành động có bằng chứng |
| --- | --- | --- |
| Container dừng, exit 137, `OOMKilled=true` | Cgroup/host OOM liên quan container | Kernel logs, memory.events và peak metrics |
| Exit 137 nhưng OOMKilled false | SIGKILL ngoài OOM hoặc state đã đổi | Event timeline, operator action, systemd-oomd |
| Exit 143 sau deploy | SIGTERM/dừng có kiểm soát | Stop timeout, signal handling, shutdown logs |
| JVM ném OutOfMemoryError | Heap/metaspace/native tùy message | Heap/GC logs, JDK config, cgroup RSS |
| Node.js fatal heap error | V8 heap exhaustion | Heap profile, memory external/Buffer |
| Python bị kill không traceback | Kernel SIGKILL có thể | Inspect/events/kernel, đỉnh allocations |
| Có OOM log nhưng service vẫn running | Child process chết, PID 1 sống | Child supervisor, cgroup counters |
| `docker stats` ít dùng memory nhưng lại OOM | Đỉnh ngắn, cache accounting, swap | Cgroup peak/events, high-res monitoring |
| Memory usage cứ tăng sau mỗi request | Leak/retained objects/cache growth | Profiling theo request/concurrency |
| Memory tăng rồi ổn định | Cache/warmup hợp lệ có thể | So peak/limit và steady-state |
| OOM khi import file lớn | Batch quá lớn/không streaming | Input sizes, batching, file IO |
| OOM chỉ khi tăng worker count | Mỗi worker nhân bản heap/cache | Per-process RSS, concurrency settings |
| API chậm trước khi OOM | CPU throttling, swap, GC pressure | CPU quotas, swap IO, latency tracing |
| Container còn running nhưng không tạo thread | PIDs limit | pids counters, `.HostConfig.PidsLimit` |
| Không mở thêm file/socket | FD limit | `ulimit`, `/proc/1/limits`, FD usage |
| File write báo ENOSPC | Disk/inode hoặc tmpfs đầy | Filesystem/quota metrics |
| `/dev/shm` đầy khi chạy browser | Shared memory mount quá nhỏ | Mount size/usage, app runtime config |
| Host cũng mất SSH | Host-wide OOM hoặc IO pressure | Kernel journal, node monitoring |
| Compose config có mem_limit nhưng inspect=0 | Runtime chưa áp dụng/chưa recreate/sai file | `docker compose config`, inspect đúng container |
| RestartCount tăng nhưng health luôn xanh lúc xem | Restart loop giữa các probes | Timeline alerts, SLO metrics |
| Container bị xóa ngay sau crash | `--rm` hoặc automation cleanup | Centralized logs/events, run without --rm khi debug |
| Mới nâng Engine/kernel thì OOM xuất hiện | Cgroup/accounting/runtime behavior thay | Version matrix, host logs, telemetry |
| Một service tăng memory limit làm service khác chết | Aggregate host budget bị vượt | Node capacity, scheduling, reservations |
| Có `MemorySwap=-1` và độ trễ rất cao | Swap thrashing | Swap usage, IO latency, host memory |
| Log bị ngắt đột ngột | SIGKILL hoặc pipeline log lỗi | Kernel/events, external monitoring |
| Healthcheck fail sau OOM recovery | Dependency/state recovery chưa xong | Startup readiness, transaction checks |
| Database bị corrupt sau crash | Transaction/durability logic không đủ | DB-native recovery, backup/restore |
| Lỗi chỉ xảy ra trên Docker Desktop | VM memory settings/WSL pressure | Desktop/WSL resources và cgroup |
| Lỗi chỉ trên rootless Engine | Controller delegation/limits không áp | Docker Info và cgroup files |

### Trình tự chẩn đoán tối thiểu

```text
Đúng host/context?
  ↓
Container đã exited hay chỉ unhealthy?
  ↓
State: ExitCode + OOMKilled + StartedAt + RestartCount
  ↓
Docker events + kernel/systemd logs + metrics
  ↓
Memory cgroup v1/v2, hard limit, swap và host pressure
  ↓
Application heap/native/cache/concurrency
  ↓
Root cause → sửa có kiểm soát → load/recovery test
```

## 38. Checklist production trước khi đánh dấu đã xử lý

| Câu hỏi | Bằng chứng |
| --- | --- |
| Đã xác định đúng container và image digest? | Context, container ID, release ID |
| Đã lưu state trước khi restart? | ExitCode, OOMKilled, StartedAt, RestartCount |
| Có timeline events/kernel logs? | Timestamps cùng UTC, source rõ ràng |
| Đã phân biệt SIGKILL với OOM? | OOM counters/logs vs operator/timeout |
| Cgroup version và memory limit đã xác minh? | Docker info, memory.max/v1 equivalent |
| Reservation/swap được hiểu đúng? | Engine HostConfig và host support |
| Có memory usage history thay vì một snapshot? | Peak/time series/oom_kill counters |
| Đã xem host-wide pressure? | RAM, swap, PSI, kernel/systemd-oomd |
| Có xem tmpfs/shm/child process? | Cgroup memory.stat, mount usage, process metrics |
| Có phân biệt CPU/PIDs/ulimits/disk? | Triệu chứng đặc thù, counters |
| Có xử lý app-level memory nguyên nhân gốc? | Heap/native profiling, concurrency |
| Limits hợp với host capacity? | Tổng ngân sách, burst và headroom |
| Restart policy không che sự cố? | Alerts theo events, restart counts |
| Đã xác minh image/config mới đúng rollout? | Digest, Compose config, inspect runtime |
| Có kiểm thử trên load tương đương? | Peak/RSS/latency/recovery |
| Không dùng destructive cleanup? | Không prune/down -v tùy tiện |
| Dữ liệu stateful còn nhất quán? | DB checks, queue idempotency, file integrity |
| Backpressure/traffic throttling có hiệu quả? | Request latency/queue metrics |
| Có bảo vệ secret trong logs/dumps? | Redaction, retention, access control |
| Có theo dõi recurrence sau deploy? | OOM counters + SLO windows |
| Có stop/rollback trigger? | Tiêu chí canary/incident |
| Runbook đã cập nhật? | Root cause, owner, quyết định và bằng chứng |

**Tiêu chí hoàn thành:** xác định được **đúng nguyên nhân kết thúc**, sửa nguyên nhân hoặc giới hạn theo dữ liệu đo được, không làm host mất ổn định, workload phục hồi **đúng chức năng và dữ liệu**, và monitoring có thể phát hiện lỗi lặp lại.

## 39. Câu hỏi tự kiểm tra

1. Vì sao exit code 137 không tự chứng minh container bị OOM?
2. `137 = 128 + 9` liên hệ tới signal nào trên Linux?
3. `.State.OOMKilled` nói gì và giới hạn của nó là gì?
4. Vì sao cần chạy `docker ps -a` thay vì chỉ `docker ps` khi điều tra?
5. Khi một container tự restart, những bằng chứng nào có thể bị che đi?
6. Docker events `oom` khác gì kernel `oom-kill` log?
7. Vì sao `.State.OOMKilled=false` không luôn loại trừ host-level OOM?
8. Điều gì xảy ra nếu kernel kill child process nhưng PID 1 còn sống?
9. Làm sao phân biệt application heap OOM với cgroup OOM kill?
10. Vì sao `docker stats` chỉ phản ánh snapshot và có thể bỏ sót peak?
11. `memory.current`, `memory.max`, `memory.events` ở cgroup v2 có ý nghĩa gì?
12. `oom` và `oom_kill` counters có nhất thiết bằng nhau không?
13. Cgroup v1 và v2 dùng những file nào để quan sát memory?
14. Hard memory limit khác memory reservation thế nào?
15. `--memory-swap` của Docker CLI khác `memory.swap.max` trong cgroup v2 ra sao?
16. Khi `--memory=256m --memory-swap=256m`, kỳ vọng swap thế nào trên Linux hỗ trợ?
17. Vì sao thêm swap không phải cách sửa memory leak tốt?
18. Vì sao `--oom-kill-disable` có thể làm tăng rủi ro cho host?
19. CPU quota trực tiếp có kill process khi vượt quota không?
20. CPU throttling có thể làm memory pressure tăng gián tiếp qua cơ chế gì?
21. PIDs limit và FD limit gây những loại lỗi nào?
22. Tmpfs và `/dev/shm` có thể làm tăng cgroup memory usage thế nào?
23. Vì sao heap limit 512 MiB không nên đặt đúng bằng cgroup memory limit 512 MiB?
24. Những loại memory ngoài heap mà JVM/Node/Python/Go cần tính là gì?
25. Container không đặt `--memory` có thể bị host OOM không?
26. Trong lab A, vì sao phải `docker create` và inspect limit trước khi start?
27. Lab A giới hạn tối đa lượng cấp phát Python bằng cơ chế nào?
28. Kết quả kỳ vọng của lab A là gì nếu memory cgroup enforcement hoạt động?
29. Vì sao lab A không được chạy trên Docker host có production workload?
30. Lab B chứng minh điều gì bằng `docker kill --signal=KILL`?
31. Vì sao lab C dùng `restart: "no"`?
32. Vì sao Compose `config` và Docker `inspect` cần được đối chiếu?
33. Vì sao `deploy.resources` trong Swarm không nên tự coi giống hệt local Compose?
34. Khi container bị OOM rồi tự restart, làm sao chứng minh dữ liệu vẫn nhất quán?
35. Một lỗi `No space left on device` có nhất thiết là memory OOM không?
36. OOM xảy ra trong BuildKit nên chẩn đoán khác runtime container như thế nào?
37. Vì sao memory time series và release timeline quan trọng hơn một ảnh chụp sau sự cố?
38. Những điều gì cho thấy tăng memory limit chỉ che memory leak?
39. Khi nhiều containers cùng host chết, nên xem phạm vi nào đầu tiên?
40. Vì sao không nên xuất heap dumps/logs chưa redacted ra issue công khai?
41. Nếu container đã bị xóa, còn nguồn bằng chứng nào có thể giữ lại?
42. Những tín hiệu nào phải được giám sát để phát hiện OOM tái diễn sớm?
43. Vì sao `restart: always` không chứng minh service luôn sẵn sàng?
44. Khi nào cần chuyển traffic/giảm concurrency trước khi điều tra sâu?
45. Nếu một job xử lý message bị SIGKILL trước ACK, thiết kế idempotency có vai trò gì?
46. Vì sao không nên đổi memory limit, CPU limit và image đồng thời nếu muốn xác định nguyên nhân?
47. Vì sao Docker Desktop VM OOM không hoàn toàn tương đương host OS memory pressure?
48. Kết quả `docker inspect` cho thấy memory hard limit nhưng cgroup runtime không enforce thì phải làm gì?
49. Sau khi tăng limit, điều kiện nào cho phép kết luận bản sửa đã đủ ổn định?
50. Những thông tin nào nên ghi vào runbook để xử lý sự cố nhanh hơn trong lần sau?

**Ghi nhớ:** **Container bị kết thúc với `ExitCode=137` chưa đủ kết luận OOM**; phải đối chiếu `.State.OOMKilled`, Docker events, cgroup counters, kernel logs và timeline. **`--memory` là giới hạn cứng**, reservation là cơ chế mềm theo môi trường, còn `--memory-swap` phải được hiểu trong quan hệ RAM + swap và khả năng hỗ trợ của host. `docker stats` là ảnh chụp, không thay memory peak/history. CPU/PIDs/file descriptors/disk/tmpfs gây các loại lỗi tài nguyên khác nhau. Khi xảy ra OOM, ưu tiên **giữ bằng chứng, bảo toàn dữ liệu, phân loại container-vs-host OOM và đo heap/native/concurrency**, rồi sửa nguyên nhân, giới hạn và capacity có kiểm soát. **Đừng dùng restart loop, vô hiệu OOM killer hoặc dọn volume để che sự cố**; hãy xác minh trên tải đại diện và theo dõi nguy cơ tái diễn.

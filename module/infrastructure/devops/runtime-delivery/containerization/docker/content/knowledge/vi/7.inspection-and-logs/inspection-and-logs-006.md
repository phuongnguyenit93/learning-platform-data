# Xem tiến trình và mức tài nguyên bằng `docker top`, `docker stats`

## Mục tiêu và bối cảnh

Trong chương **Kiểm tra và nhật ký** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, hai câu hỏi căn bản khi vận hành là: **Container đang chạy những tiến trình nào?** và **Các tiến trình đó đang tiêu thụ bao nhiêu tài nguyên?** Docker cung cấp hai lệnh phù hợp với bước quan sát đầu tiên:

- `docker top` hiển thị danh sách tiến trình trong một container.
- `docker stats` hiển thị số liệu CPU, bộ nhớ, mạng, block I/O và số tác vụ của container đang chạy.

Việc hiểu hai lệnh này kết nối trực tiếp với kiến trúc Docker Engine, namespaces và cgroups, các giới hạn tài nguyên khi chạy container, cũng như quá trình xử lý sự cố sau khi build và triển khai bằng Dockerfile, BuildKit và Compose. Chỉ số tài nguyên cũng hỗ trợ xác định nhu cầu tối ưu image, cấu hình runtime và bảo mật vận hành, nhưng bản thân các lệnh không thể chứng minh dịch vụ đang đáp ứng nghiệp vụ.

Sau bài này, người học có thể:

1. Dùng `docker top` để xác định tiến trình đang có trong container, tìm PID chính, tiến trình con và các dấu hiệu bất thường.
2. Dùng `docker stats` ở chế độ theo dõi liên tục, lấy một mẫu với `--no-stream` và trình bày cột bằng `--format`.
3. Giải thích các trường `CPU %`, `MEM USAGE / LIMIT`, `MEM %`, `NET I/O`, `BLOCK I/O`, `PIDS`, tránh suy luận sai về phần trăm CPU, cache bộ nhớ và I/O.
4. Đối chiếu quan sát từ hai lệnh với `docker inspect`, `docker logs`, cgroups, metrics của host và ứng dụng khi chẩn đoán sự cố.
5. Thực hiện bài thực hành an toàn trên Docker Engine Linux, đặt giới hạn tài nguyên và dọn dẹp đúng container thử nghiệm.

> **Phạm vi:** Các ví dụ dùng Docker Engine trên Linux, Docker CLI trong shell Bash, có quyền kết nối Docker daemon. Cú pháp tùy chọn của `docker top` phụ thuộc môi trường chạy Docker/tiện ích `ps` ở phía host; một số tính năng và cách hiển thị khác nhau trên Docker Desktop, Windows containers và môi trường rootless.

## 1. Hai góc nhìn: tiến trình và tài nguyên

Một container là tập hợp tiến trình được Docker quản lý dưới các namespace và cgroup phù hợp. Trên Linux, nó vẫn dùng kernel của host; container không có kernel riêng. `docker top` đặt trọng tâm vào **danh tính, trạng thái và mối quan hệ của tiến trình**. `docker stats` đặt trọng tâm vào **mức sử dụng và giới hạn tài nguyên** mà daemon ghi nhận.

```mermaid
flowchart TB
    U["Người vận hành"] --> T["docker top <container>"]
    U --> S["docker stats <container>"]
    T --> P["Danh sách tiến trình<br/>PID, USER, STAT, COMMAND..."]
    S --> M["Thống kê tài nguyên<br/>CPU, RAM, network, I/O, PIDs"]
    P --> D["Đối chiếu daemon / runtime"]
    M --> D
    D --> K["Linux kernel<br/>namespaces + cgroups"]
    D --> A["docker inspect / logs<br/>host và app metrics"]
```

| Câu hỏi | Công cụ bắt đầu phù hợp | Vì sao |
| --- | --- | --- |
| Container đang có những tiến trình nào? | `docker top` | Liệt kê tiến trình và lệnh thực thi |
| Có worker con hoặc thread nào tăng bất thường? | `docker top` kết hợp `docker stats` | So sánh chi tiết process với PIDS và CPU |
| Container dùng bao nhiêu CPU, RAM? | `docker stats` | Hiển thị usage và một phần giới hạn |
| Tại sao container vừa kết thúc? | `docker inspect`, `docker logs`, events và host logs | Container đã dừng có thể không còn mẫu stats/top |
| Vì sao request API trả lỗi 500? | Application logs/metrics/traces trước, stats/top hỗ trợ | Container chạy ít CPU vẫn có thể lỗi nghiệp vụ |
| Dữ liệu có bị mất sau recreate? | Storage/volume, backup và ứng dụng | `docker top`/`stats` không xác minh dữ liệu bền vững |

Không nên suy ra “container healthy” chỉ vì `docker top` hiển thị PID 1 hoặc `docker stats` có số liệu. Một tiến trình có thể vẫn chạy nhưng bị deadlock, không kết nối database được hoặc trả nội dung sai.

## 2. Preflight: xác định đúng container và daemon

Trước khi xem hoặc can thiệp, phải xác định Docker CLI đang trỏ đến **đúng Docker Engine**. `docker context` hoặc biến `DOCKER_HOST` có thể khiến lệnh thao tác trên daemon từ xa.

```bash
docker context show
docker context ls
docker version
docker ps
docker ps -a
```

`docker version` cần có phần Server để chứng minh CLI kết nối được daemon. `docker ps` mặc định liệt kê container đang chạy; `docker ps -a` liệt kê cả những container đã dừng.

Nếu không biết tên container, có thể lọc:

```bash
docker ps --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Image}}'
docker ps --filter 'name=api'
docker ps --filter 'label=learning.lab=inspection-006'
```

Trong ví dụ tiếp theo, ký hiệu `<container>` là **ID hoặc tên container thực sự đang chạy**, không phải chuỗi cần nhập nguyên văn vào shell. Người có quyền gọi Docker daemon rootful thường sở hữu quyền rất cao trên host; không cấp quyền truy cập Docker socket chỉ để ai đó “xem thống kê” mà chưa cân nhắc ranh giới bảo mật.

## 3. `docker top`: xem tiến trình từ phía Docker Engine

### 3.1. Cú pháp và kết quả cơ bản

```bash
docker top <container>

# Cú pháp tương đương qua nhóm subcommand:
docker container top <container>
```

Ví dụ minh họa đầu ra trên một Linux host:

```text
UID       PID     PPID    C     STIME   TTY     TIME      CMD
root      14321   14290   0     11:05   ?       00:00:00  sleep 300
```

Đây là **đầu ra minh họa**, không phải PID thực từ máy người học; cột có thể khác giữa các bản phân phối. Lệnh hỏi Docker daemon những tiến trình thuộc container, không đòi trong image phải có `/bin/ps`. Vì vậy `docker top` vẫn hữu ích với nhiều image tối giản không cài `ps`, shell hay công cụ quản trị bên trong.

`docker top` thường yêu cầu container **đang chạy**. Nếu container đã thoát hoặc bị xóa, hãy dùng `docker inspect`, `docker logs` hay bộ thu thập metrics/log đã cấu hình để nghiên cứu trạng thái cuối.

### 3.2. Truyền tùy chọn của `ps`

Docker cho phép truyền các tùy chọn định dạng danh sách process sau tên container:

```bash
docker top <container> -eo pid,ppid,user,stat,etime,args
```

Các cột ví dụ:

| Trường `ps` | Ý nghĩa | Câu hỏi gợi ý |
| --- | --- | --- |
| `pid` | PID theo góc nhìn của host trong nhiều cấu hình Linux | Tiến trình nào đang được daemon theo dõi? |
| `ppid` | Parent PID | Worker có được tạo từ tiến trình chính không? |
| `user` | Tài khoản gắn với process | Ứng dụng có đang chạy bằng `root`? |
| `stat` | Trạng thái process, có thể kèm cờ bổ sung | Process đang ngủ/chạy hay zombie? |
| `etime` | Thời gian từ khi process bắt đầu | Có process con sống quá lâu không? |
| `args` | Command line và tham số | Đang chạy ứng dụng/worker nào? |

`-eo` và tên cột nói trên phổ biến với `ps` của Linux nhưng không phải mọi host có cùng cách triển khai. Nếu lệnh báo lỗi hoặc cột bị thiếu, chạy `docker top <container>` mặc định rồi xem tài liệu `ps` trên hệ điều hành của **Docker daemon**, không mặc định đó là host nơi gõ CLI.

Trong môi trường Linux PID namespace, PID người vận hành thấy trong `docker top` có thể **khác** PID bên trong container. Chẳng hạn, PID chính trong namespace container là `1` nhưng có PID lớn hơn trên host. Đừng so sánh chúng như thể là cùng một không gian PID.

### 3.3. Container có thể chạy nhiều tiến trình

Một container nên có tiến trình chính và trách nhiệm rõ ràng, nhưng có thể tồn tại tiến trình con, worker pool, job helper hoặc thread. Ví dụ:

```bash
docker top <container>
docker inspect --format '{{.State.Pid}}' <container>
docker inspect --format '{{.Config.User}}' <container>
```

`.State.Pid` trong Docker inspect trên Linux rootful thông thường là PID của tiến trình khởi đầu container theo góc nhìn host. `.Config.User` là cấu hình user khai báo; nếu giá trị rỗng, image/container có thể đang dùng mặc định, cần kiểm tra user thực tế qua `docker top`/metadata thích hợp. Với image không có `ps`, đọc `docker top` từ host là lựa chọn thuận tiện.

Việc một tiến trình chạy bằng `root` bên trong container không đồng nghĩa nó luôn có mọi capability root trên host; vẫn phải xem user namespace, rootless mode, capabilities, seccomp và mounts. Tuy vậy, chạy non-root khi khả thi vẫn là một lớp giảm thiểu rủi ro hữu ích.

### 3.4. Phát hiện zombie, tiến trình phụ và hành vi bất thường

Trong output `ps`, cột trạng thái thường có những ký hiệu như:

| Ký hiệu thường gặp | Diễn giải sơ bộ |
| --- | --- |
| `R` | Running/runnable |
| `S` | Interruptible sleep, thường đang chờ sự kiện |
| `D` | Uninterruptible sleep, thường liên quan đợi I/O |
| `Z` | Zombie, process đã kết thúc nhưng chưa được parent thu nhận exit status |
| `T` | Stopped/traced |

Các ký hiệu và cờ bổ sung phụ thuộc implementation của `ps`. Một vài process ở trạng thái `S` là bình thường; chúng có thể đang chờ request. Nhưng nhiều zombie kéo dài có thể chỉ ra tiến trình PID 1 hoặc parent chưa `wait()` đúng cách. Khi phù hợp, xem xét cách ứng dụng quản lý child process hoặc dùng init nhỏ qua `docker run --init`/`init: true` trong Compose, kết hợp sửa logic thu hồi tiến trình con.

Nếu `docker top` cho thấy nhiều process lạ hoặc command chứa thông tin nhạy cảm, cần điều tra theo quy trình vận hành/bảo mật. Không tự kết luận xâm nhập chỉ dựa trên một tên process; có thể là helper hoặc entrypoint hợp lệ của image.

### 3.5. Khác nhau giữa `docker top` và `docker exec ... ps`

```bash
docker top <container>

# Chỉ hoạt động khi image có tiện ích ps và quyền thích hợp:
docker exec <container> ps -ef
```

Hai lệnh có thể hiển thị **PID khác nhau** vì một bên nhìn từ host, bên kia nhìn từ PID namespace của container. `docker exec` còn tạo thêm một process để thực hiện chính lệnh `ps`; kết quả có thể gồm cả process kiểm tra tạm thời. Đối với image distroless hoặc rất nhỏ, `ps` có thể không tồn tại; không nên cài thêm package vào production container chỉ để kiểm tra process.

## 4. `docker stats`: theo dõi tài nguyên container

### 4.1. Theo dõi liên tục

```bash
# Hiển thị stats của các container đang chạy mà daemon quản lý.
docker stats

# Chỉ theo dõi một hoặc nhiều container cụ thể.
docker stats <container>
docker stats <container-a> <container-b>
```

Mặc định `docker stats` liên tục làm mới thống kê và giữ terminal ở chế độ xem. Nhấn **Ctrl+C** để dừng theo dõi (không có nghĩa dừng container). Không nên để lệnh này trở thành hệ thống giám sát lịch sử; nó chủ yếu hữu ích khi tương tác trực tiếp với daemon.

Một bảng hiển thị phổ biến:

```text
CONTAINER ID   NAME         CPU %   MEM USAGE / LIMIT   MEM %   NET I/O       BLOCK I/O    PIDS
51dbe...       api          13.50%  84MiB / 512MiB      16.41% 5MB / 2MB     12MB / 1MB   14
```

Số liệu chỉ để minh họa, không phải kết quả đo thực tế. Lệnh này chủ yếu phản ánh **container đang chạy**. Một container đã thoát không có luồng số liệu CPU/RAM thời gian thực để quan sát như container đang chạy.

### 4.2. Chụp một mẫu bằng `--no-stream`

```bash
docker stats --no-stream
docker stats --no-stream <container>
```

`--no-stream` trả về một lần lấy mẫu rồi thoát, thích hợp cho kiểm tra nhanh, script đơn giản hoặc ghi lại output ở một thời điểm. Số CPU% từ một mẫu có thể dao động và chưa đủ kết luận về mức tải liên tục; nếu cần điều tra spike, thu nhiều mẫu kèm timestamp và đối chiếu metrics dài hạn.

Khác với `docker ps` hay `docker top`, `docker stats` không đưa ra toàn bộ danh sách process. PIDS là một con số tổng, không phải bảng PID riêng.

### 4.3. Chọn và định dạng các cột cần quan sát

```bash
docker stats --no-stream \
  --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.NetIO}}\t{{.BlockIO}}\t{{.PIDs}}'
```

Các trường format phổ biến gồm:

| Field | Thể hiện |
| --- | --- |
| `.ID` | Container ID dạng ngắn trong bảng hiển thị |
| `.Container` | Tên hoặc ID hiển thị của container theo Docker CLI |
| `.Name` | Tên container |
| `.CPUPerc` | CPU % |
| `.MemUsage` | Mức sử dụng / giới hạn bộ nhớ |
| `.MemPerc` | Phần trăm so với giới hạn bộ nhớ |
| `.NetIO` | Dữ liệu mạng nhận / gửi |
| `.BlockIO` | Dữ liệu block device đọc / ghi |
| `.PIDs` | Số process/thread theo thống kê |

Cú pháp `{{...}}` là template của Docker CLI, cần giữ nguyên; ví dụ trên đặt template trong dấu nháy đơn để shell Linux không diễn giải lại. Nếu muốn giữ dữ liệu lịch sử, nên sử dụng công cụ thu thập metrics chuyên dụng thay vì chỉ dựa vào ảnh chụp terminal.

### 4.4. Có nên dùng `--no-trunc`?

```bash
docker stats --no-stream --no-trunc <container>
```

Tùy chọn này tránh rút ngắn ID/đầu ra được CLI hiển thị, hữu ích khi nhiều container có tên tương tự hoặc cần ghi lại ID chính xác. Bản thân `--no-trunc` không làm số liệu CPU, RAM hay I/O chính xác hơn.

## 5. Đọc đúng ý nghĩa từng chỉ số

Đây là phần dễ phát sinh kết luận nhầm nhất khi xử lý sự cố. Docker stats là quan sát từ daemon/cgroups, không phải báo cáo chất lượng của ứng dụng.

### 5.1. `CPU %`: mức sử dụng CPU trong khoảng lấy mẫu

`CPU %` phản ánh CPU time tiêu thụ của container trong khoảng đo, được Docker chuẩn hóa theo cách hiển thị của CLI. Trên máy nhiều logical CPU, container dùng đồng thời nhiều core có thể hiển thị **lớn hơn 100%**; ví dụ một workload chiếm gần hai core có thể xấp xỉ 200% theo cách quy đổi này.

Điều cần phân biệt:

- **CPU usage:** lượng CPU time đang tiêu thụ; workload nhàn rỗi có thể gần 0%.
- **CPU limit/quota:** số CPU tối đa được cấu hình bằng `--cpus`, `--cpu-quota`, cgroup hoặc Compose; đây là trần/điều phối, không phải bảo đảm sẽ luôn được cấp đủ CPU.
- **CPU throttling:** workload muốn chạy nhưng bị giới hạn lịch cấp CPU; có thể làm tăng latency dù không thấy `CPU %` quá cao.
- **CPU của host:** tổng CPU sử dụng của mọi workload và hệ thống; không thể suy ra chỉ từ một dòng container.

Ví dụ:

```bash
docker run -d --name rc07-cpu \
  --cpus=0.5 --memory=128m --pids-limit=64 \
  alpine:3.22 sh -c 'while :; do :; done'

docker stats --no-stream rc07-cpu
docker top rc07-cpu

# Dừng và xóa ngay sau khi lấy mẫu.
docker stop rc07-cpu
docker rm rc07-cpu
```

Loop trên cố tình dùng CPU liên tục để minh họa; **chỉ chạy trên host thử nghiệm**, với trần CPU 0,5 và không để quên container. Không kỳ vọng CPU% chính xác bằng 50% trong mọi mẫu: scheduling, số core, cách Docker tính phần trăm và thời điểm sampling có thể ảnh hưởng kết quả. Nếu đo độ trễ, cần thêm số liệu về throttling cgroup và latency ứng dụng.

### 5.2. `MEM USAGE / LIMIT` và `MEM %`

Ví dụ `84MiB / 512MiB` cho biết Docker CLI báo mức dùng khoảng 84 MiB trên giới hạn 512 MiB. `MEM %` là tỷ lệ theo giới hạn đang hiển thị, không phải tỷ lệ “bộ nhớ còn trống của host”.

Những điểm quan trọng:

1. Nếu **không đặt memory limit**, giá trị LIMIT có thể phản ánh lượng bộ nhớ vật lý host hoặc giới hạn cấp trên của cgroup/nền tảng, tùy môi trường.
2. Trên Linux, Docker CLI điều chỉnh cách hiển thị sử dụng bộ nhớ bằng cách **trừ một phần page cache/inactive file** khỏi số liệu thô mà API trả về. Cách tính khác nhau giữa cgroup v1/v2 và phiên bản Docker; không nên lấy con số CLI đồng nhất với RSS của ứng dụng.
3. Bộ nhớ cache của filesystem có thể được thu hồi khi cần, nhưng container vẫn có thể gặp OOM nếu ứng dụng giữ nhiều vùng nhớ hoặc giới hạn quá thấp.
4. `MEM %` thấp không chứng minh ứng dụng không rò rỉ bộ nhớ; cần đồ thị theo thời gian, mức tải, GC/heap metrics và giới hạn thực tế.

Để xem một số cấu hình liên quan:

```bash
docker inspect --format '{{.HostConfig.Memory}}' <container>
docker inspect --format '{{.HostConfig.MemorySwap}}' <container>
docker inspect --format '{{.State.OOMKilled}}' <container>
docker inspect --format '{{.State.ExitCode}}' <container>
```

Trong inspect, `HostConfig.Memory` thường tính bằng **byte**; giá trị `0` thường có nghĩa Docker chưa cấu hình giới hạn memory cụ thể ở trường đó. `MemorySwap` có ngữ nghĩa riêng, phụ thuộc khả năng swap và cơ chế cgroup; không diễn giải nó đơn giản là số RAM được cấp.

`OOMKilled=true` là bằng chứng quan trọng nếu container đã bị OOM-kill, nhưng một tiến trình cũng có thể tự xử lý lỗi cấp phát rồi thoát theo cách khác. Để xác định chính xác nguyên nhân cần đối chiếu kernel log, container event, application logs và thời điểm memory pressure.

### 5.3. `NET I/O`: dữ liệu nhận và gửi, không phải tốc độ mạng tức thời

Ví dụ `5MB / 2MB` trong cột `NET I/O` biểu thị lượng bytes nhận/gửi theo bộ đếm mà Docker lấy được cho container. Đây thường là **giá trị tích lũy** trong vòng đời/đối tượng mà daemon đo, không phải 5 MB/s và 2 MB/s.

Muốn xấp xỉ throughput, đo cùng một bộ đếm ở hai thời điểm cách nhau một khoảng thực và lấy hiệu số:

\[
\text{Throughput} \approx \frac{\text{Bytes}(t_2)-\text{Bytes}(t_1)}{t_2-t_1}
\]

Ví dụ nếu bytes received tăng 12 MiB trong 4 giây thì tốc độ trung bình trên khoảng đó xấp xỉ 3 MiB/s. Nhưng nếu container được tạo lại, interface thay đổi hoặc counter reset, phép trừ sẽ cho kết quả sai. Phải đồng nhất container, timestamp và loại số liệu.

Trong Docker network, counter không thay thế phân tích lưu lượng theo service, lỗi TCP, retransmission, packet drop, DNS, firewall hay đo latency end-to-end. Chẳng hạn HTTP timeout có thể xảy ra dù container hầu như không gửi nhận dữ liệu.

### 5.4. `BLOCK I/O`: dữ liệu đọc/ghi block device

Ví dụ `12MB / 1MB` là mức đọc/ghi dữ liệu tới block device theo cơ chế đo của Docker/cgroups, thường tích lũy theo thời gian. **Không coi BLOCK I/O là dung lượng ổ đĩa mà container đang chiếm, hoặc tốc độ MB/s.**

Nếu cần biết dung lượng image, writable layer, container log và volume, bổ sung:

```bash
docker system df
docker system df -v
docker ps --size
docker volume ls
```

`docker ps --size` cho thông tin dung lượng lớp ghi và virtual size theo khả năng Docker hỗ trợ; nó không tính đầy đủ mọi dữ liệu mounted volume. `docker system df -v` hữu ích để phân loại các đối tượng Docker, nhưng không thay thế `df -h`, `df -i`, storage metrics hoặc phân tích filesystem trên host.

BLOCK I/O cũng không bảo đảm phản ánh chính xác mọi đường I/O, chẳng hạn data trên remote filesystem, network storage hoặc cache, theo cách người dùng kỳ vọng. Khi chẩn đoán nghẽn đĩa, cần thêm latency, IOPS, queue depth và filesystem metrics.

### 5.5. `PIDS`: không chỉ đếm các process “nhìn thấy” trong một lệnh

`PIDS` cho biết số task mà daemon/cgroup ghi nhận; trong môi trường Linux nó có thể bao gồm **thread** của tiến trình, nên có thể lớn hơn số dòng tiến trình hiển thị trong `docker top`.

Ví dụ một Java process chạy một JVM có hàng chục thread. `docker top` có thể cho thấy một process `java` cùng vài helper, trong khi `docker stats` hiển thị PIDS lớn hơn nhiều. Đó chưa chắc là lỗi hay có “container ẩn”.

Nếu PIDS tăng đều và chạm trần `--pids-limit`, ứng dụng có thể không tạo thêm process/thread dù CPU và RAM chưa đầy. Khi đó kiểm tra:

```bash
docker inspect --format '{{.HostConfig.PidsLimit}}' <container>
docker stats --no-stream <container>
docker top <container>
```

Với ứng dụng đa luồng, cần kết hợp thread dump/profiler có kiểm soát và thống kê cgroup/host. Tránh tự tăng vô hạn pids limit chỉ để bỏ lỗi; đó có thể là dấu hiệu leak hoặc bùng nổ worker.

## 6. Sử dụng `docker top` và `docker stats` cùng nhau

Hai lệnh bổ sung nhau trong chẩn đoán:

| Hiện tượng ở `docker stats` | Câu hỏi tiếp theo với `docker top` | Kiểm chứng bổ sung |
| --- | --- | --- |
| CPU% tăng cao | Tiến trình chính hay worker con nào còn sống? | Profiling, CPU throttling, application latency |
| MEM% tiến gần giới hạn | Có nhiều worker/process mới không? | Heap/RSS, cgroup, OOM events, logs |
| PIDS tăng bất thường | Có child process/zombie hoặc worker nhân lên không? | Thread dump, init/reaping, pids cgroup |
| NET I/O tăng | Có worker/sidecar được tạo thêm không? | Network metrics, trace, proxy và upstream |
| BLOCK I/O cao | Có job ghi log/batch process mới không? | Host disk metrics, volume, log growth |
| Container vẫn có process nhưng user báo lỗi | `docker top` chỉ chứng minh có process | Healthcheck, API response, DB, logs |

### 6.1. Một chuỗi lệnh điều tra tối thiểu

```bash
# Xác nhận container và trạng thái.
docker ps -a --filter name=api
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' api

# Xem tài nguyên và process đang chạy.
docker stats --no-stream api
docker top api

# Xem log ứng dụng gần đây, không tiết lộ dữ liệu nhạy cảm.
docker logs --since=15m --tail=200 api

# Xem cấu hình giới hạn.
docker inspect --format \
  'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} Pids={{.HostConfig.PidsLimit}}' api
```

Ví dụ giả định container thực sự tên `api`. Nếu nó đã dừng, `docker top api` có thể lỗi; vẫn có thể dùng `docker inspect`/`docker logs` cho container chưa bị xóa. Nếu service được Compose tái tạo, tên/ID có thể khác và container cũ không còn; cần giữ metrics/log bên ngoài để điều tra lịch sử.

### 6.2. Không suy ra nguyên nhân chỉ từ tương quan

Nếu CPU tăng đồng thời request chậm, nguyên nhân có thể là CPU saturation, GC, vòng lặp ứng dụng hoặc tải bình thường tăng. Nếu MEM tăng, có thể là cache hợp lệ, memory leak hay job batch. Cần đánh giá **mức tải, lịch sử, cấu hình quota, chỉ số ứng dụng, event và thay đổi triển khai**, tránh kết luận chỉ từ một lần `stats`.

Một quy trình phân tích thường đi từ quan sát → đặt giả thuyết → lấy bằng chứng bổ sung → kiểm thử giả thuyết → sửa nguồn cấu hình/code → triển khai và giám sát kết quả. Docker `top`/`stats` cung cấp phần quan sát đầu, không thực hiện toàn bộ chu trình.

## 7. Bài thực hành có thể lặp lại trên Docker Engine Linux

**Điều kiện:** máy thử nghiệm có Docker Engine đang chạy, có quyền Docker CLI và pull được image `alpine:3.22`. Bài sử dụng container `rc07-proc` và `rc07-cpu` có prefix riêng. Trước khi chạy, xác nhận các tên không thuộc ứng dụng khác:

```bash
docker ps -a --filter 'name=rc07-'
docker context show
```

Các lệnh trong bài giới hạn CPU/RAM/PID ở mức nhỏ. Không sử dụng trên máy production đang chịu tải quan trọng; cần dừng đúng container demo sau khi thu thập số liệu.

### Bước 1 — Tạo một container có tiến trình nền

```bash
docker run -d \
  --name rc07-proc \
  --label learning.lab=inspection-006 \
  --memory=256m \
  --cpus=0.5 \
  --pids-limit=64 \
  alpine:3.22 sleep 300
```

Lệnh tạo một container chạy `sleep` trong khoảng 300 giây. Nếu thời gian chạy đã hết trước khi kiểm tra, dùng `docker ps -a` xác nhận container ở trạng thái `exited`, sau đó `docker start rc07-proc` để thực hiện tiếp (chỉ khi đây là container demo của bạn).

```bash
docker ps --filter name=rc07-proc
docker top rc07-proc
docker stats --no-stream rc07-proc
```

Ghi nhận các kết quả: ID, PID/command của tiến trình chính, `CPU %`, `MEM USAGE / LIMIT`, `PIDS`. Một workload `sleep` thường dùng rất ít CPU; trong container vẫn có bộ nhớ và runtime overhead. Không được kỳ vọng mọi máy cho cùng một con số.

### Bước 2 — Tạo thêm một tiến trình, quan sát sự thay đổi

Khi container đang chạy:

```bash
docker exec -d rc07-proc sleep 90
docker top rc07-proc
docker stats --no-stream rc07-proc
```

`docker exec -d` khởi chạy thêm một `sleep 90` trong container mà không chặn terminal. `docker top` có thể hiển thị thêm process trong khoảng 90 giây đó; `PIDS` có thể tăng tương ứng, tùy chính xác thời điểm lấy mẫu và tiến trình phụ đã thoát chưa. Để phân biệt task/thread với process, đừng yêu cầu PIDS phải luôn bằng số dòng của `docker top`.

### Bước 3 — Đọc CPU khi có trần tài nguyên

Trong mục 5.1 đã có ví dụ `rc07-cpu` dùng CPU với `--cpus=0.5`. Có thể chạy lại trên host thử nghiệm sau khi chắc chắn chưa có container cùng tên:

```bash
docker run -d --name rc07-cpu \
  --label learning.lab=inspection-006 \
  --cpus=0.5 --memory=128m --pids-limit=64 \
  alpine:3.22 sh -c 'while :; do :; done'

docker stats rc07-cpu
# Nhấn Ctrl+C sau khi quan sát một vài lần cập nhật.

docker top rc07-cpu
docker inspect --format \
  'NanoCpus={{.HostConfig.NanoCpus}} Memory={{.HostConfig.Memory}}' rc07-cpu

docker stop rc07-cpu
docker rm rc07-cpu
```

`Ctrl+C` chỉ dừng lệnh `docker stats` đang chạy trong terminal, nên **phải** dùng `docker stop` và `docker rm` để dọn container CPU demo. Khi CPU bị giới hạn, tỷ lệ CPU vẫn có thể dao động. Cần đọc CPU% cùng quota/giới hạn để tránh kết luận hệ thống thừa hoặc thiếu tài nguyên.

### Bước 4 — Thu kết quả một lần với định dạng ổn định

```bash
docker stats --no-stream \
  --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}\t{{.BlockIO}}\t{{.PIDs}}' \
  rc07-proc

docker top rc07-proc -eo pid,ppid,user,stat,etime,args
```

Nếu host hỗ trợ cú pháp `ps` tương ứng, hãy lưu lại kết quả để đối chiếu. Nếu lệnh `-eo` không hợp lệ, dùng `docker top rc07-proc` mặc định. Đọc dữ liệu của hai công cụ trong cùng khoảng thời gian; một process có thể kết thúc giữa hai lần gọi.

### Bước 5 — Dừng, kiểm tra và dọn đúng đối tượng

```bash
docker stop rc07-proc
docker ps -a --filter name=rc07-proc
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' rc07-proc
docker logs --tail=50 rc07-proc
docker rm rc07-proc
```

Sau khi container dừng, `docker top` không còn là cách xem tiến trình đang chạy; `docker inspect` cho biết trạng thái và exit code. Với ví dụ `sleep`, log thường trống vì ứng dụng không in ra stdout/stderr.

Không dùng `docker container prune` hoặc `docker system prune` để dọn bài thực hành: các lệnh đó có phạm vi rộng và có thể xóa container khác của host. Chỉ xóa các tên demo đã kiểm tra.

### Bảng ghi nhận kết quả

| Quan sát | Giá trị cần ghi | Ý nghĩa cần giải thích |
| --- | --- | --- |
| Trạng thái `rc07-proc` | `running` hoặc `exited` và thời điểm | `top` chỉ có nghĩa khi process còn sống |
| Số dòng tiến trình | `sleep 300`, `sleep 90` nếu còn sống | Danh sách process tại thời điểm lấy |
| CPU% trước/sau CPU loop | Giá trị mẫu + thời điểm | Usage chịu ảnh hưởng quota và sampling |
| MEM USAGE / LIMIT | Giá trị và đơn vị | Usage tương đối với giới hạn có hiệu lực |
| PIDS | Trước và sau khi `docker exec -d` | Có thể kể cả thread và task |
| NET/BLOCK I/O | Số bytes theo hai hướng | Counter, không phải MB/s |
| Trạng thái sau `docker stop` | Exit code, status | Khác với tài nguyên của tiến trình đang hoạt động |

## 8. Khi ứng dụng chạy bằng Docker Compose

Compose thường gán tên container có thành phần **project** và **service**, đồng thời có thể tạo lại container khi cấu hình/image thay đổi. Để tìm đúng container:

```bash
docker compose ps
docker compose ps -q api
```

Ví dụ với service `api` trong project Compose hiện tại, có thể lấy ID bằng shell Bash:

```bash
api_id="$(docker compose ps -q api)"

# Chỉ chạy stats/top khi biến không rỗng.
if [ -n "$api_id" ]; then
  docker top "$api_id"
  docker stats --no-stream "$api_id"
else
  echo "Service api không có container đang được tìm thấy"
fi
```

Kiểm tra biến ID rất quan trọng: chạy `docker stats --no-stream` **không truyền container** sẽ hiển thị thống kê của **toàn bộ container đang chạy** mà daemon quản lý, làm sai phạm vi kiểm tra mong muốn. Nếu một service được scale nhiều replica, `docker compose ps -q api` có thể trả **nhiều ID**, và đoạn Bash ở trên dành cho trường hợp chỉ có một container; khi scale, cần xử lý từng ID hoặc truyền danh sách ID đã được tách an toàn.

Ví dụ một cách xử lý nhiều ID trong Bash:

```bash
docker compose ps -q api | while IFS= read -r id; do
  [ -n "$id" ] || continue
  echo "Container: $id"
  docker top "$id"
  docker stats --no-stream "$id"
done
```

Cùng một service Compose có thể đang chạy nhiều replica với mức tải khác nhau, nên so sánh các replica trước khi kết luận toàn bộ service bị nghẽn. Nếu cần kiểm tra log service:

```bash
docker compose logs --tail=100 api
docker compose ps api
```

Thống kê mỗi container không cho biết request được phân phối thế nào giữa các replica; cần thêm số liệu từ load balancer/reverse proxy và ứng dụng.

## 9. Những lỗi và hiện tượng dễ nhầm

| Hiện tượng | Nguyên nhân hoặc cách hiểu có thể có | Cách xác minh |
| --- | --- | --- |
| `docker top` báo container không chạy | Container đã `exited`, bị xóa hoặc restart tại thời điểm hỏi | `docker ps -a`, `docker inspect`, `docker events` |
| `docker top ... -eo` báo tùy chọn không hợp lệ | `ps` ở daemon host không hỗ trợ định dạng đó | Dùng `docker top` mặc định, kiểm tra host và công cụ `ps` |
| `docker stats` không thấy container | Container không chạy, sai ID/context, bị Compose recreate | `docker ps`, `docker context show`, `docker compose ps` |
| `CPU %` vượt 100% | Workload dùng nhiều logical CPU theo cách tính CLI | Kiểm tra CPU quota và số core, quan sát nhiều mẫu |
| CPU% thấp nhưng request vẫn chậm | Đang chờ DB/network/lock/I/O, bị throttling hoặc deadlock | App latency/traces, cgroup throttling, `docker top`, host metrics |
| `MEM USAGE / LIMIT` gần đầy | Memory pressure hoặc cache/workload tăng; cũng có thể bị OOM | `docker inspect ... OOMKilled`, kernel log, heap metrics |
| PIDS cao hơn số process liệt kê | Counter tính threads/tasks | Thread dump, cgroup PIDs, tiến trình thật |
| `NET I/O` không “về 0” khi lưu lượng dừng | Counter tích lũy | So sánh delta giữa hai lần lấy mẫu |
| `BLOCK I/O` ít nhưng đĩa gần đầy | Dung lượng image/log/volume khác với I/O đã đo | `docker system df -v`, `df -h`, disk/inode metrics |
| `docker stats` có RAM thấp nhưng host thiếu RAM | Tải từ container khác, kernel/daemon, page cache hoặc ứng dụng ngoài Docker | Host metrics/cgroups tổng, `free`, `vmstat` |
| Stats có PIDS nhưng log trống | Process không ghi ra stdout/stderr hoặc driver không cung cấp log đọc lại | Logging driver, application log path, `docker inspect` |
| `permission denied` khi gọi Docker | User không có quyền truy cập daemon/socket | `docker context`, socket ACL, quyền `sudo` theo chính sách |

### 9.1. Nếu container vừa bị OOM-kill

Khi container biến mất khỏi màn hình `docker stats`:

```bash
docker ps -a --filter name=api
docker inspect --format '{{.State.OOMKilled}} {{.State.ExitCode}}' api
docker logs --tail=100 api
docker events --since=15m
```

Nếu chính container cũ còn tồn tại, `.State.OOMKilled` có thể chỉ ra sự kiện OOM. Nếu dùng `--rm`, container bị xóa ngay khi dừng và các lệnh inspect/log theo ID cũ không còn hiệu lực; cần log/metrics bên ngoài, Docker events còn lưu được và kernel/host logs. Không mặc định mỗi exit code 137 là OOM: `SIGKILL` từ operator hoặc hệ thống khác cũng có thể dẫn tới mã kết thúc tương tự.

### 9.2. Nếu CPU% cao nhưng user không thấy phản hồi

Quy trình ưu tiên:

1. Xem container có PID 1 và process con nào: `docker top`.
2. Xem CPU%, memory và PIDS qua nhiều mẫu: `docker stats`.
3. Đối chiếu giới hạn `--cpus`/Compose và cgroup CPU throttling.
4. Đọc log/metrics ứng dụng để xác định request chậm, GC, vòng lặp CPU hoặc lỗi dependency.
5. Lấy profiler/thread dump nếu có quy trình an toàn, rồi sửa code hoặc giới hạn được khai báo; đo lại sau triển khai.

Không tăng CPU không giới hạn trên host production chỉ vì thấy CPU% cao; nếu nguyên nhân là vòng lặp vô hạn, cấp thêm CPU có thể làm tăng tổng mức tiêu thụ mà không giải quyết sự cố.

### 9.3. Nếu PIDS tăng liên tục

Hãy đối chiếu process tree với ngưỡng PIDs và thread count. Ví dụ một ứng dụng tạo thread mới cho mỗi request nhưng không thu hồi có thể làm PIDS tăng dần. Mặt khác, một worker pool cố định với nhiều thread là bình thường. Cần phân biệt **mức tuyệt đối**, **xu hướng theo thời gian** và **mức tải**, không kết luận leak chỉ dựa vào con số tại một thời điểm.

### 9.4. Container đã bị xóa hoặc thay thế

Khi `docker compose up -d --force-recreate` hoặc một nền tảng điều phối tái tạo container, PID/ID sẽ đổi; các chỉ số tương tác gắn với container cũ không còn là nguồn lịch sử đáng tin cậy. Đây là lý do phải gắn metrics với service, release, node, container ID và timestamp; lưu ngoài vòng đời container.

## 10. Giới hạn khi dùng `docker top` và `docker stats` trong production

Một số ranh giới cần hiểu trước khi dùng số liệu đưa ra quyết định:

- **Không lưu lịch sử đầy đủ:** `docker stats` giúp xem thời điểm hiện tại; muốn đồ thị theo giờ/ngày hoặc alert cần collector có retention.
- **Không cho biết nguyên nhân ở tầng ứng dụng:** trạng thái process và mức CPU không giải thích được error rate, latency, GC, deadlock hoặc database slow query.
- **Không hiển thị mọi tài nguyên:** các quota/counters khác như network packet drops, disk latency, inode, GPU, FD count, pids.max và CPU throttling có thể đòi thêm nguồn đo.
- **Phụ thuộc Docker daemon và môi trường:** cgroup v1/v2, Docker Desktop VM, rootless mode và hệ điều hành có thể khiến việc so sánh trực tiếp với host metric trở nên khó.
- **Không thay thế điều tra bảo mật:** process lạ là tín hiệu cần kiểm tra nguồn image, entrypoint, tài khoản, quyền và audit; không tự đủ kết luận vi phạm.
- **Có rủi ro lộ thông tin:** command line trong `docker top` có thể chứa tham số nhạy cảm; `docker inspect` có thể chứa env, mounts hoặc đường dẫn nội bộ. Cần phân quyền và che thông tin khi lưu/chia sẻ.

Mô hình quan sát hoàn chỉnh thường gồm:

```mermaid
flowchart LR
    A["Docker Engine<br/>top, stats, inspect, events"] --> E["Giám sát và điều tra"]
    B["Linux host<br/>CPU, RAM, disk, network, cgroups"] --> E
    C["Ứng dụng<br/>logs, traces, latency, errors"] --> E
    D["Hạ tầng/DB<br/>SLO, connection, storage"] --> E
    E --> F["Phân tích nguyên nhân"]
    F --> G["Sửa code/config, build image,<br/>triển khai và kiểm tra lại"]
```

Trong hệ thống nhiều host, có thể thu thập container metrics bằng công cụ được tích hợp với nền tảng triển khai, ví dụ Prometheus-compatible exporter, OpenTelemetry collector hoặc dịch vụ observability phù hợp. Không cần thiết mọi môi trường đều dùng cùng một stack; điều cốt lõi là dữ liệu có nhãn nhận diện, mốc thời gian, retention và cảnh báo phục vụ yêu cầu vận hành.

## 11. Tình huống tổng hợp: API chậm sau triển khai

Giả sử nhóm vừa triển khai một API bằng Compose. Người dùng báo endpoint phản hồi chậm. `docker ps` cho thấy container `api` đang chạy. Người trực ca chạy:

```bash
docker top api
docker stats --no-stream api
docker logs --since=15m api
```

Quan sát giả định: `docker top` hiển thị một tiến trình server và nhiều worker; `docker stats` báo CPU 45%, MEM 470 MiB/512 MiB, PIDS 110. Một số request trả 503. Cách phân tích:

1. **CPU 45%:** chưa đủ chứng minh CPU không bị nghẽn; phải xem container có CPU quota bao nhiêu, có throttling hay không.
2. **MEM 470/512 MiB:** rất gần giới hạn nên cần xem có GC pressure, memory growth hoặc OOM event; không kết luận leak từ một mẫu.
3. **PIDS 110:** cần biết server có bao nhiêu threads và `pids_limit` được cấu hình. Số PIDS không nhất thiết bằng số worker trong `docker top`.
4. **HTTP 503:** cần log/trace của API và reverse proxy để xác nhận lỗi từ upstream, queue, timeout hay ứng dụng; `docker top`/`stats` không tự chỉ ra HTTP status.
5. **Sau sửa lỗi:** cập nhật cấu hình Compose, Dockerfile hoặc mã nguồn, triển khai lại và so sánh metrics với cùng mức tải trên môi trường kiểm thử, tránh sửa thủ công trong container.

Giải pháp có thể khác nhau tùy bằng chứng: giảm thread count, sửa memory leak, tăng giới hạn phù hợp, sửa truy vấn DB, tối ưu request fan-out hoặc thay chính sách tải. Không có một giá trị `MEM %` hay `CPU %` nào đủ để tự quyết định phương án.

## 12. Câu hỏi tự kiểm tra

1. Vì sao `docker top` có thể xem process của image tối giản không chứa chương trình `ps`?
2. Vì sao PID trong `docker top` có thể khác PID mà ứng dụng nhìn thấy bên trong container?
3. `docker stats --no-stream` khác gì `docker stats` không tham số?
4. Khi CPU% đạt 150%, liệu Docker có báo sai hay container có thể đang dùng hơn một core?
5. `MEM USAGE / LIMIT` có luôn bằng RSS của tiến trình chính không? Vì sao?
6. `NET I/O` hiển thị `20MB / 8MB` có nghĩa tốc độ 20 MB/s và 8 MB/s không?
7. Vì sao `PIDS` có thể lớn hơn số dòng trong `docker top`?
8. Khi container bị OOM và đã xóa, dùng nguồn nào để điều tra nếu không còn `docker stats` và `docker top`?
9. Vì sao hai replica cùng image có CPU% khác nhau dù không có lỗi Docker?
10. Khi nào cần dùng metrics ứng dụng, host và storage thay vì chỉ dựa vào Docker CLI?

## 13. Những nguyên tắc cần ghi nhớ

| Quyết định vận hành | Nguyên tắc |
| --- | --- |
| Muốn biết container đang chạy gì | Bắt đầu với `docker top`, đối chiếu PID namespace và process |
| Muốn xem tài nguyên tức thời | Dùng `docker stats` hoặc `docker stats --no-stream` |
| Muốn kết luận về tải | Quan sát nhiều mẫu, cùng thời điểm và giới hạn có hiệu lực |
| Đọc CPU% | Có thể trên 100% ở máy nhiều core, quota và throttling là thông tin riêng |
| Đọc bộ nhớ | Phân biệt usage/cache, limit, RSS và bằng chứng OOM |
| Đọc I/O | NET/BLOCK I/O là counters, không trực tiếp là throughput hay dung lượng đĩa |
| Đọc PIDS | Xét cả process, threads và giới hạn PIDs |
| Container đã thoát/recreate | Dùng logs, inspect, events và hệ thống metrics lịch sử |
| Lỗi nghiệp vụ hoặc hiệu năng | Kết hợp logs, traces, SLO, metrics host/DB và cấu hình release |

`docker top` và `docker stats` là hai công cụ nền tảng để quan sát workload container trong thời gian chạy. Học cách đọc đúng các giá trị này giúp vận hành Docker Engine, lựa chọn giới hạn tài nguyên và xử lý lỗi có bằng chứng, đồng thời tránh phụ thuộc vào một ảnh chụp thống kê khi đánh giá sức khỏe cả hệ thống.

## Tài liệu tham khảo

- [Docker Docs — `docker container top`](https://docs.docker.com/reference/cli/docker/container/top/): cú pháp xem tiến trình và tùy chọn `ps` trên host.
- [Docker Docs — `docker container stats`](https://docs.docker.com/reference/cli/docker/container/stats/): tùy chọn `--no-stream`, `--format`, cột sử dụng tài nguyên và cách tính memory cache trên Linux.
- [Docker Docs — Runtime metrics](https://docs.docker.com/engine/containers/runmetrics/): cgroups và nguồn số liệu CPU, memory, I/O.
- [Docker Docs — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): giới hạn CPU, bộ nhớ và hành vi khi thiếu tài nguyên.
- [Docker Docs — `docker container inspect`](https://docs.docker.com/reference/cli/docker/container/inspect/): metadata, trạng thái, HostConfig và thông tin tiến trình.
- [Docker Docs — `docker container logs`](https://docs.docker.com/reference/cli/docker/container/logs/) và [`docker system events`](https://docs.docker.com/reference/cli/docker/system/events/): bổ sung dữ liệu chẩn đoán container.
- [Docker Docs — `docker system df`](https://docs.docker.com/reference/cli/docker/system/df/) và [`docker container ls`](https://docs.docker.com/reference/cli/docker/container/ls/): kiểm tra mức dùng dung lượng và danh sách container.
- [Docker Docs — `docker compose ps`](https://docs.docker.com/reference/cli/docker/compose/ps/): ánh xạ project/service Compose tới container đang chạy.

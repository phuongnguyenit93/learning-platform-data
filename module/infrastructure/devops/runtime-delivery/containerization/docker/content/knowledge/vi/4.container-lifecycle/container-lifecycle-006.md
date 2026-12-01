# Tạm dừng và tiếp tục tiến trình bằng docker pause, docker unpause

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Mô tả đúng tác dụng của `docker pause` và `docker unpause` đối với các tiến trình trong một container đang chạy.
- Giải thích vai trò của **freezer cgroup** trên Linux, phân biệt tạm dừng tiến trình với gửi tín hiệu dừng hoặc kết thúc tiến trình.
- Quan sát trạng thái `paused` qua `docker ps`, `docker inspect` và nhật ký, đồng thời xác nhận container vẫn giữ danh tính và bộ nhớ đang sử dụng.
- Phân tích tác động của pause đến CPU, RAM, kết nối mạng, tác vụ nền, timeout và các dịch vụ phụ thuộc.
- Thực hành tạm dừng/tiếp tục bằng Docker CLI và Docker Compose, xử lý những lỗi thường gặp và biết khi nào không nên dùng pause.

## 1. Đặt pause/unpause vào vòng đời container

Container Docker được tạo từ image và có một **tiến trình chính**. Khi tiến trình chính đang chạy, container thường ở trạng thái `running`. Docker cho phép tạm đình chỉ các tiến trình của container mà **không kết thúc chúng**:

- `docker pause CONTAINER`: đóng băng các tiến trình đang chạy trong container.
- `docker unpause CONTAINER`: bỏ trạng thái đóng băng để các tiến trình có cơ hội tiếp tục được Linux kernel lập lịch.

Một sơ đồ chuyển trạng thái rút gọn:

~~~mermaid
stateDiagram-v2
    [*] --> created: docker create
    created --> running: docker start
    running --> paused: docker pause
    paused --> running: docker unpause
    running --> exited: docker stop / tiến trình chính kết thúc
    exited --> running: docker start
    exited --> [*]: docker rm
~~~

Trong vòng đời này, **paused không có nghĩa là exited**. Container vẫn tồn tại, tiến trình chính chưa được chủ động kết thúc và các đối tượng liên quan như writable layer, mount, volume, network attachment vẫn được giữ.

Trong `docker inspect`, một container tạm dừng có thể đồng thời hiển thị:

~~~text
State.Status  = "paused"
State.Running = true
State.Paused  = true
~~~

Giá trị `Running=true` ở đây phản ánh tiến trình container chưa kết thúc; để xác định container đang tạm dừng, cần kiểm tra `Status` hoặc `Paused`. Khi unpause thành công, `Status` thường trở về `running` và `Paused=false`.

> **Ý chính:** Pause tạm ngăn các tiến trình tiếp tục thực thi; unpause cho chúng thực thi tiếp. Hai thao tác không tạo container mới, không khởi động lại ứng dụng và không phải cách lưu snapshot trạng thái.

## 2. Cơ chế bên trong: freezer cgroup thay vì kill tiến trình

Trên Linux, Docker dựa vào **cơ chế đóng băng tiến trình của control groups (cgroups)**. Cgroup là nhóm các tiến trình được Linux kernel quản lý; freezer cho phép hệ điều hành tạm dừng việc thực thi các tiến trình thuộc nhóm đó rồi tiếp tục sau.

Một cách hình dung:

~~~mermaid
flowchart TD
    CLI["docker pause api"] --> DAEMON["Docker Engine / container runtime"]
    DAEMON --> FREEZE["Linux cgroup freezer<br/>Đóng băng nhóm tiến trình"]
    FREEZE --> P1["Tiến trình chính"]
    FREEZE --> P2["Worker / child process"]
    FREEZE --> P3["Các thread liên quan"]
    CONTINUE["docker unpause api"] --> THAW["Bỏ trạng thái đóng băng"]
    THAW --> P1
    THAW --> P2
    THAW --> P3
~~~

Khi container bị pause:

1. Docker yêu cầu runtime/kernel đưa nhóm tiến trình của container vào trạng thái đóng băng.
2. Các tiến trình thuộc nhóm ngừng được thực thi trong khoảng thời gian pause; chúng không tiếp tục xử lý request hay thực hiện vòng lặp CPU.
3. Các tiến trình **không nhận một yêu cầu thoát ứng dụng thông thường** như `SIGTERM` chỉ vì bạn gọi `docker pause`.
4. Khi gọi `docker unpause`, trạng thái đóng băng được gỡ và các tiến trình có thể chạy tiếp từ trạng thái đang có, theo lịch CPU và các điều kiện hệ thống.

Điểm khác biệt với **`SIGSTOP`/`SIGCONT`** của Unix/Linux: gửi tín hiệu dừng truyền thống là thao tác ở mức tiến trình và có ngữ nghĩa tín hiệu; Docker dùng freezer cgroup để đình chỉ **toàn bộ nhóm**. Theo cách này, tiến trình ứng dụng không cần biết rằng nó đã bị đóng băng và không thể tự xử lý một tín hiệu riêng để từ chối việc pause. Tương tự, gọi `docker unpause` không đồng nghĩa ứng dụng nhận một tín hiệu khởi động lại.

### Cgroup v1 và v2

Tùy host, freezer có thể được biểu diễn khác nhau:

| Nền tảng cgroup | Biểu diễn thường thấy | Ý nghĩa |
| --- | --- | --- |
| **Cgroup v1** | Controller freezer, tệp `freezer.state` | Các trạng thái liên quan đến đóng băng/rã băng nhóm tiến trình. |
| **Cgroup v2** | Tệp `cgroup.freeze`, trường `frozen` trong `cgroup.events` | `cgroup.freeze=1` yêu cầu đóng băng, `0` yêu cầu bỏ đóng băng; `cgroup.events` hỗ trợ quan sát trạng thái hiệu lực. |

**Không cần chỉnh trực tiếp các tệp cgroup để dùng Docker pause.** Docker Engine và runtime chịu trách nhiệm thực hiện thao tác phù hợp với kernel, driver cgroup và cấu hình quyền của host. Việc đọc đường dẫn cgroup bên trong container có thể khác đường dẫn trên host do cgroup namespace; không nên giả định mọi máy đều có chung một đường dẫn.

**Trên Windows:** theo tài liệu Docker, chỉ **Windows container với Hyper-V isolation** hỗ trợ pause theo cách Docker CLI mô tả; hành vi không đồng nhất với Linux container. Khi dùng Linux container trên Docker Desktop Windows/macOS, Docker Engine chạy trong môi trường Linux ảo hóa nên cơ chế pause thuộc Linux kernel bên trong môi trường đó.

## 3. Cú pháp và điều kiện thực hiện

Hai lệnh Docker CLI có thể viết ở dạng ngắn hoặc dạng đầy đủ:

~~~bash
docker pause ten-container
docker unpause ten-container

# Dạng đầy đủ tương đương:
docker container pause ten-container
docker container unpause ten-container
~~~

Cả hai lệnh nhận một hoặc nhiều **tên/ID container**:

~~~bash
docker pause api worker
docker unpause api worker
~~~

Để pause thành công, container phải có tiến trình đang chạy và backend phải hỗ trợ. `docker unpause` dành cho container đang paused; nếu container không tồn tại, đã dừng, hoặc không ở trạng thái hợp lệ, Docker trả về lỗi tương ứng. Khi đó cần **kiểm tra trạng thái trước**, thay vì liên tục gọi unpause hoặc dùng `docker rm -f`.

Điều kiện thực hành:

- Docker Engine đang chạy và Docker CLI có quyền truy cập daemon đích.
- Có một container đang hoạt động mà bạn có quyền điều khiển.
- Nếu dùng Docker context, phải kiểm tra daemon đích vì `pause` sẽ thực thi **trên Docker Engine của context đang chọn**.

Ví dụ chỉ định rõ môi trường staging:

~~~bash
docker --context team-staging ps
docker --context team-staging pause ten-container
docker --context team-staging unpause ten-container
~~~

`team-staging` và `ten-container` là giá trị minh họa. Không gọi các lệnh này lên ứng dụng thật nếu chưa xác định tác động đối với người dùng và hệ thống phụ thuộc.

## 4. Thực hành từng bước với container thử nghiệm

Bài thực hành dùng một container Alpine chạy vòng lặp, mỗi giây ghi một dòng log. Đầu ra đơn giản giúp bạn trực tiếp quan sát lúc nào tiến trình còn được chạy.

**Chuẩn bị:** Docker CLI có thể kết nối tới Linux Docker Engine, có khả năng tải image `alpine:3.21` nếu chưa có. Các ví dụ bên dưới dùng lệnh một dòng để có thể chạy trên nhiều terminal; trên Windows, hãy xác nhận Docker đang ở chế độ Linux containers.

### Bước 1 — Tạo và chạy container

~~~bash
docker run -d --name pause-lab --restart=no alpine:3.21 sh -c 'i=0; while :; do i=$((i+1)); echo "tick=$i utc=$(date -u +%H:%M:%S)"; sleep 1; done'
~~~

Giải thích:

- `-d`: container chạy nền, CLI trả về container ID.
- `--name pause-lab`: đặt tên để các thao tác tiếp theo dễ xác định.
- `--restart=no`: không tự động khởi động lại container vì restart policy; đây cũng là giá trị mặc định cho container không có policy khác.
- Đoạn `sh -c`: tăng biến đếm, in thời gian UTC và chờ một giây lặp lại.

Kiểm tra trạng thái và vài dòng log:

~~~bash
docker ps --filter name=pause-lab
docker logs --tail 5 pause-lab
docker inspect --format 'Status={{.State.Status}} Running={{.State.Running}} Paused={{.State.Paused}} PID={{.State.Pid}}' pause-lab
~~~

Khi chưa pause, `Status` thường là `running`, `Running=true` và `Paused=false`. `PID` là mã tiến trình mà Docker Engine ghi nhận trong môi trường host/VM chạy engine, không nhất thiết là PID nhìn thấy trong container.

### Bước 2 — Đóng băng toàn bộ tiến trình

~~~bash
docker pause pause-lab
docker ps --filter status=paused
docker inspect --format 'Status={{.State.Status}} Running={{.State.Running}} Paused={{.State.Paused}} PID={{.State.Pid}}' pause-lab
docker logs --tail 5 pause-lab
~~~

Kết quả mong đợi:

- `docker ps` hiển thị container với trạng thái tương tự `Up ... (Paused)`.
- `docker inspect` hiển thị `Status=paused`, `Running=true` và `Paused=true`.
- Các dòng log đã ghi trước đó **vẫn đọc được**, nhưng tiến trình vòng lặp không tạo các dòng `tick` mới trong thời gian bị đóng băng.
- Container ID và PID tiến trình chính **không bị thay thế chỉ vì lệnh pause**.

Bạn có thể quan sát qua `docker stats --no-stream pause-lab`; CPU tiêu thụ của tiến trình ứng dụng thường giảm mạnh trong trạng thái paused, nhưng số đo phụ thuộc cửa sổ lấy mẫu, accounting và môi trường. Bộ nhớ được container nắm giữ **không tự biến mất**.

Thử lệnh:

~~~bash
docker exec pause-lab sh -c 'echo hello'
~~~

Docker Engine thường **từ chối `docker exec` trên container đang paused** và yêu cầu unpause trước. Điều này phù hợp với việc không thể chạy một tiến trình mới bên trong container đang đóng băng. Đó là lỗi dự kiến của bài thực hành.

### Bước 3 — Tiếp tục tiến trình

~~~bash
docker unpause pause-lab
docker inspect --format 'Status={{.State.Status}} Running={{.State.Running}} Paused={{.State.Paused}} PID={{.State.Pid}}' pause-lab
docker logs --tail 8 pause-lab
docker exec pause-lab sh -c 'echo container-is-running'
~~~

Sau unpause, `Status` thường là `running`, `Paused=false` và vòng lặp tiếp tục tăng biến đếm. Các timestamp UTC sẽ cho thấy **khoảng trống thời gian** tương ứng lúc bạn để container bị pause. Độ dài khoảng trống có thể không chính xác tuyệt đối vì lịch CPU, độ trễ ghi log và thời gian chạy lệnh.

Lưu ý: một câu lệnh `sleep 1` đang đợi khi bị pause có thể hết hạn theo đồng hồ hệ thống trong thời gian bị đóng băng. Sau unpause, tiến trình sẽ tiếp tục theo hành vi của kernel và chương trình; **không nên giả định mọi bộ đếm thời gian sẽ “dừng cùng” container**.

### Bước 4 — Dọn dẹp

~~~bash
docker rm -f pause-lab
~~~

Hãy bảo đảm bạn đã unpause và quan sát xong trước khi xóa. Lệnh `rm -f` kết thúc rồi xóa **container thử nghiệm**; không xóa image Alpine đã tải. Nếu cần giữ log để phân tích, hãy đọc hoặc xuất log trước khi xóa container.

## 5. Pause khác stop, start, restart và kill như thế nào?

| Lệnh | Điều gì xảy ra với tiến trình? | Trạng thái và tài nguyên | Khi nào sử dụng? |
| --- | --- | --- | --- |
| `docker pause` | Đình chỉ thực thi toàn bộ tiến trình của container bằng freezer trên Linux; không yêu cầu chúng thoát. | `paused`; RAM, PID, socket, writable layer và các mount vẫn gắn với container. | Tạm ngừng xử lý trong thời gian ngắn, thí nghiệm, cô lập tác động của workload. |
| `docker unpause` | Bỏ đóng băng, các tiến trình chạy tiếp theo lịch của kernel. | Trở lại `running` nếu thao tác thành công; giữ container hiện tại. | Cho workload đã tạm dừng chạy tiếp. |
| `docker stop` | Yêu cầu tiến trình chính thoát bằng tín hiệu kết thúc phù hợp, sau thời gian chờ có thể bị buộc dừng. | Chuyển sang `exited`; tiến trình không còn chạy, RAM ứng dụng được giải phóng. | Dừng dịch vụ có kiểm soát để bảo trì hoặc triển khai. |
| `docker start` | Khởi chạy lại tiến trình chính từ cấu hình của container đã dừng. | `exited` → `running`; phiên tiến trình mới, writable layer vẫn có thể được giữ. | Chạy lại một container đã dừng. |
| `docker restart` | Dừng rồi khởi chạy lại container theo quy trình restart của Docker. | Tiến trình được khởi tạo lại; ID container thường giữ nguyên nhưng PID mới. | Khởi động lại ứng dụng để áp dụng trạng thái khởi chạy mới hoặc khắc phục lỗi. |
| `docker kill` | Gửi tín hiệu tới tiến trình chính; mặc định `SIGKILL` trên Linux. | Tiến trình thường bị kết thúc ngay nếu dùng tín hiệu kill mặc định. | Buộc dừng tiến trình không phản hồi khi đã đánh giá tác động. |

Điểm quan trọng khi so sánh:

- **Pause không chạy lại entrypoint hoặc CMD** của image, không đọc lại cấu hình ứng dụng như một lần restart.
- **Pause không đồng nghĩa tiết kiệm RAM.** Bộ nhớ đã cấp phát thường vẫn được giữ và vẫn chịu memory limit của container.
- **Pause không gọi shutdown hook một cách thông thường.** Ứng dụng không được báo trước để đóng kết nối, ghi trạng thái hoặc trả request lỗi có kiểm soát.
- **Stop/restart thay đổi vòng đời tiến trình**, còn pause/unpause đình chỉ và tiếp tục tiến trình hiện tại.

Nếu cần dừng hẳn container đang paused, nên **unpause trước rồi đánh giá việc gọi stop** để ứng dụng có cơ hội phản hồi tín hiệu dừng. Không nên dựa vào giả định rằng ứng dụng bị đóng băng vẫn thực thi shutdown handler; hành vi dừng container đang paused có thể khác tùy Docker Engine và nền tảng.

## 6. Ảnh hưởng thực tế lên CPU, RAM, I/O và kết nối mạng

### CPU: công việc không tiếp tục chạy

Một vòng lặp tính toán trong container sẽ không tiếp tục thực thi khi container bị đóng băng. CPU của máy host có thể được dành cho workload khác. Tuy vậy, **pause không phải một CPU quota**; nó chuyển cả nhóm tiến trình sang trạng thái ngừng chạy, không phải giới hạn mức sử dụng xuống `0.5 CPU`.

Nếu mục tiêu là cho một dịch vụ tiếp tục hoạt động nhưng dùng ít CPU hơn, cân nhắc `--cpus`, `--cpu-shares` hoặc thiết kế hàng đợi/tốc độ xử lý phù hợp.

### RAM: trạng thái tiến trình vẫn được giữ

Các vùng nhớ của tiến trình, heap, stack và thông tin kernel liên quan vẫn tồn tại khi paused. Memory accounting có thể tiếp tục phản ánh bộ nhớ được giữ; kernel vẫn chịu các cơ chế quản lý bộ nhớ và áp lực tài nguyên toàn hệ thống. **Đừng dùng pause để kỳ vọng trả RAM cho host**.

Ví dụ: một container đang giữ 700 MiB RAM bị pause thì không có nghĩa 700 MiB đó lập tức được giải phóng. Nếu host thiếu RAM, ứng dụng khác vẫn có thể chịu áp lực.

### Mạng: socket vẫn tồn tại nhưng ứng dụng không trả lời

Khi pause một web server:

- Tiến trình ứng dụng ngừng đọc request và ghi response.
- Các socket và tài nguyên mạng của container không tự động bị xóa chỉ vì thao tác pause.
- Kernel và các thành phần mạng bên ngoài vẫn hoạt động; client, reverse proxy và load balancer có thể **hết thời gian chờ**.
- Sau unpause, ứng dụng có thể thấy các kết nối đã đóng, request quá hạn hoặc công việc dồn ứ.

**Không đánh đồng “đã pause” với “đã drain traffic”.** Hệ thống điều phối tải vẫn có thể gửi request đến endpoint nếu chưa chuyển hướng lưu lượng. Với hệ thống production, nên đưa instance ra khỏi luồng phục vụ bằng cơ chế ở load balancer/orchestrator trước khi cân nhắc pause.

### I/O, file và volume: không phải điểm lưu trạng thái nhất quán

Trong khi bị đóng băng, các tiến trình của container không tiếp tục ghi log, cập nhật file hay thực hiện công việc ứng dụng. **Dữ liệu trong writable layer và volume vẫn tồn tại**; file descriptor và các mount không mặc nhiên bị đóng.

Tuy nhiên, pause **không đảm bảo mọi buffer đã được flush ra đĩa**, không tạo bản sao lưu, không đảm bảo tính nhất quán của database transaction, không biến trạng thái tiến trình thành checkpoint có thể khôi phục sau khi host tắt. Nếu cần backup database, hãy dùng cơ chế snapshot/backup nhất quán được hệ quản trị hỗ trợ và xác minh bản sao lưu.

## 7. Thời gian và tính đúng đắn của ứng dụng sau khi unpause

Một lỗi vận hành thường gặp là giả định “thời gian của ứng dụng cũng ngừng trôi”. Trong thực tế, **đồng hồ wall-clock và các hệ thống bên ngoài vẫn tiếp tục** khi tiến trình container bị đóng băng.

Giả sử worker đang xử lý đơn hàng:

1. Worker nhận task với thời hạn xử lý 30 giây.
2. Quản trị viên pause worker trong 2 phút.
3. Hệ thống hàng đợi ở ngoài container đánh dấu task đã hết hạn và giao cho worker khác.
4. Worker cũ được unpause và cố gắng hoàn tất task mà nó tưởng vẫn đang giữ quyền xử lý.

Hệ quả có thể là xử lý lặp, ghi dữ liệu stale, mất lease hoặc tranh chấp transaction. Đây là lý do thiết kế hệ thống phân tán cần **idempotency**, lease/lock có thời hạn và kiểm tra trạng thái khi tiếp tục, bất kể có sử dụng Docker pause hay không.

| Thành phần | Điều có thể xảy ra trong lúc pause | Cần kiểm tra sau unpause |
| --- | --- | --- |
| HTTP API | Client/proxy timeout hoặc kết nối bị đóng. | Tỷ lệ lỗi, request tồn đọng, connection pool. |
| Consumer hàng đợi | Heartbeat ngừng, lease hết hạn, message được giao lại. | Tránh xử lý trùng, xác thực offset/ack và quyền sở hữu task. |
| Cron/scheduler trong container | Tiến trình không chạy đúng thời điểm dự kiến. | Chính sách bỏ qua hay chạy bù tác vụ sau khi resume. |
| Database client | Connection timeout, transaction bị hủy từ phía server. | Reconnect, rollback, xử lý retry. |
| Service discovery/health check | Endpoint không phản hồi trong khi người giám sát vẫn hoạt động. | Readiness/health status và cơ chế tự động khôi phục của hệ thống. |
| Tác vụ chờ timer | Deadline có thể trôi qua khi container bị pause. | Các callback và logic timeout sau khi chạy tiếp. |

Không có một phản ứng mặc định duy nhất cho mọi framework hoặc hệ điều hành. Phải thử các tình huống pause dài/ngắn trên staging và đo tác động thực tế trước khi cân nhắc dùng trong vận hành.

## 8. Quan sát và chẩn đoán trạng thái pause

### Xác minh nhanh bằng Docker CLI

~~~bash
# Liệt kê những container đang paused
docker ps --filter status=paused

# Xem cả container chạy, paused và đã dừng
docker ps -a

# Xem trạng thái chuẩn từ Docker Engine
docker inspect --format 'Status={{.State.Status}} Running={{.State.Running}} Paused={{.State.Paused}}' pause-lab

# Xem log cũ; các tiến trình bị đóng băng không sinh log mới
docker logs --tail 20 pause-lab
~~~

`docker ps` thường hiển thị dạng `Up ... (Paused)`. `docker ps -a` giúp tìm container kể cả đã dừng, còn `docker inspect` cho bạn các trường máy có thể đọc để tích hợp vào script hoặc công cụ giám sát.

### Theo dõi sự kiện của Docker Engine

Docker có các sự kiện container `pause` và `unpause`. Trên terminal quan sát, chạy:

~~~bash
docker events --filter type=container --filter container=pause-lab
~~~

Trên một terminal khác, thực hiện `docker pause pause-lab` rồi `docker unpause pause-lab`. Terminal theo dõi sẽ hiển thị các sự kiện tương ứng khi daemon phát ra. Nhấn **Ctrl+C** để ngừng theo dõi; `docker events` vốn là luồng liên tục.

Nếu không thấy sự kiện do bạn mở terminal theo dõi sau khi thao tác, hãy nhớ rằng việc quan sát sự kiện theo thời gian thực phụ thuộc cửa sổ theo dõi và lịch sử sự kiện mà daemon còn lưu. `docker inspect` là bước kiểm tra trạng thái hiệu lực đáng tin cậy hơn tại thời điểm đọc.

### Quan sát mức tài nguyên

~~~bash
docker stats --no-stream pause-lab
docker inspect --format 'StartedAt={{.State.StartedAt}} FinishedAt={{.State.FinishedAt}} RestartCount={{.RestartCount}}' pause-lab
~~~

Lưu ý:

- `CPU %` gần 0 sau khi pause là kết quả thường gặp, **không đảm bảo bằng 0 tuyệt đối** do cách đo và hoạt động kernel.
- `MEM USAGE` có thể vẫn lớn vì bộ nhớ của tiến trình chưa được giải phóng.
- `StartedAt` và `RestartCount` thông thường **không đổi chỉ do pause/unpause**; một lần unpause không phải một lần start lại container.

Chỉ kết luận service đã hoạt động trở lại sau khi bạn **kiểm tra cả phản hồi ứng dụng**, không chỉ nhìn thấy `Paused=false`.

## 9. Tạm dừng dịch vụ bằng Docker Compose

Nếu quản lý ứng dụng nhiều service bằng `docker compose`, có thể pause/unpause container của **một service** hoặc nhóm service thuộc Compose project.

Giả sử trong thư mục bài thực hành có file `compose.yaml`:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command:
      - sh
      - -c
      - |
        i=0
        while :; do
          i=$$((i+1))
          echo "worker tick=$$i"
          sleep 1
        done
    restart: "no"
~~~

Trong file Compose, `$$` biểu diễn ký tự `$` được truyền nguyên vẹn cho shell bên trong container. Nếu viết `$i`, Compose có thể cố nội suy biến môi trường `i` ở máy chạy CLI trước khi tạo container. Sau bước nội suy của Compose, shell mới nhận các biểu thức `$((i+1))` và `$i`.

Thực hiện theo thứ tự:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail 5 worker

docker compose pause worker
docker compose ps
docker compose logs --tail 5 worker

docker compose unpause worker
docker compose logs --tail 5 worker

docker compose down
~~~

**Phạm vi:** `docker compose pause worker` chỉ pause các container thuộc service `worker` của Compose project đang chọn; `docker compose unpause worker` cho chúng tiếp tục. Khi bỏ tên service, các lệnh này nhắm tới các service phù hợp của project theo hành vi Compose.

**Không nhầm với**:

- `docker compose stop worker`: dừng tiến trình theo quy trình stop; có thể `compose start` sau đó.
- `docker compose restart worker`: khởi động lại tiến trình; có thể làm mất các kết nối đang mở.
- `docker compose down`: dừng và xóa container/network do project quản lý; đây là thao tác khác hẳn pause.

Khi có nhiều project hoặc nhiều Docker Engine, luôn xác định rõ file Compose, project và context trước khi thao tác. Với context staging, cú pháp có thể là:

~~~bash
docker --context team-staging compose -f compose.yaml -p demo-staging pause worker
docker --context team-staging compose -f compose.yaml -p demo-staging unpause worker
~~~

Các tên và path trên chỉ là minh họa. Pause không đồng bộ trạng thái giữa các Docker Engine, không thay đổi image và không tự thiết lập cơ chế rollback.

## 10. Khi nào nên và không nên dùng pause?

| Tình huống | Pause/unpause có phù hợp không? | Giải thích |
| --- | --- | --- |
| Minh họa tác động của ngừng tiến trình trong môi trường test | **Có** | Dễ quan sát log, trạng thái và khoảng gián đoạn mà không restart. |
| Tạm ngừng một worker không có phụ thuộc thời gian, đã cô lập khỏi traffic | **Có thể** | Cần xác minh queue lease, timer, RAM và cách tiếp tục công việc. |
| Kiểm tra ứng dụng chịu gián đoạn ngắn như thế nào | **Có** trong staging | Giúp kiểm thử timeout/retry, kết nối và khả năng phục hồi. |
| Giảm RAM tiêu thụ cho máy host | **Không phù hợp** | Tiến trình vẫn giữ phần lớn trạng thái/bộ nhớ. |
| Triển khai phiên bản image mới hoặc nạp lại cấu hình khởi động | **Không phù hợp** | Pause không thực hiện restart/recreate và không áp dụng image mới. |
| Dừng HTTP API production đang nhận request | **Thường không phù hợp** | Request có thể timeout, health check/traffic router vẫn gửi lưu lượng. |
| Sao lưu nóng database một cách nhất quán | **Không đủ** | Không bảo đảm flush buffer hoặc snapshot ứng dụng nhất quán. |
| Dừng dài hạn để bảo trì, chờ sửa host | **Thường chọn stop/điều phối phù hợp** | Pause giữ bộ nhớ và kết nối, không tạo trạng thái shutdown chuẩn. |

Với dịch vụ production đang phục vụ người dùng, một quy trình phù hợp hơn thường là **đưa instance ra khỏi luồng nhận traffic, chờ các request đang xử lý hoàn tất, rồi stop/redeploy** bằng công cụ điều phối. Pause chỉ hữu ích khi đã hiểu rõ yêu cầu thời gian thực và hậu quả đối với các hệ thống bên ngoài.

## 11. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `docker pause` báo container không chạy | Container đang `created` hoặc `exited`. | `docker inspect` để xác nhận, `docker start` nếu thực sự cần chạy. |
| `docker unpause` báo container không paused | Container đã `running` hoặc trạng thái thay đổi bởi tác vụ khác. | Kiểm tra `.State.Status` và `.State.Paused` trước khi thao tác. |
| `docker exec` thất bại khi paused | Docker ngăn tạo tiến trình exec trong container đóng băng. | `docker unpause` rồi thử exec lại khi phù hợp. |
| Sau unpause, ứng dụng vẫn không trả response | Socket/connection pool đã timeout, health bị ảnh hưởng hoặc ứng dụng lỗi. | Xem `docker logs`, kiểm tra port, dependency, retry và readiness. |
| RAM không giảm khi paused | Pause giữ trạng thái và bộ nhớ của tiến trình. | Dùng `stop` nếu muốn giải phóng tiến trình/RAM, sau khi đánh giá downtime. |
| Container đang chạy trên daemon khác dự kiến | Docker context hoặc biến `DOCKER_HOST`/`DOCKER_CONTEXT` trỏ tới endpoint khác. | `docker context show`, `docker context ls`, `docker info`, dùng global flag `--context` rõ ràng. |
| `pause` báo lỗi về runtime/cgroup | Kernel, runtime, quyền cgroup hoặc nền tảng không hỗ trợ ở cấu hình hiện tại. | Kiểm tra `docker info`, log daemon và cách vận hành cgroup; tránh chỉnh cgroup host tùy tiện. |
| Sau unpause, task xử lý lặp hoặc quá hạn | Lease, deadline, retry và heartbeat tiếp tục biến đổi bên ngoài container. | Áp dụng cơ chế idempotent, xác minh lease/ack và kiểm tra trạng thái ứng dụng. |

Quy trình chẩn đoán ngắn:

1. Xác nhận đúng daemon: `docker context show` và `docker info`.
2. Xem container còn tồn tại không: `docker ps -a`.
3. Xem trạng thái chuẩn: `docker inspect --format '{{.State.Status}} {{.State.Paused}}' NAME`.
4. Nếu paused và muốn tiếp tục, gọi `docker unpause NAME` rồi đọc lại trạng thái.
5. Kiểm tra ứng dụng bằng log và truy vấn thực tế; theo dõi các dependency có timeout trong lúc pause.

Không nên gửi hàng loạt `pause`, `unpause` hoặc `restart` khi chưa biết nguyên nhân: các thao tác liên tiếp có thể che đi triệu chứng thật và làm việc phục hồi khó hơn.

## 12. Bài tập tự kiểm tra

**Câu 1.** Một container đang paused có `.State.Running=true` và `.State.Paused=true`. Trạng thái này có mâu thuẫn không?

*Gợi ý đáp án:* Không. Tiến trình của container vẫn tồn tại nhưng bị freezer cgroup đình chỉ. Dùng `State.Status` hoặc `State.Paused` để phân biệt với đang thực thi bình thường.

**Câu 2.** Worker đang giữ 600 MiB RAM, bạn gọi `docker pause worker`. Máy host có chắc lấy lại được 600 MiB cho chương trình khác không?

*Gợi ý đáp án:* Không. Pause không giải phóng heap/trạng thái tiến trình như khi stop. RAM vẫn được hạch toán và cần theo dõi áp lực bộ nhớ.

**Câu 3.** Reverse proxy gửi request tới API đang paused. Điều gì có thể xảy ra?

*Gợi ý đáp án:* API không xử lý request trong lúc đóng băng; proxy hoặc client có thể timeout. Pause không tự động rút instance khỏi load balancer.

**Câu 4.** Sau khi gọi `docker unpause api`, image hoặc entrypoint có được chạy lại từ đầu không?

*Gợi ý đáp án:* Không. Các tiến trình cũ được phép tiếp tục; unpause không phải restart hoặc tạo container mới.

**Câu 5.** Trong Compose project có hai service `api` và `worker`, yêu cầu chỉ đóng băng worker. Nên dùng lệnh nào?

*Gợi ý đáp án:* `docker compose pause worker`; sau khi cần chạy tiếp dùng `docker compose unpause worker`, trong đúng project/context.

**Câu 6.** Consumer hàng đợi bị pause 5 phút rồi unpause, nhưng broker chỉ cho giữ lease 30 giây. Vì sao không được mặc định tiếp tục xử lý task đang giữ?

*Gợi ý đáp án:* Lease có thể đã hết hạn và broker đã giao lại task cho consumer khác. Cần xác minh lại quyền sở hữu task và áp dụng xử lý idempotent.

## 13. Kết luận kiến thức và liên hệ vận hành

Hai lệnh `docker pause` và `docker unpause` cung cấp khả năng **đình chỉ và tiếp tục các tiến trình đang tồn tại** của container. Trên Linux, Docker dùng freezer cgroup: tiến trình không chạy trong khoảng pause nhưng thường vẫn giữ RAM, socket, filesystem và danh tính của mình. Đây là một chuyển trạng thái của vòng đời container, **không phải stop, restart, CPU quota hay bản sao lưu**.

Khi thực hành hoặc xử lý sự cố, hãy quan sát `docker inspect`, `docker ps`, log, CPU/RAM và khả năng phục vụ request. Với hệ thống chạy nhiều service, cần đánh giá timeout, lease, kết nối và traffic trước khi pause. Hiểu rõ cơ chế này giúp quản lý vòng đời container chính xác hơn và tránh nhầm lẫn khi triển khai ứng dụng Docker, Docker Compose trong các môi trường thực tế.

## Tài liệu tham khảo

- [Docker Docs — docker container pause](https://docs.docker.com/reference/cli/docker/container/pause/): cú pháp và cơ chế freezer cgroup.
- [Docker Docs — docker container unpause](https://docs.docker.com/reference/cli/docker/container/unpause/): tiếp tục các tiến trình đã đình chỉ.
- [Docker Docs — docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/): hành vi khi thực thi `docker exec` trên container paused.
- [Docker Docs — docker compose pause](https://docs.docker.com/reference/cli/docker/compose/pause/) và [docker compose unpause](https://docs.docker.com/reference/cli/docker/compose/unpause/): thao tác với các service trong Compose project.
- [Docker Docs — docker container ls](https://docs.docker.com/reference/cli/docker/container/ls/): lọc danh sách container theo trạng thái.

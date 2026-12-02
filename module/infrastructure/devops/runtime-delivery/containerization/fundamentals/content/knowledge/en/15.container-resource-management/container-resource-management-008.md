# Đọc trạng thái OOMKilled và vì sao exit code 137 chưa đủ kết luận OOM

## Bối cảnh và mục tiêu

Khi container dừng bất thường, một dấu hiệu thường thấy là exit code 137. Nhiều người lập tức kết luận container đã hết bộ nhớ (Out Of Memory - OOM). Kết luận đó có thể đúng, nhưng chỉ dựa vào mã 137 thì chưa đủ bằng chứng.

Theo quy ước thường dùng của shell, exit status bằng 128 cộng với số hiệu signal. SIGKILL có số hiệu 9, nên 128 + 9 = 137. Vì vậy, mã 137 thường cho biết tiến trình chính kết thúc do nhận SIGKILL. Kernel OOM killer có thể gửi SIGKILL khi hệ thống hoặc memory cgroup hết khả năng cấp phát, nhưng người vận hành, container runtime hoặc tiến trình quản lý cũng có thể chủ động gửi SIGKILL.

Muốn xác định nguyên nhân, cần kết hợp trạng thái container, sự kiện runtime, log kernel, bộ đếm cgroup và lịch sử thao tác vận hành. Trạng thái OOMKilled là một tín hiệu có giá trị, nhưng cũng cần xem đúng container, đúng thời điểm và đúng phạm vi memory cgroup.

Bài học thuộc chương **Giới hạn tài nguyên và đọc hành vi của cgroups** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Giải thích ý nghĩa của exit code 137 và SIGKILL.
- Phân biệt dấu hiệu OOM với những nguyên nhân khác cũng tạo ra exit code 137.
- Đọc trường State.OOMKilled và State.ExitCode bằng docker inspect.
- Dùng Docker events, logs và lịch sử thao tác để dựng lại timeline.
- Đọc trạng thái OOMKilled, reason và exitCode trong Kubernetes Pod status.
- Phân biệt container OOM kill với Pod bị eviction do node memory pressure.
- Đối chiếu memory limit, memory usage và bộ đếm cgroup v1/v2.
- Đọc kernel log để tìm bằng chứng OOM killer.
- Nhận biết giới hạn của docker stats và dữ liệu quan sát sau khi container đã dừng.
- Xây dựng quy trình chẩn đoán dựa trên nhiều bằng chứng thay vì một mã thoát.

## Exit code 137 thực sự nói gì?

### Quan hệ giữa exit status và signal

Trên Unix/Linux, khi một tiến trình kết thúc bình thường, nó có thể trả về exit status do chương trình chọn. Khi tiến trình bị kết thúc bởi signal, shell và công cụ quản lý tiến trình thường biểu diễn trạng thái bằng quy ước:

    exit status = 128 + signal number

SIGKILL có số hiệu 9:

    128 + 9 = 137

Do đó, exit code 137 thường được hiểu là tiến trình kết thúc bởi SIGKILL. SIGKILL không cho tiến trình cơ hội xử lý signal, ghi log dọn dẹp hoặc giải phóng tài nguyên theo cách ứng dụng chủ động.

Tuy nhiên, cần lưu ý:

- Đây là quy ước biểu diễn trạng thái thường gặp, không phải một mã lỗi dành riêng cho OOM.
- Chương trình có thể chủ động trả về status 137.
- Công cụ runtime có thể báo exit status theo cách riêng, nhưng 137 thường tương ứng SIGKILL trong môi trường Linux container.
- Bản thân mã 137 không cho biết ai gửi SIGKILL hoặc vì lý do gì.

### OOM killer có thể tạo ra 137 như thế nào?

Khi hệ thống không thể cấp phát bộ nhớ theo điều kiện của kernel, Linux có thể kích hoạt OOM killer để chọn một hoặc nhiều tiến trình và gửi SIGKILL nhằm giải phóng bộ nhớ.

OOM có thể xảy ra ở nhiều phạm vi:

- **System-wide OOM:** toàn host thiếu bộ nhớ khả dụng; kernel chọn tiến trình theo chính sách OOM.
- **Memory cgroup OOM:** một cgroup chạm giới hạn bộ nhớ và kernel xử lý OOM trong phạm vi cgroup theo cấu hình.
- **Group OOM:** một nhóm tiến trình trong cgroup có thể bị kết thúc theo cơ chế memory.oom.group trên cgroup v2.
- **Node memory pressure trong Kubernetes:** kubelet có thể chủ động eviction Pod trước khi kernel OOM kill một container.

Nếu tiến trình chính của container bị OOM killer kết thúc bằng SIGKILL, runtime thường ghi nhận exit code 137. Docker có thể đặt State.OOMKilled thành true khi nhận diện được sự kiện OOM tương ứng.

Nhưng nếu tiến trình bị docker kill, kill -9, timeout khi stop hoặc một supervisor khác gửi SIGKILL, exit code vẫn có thể là 137 mà không có OOM.

## Phân biệt OOMKilled và exit code 137

Hai thông tin trả lời hai câu hỏi khác nhau:

- **Exit code 137:** tiến trình kết thúc với status tương ứng SIGKILL theo quy ước thông dụng.
- **OOMKilled:** runtime hoặc nền tảng ghi nhận tiến trình/container bị kết thúc do OOM.

| Dấu hiệu | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| ExitCode = 137 | Tiến trình chính kết thúc bằng SIGKILL theo quy ước | Chưa chứng minh nguyên nhân là OOM |
| OOMKilled = true | Runtime nhận diện container bị OOM kill | Vẫn cần xem phạm vi memory limit, thời điểm và log để hiểu nguyên nhân sâu hơn |
| OOMKilled = false, ExitCode = 137 | Có thể là SIGKILL do thao tác hoặc nguyên nhân khác | Không loại trừ mọi trường hợp OOM ở cấp host hoặc sai lệch quan sát |
| Kernel log có “Killed process” và xác định PID/container cgroup | Có bằng chứng kernel OOM killer đã chọn tiến trình | Cần ghép đúng PID, cgroup và thời điểm với container đang điều tra |
| Cgroup memory.events tăng oom_kill | Có tiến trình trong cgroup bị OOM killer kết thúc trong khoảng theo dõi | Cần so sánh delta và xác định sự kiện tương ứng |
| Pod reason = Evicted | Kubelet đã eviction Pod, thường do node pressure hoặc chính sách | Không đồng nghĩa container bị memory cgroup OOM kill |

Không nên dùng một trường đơn lẻ để kết luận toàn bộ sự cố. Ví dụ, Docker State.OOMKilled có giá trị chẩn đoán cao hơn exit code, nhưng cần xác định nó thuộc đúng container ID và đúng lần chạy. Với Kubernetes, cần đọc đúng containerStatuses thay vì chỉ nhìn phase của Pod.

## Đọc trạng thái OOM trong Docker

### Kiểm tra State.OOMKilled và ExitCode

Dùng:

    docker inspect api

Trong phần State, chú ý các trường:

- Status: trạng thái hiện tại của container.
- Running: container có đang chạy không.
- ExitCode: mã thoát của tiến trình chính.
- OOMKilled: runtime có ghi nhận container bị OOM kill không.
- Error: lỗi runtime nếu có.
- StartedAt và FinishedAt: thời điểm bắt đầu/kết thúc.
- Dead: trạng thái container nếu runtime đánh dấu dead.

Có thể truy vấn ngắn:

    docker inspect --format \
      'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}} finished={{.State.FinishedAt}}' \
      api

Ví dụ output:

    status=exited exit=137 oom=true error= finished=2026-12-01T04:20:11Z

Đây là bằng chứng mạnh cho thấy runtime ghi nhận OOM kill. Cần đối chiếu thêm memory limit, cgroup và log để hiểu tiến trình đã vượt ngưỡng nào.

Ví dụ khác:

    status=exited exit=137 oom=false error= finished=2026-12-01T04:20:11Z

Trường hợp này chỉ cho thấy tiến trình kết thúc với status 137 nhưng Docker không đánh dấu OOMKilled. Hãy điều tra sự kiện kill/stop, thao tác người vận hành, timeout hoặc supervisor.

### Kiểm tra đúng container và đúng lần chạy

Container có thể được xóa rồi tạo lại với cùng tên. Tên container không đủ để xác định lịch sử nếu container ID đã đổi.

Ghi lại:

    docker inspect --format '{{.Id}} {{.Name}} {{.Created}} {{.State.StartedAt}} {{.State.FinishedAt}}' api

Nếu dùng Compose:

    docker compose ps -a
    docker compose ps -a --format json

Đối chiếu service, container ID, thời điểm bắt đầu và thời điểm kết thúc. Khi container đã bị xóa, inspect theo tên sẽ không còn dữ liệu; cần dựa vào log tập trung, event collector hoặc dữ liệu quan sát đã lưu từ trước.

### Kiểm tra log của ứng dụng

Dùng:

    docker logs --timestamps api

Log có thể cho thấy ứng dụng đang tải dữ liệu lớn, chạy query tốn bộ nhớ, tạo cache hoặc nhận traffic tăng đột biến trước khi dừng.

Tuy nhiên, SIGKILL không cho tiến trình cơ hội flush buffer hay ghi log cuối cùng. Không có thông báo “out of memory” trong application log không chứng minh OOM không xảy ra. Kernel và runtime thường có bằng chứng phù hợp hơn.

## Dùng Docker events để dựng lại timeline

Docker daemon phát các event như create, start, kill, oom, die, stop và destroy. Có thể xem event gần đây:

    docker events --since 30m

Lọc theo container:

    docker events \
      --since 30m \
      --filter container=api

Một số event liên quan:

- oom: daemon nhận event OOM liên quan container.
- kill: có thao tác gửi signal đến container.
- die: container kết thúc, thường kèm exitCode.
- stop: container được yêu cầu dừng.
- destroy: container bị xóa.

Ví dụ timeline minh họa:

    10:14:02 start api
    10:14:25 oom api
    10:14:25 die api (exitCode=137)

Chuỗi event này hỗ trợ giả thuyết OOM. Cần đối chiếu với inspect và kernel/cgroup evidence.

Một timeline khác:

    10:14:02 start api
    10:20:00 kill api (signal=KILL)
    10:20:00 die api (exitCode=137)

Chuỗi này gợi ý một tác nhân đã yêu cầu SIGKILL. Cần kiểm tra ai hoặc automation nào thực hiện lệnh kill.

Events của Docker không phải kho audit vô hạn. Event buffer có giới hạn và dữ liệu cũ có thể không còn. Trong môi trường production, hãy chuyển event và log sang hệ thống quan sát tập trung nếu cần điều tra lịch sử dài.

## Những nguyên nhân khác tạo exit code 137

### Người vận hành gửi SIGKILL

Lệnh:

    docker kill api

mặc định gửi SIGKILL. Có thể chỉ định signal khác:

    docker kill --signal=KILL api

Nếu container kết thúc với exit code 137 sau thao tác này, nguyên nhân là tín hiệu kill được yêu cầu, không tự động là OOM.

Kiểm tra shell history hoặc audit log nếu chính sách hệ thống có ghi nhận. Docker events có thể cho biết event kill nhưng không phải lúc nào cũng xác định đầy đủ danh tính người gọi; cần đối chiếu audit của daemon, CI/CD hoặc hệ thống quản trị.

### docker stop hết thời gian chờ

Thông thường:

    docker stop --time 10 api

Docker gửi SIGTERM trước để ứng dụng có cơ hội dừng graceful. Nếu tiến trình không kết thúc trong thời gian chờ, runtime có thể gửi SIGKILL. Kết quả có thể là exit code 137.

Đây là lý do cần xử lý SIGTERM đúng cách trong ứng dụng:

- Ngừng nhận request mới.
- Hoàn tất hoặc hủy công việc đang chạy theo chính sách.
- Đóng connection và flush dữ liệu cần thiết.
- Kết thúc trước timeout của runtime.

Nếu ứng dụng cần thời gian shutdown dài hơn, cấu hình stop timeout phù hợp và tránh dùng timeout quá ngắn.

### Container bị force remove

Lệnh:

    docker rm -f api

buộc dừng container rồi xóa nó. Tùy trạng thái và đường đi runtime, tiến trình có thể bị kết thúc bằng SIGKILL. Đây là thao tác quản trị, không phải bằng chứng OOM.

### Supervisor hoặc host gửi SIGKILL

Một supervisor trong container hoặc trên host có thể gửi SIGKILL khi phát hiện timeout, health failure hoặc vượt chính sách riêng. Các hệ thống quản lý job, CI runner và process manager cũng có thể kết thúc tiến trình.

Cần kiểm tra log của tác nhân quản lý và timeline quanh thời điểm container dừng.

### Chương trình tự trả về 137

Một chương trình có thể chủ động trả về exit status 137. Trường hợp này không phổ biến nhưng có thể xảy ra trong script hoặc wrapper:

    exit 137

Nếu không có bằng chứng process bị SIGKILL và runtime không ghi nhận OOM, hãy kiểm tra entrypoint, shell script và mã ứng dụng.

## Đọc bằng chứng từ Linux cgroup

Cgroup giới hạn và theo dõi tài nguyên của nhóm tiến trình. Memory controller cung cấp dữ liệu để xác định cgroup có chạm giới hạn và có OOM kill hay không.

Đường dẫn và tên file phụ thuộc cgroup v1 hay v2, cách runtime mount cgroup namespace và quyền truy cập. Trong nhiều môi trường, cần kiểm tra từ host hoặc node với quyền phù hợp.

### Cgroup v2: memory.current và memory.max

Các file thường gặp trong memory controller v2:

- memory.current: lượng bộ nhớ hiện tại mà cgroup sử dụng.
- memory.max: giới hạn cứng của cgroup; giá trị max biểu thị không đặt giới hạn tại cgroup đó.
- memory.high: ngưỡng pressure/reclaim, không phải hard limit giống memory.max.
- memory.peak: mức sử dụng cao nhất nếu kernel hỗ trợ.
- memory.stat: phân rã usage theo loại bộ nhớ.
- memory.events: bộ đếm các sự kiện memory.
- memory.pressure: thông tin pressure stall nếu PSI được bật.

Ví dụ:

    cat memory.current
    cat memory.max
    cat memory.peak
    cat memory.stat
    cat memory.events

Nội dung memory.events có thể có dạng:

    low 0
    high 12
    max 7
    oom 2
    oom_kill 1
    oom_group_kill 0

Ý nghĩa khái quát:

| Bộ đếm | Ý nghĩa |
|---|---|
| low | Sự kiện liên quan ngưỡng memory.low |
| high | Số lần vượt memory.high và bị điều tiết/reclaim |
| max | Số lần usage chạm hoặc vượt memory.max trong quá trình cấp phát |
| oom | Số lần cgroup đi vào trạng thái OOM |
| oom_kill | Số tiến trình trong cgroup bị OOM killer kết thúc |
| oom_group_kill | Số lần kết thúc theo cơ chế group OOM nếu kernel hỗ trợ |

Bộ đếm có tính tích lũy trong vòng đời cgroup. Nếu oom_kill bằng 1, điều đó cho thấy đã có một tiến trình bị OOM killer kết thúc trong cgroup kể từ khi bộ đếm bắt đầu, nhưng không tự xác định sự kiện đó xảy ra ở lần container exit nào. Hãy ghi lại giá trị trước/sau hoặc so sánh delta quanh thời điểm sự cố.

Một cgroup cha có thể tổng hợp hoặc phản ánh sự kiện từ cây con theo cách phụ thuộc file được đọc. Kiểm tra đúng cgroup path của container thay vì chỉ xem root cgroup.

### Cgroup v1: memory.failcnt và memory.oom_control

Trong cgroup v1, memory controller thường có các file:

- memory.usage_in_bytes: usage hiện tại theo bộ đếm của controller.
- memory.limit_in_bytes: giới hạn memory.
- memory.max_usage_in_bytes: mức usage cao nhất.
- memory.failcnt: số lần cấp phát chạm giới hạn.
- memory.oom_control: trạng thái và thông tin OOM controller.

memory.failcnt tăng cho biết có lần cấp phát chạm giới hạn, nhưng không tự chứng minh một tiến trình đã bị OOM killer kết thúc. Cần đọc thêm oom_control, kernel log và trạng thái runtime.

Tên file và chi tiết bộ đếm có thể khác theo kernel, cấu hình controller và distribution. Không dùng cú pháp v2 memory.events để đọc cgroup v1.

### Tìm cgroup của container

Trên host Linux, có thể xác định PID của container:

    docker inspect --format '{{.State.Pid}}' api

Sau đó xem cgroup của PID:

    cat /proc/CONTAINER_PID/cgroup

Thay CONTAINER_PID bằng PID thực tế. Trên cgroup v2, file có thể chỉ ra unified hierarchy; trên v1, có các dòng controller riêng.

Cũng có thể xem mount cgroup:

    mount | grep cgroup

Và:

    findmnt -t cgroup,cgroup2

Đường dẫn cgroup phụ thuộc runtime, systemd slice, cgroup namespace và cấu hình rootless. Không giả định mọi container đều nằm trong cùng một thư mục cố định như /sys/fs/cgroup/docker/ID.

### Đọc memory.events theo đúng cgroup

Sau khi xác định cgroup path, đọc file memory.events và memory.current/memory.max tại đúng cgroup. Nếu cgroup được quản lý bởi systemd, đường dẫn có thể nằm dưới system.slice hoặc một slice riêng của runtime.

Đối chiếu:

1. Container ID và PID.
2. Cgroup path của PID.
3. memory.max tại cgroup và các cgroup cha.
4. memory.events trước/sau sự cố.
5. Kernel log cùng timestamp.
6. Docker OOMKilled và event.

Nếu cgroup đã bị xóa sau khi container dừng, file counter có thể không còn. Cần thu thập metrics và cgroup events liên tục trước khi xảy ra sự cố.

## Đọc kernel log để xác nhận OOM killer

Kernel log thường cung cấp bằng chứng trực tiếp hơn về tiến trình bị OOM killer chọn.

Trên host Linux, có thể xem:

    dmesg -T | grep -i -E 'oom|killed process|memory cgroup'

Hoặc dùng journal:

    journalctl -k --since "2026-12-01 10:00:00" \
      --until "2026-12-01 10:30:00"

Các thông điệp có thể gồm:

    Memory cgroup out of memory: Killed process 12345 (java)
    Out of memory: Killed process 12345 (node)

Nội dung thực tế thay đổi theo kernel và distribution. Cần đối chiếu PID, process name, cgroup path và thời điểm với container đang điều tra.

Một số giới hạn:

- dmesg có thể bị giới hạn quyền đọc.
- Kernel ring buffer có thể bị ghi đè.
- Log có thể được chuyển đến journald hoặc hệ thống logging khác.
- PID có thể được tái sử dụng sau khi tiến trình kết thúc.
- Container namespace có thể khiến thông tin hiển thị khác với host.
- OOM ở node có thể ảnh hưởng nhiều workload, không chỉ container có exit 137.

Không có dòng OOM trong log hiện có không phải lúc nào cũng chứng minh OOM không xảy ra; log có thể bị thiếu, xoay vòng hoặc bị hạn chế truy cập.

## Phân biệt container OOM kill và Kubernetes eviction

Trong Kubernetes, có hai cơ chế cần tách biệt.

### Container bị OOMKilled

Nếu container vượt memory limit của nó và kernel OOM killer kết thúc tiến trình trong cgroup, Kubernetes thường hiển thị terminated reason là OOMKilled.

Kiểm tra:

    kubectl describe pod POD_NAME

Hoặc:

    kubectl get pod POD_NAME -o json

Trong status.containerStatuses, chú ý:

- state.terminated.reason
- state.terminated.exitCode
- state.terminated.startedAt
- state.terminated.finishedAt
- lastState.terminated
- restartCount
- containerID

Ví dụ trạng thái minh họa:

    lastState:
      terminated:
        reason: OOMKilled
        exitCode: 137
        finishedAt: "2026-12-01T04:20:11Z"

Đây là bằng chứng Kubernetes/runtime ghi nhận container bị OOMKilled. Cần đối chiếu memory limit trong Pod spec, usage metrics và node/kernel events để hiểu vì sao.

### Pod bị eviction do node pressure

Kubelet có thể eviction Pod khi node gặp memory pressure để bảo vệ node. Khi đó Pod status có thể có:

    status:
      phase: Failed
      reason: Evicted
      message: The node was low on resource: memory

Đây là eviction ở cấp Pod do kubelet quản lý. Nó khác với container bị OOM killer kết thúc vì vượt memory cgroup limit.

Có thể kiểm tra:

    kubectl describe node NODE_NAME
    kubectl get events -A --sort-by=.lastTimestamp

Nếu Pod bị eviction, cần xem node conditions như MemoryPressure, eviction events và usage của các workload trên node.

### Xem log lần chạy trước

Khi container restart, dùng:

    kubectl logs POD_NAME -c CONTAINER_NAME --previous

Lệnh này xem log của container instance trước đó nếu runtime còn giữ log. Kết hợp với:

    kubectl describe pod POD_NAME

và:

    kubectl get pod POD_NAME -o jsonpath='{.status.containerStatuses[*].lastState.terminated.reason}'

để kiểm tra reason và exit code của lần chạy trước.

### Memory request và limit

Trong Pod spec:

    resources:
      requests:
        memory: "256Mi"
      limits:
        memory: "512Mi"

- Request là mức tài nguyên scheduler dùng để đặt Pod và kubelet/runtime dùng trong quản lý QoS.
- Limit là giới hạn memory áp dụng cho container theo cơ chế runtime/cgroup.
- Usage tăng đến limit có thể kích hoạt OOM kill.
- Request không phải hard cap memory; container có thể dùng nhiều hơn request nếu node còn tài nguyên và không bị giới hạn khác.

Nếu container bị OOMKilled, hãy so sánh peak usage với limit. Không kết luận chỉ từ request.

### QoS class và node pressure

Kubernetes phân loại Pod theo QoS class như Guaranteed, Burstable và BestEffort dựa trên requests/limits của các container. QoS ảnh hưởng đến thứ tự eviction khi node pressure, cùng với mức sử dụng vượt request và priority.

QoS class không thay thế memory limit và không phải một trường xác nhận OOM. Kiểm tra status.qosClass, Pod spec và node events khi phân tích eviction.

## Vì sao docker stats chưa đủ?

Lệnh:

    docker stats api

cho biết usage hiện tại và giới hạn tài nguyên theo thời điểm lấy mẫu. Nếu container đã dừng, dữ liệu có thể không còn hữu ích hoặc container không xuất hiện trong danh sách stats đang chạy.

Có thể xem một lần:

    docker stats --no-stream api

Nhưng đây không phải peak metric hay lịch sử đầy đủ. OOM có thể xảy ra giữa hai lần lấy mẫu, khiến usage cuối cùng quan sát được thấp hơn ngưỡng hoặc không có mẫu tại thời điểm kill.

Để điều tra tốt hơn, nên thu thập liên tục:

- Memory working set hoặc usage theo container/cgroup.
- Memory limit và request.
- Peak memory nếu có.
- Cgroup memory.events hoặc counter tương đương.
- Restart count và container state transitions.
- Kernel OOM logs.
- Docker events hoặc Kubernetes events.
- Application metrics như heap, cache, queue và request concurrency.

Với Java, Node.js và các runtime managed memory, nên theo dõi cả heap và memory ngoài heap/native. OOM kill của kernel có thể xảy ra khi tổng RSS/cgroup usage vượt giới hạn dù heap metric chưa đạt max heap.

## Quy trình chẩn đoán có hệ thống

Khi một container thoát với 137, thực hiện theo trình tự sau.

### Bước 1: Ghi nhận danh tính và timeline

Lưu container ID, image digest, host/node, thời gian start/finish và restart count. Nếu dùng Kubernetes, lưu Pod UID, node name, container ID và lần restart.

Không chỉ ghi tên service vì container hoặc Pod có thể được thay thế.

### Bước 2: Kiểm tra trạng thái runtime

Docker:

    docker inspect --format \
      'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} status={{.State.Status}} finished={{.State.FinishedAt}}' \
      api

Kubernetes:

    kubectl describe pod POD_NAME
    kubectl get pod POD_NAME -o json

Ghi nhận reason, exitCode, signal nếu có, và OOMKilled.

### Bước 3: Kiểm tra thao tác kill/stop

Xem Docker events:

    docker events --since 1h --filter container=api

Đối chiếu lịch sử CI/CD, deployment controller, operator, systemd hoặc người vận hành. Tìm lệnh stop, kill, force remove và timeout.

### Bước 4: Kiểm tra giới hạn memory

Docker:

    docker inspect --format '{{.HostConfig.Memory}}' api
    docker stats --no-stream api

Kubernetes:

    kubectl get pod POD_NAME -o jsonpath='{.spec.containers[*].resources}'

Kiểm tra cả giới hạn container, cgroup cha, memory reservation và cấu hình node. Không chỉ nhìn một con số từ manifest.

### Bước 5: Kiểm tra cgroup counters

Đọc memory.events trên cgroup v2 hoặc memory.failcnt/oom_control trên v1. So sánh counter với baseline trước sự cố nếu có. Kiểm tra đúng cgroup path của PID/container.

### Bước 6: Kiểm tra kernel log

Tìm OOM killer message quanh thời điểm container kết thúc. Ghép PID, command name và cgroup với container ID.

### Bước 7: Phân loại nguyên nhân

Có thể phân loại:

- **OOM được xác nhận:** OOMKilled true hoặc Kubernetes reason OOMKilled, kèm bằng chứng cgroup/kernel phù hợp.
- **SIGKILL do thao tác:** có event kill/stop hoặc audit/deployment evidence và không có bằng chứng OOM tương ứng.
- **Node pressure eviction:** Pod reason Evicted và node events cho thấy MemoryPressure/eviction.
- **Chưa đủ bằng chứng:** chỉ có exit 137 hoặc thiếu logs/counters/events.

### Bước 8: Khắc phục theo nguyên nhân

Nếu OOM:

- Tìm memory leak, cache không giới hạn hoặc request xử lý quá lớn.
- Giảm concurrency hoặc giới hạn batch size.
- Đặt memory limit phù hợp với profile thực tế.
- Đảm bảo node có capacity và eviction headroom.
- Theo dõi peak usage và cgroup events.

Nếu SIGKILL do shutdown:

- Xử lý SIGTERM và graceful shutdown.
- Tăng stop timeout hợp lý.
- Sửa health check hoặc supervisor timeout nếu cấu hình sai.
- Tránh force remove trong quy trình deploy bình thường.

Nếu eviction:

- Điều tra memory pressure toàn node.
- Cân đối request/limit và capacity.
- Xem QoS/priority và workload cạnh tranh.
- Giảm áp lực hoặc mở rộng node pool khi cần.

## Ví dụ đối chiếu ba tình huống

### Tình huống A: OOM trong memory cgroup

Dữ liệu:

    ExitCode=137
    OOMKilled=true
    memory.max=536870912
    memory.events:
      max 14
      oom 2
      oom_kill 1

Kernel log:

    Memory cgroup out of memory: Killed process 12345 (java)

Kết luận: nhiều bằng chứng phù hợp với OOM trong cgroup. Tiếp tục kiểm tra heap, native memory, cache và giới hạn 512 MiB.

### Tình huống B: Người vận hành gửi SIGKILL

Dữ liệu:

    ExitCode=137
    OOMKilled=false

Docker events:

    kill container=api signal=KILL
    die container=api exitCode=137

Audit log cho thấy automation gọi docker kill. Không có kernel OOM message hoặc delta oom_kill trong cgroup.

Kết luận: bằng chứng ủng hộ thao tác SIGKILL chủ động, không phải OOM. Cần điều tra vì sao automation kết thúc container.

### Tình huống C: Kubernetes eviction

Pod status:

    phase: Failed
    reason: Evicted
    message: The node was low on resource: memory

Node condition:

    MemoryPressure=True

Kết luận: kubelet eviction Pod do node pressure. Không nên ghi nhận đây là container OOMKilled chỉ vì workload bị dừng. Điều tra capacity node và eviction events.

Các giá trị trên chỉ là ví dụ minh họa; cần lấy dữ liệu thật từ môi trường đang vận hành.

## Những lỗi suy luận thường gặp

| Suy luận sai | Vì sao chưa đúng | Bằng chứng cần bổ sung |
|---|---|---|
| Exit code 137 luôn là OOM | SIGKILL có thể do người vận hành, timeout hoặc supervisor | OOMKilled, cgroup counters, kernel log, events |
| OOMKilled false chứng minh host không có OOM | Phạm vi quan sát và runtime reporting có giới hạn | Kernel log, host cgroup và node metrics |
| docker stats hiện thấp nên không thể OOM | Mẫu tức thời có thể bỏ lỡ peak ngắn | Peak metrics, cgroup counters, lịch sử metrics |
| Pod phase Failed có nghĩa container OOMKilled | Pod có thể Failed vì nhiều nguyên nhân, kể cả eviction | containerStatuses terminated reason và Pod reason |
| Pod reason Evicted giống OOMKilled | Eviction là hành động của kubelet do node pressure | Node conditions và events |
| memory.failcnt tăng chứng minh process bị kill | Bộ đếm cho biết chạm limit, không tự chứng minh OOM kill | oom_control, kernel log và runtime state |
| Không có log ứng dụng nghĩa là app crash do OOM | SIGKILL không cho ứng dụng flush log | Kernel log, runtime events, cgroup |
| Tăng memory limit luôn giải quyết vấn đề | Có thể chỉ che memory leak hoặc workload không giới hạn | Profiling, usage trend, allocation pattern |
| Request memory là hard limit | Request chủ yếu phục vụ scheduling/QoS | Container memory limit và cgroup max |
| Container bị stop timeout chắc chắn là OOM | Runtime có thể gửi SIGKILL sau SIGTERM timeout | Docker events và deployment/audit logs |

## Ghi nhớ

Exit code 137 thường tương ứng với SIGKILL theo quy ước 128 cộng signal number. SIGKILL có thể do OOM killer, nhưng cũng có thể do docker kill, docker stop hết timeout, force remove, supervisor hoặc tác nhân quản trị. Vì vậy, 137 là dấu hiệu cần điều tra, không phải kết luận OOM.

Trong Docker, đọc State.OOMKilled cùng ExitCode, container ID, timestamps, Docker events và logs. Trong Kubernetes, đọc containerStatuses terminated reason/exitCode, lastState và restartCount; phân biệt container reason OOMKilled với Pod reason Evicted do node memory pressure.

Để xác nhận OOM ở Linux, đối chiếu memory limit và usage với cgroup counters như memory.events trên v2 hoặc memory.failcnt/oom_control trên v1, rồi tìm kernel log ghi nhận OOM killer. Bộ đếm có tính tích lũy và docker stats chỉ là ảnh chụp tức thời, nên cần xem delta và timeline. Khi thiếu bằng chứng trực tiếp, ghi nhận nguyên nhân là chưa xác định thay vì gán mọi exit 137 cho OOM.

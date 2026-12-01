# Debug image không có shell bằng công cụ từ host hoặc container hỗ trợ

## Bối cảnh và mục tiêu

Một số image container được thiết kế rất tối giản. Image có thể chỉ chứa executable của ứng dụng, thư viện runtime và những file cần thiết để chạy. Các image distroless hoặc image được tạo từ scratch thường không có shell như sh/bash, không có package manager và cũng không chứa những công cụ quen thuộc như ps, curl, ping, ip hoặc ss.

Thiết kế này giúp giảm kích thước image, số package phải vá và bề mặt tấn công. Đổi lại, khi ứng dụng gặp lỗi, người vận hành không thể mặc định chạy:

    docker exec -it api sh

hoặc:

    kubectl exec -it api -- /bin/sh

Nếu shell không tồn tại, lệnh thất bại dù container vẫn đang chạy. Điều đó không có nghĩa container không thể debug. Runtime, host Linux, procfs, công cụ quan sát từ bên ngoài và một container hỗ trợ có thể cung cấp thông tin cần thiết mà không phải thêm shell vào image production.

Bài học thuộc chương **Chẩn đoán các lỗi container thường gặp** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Giải thích vì sao distroless, scratch và minimal image có thể không có shell.
- Phân biệt việc gọi executable trực tiếp với việc mở shell trong container.
- Dùng docker inspect, logs, events, stats và top để thu thập bằng chứng từ runtime.
- Kiểm tra tiến trình, filesystem, network namespace và cgroup từ host.
- Dùng nsenter và procfs để quan sát container mà không cần công cụ bên trong image.
- Chạy container toolbox để kiểm tra network hoặc dùng Docker Debug khi môi trường hỗ trợ.
- Dùng Kubernetes ephemeral container và node debug để điều tra Pod hoặc node.
- Hiểu giới hạn về PID namespace, mount namespace, quyền truy cập và khả năng nhìn thấy filesystem.
- Chọn phương pháp ít xâm lấn nhất cho từng câu hỏi.
- Ghi nhận và dọn dẹp phiên debug theo nguyên tắc least privilege.

## Vì sao image không có shell?

### Image tối giản là lựa chọn có chủ đích

Image truyền thống thường chứa một hệ điều hành userspace tương đối đầy đủ: shell, core utilities, package manager, thư viện và các công cụ quản trị. Ứng dụng chỉ cần một phần nhỏ trong số đó để chạy.

Các kiểu image tối giản thường gặp:

- **Distroless:** chỉ đóng gói ứng dụng, runtime và thư viện cần thiết; thường không có shell hoặc package manager.
- **Scratch:** image rỗng làm base; nội dung cần thiết được copy vào image trong quá trình build.
- **Minimal runtime image:** loại bỏ compiler, package manager, shell và công cụ build khỏi stage cuối.
- **Ứng dụng static:** executable liên kết tĩnh có thể chạy với rất ít file hệ thống.

Ví dụ multi-stage build:

    FROM golang:1.24 AS build
    WORKDIR /src
    COPY . .
    RUN CGO_ENABLED=0 go build -o /out/api ./cmd/api

    FROM scratch
    COPY --from=build /out/api /api
    ENTRYPOINT ["/api"]

Stage cuối chỉ chứa executable /api. Vì vậy, /bin/sh, ls và curl có thể không tồn tại.

### Lợi ích và đánh đổi

| Lợi ích | Đánh đổi |
|---|---|
| Image nhỏ hơn và ít package hơn | Không có sẵn shell hoặc tiện ích chẩn đoán |
| Giảm số package có thể chứa CVE | Khó kiểm tra trực tiếp từ bên trong image |
| Ít công cụ có thể bị lạm dụng sau khi xâm nhập | Cần chuẩn bị quy trình debug bên ngoài |
| Build và runtime tách biệt rõ ràng | Cần hiểu runtime, namespace và metadata của host |

Không nên thêm shell và hàng loạt công cụ vào mọi image production chỉ để việc debug thuận tiện hơn. Thay vào đó, dùng công cụ bên ngoài hoặc một image hỗ trợ được kiểm soát khi cần.

### Lỗi exec shell không chứng minh ứng dụng bị lỗi

Thông báo dạng:

    OCI runtime exec failed: exec: "sh": executable file not found in $PATH

cho biết runtime không tìm thấy executable sh trong container. Nó không nói ứng dụng chính đã crash hay container không còn hoạt động.

Hãy kiểm tra trạng thái trước:

    docker ps -a
    docker inspect api
    docker logs --tail 100 api

Trong Kubernetes:

    kubectl get pod api -o wide
    kubectl describe pod api
    kubectl logs api -c app --tail=100

Nếu container đang chạy và ứng dụng vẫn phục vụ request, lỗi chỉ nằm ở cách mở phiên shell.

## Chọn phương pháp debug theo câu hỏi

Không có một công cụ duy nhất phù hợp cho mọi trường hợp. Trước khi mở phiên debug, xác định muốn trả lời câu hỏi gì.

| Câu hỏi | Phương pháp phù hợp |
|---|---|
| Container đang chạy hay đã thoát? | Runtime inspect, ps, Pod status |
| Ứng dụng ghi lỗi gì trước khi dừng? | Runtime logs hoặc log backend |
| Image có shell hay executable nào? | Image metadata, image inspection, Docker Debug hoặc filesystem inspection |
| PID nào đang chạy? | Runtime process listing, host ps và procfs |
| Port có listener không? | Host ss trong network namespace của container |
| DNS từ container phân giải ra sao? | Toolbox dùng chung network namespace/network |
| File cấu hình trong rootfs có giá trị gì? | Host đọc qua /proc/PID/root hoặc công cụ debug phù hợp |
| Process dùng bao nhiêu CPU/memory? | Runtime stats, cgroup và metrics backend |
| Syscall nào thất bại? | Audit/eBPF/strace trong môi trường có quyền phù hợp |
| Pod có vấn đề ở node hay network? | Ephemeral container, node debug và telemetry cluster |

Thứ tự nên bắt đầu từ runtime metadata và log, sau đó mới mở rộng sang host hoặc debug container. Cách này giảm thay đổi đối với workload đang chạy.

## Bước đầu tiên: dùng runtime thay vì shell

### Kiểm tra trạng thái và cấu hình Docker

Dùng:

    docker ps -a
    docker inspect api

Có thể trích xuất các trường cần thiết:

    docker inspect --format \
      'id={{.Id}} status={{.State.Status}} running={{.State.Running}} exit={{.State.ExitCode}} pid={{.State.Pid}} image={{.Config.Image}}' \
      api

Các trường hữu ích:

- State.Status và State.Running: container đang chạy hay đã dừng.
- State.ExitCode và State.Error: kết quả lần chạy gần nhất.
- State.Pid: PID của tiến trình container trên host nếu container đang chạy.
- Config.Image và Image: image reference và image ID.
- Config.Entrypoint, Config.Cmd và Config.User: lệnh khởi chạy và user.
- HostConfig: cấu hình runtime như network, mounts, capabilities và logging.
- NetworkSettings: địa chỉ và network membership.
- Mounts: volume và bind mount.

Nếu container đã dừng, State.Pid thường bằng 0. Khi đó không thể dùng PID đó để enter namespace; hãy dùng inspect, logs, events và dữ liệu đã thu thập trước khi container dừng.

### Đọc log và event

    docker logs --timestamps --tail 200 api
    docker events --since 30m --filter container=api

Logs có thể cho biết lỗi ứng dụng. Events giúp dựng timeline start, die, oom, kill hoặc destroy nếu event còn trong buffer.

Không có log cuối cùng không chứng minh tiến trình thoát bình thường. SIGKILL hoặc crash đột ngột có thể khiến ứng dụng không kịp flush buffer.

### Kiểm tra process và tài nguyên

    docker top api
    docker stats --no-stream api

docker top liệt kê process mà runtime nhìn thấy trong container. docker stats cho số liệu tài nguyên gần thời điểm truy vấn. Đây là nguồn tốt để định hướng, nhưng không thay thế time-series metrics hoặc lịch sử dài hạn.

### Gọi executable trực tiếp nếu image có sẵn

Không có shell không có nghĩa image không có executable khác. Nếu biết chắc ứng dụng có lệnh hỗ trợ chẩn đoán, có thể gọi trực tiếp:

    docker exec api /app/api --version

Hoặc gọi endpoint kiểm tra nội bộ nếu executable có subcommand phù hợp:

    docker exec api /app/api healthcheck

Lệnh cụ thể phụ thuộc ứng dụng. docker exec không tự cung cấp shell; nó chỉ chạy executable được chỉ định trong filesystem và PATH của container. Nếu binary không tồn tại hoặc không tương thích kiến trúc, lệnh vẫn thất bại.

Trong Kubernetes cũng có thể gọi trực tiếp:

    kubectl exec api -- /app/api --version

Nếu image không chứa binary phụ trợ, không thể gọi ls, cat hoặc ps chỉ bằng cách yêu cầu runtime chạy chúng.

## Kiểm tra image và filesystem mà không khởi chạy shell

### Xác nhận image và command

Docker:

    docker image inspect registry.example.com/team/api:1.0

Kiểm tra Config.Entrypoint, Config.Cmd, User, WorkingDir và RootFS. Image inspect cho biết metadata, không phải trạng thái process đang chạy.

Với image có nhiều layer, công cụ phân tích image có thể liệt kê file trong từng layer mà không cần chạy container. Ví dụ, có thể dùng công cụ image inspection hoặc export image filesystem trong môi trường lab được kiểm soát.

### Tạo container tạm để xem filesystem

Với Docker, có thể tạo container nhưng không khởi chạy ứng dụng:

    docker create --name api-fs registry.example.com/team/api:1.0

Sau đó export filesystem:

    docker export api-fs -o api-rootfs.tar

Giải nén hoặc liệt kê archive bằng công cụ host để xem file có trong rootfs. Lưu ý:

- docker export xuất filesystem của container, không bao gồm dữ liệu trong volume mount theo cách sao lưu volume.
- Nội dung volume cần được kiểm tra riêng.
- Container tạo bằng docker create có thể chưa có runtime-generated file.
- Export image không cho biết trạng thái process đang chạy.
- Archive có thể chứa dữ liệu nhạy cảm; lưu và xóa theo chính sách.

Dọn container tạm:

    docker rm api-fs

Không dùng thao tác export để thay thế backup volume hoặc thu thập forensic image theo quy trình chuyên dụng.

## Dùng công cụ từ host Linux

Host Linux có thể quan sát container vì container thực chất là các process được cô lập bằng namespaces, cgroups và các cơ chế bảo mật của kernel. Không cần shell trong image nếu host có công cụ phù hợp và có quyền truy cập.

### Lấy host PID của container

Với Docker:

    docker inspect --format '{{.State.Pid}}' api

Giả sử kết quả là 24831. Đây là PID trong PID namespace của host, không nhất thiết là PID 1 bên trong container.

Kiểm tra process:

    ps -fp 24831
    cat /proc/24831/status

Trong /proc/PID/status, chú ý:

- Name: tên process.
- State: trạng thái process.
- Uid và Gid: UID/GID theo thông tin procfs.
- VmRSS, VmSize: thông tin memory process.
- Threads: số thread.
- NSpid: chuỗi PID theo các PID namespace lồng nhau, nếu kernel cung cấp.

NSpid giúp liên hệ PID trên host với PID bên trong container. Không giả định PID host và PID container luôn giống nhau.

### Đọc filesystem qua /proc/PID/root

Linux cung cấp liên kết:

    /proc/<host-pid>/root

Liên kết này cho phép process có quyền phù hợp truy cập root filesystem của tiến trình mục tiêu từ mount namespace hiện tại của host.

Ví dụ:

    sudo ls -la /proc/24831/root/
    sudo cat /proc/24831/root/etc/os-release
    sudo ls -la /proc/24831/root/app

Nếu image không có /bin/sh, host vẫn có thể dùng ls hoặc cat của chính host để đọc file trong rootfs của container qua đường dẫn procfs.

Quyền truy cập phụ thuộc UID, user namespace, ptrace access checks, LSM và cấu hình host. Nếu bị Permission denied, không tự động bật privileged hoặc tắt bảo vệ kernel; xác định policy và dùng phương thức được phép.

Không ghi hoặc sửa file production qua /proc/PID/root trong lúc điều tra nếu chưa có quy trình thay đổi rõ ràng. Ưu tiên đọc dữ liệu và giữ nguyên hiện trạng.

### Đọc mount, cgroup và namespace metadata

Một số file hữu ích:

    cat /proc/24831/mountinfo
    cat /proc/24831/cgroup
    readlink /proc/24831/ns/net
    readlink /proc/24831/ns/pid
    readlink /proc/24831/ns/mnt
    readlink /proc/24831/ns/user

Ý nghĩa:

- mountinfo mô tả các mount trong mount namespace của process.
- cgroup cho biết process thuộc cgroup nào.
- ns/net là định danh network namespace.
- ns/pid là định danh PID namespace.
- ns/mnt là định danh mount namespace.
- ns/user là định danh user namespace.

Các định danh namespace dạng inode như net:[402653xxxx] có thể dùng để so sánh hai process có cùng namespace hay không.

### Quan sát network namespace bằng nsenter

Nếu cần kiểm tra socket và route trong network namespace của container, có thể dùng nsenter từ host:

    sudo nsenter -t 24831 -n -- ip addr
    sudo nsenter -t 24831 -n -- ip route
    sudo nsenter -t 24831 -n -- ss -lntp

Tùy chọn -n chỉ tham gia network namespace. Các executable ip và ss được chạy từ host nếu không chuyển mount namespace, vì vậy image mục tiêu không cần chứa chúng.

Có thể thử kết nối tới service từ đúng network namespace:

    sudo nsenter -t 24831 -n -- curl -v http://127.0.0.1:8080/health

Lệnh này dùng curl của host nhưng đi qua network namespace của process đích. localhost lúc này là loopback của namespace container. Nếu cần kiểm tra DNS, resolver config của container có thể khác host; hãy xem /proc/24831/root/etc/resolv.conf hoặc dùng công cụ phù hợp với mount/network namespace.

Không dùng nsenter -m chỉ vì muốn chạy một công cụ host. Khi chuyển mount namespace, đường dẫn executable có thể được phân giải theo mount view của container và binary host có thể không còn ở đường dẫn đó. Chỉ tham gia những namespace cần thiết.

### PID namespace và giới hạn quan sát process

Có thể dùng:

    sudo nsenter -t 24831 -p -- ps -ef

Tuy nhiên, để công cụ ps đọc đúng danh sách process của PID namespace, procfs cần được mount đúng theo namespace. Nếu chỉ enter PID namespace nhưng vẫn nhìn procfs của host, kết quả có thể gây nhầm lẫn.

Trong nhiều tình huống, đọc host PID, NSpid và /proc/PID/status là đủ. Nếu cần danh sách process bên trong container, dùng công cụ runtime hoặc kết hợp PID và mount namespace theo cách được hiểu rõ, thay vì chạy lệnh nsenter với tất cả namespace một cách máy móc.

### Điều kiện và giới hạn của host debugging

Host debugging thường cần quyền cao hơn thao tác CLI thông thường. Các yếu tố có thể hạn chế:

- Rootless Docker/Podman và user namespace mapping.
- Linux capabilities của tài khoản debug.
- Yama ptrace scope và procfs hidepid.
- SELinux hoặc AppArmor.
- Quyền đọc /proc/PID/root.
- Container đã dừng hoặc process PID đã thay đổi.
- Host không phải node đang chạy container.
- Runtime quản lý container qua VM hoặc môi trường desktop.

Nếu Docker Desktop chạy container bên trong Linux VM, PID và filesystem của container không nhất thiết hiển thị trực tiếp trong Windows host. Hãy dùng Docker CLI/Debug hoặc cơ chế debug của nền tảng thay vì giả định có thể đọc /proc trên Windows.

## Dùng container toolbox để bổ sung công cụ

### Toolbox không phải image production

Một container hỗ trợ có thể chứa shell, curl, dig, iproute2, ss, tcpdump hoặc các tiện ích cần thiết. Toolbox dùng để quan sát workload từ một môi trường có công cụ đầy đủ.

Có hai mô hình khác nhau:

- **Container chẩn đoán độc lập:** chạy trên cùng Docker network để kiểm tra DNS và kết nối service.
- **Container chia sẻ namespace:** tham gia một hoặc nhiều namespace của container mục tiêu để quan sát process hoặc network.

Hai mô hình không tương đương. Container độc lập cùng network có thể thử kết nối đến service, nhưng không tự động thấy process hoặc filesystem của container đích.

### Chạy toolbox cùng Docker network

Ví dụ:

    docker run --rm -it \
      --network app-net \
      nicolaka/netshoot \
      sh

Trong toolbox:

    dig db
    getent hosts db
    ip route
    nc -vz db 5432
    curl -v http://api:8080/health

Toolbox cần được nối vào cùng network với service mục tiêu. Nếu container mục tiêu thuộc nhiều network, chọn đúng network tương ứng.

Image toolbox phải đến từ registry được tin cậy, được kiểm tra và được phép dùng trong môi trường. Không dùng image debug ngẫu nhiên trong production chỉ vì nó có nhiều công cụ.

### Chia sẻ network namespace của container mục tiêu

Nếu cần chạy công cụ trong đúng network namespace của container Docker, có thể dùng:

    docker run --rm -it \
      --network container:api \
      nicolaka/netshoot \
      sh

Toolbox sẽ dùng network namespace của container api. Khi đó:

- localhost trong toolbox là loopback dùng chung với api.
- Các interface và route thuộc network namespace của api.
- Không tạo một network endpoint độc lập theo cách bridge thông thường.
- Toolbox không tự động chia sẻ filesystem hoặc mount namespace của api.

Điều này hữu ích để kiểm tra port, route, DNS và kết nối từ đúng network namespace. Nó không chứng minh ứng dụng có cùng environment variables hoặc filesystem view.

### Chia sẻ PID namespace

Nếu cần quan sát process, Docker có thể chạy toolbox với PID namespace của container mục tiêu:

    docker run --rm -it \
      --pid=container:api \
      nicolaka/netshoot \
      sh

Trong trường hợp runtime và cấu hình cho phép, toolbox có thể thấy process thuộc PID namespace đó qua procfs. Quyền đọc chi tiết process vẫn phụ thuộc UID, ptrace restrictions và policy host.

Có thể kết hợp network và PID namespace khi thật sự cần:

    docker run --rm -it \
      --pid=container:api \
      --network=container:api \
      nicolaka/netshoot \
      sh

Không mặc định chia sẻ tất cả namespace. Toolbox vẫn không tự động thấy root filesystem của target. Muốn xem file cấu hình, dùng Docker Debug hoặc host procfs theo cách phù hợp.

### Docker Debug

Một số phiên bản/môi trường Docker có lệnh Docker Debug:

    docker debug api

Docker Debug cung cấp toolbox để debug container hoặc image không có shell. Nó được thiết kế để hỗ trợ tương tác với filesystem và môi trường của target mà không cần thêm shell vào image gốc.

Khả năng và cách hoạt động cụ thể phụ thuộc Docker CLI, Docker Desktop/Engine và tính năng được cài đặt hoặc cấp quyền. Nếu lệnh không có trên môi trường, dùng host tools, toolbox container hoặc Kubernetes debug workflow tương ứng.

Docker Debug không phải lý do để bỏ qua kiểm soát quyền. Phiên debug vẫn có thể truy cập dữ liệu nhạy cảm; hãy giới hạn người dùng, thời gian và hành động được phép.

## Kubernetes: ephemeral debug container

### Vì sao cần ephemeral container?

Pod có thể chạy image distroless không có shell. kubectl exec thất bại nếu executable được gọi không tồn tại trong container. Kubernetes hỗ trợ ephemeral containers để thêm một container hỗ trợ vào Pod đang chạy nhằm phục vụ debug.

Ví dụ:

    kubectl debug -it pod/api-7c9d \
      --image=busybox:1.36 \
      --target=api \
      -- sh

Hoặc dùng image có công cụ mạng:

    kubectl debug -it pod/api-7c9d \
      --image=nicolaka/netshoot \
      --target=api \
      -- sh

Ephemeral container chạy trong Pod nên chia sẻ network namespace của Pod. Vì vậy, nó có thể kiểm tra localhost và kết nối mạng của Pod. Tùy runtime và hỗ trợ target process namespace, --target có thể giúp debug container process namespace của container đích.

### Những gì ephemeral container nhìn thấy

Ephemeral container thường có thể:

- Dùng chung Pod IP và network namespace.
- Kết nối localhost tới listener của container khác trong cùng Pod.
- Dùng công cụ DNS, route và TCP từ Pod network.
- Quan sát process của target nếu runtime hỗ trợ target process namespace và quyền cho phép.
- Đọc các endpoint hoặc file mà chính container debug được mount/cấp quyền.

Nó không tự động chia sẻ toàn bộ root filesystem của container mục tiêu. Nếu cần đọc file trong rootfs của target, có thể cần truy cập qua /proc/<pid>/root khi process namespace được chia sẻ và quyền cho phép, hoặc dùng node-level debugging. Không giả định rằng mount của target tự xuất hiện trong ephemeral container.

### Kiểm tra ephemeral container

Xem Pod:

    kubectl get pod api-7c9d -o yaml

Ephemeral container được ghi trong:

    spec.ephemeralContainers

Trạng thái của chúng nằm trong status tương ứng. Sau khi debug, container ephemeral không được xóa riêng như một container thông thường; Pod thường được thay thế theo vòng đời workload khi cần loại bỏ dấu vết debug khỏi Pod spec.

Ephemeral container là công cụ điều tra có chủ đích. Việc thêm nó làm thay đổi Pod object và có thể bị admission policy hoặc RBAC từ chối. Cần ghi nhận lý do, image debug, người thực hiện và thời gian.

### Khi runtime không hỗ trợ target process namespace

Nếu --target không làm lộ process của container mục tiêu, vẫn có thể dùng ephemeral container để kiểm tra network của Pod và gọi các endpoint nội bộ. Để xem process hoặc filesystem sâu hơn, chuyển sang node debug hoặc công cụ observability phù hợp.

Không kết luận ứng dụng không chạy chỉ vì ps trong ephemeral container không hiển thị process đích. Kiểm tra runtime, PID namespace sharing và quyền truy cập trước.

## Kubernetes: debug node khi cần quan sát host

### Tạo node debug session

Khi cần kiểm tra runtime, filesystem node, CNI hoặc log hệ thống, có thể dùng:

    kubectl debug node/NODE_NAME -it \
      --image=ubuntu:24.04

Node debug Pod thường được tạo với quyền truy cập host namespace và mount filesystem host tại /host theo hành vi của kubectl debug node. Chi tiết phụ thuộc phiên bản Kubernetes, policy cluster và image debug.

Trong phiên debug, có thể kiểm tra filesystem host:

    ls /host
    chroot /host

Từ host root, kiểm tra runtime, kubelet, journal và các file log theo cấu hình node. Không chạy lệnh thay đổi host nếu chỉ cần quan sát.

### Quyền và rủi ro

Node debugging có thể có quyền rất rộng vì nó tiếp cận host namespace hoặc filesystem. Đây không phải bước đầu tiên cho lỗi ứng dụng thông thường.

Chỉ dùng khi:
- Có dấu hiệu lỗi ở node/runtime/CNI.
- Pod-level debug không đủ.
- Có quyền RBAC và phê duyệt phù hợp.
- Có thể giới hạn thời gian và ghi nhận thao tác.

Không để node debug Pod chạy lâu hơn cần thiết. Xóa debug Pod sau khi hoàn tất nếu policy và công cụ cho phép; kiểm tra Pod debug không còn tồn tại và không giữ credential hoặc file tạm nhạy cảm.

## Debug bằng CRI và containerd trên node

Trong Kubernetes, container runtime thường là containerd hoặc CRI-O. Khi cần điều tra trực tiếp trên node, công cụ CRI có thể cung cấp thông tin ngay cả khi image không có shell.

### crictl

Một số lệnh thường dùng:

    crictl ps -a
    crictl pods
    crictl inspect CONTAINER_ID
    crictl logs CONTAINER_ID
    crictl stats

crictl inspect có thể cung cấp metadata runtime như state, labels, image và thông tin process tùy runtime/version. crictl logs đọc log container theo CRI. crictl exec có thể chạy executable có sẵn trong container, nhưng không tạo shell nếu image không chứa shell.

Ví dụ:

    crictl exec CONTAINER_ID /app/api --version

Để dùng crictl trên node, cần cấu hình endpoint CRI phù hợp và quyền truy cập socket. Không chạy crictl từ máy bất kỳ rồi giả định nó tự tìm đúng node.

### containerd và ctr

containerd có thể được kiểm tra bằng:

    ctr containers list
    ctr tasks list
    ctr tasks info CONTAINER_ID

ctr là công cụ mức thấp và không phải giao diện thân thiện cho mọi thao tác Kubernetes. Namespace containerd có thể là k8s.io; nếu cần liệt kê resource Kubernetes, cần chọn namespace phù hợp:

    ctr -n k8s.io containers list
    ctr -n k8s.io tasks list

nerdctl có thể cung cấp giao diện gần Docker cho containerd, nhưng khả năng và cấu hình phụ thuộc môi trường.

Không dùng ctr để thay đổi task production trong lúc chỉ cần chẩn đoán. Ưu tiên lệnh inspect/read-only và công cụ CRI phù hợp.

## Đọc process và filesystem từ node Kubernetes

### Tìm container ID và PID

Bắt đầu từ Pod:

    kubectl get pod api-7c9d -o wide
    kubectl describe pod api-7c9d

Trên đúng node, dùng crictl ps để tìm container ID. Sau đó:

    crictl inspect CONTAINER_ID

Tìm PID host trong metadata runtime. Tên field và cấu trúc JSON có thể khác theo CRI implementation, vì vậy đọc output thực tế thay vì sao chép một JSONPath cố định từ môi trường khác.

Khi đã có host PID, có thể dùng các kỹ thuật procfs tương tự Docker:

    ps -fp PID
    cat /proc/PID/status
    cat /proc/PID/cgroup
    cat /proc/PID/mountinfo
    ls -la /proc/PID/root/

Đảm bảo PID còn tồn tại và vẫn thuộc đúng container. Container restart có thể tạo PID mới.

### Quan sát network namespace

    sudo nsenter -t PID -n -- ip addr
    sudo nsenter -t PID -n -- ip route
    sudo nsenter -t PID -n -- ss -lntp

Các lệnh dùng công cụ từ node nhưng chạy trong network namespace của process. Điều này hữu ích khi cần xác định listener, route hoặc interface mà Pod đang sử dụng.

Với Pod, các container chia sẻ network namespace. PID được chọn có thể là process thuộc bất kỳ container nào trong Pod; namespace mạng vẫn là Pod network namespace.

## Các kỹ thuật quan sát bổ sung

### Kiểm tra syscall bằng strace

Nếu cần biết process đang gọi syscall nào và syscall nào trả lỗi, strace có thể attach vào PID:

    sudo strace -p PID

Hoặc lọc nhóm syscall phù hợp trong một phiên debug được kiểm soát. Tuy nhiên, ptrace có thể bị chặn bởi Yama, seccomp, capability, user namespace hoặc LSM. Attach strace có thể làm process chậm hoặc thay đổi timing.

Chỉ dùng khi có căn cứ, được phép và có thể chấp nhận tác động. Không thêm SYS_PTRACE hoặc bật privileged vào production chỉ để thử ngẫu nhiên.

### Quan sát network bằng tcpdump

Nếu nghi ngờ DNS hoặc TCP packet bị drop, tcpdump trên host hoặc trong network namespace có thể giúp xác định gói tin đi/đến.

Ví dụ từ host:

    sudo nsenter -t PID -n -- tcpdump -ni any port 53

Công cụ cần quyền packet capture phù hợp, thường liên quan CAP_NET_RAW và một số quyền network. Capture có thể chứa dữ liệu nhạy cảm; giới hạn interface, filter, thời gian và nơi lưu file.

Nếu không có quyền hoặc policy không cho phép, dùng flow logs, CNI observability hoặc metrics của network plugin.

### eBPF và công cụ quan sát node

Trong môi trường hỗ trợ, eBPF tools có thể quan sát syscall, TCP connect, DNS, process lifecycle và latency mà không cần cài công cụ trong image ứng dụng. Các công cụ này thường cần quyền host đáng kể và phải tương thích kernel.

Ví dụ nhóm công cụ có thể gồm bpftrace, BCC hoặc agent observability dựa trên eBPF. Không cài hoặc chạy script eBPF không rõ nguồn trên production. Dùng bộ công cụ được tổ chức quản lý và theo dõi tác động tài nguyên.

### Metrics và logs tập trung

Nếu cần biết vấn đề bắt đầu từ lúc nào, CLI và debug session có thể không đủ. Dùng metrics/log backend để xem:
- CPU và memory theo thời gian.
- Restart count và OOM event.
- Request rate, error rate và latency.
- Log trước thời điểm crash.
- Node pressure, disk usage và network errors.
- Trace liên quan request bị lỗi.

Host/debug container trả lời câu hỏi chi tiết tại thời điểm điều tra; observability backend cung cấp lịch sử và phạm vi nhiều workload.

## Quy trình debug image không có shell

Thực hiện từ ít xâm lấn đến sâu hơn.

### Bước 1: Ghi nhận danh tính workload

Lưu:
- Image reference và digest.
- Container ID hoặc Pod UID.
- Node/host.
- Thời điểm bắt đầu, restart và kết thúc.
- Entrypoint, command và user.
- Network, mount và resource limits liên quan.

Điều này giúp tránh điều tra nhầm container cũ sau khi workload được recreate.

### Bước 2: Thu thập runtime state và logs

Docker:

    docker inspect api
    docker logs --timestamps --tail 200 api
    docker events --since 30m --filter container=api

Kubernetes:

    kubectl describe pod api-7c9d
    kubectl logs api-7c9d -c app --tail=200
    kubectl logs api-7c9d -c app --previous

Nếu container đã dừng, ưu tiên metadata và logs còn giữ. Không cố lấy PID khi State.Pid đã bằng 0.

### Bước 3: Xác định executable có thể gọi trực tiếp

Kiểm tra Entrypoint/Cmd và thử một subcommand đã biết nếu ứng dụng hỗ trợ. Không thử shell lặp lại nếu image đã xác nhận không có shell.

### Bước 4: Chọn phạm vi debug

- Cần DNS/TCP từ container: toolbox cùng network.
- Cần đúng network namespace: toolbox dùng network container hoặc nsenter -n.
- Cần process trên host: inspect PID, ps và procfs.
- Cần filesystem: /proc/PID/root hoặc Docker Debug.
- Cần Pod process/network: Kubernetes ephemeral container.
- Cần node/runtime/CNI: node debug hoặc crictl/ctr trên đúng node.

### Bước 5: Cấp quyền tối thiểu

Chỉ yêu cầu quyền cần cho câu hỏi cụ thể. Bắt đầu read-only, không mount Docker socket vào toolbox nếu không cần, không dùng --privileged theo mặc định và không thêm capability rộng chỉ để chạy một công cụ.

### Bước 6: Thu thập bằng chứng có timestamp

Ghi timestamp, PID, container ID, namespace ID, network, command và kết quả. Đồng bộ timezone giữa host, collector và backend để ghép timeline.

### Bước 7: Khôi phục và dọn phiên debug

Dừng toolbox, ephemeral container workflow hoặc node debug session theo quy trình. Thu hồi file tạm, capture và credential. Xác minh không còn debug container/Pod ngoài ý muốn.

### Bước 8: Sửa nguyên nhân trong build hoặc vận hành

Nếu cần công cụ chẩn đoán thường xuyên, cân nhắc:
- Health endpoint và metrics của ứng dụng.
- Structured logs ra stdout/stderr.
- Debug symbols hoặc symbol package được lưu riêng.
- Build artifact có provenance và SBOM.
- Runbook dùng host/debug toolbox.
- Một debug image riêng, được scan và quản lý version.

Không cần biến image production thành một hệ điều hành đầy đủ để có thể vận hành tốt.

## Những lỗi thường gặp khi debug image tối giản

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| docker exec ... sh báo executable not found | Image không chứa shell | Dùng executable có sẵn, Docker Debug, host tools hoặc toolbox |
| kubectl exec ... /bin/sh thất bại | Distroless image không có shell | Dùng ephemeral debug container hoặc node debug |
| docker top không hiển thị process mong đợi | Container đã dừng, PID namespace hoặc process thay đổi | Kiểm tra state, container ID và host PID |
| nsenter -n chạy được nhưng không thấy file config | Chỉ tham gia network namespace, không chia sẻ filesystem | Đọc qua /proc/PID/root hoặc dùng phương pháp mount phù hợp |
| Toolbox cùng network không thấy process target | Chỉ chia sẻ network namespace | Dùng PID namespace hoặc host procfs |
| Ephemeral container không thấy process target | Runtime không hỗ trợ target namespace hoặc quyền hạn chế | Kiểm tra runtime, --target, RBAC và dùng node debug khi cần |
| /proc/PID/root báo Permission denied | UID, user namespace, ptrace check hoặc LSM | Kiểm tra policy và quyền được cấp |
| Host không thấy PID container | Container chạy trong VM hoặc đang dừng | Dùng runtime CLI/Debug của nền tảng hoặc đúng node |
| crictl không kết nối runtime | Sai CRI endpoint hoặc thiếu quyền socket | Kiểm tra node/runtime endpoint được quản trị |
| strace không attach được | ptrace bị chặn hoặc thiếu quyền | Kiểm tra security policy; không bật privileged tùy tiện |
| tcpdump không capture được | Thiếu quyền packet capture hoặc sai namespace/interface | Kiểm tra capability, interface và policy |
| Debug session làm ứng dụng chậm | Tracing/capture quá nặng hoặc chia sẻ tài nguyên | Giảm phạm vi, thời lượng và sampling |

## Bài thực hành: debug một container không có shell

Mục tiêu là dùng runtime metadata và toolbox để điều tra một container tối giản mà không thay đổi image của ứng dụng.

### Bước 1: Tạo workload lab

Dùng image ứng dụng tối giản do tổ chức cung cấp hoặc một image distroless trong môi trường lab. Ghi lại image digest và command.

Không lấy image production rồi sửa trực tiếp để làm lab.

### Bước 2: Xác nhận shell không có

Thử có chủ đích một lần:

    docker exec api sh

Ghi nhận lỗi executable not found. Sau đó không lặp lại lệnh này.

### Bước 3: Đọc runtime metadata

    docker inspect api
    docker logs --tail 100 api
    docker top api
    docker stats --no-stream api

Ghi lại state, PID host, image, command, user và resource usage.

### Bước 4: Dùng toolbox trên cùng network

    docker run --rm -it \
      --network container:api \
      nicolaka/netshoot \
      sh

Kiểm tra:

    ip addr
    ip route
    ss -lntp
    cat /etc/resolv.conf
    nc -vz 127.0.0.1 8080

Xác định listener và network namespace. Nếu cần thử kết nối tới service khác, dùng hostname/port mà ứng dụng thực sự sử dụng.

### Bước 5: Quan sát từ host

Lấy PID:

    docker inspect --format '{{.State.Pid}}' api

Thay PID thực tế vào:

    ps -fp PID
    cat /proc/PID/status
    cat /proc/PID/cgroup
    cat /proc/PID/mountinfo
    ls -la /proc/PID/root/

Ghi lại NSpid và namespace ID. Không sửa file trong rootfs.

### Bước 6: Dùng Docker Debug nếu môi trường có hỗ trợ

    docker debug api

Quan sát filesystem và môi trường theo khả năng Docker Debug cung cấp. So sánh với kết quả từ inspect và procfs. Nếu lệnh không có, tiếp tục dùng toolbox và host tools; không thay image gốc chỉ để thêm shell.

### Bước 7: Dọn phiên lab

Dừng và xóa toolbox khi hoàn tất. Giữ lại ghi chú và bằng chứng cần thiết, nhưng không lưu credential hoặc dữ liệu nhạy cảm trong thư mục lab.

## Ghi nhớ

Image distroless, scratch hoặc minimal có thể không chứa shell và công cụ quản trị. Lỗi docker exec ... sh hoặc kubectl exec ... /bin/sh chỉ cho biết executable không tồn tại. Hãy bắt đầu bằng runtime inspect, logs, events, stats và process listing; nếu ứng dụng có executable hỗ trợ, có thể gọi trực tiếp mà không cần shell.

Host Linux có thể quan sát container qua host PID, /proc/PID/status, /proc/PID/root, mountinfo, cgroup và namespace links. nsenter cho phép dùng công cụ host trong network namespace của container mà không cần công cụ bên trong image. Cần hiểu PID mapping, procfs, user namespace, LSM và quyền truy cập; không enter mọi namespace hoặc dùng privileged theo thói quen.

Toolbox container có thể chạy trên cùng network hoặc chia sẻ PID/network namespace khi cần. Docker Debug có thể cung cấp môi trường hỗ trợ nếu phiên bản và nền tảng có tính năng này. Trong Kubernetes, ephemeral debug container giúp kiểm tra Pod network và có thể quan sát process khi runtime hỗ trợ target namespace; node debug dành cho điều tra node/runtime sâu hơn. Chọn cách ít xâm lấn nhất, ghi lại bằng chứng và dọn phiên debug sau khi hoàn tất.

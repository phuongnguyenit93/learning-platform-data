# Lộ trình học và kiến thức Linux, mạng, Docker cần chuẩn bị

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY — Bảo mật container trong DevSecOps.
>
> **Mục tiêu của bài:** xác định kiến thức nền cần có, thiết lập môi trường thực hành và xây dựng lộ trình học từ Linux, mạng, Docker đến bảo mật image, chuỗi cung ứng phần mềm, Kubernetes và giám sát runtime.

## 1. Vì sao phải chuẩn bị nền tảng trước khi học bảo mật container?

Container đóng gói ứng dụng và các phụ thuộc thành một đơn vị có thể triển khai nhất quán. Tuy nhiên, container **dùng chung kernel của máy chủ**, phụ thuộc vào cấu hình runtime, quyền hệ điều hành, mạng, image và các dịch vụ phân phối. Vì vậy, để hiểu một lỗ hổng container có thể bị khai thác thế nào, người học cần biết:

- Một tiến trình Linux được chạy bằng **UID/GID, quyền file, capabilities** và chính sách kernel nào.
- **Namespaces** cô lập những gì; **cgroups** giới hạn những tài nguyên nào; các cơ chế đó **không tự động loại bỏ mọi khả năng tấn công** ra host.
- Gói tin đi từ client đến tiến trình trong container qua **IP, port, DNS, bridge, NAT, routing** như thế nào.
- Một **Dockerfile** sinh ra image gồm nhiều layer ra sao; image được gắn tag, lưu trong registry và triển khai thành container thế nào.
- Vì sao các lớp bảo vệ như **quét lỗ hổng, SBOM, kiểm soát registry, xác minh image, chính sách Pod, giới hạn quyền Linux, bảo vệ secrets, giám sát runtime** phải phối hợp với nhau.

Bài này cung cấp bản đồ kiến thức và các thí nghiệm đầu vào. Các chủ đề như cấu hình seccomp chi tiết, xử lý CVE, ký image hay ứng phó sự cố sẽ được học sâu ở các bài chuyên đề tiếp theo.

### 1.1. Kết quả học tập mong đợi

Sau bài này, người học có thể:

1. Giải thích được sự khác biệt giữa **image, container, runtime, kernel host và registry**.
2. Nhận diện các ranh giới cô lập **process, user, filesystem, network** cùng những giới hạn của chúng.
3. Kiểm tra một tiến trình/container đang chạy với **user, capability, filesystem và tài nguyên** nào.
4. Theo dõi một luồng truy cập mạng qua **DNS → IP → port → container** và nêu các rủi ro khi publish cổng.
5. Đọc được Dockerfile, lệnh `docker run` và cấu hình `securityContext` của một Pod ở mức cơ bản.
6. Tự lập kế hoạch học có **thực hành, bằng chứng kiểm chứng và tiêu chí hoàn thành** cho từng giai đoạn.

## 2. Mô hình tư duy: container nằm trong hệ thống lớn hơn

Hình dung hai luồng cần bảo vệ song song:

- **Chuỗi cung ứng:** mã nguồn → dependency → Dockerfile/build → image → registry → image được triển khai.
- **Môi trường chạy:** orchestration → container runtime → tiến trình → kernel host → mạng, lưu trữ và dịch vụ xung quanh.

```mermaid
flowchart LR
    A["Mã nguồn và dependency"] --> B["Dockerfile / build"]
    B --> C["Image và SBOM"]
    C --> D["Registry"]
    D --> E["Triển khai / admission"]
    E --> F["Container và tiến trình"]
    F --> G["Kernel host"]
    F --> H["Mạng / secrets / dữ liệu"]
    I["Quét, ký, chính sách"] -.-> B
    I -.-> C
    I -.-> D
    I -.-> E
    J["Log, cảnh báo, ứng phó"] -.-> F
    J -.-> G
```

Ví dụ: image chứa thư viện có CVE là một rủi ro của **artifact**; container chạy với `--privileged` và gắn socket Docker của host là rủi ro của **cấu hình runtime**; service mở cổng quản trị ra Internet là rủi ro của **mạng**. Quét image có thể phát hiện nhóm đầu tiên nhưng không thay thế được việc kiểm tra hai nhóm còn lại.

### 2.1. Phân biệt những khái niệm dễ nhầm

| Khái niệm | Bản chất | Câu hỏi bảo mật cần đặt ra |
|---|---|---|
| Image | Artifact bất biến theo digest, gồm filesystem layers và metadata | Thành phần nào có CVE? Image đến từ đâu, ai đã xây dựng? |
| Tag | Tên tham chiếu có thể trỏ sang image khác | Việc triển khai có kiểm soát thay đổi tag hay không? |
| Digest | Mã băm định danh nội dung image/manifest | Workload có chạy đúng nội dung đã được xét duyệt không? |
| Container | Một instance chạy từ image, kèm thiết lập runtime | User, mounts, capabilities, network và giới hạn tài nguyên là gì? |
| Runtime/engine | Phần mềm quản lý và khởi chạy container | API/socket điều khiển runtime được bảo vệ như thế nào? |
| Host/kernel | Hệ điều hành và kernel cung cấp cơ chế cách ly | Kernel có được vá? Quyền vượt ranh giới cô lập có bị hạn chế? |
| Registry | Hệ thống lưu trữ, phân phối image | Ai được push/pull/delete? Có kiểm tra và bảo vệ tính toàn vẹn không? |
| Orchestrator | Ví dụ Kubernetes, điều phối workload và policy | Ai được tạo Pod đặc quyền? Chính sách admission và RBAC ra sao? |

**Nguyên tắc quan trọng:** Bảo mật container là *phòng thủ nhiều lớp*. Một Dockerfile tốt không bù được việc triển khai quá nhiều quyền; một cluster có NetworkPolicy không tự sửa được lỗ hổng trong image.

## 3. Ma trận kiến thức đầu vào

Không cần thành thạo toàn bộ hệ sinh thái DevOps mới bắt đầu. Hãy ưu tiên khả năng **đọc trạng thái, giải thích nguyên nhân, tái hiện tình huống và kiểm chứng kết quả**.

| Mảng kiến thức | Mức tối thiểu cần nắm | Dấu hiệu đã sẵn sàng |
|---|---|---|
| Dòng lệnh Linux | `pwd`, `ls`, `cat`, `grep`, `find`, `ps`, `id`, `stat`, pipe và redirect | Tìm được tiến trình đang chạy và xác định user sở hữu file |
| Tài khoản, filesystem | UID/GID, root, quyền `rwx`, permission bits, mount | Giải thích được vì sao một user đọc/ghi file thành công hoặc thất bại |
| Tiến trình và kernel | PID/PPID, signal, `/proc`, namespace, cgroup, capability | Phân biệt cô lập namespace với giới hạn tài nguyên |
| Mạng căn bản | IPv4, subnet, gateway, DNS, TCP/UDP, port, HTTP/TLS | Lần theo được request từ client đến cổng dịch vụ |
| Mạng Linux | Network interface, routing, veth/bridge, NAT, firewall | Hiểu tác động của bind `127.0.0.1` và `0.0.0.0` |
| Docker | Image, tag/digest, Dockerfile, build, run, exec, logs, networks, volumes | Đọc Dockerfile và nêu được các quyền container có khi chạy |
| Quản lý phụ thuộc | Package manager, version, lockfile, cập nhật bản vá | Giải thích vì sao cập nhật base image có thể xử lý CVE |
| Git/CI căn bản | Commit, pull request, build job, artifact, secret CI | Chỉ ra điểm phù hợp để quét hoặc kiểm tra image trước khi phát hành |
| Kubernetes nhập môn | Pod, Deployment, Service, Namespace, ServiceAccount, RBAC | Xác định được nơi đặt `securityContext` và nguồn quyền của workload |

Nếu thiếu nền tảng ở một hàng, hãy thực hành bài tập tương ứng bên dưới trước khi chuyển sang cơ chế bảo mật nâng cao.

## 4. Nền tảng Linux: hiểu quyền của tiến trình

### 4.1. User, group và quyền trên filesystem

Linux gán cho tiến trình một **effective UID/GID** để quyết định những hành động được phép thực hiện. Quyền của file thường được chia theo **owner, group, others**, mỗi nhóm có thể có quyền **read (r), write (w), execute (x)**.

Ví dụ:

- `-rw-r--r--` tương đương `0644`: owner được đọc/ghi; group và others chỉ được đọc.
- `drwxr-xr-x` tương đương `0755`: owner được truy cập/ghi nội dung thư mục; các nhóm khác được truy cập và liệt kê khi có quyền tương ứng.
- Quyền `x` đối với **thư mục** cho phép đi qua/truy cập đường dẫn; nó có ý nghĩa khác quyền thực thi file.
- UID `0` thường là **root**. Trong container mặc định, root có nhiều quyền hơn user thường, nhưng mức quyền thực tế còn bị ràng buộc bởi capability, namespace và chính sách kernel.

Lệnh quan sát trên **máy Linux thử nghiệm**:

```bash
id
whoami
stat -c '%U:%G %a %n' /etc/passwd
ls -ld /tmp /etc /var
ps -eo pid,ppid,user,comm | head
```

**Cần hiểu trước khi học bảo mật:** `USER` trong Dockerfile hoặc `--user` khi chạy container giảm quyền của tiến trình ứng dụng; tuy nhiên **user không phải root** không đồng nghĩa container đã an toàn hoàn toàn. Các mount nhạy cảm, quyền kernel và cấu hình runtime vẫn có thể tạo đường tấn công. Ngược lại, UID 0 trong **user namespace** có thể được ánh xạ sang UID không đặc quyền ở host; cần kiểm tra chế độ runtime thay vì suy luận chỉ từ tên user.

Tránh giải quyết lỗi quyền bằng `chmod 777`. Hãy xác định đúng file, owner, group và yêu cầu truy cập tối thiểu.

### 4.2. Process, PID 1 và `/proc`

Một container thường chạy ứng dụng như một nhóm tiến trình Linux. Tiến trình có PID, parent PID, danh tính, file descriptors, environment, namespace và các giới hạn tài nguyên. Kernel trình bày nhiều thông tin qua `/proc`.

```bash
ps -eo pid,ppid,user,stat,comm | head
cat /proc/self/status | grep -E '^(Name|Uid|Gid|CapEff|NoNewPrivs):'
readlink /proc/self/ns/pid
readlink /proc/self/ns/net
```

Trong PID namespace, tiến trình đầu tiên có thể thấy mình là **PID 1**, dù PID trên host khác. PID 1 cần xử lý signal và thu hồi tiến trình con thích hợp; nếu không, workload có thể khó dừng hoặc để lại zombie process. Khi cần, dùng init nhỏ phù hợp (ví dụ tùy chọn `--init` của Docker) và hiểu lifecycle ứng dụng.

Về bảo mật, kiểm tra process giúp trả lời: **thực sự đang chạy chương trình gì, dưới user nào, với quyền nào**, thay vì chỉ tin vào nội dung Dockerfile.

### 4.3. Namespaces: cô lập góc nhìn, không tạo máy ảo riêng

Namespace giới hạn những tài nguyên mà một nhóm tiến trình **nhìn thấy hoặc quản lý**.

| Namespace | Cô lập chủ yếu | Ví dụ rủi ro khi phá bỏ ranh giới |
|---|---|---|
| PID | Không gian PID và cây tiến trình | Dùng chung PID namespace với host làm lộ thêm tiến trình |
| Mount | Cây mount filesystem | Gắn đường dẫn nhạy cảm của host vào container |
| Network | Interfaces, route, network stack, socket | `--network host` làm container dùng network namespace của host trên Linux |
| UTS | Hostname, domain name | Rò rỉ hoặc gây nhầm lẫn định danh môi trường |
| IPC | Một số cơ chế giao tiếp tiến trình | Chia sẻ IPC làm tăng bề mặt tương tác |
| User | Ánh xạ UID/GID và một số khả năng đặc quyền | Không có user namespace hoặc ánh xạ sai khiến quyền trên host đáng lo hơn |
| Cgroup | Góc nhìn về cgroup hierarchy | Nhầm quyền quan sát cgroup với quyền giới hạn tài nguyên |

Trên Linux có thể dùng `lsns` hoặc so sánh các symlink trong `/proc/<pid>/ns/`. Việc hai tiến trình có cùng identifier namespace cho thấy chúng chia sẻ namespace đó. Lệnh và kết quả có thể khác trên Docker Desktop/WSL2 vì Docker engine chạy trong một môi trường Linux riêng.

**Phân biệt:** namespace bảo vệ **góc nhìn và phạm vi tương tác**; nó không tự kiểm soát mọi system call hay mọi hành động nguy hiểm. Những lớp như capabilities, seccomp, AppArmor/SELinux, permission và chính sách orchestrator bổ sung cho namespace.

### 4.4. Capabilities, seccomp và Linux Security Modules

Quyền root truyền thống được chia thành các **Linux capabilities**. Chúng cho phép cấp hoặc thu hồi một số nhóm quyền có đặc thù kernel.

| Cơ chế | Tác dụng | Điểm cần nhớ |
|---|---|---|
| Capabilities | Chia quyền đặc biệt thành các năng lực riêng | `CAP_NET_ADMIN` có thể cấu hình mạng; `CAP_SYS_ADMIN` rất rộng và nhạy cảm |
| `--cap-drop` / `--cap-add` | Giảm hoặc bổ sung capability được phép | Bắt đầu với `ALL` bị thu hồi, chỉ bổ sung quyền ứng dụng thực sự cần |
| `no-new-privileges` | Ngăn tiến trình thu thêm đặc quyền qua `execve` trong các trường hợp như setuid/file capabilities | Không tự thu hồi đặc quyền tiến trình **đang** có |
| seccomp | Lọc các system calls mà tiến trình được phép gọi | Profile mặc định/tùy chỉnh tùy runtime; không thay thế permission |
| AppArmor / SELinux | Áp dụng chính sách kiểm soát truy cập bắt buộc (MAC) | Hiệu lực phụ thuộc kernel, host policy và runtime configuration |
| User namespace / rootless engine | Giảm khả năng ánh xạ đặc quyền trong container sang host | Không đồng nghĩa ứng dụng miễn nhiễm với CVE hay cấu hình mạng sai |

Đọc `CapEff` trong `/proc/<pid>/status` để xem bitmask capability hiệu lực. Nếu cần giải mã, dùng công cụ như `capsh --decode` khi có sẵn. Tránh học bằng cách cấp `--privileged`: chế độ đó nới lỏng nhiều ranh giới quan trọng và che mất nguyên nhân thực sự của lỗi quyền.

### 4.5. Cgroups, tài nguyên và filesystem

**Control groups (cgroups)** theo dõi/giới hạn tài nguyên như CPU, memory, số lượng process (pids). Giới hạn tài nguyên giúp giảm rủi ro workload chiếm dụng hệ thống và hạn chế tác động của một số lỗi hoặc hành vi tấn công.

Ví dụ Docker:

```bash
docker run --rm --memory 128m --cpus 0.5 --pids-limit 64 busybox:1.36 sh -c 'id; echo container-ready'
```

Ba giới hạn trên **không giới hạn quyền truy cập host** và không thay thế cơ chế chống tấn công leo thang đặc quyền. Chúng cũng không bảo đảm chống mọi kiểu DoS; cần giám sát tài nguyên và điều chỉnh phù hợp workload.

Phân biệt rõ ba vùng dữ liệu:

- **Image layer:** xuất hiện trong artifact và có thể còn được phân phối dù file đã bị xóa ở layer sau.
- **Writable container layer:** thay đổi tạm thời của instance; không nên coi là nơi lưu dữ liệu bền vững.
- **Mount/volume/bind mount:** đưa dữ liệu khác vào container; **bind mount** có thể mở rộng quyền truy cập sang host và cần xem kỹ quyền đọc/ghi.

Đặc biệt, mount `/var/run/docker.sock` vào container thường trao khả năng điều khiển Docker daemon, và trong thiết lập Docker daemon đặc quyền phổ biến có thể dẫn tới quyền rất cao trên host. Không xem việc mount socket là cách xử lý thông thường cho thiếu chức năng.

## 5. Nền tảng mạng: hiểu luồng truy cập và điểm phơi lộ

### 5.1. Các khái niệm bắt buộc

Một request HTTP thông thường đi qua: **tên miền → phân giải DNS → IP đích → chọn route → kết nối TCP → TLS (nếu HTTPS) → HTTP request/response**. Khi phân tích phơi lộ của container, cần trả lời:

1. **IP nào** có thể tiếp cận ứng dụng, ở IPv4 hoặc IPv6?
2. Ứng dụng **listen trên địa chỉ và port nào**?
3. Port đã được **publish** ra host hay chỉ lắng nghe trong mạng nội bộ container?
4. Firewall, NAT, reverse proxy, cloud security group hoặc **NetworkPolicy** nào có hiệu lực?
5. Lưu lượng **ingress** và **egress** đi đâu, có cần thiết cho chức năng nghiệp vụ không?

| Khái niệm | Ví dụ | Ý nghĩa bảo mật |
|---|---|---|
| Loopback | `127.0.0.1` | Truy cập trong cùng network namespace; không đại diện cho mọi interface |
| All interfaces | `0.0.0.0` | Lắng nghe trên tất cả địa chỉ IPv4 phù hợp trong namespace đó |
| TCP/UDP port | `443/tcp`, `53/udp` | Phân biệt dịch vụ, giao thức và đường đi mạng |
| DNS | `api.internal` → IP | DNS giả mạo hoặc cấu hình sai có thể đổi đích kết nối |
| TLS | HTTPS, certificate validation | Xác thực endpoint và bảo vệ dữ liệu trên đường truyền |
| Bridge/veth | Mạng Docker bridge | Kết nối container với mạng ảo và host |
| NAT/port publish | `-p 8080:80` | Chuyển traffic từ host port sang container port |
| Routing/firewall | Routes, nftables/iptables, cloud ACL | Quyết định packet có đi đến được workload hay không |

Lệnh thăm dò trên Linux:

```bash
ip addr
ip route
ss -lntup
getent hosts example.com
curl -I https://example.com
```

`ss -lntup` giúp xem socket đang listen, nhưng thông tin tiến trình có thể cần quyền phù hợp. Khi đọc kết quả, phân biệt **socket bind** với **dịch vụ được phép truy cập từ bên ngoài**; còn nhiều lớp firewall và routing ảnh hưởng.

### 5.2. Docker network và ý nghĩa của publish port

Docker thường cung cấp mạng **bridge** trên host Linux. Container có network namespace riêng, kết nối qua virtual Ethernet, bridge và các cơ chế chuyển tiếp/NAT do engine thiết lập. Mạng Docker do người dùng tạo thường cung cấp cơ chế phân giải tên giữa các container trong cùng mạng.

```bash
docker network ls
docker network inspect bridge
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

Ví dụ phân biệt:

- `-p 8080:80` thường publish port 80 của container qua port 8080 trên **mọi interface host** theo thiết lập mặc định; mức tiếp cận thực tế còn phụ thuộc firewall và cấu hình môi trường.
- `-p 127.0.0.1:8080:80` yêu cầu bind cổng trên IPv4 loopback của host; thường phù hợp hơn cho phòng lab tại máy cá nhân. Cần kiểm tra hành vi của phiên bản engine và môi trường mạng đang dùng.
- `EXPOSE 80` trong Dockerfile chủ yếu là **metadata**, không tự publish cổng ra host.
- `--network host` trên Linux chia sẻ network namespace của host, làm mất lớp cô lập mạng thông thường của container.

**Không suy ra "không publish port" là workload đã được cô lập hoàn toàn:** các container trong cùng mạng vẫn có thể kết nối tùy cấu hình, và ứng dụng có thể phát sinh kết nối **egress**.

### 5.3. Lộ trình từ Docker network sang Kubernetes

Kubernetes đưa thêm các đối tượng:

- **Pod:** đơn vị triển khai, các container trong Pod thường chia sẻ network namespace và localhost.
- **Service:** endpoint ổn định để truy cập các Pod, ví dụ `ClusterIP`; không đồng nghĩa ứng dụng được cấp quyền bảo mật.
- **Ingress/Gateway:** điểm điều hướng HTTP(S) hoặc các loại lưu lượng khác từ bên ngoài.
- **NetworkPolicy:** chính sách cho phép traffic ingress/egress theo selector và cổng; phải có **CNI hỗ trợ thực thi NetworkPolicy** mới có tác dụng tương ứng.
- **DNS trong cluster:** giúp tìm dịch vụ theo tên; cần theo dõi được Pod gửi lưu lượng đi đâu.

Một sai lầm phổ biến là tạo NetworkPolicy YAML rồi mặc định tin rằng traffic đã bị chặn. Luôn **kiểm tra CNI, phạm vi policy, hướng ingress/egress và kết quả kết nối thực tế**. Với các Pod không được một policy chọn, hành vi mặc định phụ thuộc vào mô hình NetworkPolicy; việc khai báo policy cô lập cần thiết kế có chủ đích.

## 6. Kiến thức Docker cần có trước khi bảo mật image

### 6.1. Vòng đời của image và container

```text
Dockerfile ──build──> image ──tag/push──> registry
                         │                     │
                         │                  pull theo tag/digest
                         └─────run─────────────┴──> container
                                                     ├── process
                                                     ├── namespace / cgroup
                                                     ├── network
                                                     └── mounts / secrets
```

**Image** là artifact có thể phân phối; **container** là instance chạy từ image với tham số runtime. Khi sửa Dockerfile, phải **build lại** thì mới sinh image mới. Khi registry thay đổi nội dung đằng sau tag, container đang chạy không tự nhiên trở thành image mới.

Lệnh đọc trạng thái cần thành thạo:

```bash
docker version
docker info
docker images
docker ps -a
docker image inspect busybox:1.36
docker history busybox:1.36
docker network ls
docker volume ls
```

`docker history` và metadata image có thể làm lộ câu lệnh build, environment hoặc thông tin đã được nhúng trước đó. Vì vậy không đưa token/mật khẩu vào `ARG`, `ENV`, `RUN` hay file được `COPY` vào image; dùng cơ chế secret của build/runtime phù hợp.

### 6.2. Năm điểm phải biết khi đọc Dockerfile

| Thành phần | Kiến thức cần hiểu | Tư duy bảo mật |
|---|---|---|
| `FROM` | Base image, OS/library, tag và digest | Ưu tiên nguồn tin cậy, cập nhật bản vá; pin digest khi cần tái lập/xác minh |
| `RUN` | Lệnh tạo layer và cài package | Giảm package, dọn artifact trung gian, không ghi secret vào layer |
| `COPY` / `ADD` | Đưa nội dung từ build context vào image | Dùng `.dockerignore`, tránh sao chép `.env`, private key, tài liệu nhạy cảm |
| `USER` | UID/GID mặc định của tiến trình | Dùng non-root khi ứng dụng hỗ trợ |
| `ENTRYPOINT` / `CMD` | Lệnh khởi động | Xác định tiến trình thực, xử lý signal và tránh shell wrapper không cần thiết |

Ví dụ định hướng về user không đặc quyền:

```dockerfile
FROM alpine:3.22

RUN addgroup -S app && adduser -S -G app app
WORKDIR /app
COPY --chown=app:app app.sh /app/app.sh
USER app:app

ENTRYPOINT ["/bin/sh", "/app/app.sh"]
```

Giả định `app.sh` là script đã được kiểm tra và không cần ghi vào thư mục chỉ đọc. Đoạn này chỉ minh họa cách tách user ứng dụng khỏi root; một Dockerfile production còn cần xem **digest base image, kiểm soát phiên bản, cập nhật CVE, SBOM, secrets, build provenance và cơ chế ghi dữ liệu**. Multi-stage build hữu ích khi có thể loại bỏ compiler, package manager hoặc công cụ build khỏi image chạy thực tế.

**Tag và digest:** tag như `service:1.2` có thể thay đổi đích; digest như `image@sha256:<digest-thực-tế>` dùng để chọn đúng nội dung đã xác định. Pin digest cải thiện tính tái lập nhưng **không tự bảo đảm image không có lỗ hổng**; vẫn phải có quy trình thay digest khi cập nhật bảo mật.

### 6.3. Docker engine cũng là một bề mặt tấn công

Cần phân biệt ba việc thường bị gọi chung là "không dùng root":

1. **Tiến trình ứng dụng chạy non-root trong container:** đặt bằng `USER` hoặc `--user`.
2. **User namespaces / userns-remap:** ánh xạ UID/GID trong container sang UID/GID khác trên host.
3. **Rootless Docker engine:** daemon và các container được điều hành bởi user không đặc quyền theo mô hình rootless.

Ba cơ chế có phạm vi khác nhau, không thay thế hoàn toàn cho nhau. Trên host chạy Docker daemon đặc quyền, thành viên nhóm `docker` hoặc người có quyền truy cập socket điều khiển daemon thường có khả năng thực hiện hành động tương đương đặc quyền rất cao; phải coi đây là một quyền quản trị nhạy cảm.

### 6.4. Từ build đến registry: các khái niệm sẽ gặp lại

- **Dependency/SBOM:** biết thành phần nào có trong image, gồm package hệ điều hành và thư viện ứng dụng; SBOM là bản kê, **không phải** kết luận image an toàn.
- **Vulnerability scan:** đối chiếu thành phần với dữ liệu CVE/advisory. Kết quả cần xem phiên bản, mức độ ảnh hưởng, khả năng khai thác, bề mặt exposed và cách khắc phục; không chỉ đếm CVE.
- **Artifact identity:** dùng digest, chữ ký và provenance/attestation theo chính sách để biết nguồn gốc artifact.
- **Registry security:** TLS, xác thực, phân quyền push/pull/delete, bảo vệ tài khoản CI, audit, retention và kiểm soát tag.
- **Deployment policy:** chỉ cho phép image đáp ứng yêu cầu nguồn gốc, độ tin cậy và cấu hình runtime.

Quy trình tư duy mẫu: **biết mình đang build cái gì → kiểm tra nội dung → xác minh đúng artifact → triển khai với quyền tối thiểu → giám sát hành vi khi chạy**.

## 7. Khái niệm Kubernetes cần chuẩn bị

Để học chính sách Pod và bảo vệ workload trong phần sau, cần đủ khả năng đọc YAML và hiểu mỗi lớp kiểm soát:

| Đối tượng/cơ chế | Cần nhận diện | Sai lầm nên tránh |
|---|---|---|
| Namespace Kubernetes | Phạm vi logic để tổ chức object | Namespace **không phải** ranh giới cô lập mạnh tương đương VM |
| ServiceAccount | Danh tính của workload khi gọi Kubernetes API | Không cấp token/API permissions nếu ứng dụng không cần |
| RBAC | Quyền thao tác tài nguyên API | Không cấp quyền quá rộng như quản lý mọi Secret/Pod |
| Pod `securityContext` | Thiết lập user, seccomp ở mức Pod | Không nhầm cấu hình user với giới hạn network |
| Container `securityContext` | Capabilities, privilege escalation, filesystem | Không để `privileged` hoặc host mounts mặc định |
| Pod Security Standards/Admission | Profile Privileged, Baseline, Restricted và cơ chế thực thi | Không nhầm policy đã khai báo với policy đang được enforce |
| NetworkPolicy | Kiểm soát traffic Pod ở mức mạng | Không quên kiểm tra hỗ trợ CNI và chiều egress |
| Requests/limits | Tài nguyên Pod/container | Không dùng giới hạn tài nguyên thay cho permission |

Ví dụ **minh họa** cấu hình phòng thủ ở mức Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: prep-security
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "id; sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

Đoạn YAML chỉ nhằm giúp người học **đọc đúng vị trí của các trường**. Khi triển khai thực tế cần chọn image phù hợp, pin digest nếu policy yêu cầu, kiểm tra file tạm/volume, bổ sung chính sách mạng, danh tính, secrets và logging. Cấu hình bảo mật cần được kiểm tra trên cluster thực vì runtime, kernel và admission policy có thể khác nhau.

## 8. Chuẩn bị môi trường học và cách kiểm chứng

### 8.1. Môi trường đề xuất

Một máy lab có **Linux** là thuận tiện nhất vì có thể quan sát trực tiếp kernel namespaces, cgroups và mạng. Trên Windows, có thể dùng **WSL2 kết hợp Docker Desktop** hoặc máy ảo Linux; cần nhớ Docker engine thường chạy bên trong môi trường Linux của WSL2/VM, nên kết quả host/network không luôn giống máy Linux vật lý.

| Thành phần | Mức chuẩn bị | Vai trò |
|---|---|---|
| Linux terminal (hoặc WSL2/VM) | Bắt buộc | Kiểm tra process, permission, networking |
| Docker Engine/CLI hoặc Docker Desktop | Bắt buộc | Build, run, inspect image/container |
| Editor + Git | Nên có | Đọc Dockerfile, YAML, theo dõi thay đổi |
| `curl`, `ip`, `ss`, `grep`, `stat` | Nên có | Chẩn đoán HTTP, socket, route, file |
| `kubectl` + cluster lab (kind/minikube) | Sau phần Docker | Thực hành Pod, policy, RBAC, network |
| Trivy/Grype, Syft, Cosign hoặc công cụ tương đương | Ở giai đoạn tương ứng | Scan, SBOM, xác minh artifact |

Chuẩn bị môi trường đủ tài nguyên cho image và cluster thử nghiệm; không cần cluster production để học. Đọc phiên bản và hướng dẫn tương thích của từng công cụ trước khi cài, vì cú pháp/cơ chế mặc định có thể thay đổi theo phiên bản.

### 8.2. Kiểm tra công cụ ở mức tối thiểu

Các lệnh dưới đây dùng **Bash trong Linux/WSL2**. Trên PowerShell, cách nối nhiều dòng và shell quoting khác Bash.

```bash
docker version
docker info
docker run --rm hello-world
docker ps
docker network ls
```

Ở giai đoạn Kubernetes có thể bổ sung:

```bash
kubectl version --client
kubectl cluster-info
kubectl get nodes
```

Lệnh liên quan cluster chỉ có kết quả nếu đã cấu hình kết nối tới một cluster lab. Đối với Docker, nếu lệnh báo không kết nối được daemon, cần kiểm tra engine đang chạy, Docker context và quyền truy cập socket; **không tự ý cấp quyền root rộng hoặc sửa socket thành world-writable**.

### 8.3. Quy tắc thực hành an toàn

- Thử nghiệm trên **máy cá nhân, VM hoặc cluster lab**, không trên workload production.
- Chỉ dùng **dữ liệu giả, token giả và tài khoản thử nghiệm**; không chép secrets thật vào Dockerfile, shell history, ảnh chụp màn hình hoặc repository.
- Với service thử nghiệm cần publish cổng, ưu tiên bind `127.0.0.1` và xác minh cổng thực tế trước khi mở rộng.
- Không thực hiện lab với `--privileged`, host PID/network hoặc mount Docker socket nếu bài không yêu cầu và chưa hiểu tác động.
- Chủ động dừng container và xóa tài nguyên của bài lab; kiểm tra biến động tài nguyên và log khi thử nghiệm.
- Ghi lại **lệnh → kết quả quan sát → giải thích**; một cấu hình chỉ có giá trị khi được kiểm chứng.

## 9. Lộ trình học đề xuất theo năng lực

Thời lượng chỉ là **ước tính cho người đã biết cơ bản về dòng lệnh**, có thể tăng nếu mới làm quen Linux/mạng. Mỗi chặng cần một bằng chứng thực hành cụ thể.

| Chặng | Trọng tâm | Thời lượng tham khảo | Sản phẩm/tiêu chí qua chặng |
|---|---|---|---|
| **0. Khảo sát đầu vào** | Linux CLI, IP/port, Git, image/container | 2–4 giờ | Chạy được container, giải thích image khác process |
| **1. Ranh giới Linux** | UID/GID, permissions, PID, namespaces, cgroups | 4–6 giờ | Chỉ ra khác biệt giữa cô lập và giới hạn tài nguyên |
| **2. Quyền và kernel policy** | Capabilities, `no-new-privileges`, seccomp, AppArmor/SELinux | 4–6 giờ | So sánh quyền process trước/sau hardening |
| **3. Docker và image an toàn** | Dockerfile, layer, multi-stage, non-root, mount, secrets build | 6–8 giờ | Tạo checklist review Dockerfile và runtime |
| **4. Scan và SBOM** | Inventory, CVE, mức ưu tiên, fix/rebuild | 4–6 giờ | Lập báo cáo: phát hiện → ảnh hưởng → cách xử lý |
| **5. Registry và phân phối** | Registry auth, digest, signing/attestation, policy | 4–6 giờ | Chỉ rõ artifact đã kiểm tra và artifact sẽ chạy |
| **6. Kubernetes và mạng** | Pod Security Standards, RBAC, NetworkPolicy, service account | 6–10 giờ | Đánh giá Pod YAML và kiểm thử kết nối ingress/egress |
| **7. Runtime và ứng phó** | Log, phát hiện hành vi bất thường, containment, khôi phục | 6–8 giờ | Viết timeline sự cố mẫu với quyết định xử lý |
| **8. Bài tập tích hợp** | Ghép build → registry → deployment → runtime | 6–10 giờ | Hồ sơ kiểm soát từ mã nguồn đến vận hành |

Có thể học trong **5–7 tuần** nếu dành vài buổi mỗi tuần. Người có kinh nghiệm Docker/Kubernetes có thể đi nhanh qua chặng 0–1, nhưng vẫn nên hoàn thành các bài kiểm chứng: biết khái niệm chưa chắc đã nhận ra cấu hình quá quyền trên hệ thống thật.

### 9.1. Ba tuyến kiến thức xuyên suốt

- **Tuyến artifact:** base image → dependency → Dockerfile → SBOM/CVE → digest/chữ ký → registry.
- **Tuyến quyền thực thi:** Linux user → namespace → capability/seccomp/LSM → container flags → Pod security context.
- **Tuyến khả năng bị tấn công và quan sát:** DNS/route/port → network segmentation → runtime logs/events → phát hiện bất thường → ứng phó.

Mỗi khi gặp một công cụ mới, hãy tự hỏi: **Nó kiểm soát tuyến nào? Đầu vào là gì? Nó có thể bỏ sót rủi ro nào? Có cách gì xác minh tác dụng?**

## 10. Bốn bài thực hành nhập môn

Các bài sau có thể thực hiện trên môi trường lab theo thứ tự. Chúng không yêu cầu tạo dịch vụ production hay dùng secrets thật.

### Bài A — Quan sát user và quyền trong container

**Mục tiêu:** xác minh danh tính tiến trình khác nhau khi chạy container với user mặc định và user được chỉ định.

```bash
docker run --rm busybox:1.36 id
docker run --rm --user 10001:10001 busybox:1.36 id
```

**Cần quan sát:** UID/GID từ đầu ra của `id` và sự thay đổi giữa hai lần chạy. Ở nhiều image BusyBox thông dụng, tiến trình mặc định là root bên trong container; lệnh thứ hai yêu cầu chạy bằng UID/GID `10001`. Điều này **không** cho biết process đã được thu hồi mọi capability hay đã áp dụng seccomp. Cần kiểm tra từng lớp riêng.

**Câu hỏi:** Nếu tiến trình không phải root nhưng có thể ghi vào thư mục nhạy cảm được bind mount từ host, quyền truy cập đến từ đâu?

### Bài B — Kiểm chứng giới hạn quyền và tài nguyên

**Mục tiêu:** đọc trạng thái khi container bị giảm capability, chặn tăng đặc quyền, dùng root filesystem chỉ đọc và có giới hạn tài nguyên.

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  --pids-limit 64 \
  --memory 128m \
  busybox:1.36 \
  sh -c 'id; touch /tmp/probe; grep -E "^(CapEff|NoNewPrivs):" /proc/self/status'
```

**Cần quan sát:** `CapEff` không còn bit capability hiệu lực (thường là `0000000000000000`), `NoNewPrivs` có giá trị `1` trên hệ Linux hỗ trợ, file tạm được tạo trong `/tmp` nhưng root filesystem không được mở quyền ghi. Các thông số có thể khác tùy phiên bản engine và host; nếu thất bại, đọc lỗi thực tế trước khi thay đổi quyền.

**Giải thích:** `--read-only` hạn chế việc ghi root filesystem; `--tmpfs` mở riêng vùng ghi tạm; `--cap-drop ALL` giảm quyền kernel; `no-new-privileges` ngăn một số cách tăng đặc quyền về sau; `--memory` và `--pids-limit` giảm phạm vi chiếm dụng tài nguyên. Chúng xử lý **các rủi ro khác nhau**.

**Câu hỏi:** Vì sao một service cần ghi log/file tạm có thể hỏng khi bật `--read-only`, và nên thiết kế vị trí ghi ra sao?

### Bài C — Theo vết cổng và DNS giữa các container

**Mục tiêu:** phân biệt một dịch vụ có thể được truy cập trong mạng container với một dịch vụ được publish ra host.

```bash
docker network create sec-prep-lab

docker run -d --rm \
  --name web-sec-prep \
  --network sec-prep-lab \
  -p 127.0.0.1:8080:80 \
  nginx:stable-alpine

docker port web-sec-prep
curl -I http://127.0.0.1:8080
docker run --rm --network sec-prep-lab busybox:1.36 nslookup web-sec-prep

docker stop web-sec-prep
docker network rm sec-prep-lab
```

**Cần quan sát:** cổng host được map sang cổng 80 của container; request từ máy lab nhận response HTTP; container BusyBox trong cùng user-defined network phân giải được tên `web-sec-prep`. Nếu môi trường có chính sách proxy/firewall đặc biệt, kết quả truy cập thực tế có thể khác; ghi lại bằng chứng, không suy diễn chỉ từ YAML hoặc từ tham số lệnh.

**Câu hỏi:** Nếu thay tham số publish bằng `-p 8080:80` thì bề mặt phơi lộ có thể thay đổi thế nào? Nếu bỏ `-p` thì container khác cùng mạng có còn giao tiếp được không?

### Bài D — Kiểm tra khác biệt giữa tag, image và runtime

**Mục tiêu:** thấy rằng image metadata không mô tả đủ quyền của container đang chạy.

```bash
docker pull busybox:1.36
docker image inspect busybox:1.36
docker history busybox:1.36

docker run -d --rm --name inspect-sec-prep \
  --user 10001:10001 --read-only \
  busybox:1.36 sleep 60

docker inspect inspect-sec-prep
docker stop inspect-sec-prep
```

**Cần quan sát:** thông tin cấu hình mặc định của image so với cấu hình của container instance, nhất là `Config.User`, `HostConfig.ReadonlyRootfs` và các trường runtime khác. `docker history` chỉ cung cấp lịch sử layer/build ở mức được ghi lại, không phải danh sách CVE, chữ ký hay bằng chứng độ tin cậy.

**Câu hỏi:** Nếu chỉ quét `busybox:1.36` trước triển khai, bạn còn thiếu bằng chứng gì để đánh giá workload thực sự đang chạy?

## 11. Liên hệ kiến thức nền với các kiểu rủi ro thực tế

| Tình huống | Nền tảng cần dùng để phân tích | Lớp kiểm soát nên xem xét |
|---|---|---|
| Image có package chứa CVE có thể bị khai thác | OS packages, versions, layers, service exposed | Quét image, SBOM, nâng phiên bản, kiểm tra mức ảnh hưởng |
| Ứng dụng chạy dưới root khi không cần | UID/GID, quyền file, capabilities | Non-root, capability tối thiểu, permission thích hợp |
| Pod được tạo với `privileged` hoặc hostPath rộng | Namespace, mount, kernel, Pod spec | Admission policy, Pod Security Standards, giảm mount/đặc quyền |
| Container có thể gọi tới nhiều dịch vụ nội bộ | DNS, route, ingress/egress, network namespace | Network segmentation, NetworkPolicy, firewall, egress controls |
| Secret xuất hiện trong image layer hoặc log | Dockerfile, image history, environment, logging | Build/runtime secret, quay vòng thông tin lộ, kiểm soát log |
| Tag registry bị thay sau khi xét duyệt | Tag/digest, quyền push, registry audit | Kiểm soát quyền, triển khai theo digest, xác minh provenance/chữ ký |
| Tiến trình bất thường phát sinh kết nối ra ngoài | Process tree, syscall, network connection, DNS | Runtime detection, network telemetry, hạn chế egress, điều tra |
| Container tiêu thụ CPU/RAM/PIDs bất thường | Cgroups, process, metrics | Resource limits, cảnh báo, cách ly workload, phân tích nguyên nhân |

Khi xử lý tình huống, có thể dùng chuỗi câu hỏi:

1. **Tài sản và điểm xâm nhập** là gì (API, image, registry, secret, runtime socket)?
2. **Ranh giới tin cậy** nào đã bị vượt qua (nguồn artifact, danh tính, namespace, quyền host, network)?
3. **Đặc quyền hiện tại** của attacker hoặc tiến trình là gì?
4. **Bằng chứng kỹ thuật** nào kiểm chứng giả thuyết (digest, image scan, process, mount, route, audit log)?
5. **Biện pháp nào** chặn nguyên nhân và biện pháp nào chỉ giảm tác động?
6. **Kiểm chứng sau sửa** bằng phép thử nào, có ảnh hưởng vận hành nào cần theo dõi?

Cách đặt câu hỏi này chuẩn bị cho các bài threat modeling, hardening, xác minh triển khai và incident response của học phần.

## 12. Checklist tự đánh giá trước khi chuyển bài

Dùng các tiêu chí **Có thể giải thích** và **Có thể chứng minh bằng lệnh/kết quả**; học thuộc lệnh mà không hiểu đầu ra chưa đủ.

- [ ] Tôi giải thích được vì sao container dùng chung kernel host nhưng có namespace riêng.
- [ ] Tôi phân biệt được **UID/GID**, **capability**, **seccomp** và **cgroup**.
- [ ] Tôi biết xem process, user và quyền file bằng công cụ Linux.
- [ ] Tôi chỉ ra được ảnh hưởng của `--user`, `--cap-drop ALL`, `--read-only`, `--memory`.
- [ ] Tôi phân biệt được bind `127.0.0.1`, `0.0.0.0` và publish port của Docker.
- [ ] Tôi có thể dùng `docker inspect` để kiểm tra runtime configuration, không chỉ đọc Dockerfile.
- [ ] Tôi giải thích được image **tag** khác **digest** và vì sao pin digest vẫn cần cập nhật.
- [ ] Tôi biết vì sao không đưa secret vào image layer, build context hoặc Docker daemon socket.
- [ ] Tôi đọc được một Pod `securityContext` cơ bản và biết NetworkPolicy cần CNI phù hợp.
- [ ] Tôi thực hiện được ít nhất **hai bài lab** và ghi lại đầu ra, nhận xét, giới hạn phép thử.

### 12.1. Câu hỏi ngắn để tự kiểm tra

1. **Namespace và cgroup khác nhau thế nào?** Namespace giới hạn góc nhìn/phạm vi tài nguyên; cgroup theo dõi và giới hạn mức tiêu thụ tài nguyên.
2. **Root trong container có luôn là root trên host?** Không thể kết luận nếu chưa xem user namespace, mapping, daemon mode và quyền thực tế; không nên coi root trong container là vô hại.
3. **Tại sao `EXPOSE 80` chưa có nghĩa cổng 80 đã mở ra Internet?** Vì `EXPOSE` là metadata; publish, routing và firewall mới quyết định đường truy cập.
4. **Vì sao `docker run --privileged` không phải cách khắc phục lỗi permission tốt?** Vì nó nới lỏng nhiều lớp phòng vệ, mở rộng bề mặt đặc quyền và che giấu nhu cầu quyền cụ thể.
5. **Quét image có phát hiện container đang mount Docker socket hay không?** Quét thành phần image thông thường không mô tả đầy đủ runtime mounts; cần kiểm tra deployment/runtime riêng.
6. **SBOM và vulnerability scan khác gì nhau?** SBOM kê khai thành phần; scanner sử dụng dữ liệu/version để nhận diện các điểm yếu được biết đến và cần được phân tích thêm.
7. **Vì sao image theo digest chưa đủ để bảo đảm an toàn?** Digest định danh nội dung, không đánh giá rủi ro, quyền runtime hay độ tin cậy của nguồn gốc.
8. **Tại sao NetworkPolicy có thể không chặn được lưu lượng dù manifest hợp lệ?** CNI có thể không thực thi tính năng hoặc policy chưa chọn đúng Pod/chiều/cổng; phải thử kết nối.
9. **Khi chuyển sang user không phải root, ứng dụng thường lỗi ở đâu?** File/config không được đọc, thư mục ghi log/tmp/cache không đủ quyền, hoặc bind cổng đặc biệt tùy môi trường.
10. **Nên ưu tiên học công cụ nào trước?** Bắt đầu bằng Linux process/permission, network và Docker inspect; sau đó mới thêm scanner, SBOM, ký artifact và runtime monitoring.

Nếu chưa trả lời được các câu 1–5 bằng ví dụ thực hành, hãy củng cố mục 4–6 trước khi chuyển sâu sang Kubernetes hoặc bảo mật chuỗi cung ứng.

## 13. Tài liệu tra cứu chính thống

Các tài liệu dưới đây là điểm tra cứu trong quá trình học; nên đối chiếu hướng dẫn với phiên bản kernel, Docker và Kubernetes của môi trường lab:

- Linux namespaces: [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html).
- Linux capabilities: [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html).
- Kernel cgroup v2: [Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html).
- Docker Engine: [Security](https://docs.docker.com/engine/security/) và [Rootless mode](https://docs.docker.com/engine/security/rootless/).
- Docker Build: [Building best practices](https://docs.docker.com/build/building/best-practices/).
- Kubernetes: [Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).
- Kubernetes: [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) và [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).
- OCI: [Image Specification](https://github.com/opencontainers/image-spec).

**Điểm chuyển tiếp:** khi đã đọc được quyền Linux, luồng mạng, image metadata và runtime configuration bằng bằng chứng thực tế, người học sẵn sàng đi vào threat modeling, thiết kế image an toàn, quét SBOM/CVE, bảo vệ registry, chính sách Kubernetes, phát hiện hành vi runtime và ứng phó sự cố trong các phần tiếp theo của DEVSECOPS_CONTAINER_SECURITY.

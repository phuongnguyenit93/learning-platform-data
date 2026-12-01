# Tiến trình runtime trên máy chủ và tiến trình ứng dụng trong container

> **Chương:** Kiến trúc hệ sinh thái container và các chuẩn OCI

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Để hiểu một container thực sự chạy như thế nào, cần phân biệt hai nhóm tiến trình: **các tiến trình dịch vụ runtime hoạt động trên máy chủ** và **các tiến trình ứng dụng được tạo trong môi trường container**.

Hai nhóm này có quan hệ điều khiển và quản lý vòng đời, nhưng đảm nhiệm vai trò khác nhau. Runtime trên host tiếp nhận yêu cầu, chuẩn bị môi trường cô lập và khởi chạy tiến trình. Ứng dụng sau đó chạy như một tiến trình Linux thông thường, chịu sự quản lý của cùng kernel, nhưng được đặt trong các namespace, cgroup, filesystem và chính sách bảo mật mà runtime cấu hình.

## 1. Runtime là một hệ thống tiến trình trên host

Từ “runtime” có thể chỉ một thành phần cụ thể hoặc toàn bộ lớp phần mềm chịu trách nhiệm tạo và quản lý container. Khi vận hành Docker Engine hoặc Kubernetes, người quản trị thường gặp nhiều tiến trình khác nhau: CLI, daemon, container manager, shim và OCI runtime. Chúng phối hợp để biến yêu cầu tạo container thành tiến trình ứng dụng đang chạy.

Trong kiến trúc Docker Engine phổ biến trên Linux, các thành phần chính gồm:

- **Docker CLI (docker):** chương trình người dùng gọi từ terminal. CLI gửi yêu cầu qua Docker Engine API đến daemon.
- **Docker daemon (dockerd):** tiến trình dịch vụ trên host, cung cấp API và điều phối các thao tác như tạo container, quản lý image, network, volume và tích hợp với containerd.
- **containerd:** daemon quản lý vòng đời container và các tác vụ liên quan như image, snapshot, task. Nó cung cấp giao diện cho các thành phần phía trên và sử dụng shim cùng OCI runtime ở tầng thực thi.
- **containerd-shim:** tiến trình trung gian gắn với container hoặc nhóm tác vụ tùy triển khai. Shim giữ liên kết với tiến trình container, hỗ trợ quản lý I/O và trạng thái thoát, đồng thời giúp vòng đời container ít phụ thuộc trực tiếp vào tiến trình daemon containerd.
- **OCI runtime, thường là runc:** công cụ thực thi theo Open Container Initiative Runtime Specification. Nó cấu hình môi trường thực thi, tạo tiến trình với namespace, cgroup, root filesystem và các thiết lập bảo mật đã được yêu cầu.
- **Linux kernel:** thực hiện việc tạo và lập lịch tiến trình, quản lý bộ nhớ, filesystem, network, namespace, cgroup và các system call.

Sơ đồ dưới đây mô tả đường đi thường gặp khi chạy một container bằng Docker trên Linux:

```mermaid
flowchart TB
    U["Người vận hành"]
    CLI["docker CLI"]
    D["dockerd"]
    C["containerd"]
    S["containerd-shim"]
    R["runc / OCI runtime"]
    K["Linux kernel"]
    A["Tiến trình ứng dụng trong container"]
    U --> CLI
    CLI -->|"Docker Engine API"| D
    D --> C
    C --> S
    S -->|"tạo / khởi chạy task"| R
    R -->|"cấu hình namespace, cgroup, rootfs"| K
    K --> A
    S -. "theo dõi task và I/O" .-> A
```

Đây là mô hình kiến trúc phổ biến để giải thích trách nhiệm của các thành phần. Chi tiết tiến trình, giao thức và cách nhóm shim có thể khác theo phiên bản Docker, containerd, runtime và hệ điều hành.

## 2. Luồng tạo và khởi chạy tiến trình ứng dụng

Khi người dùng chạy lệnh:

```bash
docker run --name web-demo -d -p 8080:80 nginx:stable
```

CLI không trực tiếp tạo tiến trình Nginx bằng một system call. Nó gửi yêu cầu đến Docker daemon. Các thành phần runtime lần lượt chuẩn bị tài nguyên và yêu cầu kernel tạo tiến trình ứng dụng.

Luồng khái quát gồm các bước sau:

1. **CLI gửi yêu cầu.** Docker CLI phân tích tham số và gửi yêu cầu tạo/chạy container đến Docker Engine API.
2. **Daemon xử lý yêu cầu.** dockerd xác thực yêu cầu, kiểm tra cấu hình và phối hợp với containerd để quản lý container.
3. **Chuẩn bị image và filesystem.** Nếu image chưa có, hệ thống tải các layer cần thiết từ registry. Snapshotter chuẩn bị filesystem cho container, kết hợp các layer image và lớp ghi theo cách runtime hỗ trợ.
4. **Chuẩn bị cấu hình thực thi.** Runtime nhận cấu hình về command, environment, user, mount, network, giới hạn tài nguyên, namespace và chính sách bảo mật.
5. **Tạo shim và gọi OCI runtime.** containerd khởi chạy shim. Shim sử dụng OCI runtime như runc để tạo và khởi chạy task theo cấu hình.
6. **Kernel tạo tiến trình.** Kernel áp dụng các thiết lập được yêu cầu, đưa tiến trình vào namespace và cgroup thích hợp, thiết lập root filesystem, quyền và các thuộc tính khác.
7. **Ứng dụng bắt đầu chạy.** Tiến trình ứng dụng thực thi entrypoint hoặc command của image. Sau khi thao tác tạo và khởi chạy hoàn tất, tiến trình runc thông thường kết thúc; shim tiếp tục tồn tại để quản lý task.
8. **Runtime theo dõi vòng đời.** Shim và containerd cung cấp trạng thái, I/O và kết quả thoát cho các lớp quản lý phía trên.

Một điểm quan trọng là runc thường là tiến trình ngắn hạn trong thao tác tạo hoặc khởi chạy container. Nó không phải tiến trình ứng dụng và thường không đứng trong cây tiến trình như một tiến trình cha sống suốt thời gian Nginx chạy. Shim thường là tiến trình host tồn tại cùng task container để giữ các chức năng quản lý cần thiết.

## 3. Tiến trình nào chạy trên host, tiến trình nào chạy trong container?

Container Linux không phải một máy ảo nhỏ khởi động một hệ điều hành khách hoàn chỉnh. Tiến trình ứng dụng trong container vẫn là tiến trình Linux do kernel host quản lý. Runtime tạo cho nó một góc nhìn và tập giới hạn riêng bằng các cơ chế của kernel.

Có thể phân biệt theo vị trí và nhiệm vụ:

| Thành phần / tiến trình | Nơi chạy | Nhiệm vụ chính |
|---|---|---|
| docker CLI | Môi trường terminal của người dùng | Gửi yêu cầu quản lý container |
| dockerd | Host chạy Docker Engine | Nhận API và điều phối thao tác |
| containerd | Host | Quản lý image, snapshot và vòng đời task |
| containerd-shim | Host | Kết nối runtime với task, quản lý I/O và trạng thái task |
| runc | Host, thường chạy ngắn hạn | Tạo hoặc thực thi container theo OCI |
| nginx, java, node hoặc ứng dụng khác | Host process table, trong container namespaces | Thực hiện công việc của ứng dụng |
| Linux kernel | Kernel của host hoặc kernel backend VM | Quản lý tất cả tiến trình và tài nguyên |

Tiến trình ứng dụng có PID trong không gian PID của container và cũng có PID được host nhìn thấy. Hai PID này có thể khác nhau. Ví dụ, ứng dụng có thể nhìn thấy mình là PID 1 trong container, trong khi host nhìn thấy tiến trình đó là PID 24871.

```text
Góc nhìn từ host (PID namespace ban đầu)
----------------------------------------
PID 1       systemd
  ├─ 820    dockerd
  │   └─ 1160   containerd
  │       └─ 24010  containerd-shim
  │           └─ 24871  nginx
  └─ 900    sshd

Góc nhìn bên trong container
----------------------------
PID 1       nginx
```

Đây là ví dụ minh họa, không phải cây tiến trình cố định. Trên host thực tế, shim có thể có cách tổ chức khác; tiến trình ứng dụng có thể tạo thêm worker, child process hoặc dùng nhiều tiến trình. Cấu trúc còn tùy runtime và PID namespace được cấu hình.

Trong Linux, PID namespace có quan hệ phân cấp. Một tiến trình có thể có nhiều giá trị PID được biểu diễn ở các cấp namespace khác nhau. Host ở namespace cha có thể nhìn thấy tiến trình container bằng PID của host; tiến trình bên trong chỉ nhìn thấy PID theo namespace của nó. Trên Linux, trường NSpid trong /proc/<host-pid>/status có thể hiển thị chuỗi PID tương ứng với các cấp namespace.

## 4. Namespace và cgroup gắn với tiến trình ứng dụng như thế nào?

Runtime trên host tạo hoặc tham gia các namespace rồi đưa tiến trình ứng dụng vào đúng phạm vi. Namespace quy định góc nhìn của tiến trình; cgroup tổ chức và giới hạn tài nguyên mà tiến trình sử dụng.

### 4.1. Namespace định hình góc nhìn của tiến trình

Khi container được tạo, runtime có thể cấu hình một số namespace như:

- **PID namespace:** tiến trình có không gian PID riêng, thường thấy tiến trình chính là PID 1.
- **Mount namespace:** tiến trình có cây mount riêng, trong đó root filesystem của image được trình bày như filesystem gốc.
- **Network namespace:** tiến trình sử dụng giao diện, địa chỉ IP, route và port thuộc network namespace được cấu hình.
- **UTS namespace:** tiến trình có thể nhìn thấy hostname riêng.
- **IPC namespace:** giới hạn phạm vi một số cơ chế giao tiếp liên tiến trình.
- **User namespace:** có thể ánh xạ UID/GID bên trong container sang UID/GID khác trên host.
- **Cgroup namespace:** có thể cung cấp góc nhìn riêng về hệ thống phân cấp cgroup.

Không phải container nào cũng tạo một namespace riêng cho mọi loại tài nguyên. Ví dụ, container có thể dùng chung network namespace với container khác hoặc với host khi cấu hình yêu cầu. Vì vậy, cần xem cấu hình thực tế thay vì suy ra toàn bộ mức cô lập chỉ từ nhãn “container”.

### 4.2. Cgroup giới hạn nhóm tiến trình

Runtime đưa tiến trình ứng dụng vào cgroup đã cấu hình. Cgroup có thể áp dụng giới hạn CPU, memory, số lượng PID và I/O. Nếu ứng dụng tạo thêm child process, các tiến trình con thường kế thừa việc thuộc cùng nhóm cgroup, trừ khi có thao tác hoặc cấu hình chuyển nhóm khác.

Cần phân biệt vai trò: namespace điều chỉnh phạm vi nhìn thấy và định danh tài nguyên; cgroup theo dõi, phân nhóm và kiểm soát mức dùng tài nguyên. Cả hai đều được kernel thực thi. Chúng không phải các tiến trình độc lập chạy bên trong container.

Ví dụ, giới hạn bộ nhớ của container áp dụng lên nhóm tiến trình trong cgroup. Nếu ứng dụng chính tạo nhiều worker, mức tiêu thụ của nhóm có thể được tính chung theo cấu hình cgroup. Khi vượt giới hạn, kernel có thể kích hoạt cơ chế xử lý memory pressure hoặc OOM trong phạm vi liên quan.

## 5. Vai trò đặc biệt của tiến trình PID 1 trong container

Trong PID namespace của container, tiến trình đầu tiên được tạo trong namespace thường nhận PID 1. Tiến trình này thường là ứng dụng chính, chẳng hạn Nginx, Java hoặc một chương trình khởi động khác. PID 1 trong container không phải PID 1 của host.

PID 1 có một số trách nhiệm đặc biệt:

- **Nhận tín hiệu dừng:** khi runtime yêu cầu dừng container, tín hiệu thường được gửi đến tiến trình chính. Ứng dụng cần xử lý tín hiệu như SIGTERM để đóng kết nối, hoàn tất ghi dữ liệu và giải phóng tài nguyên.
- **Thu gom tiến trình mồ côi:** tiến trình PID 1 có trách nhiệm nhận và thu gom trạng thái thoát của các tiến trình con mồ côi được chuyển giao cho nó. Nếu không xử lý đúng, các tiến trình zombie có thể tích tụ.
- **Quyết định vòng đời container:** khi tiến trình chính kết thúc, task container thường chuyển sang trạng thái đã thoát. Runtime ghi nhận mã thoát để lớp quản lý quyết định có khởi động lại hay không.

Một ứng dụng được viết để chạy trực tiếp dưới PID 1 có thể không xử lý tín hiệu hoặc child process theo cách một init system đầy đủ thực hiện. Với workload tạo nhiều tiến trình con, có thể dùng init nhỏ như tini hoặc tùy chọn init của runtime để chuyển tiếp tín hiệu và thu gom tiến trình mồ côi.

Ví dụ Dockerfile sau chạy ứng dụng Java trực tiếp bằng dạng exec:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Dạng exec giúp runtime khởi chạy tiến trình Java làm tiến trình chính thay vì để một shell trung gian làm cha. Khi container nhận tín hiệu dừng, tín hiệu có thể được gửi trực tiếp đến tiến trình Java theo cơ chế runtime sử dụng. Ứng dụng vẫn cần có logic xử lý shutdown phù hợp.

Nếu viết entrypoint bằng shell, cần dùng exec để thay shell bằng ứng dụng:

```sh
#!/bin/sh
exec java -jar /app/app.jar
```

Nếu shell chỉ gọi java -jar ... mà không exec, shell có thể vẫn tồn tại làm tiến trình cha. Tùy cách shell và ứng dụng xử lý tín hiệu, tiến trình chính có thể không nhận tín hiệu dừng như người vận hành mong đợi.

## 6. Runtime và ứng dụng có vòng đời khác nhau

Daemon runtime thường sống lâu để tiếp nhận nhiều yêu cầu quản lý. Tiến trình ứng dụng được tạo theo từng container và có thể kết thúc trong khi daemon vẫn tiếp tục hoạt động.

Một số tình huống minh họa:

| Sự kiện | Tiến trình runtime trên host | Tiến trình ứng dụng trong container |
|---|---|---|
| Tạo container | Daemon, containerd và shim thực hiện thao tác tạo | Chưa chạy cho đến khi task được khởi chạy |
| Container đang chạy | Dịch vụ runtime tiếp tục phục vụ các container | Ứng dụng và các tiến trình con đang chạy |
| Ứng dụng kết thúc | Runtime ghi nhận trạng thái và mã thoát | Tiến trình chính đã thoát; container task chuyển sang trạng thái kết thúc |
| Dừng container | Runtime yêu cầu dừng task và thu thập kết quả | Nhận tín hiệu dừng; có thể bị kết thúc cưỡng bức sau thời gian chờ |
| Khởi động lại container | Runtime tạo hoặc khởi chạy task theo chính sách | Một tiến trình ứng dụng mới được tạo; PID có thể thay đổi |
| Restart daemon quản lý | Tùy kiến trúc, shim có thể giữ task hoạt động và daemon có thể kết nối lại | Tiến trình ứng dụng có thể tiếp tục chạy |

Khi chạy docker stop, Docker thường gửi SIGTERM đến tiến trình chính, chờ khoảng thời gian grace period được cấu hình, rồi gửi SIGKILL nếu tiến trình chưa kết thúc. Có thể thay đổi thời gian chờ bằng tùy chọn phù hợp của lệnh. Ứng dụng nên xử lý SIGTERM và hoàn tất shutdown trong khoảng thời gian đó.

Container có chính sách restart có thể được khởi động lại sau khi tiến trình chính kết thúc. Khi đó, runtime tạo một lần chạy mới; không nên giả định PID hoặc trạng thái bộ nhớ của tiến trình cũ được giữ lại. Dữ liệu cần tồn tại qua lần chạy phải được đặt trong volume hoặc hệ thống lưu trữ phù hợp.

## 7. Khi chạy Kubernetes, tiến trình runtime được tổ chức ra sao?

Kubernetes sử dụng Container Runtime Interface (CRI) để kubelet giao tiếp với runtime trên từng node. Hai lựa chọn phổ biến là containerd và CRI-O. Chúng có thể dùng OCI runtime như runc để thực thi container.

Luồng khái quát:

```mermaid
sequenceDiagram
    participant K as kubelet
    participant CRI as CRI runtime service
    participant S as containerd-shim / runtime shim
    participant O as OCI runtime
    participant L as Linux kernel
    participant A as Ứng dụng container
    K->>CRI: Yêu cầu tạo và khởi chạy container
    CRI->>S: Chuẩn bị task và shim
    S->>O: Tạo container theo OCI
    O->>L: Thiết lập namespace, cgroup, rootfs
    L->>A: Khởi chạy tiến trình ứng dụng
    O-->>S: Hoàn tất thao tác khởi chạy
    S-->>CRI: Trạng thái và kết quả task
    CRI-->>K: Trả kết quả qua CRI
```

Trong cấu hình Kubernetes dùng containerd trực tiếp, Docker daemon không nằm trên đường thực thi bắt buộc của container. Kubelet gửi yêu cầu qua CRI đến runtime service. Runtime service và shim quản lý task, sau đó OCI runtime cấu hình môi trường và khởi chạy tiến trình ứng dụng.

Điều này giải thích vì sao một node Kubernetes có thể chạy container mà không cần dockerd. Docker CLI vẫn có thể hữu ích trong môi trường phát triển hoặc thao tác với Docker Engine, nhưng Kubernetes không cần Docker daemon để thực thi container khi node sử dụng CRI runtime khác.

## 8. Quan sát tiến trình từ host và từ container

Hai góc nhìn bổ sung cho nhau. Góc nhìn trong container giúp hiểu ứng dụng đang nhìn thấy tiến trình và tài nguyên ra sao. Góc nhìn từ host giúp người vận hành thấy tiến trình thực tế mà kernel lập lịch và các tiến trình runtime đang quản lý.

Một số lệnh thường dùng với Docker:

```bash
# Xem tiến trình thuộc container từ góc nhìn Docker
docker top web-demo

# Xem thông tin cấu hình và trạng thái container
docker inspect web-demo

# Mở shell trong container để quan sát PID namespace
docker exec -it web-demo sh

# Trong container: xem tiến trình mà namespace hiện tại nhìn thấy
ps -ef
```

Trên host Linux, có thể dùng các công cụ hệ thống:

```bash
# Xem cây tiến trình có quan hệ cha-con
ps -eo pid,ppid,stat,comm,args --forest

# Xem các tiến trình runtime phổ biến
pgrep -a 'dockerd|containerd|containerd-shim|runc'

# Với một PID host cụ thể, xem PID theo các cấp namespace
grep '^NSpid:' /proc/24871/status
```

Các lệnh trên là ví dụ; tên tiến trình, quyền truy cập và công cụ sẵn có tùy môi trường. PID 24871 chỉ là giá trị minh họa, cần thay bằng PID thực tế. Một số hệ thống không cài pgrep, ps hoặc grep theo đúng phiên bản minh họa.

Khi phân tích kết quả, hãy lưu ý:

- docker top hiển thị các tiến trình liên quan đến container theo thông tin runtime thu thập; nó không phải cây tiến trình đầy đủ của toàn host.
- ps trong container thường chỉ hiển thị những tiến trình mà PID namespace cho phép nhìn thấy.
- ps trên host có thể hiển thị tiến trình ứng dụng bằng PID host, kể cả khi tiến trình đó là PID 1 trong container.
- docker inspect mô tả cấu hình và trạng thái của đối tượng container; không thay thế việc kiểm tra process table, namespace và cgroup trên host.
- Việc không thấy runc trong danh sách tiến trình đang chạy không có nghĩa container không dùng OCI runtime. runc thường đã kết thúc sau khi hoàn tất thao tác khởi chạy.

## 9. Các tình huống vận hành thường gặp

**Container chạy nhưng ứng dụng không phản hồi.** Kiểm tra trạng thái container, log, tiến trình chính, worker và tài nguyên. Runtime có thể vẫn hoạt động bình thường trong khi ứng dụng bị treo hoặc không lắng nghe cổng dự kiến.

**Container thoát ngay sau khi khởi chạy.** Xem exit code và log. Một container thường kết thúc khi tiến trình chính thoát; nếu command chạy xong ngay hoặc cấu hình entrypoint sai, container sẽ dừng dù image vẫn hợp lệ.

**Ứng dụng không tắt khi nhận lệnh stop.** Kiểm tra ứng dụng có nhận và xử lý SIGTERM không, entrypoint có shell trung gian không, và thời gian shutdown có vượt grace period không. Có thể dùng init nhỏ nếu ứng dụng tạo child process mà không tự thu gom.

**Host thấy nhiều tiến trình hơn container.** Điều này có thể bình thường vì host nhìn thấy tiến trình runtime, shim và ứng dụng ở namespace của host; container chỉ nhìn thấy phạm vi PID riêng của nó.

**Daemon containerd hoặc Docker được khởi động lại.** Ảnh hưởng phụ thuộc phiên bản, cách triển khai và runtime shim. Shim được thiết kế để giảm sự phụ thuộc trực tiếp của task đang chạy vào daemon containerd; tuy nhiên, cần kiểm tra hành vi phục hồi và trạng thái thực tế của nền tảng trước khi kết luận mọi container sẽ luôn tiếp tục không gián đoạn.

## 10. Những hiểu nhầm cần tránh

**“Tiến trình ứng dụng chạy bên trong một máy ảo riêng.”** Container Linux native chạy tiến trình trên kernel host. Namespace và cgroup tạo môi trường cô lập cho tiến trình, không tạo guest kernel.

**“runc là tiến trình chạy suốt vòng đời ứng dụng.”** runc thường thực hiện thao tác tạo hoặc khởi chạy rồi kết thúc. Shim và các thành phần quản lý khác tiếp tục giữ liên kết với task.

**“Mọi tiến trình container đều có cùng PID ở host và trong container.”** PID được ánh xạ qua các cấp PID namespace. PID 1 trong container có thể mang một PID khác trên host.

**“Docker daemon là tiến trình ứng dụng trong container.”** dockerd là dịch vụ quản lý trên host. Ứng dụng như Nginx hoặc Java là tiến trình riêng do runtime khởi chạy.

**“Container dừng khi daemon runtime dừng.”** Vòng đời task có thể được duy trì qua shim tùy runtime và cấu hình. Cần phân biệt việc daemon quản lý gặp sự cố với việc tiến trình ứng dụng thực sự kết thúc.

**“Chỉ cần ứng dụng chạy là container đã vận hành đúng.”** Cần theo dõi cả trạng thái ứng dụng, tiến trình con, tín hiệu shutdown, giới hạn tài nguyên và khả năng quan sát từ host.

## 11. Kết luận

Các tiến trình runtime trên host chịu trách nhiệm tiếp nhận yêu cầu, chuẩn bị image và filesystem, thiết lập namespace/cgroup, khởi chạy task và theo dõi vòng đời container. Tiến trình ứng dụng được tạo bởi kernel như một tiến trình Linux thực thụ; nó chạy trong môi trường namespace và cgroup đã cấu hình, đồng thời có PID riêng trong container và PID tương ứng trên host.

Khi vận hành, hãy phân biệt daemon quản lý, shim, OCI runtime và tiến trình ứng dụng. Hiểu đúng quan hệ này giúp đọc cây tiến trình, xử lý lỗi khởi động, điều tra sự cố tài nguyên, thiết kế shutdown an toàn và giải thích vì sao container vẫn phụ thuộc vào kernel của host.


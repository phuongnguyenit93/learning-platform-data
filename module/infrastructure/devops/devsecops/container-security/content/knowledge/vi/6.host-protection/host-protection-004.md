# Quyền thành viên nhóm docker và quyền truy cập socket

Docker CLI là công cụ gửi yêu cầu tới Docker Engine; **Docker daemon** mới là dịch vụ quản lý container, image, network, volume và nhiều tài nguyên của máy chủ. Trên Linux, một cài đặt phổ biến dùng Unix domain socket `/var/run/docker.sock` để CLI và daemon trao đổi. Người dùng có thể được cấp quyền kết nối socket thông qua owner, group, mode hoặc ACL. Khi daemon chạy với quyền root, quyền truy cập API Docker thường cho phép thực hiện những thao tác có thể ảnh hưởng rất rộng tới host. Vì vậy, **thành viên nhóm `docker` phải được xem là danh tính quản trị có đặc quyền cao**, không phải một nhóm tiện ích thông thường.

Bài thuộc chương **Bảo vệ host** của học phần **DEVSECOPS_CONTAINER_SECURITY**. Học phần xây dựng tư duy bảo mật container xuyên suốt build, phân phối và chạy workload: thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry, giới hạn đặc quyền Linux, quản lý secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Trọng tâm ở đây là hiểu quan hệ giữa **nhóm Unix, quyền socket, Docker API và quyền trên host**, nhận diện rủi ro trong CI/CD/Kubernetes và lựa chọn kiến trúc ít đặc quyền.

> Phạm vi thực hành: ưu tiên đọc metadata, cấu hình và audit trong môi trường được cấp quyền. Không cần kết nối thử để chứng minh khả năng quản trị daemon, tạo container đặc quyền, mount filesystem host hoặc thay đổi quyền socket trên máy production. Các ví dụ dùng đường dẫn Linux phổ biến; đường socket và cơ chế xác thực có thể khác giữa distro, Docker rootless, Docker Desktop và endpoint từ xa.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt Docker CLI, Docker Engine API, daemon và Unix domain socket; giải thích cách quyền filesystem ảnh hưởng khả năng kết nối.
2. Đọc owner, numeric GID, mode và ACL của `docker.sock`; phân tích vai trò primary/supplementary groups và thời điểm process nhận group membership.
3. Giải thích vì sao quyền truy cập Docker daemon rootful thường tương đương quyền quản trị host ở mức rất cao; phân biệt điều đó với Docker rootless và user namespace remapping.
4. Nhận diện quyền socket được trao gián tiếp qua bind mount, `--group-add`, CI runner, Pod `hostPath` hoặc remote Docker API.
5. Đánh giá giới hạn của `readOnly` mount, socket proxy, TLS/mTLS và Docker authorization plugin.
6. Xây dựng phương án thay thế Docker socket bằng API quyền hẹp, builder cô lập hoặc agent chuyên dụng; lập checklist kiểm tra, giám sát và ứng phó sự cố.

## 1. Docker CLI, daemon, API và socket là những thành phần khác nhau

### 1.1. Vai trò của từng thành phần

| Thành phần | Chức năng | Ranh giới bảo mật |
| --- | --- | --- |
| **Docker CLI** (`docker`) | Đọc lệnh của người dùng và gửi request tới endpoint Docker đã chọn | Người chạy CLI cần quyền tới endpoint; CLI không tự giới hạn quyền của daemon |
| **Docker Engine API** | Giao diện HTTP API quản lý container, image, volume, network, exec, events... | Request được daemon và cơ chế authorization xử lý |
| **Docker daemon** (`dockerd`) | Dịch vụ quản lý trạng thái và yêu cầu runtime; thường chạy quyền cao ở cài đặt rootful | Quyền của daemon có thể ảnh hưởng tài nguyên host |
| **Unix domain socket** | Kênh IPC cục bộ, thường là `/var/run/docker.sock` hoặc `/run/docker.sock` | Quyền truy cập socket có thể trao khả năng gửi API request |
| **Container runtime** | Tạo/chạy container theo cấu hình của daemon | Runtime/CRI và node là các tài sản hạ tầng cần bảo vệ |
| **Docker context / endpoint** | Chọn daemon cục bộ hoặc daemon từ xa qua socket, SSH, TCP/TLS | Lệnh CLI có thể điều khiển một host khác với máy đang mở terminal |

Sơ đồ luồng thường gặp:

~~~mermaid
flowchart LR
    USER["User / CI process"]
    CLI["Docker CLI"]
    SOCK["Unix socket /var/run/docker.sock"]
    API["Docker Engine API"]
    D["dockerd (rootful daemon)"]
    R["Runtime / containerd"]
    HOST["Host resources: mounts, devices, network, processes"]
    USER --> CLI
    CLI --> SOCK
    SOCK --> API
    API --> D
    D --> R
    D --> HOST
~~~

CLI là client; quyền không chỉ được quyết định bởi lệnh mà người dùng gõ. Nếu CLI có thể gửi request quản trị tới daemon rootful, daemon sẽ xử lý request trong **phạm vi quyền của chính daemon**. Điều này giải thích tại sao một process chạy UID không phải root vẫn có thể gây tác động rất lớn nếu được trao quyền điều khiển daemon.

### 1.2. Unix domain socket khác TCP port

Unix domain socket thường là một pathname trong filesystem, có thể quan sát bằng `ls -l`/`stat`. Client kết nối qua socket thay vì mở một TCP port. Trên Linux, khả năng kết nối pathname socket chịu ảnh hưởng của quyền trên socket và quyền traverse các thư mục cha, cùng ACL/LSM và các điều kiện hệ thống khác.

Docker daemon cũng có thể được truy cập qua endpoint từ xa. Ví dụ:

- Unix socket cục bộ: `unix:///var/run/docker.sock`.
- SSH context: CLI kết nối qua SSH tới máy chủ và sử dụng daemon ở máy đó.
- TCP/TLS endpoint: client kết nối qua mạng tới API được cấu hình.

**Không được giả định** lệnh `docker` luôn điều khiển daemon cục bộ. Docker context, biến môi trường `DOCKER_HOST` và cấu hình client có thể chọn endpoint khác. Một người không thuộc group `docker` trên máy local vẫn có thể có quyền quản trị daemon từ xa thông qua SSH hoặc chứng chỉ TLS; ngược lại, thành viên group local có thể đang sử dụng remote context.

## 2. Nhóm `docker` và quyền Unix socket

### 2.1. Owner, group và mode của socket

Trên một số cài đặt Docker Engine rootful trên Linux, socket có thể hiển thị dạng:

~~~text
srw-rw---- 1 root docker 0 ... /var/run/docker.sock
~~~

Giải thích:

- Ký tự đầu `s` biểu thị Unix socket.
- Owner là user numeric UID được hệ thống phân giải thành tên `root` trong ví dụ.
- Group là GID được phân giải thành tên `docker`.
- Mode `660` (đọc/ghi cho owner và group, không có quyền cho others) là cấu hình phổ biến.

Đây là **ví dụ**, không phải cam kết mọi hệ thống có đúng owner/group/mode này. Docker có thể được cài đặt rootless, qua package khác, socket activation hoặc thay đổi quyền bởi systemd/đơn vị vận hành. Luôn đọc metadata thực tế.

Với socket pathname trên Linux, quyền kết nối tới socket stream thường yêu cầu quyền ghi trên socket; việc đi tới pathname còn phụ thuộc quyền traverse của thư mục cha. ACL, SELinux/AppArmor và cơ chế xác thực khác có thể ảnh hưởng thêm. Mode file không mô tả đầy đủ mọi lớp authorization.

### 2.2. Vì sao membership nhóm docker có đặc quyền cao?

Trong mô hình rootful thông thường:

1. Daemon chạy với quyền root hoặc quyền host rất rộng.
2. Thành viên group `docker` có thể được phép kết nối socket theo owner/group/mode.
3. Kết nối đó cho phép gửi request tới Docker Engine API.
4. API có các thao tác quản trị container và tài nguyên do daemon kiểm soát.
5. Vì daemon có quyền cao, một client có thể yêu cầu các thao tác gây ảnh hưởng tới filesystem, tiến trình, network hoặc workload của host trong phạm vi API và cấu hình chấp nhận.

Do đó, **quyền dùng Docker daemon rootful thường được coi tương đương quyền root/administrator trên host về mặt rủi ro**. Không nên cấp group `docker` cho developer, CI job hoặc ứng dụng chỉ vì họ cần chạy một lệnh Docker đơn giản.

Điều này không có nghĩa mỗi lệnh `docker ps` lập tức sửa host. Ý nghĩa bảo mật là principal có quyền API có thể tiếp cận một tập thao tác quản trị rộng; chỉ phân biệt theo ý định “tôi chỉ dùng lệnh đọc” là không tạo ra giới hạn cưỡng chế.

### 2.3. Docker group không phải một vai trò API chỉ đọc

Group `docker` thường chỉ tham gia quyết định ai được mở kết nối tới socket. Nó không tự tạo phân quyền theo endpoint hoặc HTTP method. Nếu process kết nối được, daemon API sẽ xử lý các request mà daemon/authorization layer cho phép.

Vì thế:

- `docker ps` là một request đọc; nó không chứng minh group chỉ có quyền đọc.
- `docker inspect` có thể tiết lộ environment variables, mount paths, cấu hình và thông tin nhạy cảm của container.
- `docker logs` có thể chứa token, dữ liệu cá nhân hoặc thông tin vận hành nếu ứng dụng ghi sai.
- Các request quản trị khác có thể tạo/sửa/xóa tài nguyên theo quyền daemon.

Một **API proxy hoặc authorization plugin** có thể lọc request nếu được cấu hình đúng, nhưng group permission tự nó không có tính năng “read-only Docker group”.

### 2.4. Thêm user vào group là thay đổi quyền quản trị

Trên Linux, lệnh quản trị để thêm một user vào group là thay đổi danh tính có quyền trên hệ thống. Đây là thao tác nhạy cảm; bài học không yêu cầu thực hiện. Khi review một yêu cầu, hãy coi câu “thêm user vào docker group để khỏi cần sudo” là **yêu cầu cấp quyền quản trị daemon**, cần owner, phê duyệt và lý do nghiệp vụ rõ ràng.

`sudo docker ...` cũng không làm giảm rủi ro nếu CLI vẫn điều khiển daemon rootful. Người có quyền chạy Docker command qua sudo thường có đường điều khiển daemon với quyền cao. Quyền sudo phải được đánh giá như quyền quản trị host, không chỉ là quyền chạy một binary cụ thể.

## 3. Numeric GID, supplementary groups và thời điểm có hiệu lực

### 3.1. Kernel dùng ID số, không dùng tên nhóm

Linux kiểm tra quyền theo UID/GID và các cơ chế khác. Tên nhóm `docker` là nhãn để con người đọc trong `/etc/group` hoặc directory service. Ví dụ:

| Nơi | Tên group | Numeric GID |
| --- | --- | ---: |
| Host | `docker` | 998 |
| Image container | `docker` | 999 |
| Process container | Supplementary group | 998 |

Nếu socket trên host có GID 998, việc image định nghĩa tên `docker` với GID 999 không tạo quyền truy cập tương ứng. Ngược lại, process mang numeric GID 998 có thể vượt kiểm tra group DAC cho socket có GID đó nếu mode/ACL cho phép, ngay cả khi container không có tên group `docker`.

### 3.2. Primary group và supplementary groups

Một process có primary GID và danh sách supplementary GIDs. Kết quả `id` trong container có thể có dạng:

~~~text
uid=10001(app) gid=10001(app) groups=10001(app),998(docker),2000(reports)
~~~

Nếu `docker.sock` thuộc group GID 998 và mode cho group ghi/kết nối, GID 998 có thể là điều kiện để process truy cập socket. Nhưng vẫn phải kiểm tra:

- Socket thực sự được mount hoặc có trong namespace của process.
- Quyền traverse thư mục cha và ACL.
- User namespace mapping và cách runtime chuyển group credentials.
- LSM policy và những kiểm soát khác.
- Daemon là rootful hay rootless, endpoint nào đang được dùng.

### 3.3. Thay đổi membership không sửa credentials của process đang chạy

Danh sách group của process thường được thiết lập khi tạo process/session. Khi administrator thay đổi membership trong directory/group database, process đã chạy **không tự động nhận hoặc mất supplementary GID ngay lập tức**. Cần quản lý vòng đời session/service/container phù hợp và kiểm tra danh tính thực tế của process.

Tương tự, xóa user khỏi group không nhất thiết chấm dứt một kết nối socket đã mở. Quyền của pathname và quyền của process đang hoạt động là hai thời điểm khác nhau; khi thu hồi quyền cần xác định session/process/kết nối tồn tại và có kế hoạch chấm dứt an toàn.

### 3.4. Docker group bên trong container không tự có quyền với host

Đưa tên `docker` vào `/etc/group` trong image không tự tạo quyền truy cập socket host. Cần có đường socket được mount hoặc endpoint được cấu hình và numeric GID/ACL phù hợp. Ngược lại, mount socket host vào container cùng một supplementary GID khớp có thể trao quyền quản trị daemon, kể cả khi process là non-root.

**Quy tắc review:** xem numeric GID của socket ở host và numeric supplementary groups của process; không chỉ so sánh tên nhóm trong Dockerfile.

## 4. Docker socket được mount vào container: ranh giới host bị mở

### 4.1. Bind mount socket

Một số container hoặc CI job được cấu hình mount socket host vào cùng đường dẫn trong container. Việc đó tạo ra một đường giao tiếp tới daemon bên ngoài container. Ví dụ cấu hình dưới đây chỉ để **nhận diện khi review**, không phải hướng dẫn cấp quyền:

~~~yaml
volumes:
  - name: docker-socket
    hostPath:
      path: /var/run/docker.sock
      type: Socket
containers:
  - name: app
    volumeMounts:
      - name: docker-socket
        mountPath: /var/run/docker.sock
        readOnly: true
~~~

Nếu socket tồn tại trên node và process có quyền kết nối, container có thể gửi request tới daemon. Tác động phụ thuộc daemon mode và authorization. Trong Kubernetes dùng containerd/CRI-O, Docker socket có thể không tồn tại; socket CRI/runtime khác cũng là giao diện quản trị nhạy cảm cần bảo vệ.

### 4.2. `readOnly: true` không biến Docker API thành read-only

Đây là một nhầm lẫn phổ biến: `readOnly: true` trên `volumeMount` điều chỉnh quyền ghi qua mount trong filesystem, nhưng **không định nghĩa những HTTP API operations mà daemon chấp nhận**. Một client vẫn có thể kết nối Unix socket và gửi request theo giao thức nếu socket cho phép kết nối.

Muốn tạo quyền API hẹp, phải dùng một lớp authorization/proxy có kiểm chứng endpoint/method và các biến thể API, hoặc bỏ hẳn socket nếu ứng dụng không cần. Không dùng read-only bind mount như bằng chứng một container chỉ được phép liệt kê container.

### 4.3. Docker socket khác một file cấu hình

File cấu hình thường được đọc để lấy giá trị; Unix socket là một **kênh tương tác hai chiều với dịch vụ đang chạy**. Khi socket được cấp, process có thể gửi request theo protocol mà daemon hỗ trợ. Vì vậy:

- Không đưa socket vào image bằng `COPY`; socket là runtime resource.
- Không mount socket vào ứng dụng web hoặc worker không cần quản lý daemon.
- Không cấp group GID của socket chỉ để chữa lỗi truy cập file khác.
- Không dùng `:ro` như một biện pháp phân quyền API.
- Không cho CI chạy mã không tin cậy trong môi trường có quyền daemon rootful.

### 4.4. Các socket runtime khác cũng nhạy cảm

Trên Kubernetes hiện đại, container runtime có thể là containerd hoặc CRI-O. Các endpoint như socket CRI, containerd hoặc dịch vụ quản trị node có thể cho phép thao tác container/runtime tùy cấu hình. Không có Docker socket **không có nghĩa** node không còn giao diện runtime nhạy cảm.

Không nên mount các đường dẫn như `/run/containerd/containerd.sock` hoặc socket kubelet vào workload thông thường. Quyền thực tế phụ thuộc daemon, API, socket ACL và cách node được cấu hình; cần bảo vệ tương đương một giao diện quản trị hạ tầng.

## 5. Phân biệt Docker rootful, rootless và user namespace remapping

Không phải mọi Docker daemon đều chạy root. Để đánh giá quyền group/socket, trước hết phải xác định **daemon nào đang được điều khiển và daemon chạy dưới danh tính nào**.

### 5.1. Docker rootful

Trong mô hình rootful phổ biến, `dockerd` chạy dưới root trên host. Socket có thể thuộc `root:docker` với mode `0660`. Quyền truy cập socket cho phép client gửi API request mà daemon xử lý bằng quyền của daemon. Vì vậy membership group `docker` được xem là quyền quản trị rất cao.

Đây là cấu hình có phạm vi ảnh hưởng rộng: daemon có thể tạo container, quản lý mount, network, image và các tài nguyên được phép. Một client không cần tự có UID 0 trên host nếu nó có thể yêu cầu daemon thực hiện thao tác với quyền cao.

### 5.2. Docker rootless

Trong **rootless mode**, daemon và container được chạy trong phạm vi một user không đặc quyền, sử dụng user namespace và các cơ chế hỗ trợ của hệ thống. Socket thường nằm dưới runtime directory của user, ví dụ `$XDG_RUNTIME_DIR/docker.sock` hoặc một đường dẫn tương ứng như `/run/user/<uid>/docker.sock`.

Rootless có thể giảm phạm vi tác động lên host so với daemon rootful, nhưng không có nghĩa không còn rủi ro:

- Client có quyền daemon vẫn có thể điều khiển các container, image, volume và network thuộc daemon đó.
- Daemon có thể đọc/ghi dữ liệu mà user sở hữu hoặc được user cấp quyền.
- Credential, source code, SSH agent, cloud token hoặc registry config của user có thể nằm trong phạm vi ảnh hưởng.
- Một số tính năng networking, device, storage, port binding hoặc resource control có giới hạn/tương thích khác so với rootful.
- Không nên chia sẻ socket rootless của một user với workload không tin cậy.

**Kết luận:** rootless làm giảm một phần quyền của daemon trên host; nó không biến Docker API thành một API chỉ đọc hoặc chỉ quản lý một container cụ thể.

### 5.3. User namespace remapping khác rootless

Docker có thể chạy daemon rootful nhưng dùng user namespace remapping để ánh xạ UID/GID trong container sang một dải ID không đặc quyền trên host. Đây là một biện pháp giảm tác động của root trong container lên host. Tuy nhiên:

- Daemon vẫn chạy rootful và quản lý tài nguyên host.
- Quyền truy cập Docker socket vẫn là quyền API của daemon, không phải chỉ quyền trong user namespace của container.
- Bind mounts, volume, thiết bị và quyền file cần được kiểm tra theo ID mapping thực tế.
- Không phải mọi image, volume driver hoặc ứng dụng đều tương thích với remapping.

| Thuộc tính | Rootful mặc định | Rootful + userns-remap | Rootless |
| --- | --- | --- | --- |
| Danh tính daemon | Thường root | Thường root | User không đặc quyền |
| Root trong container | Có thể ánh xạ root host theo cấu hình mặc định | Ánh xạ sang dải UID/GID host khác | Nằm trong user namespace của user daemon |
| Quyền socket/API | Có thể điều khiển daemon rootful | Vẫn điều khiển daemon rootful | Điều khiển daemon trong phạm vi user |
| Phạm vi rủi ro host | Rất rộng | Daemon vẫn có quyền cao; container isolation tốt hơn ở một số đường | Thường thu hẹp theo quyền user nhưng vẫn nhạy cảm |
| Tương thích | Rộng | Cần kiểm tra mount/storage | Một số tính năng cần cấu hình riêng |

### 5.4. Xác định daemon đang dùng

Một số dấu hiệu chỉ mang tính định hướng:

- Đường socket nằm dưới `/run/user/<uid>/` có thể gợi ý rootless.
- `docker info` có thể hiển thị thông tin security options hoặc rootless; chỉ thực hiện khi có quyền được cấp.
- systemd user service và process owner có thể giúp xác định danh tính daemon trên node.
- Docker context và biến `DOCKER_HOST` cho biết client đang hướng tới endpoint nào.

Không kết luận chỉ từ đường dẫn socket. Có thể có symlink, proxy, socket activation hoặc cấu hình tùy chỉnh. Nếu không được phép đọc trạng thái daemon, ghi rõ chưa xác minh và yêu cầu owner hạ tầng cung cấp metadata đã lọc.

## 6. Docker API từ xa: TLS xác thực client không tự giới hạn quyền

### 6.1. Endpoint TCP cần bảo vệ

Docker daemon có thể cung cấp API qua TCP nếu được cấu hình. Một endpoint không xác thực hoặc lộ ra mạng không tin cậy có thể trao quyền điều khiển daemon cho người truy cập. **Không public Docker API không bảo vệ ra Internet** hoặc mạng dùng chung.

TLS/mTLS giúp mã hóa đường truyền và xác thực client/server theo cấu hình. Nhưng chứng chỉ client có thể đại diện cho một danh tính có quyền API rất rộng. Do đó phải xem:

- Endpoint bind vào interface nào; firewall/security group cho phép nguồn nào?
- Client certificate/key được cấp cho ai, lưu ở đâu và có vòng đời/thu hồi ra sao?
- Daemon có authorization plugin hoặc proxy lọc request không?
- Log kết nối, danh tính và API request có được bảo vệ không?
- Endpoint có thực sự cần remote access hay có thể dùng SSH/context quản trị được kiểm soát?

**TLS bảo vệ kênh; nó không tự biến client thành user chỉ đọc.** Nếu client có quyền quản trị daemon, kênh TLS an toàn vẫn vận chuyển request quản trị đó.

### 6.2. Docker context và biến môi trường

Docker CLI có thể chọn endpoint bằng context hoặc cấu hình môi trường. Người điều tra cần biết đang kiểm tra **daemon local hay remote** trước khi diễn giải group membership. Một terminal có thể có Docker context trỏ tới máy chủ build, staging hoặc production.

Lệnh chỉ đọc metadata context trong môi trường được phép:

~~~sh
docker context ls
docker context show
~~~

Danh sách context có thể chứa tên host, địa chỉ hoặc đường dẫn nội bộ. Trước khi chia sẻ output, loại bỏ endpoint nhạy cảm và thông tin xác thực. Tránh in toàn bộ thư mục Docker config nếu chưa kiểm tra nội dung vì một số file có thể chứa credential helper metadata hoặc thông tin truy cập.

### 6.3. SSH transport

Docker CLI có thể kết nối daemon từ xa qua SSH. Cơ chế này tận dụng xác thực SSH và quyền Unix của user trên host đích; nó không tự tạo API authorization chi tiết. Nếu user SSH có quyền điều khiển Docker daemon rootful trên máy đích, quyền rủi ro vẫn rất cao.

Quản trị an toàn cần phân biệt:

- Ai có thể đăng nhập SSH vào node/host?
- User SSH có thuộc group `docker` hoặc có quyền sudo điều khiển daemon không?
- SSH key có được dùng chung bởi nhiều người/CI job không?
- Có MFA, thời hạn, audit, rotate/revoke và giới hạn nguồn kết nối không?

## 7. Vì sao socket proxy và quyền API chỉ đọc cần được kiểm chứng

### 7.1. Proxy không tự động an toàn

Một proxy đặt giữa client và Docker socket có thể cho phép hoặc chặn một số endpoint HTTP. Nó hữu ích nếu ứng dụng chỉ cần một tập API rất nhỏ, nhưng proxy trở thành một **ranh giới bảo mật mới**. Cấu hình phải xét:

1. Endpoint nào được phép, theo HTTP method nào?
2. Các endpoint con, phiên bản API, alias hoặc request tương đương có bị bỏ sót không?
3. Endpoint đọc có thể tiết lộ environment, logs, filesystem path, image metadata hoặc dữ liệu nhạy cảm không?
4. Client có thể truy cập socket gốc theo đường khác không?
5. Proxy có xác thực client, giới hạn mạng, audit và cập nhật bảo mật không?
6. Khi proxy lỗi hoặc khởi động lại, hệ thống fail-closed hay vô tình mở đường trực tiếp?

Một nhãn “read-only” trong tên sản phẩm hoặc cấu hình không đủ. Phải kiểm thử **allowlist API thực tế** và xác định dữ liệu mà các endpoint được phép trả về.

### 7.2. Authorization plugin của Docker

Docker Engine hỗ trợ cơ chế authorization plugin để quyết định chấp nhận/từ chối request API theo chính sách. Cơ chế này có thể giới hạn một số hành động mà client được phép yêu cầu, nhưng cần đánh giá:

- Plugin có được cấu hình cho đúng daemon và mọi đường truy cập không?
- Chính sách bao phủ endpoint/API version và các phương thức cần thiết không?
- Nếu plugin lỗi hoặc timeout, daemon xử lý theo cách nào?
- Ai được sửa plugin, policy, config daemon hoặc restart dịch vụ?
- Log có đủ thông tin điều tra mà không lưu secret nhạy cảm không?

Plugin không làm cho việc cấp group `docker` trở thành lựa chọn ít rủi ro mặc định. Nếu ứng dụng không cần daemon, **không cấp socket** vẫn là biện pháp đơn giản và ít bề mặt nhất.

### 7.3. Đừng nhầm read-only filesystem với read-only API

Ba lớp sau giải quyết ba việc khác nhau:

| Cấu hình | Tác động | Không bảo đảm |
| --- | --- | --- |
| Bind mount socket `:ro` | Hạn chế ghi filesystem qua mount tương ứng | Không chặn HTTP API method |
| User thuộc group có quyền socket | Cho phép kết nối theo quyền socket/ACL | Không tạo scope API theo endpoint |
| API proxy/authorization policy | Có thể lọc request theo rule | Không tự đảm bảo proxy không bị bypass hoặc endpoint đọc không nhạy cảm |

Một thiết kế chỉ có thể được coi là giới hạn quyền khi **mọi đường truy cập tới daemon** được kiểm soát và đã kiểm chứng.

## 8. CI/CD: Docker socket là một credential hạ tầng

CI runner có thể build image, chạy test và push artifact. Nếu runner mount socket rootful của host, script trong job có thể được trao khả năng điều khiển daemon. Vì job thường thực thi mã từ repository, dependency hoặc pull request, ranh giới giữa **mã nguồn không tin cậy** và **daemon quản trị host** phải được phân tích kỹ.

### 8.1. Chuỗi rủi ro thường gặp

~~~mermaid
flowchart TD
    SRC["Pull request / source / dependency"]
    CI["CI runner executes build scripts"]
    SOCK["Docker socket của host"]
    DAEMON["Rootful Docker daemon"]
    CREDS["Runner credentials / workspace / cache"]
    IMG["Image được tạo hoặc thay đổi"]
    REG["Registry / release"]
    DEPLOY["Production deployment"]
    SRC --> CI
    CI --> SOCK
    SOCK --> DAEMON
    DAEMON --> CREDS
    CI --> IMG
    IMG --> REG
    REG --> DEPLOY
~~~

Sơ đồ mô tả đường rủi ro **khi runner được cấp socket và mã không tin cậy có thể chạy trong cùng môi trường**. Nó không khẳng định mọi CI runner đều có quyền này. Cần xác minh loại runner, user, daemon, token, network và cách pipeline phê duyệt artifact.

### 8.2. Những câu hỏi review CI

- Runner có dùng chung host/daemon giữa nhiều repository hoặc tenant không?
- Pull request từ fork có thể chạy script với cùng quyền và secrets như pipeline phát hành không?
- Docker socket có được mount vào job container hay runner service không?
- Runner có chạy privileged hoặc chia sẻ host workspace/cache không?
- Registry token có quyền push vào toàn bộ namespace/repository hay chỉ một nơi?
- Khóa ký/provenance, cloud credentials và deploy token có sẵn trong cùng job không?
- Artifact có SBOM, scan, provenance và kiểm chứng chữ ký/digest trước khi deploy không?
- Runner có được xóa hoặc tái tạo sau job để tránh dữ liệu/credential tồn tại qua lần chạy không?

### 8.3. Biện pháp giảm rủi ro cho CI

1. Tách **build không tin cậy** (PR, fork, thử nghiệm) khỏi **release/publish**.
2. Ưu tiên builder chuyên dụng có isolation rõ, quyền host tối thiểu và không chia sẻ rootful socket với job không tin cậy.
3. Nếu dùng BuildKit hoặc dịch vụ build khác, kiểm tra mô hình đặc quyền, secret mount, cache, network và khả năng cô lập; không mặc định tên “rootless” là đủ.
4. Dùng runner ngắn hạn hoặc cô lập theo tenant khi phù hợp; hạn chế quyền truy cập workspace, cache và Docker daemon.
5. Tách registry token, signing identity và deploy credentials; cấp quyền theo repository và thời gian ngắn.
6. Bảo vệ nguồn gốc artifact: SBOM, vulnerability scanning, provenance/attestation và xác minh ở bước phát hành/triển khai.
7. Theo dõi thay đổi cấu hình runner, mount socket, privileged mode và quyền quản trị daemon.

**Điểm mấu chốt:** Docker socket không phải một tiện ích build vô hại; nó có thể là credential hạ tầng có quyền cao. Cần bảo vệ nó như secret quản trị, dù bản thân nó là một file socket.

## 9. Kubernetes và socket runtime trên node

### 9.1. Docker socket không phải thành phần bắt buộc của Kubernetes

Kubernetes sử dụng Container Runtime Interface (CRI) để kubelet giao tiếp với runtime. Các cluster hiện đại có thể dùng containerd hoặc CRI-O; không mặc định có Docker Engine/`docker.sock` trên node. Docker Engine không còn là runtime tích hợp trực tiếp phổ biến trong Kubernetes mới, dù công cụ và workflow Docker vẫn có thể dùng để build image.

Điều đó dẫn tới hai nguyên tắc:

- Không mount Docker socket vào Pod chỉ vì “Kubernetes chạy container”.
- Không thay Docker socket bằng CRI/containerd socket một cách tùy tiện; socket runtime cũng có thể cho quyền quản trị hạ tầng.

### 9.2. hostPath socket là một ngoại lệ đặc quyền

Một Pod khai báo hostPath trỏ tới socket trên node có thể mở đường từ container tới daemon bên ngoài. Với Kubernetes, quyền tạo/sửa Pod có hostPath nhạy cảm cũng là quyền quan trọng; người có thể thay Pod spec có thể yêu cầu kubelet gắn tài nguyên node vào workload.

Khi review:

1. Kiểm tra volume source và type, không chỉ mountPath trong container.
2. Xác định socket tồn tại trên node nào, daemon nào quản lý và quyền của socket.
3. Xem UID/GID, supplementary groups và LSM của process.
4. Xác định workload có cần API này không; nếu có, scope request nào là cần thiết?
5. Kiểm tra Pod Security Admission, admission policy bổ sung, RBAC và ngoại lệ.
6. Ghi owner, node pool, audit và thời hạn ngoại lệ.

### 9.3. Pod Security Standards và admission

Pod Security Standards có các mức như Privileged, Baseline và Restricted với giới hạn khác nhau. Baseline/Restricted hạn chế nhiều dạng host namespace, hostPath và đặc quyền; phạm vi cụ thể cần đối chiếu phiên bản chuẩn và cấu hình admission của cluster. Không mặc định một nhãn namespace đồng nghĩa mọi Pod đã được kiểm tra theo mức enforce; cần phân biệt `enforce`, `warn` và `audit`.

Admission policy bổ sung có thể từ chối:

- hostPath trỏ tới Docker/CRI/runtime socket;
- privileged container hoặc capabilities ngoài danh sách;
- Pod có host namespace không được phê duyệt;
- container chạy trong namespace ứng dụng nhưng mount socket quản trị node;
- workload không đáp ứng seccomp/LSM baseline theo nền tảng.

RBAC cần hạn chế ai được tạo/sửa Pod, DaemonSet, StatefulSet, Job và policy. Nếu một user không được quyền đọc socket nhưng có quyền tạo Pod mount socket và cấp group phù hợp, user đó vẫn có thể mở đường tới daemon. Vì thế phải kiểm soát **quyền khai báo workload**, không chỉ quyền file ở host.

### 9.4. Cơ chế thay thế cho workload cần điều khiển Kubernetes

Nếu ứng dụng cần tạo hoặc quan sát workload Kubernetes, dùng Kubernetes API với ServiceAccount và RBAC tối thiểu thường phù hợp hơn việc mount Docker socket. Hãy giới hạn:

- Namespace đích và resource types.
- Verbs cần thiết như get/list/watch/create/update/delete; không cấp mọi verb mặc định.
- Tên resource hoặc phạm vi đối tượng nếu policy hỗ trợ.
- Token audience, thời gian sống và cách rotate.
- Admission policy, audit và network path tới API server.

Một controller chuyên dụng có thể cung cấp chức năng hẹp hơn cho ứng dụng. Không cấp cluster-admin cho service chỉ vì nó cần đọc trạng thái một vài Pod.

## 10. Thay thế Docker socket bằng giao diện có phạm vi hẹp

Trước khi mount socket, hãy viết rõ **tác vụ nghiệp vụ**. “Cần Docker” thường chưa đủ cụ thể để cấp quyền daemon.

| Nhu cầu | Phương án nên đánh giá | Kiểm soát cần giữ |
| --- | --- | --- |
| Ứng dụng cần biết trạng thái của chính mình | Health endpoint, metrics hoặc downward API | Chỉ xuất dữ liệu cần thiết; không cần daemon API |
| Controller cần tạo/sửa Kubernetes resource | Kubernetes API với ServiceAccount/RBAC hẹp | Namespace, resource, verb, admission và audit |
| CI cần build image | Builder chuyên dụng/BuildKit phù hợp hoặc dịch vụ build cô lập | Cách ly job, build secrets, cache, network, provenance |
| CI cần push image | Registry credential chỉ push vào repository được giao | Token ngắn hạn, scope hẹp, audit và tag policy |
| Agent cần theo dõi runtime | Telemetry/agent có quyền đọc giới hạn, xuất dữ liệu đã lọc | Không cấp quyền điều khiển daemon nếu chỉ cần quan sát |
| Ứng dụng cần một hành động quản trị cụ thể | API trung gian/controller cung cấp đúng hành động | Xác thực caller, kiểm tra input, authorization và audit |
| Node agent cần quản lý runtime thật sự | Thành phần hạ tầng chuyên biệt trên node pool phù hợp | Quyền cao có phê duyệt, hardening, giám sát và kế hoạch khôi phục |

### 10.1. Builder chuyên dụng không tự động an toàn

Các công cụ build có thể chạy theo mô hình daemon, daemonless, rootless hoặc dịch vụ từ xa. Cần so sánh **quyền kernel**, cách xử lý build context, cache, secret, network, mount và sự cô lập giữa các job. Một builder không dùng Docker socket vẫn có thể có quyền ghi workspace, truy cập token hoặc tải dependency không tin cậy.

### 10.2. API trung gian phải có authorization thật

Nếu một ứng dụng cần “restart một workload” hoặc “đọc trạng thái container”, API trung gian nên:

- Xác thực từng caller và ràng buộc với identity cụ thể.
- Chỉ cung cấp những hành động cần thiết; không expose endpoint proxy tổng quát.
- Kiểm tra namespace/resource/owner và tham số đầu vào.
- Ghi audit ai yêu cầu, đối tượng nào, kết quả và thời điểm.
- Không trả environment, secret, log nhạy cảm hoặc cấu hình host nếu không cần.
- Có rate limit, timeout, xử lý lỗi và quy trình thu hồi quyền.

Một proxy cho phép mọi endpoint Docker API trừ vài endpoint bị cấm thường khó review hơn một service chỉ cung cấp một số hành động nghiệp vụ cố định.

## 11. Quan sát quyền socket và membership theo cách chỉ đọc

Mục tiêu của bài thực hành là thu thập bằng chứng **ai có thể truy cập socket, socket thuộc daemon nào và đường nào trao quyền**, không thử gửi API request quản trị. Chỉ thực hiện trên máy lab hoặc host mà bạn được phép kiểm tra.

### 11.1. Xác định socket có tồn tại và đọc metadata

~~~sh
SOCKET=/var/run/docker.sock

if [ -S "$SOCKET" ]; then
  echo "Unix socket found"
  ls -l "$SOCKET"
  stat -c 'type=%F mode=%a uid=%u gid=%g path=%n' "$SOCKET"
else
  echo "No socket at the common rootful path"
fi
~~~

**Cách diễn giải:**

- `-S` kiểm tra đường dẫn là Unix socket theo shell hỗ trợ; không kết nối daemon.
- `stat` cung cấp numeric UID/GID và mode tại thời điểm đọc.
- Nếu socket không có, endpoint có thể nằm ở đường khác, daemon có thể không chạy, hoặc máy dùng rootless/remote/runtime khác.
- Nếu symlink hoặc ACL xuất hiện, cần xem đúng đích và quyền thực tế; không chỉ dựa vào tên file.

### 11.2. Xem quyền traverse và ACL

Trên Linux có các công cụ tương ứng:

~~~sh
# Xem quyền của các thư mục cha và chính socket.
namei -l /var/run/docker.sock

# Xem ACL nếu công cụ được cài và có quyền đọc.
getfacl -p /var/run/docker.sock
~~~

`namei` giúp phát hiện một thư mục cha không cho phép traverse dù socket có mode cho group. `getfacl` có thể cho biết quyền bổ sung ngoài mode bits; nếu không có ACL entry riêng, kết quả vẫn có thể hữu ích để hiểu default/mask. Không sửa ACL trong bài thực hành.

### 11.3. Kiểm tra danh tính process và group

~~~sh
# User hiện tại và supplementary groups trong session hiện tại.
id

# Tra numeric GID nếu group database có tên tương ứng.
getent group docker

# Xem group trong /proc của một PID được phép đọc.
grep -E '^(Uid|Gid|Groups):' /proc/$$/status
~~~

**Điều cần so sánh:** numeric GID của socket với primary/supplementary GID của process thực hiện tác vụ. Tên `docker` trong image không thay thế phép so sánh này. Nếu process là systemd service, CI runner hoặc container, `id` trong terminal của người điều tra không nhất thiết là danh tính của process đó; cần lấy metadata của đúng PID/service/container bằng nguồn được cấp phép.

### 11.4. Kiểm tra endpoint client mà không gửi request quản trị

~~~sh
# Liệt kê và chọn Docker context hiện tại.
docker context ls
docker context show

# Chỉ xác định biến endpoint có được đặt hay không, không in giá trị.
if [ -n "$DOCKER_HOST" ]; then
  echo "DOCKER_HOST is set"
else
  echo "DOCKER_HOST is not set"
fi
~~~

Các lệnh context đọc cấu hình client và không cần chạy thao tác tạo/xóa tài nguyên. Tuy nhiên endpoint có thể chứa tên máy nội bộ; lọc thông tin trước khi chia sẻ. Tránh in toàn bộ thư mục Docker config nếu chưa kiểm tra nội dung vì một số file có thể chứa credential helper metadata hoặc thông tin truy cập.

Nếu được ủy quyền và cần xác minh daemon mode, owner hạ tầng có thể cung cấp output đã lọc từ Docker info/service metadata. **Không cần** người học thử `docker run` hoặc gọi API để chứng minh group có quyền.

### 11.5. Mẫu bảng kiểm kê

| Trường | Ví dụ dạng dữ liệu | Câu hỏi |
| --- | --- | --- |
| Endpoint | Unix path, SSH context hoặc TCP/TLS host | CLI điều khiển daemon nào? |
| Daemon identity | UID/process owner và rootful/rootless | Daemon có quyền host tới đâu? |
| Socket type/path | Unix socket, symlink, runtime socket | Socket thực nằm ở đâu, có được mount vào Pod không? |
| Owner/mode | Numeric UID/GID, mode bits | Principal nào có thể kết nối? |
| ACL/parent permissions | ACL và traverse path | Có đường quyền bổ sung nào? |
| Process identity | UID/GID/Groups | Process thực tế có GID phù hợp không? |
| Group membership | User, service, runner, container | Ai được cấp group, vì sao, thời hạn? |
| API authorization | Plugin/proxy hoặc cơ chế tương đương | Có giới hạn method/endpoint được kiểm chứng không? |
| Network exposure | Interface, firewall, TLS, SSH | Có remote access và caller nào? |
| Workload mounts | Docker/Pod volume spec | Socket được cấp cho container/CI nào? |
| Audit | Group changes, socket access, daemon events | Có thể truy ra ai đã thao tác? |

Không điền giá trị giả vào báo cáo thực tế. Ghi `không tồn tại`, `không được phép đọc` hoặc `chưa xác minh` khi phù hợp.

## 12. Mô hình hóa rủi ro và ví dụ tình huống

### 12.1. Kịch bản A — Developer được thêm vào group docker

**Bối cảnh:** một developer cần chạy container trên máy Linux. Để giảm bước phê duyệt, nhóm vận hành thêm user vào group `docker` trên host có daemon rootful.

- **Điểm vào:** tài khoản developer bị chiếm hoặc mã người dùng chạy bị điều khiển.
- **Điều kiện:** user có thể kết nối socket daemon rootful; daemon không có authorization scope đủ hẹp.
- **Tài sản:** filesystem, workload, image, network, volume và secrets trong phạm vi daemon quản lý.
- **Bằng chứng:** socket mode/GID, membership, daemon identity, Docker context, audit.
- **Kiểm soát:** không cấp group rộng theo thói quen; dùng môi trường dev cô lập, runner/daemon riêng hoặc API phục vụ đúng nhu cầu.

### 12.2. Kịch bản B — CI job từ pull request dùng chung Docker socket

**Bối cảnh:** CI chạy script build từ pull request, trong khi runner có mount Docker socket rootful và credential registry.

- **Điểm vào:** mã nguồn, dependency hoặc script build không tin cậy.
- **Điều kiện:** job có thể thực thi mã và gọi daemon; credential hoặc workspace khác cùng nằm trong phạm vi ảnh hưởng.
- **Tài sản:** host runner, registry token, signing identity, cache và artifact phát hành.
- **Bằng chứng:** workflow permissions, runner labels, mount/socket, group/process identity, token scope và audit.
- **Kiểm soát:** tách PR khỏi release, builder cô lập, runner ngắn hạn, token hẹp, provenance/SBOM và xác minh artifact.

### 12.3. Kịch bản C — Pod mount socket của node

**Bối cảnh:** một Pod ứng dụng khai báo hostPath tới `/var/run/docker.sock`, process được thêm GID trùng group socket.

- **Điểm vào:** lỗ hổng ứng dụng hoặc workload identity bị lạm dụng.
- **Điều kiện:** node có Docker daemon rootful, socket được mount, process kết nối được và API chấp nhận request.
- **Tài sản:** daemon, node và workload khác.
- **Bằng chứng:** Pod spec, node runtime, socket owner/mode, process Groups, admission/RBAC và audit.
- **Kiểm soát:** chặn socket hostPath trong namespace ứng dụng, dùng CRI/API trung gian đúng nhu cầu, giới hạn người tạo Pod và giám sát ngoại lệ.

### 12.4. Kịch bản D — Socket proxy chỉ lọc một phần API

**Bối cảnh:** tổ chức triển khai proxy với nhãn “read-only” nhưng allowlist endpoint chưa được review đầy đủ.

- **Điểm vào:** ứng dụng có thể gửi request tới proxy.
- **Điều kiện:** proxy cho phép endpoint nhạy cảm hoặc có đường truy cập socket gốc khác.
- **Tài sản:** metadata container, logs, environment, mount paths hoặc daemon actions tùy endpoint.
- **Bằng chứng:** proxy config/version, request logs, network path, allowlist và quyền của proxy process.
- **Kiểm soát:** thiết kế API hẹp, allowlist endpoint/method, xác thực client, chặn socket gốc, test bypass và rà soát dữ liệu trả về.

### 12.5. Xếp ưu tiên

| Tình huống | Ưu tiên rà soát | Lý do |
| --- | --- | --- |
| Pod ứng dụng public mount socket rootful của node | **Cấp thiết** | Có đường nối từ lỗi app tới daemon quản trị host |
| CI nhận mã không tin cậy và dùng daemon rootful chung | **Cấp thiết** | Build code có thể ảnh hưởng host runner và chuỗi cung ứng |
| Developer được cấp group docker trên host production | **Cao** | Quyền quản trị daemon rộng, cần xác minh nghiệp vụ và audit |
| Socket proxy có allowlist rõ, test và audit đầy đủ | **Theo bối cảnh** | Cần đánh giá bypass, endpoint đọc nhạy cảm và thay đổi API |
| Rootless daemon riêng cho một user/runner ngắn hạn | **Theo bối cảnh** | Giảm phạm vi host nhưng vẫn phải bảo vệ dữ liệu/credential của user |

Đây là ví dụ định hướng. Mức ưu tiên thực tế phụ thuộc độ nhạy cảm của host, số workload dùng chung, mức tiếp cận, quyền daemon và khả năng khôi phục.

## 13. Quản lý vòng đời quyền và giám sát

Quyền thành viên group, socket mount và endpoint từ xa đều có thể tồn tại lâu hơn mục đích ban đầu. Một quyền tạm để debug có thể trở thành quyền thường trực nếu không có owner, ngày hết hạn và bước thu hồi. Quản trị an toàn cần **cấp quyền có lý do, xác minh hiệu lực, giám sát thay đổi và thu hồi có kiểm chứng**.

### 13.1. Trước khi cấp quyền

1. Xác định tác vụ cụ thể mà người dùng/service cần thực hiện.
2. Kiểm tra có phương án ít quyền hơn không: API Kubernetes hẹp, builder chuyên dụng, agent đọc metadata, môi trường dev tách biệt.
3. Xác định daemon rootful/rootless, host/endpoint, dữ liệu và workload nằm trong phạm vi daemon.
4. Ghi principal, owner phê duyệt, phạm vi, thời hạn và lý do.
5. Xác định audit log, cách phát hiện sử dụng bất thường và quy trình thu hồi.

### 13.2. Trong thời gian được cấp

- Theo dõi thay đổi membership group `docker` và quyền sudo liên quan Docker.
- Theo dõi owner, GID, mode, ACL và symlink của socket.
- Theo dõi các container/Pod/CI job mount Docker hoặc CRI socket.
- Theo dõi Docker context, remote endpoint, listener TCP/TLS và client certificate được cấp/thu hồi.
- Rà soát các request quản trị bất thường, thay đổi network/volume, container privileged và mount host.
- Kiểm soát log daemon/CI để có thể liên kết principal, pipeline, request và artifact.

Không phải mọi daemon đều ghi audit đầy đủ từng API request. Nếu log không đủ, cần xác định giới hạn đó trong threat model và bổ sung telemetry hoặc proxy phù hợp; đừng khẳng định có giám sát chỉ vì Docker daemon có log vận hành.

### 13.3. Thu hồi quyền

Khi người dùng/service không còn nhu cầu:

1. Gỡ quyền ở nguồn quản lý danh tính/group/ACL và kiểm tra numeric GID/ACL trên socket.
2. Dừng hoặc tạo lại session/service/container có credentials cũ theo kế hoạch; group membership đã đổi không tự cập nhật process đang chạy.
3. Kiểm tra container/Pod/runner còn bind mount socket hoặc giữ kết nối daemon không.
4. Thu hồi SSH key, TLS client certificate, token hoặc credential từ xa đã cấp cho endpoint.
5. Xác minh endpoint/proxy/daemon policy và audit sau thay đổi.
6. Cập nhật inventory quyền và đóng ngoại lệ theo owner.

Thay mode socket không nhất thiết ngắt ngay một kết nối đã thiết lập. Khi nghi quyền bị lạm dụng, cần xem phiên/kết nối hiện có, container còn chạy và quyền khác của principal; chỉ xóa group membership chưa đủ để kết luận rủi ro đã được loại bỏ.

### 13.4. Dấu hiệu cần điều tra

- User/service mới được thêm vào group `docker` mà không có change record.
- Socket chuyển từ owner/group/mode dự kiến sang quyền rộng hơn, ví dụ cho phép nhiều user kết nối.
- Một Pod ứng dụng hoặc CI job mới mount Docker/CRI socket.
- Runner từ pull request không tin cậy được cấp daemon rootful hoặc credential release.
- Docker daemon mở TCP listener ngoài mạng quản trị được duyệt hoặc thay đổi client certificate.
- Một context/endpoint mới trỏ tới host production mà không có owner rõ ràng.
- Daemon log/telemetry ghi nhận thay đổi container, volume, network hoặc quyền quản trị ngoài thời gian triển khai.
- Proxy authorization policy thay đổi, chuyển sang allow-all hoặc mất audit.

Tín hiệu riêng lẻ có thể là hoạt động hợp lệ. Cần đối chiếu người thực hiện, ticket, pipeline, node, thời điểm, workload và phạm vi API trước khi kết luận.

## 14. Ứng phó khi nghi Docker socket hoặc group bị lạm dụng

### 14.1. Mục tiêu ứng phó

Khi một principal không phù hợp có quyền daemon rootful, giả định phạm vi ảnh hưởng có thể vượt khỏi container mà principal đó đang chạy. Cần xác định **daemon nào, host nào, tài nguyên nào và credential nào** có thể đã bị tác động. Không chỉ kiểm tra riêng ứng dụng nghi ngờ.

### 14.2. Trình tự xử lý

1. **Khoanh phạm vi:** xác định user/service/runner, endpoint, daemon identity, host, thời gian, socket path và các workload có quyền truy cập.
2. **Bảo toàn bằng chứng:** lưu metadata socket/group/ACL, Pod/runner spec, daemon logs/events, CI audit, registry events, image digest, network telemetry và thay đổi host theo chính sách.
3. **Hạn chế truy cập mới:** phối hợp owner để thu hồi group/ACL/token/certificate, chặn remote endpoint hoặc loại bỏ socket mount trái phép; cân nhắc phiên/kết nối đã tồn tại.
4. **Đánh giá hành động daemon:** kiểm tra container/image/volume/network mới hoặc thay đổi bất thường, mount host, file hệ thống, credential và workload lân cận.
5. **Đánh giá chuỗi cung ứng:** nếu CI/runner bị ảnh hưởng, xác định image đã push, tag/digest, SBOM/provenance, signing identity và deployment downstream.
6. **Khôi phục:** xoay vòng credential có nguy cơ lộ; tái tạo runner/node từ nguồn tin cậy khi mức tin cậy host không còn đảm bảo; triển khai lại image đã xác minh và kiểm tra toàn vẹn dữ liệu.
7. **Xác minh:** chứng minh quyền socket đã bị loại khỏi workload không cần, group membership/remote access đã được rà soát, audit hoạt động và admission ngăn cấu hình tái diễn.
8. **Cập nhật threat model:** ghi nguyên nhân gốc, đường quyền, tài sản ảnh hưởng, owner, thời gian xử lý và kiểm soát ngăn tái diễn.

### 14.3. Khi nào phải coi host có thể đã mất độ tin cậy?

Nếu daemon rootful đã thực hiện các hành động ngoài ý muốn hoặc bị principal không tin cậy điều khiển, không thể mặc định filesystem, workload và credential của host vẫn nguyên vẹn. Tùy bằng chứng, tổ chức có thể cần cô lập node, thay node từ image chuẩn, xoay vòng secrets/keys, kiểm tra registry và xác minh các host/workload khác dùng chung credential.

**Không tự ý** restart Docker daemon, xóa container/volume, sửa mode socket hoặc xóa log khi chưa có kế hoạch ứng phó. Các thao tác đó có thể làm gián đoạn workload và phá hủy bằng chứng. Việc cô lập hoặc thay node phải phối hợp với nhóm vận hành và yêu cầu sẵn sàng dịch vụ.

## 15. Những hiểu nhầm thường gặp

| Nhận định sai | Giải thích đúng |
| --- | --- |
| “Group docker chỉ giúp chạy CLI mà không cần sudo.” | Trên daemon rootful, group thường cho quyền API quản trị rộng và được coi là quyền host rất cao. |
| “Docker group là role chỉ đọc.” | Group thường chỉ quyết định kết nối socket; không tự giới hạn endpoint/method. |
| “Tên group docker trong image là đủ.” | Kernel kiểm tra numeric GID/credentials; phải so sánh GID socket và process. |
| “Process non-root không thể điều khiển daemon rootful.” | Nếu process có quyền kết nối socket/API, daemon vẫn thực hiện request bằng quyền của daemon. |
| “Mount socket read-only khiến API chỉ đọc.” | Read-only filesystem mount không giới hạn giao thức/API operations. |
| “Socket là file, nên chỉ cần chmod.” | Socket là kênh IPC tới dịch vụ đặc quyền; mode/ACL chỉ là một phần của authorization. |
| “Docker context local luôn trỏ daemon local.” | Context/DOCKER_HOST có thể chọn SSH hoặc remote TCP/TLS endpoint. |
| “TLS nghĩa là client không có quyền cao.” | TLS xác thực và bảo vệ kênh; quyền API còn tùy daemon và authorization. |
| “Rootless Docker không còn rủi ro.” | Nó thu hẹp quyền host của daemon nhưng vẫn quản lý dữ liệu và workload của user. |
| “Userns-remap làm group docker không còn nhạy cảm.” | Daemon rootful vẫn có quyền host; socket access vẫn là quyền API daemon. |
| “Không có docker.sock thì runtime socket khác an toàn.” | CRI/containerd/kubelet socket cũng có thể là giao diện quản trị nhạy cảm. |
| “Kubernetes RBAC tự hạn chế Docker socket.” | RBAC quản lý Kubernetes API; socket daemon là giao diện riêng, cần kiểm soát hostPath và runtime. |
| “Docker daemon log đủ để biết mọi API request.” | Độ chi tiết audit phụ thuộc cấu hình; cần xác định coverage và bổ sung telemetry khi thiếu. |
| “Xóa user khỏi group là thu hồi mọi quyền ngay.” | Process/session và kết nối socket hiện có có thể còn tồn tại; phải xác minh và thu hồi đầy đủ. |

## 16. Câu hỏi ôn tập có giải thích

**1. Docker CLI và Docker daemon khác nhau như thế nào?**  
CLI là client gửi yêu cầu; daemon là dịch vụ thực hiện thao tác quản lý container và tài nguyên. Quyền API được quyết định ở endpoint/daemon và các cơ chế authorization, không chỉ bởi tên lệnh.

**2. Vì sao group docker trên host rootful được xem là đặc quyền cao?**  
Vì membership thường cho phép kết nối Docker socket, qua đó gửi API request tới daemon chạy root. Daemon có thể quản lý các tài nguyên host trong phạm vi quyền của nó.

**3. Socket mode `0660` có nghĩa gì?**  
Ví dụ này cho owner và group quyền đọc/ghi, không cấp quyền cho others. Với Unix stream socket trên Linux, quyền ghi thường liên quan khả năng connect; cần xem thư mục cha, ACL, LSM và cấu hình thật.

**4. Vì sao numeric GID quan trọng hơn tên group?**  
Kernel kiểm tra UID/GID số. Tên group trong image chỉ là ánh xạ hiển thị; nếu GID không khớp owner group của socket, membership theo tên không tự cấp quyền.

**5. Một process đã chạy có tự nhận group mới sau khi database group thay đổi không?**  
Không. Credentials/group list thường được thiết lập lúc tạo process/session; cần quản lý session/service/container và xác minh process thực tế.

**6. Mount Docker socket với `readOnly: true` có ngăn request tạo/sửa tài nguyên không?**  
Không. Nó không biến Docker API thành giao thức chỉ đọc. Cần bỏ socket hoặc dùng authorization/proxy hẹp đã được kiểm chứng.

**7. Rootless Docker khác userns-remap thế nào?**  
Rootless chạy daemon dưới user không đặc quyền; userns-remap thường vẫn giữ daemon rootful nhưng ánh xạ UID/GID container sang dải ID khác trên host. Quyền socket rootful vẫn nhạy cảm.

**8. TLS/mTLS có tự giới hạn quyền Docker API không?**  
Không. TLS bảo vệ và xác thực kết nối; cần authorization để giới hạn request và principal.

**9. Vì sao không nên mount CRI/containerd socket thay cho Docker socket?**  
Các socket runtime là giao diện quản trị hạ tầng và có thể cho phép điều khiển container/node. Thay endpoint không làm mất rủi ro đặc quyền.

**10. Một CI job từ pull request dùng Docker socket rootful có thể ảnh hưởng những gì?**  
Tùy runner/daemon, job có thể tác động host runner, workspace, cache, credentials và artifact. Cần tách mã không tin cậy khỏi release và cô lập builder.

**11. Nếu cần ứng dụng đọc trạng thái Pod, phương án nào thường phù hợp hơn socket?**  
Kubernetes API với ServiceAccount và RBAC tối thiểu, hoặc API/metrics chuyên biệt chỉ cung cấp dữ liệu cần thiết.

**12. Sau khi thu hồi group membership, cần xác minh thêm gì?**  
Process/session cũ, container còn chạy, socket mounts, kết nối đã mở, ACL, remote credentials và audit; thay đổi group database không tự chấm dứt mọi đường truy cập hiện có.

## 17. Checklist bảo vệ Docker socket và host

Trước khi chấp nhận một user, service, Pod hoặc CI runner truy cập Docker daemon, hãy xác nhận:

- **Endpoint:** xác định đúng daemon local/remote, rootful/rootless, context, SSH/TLS và đường socket thực.
- **Owner/group:** ghi numeric UID/GID, mode, ACL, thư mục cha, symlink và cơ chế socket activation.
- **Principal:** biết user/service/runner, primary GID, supplementary groups, sudo và danh tính process đang chạy.
- **Nhu cầu:** có tác vụ cụ thể, owner và thời hạn; đã đánh giá API hẹp hơn hoặc không cần daemon.
- **Socket mounts:** không mount Docker/CRI socket vào ứng dụng hoặc job không tin cậy; có admission ngăn hostPath/socket trái phép.
- **Authorization:** nếu dùng proxy/plugin, allowlist endpoint/method được review, test bypass, bảo vệ proxy và audit.
- **Remote access:** không mở API không xác thực; TLS/SSH, firewall, certificate/key lifecycle và quyền daemon được kiểm soát.
- **Rootless/remapping:** phân biệt đúng hai mô hình; đánh giá dữ liệu/credential của user daemon vẫn có thể bị tác động.
- **CI/CD:** tách PR khỏi release, runner cô lập, token registry/signing/deploy riêng, SBOM/provenance và kiểm chứng artifact.
- **Kubernetes:** ưu tiên API ServiceAccount/RBAC cho workload; bảo vệ hostPath, socket runtime và quyền tạo Pod.
- **Monitoring:** theo dõi group changes, socket permission/mounts, daemon endpoints, API activity và drift policy.
- **Recovery:** có quy trình thu hồi quyền, kiểm tra session/socket còn mở, xoay credential, tái tạo host/runner khi cần và xác minh lại.

### Kết luận

**Nhóm docker là cơ chế cấp quyền kết nối, còn Docker daemon là dịch vụ thực hiện hành động bằng quyền của chính nó.** Trên daemon rootful, quyền truy cập socket vì vậy có thể tương đương quyền quản trị host ở mức rất cao. Numeric GID, ACL, mount socket, Docker context, rootless mode và remote credentials đều ảnh hưởng đường quyền thực tế.

Trong DevSecOps, cách bảo vệ hiệu quả là không trao daemon socket cho workload không cần; dùng API/service có phạm vi hẹp, tách CI không tin cậy khỏi release, quản lý membership như quyền quản trị, kiểm soát socket/runtime endpoint trên Kubernetes và duy trì audit/incident response. **Chỉ ghi nhận một quyền là an toàn khi đã xác định principal, endpoint, phạm vi API, host chịu ảnh hưởng và bằng chứng kiểm soát đang được thực thi.**

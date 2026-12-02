# Namespace và các phạm vi được cách ly trong Linux

Trong Docker, một container thường chạy như các tiến trình Linux bình thường nhưng nhìn thấy một **phạm vi tài nguyên riêng**: danh sách tiến trình, giao diện mạng, hostname, điểm gắn hệ thống tệp và một số đối tượng khác. Cơ chế tạo ra các góc nhìn này là **Linux namespaces**. Hiểu namespace giúp giải thích vì sao hai container có thể cùng dùng cổng 80, vì sao PID 1 trong container không nhất thiết là PID 1 trên máy chủ, và vì sao chia sẻ namespace với host làm thay đổi ranh giới cô lập.

Bài này thuộc chương **Kiến trúc Docker** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Trọng tâm là những phạm vi được cách ly bởi kernel Linux, cách Docker Engine sử dụng chúng và cách kiểm tra khi vận hành. Các khái niệm này là nền tảng để học tiếp về image, container, mạng, volume, Dockerfile, BuildKit, Compose, kiểm soát tài nguyên và bảo mật chuỗi cung ứng.

## 1. Namespace là gì và giải quyết bài toán nào?

**Namespace** là một cơ chế của Linux kernel khiến một nhóm tiến trình nhìn thấy một tập đối tượng hoặc cách định danh tài nguyên khác với nhóm tiến trình còn lại. Khi một tiến trình nằm trong *network namespace* riêng, nó có thể thấy các giao diện mạng và bảng định tuyến riêng; khi nằm trong *PID namespace* riêng, nó nhìn thấy hệ thống định danh tiến trình riêng.

Hãy tưởng tượng hai ứng dụng chạy trên một host. Nếu cùng nhìn thấy toàn bộ tiến trình, cấu hình mạng và các mount, một ứng dụng có thể vô tình tác động đến tài nguyên của ứng dụng kia. Namespace giúp phân chia **góc nhìn và tên tài nguyên** cho từng nhóm tiến trình. Tùy loại namespace và cơ chế phân quyền khác, việc tác động qua ranh giới này có thể bị giới hạn.

Một container không tương đương với một namespace duy nhất. Một tiến trình container có thể đồng thời thuộc các namespace kiểu `mnt`, `pid`, `net`, `uts`, `ipc`, `user`, `cgroup` và `time`. Không phải tất cả đều luôn được tạo mới cho mọi container; một số có thể dùng chung với host hoặc container khác theo cấu hình và môi trường chạy.

```mermaid
flowchart TB
    K["Linux kernel dùng chung"]
    subgraph A["Container A: nhóm tiến trình"]
        AP["PID namespace A"]
        AN["Network namespace A"]
        AM["Mount namespace A"]
    end
    subgraph B["Container B: nhóm tiến trình"]
        BP["PID namespace B"]
        BN["Network namespace B"]
        BM["Mount namespace B"]
    end
    K --- A
    K --- B
    S["Tài nguyên dùng chung có chủ đích: mạng, bind mount, volume, kernel"]
    A --- S
    B --- S
```

Sơ đồ chỉ minh họa ba loại namespace tiêu biểu. Các tiến trình vẫn dùng chung một Linux kernel và có thể chia sẻ tài nguyên khi được cấu hình cho phép. **Namespace không phải một máy ảo có kernel riêng** và cũng không tự tạo ra mọi biện pháp bảo vệ cần thiết.

### Ba khái niệm dễ nhầm

| Khái niệm | Tác dụng chính | Ví dụ |
| --- | --- | --- |
| **Namespaces** | Cách ly hoặc ảo hóa phạm vi tài nguyên mà tiến trình nhìn thấy | Container chỉ nhìn thấy PID trong PID namespace của nó |
| **Cgroups** | Theo dõi, điều phối và có thể giới hạn tài nguyên tính toán | Giới hạn bộ nhớ hoặc CPU cho nhóm tiến trình |
| **Quyền và cơ chế bảo vệ** | Quy định thao tác nào được phép thực hiện | Linux capabilities, seccomp, AppArmor/SELinux, quyền file |

Chẳng hạn, **network namespace** cho container một tập giao diện và cổng riêng; nó không tự đặt hạn mức lưu lượng mạng hay ngăn mọi kết nối ra ngoài. **Cgroup namespace** làm thay đổi cách nhìn thấy đường dẫn phân cấp cgroup; nó không phải cơ chế trực tiếp áp giới hạn CPU/RAM.

## 2. Tám loại namespace chính trong Linux

| Loại | Tên thường thấy trong `/proc/.../ns` | Phạm vi được tách biệt | Điều không tự bảo đảm |
| --- | --- | --- | --- |
| Mount | `mnt` | Tập điểm gắn hệ thống tệp và cách nhìn mount | Dữ liệu trong những filesystem được chia sẻ vẫn có thể dùng chung |
| PID | `pid` | Không gian số hiệu tiến trình và khả năng nhìn tiến trình | Không có kernel riêng; tiến trình ở namespace tổ tiên có thể nhìn vào namespace con |
| Network | `net` | Giao diện mạng, địa chỉ IP, route, cổng, nhiều thiết lập mạng | Không mặc định chặn truy cập mạng bên ngoài |
| UTS | `uts` | Hostname và NIS domain name | Không tách địa chỉ IP hoặc DNS |
| IPC | `ipc` | Một số đối tượng giao tiếp liên tiến trình | Không ngăn giao tiếp qua socket mạng hoặc file được chia sẻ |
| User | `user` | Ánh xạ UID/GID và phạm vi áp dụng capabilities | Không tự khiến mọi tiến trình container trở thành không đặc quyền |
| Cgroup | `cgroup` | Góc nhìn đối với cây đường dẫn cgroup | Không tự thiết lập hạn mức CPU hoặc bộ nhớ |
| Time | `time` | Độ lệch một số đồng hồ đơn điệu/boottime | Không cung cấp đồng hồ thời gian thực độc lập |

Các loại namespace được bổ sung qua các phiên bản kernel Linux khác nhau; ví dụ, time namespace xuất hiện muộn hơn những loại cơ bản. Vì thế danh sách hiển thị và khả năng sử dụng phụ thuộc phiên bản kernel, chính sách hệ thống và container runtime.

### 2.1. Mount namespace: mỗi nhóm có cách nhìn hệ thống tệp riêng

Mount namespace cách ly danh sách mount và vị trí chúng xuất hiện trong cây thư mục. Container thường có một **root filesystem** được chuẩn bị từ các lớp image và các mount khác, vì vậy `/` bên trong container khác với `/` của host.

Ví dụ, ứng dụng trong container đọc `/app/config.yaml`. Đường dẫn đó có thể trỏ tới tệp nằm trong image, hoặc tới tệp host được gắn qua bind mount; chỉ nhìn tên đường dẫn không đủ để kết luận dữ liệu đang lưu ở đâu.

```bash
# Quan sát các mount trong container đang chạy tên "app"
docker exec app cat /proc/self/mountinfo

# Xem cấu hình các mount mà Docker đã gắn vào container
docker inspect --format '{{json .Mounts}}' app
```

Hai lệnh trên là ví dụ kiểm tra khi đã có container tên `app`. File `/proc/self/mountinfo` mô tả cách nhìn mount của tiến trình thực thi lệnh. `docker inspect` cho biết các mount được Docker khai báo, nhưng không thay thế toàn bộ thông tin mount của kernel.

**Điểm phân biệt:** namespace cách ly **bảng mount**, còn quyền đọc/ghi dữ liệu phụ thuộc vào filesystem, UID/GID, quyền file, LSM và kiểu mount. Hai container có thể gắn cùng một volume và cùng thấy dữ liệu dù mount namespace của chúng khác nhau. Ngược lại, một thư mục riêng trong lớp ghi của container thường không được chia sẻ tự động. Các chế độ *mount propagation* còn có thể cho phép một số thay đổi mount lan qua các ranh giới được cấu hình.

### 2.2. PID namespace: số hiệu và danh sách tiến trình

PID namespace tạo một không gian đánh số tiến trình. Tiến trình đầu tiên của một PID namespace mới mang **PID 1 trong namespace đó**, nhưng có PID khác khi quan sát từ namespace tổ tiên, chẳng hạn namespace của host Linux.

```text
Host Linux nhìn thấy:         Container A nhìn thấy:
PID 2057  → tiến trình app    PID 1 → tiến trình app
PID 2091  → tiến trình phụ    PID 7 → tiến trình phụ
```

Các số PID chỉ là ví dụ. Một PID namespace có thể nằm lồng trong namespace khác. Tiến trình ở namespace tổ tiên có thể quan sát tiến trình của namespace con khi có đủ quyền, còn tiến trình trong namespace con không thể đơn giản dùng PID để nhìn thấy mọi tiến trình ở tổ tiên.

PID 1 có vai trò đặc biệt trong vòng đời container: nó là tiến trình khởi đầu của PID namespace và cần xử lý tín hiệu, thu gom tiến trình con kết thúc để tránh zombie. Nếu ứng dụng không phù hợp làm PID 1, tùy bài toán có thể dùng một init nhỏ, ví dụ tùy chọn `docker run --init`. Khi PID 1 kết thúc, các tiến trình khác trong cùng PID namespace có thể bị kernel kết thúc trong quá trình namespace đó chấm dứt.

Không nên coi PID namespace là công cụ duy nhất bảo vệ tiến trình: khả năng quan sát và thao tác thực tế còn phụ thuộc quyền và cấu hình. Khi chạy với `--pid=host`, container chia sẻ PID namespace của host Linux, làm thay đổi đáng kể khả năng nhìn thấy tiến trình.

### 2.3. Network namespace: địa chỉ, cổng và định tuyến

Mỗi network namespace có góc nhìn riêng về các giao diện mạng, địa chỉ IP, bảng định tuyến, cổng và nhiều trạng thái mạng. Vì vậy hai container độc lập có thể đều có tiến trình lắng nghe trên **cổng 80 của chính mình** mà không xung đột.

```text
Host: 127.0.0.1:8080 ──(Docker port publish)──> Container A: 0.0.0.0:80
Host: 127.0.0.1:8081 ──(Docker port publish)──> Container B: 0.0.0.0:80
```

Docker thường kết nối network namespace của container với mạng bridge qua một cặp giao diện ảo `veth`, đồng thời cấu hình định tuyến và cơ chế chuyển tiếp/NAT hoặc proxy tùy nền tảng. Việc công bố cổng ra host bằng `-p` là thao tác bổ sung; nó không tự xảy ra chỉ vì ứng dụng lắng nghe ở cổng 80 trong container.

**Phân biệt Docker network với network namespace:** hai container tham gia cùng một Docker bridge network vẫn thường ở **hai network namespace riêng**, có IP riêng. Chúng liên lạc qua hạ tầng mạng ảo. Chỉ khi cấu hình đặc biệt như `--network container:<tên>`, chúng mới dùng chung network namespace.

Với `--network host` trên Linux, tiến trình container dùng network namespace của host, vì vậy không còn không gian cổng riêng. Tùy chọn `-p` không mang ý nghĩa công bố cổng như ở bridge mode. Hành vi cụ thể trên Docker Desktop có thể khác do lớp Linux VM và tính năng tương thích mạng.

### 2.4. UTS namespace: hostname độc lập

UTS namespace tách hostname và NIS domain name. Khi khởi chạy:

```bash
docker run --rm --hostname web-a alpine:3.20 hostname
docker run --rm --hostname web-b alpine:3.20 hostname
```

Kết quả dự kiến lần lượt là `web-a` và `web-b`. Việc đổi hostname trong container không đồng nghĩa đổi hostname của host Linux nếu các tiến trình đang ở UTS namespace riêng và có quyền thích hợp.

**Hostname không phải địa chỉ IP hoặc tên DNS.** Hai container có hostname riêng không có nghĩa chúng được cấu hình để tìm thấy nhau qua DNS. Khả năng tra cứu tên giữa các service thuộc cấu hình mạng và DNS của Docker/Compose.

### 2.5. IPC namespace: đối tượng giao tiếp liên tiến trình

IPC namespace tách các đối tượng **System V IPC** như message queue, semaphore, shared-memory identifier và các POSIX message queue được namespace hỗ trợ. Điều này tránh va chạm định danh IPC giữa các nhóm ứng dụng.

Không phải mọi cơ chế giao tiếp tiến trình đều bị IPC namespace cô lập. Ví dụ, hai container có thể trao đổi qua TCP nếu mạng cho phép, hoặc cùng đọc file/đối tượng được gắn vào cả hai container. Với POSIX shared memory và named semaphore, đường dẫn và mount ở `/dev/shm` cũng là yếu tố quan trọng; mount namespace, cấu hình dung lượng `/dev/shm` và quyền truy cập vẫn có tác dụng.

Docker có các chế độ IPC như namespace riêng, dùng namespace của host (`--ipc=host`) hoặc chia sẻ với container khác khi runtime hỗ trợ. Chỉ chia sẻ khi ứng dụng có yêu cầu giao tiếp cụ thể và hiểu phạm vi dữ liệu sẽ được nhìn thấy.

### 2.6. User namespace: ánh xạ danh tính và quyền

Trong user namespace, UID/GID ở bên trong có thể được **ánh xạ** sang UID/GID khác ở namespace bên ngoài. Ví dụ mang tính minh họa:

```text
Trong user namespace: UID 0      → Trên host: UID 100000
Trong user namespace: UID 1      → Trên host: UID 100001
Trong user namespace: UID 1000   → Trên host: UID 101000
```

Ánh xạ thực tế tùy cấu hình và không phải mọi Docker Engine mặc định đều dùng ánh xạ như ví dụ. Tiến trình có thể có `CAP_SYS_ADMIN` trong **user namespace của nó** nhưng không sở hữu năng lực tương đương trong user namespace khởi đầu của host. Điều đó giúp giảm phạm vi ảnh hưởng của đặc quyền ở nhiều thao tác; tuy nhiên vẫn phải xét quyền đối với file, thiết bị, kernel interface và các namespace liên quan.

Kiểm tra bản đồ danh tính của tiến trình:

```bash
cat /proc/self/uid_map
cat /proc/self/gid_map
```

Trong container, có thể dùng `docker exec <tên-container> cat /proc/self/uid_map`. Nếu các container đều hiện cùng một ánh xạ hoặc cùng inode user namespace, không thể kết luận Docker bị lỗi: với Docker Engine chạy đặc quyền theo cấu hình thông thường, user namespace riêng **không nhất thiết được bật**. Các chế độ *userns-remap* và *rootless Docker* có mô hình sử dụng user namespace, quyền và vận hành khác nhau.

Ngoài ra, chạy ứng dụng với `--user 10001:10001` chỉ chọn UID/GID cho tiến trình; thao tác này **không tự tạo user namespace mới**. Trong vận hành, nên kết hợp người dùng không phải root, capabilities tối thiểu và user namespace khi phù hợp.

### 2.7. Cgroup namespace: cách nhìn phân cấp cgroup

Cgroup namespace làm thay đổi cách tiến trình nhìn thấy vị trí gốc của mình trong cây cgroup, ví dụ nội dung đường dẫn trong `/proc/self/cgroup`. Nó giúp không tiết lộ hoặc không phụ thuộc quá nhiều vào cấu trúc cgroup bên ngoài.

```bash
cat /proc/self/cgroup
```

Điều cần phân biệt:

- **Cgroup namespace** quyết định cách nhìn đối với cây cgroup.
- **Cgroup controllers** thực hiện theo dõi và kiểm soát tài nguyên thực tế, chẳng hạn CPU và bộ nhớ.
- Tùy chọn như `docker run --memory 256m ...` thiết lập giới hạn thông qua cơ chế cgroup của kernel; namespace không phải bộ giới hạn đó.

Cgroup v1 và cgroup v2 khác nhau về cách tổ chức phân cấp và giao diện kiểm soát. Khả năng đặt giới hạn còn phụ thuộc quyền và việc host ủy quyền controllers cho runtime.

### 2.8. Time namespace: độ lệch một số đồng hồ

Time namespace cho phép áp dụng độ lệch đối với các đồng hồ như `CLOCK_MONOTONIC` và `CLOCK_BOOTTIME` trong namespace liên quan, hỗ trợ một số tình huống như checkpoint/restore tiến trình.

Nó **không cung cấp một `CLOCK_REALTIME` riêng** để tự ý đặt giờ lịch trên đồng hồ hệ thống cho từng container. Không nên suy luận rằng mỗi Docker container mặc định có thời gian lịch độc lập, hoặc tự giả định Docker CLI có tùy chọn tiêu chuẩn để chỉnh time namespace.

Khi cần chẩn đoán lệch giờ giữa host và container, hãy kiểm tra đồng hồ của môi trường Linux thực sự chạy Docker, timezone, cách ứng dụng hiển thị thời gian và dịch vụ đồng bộ giờ. Timezone khác nhau không đồng nghĩa kernel có time namespace khác nhau.

## 3. Docker Engine sử dụng namespace như thế nào?

Docker CLI gửi yêu cầu qua Docker Engine API; daemon phối hợp với các thành phần runtime như `containerd` và OCI runtime để chuẩn bị root filesystem, namespace, cgroup và cấu hình tiến trình. Việc tạo hoặc chuyển namespace được thực hiện bởi các cơ chế kernel như `clone`/`clone3`, `unshare` và `setns`, tùy runtime và đường đi thực thi.

```mermaid
flowchart LR
    CLI["docker run"] --> D["Docker Engine"]
    D --> RT["containerd / OCI runtime"]
    RT --> NS["Linux namespaces"]
    RT --> CG["Cgroups"]
    RT --> FS["Root filesystem và mounts"]
    NS --> P["Tiến trình ứng dụng"]
    CG --> P
    FS --> P
```

Từ phía người dùng, `docker run` không chỉ “đặt chương trình trong thư mục khác”. Nó tạo một cấu hình chạy gồm các tiến trình, namespace, tài nguyên và mount phù hợp. Cách các namespace được tạo mới hay chia sẻ có thể thay đổi theo Docker Engine, runtime, tùy chọn khởi chạy và chính sách host.

| Tùy chọn Docker | Tác động cần hiểu |
| --- | --- |
| `--hostname app-1` | Đặt hostname trong UTS namespace mà container sử dụng |
| `--network bridge` hoặc một network do người dùng tạo | Container thường có network namespace riêng, kết nối ra mạng Docker |
| `--network host` | Chia sẻ network namespace của host Linux |
| `--network container:app-1` | Chia sẻ network namespace của container `app-1` |
| `--pid host` | Chia sẻ PID namespace của host Linux |
| `--ipc host` | Chia sẻ IPC namespace của host Linux |
| `--userns host` | Yêu cầu sử dụng user namespace của host trong các cấu hình hỗ trợ |
| `--cgroupns host` | Dùng góc nhìn cgroup namespace của host khi runtime hỗ trợ |

Những tùy chọn trên chỉ thể hiện phần cần thiết cho bài học, không phải danh sách đầy đủ. Trên Docker Desktop dành cho macOS/Windows, Linux container thường chạy bên trong Linux VM; “host namespace” trong các cơ chế Linux liên quan đến môi trường Linux đó và có thể được Docker Desktop cung cấp tính năng tích hợp bổ sung.

### Một namespace có thể được chia sẻ có chủ đích

Khi chạy hai service trên cùng một user-defined Docker network, chúng **không phải** dùng chung network namespace: mỗi service thường có interface/IP riêng và truy cập service khác qua mạng ảo.

Ngược lại, cách cấu hình `--network container:...` khiến hai container dùng một network namespace, vì vậy chia sẻ tập interface, địa chỉ và cổng. Nếu cả hai tiến trình cùng cố lắng nghe trên một IP/cổng giống nhau với cùng giao thức mà không hỗ trợ chia sẻ socket, chúng có thể xung đột cổng. Mối quan hệ này thường xuất hiện ở các mô hình sidecar cần chia sẻ network stack.

Compose cũng hỗ trợ các tùy chọn mạng ở cấp service, trong đó cấu hình `network_mode` có thể thay đổi cách dùng network namespace. Đối với các service ứng dụng thông thường, mạng Compose và DNS service name là cách giao tiếp phổ biến; không cần chia sẻ namespace mạng để các service gọi nhau.

## 4. Quan sát namespace trên Linux

Kernel biểu diễn namespace của tiến trình qua các liên kết trong `/proc/<PID>/ns/`. Khi đọc liên kết, bạn thường thấy chuỗi dạng:

```text
net:[4026533120]
pid:[4026533117]
mnt:[4026533114]
```

Các số trong ví dụ là minh họa. Trên **cùng một kernel**, nếu hai tiến trình có liên kết cùng loại namespace trỏ tới cùng một định danh inode, chúng đang tham chiếu tới cùng đối tượng namespace. Số đó không phải PID, không cố định qua lần chạy mới và không nên dùng để so sánh giữa hai host khác nhau.

Đọc namespace của chính shell Linux:

```bash
ls -l /proc/self/ns
readlink /proc/self/ns/net
readlink /proc/self/ns/pid
readlink /proc/self/ns/mnt
```

Ngoài ra, kiểm tra namespace của một tiến trình cụ thể:

```bash
# Thay 12345 bằng PID thực trên Linux host
ls -l /proc/12345/ns
```

Lưu ý: Docker Desktop chạy Linux container trong môi trường Linux VM. PID được Docker báo cho tiến trình container có thể không tương ứng với PID bạn nhìn thấy trong `/proc` của macOS/Windows host. Với bài tập kiểm tra inode namespace, dùng `docker exec` để chạy lệnh ngay trong container sẽ dễ tái hiện hơn.

### Thực hành: cô lập namespace và chia sẻ có chủ đích

**Điều kiện:** Docker Engine hoặc Docker Desktop đã sẵn sàng; terminal có quyền chạy `docker`; image `alpine:3.20` có thể được tải. Ví dụ chỉ sử dụng container ngắn hạn. Các lệnh đặt tên cố định `ns-a`, `ns-b` và `ns-shared`; nếu các tên đó đang được dùng, hãy chọn tên khác hoặc dọn đúng container thử nghiệm mà bạn sở hữu.

**Bước 1 — Tạo hai container độc lập.**

```bash
docker run -d --name ns-a --hostname node-a alpine:3.20 sleep 600
docker run -d --name ns-b --hostname node-b alpine:3.20 sleep 600
```

**Bước 2 — Quan sát hostname và namespace từ bên trong.**

```bash
docker exec ns-a hostname
docker exec ns-b hostname

docker exec ns-a readlink /proc/self/ns/uts
docker exec ns-b readlink /proc/self/ns/uts

docker exec ns-a readlink /proc/self/ns/pid
docker exec ns-b readlink /proc/self/ns/pid

docker exec ns-a readlink /proc/self/ns/net
docker exec ns-b readlink /proc/self/ns/net
```

Kết quả kỳ vọng: hostname là `node-a`/`node-b`; các định danh namespace `uts`, `pid` và `net` của hai container thường **khác nhau** trong chế độ Docker mặc định. Bạn có thể quan sát tiến trình PID 1:

```bash
docker exec ns-a ps
docker exec ns-b ps
```

Trong mỗi container, `sleep` thường là PID 1; chương trình `ps` thực thi qua `docker exec` có PID riêng. PID hiển thị bên trong không nhất thiết trùng PID trên Linux host.

**Bước 3 — Tạo container thứ ba dùng chung network namespace với `ns-a`.**

```bash
docker run -d --name ns-shared --network container:ns-a alpine:3.20 sleep 600

docker exec ns-a readlink /proc/self/ns/net
docker exec ns-shared readlink /proc/self/ns/net

docker exec ns-a readlink /proc/self/ns/pid
docker exec ns-shared readlink /proc/self/ns/pid
```

Kết quả kỳ vọng: hai giá trị `net:[...]` **giống nhau** vì hai container chia sẻ network namespace. Các giá trị `pid:[...]` thường **khác nhau**, minh họa rằng chia sẻ một loại namespace không đồng nghĩa chia sẻ tất cả namespace.

**Bước 4 — Kiểm tra user namespace và dọn dẹp.**

```bash
docker exec ns-a cat /proc/self/uid_map
docker exec ns-b cat /proc/self/uid_map

docker rm -f ns-shared ns-b ns-a
```

Giá trị `uid_map` có thể trùng nhau; điều đó bình thường khi Docker không sử dụng user namespace riêng cho từng container. Với Docker rootless hoặc cấu hình remap, nội dung ánh xạ có thể khác. Các ví dụ trên giúp quan sát *trạng thái thực tế* thay vì suy đoán từ tên container.

## 5. Các nhầm lẫn thường gặp khi chẩn đoán Docker

| Quan sát | Giải thích thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Hai container đều dùng cổng 80 nhưng không xung đột | Network namespace riêng; xung đột chỉ xuất hiện tại tài nguyên mạng thực sự chia sẻ | So sánh `/proc/self/ns/net` và các cấu hình `-p` |
| Hai container truy cập được nhau nhưng `net:[...]` khác nhau | Cùng nằm trên Docker network, giao tiếp qua mạng ảo | Xem `docker network inspect`, cấu hình Compose và DNS |
| Trong container ứng dụng là PID 1, còn host hiển thị PID khác | PID namespace ánh xạ số PID theo góc nhìn | So sánh `docker exec ... ps` với `docker inspect --format '{{.State.Pid}}' ...` trên Linux Engine host |
| Đổi hostname nhưng không đổi tên DNS | UTS hostname khác tên DNS hoặc network alias | Kiểm tra `hostname`, Docker network và cấu hình phân giải tên |
| Xóa container nhưng file trong volume vẫn còn | Mount namespace khác vòng đời và nơi lưu dữ liệu | Xem mount trong `docker inspect` và danh sách volume |
| Chạy dưới UID 0 nhưng file bind mount báo “permission denied” | Quyền file, ánh xạ user namespace hoặc LSM không phù hợp | Kiểm tra `id`, `uid_map`, quyền file host, chính sách LSM |
| Nhìn thấy ít đường dẫn cgroup nhưng vẫn bị giới hạn RAM | Cgroup namespace chỉ thay đổi góc nhìn, controller vẫn áp giới hạn | Kiểm tra `docker inspect`, `docker stats` và cgroup tương ứng |
| Container báo giờ khác dù dùng chung kernel | Timezone/biểu diễn thời gian, đồng hồ Linux VM hoặc cấu hình ứng dụng | So sánh timezone, epoch và nguồn đồng bộ giờ |

Khi kiểm tra bằng `docker inspect`, hãy nhớ đây là góc nhìn **cấu hình do Docker ghi nhận**. Đối với trạng thái namespace thực của tiến trình, `/proc/<PID>/ns` trên đúng Linux kernel là bằng chứng trực tiếp hơn.

## 6. Giới hạn bảo mật của namespaces

Namespace giảm lượng tài nguyên một tiến trình nhìn thấy, nhưng **không thay thế cơ chế phân quyền và chính sách bảo mật**. Một container có mount namespace riêng vẫn có thể sửa dữ liệu host nếu được bind mount thư mục nhạy cảm với quyền ghi. Một container có network namespace riêng vẫn có thể tạo kết nối ra mạng nếu route và firewall cho phép.

Các ranh giới cần đánh giá đồng thời:

1. **Namespaces:** những tài nguyên nào được tách riêng, những loại nào đang chia sẻ với host hoặc container khác?
2. **UID/GID và capabilities:** tiến trình thực thi với danh tính và đặc quyền nào, có user namespace/remap hay không?
3. **Cgroups:** có giới hạn CPU, bộ nhớ, số lượng tiến trình và các tài nguyên được controller hỗ trợ hay không?
4. **Seccomp và LSM:** syscall và thao tác tài nguyên nào bị hạn chế bởi chính sách?
5. **Mount và thiết bị:** ứng dụng có quyền ghi vào root filesystem, bind mount, volume hoặc truy cập thiết bị nào?
6. **Network policy:** ứng dụng cần được kết nối đến đâu, có phải công bố cổng ra host hay không?

Ví dụ về cấu hình giảm đặc quyền cho **một ứng dụng tương thích**, khi cần áp dụng trong vận hành:

```bash
docker run --rm \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --memory 256m \
  --pids-limit 100 \
  alpine:3.20 true
```

Ví dụ chạy lệnh `true` để minh họa các tùy chọn; ứng dụng thực tế có thể cần mount ghi tạm, một số capability hoặc quyền khác nên phải kiểm thử theo nhu cầu. `--read-only` liên quan root filesystem, `--cap-drop` giảm capabilities, `no-new-privileges` hạn chế leo thang đặc quyền qua thực thi chương trình, còn `--memory` và `--pids-limit` sử dụng cơ chế quản lý tài nguyên phù hợp trên host. Chúng có trách nhiệm khác nhau, không phải các biến thể của namespace.

Đặc biệt thận trọng với `--privileged`, các chế độ chia sẻ host namespace như `--pid=host`, `--network=host`, bind mount nhạy cảm và Docker socket. Các lựa chọn này có thể mở rộng khả năng tương tác với host, nên chỉ dùng khi có lý do kỹ thuật cụ thể. Khi cần ranh giới mạnh giữa những workload không tin cậy lẫn nhau, cần đánh giá thêm lớp VM, sandbox hoặc giải pháp cách ly tương ứng.

## 7. Tự kiểm tra kiến thức

1. Namespace và cgroup khác nhau về mục đích gì? Vì sao chỉ dùng namespace chưa đủ để giới hạn bộ nhớ?
2. Hai container cùng có tiến trình lắng nghe trên cổng 80. Điều kiện nào giúp chúng không xung đột, và trường hợp nào khiến chúng xung đột?
3. Vì sao tiến trình có PID 1 trong container nhưng lại có PID khác khi xem trên Linux host?
4. Bind mount cùng một thư mục vào hai container có mount namespace riêng thì dữ liệu có nhất thiết bị tách biệt không?
5. Vì sao `--user 10001` không đồng nghĩa bật user namespace? `uid_map` giúp quan sát điều gì?
6. Nếu hai container có cùng định danh `net:[...]` nhưng khác `pid:[...]`, bạn rút ra điều gì?
7. Vì sao hostname khác nhau chưa đủ chứng minh hai service có thể tìm thấy nhau bằng DNS?
8. Cgroup namespace có phải tính năng trực tiếp áp `--memory` không? Cơ chế nào làm việc đó?
9. Time namespace có làm cho `CLOCK_REALTIME` trở thành đồng hồ lịch riêng của từng container không?
10. Những rủi ro nào phát sinh khi container dùng `--privileged` hoặc chia sẻ namespace của host?

**Ghi nhớ:** Linux namespaces tổ chức các **phạm vi nhìn thấy tài nguyên** cho tiến trình. Docker kết hợp nhiều namespace với root filesystem, cgroups, phân quyền và cấu hình runtime để tạo môi trường container. Khi thiết kế hoặc gỡ lỗi, phải xác định **loại namespace nào đang riêng, loại nào đang dùng chung**, rồi kiểm tra quyền truy cập và cơ chế mạng/lưu trữ thực tế thay vì giả định mọi container đều cô lập hoàn toàn.

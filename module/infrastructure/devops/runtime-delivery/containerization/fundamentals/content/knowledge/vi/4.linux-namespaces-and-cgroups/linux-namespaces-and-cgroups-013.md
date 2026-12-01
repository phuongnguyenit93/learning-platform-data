# Cơ chế cô lập bằng Linux namespaces và cgroups

## Những thay đổi khi chia sẻ namespace với host hoặc container khác

Linux namespaces tạo các góc nhìn riêng cho tiến trình đối với những tài nguyên như PID, network, mount, IPC, hostname, user và cgroup. Container thường được khởi chạy trong các namespace riêng để giảm sự nhìn thấy và tương tác trực tiếp với host hoặc container khác. Tuy nhiên, trong một số trường hợp, ứng dụng cần chia sẻ một namespace với host hoặc với một container khác. Khi đó, các tiến trình cùng tham gia một không gian tài nguyên và có thể quan sát hoặc sử dụng chung những đối tượng thuộc namespace đó.

Chia sẻ namespace thường được dùng để xây dựng sidecar, công cụ giám sát, debug container, hoặc ứng dụng cần sử dụng network stack của host. Đổi lại, ranh giới cô lập ở phạm vi namespace được chia sẻ sẽ giảm. Một container chia sẻ network namespace có thể dùng chung địa chỉ IP và không gian cổng với container còn lại; container chia sẻ PID namespace có thể quan sát cây tiến trình chung; container chia sẻ mount namespace có thể nhìn thấy cùng cây mount và các thay đổi mount theo propagation.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách image, runtime, namespaces và cgroups phối hợp để đóng gói, cô lập và vận hành ứng dụng. Hiểu tác động của việc chia sẻ namespace giúp lựa chọn đúng mức cô lập cho từng workload, thiết kế giao tiếp giữa các container và đánh giá rủi ro khi cấp quyền truy cập tới tài nguyên của host.

### 1. Chia sẻ namespace có nghĩa là gì?

Một tiến trình Linux luôn thuộc về một namespace cho từng loại tài nguyên có hỗ trợ namespace. Nhiều tiến trình có thể cùng tham gia một namespace. Khi hai container dùng chung một namespace, chúng nhìn thấy cùng góc nhìn đối với loại tài nguyên tương ứng. Điều này không có nghĩa là hai container tự động dùng chung tất cả tài nguyên hoặc cùng một filesystem.

Ví dụ:

- Chia sẻ **network namespace** làm các tiến trình dùng chung interface, địa chỉ IP, bảng route, socket và không gian cổng.
- Chia sẻ **PID namespace** làm các tiến trình xuất hiện trong cùng cây PID và có thể quan sát nhau theo quyền được cấp.
- Chia sẻ **IPC namespace** làm các tiến trình có thể truy cập cùng các đối tượng IPC thuộc namespace đó, chẳng hạn System V IPC và POSIX message queues.
- Chia sẻ **mount namespace** làm các tiến trình nhìn thấy cùng cây mount. Thao tác mount/unmount có thể ảnh hưởng tới góc nhìn của tiến trình khác trong namespace, tùy quyền và mount propagation.
- Chia sẻ **UTS namespace** làm các tiến trình dùng chung hostname và NIS domain name.

Chia sẻ namespace với host nghĩa là container tham gia namespace mà tiến trình trên host đang sử dụng cho loại tài nguyên đó. Chia sẻ với container khác nghĩa là container mới tham gia namespace hiện có của container đích. Một container có thể dùng namespace host cho network nhưng vẫn có PID namespace riêng; các lựa chọn được cấu hình độc lập theo từng loại namespace.

Sơ đồ khái niệm:

```mermaid
flowchart TB
    K[Linux kernel]
    K --> H[Namespace của host]
    K --> N[Namespace riêng của container A]
    N --> A[Container A]
    A --> B[Container B tham gia namespace của A]
    H --> C[Container C tham gia namespace host]
```

Container B và A cùng nhìn một namespace ở loại tài nguyên được chia sẻ. Container C dùng namespace của host cho loại tài nguyên tương ứng. Những namespace còn lại của B và C vẫn có thể độc lập.

### 2. Tác động theo từng loại namespace

| Namespace | Khi chia sẻ với host | Khi chia sẻ với container khác | Tác động chính cần cân nhắc |
|---|---|---|---|
| PID | Container thấy cây tiến trình của host trong PID namespace được tham gia | Các container thấy tiến trình của nhau trong cùng cây PID | Quan sát tiến trình, tín hiệu, quyền truy cập `/proc`, debug và nguy cơ lộ thông tin tiến trình |
| Network | Dùng network stack của host: interface, IP, route, socket và port space | Dùng chung IP, interface và port space của container kia | Xung đột cổng, thay đổi route/interface, localhost dùng chung và giảm ranh giới mạng |
| IPC | Có thể truy cập đối tượng IPC trong namespace của host | Có thể dùng chung shared memory, semaphore và message queue | Rò rỉ dữ liệu IPC, va chạm tên đối tượng và ảnh hưởng lẫn nhau |
| Mount | Nhìn thấy cây mount của host; mount event có thể lan tùy propagation | Nhìn thấy cùng mount tree của container kia | Truy cập filesystem, mount/unmount ảnh hưởng tiến trình khác và nguy cơ tác động host |
| UTS | Dùng hostname và domain name của host | Dùng chung hostname/domain name với container kia | Thay đổi hostname có thể ảnh hưởng tất cả tiến trình cùng namespace |
| User | Dùng ánh xạ UID/GID của host thay vì ánh xạ user namespace riêng | Chia sẻ cùng ánh xạ ID với namespace đích | Quyền root bên trong có thể tương ứng ID đặc quyền trên host nếu không được remap |
| Cgroup | Nhìn thấy phân cấp cgroup theo namespace của host | Nhìn thấy góc nhìn cgroup của namespace được chia sẻ | Lộ thông tin phân cấp tài nguyên; việc chia sẻ góc nhìn không tự cấp quyền quản trị cgroup |
| Time | Dùng góc nhìn đồng hồ của namespace được tham gia | Có thể dùng chung các offset thời gian được cấu hình trong namespace | Thay đổi góc nhìn thời gian có thể ảnh hưởng ứng dụng nhạy cảm với clock |

Tác động thực tế còn phụ thuộc vào user ID, Linux capabilities, quyền filesystem, LSM, seccomp, cấu hình runtime và phiên bản kernel. Việc nhìn thấy một tiến trình hoặc mount không tự động đồng nghĩa có quyền đọc, sửa hoặc kết thúc nó. Tuy nhiên, chia sẻ namespace thường mở rộng khả năng quan sát và tương tác, nên cần đánh giá cùng các quyền bổ sung.

### 3. Chia sẻ PID namespace

PID namespace tạo không gian định danh tiến trình. Khi container có PID namespace riêng, tiến trình đầu tiên thường nhìn thấy mình là PID 1 và cây tiến trình bên trong namespace được tách khỏi host. Nếu dùng PID namespace của host, tiến trình container xuất hiện trong cây PID của host và có thể nhìn thấy nhiều tiến trình host hơn qua `/proc`.

Với Docker, có thể dùng:

```bash
# Tham gia PID namespace của host
docker run --rm --pid=host alpine ps -ef

# Tham gia PID namespace của container đang chạy
docker run --rm --pid=container:app-main alpine ps -ef
```

Lệnh thứ hai giả định container `app-main` tồn tại và runtime hỗ trợ chia sẻ PID namespace theo cú pháp Docker. Container mới có thể nhìn thấy tiến trình của `app-main` và ngược lại trong namespace chung.

**Lợi ích:** công cụ giám sát hoặc debug có thể quan sát tiến trình của workload mà không cần chạy trong cùng filesystem. Một container phụ trợ có thể kiểm tra trạng thái process, thu thập thông tin hoặc hỗ trợ chẩn đoán.

**Đánh đổi:** thông tin tiến trình có thể chứa tên chương trình, command line, trạng thái và metadata nhạy cảm. Tiến trình có đủ quyền có thể gửi tín hiệu tới tiến trình khác; khả năng đó còn phụ thuộc UID/GID, capability như `CAP_KILL`, quy tắc kiểm tra quyền và cơ chế bảo vệ kernel. Khi dùng PID namespace host, công cụ trong container có thể tác động tới tiến trình host nếu được cấp quyền phù hợp.

Một lưu ý quan trọng là tiến trình PID 1 có hành vi đặc biệt về xử lý tín hiệu và thu hồi tiến trình con. Khi nhiều container dùng chung PID namespace, cần xác định tiến trình nào đóng vai trò init và cách các tiến trình con được thu hồi. Không nên giả định mỗi container có PID 1 độc lập khi chúng cùng tham gia một namespace.

Trong Kubernetes, `shareProcessNamespace: true` ở cấp Pod cho phép các container trong Pod chia sẻ PID namespace theo cấu hình nền tảng. Điều này hữu ích cho sidecar giám sát hoặc hỗ trợ debug, nhưng làm tăng mức quan sát chéo giữa các container. Nếu không bật tùy chọn này, không nên mặc định rằng các container trong Pod nhìn thấy cùng cây PID.

### 4. Chia sẻ network namespace

Network namespace cô lập network stack của tiến trình: thiết bị mạng, địa chỉ IP, bảng route, firewall theo namespace, socket và port space. Khi container dùng network namespace host, nó sử dụng trực tiếp network stack của máy chủ. Container không có interface `eth0` riêng theo kiểu bridge mặc định; địa chỉ IP và cổng được dùng là của host.

```bash
# Chạy container trong network namespace của host (Linux)
docker run --rm --network host nginx:alpine

# Chạy container chia sẻ network namespace của container khác
docker run --rm --network container:app-main alpine ip addr
```

Với `--network host`, nếu ứng dụng lắng nghe cổng 8080 thì cổng đó được mở trên network stack của host. Không cần ánh xạ `-p` theo cách bridge thông thường; port publishing không có tác dụng như khi container có network namespace riêng. Nếu một tiến trình khác trên host đã chiếm cổng, ứng dụng trong container có thể không bind được.

Khi dùng `--network container:app-main`, hai container dùng chung IP, interface, route và port space của namespace `app-main`. Chúng có thể giao tiếp qua `localhost`, phù hợp cho sidecar proxy, agent hoặc tiến trình phụ trợ cần kết nối trực tiếp tới ứng dụng chính. Cả hai phải phối hợp phân chia cổng để tránh xung đột.

**Lợi ích:** host networking có thể giảm lớp mạng trung gian trong một số workload cần hiệu năng hoặc truy cập trực tiếp interface host. Chia sẻ network namespace giữa các container giúp sidecar dùng localhost, tránh cấu hình mạng riêng và thuận tiện khi các tiến trình tạo thành một đơn vị dịch vụ.

**Đánh đổi:** container host network mất ranh giới IP riêng, có thể truy cập các dịch vụ đang lắng nghe trên host theo chính sách mạng, và có thể mở cổng trực tiếp trên host. Chia sẻ network namespace với container khác khiến sự cố hoặc cấu hình sai ở một tiến trình có thể ảnh hưởng tất cả tiến trình cùng namespace, chẳng hạn thay đổi route, interface hoặc port binding. Network policy và firewall phải được thiết kế theo namespace chung, không theo giả định mỗi container có địa chỉ riêng.

### 5. Chia sẻ IPC namespace

IPC namespace cô lập một số cơ chế giao tiếp liên tiến trình. Trên Linux, phạm vi này gồm System V IPC identifiers và POSIX message queues; các đối tượng shared memory, semaphore và message queue được tạo trong namespace có thể được tiến trình khác cùng namespace truy cập nếu quyền cho phép.

Docker cung cấp các chế độ như:

```bash
# Dùng IPC namespace của host
docker run --rm --ipc=host alpine ipcs -a

# Dùng IPC namespace của container khác
docker run --rm --ipc=container:app-main alpine ipcs -a
```

Chia sẻ IPC hữu ích khi ứng dụng được thiết kế để trao đổi dữ liệu qua shared memory hoặc semaphore giữa các tiến trình trong nhiều container. Một số workload xử lý dữ liệu lớn có thể dùng shared memory để tránh sao chép dữ liệu nhiều lần.

Rủi ro gồm đọc hoặc sửa dữ liệu IPC nếu quyền cho phép, va chạm tên đối tượng, tiêu thụ tài nguyên IPC chung và ảnh hưởng đến tính ổn định của ứng dụng khác. Khi dùng IPC host, tiến trình container có thể nhìn thấy đối tượng IPC của workload host. Chỉ bật khi có yêu cầu rõ ràng và cấu hình quyền IPC phù hợp.

### 6. Chia sẻ UTS namespace

UTS namespace cô lập hostname và NIS domain name. Mặc định, container có thể được cấp hostname riêng. Nếu container tham gia UTS namespace của host, nó dùng chung hostname/domain name với host. Một thay đổi hostname được thực hiện bởi tiến trình có quyền thích hợp trong namespace đó sẽ được nhìn thấy bởi các tiến trình cùng namespace.

Docker hỗ trợ chế độ host UTS:

```bash
docker run --rm --uts=host alpine hostname
```

Điều này có thể hữu ích cho một số công cụ quản trị cần đọc hostname thật của host. Phần lớn ứng dụng không cần chia sẻ UTS namespace. Nếu workload được cấp `CAP_SYS_ADMIN` hoặc quyền phù hợp để thay đổi UTS, nó có thể làm thay đổi hostname mà các tiến trình host cùng namespace nhìn thấy. Vì vậy, không cấp quyền thay đổi UTS nếu container chỉ cần đọc thông tin.

### 7. Chia sẻ user namespace

User namespace ánh xạ UID/GID bên trong namespace sang UID/GID trên host. Một tiến trình có thể thấy UID 0 bên trong user namespace nhưng được ánh xạ thành một UID không đặc quyền ở host. Cơ chế này giúp triển khai rootless container và giảm tác động khi tiến trình bị xâm nhập.

Nếu container tham gia user namespace của host hoặc tắt user namespace remapping của daemon, các ID tiến trình sử dụng có thể tương ứng trực tiếp với ID trên host. Khi đó, UID 0 bên trong container có thể là root thật trên host nếu tiến trình cũng có quyền/capability phù hợp. Mức quyền cụ thể phụ thuộc rootful hay rootless daemon, mapping và các capability được cấp.

Ví dụ Docker khi daemon bật user namespace remapping:

```bash
# Dùng ánh xạ user namespace mặc định của daemon
docker run --rm alpine id

# Yêu cầu container dùng user namespace của host thay vì mapping mặc định
docker run --rm --userns=host alpine id
```

`--userns=host` thay đổi ánh xạ user namespace theo cấu hình Docker; hành vi chính xác phụ thuộc daemon và phiên bản engine. Không dùng tùy chọn này chỉ để tránh sửa quyền file. Hãy kiểm tra UID/GID mapping, quyền volume và quyền của tiến trình trên host trước khi triển khai.

### 8. Chia sẻ cgroup namespace

Cgroup namespace kiểm soát góc nhìn của tiến trình đối với phân cấp cgroup. Trong namespace riêng, đường dẫn cgroup mà tiến trình nhìn thấy thường được trình bày tương đối từ gốc cgroup của container. Khi dùng cgroup namespace host, tiến trình có thể nhìn thấy cây cgroup theo góc nhìn của host.

```bash
# Dùng cgroup namespace của host trên nền tảng hỗ trợ
docker run --rm --cgroupns=host alpine cat /proc/self/cgroup

# Dùng cgroup namespace riêng (nếu runtime/daemon hỗ trợ)
docker run --rm --cgroupns=private alpine cat /proc/self/cgroup
```

Cgroup namespace chủ yếu thay đổi cách nhìn thấy phân cấp cgroup; nó không tự cấp quyền điều khiển mọi cgroup và không thay thế giới hạn tài nguyên. CPU, memory, PID và I/O vẫn được quản lý bằng cgroups và cấu hình runtime. Nếu chia sẻ góc nhìn host, thông tin về workload khác có thể dễ quan sát hơn. Các thao tác thay đổi cgroup vẫn cần quyền thích hợp, delegation và cấu hình kernel tương ứng.

### 9. Chia sẻ mount namespace

Khi các tiến trình tham gia cùng mount namespace, chúng nhìn thấy cùng mount tree tại thời điểm đó. Thao tác mount hoặc unmount do một tiến trình thực hiện có thể ảnh hưởng đến góc nhìn của tiến trình còn lại trong namespace. Khả năng thực hiện thao tác phụ thuộc quyền, capability, user namespace, mount options và trạng thái filesystem.

Chia sẻ mount namespace với host có rủi ro cao vì tiến trình container có thể nhìn thấy nhiều đường dẫn host hơn. Nếu tiến trình được cấp `CAP_SYS_ADMIN` cùng điều kiện kernel phù hợp, nó có thể thực hiện mount hoặc thay đổi cây mount trong namespace chung. Những thay đổi đó có thể làm ảnh hưởng dịch vụ host và container khác đang dùng namespace đó.

Chia sẻ mount namespace với một container khác thường dùng trong các hệ thống quản lý workload hoặc runtime tùy biến. Tuy nhiên, Docker CLI không cung cấp một tùy chọn `--mount=container:...` tương đương `--network=container:...` cho mọi trường hợp; khả năng tham gia mount namespace phụ thuộc runtime, OCI bundle và công cụ quản lý. Trong OCI Runtime Specification, mục `linux.namespaces` có thể chỉ định `path` tới namespace hiện có để runtime tham gia, nếu runtime và cấu hình cho phép.

Ví dụ về ý tưởng cấu hình OCI (chỉ minh họa phần namespace, không phải file `config.json` hoàn chỉnh):

```json
{
  "linux": {
    "namespaces": [
      {
        "type": "mount",
        "path": "/proc/1234/ns/mnt"
      }
    ]
  }
}
```

Đường dẫn `/proc/1234/ns/mnt` là ví dụ; cần thay bằng namespace đích hợp lệ và bảo đảm tiến trình gọi runtime có quyền tham gia. Khi chia sẻ mount namespace, phải xem xét mount propagation, quyền ghi và những filesystem nhạy cảm đang được gắn.

### 10. So sánh chia sẻ với host và chia sẻ giữa container

| Khía cạnh | Chia sẻ với host | Chia sẻ với container khác |
|---|---|---|
| Phạm vi tài nguyên | Dùng chung tài nguyên thuộc namespace host | Dùng chung tài nguyên thuộc namespace của container đích |
| Mức tiếp xúc | Có thể mở rộng khả năng quan sát/tương tác tới workload và tài nguyên host | Tập trung vào nhóm container có liên quan |
| Tình huống thường gặp | Network host, công cụ giám sát/debug host, agent quản trị | Sidecar proxy, agent giám sát, ứng dụng dùng chung network/PID/IPC |
| Rủi ro chính | Tác động trực tiếp tới host nếu quyền đủ lớn | Lỗi hoặc hành vi không an toàn ở một container có thể ảnh hưởng container cùng namespace |
| Cách giới hạn | Chỉ bật namespace cần thiết, giới hạn capability và quyền host | Giới hạn container tham gia, phân quyền và phối hợp vòng đời |

Không có một chế độ chia sẻ phù hợp cho mọi loại workload. Hãy chọn theo nhu cầu cụ thể của ứng dụng và đánh giá tác động trên từng namespace thay vì dùng một chế độ host chung cho tiện lợi.

### 11. Ví dụ: sidecar dùng chung network namespace

Một dịch vụ web có thể chạy trong container `web`, còn một sidecar proxy hoặc agent chạy ở container `metrics-agent`. Sidecar cần gọi endpoint nội bộ của ứng dụng qua `localhost`, hoặc cần quan sát socket của ứng dụng. Hai container có thể dùng chung network namespace:

```bash
# Khởi chạy container ứng dụng với network namespace riêng
docker run -d --name web nginx:alpine

# Khởi chạy sidecar trong network namespace của container web
docker run --rm --name metrics-agent \
  --network container:web \
  alpine sh -c 'ip addr; sleep 300'
```

Trong ví dụ, `metrics-agent` dùng chung địa chỉ IP và port space với `web`. Nó có thể kết nối tới dịch vụ đang lắng nghe trên `localhost` trong namespace đó. Nếu sidecar cố bind cùng cổng mà Nginx đang dùng, thao tác sẽ thất bại do xung đột cổng.

Hai container vẫn có filesystem riêng. Nếu sidecar cần đọc file cấu hình hoặc log của `web`, phải cấp volume hoặc bind mount phù hợp. Chia sẻ network namespace không tự chia sẻ filesystem, PID hay IPC namespace. Nếu cần quan sát tiến trình, phải cấu hình chia sẻ PID namespace riêng và xem xét rủi ro tương ứng.

### 12. Những câu hỏi cần đặt ra trước khi chia sẻ namespace

1. **Ứng dụng cần chia sẻ chính xác tài nguyên nào?** Chỉ cần localhost, cần thấy tiến trình, dùng chung shared memory hay phải quan sát mount tree?
2. **Chia sẻ với ai?** Host có nhiều workload quan trọng; container đích có vòng đời và chủ sở hữu rõ ràng không?
3. **Tiến trình được cấp quyền gì?** Kiểm tra UID/GID, capabilities, `CAP_SYS_ADMIN`, `CAP_NET_ADMIN`, `CAP_SYS_PTRACE`, quyền socket và LSM.
4. **Có thể thay thế bằng giao tiếp rõ ràng hơn không?** Unix socket, TCP, volume, log collector hoặc metrics endpoint có thể giảm nhu cầu chia sẻ namespace.
5. **Ai chịu trách nhiệm khi namespace chung gặp sự cố?** Một tiến trình có thể chiếm cổng, thay đổi route, tiêu thụ IPC hoặc kết thúc tiến trình khác hay không?
6. **Có theo dõi được thay đổi không?** Cần log, audit, metric và runbook để xác định container nào đã thay đổi tài nguyên chung.
7. **Hành vi có ổn định qua restart/recreate không?** Namespace đích phải tồn tại trước khi container tham gia; cần xác định thứ tự khởi chạy và xử lý khi container chủ bị dừng.

### 13. Nguyên tắc bảo mật và vận hành

- Giữ namespace riêng theo mặc định; chỉ chia sẻ loại namespace mà ứng dụng thực sự cần.
- Ưu tiên chia sẻ giữa các container có cùng mục đích và cùng ranh giới tin cậy thay vì tham gia namespace host.
- Không cấp `--privileged` hoặc `CAP_SYS_ADMIN` chỉ để giải quyết một nhu cầu chia sẻ namespace nhỏ; cấp đúng capability tối thiểu nếu cần.
- Với host network, kiểm soát port binding, firewall và dịch vụ host mà container có thể kết nối.
- Với host PID, đánh giá thông tin tiến trình bị lộ, quyền gửi tín hiệu và khả năng truy cập `/proc`.
- Với IPC, kiểm soát quyền đối tượng shared memory/semaphore và tránh để dữ liệu nhạy cảm tồn tại lâu hơn cần thiết.
- Với mount, giới hạn bind mount, ưu tiên read-only và cấu hình propagation có chủ đích.
- Với user namespace, xác minh UID/GID mapping trên host và quyền truy cập dữ liệu.
- Với cgroup namespace, phân biệt góc nhìn cgroup với quyền quản trị và giới hạn tài nguyên thực tế.
- Ghi rõ namespace được chia sẻ trong cấu hình triển khai, review thay đổi và kiểm thử hành vi khi restart.

Chia sẻ namespace là một công cụ kiến trúc hữu ích khi nhiều tiến trình cần phối hợp trên cùng một tài nguyên kernel. Nó cũng làm thay đổi ranh giới cô lập của container. Khi hiểu rõ loại tài nguyên được chia sẻ, phạm vi quan sát, quyền có thể thực hiện và cách các container phụ thuộc vòng đời lẫn nhau, nhóm có thể thiết kế sidecar và công cụ quản trị hiệu quả mà vẫn giữ được mức cô lập phù hợp cho host và workload.

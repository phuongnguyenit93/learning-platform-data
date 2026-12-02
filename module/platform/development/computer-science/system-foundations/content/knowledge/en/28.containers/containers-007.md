# Người dùng, capabilities, seccomp và giảm đặc quyền

Container giúp đóng gói ứng dụng cùng thư viện và cô lập nhiều workload trên một kernel. Tuy nhiên, container không phải máy ảo có kernel riêng. Các tiến trình trong container vẫn dùng kernel của host, vì vậy cấu hình danh tính, quyền kernel và syscall ảnh hưởng trực tiếp đến mức độ an toàn của host.

Một ứng dụng web chỉ cần đọc cấu hình, nhận kết nối mạng và ghi log. Nếu chạy với UID 0, giữ nhiều Linux capabilities, được phép gọi mọi syscall và có thể ghi vào filesystem của host, một lỗi thực thi mã từ xa có thể mở rộng thành sự cố lớn hơn nhiều so với phạm vi ứng dụng.

Bài này tập trung vào các cơ chế giảm quyền trong Linux container:

- **UID/GID và user namespace:** xác định danh tính tiến trình và ánh xạ danh tính trong container sang host.
- **Rootless container:** chạy runtime và container dưới tài khoản người dùng thông thường, hạn chế phụ thuộc vào daemon có quyền root.
- **Linux capabilities:** chia quyền root truyền thống thành các quyền nhỏ hơn.
- **Seccomp:** lọc các system call mà tiến trình được phép gọi.
- **no_new_privs:** ngăn tiến trình có thêm đặc quyền thông qua một số cơ chế khi thực thi chương trình mới.
- **LSM và cấu hình runtime:** bổ sung kiểm soát truy cập, filesystem, thiết bị và chính sách thực thi.

Các cơ chế này bổ sung cho nhau. Không có một cờ cấu hình riêng lẻ nào biến container thành sandbox hoàn hảo.

## 1. Mô hình đe dọa và nguyên tắc giảm đặc quyền

Trước khi chọn cấu hình, cần xác định điều gì cần bảo vệ và kẻ tấn công có thể làm gì.

Một container có thể chạy mã không đáng tin cậy do:

- Lỗ hổng trong ứng dụng hoặc thư viện.
- Dependency bị thay thế trong quá trình build hoặc phân phối image.
- Người dùng có quyền triển khai chạy lệnh tùy ý trong container.
- Tiến trình xử lý file, request hoặc plugin do bên ngoài cung cấp.
- Bí mật hoặc token bị lộ, cho phép kẻ tấn công tương tác với ứng dụng.

Mục tiêu giảm đặc quyền là giới hạn thiệt hại nếu một tiến trình bị kiểm soát. Ví dụ, nếu ứng dụng chỉ cần bind cổng 8080, đọc thư mục /app và ghi /tmp, nó không cần quyền thay đổi network interface, nạp kernel module, truy cập mọi thiết bị hoặc ghi vào root filesystem.

### Tài sản cần bảo vệ

| Tài sản | Rủi ro khi container có quyền quá rộng |
|---|---|
| Kernel host | Syscall và đường mã kernel có thể bị khai thác. |
| Filesystem host | Bind mount ghi được có thể cho phép sửa file ngoài container. |
| Network host | Quyền network administration có thể thay đổi cấu hình mạng. |
| Process khác | Quyền ptrace hoặc namespace chia sẻ có thể làm lộ dữ liệu tiến trình. |
| Thiết bị | Truy cập device node có thể mở rộng quyền tới phần cứng hoặc kernel interface. |
| Secrets | Token, key và credential có thể bị đọc rồi dùng ngoài phạm vi container. |
| Tài nguyên host | Fork bomb, memory exhaustion hoặc I/O quá mức có thể gây từ chối dịch vụ. |

### Nguyên tắc least privilege

1. Chạy ứng dụng bằng UID/GID không phải root nếu không cần quyền quản trị.
2. Chỉ cấp capabilities thật sự cần thiết.
3. Bật seccomp và LSM profile phù hợp.
4. Đặt no_new_privs để chặn một số đường tăng đặc quyền khi execve.
5. Dùng root filesystem chỉ đọc; chỉ cấp writable mount cho đúng thư mục dữ liệu.
6. Không chia sẻ host PID, host IPC, host network hoặc device nếu workload không cần.
7. Giới hạn CPU, memory, số tiến trình và I/O bằng cgroups.
8. Kiểm tra cấu hình thực tế sau khi container khởi chạy.

Least privilege là quá trình xác định quyền tối thiểu theo hành vi ứng dụng. Không nên chọn một danh sách quyền chỉ vì nó “chạy được” trong một lần thử; hãy quan sát các thao tác thực sự cần thiết và kiểm thử lại sau khi thu hẹp quyền.

## 2. UID, GID và danh tính tiến trình

Linux gắn mỗi tiến trình với các thông tin định danh và quyền. Hai trường cơ bản là:

- **UID (User Identifier):** định danh người dùng sở hữu tiến trình.
- **GID (Group Identifier):** định danh nhóm chính của tiến trình.

Tiến trình còn có supplementary groups, tức các nhóm bổ sung mà nó là thành viên. Quyền truy cập file thường được quyết định từ UID, GID, nhóm bổ sung, mode bits, ACL và các chính sách bảo mật khác.

### Các UID/GID liên quan

Linux lưu nhiều dạng ID cho tiến trình:

- Real UID/GID: danh tính thực gắn với tiến trình.
- Effective UID/GID: danh tính thường được dùng trong nhiều phép kiểm tra quyền. Với truy cập filesystem, Linux thường dùng filesystem UID/GID (mặc định tương ứng effective UID/GID) để kiểm tra quyền file.
- Saved set-user-ID/set-group-ID: hỗ trợ chương trình chuyển đổi giữa các mức đặc quyền.
- Filesystem UID/GID: ID dùng trong một số kiểm tra quyền filesystem.
- Supplementary groups: danh sách nhóm bổ sung.

Trong ứng dụng container thông thường, các ID thường giống nhau, nhưng chương trình đặc quyền có thể thay đổi chúng. Khi điều tra quyền, không chỉ xem tên user trong Dockerfile; hãy kiểm tra credentials của tiến trình đang chạy.

### Root trong container có luôn là root trên host?

Không nhất thiết. Nếu container chạy trong user namespace, UID 0 bên trong namespace có thể được ánh xạ sang một UID không đặc quyền trên host. Khi đó tiến trình nhìn thấy mình là root trong phạm vi namespace, nhưng host nhìn thấy UID đã được ánh xạ.

Ví dụ ánh xạ:

~~~text
Container UID    Host UID
0                100000
1                100001
2                100002
...
65535            165535
~~~

Một dòng trong `/proc/<pid>/uid_map` có ba cột:

~~~text
inside-uid   outside-uid   length
0            100000        65536
~~~

Dòng trên mô tả một dải UID trong user namespace. Ánh xạ GID được thể hiện tương tự trong `gid_map`. Việc ghi `gid_map` còn có tương tác với `setgroups` và chính sách kernel; runtime thường thiết lập các file này thay cho ứng dụng.

Nếu không có user namespace hoặc user namespace không remap UID 0, root trong container có thể tương ứng với UID 0 trên host. Khi kết hợp với capabilities, device, bind mount hoặc cấu hình namespace yếu, điều đó làm tăng đáng kể hậu quả của compromise.

## 3. User namespace

User namespace cho phép tiến trình có một tập UID/GID và capability riêng trong phạm vi namespace. Tiến trình có thể là UID 0 bên trong user namespace trong khi có UID không đặc quyền khi được nhìn từ namespace cha hoặc host.

~~~mermaid
flowchart TB
    H["Host user namespace"] --> M["UID mapping"]
    M --> U["Container user namespace"]
    U --> R["UID 0 bên trong container"]
    R --> P["Quyền trong phạm vi namespace"]
    M --> X["UID 100000 trên host"]
~~~

### Capability gắn với user namespace

Capabilities của tiến trình được xét trong mối quan hệ với user namespace sở hữu tài nguyên hoặc namespace đang được thao tác. Có CAP_SYS_ADMIN trong user namespace con không tương đương có CAP_SYS_ADMIN trong user namespace ban đầu của host.

Điều này giúp root trong user namespace quản lý một số tài nguyên được namespace hóa, nhưng không cấp quyền tùy ý trên host. Dù vậy, tiến trình vẫn gọi kernel code dùng chung. User namespace không loại bỏ rủi ro lỗ hổng kernel.

### User namespace không thay thế mọi lớp cô lập

User namespace không tự giới hạn:

- Những syscall mà tiến trình có thể gọi.
- Những file host được mount vào container.
- Những thiết bị được cấp quyền truy cập.
- CPU, memory, PID hoặc I/O mà workload tiêu thụ.
- Mọi thao tác kernel không được namespace hóa.

Vì vậy, vẫn cần capabilities, seccomp, LSM, mount policy và cgroups.

### Kiểm tra mapping

Trong container, có thể xem:

~~~bash
id
cat /proc/self/uid_map
cat /proc/self/gid_map
cat /proc/self/status | grep -E '^(Uid|Gid|Groups|Cap)'
~~~

Đầu ra phải được diễn giải trong đúng namespace. `id` cho biết danh tính được tiến trình nhìn thấy; `uid_map` cho biết cách dải ID được ánh xạ.

## 4. Rootful, userns-remap và rootless container

Ba cách triển khai thường được nhắc đến nhưng có ý nghĩa khác nhau.

### Rootful container

Runtime hoặc daemon có quyền root trên host. Container có thể chạy bằng UID 0 trong host user namespace nếu không bật user namespace remapping.

Rootful không có nghĩa container luôn được cấp mọi quyền. Runtime vẫn có thể drop capabilities, dùng seccomp, LSM, namespace và filesystem restrictions. Tuy nhiên, một lỗi cấu hình như --privileged, mount / của host hoặc chia sẻ Docker socket có thể mở rộng phạm vi ảnh hưởng.

### User namespace remapping

Với userns-remap, daemon vẫn có thể chạy với quyền root trên host, nhưng UID/GID của tiến trình container được ánh xạ sang một dải UID/GID không đặc quyền. Cách này giảm quyền mà container root có trên host.

Đây không giống rootless runtime: daemon vẫn là thành phần đặc quyền và cần được bảo vệ.

### Rootless container

Trong rootless mode, người dùng thông thường khởi chạy runtime và container trong user namespace. Runtime không cần daemon chạy dưới root cho toàn bộ hoạt động container.

Rootless giúp giảm tác động nếu runtime hoặc container bị xâm nhập, vì tiến trình bị kiểm soát ban đầu chỉ có quyền của người dùng host đang chạy nó. Tuy nhiên, phạm vi truy cập vẫn phụ thuộc các file, socket, thiết bị và tài nguyên người dùng đó có thể truy cập.

Một số giới hạn có thể gặp:

- Cấu hình network và port forwarding có thể cần helper hoặc cơ chế user-space.
- Việc quản lý cgroups phụ thuộc systemd, cgroup delegation và cấu hình host.
- Một số thao tác mount, device hoặc filesystem không khả dụng giống rootful.
- Bind mount chỉ truy cập được file mà người dùng host có quyền.
- UID/GID subordinate range cần được cấu hình phù hợp cho runtime.

### So sánh

| Mô hình | Runtime/daemon trên host | UID 0 trong container | Mức cô lập danh tính |
|---|---|---|---|
| Rootful, không remap | Có thể là root | Có thể là host UID 0 | Phụ thuộc mạnh vào các lớp bảo vệ khác. |
| Rootful + userns-remap | Daemon vẫn có quyền root | Ánh xạ sang UID host không đặc quyền | Giảm quyền host của container root. |
| Rootless | Chạy dưới tài khoản người dùng | Thường là root trong user namespace con | Runtime/container không có quyền root trực tiếp trên host. |

Không nên coi rootless là bảo đảm an toàn tuyệt đối. Nếu tài khoản host có quyền đọc SSH key, cloud credential hoặc Docker socket khác, container bị xâm nhập vẫn có thể truy cập những tài nguyên đó.

## 5. Linux capabilities – chia nhỏ quyền root

Trước khi có capabilities, nhiều thao tác đặc quyền gắn với UID 0. Linux capabilities chia một phần quyền quản trị thành các đơn vị riêng để tiến trình chỉ nhận quyền cần thiết.

Ví dụ:

- CAP_NET_BIND_SERVICE: bind vào cổng Internet đặc quyền dưới 1024.
- CAP_NET_ADMIN: thực hiện nhiều thao tác quản trị network interface, route, firewall và network configuration.
- CAP_NET_RAW: dùng raw hoặc packet socket trong phạm vi được phép.
- CAP_SYS_PTRACE: dùng các thao tác ptrace vượt qua kiểm tra thông thường.
- CAP_CHOWN: thay đổi owner/group của file.
- CAP_DAC_OVERRIDE: bỏ qua một số kiểm tra quyền đọc/ghi/thực thi truyền thống.
- CAP_SETUID và CAP_SETGID: thay đổi UID/GID theo các quy tắc kernel.
- CAP_SYS_ADMIN: nhóm quyền rất rộng liên quan nhiều thao tác quản trị; thường được xem là capability cần tránh cấp nếu không thật sự cần.
- CAP_SYS_MODULE: nạp hoặc gỡ kernel module trong phạm vi quyền tương ứng.
- CAP_MKNOD: tạo một số device node.

Tên capability không mô tả hết mọi kiểm tra mà kernel thực hiện. Hãy tra tài liệu kernel và kiểm thử theo đúng phiên bản hệ thống.

### Các capability sets

Linux biểu diễn quyền của một thread bằng nhiều tập:

- **Permitted (P):** quyền thread được phép đưa vào effective set.
- **Effective (E):** quyền đang được dùng trong các phép kiểm tra capability.
- **Inheritable (I):** quyền có thể tham gia vào phép tính capability khi thực thi file mới.
- **Bounding (B):** giới hạn trên đối với một số capability có thể được thu nhận qua exec.
- **Ambient (A):** tập quyền có thể được giữ qua execve đối với chương trình không có file privilege phù hợp.

Các tập này có quy tắc chuyển đổi phức tạp khi gọi `fork()`, `execve()`, thay đổi UID và xử lý file capabilities. Chúng được quản lý theo thread; trong tiến trình đa luồng, cần quan tâm trạng thái của từng thread.

### Vì sao chỉ xóa Effective set là chưa đủ?

Một capability không nằm trong Effective set có thể vẫn xuất hiện trong Permitted, Inheritable hoặc Ambient tùy cấu hình. Một chương trình con được thực thi sau đó có thể nhận capability theo quy tắc exec. Bounding set cũng ảnh hưởng các khả năng thu nhận quyền.

Khi thiết kế container, nên yêu cầu runtime drop capability không cần thiết khỏi các tập liên quan, đồng thời không cấp lại quyền qua file capabilities hoặc cơ chế khác.

### Drop all, add back only what is needed

Một chính sách dễ rà soát là bắt đầu bằng việc bỏ toàn bộ capabilities mặc định, sau đó thêm lại từng quyền có lý do rõ ràng.

Ví dụ ứng dụng web chỉ cần bind cổng 8080:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m \
  --pids-limit=128 \
  --memory=512m \
  my-web-image:stable
~~~

Trong ví dụ này ứng dụng bind cổng 8080 nên không cần CAP_NET_BIND_SERVICE. Nếu ứng dụng thật sự cần bind cổng dưới 1024, hãy cân nhắc đổi cổng nội bộ hoặc chỉ cấp NET_BIND_SERVICE nếu có lý do vận hành cụ thể. Không cấp NET_ADMIN chỉ vì ứng dụng mở socket mạng thông thường.

Các capability mặc định khác nhau theo runtime, phiên bản và cấu hình. Hãy kiểm tra trạng thái thực tế thay vì giả định danh sách mặc định cố định.

### Vì sao CAP_SYS_ADMIN nguy hiểm?

CAP_SYS_ADMIN bao phủ nhiều thao tác quản trị và có liên hệ với nhiều đường mã kernel. Cấp quyền này cho một ứng dụng thông thường làm giảm đáng kể lợi ích của việc drop capabilities. Nếu container cần CAP_SYS_ADMIN, hãy xem lại thiết kế: liệu có thể chuyển tác vụ sang helper đặc quyền nhỏ, tách container quản trị hoặc dùng API hẹp hơn không?

## 6. Seccomp – lọc system call

Tiến trình tương tác với kernel thông qua system call như read, write, openat, socket, mmap, clone và ioctl. Một ứng dụng không nhất thiết cần toàn bộ syscall mà kernel cung cấp.

Seccomp (secure computing mode) cho phép giới hạn những syscall mà một thread có thể gọi. Seccomp filter dùng BPF để kiểm tra thông tin syscall và chọn hành động như cho phép, trả lỗi hoặc chấm dứt tiến trình.

Filter có thể kiểm tra kiến trúc, số syscall và các giá trị đối số được truyền trực tiếp. Nó không thể an toàn đọc nội dung mà một con trỏ syscall trỏ tới, vì vậy không nên xem seccomp như bộ lọc nội dung file, chuỗi đường dẫn hoặc payload ứng dụng.

### Seccomp giảm bề mặt tấn công

Nếu ứng dụng web không cần nạp kernel module, thao tác raw device hoặc dùng một số syscall quản trị, filter có thể chặn các syscall tương ứng. Khi một lỗ hổng ứng dụng cho phép attacker điều khiển tiến trình, seccomp có thể làm giảm số đường kernel mà tiến trình có thể tiếp cận.

Seccomp không kiểm tra ý nghĩa nghiệp vụ của request và không thay thế quyền file, network policy hoặc LSM. Một syscall được phép vẫn có thể thao tác trên tài nguyên mà tiến trình có quyền truy cập.

### Các action thường gặp

| Action | Hành vi khái quát |
|---|---|
| SCMP_ACT_ALLOW | Cho phép syscall tiếp tục. |
| SCMP_ACT_ERRNO | Từ chối syscall và trả errno cấu hình. |
| SCMP_ACT_KILL_PROCESS | Chấm dứt toàn bộ tiến trình khi filter khớp. |
| SCMP_ACT_TRAP | Tạo SIGSYS để tiến trình có thể xử lý theo chính sách. |
| SCMP_ACT_LOG | Ghi log syscall khớp action rồi cho syscall tiếp tục. |
| SCMP_ACT_TRACE | Chuyển quyền quyết định cho tracer nếu có; nếu không có tracer phù hợp, syscall thường thất bại với ENOSYS. Không dùng thay cho policy production. |
| SCMP_ACT_NOTIFY | Gửi thông báo tới supervisor seccomp user-notification để tiến trình giám sát quyết định cách xử lý. |

Hành vi chi tiết và mức hỗ trợ phụ thuộc kernel, libseccomp và runtime. Khi dùng action có mức ưu tiên khác nhau, cần đọc quy tắc precedence của seccomp thay vì chỉ nhìn tên action.

### Allowlist và denylist

- **Allowlist:** mặc định từ chối và chỉ cho phép syscall đã xác định. Đây thường là hướng có thể kiểm soát chặt hơn, nhưng dễ làm ứng dụng lỗi nếu thiếu syscall cần thiết.
- **Denylist:** mặc định cho phép và chặn một số syscall nguy hiểm đã biết. Cách này dễ tương thích hơn nhưng có thể bỏ sót syscall hoặc đường kernel mới.

Profile seccomp mặc định của runtime thường là một tập cho phép được chọn lọc, nhưng nội dung thay đổi theo runtime và phiên bản. Không nên giả định mọi Docker, Podman hoặc Kubernetes node dùng cùng một profile.

### Seccomp filter gắn với thread

Seccomp filter được gắn vào thread và có thể được kế thừa qua `fork()`/`clone()` và `execve()` theo quy tắc kernel. Tiến trình đa luồng cần chú ý đồng bộ filter giữa các thread; cơ chế TSYNC có thể giúp áp dụng filter đồng bộ khi được hỗ trợ và sử dụng đúng.

### Ví dụ profile khái niệm

Một profile chặt có thể đặt mặc định là trả EPERM hoặc EACCES, rồi allowlist syscall cần thiết. Không có danh sách syscall tối thiểu dùng chung cho mọi ứng dụng: runtime, libc, DNS, TLS, logging, thread, allocator và kiến trúc CPU đều ảnh hưởng tập syscall thực tế.

Quy trình xây dựng profile:

1. Chạy workload đại diện trong môi trường kiểm thử với profile quan sát hoặc profile mặc định.
2. Thu thập syscall cần thiết qua công cụ tracing/audit phù hợp.
3. Phân loại theo workload và đường thực thi.
4. Tạo allowlist có kiểm soát, bao gồm kiến trúc syscall và đối số nếu có thể.
5. Kiểm thử startup, shutdown, lỗi, cập nhật, health check và tải cao.
6. Theo dõi syscall bị từ chối và cập nhật profile có review.

Không copy một profile ngắn từ ví dụ trên Internet vào production mà chưa kiểm thử ứng dụng. Một profile thiếu futex, mmap, openat hoặc syscall cần thiết khác có thể khiến chương trình lỗi khó chẩn đoán.

### no_new_privs và seccomp

Để tiến trình không đặc quyền cài seccomp filter, kernel yêu cầu điều kiện phù hợp, thường là bật no_new_privs hoặc có quyền CAP_SYS_ADMIN trong user namespace liên quan. Runtime thường cấu hình các bước này thay cho ứng dụng.

Seccomp filter không tự làm cho một container thành user namespace riêng và không bảo đảm không có lỗ hổng kernel. Nó chỉ thu hẹp bề mặt syscall.

## 7. no_new_privs – ngăn tăng đặc quyền qua exec

`no_new_privs` là thuộc tính của tiến trình, được bật bằng `prctl(PR_SET_NO_NEW_PRIVS, 1, ...)`. Sau khi bật, thuộc tính không thể bị tắt bởi tiến trình đó và được kế thừa qua `fork()`/`clone()` cũng như `execve()`.

Mục tiêu là ngăn tiến trình thu được đặc quyền mới thông qua một số cơ chế khi thực thi chương trình, ví dụ set-user-ID/set-group-ID hoặc file capabilities trong các điều kiện được kernel quy định.

### no_new_privs không làm gì?

- Không xóa UID/GID hoặc capabilities hiện có.
- Không thu hồi quyền file descriptor đã mở.
- Không chặn mọi thay đổi danh tính do tiến trình có quyền thực hiện.
- Không thay thế seccomp, LSM hoặc user namespace.
- Không ngăn tiến trình sử dụng quyền mà nó đã có.

Vì vậy, nên bật no_new_privs cùng với việc chạy bằng UID không đặc quyền và drop capabilities. Nếu tiến trình đã có một capability nguy hiểm, no_new_privs không tự loại bỏ capability đó.

### Kiểm tra trạng thái

Trong Linux, có thể xem:

~~~bash
grep -E '^(NoNewPrivs|Seccomp|Seccomp_filters|CapInh|CapPrm|CapEff|CapBnd|CapAmb):' /proc/self/status
~~~

`NoNewPrivs: 1` cho biết thuộc tính đang bật. `Seccomp` và `Seccomp_filters` cung cấp thông tin về chế độ/filter đang áp dụng trên kernel hỗ trợ các trường đó.

## 8. LSM: AppArmor và SELinux

Linux Security Modules (LSM) cung cấp các hook để áp dụng chính sách truy cập trong kernel. AppArmor và SELinux là hai hệ thống LSM thường gặp trên máy chạy container.

### AppArmor

AppArmor áp dụng profile gắn với chương trình hoặc tiến trình. Profile có thể giới hạn:

- Đường dẫn file được đọc/ghi/thực thi.
- Quyền truy cập capability.
- Một số hoạt động network.
- Quyền mount và các thao tác khác tùy profile.

Runtime có thể gắn profile AppArmor cho container. Profile unconfined bỏ qua lớp bảo vệ này và thường không phù hợp với workload không tin cậy.

### SELinux

SELinux dùng nhãn và policy để quyết định tiến trình được truy cập đối tượng nào. Container runtime thường gắn label phù hợp cho tiến trình và volume. Các tùy chọn như :Z hoặc :z trong một số công cụ container điều chỉnh label cho bind mount theo cách dùng riêng của runtime.

Không nên tắt SELinux chỉ để làm cho mount hoạt động. Hãy kiểm tra label, policy và audit log để xác định quyền tối thiểu cần cấp.

### LSM phối hợp với capabilities và seccomp

Mỗi lớp giải quyết một khía cạnh:

- Capabilities: tiến trình có quyền quản trị nào?
- Seccomp: tiến trình được gọi syscall nào?
- LSM: tiến trình được truy cập đối tượng nào theo policy?
- DAC/ACL: UID/GID và mode bits cho phép truy cập file nào?

Một syscall có thể được seccomp cho phép nhưng vẫn bị LSM hoặc DAC từ chối. Ngược lại, seccomp cho phép syscall không có nghĩa đối tượng đích được truy cập.

## 9. Filesystem, mount và thiết bị

Giảm đặc quyền không chỉ là đặt UID. Container còn có thể nhìn thấy các mount hoặc thiết bị nhạy cảm.

### Read-only root filesystem

Root filesystem chỉ đọc làm giảm khả năng attacker sửa binary, thư viện, cấu hình hoặc script trong image sau khi chiếm quyền ứng dụng.

Các thư mục cần ghi như /tmp, cache hoặc log nên được mount riêng với kích thước và tùy chọn phù hợp. Ví dụ:

~~~bash
docker run --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m \
  my-image:stable
~~~

noexec, nosuid và nodev giảm một số khả năng trên mount đó, nhưng không phải biện pháp thay thế cho UID, capabilities và seccomp. Ứng dụng có thể cần thư mục ghi khác; hãy cấp riêng đúng đường dẫn.

### Mount host

Bind mount thư mục host vào container mở rộng dữ liệu mà container có thể truy cập. Đặc biệt nguy hiểm nếu:

- Mount / hoặc thư mục hệ thống của host ở chế độ ghi.
- Mount thư mục chứa SSH key, cloud credential hoặc socket quản trị.
- Mount Docker/Podman socket vào container ứng dụng.
- Cho phép container ghi vào thư mục chứa executable hoặc cấu hình của host.

Docker socket thường cho phép client điều khiển daemon. Nếu daemon có quyền root, truy cập socket có thể tương đương quyền quản trị host. Không mount socket vào ứng dụng trừ khi có một thiết kế quản trị riêng và hiểu rõ hậu quả.

### Thiết bị

Tránh --privileged và tránh cấp toàn bộ /dev cho container. Chỉ cấp device cụ thể khi workload thực sự cần, với quyền read/write/mknod phù hợp. Device cgroup và runtime policy có thể giới hạn thiết bị được phép, nhưng cách cấu hình phụ thuộc runtime và phiên bản kernel.

### Namespace chia sẻ với host

Không bật host PID, host network hoặc host IPC chỉ để khắc phục một vấn đề tiện lợi. Các namespace này làm giảm ranh giới quan sát và tương tác giữa container với host hoặc workload khác.

## 10. Cấu hình Docker theo hướng giảm đặc quyền

Ví dụ sau minh họa một ứng dụng web chạy UID 10001, drop toàn bộ capabilities, bật no-new-privileges và chỉ đọc root filesystem:

~~~bash
docker run --rm \
  --name web \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m \
  --pids-limit=128 \
  --memory=512m \
  --cpus=1.0 \
  --network=bridge \
  my-web-image:stable
~~~

Lệnh này không bật --privileged, không chia sẻ host PID/network và không mount socket quản trị. Runtime thường áp dụng seccomp profile mặc định trừ khi cấu hình thay đổi; cần xác minh profile thực tế của phiên bản đang dùng.

### Khai báo user trong Dockerfile

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY --chown=10001:10001 requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=10001:10001 . .

USER 10001:10001
EXPOSE 8080
CMD ["python", "app.py"]
~~~

Image nên sở hữu đúng file và thư mục mà ứng dụng cần đọc. Nếu ứng dụng cần ghi, hãy tạo thư mục dữ liệu riêng và cấp quyền cho UID/GID đã chọn. Tránh chạy chmod -R 777 để chữa lỗi permission vì nó mở quyền ghi cho mọi user.

USER trong Dockerfile đặt user mặc định cho container, nhưng người vận hành có thể override bằng tùy chọn runtime. Cần kiểm tra cấu hình deploy cuối cùng, không chỉ kiểm tra Dockerfile.

## 11. Cấu hình Kubernetes theo hướng giảm đặc quyền

Kubernetes cho phép đặt security context ở cấp Pod và container. Ví dụ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: example/web:stable
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir:
        medium: Memory
        sizeLimit: 64Mi
~~~

Ví dụ giả định ứng dụng không cần ghi vào root filesystem, không cần capabilities và không cần service account token. Nếu workload cần quyền hoặc token, hãy cấp đúng phạm vi, thời hạn và audience cần thiết.

### Ý nghĩa các trường quan trọng

- runAsNonRoot: yêu cầu container không chạy với UID 0.
- runAsUser và runAsGroup: đặt UID/GID cho tiến trình.
- allowPrivilegeEscalation: false: yêu cầu runtime áp dụng chính sách ngăn tăng đặc quyền; thường liên quan no_new_privs.
- capabilities.drop: ["ALL"]: loại bỏ các Linux capabilities được cấp cho container.
- readOnlyRootFilesystem: true: đặt root filesystem ở chế độ chỉ đọc.
- seccompProfile.type: RuntimeDefault: dùng profile seccomp mặc định do runtime cung cấp.
- automountServiceAccountToken: false: không tự động gắn token nếu ứng dụng không cần gọi Kubernetes API.

Pod Security Standards ở mức Restricted có các yêu cầu bổ sung. Cần kiểm tra phiên bản Kubernetes, admission policy, runtime class và hỗ trợ user namespace của cluster. Không phải mọi cluster đều có cùng cấu hình mặc định.

## 12. Kiểm chứng quyền thực tế trong container

Một cấu hình YAML hoặc lệnh docker run chỉ là ý định. Cần xác minh tiến trình sau khi runtime khởi chạy.

### Kiểm tra danh tính

~~~bash
id
whoami
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Kiểm tra UID/GID mà tiến trình thực sự dùng, các nhóm bổ sung và mapping user namespace.

### Kiểm tra capabilities và seccomp

~~~bash
grep -E '^(Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp|Seccomp_filters):' /proc/self/status
~~~

Các trường capability thường được biểu diễn dưới dạng bitmask hexadecimal. Có thể dùng công cụ như capsh --print hoặc getpcaps nếu image/host có cài đặt phù hợp để diễn giải.

### Kiểm tra cấu hình container từ host

~~~bash
docker inspect web
docker top web
~~~

Trong Kubernetes:

~~~bash
kubectl get pod web -o yaml
kubectl exec web -- id
kubectl exec web -- cat /proc/self/status
~~~

Kết quả trong container và kết quả từ host có thể khác do namespace. Khi kiểm tra mapping, cần biết đang đọc /proc từ namespace nào.

### Kiểm tra lỗi do giảm quyền

Khi ứng dụng gặp EPERM, EACCES hoặc Operation not permitted, đừng lập tức cấp lại root hoặc --privileged. Hãy xác định thao tác thất bại:

1. Xem log ứng dụng và syscall gây lỗi.
2. Kiểm tra UID/GID và ownership của file.
3. Kiểm tra capability có cần thiết hay không.
4. Kiểm tra seccomp log/audit để biết syscall có bị chặn.
5. Kiểm tra AppArmor/SELinux denial.
6. Kiểm tra mount read-only, device policy và namespace.
7. Chỉ nới đúng quyền bị thiếu và thêm kiểm thử hồi quy.

## 13. Cgroups và giới hạn tài nguyên

Capabilities, seccomp và UID/GID chủ yếu giới hạn quyền truy cập. Chúng không tự ngăn container tiêu thụ quá nhiều CPU, memory, process hoặc I/O.

Cgroups giúp giới hạn hoặc phân phối tài nguyên:

- CPU quota/weight giới hạn hoặc điều tiết thời gian CPU.
- Memory limit giới hạn bộ nhớ được tính cho cgroup.
- PID limit giới hạn số tiến trình/task.
- I/O controller điều tiết băng thông hoặc IOPS trên thiết bị được hỗ trợ.

Ví dụ Docker:

~~~bash
docker run --rm \
  --memory=512m \
  --cpus=1.0 \
  --pids-limit=128 \
  my-worker:stable
~~~

Giới hạn tài nguyên là một phần của phòng chống DoS và bảo đảm fairness. Nó không thay thế kiểm soát đặc quyền; một container không có capabilities vẫn có thể làm cạn memory nếu không có giới hạn phù hợp.

## 14. Các cấu hình rủi ro cần tránh

| Cấu hình | Rủi ro |
|---|---|
| --privileged | Nới rộng đáng kể capabilities, device access và các giới hạn khác tùy runtime. |
| Chạy UID 0 không user namespace | Tiến trình có thể mang danh tính root host. |
| --cap-add=SYS_ADMIN | Cấp một tập quyền quản trị rất rộng. |
| --security-opt seccomp=unconfined | Bỏ lớp lọc syscall seccomp. |
| apparmor=unconfined hoặc tắt SELinux | Bỏ hoặc làm suy yếu lớp LSM. |
| Mount /var/run/docker.sock | Có thể cấp quyền điều khiển daemon, thường dẫn đến quyền quản trị host. |
| Bind mount host path ở chế độ ghi | Container có thể sửa dữ liệu host trong mount đó. |
| hostPID, hostNetwork, hostIPC | Giảm mức cô lập namespace và tăng khả năng tương tác với host. |
| Chạy chmod 777 | Mở quyền truy cập rộng hơn nhu cầu thực tế. |
| Dùng secret trong image layer | Secret có thể còn trong layer hoặc registry sau khi xóa khỏi layer cuối. |

Một cấu hình có thể cần ngoại lệ cho workload đặc biệt, ví dụ network appliance hoặc agent quản trị node. Khi đó nên tách workload thành thành phần nhỏ, giới hạn node/namespace, kiểm soát image và audit quyền được cấp.

## 15. Ví dụ phân tích một ứng dụng web

Giả sử ứng dụng có các yêu cầu:

- Lắng nghe HTTP trên cổng 8080.
- Đọc file cấu hình tại /app/config.
- Ghi log ra stdout/stderr.
- Ghi file tạm trong /tmp.
- Gọi API qua TCP/TLS.
- Không cần quản trị network interface, nạp module, truy cập device hoặc thay đổi owner file.

Một cấu hình tối thiểu có thể gồm:

| Cơ chế | Lựa chọn | Lý do |
|---|---|---|
| UID/GID | 10001:10001 | Không cần chạy root. |
| User namespace | Runtime hỗ trợ rootless hoặc remap | Giảm quyền host của danh tính container. |
| Capabilities | Drop ALL | Ứng dụng không cần quyền quản trị kernel. |
| Seccomp | RuntimeDefault, sau đó đánh giá profile riêng nếu cần | Giảm syscall surface. |
| no_new_privs | Bật | Ngăn một số đường tăng đặc quyền qua exec theo cơ chế được kernel quy định. |
| LSM | AppArmor/SELinux profile mặc định hoặc riêng | Giới hạn truy cập đối tượng. |
| Root filesystem | Read-only | Ngăn sửa image sau khi chạy. |
| Writable path | tmpfs /tmp có giới hạn | Chỉ cấp nơi ghi tạm. |
| Cgroups | CPU, memory, PID limit | Giảm nguy cơ DoS tài nguyên. |
| Network | Bridge/Pod network policy | Không chia sẻ host network nếu không cần. |

### Nếu ứng dụng không khởi động được sau khi drop ALL?

Không nên thêm hàng loạt capabilities. Hãy tìm thao tác cụ thể gây lỗi. Ví dụ:

- Nếu ứng dụng cố bind cổng 80, chuyển sang cổng 8080 hoặc cân nhắc chỉ thêm NET_BIND_SERVICE.
- Nếu ứng dụng cần ghi /app/cache, tạo writable volume riêng cho cache.
- Nếu ứng dụng cần đọc file nhưng bị từ chối, sửa ownership hoặc group của file thay vì chạy root.
- Nếu syscall bị seccomp chặn, kiểm tra log và xác minh syscall đó thật sự cần thiết trước khi cập nhật profile.

Mỗi ngoại lệ phải có lý do, phạm vi, người sở hữu và kiểm thử để tránh quyền tạm thời trở thành quyền vĩnh viễn.

## 16. Quy trình hardening container

1. **Mô tả workload:** liệt kê file, socket, port, device, syscall và tài nguyên ứng dụng cần.
2. **Chọn danh tính:** tạo UID/GID riêng, tránh UID 0 và kiểm tra ownership.
3. **Bật user namespace/rootless nếu phù hợp:** xác minh UID mapping và giới hạn vận hành.
4. **Drop capabilities:** bắt đầu với ALL rồi thêm tối thiểu theo bằng chứng.
5. **Bật seccomp:** dùng profile mặc định được hỗ trợ; chỉ tạo custom profile sau khi quan sát workload.
6. **Bật no_new_privs:** ngăn một số đường tăng đặc quyền qua exec.
7. **Giữ LSM hoạt động:** dùng AppArmor hoặc SELinux policy phù hợp.
8. **Giới hạn filesystem/device:** read-only rootfs, writable mount hẹp, không mount socket quản trị.
9. **Giới hạn tài nguyên:** CPU, memory, PID và I/O.
10. **Kiểm thử chức năng và bảo mật:** startup, request, file access, network, signal, shutdown và update.
11. **Kiểm tra runtime state:** đọc /proc/self/status, UID mapping và cấu hình từ host.
12. **Theo dõi và rà soát:** cập nhật image, kernel, runtime, profile và ngoại lệ định kỳ.

## 17. Những hiểu lầm thường gặp

- **UID 0 trong container luôn là root host:** user namespace có thể ánh xạ UID 0 sang UID host không đặc quyền; cần kiểm tra mapping.
- **Rootless có nghĩa không có rủi ro:** tiến trình vẫn có thể truy cập mọi tài nguyên mà tài khoản host được phép truy cập.
- **Drop capabilities là đủ:** syscall, file access, mount, device và tài nguyên vẫn cần các lớp kiểm soát khác.
- **Seccomp chặn mọi lỗ hổng kernel:** seccomp chỉ lọc syscall; syscall được phép vẫn có thể đi vào kernel code có lỗi.
- **no_new_privs xóa quyền root hiện tại:** thuộc tính này ngăn một số cách tăng đặc quyền qua exec, không thu hồi quyền đang có.
- **Read-only rootfs làm mọi file không thể ghi:** volume hoặc tmpfs mount riêng vẫn có thể ghi.
- **RuntimeDefault giống nhau ở mọi nơi:** profile mặc định phụ thuộc runtime và phiên bản.
- **Kubernetes runAsNonRoot tự tạo UID mapping:** trường này kiểm soát UID chạy; user namespace là cơ chế riêng.
- **Cgroups là cơ chế phân quyền:** cgroups quản lý tài nguyên, không thay thế DAC, capabilities, seccomp hoặc LSM.
- **Có thể chữa mọi lỗi permission bằng --privileged:** cách đó thường che nguyên nhân và mở rộng quyền quá mức.

## 18. Checklist đánh giá

Trước khi triển khai container ra môi trường thật, hãy kiểm tra:

- [ ] Tiến trình chạy bằng UID/GID riêng, không phải root nếu không cần.
- [ ] User namespace hoặc rootless mode được đánh giá và cấu hình phù hợp.
- [ ] UID/GID mapping không vô tình cấp quyền ghi vào tài nguyên host.
- [ ] Capabilities được drop toàn bộ trước khi thêm lại quyền thật sự cần.
- [ ] Không cấp CAP_SYS_ADMIN nếu workload không có yêu cầu được chứng minh.
- [ ] Seccomp profile đang hoạt động và không ở trạng thái unconfined.
- [ ] no_new_privs được bật khi phù hợp.
- [ ] AppArmor hoặc SELinux vẫn được thực thi.
- [ ] Root filesystem chỉ đọc nếu ứng dụng cho phép.
- [ ] Writable mounts chỉ bao gồm các đường dẫn cần thiết.
- [ ] Không mount Docker/Podman socket hoặc host root filesystem vào ứng dụng.
- [ ] Không dùng privileged, host PID/network/IPC hoặc device access nếu không cần.
- [ ] CPU, memory, PID và I/O được giới hạn theo workload.
- [ ] Secrets không được đóng gói trong image layer hoặc log.
- [ ] Trạng thái thực tế đã được xác minh bên trong container và từ host.
- [ ] Mọi ngoại lệ có lý do, chủ sở hữu và kiểm thử.

## 19. Câu hỏi tự kiểm tra

1. UID, GID, effective UID và supplementary groups có vai trò gì trong kiểm tra quyền file?
2. User namespace ánh xạ UID 0 trong container sang host như thế nào?
3. Rootless container khác userns-remap ở vị trí đặc quyền của runtime/daemon ra sao?
4. Vì sao root trong user namespace không tương đương root trong user namespace ban đầu của host?
5. Linux capabilities giải quyết hạn chế nào của mô hình root truyền thống?
6. Phân biệt permitted, effective, inheritable, bounding và ambient capability sets.
7. Vì sao nên drop ALL capabilities rồi chỉ thêm lại quyền cần thiết?
8. CAP_NET_ADMIN khác CAP_NET_BIND_SERVICE như thế nào?
9. Seccomp lọc syscall ở lớp nào và không thay thế cơ chế nào?
10. So sánh allowlist với denylist seccomp.
11. Vì sao profile seccomp cần được kiểm thử theo workload và kiến trúc?
12. no_new_privs ngăn loại tăng đặc quyền nào và không thu hồi quyền nào?
13. AppArmor/SELinux bổ sung gì so với capabilities và seccomp?
14. Vì sao mount Docker socket có thể tương đương quyền quản trị host?
15. Kết hợp read-only rootfs, tmpfs và writable volume như thế nào?
16. Cgroups giúp giảm nguy cơ DoS tài nguyên ra sao?
17. Những trường nào trong /proc/self/status giúp kiểm chứng cấu hình?
18. Khi ứng dụng gặp EPERM sau khi hardening, nên điều tra theo trình tự nào?

Nếu có thể giải thích danh tính trong user namespace, các capability sets, seccomp filter và no_new_privs; đồng thời thiết kế một cấu hình container không root, drop capabilities, giới hạn syscall, filesystem và tài nguyên, bạn đã nắm được nền tảng giảm đặc quyền trong container.

## Kết luận

Container dùng chung kernel với host nên danh tính và quyền của tiến trình quyết định đáng kể phạm vi ảnh hưởng khi ứng dụng bị xâm nhập. UID/GID cùng user namespace kiểm soát cách danh tính được nhìn thấy; rootless và userns-remap giảm quyền host của container root. Capabilities chia nhỏ quyền quản trị, seccomp lọc syscall, no_new_privs hạn chế một số đường tăng đặc quyền qua exec, còn AppArmor/SELinux kiểm soát truy cập đối tượng.

Các lớp này cần kết hợp với root filesystem chỉ đọc, mount và device allowlist, namespace phù hợp cùng cgroups. Hãy bắt đầu từ quyền tối thiểu, kiểm tra trạng thái thực tế và chỉ thêm ngoại lệ khi có bằng chứng workload cần. Cấu hình an toàn là cấu hình vừa đáp ứng chức năng, vừa có thể giải thích, kiểm thử và rà soát theo thời gian.

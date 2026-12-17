# Quyền truy cập socket, rootless và giới hạn bảo mật container

## Mục tiêu và phạm vi

Trong chương **Ảo hóa và container** của học phần **OPERATING_SYSTEM_LINUX**, bài này giúp người quản trị Ubuntu xác định ai có quyền điều khiển container, phân biệt rootless với tiến trình non-root và chọn các lớp bảo vệ phù hợp. Kiến thức về tài khoản, quyền tệp, systemd và nhân Linux được áp dụng vào cùng một vấn đề: giới hạn hậu quả khi ứng dụng có lỗi.

Ví dụ dùng **Docker Engine chạy trực tiếp trên Ubuntu Linux**, không mặc định áp dụng nguyên trạng cho Docker Desktop, Kubernetes hay LXD. Chỉ thực hành trên máy hoặc VM được phép quản trị, với tài khoản học tập riêng. Không có nội dung vượt qua cơ chế cách ly.

Sau bài học, bạn cần:
- Đọc được chuỗi quyền từ client đến daemon và host.
- Nhận ra việc cấp socket có thể quan trọng hơn UID trong container.
- Kiểm tra đúng daemon rootless và các giới hạn thực sự được áp dụng.
- Giải thích vì sao rootless vẫn cần bảo vệ dữ liệu, tài nguyên và nhân host.

## 1. Socket quản trị là một ranh giới tin cậy

Docker CLI gửi yêu cầu tới Docker daemon qua API. Unix domain socket là một đầu giao tiếp giữa các tiến trình trên máy, không phải tệp văn bản chứa các lệnh. Với socket có tên trên Linux, quyền của socket và quyền đi qua các thư mục cha tham gia quyết định ai kết nối được. ACL cũng có thể cấp thêm quyền ngoài những gì nhìn thấy trong ba nhóm owner/group/other. Xem [Linux unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html).

~~~text
Người dùng hoặc chương trình
          |
          | quyền kết nối socket
          v
API của engine -> daemon/runtime -> thao tác được phép trên host
~~~

Điều cần hỏi là **daemon phục vụ socket có quyền gì**, không chỉ client đang chạy dưới UID nào. Docker Engine rootful thường dùng daemon có quyền root. Vì thế Docker cảnh báo nhóm `docker` cấp đặc quyền cấp root; thêm người vào nhóm này là quyết định quản trị, không phải mẹo vô hại để bỏ gõ `sudo`. Xem [Docker: Linux post-installation](https://docs.docker.com/engine/install/linux-postinstall/).

Ví dụ cách đọc metadata, không phải cấu hình bắt buộc:

~~~text
srw-rw---- root docker ... /var/run/docker.sock
^          ^    ^
socket     chủ  nhóm được quyền truy cập theo mode
~~~

Quyền kiểm soát API rootful có thể dẫn đến quyền kiểm soát host. Không nới socket thành quyền truy cập cho mọi người để chữa lỗi kết nối; không cấp socket cho ứng dụng chỉ cần đọc một báo cáo. Một tiến trình non-root nhưng có quyền gọi API quản trị vẫn có quyền rất lớn qua API. Xem [Docker Engine security](https://docs.docker.com/engine/security/).

### Socket đặt ở đâu?

Các vị trí thường gặp, không thay thế việc kiểm tra endpoint thực tế:

| Engine/chế độ | Socket thường gặp |
|---|---|
| Docker rootful | `/var/run/docker.sock` |
| Docker rootless | `$XDG_RUNTIME_DIR/docker.sock`, thường dưới `/run/user/<UID>/` |
| Podman rootful API | `/run/podman/podman.sock` |
| Podman rootless API | `$XDG_RUNTIME_DIR/podman/podman.sock` |

Docker rootless có dữ liệu và cấu hình daemon riêng cho người dùng. Đường dẫn mặc định được mô tả trong [Docker rootless tips](https://docs.docker.com/engine/security/rootless/tips/). Podman CLI cục bộ không cần một daemon thường trực để chạy container, nhưng **Podman API socket vẫn là giao diện quản trị**: API cho toàn quyền chức năng với quyền của tài khoản phục vụ nó. Rootless socket không an toàn để chia sẻ chỉ vì nó không thuộc root. Xem [Podman system service](https://docs.podman.io/en/stable/markdown/podman-system-service.1.html).

## 2. Ba khái niệm thường bị nhầm

| Cấu hình | Điều được thay đổi | Điều chưa được giải quyết |
|---|---|---|
| Ứng dụng non-root qua `USER` hoặc `--user` | UID/GID của tiến trình ứng dụng | Không tự biến daemon thành rootless |
| Docker `userns-remap` | Ánh xạ UID/GID container sang dải khác trên host | Daemon vẫn có thể chạy với quyền root |
| Docker rootless | Daemon và container chạy trong user namespace, không có quyền root của host theo cách rootful | Vẫn dùng nhân host và tài nguyên của tài khoản chạy engine |

User namespace làm cho số UID nhìn trong container không đủ để suy ra UID trên host. Một tiến trình thấy UID 0 bên trong namespace không có nghĩa nó là root trong namespace ban đầu của host. Khi dùng bind mount, quyền sở hữu tệp còn phải xét theo ánh xạ thực tế; không sửa chủ hàng loạt chỉ để làm mất thông báo lỗi. Xem [Docker: user namespace và userns-remap](https://docs.docker.com/engine/security/userns-remap/).

Docker rootless cần các điều kiện như `newuidmap`, `newgidmap` và dải subordinate UID/GID trong `/etc/subuid`, `/etc/subgid`. Tài liệu Docker yêu cầu ít nhất 65.536 ID phụ cho người dùng. Việc chuẩn bị các dải này thuộc quản trị host; đừng tự sao chép dải của tài khoản khác. Xem [Docker rootless mode](https://docs.docker.com/engine/security/rootless/).

Rootless và non-root nên được cân nhắc cùng nhau: rootless giảm quyền của engine trên host, còn non-root giảm quyền không cần thiết của ứng dụng trong môi trường container.

## 3. Rootless giảm rủi ro nào, còn giới hạn nào?

Rootless hữu ích khi người dùng cần chạy workload riêng nhưng không cần được trao API rootful. Tuy vậy, quyền của tài khoản chạy engine vẫn đáng bảo vệ. Nếu đưa thư mục dự án hoặc bí mật của tài khoản vào container, rootless không làm các dữ liệu được cấp đó trở nên vô hại. Quyền đọc đã có thể gây lộ dữ liệu; chỉ đọc không đồng nghĩa không nhạy cảm.

Container Linux thông thường chia sẻ nhân host. Không nên coi nó là ranh giới tương đương một VM có nhân khách riêng. Với mã không đáng tin cậy, nhiều bên thuê không tin nhau hoặc yêu cầu cách ly cao, nên đánh giá VM hoặc runtime cách ly bổ sung thay vì chỉ thêm cờ rootless. Đây là khuyến nghị thiết kế dựa trên ranh giới nhân và quyền của runtime, không phải cam kết rằng VM loại bỏ mọi rủi ro. Xem [NIST SP 800-190, Application Container Security Guide](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-190.pdf).

Trên Ubuntu cần lưu ý hai vấn đề riêng:

- Từ Ubuntu 24.04, AppArmor hạn chế việc dùng unprivileged user namespace. Nếu RootlessKit bị từ chối, kiểm tra gói và profile phù hợp cho phiên bản cài đặt; không tắt bảo vệ toàn hệ thống để làm bài chạy. Xem [Ubuntu 24.04 release notes](https://documentation.ubuntu.com/release-notes/24.04/).
- Docker rootless hiện có giới hạn chức năng, trong đó tài liệu liệt kê AppArmor cho container là chưa hỗ trợ. Profile cho phép RootlessKit sử dụng user namespace **không chứng minh** workload đã có profile AppArmor riêng. Xem [Docker rootless troubleshooting](https://docs.docker.com/engine/security/rootless/troubleshoot/).

## 4. Phòng vệ nhiều lớp

Không một cờ chạy nào thay thế tất cả các lớp sau.

### 4.1. Quyền tiến trình

Linux capabilities chia nhỏ một số đặc quyền. Với ứng dụng không cần chúng, bắt đầu bằng `--cap-drop ALL`; chỉ cấp lại quyền thật sự có lý do và đã được xem xét. Tránh chế độ privileged và cấp thiết bị host cho ứng dụng thông thường. Xem [Docker: runtime privilege and capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities).

`no-new-privileges` ngăn tiến trình thu được đặc quyền mới qua `execve`, chẳng hạn từ setuid/setgid hoặc file capabilities. Nó không xóa quyền đang có, không thu hồi socket đã được cấp và không sửa lỗi ứng dụng. Xem [Linux: No New Privileges Flag](https://docs.kernel.org/userspace-api/no_new_privs.html).

### 4.2. Lời gọi hệ thống và chính sách truy cập

**Seccomp** lọc lời gọi hệ thống. Giữ profile được hỗ trợ và kiểm tra nó đang hoạt động; không coi lỗi `Operation not permitted` là lý do tự động vô hiệu hóa bộ lọc. Seccomp không phải bộ quét mã độc hoặc cơ chế xác thực API. Xem [Docker seccomp profiles](https://docs.docker.com/engine/security/seccomp/).

**AppArmor** áp chính sách cho tiến trình trên các cấu hình hỗ trợ nó. Trạng thái enforce và complain khác nhau: complain chủ yếu ghi nhận vi phạm, không phải bảo vệ tương đương enforce. Trên cấu hình Docker rootful có hỗ trợ, kiểm tra bằng `aa-status` và bản ghi từ chối. Không suy từ việc host đã bật AppArmor rằng mọi container đều được bảo vệ. Xem [Docker AppArmor profiles](https://docs.docker.com/engine/security/apparmor/).

### 4.3. Dữ liệu và mount

`--read-only` áp dụng cho root filesystem của container. Volume, bind mount và tmpfs có quyền ghi vẫn là các vùng ghi riêng; phải xét từng mount. Bind mount chỉ đọc vẫn để ứng dụng đọc dữ liệu trong đó. Không gắn toàn bộ home hoặc thư mục hệ thống khi ứng dụng chỉ cần một thư mục đầu vào. Xem [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/).

**Gắn socket với `:ro` không tạo API chỉ đọc.** Cờ mount không phân quyền phương thức API gửi qua kết nối socket. Đây là hệ quả của việc socket là đầu giao tiếp, còn phân quyền API thuộc engine. Docker mặc định dùng mô hình toàn quyền hoặc không có quyền, có thể mở rộng bằng authorization plugin. Nếu cần giám sát, ưu tiên một thành phần xuất dữ liệu có phạm vi rõ ràng thay vì cấp socket trực tiếp. Xem [Docker authorization plugin](https://docs.docker.com/engine/extend/plugins_authorization/) và [Linux unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html).

### 4.4. Tài nguyên và mạng

CPU, RAM và số tiến trình cần giới hạn riêng. Giới hạn RAM không bao quát dung lượng đĩa hoặc log; không tắt OOM killer để che một giới hạn không phù hợp. Theo dõi mức dùng thực tế và lỗi bị kết thúc do thiếu bộ nhớ. Xem [Docker resource constraints](https://docs.docker.com/engine/containers/resource_constraints/).

Với Docker rootless, các cờ cgroup cần **cgroup v2 và systemd**, cùng controller được ủy quyền phù hợp. Nếu `docker info` báo Cgroup Driver là `none`, không được kết luận cờ đã có hiệu lực. Xem [Docker rootless: limiting resources](https://docs.docker.com/engine/security/rootless/tips/#limiting-resources).

Workload không cần mạng có thể dùng driver `none`, chỉ còn loopback bên trong. Nó không ngăn daemon truy cập registry để tải image trước khi khởi động. Xem [Docker none network driver](https://docs.docker.com/engine/network/drivers/none/). Với dịch vụ cần mạng, xác định cổng và nguồn truy cập thay vì mặc định mở rộng.

## 5. Thực hành: kiểm chứng một container giới hạn quyền

### 5.1. Điều kiện và phạm vi thay đổi

Dùng VM Ubuntu học tập đã cập nhật, tài khoản thường đã được quản trị viên cấu hình Docker rootless và context tên `rootless`. Bài này **không** cài engine, đổi nhóm, sửa sysctl, dừng daemon dùng chung hay thay cấu hình Netplan.

Thực hành tải image Ubuntu và chạy một container ngắn hạn. Không mount dữ liệu host, socket hoặc thiết bị; không mở cổng. Chỉ ghi một tệp trong tmpfs của container. Image tải về vẫn còn sau bài để tránh xóa nhầm tài nguyên dùng chung.

### 5.2. Kiểm tra endpoint trước khi chạy

Chạy trong Bash của tài khoản học tập, không dùng `sudo docker`:

~~~bash
id
docker context inspect rootless --format '{{.Endpoints.docker.Host}}'
printf 'XDG_RUNTIME_DIR=%s\n' "$XDG_RUNTIME_DIR"
~~~

Endpoint phải trỏ tới socket rootless thuộc tài khoản này, thường là `unix:///run/user/<UID>/docker.sock`. Tên context tự nó không chứng minh rootless. Nếu endpoint là SSH, TCP, socket rootful hoặc không đúng tài khoản, dừng ở đây và làm rõ cấu hình.

Khi endpoint đúng đường dẫn mặc định, kiểm tra metadata:

~~~bash
test -n "$XDG_RUNTIME_DIR" || exit 1
sock="$XDG_RUNTIME_DIR/docker.sock"
test -S "$sock" || exit 1
stat -c '%A %U %G %n' "$sock"
namei -l "$sock"
# Nếu máy đã có công cụ getfacl:
getfacl -p "$sock"
~~~

Không có `getfacl` thì ghi nhận chưa kiểm tra ACL, không suy luận từ mode rằng chắc chắn không có quyền bổ sung. Không thay quyền socket trong bài.

Tiếp tục kiểm tra daemon:

~~~bash
docker --context rootless info
docker --context rootless info --format '{{.CgroupVersion}} {{.CgroupDriver}}'
~~~

Chỉ tiếp tục khi:
- Server Security Options có `rootless` và seccomp hoạt động.
- Cgroup Version là `2`, Cgroup Driver là `systemd`.
- Không có cảnh báo thiếu controller CPU, memory hoặc pids cần cho ví dụ.

Các lệnh luôn chỉ định context để tránh dùng nhầm daemon. Việc cài rootless không tự loại bỏ rootful daemon nếu cả hai vẫn tồn tại.

### 5.3. Tải image và chạy phép kiểm tra nhỏ

Tag có thể thay đổi. Sau khi tải, lấy digest để lần chạy này dùng đúng nội dung vừa nhận:

~~~bash
docker --context rootless pull ubuntu:24.04
IMAGE="$(docker --context rootless image inspect ubuntu:24.04 \
  --format '{{index .RepoDigests 0}}')"
test -n "$IMAGE" || exit 1
printf 'Image dùng cho bài: %s\n' "$IMAGE"
~~~

Digest cố định nội dung, không chứng minh image không có lỗi. Trong hệ thống thật, vẫn cần chính sách nguồn image và cập nhật.

~~~bash
docker --context rootless run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  --network none \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.5 \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  "$IMAGE" sh -eu -c '
    id
    grep -E "^(CapEff|NoNewPrivs|Seccomp):" /proc/self/status
    awk "\$5 == \"/\" {print \"root-mount-options=\" \$6}" /proc/self/mountinfo
    for f in memory.max pids.max cpu.max; do
      printf "%s=" "$f"
      cat "/sys/fs/cgroup/$f"
    done
    printf "du-lieu-thu-nghiem\n" > /tmp/linux-security-note
    cat /tmp/linux-security-note
  '
~~~

Các tùy chọn chạy được mô tả trong [Docker container run](https://docs.docker.com/reference/cli/docker/container/run/). Tmpfs giới hạn vùng ghi tạm; `noexec` hạn chế thực thi trực tiếp tệp tại mount, không phải bảo đảm mọi dữ liệu ở đó không thể bị chương trình diễn giải. Dữ liệu tmpfs cũng có thể liên quan đến swap của host. Xem [Docker tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/).

### 5.4. Đọc bằng chứng, không chỉ đọc câu lệnh

Kết quả mong đợi, không phải bản ghi đã chạy trên máy của bạn:

| Quan sát | Ý nghĩa trong phép kiểm tra |
|---|---|
| `id` có UID/GID 10001 | Ứng dụng chạy non-root bên trong container |
| `CapEff` bằng 0 | Tiến trình được quan sát không có effective capabilities |
| `NoNewPrivs: 1` | Cờ ngăn tăng đặc quyền qua exec đã bật |
| `Seccomp: 2` | Tiến trình ở chế độ lọc seccomp, không chứng minh độ đầy đủ của profile |
| `root-mount-options` chứa `ro` | Mount gốc đang chỉ đọc |
| `memory.max` là `134217728` | Giới hạn bộ nhớ 128 MiB tại cgroup này |
| `pids.max` là `64` | Giới hạn số task theo controller pids |
| `cpu.max` có quota/period bằng 0,5 | Ngân sách CPU tương đương nửa CPU, không phải ghim một lõi |
| In `du-lieu-thu-nghiem` | Vùng tmpfs được cấp ghi hoạt động |

Các trường trong `/proc/self/status` mô tả tiến trình đang đọc tệp và các thuộc tính bảo mật của nó, không phải chứng nhận toàn bộ host an toàn. Xem [Linux /proc filesystem](https://docs.kernel.org/filesystems/proc.html). Ý nghĩa `memory.max`, `pids.max` và hai số của `cpu.max` nằm trong [Linux cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html).

Nếu thấy `max`, không có tệp controller hoặc có cảnh báo bỏ qua giới hạn, ghi nhận **chưa đạt**, không thử tạo tải nặng để kiểm chứng. Tương tự, ghi nhận seccomp thiếu thay vì nới quyền. Container kết thúc sẽ được `--rm` xóa cùng vùng ghi tạm; không cần chạy lệnh prune.

## 6. Chẩn đoán mà không hạ mức bảo vệ

| Triệu chứng | Kiểm tra có mục tiêu | Không dùng làm cách sửa mặc định |
|---|---|---|
| Permission denied khi nối API | Endpoint, chủ socket, thư mục cha, ACL và tài khoản hiện tại | Mở socket cho mọi người |
| RootlessKit bị chặn | Phiên bản Ubuntu, gói và profile AppArmor phù hợp; log dịch vụ của tài khoản | Tắt AppArmor hoặc hạn chế user namespace toàn host |
| Có cờ RAM/CPU nhưng không thấy giới hạn | Cgroup version/driver, controller được ủy quyền và giá trị cgroup thực tế | Kết luận rootless tự giới hạn tài nguyên |
| Ứng dụng không ghi được cache | Root filesystem có chỉ đọc không; thư mục cache nào thật sự cần ghi | Cho toàn bộ filesystem hoặc home host quyền ghi |
| Operation not permitted | Xác định thao tác cần thiết, log từ chối và chính sách liên quan | Chạy privileged hoặc tắt seccomp ngay |
| Dùng rootless nhưng đọc được dữ liệu ngoài ý muốn | Danh sách mount, dữ liệu và socket đã cấp | Chỉ đổi UID rồi coi dữ liệu đã được bảo vệ |

Nếu cần quản trị API từ xa, dùng kênh có xác thực và bảo vệ thích hợp như SSH hoặc TLS hai chiều theo chính sách. Bảo vệ khóa và quyền tài khoản đích; mã hóa đường truyền không tự giảm quyền API đã cấp. Xem [Docker: protect the daemon socket](https://docs.docker.com/engine/security/protect-access/).

## 7. Tự đối chiếu quyết định

**Tình huống:** một dịch vụ xử lý báo cáo chạy với UID 10001, root filesystem chỉ đọc, nhưng được gắn socket Docker rootful để “xem trạng thái”. Có thể coi nó chỉ có quyền đọc không?

**Đối chiếu:** chưa thể. UID và filesystem chỉ đọc không làm API quản trị thành chỉ đọc. Cần bỏ quyền socket trực tiếp, xác định chính xác thông tin dịch vụ cần và thiết kế đường cung cấp dữ liệu có phạm vi được kiểm soát.

Trước khi chấp nhận một cấu hình, hãy trả lời:
1. Client thực sự kết nối engine nào, engine chạy dưới tài khoản nào?
2. Ai có quyền dùng socket, kể cả qua nhóm, ACL hoặc mount?
3. Ứng dụng có cần UID 0, capabilities, mạng và từng vùng ghi được cấp không?
4. Các giới hạn đã được quan sát có hiệu lực chưa?
5. Nhân host, runtime và image được cập nhật như thế nào?

**Kết luận:** quyền socket là quyền điều khiển engine; rootless là cách giảm đặc quyền trên host; còn mức cách ly thực tế phụ thuộc đồng thời vào nhân, quyền tiến trình, mount, chính sách bảo mật, mạng và tài nguyên.

# Giới hạn quyền, thiết bị và khả năng truy cập máy chủ

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao tiến trình trong Docker container vẫn có thể ảnh hưởng đến **Linux host**, dù được đặt trong namespace riêng.
- Phân biệt danh tính người dùng, Linux capabilities, seccomp, cơ chế bảo vệ của Linux Security Modules (LSM) và cấu hình `no-new-privileges`.
- Chọn cách cấp quyền truy cập **thiết bị, thư mục, socket, network và namespace của host** theo nguyên tắc quyền tối thiểu.
- Hiểu tác dụng và giới hạn của `--privileged`, `--device`, `--read-only`, `--user`, `--cap-drop`, `--security-opt` và các tùy chọn liên quan.
- Viết cấu hình chạy bằng Docker CLI/Compose, xác minh bằng `docker inspect` và xử lý lỗi permission mà không tùy tiện mở toàn bộ quyền.

## 1. Vì sao container cần giới hạn quyền truy cập host?

Docker sử dụng Linux namespaces để tạo các góc nhìn riêng về tiến trình, mạng, mount và tài nguyên khác. Cgroups giới hạn mức tiêu thụ CPU, bộ nhớ, số tác vụ. Tuy nhiên, container Linux **chia sẻ Linux kernel** với môi trường đang chạy Docker Engine. Các tiến trình trong container vẫn đưa system call tới kernel đó.

Giả sử một dịch vụ nhận file do người dùng tải lên. Nếu xảy ra lỗ hổng thực thi mã từ xa trong ứng dụng, mã tấn công sẽ chạy với **quyền của tiến trình container**. Hậu quả phụ thuộc vào việc container được phép gọi system call nào, sở hữu capability gì, nhìn thấy host mount nào, truy cập network/thiết bị nào và có điều khiển được Docker Engine hay không.

~~~mermaid
flowchart TB
    A["Ứng dụng trong container<br/>có thể bị lỗi hoặc khai thác"] --> U["Danh tính UID/GID<br/>user namespace"]
    U --> C["Linux capabilities<br/>và no-new-privileges"]
    C --> S["Seccomp + AppArmor/SELinux<br/>nếu được áp dụng"]
    S --> N["Namespace, mount,<br/>device cgroup"]
    N --> K["Linux kernel và tài nguyên host"]
    O["Docker daemon / API<br/>đường quản trị đặc quyền"] -. "Nếu được cấp quyền truy cập" .-> K
    A -. "Mount Docker socket / API" .-> O
~~~

Các lớp kiểm soát phối hợp để giảm tác động của một tiến trình bị xâm nhập. **Không một tùy chọn đơn lẻ nào biến container thành máy ảo có kernel riêng hay bảo đảm cách ly tuyệt đối.** Trong thực tế, cần đặt câu hỏi: ứng dụng cần quyền gì để chạy đúng và điều gì xảy ra nếu quyền đó bị lạm dụng?

## 2. Bản đồ các cơ chế kiểm soát ở runtime

| Cơ chế | Điều khiển chủ yếu | Ví dụ Docker | Điều không thể thay thế |
| --- | --- | --- | --- |
| **UID/GID** | Danh tính dùng để kiểm tra quyền trên file/process | `--user 10001:10001` | Không thay thế capability, seccomp hoặc kiểm soát thiết bị. |
| **User namespace** | Ánh xạ UID/GID giữa container và host | Cấu hình userns-remap/rootless; `--userns` trong trường hợp phù hợp | Không tự chặn mọi system call và mount nguy hiểm. |
| **Capabilities** | Phân rã các quyền đặc biệt truyền thống của root | `--cap-drop ALL`, `--cap-add NET_BIND_SERVICE` | Không tạo giới hạn CPU/RAM hoặc ngăn mọi cách leo thang qua lỗi kernel. |
| **Seccomp** | Lọc một tập system call và đối số theo chính sách | `--security-opt seccomp=...` | Không thay thế kiểm soát quyền file hoặc network. |
| **AppArmor/SELinux** | Chính sách kiểm soát truy cập bắt buộc, tùy hỗ trợ host | `--security-opt apparmor=...`, thiết lập label | Không tự cấp hoặc thu hồi namespace. |
| **no-new-privileges** | Ngăn cơ chế `execve` mang lại đặc quyền mới cho tiến trình và con của nó | `--security-opt no-new-privileges` | Không thu hồi tất cả quyền hiện có. |
| **Mount read-only / tmpfs** | Nơi nào được phép ghi; dữ liệu tồn tại bao lâu | `--read-only`, `--mount ...readonly`, `--tmpfs` | Không ngăn truy cập mạng hay Docker API. |
| **Device access** | Thiết bị host được ánh xạ vào container và quyền thao tác | `--device`, `--device-cgroup-rule` | Không đảm bảo driver an toàn; device vẫn thuộc host. |
| **Namespace sharing** | Chia sẻ tài nguyên host thay vì sử dụng namespace riêng | `--pid=host`, `--network=host`, `--ipc=host` | Không tự cấp mọi quyền của host, nhưng mở rộng phạm vi thấy/ảnh hưởng. |
| **Cgroups / ulimits** | Tài nguyên và số lượng đối tượng mà tiến trình được dùng | `--memory`, `--pids-limit`, `--ulimit` | Không thay thế xác thực và phân quyền truy cập. |

Mỗi lựa chọn đều liên quan một **ranh giới tin cậy**. Ví dụ, `--network=host` ảnh hưởng đến không gian mạng; `--device` liên quan tài nguyên phần cứng; `--mount` liên quan dữ liệu và file hệ thống; quyền Docker API có thể cho phép tạo container với cấu hình mạnh hơn.

## 3. UID/GID trong container: root bên trong có nghĩa gì?

Ứng dụng chạy dưới **UID 0** trong container thường có nhiều quyền hơn một tiến trình không phải root trong cùng không gian tên và trong các capability được cho phép. Tuy nhiên, quyền đó còn phụ thuộc user namespace, capability, mount, LSM và cách Docker daemon vận hành.

Nếu image cấu hình `USER` trong Dockerfile, Docker sử dụng người dùng đó khi tạo container, trừ khi bị ghi đè. Khi không được chỉ định, nhiều image chạy bằng root theo mặc định. Bạn có thể chọn danh tính runtime mà không cần sửa image:

~~~bash
docker run --rm --user 10001:10001 alpine:3.21 id
~~~

Lệnh `id` cho thấy UID và GID của tiến trình trong container. Đây là cách **giảm quyền theo mô hình người dùng Unix**, nhưng có thể khiến ứng dụng không đọc hoặc ghi được một số đường dẫn; cần chuẩn bị quyền sở hữu file, volume và thư mục ghi trước khi triển khai.

### User namespace và quyền trên host

Trong một user namespace, **UID 0 bên trong** có thể được ánh xạ sang **UID không đặc quyền bên ngoài**. Docker hỗ trợ các mô hình như `userns-remap` và **rootless mode**, nhưng chúng không giống hệt nhau:

- **userns-remap:** Docker daemon có thể vẫn chạy với quyền root; danh tính container được ánh xạ sang ID không đặc quyền trên host.
- **Rootless Docker:** Docker daemon và container được chạy dưới người dùng không phải root, với các điều kiện và giới hạn tính năng tùy kernel/cấu hình host.
- **Chạy bằng `--user`:** chỉ chọn UID/GID tiến trình, không đồng nghĩa đã bật user namespace hoặc chuyển Docker daemon sang rootless.

Trong một số cách triển khai, `--userns=host` có thể làm container **không dùng ánh xạ user namespace** theo chính sách remap của daemon. Do đó không dùng tùy chọn này như cách “sửa nhanh” lỗi quyền file mà chưa hiểu tác động bảo mật.

**Lưu ý về bind mount:** UID/GID trên file host và UID/GID nhìn thấy trong container có thể khác nếu ánh xạ user namespace được bật. Khi một container không ghi được volume, cần xem kết hợp `id`, `ls -ln` và cấu hình user namespace; không mặc định sửa bằng `chmod 777`.

## 4. Linux capabilities: tách quyền của root thành từng khả năng

Trên Linux, một phần quyền đặc biệt của root được chia thành nhiều **capabilities** như quyền cấu hình mạng, thay đổi chủ sở hữu file, phát tín hiệu cho tiến trình, mount filesystem hoặc can thiệp cấu hình hệ thống.

Docker thông thường cấp cho container một **tập capability mặc định bị giới hạn**. Có thể giảm hoặc bổ sung có chủ đích:

~~~bash
# Chạy không giữ capability do Docker cấp mặc định
docker run --rm --cap-drop ALL alpine:3.21 id

# Chỉ thêm capability cần thiết sau khi đã giảm toàn bộ
docker run --rm --cap-drop ALL --cap-add NET_BIND_SERVICE \
  alpine:3.21 sh -c 'echo "Capability configured"'
~~~

Ví dụ thứ hai chỉ minh họa cách khai báo: chương trình `echo` không thực sự cần `NET_BIND_SERVICE`. Capability này thường liên quan khả năng bind cổng TCP/UDP đặc quyền theo chính sách kernel, nhưng ngưỡng cổng thấp cũng phụ thuộc cấu hình như `net.ipv4.ip_unprivileged_port_start` trong môi trường Linux cụ thể.

| Capability | Khả năng có thể liên quan | Lưu ý cấp quyền |
| --- | --- | --- |
| `NET_BIND_SERVICE` | Bind các cổng mạng được hệ thống coi là đặc quyền. | Chỉ thêm nếu ứng dụng thật sự cần. |
| `NET_ADMIN` | Nhiều thao tác quản trị giao diện/tuyến/cấu hình mạng. | Quyền rộng; cân nhắc giải pháp quản trị ngoài container. |
| `SYS_PTRACE` | Một số thao tác tracing/debug process. | Dành cho ca chẩn đoán có kiểm soát, có thêm ràng buộc khác. |
| `SYS_ADMIN` | Nhiều thao tác quản trị hệ thống khác nhau. | **Rất rộng**, không phải “chìa khóa nhỏ” để chạy một lệnh lỗi. |
| `MKNOD` | Tạo node thiết bị với điều kiện bổ sung. | Vẫn chịu thiết bị cgroup và quyền kernel. |

**Capability không đồng nghĩa đảm bảo hành động được phép:** một thao tác vẫn có thể bị chặn bởi UID/GID, seccomp, LSM, namespace, device cgroup hoặc chính sách host. Khi gặp “Operation not permitted”, cần xác định tầng chặn thật trước khi thêm capability.

### Không đồng nhất `--cap-add ALL` với `--privileged`

`--cap-add ALL` yêu cầu thêm nhiều capability mà runtime hỗ trợ, nhưng `--privileged` mở rộng **nhiều cơ chế hơn**: quyền đối với thiết bị và một số chính sách cách ly/bảo vệ cũng có thể bị nới lỏng. Cả hai đều không phù hợp làm lựa chọn mặc định cho ứng dụng nhận dữ liệu không tin cậy.

## 5. Seccomp và các chính sách bảo vệ bắt buộc

### 5.1. Seccomp giới hạn system call

Seccomp (secure computing mode, thường qua bộ lọc BPF) cho phép Linux kernel quyết định có chấp nhận một system call hay không dựa trên chính sách đã cấu hình. Docker Engine trên Linux thông thường có **seccomp profile mặc định** để giảm quyền truy cập vào một số thao tác kernel không cần thiết.

Bạn có thể chỉ định profile tùy biến:

~~~bash
docker run --rm --security-opt seccomp=/path/to/profile.json \
  alpine:3.21 true
~~~

`/path/to/profile.json` là đường dẫn giả định tới profile seccomp hợp lệ trên máy có Docker CLI/daemon tương ứng với cách Docker xử lý profile. **Không chạy nguyên xi** khi chưa có file profile đã được kiểm tra. Chỉ cho phép một số system call có thể làm ứng dụng không khởi động hoặc gặp lỗi khó đoán vì nhiều thư viện cần lời gọi kernel ở bên dưới.

Tùy chọn `--security-opt seccomp=unconfined` gỡ lọc seccomp theo cấu hình đó và mở thêm bề mặt tấn công. Chỉ xem đây là phép thử chẩn đoán có kiểm soát, không dùng làm “cách sửa” mặc định cho production.

### 5.2. AppArmor, SELinux và LSM

**Linux Security Modules (LSM)** cung cấp các chính sách truy cập bổ sung. Trên host được cấu hình:

- **AppArmor** có thể gắn một profile giới hạn hành động của tiến trình; Docker có thể áp profile mặc định hoặc một profile được cài đặt riêng.
- **SELinux** có thể áp label và chính sách type enforcement cho process/file, gồm dữ liệu được mount nếu cấu hình phù hợp.

Chúng hoạt động **cùng** UID/GID, capabilities, namespace và seccomp. Một quyền ghi file có thể bị từ chối dù UID có vẻ đủ vì chính sách LSM trên host.

Ví dụ cách tham chiếu profile AppArmor đã được host cài:

~~~bash
docker run --rm --security-opt apparmor=my-docker-profile \
  alpine:3.21 true
~~~

`my-docker-profile` là tên minh họa, phải có profile tồn tại và được hỗ trợ. SELinux không có mặt trên mọi Docker host; hành vi mount label và tùy chọn liên quan cần được thiết kế theo chính sách của distro/hạ tầng.

### 5.3. `no-new-privileges`: hạn chế leo thang qua exec

~~~bash
docker run --rm --security-opt no-new-privileges:true \
  alpine:3.21 id
~~~

Thiết lập này yêu cầu kernel không cho tiến trình và tiến trình con có thêm đặc quyền nhờ các cơ chế của `execve`, chẳng hạn chương trình setuid hoặc file capabilities có thể nâng quyền trong điều kiện khác. Nó **không thu hồi tất cả quyền đã tồn tại**, không làm root tự động thành non-root và không thay thế seccomp/LSM.

Một cấu hình giảm quyền thường dùng **kết hợp**: chạy non-root, drop capabilities không cần, dùng profile seccomp/LSM phù hợp, đặt `no-new-privileges` và giới hạn các mount/thiết bị.

## 6. `--privileged`: tại sao tiện nhưng nguy hiểm?

Khi container không chạy vì lỗi quyền, nhiều hướng dẫn thiếu kiểm soát đề xuất thêm `--privileged`. Tuy nhiên, tùy chọn này làm container có **phạm vi quyền rất rộng**, bao gồm nhiều Linux capabilities, quyền truy cập nhiều thiết bị trên host và thay đổi một số cơ chế bảo vệ so với cấu hình mặc định.

**Tình huống:** Một ứng dụng cần giao tiếp cổng USB để đọc cảm biến. Thay vì chạy container với `--privileged`, nên xác định:

1. Thiết bị cụ thể trên host (ví dụ `/dev/ttyUSB0`) và driver cần thiết.
2. Quyền truy cập node thiết bị và user/group nào sử dụng được.
3. Có cần ánh xạ **một thiết bị** bằng `--device` hay không.
4. Sau khi cấp đúng thiết bị, container có thực sự cần thêm capability nào không.

Chỉ những tác vụ hạ tầng đặc biệt (ví dụ một số container làm nhiệm vụ quản trị host với cơ chế kiểm soát chặt) mới có thể cần đặc quyền rộng. Khi đó phải coi container là thành phần có quyền cao và thiết kế quy trình bảo vệ tương ứng.

**Không kết luận** rằng mọi container với `--privileged` đều sẽ thoát ra host ngay lập tức; rủi ro nằm ở việc các lớp hạn chế bị giảm mạnh, khiến hậu quả khi ứng dụng bị khai thác có thể nghiêm trọng hơn.

## 7. Chỉ cấp thiết bị host mà ứng dụng thực sự cần

Container bình thường có quyền truy cập **một tập thiết bị được chọn**, không mặc nhiên được sử dụng toàn bộ `/dev` của host. Để ứng dụng giao tiếp camera, USB serial, thiết bị đo hoặc một GPU, cần xác định đúng thiết bị và cơ chế runtime hỗ trợ.

### 7.1. Linux: ánh xạ bằng `--device`

Ví dụ giả định host có thiết bị serial `/dev/ttyUSB0`:

~~~bash
# Chỉ là ví dụ: chỉ chạy khi thiết bị này thật sự tồn tại trên host
docker run --rm \
  --device=/dev/ttyUSB0:/dev/ttyUSB0:rwm \
  --user 10001:10001 \
  my-serial-reader:1.0
~~~

Cú pháp chung là `--device=HOST_PATH:CONTAINER_PATH:PERMISSIONS`. Các ký tự `r`, `w`, `m` lần lượt liên quan quyền đọc, ghi và tạo node thiết bị; quyền thực tế còn chịu kiểm tra Unix permissions, Linux capabilities và chính sách kernel/LSM.

Trong ví dụ, `my-serial-reader:1.0` là tên image giả định. **Chạy non-root là một phần của giải pháp**, nhưng bạn còn phải cấp quyền group/ACL phù hợp để UID 10001 dùng được thiết bị. Không nên mở `chmod 666` cho mọi thiết bị host chỉ để khắc phục lỗi permission.

### 7.2. Device cgroup rule cho thiết bị xuất hiện động

Trong một số tình huống thiết bị có major/minor thay đổi, Docker hỗ trợ `--device-cgroup-rule` để đặt quy tắc truy cập theo loại, major và minor của device:

~~~bash
# Cú pháp minh họa: 'c' = character device, 188 là ví dụ major của ttyUSB
docker run --rm --device-cgroup-rule='c 188:* rwm' alpine:3.21 true
~~~

**Quy tắc device cgroup không tự tạo node thiết bị bên trong container.** Vẫn phải có cách cho container nhìn thấy node tương ứng (ví dụ tạo node theo quy trình phù hợp hoặc mount được cấu hình), đồng thời phải kiểm tra quyền UID/GID và security policy. Không nên dùng wildcard lớn hơn nhu cầu thực.

### 7.3. GPU và runtime chuyên dụng

Với GPU NVIDIA trên môi trường tương thích, Docker có tham số:

~~~bash
# Chỉ sử dụng sau khi host đã cài driver và NVIDIA Container Toolkit/runtime phù hợp
docker run --rm --gpus all IMAGE_CUDA_PHU_HOP nvidia-smi
~~~

`IMAGE_CUDA_PHU_HOP` là placeholder cho image có công cụ và thư viện tương thích. `--gpus all` yêu cầu cấp GPU theo tích hợp runtime, không phải bảo đảm mọi GPU/host đều hỗ trợ. Khi ứng dụng chỉ cần một thiết bị, nên chọn phạm vi thiết bị hẹp nhất theo khả năng của driver và nền tảng.

Nếu Docker Engine chạy trong VM (như Docker Desktop), khả năng truy cập thiết bị còn phụ thuộc **device passthrough của VM**, không chỉ tham số Docker.

## 8. Bind mount, volume và Docker socket: đường truy cập dữ liệu host

### 8.1. Bind mount có thể làm lộ hoặc thay đổi file host

Với bind mount, một đường dẫn ở **máy chạy Docker daemon** được hiển thị trong container. Ví dụ trên Linux host:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/app-config,dst=/etc/app,readonly \
  alpine:3.21 ls -la /etc/app
~~~

Điều kiện: `/srv/app-config` phải tồn tại trên host của daemon và Docker có quyền truy cập. Tham số `readonly` làm mount này **chỉ đọc từ góc nhìn container**, phù hợp khi ứng dụng cần file cấu hình nhưng không cần ghi lên host.

Nếu dùng `src=/` và cho ghi toàn bộ root filesystem của host, tiến trình container có thể tác động đến file hệ thống tùy quyền. Hạn chế bind mount vào **đúng thư mục cần thiết**, đặt `readonly` khi có thể và đừng đặt secret hoặc khóa host vào thư mục container không cần đọc.

Volume do Docker quản lý có vòng đời riêng với container. Volume thuận tiện cho dữ liệu ứng dụng cần lưu lâu dài, nhưng **không tự tạo một ranh giới phân quyền an toàn**: container có quyền mount volume và UID/GID phù hợp vẫn có thể đọc/ghi dữ liệu bên trong.

### 8.2. Docker socket là một quyền quản trị đặc biệt

Trên nhiều Linux host, Docker Engine lắng nghe ở `/var/run/docker.sock`. Nếu bạn bind mount socket này vào container, phần mềm bên trong có thể gửi yêu cầu tới **Docker API của host** khi có quyền truy cập socket.

Ví dụ cấu hình cần nhận diện khi audit (chỉ minh họa, **không chạy trên môi trường thật**):

~~~text
--mount type=bind,src=/var/run/docker.sock,dst=/var/run/docker.sock
~~~

Một chương trình có quyền điều khiển Docker daemon thông thường có thể yêu cầu tạo container mới, gắn host filesystem hoặc dùng thiết bị/đặc quyền rộng hơn; do đó quyền Docker API thường tương đương **quyền quản trị rất cao trên host**. Đây là rủi ro dù container hiện tại chạy bằng non-root hoặc bật `--read-only`.

Nếu pipeline hay ứng dụng cần build image, ưu tiên **builder/runner được tách quyền** và endpoint phù hợp theo chính sách của tổ chức. Không đặt Docker socket vào một ứng dụng web nhận nội dung không tin cậy chỉ vì cần “chạy một lệnh Docker”.

### 8.3. Root filesystem chỉ đọc và khu vực ghi tạm thời

Docker có tùy chọn `--read-only` để ngăn ghi lên lớp root filesystem của container:

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  alpine:3.21 sh -c 'echo ok >/tmp/result; cat /tmp/result'
~~~

Ở ví dụ này, chương trình có thể ghi `/tmp` vì nó là một tmpfs được cấp **có chủ đích**, còn root filesystem được cấu hình read-only. `--read-only` không làm toàn bộ volume, bind mount, tmpfs hay tài nguyên `/dev` trở nên không thể ghi; bạn cần xét từng mount riêng.

Các ứng dụng thường cần ghi cache, PID file, socket Unix hoặc log vào đường dẫn cụ thể. Trước khi bật root filesystem chỉ đọc, liệt kê chính xác các đường dẫn cần ghi và cấp volume/tmpfs có giới hạn, tránh mở lại toàn bộ filesystem.

## 9. Không gian tên của host: chia sẻ có chủ đích hay mất ranh giới?

Docker thông thường sử dụng các namespace riêng ở mức phù hợp. Một số tùy chọn runtime cho phép **dùng chung namespace với host** để đáp ứng nhu cầu quan sát hoặc hệ thống.

| Tùy chọn | Thay đổi chính | Rủi ro và lưu ý |
| --- | --- | --- |
| `--network=host` | Container dùng network namespace của host trên môi trường hỗ trợ. | Ứng dụng có thể bind cổng trực tiếp trên host; mapping `-p` không áp dụng theo cách bridge thông thường. |
| `--pid=host` | Container nhìn thấy không gian PID của host. | Có thể thấy thêm tiến trình host; khả năng thao tác còn phụ thuộc UID/capabilities/LSM. |
| `--ipc=host` | Chia sẻ IPC namespace của host. | Có thể truy cập tài nguyên IPC của host theo quyền liên quan. |
| `--uts=host` | Chia sẻ UTS namespace như hostname. | Giảm mức cách ly tên host và các tài nguyên UTS liên quan. |
| `--userns=host` | Sử dụng user namespace của host theo chính sách runtime. | Có thể làm mất lợi ích user namespace remapping cho container cụ thể. |
| `--cgroupns=host` | Dùng cgroup namespace của host. | Thay đổi tầm nhìn cây cgroup; không tự thay thế quyền hệ thống. |

Một số tùy chọn có hành vi hoặc mức hỗ trợ khác nhau trên Docker Desktop, Windows containers và môi trường rootless. Đặc biệt, `--network=host` trên Linux không tạo IP riêng cho container. Điều đó có thể làm xung đột cổng với dịch vụ khác của host và bỏ đi lợi ích của network namespace riêng.

### Vì sao nhìn thấy không đồng nghĩa toàn quyền?

Ví dụ `--pid=host` có thể làm `ps` trong container nhìn thấy tiến trình ngoài container. Nhưng gửi tín hiệu hoặc truy cập dữ liệu của tiến trình vẫn chịu kiểm tra quyền và các cơ chế bảo vệ khác. Dù vậy, chia sẻ namespace **mở rộng bề mặt tương tác**, vì vậy chỉ dùng khi workload thực sự cần và đã được kiểm tra.

## 10. Kiểm soát tài nguyên và số file descriptor cũng là một phần cấu hình chạy

Một ứng dụng bị lỗi có thể sinh quá nhiều tiến trình, dùng toàn bộ RAM hoặc làm host chịu tải CPU nặng. Giới hạn tài nguyên cần kết hợp với quyền truy cập:

~~~bash
docker run --rm \
  --cpus=0.5 \
  --memory=256m \
  --pids-limit=64 \
  --ulimit nofile=1024:2048 \
  alpine:3.21 sh -c 'ulimit -n; echo "configured"'
~~~

Ý nghĩa:

- `--cpus=0.5` yêu cầu quota CPU tương đương khoảng nửa CPU logic.
- `--memory=256m` yêu cầu hard limit bộ nhớ của cgroup; có thể xảy ra OOM nếu dùng quá giới hạn và reclaim không đủ.
- `--pids-limit=64` giới hạn số tác vụ (bao gồm thread theo cách kernel đếm) thuộc cgroup.
- `--ulimit nofile=1024:2048` cấu hình soft/hard limit file descriptor ở mức tiến trình.

Cgroups và ulimit kiểm soát **tiêu thụ tài nguyên**, không phải quyền đọc secret, quyền truy cập thiết bị hay khả năng gọi Docker API. Một ứng dụng vẫn có thể gây sự cố logic, giữ khóa dữ liệu hoặc gửi request ra ngoài dù CPU/RAM đã bị giới hạn.

## 11. Phòng thực hành: chạy container quyền tối thiểu

Mục tiêu: xây dựng một container thử nghiệm có **UID không phải root**, không capability bổ sung, bị hạn chế tăng đặc quyền, root filesystem chỉ đọc và chỉ được ghi vào `/tmp`. Không cần phần cứng đặc biệt hoặc Docker socket host.

**Điều kiện:** Docker Engine đang chạy Linux containers; image `alpine:3.21` có thể tải nếu chưa có. Các lệnh dùng cú pháp Bash với dấu `\` để xuống dòng; trên PowerShell hãy viết một dòng hoặc chuyển sang dấu nối dòng PowerShell. Chỉ chạy trong Docker Engine bạn được phép quản lý.

### Bước 1 — Chạy container thử nghiệm

~~~bash
docker run -d --name runtime-guard-lab \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --network none \
  --pids-limit 64 \
  --memory 128m \
  alpine:3.21 sleep 300
~~~

Chương trình `sleep 300` giữ container hoạt động đủ để quan sát. Không thêm `--privileged` hoặc mount đặc quyền trong bài thực hành này.

### Bước 2 — Quan sát cấu hình Docker nhận được

~~~bash
docker ps --filter name=runtime-guard-lab

docker inspect --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} NetworkMode={{.HostConfig.NetworkMode}} PidsLimit={{.HostConfig.PidsLimit}}' \
  runtime-guard-lab

docker inspect --format \
  'CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}' \
  runtime-guard-lab
~~~

Kết quả thường cho thấy `User=10001:10001`, `Privileged=false`, `ReadonlyRootfs=true`, `NetworkMode=none` và `PidsLimit=64`. Docker lưu cấu hình trong `HostConfig`, nhưng **việc cơ chế nào được kernel thực thi còn phụ thuộc hỗ trợ host/runtime**. Kiểm tra cả bên trong container khi cần.

### Bước 3 — Kiểm tra giới hạn từ bên trong

~~~bash
docker exec runtime-guard-lab sh -c 'id; grep "^Cap" /proc/self/status; echo ok >/tmp/check; cat /tmp/check'
~~~

`id` hiển thị UID/GID; các trường `Cap*` trong `/proc/self/status` mô tả tập capability của tiến trình ở dạng hex. `/tmp` ghi được vì được gắn tmpfs.

Thử ghi vào `/etc`:

~~~bash
# Lỗi "Read-only file system" là kết quả dự kiến
docker exec runtime-guard-lab sh -c 'echo invalid >/etc/runtime-guard-test'
~~~

Lệnh ghi phải thất bại vì root filesystem được đặt read-only. Không cần đổi quyền của `/etc` hoặc dùng root để "sửa" lỗi này: đây là chính sách chủ ý.

### Bước 4 — Dọn dẹp

~~~bash
docker rm -f runtime-guard-lab
~~~

Chỉ xóa container lab. Không gọi lệnh dọn dẹp hàng loạt như `docker system prune` trên môi trường đang dùng chung nếu không xác định rõ phạm vi. Bài thực hành không dùng volume; dữ liệu trong tmpfs và writable layer của container biến mất khi container bị xóa.

## 12. Ví dụ tương đương bằng Docker Compose

Compose giúp khai báo các giới hạn runtime ngay cùng cấu hình service. Dưới đây là ví dụ có thể dùng cho môi trường thực hành:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "echo started; sleep 300"]
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    privileged: false
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=16m
    network_mode: "none"
    pids_limit: 64
    mem_limit: 128m
    restart: "no"
~~~

Giả sử file được lưu dưới tên `compose.yaml`, có thể chạy:

~~~bash
docker compose -f compose.yaml config
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
docker compose -f compose.yaml exec worker id
docker compose -f compose.yaml down
~~~

`docker compose config` hiển thị cấu hình sau khi Compose xử lý; `docker inspect` trên container đã tạo giúp xác nhận những giá trị Docker Engine nhận. Khóa cấu hình và mức hỗ trợ tùy phiên bản Compose/backend; không mặc định mọi backend áp đúng một chính sách giống nhau.

### Khi bắt buộc dùng thiết bị trong Compose

Một service đọc USB serial trên **Linux host có thiết bị tương ứng** có thể khai báo:

~~~yaml
services:
  serial-reader:
    image: my-serial-reader:1.0
    user: "10001:10001"
    devices:
      - "/dev/ttyUSB0:/dev/ttyUSB0:rwm"
    privileged: false
~~~

Đây là minh họa. Trước khi chạy, phải có image ứng dụng thật, device node tồn tại ở **host của Docker daemon**, quyền Unix phù hợp và chính sách truy cập đã được phê duyệt. Nếu cần quyền group trên device, cân nhắc `group_add` với GID thực tế từ host hoặc udev/ACL tương ứng; không tự suy đoán một GID cố định giữa các máy.

## 13. Chẩn đoán lỗi truy cập mà không mở toàn quyền

| Triệu chứng | Cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Ghi file trong container bị `Read-only file system` | `--read-only`, cấu hình mount `readonly`, thư mục ghi tạm. | Cấp **đúng** tmpfs/volume cho đường dẫn cần ghi. |
| Ghi bind mount bị `Permission denied` | UID/GID tiến trình, ownership/ACL của host, user namespace, LSM. | Kiểm tra `id`, quyền host, mount label; điều chỉnh quyền hẹp. |
| Lệnh mạng cần quyền quản trị báo `Operation not permitted` | Linux capabilities, network namespace, seccomp/LSM. | Xác minh syscall/tác vụ; cân nhắc capability tối thiểu nếu cần thực sự. |
| Không tìm thấy `/dev/ttyUSB0` trong container | Device không được ánh xạ, host không có thiết bị hoặc thiết bị đổi tên. | Xác minh node trên host, `--device`, cơ chế hotplug, driver. |
| Có device nhưng ứng dụng không mở được | Quyền node, GID, device cgroup, seccomp, LSM hoặc driver. | Kiểm tra từng lớp thay vì mặc định `--privileged`. |
| Socket Docker báo `permission denied` | Container không có socket, UID không có quyền truy cập hoặc daemon ở endpoint khác. | Thiết kế lại cách build/điều khiển Docker; hạn chế cấp socket trực tiếp. |
| Container cần `--pid=host` để tìm tiến trình | Đang cách ly PID namespace; công cụ quan sát không được thiết kế phù hợp. | Xác định nhu cầu observability, cân nhắc công cụ host/agent riêng. |
| Ứng dụng cần bind cổng 80 nhưng thất bại | UID/capability, cổng bị chiếm hoặc ngưỡng privileged port. | Kiểm tra log, `ss` trên host khi phù hợp, ánh xạ cổng cao hoặc cấp quyền tối thiểu. |
| Container dừng do OOM hoặc không spawn được process | Memory/PIDs cgroup, `ulimit`, giới hạn cgroup cha. | `docker inspect`, `docker stats`, events và counters của kernel. |
| Chính sách chạy được local nhưng lỗi khi chuyển host | AppArmor/SELinux, kernel, rootless, Docker Desktop VM, driver khác. | Ghi rõ yêu cầu môi trường, đối chiếu cấu hình và thử staging. |

Quy trình phân tích:

1. **Xác nhận đúng Docker Engine**: `docker context show` và `docker info` khi dùng nhiều môi trường.
2. **Đọc cấu hình thực tế**: `docker inspect CONTAINER`, tập trung vào `Config.User` và `HostConfig`.
3. **Xác định đối tượng bị từ chối**: file, device, network, system call, process hoặc giới hạn tài nguyên.
4. **Kiểm tra chính sách ở host**: UID/GID, user namespace, cgroup, LSM, quyền device, host mount, Docker socket và log kernel phù hợp.
5. **Thay đổi nhỏ nhất có thể** và kiểm chứng lại cả chức năng lẫn phạm vi quyền thực tế.

Khi cần debug, các công cụ hữu ích gồm:

~~~bash
docker inspect --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadOnly={{.HostConfig.ReadonlyRootfs}}' ten-container
docker inspect --format 'Devices={{json .HostConfig.Devices}}' ten-container
docker inspect --format 'Mounts={{json .Mounts}}' ten-container
docker inspect --format 'SecurityOpt={{json .HostConfig.SecurityOpt}}' ten-container
docker logs --tail 100 ten-container
~~~

Trong container đang chạy:

~~~bash
docker exec ten-container id
docker exec ten-container sh -c 'grep "^Cap" /proc/self/status'
~~~

`ten-container` chỉ là placeholder. Không phải image nào cũng có shell, `grep` hoặc tiện ích chẩn đoán; với image distroless, cần công cụ quan sát ngoài container hoặc một quy trình debug được kiểm soát phù hợp.

## 14. Thiết kế cấu hình quyền theo threat model

Không phải mọi dịch vụ cần cùng một mức truy cập. Bảng sau là điểm bắt đầu để phân tích, **không phải cấu hình có thể áp dụng mù quáng**:

| Workload | Thường cần | Nên tránh hoặc cân nhắc kỹ |
| --- | --- | --- |
| API/web service đọc cấu hình và gọi database | User không phải root; network chỉ tới dependency; read-only config; thư mục ghi tạm có giới hạn. | `--privileged`, bind mount root filesystem host, Docker socket. |
| Worker xử lý hàng đợi | User riêng, network cần thiết, volume chỉ nếu có state, RAM/PIDs quota. | Chia sẻ namespace host không có lý do, quyền ghi vào thư mục hệ thống. |
| Dịch vụ đọc thiết bị serial | Thiết bị và quyền GID/ACL cụ thể; mount đúng device. | Mở toàn bộ `/dev` hoặc `--privileged` chỉ để đọc một thiết bị. |
| Công cụ giám sát host | Chỉ các mount, namespace, API và capabilities thực sự cần để đo. | Có quyền sửa host nếu chỉ cần đọc; mount Docker socket không hạn chế. |
| Công cụ build/pipeline | Builder/runner cách ly, credentials cấp theo job, quyền truy cập registry theo phạm vi. | Đưa Docker socket của host chung vào job không tin cậy. |

Một cấu hình tối thiểu thường gồm các quyết định: **user nào**, **capability nào**, **system call và LSM policy nào**, **mount nào**, **network nào**, **thiết bị nào** và **ngân sách tài nguyên bao nhiêu**. Cần kiểm tra cả quyền của Docker Engine và ranh giới tin cậy của host/VM.

### Quy tắc vận hành thực tế

- Chọn image có user không đặc quyền hoặc áp `--user` tương ứng; chuẩn bị file/volume ownership phù hợp.
- Bỏ capability không cần rồi chỉ thêm capability có thể giải thích bằng nhu cầu thực tế.
- Giữ seccomp/LSM bảo vệ phù hợp; khi cần tùy chỉnh, kiểm thử trên staging và kiểm tra bản ghi từ chối.
- Dùng root filesystem read-only và tmpfs/volume được cấp phép với dịch vụ phù hợp.
- Bind mount tối thiểu, ưu tiên read-only và không đặt credentials ở đường dẫn rộng.
- Chỉ cấp device cụ thể; với hotplug cần cơ chế phù hợp trên host, không mở toàn bộ thiết bị.
- Tránh host namespace và Docker socket trừ khi có nhu cầu đã đánh giá.
- Đặt giới hạn CPU, RAM, PIDs và ulimit phù hợp với tải thực tế.
- Kiểm chứng cấu hình trên **Docker Engine đích** vì Docker Desktop, rootless và distro Linux có thể khác nhau.

## 15. Bài tập suy luận

**Tình huống A.** Một container chạy bằng `--user 10001:10001` nhưng được mount `/var/run/docker.sock` và tiến trình có quyền kết nối socket. Có thể xem container đã bị giới hạn an toàn vì không chạy root không?

*Gợi ý:* Không. Quyền truy cập Docker API có thể cho phép điều khiển Docker daemon và tài nguyên host. Danh tính non-root trong container không xóa bỏ quyền quản trị thông qua socket nếu tiến trình sử dụng được nó.

**Tình huống B.** Ứng dụng cần ghi file tạm vào `/tmp` nhưng root filesystem bị khóa bằng `--read-only`. Phương án nào phù hợp hơn giữa gỡ `--read-only` và gắn tmpfs cho `/tmp`?

*Gợi ý:* Gắn tmpfs có giới hạn vào đúng thư mục cần ghi thường giữ được lợi ích root filesystem chỉ đọc. Phải xác định nhu cầu thực tế và giới hạn dung lượng.

**Tình huống C.** Thiết bị `/dev/ttyUSB0` đã được gắn vào container bằng `--device`, nhưng user 10001 vẫn gặp `Permission denied`. Có thể nguyên nhân là gì?

*Gợi ý:* UID/GID không có quyền trên device node, thiếu GID/ACL, LSM hoặc chính sách thiết bị. Kiểm tra từng lớp; `--privileged` không phải phương án đầu tiên.

**Tình huống D.** Một container có `--cap-drop ALL`. Điều đó có đảm bảo không thể đọc file bí mật được bind mount vào container không?

*Gợi ý:* Không. Truy cập file vẫn phụ thuộc UID/GID, mount và LSM. Nếu file được mount và tiến trình có quyền đọc, việc drop capability không tự ẩn dữ liệu.

**Tình huống E.** Một service cần sử dụng CPU 0.5 và giao tiếp mạng ra cơ sở dữ liệu. Có nên dùng `--network=host` để đáp ứng quota CPU không?

*Gợi ý:* Không. Quota CPU do cgroup kiểm soát (ví dụ `--cpus=0.5`), còn network namespace là cơ chế khác. Chỉ chia sẻ mạng host khi có nhu cầu mạng đã được xác định.

**Tình huống F.** Bật `no-new-privileges` nhưng ứng dụng đã chạy bằng UID 0 và được cấp capability rộng. Tùy chọn này có ngay lập tức thu hồi mọi quyền không?

*Gợi ý:* Không. Nó giới hạn việc có thêm đặc quyền qua `execve`, không xóa toàn bộ quyền hiện có. Cần thiết kế UID/GID và capability độc lập.

## 16. Kết luận và liên hệ các chủ đề Docker tiếp theo

Khi triển khai Docker, giới hạn quyền là một **thiết kế nhiều lớp**: UID/GID và user namespace điều khiển danh tính; capabilities và `no-new-privileges` giới hạn đặc quyền; seccomp/LSM hạn chế hành động; mount, device và network/namespace xác định host resource có thể tiếp cận; cgroups/ulimits kiểm soát mức tiêu thụ.

Hãy bắt đầu từ nhu cầu của ứng dụng, chọn quyền tối thiểu, quan sát kết quả bằng `docker inspect` và log rồi điều chỉnh theo bằng chứng. Cách tiếp cận này giúp cấu hình container an toàn hơn, giảm rủi ro từ Dockerfile/image và giữ khả năng giải thích, chẩn đoán khi chạy dịch vụ bằng Docker Engine hoặc Docker Compose.

## Tài liệu tham khảo chính thức

- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): tổng quan về ranh giới cách ly, quyền và thực hành vận hành an toàn.
- [Docker Docs — Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities): `--privileged`, `--device`, `--cap-add` và `--cap-drop`.
- [Docker Docs — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): lọc system call và profile mặc định.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): Docker daemon và container chạy dưới người dùng không phải root.
- [Docker Docs — Isolate containers with a user namespace](https://docs.docker.com/engine/security/userns-remap/): ánh xạ UID/GID của container với host.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): ý nghĩa đường dẫn host và tùy chọn read-only.
- [Docker Compose file reference — Services](https://docs.docker.com/reference/compose-file/services/): `cap_drop`, `security_opt`, `devices`, `read_only` và các thuộc tính service.

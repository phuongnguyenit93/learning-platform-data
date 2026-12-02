# Giảm Linux capabilities và tránh cấp quyền quá rộng

Một ứng dụng Java HTTP trong container chỉ cần đọc cấu hình, kết nối PostgreSQL và lắng nghe trên cổng 8080. Khi triển khai, ứng dụng gặp lỗi `Operation not permitted`. Một thành viên trong nhóm đề xuất chạy lại bằng `--privileged` để “cho hết quyền, khỏi lỗi”. Cách sửa này có thể khiến lỗi biến mất nhưng cũng **mở rộng đặc quyền của container vượt xa nhu cầu của ứng dụng**, tạo thêm đường tấn công nếu image hoặc ứng dụng bị xâm nhập.

Trên Linux, **capabilities** chia nhiều quyền vốn từng gắn với tài khoản root thành các quyền nhỏ hơn, như đổi owner file (`CAP_CHOWN`), quản trị mạng (`CAP_NET_ADMIN`), dùng raw socket (`CAP_NET_RAW`) hoặc những thao tác quản trị hệ thống rất rộng (`CAP_SYS_ADMIN`). Docker có thể **bỏ capability không cần thiết** bằng `--cap-drop` và **chỉ cấp lại capability thực sự cần** bằng `--cap-add`. Đây là nguyên tắc **least privilege — đặc quyền tối thiểu**.

Bài thuộc chương **Bảo mật container** của module Docker với phạm vi Docker Engine, image, container, Dockerfile, BuildKit, Compose, network, volume, runtime resource limits, kiểm soát chuỗi cung ứng và vận hành. Trọng tâm là **hiểu quyền ở tầng Linux kernel, giảm Linux capabilities đúng cách và tránh cấp quyền quá rộng**, đồng thời giải thích vì sao capability không thay thế user không phải root, seccomp, AppArmor/SELinux hay bảo mật Docker Engine.

**Sau bài học**, bạn có thể đọc và diễn giải các capability set của tiến trình, so sánh mặc định với `--cap-drop=ALL`, xác định rủi ro của `--privileged` và các capability nhạy cảm, viết `docker run`/Compose hardening, kiểm chứng ứng dụng vẫn hoạt động sau khi bỏ quyền, đồng thời chẩn đoán lỗi thiếu quyền **mà không tắt hàng loạt cơ chế bảo vệ**.

## 1. Vì sao container cần mô hình đặc quyền tối thiểu?

### 1.1. Container không phải máy ảo có kernel riêng

Với Linux containers, process trong container **chia sẻ Linux kernel** của Docker Engine host (trực tiếp trên Linux hoặc bên trong VM/WSL của Docker Desktop). Namespace làm thay đổi góc nhìn của process về PID, network, mount và một số đối tượng khác; cgroup điều tiết tài nguyên. Nhưng kernel vẫn là thành phần xử lý system calls và quyết định process được phép làm gì.

~~~mermaid
flowchart TB
    APP["Ứng dụng web trong container"] --> UID["UID/GID và file permissions"]
    APP --> CAP["Linux capability sets"]
    APP --> FILTER["seccomp syscall filtering"]
    APP --> MAC["AppArmor/SELinux và policy khác"]
    UID --> K["Linux kernel của Docker Engine"]
    CAP --> K
    FILTER --> K
    MAC --> K
    K --> NS["Các namespace được phép"]
    K --> RES["Filesystem, network, devices"]
    RES -.-> H["Host/VM và các workload khác"]
~~~

Không nên hiểu “container đã được cách ly” nghĩa là có thể chạy tùy ý với toàn bộ quyền root. Đặc biệt, quyền trên **mount host**, **host network**, **device** và **Docker daemon socket** có thể làm phạm vi ảnh hưởng vượt khỏi ứng dụng.

### 1.2. Mô hình rủi ro

Giả sử API có lỗ hổng remote code execution (RCE). Nếu attacker điều khiển được process ứng dụng:

- Với **quyền tối thiểu**, attacker vẫn có thể gây hại trong phạm vi dữ liệu mà app truy cập được, nhưng các thao tác đặc quyền khác bị hạn chế hơn.
- Với **capabilities không cần thiết**, attacker có thể có thêm đường tấn công vào network stack, tiến trình, file permissions hoặc kernel tùy capability.
- Với **`--privileged`**, thiết bị và nhiều giới hạn bảo mật bị nới đáng kể; hậu quả tiềm năng nghiêm trọng hơn.
- Với **Docker socket được mount vào container**, attacker có thể điều khiển Docker daemon và tạo container đặc quyền theo khả năng của daemon; điều này có thể mang tính **root-equivalent** đối với host.

Do đó, giảm capability là biện pháp **giảm bề mặt tấn công**, không phải tuyên bố “container đã an toàn tuyệt đối”.

### 1.3. Bảo mật theo lớp

| Kiểm soát | Câu hỏi nó giải quyết | Nó **không** thay thế |
|---|---|---|
| UID/GID, `USER` | Process là ai, quyền file theo DAC thế nào? | Capability sets và seccomp |
| `--cap-drop`/`--cap-add` | Process có thể thực hiện những thao tác đặc quyền kernel nào? | Tách kernel, policy file mount |
| Seccomp | Những system call nào được phép hoặc bị hạn chế? | UID/file permission và cấu hình mạng |
| AppArmor/SELinux | Process được truy cập tài nguyên nào theo MAC policy? | Cgroup limit hay image scanning |
| `no-new-privileges` | Process có được tăng đặc quyền qua `execve` không? | Bỏ những capability đã có |
| Read-only filesystem/mount | Có thể sửa những đường dẫn filesystem nào? | Ngăn truy cập mạng |
| Cgroup CPU/memory/PIDs | Có thể tiêu thụ bao nhiêu tài nguyên? | Chặn thao tác đặc quyền |
| Image signing/scanning | Artifact có tin cậy và có lỗ hổng đã biết không? | Phòng thủ runtime |
| Firewall/network policy | Lưu lượng nào có thể đi vào/ra? | Linux capabilities |

**Least privilege không phải một flag duy nhất**; nó là sự kết hợp giữa identity, capability, policy, mount, network và vận hành.

## 2. Linux capabilities là gì?

### 2.1. Root trên Linux không phải một quyền nguyên khối

Trên Linux truyền thống, UID 0 có nhiều ngoại lệ so với tài khoản thường. Linux capabilities tách một phần các đặc quyền kernel thành các đơn vị có tên `CAP_*`, ví dụ:

- `CAP_CHOWN`: thay đổi owner/group file theo các điều kiện kernel cho phép.
- `CAP_NET_BIND_SERVICE`: bind vào cổng mạng được coi là privileged theo cấu hình hệ thống.
- `CAP_NET_ADMIN`: thực hiện nhiều thao tác cấu hình network.
- `CAP_NET_RAW`: sử dụng raw/packet socket trong các điều kiện thích hợp.
- `CAP_SYS_PTRACE`: những thao tác quan sát/debug process bị giới hạn theo kernel và policy.
- `CAP_SYS_ADMIN`: rất nhiều hoạt động quản trị hệ thống; phạm vi lớn, đặc biệt nhạy cảm.

Một process có UID 0 nhưng **không có capability phù hợp** vẫn có thể bị kernel từ chối thao tác đặc quyền. Ngược lại, một process **không phải root** có thể nhận capability phù hợp qua cơ chế Linux (nếu tất cả điều kiện về executable, file capability, namespace, bounding set và policy cho phép).

**Capability không phải quyền truy cập “tất cả tài nguyên”.** Nhiều quyền vẫn phụ thuộc UID/GID, namespace, LSM, seccomp, mount flags hoặc quyền trên object cụ thể.

### 2.2. Khái niệm capability set

Kernel quản lý nhiều tập capability của mỗi thread/process. Các tên hay gặp trong `/proc/self/status` là:

| Trường | Tên | Ý nghĩa khái quát |
|---|---|---|
| `CapInh` | Inheritable | Những capability có thể tham gia cơ chế kế thừa qua `execve` theo quy tắc kernel |
| `CapPrm` | Permitted | Những capability process được phép có/đưa vào effective theo quy tắc |
| `CapEff` | Effective | Tập capability **đang có hiệu lực cho những phép kiểm tra đặc quyền** |
| `CapBnd` | Bounding | Tập giới hạn trần về khả năng nhận capability qua các lần `execve` phù hợp |
| `CapAmb` | Ambient | Tập capability có thể được giữ qua `execve` của chương trình không privileged theo quy tắc Linux |

~~~mermaid
flowchart LR
    CONF["Docker runtime<br/>CapAdd / CapDrop / user"] --> SETS["Permitted / Effective<br/>Inheritable / Bounding / Ambient"]
    SETS --> CHECK["Kernel permission check<br/>cho từng operation"]
    NS["User/network/mount namespace"] --> CHECK
    LSM["Seccomp + MAC + DAC"] --> CHECK
    CHECK --> OK["Được phép khi tất cả điều kiện đạt"]
    CHECK --> DENY["EPERM / EACCES hoặc lỗi liên quan"]
~~~

**Điểm quan trọng:** chỉ nhìn `CapEff` là chưa đủ để khẳng định process **không thể lấy lại quyền sau một lần `execve`**; cần hiểu thêm bounding/ambient, file capabilities, setuid, user namespace và `no-new-privileges`. Tuy nhiên, trong bài lab `--cap-drop=ALL`, mục tiêu ban đầu là quan sát **các tập quyền bị giảm** và kiểm chứng chức năng app vẫn chạy.

### 2.3. Mỗi thread có credentials theo kernel

Các capability được kernel quản lý ở mức thread credentials (với cách biểu diễn “process capabilities” thường được dùng trong tài liệu). Ứng dụng nhiều thread, việc fork/exec và thay UID có thể làm tập effective/permitted thay đổi theo quy tắc Linux.

Vì vậy, thông tin từ:

~~~sh
grep '^Cap' /proc/self/status
~~~

là capability sets của **process chạy lệnh grep trong shell**, không tự là bằng chứng rằng **mọi process trong container** có tập giống hệt. Để xem tiến trình ứng dụng, phải đọc `/proc/PID/status` cho **đúng PID** có quyền truy cập, ví dụ `/proc/1/status` khi app là PID 1.

### 2.4. Capability names thường được viết hai cách

Docker CLI thường dùng tên ngắn:

~~~text
CHOWN
NET_BIND_SERVICE
NET_RAW
NET_ADMIN
SYS_ADMIN
~~~

Tài liệu kernel dùng tiền tố:

~~~text
CAP_CHOWN
CAP_NET_BIND_SERVICE
CAP_NET_RAW
CAP_NET_ADMIN
CAP_SYS_ADMIN
~~~

Đừng nhầm **tên capability** với Linux group, Docker Compose profile hay environment variable. Một capability là một quyền kernel được định nghĩa theo khả năng của kernel.

## 3. Docker cấp capability mặc định như thế nào?

### 3.1. Mặc định Docker không cấp tất cả quyền root

Trên Linux Engine cấu hình phổ biến, Docker dùng **một tập capability mặc định có giới hạn**, thay vì toàn bộ capability có trong kernel. Tập chính xác có thể khác theo phiên bản Docker/container runtime, daemon, rootless mode và hệ điều hành.

Một số capability thường thấy trong default set ở những bản Docker Engine phổ biến:

| Capability | Nhu cầu lịch sử/điển hình | Có cần cho mọi ứng dụng web? |
|---|---|---|
| `CHOWN` | Đổi owner/group file | Thường không khi file/volume đã có ownership phù hợp |
| `DAC_OVERRIDE` | Vượt một số kiểm tra file permission DAC | Không nên giữ nếu app có quyền file đúng |
| `FOWNER` | Một số thao tác file không thuộc owner | Thường không |
| `SETUID`, `SETGID` | Thay đổi identity theo cơ chế Linux | Không nếu app chạy cố định dưới một UID/GID |
| `NET_BIND_SERVICE` | Bind port privileged theo cấu hình kernel | Thường không nếu app nghe port cao |
| `NET_RAW` | Raw/packet socket | Đa số ứng dụng HTTP không cần |
| `KILL` | Signal process khác theo một số điều kiện | Nhiều app không cần ngoài process thuộc quyền tương ứng |
| `SYS_CHROOT` | Chuyển root directory bằng `chroot` | Đa số app không cần |
| `AUDIT_WRITE`, `SETFCAP`, `FSETID`, `MKNOD` | Một số thao tác audit/permission/device | Chỉ giữ khi có chứng cứ nhu cầu |

Bảng chỉ giải thích **những capability thường có trong default set**, không phải khẳng định tất cả đều luôn được cấp trong mọi Docker Engine hoặc phiên bản.

Nhiều capability nhạy cảm như `SYS_ADMIN` hoặc `NET_ADMIN` **không được thêm mặc định** ở mô hình Docker phổ biến. Việc container “chạy root” không đồng nghĩa đã có các capability này.

### 3.2. Dockerfile `USER` thay đổi identity, không thiết kế toàn bộ capability policy

Ví dụ:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
CMD ["java", "-jar", "/app/app.jar"]
~~~

Đây là Dockerfile **minh họa đường dẫn JAR**, cần build artifact thực tế trước. `USER 10001:10001` làm app chạy không phải root. Nó giảm rủi ro nhưng **không tự xóa mọi cấu hình quyền rộng do `docker run`/Compose cấp**.

Ngược lại, `--cap-drop=ALL` khi app vẫn chạy UID 0 **không biến UID 0 thành UID thường**. Root không có capabilities vẫn có thể đọc/ghi các object mà UID 0 là owner và truy cập tài nguyên được mount theo các quy tắc còn cho phép. Vì vậy, nên kết hợp **non-root + bỏ capability** khi ứng dụng không cần đặc quyền.

### 3.3. Quyền ảnh hưởng bởi user namespace/rootless

Docker Engine có thể chạy:

- **Rootful daemon:** daemon có đặc quyền cao trên Linux host; process trong container chịu user namespace/capability policy tùy cấu hình.
- **User namespace remapping:** UID root bên trong có thể được map sang UID không đặc quyền ở host.
- **Rootless Docker:** daemon/container runtime hoạt động trong mô hình ít đặc quyền hơn trên host, với giới hạn hỗ trợ riêng cho capability, network/storage.

Một `CAP_NET_ADMIN` trong **network/user namespace được phép** không mặc nhiên mang quyền quản trị toàn bộ host. Nhưng nếu container dùng `--network host`, thêm capability nhạy cảm, mount host hoặc cấu hình namespace rộng, phạm vi tác động có thể khác rõ. **Đừng dựa vào namespace như lý do để cấp quyền thừa**.

## 4. Những capability cần cân nhắc đặc biệt

### 4.1. Nhóm quyền nhạy cảm

| Capability | Khả năng/ý nghĩa | Vì sao phải thận trọng |
|---|---|---|
| `CAP_SYS_ADMIN` | Tập rộng các thao tác quản trị, một số thao tác mount/namespace | Bề mặt tấn công lớn; thường được xem là một quyền rất rộng |
| `CAP_NET_ADMIN` | Cấu hình interface/route/firewall và nhiều thuộc tính network | Có thể thay đổi network namespace; rủi ro tăng mạnh với host network/quyền bổ sung |
| `CAP_SYS_PTRACE` | Một số thao tác ptrace và quan sát process | Có thể tạo nguy cơ đọc dữ liệu tiến trình; còn chịu namespace/ptrace_scope/LSM |
| `CAP_SYS_MODULE` | Thao tác module kernel theo điều kiện kernel | Cực kỳ nhạy cảm; không cấp cho ứng dụng thường |
| `CAP_SYS_RAWIO` | Một số thao tác I/O phần cứng mức thấp | Không phù hợp service web/worker thông thường |
| `CAP_DAC_OVERRIDE` | Vượt một số kiểm tra DAC file permission | Có thể nới phạm vi đọc/ghi file trong mount |
| `CAP_DAC_READ_SEARCH` | Bỏ qua một số kiểm tra DAC về đọc/traversal | Nhạy cảm khi container thấy file không thuộc mình |
| `CAP_NET_RAW` | Raw/packet socket | Thường không cần cho HTTP/TCP client thông thường |
| `CAP_BPF`, `CAP_PERFMON` | Một số thao tác BPF/performance theo khả năng kernel | Tùy kernel/version, có rủi ro quan sát hệ thống |
| `CAP_SYS_TIME` | Điều chỉnh thời gian hệ thống theo phạm vi kernel | Có thể ảnh hưởng thời gian dùng chung; không phù hợp app thường |
| `CAP_MKNOD` | Tạo device node trong điều kiện cho phép | Không đồng nghĩa được truy cập mọi thiết bị, nhưng thường không cần |
| `CAP_SETFCAP` | Đặt file capability trong những điều kiện phù hợp | Không cần cho app runtime chỉ đọc/chạy code |

**Không phải danh sách “nguy hiểm tương đương nhau”.** Khả năng thực tế phụ thuộc kernel, seccomp, LSM, user namespace, filesystem, device cgroup và các giới hạn khác. Mục tiêu của bảng là nhắc người vận hành **cần bằng chứng nhu cầu** trước khi thêm quyền, đặc biệt với `SYS_ADMIN`, `NET_ADMIN` và `SYS_PTRACE`.

### 4.2. `NET_ADMIN` khác `NET_BIND_SERVICE`

- `CAP_NET_ADMIN`: quản trị nhiều cấu hình **mạng**; phạm vi rộng.
- `CAP_NET_BIND_SERVICE`: cho phép bind một số **cổng privileged** theo chính sách kernel; phạm vi hẹp hơn.

Ứng dụng chỉ cần phục vụ HTTP thường **không cần `NET_ADMIN`**. Việc lỗi bind cổng không phải lý do để thêm quyền thay route, firewall và network interfaces.

**Lưu ý đặc biệt về cổng nhỏ hơn 1024:** Linux có sysctl `net.ipv4.ip_unprivileged_port_start`; nhiều môi trường Docker đặt giá trị cho phép process không đặc quyền bind cổng thấp trong namespace riêng. Vì vậy, **“bind thành công port 80” không chứng minh container có `CAP_NET_BIND_SERVICE`**. Cần kiểm tra cả sysctl của namespace và các capability thực tế, thay vì dùng kết quả bind port làm bằng chứng duy nhất.

### 4.3. `NET_RAW` và phép thử `ping` dễ gây nhầm

Một số người thử bỏ `NET_RAW` rồi chạy `ping` và thấy thành công, sau đó kết luận capability này “không có tác dụng”. Trên Linux hiện đại, `ping` có thể sử dụng **ICMP datagram ping sockets** với cơ chế `ping_group_range`, không nhất thiết cần raw socket và `CAP_NET_RAW`.

Ngược lại, một số công cụ packet capture hoặc raw socket có thể yêu cầu `NET_RAW` và những quyền khác theo bối cảnh.

**Không dùng một phép ping thành công/thất bại để suy kết quả cuối của capability policy.** Dùng `/proc/self/status` để xem sets, theo dõi system call thật và kiểm chứng chức năng nghiệp vụ cần thiết.

### 4.4. `CHOWN` không phải quyền sửa mọi file

`CAP_CHOWN` cho phép các thay đổi ownership nhất định, nhưng không bỏ qua mọi kiểm soát filesystem, namespace hoặc mount. Trong container với read-only rootfs, capability `CHOWN` không khiến filesystem tự có thể ghi. Trong volume do host quản lý, mapping UID/GID và quyền cũng ảnh hưởng kết quả.

Nếu ứng dụng cần `chown` tại startup chỉ vì image/volume được đóng gói sai owner, hãy **sửa ownership ở bước build/provisioning** trước khi giữ `CHOWN` cho cả runtime.

## 5. Docker CLI: bỏ quyền trước, chỉ thêm lại khi có bằng chứng

### 5.1. Bỏ một capability cụ thể

~~~bash
docker run --rm \
  --cap-drop=NET_RAW \
  alpine:3.21 \
  sh -c 'echo "started without NET_RAW"'
~~~

Lệnh này yêu cầu Docker bỏ `NET_RAW` khỏi capability policy của container trong phạm vi Engine hỗ trợ. Nó **không có nghĩa ứng dụng chỉ còn duy nhất capability khác**, vì các capability mặc định còn lại có thể vẫn tồn tại.

Phù hợp khi muốn loại một capability rủi ro đã biết mà workload không cần, nhưng cách mạnh hơn với workload đơn giản là bắt đầu bằng `--cap-drop=ALL`.

### 5.2. Bỏ toàn bộ capability

~~~bash
docker run --rm \
  --cap-drop=ALL \
  alpine:3.21 \
  sh -c 'echo "running with a reduced capability set"'
~~~

`--cap-drop=ALL` không tự phá mọi chương trình: các thao tác không đặc quyền (đọc file được phép, tạo TCP connection, chạy ứng dụng, ghi ở thư mục có quyền) vẫn có thể làm việc.

Đây là **điểm khởi đầu cho least privilege**, không phải bảo đảm ứng dụng luôn hoạt động. Một số entrypoint dùng `chown`, `setuid`, thao tác network hoặc mount sẽ lỗi nếu bị loại capability cần thiết.

### 5.3. Chỉ thêm capability nhỏ nhất thực sự cần

~~~bash
docker run --rm \
  --cap-drop=ALL \
  --cap-add=CHOWN \
  alpine:3.21 \
  sh -c 'echo "CHOWN was explicitly requested"'
~~~

Mô hình `--cap-drop=ALL --cap-add=CHOWN` giúp nhìn rõ **quyền được cấp lại có chủ đích**. Nhưng bản thân `--cap-add` không bảo đảm mọi tiến trình không-root sẽ có capability đó ở **effective set** sau mọi lần exec. Kết quả còn phụ thuộc Linux capability rules, UID, file capabilities, namespace và runtime.

Với app HTTP chạy non-root trên port 8080, thường có thể **không thêm capability nào**.

### 5.4. Các lệnh cần tránh như “cách sửa lỗi”

~~~bash
# KHÔNG dùng làm bước xử lý mặc định khi gặp Permission denied:
docker run --privileged IMAGE

# KHÔNG cấp quyền quản trị rộng chỉ để thử:
docker run --cap-add=SYS_ADMIN IMAGE
docker run --cap-add=NET_ADMIN IMAGE
~~~

Các lệnh trên chỉ minh họa **anti-pattern**, không phải lab yêu cầu thực thi. Nếu thử trên máy thật, chúng có thể mở rộng quyền vượt nhu cầu và phạm vi tác động phụ thuộc host/network/mount.

**Thứ tự điều tra đúng:** xác định thao tác bị từ chối → tìm lý do (UID/mount/cgroup/capability/seccomp/MAC) → sửa cấu hình/ownership nếu có thể → chỉ cấp capability tối thiểu khi có chứng cứ.

## 6. Vì sao `--privileged` là ngoại lệ rủi ro cao?

### 6.1. `--privileged` làm nhiều hơn `--cap-add=ALL`

`--privileged` không chỉ cấp thêm Linux capabilities. Trên Linux Docker Engine, nó còn **nới nhiều kiểm soát về devices và những ràng buộc bảo mật khác** theo cơ chế daemon/kernel, ví dụ seccomp/AppArmor/SELinux behavior và truy cập thiết bị. Chính xác phạm vi phụ thuộc phiên bản và platform.

Vì vậy:

- Không dùng `--privileged` chỉ để sửa lỗi mở cổng HTTP.
- Không dùng `--privileged` để app ghi log hoặc sửa file config.
- Không dùng `--privileged` để khiến build Maven/Gradle chạy nhanh hơn.
- Không dùng `--privileged` để tránh cấu hình đúng Dockerfile user, volume ownership hay cgroup.
- Không để service có thể bị truy cập từ Internet mặc định chạy `privileged`.

Có một số workload hạ tầng đặc biệt (thiết bị, kernel testing hoặc công cụ quản trị) cần quyền cao, nhưng chúng phải có **threat model, host isolation, policy, audit và phê duyệt** cụ thể, không phải một fallback chung.

### 6.2. `cap_add: [ALL]` cũng không phải hardening

Nếu Compose đã có:

~~~yaml
services:
  api:
    image: example/api:1.0
    cap_add:
      - ALL
~~~

thì đây là dấu hiệu cần rà soát: service được yêu cầu thêm **toàn bộ capability Docker/kernel hỗ trợ** trong bối cảnh ấy. Điều này không giống `--privileged` về mọi mặt, nhưng vẫn là cấp quyền quá rộng cho đa số ứng dụng.

Mô hình nên hướng tới:

~~~yaml
services:
  api:
    image: example/api:1.0
    cap_drop:
      - ALL
~~~

Sau đó chỉ thêm quyền đã được chứng minh là bắt buộc.

### 6.3. Device, host network và Docker socket là các trục quyền riêng

Một service có `cap_drop: [ALL]` **chưa chắc an toàn** nếu:

- Mount `/var/run/docker.sock` rồi ứng dụng có thể gọi Docker API.
- Có bind mount ghi được vào những đường dẫn nhạy cảm trên host.
- Chạy cùng PID/network namespace host với những quyền khác.
- Được cấp device đặc biệt hoặc khởi động với daemon/runtime không an toàn.
- Chứa credential quyền cao trong env/secret file bị attacker đọc được.
- Có lỗ hổng kernel/runtime hay image chưa được kiểm soát.

**Bỏ capabilities phải được kết hợp với giới hạn mounts, devices, network, user identity và quyền Docker Engine**.

## 7. Quan sát capability set thay vì đoán

### 7.1. `/proc/self/status` là nguồn kiểm tra đơn giản

Trong Linux container, chạy:

~~~sh
grep '^Cap' /proc/self/status
~~~

Một ví dụ hình thức (không đại diện cho mọi bản Docker):

~~~text
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
~~~

Các giá trị là **bitmask hệ 16**, không phải chuỗi tên capability. Bitmask toàn 0 trong cả các tập biểu thị **không có capability nào trong các tập đó** theo cách kernel trình bày cho tiến trình đang được kiểm tra.

**Đừng copy một hex mask từ bài học làm baseline cố định**: default Docker/kernel thay đổi theo phiên bản, Linux host, user namespace và UID.

### 7.2. Kiểm tra đúng process

Ví dụ image Alpine shell là PID 1 trong một container đơn giản:

~~~bash
docker run --rm --cap-drop=ALL alpine:3.21 \
  sh -c 'echo "self"; grep "^Cap" /proc/self/status; echo "pid1"; grep "^Cap" /proc/1/status'
~~~

**Lưu ý:** `/proc/self/status` trong chương trình `grep` có thể phản ánh process `grep`, còn `/proc/1/status` là PID 1. Với script `sh -c`, shell và tiến trình con có thể có credentials khác tùy cách gọi/exec.

Để kiểm tra một app sống lâu:

~~~bash
docker exec CONTAINER_NAME sh -c 'grep "^Cap" /proc/1/status'
~~~

Không phải lúc nào PID 1 cũng là app: image có thể dùng init, shell wrapper hoặc supervisor. Nếu PID 1 chỉ là init, xác định PID của app thực tế trong phạm vi container trước khi kết luận.

### 7.3. Công cụ giải mã capability mask

Trên host/container đã cài `capsh` của libcap, có thể dùng:

~~~bash
# MẪU: thay HEX_MASK bằng giá trị từ CapEff/CapBnd thực tế.
capsh --decode=HEX_MASK
~~~

`capsh` không mặc định có trong Alpine/distroless image và không cần cài thêm vào image production chỉ để giải mã. Có thể chạy trên một môi trường chẩn đoán được quản lý phù hợp; không tự tăng quyền của app khi thêm công cụ.

Công cụ `getcap`/`getpcaps` cũng có thể hỗ trợ kiểm tra file/process capabilities khi cài đặt và có quyền phù hợp. **File capability** của executable không đồng nhất với effective set của process đang chạy; việc exec còn chịu bounding/no-new-privileges và các quy tắc kernel.

### 7.4. Docker inspect cho biết cấu hình được yêu cầu

~~~bash
docker inspect CONTAINER_NAME \
  --format 'privileged={{.HostConfig.Privileged}} add={{json .HostConfig.CapAdd}} drop={{json .HostConfig.CapDrop}}'
~~~

Kết quả cho biết **Docker HostConfig** đã được yêu cầu khi tạo container, không phải bản giải mã đầy đủ của **effective set của từng thread**. Để biết thực tế, đối chiếu cả inspect và `/proc/<PID>/status`.

Nếu `CapAdd=null` hoặc `CapDrop=null`, không suy rằng container có tất cả capabilities; đó có thể chỉ là **không có override so với chính sách mặc định**.

## 8. Lab A — So sánh mặc định, bỏ một quyền và bỏ tất cả quyền

Lab này chỉ đọc capability masks và chạy lệnh không đặc quyền. **Không thay đổi firewall, network interface, kernel module hoặc mount của host**.

**Chuẩn bị:** Docker Engine chạy Linux containers, Docker CLI, có thể tải `alpine:3.21` nếu chưa có. Docker Desktop sử dụng Linux VM/WSL có thể cho kết quả mask khác Linux Engine native. Đảm bảo Docker context trỏ về Engine lab được phép dùng.

### 8.1. Xác nhận Engine/context

~~~bash
docker context show
docker info --format 'engine={{.Name}} security={{json .SecurityOptions}}'
docker version
~~~

`SecurityOptions` cho biết các cơ chế an ninh Engine báo hỗ trợ/đang dùng ở mức khái quát; không thay thế việc kiểm tra capability của container cụ thể.

### 8.2. Container mặc định

~~~bash
docker run --rm alpine:3.21 \
  sh -c 'echo "default"; grep "^Cap" /proc/1/status'
~~~

Ghi `CapPrm`, `CapEff` và `CapBnd`. Mức thực tế phụ thuộc UID và cách process `sh` được khởi chạy.

### 8.3. Bỏ `NET_RAW`

~~~bash
docker run --rm --cap-drop=NET_RAW alpine:3.21 \
  sh -c 'echo "drop NET_RAW"; grep "^Cap" /proc/1/status'
~~~

So sánh `CapBnd`/`CapEff` với trường hợp mặc định; nếu image/process ban đầu có capability này và Docker áp dụng chính sách như dự kiến, mask có thể thay đổi.

**Không kết luận chỉ từ kết quả `ping`**: trên kernel hỗ trợ ping socket, `ping` có thể không cần quyền raw socket.

### 8.4. Bỏ tất cả

~~~bash
docker run --rm --cap-drop=ALL alpine:3.21 \
  sh -c 'echo "drop ALL"; grep "^Cap" /proc/1/status'
~~~

Trên mô hình Linux Docker điển hình, các capability sets liên quan của process lab sau khi bỏ toàn bộ sẽ có mặt nạ 0. Nếu kết quả không như dự kiến, kiểm tra đúng PID, rootless/userns, đặc tính runtime, file capabilities và Engine policy.

### 8.5. Bảng ghi kết quả

| Lần chạy | `CapEff` (đọc thực tế) | `CapBnd` (đọc thực tế) | Điều cần giải thích |
|---|---|---|---|
| Mặc định | Điền hex | Điền hex | Default Docker có những capability nào? |
| `--cap-drop=NET_RAW` | Điền hex | Điền hex | Có khác default không? |
| `--cap-drop=ALL` | Điền hex | Điền hex | Đã loại khả năng nhận lại quyền theo bounding chưa? |

Không chỉ nhìn exit code 0 của lệnh `echo` để khẳng định chính sách. Lệnh `echo` vốn không cần capability đặc quyền; **đúng chức năng + đúng capability mask** mới là minh chứng đủ cho mục tiêu lab.

## 9. Lab B — Chứng minh chỉ cấp `CHOWN` khi thực sự cần

Để quan sát tác động của một quyền, ta tạo file **trong tmpfs của container lab** và thử đổi owner. Không mount thư mục host, không thao tác trên file production.

### 9.1. Thử không có capability

~~~bash
docker run --rm \
  --cap-drop=ALL \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  alpine:3.21 \
  sh -c 'touch /tmp/example && chown 10001:10001 /tmp/example'
~~~

**Kỳ vọng trên Linux Engine điển hình:** lệnh `chown` bị từ chối vì process root trong container đã mất `CAP_CHOWN`, dù chính nó vừa tạo file. Đây là **lỗi dự kiến của bài lab**, không phải tình trạng cần chạy `--privileged` để “chữa”.

Trong một số backend/user namespace/permission cụ thể, thông báo lỗi có thể khác. Không áp đặt output tuyệt đối; mục tiêu là kiểm chứng capability requirement thực tế.

### 9.2. Chỉ thêm lại `CHOWN`

~~~bash
docker run --rm \
  --cap-drop=ALL \
  --cap-add=CHOWN \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  alpine:3.21 \
  sh -c 'touch /tmp/example && chown 10001:10001 /tmp/example && ls -ln /tmp/example'
~~~

Với Linux Engine phù hợp, lệnh có thể thành công và output `ls -ln` cho thấy file thuộc UID/GID 10001. Chúng ta **không** thêm `SYS_ADMIN`, `NET_ADMIN` hoặc `--privileged`.

### 9.3. Bài học vận hành

Cấp `CHOWN` chỉ hợp lý nếu thao tác đổi ownership là **yêu cầu không thể loại bỏ ở runtime**. Nếu chỉ cần ứng dụng tạo file trong thư mục dữ liệu:

- Sửa ownership trong image bằng `COPY --chown` khi phù hợp.
- Provision named volume/file permission ở bước chuẩn bị.
- Chạy app với UID/GID cố định.
- Dùng fsGroup/volume ownership policy của orchestrator nếu phù hợp.
- Kiểm chứng rằng app không gọi `chown` mỗi lần start nếu không cần thiết.

Khi hoàn toàn loại được nhu cầu đổi owner, **bỏ luôn `CHOWN`** sẽ cho bề mặt quyền nhỏ hơn việc cấp nó “cho yên tâm”.

## 10. Lab C — Chạy HTTP service không-root, không capability

Ứng dụng HTTP chỉ cần mở TCP socket trên port 8080, đọc file được phép và trả response. Với chức năng này, một image Python thông dụng có thể chạy bằng UID không-root và **không có Linux capability đặc quyền**.

**Không yêu cầu chỉnh sửa Docker daemon hoặc host firewall**. Lệnh chỉ publish port qua `127.0.0.1` của host, tức loopback IPv4.

### 10.1. Khởi chạy image công khai ở chế độ hạn chế

~~~bash
docker run -d --rm \
  --name cap-http-lab \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m \
  --pids-limit=64 \
  --memory=128m \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -p 127.0.0.1:18084:8080 \
  python:3.12-alpine \
  python -m http.server 8080 --bind 0.0.0.0 --directory /tmp
~~~

Giải thích chi tiết:

| Lựa chọn | Vai trò | Không có nghĩa là |
|---|---|---|
| `--user 10001:10001` | App chạy với UID/GID không-root | UID không-root tự chặn mọi syscall nguy hiểm |
| `--cap-drop=ALL` | Yêu cầu bỏ toàn bộ capability | App tự hết rủi ro bảo mật |
| `no-new-privileges:true` | Ngăn tăng đặc quyền qua exec theo cơ chế kernel | Xóa mọi capability hiện có |
| `--read-only` | Root filesystem không thể ghi theo mount policy | Mọi volume/tmpfs đều readonly |
| `--tmpfs /tmp:...` | Thư mục tạm có thể ghi trong giới hạn chỉ định | Tạo RAM vật lý riêng hoặc lưu dữ liệu bền vững |
| `--pids-limit=64` | Giới hạn số task | Giới hạn độ lớn HTTP request |
| `--memory=128m` | Hạn mức memory của cgroup | Cấp sẵn 128 MiB RAM riêng |
| `-p 127.0.0.1:18084:8080` | Publish chỉ ở IPv4 loopback host theo cấu hình | Tự mã hóa HTTP/TLS |

Image Python có thể tải về nếu chưa cache; trong môi trường bị chặn registry, dùng image đã được tổ chức phê duyệt và có công cụ tương đương. Không đưa script bí mật hoặc dữ liệu thật vào `/tmp` lab.

### 10.2. Kiểm tra hoạt động

~~~bash
docker ps --filter name=cap-http-lab
docker logs --tail 20 cap-http-lab
docker inspect cap-http-lab \
  --format 'user={{.Config.User}} privileged={{.HostConfig.Privileged}} capdrop={{json .HostConfig.CapDrop}}'
~~~

Từ host có curl:

~~~bash
curl -i http://127.0.0.1:18084/
~~~

Trên Windows PowerShell có thể dùng `curl.exe -i http://127.0.0.1:18084/`. HTTP 200 với nội dung directory listing tối giản là kết quả chấp nhận được; app chỉ minh họa khả năng chạy không đặc quyền, không phải một dịch vụ web production có xác thực/TLS.

### 10.3. Kiểm tra UID và capability của tiến trình

~~~bash
docker exec cap-http-lab sh -c \
  'id; echo "PID 1 capability sets:"; grep "^Cap" /proc/1/status'
~~~

Một số image không chứa `sh` hoặc `id`; image Python Alpine trong ví dụ có các công cụ hệ thống cơ bản. Với distroless production, **không tự thêm shell vào image chỉ để debug**; có thể quan sát qua tools/metadata đã được đội vận hành cho phép.

Kết quả mong đợi về ý nghĩa:

- UID/GID của app là 10001.
- PID 1 không cần capability đặc quyền cho thao tác HTTP đơn giản.
- Container không chạy privileged.
- HTTP vẫn trả response qua port 8080.

### 10.4. Dừng và dọn đúng container

~~~bash
docker stop cap-http-lab
~~~

Vì đã dùng `--rm`, Docker xóa đối tượng container sau khi dừng. Không chạy `docker kill` hoặc `docker system prune` để dọn lab. Nếu lệnh khởi động lỗi trước khi tạo container, `docker stop` có thể báo không tồn tại; kiểm tra lỗi CLI/Engine trước khi kết luận.

### 10.5. Giới hạn của ví dụ

Một Python HTTP server chỉ đọc thư mục tạm **không chứng minh** rằng API Java/Go/Node sản xuất có cùng nhu cầu. Ứng dụng thật có thể cần:

- Viết cache, PID file hoặc Unix socket ở những đường dẫn đã được cho phép.
- Đọc certificate/config từ volume chỉ đọc.
- Truy cập thiết bị/IPC đặc biệt.
- Chạy process con hoặc đổi UID theo entrypoint legacy.
- Bind cổng đặc quyền theo chính sách kernel.

Do đó, quy trình bảo mật đúng là **bắt đầu với quyền thấp, kiểm thử workload thực, rồi chỉ nới đúng phần đã chứng minh cần thiết**.

## 11. Docker Compose: khai báo least privilege dưới dạng code

### 11.1. Compose service cơ bản

Một file `compose.yaml` riêng cho lab `cap-http-compose`:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    user: "10001:10001"
    command:
      - python
      - -m
      - http.server
      - "8080"
      - --bind
      - 0.0.0.0
      - --directory
      - /tmp
    ports:
      - "127.0.0.1:18084:8080"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=16m
    pids_limit: 64
    mem_limit: 128m
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
    init: true
~~~

Đây là cấu hình **lab**, không có volume chứa dữ liệu hoặc secret. `init: true` chèn một init nhỏ để forward signal và thu gom process con theo cơ chế Docker; không thay logic graceful shutdown của app.

`cap_drop` và `security_opt` là hai kiểm soát **bổ sung**. `read_only` và `tmpfs` giới hạn filesystem nhưng không thay capability policy. `ports` dùng loopback để lab không mở service ra mọi interface của host.

### 11.2. Chạy và xác minh

Trong thư mục chỉ chứa `compose.yaml` của lab:

~~~bash
docker compose config --quiet
docker compose config
docker compose up -d web
docker compose ps
docker compose ps -q web
~~~

Sau khi lấy container ID:

~~~bash
docker inspect CONTAINER_ID \
  --format 'user={{.Config.User}} add={{json .HostConfig.CapAdd}} drop={{json .HostConfig.CapDrop}} privileged={{.HostConfig.Privileged}}'
~~~

Thay `CONTAINER_ID` bằng ID thực từ `docker compose ps -q web`. Từ host thử:

~~~bash
curl -i http://127.0.0.1:18084/
~~~

Đọc đúng process qua Compose:

~~~bash
docker compose exec -T web sh -c 'id; grep "^Cap" /proc/1/status'
~~~

Cuối cùng:

~~~bash
docker compose down
~~~

Chỉ chạy trong project lab được xác nhận. Không thêm `--volumes` tùy tiện cho các project khác có database/volume bền vững.

### 11.3. Khi workload cần một capability thật sự

Ví dụ một container có entrypoint đặc biệt cần `CHOWN` vì chưa thể sửa mô hình volume:

~~~yaml
services:
  helper:
    image: your-approved-helper-image:version
    cap_drop:
      - ALL
    cap_add:
      - CHOWN
~~~

Đây là **mẫu cấu hình chính sách**, không runnable đầy đủ nếu chưa có image và quy trình nghiệp vụ phù hợp. Với app chạy non-root, chỉ thêm `CHOWN` trong HostConfig chưa chắc cho process khả năng `chown` như mong đợi do capability sets/exec rules.

Quan trọng hơn: hãy **tách một initialization job** có thời gian sống ngắn và quyền tối thiểu nếu tác vụ ownership chỉ cần thực hiện một lần, thay vì giữ capability trong process web tiếp xúc Internet cả ngày. Việc dùng init container/job cụ thể phụ thuộc orchestrator.

### 11.4. Không dùng cấu hình Compose privileged mặc định

~~~yaml
# VÍ DỤ NÊN TRÁNH trong service ứng dụng thông thường
services:
  web:
    image: some-web-image:version
    privileged: true
    cap_add:
      - ALL
~~~

Cấu hình này **không phải lab cần chạy**. Nó thể hiện anti-pattern cần loại khỏi code review hoặc phải có ngoại lệ được phê duyệt/kiểm soát chặt.

## 12. `no-new-privileges`, seccomp và LSM: quyền bổ sung theo lớp

### 12.1. `no-new-privileges`

Ví dụ:

~~~bash
docker run --rm \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  alpine:3.21 \
  sh -c 'grep "^NoNewPrivs" /proc/self/status'
~~~

Trên Linux hỗ trợ, `NoNewPrivs: 1` cho thấy ràng buộc đã bật cho process được kiểm tra.

Khái niệm: khi `no_new_privs` được đặt, `execve` không được cấp đặc quyền mới vượt quyền tương ứng theo quy tắc kernel, chẳng hạn qua setuid executable hoặc file capabilities. Nó **không xóa quyền đã có trước đó**, nên vẫn cần `--cap-drop` để giảm effective/permitted/bounding phù hợp.

Có thể có chương trình legacy dựa vào setuid helpers và thất bại khi bật `no-new-privileges`; điều tra chức năng thực thay vì tắt ngay.

### 12.2. Seccomp kiểm soát system calls

Docker Engine Linux thường dùng **default seccomp profile** để hạn chế một số system calls nguy hiểm. Capability quyết định quyền cho thao tác tương ứng; seccomp có thể chặn syscall độc lập.

Vì vậy, khi một lệnh thất bại dù process “có capability”:

- Có thể syscall bị seccomp profile từ chối.
- AppArmor/SELinux có thể từ chối đối tượng/path.
- Kernel có thể từ chối do namespace hoặc user namespace.
- File mount có thể readonly hoặc permission không phù hợp.
- Host kernel/runtime có thể không hỗ trợ yêu cầu.

**Không dùng `--security-opt seccomp=unconfined` như cách sửa lỗi mặc định.** Nó vô hiệu hóa một lớp bảo vệ đáng kể, không xác định nguyên nhân gốc.

### 12.3. AppArmor/SELinux (MAC)

AppArmor/SELinux có policy trên tài nguyên và thao tác mà capability không trực tiếp thay thế. Có capability phù hợp nhưng thao tác vẫn có thể bị MAC từ chối. Ngược lại, chạy `--privileged` có thể làm thay đổi cách áp dụng những policy này và tạo rủi ro.

Với bind mount trên host dùng SELinux, cần xem cơ chế gán label/volume options theo policy. Không tự dùng `--privileged` để giải quyết sai nhãn mount; người vận hành cần sửa quyền/label có kiểm soát.

### 12.4. Read-only rootfs và writable tmpfs

Ngay cả app không có Linux capabilities, nếu rootfs writable và app có quyền ghi lên file do nó sở hữu, attacker có thể sửa dữ liệu/config trong phạm vi đó. `read_only: true` thu hẹp phạm vi ghi nhưng app có thể cần `/tmp` hoặc thư mục cache.

Nên cấp **writable locations tối thiểu**:

~~~yaml
services:
  api:
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,nodev,size=16m
~~~

`tmpfs` dùng bộ nhớ của host/VM và có thể tính vào memory accounting theo kernel. `noexec` không ngăn mọi kiểu thực thi nội dung (ví dụ interpreter đọc script), nhưng giúp hạn chế thực thi trực tiếp file trên filesystem đó trong những tình huống tương ứng.

## 13. Non-root, file ownership và volume permissions

### 13.1. Nên dùng user cố định cho runtime

Một Dockerfile đóng gói app từ BuildKit theo cách cơ bản:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app

COPY --chown=10001:10001 build/libs/app.jar /app/app.jar
USER 10001:10001

EXPOSE 8080
STOPSIGNAL SIGTERM
CMD ["java", "-jar", "/app/app.jar"]
~~~

Khi dùng multi-stage build, có thể COPY artifact từ stage builder vào runtime image. `COPY --chown` phù hợp với file nằm trong build context/được copy, **không tự sửa owner của volume được mount sau này**.

`USER 10001:10001` loại nhu cầu chạy Java service với root, nhưng ứng dụng phải có quyền đọc JAR, config và ghi vào các thư mục được cấp.

### 13.2. Named volume có thể khiến startup `chown` lỗi

Một số image legacy entrypoint chạy root để `chown -R /data`, sau đó `su` sang user ứng dụng. Khi thêm `--cap-drop=ALL` hoặc `no-new-privileges`, bước ownership/identity đó có thể lỗi.

Phương án tốt hơn:

1. Xác định chính xác đường dẫn/UID/GID mà app cần.
2. Provision volume ownership/permission bằng cơ chế được quản lý **trước khi app chạy**.
3. Tách initialization logic khỏi process runtime nếu cần quyền tạm thời.
4. Chỉ thêm capability tối thiểu cho bước đó khi không có lựa chọn phù hợp.
5. Sau initialization, chạy service ứng dụng bằng user không-root và capability set thấp.

**Không chạy `chmod -R 777` trên production volume** để bỏ qua bài toán quyền; việc này mở rộng quyền ghi cho process khác và có thể ảnh hưởng dữ liệu nhạy cảm.

### 13.3. Bind mount có quyền của host/VM

Với bind mount:

~~~yaml
services:
  api:
    volumes:
      - ./config:/run/config:ro
~~~

Process non-root cần quyền đọc file host phù hợp theo UID/GID mapping và filesystem policy. Read-only mount không giúp bypass DAC/SELinux/AppArmor. Nếu config file bị từ chối, cấp **quyền đọc tối thiểu** đúng path thay vì thêm `DAC_OVERRIDE` hoặc `SYS_ADMIN`.

Nếu Docker Engine chạy remote, `./config` được Compose giải quyết theo mô hình của công cụ rồi mount từ **Docker host được yêu cầu**; không được hiểu là một phép truyền file bí mật tự động từ client tới remote daemon.

## 14. Linux capabilities, network và giới hạn phạm vi thực

### 14.1. Network namespace không làm `NET_ADMIN` vô hại

Trong bridge network thông thường, process container nhìn network namespace riêng. Nếu cấp `NET_ADMIN`, nhiều thao tác quản trị chỉ áp dụng trong namespace đó theo kernel policy, nhưng:

- Nó vẫn có thể phá hỏng mạng của chính container hoặc hỗ trợ một kỹ thuật tấn công khác.
- Kết hợp host networking có thể làm phạm vi tác động thay đổi đáng kể.
- Một capability không cấp quyền vô điều kiện nếu seccomp/LSM khác chặn, nhưng **không vì thế mà được cấp thừa**.
- Network policy/firewall ở host vẫn phải được bảo vệ riêng.

App web chỉ cần gọi HTTP API hoặc kết nối PostgreSQL **không cần `NET_ADMIN`** để tạo kết nối TCP thông thường.

### 14.2. Port publishing không cần thêm `NET_ADMIN` cho app

Ví dụ:

~~~bash
docker run --rm \
  --cap-drop=ALL \
  -p 127.0.0.1:18084:8080 \
  python:3.12-alpine \
  python -m http.server 8080 --bind 0.0.0.0
~~~

Đây là cấu hình minh họa; Docker daemon quản lý việc tạo network và host port publishing. **Process ứng dụng trong container không cần `NET_ADMIN`** chỉ vì host đã publish port cho nó.

Phân biệt:

- **Docker daemon/runtime** cần thực hiện cấu hình bridge/NAT/port mapping theo quyền của daemon/host.
- **Process app** cần mở socket trên interface/port được phép trong container.

Không cấp thêm quyền mạng cho app để bù cho lỗi `port is already allocated` do **host port đã bị chiếm**; nguyên nhân đó thuộc cấu hình host/Compose, không phải thiếu `NET_ADMIN` của app.

### 14.3. DNS, IPv4/IPv6 và capability

DNS lookups, kết nối TCP/UDP và listen trên port không đặc quyền **thường không đòi hỏi capability đặc biệt**. Nếu một ứng dụng không thể kết nối mạng, kiểm tra:

- Docker network và attachment.
- DNS/service discovery.
- Socket listener và địa chỉ bind.
- Route/firewall/proxy.
- Network policy và service dependency.
- Capability nếu thao tác thực sự liên quan raw socket/quản trị mạng.

Đừng biến mọi lỗi network thành lý do thêm `NET_RAW` hoặc `NET_ADMIN`.

## 15. Chẩn đoán `Operation not permitted` theo nguyên nhân gốc

Hai lỗi phổ biến:

- **`EACCES` / Permission denied:** có thể liên quan quyền file, DAC, mount, policy hoặc thao tác cụ thể.
- **`EPERM` / Operation not permitted:** có thể liên quan capability, seccomp, LSM, user namespace, syscall hoặc policy khác.

Cả hai **không xác định chính xác nguồn lỗi** nếu chỉ nhìn chuỗi thông báo.

### 15.1. Bảng triệu chứng

| Triệu chứng | Nguyên nhân có khả năng | Cách xử lý ưu tiên |
|---|---|---|
| App ghi vào `/app` bị từ chối | `read_only: true` hoặc filesystem/UID không cho ghi | Đưa dữ liệu tạm ra `/tmp`/volume phù hợp; sửa quyền |
| File config bind mount không đọc được | UID/GID/ACL/SELinux/mount target | Kiểm tra đúng source, mode và label; không dùng `DAC_OVERRIDE` ngay |
| Entrypoint `chown /data` lỗi | Đã bỏ `CHOWN`, volume ownership sai, read-only mount | Provision ownership trước hoặc tách init step |
| Bind port 80 lỗi | Sysctl privileged port, UID/capability, port đã chiếm hoặc policy khác | Xem `ip_unprivileged_port_start`, listener, port mapping |
| `ping` không hoạt động | Công cụ/sock type, `NET_RAW` hoặc ping group/routing | Kiểm tra kỹ cách ping dùng socket; đừng cấp NET_ADMIN |
| Packet capture lỗi | Quyền raw/packet socket, seccomp/LSM, network namespace | Dùng giải pháp quan sát được cấp quyền riêng; không privileged app |
| `ip link`/`ip route` đổi network lỗi | Thiếu `NET_ADMIN` hoặc seccomp/namespace policy | Hỏi vì sao app cần sửa mạng; chuyển sang host/network admin |
| `mount` trong container lỗi | `SYS_ADMIN`, seccomp, LSM, namespace/mount flags | Tránh giao mount cho app; Docker config mount lúc tạo |
| Debug/attach process khác thất bại | `SYS_PTRACE`, UID, ptrace_scope, seccomp/LSM | Dùng công cụ debug an toàn theo policy, không cấp rộng vĩnh viễn |
| File executable có setuid nhưng không tăng quyền | `no-new-privileges`, mount nosuid, userns, file policy | Thay thiết kế setuid helper hoặc cô lập ngoại lệ rõ |
| Compose `cap_add` có nhưng app non-root vẫn lỗi | Capability không nằm trong effective set, userns/exec rules | Kiểm tra đúng PID capability sets và kernel logs |
| Root process vẫn bị `Operation not permitted` | Root không có capability cần, seccomp/MAC/chế độ userns | Không coi UID 0 là quyền vô hạn |
| Container chạy được với `--privileged` | Một/multiple security restrictions bị nới | Không coi đó là bản sửa; thu hẹp từng kiểm soát để tìm nguyên nhân |
| BuildKit build lỗi permission | Build stage user, mount/cache/secret permissions hoặc builder policy | Phân biệt quyền trong build container với runtime Compose |
| Ứng dụng bị OOM hoặc pids limit | Cgroup memory/PIDs không đủ | Xem cgroup/stats; thêm capabilities không giải quyết |
| Log không hiện trên Docker | App ghi file hoặc logging driver/sink | Sửa stdout/stderr và logging policy; không privileged |

### 15.2. Quy trình điều tra có thứ tự

1. **Ghi lại thao tác thất bại chính xác.** Lệnh nào/syscall nào? Đường dẫn/port nào? App đang làm gì?
2. **Xác định scope.** Docker context, container name/ID, network/mount và host/VM.
3. **Đọc UID/GID.** `id` hoặc metadata process; ownership/ACL của file có đúng không?
4. **Kiểm tra mount.** Rootfs readonly? Bind mount readonly? Source tồn tại, mode/label phù hợp?
5. **Đọc Docker HostConfig.** `Privileged`, `CapAdd`, `CapDrop`, `SecurityOpt` và user.
6. **Đọc capability sets của PID thật.** `/proc/PID/status`, không chỉ mặc định suy từ image.
7. **Đối chiếu seccomp/LSM/namespace.** Có dấu hiệu syscall bị deny hay user namespace không đủ quyền?
8. **Thử trong lab cô lập** với thay đổi nhỏ nhất nếu thật sự cần; đo chức năng và capability.
9. **Sửa root cause trước khi cấp thêm quyền.** Ownership, mount path, port, đường log, design của app.
10. **Ghi lại ngoại lệ tối thiểu.** Capability nào, vì sao, service nào, ai phê duyệt, rủi ro và thời hạn rà soát.

Không debug bằng cách tắt đồng thời `seccomp`, `AppArmor`, `SELinux`, `no-new-privileges` và thêm `--privileged`; nếu lỗi biến mất, bạn vẫn không biết cơ chế nào gây ra và vô tình tạo lỗ hổng mới.

## 16. Cách áp dụng nguyên tắc least privilege trong CI/CD và production

### 16.1. Build image với runtime user phù hợp

Trong Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
CMD ["java", "-jar", "/app/app.jar"]
~~~

Đây là mẫu ngắn minh họa; production cần image base đáng tin, version/digest pin phù hợp, build/test, scan vulnerability và cấu hình logging/secrets.

**Không cấp capability trong Dockerfile để thay chính sách môi trường**: cấu hình capability nên được thể hiện ở Docker run/Compose/orchestrator nơi quản lý deployment và threat model, không bằng script tùy tiện gọi `setcap` trên file runtime mà thiếu kiểm soát.

### 16.2. Triển khai theo policy-as-code

Một file Compose được quản lý version có thể quy định:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:2.1.0
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=32m
    pids_limit: 128
    mem_limit: 512m
    ports:
      - "127.0.0.1:18085:8080"
    stop_grace_period: 30s
~~~

**Đây là mẫu chính sách, không đủ để khẳng định image giả định `team/api` tương thích.** Phải kiểm tra app có thể chạy non-root và read-only rootfs, port 8080, tmpfs đủ dung lượng, không cần file writes ở đường khác, và ràng buộc memory/PIDs phù hợp.

Quy tắc review:

- `privileged: true` → mặc định từ chối hoặc yêu cầu ngoại lệ được xét duyệt chặt.
- `cap_add: [ALL]` → mặc định từ chối.
- `cap_add: [SYS_ADMIN]`/`NET_ADMIN` → cần giải trình use case, scope và phương án thay thế.
- Host socket/host network/host PID/device mounts → review riêng; giảm caps không tự làm chúng vô hại.
- `cap_drop: [ALL]` + `user` non-root + `no-new-privileges` → baseline phù hợp cho nhiều service phổ thông **nếu test pass**.
- Read-only rootfs/limited tmpfs, controlled volumes, secrets và network policy → giảm bề mặt tấn công bổ sung.

### 16.3. Kiểm thử chức năng sau hardening

Một test pipeline nên kiểm tra:

1. Container tạo được với policy đã chọn.
2. App startup, healthcheck và readiness thành công.
3. Service thực hiện các request nghiệp vụ đại diện.
4. Read/write vào volume/temp đúng nơi, không đòi ghi bừa lên rootfs.
5. Kết nối database/DNS/TLS hoạt động.
6. Graceful stop/SIGTERM và xử lý request đang chạy hoạt động.
7. Logs stdout/stderr có thể thu thập, không lộ secret.
8. Capability sets của PID app và Docker HostConfig đúng kỳ vọng.
9. Không có syscall denial/SELinux/AppArmor denial bất ngờ.
10. Đã rà soát fallback/rollback khi policy chặn một chức năng ít dùng.

**Chỉ test trang `/healthz` 200 không đủ** nếu ứng dụng có chức năng tải file, tạo report, kết nối TLS, import dữ liệu hoặc chạy worker có quyền khác.

### 16.4. Rootless, ký image và scanning không làm capability review thừa

- **Rootless Docker** giảm mức đặc quyền của daemon/runtime đối với host theo cấu hình, nhưng app vẫn cần ít quyền nhất trong phạm vi nó chạy.
- **Image scanning/SBOM/signature** giảm rủi ro supply chain, không tự hạn chế hành động của mã nếu bị RCE.
- **Cgroup limits** hạn chế resource exhaustion, không chặn filesystem/network privilege escalation.
- **TLS và secrets** bảo vệ giao tiếp/credential, không thay capability policy.
- **Network isolation** giới hạn đường kết nối, nhưng không chứng minh syscall/file permissions an toàn.

Bảo mật container là tổng hợp nhiều lớp, và **capabilities chỉ là một lớp** quan trọng.

## 17. Khi nào giữ capability là hợp lý?

Không nên cực đoan rằng **mọi service phải `--cap-drop=ALL` trong mọi trường hợp**. Một workload hạ tầng có thể cần quyền hẹp để làm nhiệm vụ được giao.

Ví dụ:

| Loại workload | Có thể cần quyền | Điều kiện quyết định |
|---|---|---|
| HTTP API nghe port 8080, truy cập DB | Thường **không cần cap bổ sung** | Chạy non-root và test toàn bộ path |
| Image legacy đổi owner volume lúc startup | `CHOWN` trong giai đoạn init | Ưu tiên sửa ownership/provisioning; không giữ dài hạn |
| Daemon cần bind cổng đặc quyền theo cấu hình kernel | `NET_BIND_SERVICE` hoặc đổi port | Kiểm tra sysctl trong namespace; ưu tiên port cao |
| Agent network thực sự sửa route/interface | `NET_ADMIN` trong scope phù hợp | Cô lập chuyên dụng, audit, không gắn với app public |
| Packet capture/diagnostic tool được phê duyệt | Có thể cần `NET_RAW` và/hoặc quyền khác | Ưu tiên job debug ngắn hạn, bảo vệ dữ liệu packet |
| Performance debugger đặc biệt | `SYS_PTRACE`/`PERFMON` tùy kernel | Đánh giá privacy, syscall/LSM, thời gian cấp quyền |
| Kernel/host management tooling | Quyền rất cao, có thể không phù hợp container thường | Đánh giá lại kiến trúc; ưu tiên công cụ host được quản trị |

Nhu cầu capability phải là **một thao tác cụ thể của chương trình**, không phải một tên service. Ví dụ “service là database” không tự chứng minh cần `SYS_ADMIN`; hãy xem tài liệu image, entrypoint, syscall và cấu hình thật.

### 17.1. Cấp quyền tạm thời khác quyền suốt đời

Nếu chỉ một script setup cần `CHOWN` rồi app chạy web 24/7, có thể:

- Sửa ownership ngay trong build.
- Provision volume bằng bước triển khai riêng với quyền tối thiểu và giới hạn thời gian.
- Dùng một job/init mechanism của orchestrator khi phù hợp.
- Chạy app chính non-root với `cap_drop ALL`.

Không dùng một container được cấp capability rộng suốt cả vòng đời chỉ vì thao tác startup kéo dài vài mili giây.

### 17.2. Exception cần có bằng chứng và ngày rà soát

Mẫu ghi nhận ngoại lệ:

~~~text
Service: network-diagnostic-worker
Capability: NET_RAW
Reason: requires raw packet socket in an approved diagnostic job
Scope: dedicated network namespace; no host network; no host mounts
Duration: run-once maintenance job, not permanent web service
Alternatives considered: use external monitored capture service
Validation: exact command tested, cap sets and denied syscalls reviewed
Owner/review: security + platform; periodic reapproval
~~~

Đây là **mẫu quy trình**, không phải khuyến nghị mặc định cấp `NET_RAW`. Với ứng dụng bình thường, quyền không cần thiết nên bỏ hẳn.

## 18. Bài tập tổng hợp và câu hỏi tự đánh giá

**Tình huống:** một team chạy Spring Boot API và một worker đọc queue trong Docker Compose. API dùng port 8080, đọc config và secret từ file, ghi log stdout; worker xử lý dữ liệu trong named volume. Image legacy có entrypoint chạy `chown /data` trước khi khởi động, và team từng đặt `privileged: true` vì gặp lỗi Permission denied. Lúc phát hành mới, security review yêu cầu bỏ `privileged`, chạy non-root, hạn chế capability và bảo đảm API/worker vẫn hoạt động.

### 18.1. Nhiệm vụ thực hành

| Bước | Minh chứng cần thu thập | Câu hỏi cần giải thích |
|---|---|---|
| 1 | Vẽ Docker Engine host/VM → namespace/cgroup/capabilities → app | Vì sao container không có kernel riêng? |
| 2 | Giải thích `CapEff`, `CapPrm`, `CapBnd` | Effective set khác bounding set thế nào? |
| 3 | Chạy Lab A và ghi mask default/NET_RAW drop/ALL drop | Vì sao không suy security policy chỉ từ UID 0? |
| 4 | Chạy Lab B với `CHOWN` | Khi nào cần cấp quyền hẹp, và khi nào nên sửa ownership từ trước? |
| 5 | Chạy Lab C non-root HTTP port 8080 | Tại sao app vẫn có thể hoạt động khi `--cap-drop=ALL`? |
| 6 | Viết Compose `cap_drop: [ALL]`, `user`, `no-new-privileges` | Mỗi lớp bảo vệ giải quyết việc gì? |
| 7 | Kiểm tra file/volume ownership | Lỗi `chown`/`Permission denied` có phải luôn do thiếu capability? |
| 8 | Kiểm tra seccomp/LSM/namespace khi có EPERM | Vì sao thêm `cap_add` không bảo đảm syscall thành công? |
| 9 | Đề xuất tách bước initialization khỏi web API | Tại sao quyền ngắn hạn tốt hơn quyền suốt đời? |
| 10 | Review Docker socket, host mounts và network | Vì sao `cap_drop ALL` chưa làm container an toàn tuyệt đối? |
| 11 | Thiết kế pipeline security test và exception review | Làm sao chứng minh hardening không phá chức năng hiếm dùng? |
| 12 | Lập kế hoạch rollback nếu hardening gây lỗi | Làm sao khôi phục an toàn mà không chuyển về privileged vô thời hạn? |

### 18.2. Câu hỏi tự kiểm tra

- **Linux capability là gì?** Một quyền kernel được phân tách khỏi mô hình root nguyên khối, ví dụ `CAP_CHOWN` hoặc `CAP_NET_ADMIN`.
- **`--cap-drop=ALL` có làm container không thể chạy chương trình không?** Không. Nhiều thao tác không đặc quyền vẫn hoạt động; phải test workload thực.
- **`--cap-add=SYS_ADMIN` có phải cách sửa lỗi permission phổ thông không?** Không; đây là quyền rất rộng và nhạy cảm.
- **`--privileged` có giống `--cap-add=ALL` không?** Không; `--privileged` còn nới nhiều hạn chế về device và các lớp bảo mật khác.
- **Chạy `USER 10001` có tự bỏ mọi capability không?** Không thể mặc định vậy; kiểm tra credential/capability sets của process thực.
- **UID 0 trong container có tất cả capability không?** Không. Docker thường áp dụng default set có giới hạn.
- **`CapEff` cho biết điều gì?** Những capability đang effective cho việc kiểm tra đặc quyền của process/thread.
- **`CapBnd` có phải danh sách lệnh Docker đã chạy không?** Không; đó là bounding set theo cơ chế Linux, khác với HostConfig.
- **`NET_ADMIN` có cần để web app kết nối PostgreSQL qua TCP không?** Thường không; đó là thao tác mạng không đặc quyền.
- **Bind thành công port 80 có chứng minh process có `NET_BIND_SERVICE` không?** Không; sysctl privileged port có thể đã thay đổi.
- **`ping` thành công sau khi bỏ `NET_RAW` có chứng minh capability vô dụng không?** Không; có thể dùng ICMP ping socket không cần raw socket.
- **`no-new-privileges` có xóa capability đã có không?** Không; nó hạn chế tăng đặc quyền khi exec theo quy tắc kernel.
- **Seccomp và capabilities có phải một không?** Không; một bên giới hạn syscall, một bên cấp một số quyền kernel.
- **App có quyền `CHOWN` có sửa được file trên read-only mount không?** Không; mount flags/namespace/LSM vẫn áp dụng.
- **Dùng `cap_drop ALL` có đủ bảo vệ khi mount Docker socket vào container không?** Không; quyền truy cập Docker API là một bề mặt đặc quyền độc lập.
- **Compose `cap_add` có đảm bảo non-root app sẽ có CapEff tương ứng không?** Không; còn tùy UID, exec, file caps và kernel rules.
- **Lỗi `Operation not permitted` có luôn là thiếu capability không?** Không; có thể do seccomp, LSM, user namespace, mount, DAC hoặc chính sách khác.
- **Bỏ quyền nên bắt đầu từ đâu?** Xác định nhu cầu thật, bỏ quyền rộng, test ứng dụng, chỉ thêm tối thiểu và xác minh process thực.
- **Capability có làm image an toàn trước lỗ hổng dependency không?** Không; vẫn cần scan/update, provenance và bảo mật ứng dụng.
- **Khi nào nên cấp quyền cao hơn?** Chỉ với workload đặc biệt có bằng chứng kỹ thuật, scope cô lập, thời hạn và phê duyệt rõ ràng.

**Kết luận:** **Giảm Linux capabilities là thu hẹp những thao tác đặc quyền mà process container có thể thực hiện trên Linux kernel, không phải chỉ đổi tên user hay ẩn một vài lệnh.** Với nhiều ứng dụng web/worker, baseline `--cap-drop=ALL` kết hợp non-root, `no-new-privileges`, filesystem chỉ đọc và các quyền mount/network tối thiểu có thể đáp ứng đầy đủ chức năng. Khi gặp lỗi quyền, cần đối chiếu UID, mount, capability sets, seccomp và MAC trước khi cấp thêm. **Tránh `--privileged` và các quyền rộng như `SYS_ADMIN`/`NET_ADMIN` nếu không có nhu cầu thật**, đồng thời kiểm chứng hardening bằng bài test nghiệp vụ, logs và quy trình phát hành/rollback có kiểm soát.

## Tài liệu tham khảo

- [Linux manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): danh sách capability, tập effective/permitted/bounding/ambient và quy tắc `execve`.
- [Docker Docs — Running containers: runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities): `--cap-add`, `--cap-drop` và `--privileged`.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): bảo mật daemon, namespaces, control groups và khả năng giới hạn quyền.
- [Docker Docs — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): lớp lọc system calls của Docker.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `cap_add`, `cap_drop`, `privileged`, `security_opt`, `read_only` và các tham số service.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): phân biệt rootless daemon với user/capability trong container.

Tên capability, khả năng thao tác và bộ điều khiển bảo mật thay đổi theo Linux kernel, Docker Engine, container runtime, rootless/user namespace và platform. Hãy dùng kết quả `docker inspect` và `/proc/<PID>/status` trên **Engine thực đang triển khai** để xác minh, không giả định mask mặc định hoặc khả năng cấp quyền luôn giống nhau ở mọi môi trường.

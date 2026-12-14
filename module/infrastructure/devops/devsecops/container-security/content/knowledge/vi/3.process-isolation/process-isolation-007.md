# Rủi ro khi dùng chung namespace với host trong bảo mật container

## Mục tiêu và bối cảnh

Trong chương **Cách ly tiến trình** của module `DEVSECOPS_CONTAINER_SECURITY`, bài học này phân tích điều gì xảy ra khi một container hoặc Pod **dùng chung Linux namespace với máy chủ (host)** thay vì sử dụng namespace riêng. Trọng tâm là ba cấu hình thường gây tác động lớn trong Kubernetes: `hostPID`, `hostIPC`, `hostNetwork`; đồng thời làm rõ cách các namespace khác, quyền Linux, hệ thống file và chính sách bảo mật ảnh hưởng đến mức độ rủi ro thực tế.

Kỹ năng này là nền tảng cho việc xây dựng bảo mật container xuyên suốt từ thiết kế image, quét lỗ hổng, SBOM và phân phối qua registry đến hardening Pod, quản lý secret, giới hạn đặc quyền Linux, theo dõi runtime và ứng phó sự cố. **Image không có CVE đã biết vẫn có thể gây sự cố nghiêm trọng nếu Pod được triển khai với quyền host không cần thiết.**

Sau bài học, người học có thể:

1. Giải thích namespace là gì và phân biệt **cách ly namespace**, **quyền truy cập**, **capabilities**, **seccomp**, **LSM** và **cgroups**.
2. Nhận diện rủi ro cụ thể của `hostPID: true`, `hostIPC: true`, `hostNetwork: true`, cũng như các cấu hình Docker tương ứng.
3. Phân tích đường tấn công từ một container bị chiếm quyền đến tiến trình, IPC, mạng hoặc dịch vụ quản trị trên node; không tự mặc định container có toàn quyền host.
4. Thiết lập cấu hình Pod hạn chế chia sẻ namespace, xác định ngoại lệ hợp lệ và dùng Pod Security Admission hoặc policy engine để ngăn sai cấu hình.
5. Kiểm chứng cả **cấu hình khai báo** và **hiệu lực thực tế** bằng lệnh quan sát, test tích cực/tiêu cực và bằng chứng audit.
6. Đề xuất phương án phát hiện, giới hạn tác động và ứng phó khi phát hiện workload chia sẻ namespace với host ngoài dự kiến.

## 1. Namespace bảo vệ điều gì và không bảo vệ điều gì?

**Linux namespace** là cơ chế kernel cung cấp cho tiến trình một góc nhìn riêng đối với một số tài nguyên của hệ thống. Một container thường được khởi chạy trong một tập namespace do container runtime quản lý. Đây là một phần quan trọng của cách ly, nhưng **không tương đương một máy ảo có kernel riêng**: phần lớn container vẫn dùng chung kernel với node.

Các cơ chế khác tham gia kiểm soát:

- **Namespaces:** tách góc nhìn và định danh tài nguyên như PID, network device, IPC object, mount, hostname, user ID mapping; chúng không phải tường lửa hoàn chỉnh.
- **Linux UID/GID và quyền file:** xác định một tiến trình được đọc/ghi/tác động đến tài nguyên nào theo danh tính và quyền truy cập.
- **Linux capabilities:** tách quyền đặc biệt của `root` thành những nhóm nhỏ; cấp capability không cần thiết có thể làm hậu quả của chia sẻ namespace lớn hơn.
- **Seccomp:** hạn chế tập syscall có thể gọi; không thay cho kiểm soát danh tính hoặc phân vùng mạng.
- **LSM (SELinux/AppArmor):** áp chính sách truy cập bổ sung vào đối tượng và tiến trình trong phạm vi cơ chế hỗ trợ.
- **Cgroups:** giới hạn/quan sát sử dụng CPU, bộ nhớ và một số tài nguyên, không tách góc nhìn PID/network như namespace.
- **Kubernetes RBAC và NetworkPolicy:** kiểm soát quyền truy cập Kubernetes API và đường mạng; phạm vi áp dụng tùy nền tảng, runtime và plugin mạng.

Ví dụ hai tiến trình chạy trong hai PID namespace khác nhau có thể đều thấy PID `1` là tiến trình đầu tiên trong namespace của chúng. Một tiến trình chạy trong namespace PID của host có thể nhìn thấy **danh sách PID của node**. Tuy nhiên, khả năng **nhìn thấy** tiến trình không tự động cho phép gửi tín hiệu, đọc bộ nhớ hay thay đổi cấu hình của tiến trình đó; kernel vẫn đánh giá UID, capabilities, namespace user, LSM, cơ chế ptrace và các ràng buộc khác.

### 1.1. Những namespace cần biết khi đánh giá bảo mật container

| Linux namespace | Tài nguyên/góc nhìn được tách | Nếu cùng namespace với host, điều gì thay đổi? | Lưu ý bảo mật |
| --- | --- | --- | --- |
| **PID** | Không gian ID và khả năng quan sát cây tiến trình | Container có thể thấy PID của tiến trình trên node | Khả năng tác động vẫn phụ thuộc quyền signal/ptrace, UID, capabilities và LSM |
| **Network** | Interfaces, IP, routing table, TCP/UDP port, firewall/network stack gắn với namespace | Container sử dụng network stack của node, có thể tiếp cận dịch vụ trên host loopback | Quyền thay đổi cấu hình mạng cần kiểm soát riêng; NetworkPolicy đối với hostNetwork có thể phụ thuộc CNI |
| **IPC** | System V IPC và POSIX message queues (cùng một số trạng thái IPC kernel khác) | Tiến trình có thể nhìn thấy và tương tác với IPC object cùng namespace tùy quyền | Không đồng nhất IPC namespace với mọi mount `/dev/shm`; POSIX shared memory còn phụ thuộc filesystem/mount |
| **Mount** | Cây mount và góc nhìn filesystem | Cùng mount namespace sẽ thấy các mount tương ứng | Mount hostPath nguy hiểm có thể xảy ra **ngay cả khi không dùng chung mount namespace** |
| **UTS** | Hostname và NIS domain name | Thay đổi hostname trong namespace chia sẻ có thể ảnh hưởng host nếu đủ quyền | Hiếm khi cần chia sẻ trong ứng dụng thông thường |
| **User** | Ánh xạ UID/GID và phạm vi áp dụng một số quyền | Quyền UID/capability cần được hiểu theo user namespace | `root` bên trong user namespace riêng không nhất thiết là `root` trên host |
| **Cgroup** | Góc nhìn phân cấp cgroups | Tiến trình có thể quan sát cấu trúc cgroup khác theo cấu hình | Không thay thế cgroup limits hoặc kiểm soát quyền thao tác cgroup |
| **Time** | Một số đồng hồ hệ thống được namespace hỗ trợ | Chia sẻ có thể làm lộ/ảnh hưởng phạm vi đồng hồ theo quyền | Không phải mối lo chính trong phần lớn chính sách Pod, nhưng cần biết khi chạy workload đặc biệt |

**Phân biệt quan trọng:** Kubernetes `hostPID`, `hostIPC`, `hostNetwork` là các tùy chọn cụ thể của Pod, **không phải công tắc “dùng chung toàn bộ host”**. `hostPath`, `privileged`, `hostUsers`, Linux capabilities, mount propagation và quyền quản trị node là các yếu tố khác, có thể cộng hưởng với chúng.

### 1.2. Minh họa các ranh giới bị thu hẹp khi chia sẻ namespace

```mermaid
flowchart LR
    U[Request không tin cậy] --> APP[Ứng dụng trong container]
    subgraph N[Node / host kernel]
        APP -->|hostPID| P[Không gian tiến trình host]
        APP -->|hostIPC| I[Đối tượng IPC host]
        APP -->|hostNetwork| W[Network stack / loopback host]
        P --> KP[Quyền UID / ptrace / LSM]
        I --> KI[Quyền IPC object / LSM]
        W --> KW[Quyền mạng / firewall / dịch vụ host]
    end
    KP --> A[Tài sản node có thể bị ảnh hưởng]
    KI --> A
    KW --> A
```

Mũi tên trong sơ đồ biểu thị **khả năng tiếp cận một ranh giới**, không có nghĩa mọi thao tác đều được phép. Cần kiểm tra các điểm chặn tiếp theo; nếu không, mô hình đe dọa sẽ phóng đại rủi ro bằng kết luận sai rằng “`hostPID` tự động cho root của host”.

## 2. Container dùng namespace riêng như thế nào trong Docker và Kubernetes?

Theo cấu hình thường gặp, container runtime tạo các namespace cần thiết để chạy workload. Trong Kubernetes, nhiều container trong **cùng một Pod** chia sẻ một **network namespace của Pod** theo thiết kế; chúng thường có môi trường port/IP chung, có thể giao tiếp qua `localhost`. Điều đó khác với việc **toàn Pod chia sẻ network namespace của host**.

Các tùy chọn cần phân biệt:

| Ý định/cấu hình | Kubernetes | Docker độc lập | Ý nghĩa chính |
| --- | --- | --- | --- |
| Chia sẻ PID namespace của node | `spec.hostPID: true` | `--pid=host` | Tiến trình container thấy không gian PID host |
| Chia sẻ IPC namespace của node | `spec.hostIPC: true` | `--ipc=host` | Container cùng không gian IPC kernel với host |
| Chia sẻ network namespace của node | `spec.hostNetwork: true` | `--network=host` | Container dùng địa chỉ, port, loopback và network stack host |
| Chia sẻ danh sách tiến trình **trong Pod** | `spec.shareProcessNamespace: true` | Phụ thuộc runtime/mô hình container | Các container cùng Pod có thể thấy process của nhau; **không đồng nghĩa hostPID** |
| Mount một phần filesystem của host | `volumes[].hostPath` | `-v /path/host:/path/container` hoặc `--mount type=bind` | Phơi lộ một vùng filesystem host theo mount, không cần cùng PID/mount namespace |
| Cấp gần như mọi quyền Linux và giảm cách ly | `securityContext.privileged: true` | `--privileged` | Rủi ro rất cao; cách runtime xử lý nhiều cơ chế cách ly có thể thay đổi |

Các tên `hostPID`, `hostIPC`, `hostNetwork` thuộc `spec` của Pod, không nằm trong `containers[].securityContext`. Các lựa chọn quyền tiến trình như `allowPrivilegeEscalation`, `capabilities` và `readOnlyRootFilesystem` lại nằm trong `securityContext` của container; một số thiết lập như `runAsNonRoot` và `seccompProfile` cũng có thể đặt tại cấp Pod.

```yaml
# Ví dụ để ĐỌC cấu hình, KHÔNG dùng làm mẫu triển khai production.
# Các flag true thể hiện một Pod gắn trực tiếp namespace của host.
spec:
  hostPID: true
  hostIPC: true
  hostNetwork: true
```

Đối với workload web/API, worker background, batch job thông thường, không có lý do mặc định để dùng ba cờ trên. Cách xử lý nên là **mỗi yêu cầu chia sẻ phải có mục đích kỹ thuật cụ thể và được xét như một ngoại lệ có ràng buộc**.

## 3. Rủi ro của `hostPID: true`: nhìn thấy tiến trình của node

### 3.1. Bề mặt tấn công được mở rộng

Khi Pod có `hostPID: true`, tiến trình của container dùng PID namespace của node. Kết quả là các lệnh, API hoặc file như `/proc` có thể giúp quan sát danh sách tiến trình host nếu filesystem và quyền đọc cho phép. Một tác nhân có khả năng thực thi mã trong container có thể tìm hiểu tiến trình nào đang chạy, cấu trúc hệ thống và một số thông tin hoạt động của node.

Những dữ liệu có thể có giá trị với kẻ tấn công tùy quyền và cấu hình:

- **Sơ đồ tiến trình:** tên binary, tham số dòng lệnh, tiến trình nền, service agent, runtime và các tiến trình khác trên node.
- **Metadata trên `/proc/<pid>`:** đường thực thi, thông tin status và những chi tiết được kernel cho phép đọc; file `environ`, `mem`, `fd` thường có kiểm tra quyền chặt hơn và không mặc nhiên truy cập được.
- **Tương tác với tiến trình:** gửi signal hoặc gắn debugger vào tiến trình nếu UID, capabilities (ví dụ `CAP_SYS_PTRACE`), kiểm soát ptrace, user namespace và LSM cho phép.
- **Ảnh hưởng tính sẵn sàng:** nếu quyền signal/điều khiển đủ lớn, tác nhân có thể làm gián đoạn tiến trình quan trọng trên node.

**Điểm giới hạn:** `hostPID: true` **không tự cấp** `CAP_SYS_PTRACE`, `CAP_KILL`, UID 0 hoặc quyền đọc mọi file `/proc`. Tùy runtime, tiến trình root trong container có thể bị hạn capabilities, seccomp, AppArmor/SELinux hoặc user namespace. Phải phân biệt khả năng **liệt kê PID** và khả năng **can thiệp tiến trình host**.

### 3.2. Kịch bản đe dọa có điều kiện

**T-PID-01:** Một API bị khai thác lỗ hổng cho phép thực thi mã trong container. Pod được cấu hình `hostPID: true`. Tác nhân thấy tiến trình node và thu thập metadata mà quyền hiện có cho phép. Nếu Pod còn được cấp UID/capabilities/LSM policy quá rộng, đối tượng có thể thử tác động đến tiến trình node; mức độ tác động phải được xác minh bằng quyền thực tế, không suy diễn tự động.

```mermaid
flowchart TD
    A[Foothold: RCE trong API] --> B{hostPID?}
    B -->|Không| C[Thấy PID namespace riêng]
    B -->|Có| D[Có góc nhìn PID của node]
    D --> E{Quyền đọc / signal / ptrace đủ?}
    E -->|Không| F[Chủ yếu phơi lộ metadata được phép]
    E -->|Có| G[Nguy cơ tác động process host]
    G --> H[Gián đoạn node hoặc thu thập dữ liệu]
```

**Biện pháp giảm thiểu:** bỏ `hostPID` khi không cần; non-root và giảm capabilities; `allowPrivilegeEscalation: false`; seccomp `RuntimeDefault`; AppArmor/SELinux theo platform; giới hạn quyền đọc thông tin nhạy cảm; bảo vệ node và giám sát process. Với agent cần quan sát process node, thiết kế môi trường node chuyên biệt, quyền hạn rõ ràng và quy trình phê duyệt.

## 4. Rủi ro của `hostIPC: true`: tương tác với IPC object của node

### 4.1. IPC namespace chứa gì?

IPC (*inter-process communication*) cho phép tiến trình trao đổi dữ liệu và đồng bộ. Linux IPC namespace tách các đối tượng như **System V shared memory**, **System V message queues**, **System V semaphores** và **POSIX message queues**. Khi dùng cùng IPC namespace với host, tiến trình có thể phát hiện hoặc truy cập các đối tượng thuộc phạm vi đó **nếu quyền của object, UID/capabilities và chính sách kernel cho phép**.

Ví dụ, một tác vụ trên node dùng System V shared memory để trao đổi dữ liệu nhạy cảm giữa hai tiến trình. Nếu Pod chạy cùng IPC namespace, actor bên trong Pod có thể biết thêm thông tin về đối tượng IPC; trong cấu hình quyền lỏng lẻo, nguy cơ đọc/sửa dữ liệu hoặc gây gián đoạn tác vụ gia tăng. Đây là đường tấn công cần điều kiện về **object tồn tại và quyền truy cập thực tế**, không phải hệ quả bảo đảm của mọi Pod `hostIPC`.

### 4.2. Các rủi ro điển hình

| Nhóm rủi ro | Điều kiện cần | Hậu quả tiềm năng | Điểm bảo vệ |
| --- | --- | --- | --- |
| Rò rỉ dữ liệu IPC | Object chứa dữ liệu nhạy cảm, UID/permission cho phép | Đọc dữ liệu đang xử lý ngoài phạm vi ứng dụng | Tách IPC namespace, DAC/LSM, tránh đưa secret vào IPC chung |
| Sửa đổi hoặc phá hoại IPC | Actor có quyền ghi/tác động đến object | Làm sai dữ liệu hoặc gây treo tiến trình host | Hạn capabilities, policy object, tách workload |
| Suy đoán cấu trúc vận hành | Cho phép liệt kê các IPC object của node | Lộ metadata về ứng dụng khác, tăng hiểu biết cho giai đoạn tiếp theo | Giảm metadata exposure và theo dõi bất thường |
| Cạn tài nguyên/DoS | Actor có thể tạo hoặc thao tác nhiều IPC object; giới hạn không đầy đủ | Tác động tiến trình khác trong cùng IPC namespace | Namespace riêng, quota/limits và quan sát tài nguyên |

**Điểm dễ nhầm:** `/dev/shm` thường là một filesystem `tmpfs` được mount riêng theo cấu hình runtime. Chia sẻ **IPC namespace** không tự động đồng nghĩa với việc tất cả container và host có cùng một mount `/dev/shm`. POSIX shared memory thường sử dụng các đối tượng trong filesystem và phải được xem xét cùng **mount namespace**. Vì vậy, nếu rủi ro nằm ở một file cụ thể trong `/dev/shm`, cần kiểm tra cả mount, UID, permission và lifecycle của đối tượng.

### 4.3. Kịch bản đe dọa và kiểm soát

**T-IPC-01:** Một agent xử lý dữ liệu được triển khai với `hostIPC: true`. Nếu node có System V IPC object dùng chung với permission quá rộng, lỗi ứng dụng hoặc actor đã có quyền thực thi trong agent có thể đọc/sửa các object không thuộc chức năng của agent. Hậu quả phụ thuộc dữ liệu chứa trong IPC và quyền thực tế của tiến trình.

Phương án ưu tiên là **không bật `hostIPC`**; với ứng dụng cần trao đổi dữ liệu giữa các container, chọn cơ chế IPC trong phạm vi workload hoặc công nghệ giao tiếp/service phù hợp. Nếu bắt buộc phải dùng IPC của node, ghi rõ loại object, owner, permission, nơi chạy, nguồn dữ liệu và cách kiểm chứng; theo dõi thay đổi quyền và truy cập bất thường. Đừng dùng `hostIPC` để sửa nhanh lỗi kết nối giữa hai service nếu chưa xác định chúng thực sự cần chia sẻ object IPC của host.

## 5. Rủi ro của `hostNetwork: true`: sử dụng network stack của node

### 5.1. Điều gì thay đổi khi Pod dùng host network?

Một Pod thông thường có network namespace riêng của Pod và địa chỉ mạng do CNI cấp. Các container trong cùng Pod dùng chung network namespace này, nhưng cách ly với network namespace của node. Khi đặt `hostNetwork: true`, các tiến trình trong Pod dùng **network namespace của host**: network interfaces, địa chỉ IP, routing table, không gian port và loopback là của node.

Những thay đổi có ý nghĩa bảo mật:

1. **Tiếp cận dịch vụ trên loopback của node:** `127.0.0.1` trong Pod hostNetwork trỏ tới loopback của node. Các daemon vốn chỉ lắng nghe trên `127.0.0.1` có thể trở thành điểm vào từ workload này; việc gọi thành công vẫn phụ thuộc giao thức, authn/authz và chính sách khác.
2. **Chung không gian port:** ứng dụng bind một cổng trên node có thể xung đột với daemon hoặc Pod hostNetwork khác. Nếu cổng được phép lắng nghe trên địa chỉ node, phạm vi tiếp cận của dịch vụ có thể khác đáng kể so với Pod network thông thường.
3. **Phơi lộ topology và traffic metadata:** workload có thể quan sát network configuration/địa chỉ và một số trạng thái kết nối của node. Khả năng chụp lưu lượng, thay đổi route hay firewall **không tự có**; chúng còn phụ thuộc capabilities như `CAP_NET_RAW`, `CAP_NET_ADMIN`, UID, kernel và chính sách LSM.
4. **Khó áp NetworkPolicy kiểu Pod thông thường:** việc thực thi NetworkPolicy với hostNetwork phụ thuộc CNI/dataplane. Không được mặc định chính sách Pod ingress/egress hiện có bảo vệ hostNetwork Pod theo cùng cách như Pod có địa chỉ riêng; phải thử và dùng host firewall/chính sách node khi cần.
5. **Tăng vùng ảnh hưởng khi dịch vụ bị xâm nhập:** nếu process hostNetwork có năng lực mạng vượt nhu cầu, hậu quả có thể tác động các luồng trên node, dịch vụ node-local hoặc metadata service có thể tiếp cận.

Kubernetes thường yêu cầu cân nhắc `dnsPolicy: ClusterFirstWithHostNet` nếu Pod dùng `hostNetwork` nhưng vẫn cần cách phân giải DNS kiểu cluster. Đây là vấn đề vận hành, **không phải một biện pháp bảo mật**. Các container dùng hostNetwork cần đánh giá riêng khả năng gọi node-local DNS và dịch vụ hệ thống.

### 5.2. Host network và NetworkPolicy: vùng cần kiểm chứng đặc biệt

NetworkPolicy chuẩn chọn Pod theo label và cho phép các luồng qua Pod/network endpoint tương ứng. Với hostNetwork, một số CNI có thể không phân biệt được traffic của từng Pod hostNetwork so với traffic của node, hoặc áp chính sách theo cơ chế riêng. Vì vậy:

- Không tuyên bố `hostNetwork: true` **luôn vô hiệu hóa mọi NetworkPolicy**, vì hành vi phụ thuộc CNI và cấu hình.
- Cũng không tuyên bố chỉ cần tạo Kubernetes NetworkPolicy là **chắc chắn có default-deny** đối với hostNetwork Pod.
- Phải thu tài liệu/chứng cứ từ CNI đang sử dụng, thử luồng hợp lệ và luồng bị cấm, kiểm tra host firewall, routing và flow telemetry.
- Nếu policy mạng không enforce đúng, giảm quyền bằng cách **không dùng hostNetwork** khi có phương án triển khai khác; dùng rào chắn bổ sung của node hoặc nền tảng trong trường hợp bắt buộc.

**Ví dụ:** Đội vận hành có một exporter định kỳ đọc trạng thái node qua một API chỉ lắng nghe trên `127.0.0.1`. Nếu đội bật `hostNetwork` chỉ để kết nối exporter, exporter bị chiếm quyền có thể tương tác với **mọi endpoint khác trên loopback** mà quyền mạng và giao thức cho phép. Một kiểm soát chỉ mở cổng ở ingress chưa đủ giải quyết luồng **đi ra** từ exporter đến node-local services.

### 5.3. Kịch bản đe dọa

**T-NET-01:** Một workload với `hostNetwork: true` bị khai thác hoặc chạy image không tin cậy. Nếu node có dịch vụ quản trị chỉ bind loopback và dịch vụ đó xác thực yếu, tác nhân có thể dùng quyền mạng của node để gửi request đến endpoint này. Đường tấn công chỉ thành công khi **dịch vụ thực sự tồn tại, reachable, và chấp nhận hành động không được ủy quyền**.

**T-NET-02:** Workload hostNetwork cố bind cổng trùng một dịch vụ khác hoặc mở listener ngoài mong muốn. Đây có thể là lỗi cấu hình/availability; nếu hành vi được điều khiển bởi actor, rủi ro gián đoạn hoặc phơi lộ endpoint có thể tăng. Kiểm soát gồm quy hoạch port, phân quyền người triển khai, process privileges và quan sát listener trên node.

**T-NET-03:** Một tiến trình có thêm `CAP_NET_ADMIN` hoặc quyền hệ thống tương ứng chạy trong host network namespace. Nếu actor chiếm tiến trình đó, khả năng thay đổi một số network setting của **node** có thể lớn hơn nhiều so với container network namespace riêng. Không cấp capability này chỉ để ứng dụng bind HTTP hay gọi DNS.

### 5.4. Kiểm soát cho host network

- Tránh `hostNetwork` cho ứng dụng nghiệp vụ thông thường; dùng Service/Ingress/Gateway hoặc cơ chế port mapping phù hợp khi cần xuất dịch vụ.
- Không phơi lộ API node-local nếu không cần; áp xác thực/ủy quyền cho service quản trị kể cả khi chỉ lắng nghe loopback.
- Hạn `CAP_NET_ADMIN`, `CAP_NET_RAW` và những capabilities không cần; chạy non-root, cấm privilege escalation, áp seccomp/LSM.
- Kiểm tra chính sách mạng **ở dataplane thật**; nếu cần bảo vệ node-local endpoints, dùng host firewall/host endpoint policy/ACL phù hợp với nền tảng.
- Ghi nhận lịch sử Pod hostNetwork, node được schedule, các port listener, network flow đáng ngờ và thay đổi route/firewall.
- Với DaemonSet hạ tầng bắt buộc dùng hostNetwork, phân tách quyền điều hành, registry/source trust và quy trình phê duyệt so với ứng dụng thông thường.

## 6. Khi nhiều tùy chọn cùng xuất hiện: tác động cộng hưởng

Đánh giá từng cờ là cần thiết nhưng chưa đủ: **rủi ro tăng khi các cấu hình mở rộng bề mặt host xuất hiện cùng quyền Linux quá lớn**.

| Tổ hợp | Mức rủi ro cần xem xét | Điều kiện làm hậu quả lớn hơn | Hướng phòng vệ |
| --- | --- | --- | --- |
| `hostPID` + `CAP_SYS_PTRACE` | Tác động/quan sát process host nhạy cảm | UID/LSM/ptrace policy cho phép thao tác | Không dùng hostPID; bỏ capability; harden kernel/LSM |
| `hostPID` + UID/capabilities quá rộng | Signal/đọc metadata process ngoài nhu cầu | Có quyền tương ứng trên tiến trình host | Non-root; capabilities tối thiểu; policy admission |
| `hostIPC` + object permission lỏng | Rò rỉ/sửa dữ liệu IPC giữa tác vụ | Object tồn tại và accessible | IPC namespace riêng; hạn object permission; tách node |
| `hostNetwork` + `CAP_NET_ADMIN` | Có thể can thiệp cấu hình network trong namespace host | Kernel và policy cho phép thao tác | Bỏ capability, dùng network namespace riêng |
| `hostNetwork` + node-local admin service | Khả năng tiếp cận API quản trị node qua loopback | Dịch vụ reachable; authn/authz yếu | Bảo vệ dịch vụ node-local, không hostNetwork, host firewall |
| `hostPID` + `hostPath` nhạy cảm | Bề mặt tiến trình và dữ liệu host cùng lúc được tiếp cận | Volume cấp quyền đọc/ghi tài nguyên quan trọng | Cấm hostPath không cần; mount read-only và scope hẹp nếu bắt buộc |
| `privileged: true` + host namespace | Giảm nhiều rào chắn, có thể tạo tác động rộng lên node | Runtime/kernel/cấu hình cho phép | Cấm mặc định; thay bằng cơ chế/agent tối thiểu có giám sát |
| Runtime socket mount + quyền thao tác runtime | Tác nhân có thể điều khiển việc tạo container, thay cấu hình chạy | Có thể gọi socket/API, tài khoản được phép | Không mount socket; hạn quyền daemon và isolate build |

**Không cần có `hostPID` để dùng hostPath nguy hiểm.** Mount filesystem host vào container là **đường truy cập khác**, độc lập với chia sẻ PID namespace. Tương tự, lộ Kubernetes service account token có quyền RBAC rộng không cần đến host namespace; đó là rủi ro danh tính. Mô hình đe dọa tốt phải xem các đường này riêng rồi xét khả năng phối hợp.

### 6.1. Phân biệt `hostPID` với `shareProcessNamespace`

Kubernetes hỗ trợ `shareProcessNamespace: true` để các container **trong cùng một Pod** có thể thấy tiến trình của nhau. Chẳng hạn, một sidecar quan sát process của container ứng dụng. Cấu hình này có thể hữu ích cho debug nhưng làm tăng khả năng sidecar quan sát thông tin process của container chính và sử dụng các cơ chế signal/ptrace theo quyền được cấp.

`shareProcessNamespace` **không phải** `hostPID`: một Pod có thể chia sẻ PID giữa các container bên trong Pod mà **vẫn không thấy cây tiến trình của node**. Ngược lại, `hostPID` làm mọi container trong Pod dùng PID namespace host; tùy cấu hình và phiên bản/runtime, các thiết lập chia sẻ PID trong Pod có tương tác với nhau nên cần kiểm tra PodSpec được admission chấp nhận, tránh cho rằng hai lựa chọn có thể bật chung theo mọi cách.

Đánh giá sidecar cũng cần xét `securityContext`, quyền mount volume và bí mật vì việc cùng Pod vốn đã tạo những ranh giới tin cậy gần nhau hơn so với hai Pod độc lập.

### 6.2. User namespace không phải đường tắt để hợp thức hóa mọi quyền host

Một số môi trường hỗ trợ ánh xạ UID/GID với **user namespace**, giúp `root` hoặc UID trong container không tương đương với cùng UID trên host. Đây là một lớp quan trọng, nhưng khả năng dùng user namespace và cách nó tương tác với `hostUsers`, volume, runtime và Pod Security Standards phụ thuộc phiên bản Kubernetes, kernel và môi trường. Không suy rằng `hostUsers: false` luôn khả dụng trên mọi cluster hoặc cho phép an toàn mọi cấu hình chia sẻ host namespace; cần kiểm tra tài liệu và admission thực tế của phiên bản đang triển khai.

## 7. Đánh giá rủi ro bằng threat model cụ thể

Thay vì ghi “`hostNetwork` nguy hiểm”, một hồ sơ rủi ro cần trả lời: **ai có thể giành quyền ban đầu, họ có những quyền gì, namespace nào bị chia sẻ, tài sản host nào trở nên reachable, rào chắn nào còn lại, hậu quả ra sao?**

### 7.1. Mẫu kịch bản theo quyền khởi đầu

```text
Threat ID: T-HOSTNS-<id>
Asset: <tiến trình node / dữ liệu IPC / dịch vụ quản trị mạng>
Actor + T0: <HTTP client / maintainer CI / token deploy bị lộ>
Entry point: <endpoint, pipeline, registry, Kubernetes API>
Initial foothold: <process API UID 10001, Pod được deploy, v.v.>
Host namespace shared: <PID / IPC / Network / None>
Other privileges: <capabilities, UID mapping, seccomp, LSM, mounts, RBAC>
Precondition: <quyền thực tế + dịch vụ / IPC object / process tồn tại>
Expected impact: <C/I/A cần đánh giá, phạm vi node/cluster>
Existing control: <admission, policy, process, firewall, runtime alert>
Confidence: Confirmed | Assumed | Unknown
Verification: <negative admission test, quan sát runtime, log/audit>
Risk owner / action: <người chịu trách nhiệm, thời hạn>
```

### 7.2. Ví dụ phân tích từng bước

**Bối cảnh:** Một exporter chạy dưới dạng DaemonSet trên node sản xuất, cần đọc metric phục vụ giám sát. Manifest cũ bật `hostPID: true`, `hostNetwork: true`, chạy UID 0 và có thêm capabilities. Registry do đội hạ tầng quản lý; người vận hành chưa xác nhận có thể thay quyền bằng API node được ủy quyền hay không.

| Bước | Điều đã biết / giả định | Rủi ro | Cách xác minh và xử lý |
| --- | --- | --- | --- |
| 1. Nguồn foothold | Image có thể bị thay nếu pipeline/registry bị xâm nhập; đây là **giả định** | Mã chạy trong exporter không đáng tin | Review build provenance, digest, signer, quyền push/deploy |
| 2. Quyền process | Manifest khai UID 0/capabilities; cần đối chiếu với runtime | Có thể vượt mức quyền exporter cần | Kiểm tra PodSpec và quyền thực tế, thử giảm capability trong staging |
| 3. `hostPID` | Chia sẻ PID node | Lộ process metadata, nguy cơ tác động process nếu có quyền | Xác minh exporter có thật cần PID host; hạn quyền và audit |
| 4. `hostNetwork` | Dùng network namespace node | Tiếp cận node-loopback services, nguy cơ thao tác network nếu đủ quyền | Kiểm tra listener, luồng egress/host firewall; thử chuyển sang Pod network |
| 5. Hậu quả | Chưa rõ exporter có thể đọc/tác động đến service nhạy cảm | Blast radius có thể vượt một Pod | Phân tích UID/capabilities, network/IPC, node group và khả năng cô lập |

**Yêu cầu bảo mật rút ra:** `SEC-HOSTNS-01`: Mọi workload thông thường **phải** chạy `hostPID: false`, `hostIPC: false`, `hostNetwork: false` (hoặc bỏ trường để mặc định), được admission xác nhận. Nếu có ngoại lệ cho agent hạ tầng, exception phải chỉ rõ mục đích, namespace, ServiceAccount, node placement, image trust, quyền Linux tối thiểu, owner, ngày hết hạn và bằng chứng thử nghiệm.

## 8. Phòng vệ theo nhiều lớp: từ image đến node

Giảm rủi ro host namespace bằng cách đặt rào chắn tại **nhiều điểm khác nhau**, vì một lớp có thể bị vượt qua:

| Lớp | Kiểm soát khuyến nghị | Giá trị trong kịch bản host namespace | Giới hạn cần hiểu |
| --- | --- | --- | --- |
| **Thiết kế và review** | Threat model, danh mục workload cần host access, review ngoại lệ | Loại bỏ quyền không có nhu cầu ngay từ thiết kế | Review thủ công có thể lỗi thời |
| **Source/build/image** | Build cô lập, image tối giản, scan, SBOM, signature/provenance | Giảm nguy cơ đưa mã không tin cậy lên node | Image signed không chứng minh không có lỗ hổng hoặc cấu hình sai |
| **Registry/CI** | Quyền push/deploy tối thiểu, token ngắn hạn, tách pipeline release | Hạn nguy cơ actor thay image của agent host | Token quá quyền vẫn có thể thành điểm vào |
| **Admission** | PSA `baseline`/`restricted`, rule cấm host flags, ngoại lệ có approval | Chặn cấu hình chia sẻ host không được phép từ trước khi Pod chạy | Phải kiểm tra policy có hiệu lực với đúng namespace/Pod |
| **Runtime process** | Non-root, capabilities tối thiểu, `allowPrivilegeEscalation: false`, seccomp/LSM | Giảm hành động thực hiện được nếu actor có foothold | Không thay thế việc tách namespace |
| **Filesystem** | Root FS read-only, tránh hostPath/socket, mounts giới hạn | Giảm đường tác động tới node qua filesystem | Read-only của root FS không mặc định khóa volume |
| **Mạng và node** | Tách network namespace, hạn node-local service, host firewall/CNI policies | Ngăn một Pod tác động dịch vụ node ngoài phạm vi | HostNetwork có thể cần dataplane policy đặc thù |
| **Theo dõi/runtime** | K8s audit, kiểm tra PodSpec, process/network telemetry, cảnh báo bất thường | Phát hiện Pod được deploy sai policy hoặc thay đổi quyền | Alert không có owner và playbook sẽ khó ứng phó |
| **Ứng phó** | Cô lập, thu hồi credential, điều tra node, redeploy image đáng tin | Giảm thời gian tồn tại quyền host bất thường | Xóa Pod ngay có thể làm mất dấu vết cần điều tra |

Ưu tiên **loại bỏ quyền chia sẻ** khi không bắt buộc. Các cơ chế non-root, seccomp và NetworkPolicy là phần phòng vệ bổ sung; chúng không biện minh cho việc bật `hostPID/hostIPC/hostNetwork` vì “đã có scanner và monitor”.

## 9. Cấu hình Kubernetes tham khảo để tránh chia sẻ namespace host

### 9.1. Pod thường: dùng namespace của Pod, không dùng host namespace

Ví dụ sau mô tả một API không cần giao tiếp trực tiếp với tiến trình, IPC hoặc network stack của node. Mục tiêu là kết hợp tách namespace với quyền process tối thiểu. Image và digest là **placeholder**, cần thay bằng release đáng tin đã được đánh giá trước khi áp dụng trên cluster thực.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: app-isolated
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-api
  namespace: app-isolated
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: app-isolated
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      hostPID: false
      hostIPC: false
      hostNetwork: false
      serviceAccountName: catalog-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/catalog/api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 32Mi
```

**Giải thích:**

1. Các giá trị `hostPID/hostIPC/hostNetwork: false` khẳng định rõ ý đồ **không chia sẻ namespace của node**. Khi các trường này bị bỏ khỏi manifest, mặc định của Kubernetes là `false`; việc ghi tường minh giúp người đọc hiểu chính sách.
2. `runAsNonRoot`, UID/GID, `drop: [ALL]`, `allowPrivilegeEscalation: false`, `seccompProfile: RuntimeDefault` hạn quyền Linux để giảm thiệt hại nếu process bị khai thác. Thực tế hỗ trợ của seccomp và LSM cần được xác minh theo runtime/node.
3. `automountServiceAccountToken: false` ngăn mount token Kubernetes tự động khi API không dùng Kubernetes API. Nó không tự tước quyền của danh tính cloud có thể được cấp theo cơ chế khác.
4. `readOnlyRootFilesystem: true` và volume `emptyDir` tạo vùng ghi riêng `/tmp`; quyền ghi phụ thuộc UID/GID, `fsGroup` và loại volume. Một `emptyDir` không phải nơi lưu dữ liệu bền vững.
5. `restricted` ở namespace là cấu hình Pod Security Admission, giúp từ chối nhiều loại cấu hình Pod vượt baseline theo phiên bản chuẩn đang dùng; việc tạo Deployment thành công **không chứng minh** Pod đã vượt qua admission và chạy đúng.

Manifest chưa mô tả Service, probe, credential database, NetworkPolicy hay chính sách xác minh chữ ký image; chúng phải được bổ sung theo nhu cầu ứng dụng. Các giá trị resource và UID chỉ là ví dụ, không thay thế đánh giá runtime thực tế.

### 9.2. Vì sao Pod Security Admission là lớp hữu ích?

Kubernetes **Pod Security Standards** mô tả các mức `privileged`, `baseline`, `restricted`. Với mục đích cấm các namespace host thông thường, cả **Baseline** và **Restricted** đều hạn chế `hostPID`, `hostIPC`, `hostNetwork` theo tiêu chí Host Namespaces. `Restricted` còn yêu cầu nhiều giới hạn process/container khác, chẳng hạn profile seccomp và capabilities ở mức phù hợp.

Pod Security Admission (PSA) dùng nhãn namespace để chọn các chế độ:

- `enforce`: áp quyết định chấp nhận/từ chối khi tạo Pod theo chính sách đã cấu hình.
- `warn`: trả cảnh báo trong một số thao tác vi phạm, phục vụ sửa manifest trước khi áp cứng.
- `audit`: gắn thông tin phục vụ audit khi có hành vi không phù hợp với chính sách được cấu hình.

Một ví dụ thiết lập namespace `app-isolated`:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

**Giới hạn:** PSA không tự bảo đảm chữ ký image, chặn mọi quyền Kubernetes API, kiểm tra network traffic hay phát hiện RCE. Một số thành phần hệ thống hoặc workload cũ có thể cần ngoại lệ chính đáng; PSA cũng có thể được cấu hình exemptions ở cấp admission plugin. Do đó cần kiểm tra các **namespace thực sự được áp**, cấu hình exemption, phiên bản PSS, Pod đang chạy từ trước và đường khởi tạo Pod qua controller. Khi đưa vào production, đánh giá `warn/audit` và khả năng tương thích trước nếu hệ thống đang có workload legacy.

### 9.3. Những trường liên quan không được quên

| Vùng cấu hình | Thiết lập cần review | Vấn đề cần kiểm chứng |
| --- | --- | --- |
| Pod namespaces | `hostPID`, `hostIPC`, `hostNetwork` | Có `true` không? Công việc nào cần truy cập host? |
| Chia sẻ PID nội Pod | `shareProcessNamespace` | Sidecar nào nhìn thấy process của container khác? |
| Đặc quyền container | `privileged`, `allowPrivilegeEscalation` | Có tăng quyền hoặc bỏ nhiều sandbox checks không? |
| Linux identity | `runAsUser`, `runAsNonRoot`, `runAsGroup`, user namespace | UID/capabilities hiệu dụng so với host như thế nào? |
| Capabilities | `add`, `drop` | `SYS_PTRACE`, `NET_ADMIN`, `SYS_ADMIN`, `NET_RAW` có cần thật không? |
| Syscall, LSM | `seccompProfile`, AppArmor/SELinux | Profile có được runtime/node áp dụng không? |
| Host filesystem | `hostPath`, mount propagation, read-only flag | Có thể đọc/ghi host secrets, runtime socket hay `/proc` ngoài ý muốn? |
| Network exposure | `hostPort`, `hostNetwork`, Service/Ingress | Port/listener, loopback, đường đi egress và DNS có đúng mô hình? |
| Kubernetes identity | ServiceAccount, RoleBinding/ClusterRoleBinding, cloud identity | Có đường qua API hoặc cloud không liên quan namespace host? |
| Scheduling | `nodeSelector`, affinity, taints/tolerations | Agent ngoại lệ được phép chạy trên node nào? |

Một workload có cả `hostNetwork: false` và `hostPath` mount nhạy cảm vẫn có thể gây sự cố node. Vì vậy policy kiểm tra namespace host cần được liên kết với **baseline Pod security tổng thể**, không dừng ở ba cờ.

## 10. Chính sách ngoại lệ khi thực sự cần namespace host

Các trường hợp có thể hợp lý gồm agent theo dõi tiến trình của node, công cụ quan sát network trên host, một số plugin hạ tầng, tác vụ chẩn đoán được phê duyệt hoặc hệ thống tích hợp sâu với kernel. Tính “hạ tầng” **không mặc nhiên chứng minh** phải bật mọi cờ host; cần xác định chính xác namespace nào thiết yếu.

Ví dụ nếu một agent chỉ cần đọc metric từ Kubernetes API hoặc kubelet endpoint có authn/authz phù hợp, có thể không cần `hostPID`. Một ứng dụng cần công bố HTTP cho người dùng có thể dùng Service/Ingress và không cần `hostNetwork`. Ngược lại, công cụ thực sự cần quan sát packet trên interface node có thể cần quyền hạ tầng cụ thể mà Pod mạng thông thường không đáp ứng.

### 10.1. Hồ sơ ngoại lệ tối thiểu

```yaml
# Đây là mẫu hồ sơ quản trị ngoại lệ, KHÔNG phải manifest Kubernetes.
exception_id: EX-HOSTNS-EXAMPLE-01
workload: node-observer
namespace: platform-observability
owner: platform-observability-team
risk_approver: designated-security-owner
required_host_namespaces:
  hostPID: true
  hostIPC: false
  hostNetwork: false
business_justification: observe_node_process_metadata
alternatives_considered:
  - Kubernetes_metrics_or_kubelet_API
  - dedicated_node_observation_service
compensating_controls:
  - dedicated_service_account_and_minimal_RBAC
  - non_root_if_compatible
  - drop_unnecessary_capabilities
  - signed_image_and_digest_verification
  - approved_node_placement
  - runtime_and_audit_monitoring
verification:
  - authorized_process_visibility_test
  - rejected_unapproved_host_namespace_test
  - function_regression_test
expiry: REPLACE_WITH_APPROVED_DATE
review_trigger: workload_or_node_security_change
```

Hồ sơ cần có **quyết định chấp thuận** của người có thẩm quyền rủi ro, giới hạn phạm vi và thời hạn. Nếu policy engine yêu cầu exemption, cấu hình thực thi phải khớp chính xác các trường được duyệt; ví dụ exception chỉ cho `hostPID` không được vô tình cho `hostNetwork` và `hostIPC` hoặc cho mọi ServiceAccount trong namespace.

### 10.2. Cô lập workload ngoại lệ

Với agent có host access, cân nhắc node pool dành riêng cho hạ tầng nhạy cảm, taints/tolerations, node selectors, hạn quyền deploy, quyền registry cụ thể và kiểm toán runtime. Tuy nhiên, **gán nhãn node hoặc chọn riêng node không tự tạo một ranh giới bảo mật hoàn chỉnh**; muốn giảm nguy cơ lạm dụng node selectors hoặc tolerations phải kiểm soát ai có thể tạo/sửa Pod và admission policy nào được thực thi. Với node chứa workload rất nhạy cảm, cân nhắc không co-locate agent rủi ro cao nếu có phương án kiến trúc khác.

Một chính sách ngoại lệ hiệu quả cần thể hiện rõ cách **loại bỏ ngoại lệ** trong tương lai, chẳng hạn chuyển agent từ hostPID sang API metrics chính thức, hoặc bỏ hostNetwork sau khi có cơ chế networking thích hợp. Nếu quyền đặc biệt tồn tại lâu dài, cần review định kỳ và tái kiểm chứng khi runtime/node/agent thay đổi.

## 11. Kiểm chứng cấu hình: kiểm tra thông tin đã khai báo

### 11.1. Lệnh đọc cấu hình Kubernetes

Trong phạm vi được cấp quyền, dùng các lệnh chỉ đọc sau để tìm Pod chia sẻ namespace host:

```bash
# Quan sát ba trường host namespace của Pod trên toàn cluster
# Nếu không có quyền list toàn cluster, giới hạn bằng -n <namespace>.
kubectl get pods -A -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,NODE:.spec.nodeName,HOSTPID:.spec.hostPID,HOSTIPC:.spec.hostIPC,HOSTNET:.spec.hostNetwork'

# Xem manifest Pod cụ thể đã được API server lưu
kubectl -n app-isolated get pod <pod-name> -o yaml

# Xem securityContext và cấu hình triển khai của ứng dụng
kubectl -n app-isolated get deployment catalog-api -o yaml

# Xem nhãn PSA áp dụng cho namespace
kubectl get namespace app-isolated --show-labels

# Kiểm tra event nếu workload bị từ chối khi tạo Pod
kubectl -n app-isolated get events --sort-by=.lastTimestamp
```

Trong output của lệnh `custom-columns`, trường host namespace có thể hiển thị `<none>` khi manifest không khai báo; với ba trường trên, việc không khai báo thường tương ứng mặc định `false`. **Đừng nhìn một giá trị `<none>` rồi kết luận Pod an toàn hoàn toàn**; nó chỉ nói các trường đang xét không bật theo cấu hình được trả về. Các quyền khác, admission exemptions và đặc quyền runtime vẫn cần đánh giá.

Nếu phải đối chiếu **mong muốn và thực tế**, kiểm tra cả template của Deployment/DaemonSet và đối tượng Pod đang chạy. Việc sửa template không làm Pod cũ tự thay đổi ngay trong mọi trường hợp; các Pod thực tế có thể còn đang dùng cấu hình cũ cho đến khi được tái tạo/rollout.

### 11.2. Lệnh xem namespace mode của container Docker

Trong một môi trường Docker được cho phép quan sát:

```bash
# Xem PID/IPC/network mode mà daemon ghi nhận cho container
docker inspect --format '{{.HostConfig.PidMode}} {{.HostConfig.IpcMode}} {{.HostConfig.NetworkMode}}' <container-id>

# Xem user và quyền Linux khai báo của container
docker inspect --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} CapAdd={{.HostConfig.CapAdd}} CapDrop={{.HostConfig.CapDrop}}' <container-id>
```

Một số trường mode có thể rỗng khi dùng giá trị mặc định. Nếu thấy `host`, cần xác minh **trường nào** đang dùng mode host; `NetworkMode=host` không có nghĩa `PidMode=host`. Docker rootless/user namespace và các runtime khác có thể khiến quyền host hiệu dụng khác với suy đoán từ `Config.User` đơn lẻ.

### 11.3. Quan sát namespace của tiến trình ở Linux

Đường dẫn như `/proc/<pid>/ns/pid`, `/proc/<pid>/ns/net`, `/proc/<pid>/ns/ipc` là các liên kết đến namespace mà tiến trình thuộc về. Trên máy lab, người vận hành có thể đối chiếu namespace của tiến trình host và tiến trình container từ góc nhìn host bằng `readlink`; nếu hai đối tượng là cùng một namespace thì liên kết tương ứng thường có cùng namespace identifier.

```bash
# Chạy trên node LAB theo quyền được cho phép; ví dụ PID 1 là tiến trình trên host.
readlink /proc/1/ns/pid
readlink /proc/1/ns/net
readlink /proc/1/ns/ipc

# Thay <container-host-pid> bằng PID thật của container process trên host.
readlink /proc/<container-host-pid>/ns/pid
readlink /proc/<container-host-pid>/ns/net
readlink /proc/<container-host-pid>/ns/ipc
```

Thay placeholder bằng giá trị thực; không chạy nguyên xi. Cách đọc `/proc` và quyền tiếp cận phụ thuộc hệ điều hành, namespace/mount hiện tại và chính sách host. Trong môi trường Kubernetes được quản lý, người vận hành thường **không có quyền shell trực tiếp vào node**; khi đó cần kênh quan sát/telemetry chính thức thay vì tự tìm cách vượt kiểm soát truy cập.

## 12. Kiểm thử admission và runtime: chứng minh phòng vệ có hiệu lực

Một kiểm soát có thể đã được khai báo nhưng chưa được thực thi do namespace không gắn policy, admission bị cấu hình exemption, template mới chưa rollout hoặc hệ thống network/runtime không hỗ trợ. Vì vậy cần kiểm tra **ít nhất ba tầng**: manifest, quyết định admission và trạng thái hoạt động.

### 12.1. Negative test cho `hostPID` trong namespace Restricted

Trong **cluster thử nghiệm được ủy quyền** và namespace `app-isolated` đã bật PSA `restricted`, chuẩn bị Pod có **chỉ một vi phạm chủ đích** là `hostPID: true`. Những thiết lập hardening còn lại được khai báo để không nhầm lỗi khác với lỗi hostPID.

```yaml
# hostpid-negative-test.yaml — dùng riêng trong lab đã phê duyệt.
apiVersion: v1
kind: Pod
metadata:
  name: hostpid-negative-test
  namespace: app-isolated
spec:
  hostPID: true  # VI PHẠM CHỦ ĐÍCH để thử admission
  hostIPC: false
  hostNetwork: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/approved/test-image@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

Nếu admission bật đúng mức `restricted` và namespace không được exemption, **dự kiến** yêu cầu tạo Pod này bị từ chối vì Host Namespaces. Để thử không tạo workload thật, có thể dùng:

```bash
# File YAML do người học lưu trong môi trường lab, digest đã thay hợp lệ.
kubectl apply --dry-run=server -f hostpid-negative-test.yaml
```

`--dry-run=server` đi qua xử lý phía API server trong phạm vi được hỗ trợ mà không lưu Pod; các admission webhook tùy cấu hình `sideEffects` có thể hành xử khác khi dry-run, nên **không đủ để chứng minh tất cả runtime policy**. Ghi lại quyết định và **lý do từ chối liên quan đến hostPID**. Nếu Pod bị từ chối vì image digest placeholder, image policy khác hoặc quyền người dùng không đủ, đó **không phải** bằng chứng Host Namespace restriction hoạt động. Nếu server dry-run pass bất ngờ, xác minh PSA labels, exemptions, version, policy engine và quyền kiểm thử trước khi tiến hành bước tiếp theo.

**Không áp dụng Pod này lên production để thử**. Với negative test của `hostIPC` hoặc `hostNetwork`, tạo manifest lab riêng tương tự và chỉ thay một cờ thành `true`, giữ các điều kiện khác tương đương. Làm vậy giúp truy ra chính xác lý do admission từ chối.

### 12.2. Positive test và regression test

Positive test dùng chính Pod/Deployment ứng dụng hoặc một test workload **được phê duyệt** với ba cờ host là `false`, UID không đặc quyền, seccomp/capabilities phù hợp. Kết quả cần chứng minh:

1. Pod compliant được admission chấp nhận, schedule và khởi động ở node đã định.
2. API vẫn phục vụ chức năng nghiệp vụ và liveness/readiness probe nếu ứng dụng sử dụng.
3. DNS, service-to-service traffic, file tạm và các luồng cần thiết vẫn hoạt động.
4. Không thấy Pod có host namespace enabled ngoài danh sách ngoại lệ có owner và thời hạn.

Một số ứng dụng chuyển từ `hostNetwork` sang Pod network sẽ cần điều chỉnh địa chỉ endpoint hoặc service discovery; chuyển từ `hostPID` sang namespace riêng có thể khiến công cụ quan sát node không còn thấy host processes. Những thay đổi chức năng như vậy phải được thiết kế lại, không tự động bật lại mọi quyền host chỉ để test xanh.

### 12.3. Ma trận kiểm thử hoàn chỉnh

| Yêu cầu / ID | Phép thử hợp lệ | Phép thử bị cấm | Bằng chứng kỳ vọng |
| --- | --- | --- | --- |
| `SEC-HOSTNS-01`: không host PID | Pod ứng dụng non-hostPID chạy và đáp ứng health check | Pod `hostPID: true` bị admission từ chối | PSA/admission decision, namespace label, PodSpec |
| `SEC-HOSTNS-02`: không host IPC | Container dùng IPC object thuộc không gian riêng theo thiết kế | Pod `hostIPC: true` bị admission từ chối | Admission event và policy version |
| `SEC-HOSTNS-03`: không host network | Pod network bình thường truy cập service được phép | Pod `hostNetwork: true` bị admission từ chối | Admission event, Pod/network metadata |
| `SEC-CAP-01`: hạn quyền process | Workload khởi động với non-root, capabilities tối thiểu | Cấu hình `privileged` hoặc capability trái policy bị từ chối | Pod securityContext và test admission/runtime |
| `SEC-NET-01`: egress theo nhu cầu | Pod truy cập đúng database/DNS | Kết nối đến đích ngoài allowlist bị từ chối | Kết quả flow test, CNI telemetry, policy version |
| `SEC-EX-01`: ngoại lệ có scope | Agent hợp lệ được cấp đúng quyền đã duyệt | Ứng dụng thường hoặc agent ngoài scope không tạo được host namespace Pod | Exception record, policy result, audit actor |
| `SEC-OBS-01`: phát hiện cấu hình vượt quyền | Scan inventory phát hiện đúng Pod ngoại lệ | Pod ngoài danh sách exception tạo ra cảnh báo có owner | Audit event, alert, kết quả xử lý thử nghiệm |

**Chú ý tới kiểm soát ngoại lệ:** Nếu một namespace được exemption toàn bộ khỏi PSA, negative test trong namespace khác có thể pass nhưng không chứng minh mọi workload đều được bảo vệ. Cần kiểm tra đường triển khai và exemption thực tế của namespace chứa workload nhạy cảm.

## 13. Phát hiện cấu hình host namespace trái chính sách

Hệ thống giám sát nên quan sát cả **thay đổi cấu hình** và **hành vi thực tế**. Một số tín hiệu có giá trị:

| Nguồn tín hiệu | Nội dung đáng theo dõi | Ý nghĩa khi điều tra |
| --- | --- | --- |
| Kubernetes audit | `create/update/patch` Pod, DaemonSet, Deployment liên quan host namespace | Ai sửa, sửa khi nào, request nào được chấp nhận/từ chối |
| Inventory và GitOps drift | Pod hiện chạy bật `hostPID/hostIPC/hostNetwork`, khác policy hoặc Git | Phát hiện quyền host được bật mà không qua release/exception |
| Admission logs | Request Pod vi phạm host namespaces/PSS | Đánh giá enforcement, số lần thử vượt policy và lỗi cấu hình |
| Runtime process telemetry | Process không mong đợi, signal/ptrace ngoài baseline, tiến trình chạy trên node | Có khả năng kiểm tra tác động process nếu hostPID/capabilities đủ |
| Runtime network/host telemetry | Listener mới trên node, kết nối đến node-loopback admin service, route/firewall change | Rủi ro từ hostNetwork, phạm vi nguồn đích và quyền thao tác |
| Host IPC monitoring | Biến động bất thường của System V IPC object hoặc lỗi dịch vụ phụ thuộc | Dấu hiệu cần kiểm tra nếu hostIPC được cho phép |
| CI/registry | Image digest thay bất ngờ, push bởi danh tính không hợp lệ | Xác định khả năng mã không tin cậy được đưa vào agent quyền host |

Một alert phù hợp có thể mang các trường: **cluster, namespace, Pod UID, workload owner, node, host namespace flags, ServiceAccount, image digest, người thực hiện thao tác, policy/exception ID và timestamp**. Liên kết các trường này giúp SecOps phân biệt deploy hợp lệ của agent hạ tầng với cấu hình bất thường của ứng dụng nghiệp vụ.

### 13.1. Kiểm tra cảnh báo mà không gây ảnh hưởng production

Trong staging, tạo một **yêu cầu thử không tạo Pod thật** (`server dry-run`) với `hostPID: true`, và xác minh hệ thống ghi nhận **admission deny**. Nếu pipeline cảnh báo chỉ đọc audit Pod đã tạo, có thể dùng **bản ghi audit giả lập trong môi trường test** hoặc test hook của chính hệ thống thay vì triển khai Pod nguy hiểm vào production. Đo thời gian từ sự kiện test đến alert, xác định người trực nhận được cảnh báo và nơi lưu bằng chứng.

Không đánh đồng một cảnh báo “process PID tăng” với hành vi leo thang đặc quyền. Cần có baseline theo workload và bổ sung context về namespace/capabilities để giảm false positive.

## 14. Ứng phó khi phát hiện một Pod chia sẻ namespace host ngoài dự kiến

Giả sử SecOps phát hiện Pod `catalog-api` trong namespace ứng dụng bật `hostPID: true` hoặc `hostNetwork: true`, mặc dù kiến trúc không yêu cầu. Cần phân biệt **sai cấu hình chưa có dấu hiệu bị khai thác** với **nghi ngờ xâm nhập thực tế**; mỗi trạng thái có mức khẩn cấp và bảo toàn bằng chứng khác nhau.

| Giai đoạn | Việc cần làm | Mục tiêu và bằng chứng |
| --- | --- | --- |
| **Xác nhận** | Đọc PodSpec thực tế, namespace labels, image digest, owner, lịch sử deploy, exception nếu có | Biết cờ nào bật, ai/điều gì đã tạo Pod, mức quyền và node liên quan |
| **Đánh giá tác động** | Xem UID/capabilities, `privileged`, mounts/socket, token RBAC, dịch vụ node-local và IPC object phù hợp | Xác định đường nào khả thi; không phóng đại thành host compromise nếu chưa có chứng cứ |
| **Giới hạn ảnh hưởng** | Tùy mức độ, chặn deployment bất thường, thu hồi quyền CI/registry/K8s bị lạm dụng, cô lập workload/node qua quy trình phê duyệt | Ngăn sự cố lan rộng trong khi giữ luồng nghiệp vụ quan trọng |
| **Bảo toàn chứng cứ** | Thu audit log, event, manifest, runtime telemetry, network flow, image/provenance và timestamp; cân nhắc dữ liệu volatile | Có dữ kiện phục vụ điều tra nếu Pod/Node được thay thế |
| **Khôi phục** | Sửa manifest/PSA/exception, deploy lại image được xác minh, khôi phục luồng qua Pod network nếu thích hợp | Loại quyền host không cần và bảo đảm chức năng hợp lệ |
| **Kiểm chứng lại** | Chạy positive/negative admission tests và thử chức năng; kiểm tra không còn Pod vi phạm | Không đóng sự cố khi chưa chứng minh kiểm soát thực thi |
| **Rút kinh nghiệm** | Xem lại quyền deploy, agent trust, policy coverage, alert routing và tài liệu threat model | Ngăn cấu hình vượt quyền xuất hiện lần nữa |

Nếu nghi ngờ một node đã bị chiếm, **chỉ xóa Pod không đủ** để kết luận host an toàn; cần đánh giá node, credential và workload cùng node theo playbook. Ngược lại, nếu chỉ là manifest lỗi trong lab, phản ứng nên theo phạm vi rủi ro thực tế. Việc thu thập volatile evidence phải được cân bằng với nhu cầu cô lập khi có dấu hiệu exfiltration/gián đoạn đang diễn ra.

## 15. Bài thực hành: phân tích một DaemonSet thu thập metric

### 15.1. Đề bài

Một nhóm platform đưa một DaemonSet tên `node-metrics` vào cluster sản xuất. Manifest dùng image của registry nội bộ, nhưng pipeline phát hành chưa có chính sách xác minh image tại admission. Các cấu hình đáng chú ý:

```yaml
# Trích đoạn giả định để PHÂN TÍCH, không phải manifest hoàn chỉnh.
spec:
  template:
    spec:
      hostPID: true
      hostIPC: true
      hostNetwork: true
      containers:
        - name: node-metrics
          image: registry.example.com/platform/node-metrics:latest
          securityContext:
            privileged: true
```

Nhóm giải thích rằng agent “cần metric node” nhưng chưa chỉ rõ từng loại metric và quyền cần thiết. Agent chạy trên các node có cả ứng dụng công khai và dịch vụ lưu trữ dữ liệu nhạy cảm. Hệ thống ghi log triển khai, nhưng chưa có kiểm thử admission cho policy Pod Security Standards hoặc audit khả năng agent kết nối đến dịch vụ loopback của node.

### 15.2. Nhiệm vụ người học

1. Phân biệt **rủi ro trực tiếp** từ ba namespace host với rủi ro đến từ `privileged`, mutable image tag, quyền tạo DaemonSet và việc dùng chung node.
2. Viết ba threat scenarios riêng cho PID, IPC và network, mỗi scenario ghi **actor, foothold, điều kiện cần, tài sản, tác động**. Không suy luận rằng kẻ tấn công đã chiếm host nếu chỉ biết PodSpec.
3. Phỏng vấn owner để xác minh metric nào đòi hỏi `hostPID`, IPC object nào cần chia sẻ và hoạt động mạng nào phải dùng network namespace host. Đề xuất cách thay thế cho quyền không cần thiết.
4. Viết một manifest **định hướng hardening** với chỉ những trường host thực sự có lý do; non-root/capabilities/seccomp/LSM theo khả năng agent. Nếu chưa có bằng chứng nhu cầu, đặt host flags `false`.
5. Soạn exception record cho phần quyền còn bắt buộc: namespace, ServiceAccount, node placement, image provenance, owner, expiry và kế hoạch giảm quyền.
6. Thiết kế ít nhất **ba negative tests** cho từng cờ host, **một positive test** xác nhận agent vẫn thu metric và **một test** kiểm tra alert/audit về thay đổi PodSpec.
7. Lập phương án khôi phục nếu agent bị thay image ngoài release hoặc bị nghi khai thác; nêu cách thu thập bằng chứng và phạm vi node cần kiểm tra.

### 15.3. Ví dụ phân tích kỳ vọng

| Phát hiện | Điều chưa được chứng minh | Yêu cầu kiểm soát | Kiểm chứng phù hợp |
| --- | --- | --- | --- |
| `hostPID: true` | Agent có cần quan sát mọi process node không? | Chỉ cho phép nếu chức năng metric có bằng chứng nhu cầu | So sánh metric khi không có hostPID; admission test cho Pod khác |
| `hostIPC: true` | Agent có đọc System V IPC của node không? | Cấm mặc định; tránh tạo IPC exposure không cần | Chạy agent không hostIPC và đánh giá kết quả metric |
| `hostNetwork: true` | Có cần host interface/loopback, hay API/proxy đủ dùng? | Cấm mặc định, giới hạn capability/egress cho ngoại lệ | Test traffic và endpoint cho phép; kiểm tra CNI/host firewall |
| `privileged: true` | Quyền nào cụ thể là thiết yếu? | Thay bằng quyền/capability tối thiểu có lý do hoặc thiết kế lại agent | Regression test và policy test với quyền thấp hơn |
| Image tag `latest` | Artifact được kiểm soát và xác minh nguồn gốc chưa? | Pin image digest và xác minh trust policy | Thử chấp nhận image hợp lệ, từ chối image không tin cậy |
| Agent co-located với dữ liệu nhạy cảm | Có thể gây tác động sang workload/node khác không? | Phân tách vị trí triển khai theo rủi ro và kiểm soát scheduler | Review node scheduling, RBAC và policy exceptions |

**Sản phẩm cần nộp:** sơ đồ trust boundaries, ba threat scenarios, bảng quyền Linux/host namespace có lý do, manifest đề xuất, exception record, bảng positive/negative tests có expected result và nguồn evidence, checklist giảm rủi ro node. Đánh dấu `Chưa xác minh` cho mọi giả định chưa có test; không tự điền `PASS`.

### 15.4. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Phân tích chính xác | Tách được tác động PID/IPC/network và điều kiện quyền cần thiết |
| Thiết kế quyền | Mỗi host flag `true` có justification cụ thể hoặc được loại bỏ |
| Phòng vệ nhiều lớp | Có admission, quyền process, image trust, network/node protection và runtime monitoring |
| Kiểm chứng hai chiều | Workload hợp lệ chạy; hành vi bị cấm được từ chối ở đúng môi trường/policy |
| Bằng chứng | Có PodSpec, policy version, kết quả test, log/audit, owner và giới hạn |
| Vận hành | Có owner ngoại lệ, hạn review, phương án khôi phục và giảm quyền lâu dài |

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao chưa đúng | Cách kiểm chứng hoặc sửa |
| --- | --- | --- |
| “Container chạy riêng nên luôn cách ly hoàn toàn.” | Container thường dùng chung kernel và có thể được cấu hình dùng host namespace | Kiểm tra PID/IPC/network namespace, quyền Linux, host mounts và runtime |
| “`hostPID` đồng nghĩa root trên host.” | Chia sẻ góc nhìn PID không cấp UID/capabilities hay vượt qua mọi quyền ptrace/LSM | Xem UID, capabilities, user namespace, `procfs` permission và policy node |
| “`hostIPC` luôn đọc được mọi `/dev/shm`.” | IPC namespace và mount namespace không phải một; object permission vẫn được kiểm tra | Phân biệt System V IPC/POSIX queues với file/volume shared memory được mount |
| “`hostNetwork` tự cho phép sửa firewall của node.” | Thao tác thay network settings thường cần capability/quyền tương ứng | Kiểm tra `CAP_NET_ADMIN`, seccomp, LSM và chế độ runtime |
| “NetworkPolicy chắc chắn bảo vệ mọi hostNetwork Pod.” | Một số CNI cần cơ chế riêng cho host traffic, hoặc không enforce cùng cách như Pod network | Kiểm tra implementation CNI, host firewall và test luồng thực tế |
| “`shareProcessNamespace: true` là hostPID.” | Nó chia sẻ PID **giữa các container trong cùng Pod**, không mặc định thấy host process | Kiểm tra `hostPID` riêng và PID namespace identifiers |
| “Không bật host namespace thì không thể ảnh hưởng node.” | HostPath, runtime socket, privileged, kernel bug hoặc danh tính quá quyền vẫn có thể tạo đường tác động node | Review toàn bộ PodSpec, host mounts, RBAC/cloud IAM, node patches |
| “Image được scan và ký là đủ để cho agent chạy privileged.” | Scan/signature không xác minh tính cần thiết của host permissions và không bảo đảm mã tuyệt đối an toàn | Kết hợp image provenance với admission, least privilege, runtime telemetry |
| “Policy YAML đã tồn tại nghĩa là Pod bị chặn.” | Policy có thể không áp đúng namespace hoặc có exemption; controller/runtime có thể khác dự kiến | Positive/negative admission tests, audit, inventory Pod đang chạy |
| “Chỉ cần tắt `hostNetwork` là ứng dụng chắc chắn vẫn hoạt động.” | Ứng dụng có thể đang phụ thuộc loopback/port/interface node | Thiết kế Service/Ingress hoặc API thay thế, chạy regression test trước rollout |
| “Xóa Pod sai cấu hình là xử lý xong.” | Nếu image/token/node đã bị ảnh hưởng, rủi ro có thể tồn tại sau restart | Giữ bằng chứng, đánh giá phạm vi, thu hồi credential và xác minh lại node |

## 17. Checklist triển khai và rà soát định kỳ

- [ ] Đã liệt kê các workload có `hostPID`, `hostIPC`, `hostNetwork` trên **Pod thực tế**, không chỉ manifest trong Git.
- [ ] Mỗi cờ `true` có use case được chứng minh, owner, phạm vi, phê duyệt và lịch rà soát.
- [ ] Pod nghiệp vụ thông thường tắt ba cờ host hoặc dùng mặc định `false`.
- [ ] Đã phân biệt chia sẻ network namespace **trong Pod** với **hostNetwork** và `shareProcessNamespace` với **hostPID**.
- [ ] Đã review riêng `privileged`, capabilities, `runAsUser`, seccomp/LSM, `allowPrivilegeEscalation`, hostPath và runtime socket mounts.
- [ ] Đã kiểm tra service account/RBAC/cloud IAM và registry/deploy credentials, vì các quyền này có thể mở rộng hậu quả của foothold.
- [ ] Có PSA Baseline/Restricted hoặc admission policy tương ứng áp đúng namespace và có bằng chứng negative test.
- [ ] Danh sách exemptions được kiểm toán; ngoại lệ chỉ cho phép quyền đã duyệt và có thời hạn.
- [ ] Đã kiểm chứng các luồng Pod network và hostNetwork trên **CNI thực tế**, gồm node-loopback và host firewall khi có liên quan.
- [ ] Workload sau hardening vẫn chạy đúng chức năng, service discovery, health check và các dependency.
- [ ] Có audit/event/runtime telemetry để phát hiện host namespace mới được bật, quyền Linux tăng hoặc hành vi node bất thường.
- [ ] Playbook ứng phó xác định cách cô lập, thu thập bằng chứng, đánh giá node, thu hồi credential và redeploy đáng tin.
- [ ] Threat model được cập nhật khi image, kernel, runtime, PodSpec, CNI, quyền node hoặc cơ chế admission thay đổi.

## Kết luận

**Dùng chung namespace với host thu hẹp ranh giới cách ly giữa container và node**. `hostPID` mở rộng góc nhìn tiến trình; `hostIPC` đưa workload vào cùng không gian các IPC object của node; `hostNetwork` cho tiến trình sử dụng network stack và loopback của node. Mức độ nguy hiểm thực tế còn phụ thuộc vào **UID, capabilities, seccomp, LSM, mount, IAM, những tài sản có mặt trên node và các kiểm soát được thực thi**. Không nên đánh đồng khả năng quan sát với toàn quyền điều khiển host, nhưng cũng không xem namespace sharing là một lựa chọn vận hành vô hại.

Trong `DEVSECOPS_CONTAINER_SECURITY`, cách tiếp cận phù hợp là **mặc định không chia sẻ namespace host**, cấp ngoại lệ tối thiểu khi có nhu cầu đã được chứng minh, bảo vệ image và danh tính, thực thi chính sách Pod/Kubernetes, kiểm thử admission và runtime thật, rồi duy trì giám sát và phương án ứng phó. Chỉ khi có đủ **lý do kỹ thuật, quyền giới hạn và bằng chứng kiểm chứng**, một workload cần host access mới có thể được quản trị rủi ro một cách có trách nhiệm.

# Rủi ro của chế độ `privileged` trong bảo mật container

## Mục tiêu học tập và bối cảnh

Trong chương **Đặc quyền Linux** của module `DEVSECOPS_CONTAINER_SECURITY`, bài học này giải thích vì sao khởi chạy container ở **chế độ đặc quyền cao** (*privileged mode*) là một quyết định bảo mật quan trọng. Đây là trường hợp điển hình của việc **một lựa chọn cấu hình ở runtime có thể làm suy yếu nhiều rào chắn cách ly**, kể cả khi image đã được quét lỗ hổng, có SBOM và được phân phối qua registry được bảo vệ.

Module hướng tới bảo mật container xuyên suốt từ **thiết kế image → build → quét lỗ hổng/SBOM → registry → triển khai Pod/Kubernetes → giới hạn đặc quyền Linux và secrets → giám sát runtime → ứng phó sự cố**. Bài học tập trung đánh giá `--privileged` của Docker và `securityContext.privileged` trong Kubernetes theo tư duy phòng thủ nhiều lớp và đặc quyền tối thiểu.

Sau bài học, người học có thể:

1. Giải thích chế độ `privileged` mở rộng những năng lực gì đối với một container, phân biệt với việc chạy bằng UID 0 (`root`) và với từng Linux capability riêng lẻ.
2. Phân tích các tác động lên **devices, capabilities, seccomp, AppArmor/SELinux, namespace và bề mặt kernel** mà không mặc định mọi cấu hình có hành vi giống nhau.
3. Nhận diện chuỗi rủi ro từ một foothold trong container tới node hoặc workload khác và các điều kiện cụ thể để chuỗi đó xảy ra.
4. Từ yêu cầu thực tế của ứng dụng/agent, đề xuất thay thế `privileged` bằng quyền tối thiểu, policy và kiến trúc phù hợp.
5. Đọc cấu hình Docker/Kubernetes, triển khai Pod theo baseline an toàn, kiểm thử từ chối Pod privileged bằng admission và ghi nhận bằng chứng.
6. Xây dựng nguyên tắc ngoại lệ, giám sát và ứng phó khi phát hiện privileged workload ngoài dự kiến.

> **Nguyên tắc xuyên suốt:** `privileged` làm tăng đáng kể mức tin cậy mà node đặt vào container. Không nên cấp chế độ này để xử lý nhanh lỗi `permission denied` trước khi xác định chính xác tài nguyên, syscall, capability hoặc cơ chế truy cập mà ứng dụng cần.

## 1. Hiểu đúng “privileged” là gì

### 1.1. Container bình thường dựa vào nhiều rào chắn

Container Linux thường chia sẻ **kernel** với host, nhưng được runtime thiết lập những giới hạn như namespace riêng, khả năng truy cập thiết bị hạn chế, tập Linux capabilities có giới hạn, seccomp profile, chính sách LSM, filesystem mounts, UID/GID và cgroups. Các rào chắn này có tác dụng **khác nhau**: namespace giới hạn góc nhìn, quyền file quyết định hành động trên tài nguyên, capability kiểm soát nhiều đặc quyền kernel, seccomp lọc syscall, LSM áp thêm quyết định truy cập và cgroups quản lý sử dụng tài nguyên.

Chế độ `privileged` là một yêu cầu gửi tới container runtime để **mở rộng đáng kể quyền** của tiến trình bên trong container. Trên các runtime phổ biến, nó thường có các tác động sau:

- Cấp gần như/toàn bộ tập **Linux capabilities** mà môi trường runtime có thể cấp, thay vì danh sách mặc định đã hạn chế.
- Mở rộng quyền tiếp cận **thiết bị của host** (chẳng hạn các device node trong `/dev`) và nới lỏng cơ chế giới hạn truy cập thiết bị.
- Vô hiệu hóa hoặc bỏ qua đáng kể một số hạn chế **seccomp** và **Linux Security Modules** (đặc biệt các profile AppArmor/SELinux thông thường), tùy runtime và host.
- Khi kết hợp với mount nhạy cảm hoặc namespace host, tạo đường tác động rất rộng lên hệ điều hành node.

**Hành vi chính xác phụ thuộc Docker/containerd/CRI-O, OCI runtime, kernel, user namespace, rootless mode và chính sách nền tảng.** Vì vậy cần đọc cấu hình hiệu dụng và tài liệu của runtime triển khai, thay vì suy ra mọi thứ từ một flag.

### 1.2. Docker và Kubernetes biểu đạt chế độ này ra sao?

**Docker CLI** có tùy chọn:

```bash
# CHỈ LÀ VÍ DỤ NHẬN DIỆN CẤU HÌNH NGUY HIỂM.
# Không thực thi trong môi trường sản xuất.
docker run --privileged example.com/team/diagnostic:demo
```

**Kubernetes Pod** đặt flag bên trong `securityContext` của **từng container**, bao gồm cả init container nếu có:

```yaml
# Trích đoạn minh họa cấu hình KHÔNG an toàn; KHÔNG triển khai.
spec:
  containers:
    - name: diagnostic
      image: registry.example.com/team/diagnostic:demo
      securityContext:
        privileged: true
```

Trong Kubernetes, `privileged` là thuộc tính của **container**, không phải một thuộc tính `spec.privileged` ở cấp Pod. Một Pod có thể gồm container privileged và container thường; tuy nhiên nhiều tài nguyên và ranh giới đã được các container cùng Pod chia sẻ, nên việc chỉ có một container đặc quyền cao vẫn có thể ảnh hưởng toàn Pod và node.

Khi review, phải kiểm tra cả `spec.containers[]`, `spec.initContainers[]` và các container được bổ sung qua cơ chế nền tảng (nếu có). Một init container privileged có thể chạy rồi kết thúc trước khi Pod được quan sát, nhưng quyền và những thay đổi nó đã thực hiện vẫn cần được đánh giá.

### 1.3. Sơ đồ phòng thủ bị thu hẹp

```mermaid
flowchart LR
    A[Actor có foothold trong process] --> B[Container runtime]
    B --> C[Capabilities]
    B --> D[Device access]
    B --> E[Seccomp / AppArmor / SELinux]
    B --> F[Namespaces & mounts]
    C --> G[Kernel / tài nguyên host]
    D --> G
    E --> G
    F --> G
    G --> H[Dữ liệu, dịch vụ hoặc workload trên node]
```

Ở container thường, nhiều cạnh của sơ đồ bị chặn hoặc hạn chế bởi cấu hình runtime. Với `privileged`, một số rào chắn có thể bị nới lỏng mạnh. **Không có nghĩa mọi tác động tới host đều tự động xảy ra:** actor còn cần thao tác, tài nguyên phải reachable, hệ thống có thể có các lớp bảo vệ khác và phạm vi quyền của daemon/rootless environment vẫn giới hạn kết quả.

## 2. Phân biệt `root`, Linux capabilities và `privileged`

Ba khái niệm này liên quan nhưng **không đồng nhất**.

| Khái niệm | Ý nghĩa | Điều không được suy diễn |
| --- | --- | --- |
| **UID 0/root trong container** | Tiến trình có UID 0 trong namespace người dùng tương ứng; được xét quyền theo UID/capabilities và security policy | Không tự có toàn bộ quyền host; container root thông thường vẫn có thể bị hạn caps, seccomp, devices và LSM |
| **Linux capabilities** | Các nhóm quyền đặc biệt như `CAP_NET_BIND_SERVICE`, `CAP_NET_ADMIN`, `CAP_SYS_ADMIN` | Có một capability không đồng nghĩa sở hữu tất cả capability hoặc toàn bộ host filesystem |
| **`privileged: true`/`--privileged`** | Runtime cấp chế độ rộng, thường mở nhiều caps/devices và giảm các hạn chế sandbox | Không tự bật `hostPID`, `hostNetwork`, `hostIPC`; không tự bảo đảm có quyền vượt mọi chính sách host/runtime |
| **`hostPID`, `hostNetwork`, `hostIPC`** | Pod/container dùng một hoặc vài namespace của host | Chia sẻ một namespace không tự cấp toàn bộ capabilities hoặc root host |
| **`hostPath` hoặc bind mount** | Mount đường dẫn của host vào container | Có thể nguy hiểm ngay khi `privileged: false`; không cần host namespace để lộ file host |
| **Runtime socket mount** | Cho phép process gọi API quản lý container nếu quyền truy cập socket phù hợp | Là đường nguy hiểm riêng; không cần `privileged` để gây hậu quả lớn nếu API socket toàn quyền |

### 2.1. Ví dụ: UID 0 vẫn có thể bị hạn quyền

Một container chạy bằng `root` nhưng **không** privileged có thể bị hạn bởi `--cap-drop=ALL`, chính sách thiết bị, seccomp và AppArmor/SELinux. Ngược lại, `privileged` có thể mở nhiều quyền cho tiến trình ngay cả khi khai báo user không phải 0; hành vi hiệu dụng cụ thể phải được kiểm tra theo runtime và quyền của tiến trình. Vì vậy, **không dùng `runAsNonRoot: true` làm lý do chấp nhận `privileged: true`**.

Trong Kubernetes, `allowPrivilegeEscalation: false` thường dùng để ngăn tiến trình tăng đặc quyền qua cơ chế `no_new_privs`. Tuy nhiên, với container privileged hoặc có `CAP_SYS_ADMIN`, cơ chế này không bảo đảm giới hạn như ở container thường. Không nên kỳ vọng `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]` hoặc khai báo seccomp khác sẽ **vô hiệu hóa đầy đủ** đặc quyền mà runtime cấp khi `privileged` được bật. Cách kiểm soát chính là **không bật `privileged`** nếu không thực sự bắt buộc.

### 2.2. Những capability thường bị cấp quá rộng

| Capability | Năng lực đại diện (không phải danh sách đầy đủ) | Vì sao cần giới hạn |
| --- | --- | --- |
| `CAP_SYS_ADMIN` | Nhiều thao tác quản trị kernel và namespace/mount theo các điều kiện liên quan | Phạm vi rất rộng; thường được xem là capability cần tránh cho app thông thường |
| `CAP_NET_ADMIN` | Một số thao tác thay đổi cấu hình mạng, interface, route/firewall theo namespace | Nếu đi cùng host network namespace, hậu quả có thể ảnh hưởng network stack node |
| `CAP_SYS_PTRACE` | Một số thao tác ptrace/quan sát process theo kiểm tra của kernel | Khi cùng PID namespace và có quyền khác, nguy cơ với process host tăng |
| `CAP_SYS_MODULE` | Một số thao tác nạp/tháo module kernel theo chính sách host | Tác động trực tiếp bề mặt kernel nếu kernel cho phép |
| `CAP_MKNOD` | Tạo device special files theo điều kiện cho phép | Có thể mở đường thao tác thiết bị nếu các kiểm soát khác cũng lỏng |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số kiểm tra quyền truy cập file truyền thống | Gia tăng rủi ro khi container thấy host filesystem qua mount |
| `CAP_NET_RAW` | Raw/packet sockets trong điều kiện cho phép | Phần lớn web API không cần quyền này |
| `CAP_NET_BIND_SERVICE` | Bind các cổng mạng thấp hơn ngưỡng được kernel cấu hình | Nếu thực sự cần, chỉ thêm capability cụ thể thay vì privileged |

Một số khả năng được kiểm soát thêm bằng seccomp, LSM, namespace hoặc cài đặt kernel. **Capability không thay thế điều kiện tài nguyên phải tồn tại và tiến trình phải có khả năng tiếp cận tài nguyên đó.** Đây là lý do chỉ nhìn một flag hoặc danh sách capabilities chưa đủ cho kết luận cuối cùng.

## 3. Các rủi ro trực tiếp của privileged mode

### 3.1. Mở rộng bề mặt kernel và đường tác động lên node

Kernel là thành phần dùng chung của nhiều container trên node. Khi một tiến trình có thêm capabilities và quyền thiết bị, nó có thể gọi nhiều thao tác kernel hơn, kể cả thao tác ứng dụng bình thường không cần. Nếu có lỗi kernel/runtime/driver, phần quyền này có thể làm tăng khả năng khai thác hoặc mức hậu quả. Nhưng **không được coi bật privileged đồng nghĩa một lỗ hổng kernel chắc chắn tồn tại**; cần xem phiên bản host, cấu hình, khả năng tiếp cận syscall/device và thông tin lỗ hổng cụ thể.

Nới lỏng seccomp có thể khiến nhiều syscall không cần thiết trở nên khả dụng. Cần hiểu `seccompProfile: RuntimeDefault` chỉ có ý nghĩa khi runtime thật sự áp dụng profile; ở chế độ privileged, đừng suy từ manifest có trường seccomp rằng lọc syscall vẫn hoạt động như container thường.

### 3.2. Quyền truy cập thiết bị host

Các thiết bị trong `/dev` đại diện cho giao diện driver và tài nguyên kernel/host. Khi runtime mở rộng device access, container có thể tương tác với một tập thiết bị lớn hơn. Mức độ nguy hiểm tùy thiết bị và quyền truy cập tương ứng: một thiết bị phục vụ metric có rủi ro khác với thiết bị lưu trữ hoặc interface quản trị phần cứng.

Hệ quả phòng thủ là phải phân biệt **“agent cần một thiết bị cụ thể”** và **“agent cần tất cả thiết bị”**. Nếu workload chỉ cần một GPU, serial device hoặc một device plugin được kiểm soát, nên dùng cơ chế cấp thiết bị có phạm vi hẹp phù hợp platform (ví dụ Docker `--device` hoặc Kubernetes device plugin/resource request khi được hỗ trợ), kết hợp kiểm soát device permission. Không tự coi cấp một device là tuyệt đối an toàn: driver và quyền đối với device đó vẫn cần được threat-modeling.

### 3.3. Suy yếu seccomp và chính sách LSM

**Seccomp** thường giảm tập syscall có thể gọi. **AppArmor/SELinux** có thể hạn chế truy cập file, socket, thao tác tiến trình và đối tượng theo profile/policy. Khi privileged mode làm các lớp này bị bỏ qua hoặc nới lỏng, một actor đã chiếm được process có thể tiếp cận nhiều hành vi vốn bị chặn.

Điều này tạo ra hai vấn đề khác nhau:

- **Prevention giảm:** một thao tác nhạy cảm có thể không còn bị sandbox từ chối theo baseline.
- **Verification dễ sai:** công cụ chỉ đọc manifest thấy `seccompProfile` hoặc AppArmor annotation nhưng runtime đang bỏ qua profile vì privileged. Cần đối chiếu bằng chứng từ runtime/node và chính sách admission.

Với môi trường có SELinux hoặc AppArmor, không kết luận máy chủ hoàn toàn “không còn LSM” chỉ vì một container privileged. Chế độ privileged có thể điều chỉnh profile/label gắn với container; những chính sách host khác và mức độ thực thi của LSM vẫn phụ thuộc cấu hình host.

### 3.4. Hệ thống file và secrets của node

Privileged **không tự mount tất cả file host vào container theo cùng cách ở mọi runtime**. Nhưng khi kết hợp quyền mount/capabilities với `hostPath`, bind mount, mount propagation hoặc thiết bị host có quyền nhạy cảm, phạm vi dữ liệu có thể đọc/ghi tăng rất mạnh. Việc lộ credential của node, cấu hình dịch vụ hoặc runtime socket có thể mở một chuỗi vượt ngoài Pod.

Một kịch bản cần được phân rã rõ: container có mount nào, chỉ đọc hay ghi; UID/capabilities hiệu dụng là gì; LSM có còn enforce; tài sản nào nằm ở đường dẫn đó; và liệu actor đã có foothold hay chỉ có khả năng triển khai manifest. Không mặc định mọi Secret Kubernetes đều tồn tại sẵn trên filesystem host dưới dạng mà container có thể đọc.

### 3.5. Tác động tới các workload cùng node

Một node có thể chạy nhiều Pod thuộc các team khác nhau. Nếu một privileged workload bị xâm nhập và actor giành được khả năng tác động node hoặc runtime, hậu quả không còn giới hạn ở dữ liệu của workload đó: có thể ảnh hưởng **tính sẵn sàng, toàn vẹn hoặc bí mật** của những workload và dịch vụ khác trên node tùy quyền thực tế.

Vì vậy, cần đặt câu hỏi **blast radius**: privileged agent chạy cùng workload chứa dữ liệu gì? Trên một node hay toàn cluster dưới dạng DaemonSet? Có quyền truy cập control plane hoặc cloud IAM nào khác? Policy scheduler và node pool có thực sự tách nhóm tài sản nhạy cảm không?

### 3.6. Sai lệch giữa khả năng quan sát và an toàn thực tế

Privileged container có thể chạy ổn định, không phát sinh cảnh báo và thậm chí vượt kiểm tra CVE, nhưng đó **không phải bằng chứng quyền cấp là hợp lý**. Nhiều công cụ bảo mật chỉ phát hiện vấn đề ở image hoặc hành vi bất thường đã biết, không thể tự chứng minh một container quyền cao không thể bị lợi dụng. Quản trị rủi ro cần xác minh cấu hình và đường quyền, cộng với policy ngăn chặn trước khi workload chạy.

## 4. Điều gì không tự động xảy ra khi bật privileged?

Những nhầm lẫn sau thường làm threat model bị lệch:

| Khẳng định | Đánh giá đúng hơn |
| --- | --- |
| “`privileged` tự bật `hostPID`, `hostNetwork`, `hostIPC`.” | Các tùy chọn chia sẻ host namespace là thiết lập **riêng**; runtime có thể mở quyền trong các namespace hiện có mà không tự đặt ba cờ host. |
| “Privileged container luôn có UID 0 trên host.” | Cần xem `runAsUser`, user namespace, rootless daemon và quyền hiệu dụng; dù không phải UID 0, privileged vẫn là cấu hình nguy hiểm. |
| “Bật privileged là chắc chắn container escape.” | Quyền được mở rộng đáng kể nhưng để tạo tác động host còn phụ thuộc cách runtime, kernel, mount, device và hoạt động của process. |
| “Không privileged nghĩa là container tuyệt đối an toàn.” | HostPath, runtime socket, service account quá quyền, kernel bug và image độc hại vẫn là các đường tấn công riêng. |
| “`drop: [ALL]` sẽ luôn vô hiệu hóa privileged.” | Nhiều runtime ưu tiên semantics privileged và mở rộng quyền; không nên ghép hai cơ chế để giả định bảo đảm an toàn. |
| “Cài thêm scanner là bù đủ rủi ro privileged.” | Quét image không loại bỏ quyền thiết bị/capability và không xác minh Pod policy enforcement. |

Nguyên tắc phân tích: **giả định quyền cao có thể làm khuếch đại hậu quả**, nhưng khi mô tả sự cố phải chỉ ra từng điều kiện cụ thể thay vì kể một chuỗi tấn công như đã xảy ra.

## 5. Threat modeling: từ foothold trong container đến tài sản của node

Không nên bắt đầu phân tích bằng giả định “kẻ tấn công có toàn quyền root trên node”. Hãy xác định **quyền ban đầu**, **đường tiếp cận** và **điều kiện kỹ thuật** để mỗi bước tiếp theo xảy ra.

### 5.1. Tài sản, đối tượng tấn công và ranh giới

| Thành phần | Tài sản cần bảo vệ | Đường tiếp cận ban đầu | Câu hỏi kiểm chứng |
| --- | --- | --- | --- |
| Ứng dụng public | Dữ liệu nghiệp vụ và tính sẵn sàng | HTTP request độc hại, tài khoản ứng dụng bị chiếm | Có RCE/SSRF/authorization bug đã xác nhận không? |
| Mã nguồn và CI | Tính toàn vẹn build, credential release | Contributor, dependency bị thay, token CI bị lộ | Ai có thể chạy build script; job có quyền phát hành gì? |
| Registry | Image, tag, digest, quyền push | Registry token bị lộ hoặc ACL sai | Có thể thay image mà node sẽ pull không; có admission verification? |
| Kubernetes API | Quyền tạo Pod/Deployment và chọn ServiceAccount | Kubeconfig/SA token, GitOps bot | Ai có thể tạo container privileged và ở namespace nào? |
| Container runtime/node | Kernel, device, filesystem, các Pod khác | Process container hoặc quyền runtime/host | Container có privileged, host mounts, capabilities, devices gì? |
| Cloud IAM và secrets | Credential của workload/node, database | Token mount, workload identity, metadata service | Credential nào có thể được đọc và quyền của nó tới đâu? |

Kịch bản xâm nhập có thể xuất phát từ **hai con đường khác biệt**: (a) actor khai thác một dịch vụ đang chạy privileged; (b) actor có khả năng tạo hoặc cập nhật workload và **yêu cầu** privileged. Con đường (b) nhấn mạnh việc xét quyền Kubernetes và admission ngay cả khi ứng dụng không có lỗ hổng RCE.

### 5.2. Kịch bản T-PRIV-01: ứng dụng bị thực thi mã

**T0:** Actor ẩn danh chỉ gửi request tới API. **Giả định:** tồn tại lỗ hổng ứng dụng cho phép thực thi mã, và API đang chạy trong privileged container. **Foothold đầu tiên:** thực thi trong tiến trình API với UID, capabilities, seccomp và mounts mà runtime đã cung cấp.

```mermaid
flowchart TD
    A[Request tới API public] --> B{Có lỗ hổng cho RCE?}
    B -->|Không| C[Không có foothold theo đường này]
    B -->|Có| D[Process trong container bị điều khiển]
    D --> E{Container privileged?}
    E -->|Không| F[Giới hạn bởi sandbox, UID, capabilities, seccomp, LSM]
    E -->|Có| G[Bề mặt kernel/devices/quyền nhạy cảm mở rộng]
    G --> H{Có đường tác động host cụ thể?}
    H -->|Chưa chứng minh| I[Đánh giá mounts, devices, kernel, runtime và chính sách]
    H -->|Có điều kiện phù hợp| J[Nguy cơ ảnh hưởng node / workload khác]
```

**Câu hỏi phải trả lời:** `securityContext.privileged` có thật là `true` ở Pod đang chạy không? Process chạy UID nào? Thiết bị nào được runtime expose? `hostPath`/socket mount nào có mặt? Node có kernel/runtime phiên bản nào và cảnh báo liên quan không? Có LSM/host firewall/monitoring nào khác? Mức độ ảnh hưởng được xác định theo câu trả lời, không bằng khẩu hiệu “đã có RCE thì có host root”.

**Lớp giảm thiểu:** vá lỗ hổng API và dependency; bỏ privileged; run non-root, drop capabilities, seccomp/LSM; tránh host mounts và runtime socket; áp RBAC/network; giám sát runtime và node. Việc **bỏ privileged** không thể thay thế việc sửa lỗ hổng ứng dụng, nhưng giúp thu hẹp khả năng leo thang sau foothold.

### 5.3. Kịch bản T-PRIV-02: actor có quyền tạo Pod

**T0:** Actor có token Kubernetes với quyền `create pods` ở một namespace. **Điều kiện:** namespace không được admission hạn chế privileged, hoặc có exemption quá rộng. **Foothold đầu tiên:** actor tạo một workload với `privileged: true`; nếu có khả năng chạy mã trong workload, phạm vi quyền process có thể lớn hơn quyền mà đội vận hành dự định.

**Cần đánh giá:** quyền `create pods`/`update deployments` thuộc RoleBinding/ClusterRoleBinding nào; namespace có Pod Security Admission `enforce` không; policy engine có ngoại lệ nào; image có bị giới hạn theo digest/trust; quyền node placement và service account có bị kiểm soát không. `create pods` không tự chứng minh actor có quyền tạo Pod privileged, vì admission có thể từ chối.

**Kiểm soát:** giới hạn verb/resource/namespace; xét các quyền **gián tiếp** qua sửa Deployment/DaemonSet; bật admission cho workload thông thường; bảo vệ pipeline và registry; kiểm thử âm việc tạo Pod privileged.

### 5.4. Kịch bản T-PRIV-03: agent hạ tầng hoặc DaemonSet bị thay artefact

Một agent hệ thống có thể được cấp privileged để quan sát node. Nếu image của agent bị thay do pipeline/registry bị xâm nhập hoặc cơ chế triển khai chấp nhận artefact không tin cậy, mã độc có thể chạy với quyền rất cao **trên từng node nơi DaemonSet được schedule**.

Rủi ro tăng nếu DaemonSet chạy trên nhiều node, kể cả node chứa workload dữ liệu nhạy cảm. Vì thế bảo vệ `privileged` không chỉ là sửa YAML: cần bảo vệ **quyền merge, quyền build, signer/provenance, registry push, quyền triển khai, admission và node scheduling**. Một image có chữ ký vẫn có thể không đáng tin nếu signing identity hoặc build process bị xâm nhập.

### 5.5. Kịch bản T-PRIV-04: xử lý sai một nhu cầu phần cứng

Một công cụ quản lý thiết bị chỉ cần truy cập một giao diện phần cứng được phê duyệt. Đội kỹ thuật bật `privileged: true` vì gặp `permission denied`. Điều đó có thể cấp thêm quyền đối với nhiều thiết bị/kernel interface khác, làm tăng tác động nếu công cụ có lỗ hổng hoặc bị thay image. **Lựa chọn đúng** là xác minh thiết bị cần truy cập, API/driver, UID/group và device policy, sau đó dùng cơ chế cấp thiết bị có phạm vi nhỏ nhất được nền tảng hỗ trợ.

## 6. Ma trận rủi ro của privileged mode

| Rủi ro | Điều kiện cần / yếu tố làm tăng nguy cơ | Tác động có thể xảy ra | Kiểm soát ưu tiên | Chứng cứ cần thu |
| --- | --- | --- | --- | --- |
| Tương tác thiết bị host ngoài nhu cầu | Privileged expose thiết bị phù hợp, process có quyền thao tác | Dữ liệu hoặc tài nguyên host bị ảnh hưởng | Không privileged; cấp device hẹp; bảo vệ driver/node | Runtime config, device inventory, audit |
| Thao tác kernel nhạy cảm | Capability/system call cần thiết khả dụng | Leo thang tác động, lỗi node hoặc khai thác bug | Drop caps, seccomp/LSM, kernel patching | Process capabilities, seccomp/LSM hiệu dụng, bản vá |
| Ảnh hưởng process/network node | Kết hợp host namespace và quyền liên quan | Đọc metadata hoặc can thiệp node tùy quyền | Không hostPID/hostNetwork, hạn caps, node policy | PodSpec, namespace identifiers, network/process telemetry |
| Đọc/ghi host filesystem | HostPath/bind mount, device, quyền file quá rộng | Lộ credential/config, thay đổi tài nguyên host | Không mount nhạy cảm, mount read-only khi phù hợp, hạn quyền | Volume/mount list, host permissions, audit |
| Điều khiển runtime từ container | Runtime socket được mount và actor truy cập được API | Tạo hoặc thay workload/container ngoài dự kiến | Không mount socket, hạn quyền daemon | Socket mounts, runtime audit, policy |
| Thay image của privileged DaemonSet | Tài khoản CI/registry/deploy bị chiếm, trust policy yếu | Mã ngoài quy trình chạy trên nhiều node | Pipeline isolation, ký/verify, digest, admission | Provenance, registry audit, Deployment history |
| Gián đoạn dịch vụ node | Actor có khả năng thao tác process/device/network/resources | Mất sẵn sàng hoặc lỗi lan sang Pod khác | Giảm quyền, tách node, quota, giám sát | Node events, logs, workload placement |
| Che giấu hành vi | Quyền cao và telemetry thiếu/không độc lập | Điều tra khó, cảnh báo chậm | Off-node logging, immutable audit, runtime monitoring | Coverage và alert drill result |

**Đánh giá độ ưu tiên** nên dựa trên việc workload có public hay không, khả năng giành quyền thực thi, mức quan trọng của node, quyền bổ sung, số node bị ảnh hưởng, chất lượng phát hiện và khả năng cô lập. Bảng rủi ro là danh sách để **xác minh**, không phải tuyên bố mọi privileged Pod đều đã bị khai thác.

## 7. Thay privileged bằng quyền tối thiểu theo nhu cầu

### 7.1. Bắt đầu từ nhiệm vụ, không bắt đầu từ lỗi permission

Quy trình đề xuất:

1. **Mô tả thao tác nghiệp vụ:** ứng dụng bind cổng, đọc một file, quan sát một chỉ số node, truy cập một thiết bị hay điều khiển network namespace?
2. **Xác định tài nguyên và API chính xác:** path, device, socket, syscall, capability, cổng, endpoint, UID/GID, namespace.
3. **Kiểm tra cơ chế nền tảng chuẩn:** Kubernetes API, metrics API, device plugin, volume mount hẹp, Service/Ingress, workload identity hoặc operator có quyền riêng.
4. **Thiết kế quyền tối thiểu:** non-root, chỉ capability cần thiết, không mount host tùy tiện, seccomp/LSM, NetworkPolicy và service account riêng.
5. **Chạy thử chức năng và kiểm thử bị từ chối** trong staging để chứng minh quyền hợp lệ đủ dùng và quyền ngoài phạm vi không thể sử dụng.
6. **Xem xét ngoại lệ nếu còn phụ thuộc vào host:** ghi rõ lý do không có thay thế phù hợp, giới hạn namespace/node/identity/image, thời hạn và owner.

### 7.2. Ánh xạ một số yêu cầu thường gặp

| Nhu cầu thật | Cách sửa thường bị lạm dụng | Hướng tiếp cận ít quyền hơn | Điều cần kiểm thử |
| --- | --- | --- | --- |
| Web/API nghe cổng HTTP | Bật privileged | Dùng cổng không đặc quyền như 8080, Service/Ingress; nếu cần cổng thấp thì đánh giá `CAP_NET_BIND_SERVICE` theo môi trường | App nghe đúng cổng, không có quyền kernel ngoài nhu cầu |
| Ứng dụng ghi dữ liệu tạm | Bật privileged hoặc chạy root | `emptyDir`/tmpfs với UID/GID phù hợp, root FS read-only | Ghi đúng volume; ghi vào root FS bị chặn |
| Đọc metric workload | Privileged agent hoặc mount runtime socket | Metrics API, OpenTelemetry/endpoint ứng dụng, agent có quyền hẹp | Metric đủ dùng, agent không thể sửa workload |
| Thu thập metric node | Privileged DaemonSet trên mọi node | API/agent chuyên dụng, node exporter theo cơ chế đã đánh giá; tách quyền và node | Đúng metric, tránh truy cập process/device thừa |
| Sử dụng một thiết bị chuyên dụng | Bật privileged để thấy toàn bộ `/dev` | Docker `--device` có kiểm soát, Kubernetes device plugin/resource request khi phù hợp | Chỉ thiết bị được cấp khả dụng; không ảnh hưởng thiết bị khác |
| Sửa cấu hình mạng | Cấp privileged cho web container | Tách controller/network operator được phê duyệt; nếu thực sự cần, capability và network namespace đúng phạm vi | Không thay network node ngoài mục đích |
| Debug sự cố trên node | Tạo privileged Pod thường trực | Quy trình debug có danh tính, thời hạn và log; sử dụng công cụ vận hành chính thức | Có approval và bằng chứng, quyền được thu hồi sau phiên |
| Build image trong CI | Gắn Docker daemon socket hoặc bật privileged cho mọi job | Builder cô lập/rootless theo khả năng, job token scope hẹp, môi trường build chuyên dụng | Job untrusted không tiếp cận credential release/runtime host |

**Không có cơ chế thay thế duy nhất** phù hợp mọi hệ thống. Ví dụ, một device plugin vẫn có quyền truy cập driver của host; một builder rootless vẫn cần được cập nhật và cô lập; một debug session có quyền cao vẫn cần phê duyệt. Mục tiêu là **quyền vừa đủ cho một công việc**, cùng bằng chứng các quyền khác bị hạn chế.

### 7.3. Mẫu cấu hình Docker hạn quyền để thay `--privileged`

Ví dụ API chỉ phục vụ HTTP 8080, không cần đọc device hoặc host mounts:

```bash
# Tham khảo cho môi trường lab; thay image/digest và xác minh UID tương thích.
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --pids-limit=128 \
  --memory=256m \
  --tmpfs /tmp:rw,nosuid,noexec,size=64m,mode=1777 \
  --publish 127.0.0.1:8080:8080 \
  registry.example.com/catalog/api:demo
```

Lệnh trên chỉ mang tính **minh họa**: image `:demo` phải được thay bằng artefact tin cậy được xác minh theo digest khi triển khai thực tế; UID 10001 cần quyền đọc file ứng dụng; `noexec` trên `/tmp` chỉ phù hợp nếu ứng dụng không cần chạy file từ đó. `--publish 127.0.0.1` giới hạn cổng được công bố trên loopback host để minh họa giảm phơi lộ; nếu ứng dụng cần người dùng từ bên ngoài, hãy thiết kế proxy/ingress phù hợp. Cấu hình này không tự chứng minh secure default của mọi daemon; cần xem seccomp/AppArmor/SELinux và quyền socket/daemon thực tế.

**Tránh cấu hình mâu thuẫn:** Không kết hợp `--privileged` với `--cap-drop=ALL` rồi khẳng định đã đạt đặc quyền tối thiểu. Hãy **bỏ `--privileged`** trước và chỉ bổ sung quyền riêng khi test hợp lệ cho thấy cần thiết, có lý do kỹ thuật và được review.

### 7.4. Khi thật sự cần một capability

Nguyên tắc là `drop: ["ALL"]` rồi chỉ `add` capability đã được xác nhận cần cho chức năng. Ví dụ nếu tiến trình thực sự cần bind cổng thấp mà hệ điều hành chưa cho phép bằng cơ chế khác, có thể cân nhắc `NET_BIND_SERVICE`. Nhưng một ứng dụng chạy ở cổng 8080 **thường không cần** capability đó.

Việc thêm capability phải đi kèm ba câu hỏi: Nó có tác dụng trong **namespace nào**? Runtime/kernel có áp thêm kiểm soát không? Có cách thay đổi thiết kế để bỏ nhu cầu không? Những capability rất rộng như `SYS_ADMIN` hoặc `NET_ADMIN` trên host network namespace không nên là cách “vá” lỗi quyền thông thường.

## 8. Bảo vệ bằng Kubernetes Pod Security Admission

### 8.1. Vì sao cần kiểm soát tại admission?

Kiểm tra Dockerfile hoặc scan image **không thể biết Pod sẽ được chạy privileged hay không** nếu quyết định đó nằm trong manifest triển khai. Kiểm soát cần đặt tại thời điểm tạo Pod, kể cả khi Pod đến từ Deployment, Job hoặc DaemonSet, để chặn cấu hình không đạt chính sách trước khi container bắt đầu chạy.

**Pod Security Standards (PSS)** có ba mức khái quát: `Privileged`, `Baseline`, `Restricted`. Cả **Baseline** và **Restricted** đều không cho phép privileged containers theo chính sách tương ứng; `Restricted` còn đặt thêm các yêu cầu về UID, capabilities, seccomp, privilege escalation và các điều kiện khác.

**Pod Security Admission (PSA)** dùng nhãn namespace chọn `enforce`, `warn`, `audit`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: catalog-secure
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

`enforce` quyết định cho phép hoặc từ chối các yêu cầu tạo Pod vi phạm; `warn` cung cấp cảnh báo và `audit` hỗ trợ ghi nhận đánh giá policy. `warn` và `audit` **không thay thế** `enforce`. Một số cụm có thiết lập exemptions hoặc phiên bản PSS khác nhau; phải kiểm tra namespace và chính sách thực sự được dùng.

Để tránh đổi đột ngột gây gián đoạn workload đang chạy, đội platform nên khảo sát manifest và yêu cầu nghiệp vụ trước, sau đó bật chế độ cưỡng chế theo quy trình rollout phù hợp. Pod cũ đã chạy không tự được tái cấu hình chỉ vì thêm label namespace; cần inventory runtime và xử lý các Pod không phù hợp trong vòng đời triển khai.

### 8.2. Policy engine bổ sung dùng khi nào?

PSA đánh giá một bộ tiêu chí PSS. Nếu hệ thống cần điều kiện chuyên biệt, chẳng hạn **chỉ cho phép một agent có service account, image digest, node pool và exception ID được duyệt** chạy privileged, có thể triển khai admission policy engine như Kyverno/Gatekeeper hoặc cơ chế tương đương của nền tảng. Phải thống nhất cách exemptions của PSA tương tác với policy engine: một exemption quá rộng ở cấp namespace hoặc admission có thể làm mất rào chắn dự kiến.

**Điều cần tránh:** chính sách viết `allow privileged in kube-system` rồi bỏ qua mọi Pod trong namespace đó. Namespace có thể chứa nhiều thành phần hoặc bị tạo thêm workload; quyền phải được giới hạn theo **chủ thể, workload, image, node và thời hạn** trong khả năng công cụ. Khi một loại tài nguyên không thể diễn đạt ngoại lệ hẹp bằng PSA thuần, cần thiết kế policy tổng hợp, RBAC và vận hành phù hợp.

### 8.3. Ai có thể tạo privileged workload?

Một người dùng có `create pods`, `patch deployments`, quyền cài Helm chart hoặc thay GitOps repo có thể **yêu cầu** cấu hình privileged. Liệu yêu cầu thành công phụ thuộc admission, RBAC, policies, quyền namespace và các controller. Vì thế phải kiểm tra **quyền trực tiếp và quyền gián tiếp**; không chỉ quản lý những người có tài khoản node admin.

Kiểm soát phòng thủ gồm: tách quyền triển khai/approve, giới hạn repository, service account cho controller, không cấp wildcard `*` khi không cần, audit thay đổi PodSpec và thử tạo manifest bị cấm ở môi trường staging.

## 9. Ví dụ Pod an toàn cho một API không cần privileged

### 9.1. Tình huống

Dịch vụ `catalog-api` nhận request ở cổng 8080, không cần gọi Kubernetes API, không cần truy cập thiết bị host, không cần mount hostPath hoặc sửa cấu hình kernel/network. Ứng dụng chỉ ghi dữ liệu tạm vào `/tmp`. Những giả định này cho phép xây một baseline **không privileged**, có thể chạy theo Pod Security Standard `Restricted` khi mọi điều kiện liên quan của môi trường được thỏa mãn.

```yaml
# Manifest THAM KHẢO: thay image bằng digest thật của bản phát hành được duyệt.
apiVersion: v1
kind: Namespace
metadata:
  name: catalog-secure
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-api
  namespace: catalog-secure
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: catalog-secure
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
          image: registry.example.com/catalog/api@sha256:REPLACE_WITH_VALID_DIGEST
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            privileged: false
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

**Giải thích kiểm soát:**

1. `privileged: false` loại bỏ yêu cầu bật chế độ đặc quyền cao. Cùng với `capabilities.drop: [ALL]`, `allowPrivilegeEscalation: false` và `seccompProfile: RuntimeDefault`, đây là baseline hạn quyền process. Việc runtime áp profile và hành vi thực tế vẫn cần kiểm tra.
2. `runAsNonRoot` và `runAsUser: 10001` yêu cầu image/binary và file permission tương thích. Không nên đổi thành UID 0 hoặc bật privileged chỉ để giải quyết lỗi ghi file.
3. `readOnlyRootFilesystem` chặn ghi vào phần root filesystem của container. `emptyDir` tạo vùng ghi riêng `/tmp`; `fsGroup` hỗ trợ quản lý quyền nhóm cho các volume được hỗ trợ. Quyền ghi thực tế và giới hạn dung lượng vẫn phải thử.
4. `hostPID`, `hostIPC`, `hostNetwork` là các cờ riêng, để `false` nhằm không chia sẻ những namespace của node. Tránh host mounts và runtime socket nếu chức năng không cần.
5. `automountServiceAccountToken: false` hạn chế khả năng lấy token Kubernetes từ Pod khi ứng dụng không gọi API. Không tự loại bỏ danh tính cloud khác nếu được cấp bằng cơ chế riêng.
6. Policy `restricted` ở namespace hỗ trợ chặn các Pod vi phạm PSS. Một deployment có thể được API server chấp nhận nhưng Pod do controller tạo bị admission từ chối; phải theo dõi Pod, events và rollout.

`REPLACE_WITH_VALID_DIGEST` không phải digest thật; cần thay bằng chuỗi `sha256` hợp lệ của artefact release trước khi áp dụng. Manifest cũng chưa gồm Service, probe, Secret, database connection, imagePullSecret hoặc NetworkPolicy; thêm theo kiến trúc thực tế. **Đây là mẫu có thể chỉnh sửa, không phải bằng chứng đã chạy thành công trên cluster.**

### 9.2. Vì sao không dùng privileged để sửa quyền ghi file?

Giả sử container non-root bị lỗi ghi `/var/cache/app`. Phân tích đúng là: ứng dụng có cần ghi cache không, có thể chuyển cache sang volume chuyên dụng không, ai sở hữu thư mục, UID/GID nào đang chạy, `readOnlyRootFilesystem` có bật không? Cách sửa ưu tiên thường là tạo vùng ghi phù hợp, gán quyền file và hạn phạm vi mount.

Bật privileged cho phép thêm nhiều quyền kernel/thiết bị **không liên quan** đến lỗi cache; đôi khi cũng không giải quyết được lỗi do root filesystem read-only. Vì vậy mọi ngoại lệ quyền cần bám đúng yêu cầu chức năng và có test dương/âm.

## 10. Thực hành kiểm chứng: khai báo, admission và runtime

Việc thấy `privileged: false` trong Git chỉ chứng minh **ý định thiết kế**. Cần kiểm tra PodSpec thực tế, namespace policy, hành vi admission và workload đã khởi chạy. Bảng sau xác định ba lớp bằng chứng:

| Mức | Điều cần hỏi | Bằng chứng có giá trị | Giới hạn |
| --- | --- | --- | --- |
| **Static** | Manifest và CI policy có cấm privileged không? | YAML, policy-as-code result, PR review | Có thể có manifest khác hoặc cluster policy khác |
| **Admission** | API server có từ chối Pod yêu cầu privileged không? | Admission error, audit event, namespace policy revision | Không kiểm tra mọi hành vi runtime của image |
| **Runtime** | Container đang chạy với quyền gì và có vi phạm chức năng không? | PodSpec, runtime metadata, telemetry, test quyền hợp lệ/bị cấm | Thiết bị/kernel có thể khác giữa node, cần định rõ môi trường |

### 10.1. Kiểm tra Pod có yêu cầu privileged không

Các lệnh sau **chỉ đọc** cấu hình Kubernetes trong phạm vi người vận hành được cấp quyền:

```bash
# Liệt kê Pod và kiểm tra flag privileged của container thông thường.
kubectl get pods -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,NODE:.spec.nodeName,PRIV:.spec.containers[*].securityContext.privileged'

# Xem đầy đủ các container, init container và PodSpec của một Pod.
kubectl -n catalog-secure get pod <pod-name> -o yaml

# Đối chiếu template Deployment với Pod đã rollout.
kubectl -n catalog-secure get deployment catalog-api -o yaml
kubectl -n catalog-secure get pods -l app=catalog-api -o yaml

# Xem policy labels của namespace và các sự kiện liên quan Pod.
kubectl get namespace catalog-secure --show-labels
kubectl -n catalog-secure get events --sort-by=.lastTimestamp
```

Lệnh `custom-columns` chỉ liệt kê flag của `containers[]`; nó **chưa bao phủ init containers**. Hãy đọc toàn bộ Pod YAML hoặc dùng công cụ inventory/policy chuyên dụng để kiểm tra cả `initContainers[]` và những loại container khác nền tảng hỗ trợ. Một giá trị `<none>` ở cột `PRIV` thường có nghĩa PodSpec không khai báo trường và mặc định là `false` với cấu hình Kubernetes tương ứng; không phải bằng chứng mọi quyền khác đều an toàn.

Với Docker độc lập, người vận hành có thể xem metadata daemon:

```bash
# Chạy trên môi trường Docker được ủy quyền.
docker inspect --format '{{.HostConfig.Privileged}}' <container-id>
docker inspect --format 'User={{.Config.User}} CapAdd={{.HostConfig.CapAdd}} CapDrop={{.HostConfig.CapDrop}}' <container-id>
docker inspect --format 'Pid={{.HostConfig.PidMode}} Ipc={{.HostConfig.IpcMode}} Net={{.HostConfig.NetworkMode}}' <container-id>
```

Các lệnh chứa `<pod-name>`/`<container-id>` là template và phải thay tên thật. Giá trị kiểm tra qua API/daemon cho biết **metadata khai báo hoặc đã lưu**; nếu cần đánh giá quyền kernel hiệu dụng, phải dùng kênh quan sát được platform cho phép và đối chiếu dữ kiện runtime/node.

### 10.2. Negative test: Pod privileged bị chặn tại admission

Trong namespace **thử nghiệm** đã bật PSA `enforce: restricted`, kiểm thử với một Pod có **duy nhất sai lệch chủ đích liên quan đến privileged mode**, còn những trường Restricted cần thiết khác được khai báo phù hợp:

```yaml
# privileged-negative-test.yaml — DÙNG TRONG LAB ĐƯỢC PHÉP.
apiVersion: v1
kind: Pod
metadata:
  name: privileged-negative-test
  namespace: catalog-secure
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: negative-test
      image: registry.example.com/approved/test-image@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        privileged: true   # VI PHẠM CHỦ ĐÍCH
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

Ví dụ trên **không được đưa vào production**. Các trường hardening khác được giữ để cô lập trọng tâm thử nghiệm là `privileged: true`; một số runtime có thể coi `allowPrivilegeEscalation: false` không có hiệu lực khi privileged, đó cũng là lý do Pod phải bị admission từ chối. Thay image/digest bằng artefact lab hợp lệ theo những admission policy khác, nhằm tránh test thất bại vì sai image reference.

Trong lab có quyền thực hiện kiểm thử, dùng server dry-run để lấy quyết định của API server mà không lưu Pod:

```bash
kubectl apply --dry-run=server -f privileged-negative-test.yaml
```

**Kết quả mong đợi:** API server từ chối Pod vì chính sách `restricted` cấm privileged container, và lý do từ chối cho thấy yêu cầu liên quan đến `privileged`. Nếu test bị từ chối do namespace sai, RBAC thiếu hoặc image policy khác, đó **không chứng minh** PSA đã chặn privileged. Nếu server dry-run chấp nhận, cần kiểm tra nhãn namespace, PSS version, admission plugin, exemptions và test environment.

Server dry-run hữu ích nhưng không thay thế kiểm thử trọn vẹn một đường deploy thật trong môi trường thử nghiệm. Các webhook có khả năng xử lý dry-run khác nhau theo `sideEffects` và cấu hình; cần có bằng chứng đúng policy đang đánh giá.

### 10.3. Positive test và test quyền thực tế

**Positive test** dùng image được duyệt và cấu hình `privileged: false`, đúng UID/GID, seccomp/capabilities, Pod security policy. Kết quả cần chứng minh Pod được admission, schedule, khởi động, phục vụ chức năng API và truy cập các tài nguyên hợp lệ.

**Negative test bổ sung** nên kiểm tra ít nhất: (a) `privileged: true` bị từ chối; (b) `hostPath`/host namespace hoặc capability ngoài policy bị từ chối theo control riêng; (c) service account không được đọc Secret không liên quan; (d) kết nối mạng trái allowlist bị chặn nếu CNI hỗ trợ và đang enforce. Không dùng kết quả bài test (a) để tuyên bố (b)–(d) cũng an toàn.

| Giả định cần chứng minh | Positive test | Negative test | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| Pod thường không privileged vẫn chạy | Ứng dụng trả lời request hợp lệ và health check | Pod `privileged: true` bị admission từ chối | Pod status, admission event, policy version |
| File permissions đúng | API đọc file cấu hình và ghi `/tmp` | Không ghi được đường trên root FS không mount writable | App log/test, PodSpec, filesystem permission |
| Quyền API tối thiểu | Ứng dụng hoạt động không cần Kubernetes token | ServiceAccount không `get/list secrets` khi không cần | RBAC review, `kubectl auth can-i`, API audit nếu có |
| Network hạn chế | Đến database/DNS cần thiết thành công | Đến đích không cho phép bị chặn | CNI policy và flow test; phân biệt lỗi kết nối khác |
| Kiểm soát runtime hoạt động | Hành vi API hợp lệ không tạo alert giả không cần thiết | Sự kiện test vô hại nằm trong rule gây alert đúng nơi | Sensor coverage, timestamp, alert owner, test record |

Phép thử về quyền file hoặc hành vi runtime cần công cụ phù hợp với image. Nhiều image tối giản/distroless **không có shell**, vì vậy không nên giả định luôn có thể `kubectl exec ... -- sh`; có thể dùng test harness, telemetry hoặc một workload kiểm thử chuyên biệt được cấp quyền trong môi trường lab.

### 10.4. Kiểm tra hiệu lực của quyền Linux không vượt phạm vi được phép

Một số dữ liệu như `CapEff`, `CapBnd`, `NoNewPrivs` trong `/proc/<pid>/status` có thể giúp kiểm tra trạng thái process, nhưng cách truy cập và ý nghĩa phụ thuộc namespace, kernel, runtime và cơ chế ủy quyền. Tương tự, thông tin seccomp của process phải được đối chiếu với runtime metadata và chính sách node, không chỉ manifest YAML.

**Không cần tạo container privileged thật trên production để “kiểm tra mức nguy hiểm”.** Có thể chứng minh chính sách an toàn bằng negative admission test và quan sát workload hợp lệ. Những bài thử liên quan capability/device/kernel ở mức sâu chỉ nên thực hiện theo kế hoạch lab riêng, tránh gây gián đoạn node hoặc truy cập dữ liệu nhạy cảm.

## 11. Trường hợp ngoại lệ: agent thật sự cần quyền rất cao

Một số tác vụ hạ tầng đặc biệt có thể không thực hiện được bằng API thông thường hoặc không có cơ chế capability/device cấp hẹp được hỗ trợ. Khi một team cho rằng privileged là bắt buộc, yêu cầu họ **chứng minh sự cần thiết** và mô tả các phương án đã thử, thay vì chỉ ghi “agent của vendor yêu cầu”.

### 11.1. Câu hỏi trước khi phê duyệt

1. Agent cần làm chính xác gì: thao tác kernel, thiết bị, network, filesystem hay process nào? Có log/tracing chứng minh nhu cầu không?
2. Có API chính thức, device plugin, non-privileged collector, eBPF mechanism hỗ trợ hoặc kiến trúc tách controller phù hợp không?
3. Nếu phải cấp một capability hoặc device, tại sao không dùng cơ chế cấp hẹp tương ứng? Có hạn chế runtime nào khiến phương án đó không khả thi?
4. Có thể chỉ chạy agent trên một số node thuộc node pool chuyên biệt, giảm số Pod khác có cùng node không?
5. Ai được quyền thay image, sửa DaemonSet hoặc thay service account? Image có được pin digest và xác minh provenance/chữ ký tại điểm triển khai không?
6. Những secret/IAM permission nào có trong Pod hoặc trên node? Agent có cần Kubernetes API không và RBAC được cấp đến đâu?
7. Có kế hoạch tắt chế độ privileged, lịch đánh giá lại khi kernel/runtime/agent cập nhật không?

### 11.2. Mẫu hồ sơ ngoại lệ quản trị rủi ro

```yaml
# Đây là mẫu thông tin ngoại lệ, KHÔNG PHẢI Kubernetes manifest.
exception_id: EX-PRIV-EXAMPLE-01
related_threats:
  - T-PRIV-03
workload: node-observer
namespace: platform-observability
service_account: node-observer
owner: platform-observability-team
risk_approver: designated-risk-owner
justification: specific_host_observation_feature_is_unavailable_without_privileged
alternatives_evaluated:
  - Kubernetes_metrics_API
  - restricted_device_or_capability_access
  - dedicated_host_service
scope:
  privileged_container: node-observer
  allowed_nodes: approved_observability_node_pool
  allowed_image: approved_digest_and_signer_policy
  permitted_actions: reviewed_host_observation_operations
compensating_controls:
  - narrow_RBAC_and_cloud_IAM
  - CI_and_registry_release_identity_restrictions
  - node_placement_and_host_access_review
  - runtime_and_off_node_audit_logging
  - incident_containment_playbook
verification:
  - agent_functional_test_without_unnecessary_host_access
  - admission_deny_for_unapproved_privileged_workloads
  - signed_release_and_digest_verification
  - authorized_exception_detection_test
expiry: REPLACE_WITH_APPROVED_DATE
review_trigger: image_kernel_runtime_or_permissions_change
remediation_plan: design_supported_non_privileged_observation_path
```

Hồ sơ mẫu là **tài liệu quản trị**, không tự làm PSA chấp nhận Pod. Nếu namespace chạy chế độ `restricted`, privileged workload sẽ bị chặn trừ khi có cơ chế ngoại lệ được cấu hình. Việc tạo ngoại lệ có thể cần kết hợp namespace/exemption policy engine, RBAC, node controls và approval; phải kiểm tra **các workload khác trong namespace có vô tình được hưởng ngoại lệ không**.

### 11.3. Giới hạn vùng ảnh hưởng khi phải chạy privileged

Các biện pháp bù không biến privileged thành an toàn tuyệt đối, nhưng có thể giảm xác suất và hậu quả sự cố:

- **Node placement:** chỉ chạy trên node pool được phê duyệt, tránh đặt chung workload dữ liệu nhạy cảm khi kiến trúc cho phép. Node selector/taint không phải ranh giới bảo mật nếu người dùng có thể tự sửa manifest hoặc tạo toleration; cần admission/RBAC kiểm soát quyền scheduling.
- **Supply chain:** tách danh tính release của agent, giới hạn quyền push registry, xác minh image digest/chữ ký/provenance và theo dõi image drift. Một image ký bởi danh tính bị chiếm vẫn có thể độc hại; cần bảo vệ build và signer.
- **Identity:** service account riêng, RBAC tối thiểu, tắt token mount khi không cần, hạn cloud IAM; không đặt credential sản xuất không liên quan trong Pod.
- **Host hardening:** cập nhật kernel/runtime/driver, hạn quyền admin/SSH, giám sát device/process/network và hạn chế runtime socket cho workload khác.
- **Monitoring và ứng phó:** audit ai tạo/sửa Pod, process/node telemetry, cảnh báo đổi image hoặc privileged flag, playbook cô lập node khi cần.
- **Vòng đời ngoại lệ:** có ngày hết hạn, đánh giá lại sau mỗi thay đổi lớn, mục tiêu kiến trúc giảm quyền dài hạn.

## 12. Giám sát privileged workload và phát hiện thay đổi trái phép

Một chính sách admission chặn Pod mới vi phạm, nhưng không tự phát hiện **mọi rủi ro runtime** hoặc sửa một Pod cũ đã chạy trước khi policy được bật. Cần kết hợp inventory, audit và runtime telemetry.

| Nguồn quan sát | Tín hiệu hữu ích | Quyết định hỗ trợ |
| --- | --- | --- |
| Kubernetes Pod inventory | `privileged` của mọi container/init container, namespace, node, owner, image digest | Có workload ngoài danh sách ngoại lệ không? |
| Admission logs | Request Pod privileged được cho phép hoặc từ chối, policy/exemption được áp | Chính sách có hoạt động trên namespace cần bảo vệ không? |
| Kubernetes API audit | Ai create/patch/update Pod template, Deployment, DaemonSet, RoleBinding | Danh tính nào tạo cơ hội chạy privileged? |
| CI/registry audit | Image push/pull, signer, digest, build provenance, quyền token | Image agent có đi đúng release pipeline không? |
| Runtime process/device events | Process ngoài baseline, truy cập thiết bị hoặc thao tác kernel đáng nghi | Có dấu hiệu quyền mở rộng bị lạm dụng không? |
| Node logs và cảnh báo | Thay đổi cấu hình kernel/runtime/network, lỗi node, sự kiện bảo mật | Tác động đã vượt phạm vi container chưa? |
| Cloud IAM/secret access audit | Quyền API/dữ liệu ngoài Kubernetes được dùng bởi danh tính nào | Có credential nào bị dùng bất thường sau foothold? |

Alert khi một Pod privileged mới xuất hiện nên chứa ít nhất **cluster, namespace, Pod UID, container name, owner controller, node, service account, image digest, actor deploy, policy/exception ID và timestamp**. Nhờ đó người trực phân biệt đúng agent hạ tầng được phê duyệt với workload ứng dụng vừa được cấp quyền cao ngoài dự kiến.

### 12.1. Phân biệt deploy hợp lệ với hành vi đáng ngờ

Không phải mọi privileged container đều là dấu hiệu bị xâm nhập. Một số thiết bị/agent hạ tầng cần quyền này theo thiết kế đã review, nhưng mức quyền đó vẫn là rủi ro cần quản trị. Ngược lại, một Pod privileged trong namespace ứng dụng **không có owner ngoại lệ** cần được ưu tiên xác minh ngay cả khi chưa có event runtime đáng ngờ.

Phân tích nên đối chiếu: change ticket, Git commit, CI run, image digest, policy revision, admission decision và audit user. Alert đơn lẻ “Pod có privileged=true” chứng minh cấu hình quyền cao, **chưa chứng minh đã có attacker hoặc host compromise**.

### 12.2. Kiểm thử đường cảnh báo

Trong môi trường thử nghiệm, dùng **negative admission test** để phát sinh sự kiện bị từ chối theo chính sách; xác minh event/audit được thu thập và chuyển tới owner. Với cảnh báo inventory “privileged Pod đang chạy”, có thể sử dụng **bản ghi thử tổng hợp** hoặc một hệ thống lab cô lập, theo quy trình an toàn được phê duyệt. Không yêu cầu tạo workload privileged trên production để đo chất lượng cảnh báo.

Đánh giá hệ thống theo đường **sự kiện → thu thập → phát hiện → phân loại → chuyển người trực → phản hồi**. Một sensor có dashboard nhưng không tạo cảnh báo hoặc không có người nhận không đáp ứng mục tiêu vận hành.

## 13. Ứng phó khi phát hiện privileged container ngoài dự kiến

**Tình huống:** SecOps phát hiện một Pod thuộc ứng dụng công khai có `securityContext.privileged: true`, trái với baseline. Kịch bản xử lý phải cân bằng khả năng cô lập sớm và giữ bằng chứng phù hợp; quyết định phụ thuộc có dấu hiệu khai thác hay chỉ là sai cấu hình.

| Giai đoạn | Hành động | Bằng chứng / mục tiêu |
| --- | --- | --- |
| Xác nhận | Đối chiếu PodSpec, init containers, namespace, exception, owner, image digest và node | Phân biệt nhầm lẫn báo cáo với quyền thực sự được yêu cầu |
| Phân loại tác động | Kiểm tra actor deploy, RBAC, UID/capabilities, host mounts, devices, namespace và dữ liệu cùng node | Xác định phạm vi quyền có thể bị lạm dụng, không tự kết luận node bị chiếm |
| Giới hạn rủi ro | Ngăn release/deploy bất thường, cô lập Pod/node hoặc thu hồi credential theo playbook và mức độ khẩn cấp | Hạn tác động trong khi giữ dịch vụ thiết yếu và dữ kiện forensic |
| Bảo toàn dấu vết | Thu Kubernetes audit, CI/registry log, Pod events, runtime telemetry, node logs và image provenance | Xác định ai tạo thay đổi, khi nào và có hành vi bất thường không |
| Điều tra nguyên nhân | Tìm việc bật privileged do lỗi manifest, lỗi admission, ngoại lệ quá rộng, quyền deploy hoặc dấu hiệu compromise | Chọn sửa policy, pipeline hay ứng dụng đúng nguyên nhân |
| Khôi phục | Đưa workload về non-privileged và chạy regression test; nếu node bị nghi chiếm, xử lý node và credential theo quy trình phục hồi đáng tin | Trả hệ thống về trạng thái đã xác minh, hạn quyền còn dư |
| Kiểm chứng lại | Negative admission test, positive chức năng, runtime monitoring, kiểm tra inventory và ngoại lệ | Chứng minh lỗi không tái xuất hiện ở đường triển khai đã xác định |
| Cải tiến | Gắn phát hiện vào threat model, backlog, policy-as-code và quy trình review | Giảm tái diễn và rút ngắn thời gian phát hiện |

**Điểm vận hành quan trọng:** Xóa hoặc restart Pod không đủ nếu image bị thay, token bị lộ hoặc node thực sự bị xâm nhập. Trong trường hợp nghi tác động host, cần đánh giá **node và các workload cùng node**, cân nhắc rotation credential, cô lập/reimage node theo quy trình đã phê duyệt. Ngược lại, một test lab bị admission từ chối đúng thiết kế không đòi hỏi xử lý như một sự cố production.

## 14. Bài thực hành tổng hợp: loại bỏ privileged khỏi một DaemonSet

### 14.1. Đề bài

Một nhóm platform sử dụng DaemonSet `node-observer` để lấy metric node. Manifest cũ có cấu hình:

```yaml
# Trích đoạn GIẢ ĐỊNH để phân tích, KHÔNG phải manifest sẵn sàng triển khai.
spec:
  template:
    spec:
      hostPID: true
      hostNetwork: true
      containers:
        - name: observer
          image: registry.example.com/platform/node-observer:latest
          securityContext:
            privileged: true
```

Agent chạy trên nhiều node, gồm node chứa API production và dịch vụ dữ liệu nhạy cảm. Nhóm cho biết privileged giúp “đọc đủ metric” nhưng chưa có tài liệu về capability/device cần dùng, chưa kiểm tra liệu có thể dùng metrics API, và chưa có chính sách riêng để xác minh image ở admission. Một số job CI có quyền push registry; quyền và phạm vi credential đang chờ được xác minh.

**Không tự giả định** có mã độc trong image, token CI đã bị chiếm hoặc container có toàn quyền host. Bài tập yêu cầu phân tích rủi ro **theo điều kiện** và xây kế hoạch giảm quyền có thể kiểm chứng.

### 14.2. Nhiệm vụ người học

1. Liệt kê tài sản có thể bị ảnh hưởng: kernel, device, filesystem node, dịch vụ quản trị, workload cùng node, registry và credential liên quan. Xác định actor và quyền T0 khả dĩ từ ứng dụng, CI/registry, hoặc quyền deploy.
2. Tách riêng ảnh hưởng của **`privileged`**, **`hostPID`**, **`hostNetwork`** và **tag mutable**; không gộp bốn vấn đề thành “container escape”.
3. Phỏng vấn owner xác định metric nào thực sự cần process/host network/device access, điều kiện và quyền cụ thể. Đánh dấu thông tin chưa xác minh.
4. Đề xuất ít nhất hai kiến trúc thay thế: agent non-privileged dùng API có sẵn, agent cấp quyền/device hẹp, hoặc host service được quản lý riêng. Phân tích trade-off về chức năng và bảo mật.
5. Viết manifest non-privileged thử nghiệm với `privileged: false`, capabilities giới hạn, non-root khi tương thích, seccomp/LSM và không host mounts thừa; kiểm thử khả năng thu metric.
6. Tạo yêu cầu `SEC-PRIV-01`: workload ứng dụng không được yêu cầu privileged; agent ngoại lệ cần hồ sơ và chỉ áp trong scope đã duyệt. Đề xuất policy admission và quyền triển khai để thực thi.
7. Xây **một positive test** cho metric/function, **một negative admission test** cho privileged Pod ngoài scope và **một test phát hiện** cấu hình trái quy định.
8. Nếu kết quả cho thấy phải giữ privileged, lập hồ sơ ngoại lệ gồm owner, approver, namespace, node, image/digest, các quyền khác, hạn review và kế hoạch loại bỏ privileged.
9. Viết playbook phản ứng khi thấy image digest mới của privileged agent không có release evidence hoặc xuất hiện process/node alert không phù hợp baseline.

### 14.3. Ma trận đáp án tham khảo

| Phát hiện | Điều phải kiểm chứng | Yêu cầu bảo mật | Bằng chứng hoàn thành |
| --- | --- | --- | --- |
| `privileged: true` | Agent cần capability hoặc device nào, thay được bằng API không? | `SEC-PRIV-01`: cấm mặc định, chỉ ngoại lệ đã duyệt | Policy deny đối với Pod ngoài scope; quyền hiệu dụng được review |
| `hostPID: true` | Có phải quan sát mọi process node không? | Không chia sẻ PID node nếu không cần | Thử metric với hostPID false; audit PodSpec |
| `hostNetwork: true` | Agent cần loopback/interface node nào? | Không dùng host network nếu API/Pod network đáp ứng | Test đường mạng, listener và policy mạng thực tế |
| Tag `latest` | Ai có quyền push/overwrite; nguồn release nào đáng tin? | Image theo digest và trust policy của tổ chức | Registry audit, provenance, admission decision |
| DaemonSet trên nhiều node | Những node nào chứa tài sản nhạy cảm? | Hạn node placement và quyền deploy theo mức rủi ro | Danh sách node/Pod, review RBAC/admission |
| Giám sát chưa rõ coverage | Sensor/alert có quan sát privileged config và node events? | Có owner và test end-to-end cho alert | Alert drill, thời gian, người nhận, log |

**Sản phẩm phải nộp:** một sơ đồ trust boundaries, threat scenarios có actor/foothold/điều kiện/hậu quả, bản quyền tối thiểu theo chức năng, manifest đề xuất, ma trận positive/negative tests, ngoại lệ nếu cần, và kế hoạch incident response. Mọi tuyên bố “đã bảo vệ” phải dựa trên **test thực sự được chạy** trong môi trường tương ứng; bài tập giấy chỉ có thể kết luận “thiết kế dự kiến”.

### 14.4. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Hiểu privileged | Mô tả chính xác quyền mở rộng và giới hạn phụ thuộc runtime/kernel |
| Phân biệt lớp bảo mật | Không nhầm root, capabilities, host namespace, hostPath và privileged |
| Xử lý nguyên nhân | Giảm quyền theo nhu cầu chức năng, không bật privileged để né lỗi permission |
| Chính sách | Có admission deny cho workload ngoài ngoại lệ và owner rõ ràng |
| Kiểm thử | Có positive, negative, kiểm tra runtime và bằng chứng có ngữ cảnh |
| Ngoại lệ | Scope hẹp, phê duyệt, ngày hết hạn, kiểm soát bù và kế hoạch giảm quyền |
| Ứng phó | Có các bước xác nhận, cô lập, bảo toàn dữ kiện, khôi phục và tái kiểm chứng |

## 15. Những sai lầm thường gặp

| Sai lầm | Tác hại | Cách thực hành đúng |
| --- | --- | --- |
| “Chạy root với privileged cũng giống chạy root thông thường.” | Bỏ sót quyền device/capability và việc nới lỏng sandbox | Review từng lớp: UID, caps, devices, seccomp, LSM, namespaces, mounts |
| “Non-root đủ bù privileged.” | Không kiểm soát các quyền được mở rộng bởi runtime | Bỏ privileged, sau đó áp non-root và hạn quyền bổ sung |
| “Ứng dụng cần mở cổng 80 thì phải privileged.” | Cấp toàn bộ quyền chỉ vì một khả năng mạng nhỏ | Dùng cổng cao/ingress hoặc capability cần thiết nếu có lý do |
| “Cấp `SYS_ADMIN` luôn an toàn hơn privileged.” | `SYS_ADMIN` rất rộng và có thể tạo rủi ro lớn cùng host namespaces/mounts | Xác định API/hành động hẹp; tránh capability rộng nếu có giải pháp khác |
| “Khai seccomp rồi thì privileged không còn nguy hiểm.” | Privileged có thể override/nới lỏng seccomp/LSM theo runtime | Xác minh runtime, giữ privileged false và policy enforcement |
| “Không `hostPID` nên privileged không chạm node được.” | Device/kernel/mount là các đường riêng, không phụ thuộc hostPID | Review device exposure, capabilities, hostPath, socket, kernel |
| “Một Pod đã scan sạch CVE thì cho privileged cũng được.” | Scan không chứng minh image không có mã độc hoặc quyền runtime an toàn | Kết hợp supply-chain trust, admission, least privilege và telemetry |
| “PSA `warn` sẽ chặn privileged.” | `warn` chỉ cảnh báo; cần `enforce` để từ chối | Review namespace labels và chạy negative admission test |
| “Không có Pod privileged trong Deployment nghĩa là cluster không có.” | DaemonSet, Job, static Pod, init container hoặc cấu hình cũ có thể khác | Inventory toàn workload/cluster theo phạm vi được cấp quyền |
| “Có ngoại lệ ở namespace hạ tầng là đủ.” | Ngoại lệ rộng có thể cho nhiều workload khác chạy privileged | Ràng buộc danh tính, image, node, scope và thời hạn; giám sát |
| “Xóa Pod cảnh báo là giải quyết xong.” | Node, credential hoặc image có thể vẫn bị ảnh hưởng | Điều tra phạm vi, bảo toàn dấu vết, thu hồi và phục hồi đã xác minh |

## 16. Checklist áp dụng vào dự án

- [ ] Có inventory **tất cả container và init container** chạy privileged theo namespace, owner, node, image digest.
- [ ] Workload ứng dụng thông thường chạy `privileged: false` hoặc bỏ trường để mặc định `false`; không bật đặc quyền do lỗi permission chưa điều tra.
- [ ] Đã kiểm tra Linux capabilities, UID/GID, `allowPrivilegeEscalation`, seccomp, AppArmor/SELinux và thiết bị hiệu dụng.
- [ ] Đã review riêng các quyền `hostPID`, `hostIPC`, `hostNetwork`, hostPath, mount propagation và runtime socket.
- [ ] Image có nguồn gốc đáng tin, scan/SBOM/provenance gắn đúng digest; pipeline, signer và registry token được giới hạn.
- [ ] Quyền Kubernetes API/RBAC, cloud IAM, service account và secret scope tương ứng nhu cầu thật của workload.
- [ ] Pod Security Admission Baseline/Restricted hoặc policy tương đương được **enforce** đúng namespace và có test từ chối privileged Pod.
- [ ] Có positive test chứng minh workload non-privileged vẫn thực hiện nghiệp vụ/metric và negative test chứng minh quyền dư thừa bị chặn.
- [ ] Những nhu cầu thiết bị, kernel hoặc network được thiết kế bằng cơ chế cấp hẹp nếu nền tảng cho phép, có bằng chứng thử nghiệm.
- [ ] Privileged agents hợp lệ có exception được duyệt: scope, owner, node placement, image trust, hạn sử dụng, kiểm soát bù và kế hoạch giảm quyền.
- [ ] Có Kubernetes audit, registry/CI audit, node/runtime telemetry và cảnh báo phát hiện privileged workload ngoài danh sách được duyệt.
- [ ] Quy trình ứng phó có bước xác minh node/credential/image khi cần, giữ bằng chứng và tái kiểm chứng sau khôi phục.
- [ ] Mọi thay đổi kernel/runtime, CI, policy admission hoặc nhu cầu chức năng kích hoạt review lại quyền privileged.

## Kết luận

Chế độ **`privileged` làm suy yếu nhiều rào chắn bảo mật container cùng lúc**, từ Linux capabilities và quyền truy cập thiết bị đến các giới hạn syscall/LSM theo cách runtime áp dụng. Vì container thường chia sẻ kernel với node, một foothold bên trong workload đặc quyền cao có thể có tác động vượt xa phạm vi ứng dụng, đặc biệt khi kết hợp host mounts, host namespace, quyền Kubernetes/IAM quá rộng hoặc artefact supply chain không đáng tin. Dù vậy, đánh giá chính xác phải dựa trên **quyền hiệu dụng, cấu hình runtime, tài nguyên thực sự tiếp cận được và điều kiện khai thác**, không phải giả định rằng mọi privileged container đã chiếm host.

Trong `DEVSECOPS_CONTAINER_SECURITY`, hướng phòng thủ bền vững là **mặc định không dùng privileged**, thay bằng quyền tối thiểu theo chức năng, xác minh image và pipeline, thực thi chính sách admission, kiểm thử cả hành vi hợp lệ lẫn bị cấm và quan sát runtime/node. Khi ngoại lệ thực sự cần thiết, phải có **owner, phạm vi hẹp, thời hạn, kiểm soát bù và bằng chứng kiểm chứng** để quyền cao không âm thầm trở thành mặc định của hệ thống.

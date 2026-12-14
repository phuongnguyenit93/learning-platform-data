# Kịch bản khai thác ứng dụng, nâng quyền và thoát container

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Mô hình đe dọa  
> **Trọng tâm:** phân tích chuỗi tấn công từ ứng dụng bị xâm nhập đến mở rộng quyền trong container, vượt ranh giới cô lập, truy cập tài nguyên host hoặc hệ thống điều phối; xác định điều kiện cần, dấu hiệu giám sát và biện pháp phòng vệ.
>
> Nội dung sử dụng kịch bản giả định và các lệnh **quan sát/kiểm chứng hợp lệ trên môi trường lab**. Mục đích là nhận diện, phòng ngừa, điều tra rủi ro; không yêu cầu triển khai mã khai thác hay thử tấn công hệ thống không được phép.

## 1. Mục tiêu học tập và mối liên hệ với bảo mật container

Trong DevSecOps, câu hỏi quan trọng không dừng ở việc *image có lỗ hổng hay không*. Cần đặt tiếp: **nếu ứng dụng trong container bị chiếm quyền điều khiển thì kẻ tấn công đi tiếp được đến đâu?**

Sau bài học, người học có thể:

1. Phân biệt **khai thác ứng dụng**, **nâng quyền trong container**, **thoát container**, **chiếm quyền host** và **di chuyển ngang trong cluster**.
2. Vẽ chuỗi tấn công qua các ranh giới tin cậy: Internet → ứng dụng → container → kernel/host hoặc Kubernetes API.
3. Xác định các điều kiện tạo khả năng khai thác: lỗ hổng ứng dụng, quyền chạy quá rộng, mount nhạy cảm, token được cấp thừa quyền, kernel/runtime chưa vá.
4. Phân tích tối thiểu ba đường đi: qua **đặc quyền hệ điều hành**, qua **giao diện quản trị runtime/host**, qua **danh tính workload và control plane**.
5. Lập bảng **điều kiện – tác động – bằng chứng – kiểm soát – rủi ro còn lại** cho từng kịch bản.
6. Xây dựng các bước phát hiện, khoanh vùng, xử lý và xác nhận sau khắc phục.

Trong học phần này, mô hình đe dọa liên kết trực tiếp với các chủ đề xây dựng image an toàn, quét lỗ hổng và SBOM, bảo vệ registry, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. **Không một biện pháp đơn lẻ nào** có thể thay thế toàn bộ các lớp bảo vệ còn lại.

## 2. Hiểu đúng các mức độ xâm nhập

### 2.1. Năm mức cần phân biệt

| Mức | Điều đã xảy ra | Quyền thực sự của kẻ tấn công | Có đồng nghĩa thoát container? |
|---|---|---|---|
| **A. Khai thác ứng dụng** | Lỗi xử lý input, dependency hoặc cấu hình cho phép hành động trái phép | Có thể chỉ đọc dữ liệu, vượt xác thực, hoặc thực thi lệnh dưới danh tính ứng dụng | **Không** |
| **B. Kiểm soát tiến trình container** | Có thể chạy mã trong namespace/cgroup của workload | Quyền của user ứng dụng, file mounts, network, credential được cấp | **Không** |
| **C. Nâng quyền nội bộ** | Từ UID không đặc quyền lên UID 0 hoặc có thêm capability trong container | Quyền cao hơn **trong phạm vi và ánh xạ** mà container được cấp | **Không tự động** |
| **D. Vượt ranh giới container–host** | Tác động lên tài nguyên host qua kernel/runtime hoặc quyền host vô tình phơi lộ | Có thể đọc/ghi host hoặc kiểm soát tiến trình/daemon trên host | **Có thể là thoát container hoặc tác động tương đương; phải nêu cơ chế** |
| **E. Mở rộng ảnh hưởng ra hệ thống khác** | Sử dụng token, mạng hoặc API để truy cập workload, namespace, cluster hay cloud | Quyền tương ứng với danh tính và kết nối đã chiếm được | **Không nhất thiết**; có thể pivot mà không thoát container |

**Ví dụ:** một ứng dụng chạy UID 10001 trong Pod bị lỗi thực thi mã từ xa (RCE). Kẻ tấn công chỉ mới sở hữu quyền của **tiến trình ứng dụng**; nếu từ đó đọc được service account token và gọi Kubernetes API nhờ RBAC quá rộng, họ có thể xâm nhập cluster mà **không hề chạy mã trên host**. Ngược lại, container chạy UID 0 vẫn có thể bị giới hạn bởi capability, seccomp, Linux Security Module (LSM), user namespace và mount permissions.

### 2.2. Cơ chế cô lập và những gì chúng không bảo đảm

- **Namespaces** giới hạn góc nhìn của tiến trình đối với PID, mount, network, IPC, UTS và user. Chúng không phải máy ảo và không tách kernel riêng.
- **Cgroups** giới hạn hoặc theo dõi CPU, memory, số tiến trình. Chúng giúp hạn chế tác động tài nguyên, không tự chặn leo thang đặc quyền.
- **Linux capabilities** chia quyền đặc biệt thành nhiều nhóm; capability mạnh như `CAP_SYS_ADMIN` cần xem xét kỹ.
- **Seccomp** lọc system call; profile mặc định có thể khác theo runtime và môi trường triển khai.
- **AppArmor/SELinux** triển khai kiểm soát truy cập bắt buộc tùy kernel, policy và cấu hình.
- **User namespaces/rootless** thay đổi cách ánh xạ user và quyền điều hành engine, giảm một số hệ quả của đặc quyền; không xóa mọi nguy cơ của lỗi kernel, ứng dụng hoặc secrets.
- **Kubernetes RBAC/NetworkPolicy/Pod Security** bảo vệ các bề mặt khác nhau: API permission, luồng mạng và cấu hình workload.

**Nguyên tắc phân tích:** để tuyên bố có thể *thoát container*, phải nêu rõ **ranh giới nào bị vượt qua, bằng khả năng nào và ảnh hưởng thật sự trên host là gì**. Việc có shell trong container hoặc chạy bằng root trong container chưa đủ để kết luận.

## 3. Mô hình hệ thống và ranh giới tin cậy

Xét hệ thống giả định **ShopBox**:

- Người dùng Internet truy cập `checkout-api` thông qua gateway/Ingress.
- Ứng dụng chạy trong container của Pod thuộc namespace `shop`, dùng user không đặc quyền.
- Ứng dụng truy cập cơ sở dữ liệu và gọi `payment-api`.
- Workload chạy trên worker node Linux; node có kubelet, container runtime và kernel.
- Kubernetes API quản lý Pod, Secret, Role, ServiceAccount và node; registry cung cấp image đã build.

### 3.1. Sơ đồ luồng dữ liệu và đường tấn công tiềm tàng

```mermaid
flowchart LR
    U["Người dùng / Internet"] -->|HTTPS: dữ liệu không tin cậy| GW["Gateway / Ingress"]
    GW -->|HTTP nội bộ| APP["checkout-api trong Pod"]
    APP -->|Kết nối được cho phép| DB[("Cơ sở dữ liệu")]
    APP -->|API nội bộ| PAY["payment-api"]
    APP -. "Token được mount nếu bật" .-> KAPI["Kubernetes API"]
    KAPI --> NODE["Kubelet / container runtime"]
    REG["Image registry"] -->|"Image theo tag/digest"| NODE
    NODE --> CT["Container process"]
    CT --> KERNEL["Kernel và tài nguyên host"]
    APP -. "Dữ liệu / secret" .-> SEC["Secret store"]
```

Sơ đồ trên là **luồng logic**, không hàm ý ứng dụng bắt buộc truy cập Kubernetes API hay Secret store. Những kết nối đó phải được kiểm chứng từ cấu hình triển khai.

### 3.2. Đánh dấu ranh giới tin cậy

| Ranh giới | Phía ít tin cậy → phía cần bảo vệ | Câu hỏi threat modeling |
|---|---|---|
| **T1: Bên ngoài → ứng dụng** | Request, file upload, header, JSON → xử lý nghiệp vụ | Input được kiểm tra? Có xác thực/ủy quyền? Có dependency dễ khai thác? |
| **T2: Ứng dụng → OS process** | Logic ứng dụng → tiến trình, file, shell, secret | Khi lỗi ứng dụng xảy ra, quyền của process cho phép làm gì? |
| **T3: Container → host** | Namespace, mount, capabilities → kernel, host filesystem, daemon | Có mount/socket/thiết bị nhạy cảm? Có khả năng ghi host hoặc lỗi kernel/runtime? |
| **T4: Workload → control plane** | Service account token → Kubernetes API | Token có cần thiết? RBAC cấp gì? Admission kiểm soát việc tạo Pod nào? |
| **T5: Pod → dịch vụ nội bộ** | Network egress → DB, API, metadata service | Có network segmentation, TLS/mTLS, xác thực dịch vụ không? |
| **T6: Build/registry → node** | Artifact bên ngoài → workload thực thi | Image có nguồn gốc đáng tin? Digest, chữ ký, SBOM, policy được kiểm tra ở đâu? |

**Tài sản cần bảo vệ** gồm dữ liệu khách hàng, payment credentials, application secrets, service account credentials, quyền điều khiển Kubernetes, daemon/runtime socket, node host, image và integrity của pipeline. Tài sản và ranh giới khác nhau đòi hỏi điểm kiểm soát khác nhau.

### 3.3. Chuỗi tấn công tổng quát

```mermaid
flowchart TD
    E["1. Điểm vào: API / dependency / image / credential"] --> F["2. Khả năng ban đầu: đọc dữ liệu hoặc thực thi trong app"]
    F --> P{"3. Có đặc quyền hoặc tài nguyên nào bị phơi lộ?"}
    P -->|"Process/file permissions"| I["Nâng quyền trong container"]
    P -->|"Host mount / runtime socket"| H["Tác động trực tiếp lên host hoặc runtime"]
    P -->|"ServiceAccount / cloud credentials"| A["Truy cập API và tài nguyên khác"]
    P -->|"Không có đường mở rộng"| B["Giới hạn phạm vi xâm nhập"]
    I --> K{"Lỗi kernel/runtime hay host access?"}
    K -->|"Có, đủ điều kiện"| H
    K -->|"Không"| B
    H --> D["Ảnh hưởng host hoặc các workload cùng node"]
    A --> C["Pivot trong cluster / cloud theo quyền có được"]
    D --> R["Phát hiện, cô lập, ứng phó"]
    C --> R
    B --> R
```

Đường mũi tên diễn tả **khả năng có điều kiện**, không phải một trình tự tấn công chắc chắn. Mỗi nhánh phải kiểm chứng bằng cấu hình, phiên bản, quyền thật và hành vi quan sát.

## 4. Kịch bản 1 — Từ lỗ hổng ứng dụng đến foothold trong container

### 4.1. Bối cảnh và giả định

`checkout-api` cung cấp endpoint xử lý giỏ hàng và nhập mã khuyến mãi. Một thư viện xử lý nội dung đầu vào có lỗ hổng, hoặc ứng dụng ghép dữ liệu thiếu kiểm tra vào thao tác nguy hiểm. Tùy loại lỗi, kẻ tấn công có thể vượt xác thực, đọc thông tin, SSRF hoặc thực thi mã trong **ngữ cảnh process ứng dụng**.

**Điều kiện tiền đề:**

- Endpoint bị ảnh hưởng thực sự truy cập được từ vùng mạng của attacker.
- Phiên bản code/dependency và đường xử lý dữ liệu tồn tại lỗ hổng phù hợp.
- Có phương thức đưa dữ liệu đến điểm xử lý bị lỗi và quyền của process cho phép hành động hậu khai thác.

**Những điều không được tự suy diễn:** CVE xuất hiện trong báo cáo quét **không chứng minh** ứng dụng gọi vào đoạn code dễ khai thác; có RCE cũng **không chứng minh** quyền root hoặc thoát host.

### 4.2. Chuỗi giả định và điểm chặn

| Giai đoạn | Khả năng của attacker | Bằng chứng cần tìm | Biện pháp có thể chặn hoặc giảm tác động |
|---|---|---|---|
| 1. Tiếp cận | Gửi request đến endpoint lỗi | Ingress/access log, API inventory, bản đồ mạng | Giảm exposure, authentication, input validation, WAF như lớp bổ sung |
| 2. Khai thác ứng dụng | Làm ứng dụng thực hiện hành động ngoài dự kiến | App error, stack trace, process bất thường, telemetry | Vá code/dependency, kiểm thử security, cập nhật image |
| 3. Footprint trong Pod | Thực hiện hành động theo UID/GID của ứng dụng | Process tree, `id`, `/proc`, runtime event | Non-root, `no-new-privileges`, seccomp, LSM, capability tối thiểu |
| 4. Thu thập nội bộ | Đọc file hoặc biến môi trường process được phép | File access, audit, secret inventory, cấu hình volume | Hạn chế secrets, filesystem read-only, ACL/permissions |
| 5. Kết nối ra ngoài | Gửi traffic đến endpoint có thể tiếp cận | DNS query, outbound connection, network flow | NetworkPolicy/egress control, proxy allowlist, phát hiện exfiltration |
| 6. Mở rộng | Tìm sai cấu hình host hoặc credential/API | Mount, socket, SA token, RBAC, API audit | Không mount socket nhạy cảm, RBAC tối thiểu, Pod policy |

### 4.3. Điểm khác biệt của container

Nếu ứng dụng chạy non-root và root filesystem chỉ đọc, attacker vẫn có thể:

- Đọc dữ liệu mà process vốn được phép đọc, gồm secret được mount/đưa vào environment.
- Gửi kết nối mạng nếu network egress không hạn chế.
- Sử dụng quyền nghiệp vụ hoặc credentials của dịch vụ để truy cập hệ thống khác.
- Ghi vào volume hoặc thư mục tạm được cấp nếu application vẫn cần ghi.

Vì vậy **hardening container giúp giới hạn ảnh hưởng**, nhưng không thay cho sửa lỗ hổng ứng dụng, quản lý secrets và xác thực giữa các dịch vụ.

**Ghi nhớ:** trong phân tích rủi ro, hãy ghi rõ *"attacker có quyền như process checkout-api"* thay vì ghi mơ hồ *"attacker có quyền trong cluster"*.

## 5. Kịch bản 2 — Nâng quyền từ user ứng dụng lên quyền cao hơn trong container

### 5.1. Phạm vi của từ “nâng quyền”

Giả sử process ban đầu chạy UID 10001. Attacker có foothold nhưng không đọc được một file thuộc UID 0. Nếu môi trường tồn tại cấu hình SUID/file capabilities không phù hợp, policy cho phép tăng quyền, hoặc lỗ hổng liên quan phần mềm hệ thống, attacker **có thể** tìm cách chuyển sang quyền cao hơn.

Các điều kiện thường cần xem:

- Ứng dụng có chạy UID 0 mặc định không? `USER` trong Dockerfile và `runAsUser` trên Pod có khớp không?
- Có file SUID/SGID, binary hoặc helper cần quyền đặc biệt không? Chúng có thực sự cần thiết trong runtime image không?
- `allowPrivilegeEscalation` / Linux `no_new_privs` có bật cơ chế không cho lấy thêm đặc quyền qua `execve` không?
- `capabilities` hiện có là gì, đặc biệt các capability liên quan mount, network, namespace và process?
- `seccompProfile`, AppArmor/SELinux và user namespace có được áp dụng đúng không?
- Writable mount và ownership có cho phép thay đổi script, binary, startup file hoặc dữ liệu nhạy cảm không?

### 5.2. Phân biệt quyền theo từng chiều

| Cấu hình hoặc trạng thái | Hệ quả hợp lý | Giới hạn cần ghi nhớ |
|---|---|---|
| `runAsNonRoot: true` | Yêu cầu container process không chạy UID 0 theo kiểm tra của kubelet/runtime | Không tự thu hồi capability, token, network permission hay quyền file đã cấp |
| `runAsUser: 10001` | Yêu cầu UID chạy ứng dụng cụ thể | Cần đồng bộ ownership file, volume và thư mục cần ghi |
| `allowPrivilegeEscalation: false` | Dùng cơ chế `no_new_privs` để hạn chế tăng đặc quyền qua execution | Không có nghĩa process hiện tại không có quyền nguy hiểm; còn ngoại lệ/đặc thù hệ thống phải đánh giá |
| `capabilities.drop: ["ALL"]` | Giảm toàn bộ capability được cấp trong tập được điều khiển bởi cấu hình container | Không xóa quyền truy cập file hoặc secret mà UID đã có |
| `readOnlyRootFilesystem: true` | Không cho ghi vào root filesystem của container theo thiết lập runtime | Các volume hoặc tmpfs được mount riêng vẫn có thể ghi |
| `seccompProfile: RuntimeDefault` | Áp profile lọc syscall mặc định của runtime | Mức bảo vệ tùy phiên bản runtime; không phải sandbox tuyệt đối |
| Rootless/user namespace | Giảm liên hệ trực tiếp giữa đặc quyền trong container với host | Không ngăn RCE ứng dụng hoặc rò rỉ dữ liệu mà process được phép truy cập |

**Chú ý:** UID 0 **bên trong container** không phải lúc nào cũng tương đương UID 0 **trên host**, đặc biệt khi user namespace hoặc rootless được cấu hình. Ngược lại, nếu không có user namespace và tồn tại mount nhạy cảm, quyền root trong container có thể làm tăng đáng kể hậu quả.

### 5.3. Phân tích hệ quả

Một nâng quyền nội bộ có thể giúp attacker đọc thêm file trong container hoặc thao tác lên process khác cùng namespace. Tuy nhiên để dẫn đến **host compromise**, thường còn cần một đường truy cập bổ sung như:

1. host mount được cấp với quyền ghi;
2. socket/API runtime có quyền kiểm soát host;
3. chia sẻ tài nguyên host hoặc cấp quyền thiết bị/namespace đặc biệt;
4. lỗ hổng kernel/runtime có thể khai thác trong môi trường thực tế.

Việc kết hợp nhiều điều kiện mới làm đường đi tấn công khả thi. Khi threat modeling, mỗi điều kiện phải được gắn với dữ liệu kiểm chứng, không chỉ là giả thuyết chung chung.

## 6. Kịch bản 3 — Ảnh hưởng host qua mount nhạy cảm hoặc API container runtime

### 6.1. Bind mount/hostPath mở rộng phạm vi file có thể truy cập

Container thường có mount namespace và filesystem riêng, nhưng operator có thể gắn một đường dẫn từ host vào container qua Docker bind mount hoặc Kubernetes `hostPath`.

**Kịch bản giả định:**

- Một workload xử lý file được cấp bind mount/`hostPath` quá rộng.
- Quyền của process cho phép đọc hoặc ghi một phần đường dẫn trên host.
- Ứng dụng bị xâm nhập, attacker sử dụng chính quyền mount đã được cấp.
- Tài nguyên host bị đọc/sửa mà không cần khai thác lỗi kernel.

Điều này là **vượt ranh giới quyền dữ liệu do cấu hình mount**, có thể có tác động tương đương thoát container. Về thuật ngữ, nên mô tả chính xác là *truy cập host qua mount được cấp* thay vì mặc định gọi là *khai thác kernel để escape*.

Các đường dẫn cần kiểm soát đặc biệt gồm socket runtime, filesystem chứa private keys, cấu hình kubelet, credential của node và thư mục chứa dữ liệu workload khác. Không phải mọi `hostPath` đều nguy hiểm như nhau; xem **đường dẫn, quyền read/write, user mapping, dữ liệu thực có thể truy cập**.

**Điểm chặn:** không dùng hostPath khi không cần; thay bằng volume được quản lý/CSI theo yêu cầu; mount read-only nếu phù hợp; áp policy admission hạn chế hostPath; quyền UID/GID tối thiểu và cô lập workload nhạy cảm.

### 6.2. Runtime socket là quyền quản trị, không phải file thông thường

Docker Engine thường cung cấp Unix socket như `/var/run/docker.sock`. Một client có quyền giao tiếp với daemon đặc quyền có thể yêu cầu daemon thực hiện các hành động cấp cao trên host theo quyền daemon. Vì vậy việc đưa socket này vào container có thể làm suy yếu ranh giới an ninh **ngay cả khi ứng dụng trong container không chạy root** nếu quyền truy cập socket vẫn khả dụng.

Trong hệ thống dùng containerd/CRI-O, socket và giao diện quản trị khác tên và có cơ chế quyền riêng; không nên suy ra mọi runtime giống Docker. Mấu chốt là: **một socket điều khiển runtime mang quyền tương ứng với dịch vụ phía sau nó**.

| Câu hỏi kiểm tra | Bằng chứng | Quyết định phòng vệ |
|---|---|---|
| Workload có cần nói chuyện với runtime API không? | Kiến trúc, purpose của agent | Không mount socket cho ứng dụng nghiệp vụ |
| Socket nào được gắn? | Pod spec `volumes`/`volumeMounts`, Docker inspect | Loại bỏ mount nhạy cảm, dùng API bị giới hạn nếu thực sự cần |
| Ai có thể gọi socket? | UID/GID, mode, runtime policy | Giới hạn nhóm/user, kiểm soát quyền mạnh ở host |
| API/runtime chạy dưới quyền nào? | Cấu hình daemon/rootless, ownership | Giảm đặc quyền engine, quản trị host và node |
| Có quan sát thao tác runtime bất thường? | Daemon logs, Kubernetes audit, runtime telemetry | Cảnh báo tạo container bất thường, quyền mount/namespace mở rộng |

### 6.3. `privileged` và các quyền chia sẻ host

Chế độ `privileged` trong Docker/Kubernetes thường nới lỏng nhiều hạn chế, cấp thêm quyền và truy cập thiết bị; nó làm tăng đáng kể khả năng tác động host. Các cấu hình như `hostPID`, `hostIPC`, `hostNetwork` hoặc capability nhạy cảm có thể làm mất một phần ranh giới cụ thể.

Cần tránh các kết luận cực đoan:

- `hostNetwork: true` cho Pod dùng network namespace của host; **không tự chứng minh** có quyền ghi filesystem host.
- `hostPID: true` cho khả năng nhìn thấy process host, nhưng mức độ điều khiển còn tùy quyền process và policy.
- Cấp `CAP_SYS_ADMIN` mở rộng bề mặt quyền đáng kể, song mức ảnh hưởng phụ thuộc các hạn chế khác.
- `privileged` là dấu hiệu rủi ro rất cao; vẫn phải kiểm tra thực tế runtime/host để xác định tác động.

**Nguyên tắc:** mọi quyền chia sẻ host phải có lý do cụ thể, owner chấp thuận, giới hạn bằng policy và kiểm chứng tương ứng. Ứng dụng nghiệp vụ thông thường không cần những cấu hình này.

## 7. Kịch bản 4 — Thoát container thông qua lỗi kernel hoặc container runtime

### 7.1. Vì sao shared kernel trở thành điểm rủi ro?

Container Linux sử dụng chung kernel của node. Nếu tồn tại lỗ hổng ở kernel, runtime hoặc cơ chế quản lý mount/namespace/process, attacker **có thể** tìm cách đi từ khả năng điều khiển tiến trình container đến tác động ngoài phạm vi container.

Tuy nhiên, một CVE trên hệ thống chỉ tạo **khả năng rủi ro**, chưa đủ kết luận có thể khai thác. Cần đối chiếu:

1. **Phiên bản thực:** kernel host, container runtime, OCI runtime, engine và patch level.
2. **Điều kiện tiếp cận:** attacker có quyền gọi giao diện/system call hoặc thao tác nào bị lỗi?
3. **Tiền đề quyền:** có cần capability, namespace cụ thể, filesystem hoặc device được mount không?
4. **Cơ chế giảm thiểu:** seccomp/LSM, user namespace, rootless, cấu hình runtime, bản vá backport.
5. **Khả năng phát hiện và tác động:** có bằng chứng runtime, kernel alert, crash, host file/process change không?

### 7.2. Phân biệt “có CVE” và “đường khai thác khả thi”

| Dữ liệu quan sát | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Scanner báo CVE ở package trong image | Image chứa version/advisory cần đánh giá | Lỗi có thể escape host |
| Kernel version thấp hơn số version ghi trong advisory | Cần kiểm tra bản vá/backport và cấu hình distro | Kernel chắc chắn còn thiếu fix |
| Container có capability mạnh | Attack surface tăng, phải xem đường cấp quyền | Có thể vượt container ngay lập tức |
| Có khả năng thực thi mã trong Pod | Attacker có foothold trong phạm vi Pod | Host đã bị chiếm |
| Runtime/kubelet có log bất thường | Có hiện tượng cần điều tra | Đây chắc chắn là cuộc tấn công thành công |
| Host filesystem bị ghi trái phép qua mount | Ranh giới dữ liệu đã bị vượt do mount/permission | Kernel đã bị khai thác |

**Phòng thủ ưu tiên:** cập nhật kernel và runtime theo chu kỳ có kiểm soát; quản lý node image; loại bỏ workload đặc quyền không cần thiết; áp seccomp/LSM; giảm host mounts; hạn chế khả năng chạy code trên node; giám sát runtime và có phương án thay node khi nghi ngờ bị chiếm quyền.

### 7.3. Khác nhau giữa escape, misconfiguration và lateral movement

Ba trường hợp cần ghi khác nhau trong báo cáo sự cố:

- **Escape đúng nghĩa qua lỗi cô lập:** khả năng process/container tác động trái phép lên host nhờ một lỗ hổng trong lớp cô lập/kernel/runtime.
- **Ảnh hưởng host qua cấu hình được cấp:** container được operator cấp socket hoặc mount quyền cao rồi bị lợi dụng.
- **Pivot qua API/network:** attacker sử dụng credential hoặc kết nối được phép để tác động tài nguyên khác; không nhất thiết có mã chạy trên host.

Phân loại đúng giúp chọn biện pháp khắc phục. Nếu nguồn gốc là quyền runtime socket quá rộng, chỉ vá thư viện ứng dụng không giải quyết ranh giới đó. Nếu là token Kubernetes bị lạm dụng, cần sửa RBAC, vòng đời token và audit/API; không chỉ chỉnh Linux capabilities.

## 8. Kịch bản 5 — Từ Pod sang control plane nhờ danh tính workload

Một Pod có thể được cấu hình ServiceAccount để gọi Kubernetes API. Khi token được đưa vào Pod, process có quyền đọc token có thể sử dụng nó theo quyền đã cấp. Đây là rủi ro đáng chú ý khi ứng dụng bị xâm nhập, dù container chạy non-root và không có quyền đặc biệt trên host.

### 8.1. Chuỗi giả định

1. Attacker chiếm quyền thực thi hoặc đọc file bằng quyền process ứng dụng.
2. Pod có ServiceAccount token/credential được mount và process đọc được.
3. ServiceAccount bị cấp quyền vượt nhu cầu, ví dụ xem Secret ở namespace khác, tạo workload, hoặc thao tác tài nguyên quản trị.
4. Attacker có đường mạng đến Kubernetes API hoặc dịch vụ khác.
5. Hành động ngoài dự kiến diễn ra dưới **danh tính hợp lệ**, nên cần audit và bất thường về hành vi để nhận diện.

**Điều kiện kiểm chứng:** token có thực sự được mount? `automountServiceAccountToken` đặt ở Pod/ServiceAccount là gì? Token audience, TTL và RBAC có gì? Network egress có tới API endpoint không? Có policy ngăn tạo Pod đặc quyền không?

Không mặc định coi mọi service account là có quyền đọc Secret; RBAC có thể rất hạn chế. Tương tự, tắt automount token khi không cần sẽ giảm một đường truy cập, nhưng **không giải quyết** credential khác mà ứng dụng được cấp.

### 8.2. Những quyền nên rà soát

| Nhóm quyền | Rủi ro khi bị cấp sai | Kiểm soát đề xuất |
|---|---|---|
| `get/list/watch secrets` | Lộ credentials của ứng dụng hoặc dịch vụ khác | Chỉ cấp đúng secret và phạm vi cần thiết; ưu tiên cách cấp secret thích hợp |
| `create/update pods` | Có thể triển khai workload với cấu hình rủi ro nếu admission cho phép | RBAC hẹp kết hợp Pod Security Admission/policy |
| `exec/attach` vào Pod | Mở rộng tương tác sang container khác | Giới hạn quyền subresource và ghi audit |
| `impersonate` hoặc quản lý RoleBinding | Có thể mở rộng danh tính/quyền nếu cấu hình sai | Tách vai trò quản trị và workload; hạn chế escalation/bind/impersonate |
| Quyền cloud gắn với workload identity | Đọc/ghi tài nguyên cloud ngoài cluster | IAM tối thiểu, tách identity theo workload, audit cloud |

### 8.3. Phân biệt rủi ro Kubernetes và rủi ro host

Một Pod có thể tạo Pod khác nếu được phép qua API, nhưng thành công của hành động đó **không tự chứng minh** attacker đã trực tiếp thoát container ban đầu. Ngược lại, nếu API cho phép tạo workload đặc quyền và node cho phép chạy workload đó, hậu quả có thể đạt tới cấp node/host. Đây là chuỗi **quyền API + cấu hình admission + runtime privileges** cần đánh giá như một toàn thể.

**Phòng vệ đa lớp:**

- Mỗi workload một ServiceAccount phù hợp, không tái sử dụng account quản trị.
- Đặt `automountServiceAccountToken: false` nếu ứng dụng không cần Kubernetes API.
- RBAC theo **least privilege**; review quyền trên `pods/exec`, Secret và quản lý RBAC.
- Thiết lập Pod Security Standards phù hợp (thường hướng tới **Restricted** cho ứng dụng nghiệp vụ), enforce thay vì chỉ audit/warn khi đáp ứng điều kiện.
- Bảo vệ network egress, token lifetime và cloud IAM.
- Theo dõi Kubernetes audit log để nhận ra service account gọi API hiếm gặp hoặc thao tác bất thường.

## 9. Kịch bản 6 — Image hoặc registry bị can thiệp trước khi chạy

Không phải mọi cuộc xâm nhập bắt đầu từ request gửi tới ứng dụng. Attacker có thể tác động chuỗi build, dependency, tài khoản CI hoặc registry để đưa mã độc vào image được triển khai.

**Ví dụ giả định:** pipeline build sử dụng dependency bị chiếm quyền hoặc tag image bị thay đích sau khi xét duyệt. Ứng dụng khởi chạy với một binary không đúng dự kiến. Lúc này quyền của workload, network egress và secrets vẫn quyết định mức thiệt hại.

| Giai đoạn | Tài sản cần bảo vệ | Biện pháp |
|---|---|---|
| Source/dependency | Code, package, lockfile | Review, SCA, dependency pinning, provenance |
| Build | Runner, build secret, Dockerfile | Runner isolation, secret mount đúng cách, kiểm tra Dockerfile |
| Image | OS package, app package, metadata | Vulnerability scan, SBOM, kiểm tra artifact |
| Registry | Repository, tag, quyền push/pull | RBAC, MFA đối với tài khoản người dùng, audit, bảo vệ tag/digest |
| Deployment | Image đã được duyệt | Triển khai theo digest, verify chữ ký/attestation khi áp dụng policy |
| Runtime | Quyền process, secrets, network | Least privilege, segmentation, telemetry, incident response |

**Phân biệt:** SBOM là bảng kê thành phần; quét lỗ hổng là đối chiếu nguồn dữ liệu known vulnerabilities; digest định danh chính xác artifact; chữ ký/attestation hỗ trợ kiểm tra nguồn gốc và quy trình. Những cơ chế này **không chứng minh ứng dụng không còn lỗ hổng logic** và không thay thế giám sát hành vi ở runtime.

## 10. Đánh giá rủi ro theo chuỗi điều kiện

Thay vì ghi ngắn gọn *“Pod có khả năng escape: Critical”*, mô hình đe dọa cần thể hiện chuỗi **điểm vào → quyền đang có → ranh giới cần vượt → điều kiện còn thiếu → tài sản bị ảnh hưởng**.

### 10.1. Mẫu threat scenario

| Trường | Nội dung cần ghi |
|---|---|
| ID/tên | Ví dụ `TM-ESC-03: App RCE + hostPath write` |
| Tài sản và owner | Host node, credential, workload, dữ liệu |
| Điểm vào | Endpoint public, image, CI, registry hoặc credential |
| Khả năng ban đầu | Read only, SSRF, code execution với UID cụ thể |
| Ranh giới bị vượt | T2/T3/T4/T5/T6 trong DFD |
| Các điều kiện bắt buộc | Quyền mount, socket access, RBAC, phiên bản lỗi, egress |
| Bằng chứng hiện có | Pod spec, Docker inspect, scanner, audit, kernel/runtime version |
| Tác động | Đọc dữ liệu, gián đoạn dịch vụ, ảnh hưởng host/cluster |
| Kiểm soát phòng ngừa | Sửa code, cập nhật, least privilege, admission |
| Giám sát/phát hiện | Log/app, process, K8s audit, network flow |
| Rủi ro còn lại | Còn điều kiện nào ngoài khả năng kiểm soát? |
| Người xử lý và kiểm chứng | Team phụ trách, deadline, phép thử sau sửa |

### 10.2. Ví dụ chấm mức ưu tiên

Có thể sử dụng thang sơ bộ **khả năng xảy ra (1–5) × tác động (1–5)** trong quá trình workshop. Thang này là công cụ thảo luận nội bộ, **không phải** CVSS chính thức và không nên áp dụng như kết luận chính xác khi thiếu dữ liệu.

| Kịch bản minh họa | Khả năng (L) | Tác động (I) | Điểm L × I | Lý do ưu tiên |
|---|---:|---:|---:|---|
| Public RCE + socket daemon đặc quyền accessible | 4 | 5 | 20 | Từ endpoint trực tiếp đến quyền điều khiển runtime/host trong môi trường giả định |
| Public RCE + token chỉ có quyền `get pods` trong namespace | 4 | 2 | 8 | Có foothold nhưng scope quyền API hạn chế |
| Image có package CVE nhưng đường code bị lỗi không được dùng | 2 | 3 | 6 | Cần thêm xác minh về exploitability; không tự gán “đã khai thác” |
| Workload đặc quyền nhưng chỉ có trên node lab cô lập | 2 | 4 | 8 | Quyền nguy hiểm; exposure và tài sản thực tế hạn chế hơn production |

Các giá trị **chỉ minh họa cách chấm điểm**. Trong hệ thống thật, cần căn cứ exposure, exploit preconditions, độ nhạy dữ liệu, monitoring, độ tin cậy và khả năng bắc cầu sang hệ thống khác; tránh dùng tổng điểm thay cho phân tích định tính.

### 10.3. STRIDE áp dụng cho container

| Nhóm STRIDE | Ví dụ trong hệ thống container | Câu hỏi phòng vệ |
|---|---|---|
| **S — Spoofing** | Dùng token ServiceAccount bị lộ để gọi API như workload hợp lệ | Ai cấp identity, token sống bao lâu, có giới hạn audience/quyền? |
| **T — Tampering** | Thay artifact/tag image hoặc thay file trên writable host mount | Có digest, chữ ký, permissions và change audit? |
| **R — Repudiation** | Không thể truy ra ai tạo Pod đặc quyền hay đổi registry tag | K8s audit, registry audit, CI logs có đầy đủ và được bảo vệ? |
| **I — Information disclosure** | Đọc secret từ environment, file mount hoặc API quá quyền | Dữ liệu nào process được phép đọc, có quản lý vòng đời secret? |
| **D — Denial of service** | Workload chiếm CPU/RAM/PID, làm ảnh hưởng node | Limits/requests, quota, isolation và alert được cấu hình? |
| **E — Elevation of privilege** | Từ foothold app tới quyền root nội bộ, runtime API hoặc cluster-admin | Có ranh giới least privilege và admission thực sự được enforce? |

STRIDE chỉ giúp bao phủ dạng đe dọa. Một đường tấn công hoàn chỉnh có thể chứa nhiều nhóm; không nên cố xếp một tình huống vào đúng một ô.

## 11. Xây dựng kiểm soát phòng thủ theo điểm chuyển tiếp

### 11.1. Từ ứng dụng bị tấn công đến mức thiệt hại tối thiểu

| Ranh giới | Kiểm soát phòng ngừa | Phát hiện/kiểm chứng |
|---|---|---|
| Entry point → app | AuthN/AuthZ, input validation, patch/SCA, kiểm thử, rate limit | API logs, dependency inventory, SAST/DAST |
| App → filesystem/secrets | Non-root, permission đúng, secret scope tối thiểu, read-only rootfs | Kiểm tra user/mounts, file access bất thường |
| App → kernel/system call | Drop capabilities, seccomp, `no-new-privileges`, LSM | Runtime policy state, syscall/process alerts |
| Container → host | Cấm host socket/mount/privileged mặc định, vá host/kernel | Pod spec admission, runtime/host telemetry |
| Workload → Kubernetes API | SA tối thiểu, RBAC, admission enforce, token mount có chủ đích | `kubectl auth can-i` có quyền phù hợp, K8s audit |
| Pod → mạng nội bộ | NetworkPolicy + CNI thực thi, egress allowlist, service auth | Flow logs, kiểm thử kết nối hai chiều |
| Image → production | SBOM/scan, provenance, digest, policy từ registry tới deploy | Admission/log của pipeline, attestations |
| Node → phản ứng sự cố | Logging, image/host baseline, vòng đời node và rotate | Alert, timeline, tái tạo bằng image tin cậy |

### 11.2. Ví dụ Pod dùng cấu hình hạn chế đặc quyền

Ví dụ sau dùng image công khai nhằm **minh họa cấu trúc securityContext** trong lab, không phải manifest production đầy đủ và chưa pin digest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-example
  namespace: lab
  labels:
    app: hardened-example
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
      image: busybox:1.36
      command: ["sh", "-c", "id; sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

**Giải thích từng lựa chọn:**

- `automountServiceAccountToken: false` loại bỏ token tự động mount khi ứng dụng không cần Kubernetes API.
- `runAsNonRoot`, `runAsUser`, `runAsGroup` chỉ định danh tính không đặc quyền.
- `RuntimeDefault` yêu cầu dùng seccomp profile mặc định của runtime.
- `allowPrivilegeEscalation: false` giảm đường tăng đặc quyền qua execution.
- `capabilities.drop: ["ALL"]` giảm đặc quyền kernel trong container.
- `readOnlyRootFilesystem: true` hạn chế thay đổi root filesystem; ứng dụng thật có thể cần volume/tmpfs để ghi tạm.
- `requests` và `limits` bảo vệ phần tài nguyên, không thay quyền truy cập.
- Không có `hostPath`, host namespace, `privileged` hoặc socket runtime.

Một manifest tốt **không tự chứng minh** mọi biện pháp đang có hiệu lực: cần kiểm tra Admission, Pod thực tế, network policy, IAM/RBAC, image provenance và hành vi runtime. Ngoài ra, Kubernetes **Pod Security Standards Restricted** không đồng nghĩa mọi tiêu chí trong manifest này đều bắt buộc; một số như root filesystem chỉ đọc là thực hành hardening bổ sung.

### 11.3. Các ngoại lệ cần có quy trình riêng

Một số agent hệ thống như network plugin, storage driver, monitor host hoặc kernel security agent có thể cần quyền host/capability rộng. Không nên vì vậy mở `privileged` đại trà cho ứng dụng nghiệp vụ.

Đối với ngoại lệ hợp lệ:

1. Ghi rõ **nghiệp vụ và thao tác kernel/host cần quyền**.
2. Cấp phạm vi tối thiểu: capability, mount path, namespace, node selector/toleration.
3. Tách workload hệ thống khỏi ứng dụng nghiệp vụ và giới hạn ai được deploy.
4. Thiết lập policy exception có owner, lý do, hạn hiệu lực và định kỳ rà soát.
5. Theo dõi telemetry và đối chiếu hành vi thực tế với nhu cầu đã khai báo.

## 12. Quan sát và kiểm chứng an toàn bằng công cụ

Các lệnh dưới đây mang tính **đọc cấu hình hoặc tạo Pod/container lab có quyền hạn chế**. Chạy chỉ trên hệ thống bạn được phép quản trị. Không cần tạo shell độc hại, cấp `--privileged` hay thử exploit để hiểu mô hình đe dọa.

### 12.1. Docker — đọc quyền đã cấp cho container

```bash
# Chạy trong máy lab có Docker Engine và image BusyBox.
docker run -d --rm --name tm-observe \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  busybox:1.36 sleep 300

# Quan sát user và trạng thái capability/no-new-privileges.
docker exec tm-observe sh -c 'id; grep -E "^(CapEff|NoNewPrivs):" /proc/self/status'

# Xem runtime configuration từ host.
docker inspect tm-observe --format \
  'Privileged={{.HostConfig.Privileged}} User={{.Config.User}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'
docker inspect tm-observe --format '{{json .Mounts}}'

# Dọn dẹp lab.
docker stop tm-observe
```

**Cần ghi vào nhật ký học:** UID/GID, quyền đã bị drop, rootfs read-only, danh sách mount. Nếu một container **khác** có host mount/socket runtime, không kết luận ngay nó đang bị khai thác; ghi nhận bề mặt nguy cơ và xác minh vì sao quyền đó được cấp.

### 12.2. Kubernetes — quan sát Pod và policy

Ví dụ các lệnh **read-only** cho cluster lab có quyền truy cập hợp lệ:

```bash
kubectl get pods -n lab
kubectl get pod hardened-example -n lab -o yaml
kubectl describe pod hardened-example -n lab
kubectl get serviceaccounts -n lab
kubectl get roles,rolebindings -n lab
kubectl get networkpolicies -n lab
```

Trên môi trường thực, còn cần kiểm tra ClusterRole/ClusterRoleBinding, policy admission, cloud IAM và CNI. Lệnh `kubectl auth can-i` có thể được dùng để đánh giá quyền cụ thể của danh tính đã được phép kiểm thử; **đánh giá bằng impersonation** yêu cầu quyền impersonate phù hợp và không nên suy diễn quyền từ lỗi `Forbidden`.

Bảng đối chiếu khi review:

| Dấu hiệu quan sát | Cần đọc ở đâu | Kết luận phù hợp |
|---|---|---|
| `hostPID`, `hostNetwork`, `hostIPC` | `spec` của Pod | Xem vì sao chia sẻ namespace host |
| `privileged`, `allowPrivilegeEscalation` | `containers[].securityContext` | Xem phạm vi đặc quyền process |
| `hostPath` và `volumeMounts` | `spec.volumes`, container volume mounts | Xem tài nguyên host lộ ra và mountMode |
| `runAsUser`, `runAsNonRoot` | Pod/container securityContext | Xem UID đã khai báo; đối chiếu runtime thật |
| `serviceAccountName`, `automountServiceAccountToken` | Pod, SA config | Xem danh tính API và token được đưa vào Pod |
| Role/RoleBinding | RBAC scope | Xem API verbs/resources và phạm vi namespace |
| `NetworkPolicy` | Policy + CNI + traffic test | Kiểm chứng network path bị chặn/được mở |
| Image tag/digest | Pod image, imageID, registry | Xác minh artifact thực sự được chạy |

Nếu một trường không xuất hiện trong Pod YAML, đừng tự coi như mặc định an toàn. Các giá trị mặc định và chính sách hiệu lực có thể phụ thuộc admission, runtime, phiên bản Kubernetes và các thành phần triển khai.

### 12.3. Đọc một bằng chứng về quyền process

Trên container Linux, có thể đọc:

```bash
id
cat /proc/self/status | grep -E '^(Uid|Gid|CapEff|NoNewPrivs|Seccomp):'
readlink /proc/self/ns/pid
readlink /proc/self/ns/net
```

`CapEff` là bitmask của capability hiệu lực, `NoNewPrivs` chỉ trạng thái cờ không tăng đặc quyền và `Seccomp` cho biết chế độ seccomp của tiến trình. Đây là một **ảnh chụp trạng thái**, không phải bằng chứng toàn bộ ứng dụng an toàn. Nếu có thể, đối chiếu thông số này với policy mong muốn và kiểm tra cả host/runtime configuration.

## 13. Phát hiện dấu hiệu hậu khai thác ở runtime

Để phát hiện chuỗi tấn công, nguồn log/telemetry cần đủ khả năng nối sự kiện từ ứng dụng tới process, network và API. Các chỉ báo sau chỉ là **dấu hiệu cần điều tra**, không tự động chứng minh xâm nhập.

| Giai đoạn | Dấu hiệu có thể xuất hiện | Nguồn dữ liệu |
|---|---|---|
| Khai thác app | Tăng bất thường lỗi 4xx/5xx, request không hợp lệ, request hiếm gặp | Ingress/WAF/access logs, app logs |
| Foothold/process | Web server sinh process lạ, shell/interpreter ngoài dự kiến, exec bất thường | eBPF/runtime events, process telemetry |
| Đọc dữ liệu nhạy cảm | Process truy cập token/credential ngoài luồng thông thường | File access audit, secret access logs |
| Chuẩn bị nâng quyền | Gọi syscall bị seccomp/LSM chặn, thay đổi process identity khác thường | seccomp/LSM audit, runtime policy |
| Tác động host | Truy cập host mount/socket, thay đổi file host, runtime API calls bất thường | Host audit, daemon logs, node monitoring |
| Pivot qua control plane | ServiceAccount gọi resource/verb trước đây ít dùng | Kubernetes audit, RBAC review |
| Truyền dữ liệu ra ngoài | DNS và egress tới endpoint không thuộc baseline, traffic tăng đột ngột | DNS logs, network flow, proxy logs |
| Né tránh giám sát | Log bị ngắt đột ngột, agent mất kết nối, thay đổi cấu hình | Monitoring health, immutable audit storage |

### 13.1. Luồng điều tra có căn cứ

```mermaid
flowchart TD
    A["Cảnh báo bất thường"] --> B["Xác minh thời gian, Pod UID, node, image digest"]
    B --> C["Đối chiếu request / process / network / API audit"]
    C --> D{"Có dấu hiệu thực sự bị xâm nhập?"}
    D -->|"Chưa đủ"| E["Giữ bằng chứng, bổ sung quan sát, giảm false positive"]
    D -->|"Có / nghi ngờ mạnh"| F["Cô lập theo runbook, bảo toàn chứng cứ"]
    F --> G["Xác định quyền và ranh giới bị vượt"]
    G --> H["Thu hồi credential, sửa nguyên nhân, tái triển khai sạch"]
    H --> I["Kiểm chứng không còn đường tấn công và cập nhật detection"]
```

**Ví dụ:** process của `checkout-api` đột nhiên kết nối Kubernetes API. Tín hiệu này có thể do thay đổi chức năng hợp lệ, nhưng nếu ứng dụng theo thiết kế **không cần** Kubernetes API, nó đáng điều tra. Cần nối được log của process, DNS/network và Kubernetes audit theo timestamp, Pod UID, ServiceAccount; chỉ một luồng mạng đơn lẻ chưa đủ chứng minh attacker đã chiếm quyền.

### 13.2. Những hạn chế thường gặp

- Container có vòng đời ngắn: log và filesystem tạm có thể biến mất sau khi Pod bị thay thế.
- Nhiều workload không có shell hoặc công cụ chẩn đoán: không vì thế mà bật quyền cao hay rebuild image production chỉ để điều tra.
- Runtime alert cần baseline: trình biên dịch, sidecar, agent kiểm tra sức khỏe hoặc job vận hành có thể tạo hành vi giống cảnh báo.
- Log ứng dụng và log từ node/cluster có mức tin cậy khác nhau: nếu process đã bị chiếm, một phần log có thể không đầy đủ.
- Việc quan sát network egress không đồng nghĩa đã biết **dữ liệu** nào bị gửi; cần điều tra thêm theo quy trình bảo vệ dữ liệu.

## 14. Ứng phó khi nghi ngờ nâng quyền hoặc thoát container

Ứng phó cần dựa trên **phạm vi ảnh hưởng thực tế**, đồng thời bảo toàn bằng chứng và chặn mở rộng sự cố. Với tình huống có dấu hiệu quyền host/kernel bị ảnh hưởng, quy trình phải nghiêm ngặt hơn so với lỗi ứng dụng chưa xâm nhập host.

### 14.1. Quy trình theo giai đoạn

| Bước | Hành động ưu tiên | Lý do |
|---|---|---|
| **1. Xác nhận và phân loại** | Xác định affected Pod UID, namespace, node, image digest, timestamp, identity | Tránh nhầm container trùng tên/tạo lại; tạo mốc đối chiếu |
| **2. Thu giữ bằng chứng dễ mất** | Thu app/runtime/audit logs, process/network metadata, trạng thái mount và cấu hình | Workload tạm thời dễ biến mất; giữ chain of custody theo chính sách |
| **3. Khoanh vùng** | Chặn ingress/egress hoặc cô lập workload/node theo runbook; giới hạn IAM/RBAC | Giảm nguy cơ mở rộng mà vẫn cân nhắc dịch vụ |
| **4. Thu hồi quyền bị lộ** | Rotate token, secret, key, CI/registry credentials liên quan; vô hiệu hóa quyền dư | Attacker có thể vẫn truy cập bằng credential dù Pod đã bị xóa |
| **5. Xác định nguyên nhân gốc** | Kiểm tra lỗ hổng ứng dụng, hostPath/socket, privileged, kernel/runtime, admission | Tránh sửa triệu chứng mà bỏ đường truy cập |
| **6. Khôi phục từ nguồn tin cậy** | Rebuild/redeploy image đã xác minh; khi nghi host bị chiếm, cân nhắc thay node từ image sạch | Không tin cậy host/workload nghi đã bị kiểm soát |
| **7. Kiểm chứng và hậu kiểm** | Kiểm tra lại quyền, kết nối, audit, version, policy; bổ sung test/detection | Bảo đảm giảm rủi ro tái diễn |

**Lưu ý vận hành:** xóa ngay Pod có thể làm mất chứng cứ trong memory/process. Thứ tự thu thập và cô lập phải được quyết định theo mức độ nghiêm trọng, tốc độ lan rộng và runbook của tổ chức. Khi node có thể bị chiếm quyền, không dựa hoàn toàn vào telemetry hay binary trên node đó để khẳng định sạch.

### 14.2. Phạm vi điều tra theo đường đi

- **Chỉ lỗi ứng dụng trong Pod:** kiểm tra dữ liệu/secret đã truy cập, volume, outbound network, image, log và RBAC của workload.
- **Nghi đọc socket runtime hoặc host mount:** mở rộng điều tra sang node, các container cùng node, daemon activity, filesystem, host credentials.
- **Nghi lạm dụng Kubernetes ServiceAccount:** truy vết toàn bộ API calls và tài nguyên trong phạm vi quyền được cấp, kiểm tra khả năng tạo workload hoặc truy cập Secret khác.
- **Nghi lỗi kernel/runtime:** bảo toàn bằng chứng node, đối chiếu advisory/patch, điều tra tất cả workload có thể bị ảnh hưởng, xem xét tái tạo node tin cậy.

Một bản báo cáo tốt ghi rõ **điều đã quan sát**, **giả thuyết chưa xác nhận**, **bằng chứng còn thiếu** và **biện pháp đã áp dụng**.

## 15. Bài thực hành threat modeling theo tình huống

### 15.1. Bài A — Vẽ chuỗi tấn công và nêu điều kiện cần

**Đề:** một web API public chạy trong Pod `api`, UID 10001. Scanner báo thư viện xử lý dữ liệu có CVE; Pod không mount hostPath, không có runtime socket; service account không được mount; network egress chỉ được phép tới DB nội bộ.

**Yêu cầu:**

1. Xác định điểm vào, tài sản và ranh giới tin cậy.
2. Nêu điều kiện cần trước khi kết luận CVE có thể bị khai thác.
3. Giả sử có RCE trong application process, tác động trực tiếp và giới hạn là gì?
4. Nêu ba biện pháp giảm ảnh hưởng và cách kiểm chứng.

**Gợi ý đáp án:** scanner xác nhận thành phần cần đánh giá, không tự chứng minh RCE. Nếu exploitability được chứng minh, attacker có quyền process ứng dụng và có thể truy cập dữ liệu DB theo credential được cấp. Chưa có bằng chứng host breakout hay Kubernetes API pivot. Nên vá thư viện, bảo vệ credential/DB permissions, duy trì non-root/capability tối thiểu và giới hạn egress. Kiểm tra qua deployment manifest, runtime state, DB IAM và telemetry.

### 15.2. Bài B — Phát hiện ranh giới yếu trong Pod spec

**Đề:** một Pod nội bộ được triển khai bằng cấu hình rút gọn dưới đây. Đây là **anti-pattern để phân tích trên giấy**, không sử dụng trực tiếp trên cluster:

```yaml
# CHỈ ĐỂ REVIEW: cấu hình có rủi ro cao
spec:
  hostPID: true
  containers:
    - name: importer
      image: registry.example.invalid/importer:latest
      securityContext:
        privileged: true
      volumeMounts:
        - name: host-data
          mountPath: /host-data
  volumes:
    - name: host-data
      hostPath:
        path: /var
```

**Yêu cầu:** xác định tối thiểu năm vấn đề có thể kiểm tra:

- `hostPID` chia sẻ PID namespace với host: cần lý do?
- `privileged` làm nới lỏng đáng kể cô lập và quyền: có thể loại bỏ?
- `hostPath: /var` quá rộng, có thể chứa dữ liệu nhạy cảm của node: có thể thay volume thích hợp?
- Không có `readOnly: true` cho host mount: ghi host liệu có cần?
- Tag `latest` không bảo đảm artifact cố định: có cần pin digest/xác minh image?
- Thiếu identity/permission/egress/audit context: cần xem đầy đủ Pod, policy và phiên bản runtime.

**Yêu cầu phụ:** viết một bảng *rủi ro → điều kiện thực tế → kiểm soát → phép thử xác minh*; tránh kết luận *“đã thoát container”* khi chưa có bằng chứng.

### 15.3. Bài C — Điều tra log và chia nhánh giả thuyết

**Đề:** ở `09:20`, Ingress ghi nhận request bất thường vào `checkout-api`. Ở `09:21`, runtime alert cho thấy process ứng dụng tạo child process lạ. `09:22`, Kubernetes audit ghi lại ServiceAccount `shop/checkout` đọc các object trước đây không thường truy cập.

**Yêu cầu:**

1. Liệt kê ba giả thuyết có thể kiểm chứng.
2. Nêu năm nguồn bằng chứng cần thu.
3. Xác định phạm vi quyền tối đa có thể kết luận chỉ từ dữ kiện ban đầu.
4. Đề xuất hành động khoanh vùng và credential response.

**Gợi ý:** có thể là khai thác ứng dụng + sử dụng token; cũng có thể là thay đổi hợp lệ, hoặc các sự kiện không liên quan. Thu request log, process tree, Pod spec/UID/image digest, kube audit, RBAC và network telemetry. Chưa có bằng chứng về host escape. Nếu xác nhận bị xâm nhập, cô lập theo runbook, thu bằng chứng dễ mất, thu hồi credential liên quan và vá nguyên nhân.

### 15.4. Bài D — Kiểm chứng cấu hình hardened trong lab

Dùng ví dụ Pod `hardened-example` ở mục 11.2 trên namespace lab đã tạo sẵn và được phép sử dụng.

1. Đọc manifest, chỉ ra vị trí của `automountServiceAccountToken`, `securityContext` ở Pod/container và resource limits.
2. Trên môi trường thử nghiệm, xác nhận cấu hình áp dụng bằng `kubectl get pod -o yaml` và `kubectl describe pod`.
3. Xem `id` và `/proc/self/status` bằng phương thức quan sát được phép; đối chiếu runtime với khai báo.
4. Giải thích vì sao Pod này vẫn cần vá image, bảo vệ registry, network segmentation và runtime monitoring.
5. Ghi lại kết quả kiểm chứng, sai khác quan sát và cách khắc phục, không thay đổi policy của cluster production.

**Tiêu chí đạt:** có bằng chứng cấu hình áp dụng, mô tả chính xác ranh giới được bảo vệ và nêu ít nhất hai loại rủi ro còn lại dù Pod đã được harden.

## 16. Những nhầm lẫn phổ biến trong phân tích nâng quyền và escape

| Nhận định sai hoặc thiếu | Diễn giải chính xác hơn |
|---|---|
| “Ứng dụng có RCE tức là đã root host.” | RCE ban đầu chạy với danh tính/khả năng của process bị ảnh hưởng; cần điều kiện để mở rộng quyền. |
| “Container có root là đã thoát container.” | UID 0 trong container phải được đánh giá theo namespace mapping, capability, mount và policy. |
| “Mọi CVE trong image đều dẫn tới escape.” | Phải xác định thành phần, code path, exploit preconditions, môi trường và bản vá. |
| “Không publish port nên không thể bị tấn công.” | Vẫn có traffic nội bộ, egress, image supply-chain và credential/API attack path. |
| “Read-only root filesystem là đủ.” | Volume, memory, network, secret và process quyền rộng vẫn tồn tại. |
| “Có NetworkPolicy YAML nghĩa traffic đã bị chặn.” | Phụ thuộc CNI thực thi, policy selector và kiểm thử đường truyền. |
| “Không mount Docker socket nghĩa chắc chắn không có quyền host.” | Còn các host mounts, host namespaces, devices, kernel/runtime vulnerabilities. |
| “Quét image xanh nghĩa workload an toàn.” | Scanner không thay được kiểm tra quyền runtime, RBAC, ingress/egress và identity. |
| “Có bất thường là chắc chắn bị tấn công.” | Alert cần đối chiếu baseline, timestamp, tác nhân và bằng chứng liên quan. |
| “Xóa Pod là kết thúc sự cố.” | Credential, node, registry artifact và các workload khác có thể còn bị ảnh hưởng. |

## 17. Checklist review một kịch bản tấn công container

Trước khi kết luận mức rủi ro hoặc chuyển sang bài sâu hơn, hãy đánh dấu từng mục có **bằng chứng**:

- [ ] Đã xác định asset, owner và luồng dữ liệu của ứng dụng.
- [ ] Đã tách biệt **foothold**, **nâng quyền nội bộ**, **host impact** và **cluster/cloud pivot**.
- [ ] Đã nêu ranh giới tin cậy bị vượt và **điều kiện cần** cho mỗi bước.
- [ ] Đã xác minh image, dependency, digest, runtime/kernel version cần đánh giá.
- [ ] Đã xác minh user, capabilities, seccomp, LSM, rootfs, namespaces và mounts.
- [ ] Đã kiểm tra privileged, hostPath, runtime socket, host namespaces và workload đặc biệt.
- [ ] Đã kiểm tra ServiceAccount token, RBAC, IAM và network egress.
- [ ] Đã xác định điểm có thể chặn bằng build security, admission, runtime hardening hoặc network policy.
- [ ] Đã gắn telemetry với từng giai đoạn: app, process, file, network, API và node.
- [ ] Đã có runbook thu thập bằng chứng, cô lập, rotate credentials và khôi phục sạch.
- [ ] Đã mô tả rủi ro còn lại và cách kiểm chứng biện pháp khắc phục.
- [ ] Đã phân biệt dữ kiện quan sát với giả thuyết chưa chứng minh.

### Câu hỏi tự kiểm tra

1. **Có RCE trong Pod UID 10001, có đồng nghĩa escape không?** Không. Foothold là quyền của process UID 10001; phải kiểm tra thêm điều kiện nâng quyền và ranh giới host/cluster.
2. **Tại sao mount runtime socket là rủi ro lớn?** Vì API phía sau socket có thể mang quyền điều hành runtime/host cao hơn nhiều so với user ứng dụng.
3. **Thoát container qua kernel khác gì truy cập hostPath?** Một bên lợi dụng lỗi vượt cơ chế cô lập; bên kia tận dụng tài nguyên host đã được cấp qua cấu hình. Có thể gây hậu quả giống nhau nhưng nguyên nhân và cách sửa khác nhau.
4. **Tại sao quyền Kubernetes API là đường pivot riêng?** Credential hợp lệ có thể cho phép đọc dữ liệu/tạo workload khác theo RBAC mà không cần tác động kernel host.
5. **Scanner báo CVE nghiêm trọng thì cần xác minh gì?** Version/patch, code path, reachable attack surface, quyền thực tế, preconditions và khả năng giảm thiểu.
6. **Khi nghi node bị chiếm, vì sao chỉ restart Pod chưa đủ?** Host, credential, runtime state và workload cùng node có thể đã bị ảnh hưởng; cần điều tra và khôi phục node đáng tin cậy.
7. **Điều gì chứng minh Pod đã áp dụng `securityContext` mong muốn?** Cấu hình được admit và chạy thực, trạng thái process/runtime, policy có hiệu lực và bằng chứng kiểm thử tương ứng.

## 18. Tài liệu tra cứu

Những nguồn dưới đây giúp kiểm tra thêm khái niệm và cập nhật khuyến cáo theo phiên bản thực tế:

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): rủi ro và thực hành bảo vệ container.
- [MITRE ATT&CK — Escape to Host (T1611)](https://attack.mitre.org/techniques/T1611/): phân loại hành vi tấn công liên quan vượt ranh giới host.
- [Docker Engine — Docker security](https://docs.docker.com/engine/security/): daemon, namespaces, capabilities và các lớp bảo vệ.
- [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): giảm quyền chạy daemon và container.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): cấu hình quyền và cơ chế runtime.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): các profile Privileged, Baseline, Restricted.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): kiểm soát ingress/egress và yêu cầu network plugin hỗ trợ.
- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): giới hạn thao tác API.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): nguồn bằng chứng cho hành động trên Kubernetes API.
- [Linux capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) và [namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): nền tảng kernel và quyền tiến trình.

**Điểm chuyển tiếp:** một kịch bản nguy hiểm cần được chứng minh bằng **đường đi đầy đủ, điều kiện thật và bằng chứng kỹ thuật**. Khi đã xác định được attacker bắt đầu từ đâu, cần quyền gì để vượt từng ranh giới và các lớp nào có thể chặn hoặc phát hiện, người học đã có nền tảng để thiết kế image an toàn, giới hạn Linux privileges, bảo vệ secrets/registry, áp chính sách Kubernetes và xây dựng quy trình giám sát – ứng phó sự cố trong DEVSECOPS_CONTAINER_SECURITY.

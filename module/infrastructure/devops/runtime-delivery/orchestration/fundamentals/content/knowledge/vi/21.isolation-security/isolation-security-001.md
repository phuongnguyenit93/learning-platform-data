# Phân biệt cô lập tiến trình bằng container với ranh giới máy ảo

Container và máy ảo (Virtual Machine - VM) đều giúp chạy nhiều workload trên cùng hạ tầng, nhưng chúng tạo ranh giới cô lập ở những lớp khác nhau. Container cô lập tiến trình bằng các tính năng của hệ điều hành như namespaces, cgroups, capabilities và bộ lọc system call. Các container trên cùng host thường dùng chung kernel của host. VM ảo hóa phần cứng và chạy một hệ điều hành khách với kernel riêng; hypervisor phân chia CPU, memory, thiết bị và vùng thực thi giữa các VM.

Sự khác biệt này ảnh hưởng trực tiếp đến mô hình đe dọa, mức độ tin cậy giữa workload, chi phí tài nguyên và cách vận hành cluster. Container thường khởi động nhanh, đóng gói ứng dụng gọn và phù hợp với việc triển khai dày đặc. VM cung cấp một ranh giới kernel riêng mạnh hơn cho nhiều tình huống cần cô lập workload không tin cậy. Hai mô hình cũng có thể kết hợp: node Kubernetes thường là VM, bên trong VM chạy container; hoặc runtime sandbox có thể đặt Pod trong một microVM.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, hiểu đúng ranh giới container và VM giúp người học lựa chọn mức cô lập phù hợp, nhận diện cấu hình làm suy yếu bảo mật, và thiết kế workload an toàn trên cluster có nhiều ứng dụng hoặc nhiều nhóm người dùng.

## 1. Container và VM cô lập ở lớp nào?

Container Linux thường là một hoặc nhiều tiến trình được chạy trong môi trường có góc nhìn tài nguyên bị giới hạn. Runtime thiết lập namespace, cgroup, filesystem và các chính sách bảo mật rồi khởi chạy tiến trình ứng dụng. Tiến trình nhìn thấy một phần hệ thống như hostname, process tree, network interface và filesystem riêng, nhưng các system call vẫn được xử lý bởi kernel host.

VM được hypervisor cung cấp phần cứng ảo như vCPU, RAM, disk và NIC. Hệ điều hành khách khởi động kernel riêng và quản lý các tiến trình bên trong VM. Hypervisor kiểm soát việc truy cập phần cứng vật lý và tách vùng bộ nhớ giữa các máy ảo.

~~~mermaid
flowchart TB
    subgraph C["Container trên cùng host"]
      K["Host Linux kernel"]
      C1["Container A: process + namespaces + cgroups"]
      C2["Container B: process + namespaces + cgroups"]
      C1 --> K
      C2 --> K
    end
    subgraph V["Máy ảo trên hypervisor"]
      H["Hypervisor"]
      V1["VM A: guest kernel + processes"]
      V2["VM B: guest kernel + processes"]
      V1 --> H
      V2 --> H
    end
    HW["CPU / RAM / Storage / Network vật lý"]
    K --> HW
    H --> HW
~~~

Trong sơ đồ container, cả hai workload dùng chung một kernel. Trong sơ đồ VM, mỗi guest có kernel riêng và truy cập phần cứng ảo thông qua hypervisor. Điều đó không có nghĩa VM không thể bị tấn công hoặc container luôn không an toàn; nó cho thấy điểm phải tin cậy và lớp cần bảo vệ khác nhau.

### 1.1. Container không phải một máy ảo nhỏ

Một image container thường chứa filesystem user space: ứng dụng, thư viện, binary và cấu hình cần thiết. Nó không chứa một kernel độc lập được khởi động cho mỗi container. Khi chạy container, runtime tạo một tiến trình trên host và thiết lập môi trường cô lập quanh tiến trình đó.

Vì dùng chung kernel, container thường có:

- Thời gian khởi động thấp và ít overhead hơn một VM đầy đủ.
- Mật độ workload cao trên cùng node.
- Cùng khả năng system call và kernel behavior với host, trong giới hạn policy.
- Phụ thuộc vào kernel host và cấu hình runtime.
- Ranh giới bảo mật chịu ảnh hưởng từ kernel, runtime, quyền container và các mount được cấp.

Nếu kernel host có lỗ hổng cho phép thoát khỏi namespace hoặc nâng quyền, nhiều container trên cùng kernel có thể chịu ảnh hưởng. Việc một container có filesystem riêng không tạo ra kernel riêng.

### 1.2. VM không chỉ là một process có giới hạn

VM cung cấp môi trường phần cứng ảo và guest kernel. Một tiến trình bên trong VM tương tác với guest kernel; hypervisor chịu trách nhiệm phân tách VM với host và VM khác.

VM thường phù hợp khi cần:

- Chạy hệ điều hành hoặc kernel khác với host.
- Tách workload có mức độ tin cậy thấp khỏi kernel host.
- Hỗ trợ ứng dụng cần quyền kernel hoặc driver riêng.
- Tạo ranh giới tenant mạnh hơn giữa các nhóm workload.
- Thực thi phần mềm không thể dễ dàng đóng gói theo mô hình container thông thường.

VM có overhead cho guest OS, memory, thiết bị ảo và quản trị vòng đời máy. Hypervisor, firmware, thiết bị ảo và cấu hình mạng vẫn cần được bảo vệ; lỗi hypervisor hoặc cấu hình sai vẫn có thể làm suy yếu ranh giới.

## 2. So sánh container và máy ảo

| Tiêu chí | Container | Máy ảo |
|---|---|---|
| Đơn vị cô lập chính | Tiến trình và nhóm tiến trình | Máy tính ảo với guest OS |
| Kernel | Dùng chung kernel host trong mô hình container Linux thông thường | Mỗi VM chạy guest kernel riêng |
| Lớp điều khiển | Container runtime và kernel host | Hypervisor và guest OS |
| Filesystem | Image layers và writable layer/mount | Virtual disk và filesystem của guest |
| Tài nguyên | cgroups, scheduler, quota và policy của host | vCPU, RAM, disk, NIC ảo được hypervisor cấp |
| Thời gian khởi động | Thường nhanh | Thường lâu hơn vì khởi động guest OS; microVM có thể rút ngắn |
| Mật độ | Thường cao | Thường thấp hơn do overhead guest |
| Kernel tùy chỉnh | Không thể có kernel riêng cho từng container thông thường | Có thể chọn kernel/OS guest riêng |
| Ranh giới bảo mật | Phụ thuộc vào kernel host và các lớp hardening | Có ranh giới hypervisor/guest kernel mạnh hơn trong nhiều mô hình |
| Trường hợp phù hợp | Ứng dụng tin cậy tương đối, triển khai nhanh, scale dày đặc | Tenant không tin cậy, yêu cầu kernel riêng, workload cần cô lập mạnh hơn |

Các so sánh này mang tính khái quát. Runtime sandbox như gVisor hoặc Kata Containers có thể bổ sung ranh giới giữa container và host; microVM có thể có thời gian khởi động và footprint nhỏ hơn VM truyền thống. Cần đánh giá cấu hình thực tế thay vì chỉ dựa vào tên công nghệ.

## 3. Các cơ chế Linux tạo ranh giới cho container

Container Linux dựa vào nhiều tính năng kernel. Không có một tính năng đơn lẻ nào biến tiến trình thành một sandbox hoàn chỉnh. Các lớp này phối hợp để giới hạn góc nhìn, tài nguyên và quyền của tiến trình.

### 3.1. Namespaces: giới hạn những gì tiến trình nhìn thấy

Namespace tạo ra các góc nhìn riêng cho nhóm tiến trình. Những namespace thường gặp:

| Namespace | Góc nhìn được cô lập | Ví dụ |
|---|---|---|
| PID | Process ID và process tree | Tiến trình trong container không mặc định nhìn thấy toàn bộ process trên host. |
| Mount | Mount point và filesystem view | Container có root filesystem riêng và các mount được cấp. |
| Network | Network interface, route, port và network stack | Container có interface và địa chỉ mạng riêng theo cấu hình runtime. |
| IPC | Một số cơ chế giao tiếp liên tiến trình | Shared memory và message queue có phạm vi namespace. |
| UTS | Hostname và domain name | Container có hostname riêng. |
| User | User ID và group ID | UID 0 trong container có thể được ánh xạ sang UID không đặc quyền trên host. |
| Cgroup | Góc nhìn về cgroup hierarchy | Tiến trình có thể thấy phạm vi cgroup được cấp. |
| Time | Một số clock của kernel | Có thể tạo góc nhìn clock riêng trên kernel hỗ trợ. |

Namespaces giới hạn góc nhìn của tiến trình. Chúng không tự giới hạn CPU hoặc memory; đó là nhiệm vụ chủ yếu của cgroups. Chúng cũng không tự lọc mọi system call hay loại bỏ lỗ hổng kernel.

Một tiến trình có thể bị giới hạn PID namespace nhưng vẫn gây hại nếu được cấp quyền truy cập host filesystem, thiết bị hoặc socket quản trị. Cần xem xét toàn bộ cấu hình, không chỉ kiểm tra container có namespace riêng hay không.

### 3.2. Cgroups: accounting và giới hạn tài nguyên

Control groups (cgroups) cho phép kernel tổ chức tiến trình thành nhóm và theo dõi hoặc giới hạn mức sử dụng tài nguyên. Các controller phổ biến quản lý:

- CPU time và phân phối CPU khi có contention.
- Memory usage và giới hạn memory.
- Số lượng process/thread thông qua pids controller.
- I/O cho block device theo khả năng kernel và filesystem.
- Một số tài nguyên khác tùy phiên bản cgroups và cấu hình.

Trong Kubernetes, requests và limits được chuyển thành cấu hình tài nguyên mà kubelet/runtime áp dụng qua cgroups. Requests chủ yếu phục vụ scheduling và phân phối tương đối khi contention; limits đặt giới hạn runtime cho các tài nguyên có hỗ trợ.

Cgroups không phải ranh giới bảo mật đầy đủ. Chúng giúp ngăn một workload tiêu thụ hết tài nguyên của node, nhưng không tự ngăn workload gọi system call nguy hiểm hoặc truy cập dữ liệu mà mount/permission đã cho phép.

### 3.3. Capabilities: chia nhỏ quyền đặc biệt của root

Linux capabilities chia quyền đặc biệt truyền thống của root thành các quyền riêng. Container chạy với UID 0 vẫn có thể bị giới hạn capabilities. Ví dụ, CAP_NET_ADMIN cho phép một số thao tác quản trị network; CAP_SYS_ADMIN có phạm vi rất rộng và thường được xem là quyền nhạy cảm.

Một cấu hình an toàn thường bắt đầu bằng việc loại bỏ capabilities không cần thiết, sau đó chỉ thêm lại quyền cụ thể nếu ứng dụng thực sự cần. Không nên cấp toàn bộ capabilities chỉ để tránh lỗi permission mà chưa xác định thao tác nào cần quyền đó.

### 3.4. Seccomp: lọc system call

Seccomp cho phép giới hạn system call mà tiến trình có thể gọi. Một profile có thể chặn hoặc giới hạn những system call không cần cho ứng dụng, giảm bề mặt tấn công nếu tiến trình hoặc thư viện bị khai thác.

Kubernetes hỗ trợ cấu hình seccomp profile ở Pod hoặc container. Profile RuntimeDefault dùng profile mặc định do runtime cung cấp; Localhost cho phép tham chiếu profile được cài đặt trên node theo cấu hình runtime. RuntimeDefault là điểm khởi đầu hữu ích, nhưng không thay thế việc cập nhật kernel/runtime và kiểm soát quyền.

### 3.5. LSM: kiểm soát truy cập bắt buộc

Linux Security Modules cung cấp cơ chế kiểm soát truy cập bổ sung, chẳng hạn:

- **AppArmor:** áp dụng profile giới hạn file, capability và hành vi tiến trình theo policy.
- **SELinux:** áp dụng nhãn và policy kiểm soát truy cập theo ngữ cảnh.
- Các LSM khác tùy hệ điều hành và cấu hình host.

LSM có thể giới hạn một tiến trình ngay cả khi quyền Unix truyền thống cho phép thao tác đó. Tuy nhiên, policy phải được triển khai và kiểm thử; profile quá rộng không tạo được bảo vệ có ý nghĩa, còn profile quá chặt có thể làm ứng dụng lỗi khi truy cập file hoặc socket cần thiết.

### 3.6. User namespaces và rootless container

User namespace ánh xạ UID/GID bên trong container sang UID/GID khác trên host. Nhờ vậy, tiến trình nhìn thấy mình là root trong namespace nhưng có thể không có quyền root tương ứng trên host.

Rootless container chạy runtime hoặc container workload dưới user không đặc quyền, tùy kiến trúc. Điều này giảm tác động của một số lỗi trong runtime hoặc ứng dụng. Tuy nhiên, rootless có giới hạn về network, storage, cgroup delegation và quyền thiết bị tùy môi trường; không phải workload nào cũng chạy được mà không điều chỉnh.

## 4. Filesystem và network cũng là một phần của ranh giới

### 4.1. Filesystem isolation

Container runtime thường kết hợp image layers chỉ đọc với writable layer riêng và các volume mount. Mount namespace giúp tiến trình nhìn thấy filesystem tree được cấu hình cho container.

Các biện pháp hardening thường dùng:

- Dùng image tối giản và chỉ chứa file cần thiết.
- Đặt root filesystem ở chế độ read-only nếu ứng dụng cho phép.
- Mount writable volume riêng cho thư mục cần ghi.
- Không mount host root hoặc thư mục nhạy cảm của node.
- Tránh chia sẻ socket quản trị của container runtime với workload.
- Giới hạn quyền đọc/ghi của volume và user trong container.

Mount host path có thể phá ranh giới cô lập nếu container được cấp đường dẫn nhạy cảm. Đặc biệt, mount socket container runtime hoặc đường dẫn quản trị node có thể cho workload quyền điều khiển các container khác hoặc host, tùy quyền socket.

### 4.2. Network isolation

Network namespace tạo network stack riêng cho container. CNI plugin cấu hình interface, route và kết nối Pod với mạng cluster. NetworkPolicy có thể giới hạn traffic vào/ra Pod nếu CNI hỗ trợ policy.

NetworkPolicy kiểm soát luồng mạng; nó không tạo guest kernel riêng và không thay thế process isolation. Một Pod có thể bị chặn kết nối đến database nhưng vẫn chia sẻ kernel với các Pod khác trên cùng node.

Trong cùng Pod, các container chia sẻ network namespace và có thể liên lạc qua localhost. Vì vậy, chỉ đặt hai container trong cùng Pod khi chúng thuộc cùng ranh giới tin cậy và thực sự cần phối hợp vòng đời hoặc network identity.

## 5. Container trong Kubernetes: Pod và Namespace không phải VM

### 5.1. Pod là đơn vị scheduling, không phải một kernel riêng

Kubernetes schedule Pod lên node. Các container trong một Pod thường chia sẻ network namespace, địa chỉ IP và port space; chúng có thể chia sẻ volume được khai báo. Nếu bật shareProcessNamespace, các container trong Pod cũng có thể nhìn thấy process của nhau theo cấu hình đó.

Pod giúp nhóm các container có quan hệ chặt chẽ, ví dụ ứng dụng và sidecar proxy. Nó không tạo một kernel riêng cho mỗi container. Các Pod trên cùng node vẫn sử dụng kernel của node đó trong mô hình runtime thông thường.

Vì vậy, không nên đặt workload của hai tenant không tin cậy vào cùng Pod. Cũng không nên xem sidecar là một ranh giới bảo mật hoàn toàn tách biệt với ứng dụng chính.

### 5.2. Kubernetes Namespace là ranh giới quản trị logic

Kubernetes Namespace nhóm các API object như Pod, Service, ConfigMap và Secret. Nó giúp áp dụng RBAC, ResourceQuota, LimitRange và một số policy theo phạm vi namespace.

Kubernetes Namespace không tương đương Linux namespace. Việc tạo hai namespace không đồng nghĩa tạo hai kernel hoặc hai vùng bộ nhớ vật lý riêng. Nếu hai Pod ở hai namespace chạy trên cùng node, chúng vẫn dùng chung kernel host trong runtime thông thường.

Để tạo ranh giới tenant, cần kết hợp:

- RBAC để giới hạn ai có thể tạo/sửa/xem tài nguyên.
- Pod Security Admission để áp dụng Pod Security Standards.
- NetworkPolicy để giới hạn traffic.
- ResourceQuota và LimitRange để giới hạn tài nguyên.
- Secrets encryption, quyền truy cập và audit.
- Node isolation hoặc sandboxed runtime khi threat model yêu cầu.

### 5.3. Những cấu hình có thể làm yếu ranh giới container

Một số cấu hình cần được xem xét đặc biệt:

| Cấu hình | Rủi ro |
|---|---|
| privileged: true | Cấp nhiều quyền đặc biệt và làm giảm hiệu lực của một số cơ chế cô lập. |
| hostPID: true | Cho phép Pod dùng PID namespace của host. |
| hostNetwork: true | Dùng network namespace của host, mở rộng phạm vi truy cập network. |
| hostIPC: true | Chia sẻ IPC namespace của host. |
| hostPath nhạy cảm | Có thể đọc/ghi filesystem của node. |
| Mount runtime socket | Có thể trao quyền điều khiển container runtime hoặc workload khác. |
| Capabilities rộng như SYS_ADMIN | Tăng đáng kể khả năng thao tác kernel và host. |
| Chạy UID 0 không cần thiết | Tăng hậu quả nếu ứng dụng hoặc runtime bị khai thác. |
| Tắt seccomp/LSM | Loại bỏ một lớp giới hạn system call hoặc truy cập bắt buộc. |

Không phải mọi workload đều cần cấm tuyệt đối các tính năng này; một số agent hạ tầng có nhu cầu đặc biệt. Tuy nhiên, cần có lý do, phạm vi và node placement rõ ràng, cùng quy trình review và giám sát.

## 6. Ví dụ hardening một Pod container thông thường

Ví dụ dưới đây minh họa một worker không cần quyền quản trị node, không cần ghi vào root filesystem và không cần tự động nhận ServiceAccount token:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: isolated-worker
  namespace: batch
spec:
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: example/worker:1.0
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: 250m
          memory: 256Mi
        limits:
          cpu: "1"
          memory: 512Mi
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 128Mi
~~~

Cấu hình này minh họa các nguyên tắc:

- Chạy bằng UID không phải root.
- Không cho tiến trình tự nâng quyền qua cơ chế như setuid.
- Loại bỏ capabilities không cần thiết.
- Dùng seccomp profile mặc định của runtime.
- Đặt root filesystem read-only.
- Chỉ cấp vùng ghi tạm có giới hạn.
- Không tự động mount token nếu ứng dụng không cần gọi Kubernetes API.
- Đặt requests/limits để kiểm soát tài nguyên.

Đây không phải cấu hình có thể áp dụng nguyên trạng cho mọi ứng dụng. Ứng dụng cần ghi file khác, bind port đặc biệt hoặc dùng syscall bị profile chặn có thể cần điều chỉnh. Hãy kiểm thử chức năng, quan sát audit/runtime events và chỉ thêm quyền tối thiểu cần thiết.

## 7. Pod Security Standards và admission control

Kubernetes Pod Security Standards định nghĩa các mức policy phổ biến:

- **Privileged:** cho phép nhiều cấu hình có quyền cao, phù hợp một số workload hạ tầng đặc biệt.
- **Baseline:** ngăn nhiều cấu hình nguy hiểm thường gặp nhưng vẫn cho phép một số nhu cầu phổ biến.
- **Restricted:** tập hợp yêu cầu chặt hơn, khuyến khích workload không đặc quyền và hardening.

Pod Security Admission có thể áp dụng policy theo namespace qua label enforce, audit và warn. Ví dụ namespace có thể chọn mức restricted theo phiên bản policy của cluster. Cần đảm bảo workload đáp ứng yêu cầu như non-root, seccomp và capabilities trước khi bật enforce.

Admission policy kiểm tra object khi được tạo hoặc cập nhật. Nó không thay thế việc bảo vệ node, runtime và kernel; cũng không tự khắc phục workload đã chạy với cấu hình nguy hiểm nếu chưa có quy trình cập nhật.

Ngoài Pod Security Admission, cluster có thể dùng admission controller hoặc policy engine để kiểm tra image registry, chữ ký image, hostPath, privileged mode, capabilities và các yêu cầu tổ chức.

## 8. Khi nào container thông thường là đủ, khi nào cần VM?

Lựa chọn phải dựa trên threat model: ai chạy workload, workload có tin cậy không, hậu quả nếu thoát sandbox là gì và dữ liệu nào có thể bị truy cập.

| Tình huống | Mức cô lập thường cân nhắc | Lý do |
|---|---|---|
| Microservice nội bộ do cùng đội phát triển và kiểm soát | Container với hardening, RBAC và NetworkPolicy | Workload có chung mức tin cậy tương đối, cần mật độ và tốc độ triển khai. |
| Batch job từ image đã kiểm duyệt | Container hardening, quota và giới hạn tài nguyên | Code và nguồn image có thể kiểm soát, nhưng cần giới hạn tác động. |
| Plugin do đối tác cung cấp | Sandboxed runtime hoặc VM tùy quyền và dữ liệu được truy cập | Code có nguồn gốc và hành vi khó kiểm soát hơn. |
| Chạy code người dùng gửi lên | VM/microVM hoặc sandbox chuyên dụng | Mã không tin cậy có thể chủ động khai thác kernel/runtime. |
| Nhiều tenant không tin cậy trên cùng cluster | Ranh giới node/VM hoặc sandbox runtime, cộng policy nhiều lớp | Giảm blast radius giữa tenant. |
| Workload cần kernel/driver riêng | VM | Mỗi guest có kernel và OS riêng. |
| Workload yêu cầu latency thấp và mật độ cao, cùng ranh giới tin cậy | Container thông thường | Overhead thấp hơn và tích hợp Kubernetes trực tiếp. |

Không có lựa chọn nào loại bỏ mọi rủi ro. VM cũng cần hardening guest OS, hypervisor patching, network policy, IAM và monitoring. Container vẫn có thể an toàn cho workload production nếu threat model phù hợp và các lớp bảo vệ được cấu hình đúng.

## 9. Sandboxed container runtime và microVM

Có các runtime nhằm tăng mức cô lập so với container dùng trực tiếp kernel host.

### 9.1. gVisor

gVisor cung cấp một lớp kernel-like trong user space để xử lý nhiều system call của ứng dụng. Mục tiêu là giảm số system call đi thẳng vào kernel host, từ đó giảm bề mặt tấn công trực tiếp. Đổi lại, có thể có khác biệt tương thích, overhead và giới hạn với một số syscall hoặc workload.

### 9.2. Kata Containers

Kata Containers chạy workload container bên trong một môi trường máy ảo nhẹ, tạo thêm ranh giới guest kernel/hypervisor giữa workload và host. Cách này tăng mức cô lập nhưng có thể tăng chi phí khởi động, memory và yêu cầu tích hợp hạ tầng.

### 9.3. RuntimeClass trong Kubernetes

RuntimeClass cho phép Pod yêu cầu một runtime handler đã được cấu hình trên node. Ví dụ:

~~~yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandboxed
handler: kata
---
apiVersion: v1
kind: Pod
metadata:
  name: untrusted-plugin
  namespace: plugins
spec:
  runtimeClassName: sandboxed
  containers:
    - name: plugin
      image: example/plugin-runner:1.0
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
~~~

Ví dụ giả định runtime handler tên kata đã được cài đặt và cấu hình trên các node phù hợp. Tên handler, scheduling và overhead thực tế phụ thuộc cluster. RuntimeClass không tự cài runtime hoặc bảo đảm mọi node đều hỗ trợ; nếu node không có handler tương ứng, Pod có thể không chạy được.

Sandboxed runtime bổ sung một lớp cô lập; vẫn cần image hygiene, resource limits, RBAC, NetworkPolicy, secret management và monitoring.

## 10. Container bên trong VM: mô hình kết hợp phổ biến

Trong nhiều môi trường cloud, node Kubernetes thực chất là VM. Trên VM đó, kubelet và container runtime chạy Pod. Khi ấy có hai lớp:

1. Hypervisor cô lập VM với host vật lý và VM khác.
2. Kernel của VM dùng namespaces/cgroups để cô lập các container bên trong.

~~~mermaid
flowchart TB
    P["Cloud physical infrastructure"] --> H["Hypervisor"]
    H --> VM1["Worker VM 1"]
    H --> VM2["Worker VM 2"]
    subgraph W1["Kernel của Worker VM 1"]
      A["Pod A / Container"]
      B["Pod B / Container"]
    end
    subgraph W2["Kernel của Worker VM 2"]
      C["Pod C / Container"]
    end
    VM1 --> W1
    VM2 --> W2
~~~

Mô hình này tận dụng tính linh hoạt của container và ranh giới VM ở tầng node. Tuy nhiên, hai Pod trên cùng worker VM vẫn chia sẻ kernel của VM. Nếu cần cô lập mạnh giữa các Pod không tin cậy, chỉ việc chạy node dưới dạng VM chưa chắc đủ; cần tách node/VM theo tenant hoặc dùng sandbox runtime.

Node pool riêng có thể tăng mức cô lập giữa nhóm workload, nhưng hiệu quả phụ thuộc quyền quản trị node, cách cấp credentials, network và storage. Nếu tenant vẫn có thể tạo Pod privileged hoặc mount hostPath trên node dùng chung, ranh giới dự định có thể bị phá vỡ.

## 11. Các lớp bảo vệ cần kết hợp

Không nên xem container hay VM là một giải pháp bảo mật duy nhất. Một triển khai Kubernetes an toàn thường kết hợp nhiều lớp:

| Lớp | Cơ chế | Mục tiêu |
|---|---|---|
| Image | Minimal image, scan, pin digest, ký và xác minh image | Giảm mã độc, dependency lỗi và thay đổi ngoài dự kiến. |
| Process | Non-root, capabilities drop, seccomp, LSM | Giảm quyền và system call được phép. |
| Kernel/runtime | Patch kernel, runtime và chọn sandbox phù hợp | Giảm rủi ro thoát sandbox và lỗi runtime. |
| Resource | cgroups, requests/limits, quotas | Hạn chế noisy neighbor và cạn tài nguyên. |
| Network | NetworkPolicy, firewall, service identity, mTLS | Giới hạn đường giao tiếp và xác thực service. |
| Identity | ServiceAccount riêng, RBAC least privilege, workload identity | Giới hạn quyền API và dịch vụ ngoài. |
| Storage | Read-only rootfs, volume scope, Secret controls, encryption | Bảo vệ dữ liệu và giảm quyền truy cập host. |
| Admission | Pod Security Admission và policy engine | Ngăn cấu hình nguy hiểm trước khi workload chạy. |
| Node | Node pool, taints/tolerations, patching và access control | Giảm phạm vi ảnh hưởng và bảo vệ host. |
| Observability | Audit, runtime events, logs, metrics và alert | Phát hiện hành vi bất thường và hỗ trợ điều tra. |

Các lớp này bổ sung cho nhau. Ví dụ NetworkPolicy có thể ngăn Pod truy cập API quản trị, nhưng nếu Pod có mount runtime socket thì vẫn có đường điều khiển node qua socket đó. Ngược lại, seccomp có thể giảm system call nhưng không ngăn ứng dụng gửi dữ liệu ra ngoài qua network nếu egress vẫn được phép.

## 12. Mô hình đe dọa và blast radius

Trước khi chọn container hay VM, cần xác định:

- Workload có do tổ chức kiểm soát source và image không?
- Ai có thể triển khai hoặc thay đổi Pod spec?
- Workload có xử lý dữ liệu nhạy cảm không?
- Có tenant hoặc nhóm phát triển không tin cậy chạy chung node không?
- Container có cần host device, host network hoặc quyền kernel không?
- Nếu một workload bị chiếm quyền, nó có thể truy cập những Secret, API hoặc node nào?
- Có thể giới hạn blast radius bằng namespace, node pool hoặc runtime riêng không?

**Blast radius** là phạm vi hệ thống bị ảnh hưởng khi một thành phần bị xâm nhập hoặc gặp lỗi. Một container chạy non-root, không có host mount, có seccomp và NetworkPolicy chặt sẽ có blast radius nhỏ hơn container privileged có quyền truy cập node. VM riêng có thể giảm phạm vi ảnh hưởng giữa tenant, nhưng nếu VM dùng chung credential hoặc database quyền rộng thì dữ liệu vẫn có thể bị truy cập.

Đánh giá cô lập cần nhìn cả khả năng thoát sandbox và quyền hợp lệ mà workload đã được cấp. Một workload không cần thoát container vẫn có thể gây thiệt hại lớn nếu được cấp quyền xóa dữ liệu hoặc đọc Secret rộng.

## 13. Quy trình lựa chọn và triển khai

Một quy trình thực tế có thể đi theo các bước:

1. **Phân loại workload:** nội bộ, đối tác, plugin, code người dùng hoặc batch đã kiểm duyệt.
2. **Xác định dữ liệu và quyền:** Secret, API, volume, device và network mà workload cần.
3. **Chọn ranh giới:** container thông thường, node pool riêng, sandbox runtime hoặc VM/microVM.
4. **Hardening mặc định:** non-root, drop capabilities, seccomp, read-only rootfs, resource limits và token tối thiểu.
5. **Áp dụng policy:** Pod Security Admission, RBAC, NetworkPolicy, ResourceQuota và admission policy.
6. **Kiểm thử chức năng:** xác nhận ứng dụng vẫn chạy với quyền tối thiểu và filesystem/network bị giới hạn.
7. **Kiểm thử cô lập:** xác minh workload không thể nhìn thấy host process, filesystem hoặc endpoint ngoài phạm vi được cấp.
8. **Theo dõi vận hành:** audit, runtime events, OOM, syscall denial, network flows và thay đổi policy.
9. **Cập nhật:** vá kernel, runtime, hypervisor, guest OS và image theo lịch.
10. **Đánh giá lại:** thay đổi threat model khi thêm tenant, plugin hoặc loại workload mới.

Không nên bắt đầu bằng cách cấp privileged rồi tìm cách giảm quyền sau. Hãy bắt đầu từ quyền tối thiểu, ghi nhận lỗi ứng dụng và chỉ nới policy khi có bằng chứng về nhu cầu.

## 14. Kiểm tra cấu hình cô lập trong Kubernetes

Các lệnh sau giúp kiểm tra Pod spec và policy đang áp dụng:

~~~bash
# Xem securityContext của Pod
kubectl get pod isolated-worker -n batch -o yaml

# Xem namespace và nhãn Pod Security Admission
kubectl get namespace batch --show-labels

# Xem RuntimeClass có sẵn
kubectl get runtimeclass

# Xem policy network và quota
kubectl get networkpolicy -n batch
kubectl get resourcequota,limitrange -n batch

# Xem ServiceAccount và quyền RBAC liên quan
kubectl get serviceaccount -n batch
kubectl get role,rolebinding -n batch

# Xem events của Pod
kubectl describe pod isolated-worker -n batch
kubectl get events -n batch --sort-by=.lastTimestamp
~~~

Khi review Pod spec, kiểm tra ít nhất:

- Có chạy UID 0 hay không; nếu có, lý do cụ thể là gì?
- privileged, hostPID, hostNetwork hoặc hostIPC có được bật không?
- Có hostPath hoặc runtime socket mount không?
- Capabilities nào được thêm và vì sao?
- Seccomp profile có được áp dụng không?
- AppArmor/SELinux policy có hiệu lực trên node không?
- Root filesystem có thể read-only không?
- ServiceAccount token có thực sự cần không?
- NetworkPolicy có giới hạn ingress/egress theo nhu cầu không?
- RuntimeClass có đúng với loại workload và node hỗ trợ không?

Kubernetes API chỉ cho biết cấu hình được khai báo. Một số kiểm soát phụ thuộc kernel, container runtime, CNI hoặc LSM trên node. Cần kiểm chứng ở runtime và node, không chỉ đọc YAML rồi kết luận toàn bộ cơ chế đã hoạt động.

## 15. Những hiểu lầm thường gặp

- **“Container là VM nhỏ.”** Container Linux thông thường là tiến trình dùng chung kernel host, được giới hạn bằng namespaces, cgroups và các policy khác.
- **“Mỗi container có kernel riêng.”** Các container trên cùng host dùng chung kernel; image container không mang một kernel độc lập được khởi động cho từng container.
- **“Namespace Kubernetes cô lập kernel.”** Kubernetes Namespace là phạm vi quản trị API object, không phải Linux namespace hoặc VM.
- **“cgroups là cơ chế bảo mật đầy đủ.”** cgroups quản lý và giới hạn tài nguyên; chúng không tự lọc system call hoặc kiểm soát mọi truy cập dữ liệu.
- **“UID 0 trong container luôn là root của host.”** User namespace có thể ánh xạ UID container sang UID không đặc quyền trên host; nhưng không phải cluster nào cũng bật hoặc cấu hình giống nhau.
- **“Chạy non-root là đủ.”** Cần xem capabilities, seccomp, LSM, mount, network, ServiceAccount và quyền node.
- **“Pod riêng nghĩa là ranh giới tenant mạnh.”** Pod có thể chia sẻ kernel với Pod khác trên cùng node; container trong cùng Pod còn chia sẻ network namespace.
- **“VM không thể bị thoát.”** Hypervisor và thiết bị ảo cũng có lỗ hổng; VM cần patching, hardening và policy.
- **“NetworkPolicy thay thế process isolation.”** NetworkPolicy giới hạn traffic, không tạo kernel riêng hoặc ngăn truy cập host filesystem.
- **“Sandbox runtime loại bỏ mọi nhu cầu hardening.”** Runtime sandbox bổ sung lớp cô lập nhưng vẫn cần least privilege, resource controls, image security và monitoring.
- **“Node Kubernetes chạy trên VM nghĩa là mọi Pod đã có VM riêng.”** Nhiều Pod trên cùng worker VM vẫn chia sẻ kernel của VM đó.

## 16. Câu hỏi tự kiểm tra

1. Container Linux và VM tạo ranh giới cô lập ở lớp nào?
2. Vì sao container image không cần chứa kernel riêng?
3. PID, mount, network và user namespace giới hạn những góc nhìn nào?
4. cgroups khác namespaces ở mục tiêu và cách sử dụng như thế nào?
5. Capabilities, seccomp và LSM bổ sung những lớp bảo vệ nào?
6. User namespace giúp giảm rủi ro khi container chạy UID 0 bên trong như thế nào?
7. Kubernetes Namespace khác Linux namespace ở điểm nào?
8. Vì sao Pod có thể chia sẻ network namespace và vì sao điều này ảnh hưởng ranh giới tin cậy?
9. Những cấu hình như privileged, hostPID, hostNetwork và hostPath làm yếu cô lập ra sao?
10. Khi nào nên cân nhắc gVisor, Kata Containers hoặc VM/microVM?
11. Một cluster chạy trên các worker VM có đồng nghĩa mỗi Pod có guest kernel riêng không?
12. Làm thế nào xác minh các policy bảo mật khai báo trong YAML thực sự có hiệu lực trên node?

Container và VM là hai cách cô lập khác nhau, không phải hai mức đóng gói có thể thay thế trực tiếp. Container dùng chung kernel host và dựa vào namespaces, cgroups cùng các lớp quyền để giới hạn tiến trình; VM cung cấp guest kernel riêng qua hypervisor. Kubernetes bổ sung policy ở cấp Pod, namespace, network, identity và runtime, nhưng các lớp đó cần được kết hợp theo threat model. Khi hiểu rõ ranh giới nào đang được tạo và thành phần nào vẫn được chia sẻ, đội ngũ có thể chọn mật độ triển khai phù hợp mà vẫn kiểm soát blast radius của workload.


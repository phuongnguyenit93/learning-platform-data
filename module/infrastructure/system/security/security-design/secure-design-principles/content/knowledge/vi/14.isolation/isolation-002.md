# Process isolation: Cô lập tiến trình trong thiết kế hệ thống an toàn

## 1. Process isolation giải quyết vấn đề gì?

**Process isolation (cô lập tiến trình)** là cách hệ điều hành và kiến trúc ứng dụng giới hạn việc một tiến trình truy cập bộ nhớ, tài nguyên và quyền của tiến trình khác. Mục tiêu bảo mật là nếu một thành phần gặp lỗi hoặc bị chiếm quyền, kẻ tấn công **không mặc nhiên kiểm soát** những thành phần còn lại, dữ liệu của tenant khác hay toàn bộ máy chủ.

Một dịch vụ xử lý tệp do khách hàng tải lên là ví dụ điển hình. Các tệp có thể chứa cấu trúc bất thường khiến thư viện giải mã hình ảnh hoặc chuyển đổi tài liệu bị lỗi. Nếu bộ xử lý chạy **trong cùng tiến trình** với API, sử dụng chung khóa bí mật và có quyền truy cập database production, một lỗi trong parser có thể ảnh hưởng trực tiếp đến các tài sản đó. Tách tác vụ ra một tiến trình có quyền rất hẹp, đặt trong môi trường có kiểm soát, giúp giới hạn phạm vi thiệt hại.

Tuy nhiên, **tạo tiến trình riêng không tự biến nó thành sandbox an toàn**. Hai tiến trình có thể vẫn chạy cùng danh tính hệ điều hành, đọc cùng thư mục, dùng chung mạng hoặc cùng có quyền truy cập secret. Khi đó ranh giới tồn tại về mặt kỹ thuật nhưng không bảo vệ những tài sản cần thiết.

Trong module **Secure Design Principles**, process isolation được vận dụng cùng:

- **Least privilege:** mỗi tiến trình chỉ có danh tính, system call, file, network và tài nguyên cần thiết.
- **Secure by default:** tác vụ mới không tự có quyền root, truy cập mạng toàn cục hay mount dữ liệu nhạy cảm.
- **Defense in depth:** kết hợp bảo vệ bộ nhớ của OS với phân quyền file, chính sách hệ thống, mạng và kiểm soát nghiệp vụ.
- **Fail securely:** khi sandbox, policy hoặc bước xác minh thất bại, không chuyển tác vụ sang chạy với quyền rộng hơn.
- **Giảm attack surface:** tiến trình xử lý dữ liệu không đáng tin không tiếp xúc các API điều khiển hạ tầng hoặc secret không liên quan.
- **Đánh giá trust boundary:** xác định ranh giới giữa request bên ngoài, tiến trình có ít quyền và thành phần có đặc quyền cao.

Sau bài học, người học có thể nhận biết **isolation boundary thực tế**, chọn mức cô lập theo threat model, thiết kế một worker an toàn hơn, và viết các phép thử kiểm chứng trước khi triển khai.

## 2. Một tiến trình được hệ điều hành cô lập những gì?

Tiến trình (*process*) là một thực thể thực thi có không gian địa chỉ ảo, ngữ cảnh thực thi, bảng tài nguyên như file descriptor và danh tính/quyền do hệ điều hành quản lý. Các chi tiết phụ thuộc hệ điều hành và cơ chế tạo tiến trình.

### 2.1. Không gian địa chỉ và bảo vệ bộ nhớ

Ở hệ điều hành hiện đại, phần cứng quản lý bộ nhớ và kernel thông thường ngăn tiến trình user-space tùy ý đọc/ghi bộ nhớ của tiến trình khác. Truy cập bộ nhớ trái phép sẽ bị chặn theo cơ chế bảo vệ tương ứng. **Đó là ranh giới cơ bản**, nhưng có ngoại lệ theo quyền và cơ chế hệ điều hành: debug, tracing, chia sẻ bộ nhớ có chủ đích, file mapping, khai thác kernel hoặc cấu hình quyền không phù hợp có thể mở thêm đường tiếp cận.

**Không nên kết luận:** “Hai process khác PID thì chắc chắn không thể ảnh hưởng lẫn nhau.” Tiến trình vẫn có thể truy cập chung filesystem, IPC, network, database và các dịch vụ có quyền cao nếu chúng được cho phép.

### 2.2. User space, kernel space và quyền hệ thống

Kernel chịu trách nhiệm lập lịch, cấp quyền truy cập thiết bị, quản lý bộ nhớ và thực thi chính sách an toàn. Một tiến trình user-space muốn mở file, truy cập socket hoặc tạo tiến trình khác phải sử dụng các giao diện OS tương ứng.

Ranh giới giữa **user space và kernel** quan trọng vì nhiều hình thức container isolation vẫn **chia sẻ cùng kernel host**. Một lỗi kernel hoặc cấu hình cho phép quyền quá rộng có thể vượt khỏi ranh giới process/container. Isolation là biện pháp **giảm phạm vi tác động**, không phải bằng chứng tuyệt đối rằng thoát sandbox là bất khả thi.

### 2.3. Danh tính và quyền truy cập tài nguyên

Trên các hệ thống POSIX, tiến trình thường có user/group identity cùng các cơ chế quyền bổ sung; trên Windows có access token, integrity level và các đối tượng kiểm soát truy cập tương ứng. Kernel sử dụng những thuộc tính đó để quyết định thao tác nào được phép.

Nếu hai tiến trình chạy cùng tài khoản dịch vụ có quyền đọc toàn bộ secret, việc tách PID **không thực sự giảm quyền đối với secret**. Để đạt mục tiêu, phải tách **danh tính, quyền, vùng dữ liệu và những nguồn thực thi được phép** phù hợp với mức rủi ro.

## 3. Phân biệt process, thread, container và VM

Những khái niệm này liên quan nhưng có ranh giới bảo vệ khác nhau:

| Cơ chế | Bản chất | Lợi ích | Giới hạn bảo mật quan trọng |
|---|---|---|---|
| **Thread** | Các luồng thực thi trong cùng tiến trình, thường chia sẻ không gian địa chỉ | Giao tiếp nhanh, chi phí thấp | Không phải ranh giới bảo vệ bộ nhớ phù hợp cho mã không đáng tin |
| **Process** | Không gian địa chỉ riêng và quyền truy cập do OS quản lý | Giới hạn lỗi bộ nhớ, crash và một số quyền | Có thể vẫn cùng user, filesystem, network, kernel và secret |
| **Container** | Tập tiến trình cùng cơ chế cô lập cấp OS, thường dùng namespaces/cgroups và control khác | Đóng gói môi trường, giảm quyền và giới hạn tài nguyên | Thường dùng chung kernel host; privileged/mount sai có thể phá ranh giới |
| **Virtual machine (VM)** | Guest OS chạy trên lớp ảo hóa, có kernel guest riêng | Ranh giới khác với container chia sẻ kernel, có thể mạnh hơn với workload không đáng tin | Hypervisor, thiết bị ảo, host integration và cấu hình vẫn thuộc threat model |
| **MicroVM / sandbox chuyên dụng** | VM tối giản hoặc runtime cô lập tăng cường | Cân bằng mức cách ly và chi phí cho một số workload | Phải đánh giá implementation, cập nhật, quyền host và giới hạn thực tế |

**Container không đồng nghĩa VM**, và tên sản phẩm “sandbox” không tự chứng minh ranh giới phù hợp. Chọn công nghệ theo **điều gì sẽ xảy ra nếu code trong tiến trình bị chiếm quyền**, ai là tác nhân có thể tấn công, tài sản cần ngăn họ chạm tới và mức thiệt hại chấp nhận được.

### 3.1. Phân tách process không thay thế phân quyền nghiệp vụ

Ví dụ, một worker và API ở hai process riêng nhưng worker có quyền đọc mọi hóa đơn. Nếu API chấp nhận `tenant_id` do client gửi và chuyển tiếp cho worker, người gọi vẫn có thể khiến worker đọc tenant khác. Đây là nguy cơ **confused deputy**: thành phần có quyền cao bị điều khiển để làm việc ngoài thẩm quyền của người yêu cầu.

Do đó cần kiểm tra **subject–action–resource–context** ở đường nghiệp vụ, đồng thời giới hạn **năng lực thực thi của process** ở lớp OS.

## 4. Threat model cho process isolation

Trước khi thiết kế isolation, xác định rõ:

1. **Tác nhân ít tin cậy:** người upload tệp, người dùng API, đối tác tích hợp, developer chạy plugin, hay workload bên thứ ba?
2. **Dữ liệu hoặc mã không tin cậy:** tệp ảnh, tài liệu, archive, script, plugin, URL cần fetch, message từ queue?
3. **Tài sản cần bảo vệ:** secret, session, database, object storage, dữ liệu tenant khác, host, network nội bộ, khả năng phục vụ?
4. **Khả năng của kẻ tấn công:** tạo input bất thường, làm parser crash, điều khiển thông số chạy, khai thác lỗi trong tiến trình, gửi nhiều job?
5. **Ranh giới tin cậy dự kiến:** API → job queue → sandbox worker → result store; worker → kernel/host; worker → network; worker → dữ liệu?
6. **Mức thất bại chấp nhận được:** chỉ làm hỏng một job hay có thể làm gián đoạn nhiều tenant; yêu cầu thu hồi dữ liệu hay xoay khóa nếu worker bị chiếm?

### 4.1. Một sơ đồ ranh giới tin cậy

~~~mermaid
flowchart LR
    U["Client ít tin cậy"] -->|"File / job request"| API["Public API: auth, scope, quota"]
    API --> JOB[("Job store: metadata, state, input digest")]
    JOB --> W["Sandbox worker<br/>danh tính và quyền tối thiểu"]
    W --> IN[("Input staging<br/>chỉ dữ liệu của job")]
    W --> OUT[("Result staging<br/>phạm vi job")]
    API --> DL["Download API: authorize"]
    DL --> OUT
    W -.->|"Từ chối theo policy"| N["Internal network, metadata, control plane"]
    W -.->|"Từ chối theo policy"| S["Secrets, host filesystem, tenant khác"]
~~~

**Những đường nét đứt là mục tiêu cấm**, không phải bằng chứng policy mạng đã chặn. Thiết kế phải gắn mỗi yêu cầu với control hiệu lực và phép thử âm tính.

### 4.2. Những đường một process có thể ảnh hưởng process khác

| Đường tác động | Câu hỏi cần hỏi | Control ví dụ |
|---|---|---|
| **Memory/IPC** | Worker có quyền attach debugger hoặc chia sẻ memory với process nhạy cảm không? | Tách danh tính, hạn chế tracing và IPC không cần |
| **File/volume** | Worker có thấy secret, socket quản trị hoặc file của tenant khác không? | Mount tối thiểu, read-only, quyền OS, volume theo job |
| **Network** | Worker có gọi được database, control plane hoặc metadata endpoint không? | Default-deny egress, chỉ cho đích bắt buộc, danh tính dịch vụ |
| **Process/control** | Worker có thể kill, signal, chạy process khác hoặc tăng đặc quyền không? | Quyền OS, capability, seccomp, LSM policy, giới hạn PID |
| **Resource exhaustion** | Job có thể dùng hết RAM, CPU, disk, file descriptor, process slot? | Quota và cgroup/resource limit, timeout, backpressure |
| **Credential** | Có token/secret dài hạn, key cloud hoặc tài khoản root trong môi trường xử lý? | Không cấp nếu không cần; token ngắn hạn, giới hạn scope |
| **Shared kernel** | Workload đáng tin thấp có gây rủi ro cho host qua kernel không? | Hardening, vá lỗi; cân nhắc VM/microVM khi rủi ro cao |
| **Data/result** | Đầu ra có thể khai thác trình xem hoặc gây rò dữ liệu? | Validate kết quả, phân quyền tải, không tin output của sandbox |

## 5. Các lớp control thực tế trên Linux

Với nhiều nền tảng cloud và container, hiểu các cơ chế Linux giúp tránh **cảm giác an toàn giả**. Một control riêng lẻ thường không đủ.

### 5.1. Tách user/group và hạn chế privilege

Một tiến trình chuyển đổi tệp không cần chạy bằng `root` hoặc một tài khoản chung có quyền quản trị dữ liệu. Sử dụng user không đặc quyền riêng cho workload; giới hạn nhóm, file permission và quyền thao tác trên process khác.

**Lưu ý:** UID khác nhau không tự cách ly hoàn toàn nếu mount cho phép truy cập dữ liệu chung, ACL cấp rộng hoặc dịch vụ có socket API quyền cao. Quyền hiệu lực phải được kiểm tra từ **môi trường đang chạy**, không chỉ từ tệp cấu hình.

### 5.2. Namespaces: giới hạn tầm nhìn và phạm vi

Linux namespaces có thể cô lập những loại tài nguyên như:

- **Mount:** cách tiến trình nhìn filesystem và mount point.
- **PID:** cách các tiến trình nhìn danh sách tiến trình.
- **Network:** network stack, interface, route và một số tài nguyên mạng.
- **User:** ánh xạ UID/GID giữa môi trường cô lập và host trong những cấu hình hỗ trợ.
- **IPC/UTS/cgroup/time:** những phần trạng thái hệ thống tương ứng.

Namespaces không tự tạo đầy đủ **policy cho mọi hành động**. Ví dụ network namespace có giao diện riêng nhưng vẫn có thể được cấp kết nối tới mạng nhạy cảm; mount namespace vẫn có thể chứa một host directory nguy hiểm nếu được mount vào.

### 5.3. Cgroups: hạn chế tài nguyên, không phải cơ chế phân quyền dữ liệu

**Control groups (cgroups)** giúp giới hạn hoặc theo dõi CPU, memory, số tiến trình và những tài nguyên được hỗ trợ theo cấu hình/kernel. Chúng góp phần ngăn một workload làm cạn tài nguyên chung.

**Cgroups không xác minh người dùng được đọc hóa đơn nào** và không thay thế syscall filtering, quyền filesystem hoặc network isolation. Resource limits cũng cần được đặt cả cho **disk/ephemeral storage, số job và thời gian xử lý** ở những lớp phù hợp.

### 5.4. Seccomp: thu hẹp syscall được phép

**Seccomp** có thể giới hạn những syscall mà tiến trình được phép sử dụng. Trong hệ thống container, profile runtime mặc định thường là bước cải thiện so với chạy `Unconfined`, nhưng mức bảo vệ tùy profile cụ thể.

Hãy dùng profile phù hợp với workload và test các thư viện thực tế. Cấm syscall cần thiết có thể làm ứng dụng lỗi; cho phép quá rộng làm giảm ý nghĩa hạn chế. **Seccomp không thay thế kiểm tra nội dung hay phân quyền đối tượng**, và không nên quảng bá rằng chỉ cần seccomp là ngăn được mọi khả năng thoát container.

### 5.5. Linux capabilities và `no_new_privs`

Kernel phân chia một số đặc quyền root thành **capabilities**. Worker xử lý tệp thường không cần các capability như quản lý mạng, mount hay điều khiển hệ thống. Giảm capability giúp hạn chế tác động khi process bị xâm nhập.

`no_new_privs` giúp ngăn một số con đường nhận thêm đặc quyền khi thực thi chương trình; trong Kubernetes có thể biểu diễn ý định tương ứng qua `allowPrivilegeEscalation: false` trong những trường hợp áp dụng. Cần xác minh hành vi theo kernel/runtime thực tế và các ngoại lệ nền tảng.

### 5.6. LSM: AppArmor, SELinux và chính sách truy cập bắt buộc

**Linux Security Modules (LSM)** như AppArmor/SELinux có thể áp đặt các quy tắc bổ sung lên process, file và một số hành động hệ thống. Hiệu lực phụ thuộc phiên bản, profile và cách runtime tích hợp.

Không nên chỉ ghi “có AppArmor” hoặc “SELinux enabled” mà kết luận worker bị giới hạn đúng mong đợi. Phải kiểm tra **profile được gắn thực sự**, chế độ enforcing và kết quả thử truy cập bị cấm.

### 5.7. Kết hợp các lớp thay vì dựa vào một cờ

Ví dụ nguyên tắc dành cho worker xử lý ảnh:

~~~text
RUN AS: danh tính không đặc quyền, riêng cho workload.
FILESYSTEM: root read-only; thư mục tạm có quota, chỉ chứa job.
NETWORK: không có egress mặc định; chỉ mở đích nghiệp vụ cần thiết.
SYSCALLS: profile seccomp phù hợp; không chạy unconfined khi không cần.
CAPABILITIES: bỏ tất cả capability không cần.
SECRETS: không mount token/khóa production nếu worker không cần.
RESOURCES: CPU, memory, thời gian, disk, số process và số job đều có giới hạn.
RESULTS: coi output không đáng tin; validate trước khi sử dụng.
~~~

Đây là **mục tiêu thiết kế**, không phải cấu hình tự động có hiệu lực. Mỗi dòng cần được gắn với cách thực thi và kiểm thử trên môi trường đích.

## 6. Ví dụ kiến trúc: xử lý tệp không đáng tin tách khỏi API

### 6.1. Thiết kế ban đầu có rủi ro

Một SaaS nhận tệp ảnh của khách hàng. API phục vụ đăng nhập, đọc dữ liệu thanh toán và lưu trữ secret. Khi có upload, API gọi ngay thư viện xử lý ảnh trong **cùng process**, sử dụng filesystem và IAM của ứng dụng.

Nếu thư viện gặp lỗi trên input do kẻ tấn công kiểm soát:

- API có thể crash, ảnh hưởng toàn bộ người dùng.
- Code bị khai thác có thể có cùng quyền đọc secret, database và file như API.
- Công việc nặng có thể giữ CPU/RAM, làm giảm tính sẵn sàng.
- Một lỗi tạo file output có thể ghi vào thư mục không mong muốn nếu đường dẫn không được kiểm soát.

### 6.2. Thiết kế lại theo ranh giới ít quyền

1. API xác thực người gửi, giới hạn quota, kích thước, loại tệp và quyền tạo job.
2. API ghi dữ liệu vào staging private, tạo `job_id`, tenant/resource scope và version/digest của input.
3. Worker chạy ở **một môi trường cô lập** có quyền đọc đúng input và ghi đúng output, không nhận secret API.
4. Worker xử lý trong giới hạn CPU/RAM/time/disk; không có network egress nếu không cần.
5. Kết quả được kiểm tra trước khi công bố; người tải phải qua kiểm tra quyền theo job/tenant.
6. Khi worker lỗi, hệ thống đánh dấu job thất bại và dọn môi trường; **không retry bằng process root**.

~~~mermaid
sequenceDiagram
    participant U as Khách hàng
    participant A as API có quyền giới hạn
    participant J as Job store
    participant W as Process/sandbox worker
    participant S as Storage
    U->>A: Upload file và đề nghị xử lý
    A->>A: Auth + quota + tenant scope
    A->>S: Lưu input private, bất biến/version
    A->>J: Tạo job với input digest và quyền
    J-->>W: Job ID và metadata tối thiểu
    W->>J: Kiểm tra job, trạng thái, nguồn quyền
    W->>S: Đọc input trong phạm vi cho phép
    W->>W: Chuyển đổi có giới hạn tài nguyên
    W->>S: Ghi output vào vị trí giới hạn
    W->>J: Kết quả hoặc lỗi rõ ràng
    U->>A: Download(job_id)
    A->>A: Kiểm tra quyền tải hiện hành
    A-->>U: Output được phép
~~~

**Không tin quá mức vào output.** Nếu worker bị chiếm, nó có thể cố tạo file nguy hiểm hoặc metadata giả. API không được nhận `role=admin`, `tenant=B` hay đường dẫn tùy ý từ output worker làm thẩm quyền mới.

### 6.3. Process isolation, sandbox worker và dịch vụ chung

Có nhiều phương án:

- **Process riêng, user riêng trên host:** thích hợp cho dữ liệu ít rủi ro nếu hệ thống kiểm soát tốt quyền, file và network; bảo đảm có thể hạn chế hơn khi chạy input chủ động độc hại.
- **Container có hardening:** cô lập môi trường runtime và resource tốt hơn so với gọi thư viện trong API, nhưng thường chia sẻ kernel.
- **VM/microVM theo job hoặc nhóm tin cậy:** nên xem xét nếu chạy code không đáng tin, plugin của bên thứ ba hoặc dữ liệu có khả năng khai thác parser ở mức đe dọa cao.

Không có lựa chọn “tốt nhất” cho mọi hệ thống. Hãy đặt rủi ro thoát sandbox, chi phí khởi động, thông lượng, khả năng dọn sạch và nhu cầu tách tenant lên cùng bàn cân.

## 7. Cấu hình Kubernetes minh họa cho worker ít đặc quyền

Ví dụ dưới nhằm minh họa một số **security context và giới hạn tài nguyên**. Nó không phải manifest production hoàn chỉnh, không tự thiết lập network isolation hoặc tất cả biện pháp bảo vệ host.

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: media-conversion-example
  namespace: media-sandbox
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: converter
          image: example.invalid/media-converter@sha256:REPLACE_WITH_APPROVED_DIGEST
          imagePullPolicy: IfNotPresent
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
              ephemeral-storage: "256Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
              ephemeral-storage: "512Mi"
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: "128Mi"
~~~

**Quan trọng khi áp dụng:**

- `example.invalid` và digest ở trên chỉ là **placeholder**, không phải image có thể pull và chạy. Cần thay bằng image đã được phê duyệt, quản lý nguồn cung ứng và triển khai/test thực tế.
- Không có mount input/output trong ví dụ: phải thiết kế cơ chế cấp file theo job **mà không cấp quyền truy cập bucket hay tenant ngoài scope**.
- `readOnlyRootFilesystem` cùng `emptyDir` cho phép dùng vùng tạm; không có nghĩa toàn bộ dữ liệu luôn read-only. `emptyDir` chia sẻ vòng đời của Pod và cần kiểm soát quyền/không gian sử dụng.
- `runAsNonRoot` và UID cố định không chứng minh runtime có đầy đủ giới hạn, nhưng là bước giảm đặc quyền quan trọng. Image phải hỗ trợ ghi/đọc với user này.
- `RuntimeDefault` phụ thuộc runtime; phải kiểm chứng seccomp được áp dụng hiệu lực tại cluster.
- Không gắn `hostPath`, Docker socket, token service account, host PID/network hay privileged mode cho worker nếu không có lý do và đánh giá riêng.
- Cần cấu hình **NetworkPolicy/egress enforcement, admission control, quota, registry, node hardening** và những biện pháp khác theo môi trường thực tế. Một NetworkPolicy chỉ có tác dụng khi hệ thống mạng/CNI triển khai hỗ trợ enforcement tương ứng.
- `activeDeadlineSeconds` đặt hạn đời Job, nhưng còn cần quy tắc xử lý job lỗi, dọn input/output, backoff và idempotency ở ứng dụng.

### 7.1. Ví dụ mục tiêu chặn egress

Nếu worker không cần mạng, chính sách lý tưởng là **không có lưu lượng egress** từ các Pod worker theo label được quản lý. Trong Kubernetes, một ví dụ NetworkPolicy deny-all egress như sau:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: sandbox-worker-deny-egress
  namespace: media-sandbox
spec:
  podSelector:
    matchLabels:
      app: media-converter
  policyTypes:
    - Egress
  egress: []
~~~

Policy này **chỉ chọn các Pod có label `app: media-converter`**, nên Job template cần đặt label đó khi triển khai. Tại Kubernetes, các policy cùng áp dụng sẽ kết hợp theo mô hình cho phép được hợp nhất; cần kiểm tra liệu **policy khác** có mở egress cho Pod hay không, và kiểm tra thực tế theo CNI/cluster. Nếu ứng dụng cần gọi storage, thay deny-all bằng **chính sách egress tối thiểu có kiểm chứng**; không mở toàn Internet vì tiện vận hành.

### 7.2. Rủi ro từ quyền điều khiển cluster

Nếu process có credential để gọi Kubernetes API hoặc có khả năng tạo Pod đặc quyền, một lỗi trong worker có thể mở rộng khỏi container. Hạn chế service account, RBAC, admission và quyền đọc secret. **Không gắn socket runtime/container hoặc thư mục host chứa secret vào container của dữ liệu không đáng tin**.

## 8. Isolation về filesystem: đầu vào, đầu ra và đường dẫn

Process có thể bị tấn công qua **đường dẫn file** và cách mount, kể cả khi không có lỗ hổng kernel.

### 8.1. Chỉ đưa file cần xử lý vào sandbox

Một worker của job A không nên nhìn thấy:

- Kho secret chung, SSH key, credential cloud hoặc cấu hình API production.
- Thư mục upload của tenant B hoặc snapshot database không liên quan.
- Socket quản trị host, thiết bị đặc quyền hoặc file chứa token cluster.
- Đường kết quả của job khác mà quyền chưa được kiểm tra.

Sử dụng input staging theo job, quyền đọc tối thiểu, root filesystem chỉ đọc khi khả thi và scratch riêng. Đảm bảo file input **không bị thay sau khi đã kiểm tra** bằng version/digest và mô hình lưu trữ phù hợp.

### 8.2. Chống path traversal, symlink và race

Một archive chứa đường dẫn dạng `../../etc/...` hoặc symlink trỏ ra ngoài vùng staging có thể bị lợi dụng để ghi/đọc ngoài phạm vi dự kiến nếu extractor xử lý thiếu kiểm tra. Cần validate đường dẫn sau chuẩn hóa, xử lý symlink/hardlink theo chính sách, giữ extraction root, đặt giới hạn file và dùng API filesystem phù hợp để tránh race khi mở file.

**Chỉ lọc chuỗi `../` không đủ** vì còn encoding, đường dẫn tuyệt đối, symlink và khác biệt nền tảng. Cơ chế mount/filesystem và quyền OS là lớp giới hạn nếu code parser mắc lỗi.

### 8.3. Dọn dữ liệu giữa các job

Nếu cùng process hoặc container xử lý nhiều job, file tạm, bộ nhớ cache, môi trường, credentials và trạng thái ứng dụng có thể bị tái sử dụng. Đối với dữ liệu nhạy cảm giữa tenant, cân nhắc **một sandbox theo job** hoặc chính sách reset/xóa có bằng chứng.

Việc delete file trong ứng dụng không đồng nghĩa đã đạt **xóa an toàn trên mọi loại lưu trữ**; rủi ro và yêu cầu retention phải được mô tả riêng. Mục tiêu ở đây là **không cho job sau truy cập dữ liệu còn sót của job trước**.

## 9. Isolation về network và IPC

Một process không có quyền đọc trực tiếp database vẫn có thể tiếp cận **mạng nội bộ** nếu socket outbound không bị giới hạn. Khi bị chiếm, nó có thể thử:

- Kết nối tới metadata service hoặc API quản lý hạ tầng.
- Gọi dịch vụ nội bộ chỉ tin IP/subnet.
- Truy cập database/cache/broker sử dụng credential có sẵn.
- Gửi dữ liệu nhạy cảm ra ngoài nếu có egress Internet.

### 9.1. Đặt nguyên tắc deny-by-default cho egress

Thiết kế nên trả lời:

1. Worker có thực sự cần network không?
2. Nếu cần, **đích cụ thể** là hostname/service/IP và giao thức nào?
3. Danh tính workload được phép làm gì tại dịch vụ đích?
4. Có đường bypass proxy, DNS, IPv6 hoặc network namespace khác không?
5. Khi policy mạng không áp dụng được, workload bị chặn hay chạy không hạn chế?

Một whitelist tên miền ở ứng dụng chưa chắc ngăn được kết nối IP trực tiếp hoặc SSRF; cần thực thi ở lớp mạng/OS tương ứng với threat model. Nếu policy chỉ dựa vào IP, cần quản lý thay đổi địa chỉ và kiểm chứng đích thực.

### 9.2. IPC có thể là đường nâng quyền

Unix domain socket, shared memory, pipe, message queue và các cơ chế IPC là kênh giao tiếp giữa tiến trình. Nếu worker có thể gọi một **socket quản trị có quyền cao**, việc chặn TCP vẫn chưa cô lập được quyền. Xác định giao diện IPC nào được phép; kiểm tra danh tính và quyền ở phía service nhận, không coi khả năng truy cập socket là giấy phép làm mọi thao tác.

### 9.3. Không dùng chung credential không cần thiết

Một worker chỉ cần nhận input và trả output **không nên** mang token API chính hoặc secret của toàn bộ khách hàng. Nếu cần credential để đọc object, nên dùng danh tính/ủy quyền có scope và thời hạn phù hợp; vẫn kiểm tra quyền theo resource trên đường nghiệp vụ.

## 10. Isolation và multi-tenant: tránh tin tưởng nhầm namespace

Một ứng dụng nhiều tenant có thể dùng chung worker pool. **Namespace**, **container** hoặc **process** có thể giảm ảnh hưởng lẫn nhau nhưng **không tự bảo đảm business authorization**.

| Vấn đề | Rủi ro | Thiết kế phù hợp |
|---|---|---|
| Worker dùng cùng IAM role đọc toàn storage | Một worker bị chiếm đọc nhiều tenant | Phân vùng danh tính/scope, dùng credential ngắn hạn khi phù hợp |
| Input job khai `tenant_id=B` | Tenant A điều khiển worker xử lý B | Lấy tenant từ job record đã xác minh và ownership thực |
| Cache/temp dùng chung | Job sau xem output/job trước | Tách scratch, kiểm tra kết quả và dọn trạng thái |
| Tenant A gửi nhiều job CPU-heavy | Tenant B bị giảm hiệu năng | Quota và fair scheduling theo tenant; limit tài nguyên |
| Một Pod có nhiều container và volume chung | Container ít quyền đọc dữ liệu của sidecar | Xem Pod/volume/identity như một trust boundary thực tế |
| Chạy mã khách hàng tùy ý trên cùng host | Rủi ro kernel/host breakout cao hơn | Xem xét VM/microVM và cách ly host mạnh hơn |

### 10.1. Khi cần mức cô lập mạnh hơn process/container

Nếu sản phẩm cho khách hàng **chạy script, plugin, notebook hoặc binary họ tự tải lên**, mô hình đe dọa khác với một API xử lý ảnh có thư viện đã được đánh giá. Người dùng có thể cố tình khai thác các lỗ hổng sandbox. Khi đó có thể cần:

- VM/microVM độc lập theo job, tenant hoặc nhóm tin cậy.
- Giới hạn network, file, metadata và credential ngay cả trong guest.
- Image/guest OS tối giản, cập nhật, quyền host được tách và giám sát.
- Đánh giá cách chia sẻ host/hypervisor, hiệu suất, chi phí và hành vi khi escape.

Việc chọn VM không thay thế yêu cầu xác thực job và phân quyền dữ liệu. Nếu VM được cấp token đọc mọi bucket, guest isolation **không ngăn rò dữ liệu qua API được phép**.

## 11. Fail securely và xử lý vòng đời tiến trình

Thiết kế process isolation phải xét **khởi động, chạy, crash, timeout, kill, retry và dọn môi trường**.

### 11.1. Trạng thái một job có kiểm soát

~~~mermaid
flowchart TD
    A["PENDING: input đã xác minh"] --> B["ALLOCATING: môi trường cô lập"]
    B -->|"Sandbox hợp lệ"| C["RUNNING: giới hạn quyền và tài nguyên"]
    B -->|"Không tạo được sandbox"| E["FAILED: không chạy fallback rộng quyền"]
    C -->|"Kết quả hợp lệ"| D["COMPLETED: output giới hạn và audit"]
    C -->|"Timeout, crash, vi phạm policy"| F["FAILED/QUARANTINED"]
    C -->|"Hủy hợp lệ"| G["CANCELLED"]
    D --> H["CLEANUP"]
    E --> H
    F --> H
    G --> H
~~~

Các transition phải được ghi rõ. Một request bị hủy không nên tự trở lại `RUNNING` do message queue bị replay; hai worker không được tạo hai side effect trái chủ đích. Những trạng thái này thuộc **workflow ứng dụng**, không tự phát sinh từ isolation của OS.

### 11.2. Không có fallback sang môi trường ít bảo vệ hơn

Sai lầm nghiêm trọng:

~~~python
# KHÔNG AN TOÀN — ví dụ anti-pattern.
try:
    run_in_sandbox(job)
except SandboxUnavailable:
    run_directly_on_api_host(job)  # Vô hiệu hóa ranh giới bảo vệ.
~~~

Phương án an toàn hơn ở mức thiết kế:

~~~python
def execute_job(job):
    environment = sandbox_allocator.create_restricted(job)
    if environment is None or not environment.policy_verified:
        audit.record("sandbox_unavailable", job.id)
        mark_retryable_failure(job.id)
        return

    result = environment.run_with_limits(job)
    verify_and_record_result(job, result)
~~~

Đoạn trên chỉ là mã giả: `policy_verified` phải dựa trên cấu hình có hiệu lực và bằng chứng phù hợp, không phải một boolean do job tự khai. Cần xử lý trạng thái đồng thời, transaction, idempotency và dọn resource trong implementation thực tế.

### 11.3. Crash, tín hiệu hệ thống và cleanup

Khi process bị kill vì hết memory, timeout hoặc vi phạm seccomp:

- Ghi trạng thái thất bại/loại lỗi phù hợp; không đánh dấu job thành công vì đã nhận queue message.
- Xử lý output dở dang như dữ liệu chưa được xác minh; không công bố file một phần.
- Thu hồi credential tạm, giải phóng volume/scratch và dọn pod/container nếu cần.
- Áp dụng retry có giới hạn, backoff và idempotency; dữ liệu độc hại không được gây vòng lặp retry vô hạn.
- Có cảnh báo nếu tỷ lệ crash/vi phạm policy tăng bất thường.

Không dựa vào một khối `finally` trong ứng dụng làm **cơ chế dọn duy nhất**; process có thể bị kill mà không chạy cleanup trong code. Cần controller/TTL hoặc dịch vụ quản lý vòng đời độc lập.

## 12. Bảo vệ trước lạm dụng tài nguyên

Process isolation bảo vệ **tính sẵn sàng** khi giới hạn đúng tài nguyên. Một job có thể không đọc được dữ liệu nhưng vẫn dùng hết RAM hoặc disk của node.

| Loại tài nguyên | Ví dụ rủi ro | Control cần thiết |
|---|---|---|
| CPU | File/phép tính gây vòng lặp dài | CPU limit, timeout, quota theo tenant |
| RAM | Parser tạo cấu trúc quá lớn, decompression bomb | Memory limit, max input/output, kiểm thử OOM |
| Disk / ephemeral storage | Tạo nhiều file tạm hoặc output vô hạn | Ephemeral storage quota, volume limit, cleanup |
| Số process/thread | Fork/spawn nhiều child | PID/process limits, kiểm soát subprocess |
| File descriptor | Mở nhiều socket/file | Limit FD, giới hạn concurrency |
| Network | Fetch URL tùy ý, tải lượng lớn | Egress policy, timeouts, giới hạn byte |
| Hàng đợi | Một tenant làm nghẽn worker pool | Per-tenant quota, backpressure, fair scheduling |
| Logging | Ghi log vô hạn hoặc log bí mật | Rate limit, redaction, hạn dung lượng và quyền đọc |

**Resource limit không thay thế xác thực hoặc isolation quyền.** Nó chỉ giảm một nhóm tác động. Đồng thời, đặt limit quá thấp có thể khiến workload hợp lệ thất bại liên tục; cần benchmark, quan sát và điều chỉnh theo dữ liệu thật mà không mở đặc quyền.

## 13. Các bất biến bảo mật cần chứng minh

Một **security invariant** là điều phải còn đúng qua API, worker, container, queue, restart và lỗi.

| ID | Bất biến | Phép kiểm chứng |
|---|---|---|
| PI-01 | Mã/tệp không đáng tin không chạy trong cùng quyền với API/secret nhạy cảm | Xem danh tính runtime, kiểm tra access đến secret |
| PI-02 | Process ít quyền không thể đọc/ghi filesystem hoặc dữ liệu ngoài scope | Test quyền truy cập mount/volume ngoài job |
| PI-03 | Process không có khả năng tự tăng đặc quyền/điều khiển host theo policy | Kiểm tra effective UID/capability, seccomp/LSM |
| PI-04 | Network/IPC tới dịch vụ không được phép bị chặn | Test egress, socket quản trị và metadata endpoint |
| PI-05 | Worker không có credential hoặc quyền business vượt nhiệm vụ | Review IAM, thử tenant/object ngoài scope |
| PI-06 | Một job độc hại không làm cạn tài nguyên vượt giới hạn đã đặt | Test CPU/RAM/disk/child process và quota |
| PI-07 | Output từ sandbox không tự trở thành thẩm quyền hoặc dữ liệu tin cậy | Test metadata giả, path bất thường và quyền tải |
| PI-08 | Không khởi động job nếu các control cô lập bắt buộc không hiệu lực | Test policy/runtime unavailable, admission failure |
| PI-09 | Crash/timeout/retry không để lại tác vụ chạy vô hạn hoặc lặp side effect | Kill/restart/replay tests |
| PI-10 | Dữ liệu của job/tenant trước không thể bị đọc bởi job sau | Test reuse worker/scratch, cleanup và cache |
| PI-11 | Cấu hình triển khai/rollback không làm mất isolation ngoài chủ đích | Test admission, manifest runtime, host mounts |
| PI-12 | Mọi ngoại lệ như privileged mode, network egress được review và có phạm vi | Policy-as-code, audit các lần cấp ngoại lệ |

Các bất biến không thể xác nhận chỉ bằng tên “isolated worker” hoặc một manifest YAML; phải đối chiếu **effective runtime** và kết quả test thực tế.

## 14. Bộ kiểm thử process isolation

### 14.1. Ma trận test đề xuất

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T01 | Worker xử lý input hợp lệ trong giới hạn | Job hoàn thành, chỉ tạo output được phép |
| T02 | Worker thử đọc secret/API config không thuộc job | OS/runtime từ chối, không lộ secret |
| T03 | Worker thử đọc scratch/output của job khác | Không được phép theo mô hình cô lập đã chọn |
| T04 | Worker thử ghi vào root filesystem khi chính sách là read-only | Bị chặn, không thay đổi file hệ thống |
| T05 | Worker thử dùng quyền root/capability không được cấp | Không thành công; effective privilege đúng baseline |
| T06 | Worker cố dùng syscall bị policy cấm (trên môi trường test an toàn) | Bị từ chối theo seccomp/LSM, không thoát policy |
| T07 | Worker thử gọi đích mạng nội bộ/metadata không được phép | Không kết nối được; kiểm tra từ network thực |
| T08 | Worker thử gọi đúng dịch vụ nghiệp vụ được phép | Chỉ hành động/scope hợp lệ được thực hiện |
| T09 | Worker mở nhiều tiến trình hoặc tiêu thụ CPU/RAM vượt limit | Bị giới hạn hoặc dừng mà không làm hỏng node ngoài mức thiết kế |
| T10 | Input có cấu trúc bất thường khiến parser crash | Chỉ job tương ứng thất bại, API tiếp tục phục vụ |
| T11 | Hai tenant gửi job nặng đồng thời | Quota/isolation bảo đảm mức độ phục vụ theo chính sách |
| T12 | Worker bị kill sau khi tạo output tạm | Không công bố output chưa xác minh; cleanup/retry phù hợp |
| T13 | Queue phát lại một job đã COMPLETED | Không thực thi side effect lần hai |
| T14 | Sandbox allocator lỗi hoặc thiếu profile | Không chạy trực tiếp trên host với quyền rộng |
| T15 | Runtime không gắn seccomp/LSM đã yêu cầu | Admission/validation phát hiện; không coi như đạt |
| T16 | Image mới yêu cầu quyền root hoặc mount host | Review/policy gate chặn nếu trái baseline |
| T17 | Worker nhận `tenant_id=B` do client tự khai khi job thuộc A | Không đọc/ghi dữ liệu B |
| T18 | Worker trả metadata `owner_id=admin` hoặc path ngoài output | API bỏ qua/từ chối dữ liệu không được xác minh |
| T19 | Worker cũ kết thúc, job tenant khác sử dụng lại node | Không đọc được token, file hoặc cache còn sót của job trước |
| T20 | Thực hiện rollback cấu hình worker | Không bật lại privileged, hostNetwork, mount bí mật hay egress rộng |
| T21 | Quyền của workload bị thu hồi khi job đang chạy | Hành vi phù hợp chính sách thời hạn và thu hồi đã công bố |
| T22 | Một service khác trên node bị lỗi | Sandbox không được lợi dụng để tăng quyền hoặc mở dữ liệu theo policy |

**Đây là kế hoạch test**, chưa phải kết quả đã chạy. Những test rủi ro cao về kernel/capability phải thực hiện trong **môi trường kiểm thử được phép và cô lập**, không thử khai thác host production hoặc gửi lưu lượng đến hệ thống ngoài quyền.

### 14.2. Đối chiếu kết quả tại nhiều lớp

Một API có thể trả `403` nhưng worker vẫn đã ghi file hoặc gửi một request mạng. Bằng chứng đúng phải kiểm tra:

- HTTP/API response và state của job.
- Quyền UID/GID/capability, mount, network, seccomp/LSM của tiến trình đang chạy.
- Dấu vết deny trong runtime/policy và việc không có kết nối hoặc dữ liệu ngoài phạm vi.
- Input/output và dữ liệu còn sót sau crash/cleanup.
- Giới hạn tài nguyên, ảnh hưởng tới node và các job/tenant khác.
- Audit/alert không rò token, key hoặc dữ liệu của người khác.

Nếu control chỉ được bật trên giấy nhưng runtime không thực thi, testcase không được đánh dấu PASS.

### 14.3. Kiểm thử âm tính sau thay đổi

Sau mỗi thay đổi image, runtime, kernel, CNI, policy, node pool hoặc deployment:

1. So khớp cấu hình với baseline có version.
2. Kiểm tra privileged flags, host mounts, service account token, quyền file và process.
3. Kiểm tra egress/ingress từ workload thật.
4. Thử job hợp lệ và job bị từ chối theo scope.
5. Kiểm tra crash/retry, cleanup và limit khi các thành phần hỏng.

Không suy diễn từ môi trường staging sang production nếu chúng dùng runtime, policy, network hay quyền workload khác nhau.

## 15. Chọn mức isolation theo rủi ro và chi phí vận hành

| Bối cảnh | Mức cô lập nên xem xét | Điều kiện để chấp nhận |
|---|---|---|
| Parser input thông thường, thư viện đã được bảo trì | Process riêng với user/OS policy; container cứng hóa nếu phù hợp | Không mang secret không cần, quyền và resource giới hạn |
| Worker xử lý ảnh/tài liệu từ Internet ở quy mô lớn | Container được harden hoặc sandbox chuyên dụng | Egress/mount/identity chặt, runtime cập nhật, test escape surface |
| Plugin hoặc mã do khách hàng tự viết | VM/microVM hoặc runtime cô lập mạnh theo threat model | Ranh giới guest/host, secret/network, quota và giám sát được kiểm chứng |
| Tác vụ phân tích dữ liệu nhạy cảm nhiều tenant | Workload/credential tách theo phạm vi; cân nhắc cô lập mạnh hơn | Tenant scope tại dữ liệu, hạn blast radius và cleanup |
| Dịch vụ hệ thống có đặc quyền | Tách process và privilege domain, loại chức năng không tin cậy | Không nhập input nguy hiểm trực tiếp vào cùng quyền |

Yếu tố đánh đổi gồm tốc độ khởi động, RAM/CPU, số lượng sandbox đồng thời, khả năng vận hành, quản lý image/kernel, xử lý log và chi phí. Tuy nhiên **tiết kiệm vài mili-giây không phải lý do** chạy nội dung có khả năng gây khai thác trong process nắm toàn bộ secret production.

### 15.1. Mô hình isolation theo job hay theo pool?

- **Theo job:** giảm trạng thái/dữ liệu dùng chung, dễ hủy và giới hạn từng tác vụ; tăng chi phí khởi tạo.
- **Theo tenant:** tránh dùng chung process/scratch giữa tenant nếu chính sách yêu cầu; vẫn có nguy cơ trong cùng tenant và ở host.
- **Pool dùng chung:** tận dụng tài nguyên tốt, nhưng phải kiểm soát reset môi trường, cache, credential và fairness; ranh giới yếu hơn nếu chia sẻ dữ liệu không cần.

Đừng chọn chỉ bằng chi phí. Cần chứng minh mọi trạng thái tái sử dụng đều đáp ứng ràng buộc dữ liệu và quyền trong threat model.

## 16. Các sai lầm thiết kế thường gặp

### “Tách process là đủ”

Hai process vẫn cùng user, cùng secret, cùng network và cùng quyền DB. **Sửa:** xác định tài sản cần cách ly và cưỡng chế quyền thực tế ở OS, data, network và IAM.

### “Chạy trong container là sandbox tuyệt đối”

Container thường chia sẻ kernel, và cấu hình privileged/host mount có thể làm mất ý nghĩa cô lập. **Sửa:** hardening nhiều lớp, đánh giá kernel risk, cân nhắc VM với code chủ động không đáng tin.

### “Root trong container không có nguy cơ”

Ý nghĩa UID 0 phụ thuộc user namespace, capabilities, runtime, mount và kernel; nói chung không nên mặc định an toàn. **Sửa:** chạy non-root, drop capabilities và kiểm tra effective privilege.

### “Không công khai cổng là không thể kết nối”

Network egress hoặc socket nội bộ vẫn có thể cho phép truy cập dữ liệu và control plane. **Sửa:** network policy và quyền dịch vụ theo deny-by-default, test từ process thật.

### “Cgroup giúp bảo vệ dữ liệu tenant”

Cgroup chủ yếu giới hạn tài nguyên, không đưa ra quyết định quyền đối tượng. **Sửa:** authorization nghiệp vụ và tenant isolation ở API/data/worker.

### “Có seccomp thì khỏi cần kiểm tra input”

Seccomp giới hạn syscall, không ngăn mã hợp lệ truy vấn dữ liệu sai quyền hoặc ghi file sai nếu policy cho phép. **Sửa:** input validation, object authorization và filesystem/network policy.

### “Khi sandbox lỗi thì tạm chạy trực tiếp”

Fallback chạy trong API host hoặc tài khoản root làm mất ranh giới đúng lúc đang có sự cố. **Sửa:** fail securely, retry/quarantine theo policy, không tự nâng quyền.

### “Worker không nhận request ngoài nên tin dữ liệu queue”

Queue có thể mang payload do client ảnh hưởng, message cũ, hoặc bị giả từ credential lộ. **Sửa:** xác minh source/job/state, tenant scope, idempotency, quyền workload.

### “Chỉ cần giới hạn CPU và RAM”

Job vẫn có thể chiếm disk, FD, số process, mạng hoặc queue; dữ liệu cũng có thể rò dù tài nguyên bị giới hạn. **Sửa:** threat model bao phủ confidentiality, integrity và availability.

### “Đã dừng process là mọi dữ liệu đã biến mất”

File tạm, log, object storage, queue và credential có thể tồn tại sau crash. **Sửa:** cleanup bên ngoài process, TTL, kiểm tra output, thu hồi quyền và test reuse.

## 17. Bài tập tình huống: chạy plugin do khách hàng tải lên

Một SaaS cho phép khách hàng tải plugin để chuyển đổi tệp theo nhu cầu. Hiện tại plugin chạy bằng subprocess trong API pod và nhận các biến môi trường chứa token của API, URI database và secret của nhiều tenant. Pod dùng `runAsUser: 0`, mount volume chung và có kết nối tới toàn bộ mạng nội bộ. Mỗi plugin được giới hạn 30 giây nhưng không có giới hạn memory, disk hay số child process.

**Yêu cầu:**

1. Chỉ ra ít nhất **tám điểm yếu** liên quan tới process isolation và trust boundary.
2. Đề xuất kiến trúc thực thi plugin có thể bị chủ động tấn công.
3. Chọn giữa container hardening và VM/microVM; giải thích rủi ro kernel/host chung.
4. Xác định các yêu cầu về input, output, credential, egress, resource quota và cleanup.
5. Viết sáu test âm tính và hai test lỗi/vòng đời.

### 17.1. Gợi ý giải pháp

**Điểm yếu:** chạy plugin trên API pod có secret; root; mount chung; credential toàn tenant; network nội bộ rộng; thiếu resource memory/disk/PID; không kiểm tra output; không tách job/tenant; có khả năng plugin tạo subprocess; chưa có cơ chế cleanup độc lập.

**Kiến trúc:** API xác thực và kiểm tra quyền tạo job; lưu plugin/input vào vùng riêng, gắn job với tenant và digest; sandbox scheduler tạo runtime theo job với identity rất hẹp; không mount secret API; network mặc định deny; file input riêng, output riêng; giới hạn CPU/RAM/disk/PID/time; kiểm tra output trước khi đưa vào dịch vụ; có audit/TTL/cleanup độc lập.

Vì plugin là **mã tùy ý do đối tượng bên ngoài kiểm soát**, nhóm nên **đánh giá VM/microVM hoặc sandbox có ranh giới mạnh hơn container chia sẻ kernel**, đồng thời kiểm tra rủi ro hypervisor và đường vào host. Container hardening có thể là lớp bổ sung hoặc phù hợp với một mức rủi ro khác, nhưng không nên mặc nhiên coi nó đủ chống mọi nỗ lực thoát sandbox.

| Test | Kỳ vọng |
|---|---|
| Plugin thử đọc credential API hoặc secret tenant khác | Không có quyền/không có secret trong sandbox |
| Plugin thử truy cập database hoặc metadata service | Kết nối bị chặn nếu không thuộc allowlist |
| Plugin thử ghi vào vùng filesystem host | Bị từ chối; host không đổi |
| Plugin sinh nhiều child process hoặc chiếm quá quota | Bị giới hạn; không làm cạn node |
| Plugin trả output chứa `tenant=B` hoặc đường dẫn bất thường | API không chấp nhận output làm nguồn quyền |
| Plugin job A rồi job B chạy trên cùng node | B không thấy file/credential của A |
| Sandbox allocator lỗi | Không fallback chạy plugin trong API process |
| Sandbox crash hoặc timeout | Job thất bại/được retry theo policy, không để lại thực thi chạy ngầm |

**Rủi ro tồn dư:** runtime/hypervisor vẫn có thể có lỗ hổng; quyền lưu trữ có scope rộng do cấu hình nhầm; rò rỉ kênh phụ/shared resource; cập nhật kernel/image chậm. Phải ghi owner, kế hoạch vá, kiểm thử và giới hạn thiệt hại có thể chấp nhận.

## 18. Checklist review Process Isolation trước triển khai

- [ ] Đã xác định tiến trình nào nhận dữ liệu/mã ít tin cậy và tài sản cần cách ly.
- [ ] Có sơ đồ trust boundary từ client, API, job, worker tới kernel/host, file, network và dữ liệu.
- [ ] Đã chọn rõ process, container, VM/microVM theo threat model; không nhầm chúng là mức cô lập tương đương.
- [ ] Tiến trình không đặc quyền, có user/group riêng khi cần và quyền filesystem tối thiểu.
- [ ] Không cấp root/privileged/capabilities, host mounts hay socket điều khiển nếu không cần.
- [ ] Cấu hình seccomp/LSM/namespaces có hiệu lực và được kiểm thử trên runtime mục tiêu.
- [ ] Filesystem/root read-only khi phù hợp, scratch riêng, giới hạn kích thước và dọn sau job.
- [ ] Không đặt token/secret production không cần trong process xử lý dữ liệu không tin cậy.
- [ ] Network/IPC bị giới hạn theo mục đích, không mặc định tin mạng nội bộ.
- [ ] Quyền business và tenant scope được kiểm tra trước và tại các điểm thực thi quan trọng.
- [ ] Worker/DB/storage có IAM theo least privilege; không dựa vào PID hay namespace như bằng chứng phân quyền.
- [ ] Có giới hạn CPU, RAM, disk, PID, FD, timeout, concurrency và quota theo tenant.
- [ ] Input/version và output được kiểm tra; không dùng output sandbox tự khai làm thẩm quyền.
- [ ] Sandbox không khởi động khi thiếu policy bắt buộc; không fallback sang quyền rộng hơn.
- [ ] Crash, retry, duplicate, cancel và cleanup có trạng thái và idempotency phù hợp.
- [ ] Có test âm tính truy cập secret/host/network/tenant khác và test lỗi tài nguyên.
- [ ] CI/CD/admission chặn cấu hình mất isolation; rollback không đưa privileged mode trở lại.
- [ ] Đã đối chiếu manifest với effective runtime, ghi bằng chứng, owner và rủi ro tồn dư.

**Kết luận:** **Process isolation** là cách tạo và kiểm soát ranh giới giữa các thành phần thực thi, giúp giới hạn ảnh hưởng khi một tiến trình hỏng hoặc bị chiếm quyền. Nhưng **process riêng, container riêng hay PID khác nhau không tự đủ**: vẫn phải hạn chế quyền hệ điều hành, file, network, credential, tài nguyên và hành động nghiệp vụ. Bằng cách đặt trust boundary rõ, kết hợp **least privilege, secure defaults, defense in depth, fail securely** và kiểm thử trên runtime thật, kiến trúc có thể giảm đáng kể blast radius và có bằng chứng an toàn **trước khi triển khai**.

# Quản lý ngoại lệ khi ứng dụng cần quyền bổ sung

## 1. Bối cảnh: khi chính sách bảo mật và nhu cầu vận hành xung đột

Trong hệ thống container, một ứng dụng thường nên chạy bằng tài khoản **non-root**, bỏ các Linux capabilities không cần thiết, không nâng đặc quyền, sử dụng seccomp và các chính sách truy cập bắt buộc (MAC) như AppArmor/SELinux khi nền tảng hỗ trợ. Cấu hình này giảm nguy cơ tiến trình ứng dụng bị khai thác rồi thực hiện thao tác đặc quyền trên kernel hoặc tài nguyên dùng chung.

Tuy nhiên, không phải workload nào cũng có thể chạy với cùng một mẫu chính sách. Chẳng hạn, ứng dụng cũ cần bind cổng đặc quyền; một agent được phê duyệt cần thu thập tín hiệu kernel; một chương trình cần thao tác trên thiết bị cụ thể; hoặc một thao tác hợp lệ bị profile seccomp ngăn vì syscall không nằm trong danh sách cho phép.

Phản xạ nguy hiểm là sửa lỗi bằng cách thêm `privileged: true`, `CAP_SYS_ADMIN`, `seccompProfile: Unconfined` hoặc tắt AppArmor/SELinux trên toàn bộ cluster. Những thao tác này có thể khiến ứng dụng chạy được, nhưng **mở rộng quyền vượt rất xa nhu cầu ban đầu** và làm yếu nhiều lớp phòng vệ.

Trong chương **Chính sách kernel** của module **DEVSECOPS_CONTAINER_SECURITY**, bài học này hướng dẫn cách **quản lý ngoại lệ có bằng chứng**, từ lúc phát hiện lỗi đến khi phê duyệt, triển khai, kiểm tra, giám sát, hết hạn và thu hồi. Tư duy này còn liên quan đến an toàn image, quét lỗ hổng, SBOM, registry, Linux privileges, Kubernetes admission, secrets và ứng phó sự cố: một ngoại lệ kernel không thể được xem xét tách rời độ tin cậy của workload được cấp quyền.

**Nguyên tắc trung tâm:** *không phê duyệt đặc quyền vì một ứng dụng “không chạy được”; chỉ cân nhắc một quyền cụ thể khi đã chứng minh thao tác hợp lệ cần quyền ấy và không có giải pháp ít rủi ro hơn*.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt lỗi quyền kernel với lỗi DAC/volume, RBAC, network, resource limits hoặc lỗi ứng dụng.
2. Đề xuất phương án thay đổi thiết kế trước khi cấp thêm capability, syscall, thiết bị hoặc host namespace.
3. Phân loại mức độ rủi ro của ngoại lệ theo phạm vi quyền, môi trường, thời gian và khả năng bị khai thác.
4. Xây dựng hồ sơ yêu cầu/phê duyệt, điều kiện bù trừ, kế hoạch kiểm thử và thu hồi ngoại lệ.
5. Minh họa ngoại lệ hẹp cho `NET_BIND_SERVICE` trong Docker/Kubernetes, đồng thời xác minh quyền thực tế.
6. Hiểu cách Pod Security Admission, seccomp, AppArmor/SELinux, RBAC và image verification tác động đến quy trình ngoại lệ.
7. Biết khi nào phải từ chối hoặc chuyển phương án sang một helper/agent được cô lập.

## 2. Thế nào là một ngoại lệ bảo mật?

**Baseline** là tập chính sách tối thiểu được áp cho workload bình thường. **Ngoại lệ** là việc cho phép một workload đã định danh đi ra ngoài baseline trong **phạm vi được phê duyệt**, có chủ sở hữu, lý do, bù trừ rủi ro và hạn dùng.

Ví dụ baseline Kubernetes cho ứng dụng Linux có thể yêu cầu:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  seccompProfile:
    type: RuntimeDefault
containers:
  - name: app
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop: ["ALL"]
~~~

Đoạn trên chỉ minh họa các trường chính, **không phải manifest Pod đầy đủ**. Chính sách thực tế phải xét quyền đọc/ghi volume, user/group, resources, image digest, network, service account và khả năng tương thích ứng dụng.

Một ngoại lệ tốt khác hoàn toàn việc tắt policy:

| Thuộc tính | Ngoại lệ có kiểm soát | Bỏ kiểm soát thiếu an toàn |
|---|---|---|
| Đối tượng | Một service, image digest, môi trường và namespace rõ ràng | “Mọi container trong cluster” |
| Quyền | Một capability hoặc tập syscall tối thiểu đã chứng minh | `privileged` hoặc `Unconfined` không giới hạn |
| Người chịu trách nhiệm | App owner, platform owner và người phê duyệt rủi ro | Không ai quản lý |
| Thời hạn | Có expiry và lịch xem xét lại | Để vĩnh viễn |
| Bằng chứng | Reproducer, logs, test và phân tích nguy cơ | “Ứng dụng lỗi, cấp quyền cho chạy” |
| Kiểm soát bù trừ | Danh tính ít quyền, network, LSM, runtime telemetry, node isolation | Đồng thời tắt logging/monitoring |
| Kết thúc | Có quy trình xóa cấu hình ngoại lệ và kiểm tra hồi quy | Ngoại lệ tồn tại khi nhu cầu đã hết |

Không phải lỗi nào cũng cần ngoại lệ. Nhiều trường hợp nên **sửa cấu hình sở hữu tệp, thay endpoint, bổ sung mount ghi hợp lệ hoặc sửa code**.

## 3. Lớp nào đang từ chối thao tác?

Một ứng dụng ghi “Operation not permitted” (`EPERM`) hoặc “Permission denied” (`EACCES`) có thể bị chặn bởi nhiều cơ chế khác nhau. Không thể chỉ đọc chuỗi lỗi rồi quyết định thêm `CAP_SYS_ADMIN`.

| Nơi kiểm tra | Dấu hiệu/câu hỏi | Biện pháp đúng hướng |
|---|---|---|
| DAC, UID/GID, ACL | Process không sở hữu file, thiếu quyền đọc/ghi | Điều chỉnh owner/mode, `fsGroup`, volume và đường dẫn ghi |
| Read-only root filesystem | Ứng dụng muốn ghi vào `/var/log` hoặc `/tmp` | Dùng stdout/stderr, `emptyDir` có giới hạn, đường dẫn ghi riêng |
| Linux capabilities | Một thao tác quản trị đặc quyền cần capability tương ứng | Đổi thiết kế hoặc cấp đúng capability đã chứng minh |
| `no_new_privs` / setuid/file caps | Executable dự định tăng quyền khi `execve` | Loại nhu cầu nâng quyền hoặc tách helper; không tắt kiểm soát tùy tiện |
| Seccomp | Syscall bị profile lọc; có thể nhận `EPERM` hoặc bị kết thúc tùy action | Xác minh syscall, dùng profile hẹp hơn mà vẫn chặn thao tác nguy hiểm |
| AppArmor | Log audit có AppArmor denial và profile liên quan | Sửa path/permission hợp lệ hoặc cập nhật profile cụ thể |
| SELinux | AVC denial, context không tương thích | Kiểm tra labeling, dùng policy tối thiểu cho đúng domain/type |
| User namespace | Capability chỉ có hiệu lực trong phạm vi user namespace liên quan | Kiểm tra mapping và loại tài nguyên, tránh tự động cấp quyền host |
| Mount/device cgroup | Không thấy thiết bị hoặc không được truy cập device node | Xác định thiết bị hợp lệ, mount/device plugin quyền hẹp |
| Kubernetes admission | API từ chối Pod trước khi chạy | Xem policy vi phạm; không thay runtime capability để sửa admission |
| Kubernetes RBAC | Service account nhận HTTP 403 khi gọi API | Sửa Role/RoleBinding đúng verb/resource, không thêm Linux capability |
| Network policy/DNS | Kết nối bị từ chối/timeout | Xác minh ingress/egress, service DNS, TLS, không tắt seccomp |
| CPU/RAM/PIDs limits | `OOMKilled`, throttling, không tạo được process | Profile tài nguyên và điều chỉnh request/limit có bằng chứng |

**Phân biệt nơi thất bại:** Pod không được admission, container không start được, ứng dụng start nhưng syscall lỗi, và ứng dụng start thành công nhưng network không hoạt động là bốn điểm khác nhau trong vòng đời.

### 3.1. Quy trình chẩn đoán tối thiểu

Trước khi xin ngoại lệ, nhóm phát triển nên ghi lại:

1. Hành động nghiệp vụ nào đang thất bại, trong phiên bản image nào và môi trường nào?
2. Lỗi chính xác xảy ra ở application log, Pod Events, kernel audit hay policy engine?
3. UID/GID, các tập capability thực tế, seccomp/LSM, mounts, namespace và service account của tiến trình?
4. Lỗi có xảy ra khi chạy bằng thiết kế ít quyền khác không (cổng cao, mount riêng, đường dẫn ghi khác)?
5. Có tái hiện ổn định được trên **lab cô lập** mà không nới chính sách production không?

Ví dụ các lệnh đọc (thay namespace/Pod/container tương ứng):

~~~bash
kubectl -n <namespace> describe pod <pod>
kubectl -n <namespace> get pod <pod> -o yaml
kubectl -n <namespace> logs <pod> -c <container> --previous
kubectl -n <namespace> get events --sort-by=.lastTimestamp
~~~

`--previous` chỉ trả log container trước nếu có và còn lưu. Lệnh `kubectl get pod -o yaml` có thể chứa dữ liệu nhạy cảm trong một số trường (ví dụ biến môi trường), nên **kiểm soát quyền đọc, redaction và nơi lưu bằng chứng**.

Nếu được phép quan sát bên trong container:

~~~bash
id
grep -E '^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):' /proc/self/status
cat /proc/self/attr/current
~~~

`/proc/self/attr/current` có thể hiển thị thông tin security domain/profile tùy LSM và môi trường, hoặc báo lỗi trên hệ thống không hỗ trợ. `Seccomp: 2` thường biểu thị seccomp filter mode, **không cho biết cụ thể syscall nào bị chặn**.

## 4. Ma trận ngoại lệ: quyền nào thực sự được xin?

Các quyền có phạm vi rủi ro rất khác nhau:

| Yêu cầu | Cơ chế | Đánh giá ban đầu | Hướng ưu tiên |
|---|---|---|---|
| Web server cần nghe cổng 80 | `CAP_NET_BIND_SERVICE` trên môi trường có privileged port | Có thể xem xét, phạm vi tương đối hẹp | Dùng port 8080 + ingress trước; nếu không được, cấp đúng capability |
| Ứng dụng muốn ghi thư mục tạm | Filesystem/mount | Thường **không phải** ngoại lệ kernel | `emptyDir` hoặc volume ghi được; giữ root filesystem chỉ đọc |
| App cần thao tác route/firewall | `CAP_NET_ADMIN` | Rủi ro cao, nhất là với host networking | Đưa cấu hình mạng sang platform controller/helper |
| Agent cần quan sát BPF/performance | `CAP_BPF`/`CAP_PERFMON` và yêu cầu kernel liên quan | Rủi ro cao, phụ thuộc kernel/node | Agent chuyên dụng, node pool cô lập, kiểm soát attach/telemetry |
| App cần đọc memory/process khác | `CAP_SYS_PTRACE` | Rủi ro cao do nguy cơ đọc secret | Dùng kênh metrics/logs trước; debug có phê duyệt và giới hạn thời gian |
| App cần mount filesystem | `CAP_SYS_ADMIN` hoặc quyền liên quan | Rủi ro rất cao | Dùng CSI/volume mount bởi kubelet/platform; tách daemon chuyên trách |
| Trình điều khiển cần thiết bị | `/dev/...`, device plugin, quyền device | Phụ thuộc loại thiết bị, có thể rất cao | Device plugin/volume được duyệt, không cấp toàn bộ `/dev` |
| App bị chặn bởi seccomp | Profile `RuntimeDefault`/`Localhost` | Phụ thuộc syscall và nhu cầu | Profile được review chỉ nới syscall tối thiểu nếu khả thi |
| App bị AppArmor/SELinux chặn path | MAC policy | Phụ thuộc dữ liệu và filesystem | Điều chỉnh rule/type/path hẹp, không tắt MAC toàn máy |
| App yêu cầu `privileged: true` | Nới nhiều giới hạn đồng thời | Đặc biệt nghiêm trọng | Từ chối mặc định; thiết kế lại hoặc agent biệt lập |

Đánh giá này mang tính **định hướng**, không phải một hệ thống cho phép tự động. Một capability “hẹp” vẫn có thể nguy hiểm với workload internet-facing chứa secret hoặc node dùng chung; một agent có đặc quyền cao có thể là thành phần nền tảng cần thiết nhưng phải nhận chế độ quản trị khác.

## 5. Cây quyết định: tránh ngoại lệ trước khi cấp ngoại lệ

~~~mermaid
flowchart TD
    A["Ứng dụng lỗi / cần thao tác đặc quyền"] --> B{"Đã xác định cơ chế đang chặn?"}
    B -->|"Chưa"| C["Thu thập logs, events, audit, UID, caps, profile"]
    C --> B
    B -->|"Có"| D{"Có thể sửa code/config/kiến trúc<br/>mà không thêm quyền?"}
    D -->|"Có"| E["Thực hiện giải pháp ít quyền; kiểm thử"]
    D -->|"Không"| F{"Quyền yêu cầu có phạm vi hẹp<br/>và nguy cơ chấp nhận được?"}
    F -->|"Không"| G["Tách helper/agent, node pool, sandbox<br/>hoặc từ chối yêu cầu"]
    F -->|"Có"| H["Định nghĩa ngoại lệ cụ thể:<br/>ai, quyền gì, ở đâu, đến khi nào"]
    H --> I["Threat model + kiểm soát bù trừ + reviewer"]
    I --> J{"Phê duyệt?"}
    J -->|"Không"| G
    J -->|"Có"| K["Triển khai có policy và audit<br/>qua CI/GitOps"]
    K --> L["Kiểm tra runtime + theo dõi + expiry"]
    L --> M["Thu hồi khi hết nhu cầu / hết hạn"]
~~~

Thứ tự lựa chọn nên là:

1. **Loại nhu cầu quyền:** sửa ứng dụng hoặc thay hạ tầng giao tiếp.
2. **Dùng khả năng chuẩn của platform:** Ingress, Service, volume, CSI, CNI, device plugin, secret store thay vì tự điều khiển kernel.
3. **Tách chức năng đặc quyền:** một helper/agent chuyên trách thay cho cấp quyền cao cho web server.
4. **Cấp ngoại lệ nhỏ nhất:** capability hoặc profile được kiểm toán, chỉ cho workload cần thiết.
5. **Cô lập đặc biệt:** nếu quyền thực sự nguy hiểm, dùng dedicated nodes, namespace/policy riêng và các biện pháp giảm blast radius.
6. **Từ chối:** nếu không thể chứng minh nhu cầu, giám sát hoặc thu hồi, không chấp thuận.

Một quy trình ngoại lệ có chất lượng được đo bằng **số quyền dư thừa đã loại bỏ**, không phải số ticket được duyệt.

## 6. Hồ sơ xin ngoại lệ: thông tin bắt buộc

Đơn xin quyền phải đủ để người phê duyệt hiểu rủi ro mà **không cần dựa vào lời hứa miệng**. Dưới đây là mẫu dữ liệu YAML **quản trị thay đổi**, *không phải Kubernetes resource* và không được gửi trực tiếp bằng `kubectl apply`:

~~~yaml
exception_id: SEC-EX-2026-0042
title: Temporary NET_BIND_SERVICE permission for legacy listener
requester_team: checkout-platform
technical_owner: oncall-checkout
security_reviewer: assigned-in-ticket
workload:
  cluster: lab-cluster
  namespace: checkout-lab
  kind: Deployment
  name: legacy-web
  container: web
  image_digest: "registry.example.com/team/legacy-web@sha256:REPLACE_WITH_REAL_DIGEST"
justification:
  business_need: "Legacy dependency listens on TCP/80"
  operation: "bind privileged TCP port"
  error_evidence: "issue/SEC-EX-2026-0042#reproducer"
  alternatives_considered:
    - "Move application listener to 8080 (planned)"
    - "Terminate 80/443 at ingress (partially in place)"
requested_change:
  linux_capabilities_add:
    - NET_BIND_SERVICE
  linux_capabilities_drop:
    - ALL
  allow_privilege_escalation: false
  seccomp: RuntimeDefault
scope:
  environment: staging
  namespace: checkout-lab
  max_replicas: 2
expiry: "2027-01-31T23:59:59Z"
compensating_controls:
  - "Non-root process and read-only root filesystem"
  - "Restricted service-account RBAC"
  - "Default-deny egress with explicit allows"
  - "Runtime audit and alerting"
validation:
  tests: "security-lab/test-legacy-web"
  rollback: "Remove capabilities.add and deploy listener on 8080"
approval:
  status: pending
  change_ticket: SEC-EX-2026-0042
~~~

Các định danh, URL và thời hạn trên **chỉ mang tính minh họa**; không phải ngoại lệ đã được duyệt. Trong hệ thống thật, thông tin người phê duyệt, quyết định và evidence phải lưu ở nguồn có audit và quyền truy cập phù hợp. Không ghi private key, service-account token hoặc secret vào ticket.

### 6.1. Hồ sơ nên chứng minh điều gì?

**Nhận diện chính xác:** không chỉ ghi “Deployment X” mà còn xác định cluster, namespace, container, image digest, môi trường, owner và phiên bản policy.

**Vấn đề đã tái hiện:** log hoặc lỗi cụ thể, syscall/hành động liên quan, cấu hình baseline và thời điểm. Nếu chỉ có “permission denied”, hồ sơ chưa đủ.

**Giải pháp thay thế:** tại sao không thể dùng cổng cao, sửa file permissions, thiết kế API hoặc helper riêng ngay?

**Giới hạn quyền:** capability chính xác, syscall/profile delta, đường dẫn AppArmor/SELinux, thiết bị cụ thể, namespace và thời hạn.

**Đánh giá rủi ro:** workload có nhận traffic không tin cậy? Có secret nhạy cảm? Chia sẻ node? Nếu bị chiếm quyền, điều xấu nhất có thể xảy ra là gì?

**Bù trừ và đo lường:** runtime alert, audit logs, image verification, node isolation, network policy, resource caps và mức quan sát được.

**Khả năng thu hồi:** commit/patch loại ngoại lệ, điều kiện rollback, chủ sở hữu và ngày hết hạn.

## 7. Phân loại mức rủi ro và thẩm quyền phê duyệt

Không thể đánh giá quyền chỉ bằng tên capability. Kết hợp **phạm vi quyền**, **mức phơi lộ**, **tài sản truy cập**, **mức cô lập**, **khả năng bị khai thác** và **khả năng phát hiện/khôi phục**.

| Yếu tố | Câu hỏi | Dấu hiệu làm tăng rủi ro |
|---|---|---|
| Loại quyền | Kernel capability, thiết bị, mount, host namespace hay syscall nào? | `SYS_ADMIN`, privileged, hostPID/hostNetwork, cgroupfs ghi |
| Đầu vào | Workload có nhận request/ dữ liệu không tin cậy? | Internet-facing, thực thi plugin hoặc code người dùng |
| Dữ liệu | Có secret, hostPath, database credential hay volume dùng chung? | Credential quyền rộng, dữ liệu nhạy cảm |
| Phạm vi | Ngoại lệ áp một container hay cả node/namespace/cluster? | Policy cluster-wide, được áp cho mọi image |
| Đường tấn công khác | Token Kubernetes hoặc Docker socket có thể bị lạm dụng? | RBAC rộng, Docker socket/host device mounts |
| Tính giám sát | Có thấy process, syscall, audit và network không? | Không có telemetry hoặc logs không được giữ |
| Thời gian | Ngoại lệ chỉ cho một migration hay vĩnh viễn? | Không có expiry |
| Khả năng thu hồi | Có thể redeploy/rollback theo SLO? | Không có kế hoạch hoặc thiếu môi trường thử nghiệm |

### 7.1. Khung quyết định nội bộ minh họa

| Mức | Ví dụ điều kiện | Đường phê duyệt minh họa |
|---|---|---|
| **Thấp hơn** | Ngoại lệ hẹp cho listener trong staging, non-root, network cô lập | App owner + platform/security theo policy của tổ chức |
| **Trung bình** | Custom seccomp/AppArmor profile cho một service không public, có test | Platform security review + owner vận hành |
| **Cao** | `NET_ADMIN` trong namespace riêng, thiết bị đặc thù, host mount chỉ đọc | Security architecture review + platform lead + owner chấp nhận rủi ro |
| **Rất cao** | `SYS_ADMIN`, privileged, host namespaces, bỏ seccomp/LSM | Mặc định từ chối; chỉ có thể cân nhắc kiến trúc cô lập và phê duyệt cấp cao theo chính sách |

Đây là **ví dụ khung quản trị**, không phải quy tắc pháp lý hay chính sách tổ chức mặc định. Với workload có đặc quyền cao, phương án hợp lý có thể là triển khai bằng operator/node agent do platform team quản lý thay vì “ngoại lệ” cho application team.

### 7.2. Quy tắc hai lớp phê duyệt

Tối thiểu nên có hai góc nhìn độc lập:

- **Chủ hệ thống/ứng dụng:** xác nhận nhu cầu nghiệp vụ, hành vi ứng dụng, phương án thay thế, kiểm thử và rollback.
- **Bảo mật/nền tảng:** xác nhận phạm vi quyền, tính cô lập, khả năng giám sát, bù trừ, tác động lên host và tính thực thi policy.

Khi rủi ro đáng kể, người chấp nhận rủi ro còn phải có **thẩm quyền chịu trách nhiệm** và quyết định được lưu vết. Chính người viết manifest không nên là người duy nhất có quyền tự duyệt ngoại lệ làm yếu policy.

## 8. Ngoại lệ capabilities: chọn và xác minh đúng quyền

### 8.1. Trường hợp NET_BIND_SERVICE

Giả sử ứng dụng cũ phải bind TCP port 80 trên Linux, trong môi trường `net.ipv4.ip_unprivileged_port_start` đang yêu cầu quyền với các privileged ports. Đừng mặc định thêm `NET_ADMIN` hay `SYS_ADMIN`.

**Phương án ưu tiên:** thay ứng dụng nghe trên 8080, cấu hình Ingress/Service nhận traffic bên ngoài và chuyển tiếp đến 8080. Phần lớn web service không cần tự có khả năng bind cổng đặc quyền trong container.

Nếu chưa thể thay đổi do ràng buộc phần mềm cũ, có thể xem xét chỉ `CAP_NET_BIND_SERVICE` với các lớp bảo vệ còn lại.

Ví dụ một phần `securityContext` ở **cấp container**:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
~~~

**Lưu ý:** Kubernetes liệt kê tên capability **không có tiền tố `CAP_`**. Việc capability có Effective trong chính tiến trình non-root sau `execve` còn phụ thuộc cách runtime thiết lập tiến trình và các quy tắc file/ambient/permitted capabilities; cần kiểm tra trên cluster thật. Không tuyên bố thành công chỉ vì admission chấp nhận manifest.

Một số runtime/network namespace cấu hình `ip_unprivileged_port_start` khiến cổng 80 **không còn cần** `NET_BIND_SERVICE`. Trong trường hợp đó, ngoại lệ không được chứng minh là cần thiết và phải xem lại yêu cầu.

### 8.2. Cách kiểm tra không gây thay đổi nguy hiểm

Với Docker lab:

~~~bash
docker run --rm --name privilege-check \
  --cap-drop ALL --cap-add NET_BIND_SERVICE \
  --security-opt no-new-privileges \
  --network none --read-only \
  alpine:3.20 \
  sh -c 'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status'
~~~

Ở đây container không mở cổng và không chạy lệnh đặc quyền; mục tiêu chỉ là **quan sát cấu hình và capabilities thực tế**. Chạy trên Docker Engine Linux trong lab được phép. Nếu muốn so sánh với non-root, bổ sung `--user 10001:10001` và quan sát sự khác biệt, không suy luận Effective bits trước khi đo.

Trên môi trường có bộ libcap:

~~~bash
capsh --decode=0x0000000000000400
~~~

Mask ở đây minh họa capability bit 10 (`CAP_NET_BIND_SERVICE`) theo Linux capability numbering thông thường. Không giả định mask khác trong quá trình chạy có đúng từng bit chỉ bằng so sánh nguyên chuỗi hexadecimal: cần giải mã hoặc sử dụng công cụ phân tích phù hợp.

### 8.3. Những ngoại lệ capabilities không nên là “quick fix”

- `CAP_SYS_ADMIN` bao quát nhiều thao tác quản trị; nếu app cần mount, cân nhắc CSI/kubelet hoặc helper tin cậy trước.
- `CAP_NET_ADMIN` có thể thay đổi cấu hình mạng trong namespace liên quan; nguy hiểm hơn khi dùng hostNetwork.
- `CAP_SYS_PTRACE` có thể hỗ trợ quan sát tiến trình khác trong các điều kiện phù hợp; rủi ro đọc secret.
- `CAP_DAC_OVERRIDE` có thể bỏ qua nhiều kiểm tra quyền file thông thường.
- `CAP_BPF` và `CAP_PERFMON` phụ thuộc kernel và mô hình giám sát; phù hợp hơn với agent nền tảng đã được review.

Kernel capabilities **không thay thế quyền RBAC Kubernetes**. Một Pod không tạo được Job qua API cần được kiểm tra ServiceAccount/Role/RoleBinding, không phải tự ý thêm Linux capability.

## 9. Ngoại lệ seccomp: sửa đúng syscall, không tắt toàn bộ

### 9.1. RuntimeDefault, Localhost và Unconfined

Kubernetes cho Linux container các lựa chọn chính:

| Profile type | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `RuntimeDefault` | Dùng seccomp profile mặc định của container runtime trên node | Nên là điểm bắt đầu cho đa số ứng dụng |
| `Localhost` | Dùng profile được đặt trên node tương ứng theo vị trí kubelet quản lý | Phù hợp ngoại lệ cụ thể sau khi review và triển khai profile |
| `Unconfined` | Không áp lọc seccomp của profile | Rủi ro cao; không là cách khắc phục mặc định |

Nếu seccomp không được khai báo, kết quả còn phụ thuộc cấu hình kubelet/runtime, bao gồm việc bật `seccompDefault`. **Không giả định mọi Pod tự động nhận RuntimeDefault** chỉ vì cluster sử dụng Kubernetes phiên bản mới.

Ví dụ cấu hình Pod sử dụng runtime default:

~~~yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
~~~

Nếu cần profile riêng đã review:

~~~yaml
spec:
  securityContext:
    seccompProfile:
      type: Localhost
      localhostProfile: profiles/legacy-worker.json
~~~

`localhostProfile` là đường dẫn tương đối theo thư mục seccomp profile mà kubelet sử dụng trên node; không phải URL registry và không phải đường dẫn một tệp bất kỳ trong container. Phải **triển khai profile tới tất cả node có thể chạy workload** hoặc giới hạn scheduling vào node pool đã được chuẩn bị.

### 9.2. Quy trình xin nới seccomp

1. **Xác nhận lỗi:** lấy lỗi và sự kiện seccomp/audit có liên hệ trực tiếp đến tiến trình, syscall, kiến trúc CPU và profile hiện tại.
2. **Kiểm tra phương án khác:** nâng cấp library, sửa code, đổi cách truy cập resource. Syscall mới không phải lúc nào cũng cần thiết với logic nghiệp vụ.
3. **Đánh giá syscall:** syscall thực hiện chức năng gì, nhận tham số nào, nguy cơ tác động tài nguyên kernel ra sao?
4. **Tạo profile tùy chỉnh hẹp:** bắt đầu từ baseline phù hợp, chỉ thay quy tắc cần thiết, không mở rộng `Unconfined`.
5. **Thử ở lab:** test bình thường, negative test các syscall cần bị từ chối, test sau khi cập nhật image/kernel/runtime.
6. **Triển khai có kiểm soát:** quản lý version của profile, phân phối đúng node, chính sách admission và rollback.
7. **Theo dõi và hết hạn:** lưu phiên bản profile, image digest, log violation và ngày review.

**Một lệnh `strace` cho thấy syscall bị lỗi không đủ để quy kết seccomp** vì syscall cũng có thể bị capability check, LSM hoặc kernel từ chối. Bản thân `strace` còn có thể bị hạn chế bởi quyền tracing; không nên cấp `SYS_PTRACE` cho production app chỉ để thử đo nhanh.

## 10. Ngoại lệ AppArmor và SELinux: không tắt MAC toàn host

Seccomp lọc syscalls; **AppArmor và SELinux** là các cơ chế Mandatory Access Control dùng quy tắc/profile/label để hạn chế tương tác với tài nguyên. Chúng giải quyết vấn đề khác nhau, dù có thể cùng từ chối một thao tác.

### 10.1. AppArmor

AppArmor thường áp policy dựa vào profile và path/quyền tương ứng. Một ứng dụng bị chặn khi đọc hoặc ghi một đường dẫn phải được đối chiếu:

- Profile nào đang thực sự áp cho tiến trình?
- Path nào bị từ chối? Workload có lý do nghiệp vụ không?
- File/volume có mount đúng và UID/GID đủ quyền không?
- Có thể đổi path sang volume riêng hoặc stdout thay vì mở quyền cho profile không?

Với Kubernetes hỗ trợ trường cấu hình phù hợp:

~~~yaml
securityContext:
  appArmorProfile:
    type: Localhost
    localhostProfile: team-legacy-reader
~~~

Profile `team-legacy-reader` là **tên một profile đã được nạp trên node phù hợp**, không phải nội dung profile hoặc file cấu hình tự động được tạo. Triển khai và quản lý profile là phần công việc của đội nền tảng. Trường `appArmorProfile` có hành vi phụ thuộc phiên bản Kubernetes/node; cần kiểm tra hỗ trợ và cấu hình AppArmor thực tế trên cluster.

Nếu profile cần thêm quyền đọc, chỉ bổ sung **đúng path và loại quyền**, không chuyển toàn bộ ứng dụng sang `Unconfined`. Khi AppArmor không được hỗ trợ trên node, yêu cầu `Localhost` có thể làm Pod không chạy; điều đó cần được xử lý bằng node eligibility hoặc chính sách triển khai, không bằng cách tắt enforcement đại trà.

### 10.2. SELinux

SELinux dựa trên **security context/label** và policy cho các domain/type. Một `AVC denial` có thể chỉ ra domain của tiến trình không được phép tương tác với đối tượng theo label của nó. Điều tra cần:

1. Xác định domain của tiến trình và label của object.
2. Kiểm tra mount/volume/đường dẫn có được label đúng không.
3. Xác nhận thao tác hợp lệ và mức độ nhạy cảm của đối tượng.
4. Sửa labeling hoặc thêm rule tối thiểu theo quy trình quản trị SELinux.
5. Kiểm thử tác động và lưu audit; tránh tắt SELinux toàn host.

Không nên xử lý `permission denied` bằng cách chuyển SELinux sang permissive/disabled trên node dùng chung nếu chưa có đánh giá rủi ro nghiêm túc. Thực hiện tác vụ chẩn đoán/labeling cần đặc quyền và quy trình riêng của platform team.

## 11. Khi workload đòi thiết bị, host namespace hoặc privileged mode

Đây thường là các yêu cầu vượt ngoài ranh giới ngoại lệ thông thường của ứng dụng.

### 11.1. Thiết bị

Agent GPU, đo đạc phần cứng hoặc workload đặc thù có thể cần thiết bị. Trước khi cấp `--privileged` hoặc bind-mount `/dev`:

- Xác định **thiết bị cụ thể**, hoạt động read/write nào cần thiết và driver hỗ trợ.
- Xem khả năng cấp qua **Kubernetes device plugin** hoặc cơ chế của platform.
- Giữ node, container và kernel driver được vá; giảm quyền device và capabilities không liên quan.
- Kiểm tra security implications của driver và phạm vi kernel API.
- Cô lập workload đặc quyền khỏi tenant kém tin cậy khi cần.

### 11.2. Host PID/IPC/network và hostPath

Chia sẻ host namespaces tăng bề mặt quan sát và tác động. Không cấp `hostPID`, `hostIPC`, `hostNetwork` hay hostPath chỉ vì ứng dụng báo lỗi không rõ.

Ví dụ agent cần quan sát node có thể yêu cầu quyền đặc biệt; cần:

- Đưa agent ra khỏi không gian ứng dụng công khai.
- Dùng service account riêng, không mount secret ứng dụng.
- Giới hạn node pool và danh sách image/phiên bản đã phê duyệt.
- Xem xét seccomp/LSM profile, capabilities, các mount cụ thể và quyền read-only.
- Bật audit, kiểm soát thay đổi và lịch quay vòng phiên bản.

### 11.3. Privileged là một trạng thái rủi ro, không phải một capability

Với Docker, `--privileged` mở rộng capabilities và quyền thiết bị đáng kể, đồng thời có thể nới các kiểm soát runtime như seccomp/AppArmor/SELinux tùy engine. Trong Kubernetes, `privileged: true` cũng vượt ra ngoài nhiều cơ chế hạn chế thông thường của container.

Khi một workload xin đặc quyền như vậy, hội đồng phê duyệt cần xem đây là **ngoại lệ kiến trúc đặc biệt**:

- Có thể thay bằng agent/DaemonSet chuyên dụng không?
- Cần quyền trên toàn node hay chỉ một thiết bị?
- Nếu bị chiếm quyền, có thể ảnh hưởng kernel host hoặc workload khác không?
- Có thể đặt trên node riêng hoặc trong sandbox phù hợp không?
- Ai chịu trách nhiệm cập nhật, cô lập và ứng phó sự cố?

Trừ khi đáp ứng yêu cầu rất đặc thù và có quản trị phù hợp, **từ chối privileged** là quyết định hợp lý.

## 12. Kubernetes admission: ngoại lệ không được “đục lỗ” chính sách toàn cluster

### 12.1. Baseline/Restricted và phạm vi chính sách

Kubernetes Pod Security Standards đưa ra các mức như **Baseline** và **Restricted**. Với Linux containers ở mức Restricted, các yêu cầu bao gồm, theo phạm vi/version tương ứng:

- Không chạy privileged; hạn chế host namespaces và một số kiểu host mounts.
- Drop `ALL` capabilities; với capability được bổ sung, chính sách Restricted chỉ cho phép `NET_BIND_SERVICE`.
- Bật seccomp profile hợp lệ như `RuntimeDefault` hoặc `Localhost`.
- Giới hạn privilege escalation; yêu cầu thực thi non-root theo chính sách.

**Ngoại lệ thêm `NET_ADMIN` hoặc `SYS_ADMIN` sẽ xung đột với policy Restricted**, dù trong manifest có ghi lý do. Một annotation tự đặt kiểu `security.exception: approved` **không tự động** khiến Pod Security Admission chấp nhận Pod.

### 12.2. Cẩn thận với ngoại lệ theo namespace

Pod Security Admission có các cơ chế cấu hình enforcement và exemption riêng theo phạm vi được quản trị. **Không nên hạ nhãn cả namespace từ Restricted xuống Privileged chỉ để cho một container hoạt động** nếu namespace chứa nhiều workload khác: điều đó mở rộng ngoại lệ ngoài đối tượng xin quyền.

Các mô hình quản trị an toàn hơn có thể gồm:

1. Không cấp ngoại lệ nếu giải pháp ít đặc quyền đã đủ.
2. Chuyển workload thực sự đặc biệt sang **namespace riêng** với quyền tạo/sửa Pod rất hạn chế và guardrails bổ sung.
3. Nếu tổ chức dùng policy engine khác có hỗ trợ **ngoại lệ được gắn với danh tính/đối tượng cụ thể**, áp điều kiện chính xác theo workload, image digest, user và thời hạn.
4. Với đặc quyền ảnh hưởng node, đưa workload vào **node pool/agent channel riêng** và review kiến trúc.

Giải pháp nào cũng cần đảm bảo người dùng không thể tự thay namespace labels, sửa policy, thay image digest hoặc mạo danh ngoại lệ để vượt admission. Cấu hình policy phải nằm trong quyền kiểm soát của platform/security, không phải bất kỳ ai có quyền chỉnh manifest.

### 12.3. Đánh giá ở ba thời điểm

| Thời điểm | Kiểm tra | Ví dụ bằng chứng |
|---|---|---|
| **Trước merge** | Review code/manifests, lint, test chính sách như code | Pull request, policy test, ticket ngoại lệ |
| **Khi admission** | Enforce schema/security policy, identity, signed image khi được cấu hình | Admission response/audit, policy version |
| **Sau khi start** | Quyền **effective** của process, seccomp/LSM, image ID, mounts và runtime events | Container status, `/proc`, node agent telemetry |

Admission kiểm tra **đối tượng khai báo tại thời điểm request**; runtime có thể khác do defaulting, node configuration, image behavior hoặc thay đổi sau đó. Ngược lại, một lần `kubectl exec` thành công cũng không chứng minh policy đang được enforce cho mọi workload mới.

## 13. Thực hành an toàn: ngoại lệ hẹp, kiểm tra trước và sau

Mục tiêu lab là **quan sát ngoại lệ `NET_BIND_SERVICE` trên một Pod ít quyền** mà không chạy daemon privileged, không thay chính sách kernel host và không mở cổng public. Lab này không dùng lệnh để khai thác, leo thang hay vô hiệu hóa cơ chế bảo vệ.

### 13.1. Chuẩn bị

Cần có Kubernetes lab do bạn được phép quản trị và quyền tạo namespace/Pod. Trước khi áp manifest:

- Namespace `security-exception-lab` chỉ dùng cho bài thực hành.
- Image `busybox:1.36` là ví dụ về công cụ nhỏ; trong hệ thống thực tế, dùng image được review và tham chiếu digest.
- Pod chạy một shell ngắn để in ID và capability masks; không thử bind port 80.
- Có timeout khi chờ Pod; khi hoàn tất sẽ dọn mọi đối tượng lab.

### 13.2. Manifest minh họa có ngoại lệ hẹp

Lưu vào `exception-demo.yaml` **trên máy lab của học viên**, không phải một tệp được tạo trong repository bài học:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-exception-lab
---
apiVersion: v1
kind: Pod
metadata:
  name: capability-exception
  namespace: security-exception-lab
  labels:
    app: capability-exception
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - 'id; grep "^Cap" /proc/self/status; grep "^NoNewPrivs" /proc/self/status; sleep 120'
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
          add:
            - NET_BIND_SERVICE
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

Đây là ví dụ **lab**, không phải bằng chứng một trường hợp cần ngoại lệ thực sự. Pod có `NET_BIND_SERVICE` để người học nhìn thấy điểm khác biệt trên cấu hình/tiến trình; không chạy ứng dụng bind cổng đặc quyền và không gửi traffic từ Internet.

### 13.3. Kiểm tra admission và quan sát

~~~bash
kubectl apply --dry-run=client -f exception-demo.yaml
kubectl apply -f exception-demo.yaml
kubectl -n security-exception-lab wait --for=condition=Ready pod/capability-exception --timeout=90s
kubectl -n security-exception-lab logs capability-exception
kubectl -n security-exception-lab describe pod capability-exception
kubectl -n security-exception-lab get pod capability-exception -o yaml
~~~

**Lưu ý:** một Pod có `restartPolicy: Never` có thể hoàn thành sau `sleep 120`; chạy lệnh quan sát khi còn hoạt động. Lệnh `--dry-run=client` chỉ kiểm tra một phần phía client; nó **không chứng minh admission trên server sẽ chấp nhận**. Với namespace và policy đã có sẵn, có thể thử `kubectl apply --dry-run=server -f exception-demo.yaml` để nhận phản hồi phía API, nhưng việc dry-run phụ thuộc loại admission webhook và cấu hình cluster.

Trong namespace enforcement Restricted phù hợp, `NET_BIND_SERVICE` là ngoại lệ capability được phép theo Pod Security Standards; nhưng Pod vẫn có thể bị **chặn bởi policy tổ chức khác**, danh sách registry cho phép hoặc các yêu cầu bổ sung.

### 13.4. So sánh với baseline không có ngoại lệ

Sửa **bản manifest trong máy lab** để bỏ hai dòng:

~~~yaml
add:
  - NET_BIND_SERVICE
~~~

Giữ lại `drop: ["ALL"]`, `allowPrivilegeEscalation: false` và các kiểm soát khác. So sánh output `CapPrm`, `CapEff`, `CapBnd` trước/sau trên cùng runtime. Khác biệt Effective không luôn được đảm bảo cho một tiến trình non-root khi chỉ thay manifest, vì capability transition phụ thuộc runtime và `execve`; hãy báo cáo **giá trị quan sát thật**, không ghi kết luận trước.

Điều quan trọng của lab là **ngoại lệ chỉ ảnh hưởng một capability, một Pod, một namespace và một lần chạy**, không phải biến node hay cluster thành Unconfined.

### 13.5. Dọn lab

Nếu `security-exception-lab` được tạo mới cho lab và không chứa đối tượng khác:

~~~bash
kubectl delete -f exception-demo.yaml
~~~

Lệnh trên **xóa namespace và mọi tài nguyên trong namespace đó**. Chỉ dùng khi chắc chắn namespace dành riêng cho lab. Nếu namespace đã tồn tại hoặc được dùng chung, chỉ xóa Pod và không xóa namespace.

## 14. Quy trình rollout, giám sát và thu hồi ngoại lệ

Một ngoại lệ là **trạng thái có vòng đời**, không phải một commit hoàn thành vĩnh viễn.

### 14.1. Trước khi triển khai

- Đảm bảo image digest chính xác đã được review, scan và ký/xác minh theo chính sách tổ chức.
- Đảm bảo người phê duyệt đồng ý đúng delta: ví dụ chỉ `NET_BIND_SERVICE`, không thay các security controls khác.
- Chạy test functionality, regression, negative tests và policy checks trên staging với cấu hình gần production.
- Xác nhận workload có log/audit/metrics đầy đủ và owner chịu trách nhiệm xử lý cảnh báo.
- Xác nhận rollback manifest/policy và thời điểm thu hồi.

### 14.2. Khi triển khai

1. Gộp ngoại lệ dưới dạng cấu hình quản lý phiên bản (GitOps/IaC/policy as code), không thực hiện thay đổi thủ công khó truy vết.
2. Rollout từng phần (canary/staged rollout) khi workload cho phép, theo dõi readiness, error rate và security telemetry.
3. Xác minh node/Pod/container thực sự áp đúng seccomp/LSM/capabilities và không có quyền ngoài hồ sơ.
4. Liên kết deployment revision/image digest với ticket phê duyệt và thời hạn.
5. Nếu cấu hình thực tế không khớp hồ sơ, tạm dừng rollout và xử lý.

### 14.3. Sau triển khai

Chỉ số giám sát nên bao gồm cả **độ ổn định** và **an toàn**:

| Nhóm | Tín hiệu | Câu hỏi khi cảnh báo |
|---|---|---|
| Ứng dụng | 5xx, latency, restart, readiness | Ngoại lệ có thực sự giải quyết lỗi ban đầu không? |
| Quyền runtime | Effective caps, UID, privileged flag, seccomp/LSM | Process có quyền ngoài danh sách đã duyệt không? |
| Security events | Audit syscall denied, abnormal process/egress | Xuất hiện hành vi không thuộc chức năng được phê duyệt? |
| Cấu hình | PodSpec diff, policy version, image digest | Có thay image/namespace/permission mà chưa review lại? |
| Hạ tầng | CPU, RAM, PID pressure, host mounts, node health | Ngoại lệ có làm tăng blast radius hoặc ảnh hưởng tenant khác? |
| Quản trị | Ticket owner, expiry, exception count | Ngoại lệ đã hết hạn/không còn cần thiết chưa? |

### 14.4. Hết hạn, gia hạn và thu hồi

- **Expiry được mặc định là phải đánh giá lại.** Không tự gia hạn vì “service vẫn chạy”.
- Chủ ứng dụng phải chứng minh nhu cầu còn tồn tại; security/platform xem lại rủi ro theo trạng thái kernel, image, dependencies và phiên bản policy hiện tại.
- Nếu không còn cần, xóa quyền khỏi code và policy, test hồi quy rồi redeploy.
- Nếu cần gia hạn, ghi lý do, owner, deadline mới và kế hoạch loại bỏ nhu cầu.
- Nếu security event cho thấy quyền bị lạm dụng, có thể phải thu hồi **trước hạn**, cô lập workload, điều tra secret/token và triển khai lại image sạch.

Đừng chỉ xóa annotation trong manifest rồi cho rằng capability đã bị thu hồi. Cần xác minh **Pod mới thực sự đã chạy với quyền bị loại**, và các Pod cũ/Job/CronJob/sidecar còn quyền tương tự đã được xử lý.

## 15. Những kịch bản quyết định thực tế

### Kịch bản A — Web server bind port 80 không thành công

**Hiện tượng:** container non-root báo permission denied khi bind port 80.

**Phân tích:** xác minh ngưỡng privileged port của network namespace và Effective capabilities, đồng thời kiểm tra app có thể đổi cổng không.

**Quyết định ưu tiên:** chuyển app sang 8080 và chuyển tiếp traffic qua Service/Ingress. Chỉ cấp `NET_BIND_SERVICE` có thời hạn nếu thực sự không thể đổi, xác minh trên runtime và ghi kế hoạch bỏ ngoại lệ.

### Kịch bản B — Ứng dụng ghi log thất bại trên root filesystem chỉ đọc

**Hiện tượng:** ghi vào `/var/log/app.log` không thành công.

**Phân tích:** đây thường là lỗi filesystem/mount, không phải nhu cầu `SYS_ADMIN`.

**Quyết định:** ghi log ra stdout/stderr; nếu cần tệp, mount volume với ownership và quota phù hợp. **Không tắt seccomp, không cấp privileged** chỉ để ghi log.

### Kịch bản C — Agent quan sát node cần BPF/perf events

**Hiện tượng:** agent cần thao tác quan sát kernel; non-root/RuntimeDefault có thể chặn một phần chức năng.

**Phân tích:** xác minh loại dữ liệu cần đọc, kernel version, LSM, BPF permission, quyền host và telemetry đầu ra; chú ý khả năng quan sát dữ liệu của tenant khác.

**Quyết định:** triển khai agent nền tảng chuyên biệt đã được review, có quyền tối thiểu được chứng minh, node selection và log audit; không thêm `CAP_BPF`/`CAP_PERFMON` cho mọi ứng dụng. Nếu yêu cầu node-level quá rộng, cân nhắc sandbox và node pool riêng.

### Kịch bản D — Custom seccomp profile bị lỗi sau nâng cấp

**Hiện tượng:** bản release mới có syscall pattern khác, chương trình lỗi ở staging.

**Phân tích:** lấy syscall evidence, phân biệt seccomp với CAP/LSM denial; kiểm tra changelog thư viện/runtime và phương án sửa code.

**Quyết định:** update profile có version và test âm tính/dương tính, rollout hạn chế; tránh chuyển `Unconfined` cả namespace chỉ vì một syscall. Nếu profile chưa được phân phối đến node, sửa deployment của profile/scheduling.

### Kịch bản E — Yêu cầu hostPath và privileged để truy cập device

**Hiện tượng:** workload từ bên thứ ba chỉ hướng dẫn chạy với `privileged: true` và mount `/dev`.

**Phân tích:** yêu cầu vendor cung cấp danh sách syscalls, thiết bị, quyền và mục đích. Kiểm tra device plugin, driver, isolated pool và rủi ro host takeover.

**Quyết định:** mặc định từ chối ngoại lệ blanket; chỉ tiếp tục nếu có thiết kế cô lập, quyền cụ thể, image provenance, phê duyệt cấp cao, monitoring và rollback. “Theo tài liệu vendor” không thay thế threat model của tổ chức.

### Kịch bản F — Nhóm phát triển xin tắt SELinux trên node

**Hiện tượng:** ứng dụng cần truy cập một volume nhưng audit có AVC denial.

**Phân tích:** kiểm tra labeling của volume và domain/type, mount options, ownership, ứng dụng có thực sự cần path đó không.

**Quyết định:** khắc phục context hoặc policy đúng đối tượng; không chuyển toàn host sang permissive để giải quyết một container.

## 16. Dấu hiệu ngoại lệ trở thành “nợ bảo mật”

Một ngoại lệ trở thành **security debt** khi:

- Không có chủ sở hữu hoặc ngày hết hạn.
- Mở rộng từ 1 Pod sang toàn namespace/cluster mà không review.
- Dùng privileged/Unconfined vì thiếu thời gian debug.
- Không biết process nào đang thực sự dùng quyền được cấp.
- Image hoặc code đã thay đổi nhưng ngoại lệ không được đánh giá lại.
- App team có thể tự bỏ policy enforcement hoặc thay danh tính workload để tận dụng ngoại lệ.
- Các ngoại lệ chồng nhau: privileged + hostPath + root + token RBAC rộng + egress mở.
- Không có cơ chế xác minh rằng quyền đã được thu hồi sau khi ticket đóng.

Chỉ số vận hành hữu ích: số ngoại lệ theo mức rủi ro; tỷ lệ có owner và expiry; số ngoại lệ quá hạn; thời gian trung vị để xóa ngoại lệ; tỷ lệ workload có `drop ALL`/`RuntimeDefault`/non-root; số policy denials bị bỏ qua không qua review.

Không nên lấy **tỷ lệ từ chối tuyệt đối** làm mục tiêu duy nhất: quy trình phải đủ nhanh, rõ ràng để nhóm phát triển không tìm đường lách. Mục tiêu là vừa giữ chính sách bảo mật có hiệu lực vừa đáp ứng nhu cầu nghiệp vụ có kiểm chứng.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Pod không ghi được tệp log trong thư mục read-only. Có nên cấp `CAP_SYS_ADMIN` để sửa lỗi không?

**Gợi ý:** Không. Kiểm tra đường dẫn, mount, ownership và chuyển sang stdout/stderr hoặc volume ghi được; đây không chứng minh nhu cầu kernel capability.

**Câu 2.** Một service non-root cần bind cổng 80. Vì sao nên cân nhắc 8080 + ingress trước `NET_BIND_SERVICE`?

**Gợi ý:** Loại bỏ nhu cầu quyền đặc biệt từ kiến trúc, dễ chuẩn hóa policy và vận hành hơn. Kiểm tra sysctl vì một số môi trường cho phép bind cổng thấp mà không cần capability.

**Câu 3.** Team thêm annotation `exception-approved: "true"` vào Pod nhưng Pod Security Restricted vẫn từ chối `NET_ADMIN`. Vì sao?

**Gợi ý:** Annotation tự đặt không có khả năng override PSA. Ngoại lệ phải được thực hiện qua cơ chế policy/ủy quyền thật, không nới toàn namespace không kiểm soát.

**Câu 4.** Agent cần đọc thông tin kernel; vì sao không cấp `privileged` cho mọi sidecar ứng dụng?

**Gợi ý:** Quyền quá rộng, ảnh hưởng blast radius. Tách agent vào thành phần do platform quản lý, xác định kernel API và tối thiểu hóa quyền/thiết bị/mount.

**Câu 5.** Admission cho phép một Pod có `NET_BIND_SERVICE`. Như vậy đã chứng minh tiến trình non-root bên trong có `CAP_NET_BIND_SERVICE` ở Effective set chưa?

**Gợi ý:** Chưa. Kiểm tra `/proc/<pid>/status` và hành vi thực tế, xét chuyển tiếp capabilities qua `execve`/runtime.

**Câu 6.** Một ngoại lệ hết hạn trong khi ứng dụng vẫn chạy ổn định. Có nên giữ nguyên vô thời hạn?

**Gợi ý:** Không. Tái đánh giá nhu cầu, phương án thay thế, rủi ro, image/version và gia hạn có phê duyệt hoặc loại quyền; xác minh rollout sau thu hồi.

**Câu 7.** Seccomp log cho thấy denied syscall. Có thể kết luận thêm mọi syscall khác vào allowlist không?

**Gợi ý:** Không. Cần liên hệ syscall với chức năng, xem tham số, rủi ro, khả năng sửa code và kiểm thử cả negative cases.

**Câu 8.** Chuyển namespace từ Restricted xuống Privileged chỉ cho một Pod đã được phê duyệt có thể ảnh hưởng ai khác?

**Gợi ý:** Các workload khác trong namespace có thể hưởng mức policy yếu hơn. Cần tách phạm vi hoặc policy engine hẹp, giới hạn ai có quyền tạo/sửa Pod và namespace labels.

## 18. Checklist quản lý vòng đời ngoại lệ

### Khi tiếp nhận yêu cầu

- [ ] Có mã yêu cầu, người xin, người sở hữu service và môi trường xác định.
- [ ] Có lỗi/tình huống tái hiện được, kèm logs/events/audit đã xử lý dữ liệu nhạy cảm.
- [ ] Đã xác định chính xác lớp từ chối: DAC, capabilities, seccomp, LSM, mount, device, RBAC, network hay quota.
- [ ] Đã đánh giá giải pháp thay đổi thiết kế hoặc cấu hình không cần quyền bổ sung.
- [ ] Có danh sách image digest, namespace, container, node/pool, secret và tài sản có thể bị ảnh hưởng.

### Khi phân tích và phê duyệt

- [ ] Quyền đề xuất là quyền tối thiểu, tên chính xác và phạm vi cụ thể.
- [ ] Có threat model, mức độ phơi lộ, tác động khi bị chiếm quyền và điều kiện bù trừ.
- [ ] Có reviewer bảo mật/nền tảng độc lập với người yêu cầu.
- [ ] Có hạn dùng, owner, tiêu chí gia hạn và hướng loại bỏ ngoại lệ.
- [ ] Không dựa vào annotation tự đặt để giả định admission enforcement sẽ bị vượt.
- [ ] Nếu yêu cầu SYS_ADMIN, host namespaces, thiết bị nhạy cảm hoặc privileged, đã chuyển qua review kiến trúc cấp phù hợp thay vì tự duyệt.

### Khi triển khai

- [ ] Config được version control, review, kiểm thử và áp qua pipeline có audit.
- [ ] Thực thi admission/policy thực tế; không chỉ kiểm tra static YAML.
- [ ] Image đã được scan, xác minh provenance/chữ ký theo policy và pin digest.
- [ ] Phạm vi network, service account, host mounts và runtime security không bị nới ngoài hồ sơ.
- [ ] Đã xác minh `CapEff`, `CapBnd`, `NoNewPrivs`, seccomp/LSM và event monitoring trên node phù hợp.
- [ ] Có rollback, log/audit và người trực ứng phó.

### Khi hết hạn hoặc xảy ra sự cố

- [ ] Có cảnh báo trước khi hết hạn và người chịu trách nhiệm xem xét lại.
- [ ] Xóa quyền khi hết nhu cầu; triển khai lại và xác minh tất cả replica/Job/sidecar liên quan.
- [ ] Nếu xảy ra dấu hiệu lạm dụng, có runbook cô lập, lưu bằng chứng và thu hồi credential.
- [ ] Sau sự cố, cập nhật policy tests, threat model và bài học vận hành.

## 19. Tài liệu tham khảo

Đối chiếu quy trình với tài liệu chính thức và phiên bản nền tảng đang triển khai:

1. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted, capabilities, host namespaces, seccomp và privilege escalation.
2. [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): capability add/drop, user, seccomp, AppArmor và security context.
3. [Kubernetes — Restrict a Container's Syscalls with Seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/): `RuntimeDefault`, `Localhost`, hành vi và giới hạn khi sử dụng seccomp.
4. [Kubernetes — Linux kernel security constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): lựa chọn và cân nhắc giữa seccomp, AppArmor/SELinux và sandbox.
5. [Docker — Running containers](https://docs.docker.com/engine/containers/run/): `--cap-add`, `--cap-drop`, `--privileged` và quyền thiết bị.
6. [Docker — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): tham số security-opt và giới hạn runtime.
7. [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): ngữ nghĩa và phạm vi các Linux capabilities.
8. [Linux kernel documentation — Seccomp BPF](https://docs.kernel.org/userspace-api/seccomp_filter.html): bộ lọc system calls và những hạn chế bảo mật.

## 20. Tổng kết

Ngoại lệ bảo mật không phải một tấm giấy miễn trừ để tắt lớp phòng vệ. Đó là **một quyết định quản trị có phạm vi, bằng chứng và ngày kết thúc**, nhằm cân bằng nhu cầu hoạt động với rủi ro của kernel và tài nguyên dùng chung.

Quy trình cần nhớ là: **tái hiện lỗi → xác định lớp từ chối → tìm phương án không cần quyền → lựa chọn delta quyền nhỏ nhất → threat model và phê duyệt → triển khai có audit → kiểm chứng quyền runtime → theo dõi → thu hồi hoặc đánh giá lại khi hết hạn**.

Một chương trình DevSecOps container security trưởng thành không chỉ biết thêm `NET_BIND_SERVICE`, tạo seccomp profile hay điều chỉnh AppArmor/SELinux. Nó còn phải biết **khi nào không cấp quyền, ai được phép duyệt, làm thế nào chống lạm dụng ngoại lệ và chứng minh rằng quyền đã được gỡ bỏ** khi nhu cầu kết thúc.

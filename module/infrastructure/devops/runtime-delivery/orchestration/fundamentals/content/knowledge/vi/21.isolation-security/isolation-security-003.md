# Giới hạn quyền truy cập filesystem, thiết bị và tài nguyên của máy chủ

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, container giúp đóng gói ứng dụng nhưng không mặc nhiên tạo ra một ranh giới bảo mật tuyệt đối với máy chủ. Container vẫn dùng kernel của node, được cấp quyền truy cập filesystem, thiết bị và tài nguyên thông qua cấu hình runtime cùng các cơ chế cô lập của Linux. Một Pod được cấp quyền quá rộng có thể đọc dữ liệu trên host, truy cập thiết bị, chiếm CPU/memory hoặc ảnh hưởng workload khác.

Thiết kế an toàn cần giới hạn quyền ở mức nhỏ nhất mà ứng dụng cần: chạy bằng UID/GID không đặc quyền, dùng filesystem chỉ đọc khi có thể, mount đúng volume và đúng đường dẫn, bỏ Linux capabilities không cần thiết, áp dụng seccomp/AppArmor/SELinux, không chia sẻ host namespace, chỉ cấp thiết bị qua cơ chế được quản lý và đặt resource requests/limits phù hợp.

## 1. Container cô lập bằng những cơ chế nào?

Trên Linux, container thường kết hợp nhiều cơ chế kernel:

- **Namespaces:** tạo góc nhìn riêng về process, network, mount, IPC, hostname và user identity.
- **cgroups:** nhóm và giới hạn việc sử dụng CPU, memory, I/O và một số tài nguyên khác.
- **Capabilities:** chia quyền root truyền thống thành các quyền nhỏ hơn, ví dụ NET_BIND_SERVICE hoặc SYS_ADMIN.
- **Seccomp:** lọc các system call mà process được phép gọi.
- **AppArmor/SELinux:** áp dụng chính sách kiểm soát truy cập bắt buộc (MAC) cho process và tài nguyên.
- **Filesystem mount và permission:** xác định process có thể nhìn thấy, đọc hoặc ghi đường dẫn nào.

Các lớp này bổ trợ cho nhau. Namespace giới hạn những gì process nhìn thấy; permission và MAC giới hạn thao tác được phép; seccomp giới hạn system call; cgroups giới hạn mức sử dụng tài nguyên. Không một lớp riêng lẻ nào thay thế toàn bộ lớp còn lại.

Container thông thường vẫn chia sẻ kernel với node. Nếu workload chạy mã không tin cậy hoặc nhiều tenant có mức tin cậy rất khác nhau, cần cân nhắc sandbox runtime hoặc tách node/cluster thay vì coi container tiêu chuẩn như một máy ảo độc lập.

## 2. Phân biệt ranh giới Pod, container và node

| Phạm vi | Ví dụ tài nguyên | Cơ chế kiểm soát |
|---|---|---|
| Container | Process, root filesystem, capabilities, system calls | Container securityContext, image, runtime |
| Pod | Network namespace, volume, UID/GID mặc định, shared process namespace nếu bật | Pod securityContext, Pod spec, volume mounts |
| Namespace Kubernetes | Nhóm tài nguyên và workload trong API | RBAC, ResourceQuota, LimitRange, Pod Security Admission, NetworkPolicy |
| Node | Kernel, thiết bị, filesystem host, kubelet, container runtime | OS hardening, node access control, runtime, admission policy |
| Cluster | Control plane, API, node pool và các tenant | Authentication, authorization, admission, audit và network boundaries |

Kubernetes Namespace là phạm vi tổ chức tài nguyên API, không phải Linux namespace và cũng không tự tạo ranh giới bảo mật kernel. Hai Pod ở hai Kubernetes Namespace vẫn có thể cùng chạy trên một node và chia sẻ kernel. Cần kết hợp RBAC, Pod Security Admission, NetworkPolicy, resource quota và cách phân bố workload.

## 3. Linux namespaces giới hạn góc nhìn của process

Container runtime tạo các namespace để process có góc nhìn tách biệt:

| Linux namespace | Phạm vi được cô lập | Ví dụ |
|---|---|---|
| PID | Cây process | Process trong container không mặc nhiên nhìn thấy mọi process của host |
| Network | Network interface, route, port và socket | Pod có network stack riêng |
| Mount | Cây mount filesystem | Container có root filesystem và volume mount riêng |
| IPC | System V IPC và POSIX message queue | Hạn chế chia sẻ IPC với process ngoài namespace |
| UTS | Hostname và domain name | Container có hostname riêng |
| User | Mapping UID/GID | Có thể ánh xạ user trong container sang UID khác trên host nếu user namespace được cấu hình |

Một số cấu hình Pod có thể chia sẻ namespace của node:

- **hostNetwork: true** dùng network namespace của host.
- **hostPID: true** dùng PID namespace của host.
- **hostIPC: true** dùng IPC namespace của host.

Các tùy chọn này làm giảm mức cô lập. Chỉ bật khi workload có lý do vận hành cụ thể, chẳng hạn một số node agent cần quan sát host. Ứng dụng thông thường nên dùng mặc định cô lập.

Ví dụ Pod không chia sẻ host namespace:

~~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: isolated-api
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  containers:
    - name: api
      image: ghcr.io/example/api:1.0.0
~~~~

Các giá trị false ở trên thể hiện chủ đích. Nếu không khai báo, mặc định của các trường này là false.

## 4. Giới hạn filesystem bằng root filesystem chỉ đọc

Container thường có root filesystem được tạo từ image và lớp writable của container runtime. Nếu ứng dụng bị xâm nhập và root filesystem cho phép ghi, kẻ tấn công có thể sửa binary, script khởi động, cấu hình tạm hoặc công cụ trong container. Các thay đổi ở writable layer thường mất khi container instance bị thay thế, nhưng vẫn có thể gây tác động trong thời gian container chạy.

**readOnlyRootFilesystem: true** yêu cầu runtime mount root filesystem của container ở chế độ chỉ đọc. Ứng dụng chỉ ghi được vào những volume được mount với quyền ghi phù hợp.

Các bước triển khai:

1. Kiểm tra ứng dụng cần ghi vào thư mục nào như /tmp, cache, upload hoặc log file.
2. Tách dữ liệu cần tồn tại lâu dài sang PVC hoặc dịch vụ lưu trữ ngoài.
3. Tạo emptyDir cho dữ liệu tạm cần ghi trong vòng đời Pod.
4. Mount ConfigMap/Secret ở chế độ chỉ đọc.
5. Bật readOnlyRootFilesystem và kiểm thử startup, xử lý request, log và shutdown.

Ví dụ:

~~~~yaml
securityContext:
  readOnlyRootFilesystem: true
volumeMounts:
  - name: tmp
    mountPath: /tmp
  - name: uploads
    mountPath: /data/uploads
volumes:
  - name: tmp
    emptyDir:
      sizeLimit: 128Mi
  - name: uploads
    persistentVolumeClaim:
      claimName: api-uploads
~~~~

Trong ví dụ, root filesystem chỉ đọc; /tmp là vùng tạm và /data/uploads là vùng dữ liệu được cấp riêng. emptyDir bị xóa khi Pod bị xóa, còn PVC có vòng đời riêng theo PersistentVolumeClaim và PersistentVolume.

## 5. Chọn volume đúng mục đích

| Loại volume | Mục đích | Lưu ý bảo mật/vòng đời |
|---|---|---|
| emptyDir | Cache, scratch space, file tạm trong Pod | Không phải lưu trữ bền vững; Pod bị xóa thì dữ liệu mất |
| ConfigMap | Cấu hình không bí mật | Thường mount chỉ đọc; tránh nhét credential |
| Secret | Password, token, certificate | Giới hạn RBAC, mount đúng container và bảo vệ dữ liệu at rest |
| PVC | Dữ liệu cần tồn tại qua vòng đời Pod | Kiểm soát access mode, quyền filesystem, backup và encryption |
| Projected volume | Ghép ConfigMap, Secret, Downward API hoặc token | Chỉ chiếu đúng nguồn và audience cần thiết |
| hostPath | Truy cập đường dẫn trực tiếp trên node | Rủi ro cao; có thể lộ hoặc sửa dữ liệu host |

Không mount toàn bộ /, /etc, /var/lib/kubelet, socket container runtime hoặc thư mục credential của node vào ứng dụng. Nếu ứng dụng chỉ cần đọc một file cấu hình, dùng ConfigMap/Secret hoặc volume chuyên dụng với mount chỉ đọc.

volumeMounts[].readOnly: true giới hạn quyền ghi của mount trong container. Nó không thay thế quyền file/ACL ở filesystem và không biến dữ liệu nhạy cảm thành an toàn nếu container vẫn có thể đọc file đó.

## 6. Vì sao hostPath nguy hiểm?

hostPath gắn một đường dẫn trên node vào container. Nếu mount một thư mục nhạy cảm ở chế độ ghi, process trong container có thể sửa dữ liệu host tùy quyền và cấu hình mount. Các đường dẫn đặc biệt nguy hiểm gồm:

- /var/run hoặc socket của container runtime.
- /var/lib/kubelet và thư mục dữ liệu kubelet.
- /etc/kubernetes chứa cấu hình control plane/node.
- /root, /home hoặc thư mục chứa credential.
- /dev chứa device node.
- /proc và /sys nếu được mount với quyền quá rộng.

Ưu tiên ConfigMap, Secret, PVC hoặc emptyDir. Nếu node agent thật sự cần hostPath, hãy mount đúng thư mục con, dùng readOnly: true nếu có thể, đặt type cụ thể, chạy bằng UID/GID phù hợp và giới hạn workload vào node pool đáng tin cậy.

Ví dụ mount host log chỉ đọc:

~~~~yaml
volumes:
  - name: host-logs
    hostPath:
      path: /var/log/my-service
      type: Directory
containers:
  - name: log-reader
    volumeMounts:
      - name: host-logs
        mountPath: /host-logs
        readOnly: true
~~~~

Đây chỉ là ví dụ cho một node agent được tin cậy. Ứng dụng thông thường không nên được cấp quyền đọc host filesystem.

## 7. UID, GID và quyền truy cập file

Không nên chạy ứng dụng bằng root nếu không cần. Pod/container securityContext hỗ trợ:

- **runAsUser:** UID của process.
- **runAsGroup:** GID chính của process.
- **runAsNonRoot: true:** yêu cầu container chạy bằng user không phải UID 0.
- **fsGroup:** group bổ sung dùng cho quyền truy cập volume trong các trường hợp được hỗ trợ.
- **supplementalGroups:** các group bổ sung của process.
- **fsGroupChangePolicy:** kiểm soát cách kubelet xử lý ownership/permission của volume khi áp dụng fsGroup.

Ví dụ:

~~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
  containers:
    - name: api
      image: ghcr.io/example/api:1.0.0
~~~~

Image phải có binary và thư mục cần thiết cho UID/GID này. Nếu file trong image chỉ cho root đọc, container có thể không khởi động. Hãy kiểm tra owner, mode và group của thư mục ứng dụng trong quá trình build image.

fsGroup có thể giúp process truy cập volume thông qua group ownership, nhưng hành vi phụ thuộc loại volume và CSI driver. Một số driver xử lý quyền ở phía storage; fsGroupChangePolicy: OnRootMismatch giúp tránh thay đổi ownership đệ quy không cần thiết khi root directory đã phù hợp. Không giả định mọi volume đều được đổi permission giống nhau.

## 8. Linux capabilities: chỉ cấp quyền nhỏ nhất

Root truyền thống có nhiều quyền đặc biệt. Linux capabilities chia các quyền đó thành nhóm nhỏ. Ví dụ:

- NET_BIND_SERVICE: bind vào port đặc quyền dưới 1024.
- CHOWN: thay đổi owner của file.
- DAC_OVERRIDE: bỏ qua một số kiểm tra permission truyền thống.
- NET_ADMIN: thay đổi cấu hình mạng.
- SYS_ADMIN: quyền rộng, bao gồm nhiều thao tác quản trị hệ thống.
- SYS_PTRACE: quan sát/trace process khác trong một số phạm vi.

Container không nên giữ capabilities chỉ vì image mặc định được tạo với chúng. Có thể drop toàn bộ rồi chỉ add lại quyền thật sự cần:

~~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
~~~~

Trong ví dụ, container chỉ được thêm quyền bind port đặc quyền. Nếu ứng dụng chạy trên port 8080 hoặc port không đặc quyền khác, có thể không cần add capability nào.

allowPrivilegeEscalation: false ngăn process có được quyền cao hơn thông qua một số cơ chế như setuid/setgid và đặt no_new_privs cho process. Nó không thay thế việc drop capabilities, chạy non-root hoặc dùng seccomp.

## 9. Tránh privileged container

privileged: true cấp quyền rất rộng cho container và có thể cho phép truy cập thiết bị host cùng nhiều capability. Đây là cấu hình rủi ro cao, có thể phá vỡ nhiều lớp cô lập.

Không dùng privileged chỉ để:

- Sửa permission của một thư mục ứng dụng.
- Bind một port thấp khi có thể dùng capability tối thiểu hoặc port cao.
- Đọc log ứng dụng.
- Truy cập một GPU hoặc thiết bị đã có device plugin.
- Khắc phục lỗi mount do cấu hình PVC sai.

Nếu một node agent thực sự cần privileged, hãy giới hạn nó ở namespace quản trị, image tin cậy, ServiceAccount/RBAC tối thiểu, node selector/taint phù hợp, lịch cập nhật và kiểm soát người có quyền sửa Pod template.

## 10. Seccomp giới hạn system call

Process Linux sử dụng system call để tương tác với kernel. Seccomp filter có thể chặn hoặc giới hạn các system call không cần thiết. Kubernetes hỗ trợ cấu hình seccomp profile ở Pod hoặc container:

~~~~yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
~~~~

Các lựa chọn phổ biến:

- **RuntimeDefault:** dùng profile mặc định do container runtime cung cấp.
- **Localhost:** dùng profile được cài sẵn trên node tại đường dẫn cấu hình.
- **Unconfined:** không áp dụng seccomp profile; nên tránh với workload thông thường.

RuntimeDefault là điểm khởi đầu phù hợp cho nhiều workload. Profile cụ thể phụ thuộc runtime và phiên bản; nếu ứng dụng cần system call bị chặn, hãy xác định syscall và đánh giá profile tùy chỉnh thay vì chuyển toàn bộ container sang Unconfined.

Profile Localhost phải được triển khai đồng nhất trên mọi node có thể chạy Pod. Nếu node thiếu profile hoặc đường dẫn sai, container có thể không khởi động.

## 11. AppArmor và SELinux

AppArmor và SELinux là các cơ chế Mandatory Access Control ở tầng kernel. Chúng bổ sung chính sách truy cập file, capability và thao tác process bên cạnh Unix permission.

**AppArmor** thường gắn profile với process. Một profile có thể cho phép ứng dụng đọc thư mục cấu hình, ghi thư mục dữ liệu và chặn truy cập đường dẫn nhạy cảm. Kubernetes có thể cấu hình AppArmor profile nếu node và runtime hỗ trợ.

Ví dụ cấu hình profile RuntimeDefault trên Kubernetes hỗ trợ trường này:

~~~~yaml
securityContext:
  appArmorProfile:
    type: RuntimeDefault
~~~~

**SELinux** dùng label và policy để kiểm soát truy cập. Kubernetes có seLinuxOptions để đặt user, role, type và level theo chính sách của node:

~~~~yaml
securityContext:
  seLinuxOptions:
    level: "s0:c123,c456"
~~~~

Không sao chép label SELinux hoặc tên AppArmor profile từ node này sang node khác mà không kiểm tra policy. Profile phải tồn tại và được nạp trên node; cấu hình sai có thể làm process bị từ chối truy cập hoặc Pod không khởi động.

## 12. Device access: không mount tùy tiện /dev

Thiết bị trên node có thể bao gồm GPU, FPGA, thiết bị mạng đặc biệt, thiết bị lưu trữ hoặc phần cứng chuyên dụng. Truy cập trực tiếp device node có thể cho phép container điều khiển phần cứng hoặc ảnh hưởng workload khác.

Với thiết bị được Kubernetes hỗ trợ, ưu tiên device plugin:

1. Plugin chạy trên node phát hiện và quảng bá extended resource.
2. Scheduler xem xét tài nguyên thiết bị trong yêu cầu của Pod.
3. Kubelet gọi plugin để cấp thiết bị cho container.
4. Runtime/device plugin cấu hình device node, mount hoặc môi trường cần thiết.
5. Pod chỉ nhận thiết bị được cấp theo yêu cầu và khả năng plugin.

Ví dụ yêu cầu một GPU NVIDIA:

~~~~yaml
resources:
  limits:
    nvidia.com/gpu: 1
~~~~

Tên resource phụ thuộc device plugin được cài đặt. Với extended resource, chỉ định limit thường khiến request tương ứng được đặt bằng cùng giá trị nếu không khai báo riêng. Thiết bị không được cấp phát nếu node không quảng bá đủ resource hoặc plugin không hoạt động.

Không mount toàn bộ /dev bằng hostPath và không bật privileged để truy cập GPU nếu device plugin đã cung cấp cơ chế cấp phát. Nếu cần thiết bị đặc biệt không được plugin quản lý, phải có thiết kế node agent và quyền host được xem xét riêng.

## 13. Giới hạn CPU và memory bằng cgroups

Kubernetes dùng cgroups thông qua container runtime và kubelet để thực thi giới hạn tài nguyên. requests giúp scheduler chọn node và hỗ trợ một số cơ chế phân bổ; limits đặt mức tối đa cho tài nguyên có thể giới hạn.

| Tài nguyên | Request | Limit | Hành vi khi vượt/thiếu |
|---|---|---|---|
| CPU | Năng lực CPU dùng để scheduling và chia sẻ tương đối | Giới hạn quota CPU | Container có thể bị throttling khi vượt quota |
| Memory | Lượng memory dùng để lập lịch | Mức memory tối đa | Container có thể bị OOMKilled khi vượt limit |
| Ephemeral storage | Dung lượng local ephemeral storage cần thiết | Giới hạn sử dụng local ephemeral storage | Có thể bị eviction khi vượt giới hạn hoặc node thiếu dung lượng |
| Extended resource | Yêu cầu thiết bị/tài nguyên đặc biệt | Số lượng tài nguyên được cấp | Pod Pending nếu node không có đủ tài nguyên |

Ví dụ:

~~~~yaml
resources:
  requests:
    cpu: 250m
    memory: 256Mi
    ephemeral-storage: 512Mi
  limits:
    cpu: "1"
    memory: 512Mi
    ephemeral-storage: 1Gi
~~~~

CPU 250m tương đương một phần tư CPU core theo đơn vị Kubernetes. Memory 256Mi là 256 mebibyte. CPU limit 1 cho phép tối đa tương đương một CPU core trong cách quota được thực thi. Memory limit 512Mi giới hạn memory của container; khi vượt mức, kernel có thể kích hoạt OOM kill.

## 14. CPU throttling và memory OOM

CPU limit không giết process khi vượt ngưỡng; runtime/cgroups điều tiết thời gian CPU. Nếu limit thấp hơn nhu cầu thực tế, ứng dụng có thể bị throttling, latency tăng và probe timeout.

Memory limit khác CPU limit. Memory không được điều tiết theo cách tương tự; khi container vượt giới hạn, kernel có thể kết thúc process bằng OOM kill. Kubernetes thường thể hiện trạng thái OOMKilled trong container state/lastState.

Đừng đặt limit chỉ theo mức usage trung bình. Cần đo peak memory, startup, cache, garbage collection, native memory và buffer. Requests quá thấp có thể làm scheduler xếp quá nhiều Pod lên node; limits quá cao hoặc không giới hạn có thể khiến một workload chiếm tài nguyên và ảnh hưởng các Pod khác.

## 15. Ephemeral storage và emptyDir

Container sử dụng local ephemeral storage cho writable layer, log container và volume emptyDir trên node. Nếu không khai báo request/limit phù hợp, workload có thể tiêu thụ dung lượng đĩa node và gây DiskPressure.

~~~~yaml
resources:
  requests:
    ephemeral-storage: 1Gi
  limits:
    ephemeral-storage: 2Gi
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 1Gi
~~~~

emptyDir.sizeLimit giới hạn dung lượng volume tạm theo cấu hình hỗ trợ; resource limit ephemeral-storage giới hạn tổng local ephemeral storage được tính cho container/Pod theo cơ chế kubelet. Hai trường không thay thế nhau.

Nếu emptyDir.medium: Memory, volume được backed bởi tmpfs và dữ liệu được tính vào memory usage của container ghi dữ liệu. Không dùng memory-backed emptyDir cho file lớn nếu memory limit không đủ.

## 16. PID và các tài nguyên khác

Một process có thể tạo nhiều child process hoặc thread. Số PID quá lớn có thể làm cạn tài nguyên node và ảnh hưởng workload khác. Kubelet có cấu hình giới hạn PID ở cấp Pod trên node, thường được gọi là podPidsLimit; đây là cấu hình node/kubelet chứ không phải trường resource limit thông thường trong container resources.

Các tài nguyên khác có thể cần kiểm soát:

- Số file descriptor và socket trong process.
- Connection pool tới database/broker.
- Số thread và worker.
- I/O throughput và IOPS của volume.
- HugePages nếu ứng dụng yêu cầu.
- Extended resources như GPU hoặc FPGA.

Kubernetes resource requests/limits không thay thế giới hạn nội bộ của ứng dụng. Hãy đặt pool, queue và concurrency theo capacity được cấp.

## 17. Pod Security Standards và Pod Security Admission

Pod Security Standards định nghĩa ba mức chính:

| Mức | Mục đích | Đặc điểm |
|---|---|---|
| Privileged | Workload cần quyền host rộng | Ít hạn chế; chỉ dùng cho workload hệ thống được tin cậy |
| Baseline | Ngăn các cấu hình privilege escalation phổ biến | Chặn nhiều cấu hình host/privileged nguy hiểm |
| Restricted | Hardening cho ứng dụng thông thường | Yêu cầu cấu hình non-root, seccomp, capabilities và các giới hạn chặt hơn |

Pod Security Admission có thể enforce, audit hoặc warn theo mức chính sách trên Namespace. Ví dụ gắn mức restricted cho namespace ứng dụng:

~~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~~

Có thể ghim phiên bản policy bằng các label pod-security.kubernetes.io/*-version để tránh hành vi thay đổi ngoài dự kiến khi cluster nâng cấp. Trước khi enforce, chạy audit/warn và sửa workload không tương thích, đặc biệt DaemonSet hoặc workload cần host access.

Restricted không thay thế RBAC, NetworkPolicy, image scanning hoặc node hardening. Nó là một lớp admission kiểm tra cấu hình Pod theo tiêu chuẩn.

## 18. Ví dụ Pod theo hướng least privilege

Manifest sau kết hợp non-root, root filesystem chỉ đọc, capabilities tối thiểu, seccomp mặc định và giới hạn tài nguyên:

~~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-api
  namespace: shop
  labels:
    app: hardened-api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: ghcr.io/example/api:1.0.0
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
          cpu: 250m
          memory: 256Mi
          ephemeral-storage: 256Mi
        limits:
          cpu: "1"
          memory: 512Mi
          ephemeral-storage: 1Gi
      volumeMounts:
        - name: tmp
          mountPath: /tmp
        - name: config
          mountPath: /etc/app/config
          readOnly: true
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 128Mi
    - name: config
      configMap:
        name: hardened-api-config
~~~~

Trước khi áp dụng, xác nhận image chạy được bằng UID 10001 và không cần ghi vào root filesystem. Nếu ứng dụng cần thư mục ghi khác, thêm volume đúng đường dẫn và đặt quyền ownership phù hợp. Không thêm capability hoặc quyền host chỉ để làm manifest chạy qua; hãy xác định chính xác thao tác nào bị từ chối.

## 19. ServiceAccount và token API

Pod có thể được mount ServiceAccount token để gọi Kubernetes API. Nếu ứng dụng không cần truy cập API, đặt automountServiceAccountToken: false để giảm credential trong container.

Nếu cần gọi API:

- Dùng ServiceAccount riêng cho workload.
- Cấp RBAC tối thiểu theo namespace và resource.
- Không dùng quyền cluster-admin cho ứng dụng.
- Dùng projected service account token với audience/expiration phù hợp khi cần tích hợp.
- Không ghi token vào log hoặc image.
- Thu hồi và xoay vòng credential theo chính sách.

Quyền truy cập Kubernetes API là một phần của ranh giới bảo mật. Một container chạy non-root nhưng có token với quyền đọc Secret toàn cluster vẫn có thể gây rủi ro nghiêm trọng.

## 20. ResourceQuota và LimitRange theo Namespace

ResourceQuota giới hạn tổng tài nguyên hoặc số lượng object được sử dụng trong Namespace. LimitRange có thể đặt default request/limit, minimum/maximum và tỷ lệ request-limit cho container/Pod.

Ví dụ LimitRange:

~~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: app-defaults
  namespace: shop
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
      max:
        cpu: "2"
        memory: 2Gi
~~~~

Ví dụ ResourceQuota:

~~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: app-quota
  namespace: shop
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "40"
~~~~

Quota giúp tránh một namespace tiêu thụ toàn bộ capacity được quản lý, nhưng không tự chia sẻ công bằng CPU/memory ở cấp node. Scheduler vẫn phải tìm node đủ tài nguyên; quota đạt giới hạn có thể khiến Pod mới không được tạo.

## 21. Tách workload nhạy cảm khỏi workload không tin cậy

Namespace và label giúp tổ chức workload, nhưng nếu hai nhóm có mức tin cậy rất khác nhau, nên xem xét:

- Dùng node pool riêng cho workload nhạy cảm.
- Áp dụng taint/toleration và node affinity để kiểm soát placement.
- Dùng RuntimeClass sandbox cho workload không tin cậy nếu hạ tầng hỗ trợ.
- Không cho workload thường mount hostPath hoặc dùng host namespace.
- Giới hạn network bằng NetworkPolicy.
- Dùng admission policy để chặn privileged, hostPath và capability nguy hiểm.
- Tách quyền quản trị cluster khỏi quyền deploy ứng dụng.

Taint/toleration và node selector là cơ chế scheduling, không phải ranh giới bảo mật duy nhất. Cần kiểm soát ai được sửa Pod spec, node label và toleration; nếu người dùng có thể tự chọn node nhạy cảm hoặc thêm toleration rộng, quy tắc placement có thể bị vô hiệu.

## 22. RuntimeClass và sandbox runtime

RuntimeClass cho phép Pod chọn container runtime handler được cấu hình trên node. Một số môi trường cung cấp runtime sandbox như gVisor hoặc Kata Containers để tăng mức cô lập so với container dùng trực tiếp kernel host.

~~~~yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandboxed
handler: runsc
~~~~

Pod có thể tham chiếu:

~~~~yaml
spec:
  runtimeClassName: sandboxed
  containers:
    - name: untrusted-worker
      image: ghcr.io/example/worker:1.0.0
~~~~

Tên handler chỉ là ví dụ và phải khớp runtime đã cài trên node. Sandbox có thể ảnh hưởng hiệu năng, syscall compatibility, thiết bị và storage; cần kiểm thử workload. RuntimeClass không tự cài runtime và không bảo đảm Pod chạy được trên mọi node.

## 23. Bảo vệ node host

Container isolation phụ thuộc độ an toàn của node. Nếu node bị xâm nhập, nhiều workload trên node có thể bị ảnh hưởng. Các biện pháp ở cấp node gồm:

- Dùng hệ điều hành node tối giản và cập nhật kernel/runtime.
- Hạn chế SSH hoặc quyền truy cập tương tác; dùng cơ chế quản trị có audit.
- Bảo vệ kubelet credential và cấu hình container runtime.
- Không để workload thường truy cập socket runtime hoặc thư mục kubelet.
- Bật audit và theo dõi thay đổi host.
- Giới hạn DaemonSet đặc quyền và review image của node agent.
- Tách node pool theo mức độ tin cậy và loại workload.
- Có quy trình vá lỗi, thay node và phục hồi khi nghi ngờ host compromise.

Không cấp hostPID, hostNetwork, hostPath hoặc privileged cho ứng dụng chỉ để thuận tiện debug. Dùng công cụ chẩn đoán có kiểm soát và gỡ bỏ sau khi hoàn tất.

## 24. Các anti-pattern phổ biến

| Anti-pattern | Rủi ro | Cách xử lý |
|---|---|---|
| Chạy mọi container bằng root | Tăng tác động nếu process bị xâm nhập | runAsNonRoot, UID/GID riêng |
| privileged: true cho ứng dụng | Quyền host và device quá rộng | Drop capabilities, cấp đúng quyền cần |
| Mount hostPath rộng hoặc writable | Đọc/sửa file host, runtime hoặc kubelet | Dùng volume chuyên dụng, readOnly và path hẹp |
| Mount toàn bộ /dev | Truy cập thiết bị không cần thiết | Device plugin và extended resources |
| Root filesystem luôn writable | Kẻ tấn công có thể sửa binary/config runtime | readOnlyRootFilesystem và writable volumes có giới hạn |
| Không giới hạn memory/ephemeral storage | OOM, DiskPressure và ảnh hưởng node | Requests/limits, sizeLimit, quota |
| Dùng hostPID/hostNetwork tùy tiện | Mất một phần cô lập process/network | Giữ namespace riêng |
| Không dùng seccomp hoặc MAC | Process có bề mặt syscall/truy cập rộng | RuntimeDefault và policy phù hợp |
| Coi Kubernetes Namespace là sandbox kernel | Đánh giá sai ranh giới tenant | Kết hợp PSA, RBAC, network, node pool và runtime sandbox |
| Cấp ServiceAccount quyền rộng | Lộ Secret hoặc sửa tài nguyên cluster | Least-privilege RBAC và tắt automount khi không cần |

## 25. Chẩn đoán lỗi permission và resource

Khi Pod không khởi động hoặc ứng dụng không đọc/ghi được file, hãy phân biệt lỗi ở image, Linux permission, volume mount, SELinux/AppArmor, seccomp và node:

~~~~bash
# Xem Pod, node và trạng thái container
kubectl get pod hardened-api -n shop -o wide

# Xem Events, security context và volume mount
kubectl describe pod hardened-api -n shop

# Xem manifest đã được API lưu
kubectl get pod hardened-api -n shop -o yaml

# Xem log ứng dụng
kubectl logs hardened-api -n shop

# Xem resource usage nếu Metrics Server hoạt động
kubectl top pod hardened-api -n shop
kubectl top node

# Xem quota và giới hạn namespace
kubectl describe resourcequota -n shop
kubectl describe limitrange -n shop

# Xem chính sách Pod Security trên namespace
kubectl get namespace shop --show-labels

# Xem node condition và taint
kubectl describe node <node-name>
~~~~

Các dấu hiệu thường gặp:

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| permission denied khi ghi file | UID/GID không có quyền, volume read-only hoặc MAC policy | runAsUser, fsGroup, mode/owner, mount flags, audit log |
| Container không khởi động với non-root | Image yêu cầu root hoặc thư mục không cho UID mới truy cập | Dockerfile, ownership và entrypoint |
| Operation not permitted | Capability thiếu, seccomp/AppArmor/SELinux chặn | Xác định syscall/thao tác và policy |
| OOMKilled | Memory vượt limit hoặc node pressure | Container lastState, memory metric và limit |
| CPU throttling, latency cao | CPU limit quá thấp hoặc node contention | CPU throttling metric, requests/limits |
| FailedScheduling | Node không đủ requests, quota hoặc affinity | Pod Events, node allocatable, quota |
| DiskPressure/eviction | Ephemeral storage hoặc log tiêu thụ quá nhiều | Node condition, ephemeral usage, emptyDir/log |
| Không thấy GPU | Device plugin/node resource chưa quảng bá hoặc hết thiết bị | Node allocatable, plugin Pod và extended resource |

Không giải quyết permission denied bằng cách bật privileged ngay. Trước hết xác định process đang chạy dưới UID nào, file thuộc owner/group nào, mount có read-only không và policy kernel nào từ chối thao tác.

## 26. Checklist hardening một workload

- Container chạy bằng UID/GID không phải root?
- runAsNonRoot: true được bật và image tương thích?
- Root filesystem có thể chuyển sang read-only không?
- Các thư mục ghi đã được mount bằng emptyDir/PVC đúng mục đích?
- Volume chứa config/secret có mount read-only và chỉ tới container cần dùng?
- Có hostPath, hostPID, hostIPC hoặc hostNetwork không; nếu có, lý do và phạm vi đã được review?
- Capabilities đã drop ALL và chỉ add quyền cần thiết?
- allowPrivilegeEscalation: false được bật?
- Seccomp RuntimeDefault hoặc profile phù hợp được áp dụng?
- AppArmor/SELinux policy có sẵn trên node và đã kiểm thử?
- Device được cấp qua device plugin/extended resource thay vì mount /dev rộng?
- CPU, memory và ephemeral storage có requests/limits?
- emptyDir có sizeLimit; memory-backed volume có nằm trong memory budget?
- ServiceAccount token có bị tắt khi không cần; RBAC đã least privilege?
- Namespace có Pod Security Admission phù hợp?
- Workload không tin cậy có cần RuntimeClass sandbox hoặc node pool riêng?
- Node host, kubelet và runtime được bảo vệ và cập nhật?

## 27. Những điểm cần nắm vững

- Container cô lập bằng Linux namespaces, cgroups, capabilities, seccomp, MAC policy và filesystem mount; container tiêu chuẩn vẫn chia sẻ kernel của node.
- Kubernetes Namespace là ranh giới tổ chức API, không tự tạo sandbox kernel.
- readOnlyRootFilesystem giảm khả năng sửa root filesystem; dữ liệu ghi cần được đưa vào volume phù hợp.
- hostPath, host namespace, privileged và mount /dev rộng làm tăng quyền truy cập host và cần được hạn chế.
- Chạy non-root, dùng UID/GID riêng, fsGroup và permission đúng để giới hạn quyền file.
- Drop capabilities không cần thiết, tắt privilege escalation và dùng seccomp RuntimeDefault.
- AppArmor/SELinux bổ sung kiểm soát truy cập bắt buộc nếu node/runtime hỗ trợ.
- Device plugin và extended resource là cách chuẩn để cấp GPU hoặc thiết bị chuyên dụng cho Pod.
- CPU, memory và ephemeral storage cần requests/limits; CPU có thể throttling, memory có thể OOMKilled và local storage có thể gây eviction.
- Pod Security Standards/Admission giúp enforce cấu hình Pod; cần kết hợp RBAC, NetworkPolicy và node hardening.
- Workload không tin cậy có thể cần RuntimeClass sandbox hoặc node pool riêng.

Khi giới hạn rõ quyền filesystem, thiết bị và tài nguyên máy chủ, workload chỉ nhận những quyền cần thiết để hoạt động, giảm khả năng container bị xâm nhập làm ảnh hưởng node và các ứng dụng khác trong cluster.

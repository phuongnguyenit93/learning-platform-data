# Giảm quyền tiến trình và tránh chạy đặc quyền khi không cần

## 1. Vì sao workload không nên chạy với quyền root hoặc privileged mặc định?

Container giúp đóng gói ứng dụng và thư viện, nhưng container vẫn là nhóm tiến trình chạy trên kernel của node. Container không phải máy ảo có kernel riêng. Nếu tiến trình trong container có quá nhiều quyền, lỗi ứng dụng hoặc lỗ hổng có thể tạo điều kiện truy cập tài nguyên mà workload không cần dùng, ảnh hưởng tới container khác hoặc node.

Trong Kubernetes, cấu hình bảo mật của Pod và container quyết định nhiều thuộc tính lúc chạy: UID/GID, Linux capabilities, khả năng nâng quyền, quyền ghi filesystem và bộ lọc syscall. Các cấu hình này thường được đặt trong securityContext.

Nguyên tắc là cấp đúng quyền mà tiến trình cần:

- Chạy bằng UID/GID không đặc quyền.
- Tắt khả năng tự nâng quyền khi không cần.
- Loại bỏ capabilities mặc định rồi chỉ thêm quyền thực sự cần thiết.
- Dùng root filesystem chỉ đọc nếu ứng dụng hỗ trợ.
- Áp dụng seccomp và các cơ chế kiểm soát truy cập phù hợp.
- Tránh privileged, host namespace, hostPath và thiết bị host nếu workload không có yêu cầu vận hành rõ ràng.
- Xác minh quyền thực tế của process trong container, không chỉ kiểm tra manifest.

Giảm quyền không thay thế việc vá image, cập nhật kernel, quản lý secret, RBAC hay NetworkPolicy. Đây là một lớp phòng vệ nhằm giới hạn tác động khi ứng dụng hoặc container bị khai thác.

## 2. Phân biệt các lớp danh tính và quyền

Khi một Pod chạy, cần phân biệt ít nhất ba loại danh tính:

| Lớp | Danh tính/quyền | Cơ chế kiểm soát |
|---|---|---|
| Tiến trình Linux trong container | UID, GID, supplementary groups, capabilities | securityContext, image và Linux kernel |
| Danh tính workload với Kubernetes API | ServiceAccount và quyền gọi API | ServiceAccount, RBAC, admission |
| Tài nguyên node và mạng | Host namespace, volume, device, network path | Pod spec, runtime, CNI, node policy và admission policy |

Ví dụ, runAsUser: 10001 làm process chạy với UID 10001 trong container. Nó không tự giới hạn những API mà Pod có thể gọi. Nếu Pod dùng ServiceAccount có quyền đọc Secret trong nhiều namespace, process UID 10001 vẫn có thể lấy dữ liệu qua Kubernetes API khi token được mount và RBAC cho phép.

Ngược lại, ServiceAccount không quyết định process có chạy dưới root hay không. Hai lớp này phải được cấu hình riêng.

Các cơ chế cũng có phạm vi riêng:

- securityContext điều chỉnh quyền process và một số thuộc tính runtime.
- RBAC giới hạn hành động của ServiceAccount đối với API server.
- NetworkPolicy giới hạn luồng mạng mà CNI hỗ trợ.
- Pod Security Admission kiểm tra Pod có tuân thủ chuẩn bảo mật namespace hay không.
- Runtime sandbox như gVisor hoặc Kata có thể bổ sung ranh giới cách ly ở runtime nếu cluster hỗ trợ.

Không nên dùng một cơ chế thay thế cho cơ chế khác. NetworkPolicy không làm process hết quyền root; runAsNonRoot cũng không ngăn process gọi API nếu ServiceAccount có quyền.

## 3. UID và GID: chạy process dưới tài khoản không đặc quyền

Linux kernel kiểm tra quyền truy cập file và nhiều tài nguyên dựa trên UID/GID của process. Tiến trình UID 0 thường có quyền quản trị rộng trong namespace của nó và có thể nhận thêm quyền thông qua capabilities. Chạy container với UID không phải 0 giúp giảm quyền mặc định và hạn chế tác động của lỗi ứng dụng.

### 3.1. Các trường trong securityContext

| Trường | Phạm vi | Ý nghĩa |
|---|---|---|
| runAsUser | Pod hoặc container | UID của process trong container |
| runAsGroup | Pod hoặc container | GID chính của process |
| runAsNonRoot | Pod hoặc container | Yêu cầu container chạy bằng UID khác 0 |
| fsGroup | Pod | Group bổ sung được dùng cho quyền truy cập một số volume |
| supplementalGroups | Pod | Các group bổ sung của process |
| supplementalGroupsPolicy | Pod, tùy phiên bản/runtime | Kiểm soát cách bổ sung group từ image và Pod |

Đặt runAsNonRoot: true để kubelet/runtime từ chối chạy container nếu phát hiện user là root. Để kết quả rõ ràng và có thể kiểm tra, nên đặt UID/GID số cụ thể, ví dụ 10001, thay vì chỉ dựa vào mặc định của image.

Ví dụ Pod-level security context:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-api
  namespace: production
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: api
      image: example/catalog-api:2.4.0
      securityContext:
        allowPrivilegeEscalation: false
```

Pod-level runAsUser và runAsGroup là mặc định cho các container trong Pod. Một container có thể khai báo giá trị riêng ở cấp container; cần rà soát tất cả container, init container và sidecar để tránh một thành phần vẫn chạy bằng root.

### 3.2. Chuẩn bị image để chạy non-root

Image cần có thư mục, file và executable mà UID/GID đã chọn có thể đọc hoặc thực thi. Nên tạo user/group và gán ownership ngay trong quá trình build image, sau đó đặt USER phù hợp.

Ví dụ Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY --chown=10001:10001 build/libs/catalog-api.jar /app/app.jar

USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Không nên khởi động bằng root chỉ để chạy chown lúc container start nếu có thể chuẩn bị quyền file trong image. Cách đó thường yêu cầu quyền cao hơn, làm startup phức tạp và có thể xung đột với read-only root filesystem.

Một số image cần /etc/passwd hoặc thông tin user để thư viện hệ thống xác định tên tài khoản. Nếu image dùng UID số không có entry tương ứng, ứng dụng vẫn có thể chạy nhưng một số thư viện hoặc chương trình có thể hiển thị user là số hoặc gặp lỗi. Kiểm tra image thực tế bằng smoke test trước khi triển khai.

### 3.3. Quyền trên volume và fsGroup

runAsUser không tự làm cho mọi volume trở nên có thể ghi. Một PVC hoặc volume được mount có thể có owner/group khác với UID của process. fsGroup có thể giúp process truy cập volume thông qua group permission, nhưng cách áp dụng phụ thuộc loại volume và CSI driver.

Ví dụ:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
```

Khi dùng fsGroup, kiểm tra:

- Volume driver có hỗ trợ thay đổi group ownership hoặc mount group hay không.
- Thời gian thay đổi ownership trên volume lớn.
- Các file hiện có có quyền group phù hợp không.
- Ứng dụng có cần ghi vào toàn bộ volume hay chỉ một thư mục.
- Những container khác trong Pod có thể truy cập cùng volume hay không.

Không dùng fsGroup như một cách cấp quyền rộng cho mọi volume. Chỉ áp dụng group cần thiết và giới hạn quyền ở mức thư mục/file phù hợp.

## 4. Linux capabilities: chỉ cấp quyền kernel thực sự cần

Linux capabilities chia một số quyền quản trị truyền thống của root thành các quyền nhỏ hơn. Ví dụ:

- CAP_NET_BIND_SERVICE: bind vào cổng TCP/UDP đặc quyền dưới 1024.
- CAP_CHOWN: thay đổi owner của file.
- CAP_SETUID và CAP_SETGID: thay đổi UID/GID của process.
- CAP_NET_ADMIN: thay đổi cấu hình mạng.
- CAP_SYS_ADMIN: tập hợp quyền rất rộng liên quan tới nhiều thao tác quản trị kernel.

Một process chạy UID khác 0 vẫn có thể sở hữu capabilities nếu runtime cấp chúng. Vì vậy, chỉ đặt runAsNonRoot chưa đủ để kết luận process không còn quyền quản trị.

Mẫu an toàn thường là xóa tất cả capabilities:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
```

Sau đó chỉ thêm capability nếu đã xác định ứng dụng cần nó:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
```

Nếu ứng dụng có thể lắng nghe ở cổng 8080 thay vì cổng 80, thường không cần CAP_NET_BIND_SERVICE. Ingress hoặc Service có thể nhận cổng 80/443 và chuyển tiếp tới cổng không đặc quyền bên trong Pod.

Tránh cấp CAP_SYS_ADMIN để giải quyết lỗi quyền file hoặc lỗi khởi động chưa rõ nguyên nhân. Capability này có phạm vi rộng và có thể làm giảm đáng kể hiệu quả cách ly. Hãy tìm đúng thao tác kernel mà ứng dụng cần rồi đánh giá capability hẹp nhất có thể.

## 5. Ngăn tiến trình tự nâng quyền

allowPrivilegeEscalation: false yêu cầu runtime ngăn process có được quyền cao hơn thông qua cơ chế như setuid/setgid executable. Trên Linux, thiết lập này tương ứng với cơ chế no_new_privs.

Ví dụ:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
```

Cần hiểu giới hạn:

- Nó không biến process UID 0 thành user không đặc quyền.
- Nó không tự loại bỏ capabilities đã được cấp.
- Nó không sửa quyền sở hữu file hoặc quyền truy cập volume.
- Nó không thay thế việc xóa capabilities không cần thiết.
- Nó không ngăn một ứng dụng khai thác lỗ hổng trong chính quyền mà process đang có.

Do đó nên kết hợp runAsNonRoot, allowPrivilegeEscalation: false và capabilities.drop: [ALL]. Nếu ứng dụng thực sự cần capability, chỉ thêm capability cụ thể và kiểm thử hành vi đó.

## 6. Dùng root filesystem chỉ đọc

Container thường có một writable layer cho root filesystem. Nếu ứng dụng bị khai thác, attacker có thể cố ghi binary, script, cấu hình hoặc persistence vào filesystem này. Đặt readOnlyRootFilesystem: true khiến root filesystem của container chỉ đọc.

Ví dụ:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

Ứng dụng vẫn có thể cần ghi file tạm, cache hoặc socket. Hãy mount riêng một volume ghi được vào đúng đường dẫn cần thiết thay vì mở writable toàn bộ root filesystem.

Ví dụ Pod có /tmp ghi được:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: worker
      image: example/report-worker:1.8.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 256Mi
```

Nếu ứng dụng cần ghi vào /var/cache/app hoặc /var/run/app, hãy mount volume riêng cho đúng thư mục đó và đặt owner/group phù hợp. Tránh mount một volume ghi được vào / hoặc thư mục chứa executable của ứng dụng.

emptyDir tồn tại theo vòng đời Pod và có thể dùng storage tạm của node hoặc memory nếu cấu hình medium: Memory. Không dùng nó làm nơi lưu dữ liệu cần tồn tại sau khi Pod bị xóa. Với cache cần bền vững hoặc dữ liệu nghiệp vụ, chọn storage phù hợp.

## 7. Seccomp: giới hạn syscall mà process được phép gọi

Seccomp (secure computing mode) cho phép lọc system call từ process tới Linux kernel. Runtime có thể áp dụng profile để cho phép, từ chối hoặc xử lý một số syscall theo chính sách.

Kubernetes hỗ trợ cấu hình seccomp profile trong security context:

```yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
```

Các lựa chọn chính:

- RuntimeDefault: dùng profile mặc định của container runtime trên node.
- Localhost: dùng profile được cài sẵn trên node theo đường dẫn cấu hình.
- Unconfined: không áp dụng profile seccomp qua trường này; thường không nên dùng cho workload thông thường.

RuntimeDefault là điểm bắt đầu hợp lý cho nhiều workload. Tuy nhiên, profile mặc định phụ thuộc runtime và cấu hình node; ứng dụng có thể cần syscall mà profile không cho phép. Khi đó cần kiểm tra audit/log runtime và thử profile tùy chỉnh trong môi trường kiểm thử.

Không nên chuyển sang Unconfined chỉ vì ứng dụng gặp lỗi mà chưa xác định syscall nào bị chặn. Profile Localhost phải được phân phối đồng nhất tới các node đủ điều kiện chạy workload; nếu không, Pod có thể hoạt động trên node này nhưng lỗi khi được schedule sang node khác.

Seccomp lọc syscall; nó không giới hạn trực tiếp quyền đọc file, API Kubernetes hay network. Cần kết hợp với UID/GID, capabilities, filesystem và policy khác.

## 8. AppArmor và SELinux bổ sung kiểm soát truy cập

AppArmor và SELinux là các cơ chế Mandatory Access Control (MAC) ở Linux. Chúng có thể giới hạn file, capability, network hoặc thao tác process theo profile/label ngoài quyền DAC truyền thống của UID/GID.

### AppArmor

Nếu node và runtime hỗ trợ AppArmor, có thể áp dụng profile phù hợp. Tùy phiên bản Kubernetes và môi trường, cấu hình có thể được khai báo trong security context hoặc qua cơ chế annotation cũ. Hãy dùng cách được cluster hỗ trợ và kiểm tra profile thực sự được áp dụng.

Profile RuntimeDefault có thể là lựa chọn mặc định nếu runtime cung cấp. Profile tùy chỉnh cần được cài trên các node liên quan và kiểm thử trước khi enforce.

### SELinux

SELinux dùng label để kiểm soát truy cập. Trường seLinuxOptions có thể đặt user, role, type và level theo chính sách node:

```yaml
securityContext:
  seLinuxOptions:
    level: "s0:c123,c456"
```

Không sao chép label tùy ý từ một cluster sang cluster khác. Label phải tương thích với policy SELinux của node và runtime. Cấu hình sai có thể làm container không đọc được volume hoặc file cần thiết.

AppArmor/SELinux, seccomp và capabilities giải quyết các lớp khác nhau. Không phải node nào cũng bật cùng cơ chế; xác minh cấu hình thực tế của node pool trước khi dựa vào chúng.

## 9. Tránh privileged và các đường truy cập host

privileged: true cấp cho container quyền gần với tiến trình đặc quyền trên host hơn nhiều so với container thông thường. Nó có thể làm giảm hoặc vô hiệu hóa một số cơ chế hạn chế như capabilities, seccomp và MAC tùy runtime.

Ví dụ cấu hình cần tránh cho ứng dụng thông thường:

```yaml
securityContext:
  privileged: true
```

Ngoài privileged, một số tùy chọn cũng mở rộng ranh giới truy cập:

| Cấu hình | Rủi ro |
|---|---|
| hostPID: true | Container có thể quan sát process trên host và tương tác với process namespace tùy quyền |
| hostNetwork: true | Dùng network namespace của node, giảm cách ly mạng giữa Pod và host |
| hostIPC: true | Chia sẻ IPC namespace với host |
| hostPath | Mount đường dẫn node vào container; có thể đọc/ghi file nhạy cảm của host |
| hostPort | Gắn cổng trực tiếp lên node và có thể tạo xung đột/đường truy cập đặc biệt |
| devices hoặc device plugin đặc biệt | Cấp truy cập thiết bị host như GPU hoặc thiết bị kernel |
| procMount: Unmasked | Mở rộng phần /proc được nhìn thấy và có thể tăng bề mặt tấn công |

Một số agent hạ tầng như network plugin, storage plugin hoặc monitoring agent có thể cần quyền cao để thực hiện chức năng node-level. Những workload này cần được đánh giá riêng, giới hạn namespace/node pool, ServiceAccount, image, quyền truy cập và audit. Không dùng cấu hình của agent hạ tầng làm mẫu mặc định cho API hoặc worker nghiệp vụ.

Nếu cần hostPath, mount đúng thư mục, ưu tiên read-only, tránh mount thư mục gốc node và chỉ cấp cho workload có lý do vận hành được phê duyệt. Tốt hơn nữa, dùng API hoặc volume plugin phù hợp thay vì truy cập trực tiếp filesystem host.

## 10. Pod Security Standards và Pod Security Admission

Kubernetes định nghĩa Pod Security Standards (PSS) với ba mức phổ biến:

- Privileged: ít hạn chế, dành cho workload hạ tầng cần quyền đặc biệt.
- Baseline: ngăn nhiều cấu hình đặc quyền thường gặp nhưng vẫn cho phép một số workload có nhu cầu hợp lệ.
- Restricted: áp dụng các giới hạn chặt hơn, khuyến khích non-root, drop capabilities, seccomp và không cho privilege escalation.

Pod Security Admission (PSA) có thể áp dụng các mức này theo namespace với ba chế độ:

| Chế độ | Hành vi |
|---|---|
| enforce | Từ chối Pod không tuân thủ policy |
| audit | Ghi nhận vi phạm vào audit annotation/log theo cấu hình |
| warn | Trả cảnh báo cho người gửi request |

Ví dụ namespace áp dụng mức Restricted:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: production
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Khi bật enforce, Pod không tuân thủ sẽ bị API server từ chối. Nên bắt đầu bằng warn/audit để phát hiện workload hiện có cần điều chỉnh, sau đó chuyển sang enforce theo lộ trình. Mức policy có thể được ghim theo phiên bản Kubernetes bằng các label version tương ứng nếu cần hành vi ổn định qua nâng cấp.

PSS Restricted đặt ra nhiều yêu cầu về security context, host namespace, volume type, capabilities và các trường khác. Không nên chỉ thêm runAsNonRoot rồi giả định Pod đã tuân thủ toàn bộ Restricted. Dùng warning/audit hoặc công cụ kiểm tra manifest để tìm đầy đủ vi phạm.

## 11. Ví dụ Deployment áp dụng least privilege

Manifest dưới đây minh họa một API thông thường chạy bằng UID/GID riêng, không nâng quyền, không giữ capabilities mặc định, dùng seccomp RuntimeDefault và root filesystem chỉ đọc.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: example/catalog-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 128Mi
```

Giải thích:

- automountServiceAccountToken: false tắt mount token tự động khi ứng dụng không cần gọi Kubernetes API.
- Pod-level runAsUser và runAsGroup đặt danh tính process mặc định.
- runAsNonRoot yêu cầu process không chạy với UID 0.
- seccompProfile: RuntimeDefault yêu cầu profile seccomp mặc định của runtime.
- Container-level allowPrivilegeEscalation: false ngăn process tự nâng quyền.
- readOnlyRootFilesystem: true làm root filesystem chỉ đọc.
- capabilities.drop: [ALL] loại bỏ capabilities mặc định.
- emptyDir cung cấp vùng ghi tạm tại /tmp.

Manifest này là điểm khởi đầu, không phải bảo đảm ứng dụng sẽ chạy ngay. Cần kiểm tra ứng dụng có ghi vào đường dẫn khác không, có cần group/volume bổ sung không, image có tương thích UID 10001 không và runtime/node có hỗ trợ các cơ chế đã chọn không.

Nếu ứng dụng cần Kubernetes API, bật token mount có chủ đích và cấp RBAC tối thiểu cho đúng ServiceAccount. Không bật token chỉ vì Pod mặc định có thể nhận token.

## 12. Kiểm tra quyền thực tế của process

Manifest thể hiện ý định cấu hình. Cần kiểm tra Pod sau khi được tạo và process thực tế trong container.

### 12.1. Kiểm tra trạng thái Pod và security context

```bash
# Xem Pod và node được gán
kubectl get pods -n production -l app=catalog-api -o wide

# Xem chi tiết Pod và event
kubectl describe pod <pod-name> -n production

# Xem các trường securityContext trong Pod spec
kubectl get pod <pod-name> -n production -o yaml
```

Khi đọc YAML, tập trung vào spec.securityContext, từng containers[].securityContext, initContainers, volume mounts, host namespaces và service account. Không chia sẻ output có chứa biến môi trường hoặc dữ liệu nhạy cảm.

### 12.2. Kiểm tra UID/GID của process

Nếu image có công cụ id, có thể chạy:

```bash
kubectl exec -n production <pod-name> -c api -- id
```

Kết quả kỳ vọng là UID/GID đã cấu hình, ví dụ uid=10001 gid=10001. Nếu không có id trong image tối giản, có thể kiểm tra /proc bằng công cụ debug phù hợp hoặc dùng ephemeral container được phê duyệt; không thêm shell hoặc package vào image production chỉ để kiểm tra tạm thời.

### 12.3. Kiểm tra capabilities và no_new_privs

Trên Linux, /proc/1/status có các trường như CapEff và NoNewPrivs. Có thể kiểm tra trong container nếu image có grep:

```bash
kubectl exec -n production <pod-name> -c api -- \
  sh -c 'grep -E "^(CapEff|NoNewPrivs):" /proc/1/status'
```

CapEff là bitmask capability đang có hiệu lực; giá trị 0000000000000000 cho biết không có effective capability ở thời điểm kiểm tra. NoNewPrivs: 1 cho biết process đã bật cờ không cho phép nâng quyền qua exec. Nếu PID 1 không phải process ứng dụng, cần kiểm tra đúng PID của process cần đánh giá.

### 12.4. Kiểm tra root filesystem

Thử ghi vào một đường dẫn thuộc root filesystem mà ứng dụng không cần thay đổi; thao tác phải thất bại. Thử ghi vào /tmp nếu đã mount emptyDir; thao tác phải thành công với UID/GID của ứng dụng.

Chỉ thực hiện phép thử trên môi trường phù hợp và tránh ghi đè file ứng dụng hoặc dữ liệu đang dùng. Với volume dữ liệu, kiểm tra quyền và mount option riêng.

### 12.5. Kiểm tra ServiceAccount và RBAC

Nếu workload không cần gọi Kubernetes API:

```yaml
spec:
  automountServiceAccountToken: false
```

Nếu cần gọi API, xác định ServiceAccount rồi kiểm tra quyền bằng lệnh phù hợp:

```bash
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:production:catalog-reader \
  -n production

kubectl auth can-i list secrets \
  --as=system:serviceaccount:production:catalog-reader \
  -n production
```

Lệnh kubectl auth can-i kiểm tra quyền API của danh tính ServiceAccount, không kiểm tra UID hoặc capabilities của process Linux. Để kết quả phản ánh thực tế, người chạy lệnh cần quyền impersonation phù hợp.

## 13. Áp dụng cùng chính sách cho init container, sidecar và ephemeral container

Pod có thể chứa nhiều container với vai trò khác nhau:

- Application container.
- Init container chuẩn bị dữ liệu hoặc cấu hình.
- Sidecar proxy, log collector hoặc service mesh agent.
- Ephemeral container dùng để debug.

Pod-level security context cung cấp mặc định cho nhiều thuộc tính, nhưng container-level setting có thể ghi đè. Một init container chạy root có thể sửa file hoặc quyền trên volume trước khi ứng dụng bắt đầu; một sidecar privileged có thể làm suy yếu toàn bộ Pod.

Checklist khi review:

1. Kiểm tra mọi containers và initContainers.
2. Xem có container nào đặt privileged: true hoặc thêm capabilities rộng không.
3. Kiểm tra allowPrivilegeEscalation, readOnlyRootFilesystem và seccomp của từng container.
4. Kiểm tra ephemeral container theo quy trình debug và policy của cluster.
5. Xác minh volume được mount read-only ở những container chỉ cần đọc.
6. Đảm bảo sidecar không có ServiceAccount/RBAC rộng hơn mức cần thiết.

Không cho rằng sidecar đáng tin chỉ vì nó do nền tảng cung cấp. Sidecar vẫn là process trong Pod và có thể chia sẻ network namespace, volume hoặc token tùy cấu hình.

## 14. Những lỗi phổ biến khi chuyển sang non-root

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Container không khởi động với runAsNonRoot | Image khai báo user root hoặc runtime không xác định được user không phải root | Đặt UID số rõ ràng và build image hỗ trợ non-root |
| Permission denied khi ghi file | Thư mục thuộc root hoặc volume group không phù hợp | Gán ownership lúc build, mount volume ghi riêng, cấu hình group tối thiểu |
| Ứng dụng lỗi khi bật read-only root | Ứng dụng ghi cache/log/tmp vào root filesystem | Dùng stdout/stderr và mount emptyDir vào đúng đường dẫn cần ghi |
| Không bind được cổng 80 | Đã drop CAP_NET_BIND_SERVICE | Dùng cổng nội bộ lớn hơn 1023 hoặc chỉ thêm capability này nếu thật sự cần |
| Process lỗi sau khi drop ALL capabilities | Ứng dụng cần một capability cụ thể | Xác định thao tác cần quyền và chỉ thêm capability hẹp đó |
| Volume mount chậm | Thay đổi group ownership trên volume lớn | Kiểm tra CSI/fsGroup support và dùng chính sách phù hợp |
| Seccomp chặn syscall cần thiết | RuntimeDefault/custom profile không cho phép syscall | Xác định syscall bị chặn và tạo profile tối thiểu đã kiểm thử |
| Pod bị Admission từ chối | Vi phạm Pod Security Standard hoặc policy riêng | Đọc warning/denial và sửa manifest theo policy |

Không xử lý lỗi permission bằng cách bật privileged: true hoặc chạy root ngay lập tức. Xác định chính xác file, syscall hoặc thao tác cần quyền trước khi điều chỉnh.

## 15. Kiểm thử policy và triển khai theo từng bước

Chuyển workload sang least privilege có thể làm lộ những giả định cũ trong image hoặc startup script. Nên triển khai theo lộ trình:

1. **Kiểm kê:** liệt kê Pod đang dùng root, privileged, hostPath, host namespace và capabilities bổ sung.
2. **Phân loại:** xác định workload ứng dụng thông thường và agent hạ tầng có yêu cầu đặc biệt.
3. **Sửa image:** chuẩn bị UID/GID, ownership và đường dẫn ghi cần thiết.
4. **Thử ở staging:** bật non-root, drop capabilities, no privilege escalation và read-only root filesystem.
5. **Kiểm tra seccomp/MAC:** xác nhận profile tương thích với runtime và workload.
6. **Bật cảnh báo policy:** dùng PSA warn/audit hoặc policy engine để tìm vi phạm.
7. **Enforce theo namespace:** chuyển dần namespace ứng dụng sang Restricted khi đã khắc phục vi phạm.
8. **Quan sát runtime:** theo dõi crash, permission error, restart, startup time và hành vi ghi file.
9. **Kiểm thử âm tính:** xác nhận process không ghi được vào root filesystem và không có capability ngoài dự kiến.
10. **Rà soát ngoại lệ:** mọi workload cần quyền cao phải có lý do, owner, phạm vi và thời hạn xem xét.

Ví dụ namespace có thể bắt đầu ở chế độ cảnh báo trước:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: staging-apps
  labels:
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Sau khi các workload tuân thủ, bổ sung pod-security.kubernetes.io/enforce: restricted theo quy trình triển khai của cluster. Không chuyển namespace chứa node agent hoặc workload hạ tầng đặc quyền sang Restricted nếu chưa đánh giá tác động và tách workload phù hợp.

## 16. Giới hạn và ngoại lệ có kiểm soát

Một số workload cần quyền đặc biệt để quản lý node hoặc thiết bị, ví dụ CNI plugin, CSI node plugin, device plugin hoặc công cụ giám sát kernel. Mục tiêu không phải loại bỏ mọi quyền cao bất kể chức năng, mà là làm rõ vì sao quyền đó cần thiết và giới hạn phạm vi tác động.

Với ngoại lệ:

- Đặt workload trong namespace riêng.
- Dùng ServiceAccount và RBAC tối thiểu.
- Hạn chế node bằng nodeSelector/affinity và toleration phù hợp.
- Giới hạn hostPath, device và host namespace theo đúng chức năng.
- Dùng image tin cậy, pin version/digest và quy trình cập nhật.
- Bật audit, theo dõi thay đổi manifest và kiểm soát người có thể deploy.
- Không chia sẻ quyền hoặc volume đặc quyền với ứng dụng nghiệp vụ.
- Định kỳ đánh giá lại xem capability/privileged mode còn cần không.

Rootless container runtime hoặc user namespace có thể bổ sung cách ánh xạ UID trong container sang UID khác trên host, giảm tác động của root trong container. Mức hỗ trợ phụ thuộc Kubernetes version, runtime, kernel và cấu hình node. Đây là lớp bảo vệ bổ sung, không thay thế securityContext và policy của workload.

Các cấu hình Linux security context trong bài này áp dụng cho container Linux. Workload Windows có mô hình user và security riêng; không áp dụng máy móc UID/GID hoặc Linux capabilities cho Windows container.

## 17. Quy trình review một Pod trước khi đưa vào production

Khi review manifest, đi theo thứ tự:

1. **Process identity:** runAsNonRoot, UID và GID có được đặt rõ không?
2. **Privilege escalation:** allowPrivilegeEscalation đã tắt chưa?
3. **Capabilities:** đã drop ALL và chỉ thêm quyền cần thiết chưa?
4. **Filesystem:** root filesystem có thể read-only không? Các đường dẫn ghi có volume riêng không?
5. **Syscall/MAC:** seccomp RuntimeDefault hoặc Localhost đã được áp dụng chưa? AppArmor/SELinux có được hỗ trợ và cấu hình đúng không?
6. **Host access:** có privileged, hostPID, hostNetwork, hostIPC, hostPath, hostPort hoặc device mount không? Mỗi trường có lý do cụ thể không?
7. **ServiceAccount:** token có cần thiết không? RBAC có đúng phạm vi namespace/resource/verb không?
8. **Volumes:** volume nào cần read-only, volume nào ghi được, ownership có đúng không?
9. **All containers:** init container, sidecar và ephemeral container có cùng mức kiểm soát phù hợp không?
10. **Admission:** namespace có policy enforce/warn/audit phù hợp không?
11. **Runtime verification:** process thực tế có UID/GID/capabilities đúng và root filesystem được mount read-only không?
12. **Operational evidence:** có smoke test, log và rollback plan cho lỗi permission không?

Các lệnh nhanh để review:

```bash
# Tìm Pod và container đang chạy
kubectl get pods -n production -o wide

# Xem security context của workload
kubectl get deployment catalog-api -n production -o yaml

# Xem event khi admission hoặc runtime từ chối Pod
kubectl describe pod <pod-name> -n production

# Kiểm tra danh tính Linux của process
kubectl exec -n production <pod-name> -c api -- id

# Kiểm tra ServiceAccount của Pod
kubectl get pod <pod-name> -n production \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'

# Kiểm tra quyền API của ServiceAccount
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:production:catalog-reader \
  -n production
```

Không dùng output kubectl get secret -o yaml hoặc dump environment để kiểm tra security context. Những lệnh đó có thể làm lộ dữ liệu không liên quan tới mục tiêu review.

## 18. Tình huống thực hành: ứng dụng chỉ cần đọc file nhưng đang chạy privileged

Một API catalog-api chạy ba replica trong namespace production. Manifest cũ có:

- privileged: true.
- Process mặc định chạy UID 0.
- Writable root filesystem.
- Không khai báo seccomp.
- Container có thể ghi cache vào /app/cache.
- Pod không gọi Kubernetes API nhưng vẫn mount ServiceAccount token.

Ứng dụng chỉ cần đọc image/config, nhận request trên cổng 8080 và ghi file tạm trong /tmp.

Phân tích quyền cần thiết:

- Không cần privileged.
- Không cần UID 0.
- Không cần Linux capabilities đặc biệt để bind cổng 8080.
- Không cần writable root filesystem.
- Chỉ cần /tmp ghi được.
- Không cần ServiceAccount token.

Cách điều chỉnh:

1. Build lại image để chạy UID/GID 10001 và bảo đảm /app chỉ cần đọc.
2. Đặt runAsNonRoot: true, runAsUser: 10001, runAsGroup: 10001.
3. Đặt allowPrivilegeEscalation: false.
4. Drop ALL capabilities.
5. Đặt readOnlyRootFilesystem: true.
6. Mount emptyDir vào /tmp.
7. Đặt seccomp RuntimeDefault.
8. Tắt automountServiceAccountToken.
9. Thử trong staging và xác nhận API khởi động, readiness đạt, request hoạt động và file ghi chỉ xuất hiện ở /tmp.
10. Áp dụng policy Restricted sau khi tất cả Pod trong namespace đã tuân thủ.

Kết quả mong đợi là ứng dụng tiếp tục phục vụ với quyền nhỏ hơn. Nếu startup thất bại do permission, sửa ownership hoặc mount path cụ thể; không bật lại privileged để che lỗi.

## 19. Tự kiểm tra

1. Vì sao container không phải máy ảo có kernel riêng và điều đó ảnh hưởng gì tới quyền process?
2. runAsNonRoot khác allowPrivilegeEscalation: false như thế nào?
3. Vì sao một process UID 10001 vẫn có thể có quyền quản trị thông qua Linux capabilities?
4. capabilities.drop: [ALL] có tác dụng gì? Khi nào có thể cần thêm NET_BIND_SERVICE?
5. readOnlyRootFilesystem: true ảnh hưởng tới ứng dụng ghi file như thế nào?
6. fsGroup có luôn thay đổi ownership volume theo cùng một cách không? Vì sao cần kiểm tra CSI driver?
7. Seccomp kiểm soát syscall hay quyền đọc file? Cần kết hợp cơ chế nào?
8. Vì sao Kubernetes Lease/RBAC ServiceAccount không quyết định UID của process Linux?
9. Pod Security Admission warn, audit và enforce khác nhau thế nào?
10. Vì sao không nên dùng privileged: true để xử lý một lỗi Permission denied?
11. Init container hoặc sidecar có thể làm suy yếu chính sách non-root của Pod ra sao?
12. Nếu workload không gọi Kubernetes API, nên xử lý ServiceAccount token như thế nào?

**Gợi ý trả lời:**

1. Container chia sẻ kernel node và được cách ly bằng các cơ chế kernel/runtime. Process có quyền cao có thể tác động tới tài nguyên ngoài ứng dụng nếu ranh giới cách ly bị cấu hình yếu hoặc có lỗ hổng.
2. runAsNonRoot yêu cầu UID khác 0; allowPrivilegeEscalation: false ngăn process có thêm quyền qua cơ chế nâng quyền như setuid. Cả hai giải quyết vấn đề khác nhau.
3. Capabilities cấp một số quyền kernel riêng lẻ cho process. UID khác 0 không đồng nghĩa process không có capability.
4. Drop ALL xóa capabilities không cần. NET_BIND_SERVICE chỉ cần nếu ứng dụng phải bind cổng dưới 1024; có thể tránh bằng cách dùng cổng nội bộ cao hơn.
5. Root filesystem không ghi được. Cần mount volume ghi riêng như emptyDir vào đúng thư mục tạm/cache mà ứng dụng cần.
6. Không. Hành vi phụ thuộc volume type, CSI driver và runtime; cần kiểm tra quyền thực tế, thời gian thay đổi ownership và hỗ trợ fsGroup.
7. Seccomp lọc syscall. Kiểm soát file cần UID/GID, DAC, SELinux/AppArmor và mount permission phù hợp.
8. ServiceAccount là danh tính gọi Kubernetes API; Lease là object phối hợp. UID/GID là danh tính process do securityContext/runtime áp dụng.
9. warn trả cảnh báo, audit ghi nhận vi phạm, enforce từ chối Pod không tuân thủ policy.
10. Privileged cấp phạm vi quyền rộng và có thể làm suy yếu nhiều lớp cách ly. Phải tìm đúng file/capability cần thiết rồi cấp quyền tối thiểu.
11. Init container có thể chạy root và sửa volume; sidecar có thể có capabilities, token hoặc volume rộng hơn ứng dụng. Phải review từng container.
12. Đặt automountServiceAccountToken: false; chỉ bật token khi có nhu cầu API cụ thể và cấp RBAC tối thiểu.

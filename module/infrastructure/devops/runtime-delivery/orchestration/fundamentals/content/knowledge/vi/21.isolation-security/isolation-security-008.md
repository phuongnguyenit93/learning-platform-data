# Giảm bề mặt tấn công của workload và thành phần điều khiển

Một cluster Kubernetes có nhiều lớp có thể bị khai thác: container ứng dụng, Pod, quyền truy cập API, network, node, container runtime và control plane. Một workload chỉ chạy một tiến trình nhỏ vẫn có thể tạo rủi ro lớn nếu chạy bằng root, được cấp quyền privileged, mount filesystem của host hoặc giữ token có quyền rộng. Tương tự, một ứng dụng được harden tốt vẫn có thể bị lộ dữ liệu nếu API server hoặc etcd có thể truy cập từ mạng không tin cậy.

Giảm bề mặt tấn công cần bắt đầu từ việc xác định những quyền và đường truy cập mà workload thực sự cần. Mỗi lớp chỉ nên cung cấp quyền tối thiểu, giới hạn giao tiếp, cô lập tài nguyên và ghi nhận hoạt động đủ để phát hiện hành vi bất thường. Các cấu hình này cần được áp dụng nhất quán qua manifest, admission policy, RBAC, network policy và quy trình quản trị cluster.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu cách Kubernetes điều phối workload, quản lý danh tính, phân quyền và vòng đời tài nguyên trên cluster. Bài học này tập trung vào việc giảm bề mặt tấn công của workload và thành phần điều khiển, đồng thời phân biệt các lớp bảo vệ của Pod, namespace, node và control plane.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện bề mặt tấn công của workload, node và control plane.
- Giải thích giới hạn cô lập của container và namespace.
- Áp dụng nguyên tắc least privilege cho ServiceAccount và RBAC.
- Hardening Pod bằng securityContext, seccomp, Linux capabilities và filesystem read-only.
- Dùng Pod Security Admission để áp dụng chuẩn bảo mật cho namespace.
- Giới hạn lưu lượng bằng NetworkPolicy và xác minh CNI thực thi policy.
- Bảo vệ API server, etcd, kubelet, node và dữ liệu Secret.
- Thiết lập kiểm soát image, admission, audit và giám sát runtime.

## 1. Xác định bề mặt tấn công

Bề mặt tấn công là tập hợp các điểm mà người dùng, workload hoặc tác nhân bên ngoài có thể tương tác để gây ảnh hưởng đến hệ thống. Trong Kubernetes, cần xem xét ít nhất các lớp sau:

| Lớp | Điểm có thể bị khai thác | Hậu quả có thể xảy ra |
|---|---|---|
| Image và dependency | Image độc hại, package có lỗ hổng, build không đáng tin | Thực thi mã độc trong container |
| Container | Chạy root, capability dư thừa, filesystem ghi được | Leo thang quyền hoặc sửa đổi môi trường chạy |
| Pod | Privileged, hostPath, hostNetwork, hostPID | Truy cập tài nguyên host hoặc workload khác |
| Namespace/API | ServiceAccount token, RBAC quá rộng | Đọc Secret, sửa workload hoặc điều khiển tài nguyên |
| Network | Service mở rộng, egress không giới hạn, policy thiếu | Di chuyển ngang và rò rỉ dữ liệu |
| Node | Kubelet/runtime/OS chưa vá, SSH mở rộng | Chiếm node và ảnh hưởng các Pod cùng node |
| Control plane | API server, etcd, credential quản trị | Kiểm soát cluster hoặc đọc dữ liệu nhạy cảm |
| Supply chain | Registry, pipeline, signing key | Đưa artifact không tin cậy vào production |
| Observability | Audit/log thiếu hoặc chứa dữ liệu nhạy cảm | Khó phát hiện sự cố hoặc rò rỉ thông tin |

Không có một thiết lập đơn lẻ giải quyết tất cả các rủi ro này. Ví dụ, chạy container non-root giảm hậu quả của một số lỗi trong container nhưng không thay thế RBAC, NetworkPolicy hoặc bảo vệ node.

### Bắt đầu từ threat model

Trước khi chọn cấu hình, hãy xác định:

1. Ai được phép tạo workload và thay đổi manifest?
2. Workload cần đọc hoặc ghi những dữ liệu nào?
3. Workload cần gọi API Kubernetes hay dịch vụ nào bên ngoài?
4. Nếu container bị chiếm quyền, kẻ tấn công có thể truy cập host, Pod khác hoặc metadata service không?
5. Những thành phần nào dùng chung node, network, storage hoặc credential?
6. Ai quản lý control plane, node OS, CNI, CSI và registry?

Threat model giúp phân biệt rủi ro cần giải quyết trong manifest ứng dụng với rủi ro thuộc nền tảng hoặc nhà cung cấp cloud.

## 2. Hiểu đúng các ranh giới cô lập

### Container không phải máy ảo độc lập

Container sử dụng các cơ chế cô lập của kernel như namespaces, cgroups và các cơ chế bảo mật Linux. Các container trên cùng node vẫn chia sẻ kernel của host. Nếu kernel hoặc runtime có lỗ hổng cho phép thoát container, nhiều workload trên node có thể bị ảnh hưởng.

Máy ảo thường có ranh giới kernel riêng giữa guest và host; container thông thường không tạo ranh giới đó. Vì vậy, workload chạy mã không tin cậy hoặc tenant có mức độ đối kháng cao có thể cần runtime sandbox như gVisor, Kata Containers hoặc node/cluster riêng, tùy yêu cầu và mức hỗ trợ của nền tảng. Trong Kubernetes, RuntimeClass có thể chọn một runtime handler đã được cấu hình trên node để chạy Pod bằng môi trường sandbox tương ứng.

### Namespace giúp phân nhóm, không tự tạo ranh giới bảo mật hoàn chỉnh

Namespace chia tài nguyên Kubernetes theo phạm vi tên, giúp tổ chức workload, quota và policy. Tuy nhiên, namespace không tự ngăn mọi truy cập giữa các workload. Quyền API phụ thuộc RBAC; network phụ thuộc CNI và NetworkPolicy; quyền truy cập node phụ thuộc cấu hình Pod, runtime và OS.

Một Pod trong namespace khác vẫn có thể giao tiếp qua network nếu không có policy chặn. Người dùng có quyền tạo Pod privileged hoặc mount hostPath trong namespace có thể vượt qua nhiều giả định cô lập. Do đó, namespace cần được kết hợp với admission control, RBAC, NetworkPolicy, quota và security context.

### Node là một miền tin cậy quan trọng

Pod trên cùng node chia sẻ kernel, container runtime và một phần hạ tầng mạng. Nếu một workload chiếm được node, nó có thể ảnh hưởng đến các Pod khác trên node. Với multi-tenancy có mức rủi ro cao, cần cân nhắc node pool chuyên biệt, sandbox runtime hoặc tách cluster.

Taints, tolerations và node affinity giúp điều khiển vị trí workload nhưng không tự bảo đảm cách ly bảo mật. Người có quyền sửa Pod spec có thể thay đổi toleration hoặc placement nếu admission policy không giới hạn.

## 3. Áp dụng nguyên tắc least privilege cho ServiceAccount

Mỗi Pod có thể chạy dưới một ServiceAccount. Kubernetes có thể cung cấp token cho Pod để xác thực khi gọi API server. Nếu ứng dụng không cần gọi Kubernetes API, không nên tự động mount token.

Có thể tắt việc tự động mount token ở cấp Pod:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog
  namespace: shop
spec:
  automountServiceAccountToken: false
  containers:
    - name: catalog
      image: registry.example.com/shop/catalog:2.4.1
~~~

Có thể đặt tương tự ở ServiceAccount để áp dụng mặc định cho Pod sử dụng account đó:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog
  namespace: shop
automountServiceAccountToken: false
~~~

Nếu ứng dụng cần gọi API Kubernetes, tạo ServiceAccount riêng và cấp đúng quyền cần thiết. Không dùng ServiceAccount mặc định với quyền rộng cho mọi workload.

### Ví dụ RBAC tối thiểu

Giả sử một ứng dụng chỉ cần đọc một ConfigMap tên catalog-settings trong namespace shop. Có thể cấp quyền get trên đúng resource:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-reader
  namespace: shop
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-settings-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["catalog-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-settings-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: catalog-reader
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-settings-reader
~~~

Role chỉ áp dụng trong namespace shop. Nếu workload không cần đọc ConfigMap qua API, nên đưa cấu hình vào volume hoặc cơ chế phù hợp và tắt token. Nếu cần đọc resource ở nhiều namespace, phải đánh giá rõ phạm vi thay vì cấp ClusterRoleBinding rộng theo thói quen.

### Kiểm tra quyền hiệu lực

Các lệnh sau giúp xem danh tính và quyền:

~~~bash
kubectl get serviceaccount -n shop
kubectl get role,rolebinding -n shop
kubectl get clusterrolebinding
kubectl auth can-i get configmaps/catalog-settings --as=system:serviceaccount:shop:catalog-reader -n shop
kubectl auth can-i list secrets --as=system:serviceaccount:shop:catalog-reader -n shop
~~~

Kết quả mong muốn là chỉ cho phép hành động ứng dụng cần. Cần rà soát cả quyền được kế thừa từ ClusterRoleBinding, group và các binding khác.

## 4. Hardening Pod bằng securityContext

Security context kiểm soát một số quyền và thuộc tính bảo mật của process/container. Các thiết lập thường dùng:

- **runAsNonRoot:** yêu cầu process chạy với UID khác 0.
- **runAsUser/runAsGroup:** xác định UID/GID cụ thể khi cần.
- **allowPrivilegeEscalation: false:** ngăn process tăng quyền qua một số cơ chế như setuid.
- **capabilities.drop: ALL:** loại bỏ Linux capabilities mặc định; chỉ thêm lại capability thực sự cần.
- **seccompProfile:** giới hạn các syscall mà process được phép gọi.
- **readOnlyRootFilesystem: true:** làm filesystem gốc của container chỉ đọc.
- **privileged: false:** không cấp chế độ privileged cho container.

Ví dụ Pod hardening:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      serviceAccountName: catalog
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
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
            sizeLimit: 64Mi
~~~

UID 10001 chỉ là ví dụ; image phải được xây dựng để thư mục cần thiết có quyền ghi cho UID/GID đã chọn. Khi root filesystem read-only, ứng dụng cần volume riêng cho /tmp, cache hoặc thư mục runtime thực sự cần ghi. Không nên mount một volume rộng hơn nhu cầu.

Tag trong ví dụ giúp manifest dễ đọc; với production, nên thay bằng digest đã được xác minh chữ ký và provenance để cố định chính xác artifact triển khai.

Các thiết lập này cần được kiểm tra trên ứng dụng thật. Một số ứng dụng cũ cần ghi vào thư mục hệ thống hoặc cần capability cụ thể; hãy sửa image và quyền file thay vì cấp privileged như cách khắc phục mặc định.

### Linux capabilities

Linux capabilities chia quyền root truyền thống thành các nhóm quyền nhỏ. Container thường không cần tất cả capabilities. Ví dụ, ứng dụng web thông thường không cần NET_ADMIN, SYS_ADMIN hoặc SYS_PTRACE.

Nếu cần bind vào port thấp, có thể cấu hình ứng dụng lắng nghe port cao và để Service chuyển tiếp từ port 80/443. Nếu thực sự cần capability, chỉ thêm đúng capability đó và đánh giá rủi ro. SYS_ADMIN đặc biệt rộng và có thể làm suy yếu đáng kể ranh giới container.

### Seccomp và syscall

Seccomp filter giới hạn các syscall process được gọi. RuntimeDefault dùng profile mặc định của container runtime; Localhost cho phép dùng profile được quản trị trên node. Profile cần tương thích với ứng dụng và runtime. Seccomp giảm bề mặt syscall nhưng không thay thế kernel patching hoặc các lớp cô lập khác.

AppArmor hoặc SELinux có thể bổ sung kiểm soát truy cập theo policy trên node hỗ trợ. Khả năng cấu hình và enforcement phụ thuộc OS, runtime và phiên bản Kubernetes. Hãy xác minh policy thực sự được áp dụng thay vì chỉ thấy cấu hình trong manifest.

## 5. Giới hạn các tính năng Pod có quyền truy cập host

Một số trường trong Pod spec có thể mở rộng quyền từ container sang host hoặc các workload khác:

| Cấu hình | Rủi ro | Hướng kiểm soát |
|---|---|---|
| privileged: true | Container có quyền rất rộng trên host | Cấm theo mặc định; chỉ ngoại lệ có phê duyệt |
| hostPath | Mount file hoặc socket từ host vào container | Tránh dùng; nếu bắt buộc, giới hạn path và quyền read-only |
| hostNetwork | Dùng network namespace của host | Chỉ cấp cho thành phần hạ tầng cần thiết |
| hostPID/hostIPC | Quan sát hoặc tương tác process/IPC của host | Cấm với workload ứng dụng thông thường |
| hostPort | Mở port trực tiếp trên node | Ưu tiên Service/Ingress/Gateway |
| SYS_ADMIN hoặc capability rộng | Mở rộng quyền thao tác kernel/namespace | Drop ALL và chỉ thêm quyền nhỏ nhất |
| Mount container runtime socket | Có thể điều khiển runtime và container khác | Không mount socket runtime vào workload ứng dụng |

Các workload hệ thống như CNI, CSI, node monitoring hoặc security agent đôi khi cần quyền host. Chúng nên được triển khai trong namespace riêng, dùng ServiceAccount và policy riêng, giới hạn node bằng placement policy, quản lý image chặt chẽ và rà soát quyền định kỳ.

## 6. Dùng Pod Security Admission để thực thi chuẩn

Pod Security Standards định nghĩa các mức Privileged, Baseline và Restricted. Pod Security Admission là cơ chế admission tích hợp của Kubernetes để áp dụng các chuẩn này theo namespace.

- **Privileged:** không áp dụng các hạn chế của Pod Security Standards; chỉ dùng cho workload hệ thống thực sự cần quyền cao.
- **Baseline:** chặn một số cấu hình dễ gây rủi ro, nhưng vẫn cho phép các trường hợp hợp lệ rộng hơn.
- **Restricted:** yêu cầu hardening chặt hơn, bao gồm non-root, hạn chế privilege escalation, capabilities và seccomp.

Ví dụ áp dụng mức Restricted cho namespace ứng dụng:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

Trong môi trường production, có thể gắn nhãn version cho policy để cố định phiên bản Pod Security Standards được áp dụng, sau khi xác nhận version phù hợp với cluster. Trước khi chuyển enforce, nên dùng audit và warn để phát hiện manifest không tương thích, sau đó sửa workload và bật enforce.

Pod Security Admission kiểm tra Pod khi admission. Nó không thay thế RBAC, NetworkPolicy, image verification hoặc bảo vệ node. Một namespace được gắn restricted vẫn cần kiểm soát ai có quyền tạo Pod, sửa ServiceAccount và cấp quyền truy cập dữ liệu.

## 7. Giới hạn giao tiếp bằng NetworkPolicy

NetworkPolicy cho phép mô tả luồng ingress và egress được phép đối với Pod dựa trên selector, namespace selector, IP block và port. Khi policy chọn Pod và quy định một hướng traffic, Pod đó trở thành isolated theo hướng tương ứng; chỉ các kết nối được policy cho phép mới được chấp nhận.

Có thể bắt đầu bằng default deny ingress và egress trong namespace ứng dụng:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Sau đó thêm policy cho đúng luồng cần thiết. Ví dụ cho phép Pod frontend gọi Pod catalog trên TCP port 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-catalog
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Selector ở ví dụ chỉ chọn Pod frontend trong cùng namespace shop. Nếu frontend nằm ở namespace khác, cần thêm namespaceSelector phù hợp và gắn nhãn namespace một cách có kiểm soát.

Vì ví dụ default-deny ở trên cũng chặn egress, cần thêm policy cho chiều đi từ frontend đến catalog:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-egress-to-catalog
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: catalog
      ports:
        - protocol: TCP
          port: 8080
~~~

Hai policy trên minh họa cả hai chiều: catalog nhận ingress từ frontend và frontend được phép egress đến catalog. Nếu frontend gọi DNS, database hoặc telemetry, cần thêm các rule egress tương ứng; default-deny vẫn chặn các luồng chưa được cho phép.

### NetworkPolicy có giới hạn

- NetworkPolicy chỉ có hiệu lực nếu CNI plugin của cluster hỗ trợ thực thi NetworkPolicy. Việc API server chấp nhận resource không chứng minh dataplane đã chặn traffic.
- Policy chuẩn của Kubernetes không cung cấp quy tắc dựa trên DNS name hoặc URL path.
- NetworkPolicy không phải firewall đầy đủ cho mọi luồng node, control plane hoặc traffic ngoài phạm vi Pod.
- Các policy được kết hợp theo phép cộng các luồng được cho phép; một policy allow không ghi đè một policy khác theo thứ tự ưu tiên.
- Egress default deny có thể chặn DNS, telemetry, API ngoài hoặc truy cập metadata nếu chưa có rule cần thiết.

Khi triển khai default deny, cần lập danh sách luồng hợp lệ trước: DNS, ingress/gateway, database, broker, identity, telemetry và endpoint ngoài cluster. Kiểm thử từ Pod nguồn đến đích để xác nhận policy đang được thực thi.

## 8. Bảo vệ Secret và dữ liệu cấu hình

Kubernetes Secret lưu dữ liệu dạng base64 trong manifest API; base64 không phải mã hóa. Nếu không cấu hình encryption at rest, Secret có thể được lưu trong etcd dưới dạng không mã hóa ở tầng lưu trữ.

Các biện pháp cần có:

- Bật encryption at rest cho Secret trong datastore hoặc dùng KMS provider theo khả năng nền tảng.
- Giới hạn quyền get/list/watch Secret bằng RBAC; tránh cấp quyền list secrets cho workload không cần.
- Không commit Secret thật vào Git, log hoặc output pipeline.
- Dùng external secret manager khi phù hợp; kiểm soát identity và quyền truy cập từ workload.
- Giới hạn thời gian sống, rotation và phạm vi credential.
- Mount Secret chỉ vào container cần sử dụng; không đưa toàn bộ secret vào mọi container trong Pod.
- Tránh in environment variables hoặc nội dung Secret vào log và crash report.

Environment variable có thể xuất hiện trong process inspection hoặc diagnostic output tùy quyền và môi trường. Với dữ liệu nhạy cảm, cân nhắc mount file với permission phù hợp hoặc dùng SDK lấy secret trực tiếp từ secret manager.

Encryption at rest bảo vệ dữ liệu khi lưu trên datastore hoặc backup theo cấu hình; nó không ngăn người dùng có quyền đọc Secret qua API. RBAC và bảo vệ credential vẫn cần thiết.

## 9. Giảm bề mặt tấn công của API server và control plane

Control plane là nơi quản lý trạng thái cluster và chấp nhận các thao tác API. Nếu kẻ tấn công chiếm được quyền quản trị API server, họ có thể tạo workload, đọc dữ liệu, sửa policy hoặc thay đổi cấu hình bảo mật.

### API server

Các kiểm soát quan trọng:

- Chỉ cho phép truy cập API server từ mạng quản trị, VPN, private endpoint hoặc dải IP được kiểm soát.
- Bắt buộc xác thực mạnh; ưu tiên identity provider/OIDC hoặc cơ chế identity được quản trị tập trung.
- Dùng authorization mode phù hợp và RBAC least privilege.
- Bật admission control cần thiết, bao gồm Pod Security Admission và policy xác thực workload.
- Bảo vệ credential quản trị, client certificate và bootstrap token.
- Bật audit logging để ghi nhận ai thực hiện thao tác gì, trên resource nào và khi nào.
- Giới hạn quyền impersonation, bind/escalate và quyền tạo ClusterRoleBinding.

Không nên chia sẻ kubeconfig admin giữa người dùng hoặc pipeline. Dùng danh tính riêng, quyền theo nhiệm vụ, thời hạn credential và quy trình thu hồi khi người dùng hoặc workload không còn cần quyền.

### etcd

etcd lưu trạng thái cluster, bao gồm resource nhạy cảm như Secret và cấu hình RBAC. Cần:

- Giới hạn truy cập mạng đến etcd cho các thành phần control plane cần thiết.
- Bật TLS cho client và peer communication theo kiến trúc triển khai.
- Mã hóa Secret at rest bằng cấu hình encryption phù hợp.
- Bảo vệ snapshot/backup bằng encryption, access control và retention.
- Giám sát health, latency, dung lượng và lỗi quorum.
- Không expose endpoint etcd ra mạng người dùng hoặc workload thông thường.

Encryption at rest trong API server và TLS trên đường truyền giải quyết các rủi ro khác nhau; cần cả hai khi kiến trúc yêu cầu.

### Admission và audit

Admission control là lớp kiểm tra hoặc biến đổi request trước khi lưu resource. Có thể dùng Pod Security Admission, ValidatingAdmissionPolicy hoặc policy engine như Kyverno/Gatekeeper để chặn:

- Image từ registry không được phê duyệt.
- Container privileged hoặc chạy root.
- hostPath, hostNetwork hoặc hostPID không được phép.
- Thiếu resource requests/limits hoặc security context.
- ServiceAccount token mount không cần thiết.
- Workload thiếu label, owner hoặc thông tin truy vết.

Audit policy nên ghi nhận các thao tác quản trị và truy cập resource nhạy cảm. Cần cân bằng mức chi tiết với chi phí lưu trữ và bảo vệ dữ liệu; tránh ghi request body chứa Secret hoặc thông tin cá nhân không cần thiết.

## 10. Bảo vệ kubelet, node và container runtime

Kubelet quản lý Pod trên node và cung cấp API phục vụ quản trị node. Nếu kubelet endpoint bị expose hoặc cấu hình xác thực yếu, kẻ tấn công có thể truy cập thông tin Pod hoặc thực hiện thao tác có ảnh hưởng lớn.

Các biện pháp bảo vệ:

- Tắt anonymous authentication cho kubelet và dùng webhook authentication/authorization phù hợp.
- Tắt read-only port của kubelet.
- Giới hạn cổng quản trị kubelet, chỉ cho control plane hoặc thành phần cần thiết truy cập.
- Bảo vệ certificate của node và quy trình TLS bootstrap.
- Không cho workload thông thường truy cập container runtime socket.
- Cập nhật kernel, OS, kubelet, container runtime và CNI/CSI theo lịch bảo trì.
- Hạn chế SSH và quyền quản trị node; dùng kênh quản trị có audit.
- Bật host firewall và cấu hình network segmentation cho node.

Node nên được cấu hình tối thiểu: chỉ cài thành phần cần thiết, hạn chế package và daemon không sử dụng, quản lý user/SSH key, theo dõi file integrity và áp dụng baseline hardening phù hợp với hệ điều hành.

Với workload có mức độ tin cậy thấp, có thể dùng node pool riêng hoặc runtime sandbox. Tách node bằng taint/toleration chỉ là một phần của thiết kế; cần RBAC/admission để tenant không thể tự đặt workload vào node nhạy cảm và cần xác minh ranh giới runtime thực tế.

## 11. Kiểm soát image và chuỗi cung ứng phần mềm

Image là đầu vào trực tiếp của container runtime. Nếu pipeline hoặc registry bị xâm nhập, image độc hại có thể được triển khai dù manifest trông hợp lệ.

Một quy trình kiểm soát image nên gồm:

1. Dùng base image tối giản, có nguồn gốc rõ ràng và được cập nhật.
2. Quét lỗ hổng dependency và package trong CI.
3. Sinh SBOM để truy vết thành phần được đóng gói.
4. Tạo image bất biến và tham chiếu bằng digest cho workload production.
5. Ký image và lưu provenance/attestation của build.
6. Xác minh chữ ký hoặc provenance tại admission trước khi cho phép triển khai.
7. Giới hạn quyền push/pull registry và bảo vệ signing key.
8. Có quy trình rebuild, vá và thu hồi image bị phát hiện có vấn đề.

Pin image digest bảo đảm tham chiếu đến artifact cụ thể, nhưng không tự chứng minh artifact an toàn hoặc đáng tin cậy. Cần xác minh nguồn build, chữ ký, policy và trạng thái lỗ hổng. Tag như latest làm khó truy vết và có thể khiến các lần triển khai khác nhau kéo nội dung khác nhau.

ImagePullPolicy cũng không thay thế kiểm soát supply chain. Nó quyết định cách kubelet lấy image theo tag/cache, không xác thực tác giả hoặc provenance.

## 12. Runtime detection và quan sát bảo mật

Preventive controls có thể giảm xác suất xâm nhập nhưng không loại bỏ mọi lỗ hổng. Cần giám sát hành vi bất thường ở cả control plane, node và workload.

Các tín hiệu nên theo dõi:

- Tạo Pod privileged, hostPath hoặc host namespace.
- Thay đổi Role, ClusterRole, RoleBinding và ClusterRoleBinding.
- ServiceAccount token được sử dụng từ nguồn bất thường.
- Exec hoặc attach vào Pod ngoài quy trình.
- Truy cập Secret hoặc resource nhạy cảm tăng đột biến.
- Process bất thường, shell ngoài dự kiến hoặc executable mới trong container.
- Kết nối egress đến domain/IP không nằm trong danh sách hợp lệ.
- Thay đổi image digest hoặc registry ngoài pipeline.
- Node có process, module hoặc network listener lạ.

Kết hợp Kubernetes audit logs, runtime security events, network telemetry, image scanning và alerting. Khi có cảnh báo, cần liên kết event với namespace, workload, ServiceAccount, node, image digest và người thực hiện thao tác.

## 13. Ví dụ chính sách namespace ứng dụng

Một namespace ứng dụng có thể bắt đầu bằng các nguyên tắc:

- Pod Security Admission ở mức Restricted.
- ServiceAccount riêng cho từng workload; tắt token auto-mount nếu không cần API.
- RBAC chỉ cấp resource và verb cần thiết.
- NetworkPolicy default deny ingress/egress, sau đó mở luồng cụ thể.
- Image chỉ lấy từ registry tin cậy và pin digest.
- Container chạy non-root, drop capabilities, seccomp RuntimeDefault và root filesystem read-only nếu ứng dụng hỗ trợ.
- Quota/LimitRange để giới hạn tài nguyên và giảm nguy cơ DoS do workload nội bộ.
- Audit và monitoring theo namespace, workload và danh tính.

Không nên áp dụng một manifest mẫu cho mọi workload mà không kiểm tra chức năng. Thành phần như CNI, CSI, ingress controller hoặc node agent có thể cần quyền khác ứng dụng thông thường; các ngoại lệ cần được ghi nhận, giới hạn phạm vi và rà soát.

## 14. Checklist rà soát bảo mật

| Lớp | Câu hỏi | Bằng chứng |
|---|---|---|
| Image | Artifact có nguồn gốc, digest, scan và signature không? | Registry metadata, SBOM, scan, attestation |
| Process | Container có chạy non-root và drop capabilities không? | Pod securityContext, runtime inspection |
| Syscall | Seccomp/AppArmor/SELinux có được áp dụng phù hợp không? | Node/runtime policy và event |
| Filesystem | Root filesystem có read-only và volume ghi có giới hạn không? | Pod spec, volumeMounts, file permissions |
| Host access | Có privileged, hostPath, hostNetwork, hostPID hoặc runtime socket không? | Admission audit, Pod spec |
| Identity | Pod có cần token không và RBAC có tối thiểu không? | ServiceAccount, Role/Binding, auth can-i |
| Network | Ingress/egress có giới hạn và CNI có enforce không? | NetworkPolicy, connectivity test, CNI telemetry |
| Secrets | Secret có encryption at rest, RBAC và rotation không? | Encryption config/KMS, audit, secret manager |
| API server | Endpoint, authentication, authorization và admission có được bảo vệ không? | API config, identity provider, policy |
| etcd | Network, TLS, backup và encryption có được bảo vệ không? | etcd config, backup policy, access logs |
| Node | Kubelet, OS, runtime và quyền quản trị có được harden không? | Node baseline, patch status, kubelet config |
| Detection | Có audit và runtime alert cho hành vi nhạy cảm không? | Audit policy, alert rules, incident records |

Checklist nên được áp dụng trong review manifest, pipeline và kiểm tra định kỳ. Các mục không áp dụng cần có lý do kỹ thuật và người chịu trách nhiệm chấp thuận.

## 15. Chẩn đoán khi workload bị admission từ chối hoặc mất kết nối

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Pod bị từ chối khi tạo | Pod Security Admission hoặc validating policy | Namespace labels, admission message, audit event |
| Container không khởi động dưới non-root | Image yêu cầu UID 0 hoặc thư mục không có quyền | runAsUser, file ownership, image entrypoint |
| Ứng dụng lỗi khi root filesystem read-only | Ứng dụng ghi vào filesystem gốc | Log, volumeMount, tmp/cache path |
| Process bị chặn syscall | Seccomp profile không tương thích | Runtime event, profile, syscall requirement |
| Pod không gọi được DNS/API | Egress policy chặn luồng cần thiết | NetworkPolicy, CNI enforcement, DNS path |
| Pod không gọi được API server | Token không mount hoặc RBAC thiếu quyền | ServiceAccount, automount, auth can-i |
| Không pull được image | Registry auth, digest sai hoặc policy từ chối | ImagePullSecret, image digest, admission logs |
| Node hoặc nhiều Pod có dấu hiệu bất thường | Kubelet/runtime/host compromise | Node events, runtime telemetry, audit trail |

Các lệnh hữu ích:

~~~bash
kubectl get namespace shop --show-labels
kubectl get pods -n shop
kubectl describe pod <pod-name> -n shop
kubectl get serviceaccount,role,rolebinding -n shop
kubectl auth can-i list secrets --as=system:serviceaccount:shop:catalog -n shop
kubectl get networkpolicy -n shop
kubectl get events -n shop --sort-by=.lastTimestamp
kubectl get pods -n shop -o custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName,NODE:.spec.nodeName
~~~

Không dùng riêng trạng thái Running hoặc Ready để kết luận workload an toàn. Cần xác minh cấu hình thực tế, quyền hiệu lực, đường mạng và hoạt động của runtime.

## 16. Những hiểu lầm thường gặp

**Namespace là ranh giới bảo mật hoàn chỉnh.** Namespace chỉ phân chia phạm vi resource; RBAC, NetworkPolicy, admission và node isolation mới quyết định nhiều quyền truy cập thực tế.

**Container non-root là đủ an toàn.** Non-root giảm quyền process nhưng không thay thế seccomp, capabilities, network restriction, patching hoặc bảo vệ host.

**Secret được mã hóa vì có base64.** Base64 chỉ là encoding. Cần encryption at rest và giới hạn quyền đọc Secret.

**NetworkPolicy đã tạo là traffic chắc chắn bị chặn.** CNI phải hỗ trợ và thực thi policy; cần kiểm thử dataplane.

**Pod Security Restricted thay thế mọi policy khác.** Restricted tập trung vào cấu hình Pod; nó không thay thế RBAC, image verification, network control hoặc audit.

**Taint và toleration tạo node isolation.** Chúng điều khiển scheduling; người có quyền sửa Pod spec có thể thay đổi placement nếu không có admission/RBAC phù hợp.

**Pin digest chứng minh image đáng tin.** Digest xác định artifact, nhưng cần kiểm tra nguồn, signature, provenance và lỗ hổng.

**Control plane do nhà cung cấp quản lý nghĩa là không cần bảo vệ.** Trách nhiệm được chia sẻ; khách hàng vẫn cần bảo vệ danh tính, RBAC, network, workload, Secret và audit theo phạm vi dịch vụ.

## 17. Nguyên tắc vận hành

- **Giảm quyền mặc định:** chạy non-root, drop ALL capabilities, tắt privilege escalation và chỉ cấp quyền bổ sung khi có lý do.
- **Cô lập theo nhiều lớp:** kết hợp namespace, admission, RBAC, NetworkPolicy, node hardening và runtime sandbox khi cần.
- **Không mount credential thừa:** tắt ServiceAccount token auto-mount nếu ứng dụng không gọi API.
- **Giới hạn quyền API:** dùng ServiceAccount riêng và Role/RoleBinding tối thiểu.
- **Giới hạn đường mạng:** mặc định deny, mở đúng ingress/egress và kiểm tra CNI thực thi.
- **Bảo vệ dữ liệu nhạy cảm:** encryption at rest, RBAC, secret manager, rotation và audit.
- **Bảo vệ control plane:** hạn chế API endpoint, bảo vệ etcd, kubelet và credential quản trị.
- **Kiểm soát supply chain:** scan, SBOM, digest, signature, provenance và admission verification.
- **Phát hiện hành vi bất thường:** kết hợp audit, runtime event và network telemetry.
- **Kiểm tra liên tục:** review manifest, policy exception, node baseline và quyền hiệu lực sau mỗi thay đổi.

Giảm bề mặt tấn công là quá trình thu hẹp quyền, dữ liệu và đường giao tiếp mà một workload hoặc thành phần điều khiển có thể sử dụng. Container hardening bảo vệ process; RBAC bảo vệ API; NetworkPolicy giới hạn giao tiếp; node và control plane hardening bảo vệ nền tảng; còn supply chain và audit giúp kiểm soát đầu vào và phát hiện hoạt động bất thường. Khi các lớp này được phối hợp và kiểm chứng bằng quyền hiệu lực cùng kiểm thử thực tế, cluster có thể hạn chế phạm vi ảnh hưởng nếu một workload bị xâm nhập.

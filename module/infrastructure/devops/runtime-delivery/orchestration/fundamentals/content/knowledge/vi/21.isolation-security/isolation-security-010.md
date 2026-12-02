# Xác định phạm vi ảnh hưởng khi một workload hoặc nút bị xâm phạm

Khi một container bị chiếm quyền, câu hỏi đầu tiên không chỉ là tiến trình nào bị ảnh hưởng. Cần xác định kẻ tấn công có thể sử dụng danh tính nào, đọc những dữ liệu nào, gọi được dịch vụ nào, truy cập tài nguyên trên node ra sao và có thể đi tiếp sang workload hoặc cluster khác hay không. Phạm vi ảnh hưởng (blast radius) là tập tài nguyên, dữ liệu, danh tính và dịch vụ có thể bị tác động từ một điểm xâm nhập.

Trong Kubernetes, một workload chạy bên trong Pod nhưng vẫn chia sẻ một phần hạ tầng với các workload khác: kernel của node, container runtime, kubelet, mạng cluster, storage, danh tính ServiceAccount và đôi khi cả quyền truy cập cloud. Nếu cấu hình quyền quá rộng hoặc ranh giới cô lập không chặt, một sự cố ở một Pod có thể lan sang nhiều hệ thống.

Xác định blast radius cần dựa trên bằng chứng về quyền thực tế và đường truy cập có thể xảy ra. Không nên suy luận rằng mọi Pod trong cùng namespace đều bị xâm phạm, cũng không nên cho rằng namespace tự nó tạo ra ranh giới bảo mật tuyệt đối. Bài này trình bày cách lập bản đồ tài sản, đánh giá mức truy cập của workload và node, cô lập sự cố, bảo toàn bằng chứng và phục hồi cluster.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, nội dung này kết nối scheduling, workload identity, networking, storage, RBAC, Pod security và vận hành sự cố. Người học sẽ biết cách xác định những gì một workload hoặc node bị xâm phạm có thể chạm tới, sau đó thu hẹp phạm vi ảnh hưởng bằng các biện pháp phù hợp.

## 1. Blast radius là gì?

Blast radius là phạm vi tài nguyên có thể bị truy cập, thay đổi, làm gián đoạn hoặc phá hủy khi một thành phần bị xâm phạm. Phạm vi này không nhất thiết trùng với namespace, node hoặc application boundary.

Ví dụ, một Pod web bị chiếm quyền có thể:

- Đọc biến môi trường, file cấu hình và Secret được mount vào container.
- Sử dụng ServiceAccount token nếu token được tự động mount.
- Gọi các API Kubernetes mà ServiceAccount được RBAC cho phép.
- Kết nối tới database, cache, queue hoặc API nội bộ mà NetworkPolicy cho phép.
- Sử dụng cloud workload identity hoặc credential có sẵn trong môi trường.
- Truy cập file hoặc socket được mount vào Pod.
- Thăm dò các dịch vụ khác qua mạng cluster hoặc egress ra Internet.

Nếu kẻ tấn công khai thác thêm lỗ hổng kernel/container runtime hoặc tận dụng cấu hình privileged, phạm vi có thể mở rộng từ container sang node. Khi có quyền root trên node, kẻ tấn công có thể tác động tới nhiều Pod được chạy trên node đó và các tài nguyên mà node identity được phép truy cập.

~~~mermaid
flowchart TD
    A["Compromised workload"] --> B["Container data and process"]
    A --> C["Pod identity and mounted credentials"]
    A --> D["Allowed network paths"]
    A --> E["Pod volumes and shared containers"]
    B --> F["Container escape / host access"]
    C --> G["Kubernetes API or cloud API"]
    D --> H["Database, queue, internal services"]
    E --> I["Persistent data and shared files"]
    F --> J["Node and co-located workloads"]
    G --> K["Cluster or cloud resources"]
    H --> L["Application data and downstream services"]
~~~

Sơ đồ thể hiện các đường mở rộng có thể có. Một workload bị xâm phạm không mặc nhiên có tất cả các quyền này; cần kiểm tra cấu hình thực tế và bằng chứng truy cập.

### Ba câu hỏi để định hướng điều tra

1. **Attacker can access:** thành phần bị xâm phạm có thể đọc hoặc sử dụng những danh tính, dữ liệu, API và kết nối nào?
2. **Attacker can change:** thành phần đó có thể tạo, sửa, xóa hoặc điều khiển tài nguyên nào?
3. **Attacker can reach next:** từ các tài nguyên đó có đường đi tiếp đến workload, node, control plane, cloud account hoặc hệ thống ngoài nào?

Phân biệt quyền đọc, quyền ghi và quyền thực thi rất quan trọng. Đọc được một Secret có thể làm lộ credential; tạo được Pod privileged có thể mở rộng sang node; chỉ kết nối được tới một database chưa chắc đã có quyền đọc mọi schema hoặc ghi mọi bảng.

## 2. Lập bản đồ ranh giới tin cậy

Trước khi đánh giá sự cố, hãy lập bản đồ những ranh giới mà workload đi qua.

| Ranh giới | Tài nguyên cần xem xét | Câu hỏi chính |
|---|---|---|
| Container | Process, filesystem, environment, Linux capabilities | Tiến trình có quyền OS nào? |
| Pod | ServiceAccount, network namespace, volumes, các container cùng Pod | Container có chia sẻ network hoặc volume không? |
| Namespace | RBAC, quotas, NetworkPolicy, Pod Security Admission | Các workload cùng namespace có quyền gì? |
| Node | Kernel, kubelet, runtime, local disk, node identity | Root trên node có thể truy cập Pod và credential nào? |
| Cluster control plane | API server, etcd, admission, controller, scheduler | Có quyền quản trị cluster hoặc thay đổi workload không? |
| Cloud account | IAM role, metadata endpoint, managed identity | Node hoặc Pod có thể gọi cloud API nào? |
| Dịch vụ ngoài | Database, registry, CI/CD, identity provider, SaaS | Credential bị lộ mở ra hệ thống nào? |

Một sơ đồ phụ thuộc hữu ích nên ghi cả luồng dữ liệu và luồng quyền. Ví dụ, Pod API có thể gọi database bằng password từ Secret và gọi Kubernetes API bằng ServiceAccount token. Đây là hai danh tính độc lập; cần đánh giá cả hai.

### Namespace không phải ranh giới bảo mật tuyệt đối

Namespace giúp phân nhóm tên tài nguyên, áp dụng RBAC, quota, NetworkPolicy và Pod Security Admission. Tuy nhiên:

- Một ServiceAccount có thể được cấp quyền trên nhiều namespace hoặc toàn cluster.
- ClusterRoleBinding có thể cấp quyền rộng cho một identity thuộc namespace cụ thể.
- NetworkPolicy chỉ có hiệu lực nếu CNI hỗ trợ và policy được áp dụng đúng.
- Pod có cấu hình host access hoặc privileged có thể vượt khỏi ranh giới mong đợi.
- Nhiều namespace vẫn dùng chung kernel và node.

Với môi trường nhiều tenant có yêu cầu cô lập mạnh, cần cân nhắc node pool riêng, cluster riêng hoặc account/project cloud riêng thay vì chỉ dựa vào namespace.

## 3. Xác định phạm vi khi một workload bị xâm phạm

Khi container bị chiếm quyền, hãy bắt đầu từ quyền mà tiến trình bên trong container thực sự có thể sử dụng.

### Kiểm tra cấu hình Pod và container

Các thuộc tính có ảnh hưởng lớn:

- `privileged: true` cấp quyền rất rộng đối với host kernel.
- `hostPID`, `hostIPC`, `hostNetwork` chia sẻ namespace của host ở các phạm vi khác nhau.
- `hostPath` có thể mount file hoặc thư mục từ node vào container.
- Linux capabilities như `SYS_ADMIN`, `SYS_PTRACE`, `NET_ADMIN` có thể mở rộng quyền của process.
- `allowPrivilegeEscalation: true` cho phép process có thể tăng quyền qua một số cơ chế OS.
- `runAsUser: 0` chạy process bằng root trong user namespace/container theo cấu hình runtime.
- Socket của container runtime hoặc kubelet được mount vào Pod có thể cho phép điều khiển workload khác hoặc node.
- `readOnlyRootFilesystem: false` cho phép ghi vào filesystem của container, dù điều này không tự đồng nghĩa ghi được host.

Một container chạy root bên trong namespace thông thường không tự động là root trên host. Rủi ro tăng đáng kể khi kết hợp privileged mode, hostPath, host namespace, capability nguy hiểm, runtime socket hoặc lỗ hổng escape.

### Kiểm tra danh tính ServiceAccount

Mỗi Pod có thể chạy dưới một ServiceAccount. Nếu không chỉ định ServiceAccount, Pod thường dùng ServiceAccount `default` của namespace. Token thường được tự động mount trừ khi bị tắt ở Pod hoặc ServiceAccount.

Kiểm tra:

~~~bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl get serviceaccount <service-account> -n <namespace> -o yaml
kubectl get rolebindings -n <namespace> -o wide
kubectl get clusterrolebindings -o wide
~~~

Tìm:

- `spec.serviceAccountName`.
- `automountServiceAccountToken`.
- Các volume và mount có chứa token hoặc credential.
- RoleBinding và ClusterRoleBinding gắn với ServiceAccount.
- Quyền `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, `bind`, `escalate`, `impersonate` hoặc `use` trên tài nguyên nhạy cảm.

Có thể dùng `kubectl auth can-i` để kiểm tra quyền hiệu lực của một subject:

~~~bash
kubectl auth can-i list secrets -n payments --as=system:serviceaccount:shop:orders-api
kubectl auth can-i create pods -n payments --as=system:serviceaccount:shop:orders-api
kubectl auth can-i --list --as=system:serviceaccount:shop:orders-api -n shop
~~~

Lệnh `--as` cần người chạy có quyền impersonate subject tương ứng. Kết quả `can-i` là kiểm tra authorization tại thời điểm chạy; nó không chứng minh token đã bị sử dụng hay toàn bộ đường truy cập ngoài Kubernetes.

### Quyền RBAC nguy hiểm

Một số quyền có thể mở rộng blast radius:

| Quyền | Rủi ro |
|---|---|
| `get/list/watch secrets` | Đọc credential trong phạm vi tài nguyên được phép |
| `create pods` | Tạo Pod để truy cập dữ liệu, identity hoặc node theo cấu hình được phép |
| `create/update/patch deployments` | Thay image, command hoặc cấu hình workload |
| `pods/exec`, `pods/attach` | Thực thi lệnh hoặc tương tác với container khác |
| `create rolebindings` hoặc `bind` | Gán role nếu quyền và ràng buộc cho phép |
| `escalate` | Tạo/cập nhật role có quyền vượt quyền hiện tại trong những điều kiện RBAC cho phép |
| `impersonate` | Gọi API dưới danh tính khác |
| `nodes/proxy` | Truy cập API proxy của node; cần đánh giá kỹ vì có thể vượt mong đợi về quyền |
| `create clusterrolebindings` | Có thể cấp quyền cluster-wide nếu không bị chặn bởi quy tắc escalation |

Không chỉ kiểm tra RoleBinding trong namespace. ClusterRoleBinding có thể cấp quyền cho ServiceAccount ở namespace khác. Cần lần theo cả group, user, ServiceAccount và quyền được kế thừa từ ClusterRole.

### Token và credential có sẵn trong container

Credential có thể xuất hiện ở:

- Environment variables.
- Secret volume hoặc projected volume.
- File cấu hình ứng dụng.
- Image layer hoặc build artifact bị đóng gói nhầm.
- Sidecar hoặc shared volume.
- Workload identity agent hoặc socket.
- Credential cache của SDK.

Khi process bị chiếm quyền, hãy coi mọi credential mà process có thể đọc hoặc sử dụng là có khả năng bị lộ. Tắt automount token cho Pod không cần gọi Kubernetes API:

Các container trong cùng Pod chia sẻ network namespace và địa chỉ IP của Pod. Chúng chỉ chia sẻ filesystem hoặc volume khi được mount chung, nhưng một container bị chiếm quyền vẫn có thể gọi các port mà container khác trong Pod lắng nghe. Cần kiểm tra cả sidecar, init container và volume mount khi xác định phạm vi.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: public-web
spec:
  automountServiceAccountToken: false
  containers:
    - name: web
      image: registry.example.com/web:3.2.0
~~~

Nếu ứng dụng cần gọi Kubernetes API, tạo ServiceAccount riêng và cấp quyền tối thiểu theo nhiệm vụ. Không dùng chung ServiceAccount quản trị cho nhiều Deployment.

## 4. Đánh giá network reachability và đường đi ngang

Kẻ tấn công thường sử dụng workload bị chiếm quyền để thăm dò các dịch vụ khác. Cần lập danh sách kết nối mà Pod có thể khởi tạo và những nguồn có thể kết nối vào Pod.

### NetworkPolicy

NetworkPolicy có thể giới hạn ingress và egress của Pod nếu network plugin hỗ trợ thực thi. Một policy default-deny cho cả hai hướng là điểm bắt đầu tốt, sau đó chỉ mở các luồng cần thiết.

Ví dụ policy chặn ingress và egress mặc định trong một namespace:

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

Policy này cũng chặn DNS egress nếu không có rule cho phép DNS. Cần thêm policy cho DNS, ingress controller, database và các dependency được phê duyệt. Không áp dụng default-deny trong production mà chưa xác định luồng hợp lệ, nếu không có thể gây gián đoạn ứng dụng.

Ví dụ cho phép Pod có label `app: orders-api` truy cập DNS và database có label tương ứng trong cùng cluster:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-egress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
~~~

Selector và label trong ví dụ cần được điều chỉnh theo cluster thực tế. NetworkPolicy chuẩn không cung cấp mọi tính năng lọc FQDN hoặc kiểm soát egress Internet; những nhu cầu đó có thể cần CNI policy nâng cao, egress gateway hoặc firewall ở tầng hạ tầng.

### Các đích cần xem xét khi điều tra

- Kubernetes API server.
- DNS và service discovery.
- Database, cache, queue và object storage.
- Metadata endpoint của cloud provider.
- Registry, CI/CD runner và artifact store.
- Identity provider, secret manager và hệ thống cấp chứng chỉ.
- Dịch vụ nội bộ khác trong cùng cluster hoặc mạng peering.
- Internet và các địa chỉ egress được cho phép.

Không giả định Pod chỉ kết nối được tới Service trong namespace của nó. Cluster networking thường cho phép Pod liên lạc qua nhiều namespace trừ khi policy hoặc CNI chặn.

### NetworkPolicy có giới hạn

NetworkPolicy chuẩn không áp dụng đồng nhất cho mọi loại traffic:

- Traffic từ hoặc tới Pod được chọn mới chịu policy theo semantics của CNI.
- Traffic hostNetwork phụ thuộc cách CNI triển khai và có thể không được policy bảo vệ như Pod network thông thường.
- NetworkPolicy không thay thế firewall node, cloud security group hoặc kiểm soát egress gateway.
- NetworkPolicy không kiểm soát quyền ở tầng ứng dụng bên trong database hoặc API.

Khi đánh giá blast radius, hãy kết hợp policy YAML với flow logs hoặc quan sát network thực tế.

## 5. Khi nào workload có thể ảnh hưởng đến node?

Pod thường chia sẻ kernel với node. Một lỗ hổng kernel hoặc container runtime có thể cho phép escape khỏi container. Ngoài ra, cấu hình Pod có thể cấp đường truy cập trực tiếp đến host.

### Các cấu hình làm tăng rủi ro host access

| Cấu hình | Tác động có thể có |
|---|---|
| `privileged: true` | Bỏ nhiều lớp hạn chế của container, tăng quyền truy cập device/kernel |
| `hostPath` tới `/`, `/etc`, `/var/lib/kubelet` | Đọc hoặc ghi dữ liệu host tùy quyền mount |
| Mount `/var/run/containerd/containerd.sock` hoặc Docker socket | Có thể điều khiển runtime và container trên node |
| `hostPID: true` | Quan sát process namespace của host; kết hợp quyền khác có thể tăng khả năng tác động process |
| `hostNetwork: true` | Dùng network namespace của host, mở rộng khả năng quan sát và gửi traffic |
| `hostIPC: true` | Chia sẻ IPC namespace với host |
| Capability `SYS_ADMIN` | Quyền rộng, có thể hỗ trợ thao tác mount hoặc namespace nguy hiểm |
| Capability `SYS_PTRACE` | Có thể truy cập process khác nếu các điều kiện OS cho phép |
| Device mount | Truy cập thiết bị host có thể tạo đường thoát khỏi sandbox |

Một cấu hình đơn lẻ không phải lúc nào cũng tạo ra host compromise. Cần xem user ID, capability, seccomp, AppArmor/SELinux, mount mode, runtime và kernel version. Tuy nhiên, các cấu hình trên cần được coi là tín hiệu rủi ro cao và yêu cầu lý do vận hành rõ ràng.

### Dữ liệu trên node

Nếu attacker có quyền root trên node, hãy đánh giá:

- Tất cả Pod và container từng chạy trên node.
- Volume được mount vào Pod và dữ liệu local ephemeral.
- Secret volume mà kubelet đã materialize cho Pod.
- Container logs, writable layers và runtime metadata.
- Kubelet client credentials và node identity.
- Credential cloud gắn với node role/instance profile.
- Socket runtime, kubelet và các agent quản trị.

Node compromise không tự động chứng minh mọi node trong cluster đã bị chiếm quyền. Tuy nhiên, node có thể có credential hoặc network path cho phép mở rộng sang control plane, registry, cloud API hoặc hệ thống quản trị. Cần xác minh từng đường đi.

### Phân biệt ServiceAccount và node identity

ServiceAccount là danh tính của workload khi gọi Kubernetes API. Node identity là danh tính kubelet/node khi tương tác với control plane. Cloud workload identity hoặc instance role lại là danh tính cho cloud API. Chúng có thể có quyền khác nhau và phải được kiểm tra riêng.

Kubernetes Node authorizer giới hạn những object mà kubelet được phép truy cập theo quan hệ node-Pod, còn NodeRestriction admission plugin giới hạn một số thay đổi mà kubelet có thể thực hiện trên object Node và Pod. Các cơ chế này giảm quyền của kubelet nhưng không thay thế bảo vệ node OS khỏi root compromise.

## 6. Đánh giá quyền truy cập dữ liệu và dịch vụ dùng chung

Blast radius không chỉ là tài nguyên Kubernetes. Một Pod có thể có quyền truy cập tới các hệ thống có giá trị nghiệp vụ cao hơn cluster.

| Tài nguyên | Credential hoặc đường truy cập cần kiểm tra | Phạm vi cần xác định |
|---|---|---|
| Database | Username/password, client certificate, IAM auth | Schema, table, row, read/write, DDL |
| Object storage | Access key, workload identity, signed URL | Bucket, prefix, read/write/delete, versioning |
| Message broker | SASL credential, client certificate, token | Topic, consumer group, publish/consume/admin |
| Cache | Password, ACL user, network access | Keyspace, command, flush/admin |
| Secret manager | Workload identity, API token | Secret path, namespace/project, read/write |
| Container registry | Pull/push credential | Repository, tag, artifact deletion |
| CI/CD | Runner token, deploy credential | Repository, environment, cluster deployment |
| Cloud API | IAM role, federated identity | Project/account, resource, privilege escalation |

### Đánh giá database

Một credential dùng chung cho nhiều ứng dụng làm tăng blast radius. Nếu Pod orders bị chiếm quyền và dùng credential có quyền đọc toàn bộ database, attacker có thể truy cập dữ liệu của các service khác.

Nên:

- Tạo database identity riêng theo service và môi trường.
- Cấp quyền trên schema/table cần thiết.
- Tách quyền runtime khỏi quyền migration/DDL.
- Ưu tiên credential ngắn hạn hoặc workload identity nếu database hỗ trợ.
- Theo dõi truy vấn bất thường và audit log.
- Xoay credential sau khi có bằng chứng hoặc nghi ngờ bị lộ.

### Đánh giá object storage và volume

Kiểm tra Pod có thể đọc PVC nào, volume có được nhiều workload mount không, access mode có phù hợp không và object storage policy có giới hạn prefix không. Access mode như ReadWriteOnce không phải cơ chế authorization theo người dùng; nó mô tả cách volume được attach/mount theo semantics của storage driver.

Với dữ liệu quan trọng, kiểm tra backup, snapshot, versioning, encryption key và quyền xóa snapshot. Một attacker có quyền xóa cả dữ liệu và backup có thể làm tăng thiệt hại từ mất dữ liệu sang không thể phục hồi.

### Credential reuse

Nếu cùng một password hoặc token được dùng ở nhiều môi trường, việc lộ một workload có thể mở rộng sang staging, production hoặc hệ thống ngoài. Điều tra cần tìm mọi nơi credential đó được cấp, mount hoặc cache. Không chỉ xoay Secret trong namespace hiện tại nếu credential gốc còn được dùng ở nơi khác.

## 7. Đánh giá khả năng mở rộng từ workload lên cluster

Một số quyền Kubernetes có thể cho phép attacker tạo thêm workload hoặc thay đổi cấu hình để mở rộng ảnh hưởng.

Ví dụ, quyền tạo Pod trong một namespace có thể cho phép attacker:

- Tạo Pod dùng ServiceAccount có quyền rộng nếu được phép chỉ định.
- Tham chiếu Secret trong Pod spec để kubelet mount vào container. Người có quyền tạo Pod trong namespace có thể gián tiếp đọc Secret mà họ không có quyền `get` trực tiếp qua API, nếu biết tên Secret và admission policy không chặn cách sử dụng đó.
- Dùng PVC hoặc ConfigMap trong namespace theo quyền cho phép.
- Yêu cầu hostPath hoặc privileged nếu Pod Security Admission/admission policy không chặn.
- Tạo workload có network path khác với workload ban đầu.

Khả năng thực tế phụ thuộc RBAC, admission, Pod Security Standards, quota, policy engine và quyền truy cập tài nguyên. Quyền `create pods` không tự động cho phép mọi cấu hình Pod; admission và policy có thể từ chối. Vì vậy, cần kiểm soát quyền tạo workload cùng với quyền đọc Secret, và dùng admission policy để giới hạn Secret/ServiceAccount/volume mà workload được phép tham chiếu.

### Kiểm tra RBAC và tài nguyên có thể bị sửa

~~~bash
kubectl get rolebindings -A -o wide
kubectl get clusterrolebindings -o wide
kubectl get roles -A
kubectl get clusterroles
kubectl get serviceaccounts -A
kubectl get pods -A -o wide
kubectl get deployments,statefulsets,daemonsets -A
kubectl get jobs,cronjobs -A
~~~

Tập trung tìm:

- Role hoặc ClusterRole có wildcard `*`.
- Binding gắn cho `system:authenticated`, group rộng hoặc ServiceAccount dùng chung.
- ServiceAccount được bind vào `cluster-admin`.
- Quyền tạo/sửa workload, RBAC, admission webhook hoặc extension API.
- Pod có privileged, hostPath, host namespace hoặc runtime socket.
- DaemonSet chạy trên mọi node và có quyền host cao.

Không xóa tài nguyên đáng ngờ trước khi thu thập thông tin cần thiết. Một DaemonSet độc hại có thể tạo Pod trên nhiều node; xóa nó có thể chặn hoạt động tiếp diễn nhưng cũng làm mất một phần bằng chứng. Hãy phối hợp containment với thu thập evidence.

### Control plane và admission

Nếu attacker có quyền sửa MutatingWebhookConfiguration, ValidatingWebhookConfiguration, CRD hoặc controller, họ có thể thay đổi cách tài nguyên được tạo hoặc được xử lý. Nếu API server hoặc etcd bị xâm phạm, blast radius có thể bao trùm toàn cluster.

Kiểm tra:

- Audit log của API server.
- Thay đổi RBAC và binding bất thường.
- Admission webhook endpoint, image và certificate.
- CRD/controller mới hoặc thay đổi ngoài kế hoạch.
- Tài khoản quản trị, kubeconfig, CI/CD deploy identity.
- Secret encryption-at-rest và quyền truy cập etcd/backup.

Với managed Kubernetes, nhà cung cấp quản lý một phần control plane, nhưng customer vẫn cần bảo vệ API access, IAM, node, workload, audit và cấu hình cluster.

## 8. Phân loại mức độ nghiêm trọng theo bằng chứng

Không phải mọi cảnh báo đều đồng nghĩa cluster đã bị chiếm quyền. Có thể phân loại mức độ theo khả năng truy cập và bằng chứng:

| Mức | Dấu hiệu | Phạm vi giả định ban đầu |
|---|---|---|
| 1 - Workload limited | Process trong container bất thường; không có quyền host, identity hoặc network rộng được xác nhận | Container, dữ liệu mount và credential mà process đọc được |
| 2 - Namespace exposure | ServiceAccount hoặc network path cho phép truy cập nhiều tài nguyên trong namespace | Workload, Secret, data và service trong phạm vi quyền |
| 3 - Cross-namespace / cloud exposure | Credential hoặc RBAC mở sang namespace khác, cloud API hoặc dịch vụ ngoài | Các tài nguyên có thể truy cập bằng identity/credential đó |
| 4 - Node compromise | Có bằng chứng host root, runtime socket abuse hoặc node credential bị chiếm | Pod trên node, node data, node identity và đường đi tiếp có liên quan |
| 5 - Cluster/control-plane compromise | Có quyền quản trị cluster, API server/etcd hoặc persistence qua controller/admission | Có thể ảnh hưởng toàn cluster; cần xác minh từng cluster/credential liên kết |

Đây là khung phân loại ban đầu, không phải kết luận tự động. Mức độ cuối cùng cần dựa trên log, quyền thực tế, thời điểm, tài nguyên bị truy cập và khả năng attacker duy trì persistence.

## 9. Bảo toàn bằng chứng trước khi thay đổi hiện trường

Khi nghi ngờ xâm nhập, các hành động xóa Pod, restart node hoặc rotate credential ngay lập tức có thể làm mất bằng chứng. Ngược lại, trì hoãn containment quá lâu có thể để attacker tiếp tục hoạt động. Cần phối hợp giữa đội incident response, platform và chủ dịch vụ để chọn thứ tự.

### Bằng chứng cần thu thập

- Pod YAML, owner reference, labels, annotations và image digest.
- Container status, restart count, exit code, start/finish time.
- Logs hiện tại và previous logs nếu còn.
- Kubernetes Events và audit logs.
- Node name, node conditions, kubelet/runtime logs.
- Network flow logs, DNS logs, firewall/egress logs.
- Cloud audit logs và identity activity.
- Database, broker, object storage và secret manager audit logs.
- Image provenance, registry pull/push history và CI/CD deployment history.
- Hash của file hoặc artifact đáng ngờ nếu có thể thu thập an toàn.

Ví dụ thu thập trạng thái Kubernetes:

~~~bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --all-containers
kubectl logs <pod-name> -n <namespace> --all-containers --previous
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
kubectl get node <node-name> -o yaml
~~~

`--previous` chỉ trả log của container instance trước nếu log đó còn được runtime lưu. Audit log, runtime log và flow log thường cần lấy từ hệ thống logging/monitoring ngoài cluster.

### Chain of custody

Ghi nhận ai thu thập, thời điểm, nguồn, lệnh hoặc công cụ sử dụng, hash của bản export và nơi lưu evidence. Bảo vệ bản gốc khỏi chỉnh sửa; làm phân tích trên bản sao. Không đưa token, password hoặc payload nhạy cảm vào ticket/chat công khai.

### Cân bằng giữa evidence và containment

Nếu attacker đang exfiltrate dữ liệu hoặc phá hoại, cần chặn đường truy cập ngay cả khi việc đó làm mất một phần dữ liệu volatile. Ghi lại quyết định, thời điểm và tác động. Nếu có năng lực forensic, snapshot volume/node hoặc capture memory/network theo quy trình của tổ chức trước khi terminate.

## 10. Cô lập workload bị xâm phạm

Containment nhằm ngăn attacker tiếp tục truy cập dữ liệu hoặc di chuyển ngang. Cách thực hiện phụ thuộc mức độ chắc chắn, khả năng chịu downtime và loại workload.

### Các hành động có thể áp dụng

1. Chặn traffic ingress tới workload bằng gateway, load balancer hoặc policy.
2. Chặn egress tới dependency và Internet bằng NetworkPolicy/CNI/firewall.
3. Tạm dừng consumer hoặc worker nhận công việc mới.
4. Gỡ endpoint khỏi Service bằng cách chuyển readiness/selector theo quy trình kiểm soát.
5. Cô lập credential hoặc identity đã lộ.
6. Thu thập evidence cần thiết rồi snapshot/terminate Pod theo kế hoạch.

NetworkPolicy có thể được dùng để quarantine Pod bằng label hoặc selector, nhưng phải xác minh policy được CNI thực thi và không vô tình chặn đường quản trị cần thiết. Trong sự cố nghiêm trọng, firewall hoặc security group ở tầng hạ tầng có thể là lớp containment bổ sung.

### Không chỉ xóa Pod

Xóa Pod thường khiến controller tạo Pod thay thế từ template hiện tại. Nếu image hoặc cấu hình bị xâm phạm nằm trong Deployment, Pod mới có thể bị xâm phạm tiếp. Trước khi cho workload chạy lại, cần xác định nguồn gốc compromise và cập nhật image/configuration.

Nếu cần giữ evidence, không xóa Pod trước khi export trạng thái và logs. Nếu cần dừng attacker ngay, có thể phải terminate nhanh; hãy ghi nhận rằng evidence volatile có thể mất.

### Cordon và drain node

`kubectl cordon` đánh dấu node không schedulable cho Pod mới. Nó không dừng Pod đang chạy, không cô lập network và không loại bỏ attacker đã có quyền trên node.

`kubectl drain` evict Pod theo cơ chế phù hợp, nhưng có thể làm mất evidence volatile hoặc kích hoạt controller tạo Pod mới ở node khác. Không dùng drain như một lệnh containment duy nhất cho node bị nghi compromise.

Nếu node bị xâm phạm:

- Thu thập metadata và evidence theo quy trình.
- Cô lập node ở tầng network/cloud nếu có nguy cơ attacker tiếp tục điều khiển.
- Cordon để tránh scheduling mới.
- Quyết định drain/terminate sau khi cân nhắc evidence, workload state và khả năng phục hồi.
- Thường ưu tiên rebuild node từ image đáng tin cậy thay vì cố “làm sạch” một node đã mất tính toàn vẹn.

## 11. Thu hồi credential và danh tính

Nếu attacker có thể đọc credential, hãy coi credential đó có khả năng bị sao chép ra ngoài cluster.

### Kubernetes ServiceAccount token

- Xác định ServiceAccount và mọi workload dùng chung.
- Kiểm tra token có phải projected, bound và có thời hạn hay không.
- Cân nhắc thay ServiceAccount hoặc thu hồi danh tính theo cơ chế cluster hỗ trợ.
- Gỡ RoleBinding/ClusterRoleBinding không cần thiết.
- Xác minh token cũ không còn được chấp nhận hoặc đã hết hạn theo chính sách.

Xóa Pod không bảo đảm token đã bị lộ lập tức vô hiệu hóa trong mọi hệ thống. Với token projected có thời hạn, thời điểm hết hạn và việc kiểm tra trạng thái ServiceAccount liên quan đến cách API server xác thực. Nếu token hoặc credential đã được đổi thành credential ngoài Kubernetes, cần xử lý ở hệ thống cấp phát tương ứng.

### Secret và credential ngoài cluster

- Xoay database password, API key, signing key và broker credential.
- Thu hồi certificate hoặc token có thể thu hồi.
- Xóa/reissue cloud access key và session theo cơ chế IAM.
- Thu hồi deploy token, registry push credential và CI/CD secret nếu có khả năng bị truy cập.
- Kiểm tra nơi credential được dùng lại, gồm staging, production và hệ thống đối tác.
- Xác minh workload mới nhận credential mới và credential cũ không còn hoạt động.

Xoay credential cần có thứ tự để tránh làm gián đoạn dịch vụ ngoài dự kiến. Với secret được mount vào Pod hoặc environment, cập nhật Secret không nhất thiết làm process đang chạy tự nạp giá trị mới; có thể cần rollout workload sau khi credential mới đã sẵn sàng.

## 12. Xử lý node bị xâm phạm

Node compromise nghiêm trọng hơn một container compromise vì attacker có thể tác động đến các Pod cùng node, kubelet, runtime và dữ liệu local.

### Phạm vi điều tra node

- Pod hiện tại và Pod vừa bị xóa trên node.
- Volume mount, hostPath và local persistent volume.
- Kubelet client certificate/configuration.
- Container runtime socket, image cache và writable layers.
- Node IAM role hoặc instance profile.
- SSH/management access và agent quản trị.
- Kernel, runtime, package và boot image version.
- Node label/taint và việc workload có bị chuyển đến node khác không.

### Cô lập và thay thế node

Một quy trình thường dùng:

1. Đánh dấu node cần điều tra và ghi lại trạng thái.
2. Thu thập logs, process/network evidence và snapshot theo quy trình.
3. Cô lập node khỏi mạng nhạy cảm hoặc tắt quyền truy cập quản trị của attacker.
4. Cordon node để ngăn scheduling mới.
5. Xác định Pod nào có thể bị ảnh hưởng và credential nào đã được materialize.
6. Drain hoặc terminate workload theo kế hoạch phục hồi.
7. Hủy node cũ và tạo node mới từ image đã xác minh, đã vá.
8. Kiểm tra node mới, runtime, kubelet identity và policy trước khi cho nhận workload.

Không nên tin rằng chỉ reboot node sẽ xóa được persistence. Attacker có thể sửa systemd unit, kubelet config, binary, startup script, image cache hoặc agent. Rebuild từ nguồn đáng tin cậy giúp khôi phục tính toàn vẹn tốt hơn.

### Local storage và PersistentVolume

Local PV gắn với node cụ thể và có thể không truy cập được khi node bị hủy. Với dữ liệu quan trọng, cần đánh giá khả năng snapshot/backup và quy trình phục hồi. PVC dùng storage backend ngoài node có thể vẫn tồn tại, nhưng credential hoặc dữ liệu trên volume vẫn cần được kiểm tra.

## 13. Khôi phục workload và cluster

Sau containment, không đưa workload trở lại chỉ vì Pod mới ở trạng thái Ready. Cần xác minh nguồn gốc image, cấu hình, danh tính và dữ liệu.

### Quy trình phục hồi

1. Xác định root cause và đường xâm nhập đã bị chặn.
2. Build hoặc lấy image từ pipeline/registry đáng tin cậy; xác minh digest và chữ ký nếu có.
3. Loại bỏ command, init container, sidecar, volume mount hoặc admission change đáng ngờ.
4. Cấp lại ServiceAccount và credential với quyền tối thiểu.
5. Khôi phục dữ liệu từ backup sạch nếu integrity bị ảnh hưởng.
6. Triển khai workload mới trong môi trường đã được xác minh.
7. Kiểm tra readiness, network policy, audit và metrics.
8. Theo dõi dấu hiệu persistence hoặc truy cập lạ sau phục hồi.

### Kiểm tra persistence

Tìm các tài nguyên hoặc thay đổi có thể duy trì quyền truy cập:

- Deployment, StatefulSet, DaemonSet, Job và CronJob lạ.
- Pod mới có image, command hoặc service account bất thường.
- Role, ClusterRole, RoleBinding và ClusterRoleBinding mới.
- ServiceAccount hoặc Secret mới.
- Mutating/Validating admission webhook không được phê duyệt.
- CRD/controller/operator mới.
- Node label, taint, authorized key hoặc startup script bị thay đổi.
- CI/CD token, registry credential hoặc cloud IAM policy bị sửa.

Không chỉ kiểm tra namespace ban đầu. Nếu identity bị xâm phạm có quyền cluster-wide, cần rà soát toàn cluster và các hệ thống liên kết.

### Xác minh tính toàn vẹn dữ liệu

Với database, object storage và queue:

- So sánh checksum, version và số lượng record với nguồn đáng tin cậy.
- Kiểm tra audit log cho thao tác delete/update bất thường.
- Đối soát giao dịch nghiệp vụ.
- Kiểm tra backup có được tạo trước thời điểm compromise và chưa bị attacker sửa/xóa.
- Kiểm tra encryption key và quyền truy cập backup.

## 14. Phòng ngừa: giảm quyền và giới hạn blast radius

Không có một policy đơn lẻ bảo vệ mọi lớp. Cần kết hợp identity, Pod security, network, node isolation, image trust và observability.

### Least privilege cho workload identity

- Mỗi ứng dụng dùng ServiceAccount riêng.
- Tắt `automountServiceAccountToken` khi không cần Kubernetes API.
- Cấp Role/RoleBinding ở namespace cần thiết thay vì ClusterRoleBinding rộng.
- Tránh wildcard resource và verb.
- Không cho workload runtime sửa RBAC, admission hoặc workload khác nếu không có lý do.
- Tách quyền deploy/migration khỏi quyền xử lý request.
- Dùng cloud workload identity với IAM scope nhỏ và credential ngắn hạn.

### Pod Security Standards và securityContext

Áp dụng Pod Security Admission theo mức phù hợp, ưu tiên `restricted` cho workload thông thường. Một cấu hình container tham khảo:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop:
      - ALL
  seccompProfile:
    type: RuntimeDefault
~~~

Các ứng dụng cần ghi file có thể mount `emptyDir` vào đúng thư mục tạm thay vì mở writable root filesystem. Nếu cần capability cụ thể, chỉ thêm capability đó và ghi rõ lý do.

Không cấp privileged, hostPath, hostPID, hostIPC hoặc hostNetwork cho workload thông thường. Dùng admission policy để chặn cấu hình nguy hiểm và kiểm tra ngoại lệ có owner, thời hạn và phạm vi.

### Network segmentation

- Default-deny ingress/egress theo namespace hoặc nhóm workload.
- Chỉ cho phép kết nối tới dependency cần thiết.
- Dùng egress gateway/firewall để kiểm soát Internet và metadata endpoint.
- Tách traffic quản trị khỏi traffic ứng dụng.
- Dùng TLS/mTLS khi cần xác thực service-to-service.
- Theo dõi flow logs và DNS query bất thường.

### Node isolation

- Dùng node pool riêng cho workload nhạy cảm hoặc tenant có mức tin cậy khác nhau.
- Dùng taint/toleration và affinity để kiểm soát placement.
- Không cho workload không tin cậy chạy trên node control-plane hoặc node có credential quản trị.
- Giữ kernel, kubelet và container runtime được vá.
- Bật disk encryption và bảo vệ quyền truy cập node.
- Giới hạn quyền cloud instance role của node.

Taint và node affinity giúp điều khiển scheduling; chúng không thay thế kiểm soát network hoặc ngăn attacker có root trên node.

### Secrets và dữ liệu

- Bật encryption at rest cho Kubernetes Secrets và etcd theo cấu hình cluster.
- Hạn chế quyền đọc Secret; không cấp `list/watch secrets` nếu không cần.
- Dùng external secret manager hoặc short-lived credential khi phù hợp.
- Không bake secret vào image hoặc source repository.
- Tách credential theo service, môi trường và nhiệm vụ.
- Bảo vệ backup, snapshot và encryption key khỏi cùng một identity với workload runtime.

### Image và runtime

- Chỉ cho phép registry/repository được phê duyệt.
- Pin image theo digest; xác minh signature/provenance theo policy.
- Quét lỗ hổng và cập nhật base image.
- Bật runtime detection cho process, file và network behavior bất thường.
- Giới hạn quyền truy cập container runtime socket.
- Ghi audit log và tập trung log ra hệ thống mà node/workload không thể sửa.

## 15. Runbook chẩn đoán khi nghi workload hoặc node bị xâm phạm

### Bước A: Xác định đối tượng và thời điểm

~~~bash
kubectl get pods -A -o wide
kubectl get nodes -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl describe pod <pod-name> -n <namespace>
~~~

Ghi lại Pod UID, node, image, ServiceAccount, owner, IP, thời điểm bắt đầu và dấu hiệu bất thường. So sánh với deployment history và thay đổi gần nhất.

### Bước B: Xác định identity và quyền

~~~bash
kubectl get pod <pod-name> -n <namespace> -o jsonpath='{.spec.serviceAccountName}'
kubectl get serviceaccount <service-account> -n <namespace> -o yaml
kubectl get rolebindings -n <namespace> -o yaml
kubectl get clusterrolebindings -o yaml
kubectl auth can-i --list --as=system:serviceaccount:<namespace>:<service-account> -n <namespace>
~~~

Tìm Secret/volume mount, cloud identity annotation, token mount, runtime socket và hostPath. Xác định credential có thể đọc được và nơi credential đó được dùng.

### Bước C: Xác định network path

~~~bash
kubectl get networkpolicies -A
kubectl get services,endpointslices -A
kubectl get pods -A -o wide
~~~

Kết hợp CNI flow logs, DNS logs, cloud firewall và service mesh telemetry để xác định kết nối thực tế. YAML policy chỉ mô tả ý định; flow log giúp xác nhận traffic đã xảy ra.

### Bước D: Đánh giá node exposure

~~~bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl get node <node-name> -o yaml
kubectl describe node <node-name>
~~~

Kiểm tra privileged, capabilities, host namespace, hostPath, device, runtime socket, node role và các Pod khác cùng node. Nếu có dấu hiệu host compromise, mở rộng điều tra sang mọi workload đã chạy trên node trong khoảng thời gian liên quan.

### Bước E: Containment và recovery

Thực hiện theo kế hoạch incident response: preserve evidence nếu có thể, chặn đường truy cập, thu hồi credential, cô lập node nếu cần, rebuild từ nguồn sạch, triển khai lại workload và theo dõi persistence. Ghi rõ ai phê duyệt từng hành động có thể làm mất evidence hoặc gây downtime.

## 16. Tình huống minh họa: Pod API bị chiếm quyền

Giả sử Pod `orders-api` trong namespace `shop` bị khai thác qua lỗ hổng ứng dụng.

Thông tin điều tra ban đầu:

- Pod chạy với ServiceAccount `orders-api`.
- ServiceAccount có quyền `get` ConfigMap trong namespace `shop`, không có quyền đọc Secret qua Kubernetes API.
- Pod mount Secret chứa database credential.
- NetworkPolicy cho phép egress tới database `data/orders-db:5432`, DNS và payment provider.
- Container chạy non-root, không privileged, không hostPath và không mount runtime socket.
- Pod dùng cloud workload identity chỉ có quyền ghi object vào prefix `orders/`.

Phân tích:

1. Attacker có thể đọc database credential từ mount nếu process có quyền file tương ứng.
2. Attacker có thể kết nối tới database qua network policy; cần kiểm tra quyền database để xác định schema/table và read/write.
3. Attacker có thể gọi payment provider bằng credential mà ứng dụng dùng; cần xác định quyền giao dịch và idempotency.
4. Attacker có thể ghi object vào prefix `orders/`, nhưng không mặc nhiên đọc hoặc xóa bucket khác.
5. RBAC của ServiceAccount không cho phép đọc Secret hoặc sửa Deployment qua Kubernetes API.
6. Cấu hình Pod không cho thấy đường host access rõ ràng; vẫn cần kiểm tra runtime/kernel và dấu hiệu escape nếu có evidence.

Containment:

- Chặn traffic tới Pod và dừng xử lý request mới.
- Thu thập Pod spec, logs, flow logs và audit log.
- Xoay database/payment credential và cloud identity theo phạm vi sử dụng.
- Kiểm tra database audit, payment activity và object storage access.
- Thay image từ pipeline sạch, triển khai Pod mới với credential mới.
- Theo dõi truy cập bất thường sau phục hồi.

Kết luận blast radius ban đầu tập trung vào database, payment provider và object prefix được cấp quyền. Không có bằng chứng để kết luận toàn cluster bị xâm phạm. Nếu xuất hiện bằng chứng đọc token khác, truy cập node hoặc tạo RBAC, phải mở rộng phạm vi điều tra.

## 17. Tự kiểm tra

1. Blast radius khác namespace của Pod bị xâm phạm như thế nào?
2. Vì sao cần kiểm tra ServiceAccount token, RBAC và cloud workload identity như các danh tính riêng?
3. Một Pod có quyền `create pods` có thể tạo thêm rủi ro gì? Admission policy ảnh hưởng ra sao?
4. Vì sao `kubectl cordon` không đủ để cô lập node đã bị xâm phạm?
5. Những cấu hình Pod nào có thể mở đường từ container tới host?
6. NetworkPolicy default-deny có thể vô tình chặn DNS hoặc traffic cần thiết nào?
7. Khi nào nên thu thập evidence trước khi xóa Pod? Khi nào cần containment ngay?
8. Vì sao node compromise yêu cầu đánh giá tất cả Pod từng chạy trên node?
9. Nếu database credential bị lộ, cần xác định những phạm vi nào trước khi kết luận mức độ ảnh hưởng?
10. Vì sao rebuild node từ image đáng tin cậy thường an toàn hơn chỉ reboot node?

Xác định blast radius là quá trình lần theo quyền, credential, network path, dữ liệu và hạ tầng mà workload hoặc node có thể chạm tới. Khi điều tra có bằng chứng, containment có kiểm soát, thu hồi credential, rebuild thành phần mất tính toàn vẹn và kiểm thử các ranh giới bảo mật, cluster có thể phục hồi mà không bỏ sót đường xâm nhập hoặc đánh giá thấp phạm vi ảnh hưởng.

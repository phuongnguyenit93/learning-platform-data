# Bảo vệ endpoint API, kết nối etcd và tài khoản quản trị

## 1. Vì sao phải bảo vệ đồng thời ba lớp?

Control plane của Kubernetes điều phối **trạng thái mong muốn** của cluster. Nếu endpoint API server bị truy cập trái phép, kênh API server–etcd bị gián đoạn hoặc tài khoản quản trị bị lạm dụng, hậu quả không chỉ là mất khả năng chạy lệnh `kubectl`: một bên có quyền cao có thể sửa workload, đọc Secret, thay chính sách mạng, tạo tài khoản mới hoặc làm mất tính nhất quán của dữ liệu điều phối.

Ba lớp liên quan trực tiếp:

1. **Endpoint API server** là cửa vào cho người vận hành, controller, kubelet và các thành phần tích hợp. Cần kiểm soát đường mạng, TLS, authentication, authorization và audit.
2. **etcd** lưu trạng thái cluster phía sau API server. Cần bảo vệ TLS hai chiều, mạng nội bộ, tính sẵn sàng quorum, đĩa, chứng chỉ và bản sao lưu.
3. **Tài khoản quản trị** là nguồn quyền thao tác. Cần danh tính riêng, phân quyền tối thiểu, xác thực mạnh, vòng đời credential, theo dõi truy cập và phương án khẩn cấp.

**Mục tiêu bài học:** kiểm tra đường đi của yêu cầu quản trị, xác định điểm cần bảo vệ, thực hành các lệnh chẩn đoán an toàn và lập quy trình xử lý khi API server, etcd hoặc credential quản trị có vấn đề.

**Bối cảnh minh họa:** Kubernetes với API server HTTPS và có thể dùng kubeadm/static Pod để quản lý control plane. Các cluster do nhà cung cấp quản lý (managed Kubernetes) có thể ẩn etcd, cấu hình API server và quyền truy cập máy control plane; khi đó thao tác qua control plane provider, IAM, audit và giao diện vận hành chính thức thay vì sửa tệp trên máy.

## 2. Kiến trúc đường truy cập và ranh giới tin cậy

~~~mermaid
flowchart LR
    U["Quản trị viên / CI-CD"] -->|"TLS, authentication"| LB["DNS / VIP / Load Balancer"]
    N["Kubelet / controller / scheduler"] -->|"TLS, danh tính riêng"| LB
    LB -->|"HTTPS API, thường 6443"| API["kube-apiserver"]
    API -->|"Authorization, Admission, Audit"| R["Thao tác lên trạng thái cluster"]
    API -->|"mTLS client, thường 2379"| ETCD["etcd cluster"]
    ETCD <-->|"mTLS peer, thường 2380"| PEERS["Các thành viên etcd"]
~~~

Trong thực tế, controller-manager/scheduler có thể kết nối qua địa chỉ API nội bộ thay vì đi đúng tuyến VIP như client bên ngoài. Sơ đồ mô tả các vai trò logic, không khẳng định mọi kết nối đều đi qua một load balancer.

| Kết nối | Cổng thường gặp | Cần bảo vệ điều gì? |
| --- | --- | --- |
| Client/kubelet/controller → kube-apiserver | TCP **6443** (phổ biến, có thể tùy chỉnh) | Reachability có kiểm soát, chứng chỉ server, authentication, authorization, rate/flow control, audit. |
| kube-apiserver → etcd client API | TCP **2379** (phổ biến) | mTLS, chỉ cho phép thành phần cần thiết, tên/địa chỉ endpoint hợp lệ, quorum và latency. |
| etcd member ↔ etcd member | TCP **2380** (phổ biến) | mTLS peer, membership đúng, kết nối ổn định, mạng đáng tin cậy. |
| API server → kubelet | TCP **10250** (phổ biến) | Mạng và xác thực/ủy quyền của kubelet; liên quan `kubectl logs`/`exec` tùy đường đi cụ thể. |

Cổng trong bảng là **thông lệ, không phải mặc định bất biến**. Hãy đối chiếu cấu hình khởi chạy thực tế, tài liệu distribution và firewall của môi trường.

**Nguyên tắc ranh giới tin cậy:** người dùng và automation chỉ nên chạm đến API endpoint theo nhu cầu. Kết nối trực tiếp tới etcd phải giới hạn cho thành phần quản trị etcd và API server được cho phép. **Không mở cổng etcd 2379/2380 ra Internet** hoặc cho toàn bộ mạng người dùng chỉ để tiện chẩn đoán.

## 3. Bảo vệ endpoint Kubernetes API server

### 3.1. Giới hạn bề mặt mạng và bảo đảm khả dụng

Một API endpoint có thể là địa chỉ riêng trong VPC, endpoint công khai có danh sách CIDR được phép truy cập, hoặc endpoint đi qua cơ chế truy cập riêng như VPN/bastion. Lựa chọn phụ thuộc node, runner CI/CD, hệ thống giám sát và vị trí người vận hành.

Những kiểm soát cần xem xét:

- **Chỉ cho phép nguồn truy cập hợp lệ:** bảo vệ bằng firewall/security group/ACL/endpoint access policy. Liệt kê đầy đủ đường truy cập của kubelet, control-plane components, operator, CI/CD và integration trước khi siết mạng.
- **Bảo toàn TLS end-to-end:** endpoint server có chứng chỉ hợp lệ, CA đáng tin cậy và SAN khớp với DNS/VIP mà client dùng. Không bật `insecure-skip-tls-verify` để “chữa nhanh” lỗi chứng chỉ.
- **HA endpoint đúng cách:** nhiều API server sau VIP/load balancer, health check phù hợp, DNS và certificate SAN nhất quán; kiểm tra dự phòng của đường mạng/LB.
- **Bảo vệ khỏi quá tải:** quan sát lỗi `429 Too Many Requests`, API Priority and Fairness, request latency và số kết nối. Không coi “mở thêm API server” là đủ nếu etcd hoặc hạ tầng nền đang nghẽn.
- **Cô lập môi trường:** tách endpoint và credential của production khỏi môi trường thực hành; đánh dấu rõ context trước khi thao tác.

Đối với Pod `hostNetwork` của kube-apiserver hoặc static Pod trên control-plane node, **NetworkPolicy dành cho Pod thông thường có thể không áp dụng theo cách mong muốn**. Thường cần dùng firewall/ACL ở lớp mạng node hoặc chính sách endpoint của provider; kiểm chứng trên mạng thật.

### 3.2. Kiểm tra context, TLS và tình trạng endpoint

Từ máy quản trị có kubeconfig và quyền hợp lệ:

~~~bash
kubectl config current-context
kubectl config view --minify
kubectl cluster-info
kubectl get --raw='/livez'
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
~~~

- `/livez` cho tín hiệu liveness của API server; **không thay thế** readiness hoặc kiểm tra thao tác API thực.
- `/readyz?verbose` giúp thấy các kiểm tra readiness; có thể chỉ ra vấn đề giao tiếp với etcd hoặc bước khởi tạo. Quyền truy cập health endpoint tùy cấu hình cluster.
- `kubectl config view --minify` giúp xác định endpoint và context đang dùng; **không dùng `--raw` khi cần chia sẻ kết quả** vì có thể tiết lộ credential.
- Nếu kubeconfig trỏ nhầm cluster hoặc context, dừng tại đây để tránh thao tác lên môi trường không chủ đích.

Có thể quan sát chứng chỉ server từ một máy có kết nối được đến endpoint:

~~~bash
openssl s_client -connect api.example.internal:6443 -servername api.example.internal -showcerts </dev/null
~~~

Lệnh trên hiển thị chuỗi certificate và thông tin TLS để chẩn đoán, **không tự bảo đảm việc xác minh CA và tên endpoint thành công**. Dùng `kubectl` với CA đáng tin cậy hoặc công cụ TLS có cấu hình xác minh thích hợp để kết luận kết nối bảo mật hợp lệ. Thay `api.example.internal` bằng endpoint thật; không công khai khóa riêng hay token từ kubeconfig.

### 3.3. Các bước kiểm soát tại API server

Một request đi qua **authentication → authorization → admission** trước khi thay đổi tài nguyên được lưu vào etcd:

| Lớp | Vai trò | Điểm kiểm tra |
| --- | --- | --- |
| Authentication | Xác định danh tính client: X.509, token ServiceAccount, OIDC hoặc cơ chế khác. | Issuer/CA, nhóm người dùng, thời hạn token/cert, revocation/lifecycle, hệ IdP. |
| Authorization | Quyết định danh tính có quyền thực hiện verb trên resource hay không. | RBAC, Node authorization, quyền giả danh `impersonate`, binding quá rộng. |
| Admission | Validate/mutate đối tượng trước khi ghi trạng thái. | Admission controller/webhook, chính sách Pod, timeout/failure policy. |
| Audit | Ghi nhận request, ai thao tác, ở đâu, kết quả và thời gian. | Audit policy, lưu trữ, quyền đọc, retention và cảnh báo. |

Trên cluster dùng kubeadm, kube-apiserver thường chạy như static Pod với manifest tại `/etc/kubernetes/manifests/kube-apiserver.yaml`. Tham số phổ biến có thể gồm `--client-ca-file`, `--authorization-mode`, `--enable-admission-plugins`, `--etcd-servers`, `--etcd-cafile`, `--etcd-certfile` và `--etcd-keyfile`. **Chỉ quan sát và xác minh trong bước chẩn đoán**: sửa manifest static Pod sẽ khiến kubelet tái tạo Pod và có thể làm gián đoạn API server. Đường dẫn/flags ở managed cluster có thể không truy cập được.

## 4. Bảo vệ đường API server–etcd

etcd là kho key-value nhất quán lưu dữ liệu điều phối Kubernetes. Trong mô hình **stacked etcd**, thành viên etcd chạy cùng các máy control plane; trong mô hình **external etcd**, các thành viên chạy trên máy riêng. Ở cả hai mô hình, API server kết nối đến **etcd client endpoint** bằng TLS, thường có **client certificate** để xác thực hai chiều.

### 4.1. Certificate và vai trò kết nối

| Chứng chỉ | Bên sử dụng | Bên xác minh |
| --- | --- | --- |
| **etcd server certificate** | etcd phục vụ kết nối HTTPS client. | API server/etcdctl cần tin cậy CA, kiểm tra tên/SAN phù hợp. |
| **API server etcd client certificate** | kube-apiserver khi kết nối etcd. | etcd xác minh danh tính client nếu bật client certificate authentication. |
| **etcd peer certificate** | Thành viên etcd nói chuyện với peer qua mạng peer. | Thành viên etcd còn lại xác minh mTLS và CA peer. |
| **CA certificate/private CA key** | Hệ thống ký/xác minh certificate. | CA key phải được bảo vệ riêng, không sao chép vào công cụ chẩn đoán hoặc ticket. |

Nếu log báo `x509: certificate has expired`, cần xác định đang lỗi ở **đường API server → etcd**, **etcd peer → peer** hay **client → API server**; không gia hạn ngẫu nhiên tất cả chứng chỉ. Sai SAN khi đổi IP/DNS của endpoint cũng có thể gây lỗi dù certificate chưa hết hạn.

Trong kubeadm, ví dụ đường dẫn thường gặp là `/etc/kubernetes/pki/etcd/` và `/etc/kubernetes/pki/apiserver-etcd-client.crt`; managed cluster có mô hình khác. Chỉ xem metadata công khai của chứng chỉ; không in nội dung private key:

~~~bash
sudo openssl x509 -in /etc/kubernetes/pki/apiserver-etcd-client.crt -noout -subject -issuer -dates
sudo openssl x509 -in /etc/kubernetes/pki/etcd/server.crt -noout -subject -issuer -dates -ext subjectAltName
sudo openssl x509 -in /etc/kubernetes/pki/etcd/peer.crt -noout -subject -issuer -dates -ext subjectAltName
timedatectl status
~~~

Đồng hồ hệ thống lệch có thể khiến certificate bị coi là chưa có hiệu lực hoặc hết hạn. Quản lý xoay vòng certificate của etcd/API server phải tuân theo công cụ và chính sách của bản phân phối; thay đổi CA có thể yêu cầu kế hoạch tin cậy kép và phối hợp nhiều thành phần.

### 4.2. Quorum và điều kiện sẵn sàng

etcd dùng **Raft quorum**: phần lớn voting members phải liên lạc được để xử lý ghi với tính nhất quán mong muốn. Với **3 voting members**, cần ít nhất **2**; với **5**, cần ít nhất **3**. Thêm nhiều thành viên không hợp lý hoặc đặt toàn bộ thành viên chung một failure domain có thể làm giảm khả dụng.

Một API server có thể vẫn lắng nghe TCP 6443 nhưng trả lỗi khi etcd mất quorum, latency tăng, hoặc kết nối TLS lỗi. Cần đọc readiness cùng metric/log của etcd; một lần TCP connect thành công không đủ chứng minh control plane khỏe.

Các chỉ báo đáng quan sát:

- Thành viên có leader/quorum, endpoint health, raft term và thành viên đang online.
- Độ trễ disk fsync/WAL, đĩa còn trống, inode, network latency/packet loss giữa peers.
- Lỗi `context deadline exceeded`, `etcdserver: request timed out`, `leader changed`, `database space exceeded`, TLS handshake.
- Tốc độ request tới API server, độ trễ storage và tỷ lệ lỗi cập nhật tài nguyên.

**Không tự ý xóa member, thay `--initial-cluster`, xóa thư mục dữ liệu hay chạy phục hồi từ snapshot trên cluster đang hoạt động** chỉ vì một endpoint health báo lỗi. Việc thay membership hoặc restore có thể gây mất quorum, mất dữ liệu hay tạo cụm bất nhất.

### 4.3. Kiểm tra etcd bằng các lệnh có kiểm soát

Trong môi trường **kubeadm stacked etcd**, khi có quyền quản trị trên máy control plane, `etcdctl` có thể dùng các tệp chứng chỉ đã cấp:

~~~bash
# Ví dụ trên chính node chạy stacked etcd kubeadm
sudo etcdctl --endpoints=https://127.0.0.1:2379 --cacert=/etc/kubernetes/pki/etcd/ca.crt --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt --key=/etc/kubernetes/pki/etcd/healthcheck-client.key endpoint health

sudo etcdctl --endpoints=https://127.0.0.1:2379 --cacert=/etc/kubernetes/pki/etcd/ca.crt --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt --key=/etc/kubernetes/pki/etcd/healthcheck-client.key endpoint status --write-out=table

sudo etcdctl --endpoints=https://127.0.0.1:2379 --cacert=/etc/kubernetes/pki/etcd/ca.crt --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt --key=/etc/kubernetes/pki/etcd/healthcheck-client.key member list --write-out=table
~~~

Các lệnh trên là **ví dụ**, chỉ hợp lệ nếu endpoint, chương trình `etcdctl`, phiên bản và chứng chỉ được cấu hình đúng. Không phải mọi node đều có `etcdctl`; `127.0.0.1` chỉ kiểm tra instance cục bộ, **không xác minh được mọi member**. Với external etcd, phải dùng endpoint, CA và danh tính client được phép tương ứng. Tránh đưa private key vào đầu ra log/chia sẻ terminal.

Khi API server vẫn đáp ứng:

~~~bash
kubectl get --raw='/readyz?verbose'
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get events --sort-by=.lastTimestamp
~~~

Với kubeadm, etcd có thể chạy dạng static Pod và xuất hiện dưới dạng mirror Pod trong namespace `kube-system`. Nếu API server đã mất kết nối hoàn toàn, cần chẩn đoán ở node control plane bằng system logs, `crictl` và công cụ etcd được hỗ trợ; `kubectl` sẽ không cung cấp dữ liệu mới.

### 4.4. Bảo vệ dữ liệu và backup etcd

etcd chứa trạng thái cluster, có thể gồm **Secret**, credential và thông tin nhạy cảm khác. TLS bảo vệ dữ liệu **trên đường truyền**; **encryption at rest** của Kubernetes là cơ chế bổ sung được cấu hình ở API server cho các tài nguyên được chọn. Nó không thay thế bảo vệ quyền đọc file data/snapshot, disk encryption, IAM hoặc backup.

Bản snapshot etcd phải được xem là dữ liệu nhạy cảm:

- Sao lưu định kỳ qua quy trình chính thức, dùng client certificate hợp lệ và lưu vào nơi được mã hóa, phân quyền chặt.
- Quản lý vòng đời, địa điểm lưu, key management và kiểm tra khả năng **restore trên môi trường cô lập**.
- Đồng bộ kế hoạch backup/restore với tài nguyên bên ngoài etcd (PV, storage, hệ dịch vụ cloud, external secrets). Snapshot etcd **không** tự sao lưu dữ liệu volume của ứng dụng.
- Khi disaster recovery, theo runbook dành cho đúng phiên bản/topology; phân biệt **snapshot được chụp** với **quy trình restore** và nhất quán của các thành viên.

Lệnh `etcdctl snapshot save` là thao tác ghi một file chứa dữ liệu cluster, chỉ dùng theo quy trình backup được phê duyệt và tại vị trí lưu an toàn. Không đưa snapshot, certificate private key hoặc trích xuất nội dung key-value lên nơi chia sẻ công khai.

## 5. Quản trị danh tính: mỗi chủ thể một phạm vi quyền

**Authentication** trả lời “ai đang gọi?”. **Authorization** trả lời “chủ thể đó được làm gì?”. Hai bước độc lập: một certificate hợp lệ không có nghĩa được phép làm quản trị viên cluster.

| Loại danh tính | Cách cấp phổ biến | Quy tắc vận hành |
| --- | --- | --- |
| **Người vận hành** | OIDC/IdP hoặc certificate client theo chính sách. | Danh tính cá nhân, MFA qua IdP khi hỗ trợ, nhóm RBAC tương ứng vai trò. |
| **CI/CD pipeline** | Credential thời hạn ngắn, identity federation hoặc ServiceAccount được giới hạn. | Tách theo namespace/môi trường; quyền triển khai đúng resource cần thiết. |
| **Workload/Controller** | ServiceAccount với projected token được quản lý. | Tách ServiceAccount theo workload; hạn chế verb/resource; không mount token khi không cần gọi API. |
| **Kubelet** | Chứng chỉ danh tính node và Node authorizer/NodeRestriction khi cấu hình. | Không dùng certificate của kubelet làm credential người quản trị. |
| **Tài khoản khẩn cấp (break-glass)** | Credential đặc quyền kiểm soát ngoài luồng theo runbook. | Cất giữ an toàn, dùng có lý do/ghi nhận, xoay vòng và rà soát sau mỗi lần sử dụng. |

**Không dùng chung kubeconfig `cluster-admin`** cho cả nhóm hoặc nhúng vào pipeline/Pod. Kubeconfig là tệp cấu hình, có thể mang client key, token hoặc lệnh plugin xác thực; phải bảo vệ như credential. Không in `kubectl config view --raw` trong log build hoặc gửi tệp kubeconfig qua chat không bảo mật.

### 5.1. Kiểm tra quyền đang có

Từ đúng context, kiểm tra danh tính và quyền trước khi thao tác:

~~~bash
kubectl config current-context
kubectl auth whoami
kubectl auth can-i get pods -n team-a
kubectl auth can-i create deployments.apps -n team-a
kubectl auth can-i get secrets -n team-a
kubectl auth can-i --list -n team-a
kubectl get rolebindings -n team-a
kubectl get clusterrolebindings
~~~

Lệnh `kubectl auth whoami` phụ thuộc phiên bản máy khách/cluster hỗ trợ SelfSubjectReview. `kubectl auth can-i --list` cung cấp bức tranh RBAC theo ngữ cảnh và có giới hạn với các quy tắc phức tạp; thử quyền trên **resource + verb + namespace cụ thể** là bằng chứng tốt hơn cho mục đích chẩn đoán. Việc xem RoleBinding/ClusterRoleBinding đòi hỏi quyền đọc tương ứng.

Nếu kiểm tra bằng **impersonation** (`--as`, `--as-group`), cần có quyền `impersonate`; quyền này rất nhạy cảm vì có thể dùng để giả danh chủ thể mạnh hơn. Không cấp quyền impersonation rộng chỉ để tiện kiểm thử.

### 5.2. Ví dụ RBAC namespace-scoped

Nhóm vận hành ứng dụng `platform-operators` chỉ cần đọc Deployment trong namespace `team-a`. Đây là ví dụ **Role và RoleBinding**, giả định namespace `team-a` đã tồn tại và provider xác thực đưa group `platform-operators` vào danh tính người dùng.

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-deployments
  namespace: team-a
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: platform-read-deployments
  namespace: team-a
subjects:
  - kind: Group
    name: platform-operators
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: read-deployments
  apiGroup: rbac.authorization.k8s.io
~~~

Role này không cho quyền sửa Deployment, đọc Secret, xem Pod logs hoặc thao tác ở namespace khác. Nếu có binding khác hoặc ClusterRoleBinding đang trao quyền rộng hơn cho cùng danh tính, quyền thực tế là **hợp của mọi quyền được cấp**; Kubernetes RBAC không có quy tắc deny để triệt tiêu quyền đã nhận.

Các quyền cần giám sát đặc biệt:

- `cluster-admin`, wildcard verbs/resources, `bind`, `escalate`, `impersonate`.
- `create` Pod hoặc thay Pod template, có thể cho phép thực thi workload với ServiceAccount có quyền riêng và truy cập tài nguyên node/volume nếu chính sách khác không chặn.
- `get/list/watch` Secrets; `create` `serviceaccounts/token`; các quyền quản lý RoleBinding/ClusterRoleBinding.
- Quyền truy cập `pods/exec`, `pods/attach`, `pods/portforward` hoặc tài nguyên truy cập gián tiếp tới dữ liệu nhạy cảm.

Vì RBAC là kiểm soát authorization của API server, phải kết hợp admission policy, Pod Security Admission và kiểm soát workload/network tương ứng để hạn chế đường leo thang đặc quyền.

### 5.3. Vòng đời credential

Một quy trình trưởng thành cần có:

1. **Cấp phát:** phê duyệt phạm vi cụ thể, định danh riêng, thời hạn và môi trường.
2. **Sử dụng:** truy cập từ thiết bị/runner tin cậy, MFA/IdP nếu áp dụng, tránh ghi token/key vào log.
3. **Rà soát:** định kỳ đối chiếu thành viên group, RoleBinding, ClusterRoleBinding, tài khoản dịch vụ và quyền không còn dùng.
4. **Thu hồi:** chấm dứt quyền group/binding, vô hiệu hóa credential tại IdP/issuer và thay thông tin bị lộ.
5. **Khẩn cấp:** credential break-glass có người chịu trách nhiệm, ghi nhận mục đích, kiểm tra audit và rotate sau khi dùng.

Đặc biệt, certificate client X.509 được API server tin cậy có thể khó thu hồi ngay theo cách của token/IdP; giới hạn thời hạn cấp và quy trình CA/credential rotation phải là một phần của thiết kế. **Xóa RoleBinding không tự vô hiệu hóa credential**, mà thu hồi quyền tương ứng ở tầng authorization; cần xử lý cả hai tầng khi credential bị lộ.

## 6. Audit và phát hiện hành vi bất thường

Kubernetes audit có thể ghi metadata request, danh tính, verb, tài nguyên, kết quả và thời điểm; cách ghi phụ thuộc audit policy và backend. Không nên chọn mức ghi body request/response cho mọi tài nguyên vì có thể lộ dữ liệu nhạy cảm, nhất là Secret.

Ví dụ **audit policy mang tính minh họa**, dùng mức `Metadata` cho mọi yêu cầu, tập trung vào quyền và hành vi mà không ghi request/response body:

~~~yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
~~~

Để bật policy còn phải cấu hình `kube-apiserver` với audit policy file, backend/log sink, dung lượng, rotation, retention và quyền truy cập phù hợp; đây là thay đổi control plane cần triển khai có kiểm soát. Mức `Metadata` vẫn có thể tạo lượng log đáng kể. Không sao chép mẫu này vào production mà không ước lượng chi phí và thiết kế retention.

Các sự kiện cần ưu tiên cảnh báo: thao tác quyền cao ngoài khung vận hành, tạo ClusterRoleBinding tới `cluster-admin`, tạo hoặc xuất token bất thường, tạo Pod đặc quyền, thay policy bảo mật, xóa nhiều tài nguyên, loạt lỗi `401/403`, thay đổi certificate hoặc endpoint.

Tùy mô hình triển khai, kết hợp **API audit**, **IdP sign-in logs**, **cloud IAM logs**, **network flow logs**, **etcd/control-plane metrics** và hệ thống tập trung. Audit chỉ hữu dụng khi log được bảo toàn khỏi quyền sửa/xóa của chủ thể bị theo dõi.

## 7. Quy trình chẩn đoán khi control plane có sự cố

### 7.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["kubectl thất bại / API bị chậm"] --> B{"Kết nối được endpoint TCP/TLS?"}
    B -->|"Không"| C["DNS, VIP/LB, route, ACL, TLS SAN/CA, API process"]
    B -->|"Có"| D{"Có 401/403?"}
    D -->|"Có"| E["Authentication, token/cert, RBAC và nhóm danh tính"]
    D -->|"Không"| F{"readyz và thao tác đọc có khỏe?"}
    F -->|"Không"| G["API logs, etcd TLS/quorum, latency/storage"]
    F -->|"Có"| H["Admission webhook, request throttling, resource cụ thể"]
~~~

Sơ đồ là thứ tự **thu hẹp giả thuyết**, không thay thế log. Lỗi `403` có thể đến từ nhiều tầng, và lỗi của một webhook có thể chỉ ảnh hưởng một nhóm thao tác tạo/cập nhật.

### 7.2. Triệu chứng, bằng chứng và hướng xử lý

| Triệu chứng | Bằng chứng cần thu thập | Hướng xử lý ưu tiên |
| --- | --- | --- |
| `i/o timeout`, `connection refused` tới API | DNS, VIP/LB backend, firewall, port, trạng thái API server. | Khôi phục đường mạng/endpoint theo topology; xác định có mất HA backend không. |
| `x509: certificate signed by unknown authority` | CA kubeconfig, certificate server, endpoint SAN, thay CA gần đây. | Khôi phục chuỗi trust hợp lệ; không tắt TLS verification. |
| `x509: certificate has expired or is not yet valid` | Loại certificate, issuer, `notBefore/notAfter`, NTP. | Gia hạn/rotate đúng credential qua công cụ quản lý chính thức. |
| `Unauthorized` (401) | Danh tính/token, expiration, issuer, audience, IdP. | Sửa authentication hoặc cấp credential đúng. |
| `Forbidden` (403) | `kubectl auth can-i`, binding, nhóm, verb/resource/namespace. | Sửa quyền theo nhu cầu tối thiểu; tránh gán tạm `cluster-admin`. |
| API sống nhưng `readyz` lỗi phần etcd | API logs, etcd endpoint health, TLS, quorum và latency. | Chẩn đoán kết nối/certificate/quorum/disk, không xóa dữ liệu etcd. |
| API 429, latency cao | API Priority and Fairness, metrics, request nguồn nào tăng, etcd latency. | Giảm tải đúng client, điều chỉnh cấu hình dựa trên đo lường. |
| Ghi resource thất bại nhưng đọc vẫn ổn | Admission webhook, quota, policy, timeout, etcd write. | Kiểm tra webhook và phản hồi API cụ thể. |

### 7.3. Lệnh kiểm tra liên kết các lớp

~~~bash
# Từ máy có quyền quản trị
kubectl config current-context
kubectl get --raw='/livez'
kubectl get --raw='/readyz?verbose'
kubectl auth whoami
kubectl auth can-i get nodes
kubectl get nodes
kubectl get events -A --sort-by=.lastTimestamp

# Trên máy control plane dùng kubeadm/static Pod
sudo ls -l /etc/kubernetes/manifests/
sudo crictl ps -a
sudo journalctl -u kubelet --since "30 minutes ago" --no-pager
~~~

Ở kubeadm, API server có thể là static Pod được kubelet quản lý; khi API không phản hồi, `crictl` và log kubelet trên control-plane node là đường quan sát quan trọng. Kiểm tra `crictl` đã trỏ đến đúng CRI socket (containerd/CRI-O) theo cấu hình node. Không ghi lại kubeconfig/token/private key vào hệ thống log hoặc ticket.

## 8. Runbook thay đổi có kiểm soát

### Trường hợp A — Hạn chế API endpoint đang bị mở quá rộng

1. Ghi nhận endpoint, CIDR đang được phép và danh sách client thực tế (node, control plane, automation, người vận hành, monitoring).
2. Xác định chính sách mạng/provider cần đổi, kiểm chứng đường dự phòng vào cluster và thứ tự cập nhật giữa LB/firewall/clients.
3. Thử thay đổi trong môi trường kiểm chứng; triển khai theo cửa sổ bảo trì phù hợp và giám sát `/readyz`, lỗi kết nối, hoạt động kubelet và pipeline.
4. Xác minh client hợp lệ vẫn truy cập được, nguồn ngoài phạm vi bị từ chối, không mất quorum hay endpoint dự phòng.
5. Ghi lại cấu hình hiện trạng, cách rollback và bằng chứng kiểm thử.

**Chú ý:** chặn nhầm đường kubelet/control-plane → API có thể khiến node `Unknown`, controller mất khả năng điều phối hoặc rollout bị treo dù API server còn chạy.

### Trường hợp B — API không kết nối được etcd

1. Chụp log API server, health/readiness và các lỗi TLS/timeout. Xác định endpoint etcd được cấu hình.
2. Kiểm tra TLS certificate của API server etcd client và etcd server, đồng hồ node, kết nối mạng tới 2379.
3. Kiểm tra từng member/quorum qua công cụ etcd được cấp quyền; phân biệt mất một member với mất đa số quorum.
4. Kiểm tra disk/latency, lỗi `database space exceeded`, network peer và thay đổi cấu hình gần nhất.
5. Chỉ thực hiện rotate certificate, thay member hoặc restore theo runbook cho đúng topology; bảo vệ snapshot và dữ liệu nhạy cảm.
6. Xác minh API `/readyz`, thao tác đọc/ghi được phép, metric latency và workload reconciliation trở về bình thường.

### Trường hợp C — Nghi ngờ lộ credential quản trị

1. Xác định **danh tính, loại credential, phạm vi quyền**, thời điểm khả nghi và hệ thống sử dụng credential.
2. Giảm thiểu quyền và vô hiệu hóa credential theo khả năng của IdP/issuer/PKI; thực hiện từ một danh tính quản trị **độc lập đã xác thực**.
3. Rotate secret/token/key/certificate theo cơ chế hỗ trợ; kiểm tra automation và service bị ảnh hưởng để tránh gây ngừng hoạt động ngoài dự kiến.
4. Rà soát audit cho thay đổi RBAC, ServiceAccount, Secret, Pod đặc quyền, webhook/policy và hoạt động khác của danh tính.
5. Khôi phục quyền cần thiết theo nguyên tắc tối thiểu, theo dõi sau sự cố và lưu biên bản ứng phó. Với sự cố nghiêm trọng, cần theo quy trình incident response và bảo toàn bằng chứng.

**Không chia sẻ credential mới trong ticket/chat**, kể cả để “kiểm tra tạm”. Với tài khoản đặc quyền, ưu tiên phát hành credential ngắn hạn qua quy trình identity chính thức.

## 9. Bài thực hành tình huống

**Bối cảnh:** sau khi cập nhật rule firewall cho control plane, một số runner triển khai báo `kubectl: i/o timeout`. Người vận hành nội bộ vẫn chạy được `kubectl get nodes`, nhưng `/readyz` thỉnh thoảng trả kết quả thất bại cho bước kiểm tra etcd. Nhóm cũng vừa tạo RoleBinding cho namespace `payments`.

**Yêu cầu:** tách các tín hiệu thành các nhánh chẩn đoán thay vì quy tất cả về RBAC.

| Quan sát | Giả thuyết ưu tiên | Bằng chứng để xác nhận |
| --- | --- | --- |
| Runner ngoài mạng mới timeout trước khi nhận phản hồi API | Source CIDR, DNS, routing hoặc firewall/LB. | Network path của runner, allowlist, log LB/firewall. |
| Người vận hành nội bộ `get nodes` thành công | API còn khả dụng với một số client và request. | Kết nối TLS, danh tính, `readyz` và tỷ lệ lỗi theo thời gian. |
| `readyz` thỉnh thoảng báo etcd không khỏe | Giao tiếp etcd, quorum, TLS, đĩa hoặc latency. | API log, endpoint health/status, metrics và network giữa peers. |
| RoleBinding mới cấp quyền cho nhóm trong `payments` | Ảnh hưởng authorization trong namespace, không giải thích trực tiếp lỗi TCP timeout. | `kubectl auth can-i`, RoleBinding/ClusterRoleBinding của danh tính. |

**Bài giải kỳ vọng:** xác định ít nhất hai vấn đề độc lập nếu bằng chứng cho thấy đường mạng runner bị chặn và etcd thiếu ổn định; đánh giá RBAC riêng theo `401/403` và quyền thực tế. Không cấp `cluster-admin` để xử lý lỗi `timeout`; không restart/restore etcd chỉ vì một lần `readyz` thất bại.

**Tiêu chí hoàn thành:** nêu rõ endpoint, client, loại lỗi và mốc thời gian; đề xuất một thay đổi có phạm vi cụ thể cho mỗi nguyên nhân đã xác minh; mô tả cách xác nhận API healthy, etcd có quorum, quyền đúng và workload tiếp tục được điều phối sau thay đổi.

## 10. Checklist kiểm tra định kỳ cho control plane

| Câu hỏi | Bằng chứng hoặc hành động cần có |
| --- | --- |
| Endpoint API có giới hạn nguồn truy cập phù hợp? | Chính sách endpoint/firewall, bản đồ client hợp lệ, kiểm chứng kết nối ngoài/đúng phạm vi. |
| TLS API server có hợp lệ? | CA trust, SAN endpoint, hạn certificate, kế hoạch rotation. |
| API thực sự sẵn sàng xử lý yêu cầu? | `/livez`, `/readyz`, request latency/error, HA backend. |
| etcd có được cách ly và bảo vệ mTLS? | Kết nối 2379/2380 giới hạn, issuer/SAN certificate, config endpoint. |
| etcd còn quorum và sức khỏe storage? | Health/status các member, leader, disk, fsync, network giữa peers. |
| Backup có thể phục hồi? | Snapshot bảo mật, retention, kiểm thử restore cô lập, runbook nhất quán topology. |
| Ai đang có quyền cao? | Group IdP, ClusterRoleBinding, RoleBinding, quyền `escalate/bind/impersonate`. |
| Credential có vòng đời rõ ràng? | MFA/IdP, thời hạn token/cert, thu hồi, secret handling, break-glass. |
| Audit có đủ cho điều tra? | Policy, backend, retention, giám sát thay đổi quyền và hoạt động bất thường. |
| Có kế hoạch thao tác an toàn? | Backup hiện hành, phạm vi tác động, giám sát, phương án rollback/khôi phục. |

**Ghi nhớ:** **bảo vệ control plane** là bảo vệ đồng thời đường vào API, trạng thái trong etcd và quyền của chủ thể gọi API. Các kiểm tra kỹ thuật phải trả lời được ba câu hỏi: *ai được phép kết nối và thao tác*, *đường API–etcd có an toàn và có quorum không*, và *khôi phục sự cố có duy trì được trạng thái mong muốn của workload không*. Khi có lỗi, kiểm tra bằng chứng theo từng lớp rồi thay đổi có kiểm soát, tránh thao tác phá hủy trạng thái cluster.

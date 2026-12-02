# Áp dụng chính sách lưu lượng giữa các nhóm workload

## Vì sao cần phân đoạn lưu lượng trong cluster?

Trong một Kubernetes cluster, nhiều workload có thể cùng tồn tại trên các node và namespace: frontend nhận yêu cầu từ người dùng, API xử lý nghiệp vụ, database lưu dữ liệu, worker chạy tác vụ nền và hệ thống giám sát thu thập metrics. Nếu mọi Pod đều có thể kết nối tới mọi Pod khác, một workload bị xâm nhập có thể dò tìm dịch vụ nội bộ hoặc truy cập tài nguyên ngoài phạm vi công việc của nó.

Network segmentation giới hạn luồng giao tiếp theo vai trò của workload. Ví dụ, frontend chỉ cần gọi API; API cần truy cập database; database không cần nhận kết nối trực tiếp từ frontend. Khi một Pod bị xâm nhập, chính sách mạng giúp giảm khả năng di chuyển ngang sang các nhóm workload khác.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, Kubernetes NetworkPolicy là cơ chế chuẩn để mô tả những luồng ingress và egress được phép ở mức Pod. Chính sách cần gắn với nhãn workload và namespace có ý nghĩa, có quy tắc mặc định rõ ràng, đồng thời được kiểm thử trên CNI thực tế của cluster.

Một thiết kế phân đoạn thường trả lời bốn câu hỏi:

- Workload nào cần giao tiếp với workload nào?
- Giao tiếp theo hướng nào: ingress, egress hay cả hai?
- Giao tiếp qua protocol và port nào?
- Những luồng còn lại cần bị chặn hay được phép?

## 1. NetworkPolicy hoạt động ở đâu?

NetworkPolicy là tài nguyên namespaced thuộc API group networking.k8s.io/v1. Nó chọn một hoặc nhiều Pod trong namespace rồi xác định lưu lượng vào hoặc ra Pod được phép.

NetworkPolicy chỉ có tác dụng thực tế khi network plugin/CNI đang dùng hỗ trợ và thực thi NetworkPolicy. Việc tạo object thành công qua API server không chứng minh dataplane đã áp dụng rule. Nếu CNI không hỗ trợ NetworkPolicy, các object có thể tồn tại nhưng không tạo ra cô lập lưu lượng như mong đợi.

Các lớp liên quan:

| Thành phần | Vai trò |
|---|---|
| NetworkPolicy API | Lưu selector, direction, peer, protocol và port |
| NetworkPolicy controller/dataplane của CNI | Theo dõi policy và thực thi rule trên node/network |
| Pod labels | Xác định workload được chọn và workload ở đầu bên kia |
| Namespace labels | Phân nhóm miền quản trị hoặc môi trường |
| Service và EndpointSlice | Cung cấp điểm truy cập tới backend; không tự tạo ranh giới bảo mật |

Kubernetes NetworkPolicy chuẩn chủ yếu điều khiển lưu lượng L3/L4 giữa Pod và địa chỉ IP. Nó không mã hóa kết nối, không xác thực danh tính ứng dụng và không lọc HTTP path, method hay nội dung request. Các yêu cầu đó cần TLS, authentication/authorization ở tầng ứng dụng, service mesh, API gateway hoặc cơ chế mở rộng của CNI.

## 2. Ingress và egress

NetworkPolicy phân biệt hai hướng lưu lượng theo góc nhìn của Pod được chọn:

- **Ingress:** kết nối đi vào Pod.
- **Egress:** kết nối đi ra từ Pod.

Ví dụ một request từ frontend tới API:

~~~mermaid
flowchart LR
    U[Client] --> F[Frontend Pod]
    F -->|TCP 8080| A[API Pod]
    A -->|TCP 5432| D[Database Pod]
    W[Worker Pod] -->|TCP 5432| D
~~~

Để luồng frontend gọi API hoạt động, cần xem cả hai đầu:

1. Egress policy của frontend phải cho phép kết nối tới API nếu frontend bị cô lập egress.
2. Ingress policy của API phải cho phép kết nối từ frontend nếu API bị cô lập ingress.

Tương tự, luồng API tới database cần được egress policy của API và ingress policy của database cho phép nếu hai Pod đều bị cô lập theo các hướng tương ứng. NetworkPolicy cho phép lưu lượng phản hồi thuộc kết nối đã được cho phép; không cần tạo một rule ngược riêng chỉ để cho gói phản hồi của kết nối đó quay về.

Không nên chỉ kiểm tra policy ở phía đích hoặc chỉ ở phía nguồn. Một luồng có thể bị chặn bởi policy ingress ở đích hoặc policy egress ở nguồn.

## 3. Pod được cô lập khi nào?

Pod không bị cô lập theo mặc định. Nếu không có NetworkPolicy nào chọn Pod cho một hướng, lưu lượng theo hướng đó được cho phép theo semantics của NetworkPolicy.

Khi một hoặc nhiều NetworkPolicy chọn Pod cho ingress, Pod trở thành ingress-isolated. Khi đó, chỉ những kết nối ingress khớp với ít nhất một rule cho phép trong các policy áp dụng mới được nhận. Egress hoạt động tương tự: Pod trở thành egress-isolated khi có policy chọn nó cho hướng egress.

Có thể tạo policy chỉ để cô lập mà không mở luồng nào:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
~~~

Policy này chọn tất cả Pod trong namespace shop và cô lập ingress. Vì không có ingress rule nào, không có kết nối ingress mới nào được cho phép theo NetworkPolicy đó.

Default-deny egress là policy riêng:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

Policy thứ hai chọn tất cả Pod trong namespace shop và cô lập egress. Nếu áp dụng cả hai policy, mọi Pod trong namespace sẽ bị cô lập ingress và egress cho tới khi có policy cho phép các luồng cần thiết.

Đối với workload production, nên xác định rõ policyTypes thay vì dựa vào defaulting. Khi có egress rule, Kubernetes thường suy ra policyTypes gồm Ingress và Egress nếu không khai báo; việc ghi rõ giúp manifest dễ review và tránh hiểu nhầm.

## 4. Cách Kubernetes kết hợp nhiều NetworkPolicy

NetworkPolicy là mô hình allow-list có tính cộng dồn. Không có thứ tự ưu tiên và không có rule deny tường minh trong API chuẩn:

- Nếu Pod không bị cô lập theo một hướng, lưu lượng hướng đó được phép theo mặc định.
- Nếu Pod bị cô lập theo một hướng, chỉ lưu lượng được cho phép bởi các rule khớp mới đi qua.
- Các rule cho phép từ mọi NetworkPolicy chọn Pod được hợp lại.
- Một policy khác không thể dùng rule deny để phủ định rule allow đã được policy khác cấp.

Ví dụ, policy A cho phép API Pod truy cập database port 5432 và policy B cho phép monitoring Pod truy cập database port 9187. Cả hai luồng đều được phép nếu khớp rule; không có policy nào ghi đè policy kia theo thứ tự.

~~~mermaid
flowchart TD
    P[Pod được chọn bởi nhiều policy] --> A[Rule allow từ Policy A]
    P --> B[Rule allow từ Policy B]
    P --> C[Rule allow từ Policy C]
    A --> U[Hợp tất cả luồng được cho phép]
    B --> U
    C --> U
    U --> D[Luồng không khớp rule nào bị chặn nếu Pod bị cô lập]
~~~

Điều này quan trọng khi review quyền mạng: muốn thu hẹp quyền, cần tìm và sửa/xóa policy đang cấp quyền rộng. Thêm một policy hẹp không làm mất quyền đã được cấp bởi policy rộng khác.

## 5. Selector xác định workload ở hai đầu

NetworkPolicy dùng label selector để chọn Pod và peer. Có ba dạng thường gặp:

| Selector | Phạm vi |
|---|---|
| podSelector ở cấp spec | Chọn Pod trong namespace chứa NetworkPolicy |
| podSelector trong một peer | Chọn Pod trong cùng namespace với policy nếu không có namespaceSelector đi kèm |
| namespaceSelector trong một peer | Chọn Pod thuộc các namespace có label phù hợp |

Nếu cùng một peer chứa cả namespaceSelector và podSelector, cả hai điều kiện phải đúng: namespace phải khớp selector và Pod trong namespace đó cũng phải khớp selector.

Ví dụ chọn frontend Pod ở namespace web:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: web
    podSelector:
      matchLabels:
        app: frontend
~~~

Ví dụ này chọn Pod có label app=frontend trong namespace mang label tên web. Trên các phiên bản Kubernetes hiện đại, namespace thường có label bất biến kubernetes.io/metadata.name; hãy xác minh label thực tế nếu cluster cũ hoặc có cơ chế quản lý namespace riêng.

Hai peer tách riêng trong cùng danh sách là hai lựa chọn OR:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        team: platform
  - podSelector:
      matchLabels:
        app: frontend
~~~

Rule trên cho phép nguồn từ Pod trong mọi namespace có label team=platform, hoặc Pod app=frontend trong namespace chứa policy. Nó không có nghĩa là Pod frontend trong namespace platform bắt buộc phải khớp cả hai selector.

### Chọn label có ý nghĩa bảo mật

Label được dùng trong policy trở thành một phần của ranh giới bảo mật. Nếu một người dùng không đáng tin có thể tự gắn label role=trusted-client lên Pod, họ có thể làm Pod đó khớp với policy cho phép. Vì vậy:

- Dùng label có quy ước rõ như app, role, team và environment.
- Giới hạn RBAC đối với người có thể tạo hoặc sửa Pod và namespace labels.
- Dùng admission policy để kiểm soát các label nhạy cảm nếu cần.
- Không coi label do workload tự khai báo là bằng chứng danh tính mật mã.
- Review thay đổi selector như review thay đổi firewall rule.

## 6. Thiết kế phân đoạn theo nhóm frontend, API và database

Giả sử namespace shop chứa ba nhóm workload:

| Nhóm | Label | Luồng cần thiết |
|---|---|---|
| Frontend | app=frontend | Gọi API trên TCP 8080 |
| API | app=api | Nhận từ frontend TCP 8080; gọi database TCP 5432 |
| Database | app=database | Nhận từ API TCP 5432 |

Mô hình mặc định:

- Chặn ingress và egress của mọi Pod.
- Mở DNS egress cho Pod cần phân giải tên.
- Mở frontend egress tới API.
- Mở API ingress từ frontend.
- Mở API egress tới database.
- Mở database ingress từ API.

Các policy sau minh họa cách chia rule theo trách nhiệm. Cổng đích cần khớp với port của Pod mà ứng dụng thực sự lắng nghe; nếu Service dùng port khác targetPort, cần kiểm tra đường đi qua dataplane của CNI.

### Default-deny cho namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

Policy này cô lập cả ingress và egress của tất cả Pod trong shop. Sau khi áp dụng, các luồng cần thiết phải được mở bằng policy riêng. Triển khai default-deny trong môi trường đang chạy có thể làm gián đoạn DNS, health check, metrics, gọi API ngoài hoặc kết nối nội bộ; cần kiểm kê luồng trước khi bật.

### Cho phép frontend gọi API

Egress từ frontend:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-to-api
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
              app: api
      ports:
        - protocol: TCP
          port: 8080
~~~

Ingress vào API:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: api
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

Hai policy này chỉ mở kết nối TCP port 8080 từ Pod frontend tới Pod API trong cùng namespace shop. Nếu API dùng nhiều port, chỉ thêm các port thực sự cần thiết.

### Cho phép API gọi database

Egress từ API:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-to-database
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: database
      ports:
        - protocol: TCP
          port: 5432
~~~

Ingress vào database:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: database-from-api
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 5432
~~~

Database không cần mở port 5432 cho frontend. Worker cần truy cập database thì thêm một peer riêng chọn đúng label của worker; không nên mở cho toàn bộ namespace chỉ vì một nhóm workload cần kết nối.

## 7. Cho phép giao tiếp giữa các namespace

Trong thực tế, frontend và API có thể nằm ở các namespace khác nhau để phân chia team hoặc môi trường. Khi đó, peer cần namespaceSelector và podSelector.

Ví dụ API chỉ nhận kết nối từ frontend thuộc namespace web:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-web-namespace
  namespace: services
spec:
  podSelector:
    matchLabels:
      app: catalog-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: web
          podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Policy được tạo trong namespace services nên chỉ áp dụng cho Pod app=catalog-api trong namespace đó. Nguồn được cho phép phải đồng thời nằm trong namespace web và có label app=frontend.

Nếu chỉ dùng namespaceSelector, mọi Pod trong namespace được chọn đều có thể là nguồn. Nếu chỉ dùng podSelector, selector chỉ tìm Pod trong namespace chứa policy. Cần xem kỹ cấu trúc YAML để tránh vô tình mở quyền cho cả namespace.

## 8. DNS khi bật default-deny egress

Một Pod thường cần DNS để phân giải tên Service như catalog-api.services.svc. Khi áp dụng default-deny egress, truy vấn DNS cũng có thể bị chặn nếu chưa có rule cho phép.

Ví dụ mở DNS tới CoreDNS Pod trong namespace kube-system:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: shop
spec:
  podSelector: {}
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
~~~

Label k8s-app=kube-dns là cách gắn nhãn phổ biến cho DNS Pod, nhưng không phải mọi bản phân phối đều dùng label này. Kiểm tra namespace, Pod labels và kiến trúc DNS thực tế trước khi áp dụng. Một số cluster dùng NodeLocal DNSCache hoặc địa chỉ DNS không nằm trực tiếp trên CoreDNS Pod; khi đó peer và port cần được điều chỉnh theo đường đi thực tế.

Nếu DNS Pod cũng bị ingress-isolated bởi policy ở namespace kube-system, policy ở phía DNS phải cho phép truy vấn từ Pod trong shop. Việc mở egress ở nguồn không tự mở ingress ở đích.

## 9. Ingress controller, health check và hệ thống giám sát

Default-deny ingress có thể chặn traffic từ ingress controller, load balancer, Prometheus hoặc hệ thống health check. Cần đưa các nguồn hợp lệ vào ma trận giao tiếp trước khi áp dụng.

Ví dụ API nhận traffic từ ingress controller trong namespace ingress-system:

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: ingress-system
        podSelector:
          matchLabels:
            app.kubernetes.io/component: controller
    ports:
      - protocol: TCP
        port: 8080
~~~

Đây là phần rule minh họa để ghép vào NetworkPolicy chọn Pod đích. Label của ingress controller phụ thuộc bản cài đặt. Cần lấy đúng label thực tế thay vì giả định mọi controller đều dùng cùng selector.

Một số lưu ý:

- Liveness/readiness probe do kubelet thực hiện có thể đi theo đường mạng khác với traffic từ Pod thông thường; hành vi phụ thuộc CNI, host networking và cấu hình node.
- Node, hostNetwork Pod, load balancer và traffic đã được NAT có thể có semantics khác giữa các CNI.
- Nếu Prometheus scrape Pod trực tiếp, cần mở ingress từ đúng nhóm monitoring và port metrics.
- Nếu dùng service mesh, sidecar có thể tạo thêm luồng control plane, telemetry và health check.

Không thêm rule rộng như cho phép toàn bộ CIDR cluster chỉ để làm health check hoạt động. Hãy xác định nguồn thực tế, kiểm tra flow log của CNI và chỉ mở luồng cần thiết.

## 10. Sử dụng port, protocol và ipBlock

Rule NetworkPolicy có thể giới hạn protocol và port đích:

| Trường | Ý nghĩa |
|---|---|
| protocol | TCP, UDP hoặc SCTP tùy hỗ trợ của CNI |
| port | Port đích của kết nối; có thể là số hoặc tên port của Pod |
| endPort | Giới hạn cuối của một dải port khi cluster/CNI hỗ trợ |
| ipBlock | Dải địa chỉ IP/CIDR được phép hoặc loại trừ qua except |

Nếu dùng named port, tên phải khớp với port khai báo trong Pod. Numeric port thường dễ kiểm tra hơn trong ví dụ và troubleshooting.

Ví dụ cho phép egress tới một dải IP ngoài:

~~~yaml
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
          except:
            - 203.0.113.64/26
    ports:
      - protocol: TCP
        port: 443
~~~

Dải 203.0.113.0/24 thuộc vùng địa chỉ tài liệu minh họa, không phải endpoint Internet dùng thật. ipBlock phù hợp với CIDR ổn định như mạng đối tác hoặc subnet được quản lý. Nếu endpoint có IP thay đổi thường xuyên, rule có thể nhanh chóng lỗi thời; cân nhắc egress gateway, proxy hoặc tính năng FQDN policy riêng của CNI.

NetworkPolicy chuẩn không có trường hostname/FQDN. Không thể khai báo api.partner.example trong ipBlock; phải xác định dải IP hoặc dùng cơ chế mở rộng được CNI hỗ trợ.

### Cẩn trọng với NAT và Service

Kết nối tới Service có thể trải qua DNAT/SNAT hoặc xử lý riêng trong dataplane. Với ipBlock, địa chỉ nguồn/đích mà policy nhìn thấy có thể phụ thuộc thứ tự áp dụng policy và NAT của CNI. Khi traffic đi qua external load balancer hoặc node port, source IP cũng có thể bị thay đổi.

Hãy kiểm thử policy với đúng đường truy cập mà ứng dụng dùng: Pod IP, ClusterIP, ingress, NodePort hoặc load balancer. Không suy luận rằng CIDR quan sát từ client luôn là địa chỉ mà policy sẽ nhìn thấy.

## 11. NetworkPolicy không thay thế các lớp bảo mật khác

NetworkPolicy giới hạn khả năng kết nối, nhưng không xác thực người gọi ở tầng ứng dụng. Một Pod được phép truy cập API vẫn cần credential, TLS và authorization phù hợp.

| Nhu cầu | Cơ chế phù hợp |
|---|---|
| Giới hạn Pod nào được kết nối tới Pod nào | NetworkPolicy |
| Xác thực danh tính workload | ServiceAccount, workload identity, mTLS |
| Kiểm soát hành động API | Authentication và authorization ở ứng dụng/API gateway |
| Mã hóa traffic | TLS hoặc mTLS |
| Lọc HTTP method/path/header | API gateway, ingress controller hoặc service mesh |
| Kiểm soát quyền tạo Pod và sửa label | RBAC và admission policy |
| Giới hạn truy cập tới Secret | Kubernetes RBAC và secret management |
| Phát hiện luồng bất thường | CNI flow observability, network telemetry và SIEM |

NetworkPolicy cũng không tự giới hạn CPU/memory, syscall hoặc quyền kernel của container. Kết hợp với Pod Security Standards, securityContext, seccomp, capability dropping, RBAC và quản lý Secret để xây dựng nhiều lớp bảo vệ.

## 12. Quy trình triển khai policy an toàn

Không nên bật default-deny trên namespace đang chạy mà chưa biết các kết nối hiện có. Một quy trình triển khai có thể thực hiện theo các bước:

1. Liệt kê workload, namespace, label, Service và port đang sử dụng.
2. Lập ma trận nguồn-đích, protocol, port và mục đích của từng luồng.
3. Xác minh CNI có hỗ trợ NetworkPolicy và hiểu các giới hạn của implementation.
4. Chuẩn hóa label cho frontend, API, database, worker, monitoring và ingress controller.
5. Tạo policy allow cần thiết và review selector.
6. Áp dụng default-deny theo từng namespace hoặc nhóm workload trong cửa sổ kiểm soát.
7. Kiểm thử DNS, health check, traffic nghiệp vụ, metrics và kết nối ra ngoài.
8. Quan sát flow log, NetworkPolicy events/metrics và lỗi timeout.
9. Thu hẹp rule rộng hoặc loại bỏ policy cũ sau khi xác minh không còn luồng phụ thuộc.
10. Đưa manifest vào Git và review mọi thay đổi selector/port như thay đổi firewall.

Trong môi trường quan trọng, triển khai từng namespace hoặc từng nhóm Pod giúp giảm phạm vi ảnh hưởng nếu selector hoặc rule bị sai.

## 13. Kiểm tra policy bằng kubectl và kết nối thực tế

Các lệnh đọc trạng thái:

~~~bash
# Liệt kê policy trong một namespace hoặc toàn cluster
kubectl get networkpolicy -n shop
kubectl get networkpolicy -A

# Xem selector và rule chi tiết
kubectl describe networkpolicy default-deny-all -n shop
kubectl describe networkpolicy api-from-frontend -n shop

# Xem label Pod để đối chiếu podSelector
kubectl get pods -n shop --show-labels

# Xem label namespace để đối chiếu namespaceSelector
kubectl get namespaces --show-labels

# Xem Service và EndpointSlice
kubectl get services,endpointslices -n shop
~~~

Sau khi apply policy, cần thử từ nguồn đúng. Nếu image ứng dụng có công cụ phù hợp, có thể dùng curl hoặc nc để kiểm tra port:

~~~bash
# Từ Pod frontend, kiểm tra API
kubectl exec -n shop <frontend-pod> -- \
  curl --connect-timeout 3 http://<api-service>:8080/health

# Từ Pod frontend, thử kết nối trực tiếp database
kubectl exec -n shop <frontend-pod> -- \
  nc -vz -w 3 <database-service> 5432
~~~

Trong mô hình phân đoạn ở trên, request tới API dự kiến thành công, còn kết nối trực tiếp từ frontend tới database dự kiến bị chặn. Lệnh chỉ chạy được nếu image có sẵn công cụ tương ứng; không cài thêm công cụ vào container production chỉ để kiểm tra.

Nên kiểm thử ít nhất:

- Luồng được phép từ đúng namespace và label.
- Luồng tương tự từ Pod không được phép.
- DNS UDP và TCP.
- Port đúng và port sai.
- Ingress từ ingress controller/monitoring.
- Egress tới dependency ngoài.
- Kết nối mới và kết nối đã tồn tại khi policy thay đổi.

Một số CNI có công cụ flow visibility hoặc policy trace riêng. Dùng chúng để xác định policy/rule nào cho phép hoặc chặn kết nối, thay vì chỉ dựa vào lỗi timeout ở ứng dụng.

## 14. Chẩn đoán khi kết nối bị chặn

Khi một request không tới được backend, kiểm tra theo thứ tự:

1. Pod nguồn và đích có Running/Ready không?
2. Service có endpoint đúng không?
3. Ứng dụng có lắng nghe đúng port/protocol không?
4. Pod nguồn có bị cô lập egress không?
5. Pod đích có bị cô lập ingress không?
6. Có policy nào cho phép đúng peer, port và direction không?
7. Selector có khớp label hiện tại không?
8. CNI có thực thi policy và có flow log để xác nhận không?

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Pod không phân giải được Service DNS | Default-deny egress chặn DNS hoặc selector DNS sai | Kiểm tra rule UDP/TCP 53, CoreDNS labels và NodeLocal DNS |
| Frontend không gọi được API | Thiếu egress allow ở frontend hoặc ingress allow ở API | Kiểm tra cả hai đầu, namespace và Pod selector |
| API gọi database thất bại | Sai port, label database hoặc thiếu một chiều policy | Đối chiếu target port, egress API và ingress database |
| Policy tồn tại nhưng traffic vẫn thông | CNI không hỗ trợ/thực thi hoặc Pod không được chọn | Xác minh CNI và policy selector |
| Monitoring không scrape được | Thiếu ingress allow từ namespace/Pod monitoring | Kiểm tra port metrics và label nguồn |
| Traffic qua ingress bị chặn | Ingress controller không nằm trong peer allow | Xác minh namespace, label và đường đi của controller |
| Rule ipBlock không hoạt động như dự kiến | NAT làm thay đổi địa chỉ quan sát | Kiểm tra CNI, service translation và source IP thực tế |
| Thêm policy nhưng không giảm được quyền | Policy allow có tính cộng dồn, policy khác vẫn mở luồng | Liệt kê toàn bộ policy chọn Pod và gỡ rule quá rộng |
| Một số node có hành vi khác nhau | CNI agent/dataplane không đồng bộ hoặc lỗi node | Kiểm tra CNI daemon, logs và flow visibility theo node |

NetworkPolicy thường làm kết nối bị drop, vì vậy ứng dụng có thể chỉ thấy timeout thay vì một thông báo từ chối rõ ràng. Kết hợp kiểm tra selector, CNI logs và flow telemetry để phân biệt lỗi policy với lỗi DNS, Service, port hoặc ứng dụng.

## 15. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Tạo default-deny mà quên DNS | Pod không phân giải được tên Service | Thêm rule DNS đúng với kiến trúc cluster |
| Chỉ mở ingress ở đích | Nguồn bị egress-isolated nên kết nối vẫn thất bại | Kiểm tra policy cả nguồn và đích |
| Dùng namespaceSelector quá rộng | Mọi Pod trong nhiều namespace được phép | Kết hợp namespaceSelector với podSelector |
| Dùng label dễ bị sửa làm ranh giới tin cậy | Workload khác có thể tự gắn label để khớp rule | Hạn chế RBAC và kiểm soát admission |
| Nghĩ policy có thứ tự ưu tiên | Rule allow rộng ở policy khác vẫn có hiệu lực | Review hợp tất cả policy chọn Pod |
| Dùng ipBlock cho IP động | Endpoint thay IP khiến rule lỗi thời | Dùng egress gateway/proxy hoặc FQDN feature của CNI |
| Giả định NetworkPolicy lọc HTTP path | Luồng ứng dụng vẫn được phép trên port đã mở | Dùng API gateway hoặc service mesh |
| Bật policy đồng loạt toàn cluster | DNS, metrics hoặc luồng vận hành bị gián đoạn | Triển khai từng namespace và kiểm thử |
| Không xác minh CNI | Manifest tồn tại nhưng không có enforcement | Kiểm tra khả năng và trạng thái dataplane |

## 16. Chỉ số và quy trình quản trị lâu dài

Để duy trì phân đoạn hiệu quả, nên theo dõi:

- Số NetworkPolicy theo namespace và số Pod được chọn.
- Các luồng bị drop theo nguồn, đích, port và lý do.
- Tỷ lệ lỗi kết nối hoặc DNS sau khi thay đổi policy.
- CNI agent health và trạng thái đồng bộ policy trên node.
- Các rule có peer rộng, ipBlock lớn hoặc port range không cần thiết.
- Thay đổi namespace labels và workload labels có ảnh hưởng selector.

Mỗi policy nên có owner, mục đích, nhóm workload, ticket hoặc tài liệu giải thích và quy trình review. Khi một service không còn tồn tại, cần rà soát và xóa rule không còn dùng. Tránh giữ các policy cũ chỉ vì không biết luồng nào đang phụ thuộc vào chúng.

## 17. Tự kiểm tra mức độ hiểu

1. Tạo NetworkPolicy có bảo đảm CNI đang thực thi rule không? **Không.** CNI phải hỗ trợ và triển khai NetworkPolicy.
2. Pod có bị cô lập ingress nếu không có policy nào chọn nó cho ingress không? **Không.** Theo semantics chuẩn, hướng đó được phép theo mặc định.
3. Nếu cả frontend egress và API ingress đều bị cô lập, cần mở những gì? **Cần rule egress từ frontend và rule ingress tại API cho cùng luồng.**
4. Các policy allow được kết hợp theo thứ tự hay theo hợp? **Theo hợp cộng dồn; không có thứ tự ưu tiên và không có deny rule chuẩn để phủ định allow khác.**
5. Một peer chứa cả namespaceSelector và podSelector có ý nghĩa gì? **Namespace và Pod đều phải khớp selector.**
6. Vì sao default-deny egress thường làm DNS hỏng? **Vì truy vấn DNS cũng là traffic egress và cần rule cho phép phù hợp.**
7. NetworkPolicy chuẩn có lọc HTTP path hay xác thực user không? **Không.** Nó chủ yếu giới hạn traffic L3/L4; cần cơ chế tầng ứng dụng hoặc service mesh cho yêu cầu đó.
8. Vì sao label dùng trong selector cần được bảo vệ? **Người có thể tự sửa label có thể làm workload khớp với policy allow ngoài ý muốn.**

Phân đoạn lưu lượng hiệu quả bắt đầu từ ma trận giao tiếp thực tế giữa các nhóm workload. Dùng NetworkPolicy để cô lập ingress và egress, mở đúng peer/protocol/port, kiểm soát label và giữ DNS cùng các luồng vận hành cần thiết. Các rule allow được cộng dồn, nên phải review toàn bộ policy chọn một Pod. Cuối cùng, kiểm chứng enforcement trên CNI và thử cả luồng được phép lẫn luồng bị chặn để bảo đảm chính sách phản ánh đúng ranh giới bảo mật mong muốn.

# Network policy cho quản trị, cache và kết nối đi ra

## Mục tiêu và phạm vi

Một Pod Keycloak cần nhận traffic từ proxy, giao tiếp với thành viên cluster, truy cập database và có thể gọi LDAP, SMTP hoặc IdP ngoài. Nếu cho phép mọi hướng để tránh lỗi, sự cố trong một workload khác có thể có đường tiếp cận rộng tới hệ thống danh tính. Nếu chặn quá tay, cluster, probe hoặc đăng nhập federation có thể thất bại.

Bài học thuộc chương **Triển khai Kubernetes**, giúp bạn:

- Lập ma trận nguồn–đích–cổng cho Keycloak.
- Tách mạng công khai, quản trị, management và clustering theo khả năng thực tế.
- Hiểu NetworkPolicy chuẩn giới hạn ở lớp nào và cách các rule cộng dồn.
- Viết policy mẫu cho ingress, cluster traffic, DNS và database.
- Quản lý egress tới dịch vụ ngoài, địa chỉ động và cơ chế của Operator.
- Kiểm thử cả đường được phép lẫn đường phải bị chặn.

Ví dụ dùng namespace `identity-prod` và deployment logic `learning-sso`. Các label, namespace, port và tên workload trong manifest đều là giả định đã được chuẩn hóa cho ví dụ, không phải mặc định bắt buộc của Operator. Nội dung tập trung hạ tầng bảo mật chung, độc lập ngôn ngữ/framework ứng dụng.

## 1. NetworkPolicy là ranh giới kết nối, không phải toàn bộ ranh giới quyền

### 1.1. Phạm vi lớp mạng

NetworkPolicy chuẩn mô tả kết nối theo Pod/namespace/IP và cổng/giao thức ở phạm vi được hỗ trợ. Nó không tự xác thực người dùng, giải mã HTTPS hoặc phân biệt `/admin` với endpoint OIDC trên cùng listener.

| Yêu cầu | Lớp kiểm soát phù hợp |
|---|---|
| Chỉ proxy được tới cổng HTTPS backend | NetworkPolicy và mạng hạ tầng |
| Chỉ monitoring được tới metrics | NetworkPolicy, cấu hình interface và xác thực nếu dùng |
| Chỉ người quản trị được dùng Admin API | Xác thực/MFA, role, proxy/access policy và mạng quản trị |
| Cache traffic chỉ giữa đúng deployment | NetworkPolicy cùng bảo vệ transport/peer |
| Chỉ gọi IdP/database được phép | Egress policy/gateway, endpoint và TLS xác minh máy chủ |
| Chặn truy cập trái quyền tenant | Keycloak/app authorization, không chỉ network rule |

Không coi một request từ Pod được phép là request đã có quyền nghiệp vụ. Không coi mở cổng 443 chỉ tới một IP là đã xác minh đúng IdP.

### 1.2. CNI phải thực thi được

Tạo object NetworkPolicy không bảo đảm traffic đã bị chặn nếu network plugin không hỗ trợ/thực thi cơ chế đó. Cần biết khả năng CNI, các extension và cách xử lý host networking/NAT của cluster.

Ngữ nghĩa chuẩn được mô tả trong [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/). Những tính năng FQDN, HTTP path hoặc host firewall của một CNI không được coi là field chuẩn dùng được ở mọi cluster.

## 2. Lập ma trận trước khi viết YAML

### 2.1. Các đường điển hình

| Nguồn | Đích | Cổng ví dụ | Mục đích |
|---|---|---:|---|
| Proxy public/private được quản lý | Keycloak server | TCP 8443 | OIDC/SAML, Account Console và đường được proxy cho phép |
| Gateway quản trị được quản lý | Keycloak server | TCP 8443 | Admin Console/API theo access policy |
| Monitoring | Management interface | TCP 9000 | Metrics/health theo thiết kế |
| Keycloak cùng deployment | Keycloak cùng deployment | TCP 7800, 57800 | Clustering với stack minh họa |
| Keycloak | Database | TCP 5432 | PostgreSQL trong ví dụ |
| Keycloak | DNS resolver | UDP/TCP 53 | Phân giải tên |
| Keycloak | IdP ngoài | TCP 443 | HTTPS backchannel/metadata/token |
| Keycloak | LDAP | TCP 636 hoặc cổng STARTTLS được cấu hình | Federation |
| Keycloak | SMTP | Cổng TLS/STARTTLS đã thỏa thuận | Gửi email |
| Thành phần cấp secret | Kho ngoài/Kubernetes API | Theo cơ chế | Cấp credential; không mặc định là traffic của Pod Keycloak |

Các cổng phụ thuộc cấu hình thật. Nếu Service dùng 443 nhưng Pod nghe 8443, policy cần được đánh giá tại điểm áp dụng và theo cách CNI xử lý Service/NAT.

### 2.2. Phân biệt Pod Keycloak, Operator và controller khác

Operator có thể gọi Kubernetes API và endpoint quản lý theo chức năng của nó. Bộ đồng bộ secret có thể gọi kho ngoài. Keycloak có thể chỉ cần file/biến đã được cấp mà không tự gọi các API đó.

Không cho mọi Pod egress tới API server hoặc Internet chỉ vì một controller trong cùng namespace cần. Xác định danh tính workload và đường nguồn thực tế.

### 2.3. Tính cả đường ít chạy

Bao phủ node mới, failover DB, email khôi phục, IdP callback/backchannel, xoay chứng thư/JWKS, audit/tracing exporter và tác vụ import/update nếu có. Một policy có thể cho login local hoạt động nhưng làm chức năng ít dùng lỗi nhiều ngày sau.

## 3. Hiểu cách các policy kết hợp

### 3.1. Ingress và egress là hai hướng riêng

Một Pod không bị cô lập ở hướng nào thường không bị NetworkPolicy chuẩn hạn chế hướng đó. Khi policy chọn Pod và khai báo hướng tương ứng, các rule allow của những policy liên quan quyết định kết nối được phép.

Với kết nối Pod A → Pod B, nếu cả hai phía đều bị cô lập, egress của A và ingress của B đều phải cho phép. Traffic phản hồi của kết nối được cho phép được xử lý theo ngữ nghĩa của cơ chế, không cần mở lại một dải cổng ngẫu nhiên chỉ để response quay về.

### 3.2. Policy chuẩn cộng dồn quyền cho phép

Default-deny không phải rule có ưu tiên cao ghi đè allow-all. Nếu một policy khác cho phép rộng với cùng Pod/hướng, quyền đó vẫn góp vào tập kết nối được phép.

Vì vậy, trước khi thêm policy, liệt kê cả policy do Operator, nền tảng hoặc ứng dụng khác tạo. Không suy tính an ninh từ một file YAML riêng lẻ.

### 3.3. AND và OR trong selector

Trong cùng một phần tử peer:

```yaml
- namespaceSelector:
    matchLabels:
      kubernetes.io/metadata.name: edge
  podSelector:
    matchLabels:
      component: iam-proxy
```

Nó chọn Pod khớp label **trong namespace được chọn**. Nếu tách namespaceSelector và podSelector thành hai phần tử khác nhau của danh sách, bạn tạo các lựa chọn OR, có thể mở rộng hơn ý định.

`podSelector` đứng riêng trong peer có ngữ cảnh namespace theo rule chuẩn. `namespaceSelector: {}` chọn mọi namespace, khác việc chỉ định một namespace cụ thể. Review indentation và cấu trúc, không chỉ đọc tên label.

## 4. Tách đường quản trị khỏi đường công khai

### 4.1. Chung cổng không thể tách bằng path ở NetworkPolicy chuẩn

Admin Console/API và endpoint giao thức có thể dùng chung listener Keycloak. Nếu public proxy được phép tới 8443, NetworkPolicy không tự biết request nào là `/admin`.

Hostname quản trị riêng cũng không tự chặn Admin API qua đường khác. Cần cấu hình proxy/gateway lọc route/path/host phù hợp, hạn chế mạng nguồn quản trị và giữ xác thực/phân quyền mạnh.

Hướng dẫn [Keycloak: Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy) phân biệt cổng server và management, đồng thời mô tả các giới hạn của TLS termination/passthrough. Với passthrough, proxy không giải mã HTTP nên khả năng lọc path khác với proxy kết thúc TLS.

### 4.2. Chặn đường vòng backend

Chỉ cho nguồn proxy/gateway đã được quản lý truy cập listener theo thiết kế. Không công bố thêm NodePort/LoadBalancer/direct route ngoài kiểm soát rồi coi policy ở public ingress đã đủ.

Cần xác minh forwarded headers và địa chỉ nguồn thực sau proxy/NAT. NetworkPolicy, trusted proxy settings và cấu hình làm sạch header giải quyết các phần khác nhau, phải phối hợp.

### 4.3. Management interface

Metrics/health thường có đối tượng truy cập hạn chế. Không đưa cổng management lên public ingress. Cho phép monitoring và những thành phần quản lý thật sự cần theo thiết kế.

Probe có thể xuất phát từ node/kubelet và chịu các quy tắc/ngoại lệ host traffic của nền tảng. Không chặn rồi mở cả node CIDR theo phỏng đoán; thử đúng đường probe và đối chiếu CNI/host policy.

## 5. Mẫu policy cho một tập Pod xác định

Các ví dụ sau mô tả **phía Keycloak** khi bạn tự quản bộ policy. Giả sử Pod server có hai label:

```yaml
app.kubernetes.io/name: keycloak
app.kubernetes.io/instance: learning-sso
```

Thay bằng label thật của tài nguyên triển khai. Nếu dùng Operator, xem phần riêng về policy sinh tự động trước khi áp mô hình này; một allow rộng sẵn có có thể làm kết quả khác dự kiến.

### 5.1. Cô lập cả hai hướng cho đúng tập Pod

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: keycloak-default-deny
  namespace: identity-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: keycloak
      app.kubernetes.io/instance: learning-sso
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

Đây là điểm bắt đầu trong bộ policy đã chuẩn bị đầy đủ, không phải thay đổi nên áp một mình lên production đang chạy. Cần những allow rule phù hợp và quy trình triển khai có kiểm soát.

### 5.2. Cho phép proxy và gateway quản trị tới HTTPS

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: keycloak-https-from-gateways
  namespace: identity-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: keycloak
      app.kubernetes.io/instance: learning-sso
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              component: iam-proxy
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: operations
          podSelector:
            matchLabels:
              component: iam-admin-gateway
      ports:
        - protocol: TCP
          port: 8443
```

Cả hai nguồn đều được tới cổng server trong policy này. Việc public gateway không được chuyển tiếp đường quản trị phải do cấu hình lớp trên thực hiện. Egress của gateway, nếu bị cô lập, cũng phải cho kết nối tới Keycloak.

### 5.3. Cho phép monitoring tới management

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: keycloak-management-from-monitoring
  namespace: identity-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: keycloak
      app.kubernetes.io/instance: learning-sso
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
          podSelector:
            matchLabels:
              component: prometheus
      ports:
        - protocol: TCP
          port: 9000
```

Chỉ áp cổng/label theo cấu hình thật. Nếu một management client khác cần truy cập, thêm peer đủ hẹp theo mục đích, không mở mọi Pod trong mọi namespace.

## 6. Cache/cluster traffic phải giới hạn đúng deployment

### 6.1. Discovery không đồng nghĩa transport đã hoạt động

Trong stack `jdbc-ping` được tài liệu hiện hành mô tả, database phục vụ discovery, còn TCP giữa các instance phục vụ dữ liệu và phát hiện lỗi. Các cổng mặc định được nêu là **7800** cho truyền dữ liệu và **57800** cho failure detection. Xem [Keycloak: Configuring distributed caches — Network Ports](https://www.keycloak.org/server/caching).

Nếu đã thay cổng/stack hoặc dùng một topology khác, ma trận phải đổi tương ứng. Không mở 7800 rồi cho rằng mọi cơ chế clustering đều hoạt động.

### 6.2. Mẫu allow giữa các server cùng tập

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: keycloak-cluster-peers
  namespace: identity-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: keycloak
      app.kubernetes.io/instance: learning-sso
  policyTypes: [Ingress, Egress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: keycloak
              app.kubernetes.io/instance: learning-sso
      ports:
        - protocol: TCP
          port: 7800
        - protocol: TCP
          port: 57800
  egress:
    - to:
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: keycloak
              app.kubernetes.io/instance: learning-sso
      ports:
        - protocol: TCP
          port: 7800
        - protocol: TCP
          port: 57800
```

Peer chỉ có Pod selector trong ví dụ cùng namespace, đồng thời dùng cả tên loại và instance để tránh chọn nhầm một triển khai Keycloak khác.

### 6.3. Policy không thay mã hóa/peer authentication

Giữ transport security theo cấu hình được hỗ trợ. Một Pod có label đúng có thể được tạo bởi người có quyền sửa workload/label, nên label không phải danh tính mật mã tuyệt đối.

Nếu có service mesh, xem tương tác mTLS và đường cluster theo hướng dẫn Keycloak. Đừng tắt TLS hoặc mở toàn namespace để vượt một lỗi handshake chưa xác định.

## 7. Egress tối thiểu: DNS và database trước

### 7.1. Ví dụ cho DNS và DB chạy trong cluster

Giả sử DNS là những Pod `k8s-app: kube-dns` trong `kube-system`, còn DB là tập Pod được quản lý trong namespace `data`. Đây là giả định cần kiểm tra; NodeLocal DNS/host-networking có thể có đường khác.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: keycloak-egress-dns-db
  namespace: identity-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: keycloak
      app.kubernetes.io/instance: learning-sso
  policyTypes: [Egress]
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
              component: postgres
              database-cluster: identity-prod
      ports:
        - protocol: TCP
          port: 5432
```

Cả UDP và TCP DNS cần được đánh giá theo resolver thực; không chỉ thử một truy vấn ngắn rồi bỏ TCP. Phía DB cũng cần ingress policy cho đúng nguồn nếu nó đang bị cô lập.

### 7.2. Database ngoài cluster

Với DB ngoài cluster, có thể dùng IP/CIDR được quản lý hoặc cơ chế egress phù hợp nền tảng. Phải tính endpoint writer, failover, IPv4/IPv6 và địa chỉ có thể thay đổi.

Không lấy một IP DNS vừa trả về rồi hardcode vĩnh viễn mà không có quy trình cập nhật. Cũng không dùng `0.0.0.0/0` tới cổng DB như thay thế cho kiểm kê.

`ipBlock` và Service/NAT có thể được nhìn ở những điểm khác nhau tùy CNI/hạ tầng. Dùng flow evidence để kiểm tra địa chỉ thực tại điểm policy áp dụng, không suy từ IP hiển thị ở một phía.

## 8. Egress tới IdP, LDAP, SMTP và hệ thống phụ trợ

### 8.1. Không phải mở 443 là xong

IdP ngoài có thể dùng discovery, JWKS, token/userinfo và các endpoint khác. SMTP token-based authentication có thể cần thêm HTTPS tới nhà cung cấp token. LDAP failover có thể gồm nhiều server.

Lập danh sách theo tính năng đang bật, đúng host/port và vòng đời endpoint. Nếu có tracing, event listener hoặc kho secret API, xác định chính workload nào tạo kết nối.

### 8.2. NetworkPolicy chuẩn không có FQDN selector

Không thêm field tự nghĩ như `toHostnames` vào policy chuẩn. Nếu CNI hỗ trợ FQDN hoặc dùng egress gateway, đó là khả năng riêng phải được cài, cấu hình và kiểm thử theo tài liệu của giải pháp.

Với dịch vụ dùng IP động/CDN, cần phương án có chủ sở hữu để giữ policy đồng bộ. Một IP có thể phục vụ nhiều hostname; allow IP/443 không thay TLS hostname verification và kiểm soát URL mà Keycloak được phép dùng.

### 8.3. DNS allow không tự giới hạn được mọi đích

Cho Pod truy vấn DNS giúp nó phân giải tên, nhưng không có nghĩa egress chỉ tới những tên bạn muốn. Policy tới đích vẫn cần giới hạn riêng.

Nếu workload bị xâm phạm có quyền đổi cấu hình endpoint hoặc gửi dữ liệu tới một host khác trên cùng dải được mở, chỉ DNS không ngăn được. Giảm quyền cấu hình, xác minh TLS và kiểm soát egress theo nhiều lớp.

### 8.4. Kubernetes API và metadata endpoint

Chỉ cho Pod Keycloak gọi Kubernetes API hoặc dịch vụ identity/metadata khi có nhu cầu và cơ chế được hỗ trợ. Operator/controller cần đường riêng không phải lý do cấp cùng đường cho tất cả Pod.

Mạng policy chuẩn có giới hạn với host/node traffic theo nền tảng. Nếu yêu cầu chặn metadata hoặc bảo vệ node, xác định cơ chế CNI/host firewall/cloud policy phù hợp, không mặc định một rule Pod đã giải quyết mọi trường hợp.

## 9. Khi Operator sinh NetworkPolicy

### 9.1. Đọc policy thực tế, không chỉ CR nguồn

Keycloak Operator hiện hành có chức năng tạo policy và cấu hình nguồn cho các endpoint qua `spec.networkPolicy`. Hướng dẫn lưu ý mặc định một số endpoint HTTP(S)/management có thể cho phép từ mọi nguồn. Xem [Keycloak Operator: Advanced configuration — Network Policies](https://www.keycloak.org/operator/advanced-configuration).

Vì policy chuẩn cộng dồn, thêm default-deny thủ công không thu hẹp được một allow-all khác đang chọn cùng Pod. Cần thay nguồn policy rộng ở đúng chủ thể quản lý, không chỉ chồng thêm YAML.

### 9.2. Chọn một mô hình quản lý rõ

Có thể dùng khả năng Operator để quản lý ingress policy theo field hỗ trợ và bổ sung phần cần thiết theo kiến trúc. Hoặc chọn tự quản bộ policy khi quy trình/phiên bản cho phép, xử lý policy do Operator sinh theo cách được hỗ trợ.

Đừng xóa tay object rồi để Operator tạo lại. Đừng sửa tài nguyên sinh ra rồi nghĩ thay đổi đã được phiên bản hóa. Ghi ai sở hữu policy nào và kiểm tra tổng quyền allow sau reconcile.

Egress thường cần phân tích riêng; không suy từ tên chức năng NetworkPolicy của Operator rằng mọi dependency đã được hạn chế đúng mục đích.

## 10. Kiểm chứng trước và sau triển khai

### 10.1. Kiểm tra selector và đường nguồn

Các lệnh chỉ đọc hữu ích:

```bash
kubectl -n identity-prod get pods -o wide --show-labels
kubectl -n identity-prod get networkpolicy
kubectl -n identity-prod describe networkpolicy
```

Chúng giúp xem đối tượng/ý định, chưa chứng minh CNI đã chặn đúng. Cần kiểm tra namespace labels, source Pod, Service targetPort, proxy/NAT và flow logs của hạ tầng khi có.

Không dùng một Pod debug có label khác hẳn để kết luận egress của Keycloak. Nguồn thử phải mô phỏng đúng phạm vi policy, đồng thời không được cấp secret thật không cần thiết.

### 10.2. Ma trận positive và negative

| Nguồn/thao tác thử | Kết quả mong đợi |
|---|---|
| Public proxy đúng → HTTPS | Kết nối và flow được phép hoạt động |
| Pod bất kỳ namespace khác → HTTPS backend | Bị chặn theo thiết kế |
| Public đường dẫn quản trị | Bị chặn/giới hạn ở lớp proxy và quyền phù hợp, không chỉ policy L4 |
| Gateway quản trị đúng | Tới được backend và vẫn phải xác thực/phân quyền |
| Monitoring đúng → management | Được phép |
| Pod không thuộc monitoring → management | Bị chặn theo thiết kế |
| Peer cùng deployment → cluster ports | Membership/state hoạt động |
| Peer deployment khác → cluster ports | Bị chặn |
| Keycloak → DNS/DB đúng | Truy vấn/kết nối mới hoạt động với TLS đúng |
| Keycloak → đích ngoài danh sách | Bị chặn |
| IdP/LDAP/SMTP và failover hợp lệ | Các flow mới hoạt động |
| Truy cập vòng qua Service/NodePort/Pod IP | Không vượt ranh giới đã thiết kế |
| Pod mới/reconcile/rollout | Policy chọn đúng, không chỉ Pod cũ hoạt động |

Đo cả việc bị chặn bởi network và bị từ chối bởi TLS/authentication. HTTP 401 không chứng minh network đã chặn; TCP timeout cũng chưa khẳng định do policy nếu DNS/routing/listener đang sai.

### 10.3. Kiểm tra kết nối mới

Existing connection có thể có hành vi khác khi policy được cập nhật tùy implementation. Tạo kết nối mới và thử Pod mới để xác nhận boundary hiện hành.

Với pool DB hoặc HTTP, request thành công trên socket cũ không đủ. Với cluster, một membership ban đầu chưa chứng minh failure detection/rejoin sau thay đổi còn hoạt động.

## 11. Phát hành và xử lý sự cố

### 11.1. Triển khai có đường phục hồi

Chuẩn bị ma trận allow trước, thử trong môi trường đại diện và xác định cách rollback qua kênh quản trị còn sử dụng được. Không áp default-deny một mình rồi mở lại mọi thứ khi login lỗi.

Nếu công cụ hỗ trợ quan sát/shadow policy, có thể dùng để tìm dependency; cần hiểu đó là tính năng riêng, không mặc định của API chuẩn. Review dữ liệu quan sát để tránh hợp thức hóa các kết nối lạm dụng đang tồn tại.

### 11.2. Phân loại lỗi

| Triệu chứng | Điểm cần kiểm tra |
|---|---|
| Keycloak không start | DNS, DB egress/ingress, nguồn secret và policy được chọn |
| Login local được, IdP ngoài lỗi | Đường HTTPS ngoài, DNS, egress gateway và TLS |
| Cluster chỉ thấy một node | Discovery DB, data port, failure-detection port, labels và địa chỉ quảng bá |
| Metrics mất | Nguồn monitoring, port/interface, TLS/mTLS và policy cả hai chiều |
| Chỉ Pod mới lỗi | Label, IP/zone/route, config/secret và kết nối mới |
| Rule deny không có tác dụng | CNI, policy allow khác, host traffic hoặc selector không khớp |
| Admin vẫn truy cập từ public | Kiểm soát HTTP path/host chưa có hoặc đường vòng backend |

Không sửa lỗi mạng bằng cách tắt TLS verification, đổi issuer hoặc bỏ xác thực. Không mở toàn Internet rồi quên thu hẹp. Nếu cần ngoại lệ khẩn cấp, đặt phạm vi, chủ sở hữu và hạn xử lý rõ trong quy trình thay đổi.

## 12. Bài tập áp dụng

Một nhóm thêm default-deny cho Pod Keycloak nhưng vẫn thấy Pod khác gọi HTTPS được. Họ cũng gặp hiện tượng cluster không ổn định và email khôi phục lỗi. Cấu hình hiện có:

- Operator vẫn sinh một policy cho phép HTTPS từ mọi nguồn.
- Chỉ mở cổng cluster 7800, bỏ cổng phát hiện lỗi của stack đang dùng.
- DNS chỉ được thử bằng một truy vấn UDP ngắn.
- SMTP cần một endpoint lấy token HTTPS chưa được kiểm kê.
- Họ cho rằng hostname admin riêng đã ngăn `/admin` qua public proxy.

**Yêu cầu:** giải thích các khoảng trống và lập kế hoạch sửa.

**Hướng phân tích:**

1. Policy cộng dồn nên default-deny không phủ định allow rộng của Operator. Sửa đúng nguồn quản lý và kiểm tra lại tổng policy.
2. Đối chiếu stack/release/cổng thực; cho phép đúng peer và mọi cổng cần thiết, không mở toàn namespace chỉ để cluster lên.
3. Kiểm tra resolver thật, TCP/UDP và đường NodeLocal nếu có; DNS thành công chưa chứng minh egress tới dịch vụ đích.
4. Bổ sung dependency SMTP token endpoint, giới hạn đích và giữ TLS xác minh đúng.
5. Cấu hình proxy/access policy cho đường quản trị, chặn backend bypass và thử từ nguồn không được phép. NetworkPolicy chuẩn không tự lọc `/admin` trên 8443.
6. Thử kết nối mới, Pod mới, cluster rejoin và flow khôi phục email trước khi đóng thay đổi.

Mẫu hồ sơ policy:

```text
Release, Operator/CNI và topology:
Pod/namespace labels áp dụng:
Ma trận nguồn-đích-port-giao thức-mục đích:
Policy do các controller quản lý và tổng quyền allow:
Public/admin/management route controls:
Cluster/discovery/failure-detection paths:
DNS, DB, IdP, LDAP, SMTP và dependency phụ trợ:
Địa chỉ động/FQDN/egress gateway và chủ sở hữu:
Positive/negative tests và bằng chứng CNI:
Rollout/reconcile/failover/Pod mới:
Ngoại lệ, rollback và ngày rà soát:
```

Network policy tốt tạo ranh giới kết nối có thể kiểm chứng, đồng thời giữ đủ đường cho quản trị, clustering và phụ thuộc hợp lệ. Nó hiệu quả khi đi cùng TLS, nguồn proxy đáng tin, quyền workload và kiểm soát giao thức; một manifest deny riêng lẻ không thay thế việc hiểu toàn bộ đường mạng.
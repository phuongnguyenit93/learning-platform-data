# NetworkPolicy và yêu cầu hỗ trợ từ CNI

> **Bối cảnh:** Bài học thuộc chương **Bảo vệ Pod** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container xuyên suốt build, phân phối và chạy workload, từ image design, vulnerability scanning, SBOM, registry protection đến Linux privilege, secrets, Kubernetes policy, runtime monitoring và incident response. Bài tập trung vào cách dùng **Kubernetes NetworkPolicy** để giới hạn lưu lượng vào/ra Pod, đồng thời xác định vì sao chính sách chỉ có hiệu lực khi network implementation/CNI trong cluster hỗ trợ và thực thi nó.

**Nguyên tắc quan trọng:** Một resource `NetworkPolicy` được API server chấp nhận **không đồng nghĩa lưu lượng đã bị chặn**. Kubernetes định nghĩa API và semantics của NetworkPolicy; dataplane/network plugin phải triển khai enforcement. Nếu CNI hoặc network provider không hỗ trợ NetworkPolicy, việc tạo policy có thể không gây ra bất kỳ thay đổi mạng nào. Thiết kế an toàn phải xác minh đồng thời **policy đúng, CNI hỗ trợ, policy được áp dụng trên node, và phép thử allowed/denied thực tế đạt**.

> **Phạm vi an toàn:** Ví dụ namespace, IP, domain, labels, image và service trong bài là dữ liệu minh họa. Chỉ thử trên cluster sandbox được cấp quyền. Không áp default-deny trực tiếp vào namespace production nếu chưa lập inventory dependencies, có canary/rollback và xác nhận đường quản trị/monitoring. Không dùng `0.0.0.0/0` hoặc `::/0` làm workaround khi không hiểu traffic path.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích NetworkPolicy kiểm soát **L3/L4 traffic** tới/từ Pod và những gì policy chuẩn không kiểm soát.
2. Hiểu semantics **default allow**, **ingress/egress isolation**, **allow rules cộng dồn (additive)** và không có deny/priority rule trong API NetworkPolicy chuẩn.
3. Viết policy chọn Pod bằng `podSelector`, `namespaceSelector`, kết hợp selectors, `ipBlock`, ports và protocols.
4. Thiết kế default-deny ingress/egress và allowlist theo namespace, app labels, DNS, backend/API và external dependencies.
5. Phân biệt traffic giữa Pod, Service, node, hostNetwork Pod, LoadBalancer/NodePort và external IP; hiểu NAT/connection tracking có thể ảnh hưởng quan sát peer.
6. Giải thích CNI/network provider cần hỗ trợ NetworkPolicy enforcement; phân biệt CNI plugin, IPAM, dataplane, policy engine và service mesh.
7. Kiểm tra feature support/version/installation mode của Calico, Cilium, Antrea hoặc cloud-managed CNI mà cluster đang dùng.
8. Nhận diện giới hạn chuẩn như FQDN filtering, HTTP path/user identity, host traffic và một số protocol/feature phụ thuộc implementation.
9. Triển khai policy theo từng bước, quan sát policy propagation, logs/flow records và xử lý sự cố mà không mở rộng quyền quá mức.
10. Viết negative tests chứng minh traffic ngoài allowlist bị chặn và positive tests chứng minh ứng dụng vẫn hoạt động.
11. Tích hợp NetworkPolicy với Pod Security, service identity, mTLS, ingress controller, egress gateway, DNS và runtime monitoring.
12. Lập checklist, runbook và evidence để nghiệm thu chính sách mạng cho workload container.

## 2. Tình huống mở đầu: API đã có policy nhưng Pod vẫn truy cập được

Một team tạo policy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Họ kỳ vọng mọi Pod trong namespace `orders` bị chặn toàn bộ ingress và egress. Lệnh `kubectl apply` trả về thành công, resource xuất hiện trong `kubectl get networkpolicy`, nhưng Pod vẫn kết nối được tới workload khác và internet.

**Có thể có nhiều nguyên nhân:**

- CNI/network provider không triển khai Kubernetes NetworkPolicy.
- Cluster đang dùng một network mode/feature configuration không bật policy enforcement.
- Policy selector không khớp Pod thực tế hoặc Pod chạy ở namespace khác.
- Test đi qua đường traffic không được implementation xử lý như dự kiến (hostNetwork, node-local, host endpoint, NAT).
- Có policy khác allow traffic (NetworkPolicy chuẩn cộng dồn allow rules).
- Flow cũ/conntrack/policy propagation làm kết quả quan sát chưa cập nhật như mong đợi.

**Không thể kết luận chỉ từ `kubectl apply` rằng firewall đã hoạt động.** Phải xác định CNI, feature mode, effective labels/selectors, rồi test từ các nguồn được kiểm soát.

## 3. Mô hình traffic và vị trí NetworkPolicy

~~~mermaid
flowchart LR
  SRC["Source Pod / External Client"] --> IN["Node network / CNI dataplane"]
  IN --> NPIN["Destination Pod ingress policy"]
  NPIN --> APP["Application container"]
  APP --> NPOUT["Source Pod egress policy"]
  NPOUT --> CNI["CNI / routing / service dataplane"]
  CNI --> DST["Destination Pod / External service"]
  DNS["DNS resolver / CoreDNS / NodeLocal DNS"] --> APP
  NPIN -. "Policy API alone does not enforce" .-> API["Kubernetes NetworkPolicy object"]
  API -. "plugin must implement" .-> CNI
~~~

### 3.1. NetworkPolicy là gì?

`NetworkPolicy` là Kubernetes API resource trong `networking.k8s.io/v1`, dùng để xác định **Pod nào được cô lập ingress và/hoặc egress**, rồi khai báo các peer/ports được phép. Policy được áp dụng theo namespace và chọn Pods bằng labels.

### 3.2. NetworkPolicy chuẩn kiểm soát điều gì?

- **Ingress:** Lưu lượng đi vào Pod được chọn, theo source peers và destination ports.
- **Egress:** Lưu lượng đi ra từ Pod được chọn, theo destination peers và destination ports.
- **Peer:** Pod selectors, namespace selectors hoặc IP blocks.
- **Port/protocol:** Chủ yếu TCP, UDP, SCTP theo API/implementation support.

### 3.3. NetworkPolicy chuẩn không phải firewall tổng quát

NetworkPolicy chuẩn **không định nghĩa**:

- HTTP URL/path, method, header, JWT claim hoặc user identity.
- FQDN/domain allowlist trong API chuẩn.
- TLS/mTLS encryption hoặc xác minh service identity.
- Quy tắc dựa trên process/container bên trong Pod.
- Chính sách host firewall toàn node cho mọi tiến trình.
- Một deny rule/priority order tùy ý như một số firewall vendor.
- Bảo vệ dữ liệu đã được app đọc hoặc chống exfiltration ở tầng application.

Muốn kiểm soát L7, FQDN, host endpoint, identity-aware access hoặc policy priority, cần giải pháp bổ sung như service mesh, API gateway, egress proxy, host firewall hoặc vendor-specific network policy. Những tính năng đó có semantics riêng và không nên gán cho Kubernetes NetworkPolicy chuẩn.

## 4. CNI: điều kiện bắt buộc để NetworkPolicy có hiệu lực

### 4.1. CNI làm gì?

**Container Network Interface (CNI)** là một chuẩn giao tiếp/plugin ecosystem để cấu hình network connectivity cho container workloads. Một triển khai mạng Kubernetes thường gồm các thành phần như:

- CNI plugin và node agent: gắn network interface/endpoint cho Pod.
- IPAM: cấp/quản lý Pod IP.
- Routing/overlay/underlay dataplane: đưa packet tới đúng node/Pod.
- Service load balancing: iptables/IPVS/eBPF hoặc cơ chế tương đương.
- Network policy engine/dataplane: thực thi allow/deny theo Kubernetes NetworkPolicy hoặc policy API riêng.
- Observability: flow logs, counters, policy verdicts và metrics.

**Không phải cứ cluster dùng một plugin CNI là mặc nhiên hỗ trợ mọi NetworkPolicy feature.** Cần xem đúng network provider, version, mode, node agent, policy controller và các tính năng được bật.

### 4.2. API server không phải packet filter

Kubernetes API server lưu trữ/validate NetworkPolicy object. Controller/plugin theo dõi object, chuyển policy thành rules trong dataplane. Packet thực tế thường được xử lý ở node/host network stack, eBPF dataplane, iptables/nftables hoặc cơ chế provider-specific.

~~~text
kubectl apply NetworkPolicy
          |
          v
Kubernetes API stores desired policy
          |
          v
CNI / policy controller watches object
          |
          v
Node agents program dataplane
          |
          v
Packet matches effective policy -> allow / drop
~~~

Nếu plugin không theo dõi hoặc không implement NetworkPolicy, object vẫn có thể tồn tại trong API mà traffic không bị giới hạn.

### 4.3. CNI spec và Kubernetes NetworkPolicy là hai lớp

CNI specification tập trung vào việc plugin tạo/cấu hình network attachment; Kubernetes NetworkPolicy API có semantics riêng. Không nên hiểu rằng **mọi CNI plugin theo spec đều bắt buộc implement NetworkPolicy**. NetworkPolicy support đến từ plugin/provider và cấu hình tích hợp.

### 4.4. Những câu hỏi phải trả lời trước khi viết policy

1. Cluster đang dùng network provider/CNI nào, version nào?
2. NetworkPolicy enforcement có được bật không, ở node/cluster mode nào?
3. Plugin hỗ trợ Kubernetes `networking.k8s.io/v1` NetworkPolicy hay chỉ vendor-specific CRD?
4. Có hỗ trợ ingress, egress, namespace/pod selectors, IPBlock, SCTP, `endPort` không?
5. HostNetwork Pods, node traffic, LoadBalancer/NodePort, external traffic và NAT được xử lý thế nào?
6. Có công cụ xem policy verdict/flow logs và xác nhận policy đã được lập trình trên node không?
7. Khi agent/plugin down hoặc node mới join, policy được khôi phục ra sao?

### 4.5. Ví dụ các implementation

| Network implementation | NetworkPolicy support | Điều cần xác minh |
|---|---|---|
| **Calico** | Hỗ trợ Kubernetes NetworkPolicy và có policy APIs riêng | Dataplane mode, Felix/node agent, eBPF/iptables, feature/version |
| **Cilium** | Hỗ trợ Kubernetes NetworkPolicy và CiliumNetworkPolicy/Clusterwide policy mở rộng | Cilium mode, kube-proxy replacement, identity/host policies và version |
| **Antrea** | Hỗ trợ Kubernetes NetworkPolicy và Antrea-specific policies | Agent/controller health, feature gates, version và traffic scope |
| **Cloud-managed CNI** | Tùy cloud provider, add-on, dataplane và cluster version | Có cần enable policy add-on/agent, node restart hoặc node pool mới không |
| **Plugin chỉ cung cấp Pod networking/IPAM** | Có thể không enforce NetworkPolicy | Phải thêm plugin/policy engine tương thích hoặc thay đổi network provider |

Ví dụ này là nhóm implementation, **không phải cam kết support đồng nhất ở mọi version/edition**. Một số plugin có thể chạy song song với CNI/IPAM khác hoặc cần cấu hình riêng. Đọc docs chính thức đúng version trước khi thay dataplane production.

### 4.6. Flannel và policy enforcement

Flannel thường được dùng để cung cấp Pod networking/overlay, nhưng **Flannel một mình không nên được coi là NetworkPolicy enforcement engine**. Một số triển khai ghép Flannel với Calico hoặc policy engine khác. Khi inventory thấy Flannel, cần xác định có thành phần enforcement riêng đang hoạt động hay không; không kết luận chỉ từ tên CNI.

## 5. Semantics cơ bản: mặc định cho phép, cô lập khi được chọn

### 5.1. Mặc định

Trong một namespace không có NetworkPolicy chọn Pod, Kubernetes NetworkPolicy model mặc định cho phép traffic ingress và egress của Pod đó (trừ các lớp network controls khác của cluster).

Một Pod trở thành **ingress-isolated** khi có ít nhất một policy áp dụng lên nó với `policyTypes: [Ingress]`. Tương tự, Pod trở thành **egress-isolated** khi có ít nhất một policy áp dụng với `policyTypes: [Egress]`.

### 5.2. Policy áp dụng theo Pod selector

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-api-ingress
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress: []
~~~

Policy này chọn Pods có label `app=orders-api` trong namespace `orders` và cô lập ingress; vì không có ingress allow rules, không Pod source nào được cho phép bởi policy ingress này. Kết quả còn chịu semantics của các NetworkPolicies khác (allow rules được cộng dồn).

### 5.3. Ingress và egress isolation độc lập

| Policy type áp dụng lên Pod | Điều bị cô lập |
|---|---|
| `Ingress` | Connections đi vào Pod |
| `Egress` | Connections đi ra từ Pod |
| Cả hai | Cả traffic vào và ra |
| Không có policy chọn Pod | Mặc định allow theo NetworkPolicy model |

Nếu Pod chỉ được chọn bởi policy ingress, egress vẫn có thể được phép theo mặc định. Không suy luận một policy ingress deny đã chặn outbound.

### 5.4. Default deny toàn namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

`podSelector: {}` chọn mọi Pod trong **namespace `orders`**. Policy này không có rules nên cô lập cả ingress và egress của các Pod được chọn. Nó có thể chặn DNS, metrics, service dependencies, webhook calls, external APIs và control/monitoring traffic của ứng dụng. Chỉ áp sau khi có allowlist, test, owner và rollback.

### 5.5. Allow rules được cộng dồn

NetworkPolicy chuẩn có **additive allow semantics**. Nếu một Pod bị cô lập, các connections được phép là hợp của những connections mà mọi NetworkPolicies chọn Pod đó cho phép. Không có thứ tự “policy đầu tiên thắng” hay deny rule trong API chuẩn.

~~~text
Pod selected by:
  Policy A: allow ingress from frontend
  Policy B: allow ingress from monitoring
Effective allowed ingress = frontend UNION monitoring
Other sources = denied (if ingress isolated)
~~~

Nếu Policy A cho phép traffic từ một nguồn và Policy B cố “deny” cùng nguồn đó bằng cách bỏ khỏi allowlist, B không thể phủ định quyền đã được A cho phép. Muốn thay đổi phải sửa/gỡ allow policy tạo ra quyền đó, hoặc dùng policy engine có semantics riêng đã được tài liệu hóa.

## 6. Pod selector, namespace selector và cách ghép điều kiện

### 6.1. `podSelector`

`podSelector` chọn Pods trong **cùng namespace với NetworkPolicy**:

~~~yaml
podSelector:
  matchLabels:
    app: orders-api
    tier: backend
~~~

Các labels trong một `matchLabels` map được kết hợp theo **AND**: Pod phải có `app=orders-api` **và** `tier=backend`.

### 6.2. `namespaceSelector`

~~~yaml
namespaceSelector:
  matchLabels:
    team: orders
    environment: production
~~~

Selector này chọn namespaces có đủ hai labels trên. Nó không tự chọn một app cụ thể bên trong namespace đó; nếu peer chỉ có namespace selector, mọi Pods phù hợp trong các namespace được chọn là peers theo semantics của NetworkPolicy.

### 6.3. Ghép namespace và pod selectors trong cùng peer

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        team: frontend
    podSelector:
      matchLabels:
        app: web
~~~

Hai selectors nằm trong **cùng một peer item** được kết hợp theo **AND**: chỉ Pod `app=web` bên trong namespace `team=frontend` được chọn.

### 6.4. Hai peer items riêng biệt là OR

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        team: frontend
  - podSelector:
      matchLabels:
        role: metrics
~~~

Hai phần tử trong danh sách `from` là hai peer alternatives (OR): cho phép Pods từ namespace frontend **hoặc** Pods `role=metrics` trong namespace policy. Người viết YAML thường nhầm việc tách selector thành hai phần tử với việc ghép chúng trong một phần tử; kết quả có thể mở rộng traffic hơn dự kiến.

### 6.5. Empty selectors

| Selector | Ý nghĩa |
|---|---|
| `spec.podSelector: {}` | Chọn mọi Pods trong namespace của policy |
| `namespaceSelector: {}` trong peer | Chọn mọi namespaces |
| `podSelector: {}` trong peer, không có namespace selector | Chọn mọi Pods trong namespace của policy |
| Namespace + Pod selector cùng peer | Chọn Pods match trong namespaces match |

Đọc YAML kỹ và viết test bằng labels thực tế. `podSelector: {}` ở **spec** không giống `podSelector: {}` trong một **peer** khi có/không có namespace selector.

### 6.6. Labels là một phần của security boundary

Nếu một actor có quyền patch labels trên Pod hoặc namespace, họ có thể làm policy selectors đổi đối tượng áp dụng. Namespace labels như `team`, `environment`, `trust-zone` phải được quản trị; Pod labels có security meaning cần được bảo vệ qua RBAC/admission. Không dùng một label do workload tự kiểm soát làm bằng chứng duy nhất của trust.

## 7. Ingress: chỉ cho phép đúng nguồn tới đúng Pod

### 7.1. Ví dụ frontend → orders API

Giả định:

| Thành phần | Namespace | Labels | Port |
|---|---|---|---|
| Web frontend | `frontend` | `app=web` | TCP 8443 |
| Orders API | `orders` | `app=orders-api` | TCP 8080 |
| Monitoring | `observability` | `app=prometheus` | TCP 9090 |

Policy dưới đây chỉ cho phép frontend và monitoring truy cập đúng các port đã nêu trên orders API:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-ingress
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: frontend
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: observability
          podSelector:
            matchLabels:
              app: prometheus
      ports:
        - protocol: TCP
          port: 9090
~~~

`kubernetes.io/metadata.name` là label namespace được Kubernetes gắn tự động ở các phiên bản hỗ trợ hiện hành; cần xác minh cluster version. Có thể dùng label namespace do platform quản trị như `team=frontend`, miễn RBAC/admission bảo vệ labels đó.

### 7.2. Cách đọc một rule

- `podSelector` trong `spec`: Pod **đích** chịu policy.
- `from`: source peers được phép vào Pod đích.
- `ports`: destination port/protocol trên Pod đích.
- Mỗi phần tử trong `ingress` là một rule; các rule được OR.
- Các phần tử trong `from` cũng là peer alternatives; selectors trong **cùng một peer object** kết hợp AND.

Nếu bỏ `from`, rule cho phép tất cả sources (nhưng vẫn giới hạn theo ports nếu có). Nếu bỏ `ports`, rule cho phép mọi ports từ peer được chỉ định. Không bỏ trường nào chỉ vì “để mặc định” khi yêu cầu là allowlist chặt.

### 7.3. Cho phép ingress từ cùng namespace

~~~yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            app: trusted-worker
    ports:
      - protocol: TCP
        port: 8080
~~~

Vì chỉ có `podSelector` trong peer, policy cho phép Pods có label `app=trusted-worker` **trong namespace `orders`** (namespace của policy). Nó không chọn cùng label trên toàn cluster.

### 7.4. Cho phép ingress từ nhiều namespace

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access-to-orders: "true"
    ports:
      - protocol: TCP
        port: 8080
~~~

Policy này cho phép **mọi Pod** trong namespace có label `access-to-orders=true` truy cập port 8080. Nếu chỉ một app cụ thể được phép, thêm `podSelector` trong cùng peer object để thu hẹp.

### 7.5. Không để namespace label thành “cửa hậu”

Nếu developer có quyền gắn label `access-to-orders=true` lên namespace của họ, họ có thể tự đưa toàn namespace vào allowlist. Các labels quyết định trust zone cần được thay đổi bởi platform/security administrators; kiểm soát `patch/update namespaces` và admission policy. Tạo namespace label governance giống quản lý firewall rule.

## 8. Egress: giới hạn nơi Pod được kết nối ra

### 8.1. Ví dụ orders API chỉ được gọi database và DNS

Giả định database Pod ở namespace `data` có labels `app=orders-db`, port TCP 5432; DNS service có thể là CoreDNS trong namespace `kube-system`. Policy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-egress
  namespace: orders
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
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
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

Đây là ví dụ cần chỉnh theo cluster thật: CoreDNS namespace/labels có thể khác; NodeLocal DNSCache có thể thay đổi đường đi. Không giả định mọi cluster có selector `k8s-app=kube-dns` hoặc DNS traffic luôn đi tới CoreDNS Pod.

### 8.2. DNS thường cần cả UDP và TCP

DNS thường dùng UDP 53 nhưng có thể dùng TCP 53 (ví dụ response lớn/truncation, một số resolver behavior). Chỉ allow UDP có thể gây lỗi khó hiểu. Nếu cluster dùng DNS-over-TLS/HTTPS, node-local cache hoặc custom resolver, port/destination khác và cần thiết kế theo đúng resolver path.

### 8.3. Default-deny egress có thể làm workload “mất mạng”

Khi một Pod bị egress-isolated, chỉ những destinations/ports được allow bởi các policy chọn nó mới được đi ra. Dependencies thường bị quên:

- DNS resolver.
- Database/cache/message broker.
- Internal APIs và service discovery.
- Object storage/secrets/identity endpoints.
- Telemetry, metrics, tracing, log collectors.
- Webhook, license server, update/config endpoints.
- Proxy, egress gateway hoặc service mesh control plane.

Inventory dependencies từ application traces/flow logs và test trước khi enforce.

### 8.4. Default deny egress độc lập ingress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Egress
~~~

Policy này chỉ cô lập egress của Pods trong namespace `orders`. Ingress vẫn theo policy ingress khác hoặc mặc định allow. Nếu muốn cả hai, khai báo cả hai policy types (hoặc dùng policy default-deny-all ở Mục 5).

### 8.5. Egress tới external API

NetworkPolicy chuẩn không có FQDN peer. `ipBlock` chỉ cho CIDR IP. Với external API có IP động/CDN, allowlist CIDR có thể quá rộng hoặc dễ lỗi khi IP thay đổi. Các lựa chọn:

1. Egress proxy/gateway có FQDN policy và TLS validation.
2. Vendor-specific FQDN policy nếu plugin hỗ trợ và có version/semantics rõ.
3. Cloud firewall/security group/NAT gateway controls kết hợp NetworkPolicy.
4. Private endpoint/service endpoint để giảm public egress.

Không dùng `0.0.0.0/0:443` để né DNS/FQDN issues trừ khi đây là quyết định có risk acceptance rõ.

## 9. ipBlock: allow CIDR và những bẫy NAT

### 9.1. Ví dụ allow egress tới một CIDR external

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-partner-api
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-exporter
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 203.0.113.16/28
            except:
              - 203.0.113.24/32
      ports:
        - protocol: TCP
          port: 443
~~~

`203.0.113.0/24` là TEST-NET-3 dành cho tài liệu, không phải partner endpoint thật. `except` phải nằm trong CIDR đã khai báo. Rule trên cho phép TCP 443 tới dải mẫu, trừ một IP bị loại.

### 9.2. Peer chỉ chọn một loại

Một peer trong NetworkPolicy chuẩn là một trong:

- `podSelector` (có thể đi cùng `namespaceSelector`).
- `namespaceSelector`.
- `ipBlock`.

Không ghép `ipBlock` với `podSelector`/`namespaceSelector` trong cùng peer object như một phép AND. Muốn biểu diễn điều kiện khác, dùng các peer/rules phù hợp hoặc policy extension có semantics rõ.

### 9.3. NAT làm thay đổi IP được nhìn thấy

Trong Kubernetes Service, NodePort, LoadBalancer, SNAT/DNAT và cloud networking, địa chỉ source/destination mà policy engine nhìn thấy có thể phụ thuộc **thời điểm policy được thực thi so với NAT** và CNI dataplane. Vì vậy `ipBlock` áp cho external client/source không phải lúc nào cũng khớp IP bạn nhìn thấy ở application logs.

Khi test:

1. Xác định đường request: external LB → node → Service → Pod hay Pod → egress NAT → Internet.
2. Xác định CNI xử lý policy trước/sau Service DNAT/SNAT theo docs.
3. Quan sát flow logs ở policy dataplane và application.
4. Thử source IP trong sandbox từ đúng network path.

### 9.4. Không dùng ipBlock để thay Pod selectors nội bộ

Pod IP có thể thay đổi khi reschedule/restart; IP range của Pods có thể bị NAT hoặc overlap. Đối với Pod-to-Pod communication trong cluster, ưu tiên `podSelector`/`namespaceSelector` để biểu đạt workload identity qua labels. `ipBlock` phù hợp hơn với các CIDR external ổn định đã được quản trị, nhưng vẫn cần kiểm tra NAT.

### 9.5. Egress tới Service ClusterIP

Một Pod thường gọi Service DNS name/ClusterIP; kube-proxy hoặc dataplane chuyển request tới endpoint Pod. Policy enforcement có thể thấy địa chỉ trước/sau Service translation tùy implementation. Với internal service, allow bằng selectors của **Pod đích** thường dễ bảo trì hơn allow một ClusterIP có thể thay đổi; với external IP block, cần NAT-aware testing.

## 10. Ports, protocols, named ports và port ranges

### 10.1. Numeric ports là lựa chọn dễ dự đoán

~~~yaml
ports:
  - protocol: TCP
    port: 8443
  - protocol: UDP
    port: 5353
~~~

Nếu bỏ `protocol`, mặc định là TCP theo API. Để policy rõ và review dễ, ghi protocol tường minh. Port trong ingress rule là destination port của Pod được chọn; trong egress rule là destination port của peer.

### 10.2. Named ports

NetworkPolicy có thể dùng named port tương ứng với container port được khai báo trong Pod, tùy protocol/implementation support. Ví dụ:

~~~yaml
# Trong Pod spec (fragment)
containers:
  - name: api
    ports:
      - name: https-api
        containerPort: 8443
        protocol: TCP
~~~

Policy có thể tham chiếu `port: https-api` trong port rule. Tên port phải tồn tại và tương thích với protocol; với egress tới nhiều peers khác nhau, named-port resolution có thể phụ thuộc Pod endpoints. **Numeric ports thường dễ portable hơn** khi troubleshooting.

### 10.3. endPort

~~~yaml
ports:
  - protocol: TCP
    port: 32000
    endPort: 32010
~~~

Ví dụ này yêu cầu cho phép TCP destination ports 32000–32010. `port` phải là số khi dùng `endPort`; `endPort` không được nhỏ hơn `port`. Cả hai phải dùng cùng protocol. CNI cần hỗ trợ port ranges; kiểm tra Kubernetes version/feature support và plugin trước khi dựa vào nó.

### 10.4. Protocol support

API chuẩn có protocol TCP, UDP và SCTP theo Kubernetes API/version. Tuy nhiên không phải CNI/provider nào cũng implement mọi protocol/feature như nhau. ICMP và ARP không có biểu diễn portable tương đương trong NetworkPolicy chuẩn; một số plugins có custom policy extensions. Không dùng custom syntax nếu chưa biết implementation.

### 10.5. Không nhầm containerPort với mở cổng mạng

`containerPort` chủ yếu là metadata/port declaration của container; tự khai báo nó không tự tạo firewall allow rule hoặc Service. NetworkPolicy kiểm soát traffic, Service định tuyến tới endpoints, Ingress/Gateway/LoadBalancer cung cấp entry path riêng. Cần xem cả ba.

## 11. Service, Ingress, NodePort và traffic đi qua NAT

### 11.1. Tách ba lớp

~~~text
Client
  |
  v
Ingress / Gateway / LoadBalancer / NodePort
  |
  v
Kubernetes Service (ClusterIP)
  |
  v
Endpoint Pod
  |
  v
NetworkPolicy + CNI dataplane (implementation-specific packet path)
~~~

Service/Ingress quyết định cách traffic được đưa tới Pod; NetworkPolicy quyết định Pod được chọn có được nhận/gửi traffic theo policy hay không. Một Service tồn tại không tự mở ingress qua NetworkPolicy. Ngược lại, policy allow không tự tạo Service hoặc route từ bên ngoài cluster.

### 11.2. Client IP có thể bị giữ hoặc thay

LoadBalancer, ingress controller, node SNAT, kube-proxy và CNI có thể làm source IP tới Pod khác với IP của client gốc. Các cấu hình như `externalTrafficPolicy` có thể ảnh hưởng source IP preservation và node routing. Khi dùng `ipBlock` cho ingress, xác minh IP mà **policy engine** nhìn thấy, không chỉ access log ứng dụng.

### 11.3. Ingress controller cũng là một workload

Một kiến trúc thường gặp:

- External traffic tới LoadBalancer.
- Ingress controller nhận traffic.
- Ingress controller gọi Service/Pod backend.

Backend NetworkPolicy thường cần allow ingress **từ Pods của ingress controller** tới port ứng dụng. Không allow toàn bộ external CIDR vào backend nếu ingress controller là điểm vào duy nhất. Bảo vệ namespace labels, ingress controller identity và TLS termination.

### 11.4. NodePort không phải policy bypass mặc định

NetworkPolicy enforcement đối với traffic qua NodePort/LoadBalancer phụ thuộc dataplane và NAT path. Không giả định mọi traffic NodePort bị chặn trước hoặc sau DNAT giống nhau trên Calico, Cilium và cloud CNI. Thử từ bên ngoài và từ node trong sandbox, xem policy verdict/flow logs, firewall/security groups và application source IP.

## 12. HostNetwork, node traffic và những ranh giới đặc biệt

### 12.1. HostNetwork Pods

Pod đặt `hostNetwork: true` chia sẻ network namespace của node. Kubernetes NetworkPolicy chuẩn **không định nghĩa portable behavior cho hostNetwork Pods**; việc policy có áp dụng hay không phụ thuộc CNI/provider và host endpoint features. Đừng dùng default-deny NetworkPolicy như bằng chứng đã cô lập hostNetwork workload.

### 12.2. Traffic tới node và từ node

Traffic giữa Pod và node (kubelet, node-local DNS, metrics endpoint, metadata service, host agent) có thể được xử lý khác traffic Pod-to-Pod. Một số plugin có host endpoint policies/host firewall CRDs để quản lý luồng này; đó là tính năng bổ sung, không phải semantics đồng nhất của NetworkPolicy chuẩn.

### 12.3. NodeLocal DNSCache

Nếu cluster dùng NodeLocal DNSCache, Pod có thể gửi DNS tới địa chỉ node-local thay vì trực tiếp tới CoreDNS Pod. Một policy chỉ allow Pod selector của CoreDNS có thể không khớp đường thực tế. Xác minh resolver IP trong Pod, node-local agent mode, CNI host traffic support và cách policy engine quan sát destination.

### 12.4. Metadata endpoints

Cloud metadata endpoints có thể cấp credentials node hoặc workload identity. Egress deny/allow phải phân biệt:

- Node instance metadata (có thể chứa node role credentials).
- Workload identity metadata server/agent (có thể là đường cấp token hợp lệ).
- Cloud STS/token exchange endpoints.
- Cloud resource API endpoints.

Không chặn/allow tất cả metadata traffic theo một quy tắc chung; hiểu provider, node pool, CNI NAT và identity design trước.

### 12.5. ICMP, health checks và node probes

Kubernetes NetworkPolicy chuẩn tập trung TCP/UDP/SCTP ports; ICMP không có rule portable tương tự. Một số CNI/vendor policies có thể kiểm soát ICMP hoặc host probes. Nếu health checks dùng node-to-Pod traffic hoặc provider load balancer probes, xác định source path/port và cấu hình bằng cơ chế được hỗ trợ. Không mở toàn ingress để “sửa health check” mà chưa xác minh.

## 13. NetworkPolicy và các lớp bảo mật khác

### 13.1. Defense in depth

| Lớp | Kiểm soát |
|---|---|
| Pod security context | Non-root, drop capabilities, seccomp, read-only rootfs |
| NetworkPolicy | Pod-level L3/L4 ingress/egress |
| CNI host endpoint/network policy | Node/host network boundary, tùy plugin |
| Service mesh | mTLS, service identity, L7 authorization/retries |
| Ingress/API gateway | External entry, TLS, authentication, WAF/rate limits |
| Cloud firewall/security group | VPC/subnet/node/external network boundary |
| DNS/egress proxy | FQDN filtering, proxy authentication, destination audit |
| IAM/workload identity | Cloud API identity and resource permissions |
| Runtime monitoring | Unexpected connections, process/network behavior |

Không dùng NetworkPolicy thay thế IAM, mTLS, authentication hoặc Pod Security. Một Pod được phép kết nối TCP 5432 vẫn cần database authentication/authorization; một Pod được phép HTTPS egress vẫn cần xác minh TLS certificate.

### 13.2. NetworkPolicy và service mesh

NetworkPolicy thường giới hạn **IP/port**; service mesh có thể xác thực service identity và policy L7 như HTTP method/path dựa trên mTLS identity. Hai lớp có thể bổ sung nhau: NetworkPolicy cho phép traffic tới sidecar/proxy cần thiết, mesh policy giới hạn app-to-app. Nhưng mesh control plane, sidecar injection, health checks và ambient dataplane có network dependencies riêng; không áp default-deny mà không test.

### 13.3. Egress gateway/proxy

Với FQDN allowlist, một egress proxy có thể là điểm ra tập trung. NetworkPolicy khi đó chỉ cho Pod gọi proxy; proxy kiểm tra domain/TLS/identity và ghi audit. Cần ngăn Pod bypass proxy qua IP trực tiếp bằng egress policy, CNI controls và cloud firewall. Nếu proxy bị chiếm hoặc có quyền CONNECT quá rộng, nó trở thành điểm tập trung có blast radius lớn.

### 13.4. Policy không bảo vệ dữ liệu ở tầng ứng dụng

Một connection được allow có thể chở dữ liệu sai, credential theft hoặc SQL injection. NetworkPolicy chỉ giảm reachability; application authentication, authorization, input validation, encryption, secret hygiene và data-loss controls vẫn cần.

## 14. CNI capability và lựa chọn dataplane

### 14.1. CNI selection checklist

| Tiêu chí | Câu hỏi cần có bằng chứng |
|---|---|
| Kubernetes NetworkPolicy | Có enforce `networking.k8s.io/v1` không? Ingress và egress? |
| Version/installation | Plugin version, chart/add-on, feature flag, node agent health? |
| Dataplane | iptables/nftables/eBPF/OVS/provider-managed? |
| Policy coverage | Pod-to-Pod, Pod-to-external, ingress LB, NodePort, hostNetwork? |
| Selectors | pod/namespace selectors, namespace labels, named ports? |
| IP blocks | CIDR/except, NAT visibility, IPv4/IPv6 dual-stack? |
| Protocols | TCP/UDP/SCTP, endPort/port range? |
| DNS/FQDN | Standard policy không có FQDN; vendor extension có gì và giới hạn? |
| Host protection | Host endpoint/host firewall policies có hỗ trợ? |
| Observability | Flow logs, policy verdicts, dropped packet metrics, CLI? |
| Scale | Số policies/endpoints/rules, convergence time, update overhead? |
| Failure mode | Agent down, node join/restart, controller unavailable thì behavior? |
| Upgrade | Policy compatibility, migration, rollback và disruption? |

### 14.2. CNI không phải lúc nào cũng chỉ một daemon

Một managed cluster có thể dùng cloud CNI để cấp IP và một policy agent/add-on khác để enforce. Inventory cần ghi:

- Primary network plugin/IPAM.
- Policy controller/agent và version.
- Node-level daemon/daemonset status.
- Control-plane integration/feature flag.
- Dataplane mode và kube-proxy replacement nếu có.
- Cloud firewall/security group ngoài cluster.

Không chỉ nhìn tên DaemonSet `aws-node`, `calico-node` hoặc `cilium` rồi suy ra feature đang bật; xem config và health.

### 14.3. Vendor-specific policies

Calico, Cilium, Antrea và một số cloud providers có CRDs/constructs mở rộng: global/clusterwide policies, host endpoints, FQDN, L7, deny/priority, service-aware identity hoặc policy tiers. Chúng có thể giải quyết use case ngoài API chuẩn nhưng:

1. Không portable giữa vendors.
2. Có version-specific semantics.
3. Có thể tương tác với Kubernetes NetworkPolicy additive rules theo cách riêng.
4. Cần controller/agent/CRD lifecycle và admission controls.
5. Có thể tạo deny/priority behavior không giống NetworkPolicy chuẩn.

Hãy ghi rõ loại policy trong runbook và không trộn syntax giữa CRDs.

### 14.4. Flannel, kube-proxy và dataplane

Flannel chủ yếu cung cấp Pod connectivity; kube-proxy hoặc dataplane thay thế đảm nhiệm Service routing/load balancing; policy enforcement có thể do Calico/Cilium/Antrea/cloud add-on khác. Những thành phần này liên kết nhưng **không cùng một chức năng**. Khi debug, kiểm tra từng lớp thay vì cài thêm một CNI thứ hai không theo kiến trúc được hỗ trợ.

## 15. Kết nối Pod-to-Pod: nguồn và đích đều phải cho phép

### 15.1. Hai chiều policy cần được thỏa mãn

Giả sử Pod frontend gọi Pod orders-api:

~~~text
frontend Pod (source)
  |
  | source EGRESS policy must allow
  v
orders-api Pod (destination)
  |
  | destination INGRESS policy must allow
  v
TCP 8080 connection
~~~

Nếu source Pod bị egress-isolated, egress policy của nó phải cho phép connection. Nếu destination Pod bị ingress-isolated, ingress policy của nó cũng phải cho phép connection. **Cả hai điều kiện phải đạt** để traffic Pod-to-Pod được cho phép theo NetworkPolicy model.

### 15.2. Ví dụ vì sao chỉ mở ingress chưa đủ

Frontend policy cho phép ingress vào orders-api, nhưng frontend có default-deny egress và chưa có rule tới orders-api: request vẫn bị chặn bởi egress isolation của frontend. Ngược lại, frontend egress allow nhưng orders-api ingress deny: request cũng bị chặn.

### 15.3. Phân tích bằng ma trận

| Source egress | Destination ingress | Kết quả theo policy model |
|---|---|---|
| Not isolated | Not isolated | Allow mặc định |
| Isolated, rule allows | Not isolated | Allow |
| Not isolated | Isolated, rule allows | Allow |
| Isolated, rule denies | Isolated, rule allows | Deny |
| Isolated, rule allows | Isolated, rule denies | Deny |
| Both isolated, both allow | Both allow | Allow |

Các network controls ngoài NetworkPolicy (cloud firewall, mesh, host firewall, security groups) vẫn có thể chặn connection dù bảng này cho phép.

### 15.4. Policy của hai namespaces có thể cùng tác động

NetworkPolicy trong namespace nguồn điều khiển egress; policy trong namespace đích điều khiển ingress. Vì thế thay đổi allowlist của một team có thể phá kết nối do team khác quản lý. Phải có ownership/service contract và test hai phía trước khi rollout.

## 16. Rollout an toàn: inventory trước, deny sau

### 16.1. Không bắt đầu bằng default deny toàn cluster

Default-deny có thể chặn DNS, monitoring, readiness checks, identity endpoints, webhook calls, storage/network agents hoặc app dependencies. Quy trình thực tế:

1. **Inventory:** liệt kê Pods, namespaces, Services, ingress controllers, DNS, databases, external endpoints và node-local services.
2. **Ownership:** xác định owner, criticality, expected source/destination/port/protocol cho từng flow.
3. **Observe:** dùng flow logs, service telemetry và test traffic để tìm dependencies.
4. **Design:** tạo allow policies cho các flows đã duyệt, tách ingress và egress.
5. **Validate:** kiểm tra selector labels, namespace labels, CNI feature support và rendered YAML.
6. **Canary:** triển khai trong sandbox/namespace thử nghiệm hoặc nhóm workload không critical.
7. **Negative/positive tests:** xác nhận allowed paths chạy và unauthorized paths bị chặn.
8. **Enforce:** áp default-deny cho đúng namespace/workload đã sẵn sàng.
9. **Monitor:** quan sát drops, errors, readiness, latency và application health.
10. **Rollback:** có policy change history và cách gỡ/điều chỉnh nhanh theo change owner.

### 16.2. Tách policy theo mục đích

Một bộ policy dễ review thường gồm:

- `default-deny-ingress` cho nhóm Pods đã xác định.
- `default-deny-egress` cho nhóm Pods đã xác định.
- `allow-from-ingress-controller` tới đúng backend ports.
- `allow-from-approved-namespace` tới các service nội bộ.
- `allow-dns` tới resolver thực tế.
- `allow-to-database`/`allow-to-broker` theo Pod selectors và ports.
- External egress qua proxy/gateway hoặc CIDR được quản trị.

Không gom tất cả thành một policy rất dài nếu khiến owner và scope khó hiểu. Tuy nhiên nhớ additive semantics: policy tách riêng sẽ **cộng quyền**, nên phải audit tổng hợp mọi policy chọn Pod.

### 16.3. policyTypes nên được khai báo tường minh

Kubernetes có defaulting behavior cho `policyTypes` dựa trên rule fields. Để người review không phải suy luận và tránh vô tình thiếu egress isolation, khai báo rõ:

~~~yaml
policyTypes:
  - Ingress
  - Egress
~~~

Chỉ đưa các types mà policy thực sự quản lý. Nếu policy chỉ có ingress rules và bỏ `policyTypes`, egress có thể không được isolate theo ý định. Luôn đọc effective YAML sau template/Helm/Kustomize rendering.

### 16.4. Không có transaction nguyên tử cho cả bộ policies

Khi áp nhiều policy objects, CNI/controller có thể nhận và lập trình chúng theo thời gian. Không giả định mọi node cập nhật đồng thời trong một transaction. Khi thay đổi policy quan trọng, test convergence trên nhiều nodes, cân nhắc rollout window và duy trì đường quản trị/monitoring độc lập.

### 16.5. Rollback không chỉ là xóa default-deny

Xóa policy có thể làm Pod trở về default allow nếu không còn policy khác isolate nó. Nếu rollback, cần biết **effective state** sau khi xóa, policy khác còn chọn Pod không và cloud/network firewall bên ngoài có còn giới hạn hay không. Không để rollback vô tình mở lại toàn bộ egress.

## 17. Namespace boundaries và multi-tenancy

### 17.1. Default-deny theo namespace

Namespace là đơn vị scope thuận tiện cho NetworkPolicy chuẩn. Một namespace riêng cho mỗi team/application giúp policy dễ review, nhưng **namespace không tự là network firewall** nếu không có policies và CNI enforcement.

### 17.2. Bảo vệ namespace labels

Selectors dựa vào labels như:

~~~yaml
metadata:
  labels:
    team: payments
    environment: production
    trust-zone: restricted
~~~

Labels này có thể dùng làm peer selectors. Ai được `patch` namespace có thể thay nhóm Pod được phép kết nối. Chỉ platform automation/authorized operators nên sửa trust labels; audit namespace label changes và enforce immutable/approved values qua admission khi cần.

### 17.3. Pod labels cũng cần quản trị

Nếu policy chọn `app=orders-api`, một actor có thể thêm label đó vào Pod khác để Pod bị policy chọn (có thể chặt hơn) hoặc bỏ label khỏi Pod thật (có thể làm policy không còn áp dụng). Kết quả phụ thuộc các policy khác và CNI. Bảo vệ labels bằng deployment templates, RBAC, admission constraints và runtime inventory.

### 17.4. Cross-namespace access phải explicit

Không cho mọi namespace cùng label chung như `environment=prod` truy cập mọi backend chỉ vì thuận tiện. Chọn label có ý nghĩa quyền cụ thể, owner rõ, và nếu cần app-specific thì kết hợp namespaceSelector + podSelector trong cùng peer item.

### 17.5. NetworkPolicy không thay Kubernetes RBAC

NetworkPolicy giới hạn packet flows, không quyết định ai được `get secrets`, `exec` vào Pod, tạo Service, thay Pod labels hay sửa policy. RBAC/admission bảo vệ API operations; NetworkPolicy bảo vệ network reachability. Cần cả hai trong multi-tenant cluster.

## 18. Observability: chứng minh policy đã thực thi

### 18.1. Bằng chứng tối thiểu

| Lớp | Bằng chứng |
|---|---|
| API | Policy tồn tại, namespace/labels/spec đúng |
| CNI/controller | Agent/controller healthy, policy được nhận và lập trình |
| Node/dataplane | Effective rules/endpoints hoặc policy verdict tương ứng |
| Network test | Allowed flow thành công, denied flow thất bại có expected reason |
| Application | Readiness, error rate, latency và logs |
| External controls | Cloud firewall/security group/egress gateway logs nếu flow đi qua |

Chỉ có YAML và `kubectl get networkpolicy` là chưa đủ bằng chứng enforcement.

### 18.2. CNI flow logs và verdicts

Các policy engines có thể cung cấp flow visibility với source/destination identity, labels, ports, protocol, policy verdict và node. Ví dụ:

- Calico flow logs/metrics hoặc công cụ tương ứng với edition/dataplane.
- Cilium Hubble flow visibility và policy verdicts khi Hubble được bật.
- Antrea flow exporter/trace hoặc công cụ của Antrea theo version.
- Cloud provider network flow logs và policy diagnostics.

Tên, trường và khả năng retention phụ thuộc version/configuration. Trước khi bật production, đánh giá chi phí, dữ liệu nhạy cảm trong metadata, retention và quyền truy cập.

### 18.3. Lệnh chỉ đọc để kiểm kê

~~~bash
# Chỉ đọc resources, không thay đổi policy.
kubectl get networkpolicy --all-namespaces
kubectl -n orders get pods --show-labels
kubectl -n orders get services,endpoints
kubectl get namespaces --show-labels
~~~

Các lệnh này giúp kiểm tra policy/labels/endpoints. Chúng **không chứng minh** dataplane đã enforce hoặc traffic bị drop.

### 18.4. Không đọc nhầm policy count thành enforcement

Một cluster có hàng trăm NetworkPolicies nhưng CNI không hỗ trợ policy vẫn có thể không lọc traffic. Ngược lại, một cluster có một policy default-deny và CNI support đầy đủ có thể isolate nhiều Pods. Số lượng resource không phải security metric.

### 18.5. Metrics nên theo dõi

- Policy programming/convergence errors.
- CNI agent readiness/restarts và node coverage.
- Allowed/denied flow counts theo policy/namespace.
- Unexpected drops của DNS, readiness, API, metrics hoặc storage.
- Egress flows tới IP/domain chưa được duyệt.
- Policy objects thay đổi ngoài change window.
- Pods mới không có labels/owner expected hoặc selector drift.

## 19. Troubleshooting theo lớp, không mở firewall bừa

### 19.1. Chuỗi kiểm tra

1. **Pod target:** Namespace, labels, Pod IP, node, hostNetwork flag.
2. **Policy selection:** `podSelector` có chọn Pod không? Có ingress/egress isolation không?
3. **Peer matching:** Namespace labels, Pod labels, `ipBlock`, `except` và OR/AND grouping đúng không?
4. **Ports/protocol:** Destination port, protocol, named port/endPort support.
5. **Policy union:** Có policy khác cho phép flow đó không? Có default deny ở đúng direction?
6. **CNI:** Provider/version/mode có enforcement không? Agent trên source/destination nodes healthy?
7. **Path/NAT:** Service DNAT, SNAT, NodePort, LoadBalancer, hostNetwork, node-local DNS?
8. **Other controls:** Cloud firewall/security group, service mesh, host firewall, proxy, app TLS/auth.
9. **Convergence:** Policy đã được lập trình trên node chưa? Flow cũ/conntrack có ảnh hưởng?
10. **Test:** Chạy positive/negative tests từ đúng source/target Pods trong sandbox.

### 19.2. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Kiểm tra trước |
|---|---|
| Policy tồn tại nhưng traffic vẫn đi | CNI support/enforcement, policy agent, selectors, other allow policies |
| Pod mất DNS sau default-deny | Resolver thực tế, UDP/TCP 53, NodeLocal DNS, CNI host traffic |
| Pod gọi Service thất bại nhưng Pod IP test khác | Service translation/NAT, endpoint selectors, CNI behavior |
| Chỉ traffic từ LoadBalancer fail | Source IP preservation, health probes, externalTrafficPolicy, firewall |
| Egress tới một hostname fail sau khi IP đổi | NetworkPolicy chuẩn không có FQDN, DNS/proxy/external IP strategy |
| Policy chỉ fail trên một node | CNI agent/node health, version/config drift, dataplane convergence |
| Ingress allow nhưng request vẫn timeout | Source egress isolation, destination port, app listener, service mesh |
| Egress allow nhưng backend từ chối | Destination ingress policy, app auth/TLS, endpoint health |
| HostNetwork agent không bị policy chặn | Undefined/implementation-specific hostNetwork handling |
| Flow log says allowed but app fails | Other policy layers, TLS/auth, service routing, app health |
| Flow log says denied but no policy obvious | Other CNI/vendor policy, host endpoint policy, external firewall |

### 19.3. Tránh các workaround nguy hiểm

- Không đổi `podSelector: {}` thành selector rộng hơn chỉ để kết nối hoạt động.
- Không bỏ default-deny toàn namespace mà không xác định flow cần thiết.
- Không allow `0.0.0.0/0`/`::/0` hoặc mọi port để chữa timeout.
- Không thêm `hostNetwork: true` vào Pod chỉ để “bypass NetworkPolicy”.
- Không cài một CNI/policy engine khác lên cluster đang hoạt động khi chưa theo migration plan.
- Không xóa policy khác nếu chưa biết nó chọn workload nào và quyền additive nào sẽ mở.

### 19.4. Thu thập evidence đã redacted

Ghi policy name/namespace/resourceVersion, Pod UID/labels/node, CNI name/version/mode, source/destination IP/port/protocol, timestamps, flow verdict và request correlation. Không cần dump secrets, app payloads hay token để troubleshoot network.

## 20. NetworkPolicy và thay đổi CNI

### 20.1. CNI migration là thay đổi hạ tầng lớn

Thay CNI/policy engine có thể ảnh hưởng Pod IPAM, routes, MTU, service routing, kube-proxy integration, network policies, DNS, ingress, storage traffic và node bootstrapping. Không cài song song plugin không tương thích hoặc chạy hai IPAM controllers cùng quản lý Pod addresses nếu kiến trúc không hỗ trợ.

### 20.2. Migration checklist

1. Inventory CNI/IPAM/dataplane hiện tại, cluster version và cloud networking.
2. Xác nhận plugin mới hỗ trợ NetworkPolicy semantics/features đang dùng.
3. Export/version-control policies chuẩn và vendor-specific CRDs.
4. Lập compatibility matrix cho hostNetwork, NodePort, IPv6, SCTP, `endPort`, FQDN/host policies.
5. Test trên cluster/node pool canary, không có production workloads.
6. Đo policy convergence, packet drops, DNS, service routing và node readiness.
7. Có migration/rollback plan theo vendor docs, bao gồm node replacement nếu cần.
8. Sau cutover, chạy lại toàn bộ positive/negative tests và verify flow logs.

### 20.3. Không xem NetworkPolicy YAML portable là toàn bộ migration

Kubernetes NetworkPolicy objects có thể giữ nguyên nhưng vendor-specific CRDs, labels, host endpoint rules và FQDN policies không tự chuyển đổi. Kiểm tra behavior, không chỉ so sánh YAML.

## 21. Tiêu chí nghiệm thu CNI NetworkPolicy support

### 21.1. Capability matrix phải có bằng chứng

Trước khi đưa NetworkPolicy vào baseline bảo mật, platform team nên lưu một ma trận:

| Hạng mục | Giá trị cần ghi |
|---|---|
| Kubernetes version/distribution | Phiên bản API server, node và managed service release |
| Primary CNI/IPAM | Tên plugin/provider, version, mode |
| Policy engine | Thành phần enforce, version, configuration |
| Policy API | Kubernetes NetworkPolicy, vendor CRDs hoặc cả hai |
| Direction | Ingress/egress support và scope |
| Selectors | Pod, namespace, combined selectors, namespace labels |
| Address family | IPv4, IPv6, dual-stack |
| Ports | TCP/UDP/SCTP, named ports, endPort |
| Service/NAT | ClusterIP, NodePort, LoadBalancer, externalTrafficPolicy |
| Host traffic | hostNetwork, node-local DNS, host endpoints |
| External egress | CIDR, FQDN extension/proxy, NAT gateway |
| Visibility | Flow logs, verdicts, counters, audit |
| Lifecycle | Node join/restart, agent unavailable, upgrade/rollback |

Không điền `SUPPORTED` chỉ vì documentation của plugin nói chung có feature; cần đúng **version + mode + deployment** của cluster đang chạy.

### 21.2. Acceptance tests bắt buộc

Một test suite tối thiểu cần:

1. Pod A được phép gọi Pod B theo selector/port đã định.
2. Pod C ngoài allowlist bị chặn khi B ingress-isolated.
3. Pod A egress-isolated bị chặn khi không có allow rule.
4. DNS tới resolver được duyệt vẫn hoạt động sau default-deny.
5. External CIDR allow hoạt động qua đúng NAT path; CIDR ngoài scope bị chặn.
6. Test từ ít nhất hai nodes để xác nhận policy không chỉ hoạt động local.
7. Policy update tới node agents hội tụ và có telemetry.
8. Agent/controller restart hoặc node replacement vẫn khôi phục enforcement.
9. hostNetwork/node-local traffic được ghi rõ behavior, không giả định.
10. CNI policy engine không cho phép traffic ngoài rule do một NetworkPolicy khác allow cộng dồn.

### 21.3. Kiểm tra failure mode

Hỏi vendor/provider:

- Khi policy controller/API watch unavailable, rules cũ còn được giữ hay bị flush?
- Khi node agent crash, dataplane fail-open hay fail-closed?
- Pod mới schedule lên node chưa có agent sẽ được xử lý thế nào?
- Node restart có khôi phục rules từ desired state không?
- Có alert nếu policy programming lỗi hoặc endpoint chưa được gắn policy không?
- Có thể phát hiện policy object tồn tại nhưng chưa áp vào dataplane không?

Không mặc định **fail-closed** hoặc **fail-open**; hành vi phụ thuộc implementation. Cần biết trước vì cả hai đều có rủi ro: fail-open mất isolation, fail-closed có thể làm gián đoạn workloads.

### 21.4. Change control cho policy engine

Thay CNI version, dataplane mode, IPAM, policy controller hoặc node agent có thể thay đổi enforcement. Yêu cầu:

- Release notes và compatibility review.
- Policy regression tests.
- Canary node pool.
- Rollback/version pin.
- Theo dõi drops, latency, CPU/memory và packet loss.
- Owner chấp nhận downtime/impact.

## 22. Runbook khi NetworkPolicy không chặn traffic hoặc làm gián đoạn dịch vụ

### 22.1. Phân loại hai kiểu incident

| Kiểu | Ví dụ | Ưu tiên |
|---|---|---|
| **Fail-open / enforcement gap** | Pod vẫn truy cập external API sau default-deny | Xác minh CNI support, node agent, selector và alternate paths |
| **Fail-closed / overblocking** | DNS/database/health checks bị drop sau policy rollout | Xác định exact flow và mở allow rule hẹp có kiểm soát |

Một sự cố có thể gồm cả hai: một node không enforce trong khi node khác enforce sai selector. Không thay đổi policies diện rộng trước khi xác định phạm vi.

### 22.2. Quy trình điều tra

1. Ghi thời điểm, namespace, Pod UID, source/destination node/IP, port, protocol và request ID.
2. Lưu NetworkPolicy objects, resourceVersion, labels và policy types đang áp dụng.
3. Inventory mọi policy chọn source Pod (egress) và destination Pod (ingress); tính additive allow union.
4. Xác minh CNI/network provider, policy mode, node agents và controller health.
5. Thu flow verdicts, policy programming status, CNI logs và cloud firewall/security group events.
6. Kiểm tra NAT/Service/NodePort/LoadBalancer/hostNetwork/NodeLocal DNS.
7. Chạy lại positive/negative tests từ đúng nodes trong sandbox hoặc canary.
8. Contain theo scope: tạm cô lập workload, chặn egress ở cloud gateway hoặc sửa một allow rule hẹp theo incident commander.
9. Theo dõi application health, DNS, service connectivity, latency và drops sau thay đổi.
10. Xác minh effective policy trên tất cả nodes và lưu change/evidence.

### 22.3. Không khắc phục bằng cách mở rộng toàn bộ

Nếu database connection timeout, không thêm rule `to: {}` hoặc `ports: []` để “cho chạy”. Xác định database Pod labels/namespace, destination port, source egress và destination ingress. Nếu DNS lỗi, xác định resolver thực tế trước khi allow port 53 tới toàn cluster.

Nếu policy object không được enforce, sửa/enable CNI policy engine theo vendor runbook; **không thêm nhiều NetworkPolicies hơn** vì API objects mới không thể bù một dataplane không hỗ trợ.

### 22.4. Mẫu incident evidence

~~~text
incident_id:          <ticket>
observed_at:          <RFC3339 UTC>
cluster/version:      <cluster and Kubernetes version>
cni/policy_engine:    <name, version, mode>
namespace/policy:     <namespace, policy name, resourceVersion>
source_pod:           <UID, labels, node>
destination:          <Pod/service/external IP>
flow:                 <source IP:port -> destination IP:port/protocol>
expected_decision:    ALLOW | DENY
observed_decision:    ALLOW | DENY | UNKNOWN
policy_verdict:       <flow log reference>
nat/service_path:     <known path or UNKNOWN>
other_controls:       <mesh/cloud firewall/host firewall>
containment:          <action, owner, timestamp>
verification:         <positive and negative test results>
residual_risk:        <scope/owner>
~~~

Không ghi application payload, credentials hoặc secret data vào incident record.

## 23. Bài thực hành an toàn (Lab A–L)

> **Quy tắc chung:** Thực hiện trên namespace/cluster sandbox do người hướng dẫn cấp. Dùng images được duyệt và pin digest theo registry của tổ chức. Không áp default-deny vào namespace dùng chung/production. Không xóa policy CNI, thay plugin, bật hostNetwork hay mở CIDR rộng để hoàn thành bài. Mỗi lab phải ghi **expected allow**, **expected deny**, CNI/version và bằng chứng quan sát.

### Lab A — Inventory CNI và policy engine

**Mục tiêu:** Xác định đúng thành phần đang cung cấp Pod networking và thành phần enforce NetworkPolicy.

Lệnh chỉ đọc trên cluster được cấp quyền:

~~~bash
kubectl get nodes -o wide
kubectl get daemonsets -A
kubectl get pods -A -o wide
kubectl api-resources --api-group=networking.k8s.io
kubectl get networkpolicy -A
~~~

**Nhiệm vụ:**

1. Ghi Kubernetes version, distribution và node OS.
2. Nhận diện CNI/IPAM, policy controller/agent, dataplane mode nếu biết.
3. Xác định plugin có support `networking.k8s.io/v1` NetworkPolicy hay không.
4. Ghi các feature chưa rõ: ingress/egress, ipBlock, SCTP, endPort, hostNetwork, flow logs.
5. Tìm tài liệu đúng version/provider để chứng minh.

**PASS:** Có capability matrix với evidence hoặc đánh dấu `UNKNOWN`; không suy từ tên DaemonSet hoặc việc API resource tồn tại.

### Lab B — Phân biệt default allow và isolation

**Mục tiêu:** Hiểu vì sao một Pod không bị isolate cho đến khi policy chọn nó.

Trong namespace sandbox được tạo riêng, giả sử có hai Pods `client` và `server`. Phân tích:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-server-ingress
  namespace: lab-netpol
spec:
  podSelector:
    matchLabels:
      app: server
  policyTypes:
    - Ingress
  ingress: []
~~~

**Nhiệm vụ:**

1. Trước policy, NetworkPolicy model cho phép ingress/egress của hai Pods thế nào?
2. Sau policy, Pod nào ingress-isolated?
3. Egress của server có bị isolate không?
4. Nếu một policy egress khác chọn server, kết quả thay đổi thế nào?
5. Vì sao cần test CNI thực tế?

**Đáp án:** Chỉ `server` ingress-isolated; egress vẫn không bị policy này isolate. Không có enforcement CNI thì resource có thể không chặn traffic.

### Lab C — Additive rules: tìm policy đang mở quyền

Một Pod `app=ledger` trong namespace `finance` được chọn bởi hai policies:

~~~text
Policy A: allow ingress from namespace=frontend on TCP 8080
Policy B: allow ingress from namespace=observability on TCP 9090
Policy C: empty ingress rules, policyTypes=[Ingress]
~~~

**Nhiệm vụ:**

1. Tính tập ingress được phép sau khi A/B/C cùng áp dụng.
2. C có thể deny traffic mà A cho phép không?
3. Muốn thu hồi quyền từ frontend, phải sửa thành phần nào?
4. Nếu một policy khác allow all sources, kết quả?

**Đáp án:** Allow union của A và B; C không phủ định các allow rules khác. Sửa/gỡ rule cho phép trong A; nếu có allow-all, phải sửa policy đó.

### Lab D — Selector AND/OR và empty selectors

Cho:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        team: frontend
    podSelector:
      matchLabels:
        app: web
  - namespaceSelector:
      matchLabels:
        team: observability
~~~

**Nhiệm vụ:**

1. Giải thích peer đầu tiên là AND giữa namespace và Pod labels.
2. Peer thứ hai cho phép những Pods nào?
3. Nếu bỏ `podSelector` khỏi peer đầu, phạm vi thay đổi thế nào?
4. Nếu `namespaceSelector: {}` được dùng, phạm vi là gì?
5. Ai được sửa labels `team` trên namespace và cần audit thế nào?

**PASS:** Vẽ bảng namespace/Pod label và phân loại allow/deny chính xác; ghi rõ peer list OR, selectors trong một peer AND.

### Lab E — Default deny egress nhưng vẫn cho DNS

**Mục tiêu:** Thiết kế egress allowlist tới resolver thực tế.

**Nhiệm vụ:**

1. Xác định DNS IP từ Pod sandbox và resolver architecture (CoreDNS hay NodeLocal DNSCache).
2. Kiểm tra namespace/labels/ports của resolver trong cluster test.
3. Tạo policy egress-isolation chỉ cho UDP 53 và TCP 53 tới đúng resolver peers trong sandbox.
4. Test DNS query thành công; test một destination ngoài allowlist bị chặn.
5. Nếu DNS đi tới node-local IP, giải thích vì sao Pod selector của CoreDNS có thể không khớp đường thực tế.

**PASS:** Positive DNS lookup thành công, unauthorized egress denied, flow evidence đúng. Không allow port 53 tới mọi IP để né selector.

### Lab F — Ingress/egress phải đồng ý

Có `frontend` gọi `orders-api:8080`. Orders API ingress policy cho phép frontend, nhưng frontend egress bị default-deny.

**Nhiệm vụ:**

1. Dự đoán request có thành công không.
2. Thêm egress allow hẹp từ frontend tới orders-api Pod selector và TCP 8080.
3. Giữ ingress policy ở orders-api.
4. Test từ frontend tới API; test từ Pod `untrusted` không được allow.
5. Chứng minh vì sao mở ingress ở destination một mình không đủ.

**PASS:** Source egress và destination ingress đều allow; Pod không được duyệt bị chặn.

### Lab G — ipBlock và NAT

Một workload phải gọi partner endpoint qua CIDR `203.0.113.16/28` (TEST-NET placeholder).

**Nhiệm vụ:**

1. Viết policy egress TCP 443 với `ipBlock` và `except`.
2. Vẽ flow qua Pod → node SNAT/egress gateway → Internet.
3. Xác định CNI áp policy trước/sau NAT.
4. So sánh IP trong app log, flow log và policy verdict.
5. Thử một IP ngoài CIDR trong sandbox và xác nhận DENY.

**PASS:** Không dùng IP placeholder ngoài lab; test source/destination đúng network path; ghi rõ giới hạn NAT. Nếu endpoint dùng CDN/IP động, đề xuất proxy/FQDN mechanism thay vì CIDR rộng.

### Lab H — Kiểm tra CNI enforcement qua hai nodes

**Mục tiêu:** Phát hiện policy chỉ hoạt động local hoặc node agent chưa hội tụ.

Trong cluster sandbox có ít nhất hai worker nodes:

1. Tạo client Pod trên node A và server Pod trên node B bằng node selectors được cấp.
2. Xác nhận traffic được phép trước khi policy.
3. Áp một policy ingress deny/allow hẹp trong namespace lab.
4. Test lại từ node A và từ một Pod thứ ba không được duyệt.
5. Quan sát flow verdicts, node agent logs và policy programming state.

**PASS:** Allowed flow chạy, denied flow bị chặn xuyên node; evidence ghi rõ Pod UIDs/nodes/CNI version. Nếu chỉ có một node, ghi `NOT_TESTED` và không khẳng định cross-node enforcement.

### Lab I — Phân tích Service/NodePort và source IP

Một backend chỉ cho phép ingress từ ingress controller. Traffic từ LoadBalancer bị từ chối dù policy peer selector có vẻ đúng.

**Nhiệm vụ:**

1. Vẽ đường client → LoadBalancer → NodePort/Service → ingress controller → backend.
2. Xác định policy áp dụng trên ingress controller và backend.
3. Kiểm tra `externalTrafficPolicy`, source IP preservation và SNAT behavior theo provider.
4. Xem CNI flow verdicts để xác định source IP/identity policy engine nhìn thấy.
5. Thiết kế test từ external client và Pod nội bộ trong sandbox.

**PASS:** Phân biệt được policy ingress của controller và backend, xác định đúng peer thực tế, không mở backend cho toàn external CIDR.

### Lab J — HostNetwork và node-local DNS

**Mục tiêu:** Nhận diện traffic ngoài semantics portable của NetworkPolicy chuẩn.

Cho một DaemonSet node agent dùng `hostNetwork: true` và một cluster bật NodeLocal DNSCache.

**Nhiệm vụ:**

1. Giải thích vì sao không thể mặc định NetworkPolicy chuẩn kiểm soát hostNetwork Pod.
2. Xác định resolver IP trong Pod và NodeLocal DNS path.
3. Tìm tài liệu CNI/provider về host endpoint policies và node traffic.
4. Đề xuất cách kiểm soát agent bằng host firewall/vendor policy nếu cần.
5. Viết test matrix cho Pod bình thường, hostNetwork agent và DNS node-local.

**PASS:** Ghi behavior thực tế theo CNI, có bằng chứng; không tuyên bố default-deny NetworkPolicy đã bảo vệ host agent nếu chưa test.

### Lab K — Troubleshoot policy không enforce

Giả định:

~~~text
kubectl get networkpolicy -> default-deny exists
Pod A -> Pod B -> connection succeeds unexpectedly
Pod A and B are on different nodes
~~~

**Nhiệm vụ:**

1. Kiểm tra `podSelector`, labels, namespace và `policyTypes`.
2. Liệt kê tất cả policies chọn Pod B (ingress) và Pod A (egress), tính allow union.
3. Xác minh CNI/network provider và policy feature mode.
4. Kiểm tra node agents trên cả hai nodes, policy convergence và flow logs.
5. Kiểm tra NAT/hostNetwork/other firewall/mesh paths.
6. Đề xuất positive/negative test xác nhận root cause.

**PASS:** Không dừng ở kết luận “Kubernetes bug”; xác định rõ API object, selector, CNI dataplane hay alternate path.

### Lab L — CNI migration tabletop

Tổ chức dự kiến chuyển từ network plugin A sang plugin B, trong cluster đang dùng Kubernetes NetworkPolicies và vendor-specific FQDN/host endpoint policies.

**Nhiệm vụ:**

1. Lập compatibility matrix cho NetworkPolicy API, selectors, ports, NAT, hostNetwork, FQDN, IPv6 và observability.
2. Phân loại policies portable và policies cần viết lại.
3. Xác định IPAM/routing/kube-proxy/MTU và node agent dependencies.
4. Thiết kế canary, acceptance tests, rollback và node replacement strategy.
5. Đặt điều kiện go/no-go: no unexpected allow, DNS/service health, all nodes enforced, flow visibility.

**Đầu ra:** Migration runbook có owner, timeline, dependencies, test evidence và rollback criteria. Không thực hiện CNI migration trên production trong lab này.

## 24. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Tạo NetworkPolicy thành công nghĩa là packet đã bị lọc.” | API server lưu resource; CNI/policy engine phải enforce. |
| “Mọi CNI plugin theo chuẩn đều hỗ trợ NetworkPolicy.” | CNI spec và Kubernetes NetworkPolicy API là hai lớp; feature support tùy implementation. |
| “Có lệnh `kubectl get networkpolicy` là bằng chứng enforcement.” | Cần CNI health, dataplane evidence và allowed/denied tests. |
| “Không có policy nghĩa là mọi traffic bị chặn.” | NetworkPolicy model mặc định allow cho Pod không bị isolate. |
| “Một policy ingress deny cũng chặn outbound.” | Ingress và egress isolation độc lập. |
| “Chỉ cần ingress allow ở destination là Pod-to-Pod connection chạy.” | Source egress và destination ingress đều phải allow nếu cả hai phía bị isolate. |
| “Policy được áp theo thứ tự YAML hoặc tên policy.” | NetworkPolicy chuẩn cộng dồn allow rules, không có first-match priority. |
| “Policy B không khai báo source X sẽ deny X dù Policy A allow.” | Một allow rule từ policy khác vẫn giữ quyền; cần sửa/gỡ rule cho phép. |
| “Một rule thiếu `from` chỉ cho phép Pod trong namespace.” | Rule không có peers có thể cho phép mọi source theo direction/ports đã định. |
| “Bỏ `ports` nghĩa là deny mọi port.” | Bỏ ports trong allow rule có nghĩa cho phép mọi ports từ peer được chỉ định. |
| “`podSelector: {}` luôn chọn mọi Pod trong cluster.” | Trong spec nó chọn mọi Pods trong namespace policy; peer semantics khác tùy namespace selector. |
| “podSelector và namespaceSelector đặt cùng peer là OR.” | Cùng peer object kết hợp AND; các peer list items riêng là OR. |
| “namespaceSelector an toàn vì namespace do Kubernetes tạo.” | Actor có quyền patch labels có thể đưa namespace vào allowlist. |
| “Label `team=prod` tự chứng minh workload production đáng tin.” | Labels phải được quản trị, admission/RBAC bảo vệ và audit. |
| “NetworkPolicy chuẩn có FQDN allowlist.” | API chuẩn dùng Pod/namespace selectors và CIDR ipBlock, không có FQDN field. |
| “ipBlock là cách tốt nhất để allow Pod nội bộ.” | Pod IP có thể đổi/NAT; ưu tiên Pod/namespace selectors cho workload peers. |
| “ipBlock luôn nhìn thấy client IP gốc.” | NAT/DNAT/SNAT và CNI dataplane có thể thay source/destination quan sát được. |
| “`except` được dùng CIDR ngoài parent CIDR.” | Các except CIDRs phải thuộc CIDR được khai báo. |
| “NetworkPolicy tự mở Service/Ingress/LoadBalancer.” | Policy chỉ allow/deny flows; Service/Ingress/route là tài nguyên khác. |
| “containerPort mở firewall port.” | containerPort là metadata; Service và NetworkPolicy có vai trò riêng. |
| “Default-deny egress không ảnh hưởng DNS.” | DNS cũng là egress traffic và cần allow resolver path thực tế. |
| “DNS chỉ dùng UDP 53.” | Có thể cần TCP 53; NodeLocal DNSCache/custom resolvers có đường khác. |
| “CoreDNS luôn ở kube-system với label k8s-app=kube-dns.” | Namespace/labels phụ thuộc cluster; cần inventory thực tế. |
| “HostNetwork Pods luôn chịu NetworkPolicy chuẩn.” | Behavior hostNetwork không portable/được định nghĩa thống nhất; phụ thuộc CNI. |
| “Default-deny bảo vệ host traffic và node endpoints.” | Host/node traffic cần CNI host policies/firewall phù hợp. |
| “NetworkPolicy chuẩn có rule cho ICMP/ARP.” | API chuẩn không có biểu diễn portable cho các protocol này. |
| “SCTP/endPort/named ports được mọi CNI hỗ trợ như nhau.” | Cần kiểm tra API version, feature support và plugin. |
| “NetworkPolicy có deny rule để phủ định allow rule.” | Standard API không có deny/priority; allow rules được cộng dồn. |
| “Một policy ở namespace nguồn đủ để bảo vệ cả hai chiều.” | Source egress và destination ingress có thể thuộc hai namespace/policies khác nhau. |
| “NetworkPolicy thay thế RBAC.” | RBAC kiểm soát API operations; NetworkPolicy kiểm soát network reachability. |
| “NetworkPolicy thay thế mTLS/TLS/authentication.” | Policy không mã hóa traffic hoặc xác minh application identity. |
| “Service mesh thay NetworkPolicy hoàn toàn.” | Mesh L7/mTLS và NetworkPolicy L3/L4 có thể bổ trợ; cả hai có dependencies. |
| “CNI fail-open/fail-closed luôn giống nhau.” | Failure mode phụ thuộc implementation/version/configuration. |
| “Một policy áp dụng ngay lập tức trên mọi node.” | Policy controller/dataplane có convergence; phải quan sát và test nhiều nodes. |
| “Xóa default-deny là rollback an toàn.” | Pod có thể trở về default allow nếu không còn policy isolate khác. |
| “Flannel tự enforce NetworkPolicy.” | Flannel thường cung cấp connectivity; cần xác định policy engine đi kèm. |
| “Cài thêm một CNI nữa sẽ sửa được NetworkPolicy.” | CNI/IPAM/dataplane có compatibility; migration cần kế hoạch chính thức. |
| “Flow log says allowed nghĩa ứng dụng sẽ hoạt động.” | TLS/auth, Service routing, app health và controls khác vẫn có thể fail. |
| “Flow log says denied chắc chắn là Kubernetes NetworkPolicy.” | Có thể do vendor policy, host firewall, cloud firewall hoặc mesh. |
| “Nếu một node test pass thì cả cluster pass.” | Cần cross-node tests và node agent coverage. |
| “CNI documentation có feature là cluster đang bật feature đó.” | Phải xác minh version, mode, add-on, node agents và config thực tế. |
| “Mở `0.0.0.0/0:443` là workaround egress an toàn.” | Mở rộng exfiltration surface; xác định endpoint/proxy/CIDR chính xác. |

## 25. Checklist triển khai và nghiệm thu

### 25.1. CNI support và platform readiness

- [ ] Xác định Kubernetes distribution/version và node OS/architecture.
- [ ] Inventory primary CNI, IPAM, dataplane, policy controller/agent và version.
- [ ] Xác nhận plugin enforce Kubernetes NetworkPolicy API, cả ingress và egress.
- [ ] Xác minh support cho selectors, ipBlock/except, protocols, named ports và endPort.
- [ ] Xác minh IPv4/IPv6, dual-stack, Service NAT, NodePort và LoadBalancer semantics.
- [ ] Xác minh hostNetwork/node-local DNS/node traffic behavior và giới hạn.
- [ ] Xác nhận node agents/controller healthy trên mọi nodes.
- [ ] Có policy verdicts/flow logs hoặc phương án kiểm chứng tương đương.
- [ ] Biết failure mode khi agent/controller/node restart hoặc unavailable.
- [ ] Có release notes, compatibility matrix, canary và rollback cho CNI upgrades.

### 25.2. Policy design và selectors

- [ ] Mỗi policy có owner, namespace, workload purpose và review date.
- [ ] `podSelector` chọn đúng Pods và không phụ thuộc labels do tenant tự sửa.
- [ ] Namespace labels dùng cho trust zones có RBAC/admission bảo vệ.
- [ ] Kết hợp namespaceSelector + podSelector trong cùng peer khi cần AND.
- [ ] Tách peer list items có chủ ý vì chúng được OR.
- [ ] Empty selectors được review theo scope chính xác.
- [ ] `policyTypes` khai báo tường minh cho ingress/egress intent.
- [ ] Additive allow union của **mọi** policies chọn Pod đã được kiểm tra.
- [ ] Không giả định có deny/priority trong Kubernetes NetworkPolicy chuẩn.
- [ ] Ingress/egress được phân tích riêng cho cả source và destination Pods.
- [ ] Ports/protocols ghi tường minh; named/endPort đã xác minh support.
- [ ] `ipBlock` chỉ dùng cho CIDRs phù hợp; `except` nằm trong parent CIDR.
- [ ] Không dùng CIDR allowlist thay selectors cho Pods nội bộ nếu không cần.

### 25.3. DNS, Service và external traffic

- [ ] DNS resolver/namespace/labels/IP/port được inventory thực tế.
- [ ] Allow UDP và TCP 53 khi resolver cần; NodeLocal DNS path được test.
- [ ] Ingress controller/backend policies được tách và source identity chính xác.
- [ ] Service/ClusterIP/NodePort/LoadBalancer translation và NAT đã được test.
- [ ] `externalTrafficPolicy`/source IP preservation/health probes được xác minh.
- [ ] External egress dùng proxy/FQDN extension/CIDR/private endpoint đã duyệt.
- [ ] Không mở `0.0.0.0/0`/`::/0` hoặc mọi ports để sửa timeout.
- [ ] Metadata/identity endpoints được phân biệt với node role metadata.
- [ ] CNI host endpoint/firewall policies được xem xét cho hostNetwork/node traffic.

### 25.4. Rollout, tests và observability

- [ ] Có dependency inventory và flow observation trước default-deny.
- [ ] Có positive test cho mỗi approved connection.
- [ ] Có negative test cho peer/port/CIDR ngoài allowlist.
- [ ] Test source egress và destination ingress cùng lúc.
- [ ] Test từ nhiều nodes và node pool/architecture cần hỗ trợ.
- [ ] Có canary namespace/node pool và rollback criteria.
- [ ] Policy convergence và CNI programming errors được giám sát.
- [ ] Application readiness/latency/error rates được theo dõi khi rollout.
- [ ] Flow logs/verdicts được bật với retention/access/PII review.
- [ ] Policy/API changes được audit và GitOps/IaC version-control.
- [ ] CNI upgrade/migration có regression tests và owner.

### 25.5. Vận hành và incident response

- [ ] Có runbook cho fail-open và overblocking.
- [ ] Có quy trình xác định CNI vs NetworkPolicy vs NAT vs cloud firewall.
- [ ] Không dùng hostNetwork/privileged hoặc mở CIDR rộng làm workaround.
- [ ] Có thể tính effective allow union và xác định policy owner.
- [ ] Có node-level evidence khi policy không được enforce trên một node.
- [ ] Có kế hoạch xử lý CNI agent down/policy convergence failure.
- [ ] Có quy trình rollback mà không vô tình quay lại default allow.
- [ ] Incident records không chứa secrets/payloads.
- [ ] Sau incident có positive/negative tests và xác minh all-node enforcement.

## 26. Tổng kết

**Kubernetes NetworkPolicy là một cơ chế allowlist L3/L4 cho Pod, còn CNI/network provider là thành phần phải biến API policy thành enforcement thực tế.**

1. **NetworkPolicy không tự chặn packet:** API server lưu resource; CNI/policy engine phải hỗ trợ và lập trình dataplane.
2. **Mặc định là allow cho Pod chưa bị isolate:** ingress và egress được cô lập độc lập khi policy chọn Pod với policy type tương ứng.
3. **Allow rules cộng dồn:** Kubernetes NetworkPolicy chuẩn không có deny/priority; một policy khác vẫn có thể cho phép traffic.
4. **Selectors cần đọc chính xác:** Pod selector, namespace selector, AND/OR và labels là ranh giới quyền; bảo vệ labels và mọi policy chọn cùng Pod.
5. **Hai phía của connection cần đồng ý:** source egress và destination ingress đều phải cho phép khi cả hai đã isolate.
6. **DNS, Service và NAT không thể bỏ qua:** resolver, NodePort, LoadBalancer, hostNetwork, node-local DNS và metadata endpoints có semantics phụ thuộc CNI.
7. **Không có FQDN/L7 trong API chuẩn:** dùng proxy, service mesh, gateway, host policy hoặc vendor extension khi cần, đồng thời hiểu phạm vi của chúng.
8. **CNI support phải được nghiệm thu:** version/mode/agent health, cross-node tests, policy verdicts, failure mode và rollback đều cần bằng chứng.
9. **Defense in depth:** NetworkPolicy bổ trợ RBAC, Pod Security, mTLS, IAM, cloud firewall và runtime monitoring; không thay thế các lớp đó.
10. **Rollout có trách nhiệm:** inventory dependencies, canary, positive/negative tests, monitor và rollback trước khi áp default-deny rộng.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi đúng không chỉ là *“Đã tạo NetworkPolicy chưa?”* mà là **“Pod nào đang bị isolate theo ingress/egress, tổng hợp những policy nào đang cho phép traffic, CNI/version nào thực thi chúng, và chúng ta đã chứng minh bằng flow evidence rằng đường được duyệt chạy còn đường ngoài allowlist bị chặn trên tất cả nodes chưa?”**

## Tài liệu tham khảo chính thức

1. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): semantics, selectors, ingress/egress, additive rules và giới hạn hostNetwork.
2. [Kubernetes — Declare Network Policy](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/): tạo và thử nghiệm NetworkPolicy.
3. [Kubernetes — NetworkPolicy API reference](https://kubernetes.io/docs/reference/kubernetes-api/networking/network-policy-v1/): schema, peer, ports và policyTypes.
4. [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP, NodePort, LoadBalancer và Service routing.
5. [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): DNS names và cluster resolver.
6. [Kubernetes — CNI](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/): network plugin integration.
7. [CNI specification and plugins](https://github.com/containernetworking/cni): CNI interfaces and plugin ecosystem.
8. [Calico — Network Policy](https://docs.tigera.io/calico/latest/network-policy/): Kubernetes/Calico policy and dataplane behavior.
9. [Cilium — Network Policies](https://docs.cilium.io/en/stable/security/policy/): Kubernetes and Cilium policy, identities and observability.
10. [Antrea Documentation](https://antrea.io/docs/): Antrea network policy, agent and dataplane.
11. [Amazon EKS — Network Policies](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html): AWS VPC CNI NetworkPolicy support and configuration.
12. [Google Kubernetes Engine — Network Policy](https://cloud.google.com/kubernetes-engine/docs/how-to/network-policy): GKE network policy enablement and implementation constraints.
13. [Azure Kubernetes Service — Network Policies](https://learn.microsoft.com/en-us/azure/aks/use-network-policies): AKS network policy options and CNI considerations.
14. [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): node placement interactions for network agents.
15. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container network and runtime security context.

> **Giới hạn áp dụng:** NetworkPolicy semantics chuẩn có thể khác các policy CRDs của vendor. Support cho SCTP, endPort, named ports, hostNetwork, host endpoints, NodePort, NAT, FQDN, IPv6 và failure modes phụ thuộc Kubernetes version, CNI/provider version, dataplane mode và cấu hình cluster. Tài liệu/manifest trong bài là mẫu học tập, không phải policy có thể áp dụng nguyên văn cho mọi môi trường. Trước production rollout, xác minh đúng provider docs/version, inventory dependencies, kiểm thử nhiều nodes, có canary/rollback và bằng chứng policy verdict. **Không dùng default-deny diện rộng, đổi CNI hoặc mở CIDR toàn cục để thử nghiệm trên cluster production.**

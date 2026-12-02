# Điều kiện CNI phải thực thi NetworkPolicy

> **Chương:** NetworkPolicy  
> **Bối cảnh:** Kubernetes cho phép người vận hành khai báo ý định giới hạn luồng mạng giữa các Pod và với những endpoint bên ngoài. Tuy nhiên, tạo một resource `NetworkPolicy` thành công trên API server **không đồng nghĩa traffic đã bị chặn**. Việc cho phép/chặn packet cần một **dataplane có hỗ trợ và thực thi NetworkPolicy**, thường do CNI plugin, network policy agent hoặc giải pháp mạng do nhà cung cấp tích hợp đảm nhiệm. Bài này phân tích đầy đủ hợp đồng giữa Kubernetes API, CNI, kube-proxy/Service và chính sách mạng; hướng dẫn một phòng lab thực tế kiểm tra *trước policy → sau policy → bỏ policy*, cùng các trường hợp đặc biệt và runbook vận hành an toàn.

## Mục tiêu học tập

Kết thúc bài, bạn có thể:

1. Giải thích vì sao Kubernetes **NetworkPolicy API** và năng lực **enforcement của network dataplane** là hai thành phần khác nhau.
2. Xác định điều kiện một cluster có thể thực thi NetworkPolicy: plugin hỗ trợ, controller/agent hoạt động, chính sách tới đúng node, tính năng/traffic path được hỗ trợ và không có cấu hình bypass.
3. Phân biệt policy **Ingress** và **Egress** với Pod, không nhầm `Ingress` networking resource dành cho HTTP edge với `NetworkPolicy.spec.ingress`.
4. Hiểu *default allow*, điều kiện một Pod trở thành *isolated*, quy tắc hợp nhất **additive allow** và điều kiện chấp nhận luồng hai chiều.
5. Đọc chính xác `podSelector`, `namespaceSelector`, `ipBlock`, `ports`, `protocol`, `policyTypes` và phạm vi namespace.
6. Thực hành kiểm chứng CNI **có thực sự chặn** traffic bằng Pod server, Pod client được phép và Pod client bị từ chối.
7. Phân biệt kết quả kiểm tra **DNS**, **Service ClusterIP** và **Pod IP trực tiếp**, tránh ngộ nhận lỗi Service/DNS là bằng chứng policy chặn đúng.
8. Hiểu những ngoại lệ/khác biệt theo CNI: `hostNetwork`, node-local traffic, NAT, `NodePort`, `LoadBalancer`, SCTP, named port, Windows, IPv6 và các policy ngoài Kubernetes API tiêu chuẩn.
9. Chẩn đoán `kubectl apply` thành công nhưng traffic vẫn qua, hoặc traffic bị chặn ngoài ý muốn, bằng Events, Pod labels, NetworkPolicy selectors, agent health và packet-flow evidence.
10. Thiết kế rollout *least privilege*, default-deny, DNS/egress exceptions, quan sát, rollback và phân chia trách nhiệm giữa application, platform và security.

---

## 1. NetworkPolicy là hợp đồng khai báo, không tự biến thành firewall

Xét một YAML:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-only
  namespace: demo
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
              role: trusted-client
      ports:
        - protocol: TCP
          port: 8080
```

Kubernetes API server có thể chấp nhận resource này. Nó có nghĩa: **những Pod `app=api` trong namespace `demo` chỉ được nhận các kết nối ingress mà các policy cho phép**, theo tập quy tắc chuẩn và các ngoại lệ của network model. Nhưng ai thực thi?

- **API server:** lưu object NetworkPolicy và làm các validation chuẩn.
- **Scheduler:** chọn node cho Pod dựa trên scheduling constraints; không phải firewall engine chính của NetworkPolicy.
- **kubelet/container runtime:** tạo Pod, gọi CNI theo quy trình setup mạng.
- **CNI/plugin, policy controller/agent hoặc network dataplane được provider quản lý:** quan sát policies/endpoints, giải quyết selectors, lập trình các quy tắc filtering/forwarding phù hợp.
- **kube-proxy hoặc Service dataplane thay thế:** xử lý Service routing/load balancing; **kube-proxy bản thân nó không được coi là NetworkPolicy implementation chuẩn**.
- **Ứng dụng:** lắng nghe TCP/UDP port thực; readiness, auth và TLS là chuyện khác.

```mermaid
flowchart TD
    YAML["NetworkPolicy manifest"] --> API["kube-apiserver"]
    API --> STORE["Lưu NetworkPolicy object"]
    STORE --> CTRL["Policy-aware CNI/controller/agent"]
    CTRL --> MAP["Resolve Pod/Namespace labels, IPs, ports"]
    MAP --> RULE["Lập trình dataplane: eBPF / iptables / OVS / platform rules..."]
    RULE --> PACKET{"Gói tin Pod ↔ Pod / external"}
    PACKET -->|"Được allow"| DEST["Đến endpoint nếu routing/app khỏe"]
    PACKET -->|"Bị drop/reject"| BLOCK["Traffic không tới đích"]
    STORE -. "Object tồn tại không tự chứng minh enforcement" .-> PACKET
```

**Thông điệp trọng tâm:** `kubectl apply -f networkpolicy.yaml` trả `created` hoặc `configured` chỉ chứng minh API lưu desired state. Một CNI không hỗ trợ NetworkPolicy có thể **bỏ qua** toàn bộ policy, khiến traffic vẫn đi như trước.

### 1.1. Vì sao Kubernetes tách policy API khỏi dataplane?

Kubernetes định nghĩa resource và semantics chung, nhưng không quy định mọi cluster phải dùng cùng một cách chuyển packet. Các nền tảng có thể dùng:

- Linux **iptables/nftables** hoặc quy tắc kernel liên quan.
- **eBPF** tại những điểm hook do CNI lập trình.
- **Open vSwitch (OVS)** hoặc virtual switching.
- **Cloud network security controls** theo tích hợp provider.
- Nhiều thành phần phối hợp giữa CNI routing, policy engine và network proxy.

Các lựa chọn này tạo sự linh hoạt, nhưng cũng khiến người học phải **xác minh hỗ trợ đúng implementation/version/traffic path**, thay vì chỉ nhìn `kubectl get networkpolicy`.

### 1.2. CNI đã cấp Pod IP không có nghĩa đã hỗ trợ NetworkPolicy

Một CNI có thể rất giỏi:

```text
Tạo veth/interface → cấp Pod IP → tạo route → Pod-to-Pod connectivity
```

nhưng **không có** thành phần quan sát `NetworkPolicy` và lập trình firewall. NetworkPolicy resource vẫn có thể được API server chấp nhận vì API và dataplane là hai phần khác nhau.

Một số cluster dùng **CNI chaining**: thành phần A thiết lập Pod networking, thành phần B thực thi policy. Một số cloud provider có policy addon được cài riêng. Vì thế câu hỏi chính xác không phải chỉ là “cluster dùng CNI tên gì?”, mà là **“dataplane nào đang enforcing Kubernetes NetworkPolicy, trên những node/Pod/traffic path nào?”**

### 1.3. Đây là tài nguyên namespaced

`NetworkPolicy` thuộc namespace và `spec.podSelector` chọn **Pod trong cùng namespace của chính policy**.

Ví dụ:

```yaml
metadata:
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: api
```

Chỉ các Pod `app=api` ở namespace `payments` là **đối tượng được bảo vệ** trực tiếp bởi policy này. Các trường `from`/`to` có thể tham chiếu Pod từ namespace khác bằng `namespaceSelector`, nhưng điều đó **không biến policy thành cluster-scoped resource**.

---

## 2. Ba điều kiện tối thiểu để kỳ vọng policy có hiệu lực

### 2.1. Điều kiện A — Có network implementation hỗ trợ policy

Kiểm tra documentation và cấu hình cụ thể của CNI/provider:

- CNI/agent có hỗ trợ **Kubernetes NetworkPolicy v1** hay không?
- Hỗ trợ cả **Ingress** và **Egress** hay chỉ một tập con?
- Node class/OS đang dùng có hỗ trợ không?
- Các policy có được đồng bộ tới node đang chạy Pod cần bảo vệ không?
- Traffic path qua Service, NodePort, LoadBalancer, `hostNetwork`, IPv6 có nằm trong phạm vi enforcement được công bố không?
- Có cần bật feature flag, DaemonSet agent hoặc network-policy addon riêng không?

Không khẳng định “cài Kubernetes là mặc định có NetworkPolicy enforcement”. Nhiều môi trường cần cấu hình plugin phù hợp.

### 2.2. Điều kiện B — Policy chọn đúng Pod và đúng luồng

CNI dù hoạt động hoàn hảo vẫn **không chặn** nếu policy không chọn Pod đích hoặc bạn kiểm tra nhầm chiều traffic.

Ví dụ:

```yaml
spec:
  podSelector:
    matchLabels:
      app: checkout
```

Nếu Pod thực có label `app: payment`, policy không bảo vệ Pod đó. Nếu policy chỉ có `policyTypes: [Ingress]`, nó **không tự hạn chế egress** của những Pod này.

Vì vậy, thất bại của phép thử “request vẫn thành công” có thể do **selector/scope**, không nhất thiết do CNI không hỗ trợ.

### 2.3. Điều kiện C — Dataplane đã reconcile và phép thử phản ánh đúng đường mạng

Ngay cả khi CNI có hỗ trợ:

- NetworkPolicy controller/agent có thể đang lỗi, chưa Ready hoặc chưa đồng bộ.
- Pod mới chưa có IP/kết nối ổn định.
- Endpoint labels có thể đã đổi và propagation đang diễn ra.
- Existing TCP connection có thể tồn tại, policy engine không nhất thiết cắt ngay kết nối đã được thiết lập.
- Traffic có thể đi qua node/hostNetwork, NAT, LB hoặc alternate interface không được policy implementation xử lý như bạn nghĩ.
- Một policy **khác** có thể cho phép luồng do NetworkPolicy có **additive allow semantics**.

**Kiểm thử bắt buộc có hai phần:** cấu hình đúng theo semantics *và* traffic-level observation từ đúng nguồn tới đúng đích sau khi controller đã đồng bộ.

### 2.4. Checklist bằng chứng nhiều tầng

| Bằng chứng | Có chứng minh enforcement? | Lưu ý |
| --- | --- | --- |
| `kubectl apply` thành công | **Không** | Chỉ chứng minh API đã nhận |
| `kubectl get networkpolicy` thấy object | **Không** | Object có thể bị CNI bỏ qua |
| Có CNI DaemonSet | **Chưa đủ** | Có thể chỉ làm routing/IPAM |
| CNI release notes công bố hỗ trợ NP | **Chưa đủ cho cluster cụ thể** | Cần kiểm tra cấu hình/version/path |
| Controller/agent Pods Ready | **Một tín hiệu** | Chưa chứng minh policy đúng selector |
| Pod bị chọn + rule expected | **Một điều kiện** | Còn policy khác/NAT/hostNetwork |
| Kết nối mới bị chặn sau policy | **Bằng chứng thực tế cho luồng đó** | Cần positive control và baseline |
| Bỏ policy, kết nối hồi phục | **Bằng chứng mạnh hơn** | Tránh nhầm app/backend/DNS đang chết |
| Flow logs/verdict của CNI | **Hỗ trợ rất hữu ích** | Tên/log phụ thuộc implementation |
| Kiểm thử nhiều node/IPv4/IPv6/path | **Bằng chứng độ bao phủ** | Vẫn không thay security audit toàn diện |

---

## 3. Phân biệt NetworkPolicy ingress/egress với Ingress HTTP resource

Hai từ gần giống nhau nhưng khác chức năng:

| Tên | Loại API | Chức năng |
| --- | --- | --- |
| `Ingress` | `networking.k8s.io/v1`, `kind: Ingress` | Định tuyến HTTP/HTTPS từ edge vào Service |
| `NetworkPolicy.spec.ingress` | Trường của `kind: NetworkPolicy` | Cho phép **incoming connections** tới các Pod được chọn |
| `NetworkPolicy.spec.egress` | Trường của `kind: NetworkPolicy` | Cho phép **outgoing connections** từ các Pod được chọn |
| `Gateway`/`HTTPRoute` | Gateway API | Quản lý listener và routing đến backend |
| Service `ClusterIP` | Core API Service | Virtual IP và backend selection |

Một Ingress rule mở đường HTTPS tới backend **không tự viết NetworkPolicy ingress allow** cho Pod. Nếu backend bị default-deny ingress, phải cho phép đúng **source mà CNI nhìn thấy** như ingress controller Pod namespace/labels hoặc đường nguồn được implementation xác định. Có thể cần quan sát SNAT và externalTrafficPolicy.

Tương tự, NetworkPolicy không cấp IP LoadBalancer, không terminate TLS và không chọn HTTP route theo path.

---

## 4. Default allow: trạng thái ban đầu khi chưa có policy chọn Pod

Theo semantics Kubernetes NetworkPolicy, một Pod **không bị policy ingress nào chọn** thường là *non-isolated for ingress* và có thể nhận traffic ingress theo chính sách mạng ở tầng này. Một Pod **không bị policy egress nào chọn** thường là *non-isolated for egress*.

Điều đó **không có nghĩa mọi packet chắc chắn tới đích**: còn NetworkPolicy do provider mở rộng, node firewall, security groups, NetworkPolicy khác, NetworkPolicy controller ngoài core API, NetworkPolicy do namespace khác tác động qua peer, routing, Service endpoints và app readiness.

### 4.1. Ví dụ namespace chưa áp NetworkPolicy

```text
Pod client-a → Pod server
Pod client-b → Pod server

Nếu chưa có NetworkPolicy nào chọn server cho ingress
  → NetworkPolicy API chưa đặt hạn chế ingress cho server.
```

Nếu hai đường đều hoạt động, đó là **baseline connectivity**. Baseline cần thiết để tránh nhầm `timeout` do DNS/Service sai với `timeout` do policy.

### 4.2. Isolation bắt đầu khi có policy chọn Pod ở chiều tương ứng

Ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-api-ingress
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress: []
```

Kết quả có chủ đích: Pod `app=api` được **isolate ingress**, và không có rule nào cấp phép incoming Pod traffic trong chính sách Kubernetes tiêu chuẩn, trừ những hành vi ngoại lệ/node traffic mà implementation có thể xử lý riêng.

`ingress: []` là **danh sách cho phép rỗng**, không phải “không có giới hạn”.

### 4.3. Egress riêng biệt

Ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-api-egress
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress: []
```

Pod được chọn bị cô lập **egress**. Policy này không tự hạn chế ingress.

**Mấu chốt:** Ingress isolation và egress isolation được xét **độc lập**. Một policy chọn Pod cho Ingress không làm Pod đó tự động mất egress theo semantics chuẩn.

### 4.4. Khi bỏ `policyTypes`, điều gì xảy ra?

Kubernetes suy `policyTypes` theo rules:

- Thường thêm **Ingress** theo mặc định nếu không khai báo.
- Thêm **Egress** khi có rules egress và `policyTypes` bị bỏ.

Nhưng với chính sách default-deny, nên **khai báo tường minh**:

```yaml
policyTypes:
  - Ingress
  - Egress
ingress: []
egress: []
```

Để tránh một manifest được đọc sai ý, không dựa vào suy luận field cho các policy nhạy cảm.

---

## 5. Additive allow: không có “deny rule” chuẩn trong NetworkPolicy v1

### 5.1. Policies cộng phép **allow**, không phải overwrite

Giả sử server được chọn bởi hai NetworkPolicies:

```text
Policy A: cho phép source role=frontend tới TCP 8080
Policy B: cho phép source role=monitor tới TCP 9090
```

Kubernetes standard NetworkPolicy dùng **union các kết nối được allow**. Policy B **không hủy** quyền mà Policy A đã cho phép. Không có trường `action: Deny` trong NetworkPolicy API chuẩn.

Vì vậy, một policy tên `default-deny` **không thắng** một policy khác cho phép traffic phù hợp. Nó tạo trạng thái isolation và đặt tập allow rỗng **ban đầu**; các policy allow khác vẫn mở những luồng được khai báo.

### 5.2. Nhiều rule trong một policy cũng additive

Ví dụ:

```yaml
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
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
    - from:
        - podSelector:
            matchLabels:
              role: monitoring
      ports:
        - protocol: TCP
          port: 9090
```

Pod `app=api` có thể được kết nối từ frontend tới 8080 **hoặc** monitoring tới 9090 (nếu không có phần policy khác chặn chiều đi và đường mạng hoạt động). Đừng hiểu hai rules là điều kiện phải cùng đúng trên **một** packet.

### 5.3. Egress + ingress của hai đầu phải cùng cho phép

Giả sử Pod A gọi Pod B:

```text
A ──TCP:8080──> B
```

Để một connection mới được NetworkPolicy cho phép theo mô hình Pod-to-Pod:

1. **Egress của A**: A không bị isolate egress, **hoặc** có một egress allow rule phù hợp.
2. **Ingress của B**: B không bị isolate ingress, **hoặc** có một ingress allow rule phù hợp.

```mermaid
flowchart LR
    A["Pod A: request sender"] --> EA{"A egress allowed?"}
    EA -->|No| X["Blocked by policy"]
    EA -->|Yes| IB{"B ingress allowed?"}
    IB -->|No| X
    IB -->|Yes| OK["Connection may proceed if routing/app work"]
```

Không đủ nếu chỉ mở ingress B nhưng A đang bị default-deny egress. Ngược lại, egress A cho phép không vượt được default-deny ingress B.

### 5.4. Return traffic và stateful tracking

Nhiều NetworkPolicy implementations **stateful** đối với các kết nối thông thường: traffic phản hồi của một kết nối đã được cho phép không phải luôn cần rule đảo chiều độc lập như một **kết nối mới**.

Tuy nhiên, không nên suy từ điều này rằng mọi packet UDP, ICMP, connection tracking timeout và protocol khác đều có cùng xử lý. Kiểm tra implementation và phép thử thực tế; thiết kế policy theo **hướng khởi tạo kết nối**.

### 5.5. “Deny all” có thể không có nghĩa tuyệt đối chặn node

NetworkPolicy spec có những phần không bảo đảm đầy đủ cho traffic tới/từ node, `hostNetwork` hoặc local network đặc biệt. Chính vì vậy, **không được coi namespace default-deny là ranh giới cô lập hạ tầng tuyệt đối**. Nó là công cụ segmentation cho những luồng Pod mà dataplane hỗ trợ.

---

## 6. Selectors: chọn đúng Pod và namespace

### 6.1. `spec.podSelector` chọn Pod bị áp chính sách

```yaml
metadata:
  namespace: storefront
spec:
  podSelector:
    matchLabels:
      app: checkout
```

Chọn Pod có `app=checkout` **trong namespace `storefront`**.

Một selector rỗng:

```yaml
podSelector: {}
```

chọn **mọi Pod trong namespace chứa NetworkPolicy**. Đây là mẫu thường dùng cho default-deny, nhưng có thể ảnh hưởng mọi workload trong namespace đó, kể cả DNS client, sidecars và rollout mới.

### 6.2. `from[].podSelector` không có `namespaceSelector`

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: client
```

Peer này chọn **Pod role=client trong cùng namespace với NetworkPolicy**.

Nó không mặc định chọn Pod `role=client` ở tất cả namespace.

### 6.3. `from[].namespaceSelector` chỉ chọn namespace

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access.example.invalid/tier: trusted
```

Peer này chọn **Pod thuộc các namespace** có nhãn matching, không yêu cầu thêm Pod label nào.

Một namespace được gắn nhãn quá rộng hoặc bị team khác sửa có thể vô tình làm nhiều Pod mới được phép. Namespace labels liên quan segmentation cần được quản trị bằng RBAC/admission và ownership.

### 6.4. Kết hợp `namespaceSelector` và `podSelector` **trong một item** là AND

Đây là điều cực kỳ quan trọng về thụt lề YAML.

**Muốn cho phép Pod `role=client` trong namespace `team=trusted`:**

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: trusted
        podSelector:
          matchLabels:
            role: client
```

Cả hai selectors thuộc **cùng một phần tử** của `from` → chọn các Pod role=client **và** ở namespace team=trusted.

### 6.5. Hai item riêng biệt là OR, có thể mở quá rộng

Cấu hình khác:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: trusted
      - podSelector:
          matchLabels:
            role: client
```

Có **hai peers**:

1. **Mọi Pod** ở namespace `team=trusted`.
2. **Mọi Pod role=client** trong cùng namespace với NetworkPolicy.

Đây là **OR**, không phải AND. Nếu người viết nhầm indentation, policy có thể mở traffic rộng hơn dự định mà API server không báo lỗi cú pháp.

### 6.6. `namespaceSelector: {}` và `podSelector: {}` không phải “chọn rỗng”

```yaml
namespaceSelector: {}
```

có thể match **mọi namespace** theo LabelSelector rỗng.

```yaml
podSelector: {}
```

có thể match **mọi Pod** trong phạm vi namespace của peer. Kết hợp rỗng có thể rộng tới toàn bộ Pods trong cluster tùy cấu trúc.

**Không dùng selector rỗng ở phần allow peers** khi bạn muốn chỉ mở một nhóm hẹp.

---

## 7. `ipBlock`: CIDR, `except` và các giới hạn theo NAT

Khi muốn mô tả đối tượng qua địa chỉ IP ngoài nhóm Pod labels, NetworkPolicy hỗ trợ `ipBlock`:

```yaml
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
          except:
            - 203.0.113.128/25
    ports:
      - protocol: TCP
        port: 443
```

Đây là ví dụ **mẫu** dùng dải tài liệu `203.0.113.0/24`, không phải public API endpoint thật cần truy cập. `except` loại trừ subnet con khỏi tập địa chỉ được phép bởi **peer này**.

### 7.1. `except` không tạo deny rule toàn cục

Nếu policy khác vẫn cho phép cùng traffic qua một rule phù hợp, **additive allow** có thể khiến kết nối được chấp nhận. `except` chỉ giới hạn **tập IP của rule `ipBlock` đó**, không phải một lệnh deny có ưu tiên cao hơn mọi NetworkPolicy khác.

### 7.2. `ipBlock` không phải thay thế đáng tin cho chọn Pod nội bộ

Một Pod IP có thể thay sau khi Pod được tạo lại. Cùng một IP có thể được IPAM cấp lại cho Pod khác trong tương lai.

Vì vậy, với Pod-to-Pod traffic nên ưu tiên `podSelector`/`namespaceSelector`. `ipBlock` thường hữu ích hơn với **địa chỉ ngoài cluster được quản lý theo CIDR**; cũng phải xem cách CNI xử lý Pod IP ranges, SNAT và các network identities.

### 7.3. NAT và Service có thể thay đổi địa chỉ mà policy nhìn thấy

Kubernetes docs lưu ý hành vi NetworkPolicy với `ipBlock` trong traffic qua Service/LoadBalancer/NAT có thể khác tùy thứ tự address translation và implementation.

Ví dụ:

```text
External client 198.51.100.10
   ↓ Cloud LoadBalancer có thể SNAT
Node/Ingress proxy
   ↓ Service DNAT
Backend Pod
```

NetworkPolicy ingress ở backend **có thể nhìn source** là IP client gốc, IP node, ingress proxy Pod, hoặc địa chỉ khác tùy đường đi và dataplane. Không thể chắc chắn `ipBlock: 198.51.100.0/24` có chặn đúng “client Internet” trên mọi cluster.

Tương tự, egress từ Pod tới ClusterIP có thể được đánh giá trước/sau DNAT tới backend Pod tùy implementation. **Không đoán bằng cách đọc YAML**; phải test đúng Service path và Pod IP path, thu flow logs nếu có.

### 7.4. Không có FQDN rule trong NetworkPolicy v1 tiêu chuẩn

Không thể viết chuẩn như:

```yaml
# KHÔNG PHẢI core Kubernetes NetworkPolicy schema
to:
  - fqdn: "api.example.com"
```

Một số sản phẩm có **CRD riêng** hỗ trợ FQDN/Layer 7 policy, nhưng đó là extension ngoài API chuẩn. DNS record có thể đổi IP; chuyển hostname thành một CIDR tĩnh cũng không bảo đảm phù hợp với CDN/multi-region dịch vụ ngoài.

Nếu sản phẩm yêu cầu allow FQDN, cần xác minh CNI CRD, DNS policy và cách theo dõi IP thay đổi của implementation cụ thể.

---

## 8. Ports, protocol, named port và ICMP

### 8.1. TCP/UDP ports

Ví dụ:

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: client
    ports:
      - protocol: TCP
        port: 8080
      - protocol: UDP
        port: 5353
```

`port` trong ingress là **port của đích**, tức Pod được bảo vệ; egress `port` thường là **destination port** của connection đi ra, không phải source ephemeral port mà client chọn.

Không mở TCP 80 rồi nghĩ UDP 80 cũng được mở: protocol là thành phần match riêng.

### 8.2. Named ports

Một container:

```yaml
ports:
  - name: http
    containerPort: 8080
    protocol: TCP
```

Policy có thể tham chiếu:

```yaml
ports:
  - protocol: TCP
    port: http
```

Named port resolution có semantics và giới hạn theo chiều ingress/egress và implementation. Với ingress, tên thường được giải theo Pod đích được bảo vệ. Với egress và nhiều destination Pods/named ports, cần kiểm tra tài liệu/API và CNI thực tế. Nếu đang chẩn đoán compatibility, dùng **numeric destination port** là cách thử đơn giản hơn.

### 8.3. SCTP và `endPort`

NetworkPolicy v1 API hỗ trợ các trường/protocol như SCTP và `endPort` theo Kubernetes version, nhưng **không có bảo đảm mọi CNI/runtime đều thực thi** chúng giống TCP/UDP.

Ví dụ một port range cho TCP:

```yaml
ports:
  - protocol: TCP
    port: 8000
    endPort: 8010
```

Trước khi dùng port ranges hoặc SCTP làm security boundary, xác minh CNI docs/version/node OS và thực hiện **negative test**. Nếu unsupported, một policy có thể không cho kết quả mong muốn dù manifest hợp schema.

### 8.4. ICMP, ARP, non-TCP/UDP traffic

Core NetworkPolicy không cung cấp một ngôn ngữ đầy đủ để lọc tất cả loại packet như host firewall. Việc ICMP ping hoặc ARP có bị chặn hay không **không được tiêu chuẩn hóa đầy đủ** như rules TCP/UDP/SCTP.

Vì vậy:

- **Không dùng `ping` là bài test duy nhất** để chứng minh NetworkPolicy enforcement.
- Test bằng TCP tới port có server thật đang listen.
- Với ICMP/host control protocols, cần CNI/provider security controls tương ứng.
- Một `ping` thành công dưới default-deny **không tự chứng minh** TCP NetworkPolicy đã bị bỏ qua.

---

## 9. Vì sao cần lab có positive và negative controls?

Một phép thử “Pod B không gọi được server” có thể có nhiều nguyên nhân:

- Server chưa Ready.
- Service selector sai, không có EndpointSlice.
- DNS không resolve.
- CNI routing hỏng.
- Node firewall chặn.
- NetworkPolicy chặn.
- Image của client không có `wget`.
- TCP port không mở.
- Test kết nối cũ/cached.
- Một cloud security group chặn trước khi traffic tới NetworkPolicy.

Nếu chỉ thấy timeout, ta chưa biết CNI đã thực thi NetworkPolicy.

Một phép thử tốt gồm:

1. **Baseline:** Trước policy, cả source được phép và source dự kiến bị chặn **đều gọi được** đích.
2. **Positive control:** Sau policy, source được phép **vẫn gọi được**.
3. **Negative control:** Sau policy, source bị từ chối **không gọi được** qua đúng protocol/port/path.
4. **Reversal:** Bỏ policy, source từng bị từ chối **gọi lại được**.
5. **Cross-check:** Xem selectors, node placements, CNI health, policy conditions/logs và đường Service/PodIP.

```mermaid
flowchart LR
    BEFORE["Không policy: Allowed + Denied client đều connect"] --> APPLY["Apply ingress NetworkPolicy"]
    APPLY --> TEST{"Test TCP mới từ từng client"}
    TEST --> PASS["Allowed client connect; Denied client blocked"]
    TEST --> FAIL["Nếu cả hai pass hoặc cả hai fail → điều tra"]
    PASS --> REMOVE["Delete chỉ policy lab"]
    REMOVE --> RESTORE["Denied client connect lại"]
```

**Lưu ý:** Đây là kiểm chứng **đối với luồng được thử**, không phải security certification cho mọi node/OS/network path của cluster. Nếu cluster không có CNI hỗ trợ policy, kết quả negative control có thể vẫn `200 OK` — đó là một phát hiện quan trọng cần báo platform team, không phải lý do chỉnh policy ngẫu nhiên.

---

## 10. Chuẩn bị thực hành an toàn

> **Phòng lab:** Namespace duy nhất `np-enforcement-lab`, một NGINX server, hai clients BusyBox và các NetworkPolicies chỉ nằm trong namespace này. Không sửa `kube-system`, CNI DaemonSets, host firewall, cluster DNS hoặc NetworkPolicy của workload dùng chung. Chỉ áp dụng trên cluster thử nghiệm hoặc namespace bạn có quyền quản lý.

### 10.1. Kiểm tra kubeconfig và cluster

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl get nodes -o wide
```

Nếu context đang trỏ production, **không chạy lab**. Tạo namespace mới có thể bị admission/ResourceQuota/PSS chặn; đừng tắt các chính sách để thực hiện bài học.

### 10.2. Kiểm tra quyền

```bash
kubectl auth can-i create namespaces

kubectl auth can-i create deployments.apps -n np-enforcement-lab
kubectl auth can-i create services -n np-enforcement-lab
kubectl auth can-i create networkpolicies.networking.k8s.io -n np-enforcement-lab
kubectl auth can-i get pods -n np-enforcement-lab
kubectl auth can-i create pods/exec -n np-enforcement-lab
```

Lệnh `can-i` là kiểm tra RBAC, không chứng minh CNI có enforcement hoặc cluster admission chấp nhận manifest.

### 10.3. Kiểm tra dữ liệu CNI một cách thận trọng

Một số plugin chạy dưới `kube-system`, một số dưới namespace khác, có tên DaemonSet khác nhau hoặc do provider quản lý ngoài cluster:

```bash
kubectl -n kube-system get daemonsets
kubectl -n kube-system get deployments

kubectl get networkpolicies -A
```

Chỉ đọc những gì RBAC cho phép, không dựa vào một DaemonSet name suy diễn mọi feature. Nếu không có quyền, lấy thông tin CNI type/version/enforcement mode qua platform team. **Không tự xóa hoặc restart CNI Pods để “test firewall”.**

### 10.4. Tạo namespace riêng

```bash
kubectl create namespace np-enforcement-lab

kubectl get namespace np-enforcement-lab
```

Nếu namespace đã tồn tại và chưa xác định owner, không dùng lại rồi xóa; chọn namespace học tập khác được phê duyệt và thay tên trong mọi manifest/lệnh.

### 10.5. Công cụ và giả định

- `kubectl` có quyền tạo Deployment/Service/NetworkPolicy trong namespace lab.
- Client image `busybox:1.36` có `sh`, `wget`, `sleep`.
- Backend image `nginx:stable-alpine` có HTTP port 80.
- Cluster cho phép image theo registry/provenance/security policy.
- Trong cluster có dataplane Service/DNS hoạt động, và bạn sẽ dùng **Pod IP direct** khi cần loại DNS/Service khỏi bài test.
- Các phép thử chỉ tạo traffic HTTP rất nhỏ; không dùng stress test hay thay đổi policy cluster-wide.

---

## 11. Lab A — Tạo server và hai nguồn traffic có nhãn khác nhau

### 11.1. File `np-baseline.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: np-web
  namespace: np-enforcement-lab
  labels:
    app: np-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: np-web
  template:
    metadata:
      labels:
        app: np-web
        lab: np-enforcement
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "25m"
              memory: "64Mi"
            limits:
              cpu: "200m"
              memory: "128Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: np-web
  namespace: np-enforcement-lab
spec:
  type: ClusterIP
  selector:
    app: np-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: allowed-client
  namespace: np-enforcement-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: np-client
      access: allowed
  template:
    metadata:
      labels:
        app: np-client
        access: allowed
        lab: np-enforcement
    spec:
      containers:
        - name: client
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 360000"]
          resources:
            requests:
              cpu: "10m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: denied-client
  namespace: np-enforcement-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: np-client
      access: denied
  template:
    metadata:
      labels:
        app: np-client
        access: denied
        lab: np-enforcement
    spec:
      containers:
        - name: client
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 360000"]
          resources:
            requests:
              cpu: "10m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

**Lý do dùng ba Deployment riêng:**

- Các Pod có nhãn rõ và ổn định khi controller tạo lại.
- `allowed-client` và `denied-client` có **môi trường gần giống nhau**, chỉ khác label `access`.
- Backend có Service và readiness để dễ test HTTP.
- Các container client chỉ ngủ để ta `kubectl exec` chạy `wget` chủ động; không tạo traffic background gây nhiễu.

Nếu admission thêm sidecar, đổi Pod labels hoặc chính sách mặc định khác, cần kiểm tra **Pod live**. Trong namespace có default-deny được quản lý bởi cluster, baseline có thể bị chặn trước khi lab thêm policy; khi đó không thể quy kết cho policy của bài này.

### 11.2. Kiểm tra manifest trước khi apply

```bash
kubectl apply --dry-run=client -f np-baseline.yaml

kubectl apply --dry-run=server -f np-baseline.yaml
```

Server dry-run không tạo dataplane rules và **không chứng minh CNI enforcement**. Chỉ apply nếu đã chọn cluster/namespace thử nghiệm:

```bash
kubectl apply -f np-baseline.yaml
```

### 11.3. Chờ các Deployment Ready

```bash
kubectl -n np-enforcement-lab rollout status \
  deployment/np-web --timeout=180s

kubectl -n np-enforcement-lab rollout status \
  deployment/allowed-client --timeout=180s

kubectl -n np-enforcement-lab rollout status \
  deployment/denied-client --timeout=180s
```

Xem:

```bash
kubectl -n np-enforcement-lab get deploy,pods,svc -o wide

kubectl -n np-enforcement-lab get pods \
  -l lab=np-enforcement --show-labels
```

Nếu Pod chưa chạy/Ready, xử lý image pull, resource requests, admission, CNI sandbox và readiness trước. **Không kiểm tra NetworkPolicy khi baseline connectivity chưa khỏe.**

### 11.4. Lấy EndpointSlice và kiểm tra Service backend

```bash
kubectl -n np-enforcement-lab get endpointslices \
  -l kubernetes.io/service-name=np-web -o wide
```

Pod backend phải có Pod IP và endpoint Ready (trong điều kiện Service/Deployment đúng). Nếu EndpointSlice không có endpoint Ready, `wget` có thể thất bại vì **không có backend**, không chứng minh CNI chặn.

### 11.5. Baseline: cả hai clients đều gọi Service được

```bash
kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  wget -T 3 -qO- http://np-web:80/

kubectl -n np-enforcement-lab exec deployment/denied-client -c client -- \
  wget -T 3 -qO- http://np-web:80/
```

Cả hai lệnh nên trả HTML trang NGINX (hoặc response hợp lệ của image được thay) trong cluster không có policy khác tác động.

Nếu `wget` không hỗ trợ `-T` theo image của tổ chức, dùng flag timeout tương đương của công cụ HTTP sẵn có. **Không** dùng timeout quá dài khiến bài học tưởng ứng dụng treo.

### 11.6. Baseline qua Pod IP trực tiếp

Nếu shell phía máy thao tác hỗ trợ Bash, lấy một Pod IP thật:

```bash
WEB_IP="$(kubectl -n np-enforcement-lab get pods \
  -l app=np-web -o jsonpath='{.items[0].status.podIP}')"

printf 'Web Pod IP: %s\n' "$WEB_IP"

kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  wget -T 3 -qO- "http://$WEB_IP:80/"

kubectl -n np-enforcement-lab exec deployment/denied-client -c client -- \
  wget -T 3 -qO- "http://$WEB_IP:80/"
```

Khi `WEB_IP` rỗng, Pod chưa có IP: phải kiểm tra trạng thái và CNI Pod sandbox trước khi tiếp tục. Không dán nguyên placeholder `WEB_IP` vào URL.

**Tại sao test cả Service và Pod IP?** Nếu Service fails nhưng Pod IP works, nguyên nhân có thể là DNS, Service proxy, EndpointSlice hoặc đường xử lý đặc thù; không nên lập tức kết luận policy filtering bị hỏng.

---

## 12. Lab B — Chỉ cho client `access=allowed` gọi NGINX

### 12.1. File `np-allow-ingress.yaml`

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-ingress-allow-selected
  namespace: np-enforcement-lab
  labels:
    lab: np-enforcement
spec:
  podSelector:
    matchLabels:
      app: np-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: np-client
              access: allowed
      ports:
        - protocol: TCP
          port: 80
```

Phân tích:

- Policy **chỉ chọn** các Pod `app=np-web` trong namespace lab.
- `policyTypes: [Ingress]` chỉ isolate incoming traffic của server.
- `from` chọn client có hai nhãn `app=np-client` **AND** `access=allowed` trong cùng namespace.
- `ports` chỉ cho phép **TCP destination port 80**.
- `denied-client` không match `access=allowed`, nên không được mở quyền bởi policy này.
- Không có egress policy trong lab ở thời điểm này, nên egress của clients là non-isolated **nếu không có policy khác**.

### 12.2. Dry-run và apply

```bash
kubectl apply --dry-run=client -f np-allow-ingress.yaml
kubectl apply --dry-run=server -f np-allow-ingress.yaml
kubectl apply -f np-allow-ingress.yaml

kubectl -n np-enforcement-lab get networkpolicies -o wide

kubectl -n np-enforcement-lab describe networkpolicy \
  web-ingress-allow-selected
```

**Không nhầm output:** `networkpolicy.networking.k8s.io/web-ingress-allow-selected created` **chưa chứng minh** dataplane đang enforce.

### 12.3. Positive control: allowed-client vẫn được truy cập

```bash
kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  wget -T 3 -qO- http://np-web:80/
```

Dự kiến HTTP thành công. Nếu fail:

1. Kiểm tra server Ready và Service EndpointSlice.
2. Kiểm tra live Pod labels của client/server.
3. Kiểm tra egress policy khác đang chọn allowed-client hay không.
4. Kiểm tra CNI/network path.
5. So với kết quả qua Pod IP trực tiếp.

Một **positive control không thành công** khiến negative control mất giá trị chứng minh.

### 12.4. Negative control: denied-client bị chặn

```bash
kubectl -n np-enforcement-lab exec deployment/denied-client -c client -- \
  sh -c 'wget -T 3 -qO- http://np-web:80/ >/dev/null; printf "exit=%s\n" "$?"'
```

Trong một cluster có dataplane **thực thi policy này đúng** và không có policy khác allow traffic tương ứng, kết quả dự kiến là `exit` khác 0. Tùy CNI, `wget` có thể timeout hoặc nhận lỗi kết nối; NetworkPolicy **không bắt buộc** phải trả một dạng HTTP error như `403 Forbidden`.

**Nếu denied-client vẫn truy cập thành công**, chưa đủ để nói “CNI bị lỗi”. Hãy xác minh:

- Có policy khác select server và allow denied-client không?
- `podSelector` của policy có match Pod server thật không?
- Source Pod có các labels ngoài dự kiến không?
- CNI đã hỗ trợ/enforce Ingress NetworkPolicy trên node chưa?
- Có bypass path/hostNetwork/proxy không?
- Đang test kết nối mới hay reuse một connection cũ?
- Policy có được CNI agent đồng bộ không?

### 12.5. So sánh Service IP với Pod IP khi negative control không như dự kiến

```bash
kubectl -n np-enforcement-lab get pods \
  -l app=np-web -o wide

kubectl -n np-enforcement-lab get service np-web -o wide
```

Từ denied-client, thử **kết nối TCP mới** tới đúng Pod IP của NGINX và Service name. Nếu Service path khác direct Pod IP path, xem thứ tự NAT/Service handling của CNI và network policies. Không chỉnh DNS/Service rules khi chưa có bằng chứng.

### 12.6. Reversal: xóa đúng policy của lab

```bash
kubectl -n np-enforcement-lab delete networkpolicy \
  web-ingress-allow-selected
```

Sau khi controller/dataplane đồng bộ, thử lại:

```bash
kubectl -n np-enforcement-lab exec deployment/denied-client -c client -- \
  wget -T 3 -qO- http://np-web:80/
```

Nếu kết nối được khôi phục, bạn có chuỗi **baseline success → blocked by policy → success after removal**. Đây là bằng chứng thực tế mạnh cho enforcement của luồng test.

Nếu không khôi phục, xem policy khác, app health, Service endpoints và CNI agent; không chỉ tăng timeout rồi kết luận.

---

## 13. Lab C — Egress isolation và vì sao DNS rất dễ bị chặn

Trong lab A/B, chúng ta kiểm tra **ingress vào server**. Nhưng một Pod có thể được phép vào server mà vẫn không tạo kết nối được vì **egress của chính client** bị isolate.

### 13.1. Cần tách test direct Pod IP khỏi DNS

Giả sử tạo `default-deny egress` cho `allowed-client`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-allowed-client-egress
  namespace: np-enforcement-lab
spec:
  podSelector:
    matchLabels:
      app: np-client
      access: allowed
  policyTypes:
    - Egress
  egress: []
```

Áp dụng:

```bash
kubectl apply -f np-deny-egress.yaml
```

Chú ý `np-deny-egress.yaml` là **tên bạn lưu nội dung YAML ở trên**, không có file nào được tạo tự động bởi `kubectl`. Nếu không lưu thành file đúng, lệnh sẽ báo file không tồn tại.

Khi policy có hiệu lực, allowed-client không có egress allow nào từ policy của lab. Test tới **Pod IP trực tiếp** để loại bỏ DNS:

```bash
WEB_IP="$(kubectl -n np-enforcement-lab get pods \
  -l app=np-web -o jsonpath='{.items[0].status.podIP}')"

kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  sh -c "wget -T 3 -qO- http://$WEB_IP:80/ >/dev/null; echo exit=\$?"
```

Trong cluster có egress enforcement đúng, kết quả dự kiến là không kết nối được. **Nếu dùng `http://np-web`**, request có thể thất bại ngay từ DNS lookup, không chứng minh firewall đã chặn packet tới server port 80.

### 13.2. Cho phép egress tới backend Pod TCP 80

Sau khi đã thấy egress deny có tác dụng, thêm một policy **additive**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-client-to-web-egress
  namespace: np-enforcement-lab
spec:
  podSelector:
    matchLabels:
      app: np-client
      access: allowed
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: np-web
      ports:
        - protocol: TCP
          port: 80
```

Lưu file `np-allow-web-egress.yaml`, rồi:

```bash
kubectl apply -f np-allow-web-egress.yaml
```

Hai policies cùng chọn allowed-client:

```text
deny-allowed-client-egress: empty allow list
allow-client-to-web-egress: allow Pod app=np-web TCP:80

Union → egress tới Pod app=np-web TCP 80 được phép.
```

Test direct Pod IP:

```bash
kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  wget -T 3 -qO- "http://$WEB_IP:80/"
```

Điều kiện: server không bị một ingress deny khác chặn. Nếu đã xóa policy ingress ở Lab B, server đang non-isolated ingress theo core NetworkPolicy API (trừ policy khác).

### 13.3. Vì sao DNS vẫn lỗi dù direct Pod IP thành công?

Egress allow ở trên chỉ mở TCP 80 tới Pod app=np-web. DNS queries thường đi tới CoreDNS/kube-dns qua UDP/TCP 53 hoặc một local DNS resolver phù hợp.

Một request:

```text
wget http://np-web/
  ↓
resolver hỏi IP của np-web
  ↓
DNS traffic bị egress deny
  ↓
client không resolve tên, dù TCP tới Web Pod IP có thể được allow
```

Đây là **hành vi mong đợi** khi policy chưa có DNS exception.

### 13.4. DNS egress exception cần khớp triển khai thật

Một mẫu thường gặp cho CoreDNS truyền thống:

```yaml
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
```

Đây chỉ là **mảnh rule minh họa**, cần thêm vào `egress` của policy chọn đúng client Pod hoặc tạo policy mới. **Không copy máy móc** nếu cluster không đặt CoreDNS ở namespace/labels đó.

Các trường hợp khác:

- CoreDNS Pods có label `app.kubernetes.io/name: coredns` hoặc labels riêng.
- NodeLocal DNSCache có địa chỉ resolver ở node, không phải Pod CoreDNS theo cùng flow.
- Managed platform dùng DNS proxy riêng.
- IPv6 resolver có đường mạng và policy khác.
- CNI xử lý Service ClusterIP DNAT và host traffic theo cách riêng.

**Kiểm tra trước khi thêm DNS exception:**

```bash
kubectl -n kube-system get pods --show-labels
kubectl -n kube-system get services -o wide
kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  cat /etc/resolv.conf
```

Nếu không có quyền list `kube-system`, phối hợp platform team hoặc dùng một DNS path được họ cung cấp. Không tự mở `0.0.0.0/0` cho mọi port chỉ để “sửa DNS”.

### 13.5. Dọn policies egress của lab

Khi đã quan sát đủ:

```bash
kubectl -n np-enforcement-lab delete networkpolicy \
  deny-allowed-client-egress \
  --ignore-not-found

kubectl -n np-enforcement-lab delete networkpolicy \
  allow-client-to-web-egress \
  --ignore-not-found
```

Xác minh client có thể gọi lại Service bình thường:

```bash
kubectl -n np-enforcement-lab exec deployment/allowed-client -c client -- \
  wget -T 3 -qO- http://np-web:80/
```

Không dùng cleanup này trên namespace production; nó xóa chính sách egress đang giới hạn một workload. Bài lab chỉ được phép trong namespace riêng.

## 14. Lab D — Namespace default-deny và mở đúng traffic cần thiết

**Default-deny** là nền tảng của chiến lược least privilege: bắt đầu bằng trạng thái không cho phép các kết nối thông thường theo một hoặc hai chiều, sau đó bổ sung các NetworkPolicies allow cụ thể.

### 14.1. Default deny ingress cho toàn namespace

Manifest `np-default-deny-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: np-enforcement-lab
  labels:
    lab: np-enforcement
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

**Đọc từng thành phần:**

- `metadata.namespace`: chỉ áp dụng trong namespace lab.
- `podSelector: {}`: chọn mọi Pod của namespace.
- `policyTypes: [Ingress]`: isolate chiều incoming.
- `ingress: []`: không cấp phép incoming connection nào từ các rule của chính policy.

Sau khi áp dụng:

```bash
kubectl apply --dry-run=server -f np-default-deny-ingress.yaml
kubectl apply -f np-default-deny-ingress.yaml

kubectl -n np-enforcement-lab get networkpolicy \
  default-deny-ingress
```

Nếu không còn policies khác cho phép, cả `allowed-client` lẫn `denied-client` gọi `np-web` TCP 80 sẽ không được cho phép bởi core NetworkPolicy semantics. Tuy nhiên các special-case traffic và các chính sách khác có thể ảnh hưởng kết quả.

**Lưu ý:** Trên production, default-deny toàn namespace có thể làm hỏng readiness/service-to-service traffic nếu chưa có allow policies thích hợp. Trong bài này, chỉ tác động namespace lab mà bạn sở hữu.

### 14.2. Bổ sung allow policy không thay default-deny

Apply lại file `np-allow-ingress.yaml` từ Lab B:

```bash
kubectl apply -f np-allow-ingress.yaml
```

Mong đợi:

```text
default-deny-ingress: chọn toàn bộ Pod, allow rỗng.
web-ingress-allow-selected: chọn web Pod, allow client access=allowed tới TCP 80.

Union:
  allowed-client → web TCP 80 được phép.
  denied-client  → web TCP 80 không được phép bởi các policies lab.
```

Vì policies additive, **không cần xóa default-deny để mở một exception**.

### 14.3. Điều gì xảy ra với traffic từ controller/liveness probe?

Cẩn thận khi áp default-deny trong namespace thật:

- kubelet readiness/liveness probes chạy từ node/host path và có những hành vi đặc biệt không giống Pod client; hiệu lực policy còn phụ thuộc CNI và topology.
- Service mesh sidecars, admission-injected proxies có thể cần network flows đặc thù.
- Ingress/Gateway controller thường nằm ở namespace khác và kết nối đến backend Pod theo một source identity/IP phải xác minh.
- Monitoring scrapers hoặc metrics agents cần được cho phép nếu là Pod sources bình thường.
- DNS thường là **egress từ Pod** tới DNS resolver; ingress-only default deny **không tự chặn egress DNS** của client theo core semantics.
- Node health, CNI management và control-plane traffic có thể có ngoại lệ riêng.

Không dựa vào việc readiness probe thành công để kết luận incoming HTTP từ một application Pod đã được mở.

### 14.4. Default deny hai chiều

Một policy khác:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: np-enforcement-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

Nó isolate cả ingress và egress của mọi Pod được chọn trong namespace. Chỉ triển khai khi đã chuẩn bị allow rules cho DNS, ingress controller, app dependencies, metrics, auth, storage endpoints và các luồng khác thực sự cần thiết.

**Không dùng default-deny-all trong hệ thống đang chạy chỉ để thử “CNI có hoạt động không”**. Bài lab trước đó đã có cách an toàn hơn: chọn duy nhất web Pod hoặc client Pod và test có đối chứng.

### 14.5. Rollback namespace policy trong lab

```bash
kubectl -n np-enforcement-lab delete networkpolicy \
  web-ingress-allow-selected \
  --ignore-not-found

kubectl -n np-enforcement-lab delete networkpolicy \
  default-deny-ingress \
  --ignore-not-found

kubectl -n np-enforcement-lab delete networkpolicy \
  default-deny-all \
  --ignore-not-found
```

Chỉ xóa các policy do lab tạo. **Không** dùng `kubectl delete networkpolicy --all` trong namespace dùng chung vì có thể loại bỏ chính sách bảo vệ workload khác.

---

## 15. Lab E — Kiểm chứng selector cross-namespace

NetworkPolicy thuộc namespace của Pod được bảo vệ, nhưng một *peer selector* có thể chọn Pods từ namespace khác.

Đây là lab **tùy chọn**; cần quyền tạo thêm namespace thử nghiệm `np-peer-lab`. Nếu môi trường không cho phép, chỉ đọc và phân tích YAML mà không apply.

### 15.1. Tình huống

```text
namespace: np-enforcement-lab
  Pod np-web (destination)
  NetworkPolicy ingress cho web

namespace: np-peer-lab
  Pod external-allowed (role=api-client)
  Pod external-denied  (role=other)
```

Ta sẽ **chỉ mở** TCP 80 tới web cho client có `role=api-client` ở namespace được đánh nhãn `np-training=trusted`.

### 15.2. Không thay nhãn Namespace người khác

Tạo namespace riêng:

```bash
kubectl create namespace np-peer-lab
```

Nếu Namespace đã tồn tại và không chắc owner, **không sửa nhãn và không dùng lại**. Có thể chọn tên lab khác được phê duyệt.

Gắn nhãn **chỉ namespace mới tạo**:

```bash
kubectl label namespace np-peer-lab np-training=trusted
```

Việc gắn nhãn namespace có thể ảnh hưởng NetworkPolicies khác trong cluster nếu chúng match label này; vì vậy sử dụng nhãn riêng, đầy đủ ownership và chỉ thao tác môi trường lab.

### 15.3. Tạo hai client Pods trong namespace peer

Manifest `np-peer-clients.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: external-allowed
  namespace: np-peer-lab
  labels:
    role: api-client
    lab: np-enforcement
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 360000"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
---
apiVersion: v1
kind: Pod
metadata:
  name: external-denied
  namespace: np-peer-lab
  labels:
    role: other
    lab: np-enforcement
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 360000"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

Áp dụng và chờ Ready:

```bash
kubectl apply -f np-peer-clients.yaml

kubectl -n np-peer-lab wait \
  --for=condition=Ready pod/external-allowed --timeout=120s

kubectl -n np-peer-lab wait \
  --for=condition=Ready pod/external-denied --timeout=120s
```

### 15.4. Policy cross-namespace có AND selector

Manifest `np-allow-peer.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-allow-peer-namespace
  namespace: np-enforcement-lab
spec:
  podSelector:
    matchLabels:
      app: np-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              np-training: trusted
          podSelector:
            matchLabels:
              role: api-client
      ports:
        - protocol: TCP
          port: 80
```

Đây là **một** phần tử `from` chứa cả namespaceSelector và podSelector. Vì vậy, chỉ Pods thỏa **cả hai điều kiện** được policy này mở quyền.

### 15.5. Kiểm chứng chính xác

Trước khi test, xóa hoặc xác minh các policy allow khác trong namespace lab vì **một policy khác vẫn có thể mở** traffic từ `external-denied`.

Bảo đảm server Ready và baseline cross-namespace trước khi apply policy. Nếu cần, test:

```bash
kubectl -n np-peer-lab exec external-allowed -- \
  wget -T 3 -qO- http://np-web.np-enforcement-lab.svc.cluster.local/

kubectl -n np-peer-lab exec external-denied -- \
  wget -T 3 -qO- http://np-web.np-enforcement-lab.svc.cluster.local/
```

Các lệnh này giả định cluster DNS domain là `cluster.local`. Nếu cluster dùng domain khác, dùng DNS name thực từ cluster, hoặc truy cập **trực tiếp Pod IP** để loại bỏ DNS.

Apply:

```bash
kubectl apply -f np-allow-peer.yaml
```

Kiểm tra:

```bash
kubectl -n np-peer-lab exec external-allowed -- \
  wget -T 3 -qO- http://np-web.np-enforcement-lab.svc.cluster.local/

kubectl -n np-peer-lab exec external-denied -- \
  sh -c 'wget -T 3 -qO- http://np-web.np-enforcement-lab.svc.cluster.local/ >/dev/null; echo exit=$?'
```

**Expected nếu CNI support, selector đúng và không policy khác cho phép:**

- `external-allowed`: HTTP thành công.
- `external-denied`: kết nối mới không thành công.
- Sau xóa policy này và các ingress-isolating policies khác, kết nối lại thành công.

### 15.6. Xóa lab peer có kiểm soát

```bash
kubectl -n np-enforcement-lab delete networkpolicy \
  web-allow-peer-namespace --ignore-not-found

kubectl -n np-peer-lab delete pod external-allowed \
  --ignore-not-found

kubectl -n np-peer-lab delete pod external-denied \
  --ignore-not-found
```

Nếu namespace `np-peer-lab` **chỉ dành cho bài thử** và không có tài nguyên khác, có thể:

```bash
kubectl delete namespace np-peer-lab
```

Không xóa một namespace đã có trước hoặc không rõ owner.

---

## 16. Dùng `NetworkPolicy` với Service, Ingress/Gateway và LoadBalancer

### 16.1. Service ClusterIP không phải Pod được `podSelector` chọn

Một policy:

```yaml
spec:
  podSelector:
    matchLabels:
      app: api
```

bảo vệ **Pod app=api**, không chọn Service object có `metadata.labels.app=api`.

Service `ClusterIP` xử lý frontend, sau đó lưu lượng tới backend Pod; chính policy ở backend và tại client egress có thể quyết định khả năng kết nối. Địa chỉ mà CNI xét có thể phụ thuộc NAT order và dataplane.

### 16.2. Đường từ Ingress/Gateway controller vào backend

Giả sử:

```text
Internet client → LB → Ingress controller Pod → Service → Backend Pod
```

Nếu backend được default-deny ingress, người vận hành có thể cần allow **controller Pods** ở namespace tương ứng:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-ingress-controller-to-web
  namespace: np-enforcement-lab
spec:
  podSelector:
    matchLabels:
      app: np-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge-system
          podSelector:
            matchLabels:
              app: edge-proxy
      ports:
        - protocol: TCP
          port: 80
```

Đây là **ví dụ cấu trúc**, với namespace/Pod labels giả định `edge-system` và `app=edge-proxy`, không được apply nguyên văn nếu cluster không có đúng cấu trúc đó.

Nếu ingress traffic đi qua LB hostNetwork, node proxy, eBPF host dataplane hoặc source NAT, chính sách có thể phải được thiết kế khác. **Đừng cho phép cả `0.0.0.0/0` chỉ vì không biết source IP**; cần hỏi controller/network owner và đọc flow evidence.

### 16.3. NodePort/LoadBalancer phức tạp hơn Pod-to-Pod thuần

Ở các đường:

```text
External client
   ↓ NodePort/LoadBalancer
   ↓ kube-proxy/eBPF translation hoặc node routing
Backend Pod
```

NetworkPolicy có thể thấy địa chỉ source đã bị SNAT hoặc backend destination sau DNAT theo implementation. `externalTrafficPolicy: Local`/`Cluster` cũng có thể ảnh hưởng đường đi/source preservation, nhưng **không biến NetworkPolicy thành HTTP edge firewall**.

Do đó:

- Dùng edge/WAF/load balancer controls cho yêu cầu IP allowlist public khi phù hợp.
- Dùng NetworkPolicy để giới hạn backend Pod peers theo nguồn mà CNI thực tế quan sát.
- Test đường ingress public/private thật với traffic captures/flow logs được phê duyệt.
- Không dựa duy nhất vào `ipBlock` trong Pod NetworkPolicy để xây chính sách bảo vệ public edge khi NAT path chưa rõ.

### 16.4. TLS termination không làm NetworkPolicy trở thành L7 firewall

Nếu Ingress terminate TLS rồi forward HTTP, core NetworkPolicy vẫn thường đối chiếu **IP/Pod identity/namespace labels, protocol, port**, không đọc HTTP paths, headers hoặc JWT.

Muốn chặn `/admin` hoặc yêu cầu client certificate, phải dùng Ingress/Gateway auth/mTLS/WAF hoặc extension L7 của network product phù hợp. NetworkPolicy chuẩn không có trường `http.path` hay `tls.sni`.

### 16.5. Outbound tới public HTTPS APIs

Đây là yêu cầu thường gặp:

```text
Pod payment-worker → api.payment-provider.example:443
```

Core NetworkPolicy không hỗ trợ stable FQDN allowlist. Nếu dùng CIDR:

- Provider có thể thay đổi IP/CDN.
- Proxy/NAT và DNS answer order có thể khác.
- Allow `0.0.0.0/0` TCP 443 mở gần như mọi external destination IPv4 qua cổng đó, có thể quá rộng.
- Allow tới một egress gateway/proxy do platform quản lý thường dễ audit hơn, nhưng phải kiểm tra **nguồn/destination thực của kết nối**, TLS verification và policy của proxy.

Không đặt `ipBlock` dựa trên một kết quả `nslookup` tại một thời điểm rồi tuyên bố an toàn dài hạn.

---

## 17. `hostNetwork`, node traffic và các luồng không được core NetworkPolicy bảo đảm

### 17.1. Pod có `hostNetwork: true`

Một Pod dùng:

```yaml
spec:
  hostNetwork: true
```

chia sẻ network namespace của node theo mô hình Kubernetes. Core NetworkPolicy semantics đối với `hostNetwork` Pods **không được hỗ trợ/tiêu chuẩn hóa đồng đều** bởi mọi plugin.

Tùy CNI, một Pod hostNetwork có thể được nhìn nhận như traffic từ node, không được áp policy dựa trên Pod labels như những Pods dùng mạng Pod bình thường.

Vì vậy:

- Không xây một ranh giới bảo mật bắt buộc dựa trên assumption NetworkPolicy core sẽ isolate mọi `hostNetwork` Pod.
- Xem CNI documentation và khả năng host endpoint/host firewall policy riêng.
- Áp node firewall, security groups, Pod Security/RBAC và isolation chính thức khi cần.
- Không bật `hostNetwork: true` chỉ để bypass policy rồi coi đó là workaround hợp lệ.

### 17.2. Traffic giữa node và Pod có những ngoại lệ đặc biệt

Kubernetes NetworkPolicy documentation nêu rõ traffic giữa Pod và node mà Pod đang chạy có những bảo đảm/ngoại lệ không giống Pod-to-Pod thông thường. Việc áp policy lên node-local flows phụ thuộc CNI và host firewall architecture.

Ví dụ cần xét riêng:

- Kubelet probes từ node.
- CNI health/check path.
- NodeLocal DNSCache.
- Node agents chạy `hostNetwork`.
- Metrics/profiling từ node.
- Container runtime và control-plane connections.

**Đừng nhầm “Pod đã default-deny” với “không thể liên lạc node/host qua bất kỳ giao thức nào”.** NetworkPolicy không thay host security controls.

### 17.3. Node network firewall và security groups là những lớp khác

Ngay cả khi NetworkPolicy cho phép Pod A kết nối Pod B:

```text
Pod A egress allow ✓
Pod B ingress allow ✓
Underlying node firewall / VPC route / SG deny ✗
```

Kết nối vẫn thất bại. Ngược lại, firewall node cho phép traffic **không có nghĩa** NetworkPolicy có thể tự động bỏ qua một deny ở policy-aware CNI.

Đây là mô hình **nhiều lớp kiểm soát**, không phải một cơ chế chính sách có ưu tiên tuyệt đối đối với tất cả traffic.

### 17.4. Sidecars và containers trong cùng Pod

Các containers trong cùng một Pod chia sẻ network namespace/IP. Chúng thường trao đổi qua `localhost`.

NetworkPolicy **chọn Pod**, không chọn riêng một container hoặc process trong Pod. Đừng kỳ vọng NetworkPolicy có thể chặn container A trong cùng Pod gọi container B qua loopback. Muốn tách ranh giới truy cập, cân nhắc **tách Pod**, authentication, Unix sockets, process isolation hoặc kiến trúc ứng dụng khác.

### 17.5. Các interface phụ và multicast/nonstandard protocols

Với multi-network Pod, các network attachments ngoài CNI mặc định có thể nằm ngoài phạm vi NetworkPolicy controller đang sử dụng. Broadcast/ARP/multicast, IPv6 Neighbor Discovery, ICMP và các loại packet khác không có rule API tương đương một firewall tổng quát.

Nếu cần kiểm soát chúng, chọn CNI/provider phù hợp, test chính xác traffic path, hoặc dùng host/network firewall chuyên biệt. Không suy rằng `policyTypes: [Ingress,Egress]` chặn tuyệt đối mọi gói tin ở mọi interface.

---

## 18. Khác biệt giữa các CNI và network policy implementations

### 18.1. Ví dụ nhóm công nghệ

Một số giải pháp mạng có hỗ trợ các dạng Kubernetes NetworkPolicy và policy extensions, chẳng hạn **Calico**, **Cilium**, **Antrea** và một số cloud/provider-managed network policy engines. Nhưng:

- Feature set phụ thuộc **sản phẩm, phiên bản, cấu hình và OS**.
- Một CNI chỉ triển khai Pod connectivity (ví dụ một cách cài Flannel không có policy engine bổ sung) có thể không enforce NetworkPolicy.
- Có cluster chạy CNI chaining hoặc plugin chính không phải plugin policy.
- Kubernetes NetworkPolicy v1 không đồng nghĩa extension policies như Calico GlobalNetworkPolicy, CiliumNetworkPolicy hoặc Antrea ClusterNetworkPolicy.
- Cloud managed cluster có thể phải bật/addon hoặc phiên bản node image cụ thể mới có enforcement.

**Không dùng bảng “CNI X luôn hỗ trợ NetworkPolicy” làm bằng chứng an ninh**. Đọc tài liệu implementation **đúng release** và thực hiện negative tests trên cluster thật.

### 18.2. Kube-proxy và eBPF không tự nói lên enforcement

Khi cluster dùng kube-proxy:

```text
Service ClusterIP DNAT / backend load balancing
```

CNI policy controller có thể dùng iptables hoặc eBPF riêng để filter traffic.

Khi cluster dùng eBPF-based Service proxy replacement, NetworkPolicy có thể cũng do eBPF thực thi, nhưng **có eBPF dataplane không tự đảm bảo tất cả NetworkPolicy rules đã được enable**. Cần xác minh chương trình/hook/policy flags và trạng thái agent.

### 18.3. Điều cần hỏi platform team

1. CNI/provider networking đang dùng là gì, version nào?
2. NetworkPolicy enforcement component có được cài/bật không?
3. Support matrix: ingress, egress, selectors, `ipBlock`, named ports, SCTP, `endPort`, dual-stack?
4. Linux/Windows nodes có khác nhau không?
5. `hostNetwork`, host endpoint, node-local DNS và external LB traffic có được policy xử lý không?
6. Chính sách cập nhật lên dataplane mất bao lâu và giám sát bằng gì?
7. Flow logs/deny verdicts nằm ở đâu?
8. Có thêm global/admin/baseline policies từ CRDs hoặc API khác không?
9. Incident khi agent down có behavior **fail-open hay fail-closed** theo từng path/version?
10. Có runbook rollback, cleanup stale rules và testing sau nâng cấp CNI không?

### 18.4. “Fail-open” và “fail-closed” không nên suy đoán

Khi CNI agent ngừng:

- Có thể các rules cũ vẫn tồn tại nhưng rule mới không áp dụng.
- Có thể new Pod sandbox không được tạo.
- Có thể Service traffic vẫn hoạt động một phần.
- Có thể hệ thống xử lý fail-open/fail-closed khác tùy thiết kế và mode.
- NetworkPolicy API objects vẫn có thể được API server lưu bình thường.

Không tự thử kill CNI DaemonSet trên cluster dùng chung để biết behavior. Muốn chứng minh disaster behavior, thực hiện trong lab/chaos environment được phê duyệt theo vendor runbook.

---

## 19. Thời điểm policy có hiệu lực và kết nối đã tồn tại

### 19.1. Reconciliation là bất đồng bộ

Một thay đổi labels hoặc NetworkPolicy đi qua các lớp:

```text
kubectl apply NetworkPolicy
  ↓
API server lưu object
  ↓
Policy controller/agent nhận update qua watch/cache
  ↓
Resolve selected endpoints/peers
  ↓
Dataplane rules được cập nhật trên nodes thích hợp
  ↓
New connections có kết quả theo policy mới
```

Vì thế, `kubectl apply` vừa trả về không đảm bảo mọi node đã nhận rules mới **cùng mili-giây**. Cần cơ chế deployment có quan sát trạng thái/ack của CNI khi yêu cầu an ninh nghiêm ngặt.

### 19.2. Existing TCP sessions có thể không bị cắt ngay

Một TCP connection đã thiết lập trước khi áp deny policy có thể tiếp tục hoạt động trong một số implementation nhờ connection tracking/state. Cách ngắt session cũ **không được chuẩn hóa tuyệt đối** bởi NetworkPolicy API.

Khi test, nên:

- Dùng **kết nối TCP mới** mỗi lần.
- Không reuse keep-alive connection của client lâu sống.
- Có thể dùng một client process mới và endpoint thật.
- Đợi policy propagation theo monitoring của CNI, không dùng một thời gian ngủ cố định làm SLA.
- Không tự flush connection tracking trên node production để “ép kết quả” khi chưa có quyền/quy trình.

### 19.3. Đổi Pod labels cũng là thay policy coverage

Nếu policy chọn:

```yaml
podSelector:
  matchLabels:
    app: payments
```

và Pod mới có `app=payment` vì lỗi typo, Pod không còn được policy đó chọn. Khi app rollout, **một thay đổi metadata labels có thể mở hoặc đóng network access**, dù `NetworkPolicy` object không đổi.

Bảo vệ:

- Label schema trong Helm/Kustomize.
- CI validation/policy tests.
- Admission enforcement của required labels.
- Review selector và endpoint identity sau rollout.
- Không chỉ review thay đổi YAML NetworkPolicy.

---

## 20. Những loại policy ngoài core NetworkPolicy

### 20.1. `NetworkPolicy` chuẩn là additive allow

Kubernetes `networking.k8s.io/v1` NetworkPolicy không hỗ trợ:

- Explicit `Deny` action ở một rule.
- Thứ tự ưu tiên rule giống firewall ACL tổng quát.
- Cho phép chặn theo HTTP method/path.
- Cho phép chặn theo TLS SNI hoặc FQDN trực tiếp.
- Đặt global policy cho toàn cluster trong cùng object.
- Chặn hostNetwork/node traffic một cách đồng nhất giữa mọi CNI.
- Tự động mã hóa traffic hoặc tạo mutual TLS.

### 20.2. AdminNetworkPolicy và BaselineAdminNetworkPolicy

Một số phiên bản/triển khai Kubernetes hỗ trợ **AdminNetworkPolicy** và **BaselineAdminNetworkPolicy** qua API policy mở rộng tương ứng (Network Policy API/Kubernetes ecosystem). Đó **không phải** resource `NetworkPolicy` namespaced tiêu chuẩn và không được coi là mặc định có sẵn.

Chúng có mô hình quản trị/ưu tiên khác, trong những implementations có hỗ trợ. Cần kiểm tra:

```bash
kubectl api-resources | grep -i networkpolicy
```

Nếu cluster báo resource khác ngoài core NetworkPolicy, đọc docs đúng implementation/version để hiểu precedence/deny/pass semantics. **Không tự đoán** rằng một `AdminNetworkPolicy` hoặc CRD vendor là “NetworkPolicy v1 có priority”.

### 20.3. Các CRDs riêng của nhà cung cấp

Có hệ thống bổ sung:

- FQDN-based egress policy.
- L7 HTTP/DNS policy.
- Host endpoint/global network policy.
- Policy tiers và explicit denies.
- Cluster-wide policy với service accounts/workload identities.
- Observability/flow verdict resources.

Đó là những tính năng hữu ích **khi được cài và quản trị**, nhưng không làm thay đổi sự thật rằng cú pháp:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
```

chỉ có semantics chuẩn đã được Kubernetes định nghĩa. Không trộn các field vendor vào core API rồi mong API server chấp nhận.

### 20.4. Egress gateway và service mesh không thay hoàn toàn NetworkPolicy

- **Egress gateway/proxy** kiểm soát đường ra, logging và có thể áp FQDN/domain chính sách phù hợp.
- **Service mesh** có thể cung cấp mTLS, service identity và authorization ở L7.
- **NetworkPolicy** kiểm soát một tập luồng L3/L4 tới/từ Pod theo selectors/IP/ports.

Các cơ chế bổ sung cho nhau. Nếu không có NetworkPolicy, một Pod có thể vẫn gọi trực tiếp IP backend bỏ qua proxy trong những kiến trúc nhất định, trừ khi đã thiết kế khóa đường bypass ở các lớp phù hợp.

---

## 21. Monitoring và bằng chứng policy enforcement

### 21.1. NetworkPolicy chuẩn không có điều kiện `Ready=True` chung

Không được giả định resource `NetworkPolicy` có một `status.conditions` chuẩn cho biết mọi node đã áp rule. Kubernetes NetworkPolicy v1 API **không có status enforcement toàn cluster theo mẫu Pod/Deployment**.

Khi kiểm chứng cần kết hợp:

| Tầng | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Kubernetes API | Object tồn tại và đúng spec? | `get networkpolicy -o yaml` |
| Selectors | Có chọn đúng Pods/namespaces? | `get pods --show-labels`, namespace labels |
| Other policies | Có policy khác allow? | `get networkpolicies` và rules |
| Agent/controller | Policy implementation có Ready? | DaemonSet/Deployment/logs/metrics |
| Dataplane | Có policy rules/verdict được lập trình? | Vendor policy debug/flow logs |
| Traffic negative | Source dự kiến cấm có bị chặn? | New TCP connection, exit status |
| Traffic positive | Source dự kiến mở có được đi? | HTTP response, Service endpoints |
| Reversal | Bỏ policy thì traffic trở lại? | Baseline/after-delete comparison |
| Node/OS coverage | Có cùng kết quả mọi node/path? | Tests theo node pool/zone/IPv4/IPv6 |

### 21.2. Dữ liệu kiểm chứng không chỉ là một HTTP 403

Nếu client nhận HTTP `403 Forbidden`:

```text
TCP connection succeeded
HTTP response returned 403
```

Rất có thể **ứng dụng, proxy hoặc WAF** đã trả 403, chứ NetworkPolicy không nhất thiết chặn packet. Core NetworkPolicy thường là L3/L4 filtering, không phát ra HTTP 403.

Ngược lại, một TCP timeout có thể do firewall/route chứ không riêng NetworkPolicy. Vì vậy, **positive control + policy reversal** đáng tin hơn một status code đơn lẻ.

### 21.3. Metrics/flow logs theo CNI

Khi plugin hỗ trợ, có thể quan sát:

- Policy verdict: **FORWARDED/ALLOWED/DROPPED/DENIED** hoặc các tên tương đương.
- Source/destination Pod/namespace identity.
- Original/translated IPs và destination port.
- CNI endpoint policy revision.
- Number of drops by reason.
- Agent synchronization/health.
- Connections theo ingress/egress direction.
- Source/destination nodes để kiểm tra cross-node.

**Không đưa một lệnh vendor cụ thể như `cilium monitor` hay `calicoctl` vào runbook chung** mà không xác minh plugin/version/quyền trong cluster. Tool/debug format và cần quyền privileged có thể khác.

### 21.4. Log phải không làm lộ bí mật

Flow logs có thể lộ network topology, client identity, external destinations, internal service names và business metadata. Kiểm soát RBAC, retention, sampling và PII theo policy.

Đừng bật packet capture toàn cluster hoặc xuất raw payload HTTPS/headers chứa token để giải quyết một câu hỏi NetworkPolicy đơn giản. Chỉ capture trong môi trường được phép, có phạm vi và thời hạn.

---

## 22. Troubleshooting: policy không chặn dù đã apply

### 22.1. Cây quyết định

```mermaid
flowchart TD
    A["Policy applied nhưng kết nối vẫn thành công?"] --> B{"Policy có chọn Pod đích/nguồn đúng chiều?"}
    B -->|Không| C["Sửa podSelector/namespace/labels, policyTypes"]
    B -->|Có| D{"Policy khác có allow connection?"}
    D -->|Có| E["Đọc union của tất cả allow policies"]
    D -->|Không| F{"Client có dùng new connection và đúng protocol/port?"}
    F -->|Không| G["Test new TCP connection, Service và Pod IP"]
    F -->|Có| H{"CNI supports và enforce trên node/traffic path?"}
    H -->|Không hoặc chưa biết| I["Kiểm plugin/addon/agent feature và vendor docs"]
    H -->|Có| J["Flow logs/dataplane rules, NAT, hostNetwork, propagation"]
```

### 22.2. Triệu chứng → nguyên nhân có thể

| Triệu chứng | Điều cần xem | Hướng xử lý |
| --- | --- | --- |
| `kubectl apply` thành công nhưng mọi client vẫn gọi được | CNI không hỗ trợ/enforce, selector sai hoặc policy khác allow | Kiểm CNI, Pod labels, union policies, negative test |
| `default-deny ingress` nhưng Pod gọi được từ node | Node-local/hostNetwork exception | Xem source path, host firewall/CNI semantics |
| Client được phép lại bị timeout | Egress policy ở nguồn, DNS, Service endpoints, NetworkPolicy ingress sai | Test Pod IP và Service riêng |
| `ingress` allow đúng nhưng curl vẫn fail | Client egress bị isolate | Kiểm NetworkPolicy ở client Pod |
| `denied-client` trả HTTP 403 | App/proxy trả 403, không chắc packet filtering | Flow logs, TCP/connect checks |
| Một cluster node không chặn, node khác chặn | Agent/feature/node OS/path không đồng nhất | Health/version per node, placement tests |
| Default-deny egress làm DNS lỗi | Chưa allow UDP/TCP53 tới resolver đúng | Xem `/etc/resolv.conf`, CoreDNS/NodeLocal |
| `namespaceSelector` mở quá rộng | Selector rỗng hoặc OR/YAML indentation | Xem Namespace labels, cấu trúc peers |
| `ipBlock` không khớp client public | SNAT/LB route thay source IP | Flow logs, source preservation, proxy path |
| Policy chỉ port TCP nhưng test UDP | Protocol mismatch | Chỉnh test đúng protocol/port |
| Test ping thành công dù deny | ICMP không được chuẩn hóa đầy đủ | Test TCP/UDP thực tế |
| Pod IP direct bị chặn, ClusterIP lại hoạt động | Service/NAT policy ordering hoặc proxy | Kiểm data plane, endpoint path, plugin support |
| Existing connection vẫn sống | Conntrack/stateful behavior | Dùng kết nối mới, xem policy propagation |
| Policy mất tác dụng sau rollout Pod | Label mismatch hoặc node class mới | Pod template labels, CNI agent coverage |
| App bị 502 sau default-deny | Ingress controller/monitoring không được allow | Xem source Pod/IP tại backend, Service |
| `NetworkPolicy` object tồn tại nhưng agent Pods CrashLoop | Enforcement controller/dataplane unhealthy | Platform incident, vendor runbook |
| HostNetwork Pod vẫn truy cập được | hostNetwork thường không được chọn/lọc như Pod thường | Host endpoint/firewall policy |
| Traffic có TLS không bị chặn theo HTTP path | NetworkPolicy chuẩn không phải L7 | Gateway/WAF/service mesh L7 policy |
| NetworkPolicy không mở được DNS tới FQDN public | Core API không hỗ trợ FQDN selector | DNS/IP plan/egress proxy/vendor extension |
| Client đợi mãi dù policy đã xóa | App/backend, route hoặc stale policy programming | Kiểm positive control, agents, endpoints |

### 22.3. Lệnh kiểm tra selectors và policy live

```bash
kubectl config current-context

kubectl -n np-enforcement-lab get networkpolicies

kubectl -n np-enforcement-lab get networkpolicy \
  web-ingress-allow-selected -o yaml

kubectl -n np-enforcement-lab get pods -o wide --show-labels

kubectl get namespaces --show-labels

kubectl -n np-enforcement-lab get endpointslices \
  -l kubernetes.io/service-name=np-web -o wide
```

Nếu một policy đã bị xóa trong lab, lệnh `get networkpolicy web-ingress-allow-selected` sẽ trả NotFound — đó không phải lỗi cluster. Dùng tên policy đang tồn tại ở thời điểm điều tra.

### 22.4. Kiểm tra từ cả hai đầu

Nguồn:

```text
client Pod:
  - namespace, labels, Pod IP, node
  - có egress policy nào chọn Pod?
  - DNS resolver và route
  - new TCP connection tới direct Pod IP
```

Đích:

```text
server Pod:
  - namespace, labels, Pod IP, node
  - có ingress policy nào chọn Pod?
  - Service endpoint/readiness/port
  - CNI agent trên node đích có sync policy?
```

Hạ tầng:

```text
- Service proxy / DNAT/SNAT
- CNI policy controller/agent health
- Node firewall/security groups
- Cross-node routes/tunnel/MTU
- HostNetwork/NodePort/LoadBalancer behavior
```

**Cần có cả request/response evidence và packet/policy evidence** nếu việc chặn là yêu cầu compliance.

### 22.5. Khi không có quyền xem CNI logs

RBAC có thể chỉ cho phép team ứng dụng xem namespace. Bạn vẫn có thể:

1. Kiểm tra manifest, selectors và networkpolicies trong phạm vi quyền.
2. Chụp bằng chứng positive/negative từ client lab.
3. Ghi hostname/IP/node/protocol/port và thời điểm.
4. Gửi cho platform team cùng kết quả mong đợi, không gửi tokens/private keys.
5. Đề nghị kiểm flow verdict/agent policy status trên node tương ứng.

Không bypass RBAC bằng cách tạo privileged DaemonSet hoặc truy cập host namespace trái policy.

---

## 23. Các tình huống sản xuất thường gặp

### 23.1. Web API bị default-deny nhưng ingress HTTPS không vào được

Luồng thật:

```text
Browser → public LB → Ingress Controller Pod → Service api → Pod api
```

Trước khi áp default-deny, HTTPS 200; sau đó bên ngoài gặp 502/504.

**Điều tra:**

- TLS handshake ở ingress còn khỏe không?
- Service EndpointSlice có backend Ready không?
- Ingress controller Pod nằm namespace nào và có labels gì?
- Backend có ingress policy nào mở từ controller?
- Controller có kết nối tới backend bằng Pod IP, node IP hay đường khác?
- Có egress restriction tại controller không?

**Hướng xử lý:** Mở đường thực sự cần từ controller tới backend theo label/namespace/port hoặc hạ tầng policy phù hợp, không mở ngẫu nhiên toàn Internet tới backend.

### 23.2. Worker không gọi được database sau default-deny egress

Luồng:

```text
worker Pod → DNS → database address:5432
```

Hai vấn đề độc lập:

1. Worker cần resolve tên DB nếu dùng DNS.
2. Worker cần egress TCP 5432 tới endpoint DB thực sau NAT/proxy.

Cho phép UDP/TCP 53 không tự mở TCP 5432. Cho phép TCP 5432 không tự mở DNS. Ngoài NetworkPolicy còn có security groups, VPC routes, DB auth và TLS.

Nếu DB nằm ngoài cluster và IP thay đổi, cần egress proxy/FQDN-aware policy extension hoặc kiểm soát CIDR inventory do network owner quản lý.

### 23.3. Namespace default-deny tưởng đủ cô lập tenant

Hai tenant vẫn chia sẻ node, node network, ServiceAccounts hoặc common control plane. NetworkPolicy core có thể hạn chế Pod network flows nhưng **không tách**:

- RBAC permissions.
- Host filesystems/hostPath.
- Kernel vulnerabilities.
- Privileged containers.
- Secret/ConfigMap access.
- NodeLocal/hostNetwork traffic được triển khai khác.

Tenant isolation cần Pod Security, admission, RBAC, node isolation, encryption, audit và network policy ở nhiều lớp.

### 23.4. Pod client bị chặn khi Service nằm cùng namespace

Người viết đặt:

```yaml
podSelector:
  matchLabels:
    app: api
policyTypes:
  - Ingress
```

nhưng một egress default-deny khác chọn client. Kết quả client không thể gọi API dù server ingress có allow.

**Nguyên tắc:** Xem policy ở cả **nguồn và đích**, nhất là khi nhiều nhóm sở hữu các namespace khác nhau.

### 23.5. CNI đổi mode, test policy chỉ pass trên Linux pool

Một cluster hỗn hợp Windows/Linux, hoặc có node pool dùng một CNI mode/agent version khác, có thể có phạm vi feature khác nhau.

Không suy từ phép thử trên Linux worker A rằng NetworkPolicy policy đã enforce đồng đều trên Windows worker B. Cần support matrix theo OS/node class và test theo traffic path thực.

### 23.6. Một policy hợp lệ nhưng tạo bypass qua labels

Team dùng:

```yaml
podSelector:
  matchLabels:
    tier: confidential
```

Sau release Pod labels đổi từ `tier=confidential` sang `tier=secret`. Policy không còn chọn Pod; workload có thể trở về trạng thái non-isolated theo chiều tương ứng nếu không có policy khác.

Giải pháp: CI/admission validate labels, default-deny nền trong namespace và test policy behavior sau rollout. **Label governance là một phần của network security.**

---

## 24. Thiết kế rollout NetworkPolicy an toàn cho production

### 24.1. Tạo flow inventory trước khi deny

Trước khi thay đổi:

| Luồng | Nguồn | Đích | Protocol/port | Lý do |
| --- | --- | --- | --- | --- |
| Public HTTPS → edge | Client ngoài | Ingress/Gateway | TCP 443 | Client access |
| Edge → API | Ingress controller | API Pods | TCP 8080 | Backend routing |
| API → DNS | API Pods | CoreDNS/NodeLocal | UDP/TCP 53 | Service discovery |
| API → cache | API Pods | Cache Pods | TCP 6379 | App dependency |
| API → database | API Pods | DB endpoint | TCP 5432 | Persistence |
| API → telemetry | API Pods | Collector | TCP 4317/4318 hoặc port thật | Observability |
| Monitoring → API | Monitor agent | API Pods | TCP metrics port | Scraping |
| API → external SaaS | API Pods | Egress proxy/gateway | TCP theo policy | Third-party integration |

Các cổng trong bảng chỉ là ví dụ; không mở chúng trừ khi app dùng thật. Có thể cần các luồng khác như time sync, license servers, service mesh control plane, storage, certificate issuers, authentication providers.

### 24.2. Quy trình theo giai đoạn

1. **Inventory:** liệt kê Pods, namespaces, labels, Services, endpoints, dependencies và network paths.
2. **Baseline:** test connectivity và thu flow logs/metrics khi mọi thứ bình thường.
3. **Model:** viết policies allow theo **destination Pod và source identities**, tránh selectors quá rộng.
4. **Dry-run:** kiểm schema/admission, đồng thời lưu ý dry-run **không kiểm dataplane**.
5. **Staging:** thử với CNI/version/node pools gần production, cả positive/negative controls.
6. **Đặt allow rules trước:** đảm bảo đường tối thiểu cho DNS, ingress, storage, auth và monitoring khi chuẩn bị default-deny.
7. **Bật default-deny có kiểm soát:** theo namespace/workload wave, không đồng loạt toàn cluster.
8. **Observe:** request errors, timeouts, dropped flows, Pod readiness, policy agent health.
9. **Rollback:** xóa hoặc revert **chính policy vừa triển khai** theo GitOps/change management; không xóa tất cả policies.
10. **Audit:** xác minh không còn đường bypass, cập nhật rule khi app/namespace labels thay đổi.

### 24.3. Rollout policy không có chế độ dry-run chuẩn

Core NetworkPolicy API không có universal `auditOnly: true` hoặc `dryRun` trên dataplane.

Lệnh:

```bash
kubectl apply --dry-run=server -f networkpolicy.yaml
```

chỉ làm **API admission validation**, không giả lập packet filtering. Một số CNI có audit/dry-run capabilities riêng, nhưng phải kiểm tra version và docs của chúng.

Để giảm rủi ro, dùng namespace thử nghiệm, canary rollout, explicit allow rules, flow logs và rollback plan — không giả định server-side dry-run chứng minh policy không làm gián đoạn.

### 24.4. GitOps và tranh ownership

Nếu Helm/Argo CD/Flux hoặc operator quản lý NetworkPolicy, một thao tác:

```bash
kubectl delete networkpolicy ...
```

có thể bị reconciler tạo lại, hoặc gây một khoảng hở bảo mật.

Trong production:

- Sửa source of truth theo PR.
- Xác định component sở hữu policy.
- Tránh hai chart/controllers ghi cùng policy object.
- Ghi điều kiện revert/fail-forward.
- Kiểm tra resource diff sau sync.
- Đặt monitoring cho policy coverage và unauthorized changes.

Không chỉ thay live object rồi mong chính sách ổn định lâu dài.

### 24.5. Policy thay đổi mà app không restart

NetworkPolicy thường được dataplane cập nhật sau khi API object thay đổi, không nhất thiết tạo Deployment revision hay restart Pod backend. Đây là lợi ích và cũng là rủi ro:

- Một policy sai có thể **ngắt kết nối tới hàng loạt Pods đang chạy**.
- Rollback cần policy update và dataplane reconciliation, không phải lúc nào restart app cũng có ích.
- Existing connections có thể có semantics riêng.
- Phải quan sát lỗi ngay sau policy rollout dù Pod vẫn `Running/Ready`.

---

## 25. Bảo mật, RBAC và phân chia trách nhiệm

### 25.1. Quyền tạo NetworkPolicy là quyền tác động traffic

Người có quyền `create/update/delete networkpolicies` trong một namespace có thể mở/đóng một số network paths của các Pods trong namespace đó.

Nếu một team được phép:

- Xóa default-deny ingress.
- Tạo một broad allow policy.
- Gắn nhãn namespace hoặc Pods sao cho selector match rộng.

thì chiến lược segmentation có thể bị yếu đi. Cần review RBAC/admission và governance.

### 25.2. NetworkPolicy không thay RBAC

RBAC kiểm soát Kubernetes API access. NetworkPolicy kiểm soát traffic mà network dataplane nhận diện. Hai lớp độc lập:

```text
Một Pod có thể gọi được kube-apiserver về mặt network,
nhưng không có quyền đọc Secret theo RBAC.

Một Pod có thể có ServiceAccount quyền đọc Secret,
nhưng NetworkPolicy egress ngăn nó kết nối API endpoint
trên một đường cụ thể.
```

Không trao quyền đọc Secrets cho workload chỉ vì policy đang default-deny. Không giả định policy chặn được mọi API/control-plane host path.

### 25.3. NetworkPolicy không mã hóa traffic

Core NetworkPolicy là **traffic allow/segmentation**; nó không tự triển khai TLS/mTLS, không cấp certificate và không che nội dung HTTP qua mạng.

Nếu compliance cần encryption in transit, phải dùng TLS/mTLS ở ứng dụng/Gateway/mesh, cùng key rotation và trust management phù hợp.

### 25.4. Segmentation không phải authentication

Một allow rule:

```yaml
from:
  - podSelector:
      matchLabels:
        role: frontend
```

dựa vào labels và endpoint identity mà CNI hiểu. Nó **không** chứng minh frontend đã đăng nhập hợp lệ hoặc request có JWT đúng. Application auth/authorization vẫn phải được kiểm tra ở tầng nghiệp vụ.

Labels dùng cho security phải có ownership và admission controls; nếu một tenant có thể tùy ý tạo Pod gắn `role=frontend` trong namespace cho phép, rule có thể không đạt mục tiêu phân quyền mà đội security kỳ vọng.

### 25.5. Mẫu phân công

| Công việc | Application team | Platform/CNI team | Security/network team |
| --- | --- | --- | --- |
| Khai báo dependency traffic | **Chủ sở hữu** | Tư vấn | Review |
| Chọn/select Pod labels | **Chủ sở hữu** | Admission conventions | Policy governance |
| Bật CNI NetworkPolicy enforcement | Phối hợp | **Chủ sở hữu chính** | Security requirements |
| CNI version/agent health | Theo dõi ảnh hưởng app | **Chủ sở hữu chính** | Review incident |
| Viết allow policy namespace | App và platform theo RACI | Hỗ trợ | Approve sensitive flows |
| Default deny namespace | Chạy test app | Hỗ trợ release | Governance |
| External egress NAT/routing | Nêu destinations | CNI routing | **Firewall/egress owner** |
| Flow logging và audit | Đối chiếu request | **Policy verdict tools** | Retention/compliance |
| Incident policy bypass | Cung cấp reproduction | Triage dataplane | **Security incident response** |

Bảng là ví dụ mô hình RACI, không đại diện một cơ cấu tổ chức cụ thể. Điều quan trọng là có **chủ sở hữu cấp CNI enforcement** và **chủ sở hữu policy intent** tách bạch.

---

## 26. Những ngộ nhận thường gặp

**“Kubernetes hỗ trợ `kind: NetworkPolicy` nghĩa là cluster chắc chắn chặn traffic.”**  
Sai. API acceptance không bảo đảm CNI/network dataplane thực thi.

**“Cài bất kỳ CNI nào là có đủ NetworkPolicy.”**  
Sai. Plugin có thể chỉ cấp IP/routes hoặc enforcement addon chưa bật.

**“`kubectl get networkpolicy` có object là bằng chứng tường lửa hoạt động.”**  
Sai. Cần positive/negative tests và CNI dataplane evidence.

**“Không có policy thì traffic bị cấm mặc định.”**  
Sai theo core NetworkPolicy semantics: Pod thường non-isolated cho chiều chưa bị policy chọn, dù các lớp hạ tầng khác có thể chặn.

**“Một default-deny policy thắng mọi allow policy.”**  
Sai. Core NetworkPolicies hợp nhất các **allow rules**; không có explicit deny priority.

**“Chỉ cần mở ingress ở server thì client luôn gọi được.”**  
Sai nếu egress client bị isolate.

**“`namespaceSelector` và `podSelector` ở hai entries `from` nghĩa là AND.”**  
Sai. Hai entries là OR; đặt cả hai selectors trong **cùng một entry** mới là AND.

**“`podSelector: {}` nghĩa là không chọn Pod nào.”**  
Sai. Selector rỗng chọn mọi Pod trong phạm vi tương ứng.

**“Policy có thể chọn một Service bằng `metadata.labels` của Service.”**  
Sai. `spec.podSelector` chọn Pods, không chọn Service object.

**“`ipBlock` luôn thấy IP client gốc sau LoadBalancer.”**  
Sai. NAT và implementation có thể thay đổi địa chỉ source/destination được đánh giá.

**“Core NetworkPolicy có FQDN, HTTP path và TLS SNI filtering.”**  
Sai. Chúng cần product-specific extensions hoặc policy ở L7/proxy.

**“Pod bị cấm TCP chắc chắn không ping được.”**  
Sai. ICMP/ARP không được đảm bảo như TCP/UDP rules tiêu chuẩn.

**“Node/hostNetwork traffic luôn bị default-deny.”**  
Sai. Core NetworkPolicy không phải host firewall policy đồng nhất.

**“Default-deny toàn namespace đảm bảo zero trust và multi-tenant isolation.”**  
Sai. Cần RBAC, Pod Security, node/firewall, auth/TLS, labels governance và audit.

**“HTTP 403 nghĩa là NetworkPolicy đã block.”**  
Sai. HTTP 403 nghĩa là có HTTP server/proxy trả response; CNI filtering thường không sinh HTTP 403.

**“Kết nối đang mở phải đứt ngay sau apply.”**  
Không được chuẩn hóa cho mọi CNI; cần test kết nối mới và xét conntrack.

**“Server-side dry-run mô phỏng traffic block.”**  
Sai. Nó chỉ kiểm API/admission, không thực thi dataplane simulation chuẩn.

**“Thay NetworkPolicy thì phải restart Deployment.”**  
Thường không; controller/dataplane reconcile rules riêng, nhưng có propagation delay.

**“NetworkPolicy có thể cứu một Pod không có Pod IP vì CNI IPAM lỗi.”**  
Không. Phải khắc phục Pod sandbox/IP allocation trước; NetworkPolicy không cấp IP.

**“Bật policy là tự mã hóa traffic.”**  
Sai. NetworkPolicy là segmentation, không phải TLS/mTLS.

---

## 27. Câu hỏi tự đánh giá và đáp án

**1.** Vì sao API server chấp nhận NetworkPolicy mà connection vẫn có thể thành công?

**Đáp án:** API chỉ lưu cấu hình. CNI/network dataplane có thể không hỗ trợ/enforce hoặc selectors không chọn Pod/luồng, có policy allow khác hay traffic bypass path.

**2.** Thành phần nào thường thực thi NetworkPolicy?

**Đáp án:** Plugin/agent/dataplane có hỗ trợ policy, thường gắn với CNI hoặc provider networking. Scheduler và kube-proxy riêng không được coi là policy firewall mặc định.

**3.** CNI có thể cấp Pod IP nhưng không enforce NetworkPolicy không?

**Đáp án:** Có. Pod networking/routing và policy enforcement là những khả năng độc lập.

**4.** Chưa có NetworkPolicy chọn Pod cho ingress thì Pod ở trạng thái nào theo core API?

**Đáp án:** Non-isolated ingress, tức NetworkPolicy chưa đặt hạn chế incoming theo chiều đó; các lớp khác vẫn có thể chặn.

**5.** `podSelector: {}` trong `spec` chọn ai?

**Đáp án:** Mọi Pod của namespace chứa NetworkPolicy.

**6.** `policyTypes: [Ingress]` có chặn egress không?

**Đáp án:** Không tự động. Egress isolation phải được chọn bởi policy có Egress.

**7.** Một default-deny có vô hiệu hóa allow policy khác không?

**Đáp án:** Không. Core policies additive; allow rules là union.

**8.** Một Pod A bị egress deny, Pod B được ingress allow từ A. Kết nối A → B có được phép không?

**Đáp án:** Không, vì egress A cũng phải được cho phép.

**9.** `namespaceSelector` và `podSelector` đặt trong cùng peer có nghĩa gì?

**Đáp án:** AND: Pod phải ở namespace khớp và có labels khớp.

**10.** Hai peers riêng trong một `from` list có nghĩa gì?

**Đáp án:** OR: match một trong các peer là đủ.

**11.** Vì sao direct Pod IP test hữu ích khi default-deny egress?

**Đáp án:** Loại trừ DNS failure, giúp quan sát trực tiếp TCP path và policy match.

**12.** Nếu CoreDNS thuộc NodeLocal DNSCache, rule allow CoreDNS Pod labels truyền thống có chắc đủ không?

**Đáp án:** Không. Resolver path/hostNetwork/source có thể khác, phải xem CNI/provider và `/etc/resolv.conf`.

**13.** `ipBlock.except` có phải explicit deny thắng policy khác không?

**Đáp án:** Không. Nó chỉ loại một subnet khỏi tập allow của rule `ipBlock` đó.

**14.** Vì sao `ping` không phải kiểm tra duy nhất?

**Đáp án:** ICMP/ARP và traffic host có semantics không được chuẩn hóa đầy đủ như TCP/UDP rules.

**15.** Một TCP connection cũ còn sống sau khi policy deny được apply có chứng minh policy hỏng không?

**Đáp án:** Chưa. Stateful connection tracking và propagation có thể giữ session cũ; test connection mới.

**16.** Tại sao CNI agent Ready vẫn chưa đủ để nói mọi rule đang hoạt động?

**Đáp án:** Cần xem policy sync, selectors, dataplane verdicts, node/traffic path support và kiểm thử thực.

**17.** NetworkPolicy có chặn HTTP path `/admin` không?

**Đáp án:** Không theo core API. Dùng Gateway/Ingress/WAF/service mesh/vendor L7 extension.

**18.** NetworkPolicy có tự đảm bảo hostNetwork Pod bị cô lập không?

**Đáp án:** Không; cần đánh giá host endpoint/host firewall controls và support của CNI.

**19.** Vì sao egress tới Service ClusterIP có thể khác egress tới Pod IP?

**Đáp án:** Service DNAT/proxy dataplane và thứ tự policy evaluation có thể khác giữa implementations.

**20.** Thêm `policyTypes: [Ingress,Egress]` và hai rules rỗng có tác động gì?

**Đáp án:** Isolate cả ingress và egress đối với các Pod được selector chọn, nhưng vẫn phải xét additive allow policies khác và ngoại lệ/path đặc thù.

**21.** Nếu một namespace dùng core NetworkPolicy v1 và vendor GlobalNetworkPolicy, có thể giả định chỉ core policy quyết định không?

**Đáp án:** Không. Cần hiểu precedence/deny của extension và implementation.

**22.** Nếu HTTPS request trả 403, có chắc NetworkPolicy đã block không?

**Đáp án:** Không; HTTP 403 là phản hồi từ app/proxy/WAF ở L7.

**23.** Vì sao trước khi bật default-deny cần flow inventory?

**Đáp án:** Để mở đúng DNS, ingress, dependencies, monitoring và auth flows; tránh làm gián đoạn workload.

**24.** `kubectl apply --dry-run=server` có chứng minh policy blocking không?

**Đáp án:** Không. Nó kiểm API/admission, không phải mô phỏng dataplane traffic.

**25.** Đâu là phép thử tốt nhất để chứng minh một luồng bị NetworkPolicy điều khiển?

**Đáp án:** Baseline kết nối thành công, apply policy và negative source bị chặn trong khi positive source vẫn thành công, rồi bỏ policy để negative source kết nối lại; bổ sung CNI flow verdict nếu có.

**26.** Nếu policy chọn Pod theo label và app rollout đổi label, điều gì có thể xảy ra?

**Đáp án:** Pod mới không còn được policy chọn, có thể mất hạn chế theo chiều tương ứng; cần label governance và regression tests.

**27.** Làm sao đánh giá policy có hiệu lực trên nhiều node pool?

**Đáp án:** Test theo từng node/OS/provider path, kiểm agent version/health và actual traffic, không chỉ test một node.

**28.** Cần công cụ gì để bảo vệ API token nếu NetworkPolicy đã cho phép kết nối?

**Đáp án:** App auth/authz, TLS/mTLS, Secret management, RBAC và policy ở tầng phù hợp.

---

## 28. Checklist vận hành NetworkPolicy

### 28.1. Preflight trước khi áp chính sách

| Mục | Câu hỏi xác minh |
| --- | --- |
| Context | Đúng cluster/namespace và quyền sở hữu workload? |
| CNI | Dataplane **thực sự hỗ trợ** NetworkPolicy ingress/egress? |
| Node scope | Đã kiểm hỗ trợ trên Linux/Windows và node pools? |
| Agent health | Policy controller/agent trên node liên quan khỏe? |
| Pod selection | Selector đúng Pod labels và namespace? |
| Peer selection | `podSelector`, `namespaceSelector` và indentation AND/OR đúng? |
| Other policies | Có policy khác additive allow hoặc vendor global deny không? |
| Direction | Cần ingress tại đích, egress tại nguồn, hay cả hai? |
| DNS | Resolver path/UDP-TCP53/NodeLocal được xác định? |
| Service | Test ClusterIP và Pod IP path, hiểu NAT? |
| External path | NodePort/LB/egress proxy/SNAT được thiết kế rõ? |
| Traffic types | TCP/UDP, SCTP/endPort/IPv6 feature support đã kiểm? |
| Security | Không coi NP thay RBAC/mTLS/host firewall |
| Monitoring | Có positive/negative tests, flow logs và alert? |
| Rollback | Có source of truth, người phê duyệt, tiêu chí phục hồi? |

### 28.2. Sau khi áp

```text
1. Đọc lại NetworkPolicy object và selectors
2. Xác minh Pod thực đang nằm đúng namespace/labels
3. Xác minh CNI agent đã reconcile trên node/OS được test
4. Test source được phép → destination port thành công
5. Test source bị cấm → kết nối TCP mới bị chặn
6. Test source được phép theo direct Pod IP và Service path nếu cần
7. Test DNS và những dependencies bị ảnh hưởng
8. Kiểm workload readiness, error rate, request latency và timeout
9. Theo dõi CNI flow logs, drops, agent health
10. Ghi kết quả, xác nhận không có allow policy vượt ngoài dự tính
```

### 28.3. Dọn dẹp lab chính

Chỉ xóa các tài nguyên của `np-enforcement-lab` nếu bạn chắc chắn namespace thuộc bài học.

Xác nhận:

```bash
kubectl config current-context

kubectl -n np-enforcement-lab get deployments,services,pods,networkpolicies

kubectl -n np-enforcement-lab get persistentvolumeclaims
```

Xóa các policies lab đã biết:

```bash
kubectl -n np-enforcement-lab delete networkpolicy \
  web-ingress-allow-selected \
  deny-allowed-client-egress \
  allow-client-to-web-egress \
  default-deny-ingress \
  default-deny-all \
  web-allow-peer-namespace \
  --ignore-not-found
```

Xóa các workload lab:

```bash
kubectl -n np-enforcement-lab delete deployment \
  np-web allowed-client denied-client \
  --ignore-not-found

kubectl -n np-enforcement-lab delete service np-web \
  --ignore-not-found
```

Nếu namespace **hoàn toàn do bạn tạo và không chứa tài nguyên khác**:

```bash
kubectl delete namespace np-enforcement-lab
```

Namespace `np-peer-lab` của bài cross-namespace phải được dọn theo điều kiện sở hữu ở phần 15. Không xóa Namespace shared/production; `kubectl get all` không hiển thị mọi loại tài nguyên namespaced.

### 28.4. Kết luận

**Điều kiện CNI phải thực thi NetworkPolicy** không nằm ở việc API server có nhận một object `kind: NetworkPolicy` hay không. Nó nằm ở việc **dataplane/plugin hoặc agent có hỗ trợ policy v1, đang hoạt động, đã đồng bộ selectors và lập trình filtering cho đúng Pod, port, chiều và traffic path**. NetworkPolicy v1 đặt nguyên tắc **default allow cho Pod chưa bị isolate**, sau đó **additive allow** theo từng chiều khi policy chọn Pod. Luồng Pod A → Pod B cần cả egress A và ingress B được phép nếu hai phía đã isolate.

Các ngoại lệ và khác biệt như hostNetwork/node traffic, NAT qua Service/LoadBalancer, DNS NodeLocal, SCTP, IPv6 và policy extensions phải được xác minh theo implementation. **Bằng chứng quan trọng nhất** là phép thử có đối chứng: kết nối thành công trước khi áp policy, source bị cấm thất bại trong khi source được phép vẫn thành công, rồi kết nối khôi phục khi bỏ policy. Khi triển khai thật, kết hợp các phép thử đó với flow inventory, CNI monitoring, RBAC, DNS/Service knowledge và rollout có rollback để có segmentation **đúng, đo được và vận hành an toàn**.

### Tài liệu tham khảo

- [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — API semantics, selectors, isolation, additive allow, restrictions và CNI prerequisite.
- [Declare Network Policy](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/) — Cấu hình một NetworkPolicy thực tế.
- [Install a Network Policy Provider](https://kubernetes.io/docs/tasks/administer-cluster/network-policy-provider/) — Sự cần thiết của network policy provider.
- [Kubernetes Network Plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/) — CNI và các mô hình plugin.
- [Kubernetes Services](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, NodePort, LoadBalancer và backend routing.
- [Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/) — Service dataplane và NAT.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — CoreDNS, Service DNS và Pod resolvers.
- [Kubernetes Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) — Phạm vi namespace và labels.
- [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Quyền quản lý policy và resource.
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Pod hardening/hostNetwork/privileged controls.
- [NetworkPolicy API Reference](https://kubernetes.io/docs/reference/kubernetes-api/policy-resources/network-policy-v1/) — Schema NetworkPolicy v1.
- [Network Policy API Project](https://network-policy-api.sigs.k8s.io/) — Admin/Baseline policies khi được triển khai và hỗ trợ.
- [Cilium Documentation](https://docs.cilium.io/) — Tham khảo một implementation dataplane/eBPF và chính sách mở rộng.
- [Calico Documentation](https://docs.tigera.io/calico/latest/network-policy/) — Tham khảo một implementation policy engine và traffic controls.
- [Antrea Documentation](https://antrea.io/docs/) — Tham khảo một implementation NetworkPolicy dựa trên OVS/agent.

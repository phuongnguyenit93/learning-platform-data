# Phân biệt chính sách ingress với egress và cách Pod trở thành đối tượng bị cách ly

## Mục tiêu bài học

Một ứng dụng Kubernetes có thể chỉ nên nhận request từ frontend, được phép gọi một backend database cụ thể và truy vấn DNS của cluster, nhưng không nên tự do nói chuyện với mọi Pod hay mọi địa chỉ Internet. **NetworkPolicy** là API cho phép mô tả phần lưu lượng mạng **được cho phép** tới hoặc đi từ các Pod theo những điều kiện đã khai báo. Tuy nhiên, để biết một policy có thực sự bảo vệ workload, ta phải trả lời được: *Pod nào được policy chọn, policy áp dụng cho chiều ingress hay egress, lưu lượng nào được cho phép bởi tập hợp policy, và CNI có đang thực thi hay không?*

Trọng tâm là ba phân biệt:

- **Ingress:** lưu lượng **đi vào Pod đích**; chính sách ingress có thể ràng buộc nguồn gửi và cổng đích của Pod.
- **Egress:** lưu lượng **đi ra từ Pod nguồn**; chính sách egress có thể ràng buộc đích đến và cổng đích của kết nối.
- **Isolation:** một Pod ban đầu thường *không bị cách ly* theo một chiều. Khi **ít nhất một NetworkPolicy chọn Pod đó và áp dụng chiều tương ứng**, Pod trở thành *bị cách ly* theo chiều đó: chỉ những traffic phù hợp với **ít nhất một rule cho phép** trong các policy áp dụng, cộng những ngoại lệ của hệ thống mạng, mới có thể đi qua.

**Không có thứ tự “deny thắng allow” trong NetworkPolicy chuẩn.** Policy cơ bản là tập hợp các quy tắc *allow* cộng gộp; để ngăn mọi ingress/egress, trước hết phải chọn Pod theo chiều tương ứng mà **không cung cấp rule allow** cho chiều đó.

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa inbound và outbound khi quan sát **cùng một kết nối**.
2. Dự đoán khi nào Pod bị ingress-isolated, egress-isolated, cả hai hoặc không bị cách ly.
3. Đọc chính xác `podSelector` ở cấp policy, `policyTypes`, `ingress`, `egress`, `from`, `to` và `ports`.
4. Giải thích quy tắc **allow cộng gộp** của nhiều NetworkPolicy, **OR giữa rule/peer**, và **AND giữa các điều kiện trong cùng peer**.
5. Phân biệt selector của Pod đích với selector của peer, cùng khác biệt giữa `podSelector` và `namespaceSelector`.
6. Viết default deny ingress, default deny egress, allow theo namespace, allow theo ứng dụng, allow DNS và allow tới CIDR ngoài cluster.
7. Hiểu giới hạn của `ipBlock`, việc Service VIP có thể bị NAT, NodeLocal DNSCache, hostNetwork/Node traffic và CNI-specific enforcement.
8. Tổ chức lab minh bạch: mặc định kind có thể **không có NetworkPolicy enforcement**; chỉ xem kết quả chặn traffic là hợp lệ khi cluster dùng CNI hỗ trợ.
9. Chẩn đoán được Service DNS lỗi, timeout do policy, sai selector, readiness, port, kube-proxy/dataplane và quyền RBAC.
10. Xây runbook triển khai NetworkPolicy theo từng bước, dùng bằng chứng để tránh khóa ứng dụng khỏi DNS, database hoặc observability.

**Phạm vi module:** Bài thuộc chương *NetworkPolicy* của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**: nắm cơ chế Kubernetes từ Pod, Deployment, Service đến networking, storage, scheduling, RBAC và autoscaling, rồi vận hành theo nguyên tắc **trạng thái mong muốn và an toàn**. Chúng ta chỉ sửa các resource mẫu trong namespace lab riêng, **không thử default deny trong production** khi chưa có inventory và kế hoạch khôi phục.

## 1. Tình huống: frontend → API → database

Xét kiến trúc:

```text
Namespace: shop

  frontend Pod ----HTTP 8080----> orders-api Pod ----TCP 5432----> database Pod
       |                                 |
       |                                 +---- DNS query ---> CoreDNS
       |
       +---- DNS query ---> CoreDNS

  debug/unknown Pod ---X---> orders-api Pod
```

Mong muốn:

1. `orders-api` chỉ nhận HTTP từ các Pod `frontend` tin cậy.
2. `orders-api` chỉ gọi được `database` trên port 5432 và DNS cần thiết.
3. Một Pod `debug` cùng namespace không tự được gọi API.
4. Database chỉ nhận kết nối từ `orders-api`, không nhận từ frontend.

Vấn đề: NetworkPolicy không diễn đạt quan hệ "ứng dụng tên frontend gọi HTTP GET path /orders"; nó nhìn **nhãn/namespace/IP, protocol và port**, không mặc định giải mã HTTP, kiểm tra JWT hoặc xác thực user.

**Phân biệt hai phía của một kết nối:**

```mermaid
flowchart LR
    F["frontend Pod<br/>nguồn"] -->|"Egress: TCP đích 8080"| N["Mạng Pod / Service dataplane"]
    N -->|"Ingress: TCP vào 8080"| A["orders-api Pod<br/>đích"]
```

Cùng một packet đi từ frontend tới API là:

- **Egress** nếu ta xét policy chọn **frontend**.
- **Ingress** nếu ta xét policy chọn **orders-api**.

Nếu cả hai Pod đều được policy cách ly tương ứng, **cả egress của nguồn và ingress của đích phải cho phép** kết nối. Chỉ cho phép ở một phía chưa đủ.

### 1.1. Ví dụ với cả hai chính sách

| Egress từ frontend | Ingress tới orders-api | Kết quả lưu lượng mới |
|---|---|---|
| Cho phép | Cho phép | Có thể đi qua nếu CNI/routing/app cũng hoạt động |
| Cho phép | Chặn | Không được NetworkPolicy cho phép |
| Chặn | Cho phép | Không được NetworkPolicy cho phép |
| Chặn | Chặn | Không được NetworkPolicy cho phép |

Bảng áp dụng cho **traffic thuộc phạm vi NetworkPolicy có enforcement**. Trong thực tế một ứng dụng vẫn có thể timeout vì DNS, CNI, target port, readiness, Node firewall hoặc dependency, ngay cả khi NetworkPolicy cho phép.

### 1.2. Tại sao nhiều nhóm cấu hình sai?

Một nhóm viết policy:

```yaml
kind: NetworkPolicy
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
```

Rồi họ kết luận "frontend chỉ được gọi orders-api". **Không đúng**: policy này **chọn orders-api làm Pod đích và giới hạn ingress của nó**. Nó **không giới hạn egress của frontend tới những nơi khác**. Muốn giới hạn frontend outbound, phải có **egress policy chọn frontend**, và đồng thời bảo đảm ingress của các Pod đích theo đúng nhu cầu.

## 2. Điều kiện tiên quyết: CNI phải thực thi NetworkPolicy

Kubernetes cung cấp API `networking.k8s.io/v1` để lưu NetworkPolicy, nhưng API server **không tự lọc packet**. Lớp mạng/CNI hoặc NetworkPolicy engine được triển khai trong cluster phải thực sự nhận và thực thi những policy đó.

```mermaid
flowchart TB
    U["GitOps / kubectl apply"] --> API["Kubernetes API<br/>NetworkPolicy"]
    API --> ENG["CNI / NetworkPolicy controller<br/>watch và đối soát"]
    ENG --> DP["Dataplane trên Node<br/>eBPF / netfilter / rules / agent"]
    S["Pod nguồn"] -->|"Packet"| DP
    DP -->|"Allow hoặc drop theo policy"| D["Pod đích"]
```

**Không có enforcement engine:** API server vẫn có thể nhận manifest, `kubectl get networkpolicy` vẫn có kết quả, nhưng traffic **không bị chặn** theo kỳ vọng. Một namespace có tên "restricted" hoặc manifest default deny không trở thành mạng cách ly chỉ nhờ nhãn/CRD.

### 2.1. CNI và plugin phù hợp

Những giải pháp mạng như Calico, Cilium, Antrea hoặc plugin khác có thể hỗ trợ NetworkPolicy, nhưng phải kiểm tra **phiên bản, mode và cấu hình thật**. Một số CNI chỉ cung cấp kết nối Pod-to-Pod; không phải mọi cấu hình CNI đều thực thi Kubernetes NetworkPolicy.

Trong nhiều môi trường **kind mặc định**, lớp mạng mặc định không thực thi NetworkPolicy theo cách bài học cần. Vì vậy:

- Áp dụng policy trên kind mặc định có thể **hợp lệ về API** nhưng **không tạo sự cách ly**.
- Để thực sự thử packet bị chặn, cần một cluster lab **đã được chuẩn bị với CNI NetworkPolicy-capable và enforcement bật**.
- Không cài chồng CNI thứ hai vào cluster chung hoặc tắt CNI hiện tại chỉ để thử.
- Thực hành ở phần sau chia hai chế độ: **quan sát object** trên kind thường và **kiểm tra enforcement** trên cluster lab hỗ trợ policy.

### 2.2. Cách xác minh enforcement

Một cách kiểm chứng **thực nghiệm an toàn trong namespace lab**:

1. Dùng hai Pod lab, một nguồn và một đích; xác minh gọi TCP thành công khi chưa có policy.
2. Áp dụng ingress default deny **chọn Pod đích**.
3. Gọi lại cùng IP/port; trên cluster có enforcement chuẩn, kết nối mới phải bị từ chối theo policy (thường biểu hiện timeout).
4. Áp dụng allow từ Pod nguồn; gọi lại phải thành công.
5. Đọc health/metrics của CNI nếu cần, không suy đoán chỉ từ việc policy tồn tại.

Vì NetworkPolicy thường biểu hiện bằng **drop im lặng**, không mặc định có HTTP 403 hoặc ICMP reject. Timeouts có thể do nhiều nguyên nhân; điều quan trọng là **so sánh trước/sau trong môi trường kiểm soát** và đối chiếu selector/policy.

### 2.3. Kubernetes NetworkPolicy và chính sách nâng cao

Kubernetes NetworkPolicy cơ bản không có các action `Deny` ưu tiên, thứ tự rule, CIDR DNS FQDN hay L7 HTTP path matching mặc định. Một số CNI có CRD/chính sách riêng hỗ trợ những tính năng đó, nhưng **không được suy ra semantics của chúng cho `networking.k8s.io/v1`**.

Khi cần bảo vệ:

- Dùng NetworkPolicy tiêu chuẩn cho phạm vi L3/L4 theo nhu cầu.
- Dùng RBAC, admission, Pod Security và giới hạn quyền thay nhãn Pod/Namespace.
- Với lưu lượng HTTP, kết hợp authn/authz, mTLS, Gateway/Ingress, service mesh hoặc app policy phù hợp.
- Kiểm soát Node/host network, cloud firewall và lưu lượng ngoài phạm vi NetworkPolicy.

**NetworkPolicy không thay thế xác thực ứng dụng.**

## 3. Pod bị cách ly theo ingress hay egress khi nào?

Mặc định, một Pod thường **không bị cách ly** theo cả ingress lẫn egress. Nghĩa là nếu không có NetworkPolicy nào chọn Pod cho chiều tương ứng, NetworkPolicy **không giới hạn** traffic chiều đó. Lưu ý cấu hình khác như CNI/firewall/service routing vẫn có thể chặn.

### 3.1. Bốn trạng thái cơ bản

| Ingress | Egress | Ý nghĩa ở tầng NetworkPolicy |
|---|---|---|
| Không bị cách ly | Không bị cách ly | Không có policy nào chọn Pod cho cả hai chiều |
| Bị cách ly | Không bị cách ly | Inbound chịu allow rules, outbound không bị giới hạn bởi policy cho Pod đó |
| Không bị cách ly | Bị cách ly | Outbound chịu allow rules, inbound không bị giới hạn bởi policy cho Pod đó |
| Bị cách ly | Bị cách ly | Cả inbound và outbound cần được policy cho phép |

**Bị cách ly không đồng nghĩa "mọi traffic bị chặn".** Nếu một policy chọn Pod cho ingress và có rule cho phép tất cả ingress, Pod vẫn là ingress-isolated về mặt phân loại policy nhưng traffic được phép rộng. Isolation mô tả việc traffic phải qua **allow set**, không phải số lượng kết nối thật bị chặn.

### 3.2. Quy tắc chọn Pod theo policyTypes

Một Pod trở thành **ingress-isolated** khi ít nhất một NetworkPolicy trong **namespace của Pod**:

- Có `spec.podSelector` khớp Pod; và
- Áp dụng chiều `Ingress` (nêu rõ trong `policyTypes` hoặc mặc định theo API).

Tương tự, **egress-isolated** khi có policy chọn Pod và áp dụng chiều `Egress`.

Một policy ở namespace A với `podSelector` không thể **trực tiếp chọn Pod ở namespace B làm đối tượng bị cách ly**. Nó chỉ chọn Pod cùng namespace với chính NetworkPolicy. Những selector namespace ở **peer rule** chỉ mô tả đối tác được phép giao tiếp, không thay đổi namespace của đối tượng bị policy chọn.

### 3.3. Policy chọn Pod không phải bằng Service selector

Ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-deny-ingress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress: []
```

Đây là policy **chọn các Pod có label `app=orders-api` trong namespace `shop`**, không phải chọn Service tên `orders-api`.

Nếu Deployment thay template label thành `app=orders-v2` mà policy vẫn dùng `orders-api`, các Pod mới có thể **không được policy chọn**, gây lỗ hổng segmentation. Vì thế label contract phải được quản lý cùng Deployment/GitOps.

### 3.4. Không có NetworkPolicy: có phải Zero Trust?

**Không.** Nếu muốn mặc định hạn chế mạng nội bộ, cần:

1. Kiểm tra CNI thực sự enforce.
2. Áp dụng default deny đúng scope.
3. Bổ sung các allow rule cần thiết.
4. Xác minh ứng dụng và DNS/observability hoạt động.
5. Quản lý quyền tạo/sửa policy/nhãn để Pod không tự thoát phân đoạn.

Mạng cluster có thể có ACL hoặc firewall khác, nhưng không nên suy ra segmentation từ việc Pods ở các namespace khác nhau. **Namespace là phạm vi quản lý API**, không tự trở thành ranh giới network deny mặc định.

## 4. Cấu trúc NetworkPolicy chuẩn

Manifest:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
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
```

**Đọc từng tầng:**

| Trường | Ý nghĩa |
|---|---|
| `apiVersion: networking.k8s.io/v1` | API NetworkPolicy chuẩn |
| `metadata.namespace` | Namespace chứa policy và các Pod mà `spec.podSelector` có thể chọn |
| `spec.podSelector` | **Pod bị policy quản lý**; không phải source peer nếu đứng ở cấp `spec` |
| `spec.policyTypes` | Chiều cách ly/chiều rule được khai báo: Ingress, Egress |
| `spec.ingress[]` | Các quy tắc cho phép **traffic vào** những Pod đã chọn |
| `spec.ingress[].from[]` | Các nguồn được cho phép cho rule ingress tương ứng |
| `spec.ingress[].ports[]` | Giao thức/cổng đích được phép ở phía Pod nhận |
| `spec.egress[]` | Các quy tắc cho phép **traffic đi ra** từ Pod đã chọn |
| `spec.egress[].to[]` | Những đích được phép cho rule egress tương ứng |
| `spec.egress[].ports[]` | Giao thức/cổng đích được phép khi đi ra |

**Cột mốc:** ở cùng một policy, `podSelector` của `spec` là phạm vi áp dụng; `podSelector` trong `ingress[].from` hoặc `egress[].to` là peer. Hai chỗ viết giống tên field nhưng ý nghĩa khác.

### 4.1. policyTypes khai báo tường minh

Nên viết rõ:

```yaml
policyTypes:
  - Ingress
  - Egress
```

Nếu **không khai báo** `policyTypes`, Kubernetes áp dụng quy tắc mặc định: **Ingress được bao gồm**, và **Egress được bao gồm khi có các egress rules được khai báo theo cách được API suy ra**. Vì hành vi mặc định dễ bị hiểu sai trong GitOps hoặc khi thêm/xóa field, hãy **luôn khai báo chiều có chủ đích** trong những policy quan trọng.

Ví dụ nếu muốn *chỉ default-deny egress* mà ingress không bị policy này tác động, dùng:

```yaml
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress: []
```

Không dựa vào việc viết `egress: []` nhưng quên `policyTypes` rồi hy vọng API tự suy ra Egress; rule suy luận có thể không như bạn định. Trường `policyTypes` tường minh giúp code review rõ ràng.

### 4.2. podSelector rỗng chọn tất cả Pod trong namespace

```yaml
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

Đây là **default deny ingress** cho mọi Pod được policy quản lý trong **namespace của NetworkPolicy**, không phải default deny toàn cluster.

Nếu muốn chỉ chọn API:

```yaml
podSelector:
  matchLabels:
    app: orders-api
```

**Không nhầm:** `podSelector: {}` ở cấp policy nghĩa là *tất cả Pod trong namespace*; còn thiếu hoặc bỏ trống cấu trúc selector sai schema cần được API validate, không nên dựa vào suy diễn.

### 4.3. ingress: [] và ingress: [{}] khác nhau hoàn toàn

Đây là bẫy cực kỳ quan trọng:

```yaml
# Không có rule allow ingress:
ingress: []
```

Nếu policy chọn Pod và có `policyTypes: [Ingress]`, kết quả là **deny ingress** theo semantics NetworkPolicy.

Trong khi:

```yaml
# Một rule trống: cho phép ingress từ mọi peer, mọi port/protocol
ingress:
  - {}
```

Lúc này rule không giới hạn `from` hoặc `ports`, nên **cho phép mọi ingress thuộc phạm vi NetworkPolicy**. Hai dấu ngoặc rỗng khác nhau hoàn toàn.

Tương tự với egress:

```yaml
egress: []        # không có allow rule: deny egress
```

so với:

```yaml
egress:
  - {}             # một allow rule không hạn chế: cho phép mọi egress
```

Đừng biến `ingress: []` thành `ingress: - {}` trong quá trình template/formatting mà không hiểu tác động: bạn vừa chuyển từ **deny all** thành **allow all** cho chiều tương ứng.

### 4.4. Không giới hạn from/to và không giới hạn ports

Ví dụ ingress chỉ giới hạn port:

```yaml
ingress:
  - ports:
      - protocol: TCP
        port: 8080
```

Khi `from` **không khai báo**, rule cho phép mọi nguồn theo phạm vi semantics IP/Pod mà NetworkPolicy hỗ trợ **trên TCP destination port 8080**.

Nếu chỉ khai báo nguồn:

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
```

thì source phải phù hợp, còn **cổng/protocol không bị rule này hạn chế**.

Với egress, `to` vắng mặt có nghĩa không hạn chế đích, `ports` vắng mặt có nghĩa không hạn chế port/protocol cho rule tương ứng. Phải đọc đủ cả bốn trường để biết có vô tình mở rộng mạng không.

### 4.5. NetworkPolicy không có deny priority trong API cơ bản

Không thể khai báo rule:

```yaml
# CÚ PHÁP KHÔNG HỢP LỆ CHO KUBERNETES NETWORKPOLICY CHUẨN:
action: Deny
priority: 100
```

Đây chỉ là ví dụ **cú pháp không hợp lệ** trong NetworkPolicy chuẩn. Những trường như action/priority có thể thuộc API riêng của một CNI, nhưng không được thêm chúng vào `networking.k8s.io/v1` với kỳ vọng API server hiểu.

Nếu hai NetworkPolicy cùng chọn Pod, một policy "deny ingress" bằng danh sách rỗng và policy kia có allow ingress, **allow ở policy thứ hai vẫn có hiệu lực**. Không có luật deny của policy thứ nhất với độ ưu tiên cao hơn.

## 5. Cách diễn giải Ingress

Ingress policy chọn Pod **nhận** traffic. Ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-only-from-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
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
```

**Tác dụng với các Pod `app=orders-api` trong namespace `shop`:**

- TCP kết nối **tới cổng đích 8080** từ Pod `app=frontend` trong namespace `shop` được allow bởi rule này.
- TCP tới 8080 từ Pod `app=unknown` cùng namespace **không được rule cho phép**.
- TCP tới cổng 9090 từ frontend **không được rule cho phép**.
- Egress của orders-api **không bị giới hạn bởi policy này**, trừ khi có policy khác chọn orders-api cho Egress.
- Egress của frontend **không bị giới hạn bởi policy này**, trừ khi có policy khác chọn frontend cho Egress.

Phải xét **tổng của tất cả policy đang chọn Pod** trước khi kết luận traffic chắc chắn bị chặn. Một policy khác có thể cho phép nguồn/cổng mà policy này không liệt kê.

### 5.1. Ingress là đối tượng đích, không phải hướng từ Internet

Đặt tên `ingress` trong NetworkPolicy rất dễ gây nhầm với Kubernetes resource `Ingress`.

| Khái niệm | Ý nghĩa |
|---|---|
| `NetworkPolicy.ingress` | Lưu lượng đi **vào Pod được policy chọn**, dù nguồn là Pod khác, Node hoặc client ngoài cluster |
| `kind: Ingress` | Đối tượng khai báo routing HTTP/HTTPS theo host/path, cần Ingress controller |
| Ingress controller Pod | Proxy/gateway thực tế, bản thân nó có thể bị NetworkPolicy chọn và phải được allow kết nối thích hợp |

Ingress NetworkPolicy không chỉ áp dụng traffic vào từ Internet. Một request **Pod A → Pod B** cũng là ingress của B.

### 5.2. Backend được truy cập qua Service không đổi đích policy

Ví dụ client gọi:

```text
http://orders-api.shop.svc.cluster.local:80
```

Service có `port: 80` và `targetPort: 8080` tới Pod. NetworkPolicy ingress thường cần xét **port đích của backend Pod** (ví dụ TCP 8080), không phải chỉ nhìn port 80 tại Service VIP. Tuy nhiên, **thời điểm NAT và cách dataplane/CNI thực thi policy có thể khác nhau**; cần xác minh trên cluster.

Trên một CNI hỗ trợ NetworkPolicy chuẩn, chính sách allow ingress backend TCP 8080 là cách mô tả phổ biến cho ứng dụng Pod listen 8080. Không hardcode giả định rằng một rule áp dụng trước/sau DNAT giống nhau trên mọi plugin khi gỡ sự cố Service.

### 5.3. Ingress không tự mở cổng ứng dụng

Cho phép TCP 8080 bằng NetworkPolicy không làm process trong container tự lắng nghe cổng đó. Nếu backend chỉ listen `127.0.0.1:8080` trong network namespace của Pod, Pod khác có thể không kết nối được qua Pod IP.

Tương tự, một Pod `Ready` không có nghĩa ứng dụng đáp ứng mọi request nghiệp vụ. Khi traffic fail, tách policy, endpoint/port, DNS, service dataplane và ứng dụng.

## 6. Cách diễn giải Egress

Egress policy chọn Pod **gửi** traffic. Ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-egress-only-to-db
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
```

Tác dụng:

- Chọn Pod API có label `app=orders-api` trong namespace `shop` làm **nguồn bị egress-isolated**.
- Cho phép chúng tạo kết nối TCP tới port 5432 của Pod `app=orders-db` **cùng namespace**.
- Không có rule nào khác trong policy cho phép egress tới Internet, service ngoài hoặc CoreDNS.
- **Ingress của API không bị policy này giới hạn**, trừ policy khác chọn API cho ingress.
- **Ingress của database vẫn phải cho phép API** nếu database đang ingress-isolated.

### 6.1. Egress default deny có thể phá DNS

Khi Pod bị egress-isolated, DNS query tới CoreDNS/NodeLocal DNS **cũng là outbound traffic**. Nếu chỉ allow database TCP 5432 mà không allow DNS, lời gọi tên `orders-db.shop.svc` có thể thất bại tại bước phân giải. Nếu gọi Pod IP trực tiếp hoạt động, đó là bằng chứng gợi ý kiểm tra DNS egress thay vì tiếp tục sửa Service selector.

**Không khắc phục bằng rule egress `- {}`** trên production, vì nó mở mọi egress và làm mất mục tiêu giới hạn outbound.

### 6.2. Egress không có nghĩa Pod không nhận request

Một frontend có egress deny-all nhưng không bị ingress-isolated vẫn có thể bị client khác kết nối **vào** theo điều kiện mạng, nhưng nó không thể tự phát sinh những kết nối outbound bị policy chặn. Với mô hình stateful connection tracking thông thường, **packet phản hồi của một kết nối ingress đã được cho phép** không phải lúc nào cũng cần một rule egress đối ứng; hãy dựa vào semantics NetworkPolicy của CNI, không ép phản hồi TCP như một kết nối outbound mới độc lập.

Điều kiện cần cho một **kết nối mới từ A tới B** là chính sách **egress của A** và **ingress của B** đều cho phép, nếu hai chiều đó được cách ly.

### 6.3. Egress tới dịch vụ bên ngoài

API cơ bản cho phép mô tả `ipBlock.cidr`/`except` cho một số IP đích, ví dụ:

```yaml
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
    ports:
      - protocol: TCP
        port: 443
```

**Dải 203.0.113.0/24 dành cho tài liệu**; ví dụ này không mở ra một SaaS thực tế. CIDR có thể dùng để giới hạn một vùng IP mà tổ chức quản lý, nhưng với SaaS có IP động/CDN, duy trì allowlist cố định dễ lỗi. NetworkPolicy chuẩn **không có field cho domain FQDN**; tính năng egress policy theo domain nếu có là mở rộng riêng của CNI/gateway.

### 6.4. “Chỉ được gọi database” vẫn cần xác minh bên đích

Một Pod API có egress allow tới database không chứng minh database sẽ **nhận** kết nối: database có thể có ingress deny policy, firewall, yêu cầu TLS/auth, trạng thái NotReady hoặc network route lỗi.

Không bỏ qua **nguyên tắc tối thiểu quyền** ở lớp ứng dụng; NetworkPolicy chỉ giúp hạn chế đường mạng, không thay password rotation hay RBAC của database.

## 7. Peer selector: podSelector, namespaceSelector và ipBlock

Trong `ingress[].from[]` và `egress[].to[]`, mỗi **NetworkPolicyPeer** có thể chỉ định:

- `podSelector`: Pods theo labels.
- `namespaceSelector`: Namespaces theo labels.
- `ipBlock`: dải địa chỉ IP theo CIDR/except.

**Peer selector không phải cách khai báo đối tượng bị policy chọn.** Đối tượng bị cách ly luôn là các Pod khớp `spec.podSelector` cấp policy.

### 7.1. podSelector trong peer chỉ chọn Pod cùng namespace nếu không có namespaceSelector

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            app: frontend
```

Nếu NetworkPolicy nằm trong namespace `shop`, peer trên đại diện cho **Pods có `app=frontend` trong namespace `shop`**. Nó không tự tìm Pods có label frontend ở namespace `production-frontend`.

### 7.2. namespaceSelector một mình chọn tất cả Pod thuộc namespace khớp

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access-group: storefront
```

Rule cho phép traffic từ Pods trong **bất kỳ namespace nào có label `access-group=storefront`**, không giới hạn Pod labels bên trong namespace đó. Nếu một namespace chứa cả công cụ debug và frontend, cả hai có thể được rule này cho phép.

Một policy có `namespaceSelector: {}` trong peer có thể **chọn mọi namespace**, do đó rất rộng. Đừng nhầm với `podSelector: {}` cấp spec chỉ chọn mọi Pod **trong namespace policy**.

### 7.3. podSelector + namespaceSelector trong **cùng peer** nghĩa là AND

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access-group: storefront
        podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8080
```

Đọc là:

```text
Nguồn ở một namespace có access-group=storefront
AND
Nguồn là Pod có app=frontend trong namespace đó
AND
Kết nối dùng TCP và đích port 8080
```

Đây là thiết kế phù hợp khi muốn kết hợp **phạm vi namespace và danh tính Pod theo label**. Tuy nhiên, nhãn chỉ đáng tin nếu quyền sửa labels được kiểm soát.

### 7.4. Hai phần tử from riêng biệt nghĩa là OR

So sánh với:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access-group: storefront
      - podSelector:
          matchLabels:
            app: frontend
```

Đây là **hai peer khác nhau**:

```text
(Mọi Pod trong namespace access-group=storefront)
OR
(Pod app=frontend trong namespace chứa NetworkPolicy)
```

Không phải `namespaceSelector AND podSelector`. Cùng dấu thụt đầu dòng, vị trí của dấu `-` trong YAML quyết định phép logic. Đây là lỗi làm rộng quyền truy cập rất phổ biến.

### 7.5. Phân biệt bốn cấu trúc selector

| Cấu trúc | Những peer có thể được chọn |
|---|---|
| `from: [{podSelector: {matchLabels: {app: frontend}}}]` | Pod frontend **cùng namespace policy** |
| `from: [{namespaceSelector: {matchLabels: {team: web}}}]` | Mọi Pod của những namespace `team=web` |
| Một phần tử chứa cả namespaceSelector và podSelector | Chỉ Pod có label khớp **trong namespace có label khớp** |
| Hai phần tử riêng, một namespaceSelector và một podSelector | **Hợp (OR)** của hai nhóm trên |

Với egress, quy tắc tương tự nhưng peer là **đích** kết nối. Giới hạn namespace của peer không tự làm thay đổi selector Pod nguồn.

### 7.6. Nhãn namespace chuẩn kubernetes.io/metadata.name

Trong những phiên bản Kubernetes hiện đại, Namespace thường có label:

```yaml
metadata:
  labels:
    kubernetes.io/metadata.name: team-frontend
```

Bạn có thể dùng:

```yaml
namespaceSelector:
  matchLabels:
    kubernetes.io/metadata.name: team-frontend
```

để chọn namespace theo tên nếu cluster bảo đảm nhãn chuẩn. Tuy vậy, phải kiểm tra **thực tế labels, version và quyền admission** trên cluster. Các hệ thống lâu đời hoặc cấu hình đặc biệt có thể khác; chính sách an ninh không nên dựa vào nhãn tự gắn tùy tiện.

**Nhãn namespace được kiểm soát ra sao là phần của mô hình bảo mật.** Một chủ thể có quyền sửa namespace labels được dùng làm dấu hiệu tin cậy có thể làm thay đổi ai được phép kết nối.

### 7.7. ipBlock: cho phép dải địa chỉ

```yaml
ingress:
  - from:
      - ipBlock:
          cidr: 198.51.100.0/24
          except:
            - 198.51.100.128/25
    ports:
      - protocol: TCP
        port: 443
```

Đây là các CIDR dành cho tài liệu, không đại diện một mạng thật. Ý nghĩa ở tầng rule: cho phép IP nguồn thuộc `198.51.100.0/24` **ngoại trừ** dải `198.51.100.128/25`, trên TCP destination port 443 khi còn thỏa các điều kiện.

**Các điểm quan trọng:**

- `except` phải là dải con phù hợp của `cidr` theo validation.
- ipBlock dành cho địa chỉ IP, thường phù hợp để diễn đạt nguồn/đích **ngoài cluster**, không phải danh tính Pod được controller thay IP.
- IP của Pod và Service có thể thay đổi; để chọn Pods theo nhãn, dùng `podSelector`/`namespaceSelector`.
- NAT trước/sau NetworkPolicy enforcement có thể làm IP mà plugin thấy khác IP của client hoặc Service VIP.
- Với dual-stack, cần xem dải IPv4/IPv6 và CNI implementation thực tế.

Không dùng `ipBlock: 0.0.0.0/0` rồi khẳng định mọi Internet egress đã an toàn. Đó là cách mở phạm vi IPv4 rất rộng và có thể cho phép nhiều đường đích không mong đợi tùy implementation; cần xem policy tổng hợp và các lớp mạng khác.

### 7.8. Không dùng CIDR để “chọn một Service bằng tên”

Một Service ClusterIP thường là VIP được dataplane NAT tới Pod IP. NetworkPolicy chuẩn **không có `serviceSelector`**. Viết ipBlock trỏ tới ClusterIP để "chỉ cho gọi Service X" **không portable**: tùy thứ tự NAT và enforcement, policy có thể thấy **Service VIP hoặc Pod IP**.

Đối với backend Pods nội bộ, ưu tiên peer theo **labels/namespace**. Đối với external service có IP tĩnh và xác minh mạng đầy đủ, ipBlock có thể phù hợp. Nếu cần egress theo FQDN/SaaS API động, cân nhắc giải pháp CNI/gateway được tổ chức hỗ trợ, không cố suy ra từ NetworkPolicy chuẩn.

## 8. OR, AND và cơ chế cộng gộp nhiều policy

### 8.1. Những phép logic cần nhớ

Trong NetworkPolicy chuẩn:

- **podSelector cấp policy:** xác định tập Pod bị quản lý.
- **ingress rules:** nếu **ít nhất một ingress rule** phù hợp thì ingress được cho phép theo tập hợp policy áp dụng.
- **egress rules:** tương tự với egress.
- **from/to peers trong một rule:** các mục khác nhau là **OR**.
- **namespaceSelector và podSelector trong cùng một peer:** **AND**.
- **ports entries trong một rule:** các mục khác nhau là **OR**.
- **Một rule có peer và ports:** cần match **peer AND port/protocol**.
- **Nhiều policy cùng chọn một Pod cho cùng chiều:** các allow rules được **cộng gộp (union)**.

### 8.2. Sơ đồ cộng gộp

```mermaid
flowchart TD
    P["Pod app=api"] --> A["NetworkPolicy A<br/>allow frontend TCP 8080"]
    P --> B["NetworkPolicy B<br/>allow monitoring TCP 9090"]
    P --> C["NetworkPolicy C<br/>ingress: []"]
    A --> U["Tập ingress được cho phép:<br/>A OR B OR C"]
    B --> U
    C --> U
    U --> R["frontend:8080 và monitoring:9090<br/>vẫn được allow theo các điều kiện"]
```

Policy C **không phủ định** những allow đã được policy A/B cấp. Nếu muốn ngăn monitoring TCP 9090, bạn phải **sửa/xóa allow của policy B** hoặc dùng tính năng deny ưu tiên của giải pháp riêng có thiết kế rõ ràng; không thêm một policy `ingress: []` rồi kỳ vọng nó ghi đè.

### 8.3. Bảng cộng gộp khi có nhiều policy

Giả sử hai policy chọn Pod API:

```text
Policy A: ingress cho app=frontend TCP 8080
Policy B: ingress cho app=monitoring TCP 9090
```

| Client | Port đích | Được policy A allow? | Được policy B allow? | Kết quả allow set |
|---|---:|---|---|---|
| frontend | 8080 | Có | Không | Có |
| frontend | 9090 | Không | Không | Không |
| monitoring | 9090 | Không | Có | Có |
| monitoring | 8080 | Không | Không | Không |
| unknown | 8080 | Không | Không | Không |

Kết quả thực tế còn phụ thuộc policy phía nguồn khi nguồn egress-isolated và các lớp mạng khác. **Không có ưu tiên A trước B theo tên, thời điểm tạo hoặc thứ tự YAML file.**

### 8.4. Một rule từ nhiều nguồn tới cùng cổng

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            app: frontend
      - podSelector:
          matchLabels:
            app: monitoring
    ports:
      - protocol: TCP
        port: 8080
```

Rule này cho phép **frontend OR monitoring** đến **TCP 8080**. Nếu muốn frontend vào 8080 nhưng monitoring chỉ vào 9090, phải tách thành **hai ingress rules**:

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            app: frontend
    ports:
      - protocol: TCP
        port: 8080
  - from:
      - podSelector:
          matchLabels:
            app: monitoring
    ports:
      - protocol: TCP
        port: 9090
```

Lỗi phổ biến là gom nhiều peer và nhiều ports vào **một rule**, vô tình tạo **tích Descartes**: tất cả peer được phép tất cả ports. Hãy hình dung từng rule là một cặp **(tập peer, tập port)** rồi review từng cặp.

### 8.5. Ngữ nghĩa không có thứ tự

Kubernetes NetworkPolicy chuẩn không có "first match wins". Đổi tên policy, đổi vị trí trong file YAML hoặc tạo policy "deny" sau cùng **không đảo được** một allow đã có.

Vì vậy, muốn chuyển từ allow-all sang least-privilege, phải **kiểm kê tất cả policy đang chọn Pod**, chứ không chỉ kiểm tra policy mới nhất.

## 9. Ports, protocols và kết nối phản hồi

### 9.1. Các thông số port thường dùng

```yaml
ports:
  - protocol: TCP
    port: 8080
  - protocol: UDP
    port: 53
```

`port` có thể là số hoặc tên cổng trong những trường hợp được API và CNI hỗ trợ. Protocol thường là TCP/UDP; SCTP có mặt trong API khi cluster/platform hỗ trợ.

**Port trong ingress/egress rules là destination port** của kết nối theo semantics NetworkPolicy, không phải source port ngẫu nhiên (ephemeral) mà client dùng. Không whitelist `sourcePort: 50000` — NetworkPolicy chuẩn không có field sourcePort.

### 9.2. Named ports

Nếu Pod đích khai báo:

```yaml
spec:
  containers:
    - name: web
      image: example.invalid/web:1.0
      ports:
        - name: http
          containerPort: 8080
```

có thể dùng NetworkPolicy ingress:

```yaml
ports:
  - protocol: TCP
    port: http
```

Điều này tham chiếu **named port được định nghĩa ở Pod phù hợp**, không phải tự truy vấn tên cổng trong Service. Với egress named ports, cú pháp/giải quyết tên cần destination Pod được hiểu đúng; với đích external IP không có Pod named port thì không nên giả định nó hoạt động như số cổng cố định.

Khi chẩn đoán, so sánh:

```text
Service.port      = 80
Service.targetPort= http
Pod named port    = http:8080
NetworkPolicy     = TCP 8080 hoặc TCP named port http
```

**Không đánh đồng Service port 80 với Pod destination port 8080** trong đường sau DNAT; hãy xác minh CNI thực tế nếu có NAT hoặc service-specific behavior.

### 9.3. endPort

NetworkPolicy API hiện đại có thể khai báo:

```yaml
ports:
  - protocol: TCP
    port: 8000
    endPort: 8010
```

Ý nghĩa là dải destination TCP ports từ 8000 đến 8010 theo điều kiện rule. `endPort` yêu cầu `port` dạng số và endPort không thấp hơn port; **mức hỗ trợ thực thi phải được xác minh trên CNI/plugin và phiên bản cluster**.

Không dùng dải cổng rộng vô tội vạ khi ứng dụng chỉ cần một cổng.

### 9.4. UDP và DNS

DNS thường dùng **UDP 53** và có thể dùng **TCP 53** (đặc biệt các trường hợp kết quả lớn/truncated hoặc cấu hình resolver). Một egress allow chỉ mở UDP 53 có thể khiến một số truy vấn DNS vẫn lỗi. Khi thiết kế DNS egress, cân nhắc cho phép **cả UDP lẫn TCP 53 tới đúng resolver**.

Một ứng dụng có thể dùng DNS-over-TLS/HTTPS hoặc resolver đặc biệt; NetworkPolicy L4 mặc định không phân biệt "truy vấn DNS hợp lệ" với dữ liệu tùy ý trên UDP/53 nếu không có tính năng L7 riêng.

### 9.5. Connection tracking và traffic trả về

NetworkPolicy về cơ bản xét traffic **kết nối**, không phải danh sách allow riêng cho từng SYN/ACK từng chiều như firewall stateless ngây thơ. Khi một kết nối mới được cho phép theo egress nguồn và ingress đích, **traffic phản hồi của kết nối được cho phép thông thường cũng được đi qua** theo semantics plugin.

Ví dụ API egress-isolated được phép gọi DB TCP 5432; DB trả ACK/response trên kết nối đó, bạn **không phải mặc định thêm allow egress DB tới ephemeral port của API** như một kết nối mới riêng biệt. Nếu thấy timeout, kiểm tra CNI/policy thực tế, conntrack và firewall.

Khi Pod/labels/NetworkPolicy thay đổi, **kết nối đang tồn tại** có thể còn hoạt động trong một thời gian do flow state, tùy implementation; không dùng một TCP session cũ làm bằng chứng duy nhất policy mới đã/không áp dụng. Kiểm thử bằng **kết nối mới** sau khi controller/dataplane hội tụ.

## 10. Những mẫu policy thường dùng: default deny và allow tối thiểu

**Không áp dụng các manifest dưới đây vào namespace production khi chưa kiểm kê traffic.** Default deny có thể cắt DNS, API, telemetry, metrics, database, messaging, webhook hoặc liveness/readiness qua đường mạng tùy CNI/topology.

### 10.1. Default deny ingress cho cả namespace

```yaml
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
```

Diễn giải:

- NetworkPolicy nằm ở namespace `shop`.
- `podSelector: {}` chọn **tất cả Pods thuộc namespace shop**.
- Chọn `Ingress` làm chiều cách ly.
- `ingress: []` không có rule allow ingress do policy này cấp.
- Nếu không có policy nào khác allow traffic tương ứng, các kết nối ingress mới tới các Pod bị cách ly sẽ bị chặn theo semantics enforcement.
- Egress của các Pod vẫn **không bị policy này hạn chế**.

**Không phải deny tuyệt đối mọi packet trong mọi hoàn cảnh:** có ngoại lệ host/Node/CNI, và một allow khác vẫn có thể cho qua.

### 10.2. Default deny egress cho cả namespace

```yaml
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
```

Tác dụng:

- Chọn mọi Pod trong namespace `shop` cho chiều outbound.
- Không có allow egress từ chính policy này.
- DNS, gọi API/DB, HTTP outbound và các kết nối mới khác thuộc phạm vi enforcement có thể bị chặn.
- **Ingress không tự bị cô lập bởi policy này** nếu không có policy khác cho chiều ingress.

Khi triển khai thực tế nên inventory outbound traffic **trước**, đồng thời chuẩn bị các allow cần thiết ở cùng change set/phase được phê duyệt. Tránh "deny all" rồi mới tìm cách nhớ lần lượt những đích đã bị cắt trong giờ cao điểm.

### 10.3. Default deny cả hai chiều

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

Đây là baseline **isolate mọi Pod theo cả hai chiều** trong namespace. Với CNI thực thi NetworkPolicy, nếu không có thêm allow policy, các luồng thuộc phạm vi NetworkPolicy bị chặn. Trong mô hình zero-trust có thể là khởi điểm, nhưng với namespace đang chạy, áp dụng đột ngột là một thay đổi **blast radius lớn**.

**Lưu ý cộng gộp:** Thêm policy default deny không ghi đè những allow đã tồn tại; kiểm tra **tất cả NetworkPolicy trong namespace**. Tên policy `default-deny-both` không tạo mức ưu tiên đặc biệt.

### 10.4. Chỉ default deny ingress của một ứng dụng

Thay vì thay đổi cả namespace, có thể isolate từng workload:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-deny-inbound
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress: []
```

Điều này giới hạn phạm vi thay đổi, hữu ích cho **canary**. Nhưng một policy ingress allow khác đã chọn API vẫn cho phép traffic phù hợp; phải kiểm tra tập hợp.

### 10.5. Cho frontend gọi API TCP 8080

Sau default deny ingress cho API, tạo một policy allow:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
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
```

Đây là mẫu **ingress-only**. Nó **không** hạn chế frontend chỉ được gọi API và **không** tự mở ingress database nếu DB có policy khác.

### 10.6. Cho API gọi database TCP 5432

Một policy egress chọn API:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-db-egress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
```

Và nếu DB bị ingress-isolated, cần allow inbound tương ứng ở **Pod DB**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-allow-api-ingress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
```

Khi cả hai Pod được cách ly theo chiều cần xét, cặp rule tạo ra **đường egress API + ingress DB** cho kết nối mới. Nhưng DB vẫn cần listen TCP 5432, đủ quyền/credential và không bị Node firewall, NetworkPolicy engine hoặc Service routing lỗi.

### 10.7. Tách ingress HTTP và ingress metrics

Nếu một Pod API mở cổng 8080 cho frontend và 9090 cho Prometheus, không nên gom hai nguồn và hai cổng chung một rule (sẽ cho frontend vào metrics).

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-http-and-metrics
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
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
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: observability
          podSelector:
            matchLabels:
              app.kubernetes.io/name: prometheus
      ports:
        - protocol: TCP
          port: 9090
```

Nhãn `app.kubernetes.io/name: prometheus` chỉ là ví dụ; không giả định cấu hình Prometheus thật có nhãn đó. Có thể metrics thực sự ở cổng khác; phải đọc manifest workload và Pod labels.

### 10.8. Review bằng ma trận thay vì nhìn YAML đơn lẻ

| Nguồn | Đích | Cổng | Kỳ vọng | Điều kiện cần |
|---|---|---:|---|---|
| frontend | orders-api | TCP 8080 | Allow | Egress frontend (nếu isolated) và ingress API allow |
| debug | orders-api | TCP 8080 | Deny | Ingress API không có allow cho debug |
| frontend | orders-api | TCP 9090 | Deny | Không có policy khác allow cổng này |
| orders-api | orders-db | TCP 5432 | Allow | Egress API + ingress DB (nếu isolated) |
| orders-api | Internet | TCP 443 | Deny trừ đích được duyệt | Egress API cách ly và không có allow rộng |
| orders-api | DNS | UDP/TCP 53 | Allow khi cần | Egress DNS đúng resolver |

**Chính sách mong muốn phải được đối chiếu với toàn bộ allow rules đang tồn tại**; bảng ở đây là mục tiêu thiết kế, không phải lời khẳng định một policy riêng đã tạo tất cả kết quả.

## 11. DNS là egress cần thiết, nhưng không phải mọi DNS giống nhau

### 11.1. Vì sao default deny egress gây lỗi DNS?

Client gọi:

```text
http://database.shop.svc.cluster.local:5432
```

Trước khi tạo TCP connection, resolver thường gửi query DNS tới IP được liệt kê trong `/etc/resolv.conf` (ví dụ Service `kube-dns` hoặc một NodeLocal DNSCache).

```text
Client Pod --UDP/TCP 53--> DNS resolver
          |
          +--TCP 5432-------> database backend
```

Nếu policy chỉ cho TCP 5432 mà không cho egress DNS, **DNS query có thể timeout**, khiến ứng dụng báo "unknown host" ngay cả khi database hoàn toàn khỏe.

### 11.2. Mẫu allow DNS tới CoreDNS Pods theo nhãn

Trên nhiều cluster, CoreDNS ở namespace `kube-system` và Pods của nó có nhãn `k8s-app=kube-dns`. **Đây không phải giả định portable**: phải kiểm tra labels của namespace và DNS Pods.

Mẫu:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns-egress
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
```

Quan trọng:

- Policy nằm trong namespace `shop` và **chọn mọi Pod shop làm egress nguồn**.
- Peer chọn Pod `k8s-app=kube-dns` **trong namespace kube-system** do hai selector nằm **cùng một phần tử `to`**.
- UDP và TCP cổng 53 được allow.
- Nó không "mở Internet" cho Pods nói chung.

**Nhưng** trên cluster có NodeLocal DNSCache, DNS proxy, hostNetwork/NodeIP resolver hoặc NAT-specific behavior, mẫu này có thể **không đủ** hoặc được áp dụng theo cơ chế khác. Phải kiểm tra IP nameserver thực từ Pod, DNS architecture và enforcement path của CNI.

### 11.3. Kiểm tra resolver trước khi viết policy

Lệnh chỉ đọc trên Pod được phép:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <CLIENT_POD> -- cat /etc/resolv.conf

kubectl --context <APPROVED_CONTEXT> -n kube-system \
  get pods --show-labels

kubectl --context <APPROVED_CONTEXT> \
  get namespace kube-system --show-labels

kubectl --context <APPROVED_CONTEXT> -n kube-system \
  get service kube-dns -o wide
```

Đây là ví dụ cú pháp; Service DNS có thể được đặt tên khác, một số cluster không cho người dùng quyền xem kube-system. Khi thiếu quyền, yêu cầu đội nền tảng cung cấp thông tin DNS thay vì tự xin quyền cao hơn.

### 11.4. DNS tới Service VIP và NAT path

Một Pod có thể gửi DNS query tới **ClusterIP của kube-dns**, nhưng CNI enforcement có thể đánh giá đích trước hoặc sau NAT thành CoreDNS Pod IP theo implementation. Vì thế:

- Một rule ipBlock trỏ tới **DNS Service IP** có thể hoạt động ở một CNI nhưng không nên coi là portable.
- Một rule chọn **CoreDNS Pod labels** là mẫu dễ mô tả về ý định, nhưng cũng cần kiểm chứng thực tế với Service dataplane.
- NodeLocal DNSCache có thể đưa DNS tới địa chỉ local/host không giống CoreDNS Pod.
- DNS caching có thể làm một truy vấn mới không thực sự phát packet, khiến phép thử không phản ánh rule vừa cập nhật.

Để kiểm thử, dùng **truy vấn DNS mới có kiểm soát** và quan sát resolver/network policy engine, không lấy một DNS cache hit làm chứng minh hoàn tất.

### 11.5. Giữ đúng least privilege

Nếu mục tiêu là chỉ cho ứng dụng gọi một API external theo domain, không mở:

```yaml
egress:
  - {}
```

chỉ để DNS hoạt động. Rule đó mở **mọi egress** thuộc phạm vi enforcement. Cần một allow DNS riêng, cùng cơ chế quản lý outbound tới external service phù hợp (gateway proxy, FQDN policy của CNI nếu được duyệt, hoặc một dải IP đã được nhà cung cấp kiểm soát).

### 11.6. DNS policy và search domains

Pod có thể dùng `dnsPolicy: ClusterFirst`, `ClusterFirstWithHostNet`, `Default` hoặc cấu hình DNS tùy chỉnh. Nếu application đang dùng resolver ngoài cluster, policy cho CoreDNS có thể không giải quyết gì. Khi bị `NXDOMAIN` hoặc timeout:

1. Xem `/etc/resolv.conf`.
2. Thử FQDN thực, không chỉ tên ngắn.
3. Xem trạng thái resolver và CNI egress.
4. Thử UDP/TCP 53 khi phù hợp.
5. Phân biệt lỗi *name lookup* với lỗi *TCP connect* tới IP đích.

## 12. NetworkPolicy khi lưu lượng đi qua Service và Node

### 12.1. Service không phải đối tượng được chọn trong NetworkPolicy

Ví dụ Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - port: 80
      targetPort: 8080
```

NetworkPolicy vẫn chọn **Pod backend** qua labels:

```yaml
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
```

Không có cấu trúc chuẩn như:

```yaml
# KHÔNG HỢP LỆ trong networking.k8s.io/v1 NetworkPolicy:
serviceSelector:
  name: orders-api
```

Client có thể gọi DNS Service hoặc Pod IP, nhưng network policy hướng tới **Pods/IP peers**, không phải tên Service như ACL L7.

### 12.2. NAT trước hay sau enforcement?

Với một kết nối:

```text
Pod client
  --> Service VIP:80
  --> kube-proxy / eBPF Service dataplane
  --> backend PodIP:8080
```

Dataplane có thể thực hiện DNAT và đôi khi SNAT/masquerade. NetworkPolicy implementation có thể quan sát tuple theo các hook khác nhau. Tài liệu Kubernetes lưu ý **thứ tự NAT so với NetworkPolicy không được chuẩn hóa để mọi plugin giống nhau**.

Hệ quả:

- Đừng coi một rule egress ipBlock tới Service VIP là portable như selector tới backend Pod.
- Đừng giả định ingress policy luôn thấy client source IP gốc khi traffic đi qua external LB/NodePort.
- Nếu thử TCP port Service 80 nhưng backend listen 8080, cần biết policy đang kiểm tra destination port nào trên đường thực.
- Khi dual-stack hoặc DSR/eBPF socket LB, đường packet có thể khác ví dụ iptables.

Ở mức Kubernetes policy mong muốn, **chọn Pod theo labels và port backend** cho communication nội bộ thường dễ quản lý hơn chọn IP Service. Nhưng vẫn phải **test với CNI thật**.

### 12.3. Ingress từ NodePort hoặc LoadBalancer

Giả sử client ngoài Internet đi qua LB:

```text
Internet client
  --> External LoadBalancer
  --> NodeIP:NodePort
  --> Service dataplane
  --> API PodIP:8080
```

Khi API Pod bị ingress-isolated, policy phải cho phép traffic theo **source mà enforcement thực sự thấy**. Với `externalTrafficPolicy: Cluster`, có thể xảy ra SNAT trên Node khiến source trở thành Node IP; với `Local` có thể bảo toàn IP gốc tốt hơn trong một số topology, nhưng external LB phía trước có thể đã thay source IP.

Vì vậy:

- Ingress policy ipBlock allow "IP khách hàng" có thể không đủ khi LB/Node làm SNAT.
- Allow "Node IP" quá rộng có thể không mang ý nghĩa bảo mật như mong muốn.
- Dùng firewall/security group/source ranges của LB ở ranh giới ngoài.
- Nếu cần xác thực người dùng, dùng TLS/mTLS và authn/authz của ứng dụng/Gateway, không chỉ IP allowlist.

**Không dùng NetworkPolicy như phương tiện duy nhất kiểm soát traffic từ Internet** khi đường mạng có nhiều lớp NAT hoặc proxy.

### 12.4. Traffic của Node và hostNetwork

Kubernetes NetworkPolicy API hướng đến **traffic Pod** trong phạm vi NetworkPolicy engine. Có những ngoại lệ/giới hạn liên quan tới:

- Traffic giữa Pod với **Node đang chạy Pod**, theo semantics và đường thực thi.
- Pod `hostNetwork: true` không ở cùng network namespace riêng như Pod thông thường.
- Kubelet probes, CNI agent, NodeLocal DNSCache hoặc thành phần host.
- Network host firewall, cloud security group, CNI host endpoint policy.

**Khả năng áp dụng policy với hostNetwork Pod và Node traffic là tùy implementation**; không tự tin rằng một default deny tiêu chuẩn ngăn được mọi traffic từ host hoặc ngăn tất cả đường kết nối do Node phát sinh.

Nếu mục tiêu là bảo vệ Node control plane, kubelet, metadata service hay workload hostNetwork, cần **thiết kế hạ tầng bổ sung** ngoài NetworkPolicy chuẩn và kiểm tra khả năng của CNI.

### 12.5. NetworkPolicy không thay cho Cloud Firewall hay Security Group

Một Pod bị egress-deny không đồng nghĩa Node/VM đã bị cấm kết nối tới mạng ngoài. Kubernetes NetworkPolicy **chọn Pod**; host processes hoặc workloads ngoài namespace có thể có đường egress khác.

Ngược lại, cloud firewall có thể chặn traffic dù NetworkPolicy cho phép. Đây là **hai lớp chính sách độc lập**, thường đều cần đúng để một request thành công.

### 12.6. Service meshes, sidecars và proxy egress

Khi Pod có Envoy/sidecar hoặc egress gateway:

- NetworkPolicy nhìn kết nối mạng thực, có thể là **app → local sidecar** và **sidecar → remote endpoint**.
- Cấu trúc IP/port thay đổi so với app gọi thẳng backend.
- mTLS identity và HTTP authorization thường do mesh/gateway xử lý, không do NetworkPolicy chuẩn.
- Một egress policy chọn Pod có sidecar phải cho phép đúng những đường mesh/control-plane cần thiết.

Đừng áp dụng manifest "chỉ egress tới DB:5432" khi ứng dụng thực tế cần control plane của mesh hoặc token/certificate provider mà chưa kiểm kê. Có thể giữ được một kết nối nhưng làm hỏng certificate rotation hoặc telemetry.

### 12.7. Các góc khó trong dual-stack

Nếu cluster hỗ trợ IPv4 và IPv6:

- `ipBlock.cidr` có thể là CIDR IPv4 hoặc IPv6; bạn cần bao phủ family thực.
- DNS có thể trả A hoặc AAAA.
- EndpointSlice có `addressType` phù hợp.
- Cloud LB/NodePort/CNI có thể khác khả năng trên hai family.

Đừng kiểm tra mỗi IPv4 rồi tuyên bố policy đã cô lập cả dual-stack. Cần test cả đường IPv6 nếu cluster thực tế dùng.

## 13. Namespace boundaries và least privilege

Namespace là nơi đặt NetworkPolicy và các Pod mà nó chọn. Một kiến trúc nhiều nhóm cần phân tách:

```text
Namespace frontend-team: app=web
Namespace orders-team:   app=orders-api
Namespace data-team:     app=postgres
Namespace kube-system:   CoreDNS / system agents
```

### 13.1. NetworkPolicy nằm ở namespace đích khi muốn giới hạn ingress

Để chỉ cho `frontend-team` gọi Pod API ở `orders-team`, tạo NetworkPolicy **trong orders-team**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-from-web
  namespace: orders-team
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
              kubernetes.io/metadata.name: frontend-team
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
```

Nếu namespace `frontend-team` có egress default deny, cần thêm policy egress **trong frontend-team** chọn frontend Pod và allow tới orders-api ở orders-team.

### 13.2. NetworkPolicy nằm ở namespace nguồn khi muốn giới hạn egress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-egress-orders
  namespace: frontend-team
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: orders-team
          podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
```

Quy tắc này không buộc backend nhận traffic nếu ingress của orders-api đang bị deny; cần cặp policy **đúng cả hai phía** khi cả hai được cách ly.

### 13.3. Nếu dùng selector cùng tên ở hai namespace

Một policy ingress nằm trong namespace `orders-team` có:

```yaml
from:
  - podSelector:
      matchLabels:
        app: web
```

Nó **không chọn** Pod web trong `frontend-team`. Đó chỉ là Pod app=web **cùng namespace orders-team**.

Để truy cập cross-namespace, thêm `namespaceSelector` ở **cùng peer** như ví dụ 13.1. Nếu thêm thành peer thứ hai, bạn đã tạo OR rộng hơn dự định.

### 13.4. RBAC và quyền sửa nhãn là yếu tố bảo mật

Trong mô hình policy dựa trên labels:

- Người có quyền tạo Pod có thể gắn nhãn như `app=frontend` nếu admission không kiểm soát.
- Người có quyền patch Deployment Pod template có thể thay label để khớp một allow peer.
- Người có quyền sửa Namespace labels có thể khiến namespace được xem như nhóm tin cậy.
- Người có quyền sửa NetworkPolicy có thể tạo rule allow rộng hơn hoặc xóa default deny.
- Người có quyền sửa CNI/Node thường có khả năng ảnh hưởng enforcement thấp hơn lớp API.

Do đó **podSelector/namespaceSelector không phải danh tính mật mã**. Muốn phân vùng bảo mật mạnh cần:

1. RBAC least privilege cho Pods, Deployments, Namespaces, NetworkPolicies.
2. Admission policies hạn chế nhãn, hostNetwork và cấu hình nguy hiểm.
3. Namespace ownership rõ ràng và nhãn tin cậy do đội platform quản lý.
4. CNI enforcement được kiểm tra thường xuyên.
5. Authentication/mTLS/SPIFFE hoặc identity ứng dụng khi phù hợp.
6. Audit các thay đổi labels/policy, kiểm soát GitOps drift.

### 13.5. NetworkPolicy không tự có "deny by namespace"

Hai Pods ở namespace khác nhau **có thể giao tiếp** nếu không bị policy CNI chặn và mạng cho phép. Việc đặt tên namespace `prod`, `staging` hay `sensitive` không tự tạo quy tắc deny. Khi cần chặn traffic từ staging vào prod, phải thiết kế rõ policy/hạ tầng và kiểm tra quyền thao tác nhãn.

### 13.6. Mẫu allow kiểm tra sức khỏe từ namespace observability

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: observability
        podSelector:
          matchLabels:
            component: scraper
    ports:
      - protocol: TCP
        port: 9090
```

Mẫu trên **chỉ** cho Pod có label `component=scraper` trong namespace observability (theo nhãn chuẩn) truy cập cổng metrics. Nếu môi trường monitoring chạy ở namespace hoặc cổng khác, sửa theo inventory thật.

Không mặc định mọi probe kubelet, cloud LB health check hoặc agent host đều mang label Pod scraper; Node-origin traffic có semantics riêng.

## 14. Giới hạn bảo mật của NetworkPolicy chuẩn

NetworkPolicy là công cụ quan trọng để giảm lateral movement nhưng phải được đặt đúng kỳ vọng.

### 14.1. NetworkPolicy là allowlist L3/L4, không phải web application firewall

NetworkPolicy chuẩn có thể xét **Pod/namespace labels, IP/CIDR, protocol và destination port**. Nó **không** mặc định hiểu:

- HTTP method/path/header, JWT claim hoặc authenticated user.
- SQL statement hoặc database role.
- Tên miền HTTPS đích theo FQDN trong baseline API.
- Mã độc ở application payload.
- Certificate identity hoặc policy mTLS của service mesh.

Do đó dù frontend được allow TCP 8080 tới API, người dùng vẫn phải qua authorization đúng trong ứng dụng. NetworkPolicy không kiểm tra giá trị token trong request.

### 14.2. Không có explicit deny override

Khi các policy allow cộng gộp, một policy “nới rộng” được tạo ngoài ý muốn có thể phá mục tiêu segmentation của baseline deny. Không có `Deny` chuẩn để ghi đè một allow từ policy khác.

Muốn có chính sách tier ưu tiên và deny theo thứ tự, cân nhắc API mở rộng của CNI/cluster đã được hỗ trợ và quản lý riêng. Đừng âm thầm áp dụng semantic của Calico/Cilium GlobalNetworkPolicy vào Kubernetes `NetworkPolicy` chuẩn.

### 14.3. Chỉ apply không chứng minh enforcement

Một manifest có thể:

- Được API server validate và lưu.
- Xuất hiện trong GitOps Sync/Healthy.
- Được liệt kê khi `kubectl get networkpolicies`.

nhưng traffic vẫn không bị chặn nếu **CNI không hỗ trợ hoặc engine đang lỗi**. Security test cần **packet-level behavior** với đường kiểm soát và đối chiếu policy. Audit việc áp dụng API là **bằng chứng control plane**, không phải bằng chứng data plane.

### 14.4. Những nguồn khó cô lập hoàn toàn

Đặc biệt thận trọng với:

- Traffic từ Node nơi Pod chạy, hostNetwork và hệ thống host.
- Kubernetes control plane và kubelet probes.
- NodeLocal DNSCache, metadata endpoint, storage/CSI traffic.
- Pod chạy privileged, quyền hostNetwork/hostPID hoặc volume hostPath.
- NetworkPolicy enforcement trước/sau Service NAT.
- Một số giao thức phi TCP/UDP/SCTP nếu CNI không hỗ trợ policy tương ứng.

Trong các trường hợp đó có thể cần host firewall, cloud security group, egress gateway, admission, Pod Security, network segmentation tầng dưới và kiểm soát workload privilege.

### 14.5. Tên namespace và labels không phải identity bảo đảm

Một attacker có quyền tạo Pod với label tin cậy trong namespace được allow có thể lợi dụng rule dựa trên labels nếu admission/RBAC lỏng lẻo. **Không dựa duy nhất vào `app=frontend` làm xác thực truy cập tới API nhạy cảm.**

Hãy kết hợp segmentation với **authentication/authorization ở tầng dịch vụ**, ServiceAccount identity và khả năng phát hiện traffic bất thường.

## 15. Lab: kiểm chứng ingress/egress isolation với Pod thực

**Lưu ý trước khi bắt đầu:** Lab này có hai tầng xác minh khác nhau:

1. **Tầng API/YAML:** Có thể chạy trên kind mặc định để học selector, resource, policyTypes, dry-run và đọc trạng thái NetworkPolicy. **Không suy ra traffic đã bị chặn**.
2. **Tầng enforcement thực:** Chỉ kết luận các phép thử deny/allow hoạt động khi **cluster lab có CNI/NetworkPolicy engine đã được xác minh hỗ trợ và bật enforcement**. Một kind cluster mặc định có thể không thực thi NetworkPolicy.

Chúng ta **không cài hay thay CNI** trong bài này. Nếu muốn thử enforcement, hãy dùng một cluster **lab/staging riêng đã được đội nền tảng chuẩn bị** với Calico/Cilium/Antrea hoặc implementation hỗ trợ khác; xác minh trước khi áp dụng policy. Không tự thay CNI trên cluster đang phục vụ công việc thật.

### 15.1. Mục tiêu, sơ đồ và tên tài nguyên

Tạo ba loại Pod:

```text
namespace: np-flow-lab

frontend Pod (app=frontend)
    |
    | TCP 8080, Service api hoặc PodIP
    v
api Deployment -> 1 Pod (app=api), HTTP BusyBox
    ^
    |
    | TCP 8080
intruder Pod (app=intruder)

NetworkPolicy ingress chọn app=api
NetworkPolicy egress chọn app=frontend
```

Các bước kiểm tra:

| Giai đoạn | Ingress API | Egress frontend | Từ frontend tới API | Từ intruder tới API |
|---|---|---|---|---|
| A. Chưa có NetworkPolicy | Không isolated | Không isolated | Thành công nếu mạng/app ổn | Thành công nếu mạng/app ổn |
| B. Deny ingress API | Isolated, chưa có allow | Không isolated | Bị chặn nếu CNI enforce | Bị chặn |
| C. Thêm allow frontend ingress | Isolated, allow frontend:8080 | Không isolated | Thành công | Bị chặn |
| D. Deny egress frontend | Isolated, allow frontend:8080 | Isolated, chưa có allow | Bị chặn | Bị chặn |
| E. Thêm allow frontend egress tới API | Isolated, allow frontend:8080 | Isolated, allow API:8080 | Thành công | Bị chặn |
| F. Default deny both namespace | Mọi Pod isolated cả hai chiều | Frontend vẫn có allow Egress+API Ingress | Thành công qua PodIP nếu các allow đúng | Bị chặn |

**Đây là kết quả kỳ vọng trên CNI có enforcement tương thích**, không phải cam kết cho kind mặc định. Các phép thử trực tiếp **Pod IP:8080** để tránh nhầm DNS egress trong giai đoạn deny. Gọi Service DNS là phép thử bổ sung khi đã allow DNS phù hợp.

### 15.2. Preflight cluster và quyền

Yêu cầu:

- `kubectl`, `kind` và container engine nếu tạo kind riêng.
- Image `busybox:1.36` có thể được Node pull.
- Quyền tạo Namespace, Deployment, Pod, Service và NetworkPolicy trong **cluster lab riêng**.
- Thời gian đủ để chờ controller/EndpointSlice/CNI hội tụ; không cần sửa Node/kernel.
- CNI hỗ trợ NetworkPolicy khi muốn kết luận packet đã bị chặn.

Kiểm tra:

```bash
kubectl version --client
kind version
kind get clusters
```

Nếu tên `np-flow-lab` chưa tồn tại và bạn có quyền tạo kind cluster local:

```bash
kind create cluster --name np-flow-lab

kubectl config get-contexts
kubectl --context kind-np-flow-lab cluster-info
kubectl --context kind-np-flow-lab get nodes -o wide
```

Nếu cluster `np-flow-lab` đã tồn tại và không chắc quyền sở hữu, **không xóa hoặc đè lên**. Chọn cluster khác và thay toàn bộ context trong lệnh.

**Đặc biệt:** `kind create cluster` chỉ tạo cluster; nó **không bảo đảm NetworkPolicy enforcement**. Nếu dùng kind mặc định, chỉ thực hành policy CRUD và giải thích tại sao deny không đổi traffic. Muốn thực sự thấy traffic bị chặn, dùng cluster lab với CNI hỗ trợ đã được chuẩn bị; thay `--context kind-np-flow-lab` bằng context cụ thể **sau khi xác minh**. Không chạy lệnh apply thử trên production.

### 15.3. Tạo namespace chuyên dụng

```bash
kubectl --context kind-np-flow-lab get namespace np-flow-lab
```

Chỉ nếu API trả `NotFound` trên cluster thuộc quyền bạn:

```bash
kubectl --context kind-np-flow-lab create namespace np-flow-lab
```

Trên cluster lab có CNI khác, thay context ở tất cả các lệnh. Nếu namespace đã có resource của người khác, chọn tên khác và cập nhật metadata.namespace trong manifest; **không xóa namespace để ép tạo lại**.

### 15.4. Workload lab: Deployment API, Service và hai Pod client

Lưu manifest vào **file local của người học** `np-workloads.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-demo
  namespace: np-flow-lab
  labels:
    app.kubernetes.io/part-of: np-flow-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
        app.kubernetes.io/part-of: np-flow-lab
    spec:
      automountServiceAccountToken: false
      containers:
        - name: api
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www
              printf 'api-demo-ok\n' > /www/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              memory: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: np-flow-lab
  labels:
    app.kubernetes.io/part-of: np-flow-lab
spec:
  type: ClusterIP
  selector:
    app: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  namespace: np-flow-lab
  labels:
    app: frontend
    app.kubernetes.io/part-of: np-flow-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Always
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while true; do sleep 300; done"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: intruder
  namespace: np-flow-lab
  labels:
    app: intruder
    app.kubernetes.io/part-of: np-flow-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Always
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while true; do sleep 300; done"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

**Tại sao dùng HTTP đơn giản?** Để phân biệt kết quả TCP được policy allow hay drop mà không phải triển khai database, TLS, Secret hoặc auth thật. Ứng dụng chỉ trả chuỗi `api-demo-ok`, không có dữ liệu nhạy cảm.

### 15.5. Áp dụng và xem trạng thái workload trước policy

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply --dry-run=server -f np-workloads.yaml -o name

kubectl --context kind-np-flow-lab -n np-flow-lab \
  diff -f np-workloads.yaml

# Chỉ trên cluster/namespace lab đã xác minh:
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply -f np-workloads.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  rollout status deployment/api-demo --timeout=180s

kubectl --context kind-np-flow-lab -n np-flow-lab \
  wait --for=condition=Ready pod/frontend --timeout=120s

kubectl --context kind-np-flow-lab -n np-flow-lab \
  wait --for=condition=Ready pod/intruder --timeout=120s

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get pods,services -o wide
```

`kubectl diff` có thể trả **exit code 1** do có khác biệt, không phải mọi exit code 1 là lỗi kỹ thuật. Dry-run kiểm tra API/admission nhưng **không chứng minh traffic path hoạt động**.

### 15.6. Ghi Pod IP và EndpointSlice

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  get pods -l app=api -o wide

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get pods -l app=api \
  -o jsonpath='{.items[0].status.podIP}{"\n"}'

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get endpointslices -l kubernetes.io/service-name=api
```

Ghi lại **Pod IP thực** của backend, ví dụ `10.244.0.12`. Địa chỉ chỉ minh họa; phải thay bằng IP được lệnh trả về. **Không dùng Service ClusterIP thay Pod IP** trong các phép thử cách ly chính, để tránh phụ thuộc DNS/NAT khi egress bị deny.

### 15.7. Giai đoạn A: chưa có policy, xác minh kết nối cơ sở

Thay `<API_POD_IP>` bằng địa chỉ vừa đọc:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://<API_POD_IP>:8080/

kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec intruder -- wget -T 3 -qO- http://<API_POD_IP>:8080/
```

Kỳ vọng cả hai trả:

```text
api-demo-ok
```

Nếu baseline không thành công, **dừng lab policy enforcement** và kiểm tra Pod IP, readiness, HTTP server, CNI Pod-to-Pod, NetworkPolicy có sẵn và NetworkPolicy engine. Không thể lấy một kết nối vốn đã lỗi trước policy làm bằng chứng default deny hoạt động.

Để phân biệt Service/DNS, có thể thử từ frontend:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://api/
```

Ở giai đoạn A, Service `api` port 80 sẽ chuyển tới Pod 8080 nếu EndpointSlice và dataplane hoạt động. Nhưng **phép thử Pod IP** vẫn là baseline rõ nhất cho các bước chính sách sau.

### 15.8. NetworkPolicy đầu tiên: isolate ingress API

Lưu file local `np-api-deny-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-deny-ingress
  namespace: np-flow-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress: []
```

Áp dụng sau khi xác minh CNI:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply --dry-run=server -f np-api-deny-ingress.yaml -o name

kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply -f np-api-deny-ingress.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get networkpolicies

kubectl --context kind-np-flow-lab -n np-flow-lab \
  describe networkpolicy api-deny-ingress
```

Sau khi CNI hội tụ, tạo **kết nối mới** từ frontend và intruder tới Pod IP:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://<API_POD_IP>:8080/

kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec intruder -- wget -T 3 -qO- http://<API_POD_IP>:8080/
```

**Kỳ vọng trên CNI hỗ trợ enforcement:** cả hai kết nối mới **không được allow** và có thể timeout. **Kỳ vọng trên kind mặc định không enforce:** chúng có thể vẫn trả `api-demo-ok`. Điều đó không làm manifest invalid, mà cho thấy API object **chưa được dataplane thực thi**.

**Không được tuyên bố "đã cấu hình deny production" chỉ vì lệnh apply thành công.**

### 15.9. Giai đoạn C: bổ sung allow ingress chỉ từ frontend

Lưu file `np-api-allow-frontend.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-frontend
  namespace: np-flow-lab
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
```

Áp dụng:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply --dry-run=server -f np-api-allow-frontend.yaml -o name

kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply -f np-api-allow-frontend.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get networkpolicies -o wide
```

Trên CNI thực thi policy, sau hội tụ:

```bash
# Kỳ vọng cho phép:
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://<API_POD_IP>:8080/

# Kỳ vọng bị chặn:
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec intruder -- wget -T 3 -qO- http://<API_POD_IP>:8080/
```

**Giải thích:** cả `api-deny-ingress` và `api-allow-frontend` đều chọn app=api. Policy thứ nhất có tập allow rỗng; policy thứ hai cho phép frontend:8080. **Hợp của hai policy vẫn cho phép frontend**; policy mang tên "deny" không ghi đè policy allow.

Nếu intruder vẫn được kết nối, kiểm tra CNI enforcement, những NetworkPolicy khác có allow rộng, nhãn Pod, thời gian đồng bộ, Node traffic path và kết quả đường thực. Không kết luận chỉ bằng tên policy.

### 15.10. Giai đoạn D: deny egress riêng frontend

Lưu file `np-frontend-deny-egress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-deny-egress
  namespace: np-flow-lab
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress: []
```

Kiểm tra rồi apply:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply --dry-run=server -f np-frontend-deny-egress.yaml -o name

kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply -f np-frontend-deny-egress.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  describe networkpolicy frontend-deny-egress
```

Bây giờ API **vẫn có policy ingress allow frontend**, nhưng **egress của frontend đã bị isolate mà chưa có allow**.

Thử:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://<API_POD_IP>:8080/
```

**Kỳ vọng trên CNI enforce:** kết nối mới không thành công. Đây là bước quan trọng: **ingress của đích cho phép chưa đủ khi egress của nguồn không cho phép**.

Với kind mặc định không enforce, kết nối có thể vẫn thành công; ghi nhận kết quả đúng theo môi trường chứ không tự sửa policy để ép một hành vi giả.

### 15.11. Giai đoạn E: allow egress frontend tới API

Lưu `np-frontend-allow-egress-api.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-allow-egress-api
  namespace: np-flow-lab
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
```

Kiểm tra và apply:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply --dry-run=server -f np-frontend-allow-egress-api.yaml -o name

kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply -f np-frontend-allow-egress-api.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get networkpolicies
```

Thử mới:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://<API_POD_IP>:8080/

kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec intruder -- wget -T 3 -qO- http://<API_POD_IP>:8080/
```

**Trên CNI enforce, kỳ vọng:**

- `frontend → API TCP 8080` thành công vì **egress frontend allow + ingress API allow**.
- `intruder → API TCP 8080` tiếp tục bị chặn vì ingress API không có allow intruder.
- Từ frontend tới đích khác có thể bị chặn do egress-isolated, trừ allow policy khác.

Lúc này ta đã chứng minh **hai chiều độc lập**, đồng thời thấy **allow nhiều policy cộng gộp**.

### 15.12. Giai đoạn F: default deny cả namespace

Đây là phần nâng cao **chỉ trên namespace lab mới được tạo**, đã biết rõ các đối tượng ở trong. Nếu dùng cluster staging nhiều nhóm, bỏ qua hoặc tạo namespace riêng của bạn.

Lưu `np-default-deny-both.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: np-flow-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

Áp dụng:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply --dry-run=server -f np-default-deny-both.yaml -o name

kubectl --context kind-np-flow-lab -n np-flow-lab \
  apply -f np-default-deny-both.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  get networkpolicies
```

Sau giai đoạn F, API, frontend, intruder đều bị cách ly ingress/egress theo baseline. Tuy nhiên **frontend → API TCP 8080 vẫn có thể thành công** trên CNI enforce, vì hai policy allow đã có:

```text
frontend egress:
  default-deny-both   = không allow
  frontend-deny-egress= không allow
  frontend-allow-egress-api = ALLOW app=api TCP 8080

api ingress:
  default-deny-both   = không allow
  api-deny-ingress    = không allow
  api-allow-frontend  = ALLOW app=frontend TCP 8080

Kết quả:
  frontend -> API TCP 8080 được cho phép bởi cả hai hướng
```

Kiểm tra:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://<API_POD_IP>:8080/

kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec intruder -- wget -T 3 -qO- http://<API_POD_IP>:8080/
```

**Kỳ vọng:** frontend thành công, intruder thất bại trên CNI enforce tương thích. Response từ API tới frontend là **traffic trả lời của kết nối được cho phép**, không mặc định cần một rule egress API tới ephemeral port của frontend.

Nếu frontend thất bại ở giai đoạn F, cần kiểm tra policy khác, CNI behavior/connection tracking, Pod label, IP/backend health và thời gian hội tụ. Không mở rộng thành `egress: - {}` hoặc `ingress: - {}` để "làm xanh" bài kiểm tra.

### 15.13. Bài thử DNS sau default deny

Chạy:

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- cat /etc/resolv.conf

kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- nslookup api.np-flow-lab.svc.cluster.local
```

Trên CNI enforce, DNS có thể **timeout** khi egress từ frontend bị giới hạn chỉ tới Pod API TCP 8080 (trừ các ngoại lệ của Node/DNS path). Nếu vẫn thành công, có thể do CNI/NodeLocal DNS, cache, policy khác hoặc cơ chế host; **không kết luận DNS egress đã được allow bởi policy API**.

Nếu cluster đã xác minh CoreDNS Pods với nhãn phù hợp, có thể tạo allow DNS như mẫu ở mục 11 **nhưng thay namespace từ `shop` sang `np-flow-lab`**. Sau đó thử lại DNS và gọi Service:

```bash
# Chỉ thử khi đã cho phép DNS phù hợp và hiểu service NAT path.
kubectl --context kind-np-flow-lab -n np-flow-lab \
  exec frontend -- wget -T 3 -qO- http://api/
```

**Lưu ý:** `http://api/` sử dụng Service port 80, còn direct Pod IP dùng port 8080. Do Service VIP/NAT path khác nhau, nếu direct Pod IP hoạt động còn Service DNS không, cần kiểm tra DNS, EndpointSlice, Service dataplane và semantics NetworkPolicy trên CNI, không coi đây là bằng chứng allow ingress sai ngay.

### 15.14. Hiểu đúng log và exit code

Khi NetworkPolicy chặn traffic, `wget` có thể báo:

```text
wget: download timed out
```

hoặc thông báo khác. Đây **không phải thông báo chính thức duy nhất**; tùy CNI, kernel, network path và version BusyBox, có thể là timeout hoặc failure khác.

**Không nhầm**:

- `Connection refused`: thường TCP có phản hồi RST, ví dụ process không listen.
- `Timeout`: có thể packet bị drop bởi policy/firewall **hoặc** route/Node lỗi.
- `NXDOMAIN`: DNS tên không tồn tại/lookup không đúng, không phải kết nối TCP tới Pod.
- HTTP `403`: thường được server/proxy ứng dụng trả, không phải NetworkPolicy chuẩn tự sinh response HTTP.

Phải so sánh **baseline trước policy**, điều kiện sau policy và log/flow của CNI nếu được phép.

### 15.15. Cách tổng kết kết quả lab

Lập bảng:

| Bước | API ingress-isolated? | frontend egress-isolated? | frontend→API PodIP | intruder→API PodIP | Ghi chú |
|---|---|---|---|---|---|
| A | Không | Không | | | Baseline |
| B | Có | Không | | | Chỉ deny ingress |
| C | Có | Không | | | Allow frontend ingress |
| D | Có | Có | | | Deny frontend egress |
| E | Có | Có | | | Allow frontend egress |
| F | Có | Có | | | Default deny cả namespace, allow vẫn cộng gộp |

Ghi rõ **CNI/phiên bản, loại cluster và context**, không chỉ "PASS/FAIL". Nếu dùng kind mặc định không enforce, hãy ghi:

> Manifest NetworkPolicy được API server chấp nhận; traffic không bị chặn vì chưa xác minh NetworkPolicy enforcement của CNI. Kết quả chỉ xác minh lớp control plane, không xác minh isolation ở dataplane.

Đây là kết luận **đúng và có giá trị**; không cần làm sai cluster để đạt một kỳ vọng giả.

### 15.16. Dọn dẹp có kiểm soát

Chỉ xóa những resource **được tạo bởi lab này**. Trước khi xóa, xác minh context/namespace:

```bash
kubectl --context kind-np-flow-lab cluster-info
kubectl --context kind-np-flow-lab -n np-flow-lab \
  get deployments,pods,services,networkpolicies
```

Xóa theo tên/manifest đã tạo (nếu file tồn tại và thuộc lab của bạn):

```bash
kubectl --context kind-np-flow-lab -n np-flow-lab \
  delete -f np-default-deny-both.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  delete -f np-frontend-allow-egress-api.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  delete -f np-frontend-deny-egress.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  delete -f np-api-allow-frontend.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  delete -f np-api-deny-ingress.yaml

kubectl --context kind-np-flow-lab -n np-flow-lab \
  delete -f np-workloads.yaml
```

Nếu bạn **không thực hiện một bước policy** (ví dụ chỉ chạy giai đoạn A–C), có thể bỏ qua lệnh xóa file chưa tạo; không dùng lựa chọn xóa mọi policy trong namespace của nhóm khác.

Chỉ khi namespace và kind cluster là tài nguyên **riêng của bạn**, không chứa dữ liệu/Pod của người khác:

```bash
kubectl --context kind-np-flow-lab delete namespace np-flow-lab

# Xóa toàn bộ kind cluster chỉ khi chắc chắn đây là cluster lab riêng.
kind delete cluster --name np-flow-lab
```

Lệnh `kind delete cluster` xóa **toàn bộ cluster** có tên tương ứng. Nếu đang làm trên một cluster lab có CNI được nhóm khác chuẩn bị, **không xóa cluster**, chỉ xóa resource/namespace bạn sở hữu theo hướng dẫn vận hành.

### 15.17. Những điều lab chưa chứng minh

Lab dùng Pod IP, TCP và một namespace; nó **chưa** chứng minh:

- Traffic qua NodePort/LoadBalancer, SNAT hay client source IP.
- Cross-namespace policy trong môi trường đa nhóm.
- NodeLocal DNSCache, CNI hostNetwork enforcement.
- IP family IPv6, SCTP hoặc endPort trên plugin thực.
- FQDN filtering, L7 HTTP authorization, mTLS.
- Zero-downtime policy rollout, connection draining và mọi flow hiện hữu.
- Chính sách chống kẻ có quyền sửa labels/NetworkPolicy.

Các trường hợp đó cần test riêng trong môi trường có topology và enforcement phù hợp.

## 16. Troubleshooting: policy không chặn hoặc chặn nhầm traffic

Một request thất bại không chứng minh NetworkPolicy đang chặn, và một manifest tồn tại không chứng minh policy đã được enforcement engine đồng bộ. Điều tra phải tách ba lớp:

1. **Control plane:** NetworkPolicy, Pod labels, namespace labels, spec, các policy cộng gộp.
2. **Data plane:** CNI/enforcement agent, NAT/service routing, Node/host path, flow tables.
3. **Ứng dụng:** Pod readiness, process listening, DNS, TCP/TLS/HTTP, auth, retry/timeout.

### 16.1. Cây chẩn đoán

```mermaid
flowchart TD
    A["Kết nối mới bị lỗi hoặc không bị chặn như kỳ vọng"] --> B["Đúng context, namespace,<br/>Pod nguồn/đích và IP/port?"]
    B --> C{"Baseline PodIP:port<br/>có hoạt động trước policy?"}
    C -->|Không| D["Ứng dụng listen/Ready,<br/>CNI routing, firewall, Service"]
    C -->|Có| E{"CNI có hỗ trợ và<br/>thực thi NetworkPolicy?"}
    E -->|Không hoặc chưa rõ| F["Kiểm tra CNI/agent và<br/>test enforcement trên lab"]
    E -->|Có| G["Kiểm tra spec.podSelector,<br/>policyTypes, all policies"]
    G --> H{"Nguồn egress-isolated?<br/>Đích ingress-isolated?"}
    H --> I["Tính allow set theo từng hướng,<br/>peer AND/OR, ports"]
    I --> J{"Qua PodIP được,<br/>qua Service DNS/VIP lỗi?"}
    J -->|Có| K["DNS egress, EndpointSlice,<br/>SNAT/DNAT, Service dataplane"]
    J -->|Không| L["CNI flow logs, Node/host,<br/>protocol/IP family, conntrack"]
```

Cây quyết định nhằm dẫn dắt điều tra; các nhánh không loại trừ hoàn toàn nhau. Một CNI có thể vừa thiếu enforcement vừa có lỗi routing, hoặc app chỉ lỗi theo một IP family. Ghi rõ bằng chứng và vị trí phép thử.

### 16.2. Bước 1 — Xác minh context và đối tượng

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -o wide --show-labels

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get networkpolicies

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe networkpolicy <POLICY_NAME>
```

Không dùng context ngầm trong script có thể sửa production. Khi chẩn đoán traffic hãy luôn ghi nguồn, đích, namespace, Node, IP family, protocol và **port đích**.

### 16.3. Bước 2 — Đọc đầy đủ tất cả policy chọn Pod

Giả sử API app=api không nhận request, nhưng policy mới có vẻ allow. Hãy xem **tất cả** NetworkPolicy trong namespace của API, không chỉ policy vừa sửa:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get networkpolicies -o yaml

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <API_POD> --show-labels
```

Tính cho **mỗi Pod đang chạy**:

- Policy nào có `spec.podSelector` khớp nhãn Pod?
- Policy nào có `Ingress` hoặc `Egress` trong `policyTypes`?
- Có policy allow-all `ingress: - {}`/`egress: - {}` hay không?
- Những peer nào thực sự khớp nguồn/đích Pod?
- Các rule khác có mở port/cidr rộng hơn intended không?
- Namespace labels có đúng và đáng tin không?

Nếu nguồn ở namespace khác, kiểm tra **cả policy tại namespace nguồn** cho egress, và **policy ở namespace đích** cho ingress; không thể nhìn một phía rồi khẳng định toàn bộ kết nối.

### 16.4. Bước 3 — Kiểm tra nhãn Namespace và Pod thực

```bash
kubectl --context <APPROVED_CONTEXT> \
  get namespaces --show-labels

kubectl --context <APPROVED_CONTEXT> -n <SOURCE_NAMESPACE> \
  get pod <SOURCE_POD> --show-labels

kubectl --context <APPROVED_CONTEXT> -n <DEST_NAMESPACE> \
  get pod <DEST_POD> --show-labels
```

Đừng suy từ nhãn Deployment hiện tại rằng mọi Pod cũ đã nhận nhãn mới. Trong một rollout có thể đồng thời có hai ReplicaSet với labels khác nhau, dẫn tới **một replica được policy bảo vệ nhưng replica khác không**.

Tránh sửa labels production chỉ để làm match policy theo ý muốn mà chưa có review; nó có thể tác động Service selectors, monitoring, admission và scheduler.

### 16.5. Bước 4 — CNI có thật sự enforce?

Xác minh với đội nền tảng và phép thử lab:

| Bằng chứng | Khẳng định được | Chưa khẳng định |
|---|---|---|
| `kubectl get networkpolicy` thấy object | API server đã lưu resource | Kernel dataplane đang chặn packet |
| `kubectl apply` thành công | Manifest hợp lệ theo admission | CNI đã đồng bộ rule trên mọi Node |
| CNI Pods Running | Agent chạy | Policy trên từng đường Node đã enforce chính xác |
| Test baseline OK → deny fail → allow OK | Có bằng chứng enforcement trên đường thử | Mọi Pod/Node/IPv6/NodePort đều được bảo vệ |
| CNI flow/deny logs phù hợp | Gợi ý packet match rule ở điểm quan sát | Không tự chứng minh toàn bộ request path hoàn chỉnh |

Không thử cài agent/CRD hoặc xóa kube-proxy trên production để xác minh. Nếu cluster không có NetworkPolicy engine, việc cần làm là **giải pháp hạ tầng đã được phê duyệt**, không vá YAML app.

### 16.6. Bước 5 — Tách DNS, Pod IP và Service VIP

Từ một client Pod có quyền:

```text
1. DNS resolve:       api.namespace.svc.<cluster-domain>
2. Gọi PodIP:8080:     bypass Service VIP
3. Gọi ClusterIP:80:   bypass DNS, vẫn qua Service routing
4. Gọi Service DNS:    DNS + Service forwarding
```

Mẫu lệnh:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <CLIENT_POD> -- cat /etc/resolv.conf

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <CLIENT_POD> -- nslookup <SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <CLIENT_POD> -- wget -T 3 -qO- http://<POD_IP>:8080/

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  exec <CLIENT_POD> -- wget -T 3 -qO- http://<CLUSTER_IP>:80/
```

Các placeholder là định hướng, không chạy nguyên xi. Nếu ứng dụng TLS yêu cầu hostname/SNI, gọi trực tiếp IP có thể lỗi TLS dù mạng được phép; khi đó cần test protocol đúng để tránh kết luận sai.

### 16.7. Bước 6 — EndpointSlice và app readiness

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get service <SERVICE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -l kubernetes.io/service-name=<SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <BACKEND_POD>
```

Nếu Service selector không khớp Pods, EndpointSlice không có backend; NetworkPolicy không làm Service selector tự match. Nếu Pod `NotReady`, Service dataplane có thể không chọn endpoint, gây lỗi dù policy allow.

### 16.8. Bước 7 — Node traffic, NAT và health checks

Nếu client Pod gọi backend PodIP thành công nhưng traffic từ external LB lỗi:

- Đường LB → NodePort/PodIP có được route không?
- `externalTrafficPolicy` là Cluster hay Local?
- Backend thấy source IP nào sau SNAT/NAT?
- CNI áp dụng policy trước/sau NAT ở hook nào?
- Health check có xuất phát từ Node/host network không?
- Có firewall/security group/NetworkPolicy host endpoint riêng không?

**Không tự tạo `ipBlock: 0.0.0.0/0` để "cho LB vào"**. Bạn có thể mở quá rộng hoặc vẫn không khớp source vì NAT.

### 16.9. Lệnh chẩn đoán quyền tối thiểu

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  auth can-i get networkpolicies

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  auth can-i create networkpolicies

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  auth can-i get pods
```

Kết quả `auth can-i` phản ánh authorization theo context tại thời điểm kiểm tra; admission vẫn có thể chặn một thao tác dù RBAC cho phép. Khi thiếu quyền, chuyển yêu cầu tới owner; không tự dùng cluster-admin hoặc exec vào Pod chứa Secret để thử.

### 16.10. Bảng lỗi và nguyên nhân thường gặp

| Triệu chứng | Nguyên nhân cần ưu tiên xem | Hướng xử lý |
|---|---|---|
| API nhận NetworkPolicy nhưng intruder vẫn kết nối | CNI không enforce hoặc policy không chọn API | Xem CNI/selector/tất cả allow policy |
| Frontend bị chặn dù ingress API allow frontend | Frontend egress-isolated hoặc mismatch peer | Xem egress policy nguồn, Pod labels |
| App timeout DNS sau default deny egress | Thiếu allow resolver UDP/TCP 53 | Kiểm tra resolv.conf, CoreDNS/NodeLocal DNS, CNI |
| API Service DNS lỗi nhưng Pod IP hoạt động | DNS hoặc Service dataplane/NAT/policy path | Test tên, ClusterIP, EndpointSlice |
| Cùng policy nhưng một replica truy cập được, một replica không | Labels Pod khác nhau, Node/CNI sync khác | So sánh ReplicaSet/Pod labels, Node, agent |
| Namespace selector không khớp | Namespace label thiếu hoặc sai | Xem namespaces --show-labels |
| Rule "frontend trong team A" cho phép quá rộng | Tách namespaceSelector và podSelector thành hai peer OR | Đặt cả hai trong một peer |
| Rule ingress port 80 không cho tới Pod 8080 | Service port vs targetPort và NAT semantics | Xem ports/EndpointSlice, test backend |
| Kết nối mới bị chặn, kết nối TCP cũ vẫn chạy | Connection tracking/flow state còn tồn tại | Tạo kết nối mới, xem plugin behavior |
| Egress tới SaaS IP lúc được lúc không | SaaS IP/CDN thay đổi, CIDR không phủ hết | Dùng kiến trúc egress phù hợp, cập nhật IPAM |
| Allow DNS tới CoreDNS Pod labels nhưng query vẫn lỗi | NodeLocal DNSCache / resolver khác | Kiểm tra nameserver trong Pod và policy path |
| HTTP 403 dù policy allow TCP | App/Gateway auth policy | Xem HTTP/auth logs, không quy cho L3/L4 |
| NodePort vào được nhưng PodIP trực tiếp bị chặn | Khác NAT/source/host path hoặc LB policy | Test có kiểm soát từng đường, xem CNI |
| UDP hoạt động nhưng TCP DNS fallback fail | Chỉ allow UDP 53 | Cân nhắc cả TCP 53 tới resolver |
| Một CNI hỗ trợ policy nhưng rule không áp dụng trên hostNetwork | Host networking limitations | Sử dụng host firewall/policy engine phù hợp |
| Sau GitOps deploy policy biến mất | Reconciliation/ownership/manifest drift | Xem desired state, audit, controller ownership |

### 16.11. Tại sao không nên "nới hết" khi sự cố?

Sửa thành:

```yaml
ingress:
  - {}
egress:
  - {}
```

có thể làm traffic phục hồi, nhưng **vô hiệu hóa ý nghĩa phân vùng mạng**. Trong production, nếu buộc phải giảm policy để phục hồi dịch vụ, đó là thay đổi security có rủi ro và phải có approval, giới hạn thời gian, audit, monitoring cùng kế hoạch quay lại least privilege.

Đường xử lý ưu tiên là **xác định chính xác peer/port bị thiếu** và bổ sung rule tối thiểu, không mở toàn bộ namespace chỉ vì một request timeout.

## 17. Runbook triển khai NetworkPolicy trong môi trường thật

NetworkPolicy là một thay đổi mạng có thể ảnh hưởng nhiều workload cùng lúc. Chuyển từ "mọi Pod tự nói chuyện được" sang default-deny cần được tổ chức như một **thay đổi hạ tầng và bảo mật có điểm dừng rõ ràng**, không phải một thao tác YAML vô hại.

### 17.1. Giai đoạn 0 — Kiểm kê và phân quyền

Trước khi chỉnh:

1. Xác minh **cluster context, namespace, owner và môi trường**.
2. Xác định CNI/NetworkPolicy engine đang chạy và semantics thực thi.
3. Ghi lại labels của Pods, Deployments, StatefulSets và Namespaces liên quan.
4. Vẽ đồ thị **nguồn → đích → protocol/port** cho traffic hiện tại và bắt buộc.
5. Ghi rõ các endpoint bên ngoài: database managed, SaaS API, artifact registry, telemetry.
6. Kiểm kê DNS resolver, NodeLocal DNSCache, service mesh/control plane, token provider.
7. Xem traffic do kubelet probes, LB health checks, Node/hostNetwork thành phần phát.
8. Tính đến CronJob/Job, autoscaling, rolling upgrade, Pod mới với labels mới.
9. Xác định ai được sửa Pod/Namespace labels và NetworkPolicies; áp dụng RBAC/admission.
10. Chuẩn bị test từ **client Pod đại diện** và cách rollback policy qua GitOps.

Một namespace có mười microservice nhưng chưa có service dependency map **không nên bị default-deny cả hai chiều một cách đột ngột**.

### 17.2. Giai đoạn 1 — Thiết kế ma trận allow tối thiểu

Ví dụ:

| Nguồn | Đích | Protocol/port | Bắt buộc? | Bằng chứng nhu cầu |
|---|---|---|---|---|
| storefront frontend | orders-api | TCP 8080 | Có | API request trực tiếp |
| orders-api | managed database | TCP 5432 | Có | Connection pool DB |
| orders-api | CoreDNS/NodeLocal resolver | UDP/TCP 53 | Có nếu dùng DNS | Resolver config trong Pod |
| observability scraper | orders-api metrics | TCP 9090 | Có theo vận hành | Prometheus scrape config |
| orders-api | external payment API | TCP 443 tới đích đã duyệt | Có khi xử lý thanh toán | Egress inventory |
| debug unknown | orders-api | TCP 8080 | Không | Không có nhu cầu được duyệt |
| orders-api | mọi Internet | Any | Không | Least privilege |

Đừng chèn policy cho phép `0.0.0.0/0` để "đỡ cần quản lý" nếu mục tiêu là hạn chế egress. Phải xem yêu cầu vận hành thực tế, không quá siết khiến hệ thống mất telemetry, DNS, chứng chỉ hoặc làm mới token.

### 17.3. Giai đoạn 2 — Bắt đầu với một workload canary

Thay vì áp dụng `podSelector: {}` cho cả namespace:

1. Chọn một Deployment stateless rủi ro thấp ở staging.
2. Đảm bảo Pod template có nhãn riêng ổn định, ví dụ `app=orders-api` và label canary khi phù hợp.
3. Viết allow ingress/egress tối thiểu theo dependency map.
4. Áp dụng policy cách ly **chỉ Pod canary** và kiểm tra kết nối mới.
5. Thử cả traffic được phép lẫn không được phép.
6. Quan sát HTTP error rate, latency, DNS failures, retry, Pod readiness, restart.
7. Mở rộng theo số replica/namespace khi kết quả ổn định.

**Cảnh báo:** Nếu policy chọn theo label canary nhưng user có thể thay nhãn, không coi đó là ranh giới bảo mật vĩnh viễn. Canary ở đây là phương án giảm blast radius khi rollout, không thay thế RBAC/admission.

### 17.4. Giai đoạn 3 — Chuẩn bị allow trước rồi mới isolate

Để giảm downtime, một cách tiếp cận là:

1. Tạo các **allow policies** với peer/port phù hợp cho workload mục tiêu.
2. Xác minh selector chính xác, không mở rộng quá mức.
3. Tạo policy `Ingress`/`Egress` cách ly theo kế hoạch.
4. Kiểm thử ngay sau khi policy được CNI đồng bộ.

**Nhưng** khi một NetworkPolicy có `policyTypes: [Ingress]` và chứa allow rule, nó **đã làm Pod ingress-isolated** cho chiều đó, không phải chờ default deny xuất hiện. Tạo allow policy từ trước có thể **thay đổi traffic ngay lập tức** bằng cách loại bỏ những nguồn chưa được liệt kê.

Vì vậy quy trình **không thể giả định apply allow trước là no-op**. Cần staging test/traffic inventory/canary và chuẩn bị đủ allow set từ thời điểm policy đầu tiên chọn Pod. Một số CNI có audit/dry-run mode mở rộng, nhưng không phải tính năng chuẩn của Kubernetes NetworkPolicy; nếu dùng, đọc tài liệu implementation và test thật.

### 17.5. Giai đoạn 4 — Deploy qua manifest review/GitOps

Các bước ví dụ, **chỉ thực hiện trong context đã được phê duyệt**:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get networkpolicies -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --show-labels -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply --dry-run=server -f approved-networkpolicy.yaml -o name

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  diff -f approved-networkpolicy.yaml

# Chỉ sau change approval:
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  apply -f approved-networkpolicy.yaml
```

`kubectl diff` có thể trả exit code 1 khi có khác biệt; dry-run chỉ kiểm tra admission/schema, **không thử packet path**. Với GitOps, bảo đảm manifest trong source of truth được cập nhật, tránh operator sửa tay rồi bị controller tự đảo ngược.

### 17.6. Giai đoạn 5 — Test cả positive và negative

Không chỉ kiểm tra request **được cho phép**:

- **Positive test:** frontend kết nối API TCP 8080 thành công.
- **Negative test:** intruder/namespace không được phép **không** kết nối API được.
- **Wrong-port test:** frontend không truy cập port không được cấp.
- **Egress test:** API gọi DB/DNS đúng, nhưng không gọi đích ngoài không được phép.
- **Cross-namespace test:** namespace team khác không vượt được ranh giới.
- **Service path test:** gọi PodIP và Service DNS/VIP, phân biệt NAT/DNS path.
- **Rollout test:** Pod mới có nhãn mới/Node mới vẫn chịu policy đúng.

**Không** chạy negative test tới production dữ liệu nhạy cảm bằng những request gây thay đổi business state. Dùng endpoint test/health chỉ đọc và quyền kiểm thử được duyệt.

### 17.7. Giai đoạn 6 — Theo dõi và audit

Đo:

- NetworkPolicy enforcement/flow drop metrics nếu CNI cung cấp.
- DNS timeout, lookup latency/error.
- Request timeout/5xx, connection reset và retry rate.
- Deployment Ready/Available, Pod restart, HPA scale events.
- Cross-node/zone connectivity và endpoints/Service data path.
- CNI agent health, policy sync/reconcile errors.
- Change audit của Pod/Namespace labels, policy create/update/delete.

**Không mặc định Kubernetes có sẵn một metric chuẩn `networkpolicy_denied_total`**; tên metric và tracing tùy plugin. Dữ liệu flow có thể chứa IP hoặc metadata nội bộ, cần kiểm soát truy cập/retention.

### 17.8. Giai đoạn 7 — Rollback an toàn

Nếu policy gây outage:

1. Xác định policy/version gây thay đổi và scope Pod thực tế.
2. Nếu đủ thời gian và an toàn, sửa **rule cụ thể bị thiếu** trong manifest.
3. Nếu cần rollback để phục hồi dịch vụ, dùng phiên bản policy trước đã được duyệt; ghi audit security impact.
4. Kiểm thử lưu lượng được phép/không được phép sau rollback.
5. Điều tra vì sao traffic dependency bị bỏ sót, cập nhật test/inventory.

**Xóa policy không luôn đồng nghĩa traffic bị chặn trở lại**: nếu không còn policy nào chọn Pod cho chiều tương ứng, nó trở về trạng thái **non-isolated** theo NetworkPolicy chuẩn. Một rollback thiếu kế hoạch có thể mở rộng bề mặt truy cập.

Ngược lại, nếu còn policy khác chọn Pod và allow set hẹp, xóa một allow policy có thể **siết** traffic hơn. Hãy tính lại **union** trước khi xóa.

### 17.9. Checklist Go/No-go

| Mục kiểm tra | Go khi | No-go khi |
|---|---|---|
| CNI | Enforcement được xác minh trên đường tương tự production | Chỉ thấy API object, không có traffic test |
| Traffic inventory | Có nguồn/đích/protocol/port và owner rõ | Không biết DNS/DB/telemetry dependencies |
| Selector | Pod/Namespace labels ổn định, được kiểm soát | User có thể tự gắn nhãn trusted tùy ý |
| Allow rules | Không mở rộng quá mức, không thiếu dependency cốt lõi | Một rule trống `- {}` vô tình allow all |
| Test plan | Positive/negative, PodIP, DNS/Service, cross-namespace | Chỉ có một lần curl thành công |
| Observability | Có metric/log/error rate và đầu mối ứng cứu | Không xem được CNI drop/Pod readiness |
| Rollback | Biết tác động khi remove/restore policy; GitOps đồng bộ | Định xóa mọi policy trong namespace |
| Phạm vi | Canary/staging trước, change approved | Default deny toàn production chưa inventory |

### 17.10. Policy như code và kiểm thử lâu dài

Khi app version mới thêm dependency external, NetworkPolicy hiện hữu có thể khiến bản mới rollout lỗi dù code hợp lệ. Vì vậy:

- Cập nhật dependency map và policy **cùng thay đổi ứng dụng**.
- Viết integration test chứng minh các đường traffic thiết yếu hoạt động.
- Dùng linter/manifest validation và review logic selectors.
- Kiểm thử policy trên staging CNI giống production nhất có thể.
- Phát hiện drift giữa GitOps desired state và live policy labels.
- Duy trì tài liệu ownership, exception và ngày hết hạn của allow tạm thời.

Đây là cách biến NetworkPolicy thành một phần của **trạng thái mong muốn** thay vì firewall rules sửa tay không truy nguyên được.

## 18. Những tình huống thực tế cần phân tích

### 18.1. Tình huống A — Ingress API đã allow nhưng frontend vẫn timeout

Trong namespace `shop` có:

```text
Policy api-from-frontend:
  chọn API, Ingress, allow frontend TCP 8080

Policy frontend-default-deny-egress:
  chọn frontend, Egress, egress=[]
```

Frontend gọi trực tiếp API PodIP:8080 bị timeout.

**Giải thích:** API ingress đã allow, nhưng frontend **egress-isolated** và không có rule cho kết nối này. Muốn phục hồi đúng:

1. Xem tổng policy chọn frontend cho Egress.
2. Thêm allow `to: podSelector app=api` TCP 8080 **trong namespace frontend**.
3. Tạo kết nối mới và kiểm tra cả hai hướng.

**Không cần** tạo ingress policy thứ hai allow-all cho API; điều đó làm rộng quyền đích nhưng không giải quyết egress đúng cách.

### 18.2. Tình huống B — Một NetworkPolicy tên deny nhưng intruder vẫn vào được

Hai policy cùng chọn API:

```yaml
# Policy A
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress: []

---
# Policy B
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - {}
```

**Giải thích:** Policy B chứa một rule ingress **không giới hạn**, cho phép mọi inbound thuộc phạm vi NetworkPolicy. Policy A không ghi đè nó.

**Hướng xử lý:** xác định owner và nguyên nhân policy B, review tác động trước khi thay/xóa. Nếu chỉ cần frontend:8080, sửa policy B thành allow hẹp và kiểm thử. Không thêm thêm một policy "super-deny" với tên nghe có vẻ ưu tiên hơn.

### 18.3. Tình huống C — Cross-namespace mở rộng quá mức do YAML indentation

Mục tiêu: chỉ frontend Pods trong namespace có nhãn `team=storefront` được gọi API.

YAML đang có:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        team: storefront
  - podSelector:
      matchLabels:
        app: frontend
```

Đây là **OR**:

```text
Mọi Pod ở namespace team=storefront
OR
frontend Pod cùng namespace chứa policy
```

Điều này cho phép nhiều nguồn hơn yêu cầu. Sửa **cả hai selector vào cùng một peer**:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        team: storefront
    podSelector:
      matchLabels:
        app: frontend
```

Và kiểm tra ai được phép sửa nhãn `team=storefront`/`app=frontend` để tránh giả mạo trust.

### 18.4. Tình huống D — Default deny egress làm toàn bộ app lỗi DNS

Một nhóm áp dụng:

```yaml
spec:
  podSelector: {}
  policyTypes: [Egress]
  egress: []
```

Sau đó API báo `UnknownHostException` hoặc `no such host`.

**Phân tích:**

- DNS là **egress** của Pod, đã bị isolate.
- Trước khi gọi database, client cần resolver.
- `/etc/resolv.conf` có thể trỏ CoreDNS Service IP hoặc NodeLocal DNSCache.
- Rule allow DNS cần hướng tới **resolver thực tế** với UDP/TCP 53 theo đường enforcement.

Không giải quyết bằng `egress: - {}` trừ khi có phê duyệt mở mọi egress tạm thời và runbook quay về least privilege.

### 18.5. Tình huống E — Policy có app selector nhưng rollout mới vượt qua

Trước:

```text
Deployment app=payments
NetworkPolicy podSelector app=payments
```

Sau khi đổi template:

```text
New Pods app=payments-v2
NetworkPolicy vẫn chọn app=payments
```

Các Pod mới có thể **không còn bị policy này chọn**, làm thay đổi trạng thái isolation. Nếu không có policy khác, traffic có thể rộng hơn ý muốn.

Đây là lý do labels dùng cho NetworkPolicy nên là **hợp đồng ổn định và được review cùng workload**. Hãy kiểm tra Pod labels thực qua các ReplicaSet khi rollout, không suy từ labels của Deployment object.

### 18.6. Tình huống F — Traffic từ Node vẫn vào được dù default deny

Trong cluster có ingress default deny cho API, nhưng một health check phát từ Node vẫn nhận response.

Điều này **không nhất thiết chứng minh NetworkPolicy bị bỏ qua**. Một số đường từ Node chạy Pod hoặc hostNetwork traffic có semantics/ngoại lệ tùy CNI. Phải kiểm tra:

- Nguồn thực là Node, Pod bình thường hay hostNetwork Pod?
- Kubelet probe, LB health check hoặc sidecar proxy có đường gì?
- CNI/enforcement engine có host policy riêng không?
- Policy intended đang bảo vệ traffic giữa Pods, không phải mọi host traffic?

Nếu muốn chặn/tin cậy Node origin traffic, cần host firewall/Node policy/admission phù hợp và runbook của đội nền tảng.

### 18.7. Tình huống G — Gọi Pod IP được, gọi Service ClusterIP lỗi

Frontend có egress allow Pod `app=orders-api` TCP 8080 và API ingress allow frontend TCP 8080. Kết nối trực tiếp PodIP:8080 thành công. Nhưng gọi `orders-api.shop.svc:80` lỗi.

Các khả năng:

- Chưa allow DNS egress tới resolver thực.
- Service selector/EndpointSlice/targetPort sai.
- CNI thực thi NetworkPolicy ở đường Service VIP/NAT khác đường direct Pod.
- Cluster Service dataplane/kube-proxy replacement đang lỗi.
- Ứng dụng yêu cầu Host/TLS khác khi gọi qua tên Service.

**Không kết luận policy Pod selector sai** nếu direct path đã chứng minh frontend→backend có thể được allow. Tách DNS, ClusterIP, PodIP, targetPort và dataplane để khoanh vùng.

### 18.8. Tình huống H — Rule ipBlock cho client public không hoạt động

Một API sau Service LoadBalancer có NetworkPolicy ingress:

```yaml
from:
  - ipBlock:
      cidr: 198.51.100.0/24
```

Nhưng client thuộc CIDR này vẫn bị chặn hoặc source khác lại vào được.

Kiểm tra:

- External LB đang proxy/SNAT hay passthrough?
- `externalTrafficPolicy` là Cluster hay Local?
- Backend/CNI nhìn client IP hay Node/LB IP?
- NetworkPolicy áp dụng trước/sau NAT?
- Có hostNetwork/Node path ngoại lệ?
- Cloud firewall và allowlist tại LB có enforce đúng không?

**Không mở thêm `0.0.0.0/0` để che giấu vấn đề**. Với public ingress, ACL/rate-limit/TLS/auth ở LB/Gateway thường đáng tin và rõ trách nhiệm hơn một ipBlock dựa trên source IP có thể bị NAT.

### 18.9. Tình huống I — Một CNI chấp nhận policy nhưng không enforce

Trên kind lab mặc định, NetworkPolicy default deny được API server lưu, nhưng intruder vẫn kết nối API.

Kết luận đúng **chưa phải policy YAML sai**. Cần xác minh CNI có hỗ trợ Kubernetes NetworkPolicy hay không. Nếu không, behavior là điều có thể dự kiến. Để học enforcement, dùng lab được chuẩn bị với CNI hỗ trợ.

Không chạy lệnh xóa CNI hiện tại, cài plugin khác hoặc đổi kube-proxy ngay trên cluster dùng chung. **NetworkPolicy là hợp đồng giữa API và dataplane**.

### 18.10. Tình huống J — Một policy allow metrics mở luôn HTTP

Policy:

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            app: frontend
      - podSelector:
          matchLabels:
            app: monitoring
    ports:
      - port: 8080
        protocol: TCP
      - port: 9090
        protocol: TCP
```

Nhóm kỳ vọng frontend chỉ 8080, monitoring chỉ 9090, nhưng thật ra **cả hai nguồn đều được allow cả hai cổng**.

Sửa thành **hai ingress rules**, mỗi rule ghép peer tương ứng với port riêng. Đây là ví dụ điển hình của việc **OR trong peers, OR trong ports, AND giữa hai tập**, dễ tạo tích Descartes nếu gộp không chủ đích.

### 18.11. Tình huống K — Một gRPC connection cũ còn hoạt động sau siết policy

Operator thêm egress deny, nhưng một gRPC channel được mở từ trước vẫn tiếp tục truyền data trong thời gian ngắn.

Điều này có thể do **flow/conntrack state** hoặc cách CNI xử lý connection đang tồn tại. Không dùng kết nối cũ làm bằng chứng policy không enforce. Hãy:

1. Kiểm tra policy/agent health.
2. Tạo **kết nối mới** từ Pod nguồn sau khi rules hội tụ.
3. Kiểm tra CNI flow logs nếu có và theo quyền.
4. Đánh giá ảnh hưởng nếu muốn hủy session hiện hành — đó là thao tác vận hành cần phê duyệt.

### 18.12. Tình huống L — Service mesh rollout thất bại sau deny egress

App có sidecar proxy và certificate rotation. Sau khi chỉ allow egress tới database, các Pod mới Ready chậm hoặc mất mTLS certificate.

Nguyên nhân có thể là policy đã chặn:

- Mesh control-plane/identity issuer.
- DNS hoặc xDS/service discovery.
- Certificate refresh/secret manager.
- Telemetry endpoint.

Cần vẽ **luồng thực của Pod có sidecar**, không chỉ luồng business trong source code. Nhưng không nên mở mọi egress để "cho mesh hoạt động"; thêm allow chính xác và xác minh.

### 18.13. Tình huống M — Egress tới Internet có vẻ bị chặn nhưng host vẫn ra ngoài được

NetworkPolicy chọn Pod egress-deny. Một process chạy trên Node host vẫn gọi Internet thành công.

**Không mâu thuẫn:** NetworkPolicy chọn Pod, không mặc định chặn mọi traffic của Node. Nếu yêu cầu toàn bộ Node egress restriction, cần firewall/VPC ACL/host networking policy tương ứng.

### 18.14. Tình huống N — Sao chép một policy giữa các cluster làm lỗi sản phẩm

Cluster A dùng CoreDNS Pods ở `kube-system` với label `k8s-app=kube-dns`. Cluster B dùng NodeLocal DNSCache, resolver IP khác và CNI có đường enforcement khác.

Sao chép nguyên policy egress DNS của cluster A sang B không bảo đảm DNS hoạt động. Cần:

- Kiểm tra CNI implementation và version.
- Kiểm tra resolver trong từng Pod.
- Xem CoreDNS/NodeLocal DNS/host path thực.
- Thử PodIP/Service VIP và DNS queries mới.
- Quản lý policy bằng template có biến theo môi trường và có test.

**Portable API không bảo đảm một manifest DNS/host-network cụ thể portable qua mọi topology**.

## 19. Những nhầm lẫn thường gặp

**Sai:** “NetworkPolicy ingress là Kubernetes Ingress dành cho HTTP từ Internet.”  
**Đúng:** Ingress trong NetworkPolicy là **traffic đi vào Pod**, kể cả từ Pod khác cùng namespace.

**Sai:** “NetworkPolicy egress là response từ một request ingress.”  
**Đúng:** Egress là **traffic khởi phát từ Pod được policy chọn đi ra ngoài**; response của kết nối được phép có semantics theo connection tracking, không đồng nghĩa một kết nối mới.

**Sai:** “Một Pod phải có cả ingress và egress policy mới bị cách ly.”  
**Đúng:** Hai chiều **độc lập**; chỉ cần policy chọn Pod và chiều Ingress tương ứng là Pod ingress-isolated, tương tự cho Egress.

**Sai:** “Chỉ cần viết `kind: NetworkPolicy` là Pod bị chặn mọi traffic.”  
**Đúng:** Tác dụng phụ thuộc `podSelector`, `policyTypes`, allow rules và **CNI enforcement**.

**Sai:** “Chính sách có tên `default-deny` luôn thắng những allow policies khác.”  
**Đúng:** NetworkPolicy chuẩn **cộng gộp allow**, không có deny priority theo tên hoặc thứ tự.

**Sai:** “`ingress: []` và `ingress: - {}` đều nghĩa là deny.”  
**Đúng:** `[]` không có rule allow; `- {}` là một rule allow không hạn chế.

**Sai:** “`podSelector: {}` ở cấp policy chọn mọi Pod trên mọi namespace.”  
**Đúng:** Nó chỉ chọn **mọi Pod trong namespace chứa policy**.

**Sai:** “`podSelector` trong `from` không giới hạn namespace.”  
**Đúng:** Nếu không có `namespaceSelector` cùng peer, nó chọn Pods **cùng namespace với NetworkPolicy**.

**Sai:** “Hai peer riêng, một namespaceSelector và một podSelector, nghĩa là AND.”  
**Đúng:** Hai peer là **OR**; muốn AND phải đặt hai selector **trong cùng một peer**.

**Sai:** “Một rule có frontend/monitoring và ports 8080/9090 sẽ ghép từng nguồn với cổng tương ứng.”  
**Đúng:** Mỗi nguồn có thể match từng port; cần **hai rule riêng** để giới hạn cặp peer/port.

**Sai:** “Ingress allow frontend đồng nghĩa frontend chỉ được gọi API.”  
**Đúng:** Nó chỉ giới hạn inbound **API**; muốn hạn chế outbound frontend phải thêm **egress policy chọn frontend**.

**Sai:** “Chỉ allow egress tới DB là đủ ngay cả khi DB bị ingress-isolated.”  
**Đúng:** Khi cả hai chiều liên quan bị cách ly, **egress nguồn và ingress đích** đều phải allow.

**Sai:** “Policy default deny egress không ảnh hưởng DNS.”  
**Đúng:** DNS query là traffic outbound; cần allow resolver phù hợp, đôi khi cả UDP/TCP 53.

**Sai:** “Cho CoreDNS Pods là luôn đủ trên mọi cluster.”  
**Đúng:** NodeLocal DNSCache/resolver/Service NAT/CNI semantics khác nhau; phải kiểm tra thực.

**Sai:** “NetworkPolicy có field serviceSelector hoặc FQDN domain mặc định.”  
**Đúng:** API chuẩn tập trung vào Pod/Namespace selectors, ipBlock, protocol/port; những tính năng khác là extension/provider-specific.

**Sai:** “Allow ipBlock tới ClusterIP luôn hoạt động như một Service selector.”  
**Đúng:** NAT/enforcement order có thể khác; chọn backend Pods theo labels thường phù hợp hơn cho traffic nội bộ.

**Sai:** “NetworkPolicy luôn nhìn source IP khách hàng thật sau LoadBalancer.”  
**Đúng:** LB/Node có thể SNAT; `externalTrafficPolicy` và dataplane có ảnh hưởng, cần test.

**Sai:** “NetworkPolicy chuẩn bảo vệ mọi hostNetwork, Node và Kubernetes control-plane traffic như nhau.”  
**Đúng:** Có ngoại lệ và khác biệt implementation; cần host firewall/Node policy bổ sung.

**Sai:** “Có NetworkPolicy object nghĩa là packet đã bị chặn.”  
**Đúng:** API chỉ lưu desired state; CNI/NetworkPolicy engine phải enforce trong dataplane.

**Sai:** “Lỗi HTTP 403 chứng minh NetworkPolicy đang từ chối.”  
**Đúng:** HTTP 403 thường do app/proxy/auth; NetworkPolicy L3/L4 thường drop/không có HTTP response.

**Sai:** “Không ai có thể giả nhãn `app=frontend` nên policy là xác thực người dùng.”  
**Đúng:** Label cần RBAC/admission bảo vệ; ứng dụng vẫn cần authn/authz.

**Sai:** “Thêm allow policy trước default deny không ảnh hưởng traffic.”  
**Đúng:** Allow policy chọn Pod cho chiều tương ứng **cũng kích hoạt isolation theo chiều đó**; những traffic không match rule có thể bị chặn ngay.

**Sai:** “Xóa policy để rollback luôn giúp an toàn hơn.”  
**Đúng:** Có thể làm Pod trở về non-isolated và **mở rộng truy cập**; phải review tổng allow set khi rollback.

## 20. Câu hỏi và bài tập

### Bài 1 — Giải thích hai chiều

Pod A gọi TCP tới Pod B. Cả A và B đều có NetworkPolicy:

```text
A: egress-isolated
B: ingress-isolated
```

Hãy trả lời:

1. Cần allow ở những policy nào để **mở kết nối mới** từ A tới B?
2. Nếu A allow egress nhưng B deny ingress, điều gì xảy ra?
3. Nếu B allow ingress nhưng A deny egress, điều gì xảy ra?
4. Vì sao traffic response của một kết nối được phép không đơn giản là một request outbound mới cần whitelist source port ngẫu nhiên?

### Bài 2 — Xác định trạng thái isolation

Trong namespace `payments` có bốn Pod:

```text
Pod api          labels app=api
Pod frontend     labels app=frontend
Pod worker       labels app=worker
Pod debug        labels app=debug
```

Policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: ingress-api
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress: []
```

Hãy lập bảng cho mỗi Pod: ingress-isolated? egress-isolated? Nếu thêm policy egress chọn frontend, trạng thái nào thay đổi?

**Gợi ý:** Policy chọn **API**, không tự chọn frontend chỉ vì frontend là nguồn request.

### Bài 3 — Quy tắc defaulting của policyTypes

So sánh:

```yaml
# A: chỉ Ingress tường minh
spec:
  podSelector: {}
  policyTypes: [Ingress]
  ingress: []

# B: chỉ Egress tường minh
spec:
  podSelector: {}
  policyTypes: [Egress]
  egress: []

# C: cả hai tường minh
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
```

Hãy chỉ ra chiều isolation của A/B/C. Vì sao không nên để trống `policyTypes` khi thiết kế default deny egress cho một namespace production?

### Bài 4 — Bẫy danh sách rỗng

Đoạn nào deny-all ingress? Đoạn nào allow-all ingress?

```yaml
# A
ingress: []

# B
ingress:
  - {}

# C
ingress:
  - ports:
      - protocol: TCP
        port: 8080
```

Giải thích tại sao C **không** giới hạn source peer, và vì sao quy tắc của cả ba phải được đọc **cùng policyTypes/podSelector**.

### Bài 5 — Tính union của hai NetworkPolicy

Hai policy chọn `app=api`:

```text
Policy A: allow app=frontend TCP 8080
Policy B: allow app=monitoring TCP 9090
```

Hãy đánh dấu traffic nào được NetworkPolicy ingress allow:

| Nguồn | Port | Allow? |
|---|---:|---|
| frontend | 8080 | ? |
| frontend | 9090 | ? |
| monitoring | 8080 | ? |
| monitoring | 9090 | ? |
| unknown | 8080 | ? |

Nếu thêm policy ingress=[] chọn API, bảng có đổi không? Vì sao?

### Bài 6 — OR vs AND trong peer

Tìm lỗi logic:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        team: security
  - podSelector:
      matchLabels:
        app: scanner
```

Yêu cầu là "chỉ scanner Pods ở namespace team=security". Viết lại YAML đúng. Giải thích **vì sao hai dấu '-' dưới from tạo OR** và việc chuyển selector vào cùng peer tạo AND.

### Bài 7 — Cross-namespace policy

Có:

```text
namespace frontend-team: Pods app=web
namespace orders-team: Pods app=orders-api
```

Hãy viết **hai NetworkPolicy**:

1. Trong `orders-team`: ingress chỉ cho frontend-team app=web vào TCP 8080.
2. Trong `frontend-team`: egress chỉ cho app=web gọi orders-team app=orders-api TCP 8080.

Nhớ khai báo namespaceSelector và podSelector **trong cùng peer**. Nếu Pod frontend còn cần DNS, cần thêm gì?

### Bài 8 — Chỉ mở đúng cổng

API có HTTP port 8080 và metrics port 9090. Frontend chỉ được gọi HTTP; monitoring chỉ được scrape metrics. Hãy viết hai ingress rules (không dùng một rule với hai nguồn/hai cổng gây mở rộng).

Đọc lại Service port 80/targetPort 8080, rồi giải thích vì sao không thể chỉ nhìn port Service khi kiểm tra NetworkPolicy ingress backend.

### Bài 9 — DNS egress

Một Pod bị egress-isolated và chỉ allow DB TCP 5432. App báo `UnknownHostException`.

1. Pod đang truy vấn DNS server ở đâu?
2. `/etc/resolv.conf` cho biết gì?
3. Vì sao thường cần cả UDP/TCP 53?
4. Khi nào mẫu chọn `kube-system`/`k8s-app=kube-dns` có thể không đủ?
5. Cách kiểm tra xem lỗi nằm ở DNS hay TCP connection tới DB?

### Bài 10 — ipBlock và NAT

Một Service LoadBalancer chuyển traffic tới Pod; Pod NetworkPolicy ingress cho phép `198.51.100.0/24` nhưng client có IP thuộc dải đó vẫn timeout.

Hãy liệt kê các nguyên nhân: source IP bị thay ở LB/Node, externalTrafficPolicy, order NAT/enforcement, Node host path, firewall/security group và CNI. Vì sao không nên lập tức mở `0.0.0.0/0`?

### Bài 11 — Selector và label giả mạo

Một nhóm dựa vào label `app=trusted-client` để mở TCP tới database. Developer ở namespace khác có quyền tạo Pods và sửa namespace labels.

Hãy đánh giá:

- Peer selector đang chọn theo namespace hay Pod?
- Ai được đặt/sửa labels mà policy tin cậy?
- Cần RBAC, admission và network segmentation thế nào?
- Vì sao database vẫn cần TLS/authn/authz riêng?

### Bài 12 — CNI không enforce

Trên kind:

```text
kubectl apply -f deny.yaml => success
kubectl get networkpolicy => thấy resource
frontend -> API vẫn thành công
```

Hãy lập quy trình phân biệt:

1. Policy không chọn đúng Pod.
2. Một policy khác đang allow traffic.
3. CNI không có NetworkPolicy enforcement.
4. Connection cũ vẫn còn state.
5. Traffic từ Node/hostNetwork đi đường đặc biệt.

Vì sao không được kết luận bài lab thành công chỉ từ `kubectl get networkpolicy`?

### Bài 13 — Triệu chứng HTTP

Khi policy deny ingress, client nhận timeout. Sau khi allow, client nhận HTTP 403.

- Timeout có thể gợi ý vấn đề nào?
- HTTP 403 có ý nghĩa gì ở layer ứng dụng?
- Tại sao authn/authz và NetworkPolicy là hai lớp khác nhau?
- Cần giữ negative test nào để tránh mở mạng quá rộng?

### Bài 14 — PolicyTypes khi thêm field

Một policy ban đầu chỉ quản lý ingress. Sau đó một PR thêm block `egress` nhưng không review `policyTypes`. Phân tích:

- Chiều nào sẽ bị isolation theo cấu hình mới?
- Khi `policyTypes` được viết tường minh thì thêm `egress` có tự bật egress isolation không?
- Vì sao dùng schema test/manifest diff giúp tránh thay đổi hành vi ngoài ý muốn?

### Bài 15 — Named port và endPort

Pod API khai báo cổng:

```yaml
ports:
  - name: web
    containerPort: 8080
```

Hãy viết ingress allow TCP tới named port `web`, rồi so sánh với allow TCP 8080. Sau đó viết rule cho TCP 8000–8010 bằng `endPort` và nêu điều kiện CNI support cần xác minh.

### Bài 16 — NetworkPolicy trong StatefulSet

Một StatefulSet database có các Pod app=db, mỗi Pod dùng headless Service để trao đổi replication. Đội vận hành áp ingress deny toàn namespace rồi allow ứng dụng TCP 5432 tới db nhưng quên **replication inter-Pod ports** và DNS discovery.

Hãy nêu các luồng còn thiếu có thể làm quorum/replication lỗi. Vì sao không được force-delete/recreate Pod với PVC để "thử lại" trước khi kiểm tra policy?

### Bài 17 — Egress cho cert/token refresh

Ứng dụng dùng service mesh và lấy token ngắn hạn từ provider. Sau egress deny, Pod đang chạy có thể tạm ổn nhưng Pod mới không bootstrap/certificate refresh.

Hãy liệt kê DNS, control-plane, certificate authority, secret manager và telemetry endpoints cần inventory. Vì sao kết nối cũ đang hoạt động không chứng minh policy đã cho phép **mở phiên mới**?

### Bài 18 — Hướng rollback

Một policy mới làm frontend timeout. Developer muốn `kubectl delete networkpolicy default-deny` ngay.

Hãy giải thích hai khả năng:

- Nếu không còn policy nào chọn frontend cho Egress, frontend có thể trở về **non-isolated**, mở rộng outbound.
- Nếu vẫn có các policy chọn frontend với allow list hẹp, xóa một policy không nhất thiết mở toàn bộ.

Đề xuất rollback có approval, source control, positive/negative tests và audit.

### Bài 19 — Bài tập chạy lab có điều kiện

Hoàn thành giai đoạn A–F của mục 15:

1. Xác minh baseline PodIP:8080 hoạt động từ frontend và intruder.
2. Apply `api-deny-ingress`; kiểm tra kết nối mới.
3. Apply `api-allow-frontend`; so sánh frontend và intruder.
4. Apply `frontend-deny-egress`; xác minh frontend bị chặn dù API ingress allow.
5. Apply `frontend-allow-egress-api`; xác minh frontend phục hồi.
6. Apply `default-deny-both` vào namespace lab; giải thích vì sao allow cũ vẫn có hiệu lực.
7. Kiểm tra DNS query và so sánh direct PodIP vs Service DNS.
8. Ghi CNI/version/context và chỉ kết luận enforcement nếu có bằng chứng packet test.
9. Xóa đúng các tài nguyên lab và không xóa CNI/cluster dùng chung.

### Bài 20 — Thiết kế policy cho ba tầng ứng dụng

Thiết kế:

```text
web -> api -> db
api -> DNS
monitoring -> api:9090
unknown -X-> api
web -X-> db
db -X-> Internet
```

Yêu cầu:

- Viết mỗi NetworkPolicy ở **đúng namespace của các Pod bị chọn**.
- Dùng ingress/egress theo hướng phù hợp, không dựa vào Service name.
- Thiết lập least privilege cho web/api/db và allow DNS theo resolver thật.
- Phân tách metrics khỏi HTTP public.
- Bổ sung cặp rule nếu cả nguồn và đích đều bị cách ly.
- Giải thích những traffic từ Node/hostNetwork và external LB còn cần kiểm tra riêng.
- Vẽ ma trận positive/negative tests.

**Mục tiêu:** Biết xác định **đối tượng policy chọn** và **chiều policy áp dụng** trước khi viết từng allow rule.

## 21. Checklist kiểm tra trước khi đánh dấu hoàn thành

Một NetworkPolicy deployment chỉ nên được coi là thành công sau khi đã xác minh **desired state + traffic enforcement + business behavior**:

| Câu hỏi | Bằng chứng phù hợp |
|---|---|
| Có CNI/engine thực thi NetworkPolicy? | Config/agent status và test deny/allow trên đường thực |
| Policy được đặt đúng namespace? | Metadata và ownership |
| `spec.podSelector` chọn đúng Pod hiện tại và Pod tương lai? | Pod labels thực, ReplicaSet/Deployment template |
| `policyTypes` đúng chiều? | Ingress/Egress khai báo tường minh |
| Default deny không biến thành allow all do `- {}`? | Review manifest và validation |
| Peers OR/AND đúng? | So sánh cấu trúc YAML, ma trận selector |
| Ports/protocols là cổng đích phù hợp? | Pod named ports, targetPort, TCP/UDP |
| Nhiều policy cộng gộp có mở ngoài ý muốn không? | Audit toàn bộ NetworkPolicies chọn Pod |
| Nguồn egress và đích ingress đều allow? | Positive test từ client thực |
| Traffic không được phép thực sự bị chặn? | Negative test mới với Pod/port không được allow |
| DNS egress đã được inventory và test? | /etc/resolv.conf, UDP/TCP 53, resolver health |
| Service/NAT path được thử riêng với PodIP? | Test PodIP, ClusterIP, Service DNS |
| Traffic Node/hostNetwork/health check được xem xét? | CNI/runbook và test đường đặc biệt |
| Cross-namespace labels được quản trị tin cậy? | Namespace labels, RBAC, admission |
| Security lớp ứng dụng còn được bảo vệ? | TLS/authn/authz/secret management |
| Pod mới khi rollout/autoscale vẫn được policy áp đúng? | Test revision mới và Node khác |
| Có observability và rollback? | Metrics/logs, GitOps revision, quy trình change |
| Không ảnh hưởng workload/namespace ngoài phạm vi? | Inventory owner và kiểm tra sau change |

Nếu chỉ có `kubectl apply succeeded` mà **không có negative test được xác minh trên CNI có enforcement**, trạng thái chính xác là **policy đã được lưu trong API**, chưa đủ để kết luận cô lập mạng đã hoạt động.

## 22. Tổng kết

**NetworkPolicy ingress và egress là hai chiều kiểm soát độc lập.** Ingress giới hạn **ai có thể kết nối vào những Pod được chọn**; egress giới hạn **những Pod được chọn có thể kết nối tới đâu**. Một Pod trở thành *ingress-isolated* hoặc *egress-isolated* khi có NetworkPolicy **trong namespace của Pod** với `spec.podSelector` khớp và `policyTypes` bao gồm chiều tương ứng. Nếu không có policy nào chọn Pod cho một chiều, Pod mặc định **non-isolated** ở chiều đó theo NetworkPolicy chuẩn.

Chính sách **không có explicit deny priority**: các allow rules trong mọi policy chọn Pod được **cộng gộp**. `ingress: []`/`egress: []` không cấp bất kỳ allow rule nào; trái lại `ingress: - {}`/`egress: - {}` có thể mở toàn bộ chiều tương ứng. Trong peer rule, **namespaceSelector + podSelector trong cùng phần tử là AND**, còn các phần tử `from/to` khác nhau là OR. Với kết nối mới giữa hai Pod có cách ly tương ứng, **egress của nguồn và ingress của đích đều phải cho phép**.

NetworkPolicy chuẩn không chọn Service theo tên, không tự kiểm tra HTTP/JWT/FQDN và không bảo đảm bảo vệ mọi traffic Node/hostNetwork. DNS, Service VIP/NAT, NodeLocal DNSCache, source IP sau LoadBalancer và dual-stack phải được kiểm tra theo **CNI/dataplane thực tế**. Đặc biệt, **áp dụng NetworkPolicy thành công qua Kubernetes API không có nghĩa traffic đã bị chặn** nếu CNI không có hoặc chưa bật enforcement.

Vận hành an toàn là **kiểm kê luồng mạng → xác minh CNI → viết allow tối thiểu → thử ingress và egress độc lập → kiểm tra DNS/Service path → negative test → giám sát/rollback**. Kết hợp NetworkPolicy với RBAC, admission, TLS/authn/authz, firewall và GitOps giúp giảm lateral movement, tránh gián đoạn không chủ đích và duy trì **trạng thái mong muốn có thể kiểm chứng** cho workload trên Kubernetes.

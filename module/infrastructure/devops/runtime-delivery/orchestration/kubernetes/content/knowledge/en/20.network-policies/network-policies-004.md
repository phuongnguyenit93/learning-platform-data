# Tính cộng dồn của các chính sách cho phép

> **Chương:** NetworkPolicy  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Trọng tâm:** Cách các `NetworkPolicy` chuẩn Kubernetes **cộng dồn (additive)** những luồng được phép cho cùng một Pod; hiểu độc lập hai chiều ingress/egress, phân biệt `default-deny` với quy tắc `deny` có ưu tiên và xác minh chính sách bằng thử nghiệm an toàn.

Kubernetes quản lý Pod, Deployment, Service, networking, lưu trữ, scheduling và autoscaling theo nguyên tắc **trạng thái mong muốn**. Trong cluster, các Pod có thể giao tiếp qua Pod IP hoặc Service nếu đường mạng và chính sách cho phép. Khi cần giảm quyền truy cập giữa các ứng dụng, ta khai báo **NetworkPolicy** để mô tả những **nguồn, đích, port và chiều kết nối được phép**.

Điểm quan trọng nhất là: **Kubernetes NetworkPolicy chuẩn dùng mô hình cộng dồn các quy tắc cho phép (additive allow policies), không có thứ tự rule kiểu “deny ưu tiên hơn allow”.** Một policy `default-deny` có thể biến Pod thành *isolated* ở một chiều, nhưng **không phủ quyết** các policy khác đang chọn Pod và cho phép traffic cùng chiều. Nếu thêm một policy rộng hơn, tập kết nối được phép **có thể mở rộng**, dù policy `default-deny` vẫn tồn tại nguyên vẹn.

Điều này tác động trực tiếp tới bảo mật, GitOps, rollout và troubleshooting. Một đội có thể tạo `default-deny` đúng cú pháp nhưng chưa thực sự giới hạn được tất cả traffic, bởi **policy khác cũng cho phép**. Bài này dùng tập hợp, YAML, bài lab giới hạn trong namespace riêng và runbook để diễn giải và kiểm chứng.

## Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích `NetworkPolicy` thuộc API `networking.k8s.io/v1` và vì sao **cần CNI/network plugin hỗ trợ enforcement**.
2. Xác định policy nào **chọn Pod** qua `spec.podSelector` và chiều nào được cô lập qua `policyTypes`.
3. Mô tả **hợp các kết nối được phép** từ nhiều policy cùng chọn Pod theo từng chiều; biết vì sao `default-deny` không hủy allow khác.
4. Phân biệt **ingress policy ở Pod đích** và **egress policy ở Pod nguồn**; một kết nối Pod→Pod phải thỏa các chiều đang bị cô lập.
5. Đọc đúng semantics AND/OR của `from`, `to`, `namespaceSelector`, `podSelector`, `ports` và namespace.
6. Viết các pattern **default deny + allow theo nguồn/đích/port** và tránh policy mở rộng quá mức.
7. Phân tích ảnh hưởng khi thêm/xóa policy hoặc khi Pod/Namespace đổi label, không dựa vào thứ tự apply.
8. Thực hành với ba client và một API server có hai port; thêm/xóa chính sách cho phép và kiểm tra tập truy cập.
9. Nhận diện giới hạn của NetworkPolicy với CNI, DNS, SNAT/DNAT, hostNetwork, traffic từ node, L7/FQDN và global policies của vendor.
10. Xây dựng checklist review và runbook khi Pod vẫn kết nối được dù có `default-deny` hoặc bị chặn ngoài dự kiến.

## 1. NetworkPolicy là lớp kiểm soát mạng, không phải lệnh DENY có ưu tiên

### 1.1. Tài nguyên và phạm vi

`NetworkPolicy` là tài nguyên **namespaced**, dùng `spec.podSelector` để chọn các Pod **trong namespace chứa policy**. Những Pod được chọn có thể chịu chính sách **Ingress** (traffic đi vào) hoặc **Egress** (traffic đi ra), tùy `policyTypes` và rules.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-baseline
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress: []
~~~

Policy trên chọn Pod `app=api` trong namespace `demo` và không tự khai báo nguồn ingress nào. Nếu network plugin thực thi NetworkPolicy, nó làm các Pod này **bị cô lập ở chiều ingress**, trong phạm vi API chuẩn và các ngoại lệ hạ tầng. **Nếu một policy ingress khác cũng chọn `app=api` và cho phép nguồn nào đó, nguồn ấy vẫn được phép.**

### 1.2. CNI phải thực thi policy

Kubernetes API server có thể **chấp nhận đối tượng NetworkPolicy** dù cluster không có plugin thực thi network filtering:

- `kubectl get networkpolicy` vẫn hiện policy.
- `kubectl describe networkpolicy` vẫn hiện selectors/ports.
- Nhưng luồng Pod-to-Pod có thể **không thay đổi như thiết kế**.

**Không coi tạo object thành công là bằng chứng cô lập thành công.** Trước khi dùng policy làm kiểm soát an ninh, xác minh CNI hỗ trợ NetworkPolicy, cấu hình enforcement và kiểm thử bằng workload được phép.

NetworkPolicy chuẩn chủ yếu mô tả kiểm soát **L3/L4**. Nó **không mã hóa traffic**, không thay cho TLS/mTLS, không kiểm tra JWT và không phải firewall có thứ tự allow/deny.

### 1.3. Một policy không có ưu tiên theo tên hoặc thời điểm tạo

Giả sử Pod `payments-api` bị chọn bởi:

~~~text
P0: default-deny-ingress
P1: allow-frontend-to-api-8080
P2: allow-monitor-to-api-9090
~~~

Kubernetes NetworkPolicy chuẩn không xử lý:

~~~text
Nếu P0 deny thì chặn ngay; bỏ qua P1/P2.
~~~

Mô hình chuẩn là:

~~~text
Ingress vào payments-api được phép nếu nằm trong:
  tập cho phép của P0
  HOẶC tập cho phép của P1
  HOẶC tập cho phép của P2

P0: tập allow rỗng
P1: frontend → TCP/8080
P2: monitor  → TCP/9090
~~~

**Không có “deny override”, “last applied wins”, “policy mới nhất thắng”, hoặc thứ tự đánh giá theo tên metadata** trong API NetworkPolicy chuẩn.

## 2. Pod không cô lập và Pod bị cô lập: mặc định rất quan trọng

### 2.1. Khi chưa policy nào chọn Pod theo một chiều

Nếu **không có NetworkPolicy nào chọn Pod cho Ingress**, Pod **không bị cô lập ingress** theo NetworkPolicy chuẩn; traffic đi vào nhìn chung được phép xét riêng lớp này.

Nếu **không có NetworkPolicy nào chọn Pod cho Egress**, Pod **không bị cô lập egress** theo mô hình chuẩn; traffic đi ra nhìn chung được phép xét riêng lớp này.

Điều đó **không bảo đảm kết nối thực thành công**: DNS, route, CNI, firewall, Service mesh, listener, port và authentication vẫn có thể chặn.

### 2.2. Khi ít nhất một policy chọn Pod cho một chiều

Khi Pod được một hay nhiều policy **áp dụng ở chiều ingress** chọn, tập ingress được phép là **hợp tất cả ingress rules cho phép** từ những policy ấy. Tương tự, egress được tính độc lập từ các policy áp dụng chiều egress.

~~~mermaid
flowchart TD
    P["Pod app=api"] --> I{"Policy Ingress chọn Pod?"}
    I -->|Không| IA["Ingress không bị cô lập theo NetworkPolicy"]
    I -->|Có| IU["Hợp các ingress allow rules"]
    P --> E{"Policy Egress chọn Pod?"}
    E -->|Không| EA["Egress không bị cô lập theo NetworkPolicy"]
    E -->|Có| EU["Hợp các egress allow rules"]
~~~

**Một policy chỉ áp dụng `Ingress` không mặc nhiên cô lập `Egress`.** Ngược lại, thêm Egress policy không làm Ingress bị chặn nếu Ingress vẫn không bị cô lập.

### 2.3. `policyTypes` xác định chiều

~~~yaml
policyTypes:
  - Ingress
~~~

chỉ xử lý ingress.

~~~yaml
policyTypes:
  - Egress
~~~

chỉ xử lý egress.

~~~yaml
policyTypes:
  - Ingress
  - Egress
~~~

xử lý cả hai.

Nên khai báo **`policyTypes` tường minh**. Nếu bỏ trường này, Kubernetes suy luận: `Ingress` luôn được đưa vào và `Egress` được thêm khi có các egress rules, theo semantics API; điều này không thay thế việc xác nhận ý định của người viết.

### 2.4. Những cấu trúc rỗng nhưng ý nghĩa rất khác

| Đoạn cấu hình | Ý nghĩa chính |
| --- | --- |
| `podSelector: {}` | Chọn **mọi Pod trong namespace của policy** |
| `ingress: []` với `policyTypes: [Ingress]` | Policy **không thêm** ingress allow rule |
| `egress: []` với `policyTypes: [Egress]` | Policy **không thêm** egress allow rule |
| `ingress: - {}` | Một rule không giới hạn nguồn/port, có thể **cho phép toàn bộ ingress** |
| `egress: - {}` | Một rule không giới hạn đích/port, có thể **cho phép toàn bộ egress** |
| Không policy nào chọn Pod theo chiều đó | Chiều đó **không bị cô lập** theo NetworkPolicy chuẩn |

**`ingress: []` không giống `ingress: - {}`.** Một dấu gạch đầu dòng tạo rule rỗng **mở rộng quyền rất lớn**. Hãy review YAML đã được kết xuất, không chỉ tên policy.

### 2.5. Mẫu default-deny ingress cho toàn namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: demo
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
~~~

Ý định: mọi Pod ở `demo` bị cô lập ingress khi plugin thực thi. **Tên `default-deny-ingress` không tạo ưu tiên đặc biệt.** Nếu policy khác chọn Pod và cho phép traffic, traffic theo policy đó vẫn đi được.

Mẫu này có thể làm gián đoạn ứng dụng thật nếu áp vào namespace đang vận hành. **Không copy/apply trong `default`, `kube-system` hoặc production**; phải có inventory, quyền, kế hoạch allow rules và rollback trước.

## 3. Cộng dồn = phép hợp, không phải phép giao các policy

### 3.1. Định nghĩa bằng tập hợp

Với một Pod đích `D` có các NetworkPolicy ingress `P1, P2, ..., Pn`, gọi `AllowIngress(Pi)` là tập kết nối được policy `Pi` cho phép. Khi Pod bị cô lập ingress:

\[
\operatorname{AllowedIngress}(D)=
\bigcup_{i=1}^{n}\operatorname{AllowIngress}(P_i)
\]

Tương tự với Pod nguồn `S` bị cô lập egress:

\[
\operatorname{AllowedEgress}(S)=
\bigcup_{j=1}^{m}\operatorname{AllowEgress}(Q_j)
\]

Với kết nối Pod-to-Pod phải xét cả hai phía:

\[
\operatorname{ConnectionAllowed}(S,D)=
\operatorname{EgressAllowed}(S,D)
\land
\operatorname{IngressAllowed}(D,S)
\]

Trong các biểu thức này, một chiều **không bị cô lập** được hiểu là NetworkPolicy chuẩn không thêm chặn ở chiều đó; các điều kiện mạng khác vẫn cần đạt.

### 3.2. Ví dụ hai ingress policies

Policy A:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-8080
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Policy B:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-monitor-9090
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: monitor
      ports:
        - protocol: TCP
          port: 9090
~~~

Cả hai chọn **Pod đích `app=api`**, mỗi policy đóng góp một tập nguồn/port:

~~~text
AllowedIngress(api)
  = {frontend → TCP/8080}
    UNION
    {monitor → TCP/9090}
~~~

### 3.3. Ma trận kết quả

Giả sử chỉ có A/B chọn Pod `api` cho ingress, client không bị cô lập egress, không có global policy hay chặn hạ tầng khác:

| Client label | API TCP/8080 | API TCP/9090 | Vì sao? |
| --- | --- | --- | --- |
| `role=frontend` | **Cho phép** | Không được allow | A chỉ thêm frontend/8080 |
| `role=monitor` | Không được allow | **Cho phép** | B chỉ thêm monitor/9090 |
| `role=qa` | Không được allow | Không được allow | Không policy nào thêm qa |
| `role=unknown` | Không được allow | Không được allow | Không khớp peer selector |

**Hợp không tạo tích Descartes** giữa nguồn policy này và port policy kia. A có frontend/8080 và B có monitor/9090 **không tự sinh frontend/9090 hay monitor/8080**.

### 3.4. Thêm default-deny không xóa quyền đã có

Policy C:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-api-ingress
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress: []
~~~

Khi ba policy cùng tồn tại:

~~~text
AllowedIngress(api)
  = {}                    # default-deny-api-ingress
    UNION {frontend:8080} # allow-frontend-8080
    UNION {monitor:9090}  # allow-monitor-9090
  = {frontend:8080, monitor:9090}
~~~

**Kết quả vẫn như khi chỉ có A và B.** C không có allow rule, nên đóng góp tập rỗng. `default-deny` không phủ quyết policy khác.

### 3.5. Thêm policy mới có thể mở rộng quyền

Policy D:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-qa-8080
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: qa
      ports:
        - protocol: TCP
          port: 8080
~~~

Khi D được thêm:

~~~text
AllowedIngress(api)
  = {frontend:8080, monitor:9090, qa:8080}
~~~

Không cần sửa A/B/C. **Chỉ thêm một policy cho phép là đủ để mở rộng tập kết nối được phép**.

### 3.6. Xóa một policy thì sao?

Xóa `allow-qa-8080` làm biến mất quyền do D đóng góp **nếu không có policy khác vẫn cho phép qa/8080**. Nếu policy E khác cho phép `role=qa` hoặc mọi nguồn tới port 8080, QA vẫn vào được.

**Không thể kết luận "xóa D đã chặn QA"** nếu chưa kiểm kê mọi policy chọn API Pod. Tương tự, xóa default-deny không chắc làm một chiều mở hoàn toàn: các policy chọn Pod cho chiều đó có thể còn tồn tại, giữ Pod ở trạng thái isolated.

### 3.7. Thứ tự apply không có precedence

~~~text
Thứ tự X:
  apply default-deny → apply frontend → apply monitor

Thứ tự Y:
  apply monitor → apply default-deny → apply frontend

Trạng thái cuối:
  cùng ba policy, selector, rules
→ cùng tập kết nối được phép.
~~~

**Trong lúc chuyển tiếp**, các bước apply có thể tạo cửa sổ traffic khác nhau và enforcement cần thời gian hội tụ; nhưng **không có luật "policy áp sau được ưu tiên"** ở trạng thái cuối.

## 4. Một kết nối phải qua hai chiều độc lập

### 4.1. Ingress ở server, egress ở client

Giả sử:

~~~text
frontend Pod F  --TCP/8080-->  api Pod A
~~~

Phải xét:

- **Egress ở F:** nếu F không bị cô lập egress, NetworkPolicy chuẩn không chặn chiều đó; nếu bị cô lập, phải có egress allow phù hợp.
- **Ingress ở A:** nếu A không bị cô lập ingress, NetworkPolicy chuẩn không chặn chiều đó; nếu bị cô lập, phải có ingress allow phù hợp.
- **Ngoài NetworkPolicy:** DNS, route, Service, CNI, listener, NetworkPolicy enforcement và xác thực ứng dụng.

~~~mermaid
flowchart LR
    F["frontend Pod"] --> EF{"Egress F\nđược phép?"}
    EF -->|Có| NET["CNI, Service, route"]
    EF -->|Không| DROP1["Bị chặn tại nguồn"]
    NET --> IA{"Ingress A\nđược phép?"}
    IA -->|Có| A["api Pod :8080"]
    IA -->|Không| DROP2["Bị chặn tại đích"]
~~~

### 4.2. Egress bị cô lập chặn dù server allow ingress

Ví dụ một policy chọn `role=frontend`, chỉ cho phép egress tới một Pod giả dùng trong demo DNS:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-egress-only-demo-dns
  namespace: demo
spec:
  podSelector:
    matchLabels:
      role: frontend
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: demo-dns
      ports:
        - protocol: UDP
          port: 53
~~~

Đây là **mô phỏng ràng buộc**, không phải DNS policy production dùng ngay: DNS thực thường ở namespace/hạ tầng khác, và selector `app=demo-dns` có thể không chọn Pod nào. Với policy này, frontend được cô lập egress, nhưng **không có rule nào cho frontend → API:8080**.

Vì vậy dù API có ingress allow từ frontend:8080, **kết nối vẫn không được NetworkPolicy chuẩn cho phép ở chiều egress của frontend**.

### 4.3. Thêm egress allow riêng

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-egress-to-api
  namespace: demo
spec:
  podSelector:
    matchLabels:
      role: frontend
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
~~~

Hai egress policy ở frontend cũng **cộng dồn**:

~~~text
AllowedEgress(frontend)
  = {đích app=demo-dns, UDP/53}
    UNION
    {đích app=api, TCP/8080}
~~~

Kết nối frontend→api:8080 nay có thể đi nếu **ingress API cũng allow**, và network backend đáp ứng. Tính cộng dồn áp dụng **cho cả egress**, không chỉ ingress.

### 4.4. Ma trận giao hai chiều

| Nguồn F egress | Đích A ingress | NetworkPolicy cho phép F→A? |
| --- | --- | --- |
| Không isolated | Không isolated | **Có**, theo riêng NetworkPolicy chuẩn |
| Không isolated | Isolated, có allow F | **Có** |
| Isolated, có allow A | Không isolated | **Có** |
| Isolated, có allow A | Isolated, có allow F | **Có** |
| Isolated, không allow A | Isolated, có allow F | **Không** |
| Isolated, có allow A | Isolated, không allow F | **Không** |
| Isolated, không allow A | Isolated, không allow F | **Không** |

“Không isolated” không có nghĩa mọi CNI, host firewall, cloud ACL và Service mesh đều cho phép.

### 4.5. Response traffic và kết nối mới

NetworkPolicy chuẩn mô hình hóa kết nối với semantics **stateful**: response của một connection được cho phép có thể quay về mà không cần một rule riêng cho từng ephemeral port phản hồi. Không mở dải cổng động vô hạn chỉ vì thấy source port khác khi debug TCP.

Nhưng một **kết nối TCP mới do server chủ động mở về client** là luồng khác, cần xét chính sách hai chiều của kết nối mới. Traffic ICMP, NAT hoặc giao thức khác có thể phụ thuộc CNI; kiểm thử trong môi trường thực thay vì suy rộng từ một ví dụ HTTP.

## 5. Bên trong một policy: AND và OR phải đọc đúng

Tính cộng dồn giữa các policy là **OR của tập allow**, nhưng **trong mỗi rule** có điều kiện đồng thời. Một lỗi thụt lề YAML có thể đổi một điều kiện AND thành OR và mở rộng nguồn ngoài dự kiến.

### 5.1. Nhiều ingress rules trong cùng policy: OR

~~~yaml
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
            role: monitor
    ports:
      - protocol: TCP
        port: 9090
~~~

Nghĩa là **frontend:8080 HOẶC monitor:9090**. Tách ra hai policy có cùng selector Pod đích cho kết quả allow tương đương; tách file có thể giúp ownership/audit.

### 5.2. Nhiều mục `from`: OR giữa peers

~~~yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
      - podSelector:
          matchLabels:
            role: qa
    ports:
      - protocol: TCP
        port: 8080
~~~

Cho **frontend HOẶC qa** vào port 8080. Không yêu cầu Pod vừa có role=frontend vừa có role=qa.

### 5.3. Namespace selector + Pod selector trong **cùng một peer**: AND

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: frontend
        podSelector:
          matchLabels:
            role: web
    ports:
      - protocol: TCP
        port: 8080
~~~

Một peer có cả hai selector nghĩa là:

~~~text
Namespace của Pod nguồn có label:
  kubernetes.io/metadata.name=frontend
AND
Pod nguồn ở namespace đó có label:
  role=web
AND
Đích port TCP/8080.
~~~

Nhãn `kubernetes.io/metadata.name` được Kubernetes tự gắn cho Namespace ở các phiên bản hiện đại; trong cluster thật hãy kiểm tra label bằng lệnh chỉ đọc. Với nhãn namespace tự quản lý, phải giới hạn quyền sửa label vì có thể mở rộng quyền mạng.

### 5.4. Hai mục `from` riêng rẽ: OR, khác hẳn ví dụ trên

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: frontend
      - podSelector:
          matchLabels:
            role: web
    ports:
      - protocol: TCP
        port: 8080
~~~

Đây là **hai peer riêng**:

~~~text
(Pod bất kỳ từ namespace frontend)
HOẶC
(Pod role=web trong namespace chứa NetworkPolicy)
~~~

Đây là **lỗi bảo mật phổ biến**: tưởng cấu hình yêu cầu namespace=frontend **và** role=web, nhưng dấu `-` tạo hai điều kiện OR độc lập.

### 5.5. Chỉ có `podSelector` trong peer

~~~yaml
from:
  - podSelector:
      matchLabels:
        role: frontend
~~~

Với NetworkPolicy ở namespace `demo`, peer chỉ chọn Pod `role=frontend` **trong namespace `demo`**, không chọn toàn cluster. Muốn match Pod ở namespace khác phải dùng `namespaceSelector` và cấu trúc peer phù hợp.

### 5.6. Chỉ có `namespaceSelector`

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        team: storefront
~~~

Có thể cho phép **mọi Pod** trong các namespace có `team=storefront`, không cần Pod role cụ thể. Nếu nhiều namespace chung team label, phạm vi cho phép sẽ mở rộng.

### 5.7. Selector rỗng `{}` là những tập khác nhau

~~~yaml
from:
  - namespaceSelector: {}
~~~

`namespaceSelector: {}` chọn **mọi namespace**. Nếu không kèm `podSelector`, nó có thể cho phép mọi Pod từ tất cả namespace theo rule/port.

~~~yaml
from:
  - podSelector: {}
~~~

`podSelector: {}` trong peer chỉ chọn **mọi Pod cùng namespace với policy**. Hai cách không tương đương. Review cẩn thận object rỗng do YAML templating sinh ra.

### 5.8. `ports` là OR giữa ports, AND với peers của cùng rule

~~~yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
      - protocol: TCP
        port: 8443
~~~

Frontend được phép vào **TCP/8080 HOẶC TCP/8443**, không phải mọi port. Nếu rule **không khai báo `ports`**, có thể cho phép **mọi port/protocol** từ peers của rule. Một rule **không khai báo `from`** có thể cho phép **mọi nguồn** đến các ports khai báo; với egress, bỏ `to` có thể cho phép **mọi đích** theo ports.

### 5.9. Protocol và giới hạn của rule

`ports[].protocol` thường là `TCP`, `UDP` hoặc `SCTP` (SCTP tùy môi trường); nếu bỏ thường mặc định TCP. `ports[].port` có thể là số hoặc tên port theo API. Named port resolution phụ thuộc Pod đích/semantics; cần kiểm thử theo CNI và workload.

NetworkPolicy chuẩn **không phân biệt** HTTP `GET /admin` và `GET /healthz` trên cùng TCP/443. Authorization, URL path, header, JWT và TLS identity là việc của ứng dụng, Gateway/WAF hoặc policy L7 tương ứng.

## 6. Default-deny và allow rộng: những pattern dễ đọc sai

### 6.1. Default-deny cả Ingress lẫn Egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: demo
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

Khi CNI thực thi chính sách, mọi Pod trong namespace này bị cô lập cả hai chiều theo API chuẩn, trừ những ngoại lệ của mô hình/triển khai; **những policy allow khác vẫn cộng dồn**. Trên namespace có ứng dụng thật, policy có thể cắt DNS, gọi Service, egress tới database hoặc health endpoints. Không apply nếu chưa inventory dependencies và chuẩn bị allow rules.

### 6.2. Default-deny một tập Pod cụ thể

~~~yaml
spec:
  podSelector:
    matchLabels:
      app: payments-api
  policyTypes: [Ingress]
  ingress: []
~~~

Chỉ chọn những Pod có `app=payments-api` ở namespace policy. Những Pod khác **không bị chọn bởi chính policy này**; chúng có thể bị policy khác chọn. Nếu label của Pod đổi khỏi `app=payments-api`, Pod đó cũng có thể rời tập chọn và **không còn bị cô lập bởi policy này**.

**Không coi labels là danh tính bất biến:** quyền tạo/patch workload, admission policies và nguồn cấu hình labels đều quan trọng.

### 6.3. Mẫu cho phép tất cả ingress: nguy hiểm khi thêm nhầm

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-all-api-ingress
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - {}
~~~

Rule rỗng là một allow ingress không giới hạn nguồn/port. Ngay cả khi `default-deny-api-ingress` còn tồn tại, policy trên có thể làm **toàn bộ ingress được phép theo NetworkPolicy chuẩn** đến `app=api`. **Tên “default-deny” không có giá trị phủ quyết.**

Trong production, policy mở tất cả có thể được dùng có chủ đích ở một số workload, nhưng phải được review như **thay đổi mở rộng quyền**. Không dùng như workaround mặc định khi ứng dụng timeout.

### 6.4. Egress allow-all cũng cộng dồn

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-all-api-egress
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Egress]
  egress:
    - {}
~~~

Policy này có thể mở toàn bộ egress theo NetworkPolicy chuẩn từ `app=api` dù có default-deny egress cùng chọn. Bất kỳ chính sách egress allow nào khác trở nên không cần thiết để **cho phép thêm** traffic trong phạm vi này, nhưng vẫn có thể tồn tại như tài liệu ý định.

**Không nhầm việc policy “không bị delete” với việc ý định “default-deny thực sự có hiệu quả chặn mọi thứ”**.

### 6.5. Một rule cho phép toàn bộ port 443 tới mọi đích

~~~yaml
egress:
  - ports:
      - protocol: TCP
        port: 443
~~~

Do bỏ `to`, rule này có thể cho phép egress **TCP/443 tới bất kỳ đích nào**, không chỉ HTTPS API đối tác mong đợi. NetworkPolicy không kiểm tra TLS certificate hay URL hostname ở L7.

Đừng dùng “chỉ TCP 443” như bằng chứng **chỉ cho dịch vụ đã phê duyệt**. Với endpoint bên ngoài, dùng cơ chế egress gateway/proxy, danh tính dịch vụ hoặc khả năng FQDN policy của CNI (nếu có) theo thiết kế tổ chức.

### 6.6. Mẫu allow DNS trong egress: cần đối chiếu cluster

Khi Pod bị cô lập egress, DNS thường phải được cho phép để dùng Service names và external hostnames. Ví dụ **khung cấu trúc**:

~~~yaml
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

Đây **không phải rule chạy được ở mọi cluster**: label CoreDNS thực tế có thể khác; một số cluster dùng NodeLocal DNSCache, DNS Service VIP hoặc cấu hình DNS đặc biệt. Hành vi NetworkPolicy đối với Service VIP/NAT và traffic từ node cũng phụ thuộc CNI. Phải kiểm tra resolver thực, Pod/Namespace labels và test lookup trong môi trường được phép.

**Đừng cho phép DNS tới mọi IP toàn Internet** chỉ vì lookup thất bại khi áp default-deny. Cấp đúng đích và cổng phù hợp với nền tảng.

## 7. Các ngoại lệ và giới hạn phải biết trước khi kết luận “được phép”

### 7.1. Không áp dụng policy nếu CNI thiếu enforcement

Một cluster có thể lưu đủ YAML trong API nhưng không thực thi NetworkPolicy. Vì thế **“policy hiện trong kubectl” không chứng minh** đã bị chặn hay đã được cho phép đúng phạm vi. Cần thử traffic từ những nguồn đối chứng, hoặc xem CNI network flows/drop reasons khi công cụ hỗ trợ.

### 7.2. IPBlock, Pod IP và NAT

`ipBlock` cho phép mô tả CIDR và ngoại lệ `except`:

~~~yaml
egress:
  - to:
      - ipBlock:
          cidr: 198.51.100.0/24
          except:
            - 198.51.100.128/25
    ports:
      - protocol: TCP
        port: 443
~~~

Các địa chỉ trên thuộc dải dùng cho tài liệu, **không phải đích thực**. Đây là ví dụ CIDR/except, không phải allowlist sản xuất.

**Đừng mặc định IPBlock dùng để chọn Pod động thay cho podSelector.** Pod IP thay đổi khi rollout/scheduling, và thứ tự SNAT/DNAT với Service, NodePort, LoadBalancer có thể làm kết quả khác theo CNI/cloud. Với Pod trong cluster, ưu tiên selectors theo danh tính labels và namespace khi phù hợp. Với external IP, cân nhắc biến động IP của provider/CDN.

### 7.3. HostNetwork và lưu lượng từ node

Kubernetes networking model có các trường hợp traffic **từ hoặc tới node nơi Pod chạy** không bị NetworkPolicy chuẩn chặn theo cách Pod-to-Pod thông thường. `hostNetwork` Pod cũng có hành vi enforcement phụ thuộc plugin/runtime; không được giả định mọi `hostNetwork` workload chịu chính sách giống Pod có Pod IP riêng.

Vì vậy:

- **Không dùng NetworkPolicy như firewall duy nhất giữa node và Pod hoặc node management plane.**
- Không kết luận default-deny thất bại chỉ vì một số kubelet health check vẫn tới Pod.
- Không mở đặc quyền `hostNetwork` trong lab để “chứng minh” tính cộng dồn.
- Khi cần bảo vệ node-level traffic, kết hợp host firewall/cloud network controls và công cụ CNI phù hợp.

### 7.4. ICMP và giao thức không phải TCP/UDP/SCTP

Semantics NetworkPolicy chuẩn về traffic ICMP/ARP và một số giao thức khác không đồng nhất như TCP/UDP/SCTP trong mọi plugin. **Ping không phải phép thử đủ để kết luận NetworkPolicy đã allow/deny HTTP**. Dùng kết nối đúng protocol/port thật và xem CNI logs khi cần.

### 7.5. NetworkPolicy không có native “deny rule” ưu tiên

Một số nhà cung cấp CNI có thêm **GlobalNetworkPolicy**, **CiliumNetworkPolicy**, deny policies, tier/priority hoặc policy L7 ngoài API chuẩn. Các cơ chế ấy có thể có semantics về deny, priority và scope khác.

**Đừng áp quy tắc cộng dồn của `kind: NetworkPolicy` chuẩn lên mọi CRD vendor**. Nếu cluster có cả NetworkPolicy chuẩn và global/vendor policies, kết quả thật phải xét **toàn bộ policy stack**, phiên bản CNI và thứ tự enforcement riêng của nó.

### 7.6. Thay đổi policy không nhất thiết có hiệu lực tức thời

Khi apply/xóa một policy, API server ghi trạng thái mong muốn và network plugin phải hội tụ cấu hình datapath. Có thể có độ trễ ngắn hoặc kết nối đang sống có hành vi khác kết nối mới tùy CNI/conntrack.

Vì vậy:

1. Đợi controller/CNI reconcile theo trạng thái và thời gian phù hợp.
2. Test bằng **kết nối mới** từ client có nguồn/đích rõ, không chỉ tái sử dụng HTTP keep-alive cũ.
3. Ghi thời điểm apply, Pod UID, labels, phiên bản CNI, rule và kết quả.
4. Không cho rằng một request ngay sau apply là trạng thái ổn định.

### 7.7. Named ports, NodePort và ExternalName

NetworkPolicy có thể dùng named ports trong trường hợp phù hợp, nhưng cần nhớ nó không phải chính sách dựa vào tên Service. Service có `port`, `targetPort` và EndpointSlice riêng; một kết nối tới ClusterIP có thể bị DNAT tới Pod IP và named port theo thực tế workload.

Với `NodePort`/`LoadBalancer`, khả năng khớp `ipBlock` trước/sau NAT phụ thuộc plugin/datapath. Với `ExternalName`, Service biểu diễn CNAME DNS, không tạo proxy ClusterIP thông thường; egress tới external host vẫn phụ thuộc DNS/routing/policy.

**Đừng chỉ nhìn Service object rồi kết luận một NetworkPolicy cho phép đúng port cuối**; phải biết Pod endpoint và datapath thực tế.

## 8. Lab có kiểm soát: thấy tính cộng dồn bằng ba client và hai port

Lab này **không sử dụng token thật, không cần Internet egress, không cài CNI mới và không can thiệp node**. Nó dùng một API server có hai HTTP ports:

- TCP **8080**: endpoint API thông thường.
- TCP **9090**: endpoint metrics giả.

Ba Pod client:

- `frontend-client` mang label `role=frontend`.
- `monitor-client` mang label `role=monitor`.
- `qa-client` mang label `role=qa`.

Tất cả ở namespace riêng `np-union-lab`. Mọi policy ingress được dựng trên server có label `app=api-lab`. Chỉ khi **CNI hỗ trợ và thực thi NetworkPolicy**, thử nghiệm mới chứng minh hành vi chặn/cho phép; nếu không, phải ghi nhận giới hạn đó.

### 8.1. Hợp đồng kiểm thử

Trước khi làm, ghi mục tiêu kỳ vọng:

| Giai đoạn | frontend→8080 | frontend→9090 | monitor→8080 | monitor→9090 | qa→8080 |
| --- | --- | --- | --- | --- | --- |
| A. Chưa policy chọn API ingress | Có thể vào | Có thể vào | Có thể vào | Có thể vào | Có thể vào |
| B. Chỉ `default-deny-api-ingress` | Bị chặn | Bị chặn | Bị chặn | Bị chặn | Bị chặn |
| C. Thêm `allow-frontend-8080` | **Được** | Bị chặn | Bị chặn | Bị chặn | Bị chặn |
| D. Thêm `allow-monitor-9090` | **Được** | Bị chặn | Bị chặn | **Được** | Bị chặn |
| E. Thêm `allow-qa-8080` | **Được** | Bị chặn | Bị chặn | **Được** | **Được** |
| F. Xóa riêng `allow-qa-8080` | **Được** | Bị chặn | Bị chặn | **Được** | Bị chặn |

Các kết quả này là **dự kiến về NetworkPolicy**: phụ thuộc network plugin, network stack và readiness. Trong thực tế, traffic timeout khi bị chặn, hoặc error code tùy datapath; **không giả định luôn trả HTTP 403**. Nếu chưa policy mà vẫn không vào được, phải xem route/listener/NetworkPolicy có sẵn trước khi kết luận.

### 8.2. Điều kiện an toàn và preflight

- Sử dụng **cluster thực hành** được cấp phép, không chạy trên production.
- Namespace `np-union-lab` chưa thuộc người khác. Nếu đã tồn tại, kiểm tra owner/trùng tên và dùng namespace riêng khác khi cần.
- Được phép tạo Deployment, Pod, Service, NetworkPolicy trong namespace lab.
- Có quyền **đọc** NetworkPolicy và EndpointSlice của namespace; không cần quyền quản trị cluster.
- Image `busybox:1.36` được registry/policy cho phép; không dùng container privileged, hostNetwork hoặc hostPath.
- Cluster có CNI hỗ trợ enforcement, đã được platform team xác nhận hoặc có môi trường kiểm chứng riêng.
- Không áp `default-deny` cho namespace chứa workload của nhóm khác.
- **Không sửa kube-system/CNI/Node/iptables, không xóa namespace dùng chung**, kể cả khi test không ra kết quả.

Các lệnh preflight chỉ đọc:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace np-union-lab
kubectl auth can-i create networkpolicies -n np-union-lab
kubectl auth can-i create deployments -n np-union-lab
kubectl auth can-i create pods -n np-union-lab
kubectl auth can-i create services -n np-union-lab
~~~

Lệnh `get namespace` có thể trả NotFound nếu namespace chưa được tạo. Với `kubectl auth can-i` trên namespace chưa tồn tại, kết quả chỉ là kiểm tra quyền theo scope yêu cầu, không đảm bảo admission/quota hay namespace creation được phép.

### 8.3. Tạo namespace riêng

Chỉ khi bạn có quyền và namespace chưa tồn tại:

~~~bash
kubectl create namespace np-union-lab
kubectl get namespace np-union-lab --show-labels
kubectl -n np-union-lab get networkpolicies
~~~

Nếu cluster có **global/CNI-specific deny policy**, hoặc có admission tạo default policy tự động, kết quả baseline có thể khác. Không xóa global policy hoặc tháo admission chỉ để lab giống bảng minh họa.

### 8.4. Manifest workloads đầy đủ

Lưu thành file `np-union-workloads.yaml` trên máy của bạn. File gồm **một Deployment API**, **hai Service** và **ba Pod client**, không chứa NetworkPolicy để có thể quan sát trạng thái ban đầu.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-lab
  namespace: np-union-lab
  labels:
    app: api-lab
spec:
  replicas: 1
  revisionHistoryLimit: 2
  selector:
    matchLabels:
      app: api-lab
  template:
    metadata:
      labels:
        app: api-lab
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /data/api /data/metrics
              printf 'backend=api\nport=8080\npod=%s\n' "$POD_NAME" > /data/api/index.html
              printf 'backend=metrics\nport=9090\npod=%s\n' "$POD_NAME" > /data/metrics/index.html
              httpd -p 8080 -h /data/api
              exec httpd -f -p 9090 -h /data/metrics
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http-api
              containerPort: 8080
              protocol: TCP
            - name: http-metrics
              containerPort: 9090
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http-api
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: data
              mountPath: /data
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: data
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: api-http
  namespace: np-union-lab
spec:
  type: ClusterIP
  selector:
    app: api-lab
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http-api
---
apiVersion: v1
kind: Service
metadata:
  name: api-metrics
  namespace: np-union-lab
spec:
  type: ClusterIP
  selector:
    app: api-lab
  ports:
    - name: http
      protocol: TCP
      port: 9090
      targetPort: http-metrics
---
apiVersion: v1
kind: Pod
metadata:
  name: frontend-client
  namespace: np-union-lab
  labels:
    role: frontend
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 7200"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: monitor-client
  namespace: np-union-lab
  labels:
    role: monitor
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 7200"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: qa-client
  namespace: np-union-lab
  labels:
    role: qa
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 7200"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

**Vì sao dùng hai Service?** Để gọi rõ `api-http:8080` hoặc `api-metrics:9090`, trong khi cả hai Service dẫn tới **cùng Pod `app=api-lab`**. NetworkPolicy ingress chọn **Pod đích**, không chọn Service object theo tên; allow rules phải dựa nguồn và destination port thực.

**Vì sao hai tiến trình HTTP trong một container?** Script khởi tạo một BusyBox `httpd` background ở 8080 và một `httpd -f` ở 9090. Nó chỉ phục vụ nội dung giả từ `emptyDir`, không cần root hoặc token API. Readiness kiểm tra port 8080. Nếu image/runtime của cluster không có BusyBox `httpd` hoặc policy không cho cấu hình này, dùng image lab đã được platform team duyệt; **không hạ quyền bảo mật** để ép chạy.

### 8.5. Quan sát trước khi thêm policy

~~~bash
kubectl apply -f np-union-workloads.yaml
kubectl -n np-union-lab rollout status deployment/api-lab --timeout=180s
kubectl -n np-union-lab wait pod/frontend-client --for=condition=Ready --timeout=120s
kubectl -n np-union-lab wait pod/monitor-client --for=condition=Ready --timeout=120s
kubectl -n np-union-lab wait pod/qa-client --for=condition=Ready --timeout=120s

kubectl -n np-union-lab get pods --show-labels -o wide
kubectl -n np-union-lab get service api-http api-metrics
kubectl -n np-union-lab get endpointslices
kubectl -n np-union-lab get networkpolicies
~~~

Thử kết nối mới từ từng client:

~~~bash
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/

kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/

kubectl -n np-union-lab exec monitor-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/

kubectl -n np-union-lab exec qa-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/
~~~

Ví dụ response:

~~~text
backend=api
port=8080
pod=api-lab-...
~~~

hoặc:

~~~text
backend=metrics
port=9090
pod=api-lab-...
~~~

Khi chưa policy nào chọn API ingress và các lớp khác hoạt động, các kết nối trên **được NetworkPolicy chuẩn cho phép**. Nếu chúng đã timeout, hãy kiểm tra DNS, Service endpoints, readiness, listener hoặc global/vendor policy thay vì tiếp tục áp default-deny làm khó điều tra hơn.

### 8.6. Policy thứ nhất — default-deny riêng API ingress

Lưu vào `np-deny-api.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-api-ingress
  namespace: np-union-lab
spec:
  podSelector:
    matchLabels:
      app: api-lab
  policyTypes:
    - Ingress
  ingress: []
~~~

Sau khi kiểm tra đúng namespace và selector:

~~~bash
kubectl apply -f np-deny-api.yaml
kubectl -n np-union-lab describe networkpolicy default-deny-api-ingress

# Thử kết nối MỚI sau khi CNI đã hội tụ.
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/

kubectl -n np-union-lab exec monitor-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/

kubectl -n np-union-lab exec qa-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/
~~~

**Kỳ vọng:** cả ba bị chặn ở ingress API, thường là timeout/exit code khác 0. **Không kỳ vọng HTTP 403**, vì NetworkPolicy thường drop traffic ở datapath trước HTTP server.

**Điều cần thấy:** DNS lookup tới Service vẫn có thể hoạt động vì client chưa bị cô lập egress; policy này chọn **server API Pod ingress**. Nếu server readiness probe vẫn hoạt động, không suy ra policy bị vô hiệu vì node/kubelet traffic có ngoại lệ riêng.

### 8.7. Policy thứ hai — mở frontend vào API port 8080

Lưu thành `np-allow-frontend.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-8080
  namespace: np-union-lab
spec:
  podSelector:
    matchLabels:
      app: api-lab
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

~~~bash
kubectl apply -f np-allow-frontend.yaml
kubectl -n np-union-lab get networkpolicies

# Frontend → API:8080 được mở.
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/

# Frontend → metrics:9090 vẫn không có allow.
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/

# Monitor → metrics:9090 vẫn không có allow.
kubectl -n np-union-lab exec monitor-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/
~~~

**Kỳ vọng:** chỉ frontend:8080 hoạt động trong ba phép thử, default-deny vẫn tồn tại. Đây là ví dụ đầu tiên của **phép hợp {} ∪ {frontend:8080}**.

### 8.8. Policy thứ ba — mở monitor vào metrics port 9090

Lưu thành `np-allow-monitor.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-monitor-9090
  namespace: np-union-lab
spec:
  podSelector:
    matchLabels:
      app: api-lab
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: monitor
      ports:
        - protocol: TCP
          port: 9090
~~~

~~~bash
kubectl apply -f np-allow-monitor.yaml
kubectl -n np-union-lab get networkpolicies

# Hai phép thử được phép, do hai policy khác nhau.
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/
kubectl -n np-union-lab exec monitor-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/

# Hai phép thử không được phép.
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-metrics:9090/
kubectl -n np-union-lab exec monitor-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/
~~~

**Kỳ vọng:** frontend:8080 và monitor:9090 hoạt động. Hai kết nối “chéo” vẫn bị chặn. Đây là **hợp của hai tập peer-port được định nghĩa đầy đủ**, không phải cho phép mọi tổ hợp frontend/monitor với mọi port 8080/9090.

### 8.9. Policy thứ tư — QA được mở, sau đó đóng lại

Lưu `np-allow-qa.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-qa-8080
  namespace: np-union-lab
spec:
  podSelector:
    matchLabels:
      app: api-lab
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: qa
      ports:
        - protocol: TCP
          port: 8080
~~~

~~~bash
kubectl apply -f np-allow-qa.yaml

# QA có thể vào 8080 trong khi hai allow cũ vẫn còn.
kubectl -n np-union-lab exec qa-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/

# Không đổi default-deny, chỉ xóa policy mở riêng QA.
kubectl -n np-union-lab delete networkpolicy allow-qa-8080

# Sau khi policy được CNI reconcile, kết nối QA mới phải bị chặn
# nếu không policy nào khác đang cho phép.
kubectl -n np-union-lab exec qa-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/
~~~

**Kết luận lab:** cùng một Pod server luôn bị chọn bởi `default-deny-api-ingress`. Quyền của frontend, monitor, QA **được cộng thêm hoặc gỡ đi độc lập** theo trạng thái các allow policies. Xóa policy QA không “tăng độ ưu tiên” của default-deny; nó chỉ **bỏ một phần tử khỏi phép hợp**.

### 8.10. Đọc hiện trạng policy, không đoán từ tên

~~~bash
kubectl -n np-union-lab get networkpolicies
kubectl -n np-union-lab get networkpolicies -o yaml
kubectl -n np-union-lab get pods --show-labels -o wide
kubectl -n np-union-lab describe networkpolicy default-deny-api-ingress
kubectl -n np-union-lab describe networkpolicy allow-frontend-8080
kubectl -n np-union-lab describe networkpolicy allow-monitor-9090
~~~

Đặt bảng kiểm kê:

| Policy | Pod đích được chọn | Chiều | Nguồn | Port |
| --- | --- | --- | --- | --- |
| `default-deny-api-ingress` | `app=api-lab` | Ingress | Không rule allow | Không |
| `allow-frontend-8080` | `app=api-lab` | Ingress | `role=frontend` cùng namespace | TCP/8080 |
| `allow-monitor-9090` | `app=api-lab` | Ingress | `role=monitor` cùng namespace | TCP/9090 |
| `allow-qa-8080` nếu còn | `app=api-lab` | Ingress | `role=qa` cùng namespace | TCP/8080 |

Không có yêu cầu "chạy lại Pod" chỉ để NetworkPolicy API resource được cập nhật; CNI thông thường reconcile rule trên các Pod được chọn. Tuy nhiên, một kết nối đang sống có thể tiếp tục theo conntrack/session tùy implementation, nên **dùng các kết nối mới để kiểm chứng**.

### 8.11. Gỡ một allow không bảo đảm chặn nếu có allow rộng khác

Trong namespace lab, giả sử một người lỡ tạo policy:

~~~yaml
# CHỈ LÀ MẪU CẢNH BÁO — KHÔNG APPLY TRONG LAB.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: accidentally-allow-all-api
  namespace: np-union-lab
spec:
  podSelector:
    matchLabels:
      app: api-lab
  policyTypes: [Ingress]
  ingress:
    - {}
~~~

Khi policy này tồn tại, **mọi client** có thể vào API trên mọi port theo NetworkPolicy chuẩn, bất kể ba allow cụ thể hay default-deny. **Xóa `allow-qa-8080` không làm QA bị chặn**. Muốn biết lý do phải kiểm kê toàn bộ policies đang chọn API, không chỉ rule mà bạn vừa chỉnh.

Vì mục đích an toàn, lab chính **không yêu cầu apply** policy mở tất cả này; chỉ phân tích trên giấy. Hãy dùng kiểm thử ở namespace test riêng nếu tổ chức có kịch bản review tác động cho phép.

### 8.12. Dọn tài nguyên đúng quyền sở hữu

~~~bash
kubectl config current-context
kubectl -n np-union-lab get deployments,services,pods,networkpolicies

# Xóa đúng ba policy còn lại của lab nếu đã tạo.
kubectl -n np-union-lab delete networkpolicy \
  default-deny-api-ingress allow-frontend-8080 allow-monitor-9090 \
  --ignore-not-found

# Policy QA đã xóa ở bước trên; lệnh này chỉ xác nhận không còn.
kubectl -n np-union-lab delete networkpolicy allow-qa-8080 \
  --ignore-not-found

# Xóa chính xác các workload trong file lab.
kubectl delete -f np-union-workloads.yaml

# Kiểm tra tài nguyên còn lại.
kubectl -n np-union-lab get deployments,services,pods,networkpolicies
~~~

Chỉ xóa namespace `np-union-lab` nếu **bạn tự tạo riêng và đã xác nhận không còn resource người khác sở hữu**. Không xóa NetworkPolicy toàn namespace/cluster bằng selectors không xác minh; không đụng default-deny có sẵn do platform/security team quản lý.

### 8.13. Khi lab không có CNI enforcement

Nếu áp default-deny mà request vẫn được:

1. Xác minh Pod server **thật sự mang label `app=api-lab`**.
2. Xác minh `policyTypes: [Ingress]` và `ingress: []` không bị sai namespace.
3. Xác minh request thật đi tới Pod API (response `backend=api` hoặc `backend=metrics`), không phải cache/proxy khác.
4. Xác minh namespace không nằm ngoài cơ chế enforcement và CNI plugin có hỗ trợ NetworkPolicy.
5. Dùng telemetry/drop flows của CNI nếu được phép, sau khi đợi reconcile.

Nếu CNI không thực thi, hãy ghi **BLOCKER: không có NetworkPolicy enforcement** trong báo cáo lab; **không coi thử nghiệm đã chứng minh default-deny**. Không tự cài/thay CNI hoặc host firewall chỉ để lab cho đúng bảng.

## 9. Runbook: tại sao default-deny vẫn cho kết nối?

Một câu hỏi rất phổ biến:

> “Tôi đã tạo `default-deny`, tại sao Pod vẫn kết nối được?”

Đừng ngay lập tức khẳng định Kubernetes/CNI lỗi. Theo thứ tự, hãy xác minh **có chọn đúng Pod, có cô lập đúng chiều, có policy nào khác cho phép, có ngoại lệ traffic từ node, và CNI có enforcement**.

### 9.1. Sơ đồ điều tra

~~~mermaid
flowchart TD
    A["Kết nối tưởng bị deny nhưng vẫn thành công"] --> B{"Nguồn/đích/port thực là gì?"}
    B --> C["Xem Pod IP, labels, namespace, Service endpoint"]
    C --> D{"NetworkPolicy chọn đúng Pod và đúng chiều?"}
    D -->|Không| E["Sửa scope: podSelector, namespace, policyTypes"]
    D -->|Có| F{"Policy khác có allow phù hợp?"}
    F -->|Có| G["Union cho phép traffic; review policy mở rộng"]
    F -->|Không| H{"Traffic từ node/hostNetwork/NAT/đường ngoại lệ?"}
    H -->|Có hoặc chưa rõ| I["Phân tích CNI, datapath và nguồn IP thực"]
    H -->|Không| J{"CNI hỗ trợ và đang enforcement?"}
    J -->|Không| K["Không đủ bảo đảm NetworkPolicy; báo platform team"]
    J -->|Có| L["Quan sát flow logs, sync delay, connection state"]
~~~

### 9.2. Bước 1 — Xác định luồng đang thử

Ghi rõ:

~~~text
Source namespace:
Source Pod name/UID:
Source Pod IP:
Source labels:
Destination namespace:
Destination Pod name/UID:
Destination Pod IP:
Destination Service name / ClusterIP (nếu qua Service):
Destination port/protocol:
Test time:
Network policy expected:
Actual result:
~~~

**Không dùng tên Service thay cho Pod đích trong phép tính selector.** NetworkPolicy `podSelector` chọn Pod, trong khi Service có selector và EndpointSlice riêng. Traffic thực có thể được load balance tới một backend khác với Pod bạn định kiểm tra.

Các lệnh chỉ đọc trong namespace lab:

~~~bash
kubectl config current-context
kubectl -n np-union-lab get pods --show-labels -o wide
kubectl -n np-union-lab get services -o wide
kubectl -n np-union-lab get endpointslices
kubectl -n np-union-lab get networkpolicies
~~~

### 9.3. Bước 2 — Tính tập policy áp dụng cho Pod đích

~~~bash
kubectl -n np-union-lab get networkpolicies -o yaml
kubectl -n np-union-lab get pod TEN_API_POD -o yaml
~~~

Đối với mỗi NetworkPolicy cùng namespace, đọc:

1. `spec.podSelector` có chọn Pod `TEN_API_POD` theo **labels hiện tại** không?
2. `policyTypes` có `Ingress` nếu đang chẩn đoán traffic vào Pod không?
3. Nếu có, từng `ingress[]` đang cho phép những `from` và `ports` nào?
4. Có rule `ingress: - {}`, bỏ `from` hay bỏ `ports` làm phạm vi rộng bất ngờ không?
5. Có NetworkPolicy khác chọn cùng Pod dù tên không nhắc tới API không, ví dụ `allow-common-metrics` với `podSelector: {}`?

**Không chỉ tìm file tên `default-deny`**. Một policy tên `team-shared-allow` có thể là nguyên nhân thực của quyền truy cập.

### 9.4. Bước 3 — Tính egress ở nguồn

Nếu traffic **bị chặn** dù ingress đã allow, hãy tiếp tục đọc các policy **chọn client Pod ở chiều Egress**. Nếu client bị cô lập egress mà không có allow tới server IP/Pod/port, kết nối vẫn không hoạt động.

Ví dụ:

~~~text
P1 ở API: allow frontend → TCP/8080 ingress
P2 ở frontend: default-deny egress

→ Frontend có thể bị chặn bởi P2 dù P1 đã allow.
~~~

Khắc phục đúng là thêm **egress allow hẹp** ở frontend (nếu giao tiếp hợp lệ), không mở toàn bộ ingress của API.

### 9.5. Bước 4 — Kiểm tra labels thật, không đoán

~~~bash
kubectl -n np-union-lab get pods --show-labels
kubectl get namespaces --show-labels
kubectl -n np-union-lab describe networkpolicy TEN_POLICY
~~~

Những lỗi thường gặp:

- Policy chọn `app=api` nhưng Pod thực có `app=api-v2`.
- Policy ở namespace `payments` trong khi Pod thực ở `payments-staging`.
- Peer `podSelector` chỉ chọn cùng namespace, người viết tưởng chọn toàn cluster.
- Người viết muốn AND namespace+Pod nhưng đặt thành hai mục OR riêng.
- Namespace label `team` đã được một automation thay đổi.
- Label `role=frontend` bị gắn nhầm vào Pod debug/QA, khiến Pod này được allow.

### 9.6. Bước 5 — Đọc đúng `policyTypes`

~~~yaml
spec:
  podSelector: {}
  policyTypes: [Ingress]
  ingress: []
~~~

Chỉ cô lập **Ingress**. Nếu một Pod được chọn bởi policy này vẫn kết nối **ra ngoài**, kết quả đó **không mâu thuẫn** với chính sách: egress chưa hề bị cô lập bởi policy này.

Ngược lại:

~~~yaml
spec:
  podSelector: {}
  policyTypes: [Egress]
  egress: []
~~~

không mặc nhiên chặn **kết nối vào** Pod.

### 9.7. Bước 6 — Kiểm tra network path và connection state

Nếu có nhiều NetworkPolicy đúng selector và không có allow mong đợi, xem tiếp:

- Network plugin/CNI đang chạy và có **NetworkPolicy enforcement** không?
- Luồng đi **Pod IP trực tiếp** hay qua Service, NodePort, LoadBalancer, proxy/sidecar?
- Pod dùng `hostNetwork` hay có traffic từ chính node của Pod?
- Có CNI-specific/global policy ngoài NetworkPolicy chuẩn không?
- Kết nối mới hay HTTP keep-alive/conntrack từ trước khi apply?
- Đã đợi policy reconcile đủ chưa?
- CNI flow logs báo **allowed**, **denied** hay không thấy flow?

**Không restart CNI agent, kube-proxy, CoreDNS, node hay xóa tất cả Pod production** như bước chẩn đoán đầu tiên. Đây là hành động ảnh hưởng rộng, phải theo runbook platform team.

### 9.8. Bước 7 — Truy ngược nguồn tạo policy

Trong môi trường GitOps, không chỉ nhìn object hiện tại:

- Policy đến từ Helm chart, Kustomize overlay, operator, admission hay chỉnh tay?
- `metadata.ownerReferences`/labels/annotations có chỉ ra controller quản lý không?
- Một release mới có thêm policy allow rộng cho telemetry/monitoring không?
- Một namespace/workload đổi labels có bị policy chọn lại không?
- Có ai sửa manifest bằng Git nhưng chưa đồng bộ xuống cluster không?
- Nếu xóa policy bằng `kubectl`, GitOps có tự tạo lại không?

Sửa ở **source of truth** theo owner và quy trình change review; không lặp lệnh xóa khi controller đang reconcile.

## 10. Runbook: tại sao kết nối bị chặn dù đã có allow?

Trường hợp ngược lại cũng phổ biến: bạn tạo `allow-frontend-to-api` nhưng client vẫn timeout.

### 10.1. Kiểm tra từng lớp, đừng quy hết cho policy

~~~mermaid
flowchart TD
    A["frontend không vào được api"] --> B{"Client & API Pod Running/Ready?"}
    B -->|Không| C["Scheduler, image, CNI setup, probes, logs"]
    B -->|Có| D{"DNS Service phân giải?"}
    D -->|Không| E["DNS, egress DNS policy, resolver"]
    D -->|Có| F{"Service có endpoint đúng?"}
    F -->|Không| G["Service selector, Pod labels/readiness"]
    F -->|Có| H{"Egress nguồn & ingress đích allow?"}
    H -->|Không| I["Cộng dồn egress/ingress policies"]
    H -->|Có| J{"Backend process listen đúng port?"}
    J -->|Không| K["targetPort/container listener/interface"]
    J -->|Có| L["CNI route, vendor policies, host firewall, MTU"]
~~~

Lệnh cơ bản:

~~~bash
kubectl -n np-union-lab get deployment api-lab
kubectl -n np-union-lab get pods -o wide
kubectl -n np-union-lab get services api-http api-metrics
kubectl -n np-union-lab get endpointslices
kubectl -n np-union-lab get networkpolicies -o yaml
kubectl -n np-union-lab get events --sort-by=.metadata.creationTimestamp
~~~

### 10.2. DNS có thể bị egress policy chặn

Khi client không phân giải `api-http`, thử bằng IP Pod/Service theo quy trình chẩn đoán được phép để tách lỗi DNS khỏi TCP. Nhưng **đừng dùng hard-code Pod IP làm giải pháp production**; Pod IP thay đổi qua Deployment rollout.

Nếu client egress bị cô lập:

- Có allow UDP/TCP 53 tới đúng CoreDNS/NodeLocal resolver không?
- Resolver thực dùng ClusterIP, NodeLocal DNSCache hay host DNS?
- CNI enforcement đánh giá Service VIP trước/sau DNAT như thế nào?
- DNS service/backend có Ready không?

**Một policy cho API ingress không làm DNS ở client tự được phép nếu client có default-deny egress.**

### 10.3. Service backend port và NetworkPolicy port không phải một

Giả sử:

~~~text
Client → Service api-http:80 → Pod api:8080
~~~

Đối tượng NetworkPolicy dùng `ports[].port` theo port của lưu lượng tới Pod đích ở tầng datapath. Nếu policy chỉ allow TCP/80 trong khi lưu lượng được DNAT tới endpoint TCP/8080, có thể không đạt kết quả mong đợi. **Đừng chỉ nhìn Service port mà quên targetPort và plugin behavior**.

Trong lab chính, Service được đặt port **8080** và **9090** giống container để loại bớt sự nhầm lẫn và làm rõ phép hợp.

### 10.4. Không phải mọi timeout là NetworkPolicy

| Triệu chứng | Khả năng | Gợi ý kiểm tra |
| --- | --- | --- |
| `no such host`/`NXDOMAIN` | DNS/tên Service sai | `nslookup`, resolver config, Service namespace |
| TCP timeout | NetworkPolicy, route, firewall, backend không phản hồi | CNI flows, Pod/Service endpoints, ingress/egress |
| `connection refused` | Không có listener hoặc đường đi trả RST | Process bind, port, readiness |
| HTTP 404 | Ứng dụng không có route | Path/backend logs |
| HTTP 401/403 | Authn/authz, WAF, gateway | Redacted logs, request ID, credentials scope |
| HTTP 503 | Upstream/Service endpoints không Ready | EndpointSlice, probe, controller |
| HTTP 429 | Rate limit/quota | API metrics, request rate |
| TLS verify error | Certificate/CA/SNI/hostname | TLS chain/clock, không tắt verification |
| Chỉ lỗi khác node | Cross-node CNI/underlay/MTU | Node placement, flow/route telemetry |

NetworkPolicy thông thường drop kết nối trước khi HTTP server xử lý, nên việc client nhận **HTTP status rõ ràng** thường cho biết đã đi được tới một thành phần ứng dụng/proxy nào đó. Nó **không loại trừ** các policy khác, nhưng giúp thu hẹp tầng lỗi.

### 10.5. Kiểm thử từ đúng nguồn

Tránh chạy `kubectl exec` vào Pod server rồi gọi `localhost:8080` để kết luận client được phép. Localhost trong cùng Pod có đặc điểm khác đường Pod-to-Pod. Phải thử **từ client Pod mang nhãn/namespace thực**.

Trong lab:

~~~bash
# Nguồn đúng là frontend-client, đích là Service api-http.
kubectl -n np-union-lab exec frontend-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/

# Nguồn khác sẽ có quyết định policy khác.
kubectl -n np-union-lab exec qa-client -c client -- \
  wget -T 3 -qO- http://api-http:8080/
~~~

Thậm chí khi hai client nằm trên **cùng node**, policy dựa trên Pod/Namespace labels, không mặc nhiên dựa trên node placement.

## 11. Case study: “Đã có default-deny nhưng staging vẫn mở API”

### 11.1. Bối cảnh

Một hệ thống thương mại điện tử có:

- `checkout-api` trong namespace `payments`, nhận TCP/8080.
- `web-frontend` trong namespace `frontend` là client hợp lệ.
- `analytics-job` ở namespace `analytics` không được phép gọi API thanh toán.
- `monitor-agent` cần scrape metrics ở TCP/9090.

Platform team đã triển khai:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: baseline-deny-checkout
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: checkout-api
  policyTypes: [Ingress]
  ingress: []
~~~

Tiếp theo là hai allow policies:

~~~text
P1: frontend(namespace=frontend, role=web)
    được phép → checkout-api:8080

P2: monitor(namespace=observability, role=scraper)
    được phép → checkout-api:9090
~~~

Giả sử mọi selector/port đều được viết chính xác và CNI thực thi.

### 11.2. Thay đổi gây sự cố

Một chart giám sát được nâng cấp, sinh thêm policy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-shared-checkout-debug
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: checkout-api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector: {}
      ports:
        - protocol: TCP
          port: 8080
~~~

Ý định của kỹ sư là “cho Pod debug vào API trong giai đoạn bảo trì”, nhưng `namespaceSelector: {}` nghĩa là **mọi namespace**. Policy mới cho phép Pod từ bất kỳ namespace nào tới TCP/8080, trong phạm vi NetworkPolicy chuẩn.

Kết quả: `analytics-job` bây giờ có thể vào API nếu các tầng khác cũng cho phép, **dù `baseline-deny-checkout` vẫn tồn tại**.

### 11.3. Phân tích bằng phép hợp

~~~text
AllowedIngress(checkout-api)
  = {}                                 # baseline default-deny
    UNION {frontend/web → 8080}        # P1
    UNION {observability/scraper → 9090} # P2
    UNION {mọi namespace/Pod → 8080}   # P3

→ TCP/8080 từ analytics-job được phép bởi P3.
~~~

**Không có cơ chế “P0 deny đứng trước P3 allow”** trong `NetworkPolicy` chuẩn. Tên/tuổi policy P0 không quan trọng.

### 11.4. Cách phát hiện và sửa

1. Xác minh flow: client ở namespace `analytics` gọi đúng backend `checkout-api` TCP/8080.
2. Kiểm tra API Pod labels, mọi ingress policy chọn nó và egress ở nguồn.
3. Phát hiện policy P3 có peer `namespaceSelector: {}`.
4. Xác định chart/release/owner sinh ra P3; không xóa vô tội vạ một policy đang có người quản lý.
5. Thay P3 bằng selector hẹp **namespace được phê duyệt AND Pod role debug cụ thể**, nếu thật sự có nhu cầu và đã review.
6. Deploy qua GitOps, kiểm tra kết nối mới từ frontend, monitor và analytics, bảo đảm API nghiệp vụ vẫn khỏe.
7. Bổ sung CI policy lint để phát hiện allow-all ingress hoặc peer selector rỗng trên workload nhạy cảm.
8. Xem audit/telemetry để xác định có kết nối trái phép thực sự trong khoảng policy rộng tồn tại không.

### 11.5. Rule sửa đúng ý định

Nếu team thực sự muốn cho **Pod `role=debugger` trong namespace `platform-debug`** vào TCP/8080, peer phải kết hợp:

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: platform-debug
        podSelector:
          matchLabels:
            role: debugger
    ports:
      - protocol: TCP
        port: 8080
~~~

**Đây là điều kiện AND.** Hai mục `-` riêng sẽ là OR và có thể vô tình cho toàn bộ Pod ở namespace debug hoặc Pod cùng namespace với policy có role debugger.

Dẫu vậy, một Pod có label `role=debugger` không tự là bằng chứng danh tính/ủy quyền. Cần kiểm soát RBAC, quyền sửa workload labels, admission và danh tính workload, đặc biệt khi liên quan hệ thống thanh toán.

### 11.6. Bài học về rollout và sự cố

Sự cố xảy ra **không phải vì default-deny biến mất**, mà vì **một allow mới đã mở rộng tập quyền**. Nếu quá trình khôi phục chỉ thêm một default-deny thứ hai hoặc đổi tên default-deny thành `deny-all-high-priority`, nó **không khắc phục được** phép hợp. Phải sửa policy allow nguồn gốc.

## 12. Thiết kế production cho NetworkPolicy cộng dồn

### 12.1. Tách policy theo trách nhiệm nhưng kiểm soát hợp chung

Chia nhỏ policies có lợi:

- `baseline-default-deny` do platform/security quản lý.
- `allow-frontend-to-checkout` do chủ service phê duyệt.
- `allow-monitoring-to-metrics` do team observability quản lý.
- `allow-db-egress` do team backend quản lý.

Tuy vậy, **chia nhỏ không có nghĩa quyền tự động an toàn**. Các policy đều hợp lại; team thứ ba có thể mở rộng access ngoài ý định của chủ service. Cần có quy trình review **tổng tập allow trên mỗi workload**, không chỉ từng file độc lập.

### 12.2. Mô hình least privilege

| Quyết định | Cần giới hạn |
| --- | --- |
| Pod nào được bảo vệ? | `spec.podSelector` chính xác, namespace đúng |
| Nguồn ingress nào? | Namespace **và** Pod labels, tránh namespaceSelector trống |
| Đích egress nào? | Pod/Namespace cụ thể hoặc external CIDR/proxy được quản lý |
| Port/protocol nào? | Chỉ listener thật cần thiết, ví dụ TCP/8080, TCP/9090 |
| Ai được sửa policy? | RBAC/PR approval/owner/admission |
| Ai được sửa labels? | Quyền tạo/patch Deployment/Pod/Namespace, automation |
| Ai có thể thêm policy khác? | Review tổng hợp, policy-as-code, alert |
| Khi policy thay đổi? | Test regression cả nguồn hợp lệ và nguồn không hợp lệ |

### 12.3. Phân quyền tạo policy có ý nghĩa an ninh

Trong API chuẩn, người có quyền **tạo NetworkPolicy** cùng namespace có thể viết một policy mở toàn bộ traffic tới Pod đã isolated bằng default-deny. Vì vậy:

- **Không chỉ khóa sửa/xóa `default-deny`**; phải quản lý quyền **tạo policy khác** có thể mở thêm.
- Phân quyền theo namespace và tổ chức, dùng admission/policy engine khi có yêu cầu stricter isolation.
- Review quyền sửa Pod/Namespace labels, vì selectors dùng chính các nhãn đó.
- Đặt ownership và approval cho những policy cho phép nguồn từ namespace không đáng tin hoặc CIDR rộng.
- Phân biệt chuẩn NetworkPolicy với global/vendor policies có deny priorities; không gán semantics vendor cho API chuẩn.

### 12.4. Admission và policy-as-code

Một pipeline có thể lint manifest để phát hiện:

1. `policyTypes` không tường minh.
2. `podSelector: {}` ở policy allow mà không có lý do.
3. `ingress: - {}`, `egress: - {}` hoặc rule thiếu `from/to/ports`.
4. `namespaceSelector: {}` hoặc `ipBlock: 0.0.0.0/0`/`::/0` không được phê duyệt.
5. Nhầm OR/AND do cách xuống dòng `from`/`to`.
6. Cho phép port/protocol không đúng app listener.
7. Policy mới chọn workload nhạy cảm mà không qua owner review.
8. Service/Pod/Namespace labels không khớp policy dự kiến.

Scanner/linter **không thể chứng minh mọi kết nối thực bị chặn**. Cần kết hợp test traffic trong staging có CNI enforcement, policy inventory và flow telemetry.

### 12.5. Cách review một PR có thêm NetworkPolicy

Một reviewer nên hỏi:

~~~text
1. Policy chọn những Pod nào hôm nay?
2. Nó có thể chọn thêm Pod nào sau rollout/scale/label change?
3. Chiều nào được cô lập?
4. Rule nào mở từ nguồn/đến đích nào, protocol/port nào?
5. Có policy khác đã cho phép cùng luồng không?
6. Chính sách mới thêm bao nhiêu quyền vào hợp hiện có?
7. Có ảnh hưởng DNS, probes, egress database/API không?
8. Có bảo đảm CNI/enforcement và test tiêu cực không?
9. Có rollback tránh downtime không?
10. Owner, audit và service SLO theo dõi ra sao?
~~~

**Test tiêu cực quan trọng như test thành công:** không đủ để chứng minh frontend có thể gọi API; phải kiểm tra QA/analytics **không thể** gọi endpoint không được phê duyệt.

### 12.6. HPA và rollout không làm thay đổi quy tắc cộng dồn

Khi HPA tăng `Deployment.spec.replicas`, các Pod mới có labels theo Pod template, do đó có thể tự nằm trong tập chọn của NetworkPolicy hiện tại. **Không cần tạo một policy cho mỗi Pod IP mới**.

Nhưng khi rollout đổi labels:

~~~text
Deployment v1 Pod label: app=api
Deployment v2 Pod label: app=api-v2
NetworkPolicy selector: app=api
~~~

thì Pod v2 có thể **không còn bị chọn bởi policy**. Nếu không có policy khác chọn chúng, v2 có thể trở thành không isolated theo NetworkPolicy ở chiều tương ứng. Thay đổi label/selector là thay đổi **bề mặt quyền mạng**, phải được review cùng Deployment rollout.

Điều ngược cũng xảy ra: policy `podSelector: {}` sẽ chọn cả Pod mới trong namespace, có thể cô lập traffic khiến rollout không đạt Ready nếu thiếu allow rules.

### 12.7. Bảo vệ DNS, metrics và egress theo topology thực

Khi chuyển dần sang default-deny egress:

- Xem resolver Pod thực sử dụng: CoreDNS Service, NodeLocal DNSCache, custom DNS hoặc proxy.
- Cho phép đúng DNS port/protocol và destination phù hợp CNI.
- Liệt kê external dependencies (database, registry/runtime auth, API đối tác, control planes) theo quyền.
- Tách monitoring egress/ingress, readiness lẫn liveness theo luồng thật.
- Test cả cross-node, cross-namespace và các replicas mới.
- Đánh giá ảnh hưởng của service mesh sidecars, admission webhooks và network gateways.

**Không copy nguyên một DNS allow policy từ cluster khác** nếu labels, namespace, resolver IP hoặc plugin khác.

### 12.8. Quan sát tập allow, không chỉ đọc một file

Nên duy trì inventory:

| Workload | Ingress isolated? | Egress isolated? | Các nhóm ingress allow | Các nhóm egress allow |
| --- | --- | --- | --- | --- |
| `checkout-api` | Có | Có | frontend:8080, monitor:9090 | DB:5432, DNS:53, payment API:443 |
| `web-frontend` | Có | Có | ingress controller:8080 | checkout:8080, DNS:53 |
| `metrics-agent` | Theo thiết kế | Có | telemetry collector | metrics endpoints:9090, DNS nếu cần |

Đây là **bảng mẫu**, không tự sinh từ Kubernetes core API. Với cluster thật, phải xây từ policy manifests/labels, CNI-specific rules và kiểm tra flows. Thay đổi một NetworkPolicy có thể ảnh hưởng nhiều workload nếu selector rộng.

### 12.9. GitOps và thay đổi theo trạng thái mong muốn

Một NetworkPolicy được áp qua GitOps có thể bị controller **tạo lại** nếu bạn xóa thủ công bằng `kubectl`. Vì vậy:

1. Xác định source of truth và owner của policy.
2. Kiểm tra rendered YAML thực, đặc biệt object rỗng do Helm templates.
3. Review quyền mở rộng/thu hẹp theo phép hợp.
4. Thay đổi qua PR/phê duyệt, có negative connection tests.
5. Quan sát CNI policy reconciliation, Service readiness và SLO.
6. Có rollback để khôi phục đúng tập allow, không tạo allow-all tạm thời rồi quên dọn.

Đừng chạy các bước xóa/sửa policy trực tiếp trong production chỉ để “thử ngay” khi GitOps đang điều khiển trạng thái mong muốn.

## 13. Những ngộ nhận cần sửa ngay

**"Default-deny là deny rule có ưu tiên cao nhất."** Sai đối với NetworkPolicy chuẩn. Nó cô lập một chiều và **không tự bổ sung allow**, nhưng policy khác có thể cho phép traffic.

**"Policy nào apply sau cùng sẽ thắng."** Sai. Không có priority theo thứ tự apply ở API NetworkPolicy chuẩn; trạng thái cuối dùng hợp các allow rules.

**"Có ba policy thì kết nối phải thỏa cả ba."** Sai. Trong **cùng chiều**, các allow rules **cộng dồn theo OR**, không phải giao. Tuy nhiên, kết nối Pod-to-Pod phải thỏa cả egress nguồn và ingress đích nếu các chiều đó đã bị cô lập.

**"Một policy cho frontend:8080 và một policy cho monitor:9090 làm cả hai nguồn gọi cả hai port."** Sai. Phép hợp giữ từng cặp nguồn/port được rule cụ thể cho phép; không tự lấy mọi tổ hợp chéo.

**"Xóa default-deny luôn mở hết traffic."** Không chắc. Nếu policy ingress khác vẫn chọn Pod, Pod vẫn isolated ở ingress và chỉ traffic match allow rules mới được phép.

**"Xóa allow-qa bảo đảm QA bị deny."** Không chắc. Policy khác có thể đang cho QA hoặc mọi nguồn vào port đó.

**"Tạo object NetworkPolicy thành công nghĩa là đã chặn."** Sai nếu CNI không hỗ trợ/thực thi. Phải kiểm thử trong môi trường thật.

**"Chính sách Ingress tự chặn Egress."** Sai. Hai chiều độc lập.

**"Ingress ở đích allow là đủ, không cần xem nguồn."** Sai nếu nguồn có egress isolation.

**"NetworkPolicy chọn Service theo name."** Sai. API chuẩn chọn Pod/namespace/IP peers; Service có dataplane và selector/endpoint riêng.

**"`podSelector: {}` nghĩa là không chọn Pod nào."** Sai. Nó chọn **mọi Pod trong namespace của policy**.

**"`ingress: []` giống `ingress: - {}`."** Sai. Một bên không thêm rule allow; một bên có thể cho phép mọi ingress.

**"Hai mục `from` là AND."** Sai. Các mục peer riêng là OR. NamespaceSelector + PodSelector **trong cùng peer** mới AND.

**"Peer `podSelector` không có namespaceSelector chọn mọi Pod trong cluster."** Sai. Nó chọn Pod cùng namespace với NetworkPolicy.

**"Một allow TCP/443 chứng minh chỉ truy cập được API HTTPS đối tác."** Sai. NetworkPolicy không kiểm tra FQDN hay TLS/HTTP semantics chuẩn.

**"Tạo default-deny egress nhưng DNS vẫn chạy thì policy chắc chắn sai."** Không chắc. Node/hostNetwork/NodeLocal DNSCache và vendor implementation có thể có ngoại lệ/đường đi khác; cần kiểm chứng CNI path.

**"NetworkPolicy thay thế TLS, RBAC và Secret."** Sai. Chúng bảo vệ các lớp khác nhau.

**"Không ping được nghĩa là TCP bị NetworkPolicy deny."** Sai. ICMP behavior không đủ chứng minh TCP connectivity.

**"Label là danh tính không thể giả mạo."** Sai. Quyền sửa Pod/Namespace labels và admission quyết định độ tin cậy của selector.

**"Thêm NetworkPolicy allow không thể làm bảo mật kém đi vì default-deny vẫn còn."** Sai. Thêm allow có thể mở rộng tập traffic được phép ngay lập tức khi policy có hiệu lực.

## 14. Bài tập thực hành tư duy và đáp án

### Bài tập 1 — Hợp hay giao?

Một Pod `api` được chọn bởi P1 cho `frontend→TCP/8080` và P2 cho `monitor→TCP/9090`. Cần kết nối phải thỏa cả P1 và P2 không?

**Gợi ý đáp án:** Không. Đây là **hợp** trong cùng chiều. Frontend:8080 hoặc monitor:9090 được policy ingress cho phép; không phải phải thuộc cả hai tập.

### Bài tập 2 — Default-deny cùng tồn tại

P0 là `ingress: []`, chọn `app=api`. P1 cho frontend→8080, cũng chọn `app=api`. Frontend có bị P0 chặn không?

**Gợi ý đáp án:** Không theo NetworkPolicy chuẩn nếu egress/đường mạng khác cho phép. P0 đóng góp tập rỗng; P1 đóng góp frontend:8080.

### Bài tập 3 — Thêm một policy mở tất cả

Một engineer thêm policy có `ingress: - {}` chọn API, trong khi default-deny vẫn còn. Điều gì xảy ra?

**Gợi ý đáp án:** Policy mới có thể cho phép mọi ingress vào API theo NetworkPolicy chuẩn. Default-deny không phủ quyết. Đây là thay đổi mở rộng quyền rất lớn.

### Bài tập 4 — Xóa default-deny nhưng vẫn bị chặn

Pod chỉ có P0 default-deny và P1 allow frontend:8080. Bạn xóa P0 nhưng request QA→8080 vẫn timeout. Có mâu thuẫn với mô hình không?

**Gợi ý đáp án:** Không. P1 vẫn chọn API ingress nên API vẫn **isolated**; tập allow vẫn chỉ chứa frontend:8080. Ngoài ra còn có thể có policy/hạ tầng khác.

### Bài tập 5 — Không có policy nào

Không có NetworkPolicy chuẩn nào chọn server ingress; client egress cũng không bị cô lập. NetworkPolicy có chặn TCP/8080 không?

**Gợi ý đáp án:** Không theo NetworkPolicy chuẩn. Nhưng Service, route, firewall, CNI, listener hoặc authentication vẫn có thể khiến kết nối thất bại.

### Bài tập 6 — Hai chiều độc lập

API ingress allow frontend→8080, frontend có `policyTypes: [Egress]` và `egress: []`. Kết nối frontend→API được không?

**Gợi ý đáp án:** Không theo NetworkPolicy chuẩn. Nguồn bị cô lập egress và không có allow; cần egress allow đúng đích/port, đồng thời ingress API vẫn phải phù hợp.

### Bài tập 7 — Ingress-only policy

Một policy chọn `app=api` có `policyTypes: [Ingress]`, `ingress: []`. Pod API chủ động gọi external API qua HTTPS có bị policy này cô lập egress không?

**Gợi ý đáp án:** Không. Chính policy đó chỉ cô lập ingress. Cần xem có egress policy khác chọn API không và các lớp firewall/route.

### Bài tập 8 — `podSelector: {}`

Policy ở namespace `payments` khai báo `podSelector: {}`. Nó chọn Pod thuộc namespace nào?

**Gợi ý đáp án:** **Mọi Pod trong namespace payments**, không chọn toàn bộ cluster.

### Bài tập 9 — `namespaceSelector: {}`

Một ingress peer có `namespaceSelector: {}`, không kèm Pod selector. Nó chọn phạm vi nào?

**Gợi ý đáp án:** Các Pod thuộc **mọi namespace**. Nếu port cũng không giới hạn hoặc rule không hạn chế, có thể mở rộng traffic rất lớn.

### Bài tập 10 — AND giữa namespace và Pod

Bạn muốn chỉ Pod `role=web` từ namespace `frontend` vào checkout API. Hai selector phải cấu trúc thế nào?

**Gợi ý đáp án:** `namespaceSelector` và `podSelector` phải nằm **cùng một phần tử trong danh sách `from`**, để tạo AND. Tách thành hai phần tử sẽ thành OR.

### Bài tập 11 — Hai mục from là OR

Rule có:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        team: frontend
  - podSelector:
      matchLabels:
        role: web
~~~

Một Pod không có `role=web` nhưng nằm trong namespace `team=frontend` có thể được phép không?

**Gợi ý đáp án:** Có thể được phép nếu port/protocol và điều kiện khác phù hợp, vì **mục namespaceSelector là một peer OR** với mục podSelector.

### Bài tập 12 — Policy cùng namespace và Pod selector peer

NetworkPolicy ở `payments` có `from: [{podSelector: {matchLabels: {role: frontend}}}]`. Pod `role=frontend` ở namespace `frontend` có được chọn làm nguồn không?

**Gợi ý đáp án:** Không chỉ bằng peer này. `podSelector` không kèm `namespaceSelector` trong peer chọn Pod **cùng namespace payments**. Muốn nguồn khác namespace phải có namespaceSelector phù hợp.

### Bài tập 13 — Không có tích Descartes

P1 cho frontend→8080; P2 cho monitor→9090. Frontend có tự được phép vào 9090 vì port 9090 xuất hiện ở P2 không?

**Gợi ý đáp án:** Không. Peer và port trong từng rule gắn với nhau; union chỉ thêm những luồng từng rule thực sự cho phép.

### Bài tập 14 — Thứ tự apply

Ở staging, nhóm tạo `allow-frontend` trước rồi `default-deny`; ở production tạo ngược lại. Trạng thái cuối giống nhau. Có lý do nào mà production phải ưu tiên default-deny hơn không?

**Gợi ý đáp án:** Không có precedence theo thứ tự apply trong API chuẩn. Tuy vậy, **thời điểm chuyển tiếp** có thể khác và cần quản trị an toàn.

### Bài tập 15 — Xóa riêng một allow

Có hai policy cùng cho QA vào API:8080, một theo `role=qa` và một theo `namespaceSelector: {}`. Xóa policy `role=qa` có chặn QA không?

**Gợi ý đáp án:** Không, bởi allow rộng còn tồn tại. Phải xét **mọi policy chọn API** và phép hợp cuối.

### Bài tập 16 — Bị allow ingress nhưng DNS lỗi

Frontend có allow ingress vào API, nhưng frontend cũng có default-deny egress. `nslookup api-http` lỗi. Bạn sửa ở đâu trước?

**Gợi ý đáp án:** Xem egress DNS của frontend, resolver thật, CNI/Service DNS. Ingress allow ở API không bảo đảm client được phép hỏi DNS.

### Bài tập 17 — Thêm rule chỉ TCP 443

Policy egress có `ports: [{protocol: TCP, port: 443}]` nhưng **không khai báo `to`**. Có đúng là chỉ cho API thanh toán đáng tin không?

**Gợi ý đáp án:** Không. Nó có thể cho TCP/443 tới nhiều đích bất kỳ; NetworkPolicy chuẩn không giới hạn FQDN hoặc xác thực TLS service. Cần đúng đích/proxy/identity.

### Bài tập 18 — Service vs Pod port

Service `api-http` có `port: 80`, `targetPort: 8080`. NetworkPolicy ingress cho Pod chỉ liệt kê TCP/80, còn Pod listen 8080. Điều gì cần kiểm tra?

**Gợi ý đáp án:** Port đích sau Service translation thường là endpoint Pod:8080; phải xét port mà NetworkPolicy/CNI enforcement dùng và `targetPort`. Không giả định Service port 80 chính là Pod listener port.

### Bài tập 19 — Tên policy

Trong namespace có policy `deny-everything-super-high-priority` với `ingress: []` và policy `allow-everything` với `ingress: - {}`, cùng chọn Pod. Tên dài “high-priority” có tác dụng gì?

**Gợi ý đáp án:** Không có tác dụng ưu tiên trong NetworkPolicy chuẩn. Allow-all có thể mở toàn bộ traffic ingress mặc dù policy tên deny vẫn tồn tại.

### Bài tập 20 — Label workload đổi khi rollout

P0 default-deny chọn `app=orders`; Deployment version mới đổi Pod label thành `app=orders-v2`. Nếu không policy nào khác chọn Pod mới, có thể có rủi ro gì?

**Gợi ý đáp án:** Pod mới có thể **không bị cô lập** bởi P0 nữa và traffic được phép theo NetworkPolicy chuẩn ở chiều đó. Phải review selectors/labels cùng Pod template rollout.

### Bài tập 21 — NetworkPolicy được API chấp nhận nhưng vẫn thông

Bạn tạo default-deny, `kubectl get networkpolicy` hiển thị đúng, nhưng bất kỳ Pod nào cũng truy cập được. Có thể khẳng định ai đó đã thêm allow-all không?

**Gợi ý đáp án:** Chưa. Cần xét selectors, policyTypes, policies khác, CNI enforcement, hostNetwork/traffic từ node, NAT, existing connections và đường thử. API acceptance không chứng minh dataplane enforcement.

### Bài tập 22 — CNI vendor có deny rule

Một cluster dùng thêm CRD vendor có `deny` và `priority`. Có thể áp trực tiếp công thức union của chuẩn NetworkPolicy để dự đoán mọi kết nối không?

**Gợi ý đáp án:** Không. Phải hiểu CRD/vendor semantics và thứ tự enforcement của CNI. Công thức union mô tả các **Kubernetes NetworkPolicy chuẩn** khi xét độc lập, không bảo đảm toàn bộ policy stack của mọi CNI.

### Bài tập 23 — Ping và TCP

Pod A không ping được Pod B nhưng `wget http://B:8080` thành công. Có nên kết luận TCP được phép là một lỗi enforcement vì ping không được?

**Gợi ý đáp án:** Không. ICMP và TCP có semantics/thực thi khác; kiểm tra đúng protocol/port ứng dụng và CNI flow evidence.

### Bài tập 24 — Rule không có from

~~~yaml
ingress:
  - ports:
      - protocol: TCP
        port: 8080
~~~

Nguồn nào được phép vào Pod được policy chọn?

**Gợi ý đáp án:** Rule không có `from` sẽ cho phép ingress TCP/8080 **từ mọi nguồn theo NetworkPolicy chuẩn**, không chỉ frontend. Đây là trường hợp phải review cẩn thận.

### Bài tập 25 — Review Pull Request

Một PR thêm allow policy `namespaceSelector: {}` cho API thanh toán và nói “đã có default-deny nên không mở rộng quyền”. Bạn phản biện thế nào?

**Gợi ý đáp án:** Default-deny không phủ quyết allow. `namespaceSelector: {}` có thể chọn mọi namespace, làm rộng ingress. Phải yêu cầu namespace + Pod selectors hẹp, quyền/owner review, test nguồn không được phép và xem policy tổng hợp.

### Bài tập 26 — PolicyTypes ngầm định

Một tác giả bỏ `policyTypes`, chỉ viết `podSelector: {}` và `egress: []`. Họ dự định chặn egress toàn namespace. Có nên chấp nhận không?

**Gợi ý đáp án:** Không nên suy luận ý định từ cấu trúc mơ hồ. Với defaulting của NetworkPolicy, khi không có egress rules và không khai báo policyTypes, Egress có thể **không** được đánh dấu isolated như họ tưởng; cần khai báo tường minh `policyTypes: [Egress]` và `egress: []` rồi kiểm thử.

## 15. Checklist vận hành và tổng kết

### 15.1. Trước khi tạo policy

- [ ] Biết namespace chính xác và owner của workload.
- [ ] Xác minh CNI hỗ trợ enforcement; không chỉ dựa vào API object.
- [ ] Xem Pod labels hiện tại và Pod template labels của Deployment/StatefulSet/DaemonSet.
- [ ] Xác định Pod nào cần bị cô lập ở chiều ingress/egress.
- [ ] Khai báo `policyTypes` rõ ràng.
- [ ] Xem **tất cả policy đã chọn Pod**; không chỉ một file có tên default-deny.
- [ ] Xác định từng peer và destination port/protocol, không mở rộng ngoài nhu cầu.
- [ ] Kiểm tra cấu trúc namespaceSelector + podSelector (AND) và nhiều peers (OR).
- [ ] Tránh dùng `ingress: - {}` hoặc `egress: - {}` vô tình.
- [ ] Hiểu rule không có `from`/`to`/`ports` có thể rộng hơn dự kiến.
- [ ] Review quyền tạo NetworkPolicy và quyền sửa Pod/Namespace labels.

### 15.2. Khi triển khai default-deny

- [ ] Không áp trên namespace chia sẻ/production nếu chưa có inventory dependencies.
- [ ] Chuẩn bị allow rules cần thiết cho ứng dụng, DNS, monitoring và external services.
- [ ] Kiểm tra Service selector/EndpointSlice/targetPort, không nhầm Service port với Pod port.
- [ ] Xác định ứng dụng có yêu cầu cross-namespace hay cross-node không.
- [ ] Có kiểm thử từ client hợp lệ **và** client không được phép.
- [ ] Theo dõi readiness, availability, latency, lỗi TCP và ứng dụng trong rollout.
- [ ] Có rollback được review, không dùng allow-all làm giải pháp chữa cháy lâu dài.
- [ ] Ghi nhận thời gian policy/CNI hội tụ và thử kết nối mới.

### 15.3. Khi một kết nối vẫn hoạt động ngoài mong đợi

- [ ] Xác định source/destination Pod, port, protocol, namespace và thời điểm.
- [ ] Xác minh policy chọn Pod đích đúng labels và đúng `Ingress`.
- [ ] Tính **hợp mọi ingress allow rules** của các policy chọn đích.
- [ ] Tìm allow-all, namespaceSelector rỗng hoặc rule thiếu from/ports.
- [ ] Kiểm tra nguồn là Pod bình thường, hostNetwork hay node traffic.
- [ ] Kiểm tra global/vendor policies và CNI implementation.
- [ ] Dùng kết nối mới và flow telemetry, không suy luận từ session cũ.
- [ ] Nếu sửa, cập nhật đúng GitOps source of truth và thực hiện review tác động.

### 15.4. Khi một kết nối bị chặn ngoài mong đợi

- [ ] Xác minh cả egress nguồn **và** ingress đích.
- [ ] Kiểm tra DNS có được cho phép và resolver thực tế đúng không.
- [ ] Xác nhận listener, Service port, targetPort và EndpointSlice Ready.
- [ ] Kiểm tra NetworkPolicy ở cả namespace nguồn/đích, cùng Pod labels thực.
- [ ] Phân biệt policy drop với DNS error, timeout, TCP reset, TLS error và HTTP status.
- [ ] Xem CNI flow/drop reasons khi có quyền; không tự restart CNI.
- [ ] Xác minh test đi từ **đúng client Pod**, không phải localhost trên server.
- [ ] Ghi lại mọi thay đổi và kiểm chứng sau rollback.

### 15.5. Bảng nhớ nhanh

| Trường hợp | Quy tắc NetworkPolicy chuẩn |
| --- | --- |
| **Không policy chọn Pod ở một chiều** | Chiều đó không isolated, NetworkPolicy chuẩn không chặn |
| **Một hay nhiều policy chọn Pod ở một chiều** | Hợp mọi allow rules của các policy cùng chiều |
| **`default-deny` + `allow-frontend`** | Frontend vẫn được phép đúng rule |
| **`default-deny` + `allow-all`** | Allow-all có thể mở toàn bộ traffic tương ứng |
| **Xóa một policy allow** | Mất phần allow của policy đó, trừ khi policy khác cũng allow |
| **Hai ingress rules/policies** | OR giữa các tập kết nối được phép |
| **Peer namespaceSelector + podSelector cùng phần tử** | AND giữa namespace và Pod labels |
| **Hai mục `from`/`to` riêng** | OR giữa peers |
| **Ports trong một rule** | OR các ports, kết hợp peer/port theo rule |
| **Ingress đích và egress nguồn** | Cả hai phải cho phép nếu mỗi chiều đã isolated |
| **CNI không enforcement** | API object không đủ chứng minh traffic được chặn |
| **Labels thay sau rollout** | Phạm vi policy có thể thay đổi ngay khi selectors không còn khớp |

### 15.6. Tư duy kiểm tra theo 5 câu hỏi

Khi nhìn một request giữa hai Pod, hãy trả lời tuần tự:

1. **Pod nào thật sự là nguồn và đích?** Ghi namespace, labels, port và protocol.
2. **Chiều nào đang isolated?** Ingress ở đích, egress ở nguồn hay cả hai?
3. **Policy nào chọn từng Pod cho từng chiều?** Đừng lọc theo tên policy trước.
4. **Hợp các allow rules chính xác là gì?** Đọc AND/OR, selectors và ports, tránh tự nhân chéo nguồn/port.
5. **Dataplane có thực thi kết quả không?** CNI enforcement, NAT/service path, node exceptions, policies khác và thử nghiệm kết nối mới.

**Kết luận:** `NetworkPolicy` chuẩn Kubernetes là **mô hình cho phép cộng dồn**, không phải một danh sách deny/allow có ưu tiên. Khi Pod bị cô lập ở một chiều, những policy chọn Pod ấy **cùng đóng góp hợp các luồng được phép**. Một policy `default-deny` chỉ đóng góp **tập rỗng**, không thể phủ quyết allow của policy khác. Kết nối Pod-to-Pod còn cần thỏa **egress của nguồn và ingress của đích** khi các chiều tương ứng bị cô lập.

Áp dụng vào vận hành an toàn: hãy quản lý selectors/labels và quyền tạo policy, review **tập allow tổng hợp**, kiểm thử cả nguồn được phép và không được phép, xác minh CNI thực thi và ghi nhận thay đổi qua GitOps. Khi triển khai, cập nhật, scheduling hoặc autoscaling tạo Pod mới, hiểu **tính cộng dồn** giúp bảo vệ workload trước mở quyền ngoài ý muốn mà không phá các luồng cần thiết cho Service, DNS, storage, monitoring và ứng dụng.



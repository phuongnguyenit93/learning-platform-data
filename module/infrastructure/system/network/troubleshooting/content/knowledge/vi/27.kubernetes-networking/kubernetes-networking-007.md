# Kiểm tra NetworkPolicy theo cả ingress và egress

Một ứng dụng `checkout` chạy trong Kubernetes gọi dịch vụ `payments` qua địa chỉ `payments.payments.svc.cluster.local:8443`. DNS trả địa chỉ ClusterIP chính xác và `kubectl get pods` cho thấy các Pod đều `Running`, `Ready`. Nhưng kết nối TCP timeout. Người vận hành tìm thấy một NetworkPolicy ở namespace `payments` có rule cho phép ingress TCP/8443 từ namespace `checkout` và kết luận “firewall Kubernetes đã mở”. Kết luận này **chưa đủ**: Pod nguồn trong `checkout` có thể đang bị **egress isolation** và không được phép gửi tới Pod đích; hoặc rule ingress chứa `namespaceSelector` và `podSelector` nhưng label không khớp. Ngay cả khi cả hai chiều chính sách đúng, lỗi vẫn có thể nằm ở DNS, Service endpoint, CNI data plane, routing, TCP listener, TLS hoặc HTTP.

Bài thuộc chương **Kubernetes** của module `NETWORK_TROUBLESHOOTING`: luyện quy trình chẩn đoán từ triệu chứng và phạm vi ảnh hưởng qua DNS, IP, routing, TCP, TLS và HTTP; dùng bằng chứng thay vì sửa cấu hình theo phỏng đoán. Chủ đề trực tiếp là **đánh giá NetworkPolicy chuẩn Kubernetes theo cả ingress và egress**: xác định Pod nào được chọn, luồng nào được cho phép, giới hạn những gì policy không kiểm soát và cách đối chiếu với traffic thật. Mọi lệnh thu thập trong bài ưu tiên **chỉ đọc**; YAML policy là **ví dụ để hiểu cơ chế/lab có phê duyệt**, không được tự áp dụng lên cluster đang vận hành.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt **ingress** tới Pod đích và **egress** rời Pod nguồn, tách chúng khỏi Kubernetes **Ingress resource**, Gateway API và các rule ở cloud/VPC.
- Diễn giải chính xác `podSelector`, `namespaceSelector`, `ipBlock`, `policyTypes`, `ingress`/`egress`, `ports`, `protocol` và port number.
- Tính trạng thái **isolated/not isolated** của từng Pod **theo từng hướng**; hiểu chính sách **additive allow**, không có quy tắc ưu tiên/deny trong NetworkPolicy API chuẩn.
- Đánh giá một kết nối Pod A → Pod B khi **cả egress A và ingress B** phải cho phép flow tương ứng; hiểu return traffic trên kết nối đã cho phép.
- Phân biệt **AND** của `namespaceSelector + podSelector` trong **cùng một peer** với **OR** giữa **hai peer riêng**.
- Dùng `kubectl` chỉ đọc để kiểm labels/namespaces, NetworkPolicies, Pod IP, Service/EndpointSlice, protocol/port, CNI và trạng thái DNS.
- Thiết kế ma trận test giữa namespaces, hướng đi/chiều về, TCP/UDP, IPv4/IPv6, Pod IP vs Service VIP, endpoint external, trên các cửa sổ thời gian xác định.
- Khoanh vùng lỗi **NetworkPolicy** với DNS, kube-proxy/eBPF Service translation, SNAT/DNAT, NodeLocal DNSCache, route, proxy, TLS/HTTP và lỗi do CNI không triển khai enforcement.
- Viết báo cáo bằng chứng có mức chắc chắn, đề xuất thay đổi policy **hẹp nhất**, có kiểm thử dương tính/âm tính và kế hoạch rollback.

## 2. Kubernetes NetworkPolicy đang kiểm soát điều gì?

**NetworkPolicy** là tài nguyên Kubernetes `networking.k8s.io/v1`, tồn tại **trong namespace**, chọn các **Pods** theo label và mô tả những kết nối ingress/egress **được cho phép** ở lớp IP/transport theo khả năng triển khai của plugin mạng.

| Đối tượng | Ý nghĩa trong bài | Không nên nhầm với |
| --- | --- | --- |
| **NetworkPolicy ingress** | Luồng **đi vào Pod được policy chọn** | Resource `Ingress` dùng route HTTP/HTTPS vào cluster |
| **NetworkPolicy egress** | Luồng **đi ra Pod được policy chọn** | Internet gateway, NAT gateway hoặc egress proxy |
| **Namespace** | Phạm vi tồn tại của policy, tập Pods ban đầu | Phạm vi của một Service DNS khác namespace |
| **Pod selector** | Chọn Pod theo labels; có phạm vi namespace theo vị trí selector | Deployment name hoặc Kubernetes Service selector một cách tự động |
| **Peer selector** | Chọn nguồn (ingress) hay đích (egress) có thể giao tiếp | IP thực khi qua NAT/Service, không phải luôn cùng nghĩa |
| **Port/protocol** | Điều kiện L4 trên flow đã match peer | URL path, TLS SNI, HTTP verb, JWT hoặc application authorization |

**Giới hạn căn bản:** NetworkPolicy chuẩn không định nghĩa chính sách URL, HTTP headers, DNS hostname hay certificate trust. Muốn quản lý theo identity/FQDN/L7 hoặc có **explicit deny/priority**, một số CNI có **các custom policies/CRDs riêng**; đó không phải ngữ nghĩa mặc định của `kind: NetworkPolicy` chuẩn và phải được kiểm tra riêng.

### 2.1. Kiến trúc một request giữa hai namespace

~~~mermaid
flowchart LR
    A["Pod checkout/api<br/>namespace checkout"] --> E["Egress policy của Pod nguồn<br/>phải cho phép"]
    E --> D["DNS/service routing<br/>ClusterIP → backend Pod"]
    D --> I["Ingress policy của Pod đích<br/>phải cho phép"]
    I --> B["Pod payments/server<br/>namespace payments"]
    B -. "Return traffic của kết nối được phép" .-> A
~~~

Sơ đồ chỉ biểu diễn **logic kiểm tra**, không khẳng định thứ tự xử lý egress policy và DNAT/Service lookup cố định trên mọi CNI. Một cluster có thể thực thi policy bằng iptables, nftables, eBPF hoặc nền tảng khác, và **địa chỉ được nhìn thấy tại policy hook** có thể phụ thuộc việc NAT xảy ra trước/sau. Với vấn đề Service VIP/NodePort/LoadBalancer, phải xác minh implementation thực.

## 3. Luật quyết định: mặc định allow, sau đó isolate theo hướng

Trong **mô hình NetworkPolicy chuẩn**:

1. Nếu một Pod **không được bất kỳ NetworkPolicy nào chọn cho hướng ingress**, ingress của nó được xem là **không bị cô lập** bởi NetworkPolicy chuẩn và mặc định được phép ở hướng đó.
2. Tương tự, nếu **không policy nào chọn Pod cho hướng egress**, egress được mặc định cho phép bởi NetworkPolicy chuẩn.
3. Một khi **ít nhất một policy chọn Pod và bao gồm hướng đó trong `policyTypes`**, Pod bị **isolated cho hướng tương ứng**. Các rule **allow** từ tất cả policy chọn Pod ở hướng đó được cộng hợp; ngoài các rule cho phép, luồng bị chặn theo NetworkPolicy chuẩn.
4. Policy không tạo thứ tự firewall `rule 1 → rule 2 → first-match`, cũng không có field `deny` tiêu chuẩn.
5. Pod nguồn bị egress-isolated và Pod đích bị ingress-isolated thì **cả hai** phải đồng thời cho phép luồng. Nếu một phía không isolated, phía đó không cản flow bởi NetworkPolicy chuẩn, nhưng các lớp khác có thể cản.

### 3.1. Bảng quyết định Pod A → Pod B

| Egress A | Ingress B | Kết quả ở lớp NetworkPolicy chuẩn |
| --- | --- | --- |
| A không bị egress-isolated | B không bị ingress-isolated | **Allow** bởi lớp NetworkPolicy |
| A allow tới B:port | B không bị ingress-isolated | **Allow** bởi lớp NetworkPolicy |
| A không bị egress-isolated | B allow từ A:port | **Allow** bởi lớp NetworkPolicy |
| A allow tới B:port | B allow từ A:port | **Allow** bởi lớp NetworkPolicy |
| A block tới B:port | B allow từ A:port | **Block**: nguồn egress không cho phép |
| A allow tới B:port | B block từ A:port | **Block**: đích ingress không cho phép |
| A block | B block | **Block** ở ít nhất hai phía |

Từ **allow ở lớp NetworkPolicy** không suy ra TCP sẽ handshake được: Service có thể không có endpoints, firewall node/cloud chặn, server không listen, VPN route sai, TLS verify fail hoặc CNI không enforce chính sách đúng.

### 3.2. Các rule được cộng hợp, không “deny ghi đè allow”

Ví dụ Pod B được ba NetworkPolicies chọn:

- Policy 1: cho ingress TCP/8443 từ namespace `checkout`.
- Policy 2: cho ingress TCP/8443 từ namespace `reporting`.
- Policy 3: chỉ định `policyTypes: [Ingress]` nhưng **không có ingress rules**.

Kết quả là **hợp (union)** các nguồn được cho phép từ Policy 1 và 2. Policy 3 **không xóa** những allow của policy khác. Vì vậy một policy tên `deny-all` không thể “cấm lại” flow mà policy khác đã cho phép theo NetworkPolicy API chuẩn.

**Ngoại lệ bên ngoài phạm vi:** Một số CNI triển khai additional global/network policies, explicit deny hoặc priority. Chúng **có thể khiến traffic bị chặn** ngay khi NetworkPolicies chuẩn cùng cho phép. Cần kiểm cả extension, host firewall và cloud policy nếu tổ chức có dùng.

## 4. Định nghĩa từ khóa và ngữ nghĩa selector

| Field | Nằm ở đâu? | Ý nghĩa |
| --- | --- | --- |
| `metadata.namespace` | NetworkPolicy | Namespace chứa policy; `spec.podSelector` xét Pods trong namespace này |
| `spec.podSelector` | Cấp policy | Chọn Pods **được policy bảo vệ** trong namespace đó |
| `spec.policyTypes` | Cấp policy | Hướng `Ingress`, `Egress` hoặc cả hai làm Pod bị isolation |
| `spec.ingress[]` | Cấp policy | Tập allow rules cho traffic **đến Pod được chọn** |
| `spec.egress[]` | Cấp policy | Tập allow rules cho traffic **rời Pod được chọn** |
| `ingress[].from[]` | Trong một ingress rule | Các nguồn được phép; một phần tử peer có thể kết hợp selectors |
| `egress[].to[]` | Trong một egress rule | Các đích được phép |
| `ports[]` | Trong một rule | Protocol + destination port(s) được phép |
| `namespaceSelector` | Trong peer | Chọn namespaces bằng labels |
| `podSelector` | Trong peer | Chọn Pod bằng labels; nếu cùng peer với namespaceSelector thì xét trong namespaces đã chọn |
| `ipBlock.cidr` | Trong peer | Chọn dải IP theo CIDR; `except` trừ các dải con hợp lệ |

### 4.1. `podSelector: {}` khác `namespaceSelector: {}`

- `spec.podSelector: {}` **ở cấp NetworkPolicy**: policy chọn **mọi Pod trong namespace chứa policy**.
- `podSelector: {}` **bên trong một peer không có namespaceSelector**: chọn **mọi Pod thuộc namespace của policy** (theo ngữ nghĩa peer đó).
- `namespaceSelector: {}` trong peer: chọn **mọi namespace**, và nếu không kèm podSelector thì không giới hạn các Pod theo label.
- `namespaceSelector: {}` cộng `podSelector: {matchLabels: {app: client}}` **trong cùng peer**: chỉ chọn Pod `app=client` ở **mọi namespace**.
- `ipBlock` là lựa chọn peer riêng, không ghép tùy ý với `podSelector`/`namespaceSelector` trong **cùng phần tử**.

**Không đánh đồng** một peer trống `{}` với `namespaceSelector: {}`: một rule `from: - {}` thường tương đương peer không có điều kiện, có thể rộng hơn bạn muốn. Khi thiết kế policy an toàn, viết selectors cụ thể và kiểm API semantics.

### 4.2. AND trong một peer; OR giữa các peer

Hai YAML sau **khác nghĩa**, dù đều chứa cùng hai selectors:

~~~yaml
# Ví dụ 1: CÙNG một phần tử from => namespace AND pod.
# Cho các Pod app=web TRONG namespace có label team=frontend.
from:
  - namespaceSelector:
      matchLabels:
        team: frontend
    podSelector:
      matchLabels:
        app: web
~~~

~~~yaml
# Ví dụ 2: HAI phần tử from => OR.
# Cho tất cả Pods ở namespace team=frontend HOẶC
# mọi Pod app=web trong namespace chứa chính policy.
from:
  - namespaceSelector:
      matchLabels:
        team: frontend
  - podSelector:
      matchLabels:
        app: web
~~~

Nếu chỉ sai một mức thụt dòng, policy có thể mở nguồn rộng ngoài dự kiến hoặc chặn nguồn bạn định cho phép. Khi debug cần **đọc YAML có thụt dòng**, không chỉ đọc phần mô tả văn bản ở `kubectl describe`.

## 5. Một NetworkPolicy làm Pod ingress-isolated khi nào?

Ví dụ một policy chỉ chọn Pods có `app=payments` trong namespace `payments`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-ingress-only
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payments
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: checkout
      ports:
        - protocol: TCP
          port: 8443
~~~

Với điều kiện CNI hỗ trợ NetworkPolicy và namespace label `kubernetes.io/metadata.name=checkout` tồn tại, policy trên:

- Chọn Pods **`app=payments`** trong namespace **`payments`**.
- Cho phép **ingress TCP/8443** từ các Pods thuộc namespace có tên `checkout`.
- **Không** tự cô lập egress của Pods payments vì `policyTypes` chỉ có `Ingress`.
- **Không** tự cho phép egress của Pods checkout nếu chúng đang bị egress isolation từ policy khác.
- **Không** chứng minh Pod payments thực sự **listen cổng 8443**, Service targetPort được cấu hình đúng hay TLS sẽ thành công.

Label `kubernetes.io/metadata.name` là nhãn namespace tiêu chuẩn được Kubernetes tự đặt trên các cluster hiện đại (từ Kubernetes 1.22). **Vẫn kiểm label thực bằng `kubectl get ns --show-labels`**; trong cluster cũ hoặc hệ thống đặc thù, dùng nhãn quản trị ổn định và duy nhất theo chính sách.

### 5.1. Vì sao policy có `ingress` không làm egress bị isolate?

NetworkPolicy có thể chỉ có một hướng. `policyTypes: [Ingress]` chọn ingress; **không có Egress** nên Pods được chọn không bị cô lập egress **bởi policy đó**. Tuy nhiên nếu **một policy khác** chọn cùng Pods với `policyTypes: [Egress]`, egress bị isolated. Muốn biết trạng thái thực, phải thu **tất cả** NetworkPolicies chọn Pod, không chỉ một file.

### 5.2. Defaulting của `policyTypes`

Để tránh cấu hình mơ hồ, **luôn ghi tường minh** `policyTypes` trong các ví dụ/đề xuất. Nếu trường này **không có**, Kubernetes thường mặc định thêm `Ingress` và thêm `Egress` khi spec có egress rules theo ngữ nghĩa API. Một policy chỉ có `egress: []` rỗng mà thiếu `policyTypes: [Egress]` **không phải** cách đáng tin cậy để tạo egress default-deny. Để cô lập egress mà không có allow rules, ghi rõ:

~~~yaml
policyTypes:
  - Egress
egress: []
~~~

**Đọc object được API lưu lại**, không chỉ source YAML từ Git; admission, defaults, GitOps controller và policy templating có thể tác động cấu hình.

## 6. Default deny chính xác cho ingress, egress và cả hai

Các manifest sau là **ví dụ học thuật**, không phải yêu cầu chạy `kubectl apply`.

### 6.1. Cô lập toàn bộ ingress trong một namespace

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

Policy chọn **mọi Pod trong namespace `demo`** và làm ingress của chúng bị isolated. Nếu **không có một policy nào khác allow ingress**, các kết nối ingress mới sẽ bị chặn bởi NetworkPolicy chuẩn. Nó **không** tự cô lập egress.

### 6.2. Cô lập toàn bộ egress trong một namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: demo
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

Trong namespace này, Pod sẽ không thể tạo kết nối egress mới đến DNS, database hoặc Internet nếu **không có allow policy khác**. Đừng áp lên namespace sản xuất mà chưa liệt kê dependency DNS, API, metrics, auth và các đường đi bắt buộc.

### 6.3. Cô lập cả hai hướng

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: demo
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

**Không có thứ tự policy “deny áp sau”**: nếu một policy khác cho phép một cổng/nguồn/đích, quyền đó vẫn được cộng vào allow set theo cùng hướng. Các restrictions ngoài NetworkPolicy chuẩn (CNI policies, node firewall, cloud SG) vẫn có thể ảnh hưởng.

### 6.4. Một rule rỗng có thể mở toàn bộ hướng tương ứng

~~~yaml
# RẤT RỘNG — ví dụ KHÔNG dùng trong production nếu không có chủ đích.
policyTypes:
  - Ingress
ingress:
  - {}
~~~

`ingress: - {}` nghĩa là tồn tại **một ingress allow rule không giới hạn nguồn/port**; nó không giống `ingress: []` nghĩa là **không có allow rule**. Với egress:

~~~yaml
# RẤT RỘNG — cho egress tới mọi đích/port theo NP chuẩn.
policyTypes:
  - Egress
egress:
  - {}
~~~

Đây là nguồn lỗi nguy hiểm khi chỉnh indentation hoặc phát sinh YAML qua template. Trước khi kết luận policy “default deny”, **phải đọc giá trị mảng thực**.

## 7. Hai phía cùng phải cho phép một kết nối

Giả sử:

~~~text
Pod nguồn: checkout/api-7f...  namespace=checkout
           labels: app=api, tier=frontend
           IP=10.244.1.20

Pod đích:  payments/pay-56...  namespace=payments
          labels: app=payments, tier=backend
          IP=10.244.2.30; listen TCP/8443

Service:  payments.payments.svc.cluster.local
          ClusterIP=10.96.20.40; port=8443 → targetPort=8443
~~~

Một luồng là **TCP `10.244.1.20:ephemeral → 10.244.2.30:8443`** sau khi Service được giải thành backend. Kiểm lần lượt:

1. **Nguồn checkout/api:** có policy chọn `app=api` với `Egress` không? Nếu có, allow peer có bao gồm payments Pod, protocol TCP, destination port 8443?
2. **Đích payments/pay:** có policy chọn `app=payments` với `Ingress` không? Nếu có, allow peer có bao gồm nguồn checkout Pod và TCP/8443?
3. Có các policies khác cũng chọn cùng Pods và **mở thêm allow** không?
4. Selector namespaces và pod labels thực có match không? Label **không khớp** nghĩa rule không áp cho đối tượng kỳ vọng.
5. Kết nối qua Service ClusterIP có được CNI đánh giá như Pod IP sau DNAT không? Kiểm implementation khi có bất thường.

### 7.1. Ví dụ egress phía checkout

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-to-payments
  namespace: checkout
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: payments
          podSelector:
            matchLabels:
              app: payments
      ports:
        - protocol: TCP
          port: 8443
~~~

Policy này là **egress allow** cho `app=api` ở namespace checkout đến Pods `app=payments` ở namespace payments, TCP destination port 8443. Nó **không cho phép DNS** nếu các Pods nguồn đang bị egress isolation và không có allow DNS khác. Nó cũng **không sửa** ingress ở namespace payments.

### 7.2. Ví dụ ingress phía payments

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-from-checkout
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payments
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: checkout
          podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8443
~~~

Khi cả hai selectors match, các allow rules cùng tồn tại, DNS đã được giải và CNI thi hành, NetworkPolicy chuẩn cho phép flow. **Điểm khác biệt với “mở một port ở firewall host”**: nguồn không được tự do mở mọi đích; đích cũng không mở cho mọi nguồn.

## 8. Port và protocol: luôn xác nhận destination port

| Ví dụ | Ý nghĩa | Bẫy |
| --- | --- | --- |
| `protocol: TCP; port: 8443` | Cho traffic TCP đến **destination port 8443** | Không có nghĩa source port 8443 |
| `protocol: UDP; port: 53` | Cho UDP DNS port 53 | Không tự cho TCP DNS khi response lớn/fallback |
| Không có `ports` ở một rule | Không giới hạn port/protocol của rule theo cơ chế NP | Dễ mở rộng vô ý |
| Chỉ có `port: 53` không ghi protocol | **TCP** mặc định nếu port/protocol dùng dạng này | Không tự allow UDP/53 |
| `port: "https"` | Named port, thường được giải theo port trên Pod đích | Không phải DNS name của Service port |
| `endPort` | Một dải destination ports khi được hỗ trợ bởi API/plugin | Cần xác minh phiên bản/CNI, không mặc định hỗ trợ mọi nơi |

### 8.1. Service port khác Pod targetPort

~~~yaml
# Service ví dụ: frontend gọi port 443 nhưng backend Pod nghe 8443.
apiVersion: v1
kind: Service
metadata:
  name: payments
  namespace: payments
spec:
  selector:
    app: payments
  ports:
    - name: https
      protocol: TCP
      port: 443
      targetPort: 8443
~~~

Với policy enforcement trên Pod backend theo luồng **đã DNAT**, destination port được xét thường là **8443**. Nhưng chính xác policy nhìn service port hay targetPort/Pod IP còn phụ thuộc cách Kubernetes Service được triển khai, NAT và CNI; vì vậy khi dùng ClusterIP cần **thử song song Pod IP/Service IP** trong lab hoặc qua endpoints được cho phép và đối chiếu CNI dataplane. Không lấy `Service port:443` làm bằng chứng rằng rule NetworkPolicy `port:443` chắc chắn đúng cho backend.

### 8.2. DNS dùng UDP và TCP, HTTPS có thể là TCP hoặc QUIC/UDP

DNS thông thường có UDP/53 và TCP/53; một số hệ thống dùng DoT/DoH hoặc NodeLocal DNSCache. HTTPS/HTTP2 thường dùng TCP/443, HTTP/3/QUIC dùng UDP/443. Nếu app chuyển sang QUIC, một NetworkPolicy chỉ allow TCP/443 **không tự cho UDP/443**. Đừng mở toàn bộ UDP khi chưa biết client/protocol thực.

## 9. DNS egress: lý do điển hình “Service không gọi được”

Sau khi áp egress isolation, ứng dụng gọi `payments.payments.svc.cluster.local` có thể báo:

~~~text
lookup payments.payments.svc.cluster.local:
  read udp 10.244.1.20:53312→10.96.0.10:53: i/o timeout
~~~

Trường hợp này còn chưa tới TCP payments: **DNS query itself bị chặn** (hoặc DNS khác đang lỗi). Một policy chỉ cho TCP/8443 đến Pods payments **không đủ** nếu ứng dụng còn cần DNS.

### 9.1. Ví dụ chỉ cho DNS egress tới CoreDNS Pods

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-to-cluster-dns
  namespace: checkout
spec:
  podSelector:
    matchLabels:
      app: api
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

Đây là **ví dụ chỉ dùng nếu** CoreDNS Pods thực có label `k8s-app=kube-dns` trong namespace `kube-system` **và dataplane cho phép match theo backend Pod**. Các cluster có thể dùng label khác, NodeLocal DNSCache ở địa chỉ link-local, DNS sidecar hoặc DNS proxy ngoài namespace; policy này có thể **không cho được DNS thực**. Luôn xác minh **Pod `/etc/resolv.conf`, kube-dns Service, EndpointSlices, IP/labels CoreDNS, DNS client path và CNI** trước khi chọn peer.

### 9.2. Lệnh chỉ đọc xác minh DNS

~~~bash
# Chọn đúng cluster context/namespace trước; các lệnh đều chỉ đọc.
kubectl config current-context
kubectl get svc -n kube-system -o wide
kubectl get pods -n kube-system --show-labels -o wide
kubectl get endpointslices -n kube-system -o wide

# Trong Pod đã tồn tại và được cấp phép exec:
kubectl exec -n checkout deploy/api -- cat /etc/resolv.conf

# Nếu image đã có công cụ, đừng cài package lên Pod production.
kubectl exec -n checkout deploy/api -- getent hosts payments.payments.svc.cluster.local
~~~

`kubectl exec` khởi chạy process trong workload, cần quyền RBAC và có thể ảnh hưởng nhỏ; với image distroless `getent` không có. `kubectl get endpointslices -n kube-system` có thể trả nhiều rows; chỉ lọc Service cụ thể sau khi xác định tên và labels. **Không tạo debug Pod bằng `kubectl run` trên production nếu chưa được phê duyệt**.

### 9.3. Khi DNS name không resolve nhưng Pod IP connect được

Đây là dấu hiệu cần tách **DNS egress/config** khỏi **Pod network path**. Tuy nhiên truy cập trực tiếp Pod IP có thể bypass Service, bỏ qua proxy hoặc thay TLS hostname, và backend IP sẽ thay đổi qua rollout. Không biến Pod IP thành cấu hình ứng dụng lâu dài chỉ để né DNS.

## 10. NetworkPolicy và Service: kiểm tra đường cuối cùng đến Pod

Kubernetes Service ClusterIP chọn một hoặc nhiều backend endpoints. **NetworkPolicy chuẩn chủ yếu chọn Pods**, không phải Service theo `metadata.name`. Vì vậy:

- `podSelector` của policy chọn **Pod labels**, không tự theo `Service.spec.selector` nếu hai selectors khác nhau.
- Khi app gọi `payments.payments.svc`, Service lookup có thể được triển khai bằng kube-proxy iptables/IPVS hoặc eBPF; kube-proxy có thể không tồn tại ở dataplane eBPF replacement.
- Destination/source IP và port **trước/sau DNAT/SNAT** có thể khác, đặc biệt với NodePort/LoadBalancer/ExternalTrafficPolicy/hairpin traffic.
- Một rule `ipBlock` match **Service ClusterIP** hay **backend Pod IP** là vấn đề phải kiểm tra CNI/NAT hook; không giả định mọi dataplane nhìn cùng tuple.

### 10.1. Chuỗi quan sát read-only

~~~bash
# Đúng context, endpoint Service và labels thực.
kubectl get svc payments -n payments -o yaml
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=payments -o wide
kubectl get pods -n payments --show-labels -o wide

# Policy của cả hai namespaces — không chỉ namespace Service.
kubectl get networkpolicy -n checkout -o yaml
kubectl get networkpolicy -n payments -o yaml
~~~

Quan sát:

1. Service port, targetPort, protocol, selector.
2. EndpointSlices chứa những Pod IPs/ports/ready state nào.
3. NetworkPolicy chọn Pod nào trong danh sách endpoints đó.
4. Client Pod đang dùng DNS A/AAAA nào, có qua proxy/sidecar không.
5. Khi cần chứng minh, test **cùng backend Pod IP và Service VIP** có kiểm soát (không phá TLS hostname), ghi khác biệt để điều tra Service translation.

### 10.2. Điểm cảnh giác với kube-proxy/eBPF

Nếu Pod IP:port được phép nhưng Service VIP:port lỗi, hãy kiểm **Service endpoint selection, kube-proxy/eBPF service handling, NodeLocal interception, port translation, session affinity và dataplane policy hook**. Không suy mặc định NetworkPolicy sai vì Pod label khớp; cũng không suy ClusterIP route đúng chỉ từ DNS thành công.

## 11. `ipBlock`: phù hợp external IP hơn là nhận diện Pods

`ipBlock.cidr` mô tả một dải địa chỉ IP, có thể trừ subnet con bằng `except`:

~~~yaml
# Ví dụ minh họa egress tới một dải external.
# 198.51.100.0/24 là TEST-NET dành cho tài liệu, không dùng
# như địa chỉ Internet thật khi thử kết nối.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: report-to-partner
  namespace: reporting
spec:
  podSelector:
    matchLabels:
      app: report
  policyTypes:
    - Egress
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

Ý nghĩa lý thuyết: cho TCP/443 từ Pods `app=report` đến IP trong `198.51.100.0/24` nhưng **loại trừ nửa trên `198.51.100.128/25`**. `except` phải là CIDR nằm trong `cidr` được chỉ định; đây không phải cú pháp “deny có priority” áp toàn cluster.

### 11.1. Vì sao không dùng `ipBlock` để nhận diện Pod nguồn?

Pod IPs là động, cluster có thể có nhiều Pod CIDRs; việc SNAT/DNAT xảy ra trước hay sau policy hook **khác giữa CNI**. Kubernetes NetworkPolicy API không định nghĩa một thứ tự NAT chung để đảm bảo `ipBlock` trên Pod IP/Service VIP hoạt động hệt nhau ở mọi plugin. Với traffic Pod-to-Pod thông thường, ưu tiên **`namespaceSelector/podSelector`**, không hardcode Pod IP.

### 11.2. Public endpoint có thể dùng nhiều IP và CDN

Nếu ứng dụng gọi `api.partner.example` qua Internet, NetworkPolicy chuẩn **không hỗ trợ chọn FQDN** theo tên miền; `ipBlock` chỉ biết CIDRs. DNS/CDN có thể đổi IP theo region/time, IPv4/IPv6, proxy và egress NAT. Một danh sách IP tĩnh có thể gây timeout khi endpoint đổi; yêu cầu FQDN egress policy phải được thiết kế qua **CNI extension/egress proxy/secure gateway** có hành vi được xác minh, chứ không gán khả năng này cho NetworkPolicy chuẩn.

## 12. Namespace labels và Pod labels: nguyên nhân “rule đúng mà không match”

Một policy được lưu hợp lệ không có nghĩa selector match đối tượng bạn tưởng.

### 12.1. Lệnh xác minh labels thực

~~~bash
kubectl get namespace checkout payments --show-labels
kubectl get pods -n checkout --show-labels -o wide
kubectl get pods -n payments --show-labels -o wide

# Kiểm một Pod được định danh trong incident.
kubectl get pod api-7f... -n checkout -o yaml
kubectl get pod pay-56... -n payments -o yaml

# Xem NetworkPolicies với YAML gốc API, không chỉ NAME/AGE.
kubectl get networkpolicy -n checkout -o yaml
kubectl get networkpolicy -n payments -o yaml
~~~

Tên Pod `api-7f...` và `pay-56...` là **placeholder**, phải thay tên thực do `kubectl get pods` trả. Manifest Pod/Policy có thể chứa env metadata, internal IPs hoặc annotations nhạy cảm; chỉ thu đúng quyền và redaction phù hợp.

### 12.2. Label selector xét equality/expressions, không xét “gần giống”

- `app: payments` khác `app: payment`, `app.kubernetes.io/name: payments` và `app: Payments`.
- `namespaceSelector.matchLabels.team: checkout` không phải chọn namespace tên `checkout` nếu nó **không được gán label team=checkout**.
- `matchExpressions` có các toán tử như `In`, `NotIn`, `Exists`, `DoesNotExist`; một policy có thể chọn nhiều hơn hoặc ít hơn `matchLabels` biểu thị.
- Labels trên Pods có thể khác Deployment template đang nhìn vì rollout/version/mutating admission/controller.
- Namespace labels cũng có thể do GitOps/automation thay đổi. Cần đọc **object effective tại thời điểm incident**, không chỉ file repo.

### 12.3. Policy tồn tại trong namespace đích, selectors có vai trò khác nhau

~~~text
NetworkPolicy metadata.namespace = payments
spec.podSelector = app=payments
  → Chọn payments Pods cần bảo vệ (trong payments namespace)

spec.ingress[].from[].namespaceSelector = name=checkout
  → Chọn namespace nguồn checkout

spec.ingress[].from[].podSelector = app=api
  → Trong namespace nguồn được chọn, giới hạn Pod app=api
~~~

Nếu người vận hành nhầm `spec.podSelector` thành source selector, họ có thể tạo policy chọn **Pod không tồn tại** tại namespace payments: YAML hợp lệ nhưng không cô lập hay mở traffic cho backend cần thiết.

## 13. Một số lỗ hổng chẩn đoán thường gặp

| Cách làm sai | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Chỉ xem policy namespace đích | Nguồn có thể bị egress-isolated | Thu policies chọn **cả Pod nguồn và Pod đích** |
| Một NetworkPolicy default-deny được coi như deny thắng mọi allow | NetworkPolicies chuẩn là **additive allow** | Tính union các rules cho mỗi hướng |
| `namespaceSelector` và `podSelector` viết thành hai phần tử peer | Trở thành **OR**, mở rộng nguồn/đích | Để chung một peer khi muốn **AND** |
| `podSelector: {}` ở cấp policy hiểu là mọi Pod mọi namespace | Thực tế chỉ mọi Pod **cùng namespace policy** | Ghi namespace và selection scope |
| Không đặt `policyTypes` khi muốn chặn egress với `egress: []` | Defaulting có thể chỉ cô lập ingress | Đặt tường minh `policyTypes: [Egress]` |
| Thấy `ingress: - {}` rồi gọi deny all | Đây là allow-all ingress rule | Phân biệt `[]` với `- {}` |
| Cho TCP/53 mà quên UDP/53 | DNS client thường dùng UDP/53 | Đọc DNS path, cho đúng protocol |
| Chỉ nhìn Service port 443 khi backend nghe 8443 | Service targetPort và policy hook có thể khác | So EndpointSlice backend ports và CNI path |
| Dùng `ipBlock` Pod CIDR như identity | Pod IP/NAT động, CNI khác nhau | Dùng namespace/pod selectors khi có thể |
| TCP test thất bại thì gọi policy drop | Có thể DNS/route/Service/listener/NAT | Thu lỗi từng pha và dataplane evidence |
| Tất cả Pods `Running` nghĩa network thông | Running/Ready không chứng minh mọi đường TCP/TLS | Probe đúng source, port, request và log |
| Cho ingress 443 là đủ HTTP/3 | QUIC dùng UDP/443 | Xác minh protocol thực |
| Một policy allow có nghĩa firewall cloud chắc chắn cho phép | Có nhiều lớp network policy | Đối chiếu CNI extension, node/cloud SG, host firewall |

## 14. Kiểm tra NetworkPolicy bằng Kubernetes API theo quy trình chỉ đọc

**Không bắt đầu bằng việc sửa policy.** Trước hết thu một **ảnh chụp cấu hình có timestamp** cho đúng cluster context, hai namespaces và Pod endpoints.

### 14.1. Xác nhận cluster/context và quyền

~~~bash
# Chỉ đọc: bảo đảm không nhầm cluster staging với production.
kubectl config current-context
kubectl cluster-info

# Kiểm quyền trên resource cụ thể, không đòi cluster-admin.
kubectl auth can-i get networkpolicies -n checkout
kubectl auth can-i list networkpolicies -n checkout
kubectl auth can-i get pods -n payments
kubectl auth can-i get endpointslices.discovery.k8s.io -n payments

# Ghi thời gian UTC ở máy chạy kubectl; đối chiếu clock của nodes.
date -u '+%Y-%m-%dT%H:%M:%SZ'
~~~

`kubectl cluster-info` có thể trả các endpoint quản trị nội bộ; chỉ dùng/ghi theo quyền. Không chuyển context bằng phỏng đoán. Nếu RBAC từ chối đọc policies ở một namespace, **báo khoảng trống bằng chứng**, không suy “namespace ấy không có NetworkPolicy”.

### 14.2. Thu chính xác đối tượng và labels

~~~bash
# Namespace labels thực và các Pod labels/IPs.
kubectl get ns checkout payments --show-labels
kubectl get pods -n checkout --show-labels -o wide
kubectl get pods -n payments --show-labels -o wide

# Tất cả policies trong hai namespaces, không chỉ policy có tên nghi vấn.
kubectl get netpol -n checkout -o yaml
kubectl get netpol -n payments -o yaml

# Mô tả một policy cụ thể, bổ trợ chứ không thay YAML.
kubectl describe networkpolicy checkout-to-payments -n checkout
kubectl describe networkpolicy payments-from-checkout -n payments

# Service và endpoint backend hiện có.
kubectl get svc payments -n payments -o yaml
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=payments -o yaml
~~~

Nếu policy/Pod dùng labels qua `matchExpressions`, phải tính **tập Pod match thực**, không lấy tên Deployment làm thay label. Một Pod mới có label khác do rollout/admission có thể có trạng thái cô lập khác Pod cũ cùng Service.

### 14.3. Bộ ghi chép tối thiểu

| Thuộc tính | Nguồn | Giá trị cần lưu |
| --- | --- | --- |
| Cluster/context, timestamp UTC | kubeconfig / shell | Context name và thời gian của phép đo |
| Source Pod | `get pods -o wide --show-labels` | Namespace, labels, Pod IP, node |
| Destination Pod | `get pods -o wide --show-labels` | Namespace, labels, Pod IP, node |
| Service | `get svc` | ClusterIP, port, targetPort, protocol |
| Backend | EndpointSlice | Pod IP, port, ready/serving/terminating nếu có |
| Policies chọn source | `get netpol -o yaml` | `podSelector` match, `policyTypes` Egress, allow union |
| Policies chọn destination | `get netpol -o yaml` | `podSelector` match, `policyTypes` Ingress, allow union |
| Kết quả test | App/CLI logs | DNS/TCP/TLS/HTTP phases, error, request ID |
| Dataplane | CNI/node telemetry khi được phép | Policy verdict, identity, drops, NAT, route |

Chỉ khi có **tập đầy đủ policies chọn hai Pod** mới đánh giá cho phép/chặn. Một policy không chọn Pod này **không đóng vai trò gì** với nó, dù tên policy là `default-deny`.

## 15. Tính “effective allow” trên giấy trước khi chạm dữ liệu thật

Giả sử có ba policy khác nhau **trong namespace checkout**:

~~~text
Source Pod: checkout/api
labels: app=api, version=v2

P1: selector app=api;  policyTypes=[Egress];  egress=[]
P2: selector app=api;  policyTypes=[Egress];
    allow to namespace payments AND Pod app=payments, TCP/8443
P3: selector app=api;  policyTypes=[Egress];
    allow to kube-system AND Pod k8s-app=kube-dns, TCP/53 + UDP/53

Egress isolation: CÓ (P1, P2, P3 đều chọn hướng Egress).
Effective egress allow = union(P2, P3).
P1 không "deny ghi đè" P2 hoặc P3.
~~~

Đích `payments/pay`:

~~~text
Destination Pod: payments/pay
labels: app=payments, version=v3

Q1: selector app=payments; policyTypes=[Ingress]; ingress=[]
Q2: selector app=payments; policyTypes=[Ingress];
    allow from namespace checkout AND Pod app=api, TCP/8443
Q3: selector app=payments; policyTypes=[Ingress];
    allow from namespace reporting AND Pod app=report, TCP/8443

Ingress isolation: CÓ.
Effective ingress allow = union(Q2, Q3).
Q1 không loại đi các allow Q2 và Q3.
~~~

### 15.1. Ma trận kết quả trên IP Pod và cổng đã cho

| Source | Destination | Protocol/port | Egress nguồn | Ingress đích | Kết quả NP chuẩn |
| --- | --- | --- | --- | --- | --- |
| `checkout/api` | `payments/pay` | TCP/8443 | P2 allow | Q2 allow | **Allow** |
| `checkout/api` | `payments/pay` | TCP/443 | Không rule allow | Không rule allow | **Block** |
| `checkout/api` | CoreDNS Pod đúng label | UDP/53 | P3 allow | Phụ thuộc ingress isolation của CoreDNS | **Cần kiểm CoreDNS ingress** |
| `reporting/report` | `payments/pay` | TCP/8443 | Nếu reporting không egress-isolated: allow | Q3 allow | **Allow** nếu không hạn chế khác |
| `checkout/debug` | `payments/pay` | TCP/8443 | Nếu debug không egress-isolated: allow | Q2/Q3 không match debug | **Block** |
| `checkout/api` | External IP ngoài allow | TCP/443 | Không rule allow | Ngoài cluster, NP đích không áp | **Block bởi egress A** |

**Quan trọng:** Kết quả là **dự đoán của lớp NetworkPolicy** nếu selectors/ports và enforcement đúng, **không phải kết quả ping/curl đã chạy**. Để xác nhận, cần đo từ đúng Pod identity và kiểm traffic. Với DNS, CoreDNS Pod có thể còn chịu ingress policies của chính namespace `kube-system`; tùy CNI, NodeLocal DNS/proxy và node traffic có cơ chế riêng.

### 15.2. Cách tính effective rules cho Pod cụ thể

~~~text
Hướng Egress của Pod A:
  Tìm mọi policy trong namespace A mà spec.podSelector match labels A.
  Lấy những policy có Egress trong policyTypes.
  Nếu tập này rỗng → A không bị egress isolation bởi NP chuẩn.
  Nếu có ít nhất một → allow = hợp của mọi egress rule match flow.

Hướng Ingress của Pod B:
  Tìm mọi policy trong namespace B mà spec.podSelector match labels B.
  Lấy những policy có Ingress trong policyTypes.
  Nếu tập này rỗng → B không bị ingress isolation bởi NP chuẩn.
  Nếu có ít nhất một → allow = hợp của mọi ingress rule match flow.

Quyết định cuối ở NP:
  allowed(A→B) = egressAllowed(A→B) AND ingressAllowed(A→B).
~~~

Đây là mô hình tư duy, không phải thuật toán parser YAML đầy đủ. Một số CNI có policies/host rules riêng có thể thêm restrictions; API server có admission/defaulting làm object effective khác file nguồn.

## 16. Bài thử kết nối: tách DNS, TCP và ứng dụng

Nếu cluster đang vận hành, ưu tiên **Pod/diagnostic workload đã có và được phép sử dụng**. `kubectl exec` chạy process tạm trong Pod đang có, chỉ nên thực hiện theo quyền và với lệnh mức tải thấp. Với image distroless không có công cụ, không tự cài software hoặc tạo debug Pod đặc quyền.

### 16.1. Thử từng pha từ đúng nguồn

~~~bash
# Đọc cấu hình resolver trong Pod nguồn (nếu có shell/cat).
kubectl exec -n checkout deploy/api -- cat /etc/resolv.conf

# Chỉ nếu image có getent/nc/curl và endpoint được phép.
kubectl exec -n checkout deploy/api -- \
  getent hosts payments.payments.svc.cluster.local

# Kiểm TCP reachability, không chứng minh TLS/HTTP.
# Tùy phiên bản nc, cú pháp/timeout flags có thể khác.
kubectl exec -n checkout deploy/api -- \
  nc -vz -w 3 payments.payments.svc.cluster.local 8443

# Kiểm HTTPS với TLS validation bật, không dùng -k/--insecure.
kubectl exec -n checkout deploy/api -- \
  curl -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null -w 'remote=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s status=%{http_code}\n' \
  https://payments.payments.svc.cluster.local:8443/health
~~~

`nc` chỉ đánh giá TCP connect (một số bản có cách xử lý `-z` khác); khi có HTTPS, cần xem TLS/SNI/certificate chain, HTTP status và ứng dụng. `curl` có thể dùng **HTTP_PROXY/HTTPS_PROXY/NO_PROXY** từ môi trường container, làm request đi qua proxy thay vì trực tiếp tới Service. **Đọc proxy env đã che secrets và verbose/log trước khi dùng kết quả để suy NetworkPolicy.**

### 16.2. So Service VIP và backend Pod IP nhưng giữ TLS hostname

Trong một **lab có quyền** và biết Pod IP backend thực:

~~~bash
# Chỉ minh họa phương pháp. Pod IP 10.244.2.30 có thể thay sau rollout.
# --resolve giữ hostname/SNI nhưng yêu cầu kết nối trực tiếp Pod IP;
# --noproxy chỉ dùng nếu chính sách cho phép direct và app cần điều tra direct.
curl --noproxy '*' --connect-timeout 3 --max-time 10 \
  --resolve payments.payments.svc.cluster.local:8443:10.244.2.30 \
  https://payments.payments.svc.cluster.local:8443/health
~~~

Nếu Service port khác backend targetPort, **URL cổng cần tương ứng** với cổng backend khi test Pod IP, và phải ghi rõ không còn là cùng Service port/path. `--resolve` không thay đổi NAT policy hoặc backend certificate; nó chỉ kiểm IP kết nối trong khi vẫn dùng hostname từ URL. Không dùng Pod IP hardcode làm “cách sửa” production.

### 16.3. Cách phân loại kết quả

| Kết quả | Lớp cần điều tra trước | Không suy vội |
| --- | --- | --- |
| DNS `NXDOMAIN`/`SERVFAIL` | CoreDNS, search path, headless/service DNS, resolver | NetworkPolicy chắc chắn block |
| DNS query timeout | DNS UDP/TCP egress, CoreDNS ingress, NodeLocal DNS, CNI | Destination app TCP/8443 đã fail |
| DNS OK, TCP SYN timeout | NP egress/ingress, Service/endpoint, routing, node/CNI firewall, listener | TLS certificate là nguyên nhân |
| TCP `Connection refused`/RST | Đến một host/backend nhưng port không listen hoặc reject policy | NetworkPolicy drop mặc định (đa số drop có dạng timeout) |
| TCP OK, TLS verify FAIL | SNI/SAN/CA/chain/clock, service mesh/TLS proxy | Cần mở NetworkPolicy port rộng hơn |
| TLS OK, HTTP 401/403 | Application auth/authorization, proxy hoặc ingress gateway | Kubernetes NetworkPolicy tự trả 403 |
| TLS OK, HTTP 502/504 | Gateway/backend/upstream timeout, service path | NetworkPolicy chắc chắn không liên quan (có thể upstream bị chặn) |
| HTTP 200 với sai body | Cache/app/backend/route | Mọi nghiệp vụ đều thành công |

**NetworkPolicy chuẩn không phát HTTP 403/407/502:** đó là HTTP status từ một ứng dụng/proxy/gateway. Nhưng một NP chặn upstream TCP **có thể gián tiếp gây HTTP 504** tại proxy; cần ghép hai chặng.

## 17. Quan sát CNI: NetworkPolicy API chỉ mô tả ý định

Kubernetes API server **chỉ lưu NetworkPolicy spec**. Để network policy **có tác dụng trên packet**, plugin mạng/CNI và dataplane liên quan phải **hỗ trợ và triển khai enforcement**. Cluster có thể nhận đối tượng NetworkPolicy hợp lệ ngay cả khi CNI **không thực thi** nó.

### 17.1. Tại sao không thấy block dù đã default-deny?

Các khả năng:

- CNI đang dùng **không hỗ trợ NetworkPolicy**, hoặc feature enforcement chưa bật/được thay thế bởi policy engine khác.
- NetworkPolicy `spec.podSelector` không chọn Pod đang test.
- `policyTypes` chỉ cô lập ingress nhưng test từ Pod đi ra đang hỏi egress.
- Một policy khác **allow** flow theo union, hoặc rule `egress: - {}` vô tình allow-all.
- Traffic tới/from **node/hostNetwork** hoặc special endpoints có semantics khác theo CNI; không áp dụng logic Pod-to-Pod thuần.
- Kết nối đã có trước khi policy được áp, **connection tracking** và thời gian propagation khiến kết quả khác phép thử **kết nối mới**.
- Test chạy trên **cluster context/namespace/Pod khác**.
- CNI enforcement lỗi hoặc policy chưa được dataplane cập nhật; cần số liệu agent/log phù hợp.

### 17.2. Thông tin cần xác định về CNI

~~~bash
# Liệt kê thành phần hệ thống để nhận diện plugin, chỉ khi có RBAC.
kubectl get pods -n kube-system -o wide
kubectl get daemonsets -n kube-system
kubectl get nodes -o wide

# Trạng thái NetworkPolicy object (không phải packet verdict log).
kubectl get networkpolicy -A

# Tùy plugin, chính sách/agent logs có thể nằm ở namespace khác;
# lấy đúng tên từ inventory, không mặc định tất cả dùng kube-system.
~~~

Không xác định CNI chỉ từ tên một DaemonSet rồi suy tính năng: cluster có thể dùng chaining, kube-proxy replacement, CNI eBPF, service mesh hoặc bổ sung extension policies. **Cần xác nhận qua cấu hình/owner của cluster**; logs/metrics của CNI có thể nhạy cảm, cần đọc theo quyền và thời gian.

### 17.3. CNI extension, host firewall và cloud network policy

Một số nền tảng hỗ trợ **global network policies**, **deny rules có priority**, **FQDN egress**, **service accounts identity**, **policy audit**, **node/host endpoint policy** hoặc policy theo L7. Chúng có thể là CRD khác `NetworkPolicy`. Nếu một flow **được phép theo NetworkPolicy chuẩn** nhưng dataplane vẫn drop, đừng khẳng định “CNI lỗi” cho đến khi kiểm:

- Plugin-specific policy extension ở đúng scope.
- Node firewall (`iptables`/`nftables`/eBPF/tc/XDP) và host routing.
- Cloud Security Groups/NACL, VPC firewall, VPN/peering.
- Service mesh/sidecar/egress gateway policy, mTLS authorization.
- Container runtime/hostNetwork special behavior, DNS proxy và SNAT.

## 18. Đường đặc biệt: node, hostNetwork, NodePort, LoadBalancer

NetworkPolicy chuẩn mô hình hóa traffic của **Pods**. Các trường hợp dưới đây **không nên áp dụng máy móc** ví dụ Pod A→Pod B:

| Kiểu traffic | Vì sao khó suy chỉ từ YAML NetworkPolicy? |
| --- | --- |
| Node/kubelet → Pod | Kubernetes có ngoại lệ và mô tả riêng cho traffic giữa Pod với node chứa nó; CNI host policies có thể khác |
| Pod → DNS NodeLocal DNSCache | Đích có thể là local/link-local IP trên node, không phải Pod CoreDNS thông thường |
| `hostNetwork: true` Pods | Dùng network namespace/địa chỉ node; mức hỗ trợ policy khác giữa CNIs |
| LoadBalancer/NodePort → backend | Source IP có thể bị SNAT, đích bị DNAT; enforcement trước/sau NAT phụ thuộc dataplane |
| ExternalTrafficPolicy Local/Cluster | Ảnh hưởng đường đi và khả năng giữ source IP, tùy service type/CNI |
| Service mesh sidecar | Traffic app có thể đi loopback→sidecar rồi pod→egress; port và identity ở nhiều lớp |
| Pod → kube-apiserver qua ClusterIP | API Service có đặc thù endpoints/node path; NP egress và control-plane route có thể liên quan |
| Ingress Controller → backend Pod | Controller là **Pod nguồn** ở namespace riêng; backend ingress phải allow đúng nguồn thực |

**Không kết luận dựa trên original external source IP** khi dataplane đã SNAT nó thành node IP. Nếu cần rule chỉ cho một nguồn Internet, phải đánh giá LoadBalancer/VPC gateway/Service path và policy hook; đừng mặc định `ipBlock` thấy địa chỉ client gốc ở mọi CNI.

### 18.1. Service mesh: không trộn NetworkPolicy với mTLS authorization

Trong một Pod có sidecar, request từ app container có thể tới loopback sidecar; sidecar kết nối đến service khác. NetworkPolicy chuẩn xét **Pod network boundary**, còn proxy/mesh có policies theo **service identity, mTLS, HTTP path**. Một status `403 RBAC: access denied` từ sidecar **không đồng nghĩa** Kubernetes NetworkPolicy drop packet. Điều tra cả mesh logs và actual Pod-to-Pod/sidecar endpoint.

### 18.2. Return traffic và kết nối đang có

NetworkPolicy là chính sách cho **kết nối**, traffic trả lời của một kết nối đã được cho phép về nguyên tắc được chấp nhận; không cần thiết kế một ingress allow riêng ở Pod nguồn **chỉ để nhận replies** của flow do Pod đó tạo. Tuy nhiên:

- UDP không có handshake như TCP; tracking timeout/NAT behavior có thể khác theo CNI.
- Thay đổi policy **không nhất thiết cắt ngay mọi connection đang established**; có thể tồn tại trạng thái connection tracking và thời gian propagation giữa nodes.
- Đánh giá policy mới cần **fresh connection**, tránh dùng TCP keepalive/HTTP/2 pool cũ làm bằng chứng allow/deny.
- Một request mới từ Pod B tới Pod A (không phải reply) là **flow theo chiều ngược riêng**, phải kiểm egress B và ingress A.

## 19. IPv4, IPv6 và protocol: test đúng hai family

Trong cluster dual-stack, Pod và Service có thể có **IPv4 và IPv6 addresses**. Một rule `ipBlock.cidr` IPv4 không tự khớp IPv6. Selector theo Pod/namespace giúp tránh hardcoding IP family ở nhiều Pod-to-Pod cases, nhưng CNI phải triển khai chính sách cho cả hai family.

~~~yaml
# Ví dụ tài liệu về IPv6 ipBlock, không phải public Internet thật.
# Chỉ sử dụng địa chỉ thực đã được cấp phép khi triển khai.
to:
  - ipBlock:
      cidr: 2001:db8:1234::/48
ports:
  - protocol: TCP
    port: 443
~~~

`2001:db8::/32` là dải IPv6 **dành cho tài liệu**. Đừng dùng làm endpoint đo thật. Với HTTPS có A+AAAA, client có thể chọn family khác theo resolver/Happy Eyeballs. Ghi **actual remote IP** và **UDP/TCP**; không coi một `curl -4` thành công là bằng chứng network policy IPv6 cũng đã đúng.

### 19.1. TCP vs UDP vs ICMP

- Policy với `protocol: TCP` không áp dụng cho UDP packets chỉ vì cùng destination port.
- `protocol: UDP` có thể cần cho DNS/QUIC/service UDP, nhưng phải xét reply, NAT/conntrack state và DNS caches.
- NetworkPolicy API chuẩn có ngữ nghĩa và mức hỗ trợ **giới hạn với ICMP**; không lấy kết quả `ping` làm thước đo quyết định NetworkPolicy TCP/443. Một plugin có thể xử lý ICMP khác TCP theo thiết kế.
- SCTP có thể được hỗ trợ trên cluster/CNI có tính năng tương ứng; đừng mặc định mọi môi trường hỗ trợ vì YAML cho phép tên protocol.

## 20. Kiểm chứng đúng hướng và đúng đối tượng: ma trận thử nghiệm

Một test tốt cần **ít nhất một flow dự kiến allow và một flow dự kiến block** trong phạm vi được phép, với cùng endpoint/protocol/time window; nếu chỉ thử một request thất bại, bạn không phân biệt được policy với backend down.

| Test | Nguồn | Đích | Hướng NetworkPolicy cần đánh giá | Kỳ vọng |
| --- | --- | --- | --- | --- |
| T1 | checkout/api | payments/pay TCP/8443 | Egress api + Ingress pay | Allow |
| T2 | checkout/api | payments/pay TCP/443 | Egress api + Ingress pay | Block nếu không policy khác allow |
| T3 | checkout/debug | payments/pay TCP/8443 | Egress debug + Ingress pay | Block theo Q2/Q3 trong mô hình |
| T4 | reporting/report | payments/pay TCP/8443 | Egress report + Ingress pay | Allow nếu reporting không egress-isolated |
| T5 | checkout/api | CoreDNS UDP/53 | Egress api + DNS ingress/node path | Allow nếu DNS policy và CNI path phù hợp |
| T6 | checkout/api | CoreDNS TCP/53 | Egress api + DNS ingress/node path | Allow nếu policy đúng |
| T7 | checkout/api | External HTTPS TCP/443 | Egress api và external firewall | Block nếu không có allow |
| T8 | payments/pay | checkout/api TCP/9000 | Egress pay + Ingress api | Xác định riêng, không phải reply T1 |
| T9 | checkout/api | payments Service VIP | DNS, Service translation và NP cả hai phía | So với T1 tới Pod IP |
| T10 | checkout/api | payments Pod IP | NP cả hai phía, không qua Service VIP | So với T9 |

**Tuyệt đối không tạo traffic trái policy ở production** nếu tổ chức không cấp quyền cho negative testing; có thể chạy trong lab có isolated namespaces hoặc qua test harness đã được phê duyệt. Tất cả tests phải giới hạn request rate, timeout và dữ liệu nhạy cảm.

### 20.1. Kết quả “PASS” nghĩa là gì?

- **DNS PASS:** đúng hostname trả IP phù hợp (nhưng còn phải xét cache và Pod/proxy DNS).
- **TCP PASS:** có TCP handshake tới endpoint quan sát, không chứng minh TLS.
- **TLS PASS:** xác minh hostname, certificate chain và handshake thành công, không chứng minh HTTP 200.
- **HTTP PASS:** đúng method/path/auth/body trong response thành công; một cached health check không chứng minh toàn bộ nghiệp vụ.
- **Policy allow PASS:** traffic được plugin enforce theo dự đoán và không bị policy cạnh tranh chặn; cần cả negative tests để khẳng định isolation đúng.

### 20.2. Kết quả “FAIL” cần ghi mẫu số

Nếu gửi 40 TCP connect attempts và 8 timeout:

\[
\text{Observed connection timeout rate}
=\frac{8}{40}\times100\%=20\%.
\]

Đó là **tỷ lệ timeout của phép thử**, **không** phải “20% packet bị NetworkPolicy drop”. NetworkPolicy có thể chặn tất cả traffic từ một nhóm nodes/identities, hoặc timeout do route/endpoint load. Thu theo thời gian, node, source Pod identity và policy verdict nếu có, không trộn status app với packet drop counters.

## 21. Bắt gói và đọc verdict: xác minh boundary của flow

Khi phép thử và YAML không khớp, chỉ đọc object chưa đủ. Nếu được cấp quyền, kết hợp **CNI flow logs/policy verdicts**, packet capture có giới hạn và counters tại các điểm:

~~~text
App in source Pod / DNS request
    ↓
Source Pod network namespace / veth
    ↓  [egress policy enforcement có thể ở hook CNI khác nhau]
Node CNI dataplane / routing / Service DNAT
    ↓
Destination node/veth / ingress policy enforcement
    ↓
Destination Pod listener / app
    ↓
Return packet qua dataplane/state
~~~

### 21.1. Tại sao không có một câu lệnh capture áp mọi CNI?

CNI có thể dùng Linux veth, eBPF, OVS, Geneve/VXLAN overlay hoặc dataplane managed. Một số CNI drop packet **trước điểm `tcpdump` trên interface bạn chọn**; một số có policy verdict log riêng; flow offload có thể không tăng counter chỗ bạn đo. Vì vậy phải xác định:

- Node nguồn/đích và network interface đúng.
- Pod IP, Service ClusterIP, backend IP, port **trước/sau NAT**.
- CNI policy selected identity, rule/action verdict nếu công cụ hỗ trợ.
- Timestamps UTC/clock offset của agent vs Pod.
- Capture filter, snaplen, số packet dropped by capture.
- TCP SYN/ACK/retrans, UDP datagrams, DNS queries và ICMP errors, nếu đúng protocol.

### 21.2. Ví dụ Linux node capture khi được phê duyệt

~~~bash
# Ví dụ chỉ dùng ở node lab/incident scope được cấp quyền.
# Không dựa vào interface "any" để chứng minh wire egress.
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 120 \
  'host 10.244.1.20 and host 10.244.2.30 and tcp port 8443'

# Nếu cần kiểm DNS datagrams/queries ở đúng interface/điểm:
sudo tcpdump -i eth0 -nn -tttt -s 192 -c 100 \
  'port 53 and (udp or tcp)'
~~~

Đây là **minh họa cú pháp**, không khẳng định `eth0` thấy Pod traffic trong mọi topology. Ở node overlay, physical NIC có thể thấy **outer tunnel packets**, không thấy Pod IP do encapsulation; ở node eBPF, hook drop có thể trước tcpdump. Không tự chạy `kubectl debug node` hoặc tạo privileged Pods/hostNetwork capture khi chưa được phê duyệt vì có thể lộ traffic nhiều tenants.

### 21.3. Bằng chứng đủ mạnh cho lỗi NetworkPolicy

| Quan sát | Ý nghĩa | Điều còn phải kiểm |
| --- | --- | --- |
| CNI verdict ghi drop source identity → dest identity TCP/8443 do egress rule | Dấu hiệu mạnh egress policy chặn | Identity/labels, CNI policy ID, time/PID, peer tuple |
| CNI verdict drop ở destination ingress | Dấu hiệu mạnh ingress policy chặn | Source identity sau NAT, policy match, node |
| YAML dự đoán block, packet connect vẫn PASS | Có thể có allow policy khác hoặc không enforce | Effective union, CNI capability, existing connection, hostNetwork |
| YAML dự đoán allow, SYN mất trước destination | Có thể CNI/cloud/host drop hoặc Service routing | Verdict, encapsulation, NAT, firewall, node health |
| DNS requests không tới resolver | Có thể egress DNS bị block | Pod resolver IP, NodeLocal, UDP/TCP 53, CNI verdict |
| TCP handshake PASS, TLS verify FAIL | NetworkPolicy không phải tầng xác minh chứng thư | SAN/SNI/CA/trust/clock/service mesh |

**Không nhận diện “NetworkPolicy drop” chỉ bằng việc không thấy SYN trên destination capture**: packet có thể thất lạc vì Service thiếu endpoints, node route, SG, VPN, NAT, capture filter, offload hoặc target Pod không lắng nghe. **CNI verdict / rule ID** cộng với selectors và đúng time window là bằng chứng mạnh hơn.

## 22. Sáu tình huống thực tế

### Tình huống A — Ingress đã mở, egress nguồn vẫn chặn

**Triệu chứng:** `checkout/api` gọi `payments/payments:8443` timeout; policy `payments-from-checkout` cho ingress đúng; DNS query PASS và endpoint Pod `Ready`.

**Bằng chứng:** `checkout/api` bị cô lập bởi `policyTypes: [Egress]`, các egress rules hiện tại chỉ allow DNS/53 và metrics/9090, **không có allow** tới namespace payments. CNI verdict (nếu có) ghi egress drop TCP/8443.

**Kết luận:** Flow bị chặn ở **egress nguồn**, không phải thiếu ingress của payments. **Thay đổi phù hợp** sau phê duyệt: allow egress rất cụ thể cho Pod payments/TCP8443; sau đó nghiệm thu cả ingress payments và không mở các đích khác.

### Tình huống B — AND/OR selector gây mở rộng quyền ngoài dự kiến

**Triệu chứng:** Policy dự định chỉ cho Pod `app=web` từ namespace frontend tới API, nhưng Pod không có `app=web` trong frontend cũng kết nối được.

**Bằng chứng:** YAML có hai phần tử `from`: một `namespaceSelector team=frontend` và một `podSelector app=web`. Hai peer được OR, nên **mọi Pod** namespace frontend được allow, cộng thêm Pod app=web trong namespace policy.

**Kết luận:** **Selector semantics sai**, không phải CNI bỏ qua policy. Cần đặt `namespaceSelector` và `podSelector` **cùng một phần tử peer** sau change review, kiểm negative test cho frontend Pods không thuộc nhóm.

### Tình huống C — Default deny egress làm lỗi DNS

**Triệu chứng:** Sau khi thêm egress isolation, Pod gọi `db.data.svc.cluster.local` báo `lookup ... i/o timeout`; direct Pod IP TCP/5432 có thể được phép theo allow khác.

**Bằng chứng:** `/etc/resolv.conf` chỉ tới kube-dns ClusterIP; source egress policy chỉ allow database TCP/5432; không cho DNS UDP/TCP53 tới resolver thực. Một số workloads dùng DNS cache sẽ chỉ lỗi khi cache hết hạn.

**Kết luận:** Thiếu **DNS egress** (hoặc DNS path có CNI/NodeLocal đặc thù). Thêm allow đúng resolver/port/protocol theo topology cluster, không mở toàn bộ egress.

### Tình huống D — Namespace label thay đổi làm policy không match

**Triệu chứng:** Sau GitOps rollout, một namespace mới `frontend-canary` không vào được payments dù Pod label `app=api` giống bản cũ.

**Bằng chứng:** Ingress policy chọn `namespaceSelector.matchLabels.team=frontend` kết hợp `podSelector.app=api`; namespace mới có label `team=experiment`. App logs/CNI verdict xác nhận TCP bị block trên ingress.

**Kết luận:** **Namespace label mismatch**; policy hoạt động đúng theo YAML hiện tại. Chọn phương án thay nhãn hoặc selector được team security phê duyệt, tránh đổi thành `namespaceSelector: {}` (mọi namespace).

### Tình huống E — Pod IP PASS, ClusterIP FAIL khi NAT/Service khác biệt

**Triệu chứng:** Pod nguồn TCP đến backend Pod IP/8443 PASS nhưng đến Service ClusterIP/443 timeout.

**Bằng chứng cần:** Service targetPort/EndpointSlice, flow translation, CNI policy hook, kube-proxy/eBPF service implementation, NAT/hairpin, Pod identities; một allow rule viết trên `ipBlock` của Pod IP có thể không match Service IP ở dataplane cụ thể.

**Kết luận tạm:** **Service translation hoặc vị trí enforcement** cần điều tra, chưa đủ kết luận Policy sai hay Kubernetes DNS lỗi. Test đúng hostname/SNI và CNI rule logs; ưu tiên selector-based allow phù hợp topology nếu nguyên nhân được chứng minh.

### Tình huống F — Traffic từ LoadBalancer có source IP khác dự kiến

**Triệu chứng:** Ingress allow `ipBlock` cho client public prefix nhưng chỉ một số requests từ LoadBalancer vào backend, các requests khác timeout.

**Bằng chứng cần:** Client IP, LB NodePort route, `externalTrafficPolicy`, SNAT thành node/LB IP, CNI enforcement stage, source IP mà policy hook nhìn thấy, Service mesh/ingress controller path.

**Kết luận tạm:** **Nguồn thực tại điểm áp policy** có thể khác source public trước NAT. Không vội nới `ipBlock: 0.0.0.0/0`; xác minh với network team và bảo mật, xác định client identity/ingress controller hợp lệ, thiết kế rule đúng lớp.

## 23. Bài thực hành mô phỏng: đọc policies và tính kết quả

Giả sử một cluster **hỗ trợ NetworkPolicy chuẩn** và chưa có extension/global policy khác, namespaces:

~~~text
namespace checkout:
  label kubernetes.io/metadata.name=checkout
  Pod api-1: labels app=api; IP 10.244.1.20
  Pod debug-1: labels app=debug; IP 10.244.1.21

namespace payments:
  label kubernetes.io/metadata.name=payments
  Pod pay-1: labels app=payments; IP 10.244.2.30

namespace reporting:
  label kubernetes.io/metadata.name=reporting
  Pod report-1: labels app=report; IP 10.244.3.20

namespace kube-system:
  label kubernetes.io/metadata.name=kube-system
  CoreDNS Pod dns-1: labels k8s-app=kube-dns
~~~

Các policies **tưởng tượng**:

~~~text
P1 checkout: selector app=api, type=Egress, egress=[]
P2 checkout: selector app=api, type=Egress,
   allow to payments AND app=payments, TCP/8443
P3 checkout: selector app=api, type=Egress,
   allow to kube-system AND k8s-app=kube-dns, UDP/53 + TCP/53

Q1 payments: selector app=payments, type=Ingress, ingress=[]
Q2 payments: selector app=payments, type=Ingress,
   allow from checkout AND app=api, TCP/8443
Q3 payments: selector app=payments, type=Ingress,
   allow from reporting AND app=report, TCP/8443

Không có policy isolation nào khác cho debug-1/report-1/dns-1.
Không có thêm host/CNI/cloud restrictions; server pay-1 đang listen TCP/8443.
~~~

### 23.1. Câu hỏi và đáp án

**Câu 1.** Pod `checkout/api-1` có bị egress-isolated không?

*Đáp án:* Có, do P1/P2/P3 cùng chọn `app=api` và có `Egress`. Allowed egress là union P2+P3; P1 không phủ định P2/P3.

**Câu 2.** `checkout/api-1 → payments/pay-1 TCP/8443`: NetworkPolicy chuẩn cho phép hay chặn?

*Đáp án:* **Cho phép.** Egress của api-1 khớp P2 và ingress pay-1 khớp Q2. Điều đó chưa bảo đảm TLS/HTTP.

**Câu 3.** `checkout/api-1 → payments/pay-1 TCP/443`?

*Đáp án:* **Chặn** vì P2/Q2 chỉ cho destination TCP/8443; giả định không có allow khác.

**Câu 4.** `checkout/debug-1 → payments/pay-1 TCP/8443`?

*Đáp án:* **Chặn bởi ingress pay-1**: Q2 chỉ nhận `app=api` từ checkout, Q3 chỉ nhận `app=report` từ reporting. Debug-1 không egress-isolated nhưng không đủ.

**Câu 5.** `reporting/report-1 → payments/pay-1 TCP/8443`?

*Đáp án:* **Cho phép bởi NP chuẩn.** Report-1 không egress-isolated và Q3 cho ingress đích.

**Câu 6.** `checkout/api-1 → CoreDNS Pod dns-1 UDP/53`?

*Đáp án:* **Cho phép theo P3**, và dns-1 không ingress-isolated trong mô hình. DNS query thực còn phụ thuộc Service VIP/NodeLocal DNS path.

**Câu 7.** Nếu P3 chỉ ghi `port: 53` mà không có `protocol`, UDP/53 có được allow không?

*Đáp án:* Không. Khi khai báo port mà bỏ protocol, **TCP** là mặc định theo NetworkPolicy; UDP cần nêu tường minh.

**Câu 8.** Nếu xóa P1 nhưng giữ P2/P3, api-1 có tự nhiên được egress mọi nơi không?

*Đáp án:* Không. P2/P3 vẫn chọn Pod với `Egress`; egress vẫn isolated và chỉ union các allow của chúng.

**Câu 9.** Nếu xóa P1, P2 và P3, api-1 có egress-isolated bởi NP chuẩn không?

*Đáp án:* Không, theo giả định không còn policy khác chọn nó cho Egress. Điều đó **không có nghĩa** host/cloud firewall cho mọi nơi.

**Câu 10.** Nếu Q2 viết hai phần tử `from`: một namespace checkout và một Pod app=api, nguy cơ gì?

*Đáp án:* Chuyển **AND thành OR**, có thể cho tất cả Pods trong checkout và app=api thuộc namespace payments (nơi Q2 tồn tại).

**Câu 11.** Một NetworkPolicy `default-deny-ingress` mới chọn pay-1, có tắt allow của Q2/Q3 không?

*Đáp án:* Không. Standard policies cộng hợp allow; default deny chỉ làm isolation khi không có allow khác.

**Câu 12.** Một policy có `ingress: - {}` khác gì `ingress: []`?

*Đáp án:* `- {}` là **một rule không ràng buộc** (allow all ingress theo NP chuẩn); `[]` là **không có allow rule** trong hướng đã isolated.

**Câu 13.** Nếu Service payments dùng `port:443`, `targetPort:8443` thì allow TCP/443 trong NP backend có chắc đúng không?

*Đáp án:* Chưa chắc. Policy có thể được kiểm trên Pod backend port **8443** sau DNAT; cần kiểm CNI/Service path và EndpointSlice, không chỉ Service port.

**Câu 14.** Nếu DNS trả đúng Pod IP nhưng TCP timeout, có thể loại trừ toàn bộ DNS/policy không?

*Đáp án:* DNS query vừa rồi đã có kết quả, nhưng có thể là cache/proxy, và timeout còn có thể do NetworkPolicy egress/ingress, Service route, listener, CNI. Chẩn đoán theo đúng flow/time.

**Câu 15.** `curl` trong Pod trả `HTTP 403`; đó có phải NetworkPolicy chặn HTTP?

*Đáp án:* Không trực tiếp. NetworkPolicy chuẩn không sinh HTTP 403; status đến từ app/proxy/mesh/gateway. Xác định nơi tạo response.

**Câu 16.** Đổi policy thì connection TCP đang mở vẫn chạy; liệu policy không hoạt động?

*Đáp án:* Chưa thể nói. Connection tracking và propagation có thể khiến established connections tiếp tục; thử **fresh connection** và CNI verdict theo thời điểm.

**Câu 17.** Pod `hostNetwork: true` được policy chọn bằng `podSelector` có chắc được enforce giống Pod bridge thông thường?

*Đáp án:* Không. HostNetwork/node traffic enforcement là trường hợp **phụ thuộc CNI**; xác minh implementation và host policies.

**Câu 18.** Chỉ có `kubectl get netpol -n payments`, đủ kết luận api→payments được phép?

*Đáp án:* Không. Cần các policies **chọn Pod nguồn trong checkout** và đích trong payments, cùng selector labels, NAT/Service path và CNI enforcement.

**Câu 19.** Nếu source là Ingress Controller Pod ở namespace `ingress-system`, một rule cho namespace `checkout` có giúp backend ingress không?

*Đáp án:* Không nếu traffic thật đến backend từ Ingress Controller Pod không match rule; phải xác định **source identity thực của chặng controller→backend**, không dùng user browser như source Pod.

**Câu 20.** Khi nào mới thay NetworkPolicy trong production?

*Đáp án:* Khi có bằng chứng flow, selectors, direction và dataplane đúng nguyên nhân; change được duyệt, mở quyền tối thiểu, có rollback, positive/negative tests và monitoring sau thay đổi.

## 24. Quy trình chẩn đoán thực địa 12 bước

1. **Định nghĩa flow lỗi:** từ Pod/namespace nào tới Pod/Service/FQDN nào, remote IP/port, protocol và timestamp UTC; lỗi thuộc DNS/TCP/TLS/HTTP?
2. **Xác định cluster:** đúng context, môi trường, RBAC và quyền đọc, CNI plugin/enforcement capabilities.
3. **Thu Pod identities:** source/destination Pod IP, node, labels, namespace labels, NetworkPolicy effective trong hai namespaces.
4. **Kiểm ingress/egress isolation riêng:** policyTypes và mọi spec.podSelector match theo từng hướng.
5. **Hợp các allow rules:** không xét thứ tự, kiểm `namespaceSelector + podSelector` AND hay OR, ports/protocol, ipBlock/except.
6. **Kiểm DNS:** resolver/NodeLocal/CoreDNS, UDP/TCP53, DNS egress và ingress resolver nếu có, A/AAAA thực.
7. **Kiểm Service:** ClusterIP, port/targetPort, Endpoints/EndpointSlices, backend readiness và CNI service translation.
8. **Đo đúng nguồn:** từ Pod/process/sidecar có quyền, test DNS → TCP connect → TLS verify → HTTP (hoặc UDP app), không dùng mỗi ping.
9. **Nếu không khớp:** thu CNI policy verdict/flow logs, route/NAT/conntrack, Service handling, node/cloud firewall và packet capture giới hạn nếu được duyệt.
10. **Loại trường hợp đặc biệt:** NodePort/LoadBalancer SNAT, hostNetwork, service mesh, ingress controller, dual-stack, established state, proxy và IPv6.
11. **Đề xuất sửa scope hẹp:** chỉ labels/namespaces/ports/protocol cần thiết, không dùng allow-all, có chủ policy, phê duyệt/rollback.
12. **Nghiệm thu:** flow được phép PASS đúng lớp, flow không được phép vẫn FAIL, cả ingress/egress/DNS và ứng dụng thật, theo dõi sau change ở nhiều nodes.

### 24.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["App trong Pod timeout"] --> B["Chốt nguồn, đích, protocol/port, UTC"]
    B --> C{"DNS tên đích hoạt động?"}
    C -->|"Không"| D["DNS egress, CoreDNS ingress/NodeLocal và resolver"]
    C -->|"Có hoặc gọi thẳng IP"| E["Kiểm Service, EndpointSlice/Pod IP thực"]
    E --> F["Thu tất cả NetworkPolicies chọn Pod nguồn và đích"]
    F --> G{"Egress nguồn cho flow?"}
    G -->|"Không"| H["Xác minh selector/policyTypes/port và CNI egress verdict"]
    G -->|"Có"| I{"Ingress đích cho flow?"}
    I -->|"Không"| J["Xác minh peer AND/OR, ns/pod labels và CNI ingress verdict"]
    I -->|"Có"| K["Test TCP/UDP và trace dataplane"]
    K --> L{"TCP/UDP đã tới Pod đích?"}
    L -->|"Không"| M["Service DNAT, CNI, route, node/cloud firewall, NAT"]
    L -->|"Có"| N["Return path, TCP listener, TLS, HTTP/mesh"]
    D --> O["Thu thêm bằng chứng ở đúng ranh giới"]
    H --> O
    J --> O
    M --> O
    N --> O
    O --> P["Đề xuất thay đổi an toàn, rollback"]
    P --> Q["Đo lại đúng flow + negative tests"]
~~~

## 25. Thay đổi NetworkPolicy an toàn và kiểm thử âm tính

### 25.1. Nguyên tắc thay đổi

**Không sửa policy trong giai đoạn thu bằng chứng.** Khi đã xác định điều kiện cần, mọi đề xuất phải:

- Nêu rõ **namespace chứa policy**, **Pod selector**, **hướng**, **peer selector/IP range**, **protocol** và **destination port**.
- Ưu tiên **namespaceSelector + podSelector trong cùng peer** để xác định danh tính nguồn/đích chính xác.
- Không mở `0.0.0.0/0` hoặc `::/0`, `ingress: - {}` hoặc `egress: - {}` chỉ để “test thông mạng” ngoài môi trường được cô lập có phê duyệt.
- Kiểm thêm DNS, metrics, service mesh, auth API, control plane và endpoints khác đang cần thiết; tránh chữa một API rồi làm Pod mất khả năng khởi động/health check.
- Xác định **chủ sở hữu và security review**, manifest version/GitOps owner, thời điểm thay đổi, cách rollback và thời gian lan truyền đến CNI.
- Bảo đảm **negative test** giữ các nguồn/đích không được phép vẫn bị từ chối; điều này quan trọng không kém positive test.

### 25.2. Đối chiếu trường hợp trước/sau

| Kiểm thử | Trước thay đổi | Kỳ vọng sau thay đổi |
| --- | --- | --- |
| Checkout API → Payments TCP/8443 | Timeout, CNI egress denied | TCP/TLS/HTTP nghiệp vụ PASS |
| Checkout API → Payments TCP/22 | Bị chặn | **Vẫn bị chặn** |
| Checkout debug Pod → Payments TCP/8443 | Bị chặn | **Vẫn bị chặn** |
| Reporting Pod đã được phép → Payments TCP/8443 | PASS | **Tiếp tục PASS** |
| Checkout API → đúng DNS resolver UDP/TCP53 | PASS | **Tiếp tục PASS** |
| Checkout API → external IP ngoài allowlist | Bị chặn | **Vẫn bị chặn** |
| New TCP connection sau đổi | Fail ở CNI verdict tương ứng | PASS đúng rule và identity |

Một policy sửa “cho all ingress để xác nhận” có thể vô tình mở production. Nếu bắt buộc làm **thử nghiệm đối chứng** để định vị CNI, nên dùng **lab isolated namespace/Pod/test harness** và thay đổi phê duyệt riêng; không coi việc tắt bảo vệ là quy trình mặc định.

## 26. Checklist rà soát trước khi kết luận NetworkPolicy gây lỗi

| Câu hỏi | Đã có bằng chứng/ghi chú? |
| --- | --- |
| Đúng cluster context/namespace/timestamp và đủ RBAC read? | |
| CNI hỗ trợ và thực thi `networking.k8s.io/v1 NetworkPolicy`? | |
| Có plugin-specific/global deny/host policies khác không? | |
| Source Pod, destination Pod, labels và namespace labels thực đã ghi? | |
| Các NetworkPolicies chọn source cho **Egress** đã liệt kê đủ? | |
| Các NetworkPolicies chọn destination cho **Ingress** đã liệt kê đủ? | |
| Effective allow đã tính theo **union**, không dùng thứ tự file? | |
| AND/OR của namespaceSelector + podSelector đã kiểm thụt dòng? | |
| `policyTypes`, `egress: []` và `ingress: - {}` đã đọc đúng? | |
| Destination port sau Service targetPort và protocol thực khớp? | |
| DNS UDP/TCP53, NodeLocal DNS path, A/AAAA và resolver đúng? | |
| EndpointSlice backend IP/ready state và Service path đúng? | |
| Có service mesh/proxy/ingress controller/source SNAT làm đổi identity? | |
| Dual-stack/IPv6/QUIC/hostNetwork/node traffic được đánh giá riêng? | |
| Test **fresh connection** từ đúng process/Pod/node? | |
| Có CNI verdict/policy rule ID hoặc capture chứng minh drop boundary? | |
| Lỗi TLS/HTTP/backend đã được phân biệt với TCP/network-policy? | |
| Đề xuất change có scope, phê duyệt, rollback và negative tests? | |

## 27. Mẫu biên bản điều tra NetworkPolicy hai chiều

~~~text
Incident ID, chủ sở hữu, UTC window và clock offset:
Cluster context, Kubernetes version, CNI/network policy engine:
Workload/Deployment/Pod nguồn, namespace, labels, Pod IP/node:
Destination Service FQDN/ClusterIP, servicePort/targetPort/protocol:
Destination EndpointSlice Pod IP/port/ready/node/namespace/labels:
Proxy/service mesh, IPv4/IPv6, NAT và actual tuple:
Triệu chứng: DNS error / TCP timeout/reset / TLS / HTTP status:
Source Egress policies chọn Pod và policyTypes:
Source effective Egress allow union (peers/ports/protocol):
Destination Ingress policies chọn Pod và policyTypes:
Destination effective Ingress allow union (peers/ports/protocol):
NamespaceSelector + PodSelector AND/OR evaluation:
ipBlock, except, Service DNAT/SNAT/LoadBalancer/hostNetwork caveats:
DNS resolver, UDP/TCP53, CoreDNS/NodeLocal, labels/path:
TCP connect/UDP app result, TLS verification, HTTP response:
Current connections vs fresh requests, sample count/timeouts:
CNI verdict/identity/rule ID, node flow logs và timestamps:
Packet capture points, filters, offload/encapsulation, drops:
Plugin-specific deny/global policies, host/cloud firewall:
Bằng chứng xác định điểm đầu tiên flow bị loại:
Giả thuyết cạnh tranh đã kiểm và khoảng trống bằng chứng:
Đề xuất sửa scope hẹp, chủ policy, security impact:
Change approval, GitOps source, rollback, propagation window:
Positive/negative tests, monitoring và người nghiệm thu:
Kết luận có giới hạn và bước xác nhận tiếp theo:
~~~

### 27.1. Ví dụ kết luận đủ chặt

> **Triệu chứng:** `checkout/api` không gọi được `payments.payments.svc:8443`, DNS trả ClusterIP đúng; Service có EndpointSlice backend `10.244.2.30:8443` ở trạng thái Ready. TCP mới timeout, trong khi HTTP health từ Pod cùng namespace payments PASS.
>
> **Bằng chứng cấu hình:** Pod nguồn `app=api` bị egress-isolated bởi NetworkPolicy `checkout-egress-default`. Tất cả các allow rules áp cho Pod này chỉ có UDP/TCP53 đến CoreDNS và TCP/9090 đến metrics; chưa có peer tới Pod `app=payments` TCP/8443. Pod đích `app=payments` có ingress policy cho `app=api` từ namespace checkout TCP/8443. Namespaces/Pod labels và actual endpoint đã được xác minh từ API.
>
> **Bằng chứng dataplane:** Trong cửa sổ lỗi, CNI flow log ghi **egress drop** từ source Pod identity tới backend TCP/8443, khớp timestamp của TCP SYN timeout; không thấy evidence DNS/TLS là điểm lỗi. Không có plugin-specific policy cạnh tranh theo inventory đã được cung cấp.
>
> **Kết luận:** Thiếu **egress allow tại checkout/api** là nguyên nhân phù hợp nhất. Ingress payments đã allow nên mở thêm ingress không giải quyết đúng lớp. Cần thay đổi egress policy có phạm vi `checkout app=api → payments app=payments TCP/8443` sau phê duyệt, giữ deny cho mọi source/port khác; nghiệm thu fresh TCP/TLS/HTTP kết hợp negative tests và CNI verdict sau rollout.

## 28. Ghi nhớ

**NetworkPolicy phải được đánh giá theo cả hai đầu kết nối.** Một Pod được **isolated riêng theo ingress hoặc egress** khi bất kỳ policy nào chọn nó cho hướng tương ứng. Các **allow rules của tất cả NetworkPolicies chuẩn được hợp**, không có deny precedence hoặc first-match ordering. Với Pod A→Pod B, luồng chỉ được phép ở lớp policy khi **egress A và ingress B đều chấp nhận flow**. Một default-deny không xóa allow của policy khác; `ingress: []`/`egress: []` khác hoàn toàn một rule `- {}`.

Trình tự chẩn đoán: **chốt Pod nguồn/đích và URL–IP–port–protocol → đọc cluster/CNI và labels thực → thu mọi policies hai namespaces → tính isolation và union allow egress+ingress → xác minh DNS UDP/TCP53, Service targetPort/EndpointSlice và CNI NAT path → thử fresh TCP/UDP/TLS/HTTP từ đúng Pod → đối chiếu CNI verdict, routing, proxy/mesh/host/cloud firewall → chỉ sửa phạm vi tối thiểu có phê duyệt → nghiệm thu cả traffic được phép và traffic vẫn phải bị chặn**. Làm như vậy mới khoanh vùng nguyên nhân thay vì “mở hết ingress/egress” theo phỏng đoán.


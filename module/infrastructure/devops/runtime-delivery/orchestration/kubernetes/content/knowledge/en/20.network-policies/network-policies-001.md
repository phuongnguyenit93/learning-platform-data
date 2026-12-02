# Mô hình cho phép kết nối theo Pod, namespace và dải địa chỉ

Giả sử một cluster Kubernetes có ba nhóm ứng dụng: `frontend` xử lý yêu cầu từ người dùng, `payments` xử lý giao dịch và `analytics` đọc dữ liệu tổng hợp. Cả ba nhóm có thể cùng chạy trong cluster, nhưng **không phải mọi Pod đều nên kết nối tùy ý tới mọi Pod khác**. Đặc biệt, database của `payments` chỉ nên nhận kết nối từ API được ủy quyền; một batch job không liên quan không nên trực tiếp truy cập cổng database.

Kubernetes cung cấp API **NetworkPolicy** để mô tả những kết nối mạng **được cho phép** cho một nhóm Pod, dựa trên nhãn **Pod**, nhãn **namespace** và/hoặc **dải địa chỉ IP**. Nhưng NetworkPolicy không phải firewall host truyền thống với danh sách rule cho phép và từ chối được xử lý tuần tự. Mô hình cốt lõi là:

> **Pod chưa bị cô lập theo một hướng thì không bị NetworkPolicy hạn chế theo hướng đó. Khi Pod đã bị cô lập, những kết nối được phép là hợp của tất cả quy tắc cho phép áp dụng, không có rule “deny” ưu tiên cao trong NetworkPolicy chuẩn.**

Điều này dẫn tới ba bài toán cần phân biệt:

1. **Chọn Pod được bảo vệ:** một `NetworkPolicy.spec.podSelector` chỉ định **những Pod đích thuộc cùng namespace với chính NetworkPolicy**.
2. **Chọn nguồn/đích được phép:** một rule `ingress.from` hoặc `egress.to` có thể dùng `podSelector`, `namespaceSelector`, `ipBlock`; cách đặt chúng trong cùng mục hay khác mục có ngữ nghĩa **AND/OR khác nhau**.
3. **Áp chính sách lên traffic thật:** cần **CNI/dataplane hỗ trợ NetworkPolicy**, và kết quả còn phụ thuộc tuyến Service, DNS, NAT, kết nối đang tồn tại và các cơ chế mạng khác.

Bài thuộc chương **NetworkPolicy** của mô-đun Kubernetes về điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling. Mục tiêu là xây mô hình mạng có thể giải thích, kiểm chứng và vận hành an toàn theo trạng thái mong muốn; không chỉ viết YAML trông giống một firewall.

Sau khi hoàn thành, bạn có thể:

- Giải thích chính xác cơ chế **isolation** của `Ingress` và `Egress` cùng ý nghĩa **additive allow rules**.
- Viết policy chọn đúng Pod ở namespace của policy, cho phép client bằng Pod label, namespace label hoặc giao của cả hai.
- Đọc đúng các quan hệ **AND/OR** trong cấu trúc `from`/`to` và nhiều NetworkPolicy cùng chọn một Pod.
- Sử dụng `ipBlock.cidr`/`except` cho dải IP phù hợp mà không nhầm nó với kiểm soát danh tính Pod.
- Biết vì sao DNS, Service, Ingress/Gateway và RBAC là các lớp độc lập cần kiểm tra phối hợp.
- Thực hành một allowlist theo Pod/namespace trong **các namespace lab mới**, không thay đổi chính sách production.
- Chẩn đoán lỗi `Connection timed out`, DNS lookup lỗi, Pod không có endpoint, policy không được thực thi hoặc sai port/selector.

## 1. NetworkPolicy bảo vệ điều gì?

**NetworkPolicy** là Kubernetes API object thuộc **một namespace**. Nó chọn Pod bằng labels rồi mô tả traffic được phép đi **vào Pod** (`Ingress`) và/hoặc **ra khỏi Pod** (`Egress`). Policy chuẩn tập trung vào các kết nối ở mức mạng/transport như IP, TCP, UDP và SCTP khi môi trường hỗ trợ.

~~~mermaid
flowchart LR
    A["Pod frontend"] -->|"TCP 8080"| S["Pod orders-api"]
    B["Pod batch khác"] -.->|"Không nằm trong allowlist"| S
    C["Pod ở namespace trusted"] -->|"Có nhãn/namespace phù hợp"| S
    NP["NetworkPolicy chọn orders-api"] -->|"Chọn Pod được bảo vệ"| S
    NP -->|"Cho phép theo from/ports"| A
    NP -->|"Cho phép theo từ namespace"| C
~~~

Các mũi tên trong sơ đồ thể hiện **ý định chính sách**. Traffic thực tế chỉ bị chặn nếu plugin mạng/dataplane của cluster **triển khai NetworkPolicy**. Việc API server chấp nhận `kind: NetworkPolicy` không chứng minh cluster đang chặn kết nối.

### 1.1. Những gì NetworkPolicy chuẩn làm được

| Nhu cầu | Có thể diễn đạt qua NetworkPolicy chuẩn? | Ví dụ |
| --- | --- | --- |
| Chọn nhóm Pod được bảo vệ | **Có** | `spec.podSelector.matchLabels.app: orders-api` |
| Cho phép nguồn Pod cùng namespace | **Có** | `ingress.from[].podSelector` |
| Cho phép Pod từ namespace có nhãn cụ thể | **Có** | `namespaceSelector` kết hợp `podSelector` |
| Cho phép dải IP | **Có**, với caveat về NAT/Pod IP | `ipBlock.cidr` và `except` |
| Giới hạn TCP/UDP port | **Có** | `protocol: TCP`, `port: 8080` |
| Cô lập ingress hoặc egress | **Có** | `policyTypes: [Ingress]`, `ingress: []` |
| Từ chối một kết nối bằng deny rule ưu tiên cao | **Không** trong API NetworkPolicy chuẩn | Không có thứ tự rule với `action: Deny` |
| Chọn HTTP path, hostname, JWT claim | **Không** | Cần Gateway/Ingress/authorization layer 7 |
| Quy định danh tính ServiceAccount ở tầng HTTP | **Không** | Cần identity/authn/authz hoặc tính năng CNI khác |
| Lọc FQDN bằng `toFQDNs` | **Không** trong Kubernetes NetworkPolicy chuẩn | Có thể là extension riêng của một CNI |
| Bảo vệ node/hostNetwork theo mọi tình huống | **Không bảo đảm bởi API chuẩn** | Phụ thuộc CNI và cấu hình node |

**NetworkPolicy không thay thế TLS, mTLS, authentication hoặc authorization.** Nó hạn chế phạm vi lưu lượng có thể tới Pod nhưng không chứng minh caller có quyền đọc dữ liệu nghiệp vụ hay giao dịch.

### 1.2. NetworkPolicy và Service khác vai trò

- **Service/EndpointSlice:** công bố một tên/cổng logic và tập Pod backend có thể thay đổi.
- **NetworkPolicy:** quy định traffic nào **được phép tới/ra khỏi Pod** theo selectors/IP/ports.
- **Ingress/Gateway:** tiếp nhận/định tuyến traffic phía vào theo listener, HTTP host/path/TLS tùy implementation.
- **RBAC:** kiểm soát danh tính được gọi **Kubernetes API**, không phải quyền gửi HTTP giữa mọi Pod.

Một Service `ClusterIP` tồn tại, DNS trả IP và EndpointSlice có hai Pod Ready **không có nghĩa** NetworkPolicy cho phép client tới chúng. Ngược lại, NetworkPolicy cho phép client không tự làm Service có endpoint hoặc backend ứng dụng lắng nghe đúng cổng.

## 2. Mô hình mặc định: chưa cô lập thì chưa bị NetworkPolicy hạn chế

Một điểm quan trọng: nếu một Pod **không được bất kỳ NetworkPolicy nào chọn để cô lập theo ingress**, thì traffic vào Pod đó **không bị NetworkPolicy chuẩn hạn chế theo ingress**. Tương tự đối với egress.

Mô hình này khác suy nghĩ “không viết rule allow nghĩa là tất cả bị chặn”.

### 2.1. Cô lập ingress

Ví dụ:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-orders-ingress
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress: []
~~~

Policy được tạo trong namespace nào thì `spec.podSelector` chọn **Pod mang `app=orders-api` trong namespace đó**. Các Pod khác trong namespace không tự bị policy này chọn.

Với Pod được chọn:

- `policyTypes: [Ingress]` xác lập **isolation theo ingress**.
- `ingress: []` không đưa ra rule ingress nào cho phép.
- Nếu **không có NetworkPolicy khác bổ sung quyền ingress** cho Pod đó, traffic ingress chịu kiểm soát của NetworkPolicy bị chặn theo mô hình chuẩn.
- Traffic **egress từ Pod đó chưa bị cô lập** bởi policy này.

**Không gọi đây là “deny rule” có độ ưu tiên cao.** Nếu một policy khác chọn cùng Pod và cho phép một nguồn, nguồn đó có thể vào, vì các rule được hợp lại.

### 2.2. Cô lập egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-orders-egress
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress: []
~~~

Với Pod được chọn, chính sách này cô lập traffic đi **ra ngoài** theo NetworkPolicy. Khi chưa có allow rule nào khác, Pod có thể không gọi được DNS, API ngoài, database hoặc Service nội bộ.

**Cô lập ingress và egress là hai chiều độc lập.** Một policy chỉ có `Ingress` không tự chặn Pod gửi request đi. Một policy chỉ có `Egress` không tự chặn kết nối mới đến Pod, dù các chính sách ở phía đối tác vẫn có thể chặn.

### 2.3. Cô lập cả hai chiều

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-orders-both
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

Đây là **default deny cả hai chiều cho nhóm Pod được chọn**, trong phạm vi các loại traffic mà NetworkPolicy/CNI kiểm soát. Nếu `podSelector: {}` ở cấp `spec`, **toàn bộ Pod trong namespace của policy** được chọn. Đây là thay đổi có thể cắt DNS, monitoring, telemetry, webhook và truy cập ứng dụng; chỉ dùng sau khi inventory và lập allowlist đủ.

### 2.4. Bốn trạng thái của một Pod theo hai hướng

| Ingress | Egress | Điều diễn ra dưới NetworkPolicy chuẩn |
| --- | --- | --- |
| Chưa cô lập | Chưa cô lập | NetworkPolicy không giới hạn kết nối mới vào hoặc ra từ Pod này |
| **Cô lập** | Chưa cô lập | Traffic vào phải nằm trong hợp allow-ingress; traffic ra chưa bị policy egress hạn chế |
| Chưa cô lập | **Cô lập** | Traffic ra phải nằm trong hợp allow-egress; traffic vào chưa bị policy ingress hạn chế |
| **Cô lập** | **Cô lập** | Mỗi chiều phải nằm trong hợp rule tương ứng; có thể cần quyền ở cả hai đầu |

Các cơ chế khác như NetworkPolicy khác chiều ở Pod đối tác, CNI policy mở rộng, cloud firewall, node security group và authorization ứng dụng vẫn có thể gây chặn dù bảng mô tả “chưa cô lập”.

## 3. Đọc cấu trúc chuẩn của một NetworkPolicy

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-orders-api
  namespace: application-space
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
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Ở ví dụ này:

| Trường | Câu hỏi nó trả lời |
| --- | --- |
| `metadata.namespace` | Chính sách được tạo trong namespace nào? |
| `spec.podSelector` | **Pod nào trong namespace của policy** sẽ được chọn và bị cô lập theo hướng đã khai báo? |
| `spec.policyTypes` | Cô lập và quản lý rule cho `Ingress`, `Egress` hay cả hai? |
| `ingress[].from` | Nguồn nào được phép **kết nối đến những Pod được chọn**? |
| `ingress[].ports` | Những cổng/protocol **trên phía Pod đích** nào được phép? |
| `egress[].to` | Đích nào Pod được chọn được phép **gửi traffic tới**? |
| `egress[].ports` | Những cổng/protocol **trên phía đích** nào được phép? |

**Không nhầm hai `podSelector` khác cấp:** `spec.podSelector` chọn Pod **chịu chính sách**; `ingress.from[].podSelector` hoặc `egress.to[].podSelector` chọn **đối tác** của kết nối theo ngữ nghĩa peer selector.

### 3.1. Quy tắc namespace của policy

NetworkPolicy có hiệu lực đối với **Pod thuộc namespace của NetworkPolicy đó**. Một policy ở namespace `application-space` với:

~~~yaml
spec:
  podSelector:
    matchLabels:
      app: orders-api
~~~

không trực tiếp cô lập Pod `app=orders-api` ở namespace `monitoring`.

Muốn quản lý nhiều namespace, bạn cần tạo policy tương ứng trong mỗi namespace hoặc dùng công cụ quản trị policy đã được tổ chức phê duyệt. **Một NetworkPolicy namespaced không “select Pod cần bảo vệ” trên toàn cluster chỉ bằng cách thêm namespaceSelector**; `namespaceSelector` chỉ xuất hiện ở điều kiện **peer** trong `from`/`to`.

### 3.2. podSelector rỗng ở cấp spec

~~~yaml
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
~~~

Ở đây `spec.podSelector: {}` có nghĩa **chọn mọi Pod trong namespace của policy**. Nó không nghĩa “không chọn Pod nào”.

Nếu mục tiêu chỉ là bảo vệ database, dùng selector hẹp như `app: payments-db` để tránh cô lập cả frontend, DNS test client hoặc monitoring trong namespace.

### 3.3. policyTypes được khai báo tường minh

API có quy tắc mặc định cho `policyTypes` nếu bị bỏ qua: mặc định bao gồm `Ingress`, và `Egress` còn được tính khi có egress rules tương ứng. Điều này có thể làm manifest khó đọc nếu người vận hành nhầm lẫn.

Trong bài học và môi trường production, **khai báo `policyTypes` tường minh** để thể hiện chiều nào đang được cô lập và tránh những thay đổi ngoài ý định khi thêm `egress` sau này.

## 4. Cho phép theo Pod label trong cùng namespace

Trường hợp đơn giản: `frontend` và `orders-api` cùng namespace, nhưng chỉ Pod có nhãn `role=frontend` mới được vào cổng TCP 8080 của `orders-api`.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-from-local-frontend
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
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Trong ví dụ, `from[].podSelector` **không đi kèm `namespaceSelector`**, nên nó chọn các Pod `role=frontend` **trong cùng namespace với NetworkPolicy**.

Nếu có Pod ở namespace `billing` mang nhãn `role=frontend`, nó **không được chọn chỉ nhờ rule này**.

### 4.1. Không nhầm nhãn với danh tính bảo mật mạnh

Kubernetes labels thuận tiện cho vận hành, nhưng người có quyền tạo/sửa Pod hoặc Pod template có thể được phép gắn labels. Nếu một principal không đáng tin có thể tự tạo Pod `role=frontend` trong namespace ứng dụng, policy nhãn đơn thuần có thể không đạt ranh giới bảo mật bạn mong muốn.

Để tăng độ tin cậy:

- Tách namespace theo mức tin cậy và nhóm sở hữu.
- Hạn chế RBAC `create/patch/update pods` và các controller workload.
- Áp admission policy kiểm soát những nhãn nhạy cảm hoặc cơ chế identity CNI/service mesh thích hợp.
- Dùng authentication/authorization ứng dụng và TLS/mTLS với dịch vụ nhạy cảm.

**NetworkPolicy dùng nhãn là cơ chế chia vùng mạng, không tự xác thực rằng một caller là “ứng dụng frontend chính thức”.**

## 5. Cho phép theo namespace label

Giả sử `orders-api` ở namespace `commerce` chỉ cho phép traffic từ các Pod thuộc namespace có nhãn `network-zone=trusted`.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-from-trusted-namespaces
  namespace: commerce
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
              network-zone: trusted
      ports:
        - protocol: TCP
          port: 8080
~~~

Ở đây `namespaceSelector` chọn **namespace object có label** `network-zone=trusted`, và **mọi Pod trong những namespace ấy** có thể được xét là nguồn cho rule này, không chỉ Pod có tên hoặc role cụ thể.

Ví dụ:

| Namespace nguồn | Namespace label | Pod label | Có khớp peer `namespaceSelector` không? |
| --- | --- | --- | --- |
| `frontend-prod` | `network-zone=trusted` | `app=frontend` | **Có** |
| `reporting-prod` | `network-zone=trusted` | `app=report-job` | **Có** |
| `sandbox` | `network-zone=untrusted` | `app=frontend` | **Không** |
| `commerce` | Không có `network-zone` | `app=frontend` | **Không** chỉ nhờ rule này |

**Nếu muốn chỉ một nhóm Pod bên trong namespace trusted**, cần kết hợp `namespaceSelector` và `podSelector` **trong cùng một mục peer** (phần kế tiếp).

### 5.1. Nhãn namespace là yếu tố phân quyền

Một namespace có thể được cấp nhãn qua:

~~~bash
kubectl get namespaces --show-labels
kubectl get namespace TEN_NAMESPACE -o yaml
~~~

Nhưng **không tự gắn `network-zone=trusted` lên namespace dùng chung** để làm kết nối chạy. Việc đổi namespace label có thể **mở quyền mạng cho mọi Pod của namespace đó** khi những NetworkPolicy khác cũng chọn nhãn tương tự.

Trong production, labels dùng để phân quyền mạng nên được đội nền tảng/ownership kiểm soát qua RBAC và admission; không xem chúng là thông tin trang trí.

### 5.2. Chọn namespace theo tên bằng label hệ thống

Trong các phiên bản Kubernetes hiện đại, namespace thường có nhãn hệ thống:

~~~text
kubernetes.io/metadata.name: frontend-prod
~~~

Có thể dùng `namespaceSelector.matchLabels` với key đó để khớp tên namespace mà không phụ thuộc nhãn tùy biến. Cần kiểm tra phiên bản và labels thực tế của cluster; trong lab ta chọn nhãn riêng để minh họa ranh giới quản trị rõ hơn.

**NetworkPolicy không dùng tên namespace thô như `namespace: frontend-prod` trực tiếp trong `NetworkPolicyPeer`**. Namespace được chọn bằng label selector.

## 6. AND và OR: chi tiết quyết định phạm vi allowlist

Đây là lỗi YAML phổ biến và có hậu quả rõ rệt về bảo mật.

### 6.1. Cùng một mục from: namespaceSelector AND podSelector

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            network-zone: trusted
        podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
~~~

Là **một phần tử trong danh sách `from`** chứa **hai selector**. Nó chọn:

> Pod có `role=frontend` **và** nằm trong namespace có `network-zone=trusted`.

Không có nghĩa chọn **mọi Pod** trong namespace trusted, và không có nghĩa chọn **mọi frontend** ở tất cả namespace.

### 6.2. Hai mục from tách biệt: namespaceSelector OR podSelector

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            network-zone: trusted
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
~~~

Đây là **hai phần tử** của `from`, mang ngữ nghĩa **OR**:

> Mọi Pod thuộc namespace trusted **hoặc** mọi Pod có `role=frontend` trong namespace của policy.

Rule này **rộng hơn** điều kiện AND của `6.1`. Chỉ khác cách xuống dòng/đặt dấu `-`, phạm vi mở có thể thay đổi lớn.

### 6.3. Bảng chân trị minh họa

Giả sử NetworkPolicy được tạo trong namespace `commerce`:

| Nguồn | Namespace trusted? | Pod `role=frontend`? | AND cùng một peer | OR hai peer |
| --- | --- | --- | --- | --- |
| Pod A ở `frontend-prod` | Có | Có | **Cho phép** | **Cho phép** |
| Pod B ở `frontend-prod` | Có | Không | Không | **Cho phép** |
| Pod C ở `sandbox` | Không | Có | Không | Không |
| Pod D ở `commerce` | Không | Có | Không | **Cho phép** |
| Pod E ở `sandbox` | Không | Không | Không | Không |

Đọc kết quả này theo **rule nguồn ingress**; kết nối thực tế còn cần Pod đích được policy chọn, port đúng và chiều egress phía nguồn không bị chặn.

### 6.4. Nhiều rule ingress cũng được hợp theo OR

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
      - namespaceSelector:
          matchLabels:
            network-zone: monitoring
    ports:
      - protocol: TCP
        port: 9090
~~~

Các kết nối hợp lệ có thể là:

- Nguồn `role=frontend` trong namespace của policy **vào TCP 8080**.
- Nguồn thuộc namespace `network-zone=monitoring` **vào TCP 9090**.

Đây là **hợp các tập kết nối được rule cho phép**, không có khái niệm rule thứ hai “ghi đè” rule thứ nhất.

### 6.5. Trường rỗng có thể mở phạm vi nhiều hơn dự kiến

| Cấu hình | Ý nghĩa cần cảnh giác |
| --- | --- |
| `spec.podSelector: {}` | Chọn **mọi Pod thuộc namespace của policy** |
| `from: [{podSelector: {}}]` | Chọn **mọi Pod cùng namespace** làm nguồn |
| `from: [{namespaceSelector: {}}]` | Chọn **mọi namespace**, tức mọi Pod của những namespace đó |
| `from: [{}]` | Peer không hạn chế nguồn, phạm vi rất rộng |
| `ingress: [{ports: [{port: 8080}]}]` | Không có `from` nên **mọi nguồn** được phép vào port đó theo policy |
| `ingress: []` với `policyTypes: [Ingress]` | Không rule nào cho phép ingress trong **policy ấy**, nhưng có thể có policy khác cộng quyền |
| `egress: []` với `policyTypes: [Egress]` | Không rule nào cho phép egress trong **policy ấy**, nhưng có thể có policy khác cộng quyền |

**Rà vị trí các dấu `-` bằng mắt và bằng test thực tế.** Cấu trúc YAML hợp lệ chưa chắc phản ánh đúng quyền bạn muốn cấp.

## 7. Cho phép bằng dải địa chỉ: ipBlock, cidr và except

Đôi khi nguồn/đích không phải Pod có nhãn mà là một dải IP **ngoài cụm** hoặc một mạng đối tác có địa chỉ được quản trị.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: example-partner-egress
spec:
  podSelector:
    matchLabels:
      app: report-job
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 203.0.113.0/24
            except:
              - 203.0.113.128/25
      ports:
        - protocol: TCP
          port: 443
~~~

`203.0.113.0/24` thuộc dải **TEST-NET-3 được dùng cho tài liệu**, không phải endpoint thật. Đây là ví dụ cấu trúc, **không apply vào production để kết nối đối tác**.

Rule trên mô tả các kết nối TCP tới **cổng đích 443** ở dải `203.0.113.0/24`, **ngoại trừ** `203.0.113.128/25`. Phần còn lại tương ứng `203.0.113.0–203.0.113.127`.

### 7.1. except không phải deny toàn cục

`ipBlock.except` chỉ **trừ một dải con khỏi mục ipBlock ấy**. Nó **không tạo quy tắc deny ưu tiên cao cho mọi NetworkPolicy khác**.

Giả sử policy A cho phép:

~~~yaml
to:
  - ipBlock:
      cidr: 203.0.113.0/24
      except:
        - 203.0.113.128/25
~~~

Nhưng policy B chọn cùng Pod và cho phép:

~~~yaml
to:
  - ipBlock:
      cidr: 203.0.113.192/26
~~~

Khi hợp các policy, dải `203.0.113.192/26` vẫn có thể được **cho phép bởi policy B**. `except` của policy A không veto policy B.

### 7.2. Giới hạn cú pháp của ipBlock

- `cidr` là dải CIDR hợp lệ như `198.51.100.0/24` hoặc dải IPv6 phù hợp.
- `except` phải là các dải con thuộc `cidr`.
- `ipBlock` là **một dạng peer riêng**, không đặt đồng thời `ipBlock` và `podSelector`/`namespaceSelector` trong cùng một peer để ngầm tạo AND.
- Địa chỉ IPv4/IPv6 có thể bị chi phối bởi khả năng dual-stack của cluster/CNI.
- Dải dùng trong tài liệu như `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` **không phải địa chỉ dịch vụ công cộng có thể dùng để test kết nối thật**.

### 7.3. Vì sao ipBlock không nên dùng để chọn Pod IP?

Trong Kubernetes, Pod IP có thể thay đổi qua rollout/scheduling; Pod có thể nằm trong overlay/underlay và traffic qua Service có thể bị DNAT/SNAT. **Thời điểm NAT so với NetworkPolicy enforcement không được bảo đảm thống nhất giữa mọi CNI/cloud implementation**.

Vì vậy:

- Khi nguồn/đích là **Pod**, ưu tiên `podSelector`/`namespaceSelector`.
- Khi cần cho phép một **mạng ngoài** được quản trị, cân nhắc `ipBlock` và chính sách egress/NAT thực tế.
- Không assume rule `ipBlock` theo **Service ClusterIP** sẽ luôn được áp như bạn đoán.
- Không dùng dải Pod CIDR để “cho phép Pod cụ thể” thay cho labels, vì địa chỉ có thể tái sử dụng và policy có thể áp trước/sau NAT.
- Với DNS/FQDN của external API, API NetworkPolicy chuẩn **không có** peer selector theo FQDN; IP thay đổi đòi cơ chế thích hợp hoặc extension của CNI đã được xác minh.

### 7.4. Kịch bản egress tới dịch vụ bên ngoài

Nếu Pod cần gửi báo cáo tới một API đối tác trên HTTPS:

1. Xác nhận endpoint và IP ranges do đối tác chính thức công bố.
2. Xác định Pod ra ngoài cluster qua NAT gateway, egress gateway, proxy hay đường trực tiếp.
3. Xem NetworkPolicy áp ở **địa chỉ nào** của flow theo CNI.
4. Cho phép DNS nếu ứng dụng phân giải FQDN, và cho phép IP/port đích phù hợp.
5. Kiểm tra kết nối từ một Pod thử nghiệm đúng namespace/node.
6. Xem xét dải IP thay đổi, CDN và TTL; địa chỉ đơn lẻ có thể không bền vững.

**Không mặc định một allowlist IP đảm bảo chỉ kết nối đến một tên miền hoặc một dịch vụ duy nhất.** Nhiều hostname có thể dùng chung IP/CDN, và một tên miền có thể đổi IP; với yêu cầu danh tính đích, cần TLS hostname verification hoặc chính sách layer 7 phù hợp.

## 8. Hai chiều của một kết nối đều có thể phải được cho phép

Xét Pod A tạo kết nối TCP tới Pod B:

~~~mermaid
flowchart LR
    A["Pod A: client"] -->|"Bước 1: egress của A"| L["Kiểm tra egress isolation/allow"]
    L -->|"Bước 2: ingress của B"| R["Kiểm tra ingress isolation/allow"]
    R --> B["Pod B: server:8080"]
~~~

Một kết nối mới giữa hai Pod chỉ đi qua theo mô hình chuẩn khi:

- **Egress của Pod A:** không bị cô lập, **hoặc** được một egress allow rule áp dụng cho A cho phép tới Pod B/port đó.
- **Ingress của Pod B:** không bị cô lập, **hoặc** được một ingress allow rule áp dụng cho B cho phép từ Pod A/port đó.

### 8.1. Ma trận kết quả

| Egress ở A | Ingress ở B | Kết quả theo NetworkPolicy chuẩn |
| --- | --- | --- |
| Không cô lập | Không cô lập | Được phép ở hai đầu |
| Cho phép A → B | Không cô lập | Được phép ở hai đầu |
| Không cô lập | Cho phép A → B | Được phép ở hai đầu |
| **Không cho A → B** | Cho phép A → B | **Bị chặn** ở egress A |
| Cho phép A → B | **Không cho A → B** | **Bị chặn** ở ingress B |
| Cho phép A → B | Cho phép A → B | Được phép bởi hai đầu |

Được phép theo NetworkPolicy **không bảo đảm request thành công**: DNS, Service routing, firewall, TLS, Pod readiness, listener và ứng dụng còn có thể thất bại.

### 8.2. Traffic trả lời và kết nối đang tồn tại

NetworkPolicy thường được thực thi với khái niệm kết nối/flow state phù hợp của dataplane. Traffic trả lời của một kết nối đã được cho phép thường được xử lý như traffic của flow đó, thay vì bắt buộc có rule “đảo ngược” y hệt. Tuy nhiên chi tiết UDP, ICMP, connection tracking và thay đổi policy với kết nối **đang tồn tại** có thể khác theo CNI.

**Không sử dụng NetworkPolicy như cơ chế bảo đảm ngắt ngay mọi kết nối đang mở** khi gỡ quyền. Cần kiểm thử CNI và có biện pháp terminate connection/rotate credentials riêng nếu yêu cầu thu hồi khẩn cấp.

## 9. Port và protocol: NetworkPolicy là chính sách kết nối, không phải HTTP path

Ví dụ một ingress rule:

~~~yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            app: web
    ports:
      - protocol: TCP
        port: 8080
~~~

Rule cho phép traffic tới **TCP port 8080 trên Pod đích được chọn** từ nguồn phù hợp. Nó không kiểm tra HTTP method `GET`/`POST`, Host header, URI path hoặc JSON payload.

### 9.1. Protocol được hỗ trợ

NetworkPolicy hỗ trợ khai báo `TCP` và `UDP`; `SCTP` có thể có hỗ trợ tùy phiên bản Kubernetes và CNI. Không giả định mọi cluster/OS/plugin mạng hỗ trợ SCTP như TCP.

Nếu `protocol` bị bỏ qua trong `ports[]`, mặc định thường là `TCP`. Viết tường minh để dễ review.

### 9.2. Port dạng số hoặc tên

~~~yaml
ports:
  - protocol: TCP
    port: 8080
~~~

hoặc:

~~~yaml
ports:
  - protocol: TCP
    port: http
~~~

Khi dùng **named port**, tên được đối chiếu theo ngữ nghĩa NetworkPolicy tới cổng được đặt tên trên Pod thích hợp (đối với ingress là Pod đích, egress có những giới hạn/chi tiết phụ thuộc implementation). Để giảm khác biệt trong lab và minh họa rõ port Service so với Pod, ta dùng **port số 8080**.

### 9.3. Service port 80 khác Pod port 8080

Giả sử:

~~~yaml
# Service đang nhận kết nối ở port 80 rồi chuyển tới Pod port 8080
ports:
  - name: http
    port: 80
    targetPort: 8080
~~~

Đối với **ingress NetworkPolicy chọn Pod backend**, mục tiêu rule thường là **Pod port 8080**, không phải Service port 80. Nếu policy chỉ cho phép port 80 nhưng backend thật sự nghe 8080, request tới Service có thể bị chặn ở chiều đến Pod.

Với **egress từ client gọi Service VIP**, địa chỉ/cổng được dataplane kiểm tra có thể phụ thuộc NAT implementation. Không suy rằng mọi rule egress tới Service IP:80 đều có hành vi giống nhau giữa các CNI. Dùng kiểm thử thực tế và ưu tiên Pod label selectors cho traffic Pod-to-Pod khi có thể.

### 9.4. Port range

NetworkPolicy còn có thể mô tả một dải cổng bằng `endPort` khi phiên bản/implementation hỗ trợ:

~~~yaml
ports:
  - protocol: TCP
    port: 8000
    endPort: 8010
~~~

Điều này biểu diễn dải TCP 8000–8010, không phải một HTTP URL range. Với cụm không có hỗ trợ phù hợp, cần xem error/event và khả năng CNI; không tạo rule port quá rộng chỉ để giảm lỗi.

## 10. Nhiều NetworkPolicy đồng thời: cộng quyền, không ghi đè

Giả sử Pod `app=orders-api` trong namespace `commerce` được chọn bởi ba NetworkPolicy:

1. `isolate-orders`: cô lập ingress, `ingress: []`.
2. `allow-frontend`: cho phép Pod `role=frontend` vào TCP 8080.
3. `allow-observability`: cho phép Pod thuộc namespace `network-zone=monitoring` vào TCP 9090.

Kết quả:

~~~text
Tập ingress được phép cho orders-api
  = tập của isolate-orders (rỗng)
    ∪ tập của allow-frontend
    ∪ tập của allow-observability

  = frontend → 8080
    HOẶC monitoring → 9090
~~~

**Không có precedence “policy tạo sau thắng policy tạo trước”.** Không có deny priority trong NetworkPolicy chuẩn.

### 10.1. Vì sao tạo một “deny all” không chặn rule allow khác?

~~~yaml
spec:
  podSelector: {}
  policyTypes: [Ingress]
  ingress: []
~~~

Policy này đặt tất cả Pod được chọn vào trạng thái ingress-isolated, nhưng **không phủ quyết** ingress rules mà một policy khác mở.

Nếu muốn thu hồi quyền kết nối:

- Xác định **tất cả** NetworkPolicy đang chọn Pod liên quan.
- Rà **hợp** ingress/egress rules, selectors và namespace labels.
- Sửa/xóa rule mở quyền ở **nguồn quản lý**, đánh giá ảnh hưởng rồi áp dụng.
- Kiểm tra lại traffic từ cả client được phép và client không được phép.

Không tạo thêm một policy rỗng rồi kỳ vọng override policy rộng đang tồn tại.

### 10.2. Quy trình suy luận tập hợp

Với một kết nối `client Pod A → server Pod B:8080`:

1. Xác định Pod A/B và namespace/labels thực tế.
2. Xác định mọi NetworkPolicy có `spec.podSelector` chọn A hoặc B trong namespace tương ứng.
3. Xác định A có **egress-isolated** hay không.
4. Nếu A bị egress-isolated, lấy **hợp** tất cả `egress` rules cho A và kiểm tra destination/port.
5. Xác định B có **ingress-isolated** hay không.
6. Nếu B bị ingress-isolated, lấy **hợp** tất cả `ingress` rules cho B và kiểm tra source/port.
7. Nếu được phép ở hai đầu, kiểm tra thêm DNS, Service, CNI, node firewall, backend listener và auth.

Đây là cách suy luận bền vững hơn việc đọc từng policy một và cố tìm “deny rule cuối cùng”.

## 11. CNI, dataplane và giới hạn enforcement

Một NetworkPolicy là **ý định cấu hình** được API server lưu. Enforcement mạng thường do **CNI/plugin mạng và dataplane tương ứng** cung cấp. Nếu cluster dùng plugin không thực thi NetworkPolicy hoặc chức năng này chưa được bật, Kubernetes có thể **chấp nhận manifest nhưng không chặn traffic**.

### 11.1. Những lớp tham gia

~~~mermaid
flowchart TD
    P["NetworkPolicy API object"] --> API["API server"]
    API --> WATCH["CNI policy controller/agent quan sát"]
    WATCH --> DP["Dataplane trên node:<br/>iptables, eBPF hoặc cơ chế khác"]
    C["Pod client"] --> S["Service / Pod network"]
    S --> DP
    DP --> T["Pod backend"]
~~~

Không nhất thiết mọi packet đi qua đúng một tiến trình có tên “agent”; đây là sơ đồ trách nhiệm. Các CNI khác nhau có kiến trúc enforcement, logs, counters và tính năng bổ sung khác nhau.

| Câu hỏi | Cách kiểm chứng phù hợp |
| --- | --- |
| Cluster dùng CNI nào? | Tài liệu hạ tầng và cấu hình/add-on do đội nền tảng quản lý |
| CNI có thực thi **Kubernetes NetworkPolicy** không? | Tài liệu phiên bản **và test traffic allow/deny thực tế** |
| Chính sách đã đến node chưa? | Trạng thái/log/metrics của CNI qua công cụ quản trị phù hợp |
| Traffic bị chặn tại sao? | Pod/namespace labels, policy tổng hợp, flow logs nếu CNI hỗ trợ |
| Policy áp lên hostNetwork/node traffic ra sao? | Tài liệu và thử nghiệm **đúng CNI**, không suy đoán từ API chuẩn |
| Traffic qua ClusterIP có bị NAT trước khi kiểm tra? | Kiểm tra implementation và phép thử trên cluster thực |

### 11.2. Không xem NetworkPolicy là một firewall tuyệt đối

Một số loại traffic có thể nằm ngoài phạm vi hoặc có hành vi không hoàn toàn đồng nhất giữa các triển khai, ví dụ:

- Traffic đến/từ **node** có Pod chạy hoặc **hostNetwork Pod**.
- Traffic tới DNS node-local, metadata server của cloud, địa chỉ link-local, kubelet hoặc API server.
- ICMP/ARP và các protocol ngoài TCP/UDP/SCTP.
- Đường đi qua Service VIP, NodePort, LoadBalancer, ingress/gateway proxy hoặc NAT.
- Connections đã được thiết lập trước khi thay đổi policy.
- Tương tác với một hệ thống policy mở rộng của CNI ngoài Kubernetes NetworkPolicy chuẩn.

**Không kết luận “namespace đã được cô lập tuyệt đối” chỉ vì có default-deny NetworkPolicy.** Đánh giá phải tính tới dataplane, node privileges, plugin extensions, admission/RBAC và identity của ứng dụng.

### 11.3. Kiểm tra NetworkPolicy đã thực sự được thực thi

Test bắt buộc cần **hai hướng kiểm chứng**:

1. Nguồn **được phép** thật sự kết nối được tới đích/port chính xác.
2. Nguồn **không được phép** thật sự bị chặn.

Chỉ test chiều “allow” có thể cho kết quả xanh ngay cả khi **CNI hoàn toàn không áp NetworkPolicy**. Chỉ test chiều “deny” có thể gây hiểu lầm nếu backend lỗi, DNS hỏng hoặc port sai từ trước. Vì vậy phải có **baseline** trước khi áp policy, rồi đo lại từ cùng các client.

## 12. NetworkPolicy với Service, DNS, Ingress và Gateway

Một ứng dụng thường nhận request qua Service chứ không từ Pod IP. Mô hình kiểm tra cần phân biệt:

~~~text
Pod client
  |
  | DNS Service name
  v
ClusterIP Service (port 80)
  |
  | Dataplane chuyển tới endpoint
  v
Pod backend (port 8080)
  |
  | NetworkPolicy chọn Pod backend
  v
Ứng dụng HTTP
~~~

### 12.1. NetworkPolicy không chọn tên Service làm peer

NetworkPolicy chuẩn **không có**:

~~~yaml
# KHÔNG PHẢI trường hợp lệ của NetworkPolicy chuẩn
toService:
  name: orders-api
~~~

Để cho phép traffic giữa các workload trong cluster, thường chọn **Pod backend labels** và namespace labels. Cần hiểu port được kiểm tra có thể là backend port sau NAT hoặc Service port trước NAT tùy chiều/implementation.

### 12.2. DNS phải được xét riêng khi cô lập egress

Nếu Pod bị `egress: []` cô lập, nó có thể không gửi được truy vấn DNS, dẫn tới:

~~~text
wget: bad address 'orders-api.commerce.svc'
~~~

Đây **chưa chứng minh** Service hay HTTP server hỏng. Có thể chỉ là Pod client không được gửi UDP/TCP 53 tới DNS.

Ví dụ minh họa cho phép DNS qua CoreDNS Pod với labels hay gặp:

~~~yaml
# ĐOẠN egress rule MINH HỌA; không phải policy đầy đủ
# Chỉ dùng sau khi đã xác minh labels, namespace và DNS topology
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

**Cảnh báo quan trọng:** không phải cluster nào cũng có CoreDNS với label `k8s-app=kube-dns`. Một số dùng NodeLocal DNSCache, coredns khác namespace, DNS proxy của CNI hoặc cấu hình DNS được quản lý ngoài Pod thông thường. Đường tới DNS Service VIP qua NAT cũng có thể ảnh hưởng enforcement. Trước khi áp, kiểm tra:

~~~bash
kubectl -n kube-system get pods --show-labels
kubectl -n TEN_NAMESPACE exec TEN_POD -- cat /etc/resolv.conf
~~~

Đây là lệnh đọc, có thể bị RBAC chặn. Thực thi policy DNS phải dựa trên **cấu trúc DNS thật của cluster**, không copy snippet trên như lời hứa phổ quát.

### 12.3. Source của Ingress/Gateway có thể là proxy Pod

Người dùng ngoài cluster gọi:

~~~text
Internet client → LB → Ingress/Gateway proxy → Service → Pod backend
~~~

Tại phía backend, **source IP/identity mà CNI nhìn thấy có thể là Pod của proxy, địa chỉ node hoặc giá trị khác** tùy implementation, NAT và traffic policy. Không tự cho rằng `ipBlock` nguồn IP người dùng Internet sẽ khớp ở backend.

Thông thường khi Ingress/Gateway chạy dạng Pod trong cluster, nên xem xét allowlist nguồn **namespace/Pod labels của proxy** theo kiến trúc CNI; với cloud LB kiểu khác phải kiểm tra đường mạng thực tế.

NetworkPolicy không đọc `X-Forwarded-For` để xác định người dùng HTTP. Nếu yêu cầu whitelist IP người dùng, cần đánh giá policy tại LB/edge/proxy layer đáng tin cậy.

### 12.4. NetworkPolicy không thay RBAC và app authorization

Một ServiceAccount không có RBAC `get services` vẫn có thể gọi HTTP tới Service nếu đường mạng và ứng dụng cho phép. Ngược lại, một cluster-admin có toàn quyền API vẫn có thể bị network policy/cơ chế firewall chặn khi gửi request từ một Pod không nằm trong allowlist.

**RBAC ≠ NetworkPolicy ≠ Authentication ứng dụng.** Với dữ liệu nhạy cảm, phải dùng nhiều lớp phối hợp.

## 13. Thiết kế allowlist theo luồng giao tiếp thực tế

Thay vì viết ngay `default-deny-all`, hãy lập bảng **nhu cầu kết nối tối thiểu** cho workload.

Ví dụ ứng dụng `orders-api`:

| Nguồn | Đích | Giao thức/cổng | Mục đích | Phương án selector phù hợp |
| --- | --- | --- | --- | --- |
| Frontend Pod trong namespace `shop` | Orders API Pod trong `commerce` | TCP/8080 | Gọi API đơn hàng | namespaceSelector **AND** podSelector |
| Metrics agent trong namespace `observability` | Orders API Pod | TCP/9090 | Scrape metrics | Namespace/Pod selector theo agent |
| Orders API Pod | PostgreSQL Pod trong namespace `data` | TCP/5432 | Truy vấn dữ liệu | Egress đến namespace/Pod đích và ingress phía DB |
| Orders API Pod | Cluster DNS | UDP/TCP 53 | Phân giải tên | Policy tương thích DNS thực tế |
| Orders API Pod | External payment API | TCP/443 | Gọi đối tác | Egress gateway/proxy hoặc IP ranges đã kiểm chứng |
| Pod khác không liên quan | Orders API | — | Không có nhu cầu | Không nằm trong ingress allowlist |

**Đọc bảng theo hướng kết nối mới**, không chỉ “ai muốn nhận traffic”. Với Postgres, nếu Orders API bị cô lập egress và DB bị cô lập ingress, **cả hai phía** cần allow phù hợp.

### 13.1. Lập kế hoạch triển khai không cắt traffic sản xuất

Quy trình gợi ý:

1. Xác định Service owners, Pod labels, namespace labels và luồng phụ thuộc thực tế.
2. Inventory app traffic bằng metrics/flow logs trong thời gian đủ đại diện.
3. Phân loại các luồng hợp lệ và ngoại lệ như DNS, monitoring, metrics, health checks, webhook, egress proxy.
4. Xác nhận CNI hỗ trợ NetworkPolicy và biết cách đo policy enforcement.
5. Dùng namespace staging/lab cùng kiến trúc để thử default-deny **hẹp**, bổ sung allow rules.
6. Đánh giá rủi ro của mọi `namespaceSelector: {}`, `from: [{}]` hoặc CIDR quá rộng.
7. Triển khai theo nhóm Pod/namespace có giám sát, kiểm chứng **nguồn được phép và nguồn bị chặn**.
8. Chuẩn bị rollback tới manifest policy trước đó, không tạo thêm deny rỗng như cách override.

Khi hệ thống lớn hoặc có autoscaling, Pod labels và namespace labels nên được quản lý từ nguồn manifest/GitOps; thay đổi nhãn có thể **lập tức đổi tập đối tác được phép** sau khi CNI đồng bộ.

## 14. Thực hành: cô lập backend và chỉ cho phép Pod/namespace đúng nhãn

Lab được thiết kế để chứng minh ba trạng thái:

1. **Trước policy:** ba client từ ba namespace đều gọi Service HTTP được.
2. **Sau policy cô lập ingress của backend:** cả ba client không gọi được (nếu CNI thực thi NetworkPolicy).
3. **Sau policy bổ sung allowlist:** client cùng namespace mang `role=tester` và client ở namespace `network-access=trusted` mang `role=tester` được phép; client ở namespace không tin cậy bị chặn.

**Tất cả Pod và policy mới thuộc ba namespace lab riêng; không sửa chính sách, nhãn Node, CNI hay namespace production.** Phép thử chỉ dùng dữ liệu giả, HTTP port 8080 và requests tài nguyên nhỏ.

### 14.1. Điều kiện cần trước khi bắt đầu

- Cluster **thử nghiệm** có CNI hỗ trợ và thực thi Kubernetes NetworkPolicy. Nếu chưa xác minh, dùng chính lab để kiểm chứng nhưng **không coi kết quả no-deny là PASS**.
- `kubectl` được phép tạo **ba namespace mới** hoặc được cấp sẵn ba namespace thử nghiệm độc lập.
- Quyền tạo/đọc Pod, Service, NetworkPolicy và `pods/exec` trong các namespace lab.
- Ít nhất một node có thể chạy các container nhỏ; image `busybox:1.36` hoặc mirror được cho phép có `httpd` và `wget`.
- Không có global policy/admission hoặc cơ chế mạng khác làm kết quả baseline sai; nếu có phải hiểu trước khi kết luận.

Kiểm tra:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespaces netpol-lab netpol-trusted netpol-other
kubectl auth can-i create namespaces
~~~

Lệnh `get namespaces` có thể trả `NotFound` cho các namespace chưa tạo, đó là kết quả dự kiến. Nếu bất kỳ namespace nào đã tồn tại nhưng không thuộc quyền sở hữu của bạn, **không dùng lại hoặc xóa**; chọn bộ tên lab khác và thay nhất quán trong toàn bộ manifest/lệnh.

Sau khi xác nhận context đúng cluster thử nghiệm và bạn có quyền:

~~~bash
kubectl create namespace netpol-lab
kubectl create namespace netpol-trusted
kubectl create namespace netpol-other
kubectl label namespace netpol-trusted network-access=trusted
kubectl label namespace netpol-other network-access=other
kubectl get namespaces --show-labels
~~~

Hai lệnh `label namespace` **chỉ áp dụng cho namespace vừa được tạo riêng**. Đổi namespace label có thể tác động tới chính sách mạng khác, vì vậy không chạy trên namespace dùng chung.

### 14.2. Kiểm tra RBAC và điều kiện hỗ trợ

~~~bash
kubectl auth can-i create networkpolicies.networking.k8s.io -n netpol-lab
kubectl auth can-i create pods -n netpol-lab
kubectl auth can-i create services -n netpol-lab
kubectl auth can-i create pods -n netpol-trusted
kubectl auth can-i create pods -n netpol-other
kubectl auth can-i create pods/exec -n netpol-lab
kubectl auth can-i create pods/exec -n netpol-trusted
kubectl auth can-i create pods/exec -n netpol-other
~~~

Nếu không có quyền, dừng tác vụ liên quan, không tự cấp ClusterRoleBinding hoặc chạy lệnh vượt chính sách. Một số cluster dùng default-deny sẵn bởi các policy ở namespace lab; kiểm tra:

~~~bash
kubectl -n netpol-lab get networkpolicies
kubectl -n netpol-trusted get networkpolicies
kubectl -n netpol-other get networkpolicies
~~~

Nếu đã có chính sách ngoài phạm vi bài lab, ghi chú và đánh giá lại baseline, không xóa chính sách do người khác sở hữu.

### 14.3. Tạo HTTP server và Service trong netpol-lab

Lưu file `netpol-server.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: echo-server
  namespace: netpol-lab
  labels:
    app: echo
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: http
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          mkdir -p /work/www
          printf 'netpol-lab-server-ok\n' > /work/www/index.html
          exec httpd -f -p 8080 -h /work/www
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      volumeMounts:
        - name: web-data
          mountPath: /work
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
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: web-data
      emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: echo-svc
  namespace: netpol-lab
spec:
  type: ClusterIP
  selector:
    app: echo
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

Áp dụng:

~~~bash
kubectl apply -f netpol-server.yaml
kubectl -n netpol-lab wait --for=condition=Ready pod/echo-server --timeout=120s
kubectl -n netpol-lab get pod,service -o wide
kubectl -n netpol-lab describe service echo-svc
~~~

**Giải thích:**

- Pod `echo-server` mang `app=echo`, chính là đối tượng mục tiêu của policy.
- Server nghe TCP **8080**; Service nhận **port 80** và ánh xạ tới Pod 8080.
- Readiness HTTP giúp tránh nhầm NetworkPolicy với server không phục vụ.
- `emptyDir` lưu HTML thử nghiệm. `fsGroup` và UID non-root phục vụ quyền ghi file vào volume theo cơ chế thông thường, không cấp quyền root container.
- Hệ thống không dùng token Kubernetes API trong container; lab không cần Secret hay dữ liệu nhạy cảm.

Nếu Pod không Ready, hãy sửa image/quyền/HTTP listener hoặc chính sách chung đã có trước khi thử NetworkPolicy. **Không đánh dấu một lệnh HTTP thất bại là “policy deny hoạt động” khi server đã lỗi từ đầu.**

### 14.4. Tạo ba Pod client có cùng Pod label nhưng khác namespace

Lưu `netpol-clients.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: client-local
  namespace: netpol-lab
  labels:
    role: tester
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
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
  name: client-trusted
  namespace: netpol-trusted
  labels:
    role: tester
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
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
  name: client-other
  namespace: netpol-other
  labels:
    role: tester
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

Ba client có cùng nhãn `role=tester` để chứng minh **namespaceSelector thật sự phân biệt nguồn**; không thể lấy khác biệt từ Pod role.

~~~bash
kubectl apply -f netpol-clients.yaml
kubectl -n netpol-lab wait --for=condition=Ready pod/client-local --timeout=120s
kubectl -n netpol-trusted wait --for=condition=Ready pod/client-trusted --timeout=120s
kubectl -n netpol-other wait --for=condition=Ready pod/client-other --timeout=120s
kubectl -n netpol-lab get pods --show-labels
kubectl -n netpol-trusted get pods --show-labels
kubectl -n netpol-other get pods --show-labels
~~~

### 14.5. Baseline trước policy: tất cả ba nguồn đều phải hoạt động

~~~bash
kubectl -n netpol-lab exec client-local -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
kubectl -n netpol-trusted exec client-trusted -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
kubectl -n netpol-other exec client-other -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
~~~

**PASS baseline:** cả ba lệnh trả `netpol-lab-server-ok`.

Nếu không:

- `bad address`/`no such host`: kiểm tra DNS, egress DNS, Service name/namespace.
- `Connection refused`: kiểm tra Pod listener/Service targetPort.
- `timeout`: kiểm tra NetworkPolicy có sẵn, CNI, firewall và tuyến mạng.
- Pod `NotReady`: sửa readiness/backend trước.

**Không áp default-deny tiếp nếu baseline chưa đạt.** Nếu các namespace lab đã có policy từ nền tảng, phải phân tích quyền cho phép hiện tại trước khi suy luận kết quả.

### 14.6. Áp policy cô lập ingress chỉ cho echo-server

Lưu `netpol-deny-echo.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-echo
  namespace: netpol-lab
spec:
  podSelector:
    matchLabels:
      app: echo
  policyTypes:
    - Ingress
  ingress: []
~~~

~~~bash
kubectl apply -f netpol-deny-echo.yaml
kubectl -n netpol-lab get networkpolicy isolate-echo -o yaml
~~~

Chờ CNI đồng bộ policy theo môi trường rồi thử lại **đúng ba lệnh `wget` của baseline**. Kỳ vọng cả ba kết nối mới không tới server:

| Nguồn | Kỳ vọng sau isolate-echo |
| --- | --- |
| `client-local` | **Bị chặn** |
| `client-trusted` | **Bị chặn** |
| `client-other` | **Bị chặn** |

Timeout/reset/connection failure cụ thể phụ thuộc CNI; **không có status code NetworkPolicy chung bắt buộc**. NetworkPolicy không nhất thiết tạo Kubernetes Event `FailedNetworkPolicy` khi chặn packet.

Nếu bất kỳ client nào vẫn nhận HTTP thành công sau khi CNI có đủ thời gian áp dụng, phải điều tra: plugin có enforce không, policy có chọn đúng Pod không, kết nối có bị giữ lại không, dataplane/cơ chế global policy thế nào. **Ghi BLOCKED: enforcement unverified** thay vì tuyên bố bài lab thành công.

### 14.7. Thêm allowlist: local Pod OR trusted namespace AND Pod

Lưu `netpol-allow-echo.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-echo-callers
  namespace: netpol-lab
spec:
  podSelector:
    matchLabels:
      app: echo
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: tester
        - namespaceSelector:
            matchLabels:
              network-access: trusted
          podSelector:
            matchLabels:
              role: tester
      ports:
        - protocol: TCP
          port: 8080
~~~

Đọc rất kỹ cấu trúc `from`:

1. Peer thứ nhất **chỉ có `podSelector`** → mọi `role=tester` **trong namespace netpol-lab**.
2. Peer thứ hai có **`namespaceSelector` và `podSelector` cùng một mục** → Pod `role=tester` **bên trong namespace có `network-access=trusted`**.
3. Hai peer là **OR**; một nguồn thỏa một trong hai có thể vào TCP 8080.
4. `ports[].port: 8080` là **cổng Pod server**, không phải port 80 trên Service.
5. `isolate-echo` vẫn tồn tại; `allow-echo-callers` **cộng thêm** quyền. Nó không bị policy rỗng phủ quyết.

Áp dụng:

~~~bash
kubectl apply -f netpol-allow-echo.yaml
kubectl -n netpol-lab get networkpolicies
kubectl get namespaces -L network-access
~~~

Thử lại:

~~~bash
kubectl -n netpol-lab exec client-local -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
kubectl -n netpol-trusted exec client-trusted -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
kubectl -n netpol-other exec client-other -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
~~~

**Kỳ vọng sau allowlist:**

| Client | Namespace label | Pod label | Kết quả |
| --- | --- | --- | --- |
| `client-local` | namespace `netpol-lab` | `role=tester` | **PASS**, khớp peer 1 |
| `client-trusted` | `network-access=trusted` | `role=tester` | **PASS**, khớp peer 2 (AND) |
| `client-other` | `network-access=other` | `role=tester` | **BLOCKED**, không khớp peer nào |

Đây là tiêu chí quan trọng nhất của lab: cùng một Pod label nhưng **khác namespace label** dẫn tới quyết định khác nhau, và rule Pod-only vẫn chỉ chọn Pod **cùng namespace với policy**.

**Không dùng tài khoản hoặc mạng production để “giả lập người lạ”.** Client khác namespace trong lab đủ để kiểm thử ngữ nghĩa.

### 14.8. Bảng kết quả cần ghi

| Phép thử | Trước policy | Chỉ `isolate-echo` | Sau `allow-echo-callers` |
| --- | --- | --- | --- |
| client-local → echo | Thành công | Chặn | Thành công |
| client-trusted → echo | Thành công | Chặn | Thành công |
| client-other → echo | Thành công | Chặn | Chặn |
| Service DNS resolution | Thành công | Thường vẫn thành công | Thường vẫn thành công |
| Service/Pod readiness | Ready | Vẫn có thể Ready | Vẫn có thể Ready |
| CNI enforcement | Chưa đánh giá | Chặn đúng mới chứng minh một phần | Kết hợp allow + deny đúng mới PASS |

**Lý do DNS và readiness có thể còn xanh:** policy `isolate-echo` chỉ cô lập **ingress tới Pod app=echo**; các Pod client không bị cô lập egress trong lab, DNS vẫn được phép theo những policy hiện có. Readiness HTTP do kubelet thực hiện qua node có thể có ngữ nghĩa riêng và **không phải phép thử client Pod bị chặn**.

Nếu policy được API nhận nhưng traffic không đổi, hãy phân biệt **YAML hợp lệ** với **CNI thực thi**. Báo cáo nên ghi bằng chứng từng giai đoạn, không chỉ dòng `networkpolicy created`.

## 15. Thực hành tùy chọn: cô lập egress của một client

Để minh họa nguyên tắc **cả hai phía kết nối có thể phải cho phép**, bạn có thể tạm cô lập egress **chỉ Pod `client-trusted` trong namespace lab riêng**. Khi đó server vẫn cho phép nguồn từ `netpol-trusted`, nhưng client không được gửi request đi.

**Chỉ làm khi phần 14 đã PASS, bạn sở hữu namespace `netpol-trusted`, và không có workflow khác phụ thuộc Pod client lab.**

Lưu `netpol-deny-client-egress.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-trusted-client-egress
  namespace: netpol-trusted
spec:
  podSelector:
    matchLabels:
      role: tester
  policyTypes:
    - Egress
  egress: []
~~~

~~~bash
kubectl apply -f netpol-deny-client-egress.yaml
kubectl -n netpol-trusted get networkpolicy isolate-trusted-client-egress
kubectl -n netpol-trusted exec client-trusted -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
~~~

**Kỳ vọng:** request của `client-trusted` thất bại vì **egress bị cô lập**, dù `allow-echo-callers` ở phía server vẫn cho phép ingress. Có thể lỗi xuất hiện ngay ở bước DNS nếu truy vấn DNS cũng bị chặn.

Để thấy chặn nằm ở **phía client**, `client-local` vẫn kết nối thành công:

~~~bash
kubectl -n netpol-lab exec client-local -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
~~~

Khôi phục quyền egress lab bằng cách xóa **đúng policy vừa tạo**:

~~~bash
kubectl -n netpol-trusted delete networkpolicy isolate-trusted-client-egress --ignore-not-found
kubectl -n netpol-trusted exec client-trusted -- \
  wget -T 3 -qO- http://echo-svc.netpol-lab.svc/
~~~

**Không kết luận “xóa một policy sẽ mở egress” trong mọi cluster.** Nếu còn policy egress khác chọn Pod, nó có thể tiếp tục cô lập/chặn. Trong lab riêng, kết quả mong đợi sau khi chỉ còn các policy ban đầu là client được phép kết nối trở lại.

### 15.1. Nếu muốn mở egress chọn lọc thay vì xóa policy

Một policy có thể cho phép egress tới **Pod đích theo namespace + Pod labels**:

~~~yaml
# Đoạn egress rules minh họa, không tự áp vào lab chính
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: netpol-lab
        podSelector:
          matchLabels:
            app: echo
    ports:
      - protocol: TCP
        port: 8080
~~~

Nhưng để tiếp tục gọi **Service DNS name**, bạn còn phải cho phép DNS thực tế; và Service VIP/port 80 có thể chịu khác biệt **NAT trước/sau policy** giữa CNI. Vì thế snippet này **không được hứa hẹn portable cho mọi Service flow**. Hãy test trực tiếp flow Pod-to-Pod trong lab nếu được cho phép, rồi test đường Service riêng.

Với production, quy trình đúng là **xác nhận dataplane implementation và luồng traffic**, không mặc định một allow rule theo labels đủ cho mọi dạng egress qua proxy hoặc Service VIP.

## 16. Phân biệt NetworkPolicy với những ranh giới khác

Kubernetes có nhiều lớp kiểm soát và mỗi lớp bảo vệ một điều khác nhau:

| Cơ chế | Quyết định chủ yếu | Không tự làm điều gì? |
| --- | --- | --- |
| NetworkPolicy | Pod nào có thể gửi/nhận traffic L3/L4 theo selectors/IP/ports | Không xác thực HTTP user, không quyết định RBAC |
| Kubernetes RBAC | Principal nào có thể gọi các thao tác Kubernetes API | Không tự cho/chặn HTTP tới ClusterIP |
| Pod Security Admission | Pod spec có đáp ứng chuẩn bảo mật runtime không | Không thay luật chọn nguồn/đích cho mọi flow |
| Service + EndpointSlice | Tên/cổng ổn định và backend Ready phù hợp | Không tự cấp quyền mạng hoặc TLS |
| Ingress/Gateway | HTTP(S) listener, host/path route, TLS và policy theo implementation | Không tự cho phép mọi Pod backend qua NetworkPolicy |
| Application authentication/authorization | Client/user nào được gọi API và thực hiện tác vụ | Không thay segmentation giữa Pod |
| TLS/mTLS | Bảo mật kênh và/hoặc danh tính kết nối | Không tự thay deny/allow CIDR và Pod selectors |
| Cloud security group/firewall | Traffic ở VM/node/VPC/load balancer theo phạm vi triển khai | Không tự hiểu mọi Pod labels |
| CNI policy mở rộng | Có thể hỗ trợ FQDN, deny rules, layer 7, service account identity... | Không phải tính năng portable của `networking.k8s.io/v1` |

### 16.1. Containers trong cùng Pod

Các container trong cùng Pod chia sẻ network namespace, có thể giao tiếp qua `localhost`. **NetworkPolicy chuẩn không phải công cụ phân chia mạng giữa hai container trong cùng một Pod**. Nếu cần mức độ tin cậy khác nhau giữa hai container, hãy xem lại việc đặt chúng chung Pod và dùng biện pháp isolation/authorization phù hợp.

### 16.2. Quyền đọc/ghi NetworkPolicy không phải quyền gửi traffic

Một người dùng không có RBAC `get networkpolicies` vẫn có thể gửi HTTP từ một Pod nếu đường mạng cho phép. Ngược lại, một quản trị viên có quyền đọc mọi NetworkPolicy không bảo đảm Pod chạy dưới một NetworkPolicy bị cô lập sẽ kết nối được tới backend.

**Phân quyền API và phân quyền mạng là hai miền khác nhau.** Đừng trao `create/patch/delete networkpolicies` rộng cho ứng dụng không có trách nhiệm quản trị chính sách mạng, vì thay đổi policy có thể mở hoặc cắt traffic của nhiều workload.

### 16.3. Traffic đến từ node và hostNetwork

Một số yêu cầu hệ thống như kubelet health check, CNI agent, node-local DNS hay hostNetwork traffic có cách xử lý khác các Pod network flow thông thường. Kubernetes NetworkPolicy tiêu chuẩn **không bảo đảm kiểm soát mọi traffic node/host-level**. Đội hạ tầng cần mô tả rõ policy của CNI, kubelet, firewall/node và dataplane, đồng thời đánh giá rủi ro nếu một workload có đặc quyền hostNetwork.

Không dùng một NetworkPolicy default deny làm bằng chứng duy nhất rằng kubelet, cloud metadata API hay mọi tiến trình trên host đã bị chặn.

## 17. Cách điều tra khi mạng bị chặn ngoài dự kiến

Sự cố thường được báo bằng một trong các câu: “DNS không resolve”, “Service có IP nhưng không gọi được”, “Pod Ready nhưng request timeout”, “chỉ client cùng namespace kết nối được” hoặc “áp NetworkPolicy rồi không có gì thay đổi”.

Hãy điều tra **theo tầng**, không xóa tất cả NetworkPolicy như phản xạ đầu tiên.

~~~mermaid
flowchart TD
    A["Client không kết nối được"] --> B{"DNS phân giải được?"}
    B -->|Không| D["Resolver, DNS Pod/Service,<br/>egress policy và NodeLocal DNS"]
    B -->|Có| C{"Service/EndpointSlice có backend Ready?"}
    C -->|Không| E["Service selector/ports,<br/>Pod readiness, rollout"]
    C -->|Có| F{"Backend listener/port đúng?"}
    F -->|Không| G["Container listener, targetPort,<br/>probe và application logs"]
    F -->|Có| H["Đọc network policies của client và server"]
    H --> I{"Ingress B và egress A đều cho phép?"}
    I -->|Không| J["Rà selectors, AND/OR, port,<br/>policyTypes, union policies"]
    I -->|Có| K["CNI enforcement, dataplane,<br/>NAT, firewall, node routing"]
~~~

### 17.1. Xác định đúng nguồn, đích và cổng

Đối với một kết nối cụ thể, ghi lại:

~~~text
Client Pod:      <namespace>/<name>
Client labels:   role=tester, app=web
Server Pod:      <namespace>/<name>
Server labels:   app=echo
Source network:  Pod network / node / external LB / gateway?
Destination:     Service DNS / ClusterIP / Pod IP
Service port:    80/TCP
Pod port:        8080/TCP
Result:          success / DNS fail / timeout / reset / HTTP error
~~~

Không chỉ ghi “Pod A không nói chuyện được với Service B”; phải biết client đang gọi **port Service hay port Pod**, DNS có hoạt động không, và kiểm thử được thực hiện từ đâu.

### 17.2. Lệnh quan sát Pod, namespace và NetworkPolicy

~~~bash
kubectl config current-context
kubectl -n TEN_SERVER_NS get pods --show-labels -o wide
kubectl -n TEN_CLIENT_NS get pods --show-labels -o wide
kubectl get namespaces --show-labels
kubectl -n TEN_SERVER_NS get networkpolicies
kubectl -n TEN_SERVER_NS get networkpolicies -o yaml
kubectl -n TEN_CLIENT_NS get networkpolicies -o yaml
~~~

Lưu ý: `kubectl -n ... get networkpolicies -o yaml` có thể hiển thị rất nhiều rule trong một môi trường lớn, nhưng **không phải bản hợp policy đã được tính sẵn**. Người điều tra phải xác định policy nào thực sự chọn Pod theo labels và hiểu các phép hợp.

### 17.3. Kiểm tra Service, DNS và app

~~~bash
kubectl -n TEN_SERVER_NS get service TEN_SERVICE -o yaml
kubectl -n TEN_SERVER_NS get endpointslices \
  -l kubernetes.io/service-name=TEN_SERVICE -o yaml
kubectl -n TEN_SERVER_NS describe pod TEN_SERVER_POD
kubectl -n TEN_SERVER_NS logs TEN_SERVER_POD
kubectl -n TEN_CLIENT_NS exec TEN_CLIENT_POD -- cat /etc/resolv.conf
~~~

Nếu một image production không có shell/`wget`/`nslookup`, đừng sửa image production chỉ để debug. Dùng Pod debug **được cấp quyền** trong namespace thử nghiệm hoặc công cụ CNI/observability phù hợp, tránh vô tình bypass policy bằng quyền hostNetwork/privileged.

### 17.4. Kết quả HTTP có thể đánh lạc hướng

| Biểu hiện | Khả năng gốc rễ | Bước tiếp theo |
| --- | --- | --- |
| DNS trả `bad address`/lookup fail | DNS server không truy cập được hoặc tên sai | Resolver, DNS egress, DNS Service/FQDN |
| DNS đúng, TCP timeout | NetworkPolicy, firewall, CNI routing, backend không nhận | Hai chiều policy, Pod IP, TCP listener và dataplane |
| `Connection refused` | Không có listener ở đích/port hoặc dataplane trả lỗi | Kiểm tra `targetPort`, container, endpoint và CNI |
| HTTP 403 | Ứng dụng/proxy authorization | Token/identity, app access logs; không suy ngay là NetworkPolicy |
| HTTP 404 | Route hoặc ứng dụng không có path | Service/Ingress/Gateway routing và handler |
| HTTP 502/503/504 từ gateway | Upstream health/timeout/route/backend connection | Gateway/Ingress logs, EndpointSlice, readiness |
| Service Ready nhưng một namespace không gọi được | Namespace/Pod selector hoặc egress phía client | Đối chiếu namespace labels và AND/OR |
| Apply policy không chặn traffic | CNI không enforce, policy không chọn Pod, allow rule khác | CNI support, policy union, traffic mới |
| Policy chặn cả frontend hợp lệ | Label sai, policy quá rộng, thiếu chiều egress hoặc sai port | So selector, namespace, Pod port và client egress |
| DNS hỏng sau khi bật deny egress | Không có DNS allow, NodeLocal DNS khác giả định | Xác minh resolver/DNS dataplane rồi cấp đúng luồng |
| Có policy default deny nhưng vẫn kết nối được | Policy khác cho phép; traffic node/host; hoặc CNI thiếu hỗ trợ | Tính union và kiểm tra nguồn/đường đi |

### 17.5. Một cách kiểm tra policy có thực thi hay không

Trong namespace lab riêng:

1. Xác nhận **baseline allow** khi chưa có policy.
2. Áp policy cô lập ingress hẹp lên đúng Pod server.
3. Mở **kết nối mới** từ Pod client vốn đã truy cập được.
4. Xác nhận kết nối bị chặn; nếu không, đối chiếu Pod labels và CNI implementation.
5. Thêm rule cho phép **chính xác một nhóm client**.
6. Xác nhận nhóm ấy kết nối được và nhóm khác tiếp tục bị chặn.
7. Ghi thời điểm policy thay đổi và thời điểm kết quả quan sát, vì đồng bộ có thể có độ trễ.

**Một test thành công hoặc thất bại đơn lẻ chưa đủ để khẳng định semantics của cả cluster.** Đặc biệt với pod-to-service qua NAT, thử từ nhiều node hoặc qua flow logs có thể cần thiết để xác định đường đi thực tế.

### 17.6. Rollback khác “cho phép tất cả”

Khi một policy mới làm ứng dụng lỗi, hãy rollback **đúng manifest policy thay đổi** về revision đã kiểm chứng, thay vì đặt:

~~~yaml
# ANTI-PATTERN nếu mở tạm không được quản trị:
ingress:
  - {}
~~~

Đoạn đó có thể mở rộng nguồn/cổng đến ngoài phạm vi mong muốn. Không dùng `namespaceSelector: {}` hoặc `ipBlock: 0.0.0.0/0` như cách sửa “tạm thời” mà không có phê duyệt và thời hạn thu hồi.

Trong sự cố production, quy trình change/incident management phải cân nhắc uptime và an toàn; bài lab chỉ hướng dẫn nguyên tắc khoanh vùng, không đưa lệnh thay đổi cluster production tùy tiện.

## 18. Các lỗi cấu hình và hiểu lầm phổ biến

**“Đã tạo NetworkPolicy là mọi traffic khác bị chặn.”** Sai. Policy chỉ chọn những Pod khớp `spec.podSelector` và chỉ cô lập chiều được khai báo; các Pod không bị chọn không tự bị ảnh hưởng.

**“podSelector không kèm namespaceSelector chọn Pod ở mọi namespace.”** Sai. Peer Pod selector đơn lẻ chọn Pod trong namespace của chính policy.

**“namespaceSelector là cách chọn các Pod mà policy sẽ cô lập trên mọi namespace.”** Sai. Pod bị cô lập luôn được chọn qua `spec.podSelector` trong namespace policy; namespaceSelector ở peer chỉ mô tả nguồn/đích.

**“Đặt namespaceSelector và podSelector ở hai mục peer là AND.”** Sai. Hai peer trong danh sách là OR; đặt chúng trong **cùng một peer** mới là AND.

**“namespaceSelector: {} nghĩa là không namespace nào.”** Sai. Selector rỗng khớp **mọi namespace**.

**“podSelector: {} nghĩa là không Pod nào.”** Sai. Tùy cấp nó chọn mọi Pod trong namespace policy hoặc mọi Pod của những namespace peer được chọn.

**“Rule deny mới sẽ thắng rule allow cũ.”** Sai. NetworkPolicy chuẩn không có deny-priority; các allow rule trên nhiều policy được **hợp**.

**“Thêm một policy ingress: [] vào đã đủ phủ quyết policy khác.”** Sai. Nó chỉ cô lập/không tự cho phép trong chính policy đó; allow của policy khác còn hiệu lực.

**“NetworkPolicy luôn chặn cả ingress và egress.”** Sai. Cần kiểm tra `policyTypes` và các rule theo từng chiều.

**“Nếu server cho ingress thì client luôn kết nối được.”** Sai. Client có thể bị policy egress cô lập.

**“ipBlock.except là deny tuyệt đối.”** Sai. Nó chỉ loại dải con khỏi **một peer ipBlock**, không veto allow của policy khác.

**“NetworkPolicy có thể match DNS hostname trực tiếp.”** Không trong API chuẩn; FQDN policy thường là extension CNI hoặc giải pháp mạng khác.

**“Service name là đối tượng nguồn/đích trực tiếp của NetworkPolicy.”** Không trong API chuẩn; dùng Pod/namespace selectors hoặc ipBlock đúng ngữ nghĩa.

**“Service port 80 luôn là port cần ghi trong ingress policy.”** Không. Policy chọn Pod đích thường cần port container/backend thật như 8080.

**“API server báo networkpolicy created nghĩa là đã enforce.”** Sai. Cần CNI hỗ trợ và test kết nối được phép/bị chặn.

**“Chặn egress không ảnh hưởng DNS.”** Sai. DNS là traffic mạng; default-deny egress có thể cắt DNS.

**“Một Pod Ready chứng minh NetworkPolicy cho phép mọi client.”** Sai. Readiness có thể do kubelet/node thực hiện và không đại diện các nguồn client.

**“Nếu Pod bị chặn sẽ có Event FailedNetworkPolicy mặc định.”** Không có bảo đảm Event kiểu đó; CNI có thể cung cấp flow logs hoặc metrics riêng.

**“NetworkPolicy chặn mọi traffic của node và hostNetwork như Pod traffic.”** Không có bảo đảm như vậy trong API chuẩn; cần xác minh CNI/node controls.

**“NetworkPolicy đảm bảo truy cập HTTP an toàn dù không authentication.”** Sai. Kết nối được phép không có nghĩa caller được quyền thực hiện nghiệp vụ.

## 19. Bài tập tự đánh giá

1. `NetworkPolicy` tạo trong namespace `commerce`, `spec.podSelector` chọn `app=orders`. Pod `app=orders` ở namespace `sandbox` có bị policy này cô lập không? Vì sao?
2. Nếu một Pod chưa được policy nào chọn theo ingress hoặc egress, NetworkPolicy chuẩn mặc định chặn hay cho phép hướng tương ứng?
3. Một policy chọn tất cả Pod qua `podSelector: {}` và khai báo `policyTypes: [Ingress]`, `ingress: []`. Nó làm gì với traffic ra ngoài của những Pod đó?
4. Nếu một policy khác cho phép `frontend → orders:8080`, `ingress: []` ở default-deny có phủ quyết quyền này không?
5. `from: [{podSelector: {matchLabels: {role: frontend}}}]` mà không có namespaceSelector chọn nguồn ở phạm vi nào?
6. `from` có một peer chứa `namespaceSelector: zone=trusted` và `podSelector: role=frontend`. Đó là AND hay OR?
7. `from` có **hai peer tách biệt**, một namespaceSelector trusted, một podSelector frontend. Đó là AND hay OR? Rủi ro gì?
8. `namespaceSelector: {}` trong một peer match những namespace nào?
9. Một client ở namespace không tin cậy nhưng tự gắn nhãn `role=frontend`. Trong lab, tại sao nó vẫn bị chặn sau policy `allow-echo-callers`?
10. Policy ingress cho phép TCP 8080 trên backend. Service nhận port 80, targetPort 8080. Ingress policy nên mô tả port nào trên Pod đích?
11. Một Pod được cô lập egress, Service và server đều healthy nhưng `nslookup` thất bại. Nguyên nhân liên quan policy nào cần kiểm tra?
12. Client A có egress deny tới B, nhưng B có ingress allow từ A. Kết nối TCP mới có được phép không?
13. `ipBlock: 203.0.113.0/24` với `except: 203.0.113.128/25` còn cho phép phần nào? Đây có phải rule deny toàn cục không?
14. Vì sao không nên hardcode Pod IP vào ipBlock để cho phép một ứng dụng Kubernetes?
15. Policy ingress cho phép mọi Pod ở namespace mang `network-zone=trusted`. Một Pod batch không có role frontend trong namespace ấy có thể kết nối không, nếu không có điều kiện podSelector?
16. Bạn apply NetworkPolicy thành công nhưng client “không đáng tin” vẫn kết nối được. Có thể kết luận policy YAML sai ngay không? Nêu ít nhất ba hướng kiểm tra.
17. Vì sao một lệnh `kubectl get networkpolicies -o yaml` không tự trả bảng “traffic thực tế được phép”?
18. Khi một service mesh proxy gửi traffic tới backend, vì sao NetworkPolicy có thể thấy source khác IP người dùng Internet?
19. Có thể dùng NetworkPolicy chuẩn để chặn HTTP path `/admin` và cho phép `/health` không? Cần lớp nào khác?
20. Một kết nối TCP đã thiết lập từ trước khi đổi policy. Có thể đảm bảo nó ngắt tức thời không?
21. Nếu chỉ test một client “được phép” gọi thành công, tại sao chưa chứng minh CNI đang enforce policy?
22. Khi sửa label namespace `network-access=trusted`, vì sao phải review mọi NetworkPolicy có `namespaceSelector` tham chiếu label đó?
23. Pod client và server đều chịu NetworkPolicy; trình bày thuật toán kiểm tra tối thiểu để xác định một flow A → B:8080 có được phép không.
24. NetworkPolicy có tự ngăn hai container **trong cùng Pod** kết nối qua localhost không?
25. Đề xuất thứ tự rollout NetworkPolicy cho database production mà không phá luồng backup, metrics, monitoring và DNS.

### Gợi ý đối chiếu

- **Câu 1:** không; `spec.podSelector` chỉ chọn Pod cùng namespace với policy.
- **Câu 2:** không bị NetworkPolicy hạn chế theo hướng chưa cô lập; cơ chế mạng khác vẫn có thể hạn chế.
- **Câu 3:** cô lập ingress đối với Pod được chọn, **không tự cô lập egress**.
- **Câu 4:** không; quyền từ các allow policies được hợp lại.
- **Câu 5:** các Pod `role=frontend` trong **namespace của NetworkPolicy**.
- **Câu 6:** AND, Pod phải thỏa role và nằm trong namespace trusted.
- **Câu 7:** OR, có thể mở cho mọi Pod trong namespace trusted hoặc frontend local, rộng hơn AND.
- **Câu 8:** mọi namespace.
- **Câu 9:** role trùng nhưng namespace label `other`, không khớp peer trusted; peer Pod-only chỉ match Pod trong `netpol-lab`.
- **Câu 10:** TCP **8080** ở Pod backend.
- **Câu 11:** egress của client tới DNS resolver, UDP/TCP 53, và đường DNS thực của CNI/NodeLocalDNS.
- **Câu 12:** không; egress của A phải cho phép và ingress của B phải cho phép, khi mỗi chiều bị cô lập.
- **Câu 13:** `203.0.113.0–203.0.113.127` trong peer đó; không phủ quyết allow từ policy khác.
- **Câu 14:** Pod IP thay đổi/tái sử dụng, NAT/Service routing khác theo CNI; dùng Pod/namespace labels.
- **Câu 15:** có thể, vì chỉ chọn namespace chứ không lọc Pod role.
- **Câu 16:** xem CNI support/enforcement, selector/labels, allow policy khác, flow state/NAT và source thực.
- **Câu 17:** output chỉ các policy riêng lẻ; cần tính Pod isolation và hợp rules theo từng hướng.
- **Câu 18:** proxy/LB có thể tạo kết nối tới backend bằng danh tính/IP proxy, sau NAT không còn IP client gốc.
- **Câu 19:** không; cần Gateway/Ingress/controller/service mesh/app authorization theo HTTP route/path.
- **Câu 20:** không có bảo đảm portable; phụ thuộc flow tracking và CNI.
- **Câu 21:** có thể CNI không enforce và mọi client đều được; cần test nguồn bị chặn.
- **Câu 22:** một thay đổi namespace label có thể mở rộng quyền trên nhiều policy ở namespace khác.
- **Câu 23:** xác định A/B, policy chọn A egress/B ingress, tính union rule hai chiều, đối chiếu source/dest/ports rồi kiểm tra dataplane.
- **Câu 24:** không; các container chung Pod có chung network namespace.
- **Câu 25:** inventory flows và owners, test staging, default deny theo Pod/namespace hẹp, allow DNS/metrics/backup/app chính thức, test allow+deny, canary, quan sát và rollback.

## 20. Checklist triển khai NetworkPolicy an toàn

| Cần kiểm tra | Bằng chứng hoặc hành động |
| --- | --- |
| Đúng cluster và namespace | `kubectl config current-context`, namespace owner, dùng `-n` |
| CNI thực thi NetworkPolicy | Tài liệu hỗ trợ + test allow/deny thực tế |
| Pod được chọn chính xác | `spec.podSelector` khớp nhãn thực tế của Pod trong policy namespace |
| Hướng isolation rõ ràng | `policyTypes: Ingress/Egress` tường minh, không bỏ sót |
| Nguồn/đích được phân loại | Pod-only, namespace-only, namespace AND Pod hoặc ipBlock |
| AND/OR không nhầm | Peer cùng mục là AND; các peer/rules là OR |
| Không tưởng có deny-priority | Rà **tất cả** NetworkPolicy chọn Pod và hợp allow rules |
| Namespace labels được quản trị | RBAC/admission không cho namespace untrusted tự gắn nhãn trusted |
| CIDR/except được kiểm chứng | Dải thật, không dùng TEST-NET, biết NAT/IP family |
| Port/protocol đúng | Phân biệt Service port, backend Pod port; TCP/UDP/SCTP nếu hỗ trợ |
| DNS không bị chặn ngoài ý định | Resolver, CoreDNS/NodeLocal DNS, UDP/TCP 53 theo dataplane |
| Ứng dụng/Service Ready | Pod readiness, Service selector, EndpointSlice và app listener |
| Kiểm tra cả hai chiều | Egress Pod nguồn và ingress Pod đích khi bị cô lập |
| Không bỏ qua hệ thống phụ thuộc | Metrics, logging, admission webhook, backup, object storage, API server |
| Ingress/Gateway có allow tương ứng | Source proxy thực tế, NetworkPolicy cho backend, external LB/firewall |
| Không xem default deny là tuyệt đối | HostNetwork, node, CNI extensions và flow state được đánh giá |
| Có observability | Logs/flow logs, metrics, request IDs, policy metadata và người sở hữu |
| Có rollback theo revision | Policy từ GitOps/manifest được review; không mở `from: [{}]` tùy tiện |
| Kiểm thử nguồn được phép | Request đúng endpoint và port thành công |
| Kiểm thử nguồn không được phép | Request mới bị chặn thực sự; không do DNS/app lỗi |
| Giữ bảo mật ứng dụng | TLS/mTLS, authentication/authorization và secrets vẫn bắt buộc |

## 21. Dọn dẹp lab theo nguyên tắc quyền sở hữu

**Chỉ dọn những tài nguyên chính bạn tạo trong ba namespace lab.** Trước khi xóa:

~~~bash
kubectl -n netpol-lab get pods,services,networkpolicies
kubectl -n netpol-trusted get pods,networkpolicies
kubectl -n netpol-other get pods,networkpolicies
kubectl -n netpol-lab get pvc
kubectl -n netpol-trusted get pvc
kubectl -n netpol-other get pvc
~~~

Nếu lab dùng namespace chung do quản trị viên cấp, **không xóa namespace**, chỉ xóa đúng tài nguyên do bạn tạo và không còn được sử dụng:

~~~bash
kubectl -n netpol-trusted delete networkpolicy isolate-trusted-client-egress --ignore-not-found
kubectl -n netpol-lab delete networkpolicy allow-echo-callers isolate-echo --ignore-not-found
kubectl -n netpol-lab delete pod echo-server client-local --ignore-not-found
kubectl -n netpol-trusted delete pod client-trusted --ignore-not-found
kubectl -n netpol-other delete pod client-other --ignore-not-found
kubectl -n netpol-lab delete service echo-svc --ignore-not-found
~~~

Nếu ba namespace **do bạn tạo mới riêng cho bài này**, đã kiểm tra không có workload/PVC/Secret/CustomResource nào của người khác và được phép xóa, có thể dọn toàn bộ namespace:

~~~bash
kubectl delete namespace netpol-lab
kubectl delete namespace netpol-trusted
kubectl delete namespace netpol-other
~~~

**Xóa namespace là hành động có thể phá hủy nhiều tài nguyên namespaced**, không chỉ những loại hiển thị qua `kubectl get all`. Không xóa namespace dùng chung, không xóa chính sách mạng cluster-wide của CNI, không chỉnh nhãn/taint node và không xóa các NetworkPolicy do nhóm khác quản lý để làm sạch kết quả lab.

## Ghi nhớ

**NetworkPolicy chuẩn mô tả mô hình cho phép kết nối theo Pod, namespace và dải địa chỉ: `spec.podSelector` chọn Pod cần bảo vệ trong namespace của policy; `ingress.from`/`egress.to` chọn peer bằng `podSelector`, `namespaceSelector` hoặc `ipBlock`; `ports` giới hạn transport/port.** Selector Pod đơn lẻ trong peer chọn Pod cùng namespace; namespaceSelector đơn lẻ chọn mọi Pod thuộc những namespace khớp; **namespaceSelector + podSelector trong cùng peer là AND**, còn nhiều peer/rule là OR. Một Pod chỉ bị hạn chế theo chiều đã được một policy chọn để cô lập, và **tất cả allow rules được hợp lại — không có deny rule ưu tiên trong NetworkPolicy chuẩn**. Với kết nối giữa hai Pod, có thể cần **cả egress nguồn và ingress đích cho phép**. Mã YAML đúng chưa bảo đảm enforcement: phải có CNI phù hợp, kiểm tra DNS, Service/EndpointSlice, NAT, node traffic và thử **cả nguồn được phép lẫn nguồn bị chặn**. Áp dụng chính sách từ phạm vi hẹp, kiểm soát nhãn, giám sát luồng và giữ phương án rollback giúp phân đoạn mạng Kubernetes **có bằng chứng, không cắt dịch vụ ngoài ý định và không nhầm NetworkPolicy với xác thực ứng dụng**.

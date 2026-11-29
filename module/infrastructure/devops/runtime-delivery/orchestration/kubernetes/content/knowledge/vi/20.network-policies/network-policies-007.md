# Phân biệt podSelector, namespaceSelector và cách kết hợp điều kiện

## 1. Bài toán: cho đúng nhóm Pod kết nối đến API nội bộ

Giả sử Kubernetes cluster có một API nội bộ tên `inventory`. Đội vận hành muốn API này chỉ chấp nhận kết nối TCP từ **những Pod có vai trò frontend thuộc các namespace đã được phê duyệt**. Các Pod batch trong cùng namespace frontend không được gọi API, và một Pod cũng mang nhãn `role=frontend` nhưng nằm trong namespace chưa phê duyệt cũng không được phép.

Nghe đơn giản, nhưng một dấu gạch đầu dòng trong YAML có thể làm thay đổi hoàn toàn chính sách:

- **`namespaceSelector` và `podSelector` nằm trong cùng một phần tử `from`**: hai điều kiện được kết hợp theo logic **AND**. Pod nguồn vừa phải thuộc namespace phù hợp, vừa phải mang nhãn Pod phù hợp.
- **`namespaceSelector` và `podSelector` nằm ở hai phần tử `from` khác nhau**: hai điều kiện được kết hợp theo logic **OR**. Chính sách có thể cho phép **tất cả Pod** từ namespace được chọn **hoặc** các Pod mang nhãn phù hợp trong namespace của NetworkPolicy, rộng hơn rất nhiều.

NetworkPolicy không tự sinh firewall nếu cluster không có plugin mạng thực thi nó. Vì vậy, bài này không chỉ học cú pháp mà còn học cách **mô hình hóa tập Pod được phép**, kiểm chứng bằng request từ những nguồn khác nhau và tránh thay đổi bảo mật theo kiểu thử-và-sai trên production.

Bài thuộc chương **NetworkPolicy**, mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Chủ đề kết nối networking, Pod, Service, namespace/metadata, scheduling, RBAC và vận hành an toàn; giúp triển khai, cập nhật, giám sát và khắc phục sự cố Kubernetes theo nguyên tắc **trạng thái mong muốn**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `spec.podSelector` của NetworkPolicy với `podSelector` bên trong `ingress.from[]` hoặc `egress.to[]`.
2. Xác định một `namespaceSelector` chọn **Namespace objects**, không trực tiếp chọn tên Pod hay nhãn của Deployment.
3. Viết chính sách **AND** bằng cách đặt cả `namespaceSelector` và `podSelector` trong **cùng một NetworkPolicyPeer**.
4. Chỉ ra chính xác lúc nào nhiều peer/rule tạo phép **OR**, và vì sao selector rỗng `{}` có thể mở phạm vi lớn.
5. Giải thích cách `Ingress`/`Egress`, `policyTypes`, default deny và các NetworkPolicy bổ sung tương tác.
6. Thực hành bốn nguồn client ở những namespace/Pod labels khác nhau để quan sát khác biệt AND/OR, sau đó hoàn nguyên chính sách.
7. Chẩn đoán kết nối bị chặn mà không tắt NetworkPolicy, mở quyền cluster-wide hoặc chỉnh CNI/node trên môi trường thật.

## 2. Mô hình nền: NetworkPolicy chọn Pod nào để bảo vệ?

Một resource `NetworkPolicy` nằm trong **một namespace**. Trường `spec.podSelector` ở cấp cao nhất xác định **các Pod đích của chính sách trong cùng namespace đó**.

Ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-example
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: inventory
  policyTypes:
    - Ingress
  ingress: []
```

Chính sách này chọn **những Pod có nhãn `app=inventory` thuộc namespace `apps`** và không khai báo bất kỳ quy tắc ingress cho phép nào. Trên cluster có CNI thực thi NetworkPolicy, nó tạo trạng thái **ingress-isolated** cho những Pod ấy: kết nối mới từ các nguồn thông thường vào chúng sẽ bị chặn ở hướng ingress, trừ khi **một NetworkPolicy khác** chọn cùng Pod và cho phép kết nối đó.

Các Pod `app=inventory` ở **namespace khác** không bị resource này chọn chỉ vì có cùng label.

### 2.1. Ba loại selector cần phân biệt

| Vị trí YAML | Nó chọn cái gì? | Phạm vi cần nhớ |
| --- | --- | --- |
| `spec.podSelector` | Các Pod **được áp dụng chính sách** | Chỉ trong namespace của NetworkPolicy |
| `ingress[].from[].podSelector` | Các Pod **nguồn** được xét cho ingress | Nếu không đi kèm `namespaceSelector`: chỉ trong namespace của NetworkPolicy |
| `egress[].to[].podSelector` | Các Pod **đích** được xét cho egress | Nếu không đi kèm `namespaceSelector`: chỉ trong namespace của NetworkPolicy |
| `ingress[].from[].namespaceSelector` | Namespace của những nguồn được phép | Chọn Namespace bằng **metadata.labels** của Namespace |
| `egress[].to[].namespaceSelector` | Namespace của những đích được phép | Chọn Namespace bằng **metadata.labels** của Namespace |

**Câu hỏi cần đặt trước khi đọc YAML:** selector này đang mô tả *Pod được bảo vệ*, *Pod nguồn* hay *Pod đích*? Cùng tên `podSelector` nhưng nằm ở hai cấp khác nhau sẽ có vai trò khác nhau.

### 2.2. Selector là bộ lọc theo nhãn, không theo tên resource

Giả sử Namespace có:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-frontend
  labels:
    training.example.com/segment: approved
```

Một Pod trong Namespace đó có:

```yaml
metadata:
  labels:
    role: frontend
    app: storefront
```

Hai nhãn thuộc **hai resource khác nhau**:

- `training.example.com/segment: approved` ở **Namespace.metadata.labels**;
- `role: frontend` ở **Pod.metadata.labels**.

Nhãn của Deployment ở `metadata.labels` ngoài Pod template **không tự trở thành Pod label**. Với Pod do Deployment sinh ra, cần xem `spec.template.metadata.labels` của Deployment hoặc nhãn thực tế bằng `kubectl get pods --show-labels`.

Kubernetes NetworkPolicy tiêu chuẩn là **allow-list ở L3/L4** dựa trên những selector, port và protocol được khai báo; nó không tự xác thực người dùng HTTP, phân tích JWT hay kiểm tra URL path.

## 3. Phép AND: namespace và Pod phải đồng thời khớp

Để chỉ cho các Pod `role=frontend` từ namespace `segment=approved` gọi inventory API, đặt hai selector vào **cùng một phần tử** trong danh sách `from`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: inventory-only-approved-frontend
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: inventory
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              training.example.com/segment: approved
          podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Đây là một resource đầy đủ để học cú pháp. Nó chỉ có hiệu lực thực sự nếu Namespace/Pod tương ứng tồn tại và CNI thực thi NetworkPolicy. Những tên/label ở đây là minh họa, không liên quan môi trường production cụ thể.

### 3.1. Đọc từng cấp thụt dòng

```text
NetworkPolicy (namespace apps)
  spec.podSelector
    app=inventory                    ← Pod đích được bảo vệ

  ingress[0]
    from[0]                          ← MỘT peer
      namespaceSelector
        segment=approved             ← điều kiện A
      podSelector
        role=frontend                ← điều kiện B
    ports[0]
      TCP/8080                       ← điều kiện cổng

Cho phép nếu: Pod đích được chọn
  VÀ namespace nguồn thỏa A
  VÀ Pod nguồn thỏa B
  VÀ traffic phù hợp TCP/8080.
```

Có thể viết bằng biểu thức tập hợp:

\[
\text{Nguồn được phép} =
\{\text{Pod trong namespace có segment=approved}\}
\cap
\{\text{Pod có role=frontend}\}.
\]

Toàn bộ nguồn phải thuộc **giao** của hai tập, không phải hợp. Vì `namespaceSelector` đã chỉ rõ namespace, `podSelector` trong **cùng peer** được đánh giá trên Pod thuộc những namespace được selector đó chọn, **không còn mặc định chỉ giới hạn namespace `apps`**.

### 3.2. Bảng chân trị

| Namespace của Pod nguồn | Label Pod nguồn | Có khớp AND không? |
| --- | --- | --- |
| `segment=approved` | `role=frontend` | **Có** |
| `segment=approved` | `role=worker` | Không |
| `segment=outsider` | `role=frontend` | Không |
| `segment=outsider` | `role=worker` | Không |
| Namespace chứa NetworkPolicy, không mang `segment=approved` | `role=frontend` | Không |

**Điểm tinh tế:** việc Pod nguồn nằm **cùng namespace** với Pod đích không tự tạo ngoại lệ. Khi NetworkPolicy chọn Pod đích cho Ingress, các kết nối cùng namespace cũng phải được một policy cho phép nếu không có rule phù hợp.

### 3.3. AND còn nằm bên trong từng selector

Một selector có nhiều `matchLabels` cũng phải khớp **tất cả** key/value:

```yaml
podSelector:
  matchLabels:
    role: frontend
    tier: web
```

Điều kiện là `role=frontend AND tier=web`. Tương tự, các điều kiện trong `matchExpressions` được kết hợp cùng với `matchLabels` theo logic AND:

```yaml
namespaceSelector:
  matchLabels:
    environment: staging
  matchExpressions:
    - key: team
      operator: In
      values: ["shop", "payments"]
```

Namespace cần có `environment=staging` **và** `team` thuộc một trong hai giá trị. `In` tạo phép lựa chọn trong giá trị của **một expression**, không biến toàn bộ selector thành OR.

## 4. Phép OR: hai phần tử `from` là hai nhánh cho phép khác nhau

Hãy so sánh với một YAML rất giống ví dụ trước:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: inventory-or-example
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: inventory
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              training.example.com/segment: approved
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Ở đây, `from` có **hai phần tử**:

1. `from[0]` chứa **chỉ `namespaceSelector`**: cho phép **mọi Pod** trong các namespace `segment=approved`.
2. `from[1]` chứa **chỉ `podSelector`**: cho phép các Pod `role=frontend` **trong namespace `apps`, nơi NetworkPolicy được khai báo**.

Kubernetes coi các phần tử trong danh sách `from` là **OR**. Vì vậy, tập cho phép là:

\[
\text{Nguồn được phép} =
\{\text{mọi Pod trong namespace approved}\}
\cup
\{\text{Pod role=frontend thuộc namespace apps}\}.
\]

Một Pod `role=worker` trong namespace approved **được phép** theo nhánh đầu, mặc dù không có nhãn frontend. Một Pod `role=frontend` ở namespace outsider **không được phép** chỉ vì nhánh thứ hai: nhánh `podSelector` đơn lẻ không mở rộng sang namespace khác.

### 4.1. Một dấu gạch ngang làm thay đổi phạm vi

**AND — cùng một phần tử danh sách**

```yaml
from:
  - namespaceSelector:
      matchLabels:
        training.example.com/segment: approved
    podSelector:
      matchLabels:
        role: frontend
```

**OR — hai phần tử danh sách**

```yaml
from:
  - namespaceSelector:
      matchLabels:
        training.example.com/segment: approved
  - podSelector:
      matchLabels:
        role: frontend
```

**Không được đọc YAML chỉ theo từ khóa `namespaceSelector`/`podSelector` mà bỏ qua mức thụt dòng và dấu `-`.** Đây là một trong những sai lầm có thể mở rộng quyền mạng ngoài dự kiến khi review NetworkPolicy.

### 4.2. Một rule, nhiều peer, nhiều rule

NetworkPolicy có ba tầng kết hợp phổ biến:

| Cấu trúc | Phép kết hợp | Ví dụ |
| --- | --- | --- |
| `namespaceSelector` + `podSelector` **trong một peer** | **AND** | Namespace approved **và** Pod frontend |
| Nhiều phần tử trong `ingress[].from[]` | **OR** | Nguồn A **hoặc** nguồn B |
| Nhiều phần tử trong `egress[].to[]` | **OR** | Đích A **hoặc** đích B |
| Nhiều phần tử trong `ingress[]` | **OR** giữa các rule cho phép | Rule nội bộ **hoặc** rule monitoring |
| Nhiều phần tử trong `egress[]` | **OR** giữa các rule cho phép | Rule API **hoặc** rule DNS |
| `from` và `ports` của **một ingress rule** | Cùng phải khớp, tức **AND** ở mức rule | Nguồn cho phép **và** TCP/8080 |
| Nhiều `ports[]` cùng rule | **OR** giữa các port/protocol | TCP/8080 **hoặc** TCP/8443 |

Mọi quy tắc nói trên phải được hiểu theo tập lưu lượng mà policy cho phép, không phải thứ tự evaluation kiểu firewall truyền thống. NetworkPolicy tiêu chuẩn **không có rule deny tường minh, không có priority để rule deny ghi đè rule allow**.

### 4.3. Các policy cùng chọn một Pod được cộng gộp

Nếu NetworkPolicy A cho phép frontend và NetworkPolicy B cho phép monitoring tới cùng Pod inventory, traffic thỏa **A hoặc B** vẫn được cho phép. Tạo thêm một policy `ingress: []` sau khi đã có policy cho phép **không “thu hồi”** các kết nối được một policy khác cho phép.

Trong Kubernetes NetworkPolicy tiêu chuẩn, tập cho phép của các policy cùng chọn Pod theo một hướng là **hợp của các rule allow**. Muốn thu hẹp phạm vi, phải xác định **tất cả NetworkPolicy** đang chọn Pod đích và sửa/xóa đúng các rule cho phép vượt phạm vi.

## 5. Selector rỗng `{}`, mảng rỗng `[]` và default deny

Hai ký hiệu YAML trông gần nhau nhưng có vai trò rất khác:

- `{}` là **selector rỗng**: khớp **tất cả** đối tượng trong phạm vi mà selector được áp dụng.
- `[]` là **danh sách rỗng**: không có phần tử/rule allow trong danh sách đó.

### 5.1. Ý nghĩa của selector rỗng theo vị trí

| Vị trí | Ví dụ | Tác động |
| --- | --- | --- |
| `spec.podSelector: {}` | `podSelector: {}` ở cấp NetworkPolicy | Chọn **tất cả Pod trong namespace của policy** làm đối tượng áp dụng |
| `from[].podSelector: {}` | Một peer chỉ có `podSelector: {}` | Cho phép **mọi Pod cùng namespace với NetworkPolicy** làm nguồn |
| `to[].podSelector: {}` | Một peer chỉ có `podSelector: {}` | Cho phép **mọi Pod cùng namespace với NetworkPolicy** làm đích |
| `from[].namespaceSelector: {}` | Một peer chỉ có `namespaceSelector: {}` | Cho phép nguồn từ **mọi Pod thuộc mọi namespace** |
| `to[].namespaceSelector: {}` | Một peer chỉ có `namespaceSelector: {}` | Cho phép đích thuộc **mọi namespace** |
| `namespaceSelector: {}` + `podSelector` cụ thể trong **cùng peer** | Nhóm hai selector | Cho phép **những Pod khớp podSelector ở mọi namespace** |

Ví dụ cho các Pod `role=frontend` ở **bất kỳ namespace nào**:

```yaml
ingress:
  - from:
      - namespaceSelector: {}
        podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
```

Đây không phải “mọi Pod” mà là **mọi Pod có `role=frontend` ở mọi namespace**. Nếu bạn bỏ `podSelector` và giữ `namespaceSelector: {}`, phạm vi mở thành **mọi Pod ở mọi namespace**.

### 5.2. Default deny ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: apps
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

Vì `podSelector: {}` chọn tất cả Pod trong namespace `apps` và `ingress: []` không có rule allow, chính sách này khiến các Pod đó bị **ingress-isolated**, trừ những kết nối được NetworkPolicy khác cho phép.

**Không được nhầm** với:

```yaml
ingress:
  - {}
```

Một rule ingress rỗng về cơ bản **không giới hạn nguồn và port**, tức mở cho tất cả ingress phù hợp với hướng mà rule này áp dụng. Nó **không phải** default deny. Tương tự, một peer quá rộng `from: [{namespaceSelector: {}}]` có thể mở toàn bộ namespace nguồn.

### 5.3. Default deny egress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: apps
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

Chính sách này cô lập **egress** của các Pod `apps`. Một tác dụng phụ rất hay gặp là **DNS query cũng không được phép**, khiến ứng dụng báo “không phân giải được tên” mặc dù CoreDNS vẫn khỏe.

Lưu ý **ngay cả cùng namespace** cũng không tự được miễn trừ. Khi dựa vào mô hình default-deny, bạn phải mở những luồng cần thiết: ứng dụng, DNS, giám sát, health checks, kết nối đến hệ thống phụ thuộc và đường traffic đặc thù của hạ tầng.

### 5.4. `policyTypes` và cô lập theo chiều

Mặc định, khi không có NetworkPolicy nào chọn một Pod trong một hướng cụ thể, Pod đó thường **không bị NetworkPolicy cô lập** theo hướng ấy. Một Pod bị cô lập ingress khi có ít nhất một policy chọn nó với `policyTypes` chứa `Ingress`; tương tự cho egress.

| Cấu hình | Ingress của Pod được chọn | Egress của Pod được chọn |
| --- | --- | --- |
| Chưa có policy nào chọn Pod | Không bị NetworkPolicy cô lập mặc định | Không bị NetworkPolicy cô lập mặc định |
| Chỉ có `policyTypes: [Ingress]` | Theo các rule ingress allow | Không bị policy này cô lập |
| Chỉ có `policyTypes: [Egress]` | Không bị policy này cô lập | Theo các rule egress allow |
| `policyTypes: [Ingress, Egress]` | Theo rule ingress allow | Theo rule egress allow |

Nếu không khai báo `policyTypes`, API có quy tắc mặc định dựa trên các trường ingress/egress; để tránh hiểu sai trong bài học và production, nên **khai báo tường minh** hướng bạn muốn kiểm soát.

## 6. Ingress và egress: hai đầu kết nối cần cùng được phép

Từ Pod nguồn `frontend` kết nối tới Pod đích `inventory`:

```mermaid
flowchart LR
    subgraph ClientNS["Namespace: frontend"]
      F["Pod frontend
      role=frontend"]
      E["Egress NetworkPolicy
      áp dụng lên F"]
    end
    subgraph ServerNS["Namespace: apps"]
      I["Ingress NetworkPolicy
      áp dụng lên API"]
      P["Pod inventory
      app=inventory"]
    end
    F -->|"new TCP connection"| E
    E -->|"Đích và port được phép?"| I
    I -->|"Nguồn và port được phép?"| P
```

Nếu **cả hai đầu đều bị NetworkPolicy cô lập theo hướng tương ứng**, kết nối mới chỉ được thiết lập khi:

- Egress policy chọn Pod nguồn và **cho phép** traffic tới Pod/port đích;
- Ingress policy chọn Pod đích và **cho phép** traffic từ Pod/port nguồn.

Nếu một đầu không bị cô lập theo hướng tương ứng, nó không cần một rule allow riêng cho hướng ấy. Những packet phản hồi của một kết nối đã được cho phép thông thường được xử lý theo cơ chế **stateful/connection tracking** của triển khai; không cần tạo rule đảo chiều cho từng response packet. Tuy nhiên chi tiết NAT/conntrack và protocol đặc biệt cần kiểm tra với CNI thực tế.

### 6.1. Ví dụ egress AND tương ứng

Ví dụ sau đặt ở namespace `frontend` và chỉ chọn các Pod có `role: frontend`. Nó cho phép egress TCP/8080 tới các Pod `app=inventory` **thuộc namespace có `segment=services`**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-to-inventory
  namespace: frontend
spec:
  podSelector:
    matchLabels:
      role: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              training.example.com/segment: services
          podSelector:
            matchLabels:
              app: inventory
      ports:
        - protocol: TCP
          port: 8080
```

**Tại đây `podSelector` cấp cao nhất chọn Pod nguồn `frontend`**, còn `egress.to[].podSelector` chọn **Pod đích `inventory`**. Cả `namespaceSelector` lẫn `podSelector` trong `to[0]` là AND như ở ingress.

Đây **chỉ là ví dụ đọc chính sách**, không áp dụng trong lab phía dưới. Khi bật egress isolation trên frontend, policy này **chưa cho phép DNS** hoặc những dịch vụ khác mà ứng dụng cần. Nếu client gọi `inventory` bằng DNS, bạn còn phải cho phép lưu lượng tới resolver của cluster theo policy thực tế.

### 6.2. DNS phải được xét như một luồng egress riêng

Đối với egress default-deny, một rule DNS thường cần xét cả **UDP/53 và TCP/53**, vì nhiều resolver có thể dùng TCP cho một số truy vấn hoặc fallback. Mẫu ý tưởng:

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

**Không sao chép đoạn này vào cluster thật mà không xác minh.** Nhãn `k8s-app: kube-dns` và vị trí DNS Pod có thể khác; một số cluster dùng NodeLocal DNSCache hoặc resolver khác, và enforcement trên đường Service VIP/NAT phụ thuộc CNI. Hãy kiểm tra **DNS nameserver trong `/etc/resolv.conf` của client**, Pod/Namespace labels của DNS implementation và chính sách mạng được khuyến nghị bởi nền tảng đang sử dụng.

Một rule egress chỉ cho Pod inventory mà quên DNS có thể tạo tình huống **gọi trực tiếp Pod IP thành công nhưng gọi Service theo tên không phân giải**. Đây là hai vấn đề tách biệt: một bên là quyền kết nối, bên còn lại là khả năng tìm địa chỉ.

### 6.3. NetworkPolicy không tự hiểu Service name

Kubernetes NetworkPolicy tiêu chuẩn dựa trên Pod/namespace selectors hoặc `ipBlock`/CIDR, cùng L4 ports và protocol. Nó **không có trường chuẩn** kiểu `toService: catalog` hoặc `toFQDN: api.example.com`, và không có policy HTTP path/Host/JWT.

Khi client gọi Service ClusterIP, traffic cuối cùng được đưa đến backend Pod IP. Vị trí áp dụng policy đối với DNAT/SNAT có thể khác theo plugin và đường đi packet; đừng mặc định một `ipBlock` chứa ClusterIP sẽ cho phép đúng Service trên mọi CNI. Với **Pod nội bộ**, dùng kết hợp namespace/pod selectors phù hợp thường rõ và bền vững hơn việc khóa vào Pod IP hoặc Service CIDR.

## 7. Thiết kế selector an toàn: RBAC, nhãn namespace và giới hạn của NetworkPolicy

### 7.1. Nhãn Namespace là quyết định bảo mật

Khi dùng:

```yaml
namespaceSelector:
  matchLabels:
    training.example.com/segment: approved
```

người có quyền thêm `training.example.com/segment=approved` cho Namespace có thể làm Pod trong đó **được xét vào phạm vi cho phép**, dù trước đây không có quyền truy cập API.

Do đó:

- RBAC/admission cần giới hạn **ai được sửa Namespace labels** dùng trong các rule bảo mật.
- Với môi trường nhiều tenant, không nên để mỗi nhóm tự gán nhãn “approved” mà không có xác minh.
- Dùng key label được quản trị, có owner và quy trình cấp/thu hồi, không dựa vào nhãn ngẫu nhiên.
- Khi review một policy, hãy kiểm tra **đối tượng Namespace nào đang mang label khớp**, không chỉ đọc một YAML tĩnh.

Kubernetes hiện đại thường gán nhãn `kubernetes.io/metadata.name` cho Namespace, nhưng cách sử dụng còn phụ thuộc phiên bản và chính sách quản trị. Nhãn tên namespace giúp tham chiếu chính xác, còn nhãn phân nhóm có thể phù hợp khi nhiều namespace cùng thuộc một vùng tin cậy.

### 7.2. Phân biệt label Pod với quyền chạy Pod

Một người có quyền tạo/sửa Pod template trong namespace đã được phê duyệt có thể thêm `role: frontend` để Pod mới khớp chính sách. Vì vậy, **label không phải danh tính cryptographic**; nếu policy dựa trên label, cần quản trị quyền tạo/sửa workload, namespace membership và admission.

NetworkPolicy hữu ích để thu hẹp đường mạng, nhưng ứng dụng vẫn cần **TLS/mTLS, xác thực và authorization** khi dữ liệu nhạy cảm. Không coi một Pod mang nhãn `role=frontend` là đã được xác thực như một client tin cậy.

### 7.3. `ipBlock` dành cho CIDR, không thay thế selector

Một peer có thể dùng `ipBlock` để chỉ một dải IP:

```yaml
from:
  - ipBlock:
      cidr: 192.0.2.0/24
      except:
        - 192.0.2.128/25
```

Địa chỉ `192.0.2.0/24` thuộc dải tài liệu minh họa, không dành cho deploy. `ipBlock` hữu ích cho những dải ngoài cluster có phạm vi biết trước, nhưng Pod IP thay đổi và nhiều đường NAT làm policy dựa trên CIDR khó quản lý đối với giao tiếp Pod–Pod. **Không thể kết hợp `ipBlock` với `podSelector`/`namespaceSelector` bên trong cùng một NetworkPolicyPeer**; đây là những dạng peer thay thế nhau theo API.

### 7.4. Những luồng mà NetworkPolicy tiêu chuẩn không bảo đảm chặn

Không coi NetworkPolicy là một firewall node hoàn chỉnh:

- **Pod dùng `hostNetwork`:** cách NetworkPolicy áp dụng cho host-networked Pod phụ thuộc CNI; có implementation xem traffic khác với Pod thông thường.
- **Traffic Pod ↔ node và đường host:** có những ngoại lệ/giới hạn theo mô hình NetworkPolicy và CNI. Không dùng NetworkPolicy như lớp duy nhất để khóa giao tiếp với kubelet/host.
- **Traffic loopback trong cùng Pod:** các container chia sẻ Pod network namespace, còn NetworkPolicy thường điều khiển luồng qua ranh giới Pod; đừng dùng NetworkPolicy để cô lập hoàn toàn hai container cùng Pod.
- **Layer 7 và danh tính:** HTTP path, header, JWT, người dùng, certificate identity không thuộc điều kiện chuẩn của NetworkPolicy.
- **CNI không có enforcement:** API server vẫn có thể lưu NetworkPolicy dù plugin không thực thi, làm “policy tồn tại” trở thành tín hiệu an toàn giả.

Những công nghệ như CiliumNetworkPolicy, Calico GlobalNetworkPolicy hoặc policy của service mesh có thể thêm tính năng ngoài chuẩn, **nhưng đó là API và semantics riêng**, không được suy ra từ resource `networking.k8s.io/v1`.

## 8. Lab: tạo bốn Pod nguồn để phân biệt AND và OR

### 8.1. Mục tiêu, điều kiện và an toàn

Lab dùng một cluster **kind/minikube hoặc cluster thử nghiệm cô lập đã có CNI thực thi Kubernetes NetworkPolicy**. Không phải mọi cấu hình kind/minikube mặc định đều hỗ trợ enforcement NetworkPolicy. **Phải kiểm tra plugin hoặc xác nhận với người quản trị trước**; nếu plugin không thực thi, resource vẫn được tạo nhưng kết quả allow/deny sẽ không đáng tin.

Chúng ta tạo **ba namespace**:

| Namespace | Label Namespace | Vai trò |
| --- | --- | --- |
| `np-apps-lab` | `training.example.com/segment=services` | Chứa Pod API đích và một Pod frontend cùng namespace |
| `np-clients-lab` | `training.example.com/segment=approved` | Chứa frontend được phê duyệt và worker không phải frontend |
| `np-outsiders-lab` | `training.example.com/segment=outsider` | Chứa frontend của vùng chưa được phê duyệt |

Sơ đồ:

```mermaid
flowchart LR
    subgraph Approved["np-clients-lab — segment=approved"]
      AF["frontend-approved
      role=frontend"]
      AW["worker-approved
      role=worker"]
    end
    subgraph Outsiders["np-outsiders-lab — segment=outsider"]
      OF["frontend-outsider
      role=frontend"]
    end
    subgraph Apps["np-apps-lab — segment=services"]
      LF["frontend-local
      role=frontend"]
      API["api
      app=api, TCP/8080"]
    end
    AF --> API
    AW --> API
    OF --> API
    LF --> API
```

**Mục tiêu kiểm thử:**

1. Khi chưa áp dụng policy, cả bốn client **có thể** gọi backend trên cluster lab không có default-deny khác.
2. Với policy AND, **chỉ** `frontend-approved` được gọi API.
3. Khi đổi **chính sách đó** thành OR, `worker-approved` và `frontend-local` cũng được phép; `frontend-outsider` vẫn không.
4. Sau khi xóa policy lab, hệ thống trở về trạng thái không còn ingress isolation do policy này tạo.

Lab **không tạo Secret thật, không dùng hostNetwork/hostPath/privileged, không thay route/iptables/CNI trên node**. Các lệnh tạo, patch, xóa chỉ được chạy trong những namespace lab bạn sở hữu. Dữ liệu HTTP là chuỗi giả và không có side effect.

### 8.2. Xác minh context, namespace và CNI

Thay `LAB_CONTEXT` bằng context thực tế sau khi xem danh sách:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace np-apps-lab
kubectl --context LAB_CONTEXT get namespace np-clients-lab
kubectl --context LAB_CONTEXT get namespace np-outsiders-lab
```

`NotFound` là bình thường nếu namespace chưa được tạo. Nếu một tên đã được dùng, **không ghi đè/xóa**: chọn bộ tên khác và thay đồng bộ trong manifest, policy và URL. Nếu cluster có admission mặc định cài NetworkPolicy trong namespace mới, quan sát baseline và chính sách hiện hữu trước khi diễn giải kết quả.

**Cần một CNI có NetworkPolicy enforcement.** Việc `kubectl api-resources` liệt kê `networkpolicies` chỉ chứng minh API tồn tại, **không chứng minh plugin đã thực thi**. Bạn có thể kiểm tra tài liệu/cấu hình lab do quản trị viên cung cấp và so sánh trạng thái trước/sau policy bằng test traffic ở các bước tiếp theo, nhưng không thay CNI trên cluster đang được chia sẻ.

### 8.3. Manifest backend API và bốn Pod client

Lưu nội dung dưới đây thành `np-selectors-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: np-apps-lab
  labels:
    training.example.com/segment: services
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Namespace
metadata:
  name: np-clients-lab
  labels:
    training.example.com/segment: approved
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Namespace
metadata:
  name: np-outsiders-lab
  labels:
    training.example.com/segment: outsider
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-page
  namespace: np-apps-lab
data:
  index.html: |
    network-policy-demo-ok
---
apiVersion: v1
kind: Pod
metadata:
  name: api
  namespace: np-apps-lab
  labels:
    app: api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["exec httpd -f -p 0.0.0.0:8080 -h /site"]
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      volumeMounts:
        - name: page
          mountPath: /site
          readOnly: true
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
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: page
      configMap:
        name: api-page
---
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: np-apps-lab
spec:
  type: ClusterIP
  selector:
    app: api
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: frontend-approved
  namespace: np-clients-lab
  labels:
    role: frontend
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 36000"]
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
  name: worker-approved
  namespace: np-clients-lab
  labels:
    role: worker
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 36000"]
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
  name: frontend-outsider
  namespace: np-outsiders-lab
  labels:
    role: frontend
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 36000"]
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
  name: frontend-local
  namespace: np-apps-lab
  labels:
    role: frontend
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 36000"]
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
```

**Giải thích thiết kế:**

- Pod `api` là **đích bảo vệ**, label `app=api` và listen `0.0.0.0:8080`; Service `api` cũng dùng port 8080 để tránh nhầm port khi học logic selector.
- ConfigMap chỉ chứa trang test tĩnh `network-policy-demo-ok`, không có credential.
- Các Pod client không mở listener và không có ServiceAccount token được mount, chỉ gửi HTTP GET đến Service.
- Mỗi client có một tổ hợp namespace/Pod label để phân biệt **AND với OR**.
- Namespace gắn Pod Security `restricted`; container chạy non-root, không privileged/hostNetwork/hostPath và có requests/limits nhỏ. Đây là cấu hình lab, không đại diện sizing production.

### 8.4. Khởi động và kiểm tra baseline không có policy

```bash
kubectl --context LAB_CONTEXT apply -f np-selectors-lab.yaml
kubectl --context LAB_CONTEXT -n np-apps-lab \
  wait --for=condition=Ready pod/api --timeout=120s
kubectl --context LAB_CONTEXT -n np-apps-lab \
  wait --for=condition=Ready pod/frontend-local --timeout=120s
kubectl --context LAB_CONTEXT -n np-clients-lab \
  wait --for=condition=Ready pod/frontend-approved --timeout=120s
kubectl --context LAB_CONTEXT -n np-clients-lab \
  wait --for=condition=Ready pod/worker-approved --timeout=120s
kubectl --context LAB_CONTEXT -n np-outsiders-lab \
  wait --for=condition=Ready pod/frontend-outsider --timeout=120s

kubectl --context LAB_CONTEXT -n np-apps-lab get pods,services -o wide
kubectl --context LAB_CONTEXT -n np-apps-lab get endpointslices \
  -l kubernetes.io/service-name=api
kubectl --context LAB_CONTEXT -n np-apps-lab get networkpolicies
```

Trước khi thêm NetworkPolicy, thử từ **cả bốn nguồn**. URL được viết có namespace để không phụ thuộc namespace của client:

```bash
kubectl --context LAB_CONTEXT -n np-clients-lab \
  exec pod/frontend-approved -c client -- \
  wget -q -T 3 -O - http://api.np-apps-lab.svc:8080/

kubectl --context LAB_CONTEXT -n np-clients-lab \
  exec pod/worker-approved -c client -- \
  wget -q -T 3 -O - http://api.np-apps-lab.svc:8080/

kubectl --context LAB_CONTEXT -n np-outsiders-lab \
  exec pod/frontend-outsider -c client -- \
  wget -q -T 3 -O - http://api.np-apps-lab.svc:8080/

kubectl --context LAB_CONTEXT -n np-apps-lab \
  exec pod/frontend-local -c client -- \
  wget -q -T 3 -O - http://api.np-apps-lab.svc:8080/
```

Trong namespace mới chưa có policy nào và trên cluster mạng hoạt động bình thường, **cả bốn lệnh nên trả `network-policy-demo-ok`**. Nếu baseline không đúng, **dừng lại**: kiểm tra Service/EndpointSlice, DNS, NetworkPolicy do admission tự tạo, CNI, Pod readiness và namespace. Không tạo tiếp policy rồi kết luận nguyên nhân từ kết quả thiếu baseline.

### 8.5. Phase A — áp dụng chính sách AND

Lưu thành `np-policy-and.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-selected-clients
  namespace: np-apps-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              training.example.com/segment: approved
          podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Hai selector nằm **trong một phần tử `from[0]`**. Apply và đọc lại:

```bash
kubectl --context LAB_CONTEXT apply -f np-policy-and.yaml
kubectl --context LAB_CONTEXT -n np-apps-lab \
  get networkpolicy api-from-selected-clients -o yaml
kubectl --context LAB_CONTEXT -n np-apps-lab \
  describe networkpolicy api-from-selected-clients
```

Đợi CNI/dataplane hội tụ rồi **chạy lại bốn lệnh `wget` ở bước 8.4**. Kỳ vọng:

| Client nguồn | Namespace | Pod label | AND cho phép? |
| --- | --- | --- | --- |
| `frontend-approved` | `segment=approved` | `role=frontend` | **Có** |
| `worker-approved` | `segment=approved` | `role=worker` | **Không** |
| `frontend-outsider` | `segment=outsider` | `role=frontend` | **Không** |
| `frontend-local` | `segment=services` | `role=frontend` | **Không** |

Các lệnh kiểm tra Pod **bị chặn** được kỳ vọng trả nonzero/timeout; đây là **kết quả đúng** của thử nghiệm. Vì NetworkPolicy chuẩn không yêu cầu proxy trả HTTP 403, thường bạn sẽ thấy timeout hoặc lỗi mạng, **không phải JSON “Forbidden”**. Nếu kết quả không đúng ngay lập tức, đợi một lúc, thử kết nối mới và đọc policy/labels; không dựa vào một kết nối TCP đã được thiết lập trước khi policy thay đổi.

### 8.6. Phase B — đổi **cùng policy** sang OR

Lưu thành `np-policy-or.yaml` với **đúng cùng `metadata.name` và `metadata.namespace`** để cập nhật policy đã tạo, **không tạo policy thứ hai**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-selected-clients
  namespace: np-apps-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              training.example.com/segment: approved
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Hai selector giờ là **hai phần tử `from[0]` và `from[1]`**, nên đây là **OR**:

```bash
kubectl --context LAB_CONTEXT apply -f np-policy-or.yaml
kubectl --context LAB_CONTEXT -n np-apps-lab \
  get networkpolicy api-from-selected-clients -o yaml
```

Đợi policy được dataplane áp dụng, chạy lại **cùng bốn lệnh `wget`**:

| Client nguồn | Lý do theo OR | Kỳ vọng |
| --- | --- | --- |
| `frontend-approved` | Namespace approved thỏa nhánh 1; nhánh 2 không cần xét | **Cho phép** |
| `worker-approved` | Namespace approved thỏa nhánh 1 dù role=worker | **Cho phép** |
| `frontend-outsider` | Namespace không approved; `podSelector` đơn lẻ ở nhánh 2 chỉ xét `np-apps-lab` | **Chặn** |
| `frontend-local` | Cùng namespace policy `np-apps-lab` và role=frontend nên thỏa nhánh 2 | **Cho phép** |

**So sánh Phase A với B:** chỉ thay đổi vị trí **một dấu `-`**, nhưng có thêm **hai nguồn** được phép truy cập API. Đây là lý do phải review cấu trúc YAML và test những nguồn **không được phép**, chứ không chỉ xác nhận nguồn hợp lệ vẫn gọi được.

### 8.7. Mở rộng suy luận mà không cần tạo thêm policy

Nếu Phase B chỉ thay phần `from` bằng:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        training.example.com/segment: approved
```

thì **mọi Pod từ namespace approved** sẽ được phép, còn `frontend-local` không còn được phép chỉ vì label frontend.

Nếu dùng:

```yaml
from:
  - namespaceSelector: {}
    podSelector:
      matchLabels:
        role: frontend
```

thì **frontend-approved, frontend-outsider và frontend-local** sẽ được phép, còn worker-approved không. Đây là AND giữa **mọi namespace** và **role=frontend**.

Nếu chỉ dùng:

```yaml
from:
  - podSelector:
      matchLabels:
        role: frontend
```

thì **chỉ frontend-local** có thể được phép trong bốn client, vì peer `podSelector` đơn lẻ giới hạn trong namespace `np-apps-lab`.

Không bắt buộc apply các biến thể này. Hãy tự lập bảng chân trị trước, rồi nếu muốn kiểm chứng trên lab phải **cập nhật cùng một policy**, tránh giữ nhiều policy cùng chọn Pod `api` vì chúng cộng gộp allow và làm mất tính đối chứng.

### 8.8. Khôi phục quyền hẹp và cleanup

Nếu chưa cleanup ngay, quay lại chính sách AND đã được xác minh:

```bash
kubectl --context LAB_CONTEXT apply -f np-policy-and.yaml
kubectl --context LAB_CONTEXT -n np-apps-lab \
  get networkpolicy api-from-selected-clients -o yaml
```

Muốn trả về **trạng thái không có chính sách do lab tạo**, xóa đúng policy:

```bash
kubectl --context LAB_CONTEXT -n np-apps-lab \
  delete networkpolicy api-from-selected-clients
kubectl --context LAB_CONTEXT -n np-apps-lab get networkpolicies
```

Sau khi xóa, các client có thể gọi lại API **nếu không có policy khác đang cô lập Pod**, theo cấu hình cluster lab. Nhớ rằng NetworkPolicy được thực thi bất đồng bộ, nên đợi hội tụ và thử kết nối mới nếu muốn so lại baseline.

Chỉ xóa ba namespace khi **cả ba do bạn tạo riêng và không chứa tài nguyên của người khác**:

```bash
kubectl --context LAB_CONTEXT get namespace np-apps-lab
kubectl --context LAB_CONTEXT get namespace np-clients-lab
kubectl --context LAB_CONTEXT get namespace np-outsiders-lab
kubectl --context LAB_CONTEXT delete namespaces \
  np-apps-lab np-clients-lab np-outsiders-lab --wait=false
kubectl --context LAB_CONTEXT wait \
  --for=delete namespace/np-apps-lab --timeout=120s
kubectl --context LAB_CONTEXT wait \
  --for=delete namespace/np-clients-lab --timeout=120s
kubectl --context LAB_CONTEXT wait \
  --for=delete namespace/np-outsiders-lab --timeout=120s
```

Nếu namespace được dùng chung, **không xóa Namespace**; chỉ xóa chính xác Pod `api`, `frontend-local`, ConfigMap/Service `api-page`/`api`, hai Pod của `np-clients-lab`, Pod `frontend-outsider` và policy do lab tạo sau khi kiểm tra owner. Không gỡ namespace labels/NetworkPolicy của nhóm khác. Lab không sửa Node, CNI, firewall hay Service cluster-wide.

## 9. Chẩn đoán khi NetworkPolicy không cho kết quả mong đợi

### 9.1. Kết nối bị chặn dù đã viết rule allow

| Triệu chứng | Giả thuyết cần kiểm tra | Bằng chứng/biện pháp |
| --- | --- | --- |
| Namespace tưởng đã approved nhưng bị chặn | Label Namespace sai key/value hoặc bị đổi | `get namespaces --show-labels`; đối chiếu `namespaceSelector` |
| Pod mang nhãn frontend nhưng bị chặn | Pod khác namespace của policy, peer chỉ có `podSelector` | Kiểm tra cùng peer có `namespaceSelector` hay không |
| Client được ingress allow nhưng vẫn timeout | Nguồn bị **egress-isolated**, DNS bị chặn hoặc Service lỗi | Đọc policy tại namespace nguồn, thử DNS và Pod IP |
| HTTP qua DNS lỗi, Pod IP hoạt động | DNS egress/search domain/resolver | `resolv.conf`, `nslookup` và DNS policy |
| Pod đích không Ready | Service/EndpointSlice không có backend phục vụ | `get endpointslices`, readiness và logs backend |
| Rule cho TCP/8080 nhưng server chỉ listen 9090 | Sai port hoặc bind address | Pod listener, `Service.port/targetPort` |
| NetworkPolicy `get` tồn tại nhưng mọi client vẫn vào được | CNI không enforce hoặc policy chưa chọn đúng Pod/chiều | Xác minh CNI enforcement, `spec.podSelector`/`policyTypes` |
| Rule AND dường như cho phép quá nhiều | Có **policy khác** chọn Pod và allow traffic; hoặc indentation thành OR | Liệt kê mọi NetworkPolicy chọn Pod |
| Chỉ một node/nhóm Pod có kết quả khác | CNI rollout/dataplane, hostNetwork, node networking | Xem node placement và implementation logs theo quyền |
| Sau khi đổi policy, kết nối cũ vẫn sống | Conntrack/connection reuse hoặc dataplane chưa hội tụ | Thử TCP connection mới và đợi đồng bộ |

### 9.2. Các lệnh đọc đầu tiên

Thay `LAB_CONTEXT`, namespace và tên Pod cho môi trường được phép điều tra:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get namespaces --show-labels
kubectl --context LAB_CONTEXT -n np-apps-lab get pods --show-labels -o wide
kubectl --context LAB_CONTEXT -n np-clients-lab get pods --show-labels -o wide
kubectl --context LAB_CONTEXT -n np-outsiders-lab get pods --show-labels -o wide
kubectl --context LAB_CONTEXT -n np-apps-lab get networkpolicies -o yaml
kubectl --context LAB_CONTEXT -n np-clients-lab get networkpolicies -o yaml
kubectl --context LAB_CONTEXT -n np-apps-lab describe pod api
kubectl --context LAB_CONTEXT -n np-apps-lab get service api -o yaml
kubectl --context LAB_CONTEXT -n np-apps-lab get endpointslices \
  -l kubernetes.io/service-name=api -o yaml
```

Không coi `kubectl describe networkpolicy` là một traffic firewall trace đầy đủ: Kubernetes API cho biết chính sách **được khai báo**, còn traffic có được enforce đúng phải xác minh qua CNI/dataplane và test thực tế.

### 9.3. Phân biệt NetworkPolicy với lỗi DNS hoặc Service

Từ Pod nguồn trong lab:

```bash
kubectl --context LAB_CONTEXT -n np-clients-lab \
  exec pod/frontend-approved -c client -- cat /etc/resolv.conf
kubectl --context LAB_CONTEXT -n np-clients-lab \
  exec pod/frontend-approved -c client -- nslookup api.np-apps-lab.svc
kubectl --context LAB_CONTEXT -n np-clients-lab \
  exec pod/frontend-approved -c client -- \
  wget -T 3 -O - http://api.np-apps-lab.svc:8080/
```

Nếu DNS phân giải được nhưng HTTP timeout, kiểm tra ingress/egress allow, Service backend và Pod listener. Nếu DNS timeout trước cả HTTP, điều tra resolver/DNS egress/NetworkPolicy ở client namespace. Nếu HTTP `404`, có một HTTP server trả lời; đó thường là vấn đề ứng dụng/path, **không phải bằng chứng NetworkPolicy đang chặn**.

### 9.4. Kiểm tra quyền mà không tự nới rộng

```bash
kubectl --context LAB_CONTEXT auth can-i get networkpolicies -n np-apps-lab
kubectl --context LAB_CONTEXT auth can-i create networkpolicies -n np-apps-lab
kubectl --context LAB_CONTEXT auth can-i update namespaces
kubectl --context LAB_CONTEXT auth can-i create pods -n np-clients-lab
```

NetworkPolicy dùng nhãn Namespace và Pod, nên người được quyền **gắn nhãn Namespace hoặc tạo Pod có label tin cậy** có thể ảnh hưởng phạm vi match. Các lệnh `auth can-i` chỉ kiểm tra quyền của danh tính hiện tại; chúng không cấp quyền mới. Không cấp `cluster-admin`, không mở `namespaceSelector: {}` hoặc xóa default-deny để khắc phục thiếu quyền debug.

## 10. Review chính sách và kiểm soát thay đổi trong production

### 10.1. Checklist logic trước khi merge

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| Policy đang ở namespace nào? | `metadata.namespace` đúng, không nhầm namespace của client với server |
| `spec.podSelector` đang bảo vệ ai? | Các Pod đích có nhãn đúng và thực sự thuộc namespace đó |
| `namespaceSelector` chọn Namespace nào? | Metadata labels thực tế và ai có quyền sửa |
| `podSelector` ở peer chọn Pod nào? | Pod labels thực tế, namespace mặc định hay namespaceSelector đi kèm |
| Một peer dùng AND hay nhiều peers dùng OR? | Mỗi dấu `-` trong `from[]`/`to[]` và indentation YAML |
| Các rule có mở thêm đường OR không? | Liệt kê **tất cả** `ingress[]`/`egress[]` và NetworkPolicy khác |
| `policyTypes` đúng hướng chưa? | Ingress, Egress hay cả hai |
| Port/protocol đúng chưa? | TCP/UDP/SCTP, port listener thực và Service targetPort |
| DNS có được phép khi cô lập egress không? | Resolver từ `resolv.conf`, NodeLocal DNSCache/CNI, TCP và UDP 53 |
| Có policy controller/CNI thực thi không? | Khả năng NetworkPolicy enforcement được xác minh |
| Có rủi ro host-network hoặc node-specific không? | Không dựa riêng NetworkPolicy cho host/localhost |
| Có phép thử nguồn bị cấm không? | Tối thiểu một positive và nhiều negative tests |
| Có cách rollback và giám sát không? | Manifest/Helm/GitOps nguồn, số lỗi/latency/connection và owner |

### 10.2. Quy trình đề xuất

1. **Xác định tài sản:** backend nào cần bảo vệ, cổng nào và client nào có nghiệp vụ hợp lệ.
2. **Mô hình hóa tập nguồn/đích:** lập bảng namespace labels + Pod labels; không bắt đầu bằng YAML khi chưa biết ma trận cho phép.
3. **Chọn selector hẹp:** ưu tiên một peer AND khi yêu cầu là “Pod có vai trò X thuộc namespace nhóm Y”.
4. **Ghi rõ policyTypes và port/protocol:** tránh ngầm định; để ý DNS egress và traffic từ hệ thống hạ tầng.
5. **Rà soát mọi NetworkPolicy cùng chọn Pod:** vì allow rules cộng gộp, một policy cũ có thể mở rộng phạm vi.
6. **Kiểm chứng trên môi trường lab/staging có CNI tương đồng:** test nguồn đúng, nguồn sai label, nguồn sai namespace và kết nối thông qua Service.
7. **Review quyền nhãn:** ai có thể đổi Namespace labels/Pod template, policy admission và quyền RBAC liên quan.
8. **Triển khai từ nguồn trạng thái mong muốn:** GitOps/Helm/manifests có review, không chỉ patch live cluster.
9. **Theo dõi sau áp dụng:** connection errors, DNS failures, Pod readiness, metrics của CNI nếu có và lịch thay đổi.
10. **Rollback có kiểm soát:** khôi phục phiên bản đã xác minh; không xóa hết default-deny hoặc nới selector thành `{}` để “mở tạm” trên production.

### 10.3. Anti-pattern cần tránh

- Gộp `namespaceSelector` và `podSelector` bằng **hai dấu `-`** rồi tưởng đó là AND.
- Dùng `podSelector` đơn lẻ để chọn nguồn ở namespace khác với NetworkPolicy.
- Dùng `namespaceSelector: {}` để “chữa lỗi” rồi vô tình cho phép mọi namespace.
- Coi nhãn Namespace là được xác thực nếu tenant tự sửa được.
- Dùng `ipBlock` với dải Pod IP động hoặc Service IP và coi hành vi NAT là cố định trên mọi CNI.
- Thêm default-deny Egress mà quên DNS, time sync, telemetry và các dependency cần thiết.
- Kết luận NetworkPolicy an toàn chỉ vì API server đã nhận manifest, chưa xác minh CNI enforcement.
- Tạo một default-deny mới rồi nghĩ nó sẽ ghi đè mọi allow rule từ policy cũ.
- Dùng NetworkPolicy để thay thế authorization/TLS ở tầng ứng dụng.
- Mở rộng quyền bằng cách chỉnh Pod/Namespace labels và CNI/Node trên production chỉ để làm một bài lab.

## 11. Tình huống nâng cao để tự suy luận

### A. API cần chấp nhận hai nhóm nguồn riêng

API `payments` cho phép (1) Pod frontend ở namespace `approved` và (2) Pod monitoring ở namespace `observability`. Đây là **OR giữa hai nhóm**, nhưng mỗi nhóm lại cần **AND giữa Namespace và Pod labels**:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access-group: approved
        podSelector:
          matchLabels:
            role: frontend
      - namespaceSelector:
          matchLabels:
            access-group: observability
        podSelector:
          matchLabels:
            role: metrics-scraper
    ports:
      - protocol: TCP
        port: 8080
```

Đọc thành:

\[
(\text{approved namespace}\land\text{frontend Pod})
\lor
(\text{observability namespace}\land\text{metrics-scraper Pod}).
\]

Nếu metrics dùng port `9090` và frontend dùng `8080`, nên tách thành **hai ingress rule**, mỗi rule ghép đúng nguồn và port. Nếu để cả hai port chung một rule, **cả hai nhóm nguồn** có thể được xét cho cả hai port, rộng hơn nhu cầu.

### B. Cho phép mọi Pod từ namespace thuộc cùng môi trường

Chỉ dùng `namespaceSelector` là hợp lý **nếu chính sách thật sự muốn tin tất cả Pod trong các namespace đã chọn**:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        environment: staging
```

Điều này không đồng nghĩa frontend-only. Khi namespace staging chứa batch, job và Pod debug, chúng cũng có thể kết nối tới backend. Đặt `podSelector` thêm vào **cùng peer** nếu cần giới hạn loại workload.

### C. Chỉ cho Pod cùng namespace truy cập

```yaml
from:
  - podSelector: {}
```

Quy tắc này cho phép các Pod **trong namespace của NetworkPolicy**, không phải mọi Pod toàn cluster. Nó có thể hữu ích cho một ứng dụng nội bộ namespace nhưng không thay thế chính sách giới hạn ai được triển khai Pod vào namespace ấy.

### D. Cho phép đúng một port với namespaceSelector và podSelector

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            access-group: approved
        podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8443
```

Port `8443` trong rule là **destination port cho traffic ingress**. Nếu Service frontend cổng `443` nhưng backend listen `8443`, cần đối chiếu đường Service/NetworkPolicy theo implementation; không nên suy từ số cổng client nhìn thấy rằng NetworkPolicy đích cũng phải dùng 443.

### E. Tại sao không thể tạo “deny chỉ namespace outsider” bằng một policy mới?

Kubernetes NetworkPolicy chuẩn **chỉ có allow**, còn isolation được xác định khi một policy chọn Pod theo hướng. Để ngăn outsider, bạn phải bảo đảm **không tồn tại rule allow nào** cho outsider trong **tất cả** các policy chọn Pod đích. Thêm một NetworkPolicy `ingress: []` sẽ không ghi đè rule rộng `namespaceSelector: {}` của policy khác.

### F. Chính sách chỉ đúng khi nhãn là đáng tin

Nếu các namespace sản xuất đều dùng nhãn `access-group=approved` do controller quản trị, selector có thể ổn định. Nếu mọi nhóm tự sửa Namespace labels, người không có quyền sửa NetworkPolicy vẫn có thể đổi nhãn để lọt vào tập được phép. Quyền bảo vệ labels là một phần của **security boundary về quản trị**, không phải chi tiết trang trí.

## 12. Câu hỏi tự kiểm tra và tổng kết

1. **`spec.podSelector` của NetworkPolicy chọn Pod ở đâu?** Chỉ các Pod thuộc namespace của NetworkPolicy, theo label selector.
2. **`ingress.from[].podSelector` không đi kèm namespaceSelector chọn Pod nguồn ở đâu?** Trong namespace của NetworkPolicy.
3. **`namespaceSelector` khớp nhãn nào?** `metadata.labels` của Namespace, không phải label của Pod.
4. **Hai selector nằm trong cùng một peer nghĩa là gì?** AND: namespace phải khớp và Pod trong namespace đó cũng phải khớp.
5. **Hai phần tử `from`, một chỉ có namespaceSelector và một chỉ có podSelector, nghĩa là gì?** OR giữa tất cả Pod của namespace được chọn và các Pod khớp label trong namespace của policy.
6. **Để cho phép frontend ở mọi namespace, dùng cách nào?** Một peer có `namespaceSelector: {}` và `podSelector.matchLabels.role: frontend`.
7. **`podSelector: {}` ở cấp `spec` có cho phép traffic không?** Không tự cho phép; nó chỉ chọn **tất cả Pod trong namespace** để policy áp dụng. Rule ingress/egress mới quyết định tập allow.
8. **`ingress: []` và `ingress: - {}` khác nhau thế nào?** Danh sách rỗng không có rule allow; rule rỗng cho phép ingress không giới hạn từ/port trong phạm vi rule.
9. **Hai NetworkPolicy cùng chọn Pod, một cho phép nguồn A và một cho phép nguồn B: nguồn B có bị policy A cấm không?** Không. Các allow rules cộng gộp.
10. **Policy ingress chỉ cho TCP/8080 có tự chặn egress không?** Không, nếu chỉ có `policyTypes: [Ingress]` và không có policy egress khác cô lập Pod.
11. **Nguồn bị egress-isolated, đích được ingress allow, kết nối đã chắc thành công?** Chưa. Egress của nguồn cũng phải cho phép; còn DNS, route, Service, listener vẫn có thể lỗi.
12. **Vì sao default-deny Egress thường làm ứng dụng báo “DNS không phân giải”?** Vì lưu lượng tới resolver không được phép nếu chưa có rule DNS egress.
13. **Một namespace khác được tự gắn nhãn `approved` có thể vượt chính sách selector không?** Có thể lọt vào tập cho phép; cần RBAC/admission quản trị nhãn.
14. **NetworkPolicy tiêu chuẩn kiểm tra HTTP path/Host hoặc JWT không?** Không. Đây là điều kiện L3/L4; dùng policy/authorization ở tầng ứng dụng hoặc hệ thống phù hợp.
15. **`ipBlock` có nên dùng thay Pod selector cho các Pod nội bộ luôn đổi IP không?** Không nên mặc định; selector theo Pod/Namespace thường bền hơn và tránh phụ thuộc NAT/IP động.
16. **Vì sao test nguồn hợp lệ thôi là chưa đủ?** Một rule OR viết sai vẫn cho phép nguồn hợp lệ, nhưng đồng thời mở thêm nguồn không hợp lệ; cần negative tests.
17. **Kết quả cho phép tất cả client dù có NetworkPolicy: cần kiểm tra gì?** CNI enforcement, `policyTypes`/`spec.podSelector`, nhãn nguồn/đích và các policy allow khác.
18. **Thêm default-deny ingress có loại bỏ quyền từ policy allow cũ không?** Không. Muốn thu hẹp cần sửa mọi rule cho phép đang chọn Pod.
19. **Trong lab, vì sao `frontend-local` bị chặn ở AND nhưng được phép ở OR?** Ở AND namespace local không mang `segment=approved`; ở OR nhánh `podSelector` đơn lẻ chọn frontend trong namespace chứa policy.
20. **Một resource NetworkPolicy có bảo đảm cluster chặn packet chưa?** Không. Phải có CNI thực thi và kiểm chứng bằng kết nối thực.

### Ghi nhớ

- **`spec.podSelector` chọn Pod được bảo vệ trong namespace của policy**; `podSelector` ở `from/to` mô tả peer nguồn/đích.
- **`namespaceSelector` chọn Namespace theo nhãn**; `podSelector` chọn Pod theo nhãn. Hai selector **cùng một peer** là **AND**.
- **Hai peer khác nhau là OR**. Một dấu gạch ngang YAML có thể biến “frontend của namespace approved” thành “mọi Pod trong approved hoặc frontend trong namespace hiện tại”.
- **`namespaceSelector: {}` nghĩa là mọi namespace; `podSelector: {}` nghĩa là mọi Pod trong phạm vi tương ứng**, không phải mặc định deny.
- **NetworkPolicy chuẩn chỉ khai báo allow và các policy cộng gộp**; phải xét tất cả policy chọn Pod theo Ingress/Egress.
- **Egress default deny có thể chặn DNS**, còn Service/EndpointSlice/Pod readiness và CNI dataplane vẫn là những lớp phải chẩn đoán riêng.
- **Labels không phải danh tính bảo mật tự chứng thực**; cần RBAC/admission và quy trình quản trị Namespace/Pod labels.
- **Đừng sửa CNI hoặc nới `namespaceSelector: {}` trong production để chữa lỗi**. Hãy mô hình hóa tập Pod, test cả nguồn cho phép và nguồn bị cấm, rồi triển khai từ trạng thái mong muốn.

Khi viết NetworkPolicy, câu hỏi quan trọng nhất không phải “đã có `podSelector` và `namespaceSelector` chưa?”, mà là **“hai selector nằm trong cùng một peer hay trong hai peer khác nhau, và mỗi peer đang xét Pod thuộc namespace nào?”**. Trả lời chính xác câu hỏi này giúp thiết kế chính sách mạng có thể đọc được, kiểm chứng được và tránh vô tình mở đường tới workload cần bảo vệ.

# Cho phép DNS và kết nối tới các dịch vụ phụ thuộc

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Thuộc chương **NetworkPolicy**, bài này giải quyết một bài toán quen thuộc khi triển khai nguyên tắc **least privilege**: sau khi chặn egress mặc định, ứng dụng cần được phép **truy vấn DNS** và kết nối tới **những dịch vụ phụ thuộc được phê duyệt**, nhưng không được mở toàn bộ mạng chỉ để sửa lỗi kết nối.

Sau bài học, bạn có thể:

1. Giải thích vì sao một Pod bị **egress isolation** có thể không phân giải được tên Service hoặc không truy cập được backend dù Service/Pod vẫn Ready.
2. Viết quy tắc cho phép DNS qua **UDP và TCP cổng 53**, có giới hạn theo namespace/nhãn DNS Pod khi hạ tầng hỗ trợ.
3. Phân biệt **cho phép DNS resolution** và **cho phép kết nối TCP/UDP tới Service phụ thuộc**.
4. Dùng `namespaceSelector`, `podSelector`, `ipBlock` và `ports` chính xác; tránh lỗi đọc nhầm phép **AND/OR**.
5. Hiểu khi nào cần cấu hình cả **egress của client** lẫn **ingress của backend**.
6. Nhận diện giới hạn của NetworkPolicy chuẩn đối với **FQDN, Service ClusterIP, external API, NodeLocal DNSCache** và các trường hợp cần chính sách của CNI.
7. Thực hành từng bước trong hai namespace riêng: kết nối ban đầu → default deny → chỉ mở DNS → chỉ mở một backend → tùy chọn cô lập ingress backend.
8. Dùng Events, Pod labels, EndpointSlice, DNS tests và connection tests để xử lý sự cố mà không phá chính sách bảo mật.

> **Điều kiện quan trọng:** NetworkPolicy chỉ có tác dụng khi **CNI/network policy engine trên cluster thực thi loại chính sách ấy**. API server có thể lưu NetworkPolicy hợp lệ ngay cả khi CNI không enforce. Lab chỉ thực hiện trên cluster được phép, có NetworkPolicy enforcement đã được xác nhận; **không áp default-deny lên namespace production**.

## 1. Tình huống thực tế: thêm default deny và ứng dụng mất kết nối

Một ứng dụng `frontend` gọi API `catalog` theo tên DNS:

```text
http://catalog.np-demo-deps.svc.cluster.local:8080/
```

Trước khi có policy, truy vấn DNS và kết nối HTTP có thể thành công. Sau khi áp chính sách chặn egress:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
  policyTypes:
    - Egress
  egress: []
```

Pod được selector chọn sẽ bị **egress isolated**: theo mô hình NetworkPolicy chuẩn, **không kết nối egress mới nào được cho phép** trừ khi có một NetworkPolicy khác cũng chọn Pod ấy và cho phép lưu lượng phù hợp.

Những triệu chứng có thể thấy:

- `nslookup catalog.np-demo-deps` timeout vì DNS query bị chặn.
- `wget http://catalog.np-demo-deps:8080` báo không tìm được tên.
- Dù DNS được phục hồi, `wget` vẫn timeout vì HTTP/TCP tới backend chưa được mở.
- Các kết nối khác của ứng dụng như database, object storage, identity provider hoặc metrics exporter cũng ngừng hoạt động nếu không có quy tắc cho phép tương ứng.

Điểm cần nhớ: **mở DNS là điều kiện cần cho ứng dụng gọi qua tên, nhưng không đủ để cho phép đường kết nối tới backend**.

### 1.1. Ba đường lưu lượng khác nhau

```mermaid
flowchart TD
    C["Pod client\nnamespace: np-demo-client"]
    R["DNS resolver\nCoreDNS / NodeLocal DNSCache"]
    SV["Service catalog:8080\nnamespace: np-demo-deps"]
    E["EndpointSlice\nbackend Pod IP:8080"]
    P["Pod catalog\napp=catalog"]
    C -->|"1. UDP/TCP 53\nresolve hostname"| R
    C -->|"2. TCP 8080\ntới Service"| SV
    SV --> E --> P
    R -. "DNS trả tên/IP\nkhông tự mở traffic" .-> C
```

Nếu application cũng gọi API bên ngoài:

```text
Pod client -- DNS 53 --> DNS resolver
Pod client -- TCP 8080 --> catalog Pod trong cluster
Pod client -- TLS 443 --> API ngoài cluster
```

Ba mục tiêu có cơ chế chọn đích và mức tin cậy khác nhau. Quy tắc cho phép một loại **không tự cấp** loại còn lại.

## 2. NetworkPolicy tác động lên Pod nào và ở đâu?

`NetworkPolicy` là resource **namespaced** của API `networking.k8s.io/v1`. Field `spec.podSelector` xác định **những Pod trong namespace của NetworkPolicy** chịu chính sách; `policyTypes` và `ingress`/`egress` xác định các hướng traffic được phép.

Ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: restrict-client-egress
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
  policyTypes:
    - Egress
  egress: []
```

Giải thích:

- `metadata.namespace: np-demo-client`: chính sách tồn tại trong namespace client.
- `podSelector.role: policy-client`: chỉ Pod **trong namespace này** có nhãn `role=policy-client` được chính sách chọn.
- `policyTypes: [Egress]`: cô lập **lưu lượng đi ra** của Pod được chọn.
- `egress: []`: chính sách này không cung cấp quy tắc allow egress nào.

**Không phải toàn namespace sẽ bị chặn** nếu `podSelector` chỉ chọn một tập Pod. Một Pod khác không mang label `role=policy-client` sẽ không bị policy trên chọn, dù vẫn có thể chịu policy khác.

### 2.1. Default deny egress không có nghĩa deny ingress

| Cấu hình | Tác động |
| --- | --- |
| `policyTypes: [Egress]` với `egress: []` | Chặn egress của Pod được chọn, trừ traffic được policy khác cho phép |
| `policyTypes: [Ingress]` với `ingress: []` | Chặn ingress vào Pod được chọn, trừ traffic được policy khác cho phép |
| `policyTypes: [Ingress, Egress]` với cả hai danh sách rỗng | Cô lập cả hai hướng đối với Pod được chọn |
| `podSelector: {}` | Chọn **mọi Pod cùng namespace** của policy |

Nếu có policy chặn egress mà bạn vẫn `kubectl exec` được vào container, **không** suy ra policy không hoạt động. Đường thực hiện `exec` đi qua API server/kubelet và cơ chế runtime; nó không phải một TCP request ứng dụng tùy ý từ Pod tới Service.

### 2.2. Chính sách theo mô hình **allowlist cộng gộp**

NetworkPolicy chuẩn là **additive**. Khi một Pod bị cô lập ở một hướng, traffic được phép nếu **ít nhất một** NetworkPolicy chọn Pod và cho phép flow tương ứng theo hướng ấy.

Ví dụ:

```text
NetworkPolicy A: default-deny egress, không có rule cho phép.
NetworkPolicy B: allow DNS tới CoreDNS UDP/TCP 53.
NetworkPolicy C: allow TCP 8080 tới catalog Pods.

Kết quả egress thực:
  DNS phù hợp     -> được phép nhờ B
  Catalog TCP8080 -> được phép nhờ C
  Đích khác       -> vẫn bị chặn nếu không policy khác cho phép
```

**Thêm policy mới không có cơ chế “deny ưu tiên hơn allow”** trong API NetworkPolicy chuẩn. Một policy `egress: []` không có quyền phủ quyết một policy khác đã cho phép traffic. Nếu traffic bất ngờ được phép, phải rà **mọi** policy đang chọn Pod, không chỉ policy tên `default-deny`.

### 2.3. Traffic giữa hai Pod cần được phép ở cả hai đầu nếu bị cô lập

Đối với một **kết nối mới** từ Pod A tới Pod B:

1. Nếu **A bị egress isolated**, một policy egress chọn A phải cho phép đích B/protocol/port.
2. Nếu **B bị ingress isolated**, một policy ingress chọn B phải cho phép nguồn A/protocol/port.
3. Nếu A không bị egress isolated, không cần rule egress chỉ để mở B; tương tự nếu B không bị ingress isolated.

Nói cách khác, allow phía client **không đủ** nếu backend đồng thời đang có default-deny ingress.

Lưu lượng **phản hồi** cho một kết nối đã được phép thường được policy engine cho qua theo state/connection tracking. Bạn không cần viết một rule mở cổng ephemeral ngược lại cho từng HTTP response. Cách enforcement, traffic qua node/host và một số trường hợp bất thường vẫn phụ thuộc CNI.

## 3. DNS query thật sự được gửi đi đâu?

Một Pod thông thường có `/etc/resolv.conf`, ví dụ:

```text
nameserver 10.96.0.10
search np-demo-client.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

Đây là **output minh họa**, không phải IP DNS áp dụng cho mọi cụm. IP nameserver có thể là:

- ClusterIP của Service DNS (thường trỏ tới **CoreDNS Pods**).
- Địa chỉ **NodeLocal DNSCache** trên node.
- Resolver riêng do `dnsPolicy`/`dnsConfig` của workload thiết lập.

### 3.1. DNS chủ yếu dùng UDP 53 nhưng vẫn cần TCP 53

Nhiều truy vấn DNS dùng **UDP/53**, nhưng DNS client/server có thể sử dụng **TCP/53**, chẳng hạn khi phản hồi lớn hoặc cần retry theo giao thức. Nếu chỉ cho phép UDP 53:

- Truy vấn đơn giản có thể thành công.
- Một số truy vấn lớn/đặc biệt có thể thất bại.
- Lỗi chỉ xuất hiện ở vài hostname hoặc loại record, gây khó chẩn đoán.

Với DNS truyền thống phục vụ Pod, cấu hình egress allow thường cần **cả UDP và TCP port 53** đến **resolver được quản trị và phê duyệt**.

Điều này **không** đồng nghĩa mở cổng 53 tới **mọi IP Internet**. Hãy giới hạn đích theo đúng kiến trúc DNS của cluster.

### 3.2. CoreDNS Pods thường chạy trong namespace `kube-system`

Trên nhiều cluster, DNS Service tên `kube-dns` ở `kube-system` có selector tới các Pod CoreDNS. Một pattern nhãn thường gặp trên Pod DNS là:

```text
k8s-app=kube-dns
```

Nhưng **đừng coi đây là nhãn chuẩn bất biến**. Cluster do nhà cung cấp quản lý có thể dùng nhãn khác, tên Service khác, resolver khác hoặc NodeLocal DNSCache.

Trước khi viết NetworkPolicy, xem **metadata thật**:

```bash
kubectl config current-context
kubectl get service -n kube-system
kubectl get pods -n kube-system -o wide --show-labels
kubectl get namespaces --show-labels
```

Ở Pod client cần bảo vệ:

```bash
kubectl exec -n CLIENT_NAMESPACE CLIENT_POD -- cat /etc/resolv.conf
```

Mục tiêu là xác định **DNS server và endpoint thật**, không chỉ đoán từ tutorial.

### 3.3. Rule cho phép DNS tới Pod CoreDNS thường gặp

Giả sử đã kiểm chứng:

- Pod DNS nhận traffic thuộc namespace `kube-system`.
- Các Pod DNS có nhãn `k8s-app=kube-dns`.
- CNI hỗ trợ thực thi NetworkPolicy đối với traffic Pod → DNS Service → DNS Pod theo kiến trúc hiện tại.

Policy mẫu:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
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

Trong **cùng một phần tử** của `to`, `namespaceSelector` và `podSelector` kết hợp **AND**: chỉ chọn những Pod mang nhãn DNS phù hợp **trong namespace kube-system**. Đây là mô hình giới hạn tốt hơn việc mở egress UDP/TCP 53 tới mọi đích.

Label namespace `kubernetes.io/metadata.name` được Kubernetes tự gắn trên các namespace trong phiên bản hiện đại. Trước khi dùng trên cluster cụ thể, **xác minh nó thực sự tồn tại** bằng `kubectl get ns kube-system --show-labels`.

**Cảnh báo triển khai:** manifest này là pattern dùng được trên **nhiều** cụm CoreDNS nhưng **không phổ quát**. Nếu resolver thực là NodeLocal DNSCache trên địa chỉ node/link-local hoặc CoreDNS hoạt động qua `hostNetwork`, Pod/namespace selectors có thể **không match** đường DNS thật, tùy CNI. Khi đó cần cách allow tương ứng tài liệu chính thức của **CNI/platform**; không mở `0.0.0.0/0` để thử một cách mù quáng.

### 3.4. Vì sao không chỉ mở ClusterIP DNS `10.96.0.10/32`?

NetworkPolicy tiêu chuẩn chọn Pod đích bằng selector hoặc IP ranges qua `ipBlock`. Khi client gửi traffic tới **Service ClusterIP**, service proxy/dataplane có thể thực hiện DNAT sang **Pod IP** trước hoặc sau điểm áp policy tùy CNI/implementation.

Do đó:

- Cho phép bằng `ipBlock: cidr: 10.96.0.10/32` có thể **không match** sau khi traffic bị DNAT sang DNS Pod.
- Một số plugin hỗ trợ xử lý Service IP/ClusterIP đặc biệt; plugin khác không cung cấp semantics như vậy.
- DNS Service ClusterIP có thể khác ở mỗi cluster, nên hardcode IP này còn làm manifest kém di chuyển được.
- Nếu resolver NodeLocal dùng địa chỉ link-local/host-network, đường đi policy lại khác.

Với DNS nhận bởi Pod bình thường, **selector trên DNS Pods** là hướng đi rõ ràng hơn trong nhiều hệ thống. Nhưng vẫn phải **test trên dataplane thật**, đặc biệt với kube-proxy replacement và NodeLocal DNSCache.

### 3.5. Trường hợp DNS Pod còn bị chặn ingress

Policy allow egress ở client **không cấp phép ingress** cho DNS Pod nếu DNS Pod cũng đang bị ingress isolated bởi NetworkPolicy khác.

Trong môi trường có chính sách cô lập chặt chẽ tại `kube-system`:

1. Platform team phải xác định nguồn DNS clients được chấp nhận.
2. Phải có rule ingress phù hợp vào resolver nếu NetworkPolicy trên DNS Pod yêu cầu.
3. Cấu hình này phải do **người sở hữu DNS platform** thực hiện, không phải một developer tự gỡ ingress deny ở `kube-system`.

**Không sửa NetworkPolicy hệ thống** trong bài lab.

## 4. Phép AND/OR: nguồn lỗi và lỗ hổng phổ biến

Các phần tử `to`/`from` và field selector có semantics khác nhau; thiếu chú ý xuống dòng YAML có thể mở rộng quyền mạng ngoài dự định.

### 4.1. Cùng phần tử: namespaceSelector **AND** podSelector

```yaml
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: np-demo-deps
        podSelector:
          matchLabels:
            app: catalog
    ports:
      - protocol: TCP
        port: 8080
```

Ý nghĩa: cho phép TCP/8080 tới những Pod có `app=catalog` **trong namespace `np-demo-deps`**.

### 4.2. Hai phần tử khác nhau: phép **OR**

```yaml
# KHÔNG đúng nếu ý định chỉ cho phép app=catalog trong np-demo-deps.
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: np-demo-deps
      - podSelector:
          matchLabels:
            app: catalog
    ports:
      - protocol: TCP
        port: 8080
```

Ở đây:

- Phần tử thứ nhất chọn **mọi Pod trong namespace np-demo-deps**.
- Phần tử thứ hai chọn Pod `app=catalog` **trong cùng namespace với NetworkPolicy**, tức `np-demo-client`.
- Danh sách `to` là **OR** giữa hai phần tử.

Một lỗi căn lề nhỏ đã mở TCP/8080 cho **mọi Pod trong namespace phụ thuộc**, thay vì chỉ catalog. Đây là lý do phải kiểm tra manifest dưới dạng YAML parse tree, không nhìn cảm tính hai nhãn có “ở gần nhau”.

### 4.3. Nhiều cặp matchLabels trong một selector là AND

```yaml
podSelector:
  matchLabels:
    app: catalog
    tier: backend
```

Pod phải mang **cả** `app=catalog` **và** `tier=backend`. Nếu Pod template dùng `tier=api`, rule không match và policy có thể chặn traffic dù đúng hostname.

### 4.4. Nhiều NetworkPolicy cộng hợp, không ghi đè

Ví dụ policy A cho phép TCP 8080 tới `app=catalog`, policy B cho phép TCP 5432 tới `app=database`. Nếu cả hai chọn cùng client Pod, client được phép cả hai đường đi; policy B **không thay thế** policy A.

Vì vậy khi debug một connection **được phép ngoài ý muốn**, dùng:

```bash
kubectl get networkpolicies -n CLIENT_NAMESPACE
kubectl describe networkpolicy POLICY_NAME -n CLIENT_NAMESPACE
kubectl get networkpolicies -n CLIENT_NAMESPACE -o yaml
```

Sau đó đối chiếu selector của **toàn bộ policies đang chọn Pod**. Không coi resource có tên `default-deny-egress` là một quy tắc deny tuyệt đối có quyền ưu tiên hơn tất cả.

## 5. Cho phép một Service phụ thuộc nội bộ

Giả sử:

- Client Pod: namespace `np-demo-client`, label `role=policy-client`.
- Backend Service: `catalog` trong namespace `np-demo-deps`, port TCP 8080.
- Backend Pod: label `app=catalog`, thực sự lắng nghe TCP 8080.

Policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-catalog-egress
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: np-demo-deps
          podSelector:
            matchLabels:
              app: catalog
      ports:
        - protocol: TCP
          port: 8080
```

Khi policy engine xử lý traffic tới các Pod backend theo cách NetworkPolicy chuẩn mong đợi, rule này cho phép client gửi TCP/8080 tới **Pod đích phù hợp**.

### 5.1. Vì sao selector chọn **Pod**, không chọn Service?

NetworkPolicy `podSelector` kiểm tra **labels trên Pod**; nó không tra `Service.metadata.labels` hoặc `Service.spec.selector` để quyết định match theo tên Service.

Giả sử:

```yaml
# Service metadata
metadata:
  name: catalog
  labels:
    app: catalog-service
spec:
  selector:
    app: catalog
```

NetworkPolicy `podSelector.app=catalog` chọn Pod backend mang nhãn `app=catalog`, không phải object Service mang `app=catalog-service`.

**Không có field `serviceName` trong NetworkPolicy chuẩn** để viết:

```yaml
# SAI: đây không phải schema NetworkPolicy chuẩn.
egress:
  - to:
      - serviceName: catalog
```

Đối với các giải pháp hỗ trợ Service-aware policies, đó là **extension của CNI/vendor**, không được mặc định tồn tại trên mọi cluster.

### 5.2. Service ClusterIP có thể ẩn địa chỉ Pod nhưng không đổi ý nghĩa selector

Client kết nối:

```text
catalog.np-demo-deps.svc.cluster.local:8080
             |
             v
ClusterIP Service:8080
             |
             v
EndpointSlice → Pod IP:8080
```

NetworkPolicy thường được áp ở điểm phù hợp trong dataplane để kiểm tra Pod đích. Tuy nhiên **thời điểm DNAT/SNAT và nơi enforcement xảy ra có thể khác theo CNI**, nên một policy Pod selector cần được **kiểm thử qua đúng Service/đường mạng thực**.

Nếu gọi trực tiếp `PodIP:8080` hoạt động mà gọi `Service:8080` không hoạt động:

- Kiểm tra EndpointSlice và Pod readiness.
- Kiểm tra Service port, `targetPort`, protocol và topology/traffic policy.
- Kiểm tra kube-proxy/eBPF service routing, NetworkPolicy dataplane và CNI behavior.
- Không vội mở `ipBlock` toàn cluster CIDR hoặc disable policy.

### 5.3. Pod backend cũng phải cho phép ingress khi bị cô lập

Trong `np-demo-deps`, có thể có:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-catalog-ingress
  namespace: np-demo-deps
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress: []
```

Nếu policy này chọn backend, client có đủ DNS + egress rules **vẫn không vào được** catalog Pod cho đến khi phía backend mở ingress phù hợp.

Policy cho phép:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-client-to-catalog
  namespace: np-demo-deps
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: np-demo-client
          podSelector:
            matchLabels:
              role: policy-client
      ports:
        - protocol: TCP
          port: 8080
```

Trong một `from` item, cả namespace lẫn label Pod nguồn đều phải khớp. Đây là phép **AND**, giới hạn quyền truy cập chặt hơn việc mở toàn bộ namespace client.

### 5.4. Phản hồi TCP/HTTP có cần “mở cổng ephemeral” không?

Không cần rule đảo chiều kiểu:

```text
backend egress: cho phép mọi port 32768-65535 tới client
```

chỉ để nhận phản hồi của một TCP connection được phép. NetworkPolicy được thiết kế để cho phép return traffic của kết nối hợp lệ; engine thường có stateful connection tracking. Đừng mở dải port lớn do nhầm response traffic với **một kết nối mới do backend tự khởi tạo**.

Nếu backend chủ động gọi lại client qua một TCP connection mới, đó là **luồng khác** và phải được đánh giá theo ingress/egress thực tế của cả hai Pod.

## 6. Cho phép nhiều dịch vụ phụ thuộc mà vẫn giữ least privilege

Một dịch vụ backend thường cần:

- **DNS** để phân giải Service/hostname.
- **Database** trong namespace `data` qua TCP 5432.
- **Identity service** trong namespace `security` qua HTTPS/TCP 443.
- **Message broker** trong namespace `messaging` qua TCP 5672 hoặc cổng đã triển khai.
- **Object storage/API ngoài cluster** theo hostname/IP thực, thường qua HTTPS/TCP 443.

Không phải mọi ứng dụng đều cần tất cả; hãy **lập inventory dependency thật** trước khi thêm allow rules.

### 6.1. Sơ đồ các luồng mong muốn

```mermaid
flowchart TB
    App["Pod application\nnamespace app"]
    DNS["DNS resolver\nUDP/TCP 53"]
    DB["Pod database\nnamespace data, TCP 5432"]
    Auth["Pod identity\nnamespace security, TCP 443"]
    Broker["Pod broker\nnamespace messaging, TCP 5672"]
    External["External API\nTLS 443, ngoài cluster"]
    App --> DNS
    App --> DB
    App --> Auth
    App --> Broker
    App -. "cần chính sách egress ngoài cluster riêng" .-> External
```

### 6.2. Tách rule theo mục đích

Ví dụ **chỉ minh họa các egress entries**, không phải toàn bộ NetworkPolicy:

```yaml
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: data
        podSelector:
          matchLabels:
            app: postgres
    ports:
      - protocol: TCP
        port: 5432
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: security
        podSelector:
          matchLabels:
            app: identity
    ports:
      - protocol: TCP
        port: 443
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: messaging
        podSelector:
          matchLabels:
            app: broker
    ports:
      - protocol: TCP
        port: 5672
```

Trước khi áp dụng, phải xác nhận **namespace, Pod labels, application ports và protocol** đều đúng. Đây không phải các nhãn mặc định mà Kubernetes tự tạo cho mọi database/identity/broker.

Đừng gộp:

```yaml
# Quá rộng nếu chỉ cần vài backend.
egress:
  - to:
      - namespaceSelector: {}
    ports:
      - protocol: TCP
        port: 443
```

Một `namespaceSelector: {}` không có điều kiện sẽ chọn **mọi namespace** theo ngữ nghĩa selector rỗng; khi không giới hạn Pod, rule mở TCP 443 tới nhiều Pod hơn dự định.

### 6.3. Một Service có nhiều container/backend ports

Kiểm tra:

```bash
kubectl get service SERVICE_NAME -n TARGET_NAMESPACE -o yaml
kubectl get endpointslices -n TARGET_NAMESPACE \
  -l kubernetes.io/service-name=SERVICE_NAME -o yaml
kubectl get pods -n TARGET_NAMESPACE --show-labels -o wide
```

Nếu Service expose `port: 443` nhưng `targetPort: 8443` và controller/proxy DNAT sang Pod port 8443, port mà NetworkPolicy quan sát thường tương ứng **đích backend** sau dịch địa chỉ, nhưng cách áp cụ thể cần dựa vào CNI. Đừng chỉ nhìn Service port rồi mặc định policy cho phép đúng backend port trong mọi dataplane.

### 6.4. Không mở toàn bộ namespace phụ thuộc trừ khi thật sự cần

Rule chỉ có namespaceSelector:

```yaml
to:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: data
```

chọn **mọi Pod** ở namespace `data`. Nếu nhiều ứng dụng cùng namespace dùng cổng 5432/443, rule có thể cho client kết nối cả những Pod không phải database dự định.

Khi có thể, **kết hợp thêm Pod label ổn định**. Nếu platform thay đổi labels trong rollout, cập nhật policy và workload theo kế hoạch để tránh mất kết nối.

## 7. Dịch vụ bên ngoài cluster: FQDN không phải NetworkPolicy chuẩn

Một ứng dụng có thể cần gọi:

```text
https://api.partner.example/
```

NetworkPolicy `networking.k8s.io/v1` **không có selector FQDN/URL/HTTP Host**:

```yaml
# SAI: field dnsName không phải một NetworkPolicyPeer chuẩn.
egress:
  - to:
      - dnsName: api.partner.example
    ports:
      - protocol: TCP
        port: 443
```

Các lựa chọn tùy mô hình hạ tầng:

1. **`ipBlock`** tới một CIDR/IP đích **ổn định**, được xác nhận và cập nhật khi hạ tầng thay đổi.
2. **Egress proxy/gateway** tập trung để kiểm soát host/TLS/identity, logging, DLP hoặc policy tầng ứng dụng.
3. **FQDN-based policies** của CNI/egress platform nếu hỗ trợ; đây là **extension không portable**, phải kiểm tra DNS TTL, caching, policy refresh và security implications.
4. Kết nối qua **private endpoint/network** đã quản trị, cùng các controls như firewall/Security Group.

### 7.1. `ipBlock` chỉ làm việc với IP ranges

Đoạn minh họa:

```yaml
# CHỈ MINH HỌA: TEST-NET-3 203.0.113.0/24 không phải endpoint thật.
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
    ports:
      - protocol: TCP
        port: 443
```

Đây là ví dụ cú pháp, **không áp để kết nối production**. Với backend ngoài cluster thật:

- Chỉ dùng CIDR do nhà vận hành đích cam kết/kiểm soát phù hợp.
- Đánh giá NAT, proxy, load balancer và chuyển đổi IP.
- Nếu đối tác dùng nhiều IP/CDN động, static IP allowlist có thể sai sau thay đổi.
- Không mở `0.0.0.0/0:443` chỉ vì “ứng dụng cần HTTPS”, trừ khi chính sách tổ chức cho phép và có lớp kiểm soát bổ sung.

### 7.2. `ipBlock.except` và tránh mở dải rộng

```yaml
to:
  - ipBlock:
      cidr: 203.0.113.0/24
      except:
        - 203.0.113.128/25
```

Đoạn này minh họa `except` loại trừ một phần của CIDR, nhưng vẫn phải đánh giá phạm vi IP còn lại. `except` không cho phép viết tên DNS, không phải một công cụ lọc HTTP path hoặc TLS certificate.

Đối với **Pod IP và Service ClusterIP**, cách xử lý `ipBlock` trước/sau network address translation có thể phụ thuộc triển khai; không dùng một CIDR để “chọn mọi Pod” khi có thể dùng namespace/pod selectors.

### 7.3. DNS trả đúng IP chưa đồng nghĩa được cấp quyền egress

Một request tới external API thường có hai flow:

```text
1. Pod -> resolver:53         để lấy A/AAAA record
2. Pod -> external-IP:443     để mở TLS connection
```

Allow DNS chỉ cho phép flow 1. Flow 2 vẫn cần policy tương ứng. Ngược lại, allow external IP 443 nhưng chặn DNS có thể khiến ứng dụng không tìm được IP qua hostname, dù một IP cũ đã cache còn kết nối được.

Với dịch vụ dùng **dual-stack IPv4/IPv6**, cần đánh giá cả hai họ địa chỉ và CNI policy support; một allowlist IPv4 không tự cấp IPv6.

## 8. NodeLocal DNSCache, hostNetwork và các ngoại lệ cần hiểu

### 8.1. NodeLocal DNSCache là kiến trúc khác CoreDNS Service thuần

Một số cluster triển khai **NodeLocal DNSCache** để giảm độ trễ/cache DNS tại node. Pod có thể gửi DNS tới IP cục bộ như một địa chỉ link-local/host-network. Khi đó:

- Đích traffic ban đầu **không nhất thiết là Pod CoreDNS** mà selector `k8s-app=kube-dns` có thể chọn.
- Tùy cấu hình CNI, policy traffic Pod → node/local DNS có thể được xử lý khác với Pod → Pod.
- Rule `namespaceSelector=kube-system + podSelector=k8s-app=kube-dns` có thể không đủ.
- Cần xác minh đường đi từ `/etc/resolv.conf` đến resolver thực bằng công cụ và tài liệu **đúng platform**.

Đừng suy ra “NetworkPolicy không enforce” chỉ vì DNS vẫn hoạt động sau default deny; có thể CNI cho phép một số host/node traffic khác với Pod network traffic.

### 8.2. Host traffic và `hostNetwork` không hoàn toàn giống Pod-to-Pod

NetworkPolicy chuẩn chủ yếu mô tả traffic ở phạm vi Pod. Việc kiểm soát:

- Lưu lượng giữa Pod và **node IP**.
- Container chạy `hostNetwork: true`.
- Localhost/loopback và node-local services.
- Dịch vụ mạng của control plane.

có thể không được xử lý giống nhau giữa các CNIs. Không quảng cáo default-deny egress như **tường lửa host hoàn chỉnh**. Nếu threat model cần cấm truy cập metadata endpoint hoặc node services, cần kiểm tra cloud/network firewall, CNI host policies và platform controls riêng.

### 8.3. DNS-over-HTTPS / DNS-over-TLS

Một ứng dụng có thể không dùng UDP/TCP 53 truyền thống mà dùng DoH (HTTPS/TCP 443) hoặc DoT (TCP 853). Khi đó:

- Rule allow CoreDNS UDP/TCP53 không nhất thiết cho phép resolver của ứng dụng.
- Bật egress TCP443 tới bất kỳ đâu để “cho phép DoH” có thể **vượt** DNS inspection/policy của platform.
- Kiểm soát DNS egress phải tính đến ứng dụng runtime và chính sách bảo mật DNS.

Đối với workload cần DNS theo hạ tầng cluster, nên cấu hình resolver đã phê duyệt; không tự đổi sang public DoH endpoint nhằm tránh chính sách default deny.

## 9. Lab: default deny → DNS → catalog Service → ingress backend

Lab này chỉ dùng **giá trị giả, namespace riêng, HTTP nội bộ**. Mục tiêu không phải kiểm thử cách CNI vendor implement mọi trường hợp, mà là quan sát nguyên tắc cấp phép từng flow.

### 9.1. Điều kiện trước khi chạy

Yêu cầu:

- Cluster lab có **CNI hỗ trợ và thực thi NetworkPolicy**; team platform xác nhận. Nếu không, chính sách có thể lưu thành công nhưng traffic vẫn đi qua.
- Có quyền tạo/xóa namespace, Deployment, Service, Pod và NetworkPolicy **trong hai namespace lab**.
- Hai node không bắt buộc; cần đủ tài nguyên chạy một Pod BusyBox client và một Pod BusyBox HTTP server.
- Cluster DNS hoạt động; Pod image `busybox:1.36` có thể pull từ registry được phê duyệt.
- `kubectl exec` vào Pod lab được cho phép; không cần ServiceAccount token, privileged hay hostPath.

Kiểm tra context:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl api-resources --api-group=networking.k8s.io
```

**Có API resource NetworkPolicy không chứng minh policy engine enforce!** Cần hỏi platform/CNI policy documentation hoặc kiểm thử thực với traffic trước/sau trong môi trường được phép.

Kiểm tra tên namespace:

```bash
kubectl get namespace np-demo-client
kubectl get namespace np-demo-deps
```

Chỉ nếu hai namespace chưa thuộc ai khác và bạn có quyền:

```bash
kubectl create namespace np-demo-client
kubectl create namespace np-demo-deps
```

Nếu tên tồn tại, **không tái sử dụng** hoặc xóa. Chọn hai namespace lab riêng khác rồi thay tên **đồng bộ** trong toàn bộ manifest/lệnh sau đây, gồm các giá trị `namespaceSelector`.

### 9.2. Kiểm tra DNS thật trước khi áp chính sách

```bash
kubectl get namespace kube-system --show-labels
kubectl get pods -n kube-system -o wide --show-labels
kubectl get services -n kube-system
```

Đối với lab mẫu phía sau, **chỉ tiếp tục với file allow DNS như viết sẵn khi** resolver được truy cập qua Pod CoreDNS ở kube-system, Pod ấy mang label `k8s-app=kube-dns` và CNI hỗ trợ NetworkPolicy với đường Pod → DNS Service → Pod.

Nếu dùng NodeLocal DNSCache, nhãn khác hoặc không được phép xem hệ thống DNS, hãy dừng ở bước đọc mô hình và nhờ người quản trị cung cấp cách allow DNS **tương thích platform**. Không có một rule Kubernetes NetworkPolicy chuẩn duy nhất giải quyết mọi cách triển khai host/network DNS.

### 9.3. Tạo server và client Pod

Tạo file `np-apps.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: np-demo-deps
  labels:
    app: catalog
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
        tier: backend
    spec:
      automountServiceAccountToken: false
      containers:
        - name: server
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www
              printf 'catalog=reachable\n' > /www/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "20m"
              memory: "24Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: np-demo-deps
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: policy-client
  namespace: np-demo-client
  labels:
    role: policy-client
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

Điểm thiết kế:

- Service `catalog` và Pod backend thuộc namespace `np-demo-deps`.
- Client thuộc namespace `np-demo-client`, vì vậy phải gọi `catalog.np-demo-deps` hoặc FQDN có namespace.
- Backend Pod mang `app=catalog`, khớp Service selector và egress/ingress policy sẽ viết.
- Client có `role=policy-client` để policy **chỉ** áp vào Pod này.
- HTTP port thực tế trên backend là **8080**, không có TLS/credential thật.

Kiểm tra/áp dụng:

```bash
kubectl apply --dry-run=server -f np-apps.yaml
kubectl apply -f np-apps.yaml

kubectl rollout status deployment/catalog \
  -n np-demo-deps --timeout=180s
kubectl wait --for=condition=Ready pod/policy-client \
  -n np-demo-client --timeout=120s

kubectl get pods,services -n np-demo-deps -o wide
kubectl get pods -n np-demo-client -o wide
```

Nếu Pod/Service chưa Ready, **sửa giai đoạn này trước khi thêm NetworkPolicy**. Lỗi image pull, scheduler, CNI hoặc DNS từ đầu sẽ làm lab về policy khó diễn giải.

### 9.4. Baseline: khi chưa có policy, DNS và HTTP hoạt động

```bash
kubectl exec -n np-demo-client policy-client -- \
  cat /etc/resolv.conf

kubectl exec -n np-demo-client policy-client -- \
  nslookup catalog.np-demo-deps.svc.cluster.local

kubectl exec -n np-demo-client policy-client -- \
  wget -T 5 -qO- http://catalog.np-demo-deps:8080/
```

Kết quả HTTP kỳ vọng:

```text
catalog=reachable
```

Nếu không thành công, cần xác nhận cluster domain thực (`cluster.local` chỉ là ví dụ), DNS, NetworkPolicy tồn tại từ trước, CNI và backend. **Không giả định namespace lab mặc nhiên hoàn toàn không có policy**, bởi platform có thể áp dụng policies/admission ở mức nền tảng.

### 9.5. Bước 1: default-deny egress client

Tạo file `np-deny-client-egress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
  policyTypes:
    - Egress
  egress: []
```

Áp policy:

```bash
kubectl apply --dry-run=server -f np-deny-client-egress.yaml
kubectl apply -f np-deny-client-egress.yaml
kubectl describe networkpolicy default-deny-egress -n np-demo-client
```

Sau khi policy engine cập nhật, thử **kết nối mới**:

```bash
kubectl exec -n np-demo-client policy-client -- \
  nslookup catalog.np-demo-deps.svc.cluster.local

kubectl exec -n np-demo-client policy-client -- \
  wget -T 5 -qO- http://catalog.np-demo-deps:8080/
```

Kỳ vọng ở CNI có enforcement đúng: DNS query và HTTP **không còn hoàn tất như baseline**, trừ khi có policy khác cho phép hoặc đường DNS đi qua ngoại lệ host/NodeLocal. Kết quả lỗi cụ thể có thể là timeout, `bad address` hoặc kết nối bị chặn, **không có một mã lỗi Kubernetes cố định**.

Nếu HTTP vẫn thành công:

1. Xác nhận selector thực sự chọn Pod client (`role=policy-client`).
2. Xem có NetworkPolicy khác cho phép egress không.
3. Xác minh CNI có hỗ trợ/enforce egress policy hay không.
4. Xét connection reuse/cache hoặc traffic tới host/node được xử lý đặc biệt.

**Không mở egress toàn bộ chỉ để “chứng minh policy không hoạt động”.**

### 9.6. Bước 2: cho phép riêng DNS

Tạo file `np-allow-dns.yaml`, **chỉ dùng nếu đã xác minh DNS Pod/labels đúng như preflight**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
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

Áp:

```bash
kubectl apply -f np-allow-dns.yaml
kubectl get networkpolicies -n np-demo-client

kubectl exec -n np-demo-client policy-client -- \
  nslookup catalog.np-demo-deps.svc.cluster.local
```

Kỳ vọng DNS được phục hồi khi rule khớp resolver. Sau đó thử HTTP:

```bash
kubectl exec -n np-demo-client policy-client -- \
  wget -T 5 -qO- http://catalog.np-demo-deps:8080/
```

**Kỳ vọng HTTP vẫn thất bại** vì đã mở DNS nhưng **chưa mở egress TCP/8080** tới Pod backend. Đây chính là khác biệt quan trọng nhất của bài học.

Nếu DNS vẫn timeout dù thông tin podSelector có vẻ khớp, đừng tiếp tục bước sau khi chưa xác định **DNS packet thực đi đâu** (CoreDNS Pod, DNS Service, NodeLocal DNSCache, hostNetwork) và điểm thực thi của CNI.

### 9.7. Bước 3: cho phép một Service phụ thuộc theo Pod selector

Tạo file `np-allow-catalog.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-catalog-egress
  namespace: np-demo-client
spec:
  podSelector:
    matchLabels:
      role: policy-client
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: np-demo-deps
          podSelector:
            matchLabels:
              app: catalog
      ports:
        - protocol: TCP
          port: 8080
```

Áp:

```bash
kubectl apply -f np-allow-catalog.yaml
kubectl get networkpolicies -n np-demo-client -o wide

kubectl exec -n np-demo-client policy-client -- \
  wget -T 5 -qO- http://catalog.np-demo-deps:8080/
```

Kỳ vọng:

```text
catalog=reachable
```

Tại thời điểm này, ba policy cùng chọn client:

| Policy | Chức năng |
| --- | --- |
| `default-deny-egress` | Cô lập egress, tự nó không cho phép gì |
| `allow-cluster-dns` | Cho phép DNS UDP/TCP 53 tới DNS Pods phù hợp |
| `allow-catalog-egress` | Cho phép TCP 8080 tới Pod `app=catalog` ở namespace phụ thuộc |

Do cơ chế **additive**, client có thể phân giải tên và gọi catalog, nhưng những kết nối khác **vẫn bị giới hạn** theo tất cả policies hiện hành.

### 9.8. Bước 4 (tùy chọn): cô lập ingress backend rồi mở có chọn lọc

**Chỉ thực hiện trong lab** sau khi các bước trước đã hoạt động và bạn muốn hiểu hai chiều policy. Tạo file `np-deny-catalog-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-catalog-ingress
  namespace: np-demo-deps
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress: []
```

Áp:

```bash
kubectl apply -f np-deny-catalog-ingress.yaml
kubectl exec -n np-demo-client policy-client -- \
  wget -T 5 -qO- http://catalog.np-demo-deps:8080/
```

Kỳ vọng request mới bị chặn ở **ingress phía catalog**, dù client đã mở DNS và egress.

Khôi phục theo least privilege với file `np-allow-client-ingress.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-client-to-catalog
  namespace: np-demo-deps
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: np-demo-client
          podSelector:
            matchLabels:
              role: policy-client
      ports:
        - protocol: TCP
          port: 8080
```

```bash
kubectl apply -f np-allow-client-ingress.yaml
kubectl exec -n np-demo-client policy-client -- \
  wget -T 5 -qO- http://catalog.np-demo-deps:8080/
```

Kỳ vọng kết nối được phục hồi.

**Cảnh báo quan trọng:** Các health probes do kubelet/node thực hiện có đường đi khác Pod-to-Pod; policy behavior đối với node traffic phụ thuộc CNI. Nếu backend bỗng không Ready khi áp ingress policy, phải quan sát Pod readiness và CNI implementation; không khẳng định mọi Kubernetes cluster sẽ biểu hiện giống nhau.

### 9.9. Bước 5: chứng minh policy chỉ chọn Pod phù hợp

Đọc nhãn Pod:

```bash
kubectl get pod policy-client -n np-demo-client --show-labels
kubectl get pods -n np-demo-deps -l app=catalog --show-labels

kubectl get networkpolicies -n np-demo-client -o yaml
kubectl get networkpolicies -n np-demo-deps -o yaml
```

Thử đọc ở hai hướng:

- Egress policy nằm trong **namespace nguồn `np-demo-client`** và chọn `policy-client`.
- Ingress policy nằm trong **namespace đích `np-demo-deps`** và chọn `catalog`.
- Các `namespaceSelector` nằm trong **to/from peer** để chọn namespace của đối tượng bên kia, **không thay namespace chứa chính policy**.

Đây là phân biệt đặc biệt quan trọng khi team bảo mật quản lý policies khác team ứng dụng.

### 9.10. Bước 6: quan sát EndpointSlice và Pod readiness

```bash
kubectl get service catalog -n np-demo-deps -o yaml
kubectl get endpointslices -n np-demo-deps \
  -l kubernetes.io/service-name=catalog -o yaml
kubectl get pods -n np-demo-deps -o wide
```

EndpointSlice có thể vẫn hiển thị Pod `ready=true` **trong khi NetworkPolicy chặn client**. Readiness và policy enforcement là hai cơ chế khác nhau. Điều đó giải thích một tình huống dễ gặp: **Service/Pod đều Healthy nhưng request từ một namespace cụ thể timeout**.

### 9.11. Dọn lab theo thứ tự an toàn

Nếu đã làm cả bước ingress tùy chọn:

```bash
kubectl delete -f np-allow-client-ingress.yaml
kubectl delete -f np-deny-catalog-ingress.yaml
```

Xóa các policy egress còn lại:

```bash
kubectl delete -f np-allow-catalog.yaml
kubectl delete -f np-allow-dns.yaml
kubectl delete -f np-deny-client-egress.yaml
```

Sau đó dọn ứng dụng:

```bash
kubectl delete -f np-apps.yaml

# Chỉ xóa namespace nếu bạn thực sự tạo riêng và không có tài nguyên khác.
kubectl delete namespace np-demo-client
kubectl delete namespace np-demo-deps
```

Nếu namespace dùng chung, **không xóa namespace**, chỉ xóa đúng các resource lab do bạn tạo. Với cluster có GitOps/admission policy tự thêm resource, kiểm tra owner trước khi xóa; không thay đổi policy hệ thống.

## 10. Troubleshooting: DNS được nhưng backend không kết nối

### 10.1. Cây quyết định

```mermaid
flowchart TD
    A["Pod không gọi được Service phụ thuộc"]
    B{"Pod Ready,\nService/EndpointSlice có backend?"}
    C["Kiểm tra Pod, Service selector,\nEndpointSlice, targetPort"]
    D{"DNS query từ Pod\ncó trả địa chỉ đúng?"}
    E["Kiểm tra resolver, CoreDNS/NodeLocal,\nUDP + TCP 53 và DNS policy"]
    F{"Client bị egress isolated?"}
    G["Tìm mọi egress policies,\nto peer + ports"]
    H{"Backend bị ingress isolated?"}
    I["Tìm mọi ingress policies,\nfrom peer + ports"]
    J["Kiểm tra CNI, NAT, NetworkPolicy enforcement,\ntraffic policy và app logs"]
    A --> B
    B -->|"Không"| C
    B -->|"Có"| D
    D -->|"Không"| E
    D -->|"Có"| F
    F -->|"Có"| G
    F -->|"Không"| H
    G --> H
    H -->|"Có"| I
    H -->|"Không"| J
    I --> J
```

Không phải mỗi Pod sẽ gặp lỗi ở một lớp duy nhất. Ví dụ thiếu DNS egress và backend ingress deny đồng thời; mở DNS chỉ làm bạn thấy lỗi HTTP rõ hơn.

### 10.2. Phân biệt DNS với TCP

Từ Pod client:

```bash
kubectl exec -n CLIENT_NAMESPACE CLIENT_POD -- cat /etc/resolv.conf
kubectl exec -n CLIENT_NAMESPACE CLIENT_POD -- \
  nslookup SERVICE_NAME.TARGET_NAMESPACE.svc.cluster.local

kubectl exec -n CLIENT_NAMESPACE CLIENT_POD -- \
  wget -T 5 -qO- http://SERVICE_NAME.TARGET_NAMESPACE:PORT/
```

**Thay toàn bộ placeholders** bằng giá trị thật và thay `cluster.local` nếu cluster có domain khác. `wget` chỉ là ví dụ client HTTP; với database TCP, dùng công cụ connection test phù hợp chứ không gửi HTTP đến port PostgreSQL.

Nếu `nslookup` timeout, kiểm tra DNS path/policy trước. Nếu lookup trả ClusterIP nhưng HTTP timeout, chuyển sang kiểm tra flow TCP, policy hai đầu, Service endpoints và app.

### 10.3. Kiểm tra selectors và toàn bộ policies

```bash
kubectl get pod CLIENT_POD -n CLIENT_NAMESPACE --show-labels
kubectl get pod BACKEND_POD -n TARGET_NAMESPACE --show-labels
kubectl get namespace CLIENT_NAMESPACE --show-labels
kubectl get namespace TARGET_NAMESPACE --show-labels

kubectl get networkpolicies -n CLIENT_NAMESPACE -o yaml
kubectl get networkpolicies -n TARGET_NAMESPACE -o yaml
```

Hãy trả lời:

1. Pod client có đang bị **Egress isolated** không?
2. Rule nào chọn đúng client Pod?
3. `to` có match đúng **destination namespace + Pod labels** không?
4. `ports[].port/protocol` có match luồng TCP/UDP thật không?
5. Backend có bị **Ingress isolated** không?
6. Rule `from` có match **source namespace + Pod labels** không?
7. Có policy allow rộng nào khác vô tình áp vào Pod không?

**Không có tính năng deny override trong NetworkPolicy API chuẩn.** Một allow từ policy khác có thể làm connection được phép bất kể policy default-deny vẫn tồn tại.

### 10.4. Kiểm tra Service và EndpointSlice

```bash
kubectl get service SERVICE_NAME -n TARGET_NAMESPACE -o yaml
kubectl get endpointslices -n TARGET_NAMESPACE \
  -l kubernetes.io/service-name=SERVICE_NAME -o yaml
kubectl describe pod BACKEND_POD -n TARGET_NAMESPACE
```

Nếu EndpointSlice không có backend Ready, lỗi có thể là Service selector, readiness probe hoặc ứng dụng. **NetworkPolicy không phải cơ chế tự sinh EndpointSlice** và thường không làm Pod readiness condition tự chuyển sang false chỉ vì một client bị chặn; ngoại lệ phụ thuộc probe/traffic path.

### 10.5. Nếu traffic vẫn qua default deny

Những nguyên nhân khả dĩ:

- CNI không hỗ trợ NetworkPolicy hoặc không enforce **Egress**.
- Pod không match `NetworkPolicy.spec.podSelector`.
- Một NetworkPolicy khác cho phép cùng flow.
- Flow là **traffic phản hồi của kết nối đã được cho phép**, hoặc connection được thiết lập trước khi áp policy.
- DNS đi qua NodeLocal/host-network path đặc biệt.
- Hệ thống có policy ngoại lệ ở layer khác.

Để kiểm thử nghiêm túc, dùng một **kết nối mới** và quan sát CNI policy counters/logs nếu platform hỗ trợ; không kết luận chỉ từ một phiên `wget` duy nhất.

### 10.6. Nếu đúng rule nhưng vẫn timeout

Kiểm tra:

1. CNI/dataplane thực thi NetworkPolicy trước hay sau Service NAT.
2. Service/Pod ports; `targetPort` có khác cổng bạn viết trong policy không.
3. DNS server thật theo `/etc/resolv.conf`.
4. Namespace/Pod labels có đúng **ở thời điểm test** không.
5. Backend readiness, NetworkPolicy ingress, application listener và firewall bên ngoài Pod.
6. Đường quay về hoặc network routing khi đi qua ingress gateway, proxy, mesh sidecar hoặc node.

Đừng khắc phục bằng cách:

```yaml
# NGUY HIỂM: mở mọi địa chỉ/mọi port để lấy lại kết nối.
egress:
  - {}
```

Nếu một Pod đã bị cô lập egress, một rule egress rỗng `{}` là **allow tất cả egress** theo semantics NetworkPolicy. Việc tạm mở tất cả có thể che giấu lỗi và phá chính sách least privilege.

## 11. Một số trường hợp thực tế gây nhầm lẫn

### 11.1. DNS Pod label khác mẫu tài liệu

**Triệu chứng:** `allow-cluster-dns` đã apply nhưng `nslookup` vẫn timeout.

**Khả năng:** CoreDNS Pod không mang `k8s-app=kube-dns`, hoặc lưu lượng thực đi qua NodeLocal DNSCache/hostNetwork.

**Hướng xử lý:** Đọc Pod labels/Service selector DNS và `/etc/resolv.conf`, xem hướng dẫn platform/CNI; sửa selector chính xác hoặc bổ sung policy engine-specific rule được duyệt. Không xóa policy egress mặc định vì nguyên nhân có thể chỉ là **selector DNS sai**.

### 11.2. DNS query đến được CoreDNS nhưng kết quả SERVFAIL

**Triệu chứng:** `nslookup` nhận SERVFAIL thay vì timeout.

**Khả năng:** DNS server nhận request nhưng gặp lỗi upstream/plugin/cache/record, không nhất thiết NetworkPolicy chặn.

**Hướng xử lý:** So tên nội bộ với tên external, kiểm tra DNS pods/Service theo quyền, CoreDNS logs và upstream behavior. Một policy egress cho phép UDP/TCP 53 không thể tự sửa nội dung câu trả lời DNS.

### 11.3. Phụ thuộc database qua tên Service

**Triệu chứng:** App gọi `postgres.data.svc.cluster.local:5432` nhưng timeout, trong khi DNS hoạt động.

**Khả năng:** Client thiếu egress TCP5432, database thiếu ingress from client, Pod label sai, Service targetPort khác, database không listen hoặc PVC/Pod chưa Ready.

**Hướng xử lý:** Kiểm tra cả hai hướng policy và endpoint/port thật. Không cấp `namespaceSelector: {}` chỉ vì database nằm trong namespace khác.

### 11.4. Chỉ một Pod replica mất kết nối

**Triệu chứng:** Một Pod truy cập được catalog, Pod khác không.

**Khả năng:** Pod labels khác trong rollout, Pod ở node có NodeLocal DNSCache/CNI lỗi, topology/Service traffic policy hoặc ứng dụng cache địa chỉ cũ.

**Hướng xử lý:** So Pod labels, node, `/etc/resolv.conf`, EndpointSlice và NetworkPolicy **trên chính replica lỗi**. Không mặc định policy áp giống nhau nếu replicas thuộc hai template revisions khác nhau.

### 11.5. FQDN external động sau khi đã allow CIDR

**Triệu chứng:** External API hoạt động hôm qua, hôm nay DNS trả IP khác và TCP443 timeout.

**Khả năng:** API sau load balancer/CDN thay IP; static `ipBlock` không bao phủ địa chỉ mới.

**Hướng xử lý:** Kiểm tra hợp đồng địa chỉ của provider, egress proxy hoặc CNI FQDN-aware policy đúng version. Không mở rộng `0.0.0.0/0` mặc định để hết sự cố.

### 11.6. Sidecar/service mesh đổi đường đi traffic

**Triệu chứng:** Chính sách Pod selector tưởng đúng nhưng mesh sidecar gọi gateway khác hoặc đổi port/hop.

**Khả năng:** Outbound được redirect qua sidecar/egress gateway, hoặc inbound đi qua proxy container; điểm enforcement có thể thấy Pod/gateway/IP/port khác.

**Hướng xử lý:** Lập sơ đồ đường đi thật từ client tới backend và egress gateway, đối chiếu CNI policy với mesh policies; không giả định service mesh policy là NetworkPolicy chuẩn.

### 11.7. NetworkPolicy đúng nhưng backend application trả HTTP 403

**Triệu chứng:** HTTP trả 401/403 rõ ràng thay vì timeout.

**Khả năng:** TCP đã đến ứng dụng hoặc proxy, nhưng thiếu authentication/authorization ở tầng HTTP.

**Hướng xử lý:** Kiểm tra token, RBAC của ứng dụng, mTLS, headers, API gateway; NetworkPolicy ở L3/L4 không hiểu/khắc phục logic HTTP 403. Không mở egress rộng hơn để sửa lỗi quyền ở ứng dụng.

### 11.8. DNS hoạt động với `kubernetes.default` nhưng external name thất bại

**Khả năng:** CoreDNS trả record nội bộ nhưng upstream DNS/egress của DNS component không hoạt động hoặc tên external cần split-horizon resolver.

**Hướng xử lý:** Phân biệt DNS nội bộ và DNS ngoài cluster; xem forwarders, proxy và chính sách platform. Allow DNS tới CoreDNS cho client không bảo đảm CoreDNS có egress hoặc cấu hình upstream đúng.

## 12. Bảng lỗi nhanh

| Triệu chứng | Điều cần kiểm tra | Không nên làm |
| --- | --- | --- |
| Sau default deny, `nslookup` timeout | UDP/TCP 53, nameserver, CoreDNS/NodeLocal, CNI enforcement | Mở egress tất cả |
| `nslookup` được, HTTP timeout | Egress tới backend, ingress backend, Service/Pod port | Kết luận DNS vẫn sai |
| NamespaceSelector không chọn Pod | Namespace labels, selector logic và namespace đúng | Đoán `metadata.name` thay cho label selector |
| PodSelector không chọn backend | Backend Pod labels, không phải Service labels | Sửa label Service rồi chờ policy match |
| Policy có hai phần tử `to` mở rộng quyền | OR giữa phần tử, AND trong một phần tử | Đánh đồng hai cú pháp YAML |
| TCP53 bị chặn, UDP53 được | DNS TCP fallback, response lớn | Chỉ test `nslookup kubernetes` một lần |
| CoreDNS labels đúng nhưng DNS vẫn timeout | NodeLocal DNSCache, NAT/CNI enforcement, ingress DNS | Hardcode DNS ClusterIP CIDR |
| Backend ingress default-deny | Rule `from` chọn namespace + client Pod | Chỉ sửa client egress |
| Service Ready nhưng timeout từ một tenant | NetworkPolicy/traffic policy theo nguồn | Tăng replicas vô hạn |
| Không có backend Ready | EndpointSlice/Pod readiness, selector, ứng dụng | Mở policy cho IP tùy ý |
| Policy create thành công nhưng không chặn | CNI plugin support/enforcement, other allows | Dựa vào API create để chứng nhận firewall |
| Connection cũ vẫn chạy sau policy | Stateful flows/caching, convergence timing | Cho rằng quy tắc mới chắc chắn vô hiệu |
| External API IP thay đổi | DNS/CDN IP và `ipBlock`, egress gateway | Mở 0.0.0.0/0 mặc định |
| HTTP 401/403 | App auth, gateway, mTLS/identity | Xem đó là NetworkPolicy block |
| Chỉ Node A gặp lỗi | NodeLocal DNS/CNI, node policy, routing | Restart mọi Pod DNS production |

## 13. Quy trình triển khai least-privilege có kiểm soát

### 13.1. Lập dependency inventory trước

Đối với mỗi ứng dụng, ghi:

| Thông tin | Ví dụ |
| --- | --- |
| Source Pod selector | `app=checkout,component=worker` |
| Source namespace | `commerce` |
| Destination loại gì? | Pod/Service nội bộ, external API, node service |
| Destination namespace/Pod labels | `data` + `app=postgres` |
| Port/protocol thực | TCP 5432, UDP/TCP 53 |
| Có cần DNS? | Có, resolver theo `/etc/resolv.conf` |
| Backend có ingress isolation? | Có/không |
| Đường đi NAT/proxy/mesh? | Service IP, sidecar, egress gateway |
| Owner/phê duyệt | Team data/security/platform |
| Cách test | DNS query, TCP connect, ứng dụng smoke test |

Nếu chưa biết Pod source đang dùng những dependency nào, áp default deny trực tiếp trên production có thể làm **mất cả health checks, gọi database, message queues và phát telemetry**. Hãy đo/kiểm thử ở staging, quan sát flows trong CNI/metrics và lên phương án rollback trước.

### 13.2. Ưu tiên policy nhỏ và rõ

Một policy chỉ allow DNS, một policy allow database, một policy allow identity thường dễ review/audit hơn một danh sách egress khổng lồ với nhiều selector rộng và CIDR khó hiểu.

Điều này không có nghĩa càng nhiều object càng tốt: số lượng policies lớn cũng tăng chi phí quản trị. Hãy nhóm theo **purpose/owner/change lifecycle** và xem hiệu ứng additive tổng thể.

### 13.3. Chọn label có vòng đời ổn định

Một policy tham chiếu `app=checkout` nên dùng nhãn ổn định qua rolling update. Nếu nhãn version thay đổi (`version=v1` → `version=v2`) mà policy pin version cũ, Pod mới có thể không kết nối được dependency.

Trước rollout:

```bash
kubectl get deployments -n APP_NAMESPACE --show-labels
kubectl get pods -n APP_NAMESPACE --show-labels
kubectl get networkpolicies -n APP_NAMESPACE -o yaml
```

So **Pod template labels** với selector policy. Một thay đổi nhãn tưởng vô hại có thể là thay đổi connectivity.

### 13.4. DNS, ingress và egress có chủ sở hữu khác nhau

Trong hệ thống nhiều team:

- **Platform team** quản lý DNS service, NodeLocal cache, CNI policy engine, host networking.
- **Application team** khai báo Pod labels và dependency nhu cầu.
- **Service owner** ở namespace đích quản lý allow ingress nếu backend bị isolated.
- **Security team** đặt guardrails/admission và policy review, giới hạn quyền sửa policy.

Thống nhất luồng phê duyệt để một team không tự mở network ingress của backend do team khác quản lý.

### 13.5. Test ở nhiều mức

Mỗi thay đổi policy cần tối thiểu:

1. **API check:** `kubectl apply --dry-run=server` và kiểm tra schema.
2. **Selector check:** xác minh labels namespace và Pod thực tế.
3. **DNS check:** truy vấn tên Service và tên external cần dùng từ đúng Pod.
4. **TCP/UDP check:** test cổng dependency thật.
5. **App check:** smoke test nghiệp vụ, xác thực và mTLS nếu có.
6. **Negative test:** thử một đích/port không được phê duyệt và xác minh bị chặn trong môi trường an toàn.
7. **Monitoring:** kết nối lỗi, DNS latency, service health, CNI policy drops, HPA và error rate sau rollout.

**Không coi `kubectl apply` thành công là phép thử enforcement.** Cũng không chỉ test “đường được phép”; negative test giúp phát hiện allow rule quá rộng.

### 13.6. Kế hoạch rollback

Khi triển khai gradual default deny:

- Giữ manifest policy version trước ở Git/Helm/Kustomize.
- Có người chịu trách nhiệm điều phối incident giữa app/platform/security.
- Ưu tiên **bổ sung allow rule thiếu** sau khi xác định chính xác đích/protocol.
- Nếu cần rollback policy, làm qua quy trình được phê duyệt và ghi nhận blast radius; tránh chỉnh policies theo cảm tính trong production.
- Kiểm tra workload/Service readiness và ứng dụng sau khi policy thay đổi, vì một số connection phải retry hoặc restart theo cơ chế app.

Không tạo một “temporary allow all” không có ngày thu hồi và owner; đó là một ngoại lệ bảo mật dài hạn dưới tên sửa sự cố.

## 14. Checklist trước khi áp NetworkPolicy DNS/dependency

- [ ] Đã xác minh cluster **có CNI NetworkPolicy enforcement thực tế**, gồm hướng Egress/Ingress cần sử dụng.
- [ ] Đã xác nhận kubeconfig context, namespace và scope chính xác.
- [ ] `podSelector` của policy chọn đúng các Pod client/target, không vô tình chọn toàn namespace.
- [ ] Biết `policyTypes: Egress` và `policyTypes: Ingress` khác nhau; không chặn nhầm chiều.
- [ ] Hiểu NetworkPolicy là **additive allowlist**, không có deny override chuẩn.
- [ ] Đã đọc **mọi policy khác** cùng chọn Pod để biết allowed flows thực tế.
- [ ] Đã xác định resolver thật từ `/etc/resolv.conf`, không hardcode `10.96.0.10`.
- [ ] Đã kiểm tra DNS Service, DNS Pod labels và namespace theo cluster thực tế.
- [ ] DNS egress cho phép **UDP và TCP 53** theo đúng resolver/path được platform hỗ trợ.
- [ ] Nếu có NodeLocal DNSCache/hostNetwork resolver, đã dùng cách allow tương thích CNI, không giả định Pod selector CoreDNS luôn đủ.
- [ ] Đã kiểm tra ingress isolation ở DNS Pod theo ownership policy nếu cần.
- [ ] Dependency egress `namespaceSelector` **AND** `podSelector` trong cùng một peer item.
- [ ] Không nhầm hai phần tử `to`/`from` thành một điều kiện AND.
- [ ] NamespaceSelector dùng nhãn thực, ví dụ `kubernetes.io/metadata.name` khi tồn tại.
- [ ] Rule chọn **Pod labels**, không nhầm với Service metadata/selector.
- [ ] Port/protocol phù hợp **đường tới backend thật** và đã kiểm tra `targetPort`/NAT semantics.
- [ ] Nếu backend bị ingress isolated, đã có allow rule `from` phù hợp.
- [ ] Không mở quyền egress tới mọi namespace hoặc `0.0.0.0/0` khi chỉ cần vài dependency.
- [ ] External dependency có chính sách egress riêng, IP ranges/FQDN extensions/egress gateway được quản trị.
- [ ] Đã xét TLS/authorization/mesh policies là **lớp khác NetworkPolicy**.
- [ ] Đã có positive + negative tests, kiểm tra DNS/TCP/app từ đúng Pod.
- [ ] Đã có monitoring và rollback plan, hotfix được đồng bộ source of truth GitOps/Helm.

## 15. Câu hỏi tự kiểm tra

1. Một NetworkPolicy với `policyTypes: [Egress]` và `egress: []` ảnh hưởng chiều traffic nào?
2. Nếu Pod bị egress isolated, NetworkPolicy thứ hai cho phép DNS có bị “deny” bởi policy đầu không?
3. Vì sao cho phép UDP53 mà không cho phép TCP53 có thể gây lỗi DNS khó phát hiện?
4. `namespaceSelector` và `podSelector` trong **cùng một** phần tử `to` kết hợp theo AND hay OR?
5. Hai phần tử tách biệt dưới `to` kết hợp theo AND hay OR?
6. `podSelector` trong NetworkPolicy chọn labels của Service hay labels của Pod?
7. Tại sao client có thể `nslookup` thành công nhưng `wget` tới Service phụ thuộc vẫn timeout?
8. Vì sao DNS Service ClusterIP không phải địa chỉ CIDR luôn an toàn để đặt trong `ipBlock` trên mọi CNI?
9. Nếu Pod trong `kube-system` không mang `k8s-app=kube-dns`, rule DNS ví dụ có chắc match không?
10. NodeLocal DNSCache tạo ngoại lệ gì khi dùng rule cho phép DNS theo CoreDNS Pod selector?
11. Nếu backend có default-deny ingress, allow egress ở client có đủ để mở kết nối mới không?
12. Có cần mở mọi ephemeral ports chiều ngược lại để cho phép phản hồi của HTTP TCP connection đã được chấp nhận không?
13. `namespaceSelector: {}` nghĩa là gì, và vì sao có thể quá rộng?
14. NetworkPolicy chuẩn có field `serviceName`, `dnsName` hoặc `url` để filter HTTP request không?
15. Khi một external API thay địa chỉ CDN, policy `ipBlock` static có thể gặp vấn đề gì?
16. Tại sao policy được API server chấp nhận nhưng network traffic vẫn có thể không bị chặn?
17. Khi một Pod có nhiều policies cùng chọn, phải xem bao nhiêu policy để hiểu kết quả?
18. Có thể lấy `EndpointSlice.conditions.ready=true` làm bằng chứng NetworkPolicy cho phép client kết nối không?
19. Khi service mesh sidecar hoặc egress gateway được sử dụng, điều gì có thể thay đổi ở đường đi traffic?
20. Vì sao một HTTP 401/403 thường khác một NetworkPolicy TCP timeout?
21. Khi default deny khiến ứng dụng mất cả DNS và database, thứ tự sửa đúng nên bắt đầu ở đâu?
22. Nếu Service được đổi `targetPort: 8443` trong khi policy chỉ cho TCP443, cần kiểm tra gì?
23. Một nhãn `version=v1` dùng làm selector policy có rủi ro gì khi Deployment rollout lên v2?
24. Negative test trong policy review có ý nghĩa gì?
25. Khi CNI đã hỗ trợ egress allow theo FQDN bằng CRD riêng, policy ấy có portable sang mọi cluster Kubernetes không?

**Gợi ý trả lời:** (1) Egress của Pod được chọn; (2) không, policies cộng hợp; (3) DNS có fallback/truy vấn dùng TCP; (4) AND; (5) OR; (6) Pod; (7) DNS và TCP backend là hai flow riêng; (8) thứ tự DNAT/enforcement khác nhau; (9) không; (10) lưu lượng có thể tới node/link-local thay vì CoreDNS Pod; (11) không; (12) không cho reply của connection hợp lệ; (13) mọi namespace, dễ mở quá rộng; (14) không; (15) IP mới không thuộc CIDR; (16) CNI không enforce hoặc traffic ngoại lệ/policy khác; (17) mọi policy chọn Pod; (18) không; (19) địa chỉ, port, endpoint, enforcement hop có thể đổi; (20) HTTP response cho thấy traffic đã đến một thành phần HTTP, không phải timeout L3/L4; (21) xác định đường DNS rồi mở chính xác từng dependency cả hai chiều; (22) backend port thực và CNI NAT semantics; (23) Pod mới có thể không match rule; (24) chứng minh traffic ngoài allowlist thật sự bị chặn; (25) không, là extension phụ thuộc CNI/platform.

## Tổng kết

Khi áp **default-deny egress**, một ứng dụng muốn gọi dịch vụ phụ thuộc thường phải được phép **hai loại kết nối độc lập**: **DNS UDP/TCP 53** tới resolver thật và **TCP/UDP tới backend** trên đúng cổng/protocol. Nếu backend còn bị ingress isolated, phải cho phép cả **ingress phía đích**. Service DNS, ClusterIP và Pod Ready không tự tạo quyền mạng mà NetworkPolicy đã chặn.

Với NetworkPolicy chuẩn, hãy chọn đích bằng **namespaceSelector + podSelector trong cùng peer item** để áp phép AND; các phần tử `to/from` và các policies khác nhau cộng hợp theo phép OR. Selector chọn **Pod labels**, không chọn Service name hoặc FQDN. External API cần chính sách CIDR, egress gateway hoặc extension CNI riêng; NodeLocal DNSCache, hostNetwork và NAT có thể đòi kiểm chứng theo từng dataplane.

Quy trình an toàn là **xác minh CNI enforcement → inventory dependency → kiểm tra DNS path/Pod labels → áp default deny trong lab → mở DNS → mở đúng backend và chiều ingress nếu cần → positive/negative tests → giám sát và đồng bộ desired state**. Cách làm này vừa giữ workload hoạt động vừa tránh biến một sự cố DNS nhỏ thành ngoại lệ egress toàn mạng.

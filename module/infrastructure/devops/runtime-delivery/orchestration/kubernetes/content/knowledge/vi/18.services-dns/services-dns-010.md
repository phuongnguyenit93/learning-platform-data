# DNS trong cụm, tên đầy đủ và phạm vi tìm kiếm namespace

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Ở chương **Service và DNS**, bài này trả lời ba câu hỏi thường gặp khi một Pod cần gọi dịch vụ khác:

1. Vì sao gọi `http://api:8080` thành công ở namespace này nhưng thất bại hoặc đến **một Service khác** ở namespace khác?
2. Tên `api.orders.svc.cluster.local` khác `api` và `api.orders` ở điểm nào?
3. Khi DNS phân giải được địa chỉ, tại sao HTTP/TCP vẫn có thể thất bại?

Sau bài học, bạn có thể:

- Giải thích vai trò của **cluster DNS**, **Service**, **namespace** và DNS search path trong việc tìm dịch vụ.
- Sử dụng đúng tên Service ngắn, tên có namespace và **fully qualified domain name (FQDN)**.
- Đọc `/etc/resolv.conf` của Pod để hiểu `nameserver`, `search` và `options ndots`.
- Phân biệt DNS của **ClusterIP Service**, **headless Service**, **ExternalName Service** và tên theo Pod hostname/subdomain.
- Hiểu ảnh hưởng của `dnsPolicy`, `dnsConfig`, `hostNetwork`, cache và TTL.
- Tạo hai namespace có Service cùng tên để thực hành kiểm chứng phạm vi phân giải tên.
- Chẩn đoán chính xác lỗi tên miền, DNS resolver, EndpointSlice, cổng backend, NetworkPolicy và data plane mà không sửa nhầm lớp.

> **Phạm vi thực hành:** Ví dụ dùng cụm Kubernetes có DNS/CNI/service data plane hoạt động, Linux Pod và công cụ `kubectl`. `cluster.local` là **domain thường gặp**, không phải hằng số bắt buộc của mọi cluster. Lệnh thay đổi chỉ chạy trên namespace **lab riêng được cho phép**, không thay CoreDNS, kube-proxy, CNI hoặc cấu hình node production chỉ để thử.

## 1. DNS giải quyết vấn đề gì trong Kubernetes?

IP của Pod không phải danh tính lâu dài. Deployment tạo Pod mới trong rollout, kubelet thay Pod khi sự cố hoặc scheduler chuyển workload sang node khác; Pod mới có thể nhận **IP khác**. Nếu client phải ghi cứng Pod IP trong cấu hình thì mỗi lần đổi Pod đều kéo theo cập nhật thủ công.

`Service` cung cấp một danh tính mạng ổn định hơn cho tập backend, thường có **tên và ClusterIP**. Cơ chế **cluster DNS** cho phép ứng dụng gọi dịch vụ qua tên thay vì phụ thuộc vào Pod IP.

```mermaid
flowchart LR
    A["Pod client\nnamespace: frontend"]
    B["Resolver của Pod\n/etc/resolv.conf"]
    C["Cluster DNS\nthường là CoreDNS"]
    D["Service api\nnamespace: backend"]
    E["Service data plane\nkube-proxy/eBPF tương ứng"]
    F["EndpointSlice\nPod backend Ready"]
    G["Pod backend 1\nIP có thể thay"]
    H["Pod backend 2\nIP có thể thay"]
    A -->|"api.backend.svc.cluster.local"| B
    B -->|"DNS query"| C
    C -->|"A/AAAA hoặc record phù hợp"| A
    A -->|"TCP/HTTP tới ClusterIP:port"| D
    D --> E --> F
    F --> G
    F --> H
```

Sơ đồ tách **tra cứu DNS** và **đường đi lưu lượng**:

1. Client hỏi DNS để lấy địa chỉ liên quan một Service.
2. Với **ClusterIP Service**, DNS thường trả IP ảo của Service.
3. Client kết nối tới Service IP/cổng.
4. Service data plane sử dụng thông tin backend từ EndpointSlice để chuyển traffic tới Pod thích hợp.
5. Ứng dụng ở Pod backend mới thực sự xử lý request.

**DNS thành công không chứng minh Service có backend Ready**, không chứng minh NetworkPolicy cho phép kết nối và cũng không chứng minh ứng dụng trả HTTP 200. Khi debug cần kiểm tra đủ các lớp.

### 1.1. Namespace là phạm vi tên, không phải mạng riêng hoàn toàn

Mỗi Service là một object trong namespace. Hai namespace có thể cùng tồn tại một Service tên `api`:

```text
Service api ở namespace frontend
Service api ở namespace backend

Hai object khác nhau, có thể có selector, ClusterIP và backend khác nhau.
```

Namespace giúp phân tách tên và quản lý tài nguyên. Nó **không tự động là ranh giới chặn lưu lượng**: Pod ở namespace này vẫn có thể gọi Service namespace khác nếu đường mạng và chính sách cho phép.

### 1.2. Những gì DNS **không** làm

- DNS không tự tạo Pod, Deployment hoặc EndpointSlice.
- DNS không cấp quyền RBAC truy cập API; DNS lookup không thay cơ chế xác thực/ủy quyền của ứng dụng.
- DNS không kiểm tra cổng HTTP của ứng dụng trước khi trả tên ClusterIP Service.
- DNS không phải cơ chế traffic splitting 90/10, retry hoặc circuit breaker cho mỗi request.
- DNS không đảm bảo một Pod chỉ liên lạc được với Service trong namespace mình.
- DNS không thể sửa một Service selector đang chọn sai Pod.

## 2. Cấu trúc tên của Service trong cluster

Đối với Service kiểu thông dụng, mẫu tên đầy đủ là:

```text
<service-name>.<namespace>.svc.<cluster-domain>
```

Ví dụ khi cluster domain là `cluster.local`:

```text
catalog-api.shop.svc.cluster.local
└───────┘ └──┘ └─┘ └───────────┘
 Service    NS    cố   domain nội bộ
                 định
```

Ý nghĩa từng phần:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Service name | `catalog-api` | `metadata.name` của Service |
| Namespace | `shop` | `metadata.namespace` của Service |
| `svc` | `svc` | Nhánh DNS dành cho Service |
| Cluster domain | `cluster.local` | Hậu tố DNS được cấu hình cho cluster |

Tên đầy đủ định danh **một Service cụ thể** trong cluster theo domain. Nó **không** chọn một Pod cụ thể vì Pod backend có thể thay đổi theo thời gian.

### 2.1. Bốn dạng tên thường gặp

Từ một Pod chạy trong namespace `shop`, khi cluster domain là `cluster.local`:

| Tên người dùng viết | Hành vi thường gặp | Khi phù hợp |
| --- | --- | --- |
| `catalog-api` | Resolver tìm Service cùng namespace `shop` nhờ search path | Gọi nội bộ cùng namespace |
| `catalog-api.shop` | Resolver có thể mở rộng thành tên Service ở namespace `shop` | Muốn ghi rõ namespace nhưng còn dựa vào search path |
| `catalog-api.shop.svc` | Resolver có thể mở rộng tiếp bằng cluster domain | Khi muốn phân biệt nhánh `svc` |
| `catalog-api.shop.svc.cluster.local` | Chuỗi đủ các nhãn của tên Service trong domain mặc định | Muốn cấu hình đích rõ ràng |
| `catalog-api.shop.svc.cluster.local.` | **Tên DNS tuyệt đối** với dấu chấm cuối | Khi muốn tránh mọi phép nối thêm search suffix |

**Phân biệt tên nhìn như đầy đủ và tên tuyệt đối:** `catalog-api.shop.svc.cluster.local` có đủ các nhãn của Service, nhưng nhiều thư viện resolver vẫn có thể thử các search suffix trước, tùy `ndots` và cách gọi. Dấu chấm **`.` cuối cùng** biểu thị tên DNS tuyệt đối (root-terminated).

Không dùng `cluster.local` như một địa chỉ chắc chắn đúng ở mọi cluster. Với domain tùy chỉnh, ví dụ `corp.internal`, mẫu tên trở thành `catalog-api.shop.svc.corp.internal`.

### 2.2. Vì sao tên ngắn không mang namespace của Service?

Tên ngắn `catalog-api` chỉ chứa một label. Resolver của Pod có thể bổ sung các search domains để biến nó thành tên trong namespace hiện tại:

```text
catalog-api
    |
    v
catalog-api.shop.svc.cluster.local
```

Nó **không tự tìm trong tất cả namespace** và không chọn một Service ngẫu nhiên trên toàn cluster. Namespace hiện tại, search domains và behavior của DNS client quyết định tên nào được thử trước.

### 2.3. Gọi qua namespace khác

Giả sử client nằm trong namespace `frontend` và backend nằm ở namespace `payments`:

```text
# Thường tìm payments Service ở chính namespace frontend nếu tồn tại:
payments

# Chỉ rõ namespace payments:
payments.payments

# Tên đầy đủ khi domain mặc định:
payments.payments.svc.cluster.local

# DNS absolute, không mở rộng thêm:
payments.payments.svc.cluster.local.
```

Ví dụ `payments.payments` hợp lệ nếu Service thực sự tên `payments` ở namespace `payments`. Trong công việc thật, hãy đặt tên dễ phân biệt hơn nếu cấu trúc hai cấp trùng nhau gây nhầm.

**Nguyên tắc thiết kế:** Với lời gọi xuyên namespace, cấu hình tối thiểu nên nêu **namespace đích**. Với hệ thống nhiều cluster/domain hoặc môi trường cần loại bỏ tính mơ hồ, sử dụng FQDN phù hợp và có quy trình quản lý cluster domain.

## 3. Phạm vi tìm kiếm namespace trong `/etc/resolv.conf`

Kubernetes và kubelet cung cấp cấu hình DNS vào môi trường Pod theo `dnsPolicy`, cấu hình cluster/node và `dnsConfig`. Trong container, một file quan trọng là:

```bash
cat /etc/resolv.conf
```

Một ví dụ **điển hình**, không phải output cố định:

```text
nameserver 10.96.0.10
search shop.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

Trong ví dụ này:

- `nameserver 10.96.0.10`: DNS server mà resolver trong Pod gửi query đến, thường là IP của Service DNS trong cluster hoặc địa chỉ NodeLocal DNSCache nếu nền tảng dùng cache cục bộ.
- `search shop.svc.cluster.local ...`: thứ tự các domain suffix sẽ được thử khi tra cứu tên tương đối.
- `options ndots:5`: một tham số resolver phổ biến ảnh hưởng **thứ tự** thử tên có dấu chấm so với search suffix.

Không suy ra `nameserver` là IP thật trên cluster của bạn chỉ từ ví dụ. Phải đọc file trong Pod thực tế.

### 3.1. Search path với tên một nhãn

Nếu client Pod thuộc namespace `shop` và hỏi tên `catalog-api`, resolver có thể thử:

```text
catalog-api.shop.svc.cluster.local
catalog-api.svc.cluster.local
catalog-api.cluster.local
catalog-api                     (tên tuyệt đối nếu các bước trước không có kết quả)
```

Thứ tự cụ thể và hành vi khi nhận các DNS response khác nhau phụ thuộc resolver, libc, ứng dụng, cấu hình `ndots`, loại bản ghi và chính sách DNS. Đây là **sơ đồ logic thông thường**, không phải cam kết mỗi implementation luôn phát đúng bốn query hoặc đúng thứ tự cho mọi tình huống.

Nếu Service `catalog-api` tồn tại trong namespace `shop`, kết quả đầu tiên thường đủ. Nếu tên đó không tồn tại tại namespace hiện tại, resolver **không tự thêm tất cả namespace khác** vào search path để “tìm đúng Service”.

### 3.2. Search path với tên có namespace

Giả sử client namespace `frontend` truy vấn `catalog-api.shop`. Với `ndots:5`, vì chuỗi này có ít hơn năm dấu chấm, resolver thường thử gắn suffix trước:

```text
catalog-api.shop.frontend.svc.cluster.local
catalog-api.shop.svc.cluster.local        (kết quả mong muốn)
... một số tên khác nếu chưa tìm được
```

Do đó `catalog-api.shop` thường hoạt động xuyên namespace **nhờ search path**, chứ không phải vì Kubernetes hiểu cú pháp này như một API riêng nằm ngoài DNS.

**Hệ quả:** Tên hai nhãn dùng trong ứng dụng vẫn phụ thuộc cấu hình resolver. Khi hệ thống có nhiều tên trùng hoặc domain search tùy chỉnh, nên cân nhắc sử dụng FQDN.

### 3.3. Ý nghĩa của `ndots:5`

Trong nhiều Pod, `options ndots:5` có nghĩa một tên có **ít hơn năm dấu chấm** thường được thử với các search suffix trước, rồi mới thử tên nguyên dạng. Ví dụ:

```text
example.com                  # 1 dấu chấm
api.shop.svc.cluster.local   # 4 dấu chấm
```

Cả hai có thể bị resolver thử kèm các search domains trước khi hỏi tên tuyệt đối. Đây là nguyên nhân phát sinh thêm DNS queries và tăng độ trễ trong một số workload có lượng truy vấn external lớn.

Đối với tên:

```text
api.shop.svc.cluster.local.
```

dấu chấm cuối thường yêu cầu resolver coi đây là **tên tuyệt đối**, bỏ qua search expansion.

Đừng chỉnh `ndots` xuống 1 cho mọi Pod chỉ vì thấy nhiều DNS queries: thay đổi này có thể khiến tên Service ngắn, một phần tên nội bộ hoặc cơ chế discovery của ứng dụng hoạt động khác đi. Cần đo query volume/latency và test trong môi trường mô phỏng.

### 3.4. Tên FQDN và DNS trong URL

Hai địa chỉ này có thể được dùng khi cluster domain là `cluster.local`:

```text
http://catalog-api.shop.svc.cluster.local:8080/
http://catalog-api.shop.svc.cluster.local.:8080/
```

Ở tên thứ hai, dấu chấm cuối thuộc **hostname DNS**, không phải phần của cổng. Một số HTTP client, TLS certificate matching, proxy configuration hoặc ứng dụng có thể xử lý Host/SNI với dấu chấm cuối khác nhau; vì vậy:

- Dùng FQDN không có dấu chấm cuối khi cần tương thích với cấu hình hostname/certificate hiện tại, đồng thời hiểu resolver có thể thử search suffix.
- Khi cần loại bỏ search expansion, thử dạng tuyệt đối có dấu chấm cuối **trên chính client/runtime đang dùng**, thay vì giả định mọi HTTP/TLS stack đều hoạt động giống nhau.
- TLS vẫn yêu cầu xác minh tên chứng chỉ và danh tính đích; DNS có thể trả IP đúng nhưng chứng chỉ chưa chắc khớp với tên được gọi.

## 4. Cluster DNS được triển khai ở đâu?

Trên nhiều cluster, **CoreDNS** là dịch vụ DNS nội bộ được triển khai bằng Deployment và Service DNS, thường trong namespace `kube-system`. Service đó thường có tên `kube-dns` vì lý do tương thích, nhưng tên/cách cài đặt không nên được giả định cho mọi bản phân phối.

```mermaid
flowchart TB
    Client["Container trong Pod"]
    Resolver["/etc/resolv.conf\nnameserver, search, ndots"]
    DNS["Cluster DNS Service\nCoreDNS hoặc thành phần tương đương"]
    API["Kubernetes API\nService/EndpointSlice/Pod metadata"]
    Ext["Upstream DNS\ncho tên ngoài cluster"]
    Client --> Resolver --> DNS
    API -->|"Watch/reconcile theo plugin"| DNS
    DNS -->|"Forward khi phù hợp"| Ext
```

CoreDNS thường dùng plugin `kubernetes` để trả lời các record nội bộ của cluster, và có thể chuyển tiếp truy vấn bên ngoài qua upstream resolver. Trong một số môi trường, **NodeLocal DNSCache** nhận truy vấn trên từng node rồi chuyển tiếp/cache, giảm áp lực và độ trễ. Vì vậy địa chỉ `nameserver` trong Pod có thể là:

- ClusterIP của Service DNS.
- IP cục bộ do NodeLocal DNSCache quản lý.
- Một resolver khác khi `dnsPolicy`/`dnsConfig` được tùy chỉnh.

### 4.1. Không phải mọi lỗi DNS đều do CoreDNS

Tra cứu có thể thất bại vì:

1. Pod dùng `dnsPolicy` không phù hợp, trỏ sai nameserver.
2. Service đích chưa tồn tại hoặc namespace/tên bị viết nhầm.
3. NetworkPolicy egress chặn TCP/UDP 53 tới DNS.
4. CNI/network trên node bị lỗi, không kết nối được DNS Service/cache.
5. CoreDNS không Ready, bị quá tải hoặc lỗi cấu hình.
6. Upstream DNS không phản hồi (thường ảnh hưởng tên **ngoài cluster**, không nhất thiết mọi record nội bộ).
7. Client-side resolver/cache hoặc negative cache giữ kết quả cũ.

Phải xác định **tên nào không phân giải**, **Pod nào bị ảnh hưởng**, **namespace nào**, **DNS server nào** và **phản hồi là NXDOMAIN, timeout hay SERVFAIL** trước khi thay đổi control plane.

### 4.2. Đọc tài nguyên DNS theo quyền được cấp

```bash
kubectl get services -n kube-system
kubectl get deployments -n kube-system
kubectl get pods -n kube-system -o wide
```

Tìm thành phần DNS thực tế dựa trên tài nguyên có trong cụm. Chỉ sau khi đã xác định đúng DNS Deployment/Service và được quyền xem, mới đọc `describe`/logs của nó. Không tự restart CoreDNS hay xóa Pod DNS của production vì một ứng dụng gọi sai FQDN.

## 5. DNS record của các loại Service

### 5.1. ClusterIP Service thông thường

Với Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: inventory
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

Tên `inventory.shop.svc.cluster.local` thường có:

- **A record** cho IPv4 ClusterIP khi Service dùng IPv4.
- **AAAA record** cho IPv6 ClusterIP khi Service dùng IPv6.
- Có thể có cả hai họ địa chỉ nếu Service/cluster được cấu hình dual-stack tương ứng.

Điểm quan trọng: DNS của ClusterIP Service thường trả **ClusterIP**, **không** trả danh sách Pod IP. Service data plane xử lý việc chuyển traffic đến endpoint sau khi client kết nối.

### 5.2. Headless Service: không có ClusterIP

Headless Service khai báo:

```yaml
spec:
  clusterIP: None
  selector:
    app: inventory
```

Với headless Service **có selector**, DNS thường trả địa chỉ những **endpoint** tương ứng thay vì một ClusterIP. Điều này hữu ích khi client cần khám phá từng peer/Pod, ví dụ trong StatefulSet hoặc một hệ thống phân tán.

Tuy nhiên:

- Endpoint có thể không được công bố trong câu trả lời DNS nếu chưa đủ điều kiện Ready, tùy `publishNotReadyAddresses` và chính sách DNS.
- DNS response có thể chứa nhiều địa chỉ; ứng dụng phải tự quản lý cách kết nối/retry.
- DNS cache/TTL có thể giữ địa chỉ Pod đã bị thay thế.
- Headless **không tự áp một cơ chế load balancing kết nối kiểu ClusterIP** cho client.

### 5.3. `publishNotReadyAddresses` và peer discovery

Một số ứng dụng cần các Pod biết tên nhau **trước khi readiness probe đạt**. Khi đó, người vận hành có thể dùng:

```yaml
spec:
  clusterIP: None
  publishNotReadyAddresses: true
```

Trường này có thể làm các endpoint chưa Ready vẫn được công bố nhằm phục vụ peer discovery. Nó **không chữa** một liveness/readiness probe đang sai và không bảo đảm backend đã sẵn sàng xử lý HTTP.

Với Service frontend thông thường, bật tùy chọn này chỉ để hết lỗi DNS có thể khiến client cố kết nối đến Pod chưa khởi tạo xong. Phải dựa trên protocol và yêu cầu nghiệp vụ cụ thể.

### 5.4. ExternalName Service

Service loại `ExternalName` có thể khai báo:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: third-party-api
  namespace: shop
spec:
  type: ExternalName
  externalName: api.example.net
```

Với DNS cluster thông thường, tên Service trong cluster được trả như một **CNAME** tới `api.example.net`. Nó **không** tạo một ClusterIP proxy, không tự tạo EndpointSlice backend từ Pod labels và không tự mở kết nối TCP tới đích.

Ứng dụng vẫn phải kết nối tới hostname đích theo DNS, network policies, TLS/certificate/SNI và firewall tương ứng. Cần đặc biệt cẩn trọng khi dùng ExternalName cho HTTP/TLS vì tên Service được client gọi có thể khác hostname mà backend mong đợi.

### 5.5. Bảng so sánh nhanh

| Loại Service | Tên DNS thường trỏ tới | Chọn backend thế nào? | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| ClusterIP có selector | ClusterIP A/AAAA | EndpointSlice do controller quản lý; data plane chọn backend | Selector, Ready endpoints, cổng, proxy |
| Headless có selector | Địa chỉ endpoint/Pod A/AAAA khi đủ điều kiện | DNS discovery; client xử lý địa chỉ | Readiness, TTL, peer discovery, client retry |
| ExternalName | CNAME tới hostname được khai báo | Không có ClusterIP/Pod backend selector thông thường | External DNS, SNI/TLS, network egress |
| Service không selector | Có thể là ClusterIP hoặc headless tùy spec | EndpointSlice riêng do người/controller khác quản lý nếu cần | Không kỳ vọng label Pod tự sinh backend |

DNS record là một phần của **discovery**, không thay thế kiểm tra readiness/endpoints hoặc chính sách mạng.

## 6. SRV record và named Service ports

DNS không chỉ có A/AAAA. Với Service có cổng được **đặt tên**, Kubernetes DNS có thể cung cấp **SRV records** để client khám phá hostname và port cho một dịch vụ/protocol.

Ví dụ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: database
  namespace: data
spec:
  selector:
    app: database
  ports:
    - name: postgres
      protocol: TCP
      port: 5432
      targetPort: 5432
```

Tên truy vấn SRV tương ứng trong cluster domain mặc định:

```text
_postgres._tcp.database.data.svc.cluster.local
```

Với ClusterIP Service, kết quả SRV thường trỏ tới hostname Service cùng cổng `5432`. Với headless Service có selector và hostname được định danh phù hợp, SRV record có thể trỏ tới tên các Pod/backend cùng port, giúp ứng dụng khám phá peer theo giao thức.

**Quy tắc:** Đừng tự giả định `_postgres._tcp` tồn tại nếu Service port không mang `name: postgres` hoặc không khai báo protocol tương ứng. Dùng một công cụ hỗ trợ SRV query (ví dụ `dig -t SRV` hoặc `nslookup -type=SRV` nếu bản cài hỗ trợ); BusyBox `nslookup` có thể không hỗ trợ đầy đủ các tùy chọn trên mọi image.

## 7. DNS theo Pod hostname, subdomain và StatefulSet

Ngoài tên Service, Kubernetes có cơ chế đặt hostname và subdomain cho Pod.

### 7.1. `hostname` và `subdomain`

Pod có thể khai báo:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: database-0
  namespace: data
spec:
  hostname: database-0
  subdomain: database-headless
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
```

Đây là manifest **minh họa**, chưa có Service/Storage/config của database. Khi tồn tại headless Service phù hợp tên `database-headless` ở namespace `data` và các điều kiện DNS readiness được đáp ứng, một record có thể được tạo theo mẫu:

```text
database-0.database-headless.data.svc.cluster.local
└────────┘ └────────────────┘ └──┘ └─┘ └───────────┘
 hostname      subdomain         NS   svc  domain
```

Đừng coi tên Pod `database-0` tự động tạo record theo cú pháp trên nếu **không có headless Service** và cấu hình hostname/subdomain tương ứng.

### 7.2. StatefulSet và danh tính ổn định

StatefulSet thường kết hợp:

- `spec.serviceName` trỏ tới một **headless Service**.
- Pod có tên ordinal ổn định như `db-0`, `db-1`.
- DNS peer dạng `db-0.db-headless.data.svc.cluster.local` khi cấu hình/điều kiện phù hợp.
- PVC theo ordinal, độc lập với việc Pod IP có thể thay đổi khi reschedule.

Pod có tên/danh tính ổn định **không đồng nghĩa Pod IP bất biến**. DNS peer discovery giúp kết nối theo tên sau khi endpoint được cập nhật, nhưng ứng dụng cần xử lý DNS cache, reconnect và failover.

### 7.3. Pod IP-based DNS: không nên phụ thuộc nếu không cần

Một số cluster DNS cũng hỗ trợ các tên theo **Pod IP biến đổi thành ký tự gạch ngang**, ví dụ theo nhánh `pod.<cluster-domain>`. Tuy nhiên phạm vi record, định dạng và tùy chọn plugin phụ thuộc triển khai DNS; một số kiểu record theo Pod không được bật mặc định.

Đối với ứng dụng thông thường, hãy ưu tiên **Service DNS**. Đối với stateful peer discovery, ưu tiên danh tính được StatefulSet/headless Service thiết kế rõ, thay vì xây URL từ Pod IP rồi hy vọng record tồn tại mãi.

## 8. `dnsPolicy`, `dnsConfig` và Pod dùng `hostNetwork`

DNS của Pod còn phụ thuộc chính sách khai báo trong `spec.dnsPolicy`.

| `dnsPolicy` | Ý nghĩa chính | Cẩn trọng |
| --- | --- | --- |
| `ClusterFirst` | Ưu tiên DNS của cluster cho tên nội bộ, chuyển tiếp tên ngoài khi phù hợp | Thường là mặc định; hostNetwork có ngoại lệ cần quan tâm |
| `ClusterFirstWithHostNet` | Dùng DNS cluster cho Pod có `hostNetwork: true` | Hữu ích khi Pod cần hostNetwork nhưng vẫn cần Service discovery |
| `Default` | Kế thừa cấu hình resolver của node theo kubelet | Node DNS có thể không tìm được tên Service ngắn/cluster |
| `None` | Không lấy cấu hình DNS nền; chỉ dựa vào `dnsConfig` | Phải tự cấu hình nameservers/search/options đúng, dễ gây lỗi |

```yaml
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
```

Ví dụ này minh họa lựa chọn DNS cho một Pod hostNetwork; **không** khuyến khích bật `hostNetwork` cho workload chỉ vì gặp lỗi DNS. HostNetwork ảnh hưởng networking/security, xung đột cổng và khả năng quan sát.

### 8.1. Cấu hình DNS bổ sung

Khi cần điều chỉnh một Pod cụ thể:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: custom-dns-example
  namespace: shop
spec:
  dnsPolicy: ClusterFirst
  dnsConfig:
    options:
      - name: ndots
        value: "2"
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
```

Đây là **ví dụ thiết lập `ndots`**, không phải mặc định cần áp trên mọi ứng dụng. Việc bổ sung `dnsConfig.options` có thể ảnh hưởng các thư viện resolver và lượng query, nên phải thử cả truy cập cùng namespace, khác namespace, external domain và TLS sau khi sửa.

Nếu muốn `dnsPolicy: None`, cần thiết lập `dnsConfig.nameservers` và các tùy chọn phù hợp; không bỏ trống rồi kỳ vọng DNS Service tự xuất hiện.

### 8.2. Vì sao chỉnh `/etc/resolv.conf` trong container không bền?

File resolver được tạo/quản lý bởi kubelet và runtime theo Pod spec/chính sách. Sửa tạm file trong container (nếu có quyền) không phải cách thay đổi **desired state**: khi Pod bị tạo lại, cấu hình có thể quay về trạng thái do Pod template quyết định.

Sửa đúng `spec.dnsPolicy`/`spec.dnsConfig` trong Deployment/StatefulSet/Job template hoặc cấu hình cluster theo thẩm quyền; đồng thời cập nhật nguồn GitOps/Helm/Operator.

## 9. Caching, TTL và hành vi resolver của ứng dụng

Ngay cả khi CoreDNS và EndpointSlice đều cập nhật, client chưa chắc hỏi DNS lại cho **mỗi** kết nối:

- Resolver ở hệ điều hành/thư viện có thể cache kết quả dương hoặc âm (NXDOMAIN).
- Java, Go, glibc, musl, runtime HTTP client và service discovery libraries có chính sách lookup/cache khác nhau.
- Ứng dụng có thể giữ kết nối HTTP keep-alive hoặc connection pool, không cần resolve lại khi connection còn sống.
- DNS server/cache có TTL và policy riêng; headless endpoint IP có thể cũ trong khoảng TTL.
- Một bản ghi bị thay đổi không có nghĩa connection đang mở bị di chuyển sang backend mới.

### 9.1. Đọc một kết quả DNS đúng thời điểm

Các bước:

1. Kiểm tra Service/EndpointSlice hiện tại.
2. Hỏi DNS từ **chính namespace và Pod đang lỗi**, không chỉ từ laptop.
3. So query tên ngắn, tên có namespace và FQDN.
4. Đọc `/etc/resolv.conf`.
5. Nếu DNS hiện đúng nhưng ứng dụng vẫn gọi IP cũ, kiểm tra DNS cache, connection pool và vòng đời ứng dụng.

**Một kết quả `nslookup` thành công không chứng minh resolver thực tế của ứng dụng đã bỏ cache cũ.** Ngược lại, một công cụ `nslookup` tối giản có thể thực hiện lookup khác với `getaddrinfo` được ứng dụng sử dụng; kết luận cần đối chiếu với kết nối thật.

### 9.2. Dual-stack và A/AAAA

Trên cluster IPv4/IPv6 dual-stack, Service có thể công bố địa chỉ thuộc một hoặc hai IP families. Client có thể thử AAAA rồi A hoặc ngược lại theo resolver/runtime; NetworkPolicy và CNI cũng phải hỗ trợ IP family mà kết nối thực sự chọn.

Nếu DNS trả cả A và AAAA nhưng chỉ một family có đường mạng hoạt động, triệu chứng có thể là **kết nối chậm hoặc intermittent**, không phải Service selector sai. Đọc `Service.spec.ipFamilies`/`clusterIPs` và chính sách network trước khi chỉnh DNS.

## 10. Lab — Hai namespace có Service cùng tên

Mục tiêu lab: thấy rõ tên `echo` được phân giải theo namespace của **Pod client**, còn `echo.dns-lab-server` hướng tới namespace **khác**.

### 10.1. Phạm vi và điều kiện

Bài lab dùng:

- Namespace `dns-lab-server`: một Deployment `echo` và Service `echo`, trả chuỗi `from=dns-lab-server`.
- Namespace `dns-lab-client`: một Deployment `echo` và Service `echo` riêng, trả chuỗi `from=dns-lab-client`.
- Pod `dns-client` ở namespace `dns-lab-client` để thử lookup và HTTP.

Cả hai backend dùng BusyBox `httpd` đơn giản ở port 8080. Không có database, Secret, PVC, hostPath hoặc quyền truy cập node. Image `busybox:1.36` là ví dụ lab; kiểm tra registry/kiến trúc/phần mềm được phê duyệt trước khi sử dụng.

Xác minh đúng cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl auth can-i create deployments.apps -n default
kubectl auth can-i create services -n default
```

**Quan trọng:** Hai namespace dưới đây phải **chưa được nhóm khác sử dụng**. Kiểm tra trước khi tạo:

```bash
kubectl get namespace dns-lab-server
kubectl get namespace dns-lab-client
```

Khi `NotFound` và được cấp quyền, tạo namespace của **riêng bạn**:

```bash
kubectl create namespace dns-lab-server
kubectl create namespace dns-lab-client
```

Nếu tên đã tồn tại, dùng tên lab duy nhất khác, rồi sửa **tất cả tên namespace trong manifest/lệnh**. Không tái sử dụng hoặc xóa namespace thuộc người khác.

### 10.2. Tạo manifest đa tài nguyên

Tạo file `dns-namespace-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo
  namespace: dns-lab-server
  labels:
    app: echo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: echo
  template:
    metadata:
      labels:
        app: echo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: httpd
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www
              printf 'from=dns-lab-server\n' > /www/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            tcpSocket:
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
  name: echo
  namespace: dns-lab-server
spec:
  type: ClusterIP
  selector:
    app: echo
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: echo
  namespace: dns-lab-client
  labels:
    app: echo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: echo
  template:
    metadata:
      labels:
        app: echo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: httpd
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www
              printf 'from=dns-lab-client\n' > /www/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            tcpSocket:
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
  name: echo
  namespace: dns-lab-client
spec:
  type: ClusterIP
  selector:
    app: echo
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: dns-client
  namespace: dns-lab-client
  labels:
    app: dns-client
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

Hai Service cùng tên `echo` **không xung đột** vì nằm ở namespace khác nhau. Cả hai Deployment có selector `app=echo`, nhưng Service chỉ tìm Pod phù hợp **trong namespace của chính nó**, không trộn Pod của hai namespace.

### 10.3. Kiểm tra và áp dụng

**Tạo namespace trước** như mục 10.1, rồi mới chạy server dry-run cho các tài nguyên nằm trong namespace ấy:

```bash
kubectl apply --dry-run=server -f dns-namespace-demo.yaml
kubectl apply -f dns-namespace-demo.yaml

kubectl rollout status deployment/echo \
  -n dns-lab-server --timeout=180s
kubectl rollout status deployment/echo \
  -n dns-lab-client --timeout=180s

kubectl wait --for=condition=Ready pod/dns-client \
  -n dns-lab-client --timeout=120s

kubectl get services,pods -n dns-lab-server -o wide
kubectl get services,pods -n dns-lab-client -o wide
```

**Đừng áp tiếp nếu một Deployment không Ready:** kiểm tra `describe pod`, image pull, resource quota, CNI và Events. Một kết quả HTTP lỗi khi backend chưa Ready chưa phải minh chứng về phạm vi DNS.

### 10.4. Đọc resolver của Pod client

```bash
kubectl exec -n dns-lab-client dns-client -- \
  cat /etc/resolv.conf
```

Tìm:

```text
search dns-lab-client.svc.cluster.local svc.cluster.local cluster.local ...
options ndots:5
```

Các dòng trên là **ví dụ** cho cluster domain mặc định. Nếu domain thật khác `cluster.local`, thay bằng phần hậu tố thật ở các truy vấn FQDN dưới đây.

Trong namespace `dns-lab-client`, tên ngắn `echo` được mở rộng theo search path để tìm:

```text
echo.dns-lab-client.svc.<cluster-domain>
```

### 10.5. Gọi tên ngắn: phải đến Service cùng namespace

```bash
kubectl exec -n dns-lab-client dns-client -- \
  wget -T 5 -qO- http://echo:8080/
```

Kỳ vọng khi backend đã Ready:

```text
from=dns-lab-client
```

Kết quả này chứng minh lời gọi qua tên ngắn của Pod client đã đi đến **Service ở namespace hiện tại**. Nó **không** tìm tất cả Service tên `echo` và cũng không tự ưu tiên namespace `dns-lab-server` chỉ vì namespace đó có từ “server”.

### 10.6. Gọi tên có namespace: phải đến backend khác

```bash
kubectl exec -n dns-lab-client dns-client -- \
  wget -T 5 -qO- http://echo.dns-lab-server:8080/
```

Kỳ vọng:

```text
from=dns-lab-server
```

Tên `echo.dns-lab-server` được resolver mở rộng theo search domains tới Service thuộc namespace `dns-lab-server`. Đây là điểm khác biệt chính của bài.

Thử FQDN với cluster domain mặc định:

```bash
kubectl exec -n dns-lab-client dns-client -- \
  wget -T 5 -qO- http://echo.dns-lab-server.svc.cluster.local:8080/
```

Nếu cluster dùng domain tùy chỉnh, thay `cluster.local` bằng domain thực. FQDN giúp xác định namespace và nhánh `svc` rõ ràng.

### 10.7. So DNS lookup với kết nối HTTP

```bash
kubectl exec -n dns-lab-client dns-client -- \
  nslookup echo

kubectl exec -n dns-lab-client dns-client -- \
  nslookup echo.dns-lab-server.svc.cluster.local

kubectl get svc echo -n dns-lab-client -o wide
kubectl get svc echo -n dns-lab-server -o wide
```

So địa chỉ trả về với `CLUSTER-IP` của **từng Service**. Với ClusterIP Service IPv4, thường là IP của Service, không phải Pod IP.

**Chú ý:** BusyBox `nslookup` và `wget` không nhất thiết gọi cùng một đường API resolver hoặc thực hiện search expansion giống nhau trên mọi image. Nếu `nslookup echo` có output khác kỳ vọng nhưng `wget http://echo:8080` thành công, hãy kiểm tra khả năng và cách sử dụng của công cụ, `/etc/resolv.conf` và DNS query thực tế trước khi kết luận DNS hỏng.

### 10.8. Một namespace không tồn tại sẽ ra sao?

Chỉ dùng tên không nhạy cảm trong lab:

```bash
kubectl exec -n dns-lab-client dns-client -- \
  nslookup echo.namespace-khong-ton-tai.svc.cluster.local
```

Nếu cluster domain là `cluster.local`, tên này thường không có DNS record và có thể trả **NXDOMAIN**. Nếu domain khác, thay cho đúng. Tùy resolver/search domains, công cụ cũng có thể thử các tên bổ sung; điều cần rút ra là Kubernetes **không tìm Service `echo` ở một namespace khác** khi namespace được chỉ định không tồn tại.

### 10.9. Thử DNS vẫn đúng khi không có backend

Để phân biệt DNS discovery và khả năng phục vụ, tùy chọn **chỉ trên Deployment lab**:

```bash
kubectl scale deployment/echo -n dns-lab-server --replicas=0

kubectl get pods -n dns-lab-server
kubectl get endpointslices -n dns-lab-server \
  -l kubernetes.io/service-name=echo -o yaml

kubectl exec -n dns-lab-client dns-client -- \
  nslookup echo.dns-lab-server.svc.cluster.local
```

Với ClusterIP Service, DNS vẫn có thể trả **ClusterIP** mặc dù không còn backend usable. Khi gọi HTTP:

```bash
kubectl exec -n dns-lab-client dns-client -- \
  wget -T 5 -qO- http://echo.dns-lab-server:8080/
```

lệnh dự kiến **thất bại hoặc timeout**, tùy data plane. Đây **không** nhất thiết là lỗi DNS.

Khôi phục ngay:

```bash
kubectl scale deployment/echo -n dns-lab-server --replicas=1
kubectl rollout status deployment/echo \
  -n dns-lab-server --timeout=180s

kubectl exec -n dns-lab-client dns-client -- \
  wget -T 5 -qO- http://echo.dns-lab-server:8080/
```

**Không lặp lại thử nghiệm này trên Service production**, vì scale về 0 làm gián đoạn dịch vụ.

### 10.10. Dọn đúng phạm vi

```bash
kubectl delete -f dns-namespace-demo.yaml

# CHỈ xóa hai namespace nếu do bạn tạo riêng và không còn dữ liệu cần giữ.
kubectl delete namespace dns-lab-server
kubectl delete namespace dns-lab-client
```

Không xóa namespace đang dùng chung hoặc có Pod/PVC/Secret khác. Nếu trước lab bạn phải dùng tên namespace khác, thay tương ứng trong manifest và các lệnh cleanup; không xóa nhầm namespace có tên giống ví dụ.

## 11. Quy trình chẩn đoán lỗi DNS trong cluster

Hãy bắt đầu từ **Pod client đang bị lỗi**, vì DNS resolver phụ thuộc namespace, `dnsPolicy`, node và ứng dụng.

### Bước 1 — Ghi rõ tên đang truy vấn và namespace thực

```bash
kubectl config current-context
kubectl get pod CLIENT_POD -n CLIENT_NAMESPACE -o wide
kubectl exec -n CLIENT_NAMESPACE CLIENT_POD -- \
  cat /etc/resolv.conf
```

Ghi lại:

- Client Pod thuộc namespace nào?
- Pod dùng `dnsPolicy` nào, có `hostNetwork` không?
- Tên app gọi là `api`, `api.backend` hay FQDN?
- `search` và `ndots` thực tế như thế nào?
- `nameserver` nào đang được dùng?

**Không debug bằng cách chỉ chạy `nslookup` trên máy laptop**, vì laptop không nhất thiết thuộc cluster DNS hoặc namespace đó.

### Bước 2 — Xác nhận Service đích tồn tại

```bash
kubectl get svc SERVICE_NAME -n TARGET_NAMESPACE -o yaml
kubectl describe svc SERVICE_NAME -n TARGET_NAMESPACE
```

Kiểm tra Service name, namespace, type, `clusterIP/clusterIPs`, cổng, `targetPort`, selector và traffic policy. Nếu không có object Service tương ứng, CoreDNS không thể tạo record nội bộ của Service chưa tồn tại.

### Bước 3 — Phân biệt NXDOMAIN, timeout và SERVFAIL

| Phản hồi | Ý nghĩa thường gặp | Hướng điều tra |
| --- | --- | --- |
| **NXDOMAIN** | Tên DNS được hỏi không tồn tại theo resolver | Kiểm tra chính tả, namespace, cluster domain, search suffix và Service tồn tại |
| **SERVFAIL** | DNS server không xử lý được truy vấn theo trạng thái hiện tại | Kiểm tra CoreDNS/upstream, logs, CNI/Service DNS, cấu hình |
| **Timeout/no servers could be reached** | Client không nhận được phản hồi DNS trong hạn | Kiểm tra `nameserver`, egress NetworkPolicy, TCP/UDP 53, DNS Service/NodeLocal cache |
| Có **A/AAAA record** | Một địa chỉ được trả về | Tiếp tục kiểm tra Service backend, routing, port và policy |
| Có **CNAME** | Tên cần truy vấn tiếp theo hoặc resolver sẽ giải theo chain | Kiểm tra ExternalName, external DNS và TLS hostname |

Đừng coi mọi trường hợp `wget: bad address` là NXDOMAIN. Thông điệp từ client có thể gộp lỗi timeout, resolver không phản hồi hoặc tên không tồn tại. Cần so output công cụ DNS với `/etc/resolv.conf` và Service spec.

### Bước 4 — Kiểm tra EndpointSlice và readiness nếu DNS đã có kết quả

```bash
kubectl get pods -n TARGET_NAMESPACE -o wide --show-labels
kubectl get endpointslices -n TARGET_NAMESPACE \
  -l kubernetes.io/service-name=SERVICE_NAME -o yaml
```

Với ClusterIP có selector, DNS có thể đúng khi EndpointSlice rỗng. Đọc:

- `Service.spec.selector` và labels của Pod cùng namespace.
- `EndpointSlice.endpoints[].addresses`, `targetRef` và `conditions.ready`.
- Pod readiness, `terminating` và `publishNotReadyAddresses` nếu có.
- Backend port đã resolve từ `targetPort`.

Nếu Pod không Ready, sửa ứng dụng/readiness; đừng bật `publishNotReadyAddresses` tùy tiện cho Service web để “có DNS”.

### Bước 5 — Phân biệt DNS lỗi và NetworkPolicy/data plane lỗi

Một kết quả như:

```text
nslookup api.backend.svc.cluster.local  -> 10.96.10.20
wget http://api.backend:8080/          -> timeout
```

**Chưa chứng minh DNS sai.** Các nguyên nhân có thể là Service không có Ready endpoint, port mapping sai, CNI/kube-proxy/eBPF lỗi, NetworkPolicy chặn hoặc ứng dụng không listen.

Kiểm tra theo quyền:

```bash
kubectl get networkpolicies -n CLIENT_NAMESPACE
kubectl get networkpolicies -n TARGET_NAMESPACE
kubectl get pods -n TARGET_NAMESPACE -o wide
kubectl describe pod BACKEND_POD -n TARGET_NAMESPACE
```

Nếu một Policy chặn egress TCP/UDP 53, **DNS query** có thể không đi được. Nếu DNS query được phép nhưng ingress vào backend bị chặn, **DNS thành công mà HTTP thất bại**. Không xóa NetworkPolicy production để “chứng minh” giả thuyết; dùng change procedure có phê duyệt.

### Bước 6 — Xác định phạm vi sự cố

| Phạm vi | Khả năng cần ưu tiên |
| --- | --- |
| Chỉ một Pod lỗi, Pod khác cùng namespace không lỗi | `dnsPolicy`/`dnsConfig`, resolver/app cache, Pod/node cụ thể |
| Mọi Pod trong một namespace gọi tên ngắn sai | Search path/nhầm namespace, Service name collision, cấu hình Pod template chung |
| Pod trên một node thường timeout DNS | NodeLocal DNSCache, CNI/node networking, kubelet DNS config |
| Tên nội bộ được, tên Internet lỗi | Upstream/forwarder DNS, firewall, network egress |
| Tên FQDN đúng, tên ngắn sai | Search domains, `ndots`, resolver behavior và namespace |
| DNS ra ClusterIP nhưng TCP lỗi | Endpoints, Service data plane, app port, NetworkPolicy |
| Headless trả IP Pod cũ | EndpointSlice update, DNS TTL/cache, Pod readiness/termination |
| Chỉ ứng dụng Java/Go lỗi, `nslookup` thành công | Runtime DNS cache/resolver, connection pool, DNS timeout policy |

## 12. Những lỗi cấu hình dễ mắc

### 12.1. Viết cứng `cluster.local` trong mọi môi trường

**Sai lầm:** manifest môi trường A trỏ `api.backend.svc.cluster.local`, nhưng cluster B dùng domain khác.

**Cách xử lý:** Tách tên đích theo môi trường, đọc search path/cluster domain thực và dùng cấu hình triển khai phù hợp. Không giả định domain của cluster chỉ vì một tài liệu dùng `cluster.local` để ví dụ.

### 12.2. Gọi tên ngắn xuyên namespace

**Sai lầm:** Pod ở `frontend` gọi `database` nhưng Service thật nằm trong `data`; hoặc tệ hơn, `frontend` cũng có một Service `database` nhưng trỏ tới backend khác.

**Cách xử lý:** Ghi rõ `database.data` hoặc FQDN `database.data.svc.<cluster-domain>`, đồng thời dùng xác thực/ủy quyền của ứng dụng để tránh kết nối nhầm dữ liệu nhạy cảm.

### 12.3. Tưởng DNS là ranh giới bảo mật

**Sai lầm:** “Tên ngắn chỉ tìm cùng namespace nên không Pod nào có thể gọi Service của namespace khác.”

**Thực tế:** DNS chỉ giúp tìm tên. Quyền kết nối giữa namespaces được xác định bởi đường mạng, NetworkPolicy, service/mesh policy và ứng dụng. Một Pod vẫn có thể gọi FQDN của Service khác namespace khi policy cho phép.

### 12.4. Dùng `dnsPolicy: Default` nhưng kỳ vọng search path Kubernetes

**Sai lầm:** Một Pod kế thừa resolver node không có `<namespace>.svc.<cluster-domain>` nhưng ứng dụng vẫn gọi `http://api:8080`.

**Cách xử lý:** Kiểm tra Pod spec; dùng `ClusterFirst` hoặc DNS config phù hợp theo platform. Với `hostNetwork`, xem `ClusterFirstWithHostNet` thay vì sửa `/etc/resolv.conf` bằng tay.

### 12.5. Bật `publishNotReadyAddresses` để chữa Service HTTP lỗi

**Sai lầm:** Pod chưa Ready, sửa Service để DNS công bố endpoint chưa Ready và cho rằng ứng dụng đã sẵn sàng.

**Cách xử lý:** Chẩn đoán readiness probe, startup, cổng và dependency. Chỉ dùng publish-not-ready nếu ứng dụng thực sự cần peer discovery lúc khởi động.

### 12.6. Thay đổi `ndots` không đo thử

**Sai lầm:** Thấy nhiều DNS queries, chỉnh `ndots:1` trên toàn bộ workload để “tối ưu”, khiến một số tên nội bộ được tìm theo thứ tự khác.

**Cách xử lý:** Đo DNS QPS/latency và tra cứu thực tế; thử tên ngắn, tên có namespace, FQDN, external domain và TLS trong môi trường giống production trước khi rollout.

### 12.7. Đếm DNS record để kết luận có bao nhiêu backend

**Sai lầm:** ClusterIP Service trả một A record nên tưởng chỉ có một Pod backend, hoặc headless trả hai A records nên nghĩ chắc chắn chỉ có hai Pod.

**Cách xử lý:** Với ClusterIP, xem EndpointSlice; với headless, đối chiếu endpoint/Ready, TTL, cache và IP family. DNS response không phải snapshot tuyệt đối của tất cả workload.

### 12.8. Tin rằng `nslookup` thành công thì ứng dụng chắc chắn kết nối được

**Sai lầm:** Bỏ qua app port, mTLS, NetworkPolicy, endpoint readiness và DNS cache của runtime.

**Cách xử lý:** Thử request thật từ Pod đang lỗi; đọc cụ thể DNS response, TCP connect, TLS handshake, HTTP status và application logs.

## 13. Checklist vận hành DNS an toàn

- [ ] Đã xác nhận **đúng kubeconfig context** và namespace của cả client lẫn Service đích.
- [ ] Đã đọc `Service.metadata.name`, `metadata.namespace`, `type` và `clusterIP/clusterIPs`.
- [ ] Đã dùng đúng mẫu `<service>.<namespace>.svc.<cluster-domain>`; cluster domain không bị hardcode sai.
- [ ] Hiểu tên ngắn được mở rộng theo **namespace của Pod client**, không phải namespace “gần nhất” hoặc tự dò tất cả namespace.
- [ ] Đã kiểm tra `/etc/resolv.conf` với `nameserver`, `search` và `ndots` trong Pod đang lỗi.
- [ ] Đã kiểm tra `dnsPolicy`, `dnsConfig` và `hostNetwork` khi nghi cấu hình DNS khác mặc định.
- [ ] Phân biệt tên FQDN có đủ nhãn với tên DNS **tuyệt đối** có dấu chấm cuối.
- [ ] Đã thử cả DNS lookup và kết nối HTTP/TCP thực từ namespace phù hợp.
- [ ] Đã phân biệt ClusterIP A/AAAA, headless endpoint addresses, ExternalName CNAME và SRV record.
- [ ] Nếu có headless/StatefulSet, đã kiểm tra Pod hostname/subdomain, readiness và `publishNotReadyAddresses`.
- [ ] Khi DNS thành công nhưng kết nối thất bại, đã kiểm tra Service selector, EndpointSlice, Pod Ready, `targetPort` và traffic policy.
- [ ] Đã xem NetworkPolicy ingress/egress, TCP/UDP 53 và CNI/data plane khi liên quan.
- [ ] Đã đánh giá cache/TTL/connection pooling, không suy luận từ một snapshot `nslookup`.
- [ ] Không tự restart CoreDNS, xóa NetworkPolicy hay đổi cấu hình node khi chưa có bằng chứng và runbook.
- [ ] Thay đổi DNS config/Service name được kiểm thử với TLS, application resolver và source of truth GitOps/Helm.
- [ ] Có giám sát DNS failure rate, lookup latency, NXDOMAIN/SERVFAIL, DNS service availability và application-level errors.

## 14. Câu hỏi tự kiểm tra

1. Vì sao Pod IP có thể thay đổi nhưng một Service vẫn được gọi qua tên ổn định?
2. Tên FQDN thông thường của Service `api` ở namespace `orders` có dạng nào?
3. `cluster.local` có bắt buộc là cluster domain của mọi cluster không?
4. Pod trong namespace `frontend` gọi `api` thì resolver thường tìm Service ở namespace nào đầu tiên?
5. Nếu cả `frontend` và `orders` có Service tên `api`, `api` và `api.orders` khác nhau thế nào khi client ở `frontend`?
6. Vì sao `api.orders.svc.cluster.local` có thể vẫn chịu thử search suffix với `ndots:5`, và dấu chấm cuối giúp điều gì?
7. Ba trường `nameserver`, `search` và `ndots` trong `/etc/resolv.conf` có vai trò gì?
8. Với ClusterIP Service, bản ghi A thường trỏ tới ClusterIP hay từng Pod IP?
9. Với headless Service, DNS thường trả địa chỉ nào?
10. `ExternalName` là DNS alias hay một reverse proxy TCP đến backend?
11. `_http._tcp.api.orders.svc.cluster.local` là mẫu tên record gì? Khi nào có thể truy vấn?
12. Pod muốn có record dạng `db-0.db-headless.data.svc.cluster.local` cần những yếu tố nào?
13. `publishNotReadyAddresses: true` thường phục vụ nhu cầu gì, và rủi ro gì nếu dùng cho API thông thường?
14. `ClusterFirstWithHostNet` khác `ClusterFirst` về mục đích ở điểm nào?
15. Nếu `nslookup` một ClusterIP Service thành công nhưng `wget` timeout, nên kiểm tra những lớp nào?
16. Vì sao `nslookup` và DNS resolver thật của ứng dụng có thể cho cảm giác kết quả khác nhau?
17. Khi mọi Pod trên một node timeout DNS, NodeLocal DNSCache/CNI có đáng kiểm tra không?
18. Tại sao DNS chỉ tìm Service cùng namespace theo tên ngắn **không phải** cơ chế chặn truy cập namespace khác?
19. Nếu HPA/Deployment scale backend về 0, DNS của ClusterIP Service còn có thể trả kết quả không?
20. Sau khi sửa `dnsPolicy`/`dnsConfig` của Deployment bằng `kubectl`, vì sao phải sửa luôn cấu hình nguồn GitOps/Helm?

**Gợi ý trả lời:** (1) Service giữ tên/ClusterIP trong khi EndpointSlice cập nhật Pod IP; (2) `api.orders.svc.<cluster-domain>`; (3) không; (4) `frontend`; (5) tên ngắn tới frontend còn tên có namespace tìm orders nhờ search path; (6) bốn dấu chấm thấp hơn ndots 5 nên có thể search-first, dấu chấm cuối làm tên tuyệt đối; (7) DNS server, các suffix tìm kiếm, số chấm xác định thứ tự tra cứu; (8) ClusterIP; (9) địa chỉ endpoint/Pod; (10) DNS CNAME, không tự proxy; (11) SRV cho named port/protocol tương ứng; (12) hostname/subdomain, headless Service và điều kiện công bố endpoint; (13) peer discovery trước Ready, rủi ro gửi traffic tới Pod chưa sẵn sàng; (14) dùng cluster DNS cho hostNetwork Pod; (15) endpoints, Pod Ready, targetPort, NetworkPolicy, CNI/proxy, app; (16) cache, thư viện resolver, search behavior và kết nối cũ; (17) có; (18) network/policy mới kiểm soát traffic; (19) có, ClusterIP DNS độc lập số backend; (20) tránh hệ thống quản lý desired state áp lại cấu hình cũ.

## Tổng kết

**DNS trong Kubernetes là cơ chế tìm tên, không phải cơ chế bảo đảm backend đang hoạt động.** Service thường được gọi bằng `<service>.<namespace>.svc.<cluster-domain>`; tên ngắn như `api` hoạt động nhờ **DNS search domains của Pod client**, nên có thể trả về những Service khác nhau khi Pod nằm ở các namespace khác nhau. `/etc/resolv.conf` và `ndots` giải thích tại sao một tên nhìn đầy đủ vẫn có thể phát sinh thêm lượt tra cứu; dấu chấm cuối giúp chỉ định tên DNS tuyệt đối khi client hỗ trợ.

Với **ClusterIP Service**, DNS thường trả ClusterIP còn EndpointSlice/data plane quyết định backend. Với **headless Service**, DNS có thể trả địa chỉ endpoint trực tiếp; với **ExternalName**, DNS trả CNAME. Trường hợp StatefulSet/peer discovery, Pod hostname/subdomain, readiness và `publishNotReadyAddresses` phải được thiết kế theo giao thức của ứng dụng.

Khi gặp sự cố, hãy đi theo chuỗi **xác minh namespace và tên → đọc `/etc/resolv.conf` → hỏi DNS từ Pod đang lỗi → kiểm tra Service và EndpointSlice → test HTTP/TCP → xem NetworkPolicy/CNI/cache/ứng dụng**. Sửa đúng lớp nguyên nhân và đồng bộ lại nguồn trạng thái mong muốn sẽ giúp vận hành dịch vụ ổn định mà không phải can thiệp nguy hiểm vào hạ tầng DNS toàn cluster.

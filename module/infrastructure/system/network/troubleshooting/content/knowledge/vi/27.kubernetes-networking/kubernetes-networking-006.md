# Chẩn đoán DNS Service, namespace, search path và cấu hình CoreDNS

Một Pod tên `checkout-7d9` trong namespace `shop` kết nối được `http://orders:8080`, nhưng một Pod khác trong namespace `payments` lại báo `no such host` khi gọi cùng tên `orders`. Trên node, kỹ thuật viên thử `nslookup orders` thấy kết quả khác Pod rồi kết luận CoreDNS lỗi. Thực tế, **tên ngắn** `orders` thường được mở rộng theo **search domains của namespace mà Pod đang chạy**: `orders.shop.svc.cluster.local` khác `orders.payments.svc.cluster.local`. Cũng có thể Pod đang dùng `dnsPolicy: Default`, bị NetworkPolicy chặn UDP/TCP 53, hoặc CoreDNS đang trả SERVFAIL vì truy cập Kubernetes API gặp sự cố. Cần phân biệt các giả thuyết này bằng phép thử có đối chứng.

Tình huống khác: `nslookup orders.shop.svc.cluster.local` trả đúng ClusterIP, nhưng `curl` tới Service vẫn timeout. Khi đó DNS **đã trả địa chỉ**, còn nguyên nhân có thể nằm ở Service port/targetPort, EndpointSlice chưa có backend sẵn sàng, kube-proxy hoặc dataplane eBPF, NetworkPolicy, TCP, TLS hay ứng dụng. **Resolve được tên không đồng nghĩa Service phục vụ được request.**

Bài thuộc chương **Kubernetes** trong module `NETWORK_TROUBLESHOOTING`. Mục tiêu module là rèn tư duy chẩn đoán sự cố mạng từ triệu chứng/phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS, HTTP; sử dụng công cụ đo đạc, log và packet capture để tìm nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán. Trọng tâm ở đây là **DNS cho Kubernetes Service, namespace, search path trong Pod và cấu hình CoreDNS**, kèm các ranh giới liên quan trực tiếp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích đường đi từ tên Service ở ứng dụng, resolver trong Pod, DNS Service/NodeLocal cache, CoreDNS đến bản ghi Kubernetes.
2. Đặt tên Service đúng với namespace và cluster domain, phân biệt tên ngắn, tên có namespace và FQDN kết thúc bằng dấu chấm.
3. Đọc `/etc/resolv.conf` của **đúng Pod** và diễn giải `nameserver`, `search`, `options ndots`.
4. Dùng `kubectl get/describe` để đối chiếu Service, ClusterIP, EndpointSlice, port/targetPort và trạng thái backend.
5. Phân biệt Service thường, headless Service, ExternalName và các bản ghi A/AAAA/SRV khi áp dụng.
6. Hiểu `dnsPolicy: ClusterFirst`, `Default`, `None`, `ClusterFirstWithHostNet`, `dnsConfig` và tác động của `hostNetwork`.
7. Kiểm tra `kube-dns` Service, các Pod/CoreDNS deployment, Corefile plugins, cache và forwarding theo cấu hình thật.
8. Nhận biết NodeLocal DNSCache, NetworkPolicy, CNI và khác biệt giữa DNS UDP/53, TCP/53 hoặc DNS qua resolver ứng dụng.
9. Phân biệt NXDOMAIN, NOERROR/NODATA, SERVFAIL, REFUSED, timeout và phản hồi sai namespace.
10. Thiết kế ma trận thử nghiệm trong cùng Pod, khác namespace, FQDN, DNS server chỉ định và thời điểm lỗi.
11. Ghép DNS evidence với TCP/TLS/HTTP và request ID, không quy lỗi sau DNS thành CoreDNS.
12. Viết kết luận đúng phạm vi, không sửa Corefile, flush cache, restart Pod/CoreDNS hay nới NetworkPolicy khi chưa có bằng chứng và owner phê duyệt.

> **Dữ liệu và an toàn:** Các tên `orders`, `shop`, `payments`, `cluster.local`, địa chỉ trong `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và các ClusterIP/PodIP bên dưới chỉ là ví dụ. **Cluster domain không luôn là `cluster.local`**; phải xác minh trên cluster thật. Các lệnh minh họa chủ yếu chỉ đọc, nhưng `kubectl exec` và DNS/HTTP probes vẫn phát request; chỉ làm trong phạm vi được cấp quyền. Không tạo debug Pod, `kubectl debug`, rollout restart CoreDNS, sửa ConfigMap, đổi policy hoặc xóa cache/Pod tùy tiện để “thử lỗi”. Corefile, Service names và query logs có thể nhạy cảm; giới hạn quyền và làm sạch trước khi chia sẻ.

---

## 2. Bản đồ đường phân giải tên trong Kubernetes

Một request từ Pod tới Service nội bộ có thể đi qua các bước:

```text
App trong Pod payments/checkout
  |
  | orders.shop.svc.cluster.local:8080
  v
Resolver của ứng dụng (glibc/musl/Go/JVM, cache)
  |
  | Đọc /etc/resolv.conf trong Pod:
  | nameserver <DNS IP>
  | search payments.svc.cluster.local svc.cluster.local cluster.local ...
  | options ndots:5
  v
DNS server được cấu hình cho Pod
  | 
  +-- Có thể là Service kube-dns ClusterIP
  |      |
  |      +-- service load balancing tới CoreDNS Pod endpoint
  |
  +-- Hoặc NodeLocal DNSCache trên node
         |
         +-- Cache/forward tới CoreDNS hay upstream phù hợp
  |
  v
CoreDNS:
  kubernetes plugin -> records Service/EndpointSlice
  cache plugin -> positive/negative answers
  forward plugin -> các zone không được phục vụ nội bộ
  |
  v
DNS answer: A/AAAA/SRV/CNAME, hoặc lỗi
  |
  v
Ứng dụng chọn IP và kết nối tới Service
  |
  +-- Service dataplane / EndpointSlice -> backend Pod
  +-- NetworkPolicy, routing, TCP/UDP, TLS, HTTP
```

Đây là **mô hình phổ biến**, không phải sơ đồ cứng cho mọi cluster. Triển khai có thể dùng CoreDNS thay thế, NodeLocal DNSCache, cấu hình custom stub domains, CNI eBPF thay kube-proxy, service mesh hoặc DNS proxy riêng. Muốn chọn đúng điểm chẩn đoán phải hỏi: **Pod đang dùng nameserver nào, server ấy chạy ở đâu và Corefile thực tế xử lý zone nào?**

### 2.1. DNS Service và ứng dụng Service là hai Service khác nhau

Đừng nhầm:

- **DNS Service:** thường có tên `kube-dns` trong namespace `kube-system`, cung cấp endpoint DNS TCP/UDP 53 tới CoreDNS hoặc giải pháp tương ứng.
- **Ứng dụng Service:** ví dụ `orders` namespace `shop`, ClusterIP `10.96.120.15`, service port `8080`, chuyển traffic tới backend Pods.
- **CoreDNS Pods:** nơi chạy DNS server logic; có thể scale nhiều replicas.
- **Backend application Pods:** nơi thực sự xử lý HTTP/TCP của `orders`.

Một truy vấn A thành công với Service `orders` chứng minh **đường DNS trả record**, không chứng minh Service load balancing/EndpointSlice/ứng dụng backend hoạt động.

## 3. Kubernetes Service có tên DNS thế nào?

Với cluster domain phổ biến `cluster.local`, Service tên `orders` trong namespace `shop` thường có tên đầy đủ:

```text
orders.shop.svc.cluster.local
       |    |   |
       |    |   +-- cluster domain
       |    +------ service subdomain
       +----------- namespace
```

Cấu trúc tổng quát:

```text
<service-name>.<namespace>.svc.<cluster-domain>
```

Cần xác nhận đúng service namespace và tên, không lấy namespace của caller áp lên Service được gọi nếu Service nằm ở namespace khác.

Ví dụ trong cluster:

| Tên query | Ý định | Lưu ý |
|---|---|---|
| `orders` | Service cùng namespace với Pod | Phụ thuộc search path/dnsPolicy |
| `orders.shop` | Service `orders` thuộc namespace `shop` | Có thể được search domains mở rộng |
| `orders.shop.svc` | Tên đã có nhánh Service nhưng chưa có cluster domain | Vẫn có thể bị search expansion |
| `orders.shop.svc.cluster.local` | Dạng không có dấu chấm cuối | Với `ndots:5` vẫn có thể thử search trước |
| `orders.shop.svc.cluster.local.` | DNS absolute name | Dấu chấm cuối giúp hỏi đích xác tên trong DNS |
| `orders.payments.svc.cluster.local.` | Service `orders` trong namespace `payments` | Nếu không tồn tại, có thể NXDOMAIN |

Không dựa vào ví dụ để khẳng định cluster domain thật là `cluster.local`. Nó có thể là miền tùy chỉnh; khi đó cần điều chỉnh mọi ví dụ FQDN theo thực tế.

### 3.1. Namespace của Pod không phải namespace của Service

Khi Pod `checkout` chạy ở `payments`:

```text
Request "orders" from checkout/payments
  -> often orders.payments.svc.cluster.local

Request "orders.shop.svc.cluster.local."
  -> orders Service in shop namespace
```

Nếu namespace `payments` không có Service tên `orders`, tên ngắn có thể không resolve, trong khi tên FQDN cross-namespace resolve đúng. Nguyên nhân khi đó có thể là **cách đặt tên sai ngữ cảnh**, không phải CoreDNS down.

### 3.2. Namespace name không có nghĩa phân vùng mạng hoàn toàn

Namespace là phạm vi tên đối tượng Kubernetes, **không tự động là firewall**. Một Pod `payments` có thể resolve FQDN Service ở namespace `shop` dù NetworkPolicy chặn TCP tới backend. Khi đó DNS PASS, service connection FAIL — cần tách DNS scope khỏi policy egress/ingress.

## 4. Tên ngắn, tên đầy đủ và dấu chấm kết thúc

DNS search path cho phép resolver thử thêm các suffix vào tên tương đối. Với Kubernetes, tên `orders` thường được mở rộng thành Service FQDN của namespace caller. Điều này tiện nhưng dễ gây lỗi cross-namespace.

Một đối chứng tốt:

```sh
# Chạy BÊN TRONG Pod đã được cấp phép, nếu image có nslookup
nslookup orders
nslookup orders.shop.svc.cluster.local
nslookup orders.shop.svc.cluster.local.
```

Cách diễn giải:

- Chỉ `orders` lỗi, FQDN của `shop` PASS: kiểm tra namespace/search path và tên Service; chưa đủ gọi CoreDNS hỏng.
- Cả tên ngắn và FQDN đều fail: kiểm tra resolver config, DNS server, policy, CoreDNS zone và DNS rcode.
- FQDN query PASS nhưng HTTP Fail: chuyển sang Service dataplane/backend/TCP/HTTP.
- Có nhiều Service trùng tên ở namespaces khác nhau: tên ngắn có thể resolve **Service không mong đợi**. Tên FQDN loại bớt mơ hồ.

Khi cần loại hẳn DNS suffix search trong đối chứng, dùng **FQDN có dấu chấm cuối**. Lưu ý một số HTTP clients có quy tắc khác khi URL có trailing dot (Host/SNI/certificate); dấu chấm cuối nên được dùng trong **DNS query**, không tự thay URL production.

## 5. Đọc /etc/resolv.conf của đúng Pod

Đây là bằng chứng căn bản nhất về nameserver và search path mà nhiều resolver trong Pod đọc.

```bash
# Trên máy có kubectl và quyền exec vào Pod cụ thể:
kubectl exec -n payments checkout-7d9 -- cat /etc/resolv.conf
```

Ví dụ giả định:

```text
nameserver 10.96.0.10
search payments.svc.cluster.local svc.cluster.local cluster.local corp.example
options ndots:5
```

Giải thích:

- `nameserver 10.96.0.10`: địa chỉ resolver Pod sẽ truy vấn theo cấu hình này, có thể là DNS Service ClusterIP; không phải địa chỉ ứng dụng backend.
- `search payments.svc.cluster.local ...`: các suffix được thử với tên tương đối theo logic resolver.
- `options ndots:5`: ngưỡng số dấu chấm định hướng việc thử tên nguyên dạng trước hay sau search expansion với một số resolver.
- Suffix `corp.example` minh họa domain ngoài cluster do node/kubelet cấu hình, không phải thành phần cố định.

**Không tự suy một Pod khác có cùng file.** `dnsPolicy`, `dnsConfig`, `hostNetwork`, admission mutation và node nơi Pod chạy có thể làm nội dung khác.

### 5.1. Chạy cat có thể thất bại vì image tối giản

Distroless/scratch image có thể không có `cat`, `nslookup`, `sh` hoặc `dig`. Lỗi:

```text
exec: "cat": executable file not found in $PATH
```

**Không chứng minh DNS lỗi**; chỉ có nghĩa image thiếu executable. Có thể đọc spec Pod, app log/metrics hoặc nhờ owner sử dụng debug container đã được duyệt trong change window. `kubectl debug` tạo thay đổi tài nguyên/tiến trình, không phải lệnh chỉ đọc; đừng tự dùng để né hạn chế.

### 5.2. Đọc resolver config từ Pod không tự xác nhận ứng dụng dùng nó

Go/JVM/native library có thể dùng caching hoặc resolver implementation riêng; HTTP proxy hoặc service mesh DNS capture cũng có thể thay đường. `/etc/resolv.conf` chỉ cho biết **file cấu hình** ở một namespace; cần quan sát query thật, IP app chọn hoặc logs để xác nhận behavior.

## 6. ndots:5 — vì sao một tên có dấu chấm vẫn bị mở rộng?

Trong cấu hình thường gặp:

```text
options ndots:5
search payments.svc.cluster.local svc.cluster.local cluster.local
```

Một tên có số dấu chấm **ít hơn ngưỡng ndots** có thể bị thử với search suffix trước khi truy vấn như tên tuyệt đối. Ví dụ `api.partner.example` có **hai** dấu chấm, nên các query có thể được thử theo các dạng:

```text
api.partner.example.payments.svc.cluster.local
api.partner.example.svc.cluster.local
api.partner.example.cluster.local
api.partner.example
```

Đây là **minh họa logic search**, không phải đảm bảo chính xác thứ tự/số query của mọi libc, Go resolver, JVM, retries hoặc A/AAAA. DNS server có thể trả NXDOMAIN cho các biến thể nội bộ trước khi app nhận được IP public cuối cùng.

### 6.1. Vì sao ndots cao ảnh hưởng latency và QPS?

Nếu một ứng dụng gọi nhiều tên ngoài cluster, search expansion có thể tạo thêm DNS queries/cached negative entries, làm tăng QPS tới CoreDNS/NodeLocal cache, độ trễ ở điều kiện thiếu cache hoặc khi resolver retry. Cũng có thể người vận hành chỉ thấy `NXDOMAIN` của một biến thể suffix trong CoreDNS logs rồi gọi sai tên gốc đã thất bại — phải ghép **cả chuỗi truy vấn từ một request**, không kết luận từ một dòng.

### 6.2. Absolute FQDN giúp cô lập search path, không phải cách sửa mặc định

Trong phép thử DNS:

```sh
nslookup api.partner.example.
```

Dấu chấm cuối tránh suffix expansion theo nhiều resolver; từ đó phân biệt lỗi Search vs DNS upstream. Nhưng thay toàn bộ ứng dụng thành URL có trailing dot có thể ảnh hưởng TLS SNI/Host/certificate và behavior app; không làm thay đổi production config khi chưa có đánh giá.

### 6.3. Đừng tùy ý đặt ndots:1

Giảm `ndots` có thể thay query order, ảnh hưởng tên ngắn của Services và các ứng dụng khác, không tự sửa DNS policy hay CoreDNS health. Chỉ thay `dnsConfig.options` nếu đo được chi phí, hiểu client resolver và có owner phê duyệt/test regression.

## 7. Các câu hỏi tối thiểu trước khi đụng CoreDNS

Để tránh chẩn đoán mù, ghi:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| Pod thực | `checkout-7d9` | Đúng workload/Pod bị lỗi |
| Namespace caller | `payments` | Xác định search path |
| Namespace target | `shop` | Xác định Service FQDN |
| Service target | `orders` | Kiểm tra tên và UID |
| Cluster domain | `cluster.local` (chỉ ví dụ) | Không hardcode |
| Query type | A hoặc AAAA/SRV | So đúng câu hỏi |
| Tên ứng dụng hỏi | `orders` | Giữ nguyên raw input |
| DNS resolver IP | `10.96.0.10` hoặc NodeLocal | Xác định chặng đầu |
| dnsPolicy | `ClusterFirst` | Xác định resolver được cấu hình |
| Network | CNI, Node, NetworkPolicy | Khả năng tới DNS |
| Time/window | Timestamp, retries | Ghép CoreDNS logs/cache |
| Symptoms | NXDOMAIN / SERVFAIL / timeout / TCP refused | Phân tầng |

Nếu lỗi chỉ ở **một** Pod, phải so nó với Pod khỏe **cùng namespace và node** hoặc khác node có chủ đích; chỉ kiểm tra CoreDNS global ngay có thể bỏ sót Pod dnsPolicy, NetworkPolicy hoặc node-local issue.

## 8. Xác định Pod, namespace và các trường DNS trong PodSpec

Lệnh đọc-only:

```bash
# Đúng namespace; không dựa vào default namespace của kubectl context
kubectl get pod checkout-7d9 -n payments -o wide

# Spec và trạng thái, chú ý những trường liên quan DNS/hostNetwork
kubectl get pod checkout-7d9 -n payments -o yaml

# Nếu namespace target không chắc, liệt kê có giới hạn theo tên
kubectl get svc -n shop
kubectl get svc orders -n shop -o wide
```

Trong PodSpec, xem:

```yaml
spec:
  dnsPolicy: ClusterFirst
  hostNetwork: false
  dnsConfig: null
```

Đây là minh họa, không phải toàn bộ manifest triển khai. Nếu YAML thực không có trường do defaulting, API có thể điền giá trị hiệu lực theo version; đọc object và logic thật của cluster.

### 8.1. kubectl context có thể chỉ tới cluster khác

Một lỗi nguy hiểm trong thao tác điều tra là dùng `kubectl` context sai:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl get namespace payments
```

Đây là lệnh quan sát (nhưng có thể lộ metadata cluster); nếu context sai, Service/Pod nhìn thấy sẽ khác. **Không tự chuyển context hoặc ghi đè kubeconfig**; dùng context được owner cấp và ghi rõ cluster name/environment trong ticket.

### 8.2. Namespace là scope API, không suy từ tên Pod

`kubectl get pod checkout-7d9` không có `-n payments` có thể mặc định namespace khác và báo NotFound. NotFound của API **không phải** NXDOMAIN của DNS và không nói CoreDNS hỏng. Chỉ định namespace rõ trong mọi phép thử để tránh nhầm object.

## 9. Kiểm tra Service object và ClusterIP

Một Service thông thường có ClusterIP và các ports:

```bash
kubectl get service orders -n shop -o wide
kubectl describe service orders -n shop
kubectl get service orders -n shop -o yaml
```

Ví dụ logic:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  type: ClusterIP
  clusterIP: 10.96.120.15
  ports:
    - name: http
      port: 8080
      targetPort: 9090
      protocol: TCP
  selector:
    app: orders
```

Phân biệt:

- `clusterIP`: địa chỉ ảo Service, thường là A record của Service IPv4.
- `port: 8080`: port mà client gọi trên **Service**.
- `targetPort: 9090`: port được ánh xạ tới backend Pod, có thể là tên của container port.
- `selector`: xác định Pods có thể trở thành backend thông qua controllers, không tự đảm bảo Pod ready.
- `type: ClusterIP`: không có nghĩa được mở ra Internet; DNS không tạo external exposure.
- `metadata.namespace`: namespace target trong FQDN.

Nếu người vận hành gọi `orders.shop.svc.cluster.local:9090` vì thấy targetPort 9090, có thể họ đang nhầm **service port** với **pod port**. A record thành công cũng không chứng minh TCP ở port đã chọn hoạt động.

### 9.1. DNS trả ClusterIP ngay cả khi backend chưa sẵn sàng

Một Service ClusterIP có thể vẫn có A record trỏ ClusterIP dù EndpointSlice không có backend ready. Khi đó:

```text
DNS A orders.shop.svc.cluster.local -> 10.96.120.15  PASS
TCP 10.96.120.15:8080                FAIL
EndpointSlice ready endpoints       none
```

Không quy lỗi “CoreDNS trả IP chết” khi **DNS trả đúng ClusterIP**, còn khâu chọn backend/ready endpoints cần điều tra riêng.

## 10. EndpointSlice và tính sẵn sàng của backend

Kubernetes thường dùng EndpointSlice để đại diện tập endpoint/backend của Service. Khi DNS Service đã trả tên, nhưng request fail, kiểm tra:

```bash
# Danh sách EndpointSlices liên quan Service
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=orders -o wide

# Xem port, addresses, conditions/ready và targetRef
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=orders -o yaml

# Đối chiếu backend Pods theo selector (nếu Service dùng selector)
kubectl get pods -n shop -l app=orders -o wide
```

Các trường thường cần đọc:

- `addresses`: IP của endpoint Pods hoặc backend được controller cung cấp.
- `ports`: service backend port, name/protocol.
- `conditions.ready/serving/terminating`: trạng thái endpoint, ý nghĩa có khác khi Pod đang terminating.
- `targetRef`: liên hệ tới Pod khi có.
- `addressType`: IPv4 hoặc IPv6.
- Chủ thể quản lý EndpointSlice (selector-backed hay manual/another controller).

Không dùng Endpoints API cũ làm nguồn duy nhất cho Service quy mô lớn nếu EndpointSlice là nguồn chính; có thể có truncation/khác mô hình. **Service không có ready endpoint** là nguyên nhân khả dĩ khiến TCP fail, không phải DNS lookup fail đối với ClusterIP record thông thường.

### 10.1. Service không có selector

Một Service có thể được quản lý EndpointSlices thủ công hoặc qua controller bên ngoài, không có selector. Khi đó `kubectl get pods -l app=...` không đủ chứng minh backend tồn tại; cần đọc EndpointSlices và owner tương ứng.

### 10.2. Kiểm tra readiness nhưng tránh suy đơn giản

Một Pod Running chưa chắc Ready; readiness probe fail có thể khiến endpoint không được đưa vào đường phục vụ. Với headless Service, điều này cũng có thể ảnh hưởng DNS trả endpoint addresses; xem cấu hình `publishNotReadyAddresses` và endpoint conditions, không áp suy luận ClusterIP thông thường cho mọi headless case.

## 11. ClusterIP, headless và ExternalName khác gì về DNS?

| Kiểu Service | DNS thường trả | Điều cần kiểm tra thêm |
|---|---|---|
| ClusterIP có địa chỉ IPv4 | A record là ClusterIP | Service dataplane, endpoints, port |
| Dual-stack ClusterIP | Có thể có A và AAAA theo allocated IP families | IPv4/IPv6 route/filter |
| Headless (`clusterIP: None`) | A/AAAA là địa chỉ các endpoints phù hợp | EndpointSlice readiness, Pod IPs |
| ExternalName | CNAME trỏ tên bên ngoài chỉ định | Upstream DNS, TLS Host/SNI, đích thực |
| Service không tồn tại trong namespace query | Có thể NXDOMAIN | Namespace, tên, search list |
| Tên Pod/hostname đặc biệt của StatefulSet | Tên endpoint theo cấu hình headless/hostname/subdomain | Spec Pod/StatefulSet và Service |

### 11.1. Headless không có virtual ClusterIP

Headless Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: db
  namespace: shop
spec:
  clusterIP: None
  selector:
    app: db
  ports:
    - port: 5432
```

Tên `db.shop.svc.cluster.local` có thể trả trực tiếp IP các Pods/endpoints phù hợp. Không kỳ vọng một virtual ClusterIP như Service thường. Khi một backend NotReady, bộ địa chỉ có thể thay đổi theo EndpointSlice/config, chứ không nhất thiết DNS bị lỗi.

### 11.2. ExternalName là alias, không phải TCP proxy

Ví dụ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: partner
  namespace: shop
spec:
  type: ExternalName
  externalName: api.partner.example
```

DNS cho `partner.shop.svc.cluster.local` thường trả CNAME tới `api.partner.example`. Nó **không** tự tạo ClusterIP hoặc NAT TCP forwarding. Khi HTTP client dùng hostname `partner.shop.svc.cluster.local` để tạo TLS, certificate của remote có thể chỉ hợp lệ cho `api.partner.example`; đây là vấn đề identity/SNI/Host cần xử lý đúng thiết kế, không phải lỗi CoreDNS nếu CNAME được trả chính xác.

### 11.3. Service record khác Pod record

Kubernetes có những quy tắc DNS cho Pod hostname/subdomain và DNS-based service discovery, nhưng **không nên giả định mọi Pod IP đều có FQDN ổn định chỉ từ Pod name**. Khi cần hostnames cho StatefulSets, phải hiểu headless Service, Pod hostname/subdomain, readiness và cluster domain. Một query tới tên Pod tự suy đoán trả NXDOMAIN không có nghĩa Service DNS bị hỏng.

## 12. SRV records cho named ports

Với Service có **named port** `http` và protocol TCP, Kubernetes DNS có thể cung cấp SRV record dạng:

```text
_http._tcp.orders.shop.svc.cluster.local
```

Trong Pod có tool hỗ trợ:

```bash
# Minh họa khi Pod có dig
dig +noall +answer _http._tcp.orders.shop.svc.cluster.local. SRV
```

Một SRV record có priority/weight/port/target; target và cơ chế trả lời của headless Service khác ClusterIP Service. Không tự cho rằng một ứng dụng HTTP bình thường sẽ query SRV; nhiều client chỉ hỏi A/AAAA từ hostname trong URL.

Nếu SRV query không có answer nhưng A PASS, hãy xác minh **port có name hay không**, type/protocol đúng và cluster version/config. Không quy mọi SRV failure cho CoreDNS nếu Service chỉ khai báo port không tên.

## 13. dnsPolicy: vì sao các Pod cùng cluster có resolver khác nhau?

PodSpec có thể đặt chính sách DNS:

| dnsPolicy | Ý nghĩa chung | Rủi ro trong chẩn đoán |
|---|---|---|
| `ClusterFirst` | Ưu tiên cluster DNS cho tên nội bộ, fallback/forward cho tên ngoài | Là cấu hình thông dụng với Pod không hostNetwork |
| `Default` | Kế thừa cấu hình DNS từ môi trường node theo cơ chế kubelet | Có thể không biết `*.svc.<domain>` |
| `None` | Dựa vào `dnsConfig` được chỉ định riêng | Có thể trỏ resolver khác CoreDNS |
| `ClusterFirstWithHostNet` | Dành cho Pod dùng `hostNetwork: true` cần cluster-first DNS | Tránh vô tình dùng node DNS ngoài cluster |

Ý nghĩa cụ thể phụ thuộc kubelet, cluster DNS settings và bản Kubernetes. Không chỉ nhìn tên chính sách rồi kết luận chính xác nameserver; phải đọc **effective `/etc/resolv.conf` bên trong Pod**.

### 13.1. Pod có dnsPolicy: Default

Ví dụ Pod kế thừa nameserver của node, nơi DNS biết corporate domain nhưng không authoritative cho `svc.cluster.local`. Query `orders.shop.svc.cluster.local` có thể NXDOMAIN; Pod khác `ClusterFirst` lại PASS.

Trước khi sửa CoreDNS, hãy kiểm tra:

```bash
kubectl get pod checkout-7d9 -n payments \
  -o jsonpath='{.spec.dnsPolicy}{"\n"}'

kubectl exec -n payments checkout-7d9 -- cat /etc/resolv.conf
```

Nếu Pod không có `cat`, dùng Pod spec, app telemetry hoặc công cụ debug được owner phê duyệt; không deploy debug container tùy tiện. **Cùng node không nhất thiết cùng resolver** vì dnsPolicy/dnsConfig khác nhau.

### 13.2. dnsPolicy: None và dnsConfig

Ví dụ minh họa một thiết kế custom DNS, không phải khuyến nghị triển khai:

```yaml
spec:
  dnsPolicy: None
  dnsConfig:
    nameservers:
      - 10.96.0.10
    searches:
      - payments.svc.cluster.local
      - svc.cluster.local
    options:
      - name: ndots
        value: "5"
```

Một Pod với `dnsPolicy: None` có thể trỏ nhầm DNS public chỉ biết Internet, khiến nội bộ NXDOMAIN. Nhưng cũng có use case chính đáng cho custom resolver. Không ép Pod về ClusterFirst nếu workload cần split DNS/sidecar/proxy được thiết kế; xác minh owner và dependencies.

### 13.3. DNS config merge có giới hạn

Kubernetes và libc/OS có giới hạn số nameservers/search domains và độ dài search line; kubelet/CRI có thể xử lý/truncate hoặc từ chối cấu hình vượt giới hạn tùy version. Một Pod có `dnsConfig.searches` phức tạp **không chứng minh** file kết quả đúng như YAML. Hãy đọc effective `resolv.conf`, events/logs và OS libc behavior nếu nghi bị giới hạn.

## 14. hostNetwork và ClusterFirstWithHostNet

Pod dùng `hostNetwork: true` chia sẻ network namespace của node. Với các tổ hợp kubelet/config phù hợp, `dnsPolicy: ClusterFirst` không nhất thiết tạo cluster DNS như Pod mạng thông thường; vì thế Kubernetes cung cấp `ClusterFirstWithHostNet` để dùng cluster DNS trong host-network Pod.

Ví dụ:

```yaml
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
```

Nếu một DaemonSet hostNetwork query Service FQDN fail trong khi Pod bình thường PASS:

1. Đọc `hostNetwork` và `dnsPolicy`.
2. Xem effective resolver file trong chính Pod/namespace.
3. So nameserver với node DNS/Cluster DNS.
4. Hỏi FQDN tuyệt đối trên server đúng.
5. Kiểm tra node route/firewall tới DNS server nếu Pod dùng node path.
6. Đừng kết luận CoreDNS hỏng toàn cluster từ một DaemonSet hostNetwork.

Không thay dnsPolicy trên DaemonSet production khi chưa đánh giá tác động (admission, restart Pods, secrets, mạng management).

## 15. Cấu hình DNS cluster: cluster domain và địa chỉ DNS

Không phải mọi cluster dùng `cluster.local` hoặc DNS Service IP `10.96.0.10`. Kubelet thường có thông tin cluster DNS và domain do cluster bootstrap/config quản lý. CNI hoặc NodeLocal DNSCache có thể thay nameserver thực tế trong Pod.

Những cách **quan sát** không sửa config:

```bash
# Trong Pod đúng ngữ cảnh
kubectl exec -n payments checkout-7d9 -- cat /etc/resolv.conf

# CoreDNS Service thường gặp (nếu tổ chức đặt tên này)
kubectl get service -n kube-system kube-dns -o wide

# Kube-system Services để tìm DNS service thật, nếu tên khác
kubectl get services -n kube-system
```

Nếu `kubectl get service kube-dns` trả NotFound, đừng kết luận DNS không tồn tại. Tên Service/namespace/implementation có thể đã tùy biến; phải đối chiếu nameserver IP trong Pod và nguồn kiến trúc đã được owner xác nhận.

### 15.1. Nameserver không phải lúc nào cũng là ClusterIP

Ví dụ Pod:

```text
nameserver 169.254.20.10
search payments.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

Đây có thể là NodeLocal DNSCache hoặc giải pháp node-local tương tự dùng địa chỉ link-local. Không kiểm tra kết nối tới `10.96.0.10` rồi suy mọi query của Pod đến DNS Service IP đó nếu Pod thực hỏi `169.254.20.10`. Cần chẩn đoán **node cache trước**, sau đó mới kiểm tra CoreDNS upstream.

## 16. Phân biệt kube-dns Service và CoreDNS Pods

Trong nhiều triển khai:

```text
Pod resolver -> kube-dns ClusterIP:53
                      |
                      v
          Service networking dataplane
                      |
                      v
          CoreDNS Pod #1 / Pod #2 / ...
                      |
                      v
              kubernetes plugin
```

Cần xem cả Service và EndpointSlices của chính DNS Service:

```bash
# Object Service
kubectl get svc kube-dns -n kube-system -o yaml

# Endpoints có liên quan Service khi cluster dùng EndpointSlice
kubectl get endpointslice -n kube-system \
  -l kubernetes.io/service-name=kube-dns -o wide

# Tất cả pods trong kube-system để nhận diện DNS workload
kubectl get pods -n kube-system -o wide

# Deployments, DaemonSets để xác định implementation
kubectl get deployments -n kube-system
kubectl get daemonsets -n kube-system
```

Nếu DNS Service có ClusterIP nhưng **không có ready DNS backends**, packet UDP/TCP 53 tới ClusterIP có thể không có nơi phục vụ. Nếu CoreDNS Pods Ready nhưng NetworkPolicy/CNI từ một namespace chặn traffic tới chúng, chỉ một nhóm Pod có thể timeout.

### 16.1. Không xem readiness một cách máy móc

Readiness probe PASS cho CoreDNS Pod có thể cho thấy server logic vẫn phục vụ trên node đó; nó không chứng minh mọi client namespace/node liên lạc được tới DNS Service. Ngược lại, Pod NotReady có thể đang khởi động hoặc quá tải. Cần ghép Service EndpointSlices, CoreDNS logs/metrics và actual DNS probes theo nguồn.

## 17. CoreDNS làm gì với tên trong cluster?

CoreDNS là DNS server thường được Kubernetes sử dụng, cấu hình bằng **Corefile**. Một Corefile có thể chứa các plugin tùy biến; để học, xem ví dụ **không cam kết giống cluster thật**:

```text
.:53 {
    errors
    health
    ready
    kubernetes cluster.local in-addr.arpa ip6.arpa {
        pods insecure
        fallthrough in-addr.arpa ip6.arpa
        ttl 30
    }
    prometheus :9153
    forward . /etc/resolv.conf
    cache 30
    loop
    reload
    loadbalance
}
```

Đây là **ví dụ mô hình** với zone `cluster.local`, không phải khuyến nghị copy/paste. Chỉ một sự khác biệt trong order/plugins, zones hoặc forwarders cũng có thể đổi kết quả. Phải đọc Corefile có hiệu lực và version CoreDNS trên cluster.

Ý nghĩa chính:

- `kubernetes cluster.local ...`: plugin trả bản ghi cho các đối tượng Kubernetes trong zone được cấu hình (và reverse zones tùy setup).
- `forward . /etc/resolv.conf`: chuyển các query không được plugin khác xử lý tới upstream resolvers theo cấu hình trong môi trường CoreDNS.
- `cache 30`: cache các responses theo tham số/cơ chế plugin; TTL thực phụ thuộc loại câu trả lời và cấu hình.
- `errors`: log lỗi server/plugin theo cấu hình, không tự log từng DNS query.
- `health` và `ready`: cung cấp endpoints sức khỏe/ready cho DNS process/plugin theo cấu hình.
- `prometheus`: xuất metrics khi được cài/bật và có đường quan sát.
- `loop`: phát hiện một số forwarding loop và có thể kết thúc process để tránh loop.
- `reload`: hỗ trợ load lại Corefile khi thay đổi theo điều kiện plugin.
- `loadbalance`: có thể thay thứ tự records trong câu trả lời để phân tán kết quả, không chứng minh backend app ready.

Không suy rằng `forward` sẽ xử lý mọi tên `*.svc.cluster.local` nếu plugin `kubernetes` đang authoritative cho zone đó.

### 17.1. Plugin order trong file không đơn giản là pipeline đúng theo từng dòng

CoreDNS sắp xếp plugin chain theo build/runtime behavior và cấu hình, không nên suy tuyệt đối từ thứ tự dòng trong Corefile rằng mọi query sẽ chạy tất cả plugins từ trên xuống dưới. Để chẩn đoán cần hiểu **zone và plugin nào sở hữu query**, có `fallthrough` không, và request có được forward hay trả NXDOMAIN ngay trong Kubernetes zone.

### 17.2. Kubernetes plugin cần đồng bộ trạng thái API

CoreDNS plugin `kubernetes` dựa trên dữ liệu Kubernetes Services/EndpointSlices và quyền/watch tới API. Nếu API bị gián đoạn hoặc RBAC không cho plugin đồng bộ, có thể xuất hiện SERVFAIL, records thiếu/stale hoặc readiness vấn đề tùy trạng thái và thời điểm. Không khẳng định CoreDNS Pod `Running` nghĩa là data watch luôn lành mạnh; phải xem logs/metrics và trạng thái kết nối API.

## 18. Đọc Corefile thật và nhận diện thay đổi cấu hình

Trong nhiều cluster, CoreDNS sử dụng ConfigMap tên `coredns` tại `kube-system`. Khi đúng triển khai và có quyền:

```bash
kubectl get configmap coredns -n kube-system -o yaml

# Metadata và tình trạng deployment; tên workload phải xác minh
kubectl get deployment coredns -n kube-system -o wide
kubectl describe deployment coredns -n kube-system
```

Nếu tên ConfigMap/Deployment khác, lệnh trả NotFound là **không tìm thấy tên object được đoán**, chưa chứng minh DNS thiếu. Tìm object liên quan bằng `kubectl get configmap -n kube-system` trong phạm vi được phép, rồi đối chiếu volume mount, deployment, image và Corefile được thực sự load.

Những điều phải ghi:

| Thành phần | Câu hỏi |
|---|---|
| `kubernetes` plugin zone | Domain là `cluster.local` hay custom? |
| `forward` destination | Upstream là IP nào hay file nào trong CoreDNS container? |
| `cache` | Có positive/negative cache, TTL và scope như thế nào? |
| `rewrite`, `hosts`, `template` hoặc plugin khác | Có thay đổi behavior record không? |
| `fallthrough` | Với zone nào, loại name nào được chuyển tiếp? |
| `loop` | Có dấu hiệu forwarding loop? |
| `errors`/`log` | Có bật logging/format cho truy vấn liên quan? |
| `health`/`ready` | Endpoint nào chứng minh gì và điều gì chưa chứng minh? |
| Resource requests/limits | Có CPU throttling/eviction/OOM không? |
| Reload/rollout state | Các replicas đã dùng cùng cấu hình chưa? |

Không đọc rồi sửa Corefile trực tiếp như “test” vì có thể gây gián đoạn DNS toàn cluster, không phải thay đổi một Pod riêng.

### 18.1. Cẩn thận với forward . /etc/resolv.conf

Đường `/etc/resolv.conf` trong CoreDNS container/Pod có thể trỏ tới DNS resolver khác node/service. Nếu CoreDNS bị cấu hình forward query ngược lại chính nó hoặc qua một loop, có thể gây SERVFAIL/timeout và log `loop`. Nhưng không được khẳng định mọi `forward . /etc/resolv.conf` đều có loop: cấu hình tùy kubelet, node resolver và cluster bootstrap.

Hướng điều tra: đọc CoreDNS Pod resolv.conf nếu được phép, Corefile, upstream resolver thực, `loop` logs và DNS probes riêng cho external domain.

## 19. Service DNS được xử lý bởi kubernetes plugin, external DNS bởi forward

So hai truy vấn:

```text
orders.shop.svc.cluster.local.  -> cluster Service zone
api.partner.example.            -> external/corporate zone
```

Ở Corefile minh họa, plugin `kubernetes` trả records cho `cluster.local`; tên public không nằm trong zone đó thường được xử lý bởi `forward` hoặc plugin bổ sung. Từ đó có hai nhóm lỗi khác nhau:

- **Internal Service DNS fail, external PASS:** nghi tên/namespace, cluster domain, kubernetes plugin sync/RBAC, Service object/EndpointSlices, query path/policy chặn riêng.
- **Internal PASS, external fail:** nghi `forward` upstream, node resolv.conf, corporate DNS, split zone/stub config, upstream ACL hoặc loop.
- **Cả hai fail:** nghi Pod nameserver/policy, DNS Service dataplane/CoreDNS availability, NodeLocal DNSCache hoặc CNI path, nhưng phải có timestamp/rcode để phân biệt.
- **Chỉ một tên fail:** nghi sai namespace/name, alias/zone ownership, cache/record, không vội scale/restart CoreDNS.

Lưu ý external DNS có thể được tách stub zones, rewrite hoặc custom forward plugins, nên bảng trên là **giả thuyết ban đầu**, không phải cơ chế bất biến.

## 20. CoreDNS logs, events và tình trạng replica

Nếu có quyền đọc:

```bash
# Danh sách Pods/replicas trong kube-system
kubectl get pods -n kube-system -o wide

# Theo deployment giả định có tên coredns; lệnh lấy log từ một Pod được chọn
kubectl logs -n kube-system deployment/coredns \
  --since=10m --tail=200

# Tình trạng rollout và events liên quan workload
kubectl describe deployment coredns -n kube-system
kubectl get events -n kube-system --sort-by=.lastTimestamp
```

**Không mặc định một lệnh `kubectl logs deployment/coredns` tổng hợp logs của mọi replicas.** Nó thường chọn một Pod phù hợp; nếu chỉ một replica bị lỗi, cần đọc từng Pod được xác định, đồng bộ timestamp và chọn nguồn đủ đại diện.

Các dấu hiệu cần phân biệt:

- CoreDNS Pod `CrashLoopBackOff`, OOMKilled, liveness/readiness fail.
- Log `plugin/loop`, upstream i/o timeout, API watch/list/RBAC errors.
- Metrics DNS queries/responses theo rcode, latency, upstream errors; metric names có thể khác CoreDNS version/plugins.
- CPU throttling/saturation, memory pressure, rate of queries, per-node/per-replica imbalance.
- NetworkPolicy/CNI từ caller tới DNS Service/pods; CoreDNS Pod logs **không thấy query** chưa đủ chứng minh client không gửi vì có thể không bật query logging.

### 20.1. Query logging không phải lúc nào cũng bật

Corefile có `errors` chỉ ghi lỗi phù hợp plugin; không đồng nghĩa log **mỗi** DNS query. Plugin `log` có thể được cấu hình để log queries, nhưng bật nó cho mọi traffic trên production dễ tạo high-cardinality/PII/performance cost. Nên dùng metrics đã có, bounded trace và log scope đã được owner duyệt, không tự bật `log` toàn cluster.

### 20.2. CoreDNS Ready có chứng minh mọi DNS record đúng không?

Không. Một CoreDNS replica có thể Ready nhưng một query vẫn NXDOMAIN do Service không tồn tại, search path sai hoặc policy cụ thể. Hoặc CoreDNS trả một record đúng nhưng Service backend không Ready. Readiness là một trong nhiều tín hiệu, không thay DNS query và application test.

## 21. NodeLocal DNSCache: DNS có thể thất bại chỉ trên một node

NodeLocal DNSCache thường chạy một DNS caching agent trên mỗi node phù hợp, đôi khi là DaemonSet tên `node-local-dns` hoặc tương đương. Pod có thể gửi DNS tới địa chỉ link-local (chẳng hạn `169.254.20.10`) trước khi truy vấn đến CoreDNS/upstream.

```text
Pod on node-A -> NodeLocal cache A -> CoreDNS/upstream
Pod on node-B -> NodeLocal cache B -> CoreDNS/upstream
```

Vì vậy:

- Pod trên node-A DNS timeout, node-B PASS: có thể **node-local cache A**, node A conntrack/CNI, node route/firewall, không phải toàn cluster CoreDNS outage.
- Pod trên cả hai node FAIL cùng zone: có thể CoreDNS/upstream hoặc cùng policy.
- Cache A trả IP cũ còn B trả IP mới: ghi TTL và cache behavior, không kết luận authoritative record đang khác.
- Pod `nameserver` dùng link-local nhưng operator chỉ kiểm tra kube-dns ClusterIP từ node: hai đường test khác nhau.

Đọc-only khi implementation thực có NodeLocal DNSCache:

```bash
kubectl get daemonsets -n kube-system
kubectl get pods -n kube-system -o wide
kubectl exec -n payments checkout-7d9 -- cat /etc/resolv.conf
```

Đừng giả định DaemonSet luôn tên `node-local-dns` hay dùng fixed address `169.254.20.10`; phải xác minh configuration. Nếu muốn xem logs, chọn đúng NodeLocal Pod **trên node bị lỗi** và cùng timestamp.

## 22. NetworkPolicy và CNI: DNS packets có thể bị chặn

Kubernetes NetworkPolicy (khi CNI triển khai hỗ trợ) kiểm soát kết nối giữa các Pod/namespace theo policy selectors và ports/protocols. Một egress-deny policy có thể chặn DNS UDP/53 hoặc TCP/53 từ Pod đến DNS endpoint. Ingress policy của CoreDNS hoặc node-level rules cũng có thể ảnh hưởng.

Các lệnh quan sát:

```bash
# Policies áp dụng trong namespace caller
kubectl get networkpolicy -n payments
kubectl get networkpolicy -n payments -o yaml

# Policies ở DNS namespace nếu được phép
kubectl get networkpolicy -n kube-system
kubectl get networkpolicy -n kube-system -o yaml

# Thông tin Pod labels để đối chiếu selectors
kubectl get pod checkout-7d9 -n payments --show-labels
kubectl get pods -n kube-system --show-labels
```

**Không suy** “có NetworkPolicy object nghĩa là mọi traffic đã được enforce”: phải biết plugin/CNI của cluster và policy logic chọn Pods nào. Một namespace không có NetworkPolicy không phủ định cloud firewall, CNI policies mở rộng, eBPF/Tc hoặc service mesh DNS intercept.

### 22.1. DNS Service IP và policy engine có thể thấy đích khác nhau

Pod gửi tới DNS Service ClusterIP, nhưng dataplane có thể DNAT/chuyển tiếp đến CoreDNS Pod IP. CNI enforcement có thể xảy ra ở điểm **trước hoặc sau Service translation**, tùy plugin/mode. Không viết cứng một policy egress allow “ClusterIP only” rồi khẳng định luôn đúng mọi CNI. Khi chẩn đoán, xác minh CNI enforcement semantics, labels namespace `kube-system`, DNS Pod labels và cả TCP/UDP 53.

### 22.2. NetworkPolicy namespace selector phải chọn đúng namespace

Một policy chỉ cho `egress to namespaceSelector name=kube-system` có thể **không match** nếu namespace không có label như được giả định. Tên namespace và **labels** là hai thứ khác nhau; phải đọc labels thực, selectors thực và version/CNI, không đoán cấu hình hợp lệ.

### 22.3. DNS UDP và TCP khác nhau

Nếu egress chỉ cho UDP/53, một response lớn/truncated hoặc client buộc DNS TCP có thể fail trong khi query nhỏ PASS. Ngược lại, TCP/53 PASS không chứng minh UDP/53. Nên kiểm tra cả hai protocols khi triệu chứng liên quan, không tự mở toàn bộ ports ra Internet.

## 23. DNS Service ClusterIP còn phụ thuộc service dataplane

Pod có nameserver là DNS Service ClusterIP và packet DNS có thể đi qua kube-proxy (iptables/IPVS) hoặc CNI service proxy eBPF và NodeLocal agent. Cách thực thi thay đổi theo cluster:

```text
Pod -> DNS Service ClusterIP:53
          |
          +-> kube-proxy iptables/IPVS (nếu đang dùng)
          +-> eBPF service dataplane (một số CNI)
          +-> NodeLocal DNSCache / local interception tùy setup
          |
          v
       DNS backend
```

**Không giả định** mọi cluster có iptables chain `KUBE-SVC-*` hoặc IPVS service; một số dùng eBPF không qua kube-proxy. Tương tự, `kubectl get endpointslice` có backend nhưng path từ một node cụ thể có thể gặp lỗi routing/service translation.

Nếu DNS Service ClusterIP timeout:

1. Kiểm tra Pod resolver nameserver IP.
2. Truy vấn FQDN tuyệt đối từ **Pod lỗi** theo UDP/TCP khi được phép.
3. Xem DNS Service/EndpointSlices/Ready CoreDNS.
4. Nếu một node lỗi, so Pod khác cùng node và Pod trên node khác.
5. So dịch vụ DNS bằng backend IP (chỉ trong test được owner cho phép) để phân biệt Service translation với backend DNS server; không thay đổi service routing.
6. Dùng CNI/dataplane logs/counters và bounded capture khi có quyền.

Phép query trực tiếp CoreDNS Pod IP có thể khác đường DNS Service IP do policy; nếu PASS, chỉ chứng minh Pod IP path đó hoạt động, không mặc nhiên kết luận kube-proxy là nguyên nhân.

## 24. DNS traffic UDP/53, TCP/53 và retry

DNS thường đi UDP/53, có thể dùng TCP/53 khi response lớn/truncated hoặc client chọn TCP. Query tools khác nhau:

```sh
# Trong Pod có dig, hỏi server theo resolv.conf
dig orders.shop.svc.cluster.local. A +time=2 +tries=1

# Buộc DNS TCP, không tự chứng minh UDP
dig +tcp orders.shop.svc.cluster.local. A +time=2 +tries=1
```

Nếu `dig` không cài, `nslookup` hoặc application DNS diagnostics có thể có; đọc lại quyền và môi trường. Hãy tránh `dig +trace` đối với internal zones nếu không hiểu cơ chế delegated DNS, vì nó có thể gửi queries tới resolver/roots không phù hợp và làm lộ tên nội bộ.

### 24.1. Test TCP/53 không tương đương test DNS over TCP

Một lệnh kiểm tra TCP connect tới `DNS_IP:53` chỉ xác minh listener/firewall ở tầng TCP. Chưa chứng minh server trả A/AAAA đúng. Dùng `dig +tcp @DNS_IP name type` hoặc công cụ DNS tương đương để kiểm tra **nội dung trả lời**.

### 24.2. Tùy namespace và source IP

Một DNS query từ Pod `payments` có thể chịu egress policy khác một query từ CoreDNS Pod hoặc node. Dùng `kubectl exec` trong **Pod lỗi** hoặc một Pod test có **network identity và policy tương đương**, ghi rõ khác biệt nếu dùng debug workload; không dùng node shell kết luận thay Pod.

## 25. IPv4/IPv6 và các loại bản ghi

Một Service dual-stack có thể có A và AAAA records phản ánh IP families được cấp. Nếu Pod/cluster hỗ trợ IPv6 không đầy đủ, client có thể nhận AAAA rồi thất bại khi kết nối. Phân biệt:

- DNS không trả AAAA vì Service chỉ IPv4: có thể đúng.
- DNS trả AAAA nhưng TCP IPv6 fail: chuyển kiểm tra IPv6 route, Service dataplane và backend.
- DNS trả A/AAAA nhưng client app chọn family khác expected: xem resolver/Happy Eyeballs, không mặc định CoreDNS trả sai.
- Headless Service có endpoint addresses riêng theo IPv4/IPv6; readiness có thể làm tập records thay đổi.

Ví dụ:

```sh
dig +short orders.shop.svc.cluster.local. A
dig +short orders.shop.svc.cluster.local. AAAA
```

Để đọc DNS rcode và TTL, **không chỉ dùng `+short`**; output rút gọn bỏ nhiều metadata. Khi cần chẩn đoán NXDOMAIN/NODATA/SERVFAIL, dùng `dig +noall +answer +comments` hoặc output đầy đủ.

## 26. Ứng dụng có thể giữ DNS cache khác CoreDNS

DNS không kết thúc tại DNS server. Một số runtimes/clients có cache hoặc connection pooling:

| Khả năng | Hậu quả |
|---|---|
| JVM cache tích cực/âm theo policy | Service IP/negative result vẫn bị giữ dù CoreDNS đã đổi |
| Go resolver / cgo/native resolver tùy build và runtime | Search/timeout/family behavior có thể khác `nslookup` |
| glibc/musl trong image khác nhau | Search/ndots/retry/concurrency semantics khác nhau |
| Browser/HTTP client connection pool | Request mới có thể dùng connection cũ không query DNS |
| Application tự hardcode IP | CoreDNS có thể hoàn toàn không tham gia |
| Service mesh DNS capture/proxy | Query/connection đi sidecar/agent thay vì DNS server Pod dự đoán |

Vì vậy kết quả một lượt `nslookup` từ chính Pod vẫn cần ghép với application request ID và **remote endpoint thực**. Không hạ TTL CoreDNS toàn cluster khi root cause là cache hoặc connection reuse ở app.

## 27. Phân biệt NXDOMAIN, NODATA, SERVFAIL, REFUSED và timeout

Một lỗi “DNS fail” phải được cụ thể hóa thành **response code, nguồn trả lời và thời gian**.

| Hiện tượng | Cách hiểu ban đầu | Điều chưa được chứng minh |
|---|---|---|
| NXDOMAIN | Server báo tên không tồn tại trong zone/view đã hỏi | CoreDNS toàn cluster hỏng |
| NOERROR nhưng không có A | Có thể tên tồn tại nhưng không có record A (NODATA) | Service hoàn toàn không tồn tại |
| SERVFAIL | Server không thể xử lý query thành công | Tên chắc không tồn tại |
| REFUSED | Server từ chối query theo policy | Packet bị firewall drop |
| Timeout/no servers reached | Client không nhận response đúng hạn | CoreDNS process chắc bị crash |
| A/AAAA record đúng | DNS lookup có dữ liệu theo question | TCP/TLS/HTTP đến backend sẽ thành công |
| DNS answer khác giữa nodes | Có thể NodeLocal cache/replica/view/policy khác | Tên zone authoritative thay đổi ngẫu nhiên |
| Chỉ tên ngắn lỗi | Có thể namespace/search/dnsPolicy | Không có DNS server trong cluster |

### 27.1. NXDOMAIN khác NOERROR/NODATA

Ví dụ Service `orders.shop` tồn tại với IPv4 ClusterIP, A record PASS nhưng AAAA query không có answer. Nếu AAAA trả NOERROR không có AAAA, chưa đủ nói DNS outage. Kiểm tra `ipFamilies`/`clusterIPs` của Service và yêu cầu của ứng dụng.

Một tên `orders.payments.svc.cluster.local.` NXDOMAIN trong khi `orders.shop.svc.cluster.local.` có A là minh họa namespace **khác nhau**, không nhất thiết là dữ liệu CoreDNS không đồng bộ.

### 27.2. SERVFAIL cần xem CoreDNS plugin hoặc upstream

SERVFAIL cho internal zone có thể liên quan Kubernetes plugin chưa đồng bộ, API watch/RBAC, bản ghi lỗi hoặc DNS server quá tải; SERVFAIL cho external zone có thể liên quan `forward` resolver timeout, DNSSEC hay upstream lỗi. Phải ghép **qname, qtype, DNS server, rcode và plugin/forward logs**; không khẳng định chung “API server down”.

### 27.3. Timeout phải phân biệt packet không tới và server không trả

Một DNS timeout có thể do:

1. Pod chưa gửi request do app cache/binding hoặc tool timeout.
2. Packet ra Pod nhưng bị NetworkPolicy/CNI drop.
3. Service ClusterIP translation/NodeLocal cache không chuyển.
4. CoreDNS Pod không ready, không nhận query hoặc quá tải.
5. Server gửi response nhưng đường về/conntrack/policy chặn.
6. UDP truncation cần TCP fallback nhưng TCP/53 bị chặn.
7. Query được CoreDNS forward tới upstream nhưng upstream timeout.

Dùng packet capture có giới hạn, Service/EndpointSlice/counters và đúng thời gian để phân biệt; một dòng “no servers could be reached” không nêu chính xác điểm mất packet.

## 28. Đọc dig/nslookup sao cho có thể đối chiếu

Một DNS query có nhiều thuộc tính: QNAME, QTYPE, server address, protocol, flags, rcode, answer TTL, RTT và search behavior.

Ví dụ trên Pod có `dig`:

```sh
# Absolute FQDN; không mở rộng search
dig orders.shop.svc.cluster.local. A +time=2 +tries=1

# IPv6 type
dig orders.shop.svc.cluster.local. AAAA +time=2 +tries=1

# Hỏi một nameserver cụ thể (địa chỉ ví dụ)
dig @10.96.0.10 orders.shop.svc.cluster.local. A +time=2 +tries=1

# Test TCP DNS từ cùng Pod
dig @10.96.0.10 +tcp orders.shop.svc.cluster.local. A +time=2 +tries=1
```

Trong output `dig`, kiểm tra:

- `SERVER`: địa chỉ máy DNS tool đã hỏi; nếu chỉ định `@10.96.0.10`, đó là câu hỏi khác với nameserver NodeLocal của Pod.
- `status`: NOERROR, NXDOMAIN, SERVFAIL…
- `ANSWER SECTION`: type, target IP/CNAME/SRV và TTL.
- `Query time`: độ trễ của query **tại lần đo**, không phải latency HTTP.
- `QUESTION SECTION`: qname chính xác; đặc biệt tên ngắn có search expansion khi công cụ áp.
- `flags`/truncation: nếu response truncated, xem thử TCP fallback.

**Cảnh báo:** `dig orders` không nhất thiết làm search như `getaddrinfo("orders")` mặc định. Một số bản dig cần `+search`/`+ndots` để mô phỏng search logic. Vì vậy hãy dùng **FQDN tuyệt đối** để kiểm tra server, còn tên ngắn kiểm chứng bằng công cụ/API giống ứng dụng hoặc `dig +search` khi phù hợp.

### 28.1. dig @server và ứng dụng khác ngữ cảnh

Lệnh `dig @10.96.0.10 ...` cố định DNS destination. Nếu Pod thực dùng NodeLocal 169.254.20.10, phép test đó có thể bypass NodeLocal. Nếu cluster có DNS policy theo source, một Pod test khác vẫn chưa đại diện cho workload. Luôn ghi “server được tool hỏi” và “resolver thật của ứng dụng”.

### 28.2. Một lệnh ngắn dễ làm sai kết luận

```sh
dig +short orders.shop.svc.cluster.local. A
```

Output chỉ một IP giúp đọc nhanh, nhưng lược bỏ rcode, server, TTL và query timing. Khi cần xác định lỗi DNS, chạy verbose/đọc comments thay vì chụp mỗi IP.

## 29. Quy trình chọn đối chứng theo phạm vi ảnh hưởng

Một Pod timeout DNS, nhưng những Pod khác khỏe? Chọn đối chứng có chủ đích:

| Pod thử | Điểm giống Pod lỗi | Câu hỏi phân biệt |
|---|---|---|
| Chính Pod lỗi | Cùng resolver, labels, node, runtime | Lỗi có lặp tại thời điểm đó? |
| Pod khác cùng namespace, cùng node | Có thể chung policy/network path | Do app/dnsConfig riêng hay node? |
| Pod khác cùng namespace, node khác | Chung phần lớn namespace policies | NodeLocal/CNI node-specific? |
| Pod namespace khác, cùng node | Chung node nhưng namespace policy khác | Egress NetworkPolicy/namespace search? |
| Pod chạy hostNetwork | Cùng node nhưng network/dnsPolicy khác | Node resolver vs cluster resolver? |
| CoreDNS Pod hoặc node shell | Điểm đo khác caller | DNS server/API state, không đại diện user Pod |

Một debug Pod mới có thể mang **labels, ServiceAccount, network namespace, sidecar injection và policy khác**. Do đó test từ debug Pod PASS không chứng minh workload Pod cũng PASS. Hãy cố dùng existing Pod/endpoint được phê duyệt; nếu không thể, nêu giới hạn.

## 30. Nếu internal DNS PASS nhưng external DNS FAIL

Ví dụ:

```text
orders.shop.svc.cluster.local. A -> 10.96.120.15  NOERROR
api.partner.example. A           -> SERVFAIL or timeout
```

Khả năng:

- CoreDNS `kubernetes` plugin khỏe, nhưng `forward .` tới upstream không tới.
- DNS upstream trong CoreDNS `/etc/resolv.conf` sai hoặc trỏ loop.
- Conditional stub zone/corporate DNS forwarding cấu hình sai.
- NetworkPolicy/CNI hoặc firewall chặn CoreDNS→upstream UDP/TCP 53.
- External zone DNSSEC/authoritative lỗi hoặc source-specific ACL.
- Một external name bị cache negative, không phải toàn bộ upstream fail.

Đối chứng: hỏi internal và external absolute FQDN từ **cùng Pod**, đối chiếu Corefile, CoreDNS logs/timeouts và upstream DNS health từ vị trí được phép. Không xóa `kubernetes` plugin, sửa `forward` hoặc hardcode public DNS chỉ để một external hostname chạy được.

## 31. Nếu Service DNS FAIL nhưng external DNS PASS

Ví dụ:

```text
orders.shop.svc.cluster.local. A -> NXDOMAIN
example.com. A                   -> NOERROR
```

Trước hết kiểm tra:

1. Service `orders` có tồn tại thật trong namespace `shop`?
2. Cluster domain có đúng `cluster.local`?
3. Pod có hỏi **đúng tuyệt đối FQDN** và đúng server/rcode không?
4. Service có phải headless thiếu ready endpoints khiến answer khác?
5. Corefile có `kubernetes` plugin phục vụ đúng zone không?
6. Có custom rewrite/forward gây tên internal đi nhánh khác?
7. CoreDNS plugin có watch/sync từ Kubernetes API không?
8. Cache negative/NXDOMAIN còn TTL sau khi Service mới tạo?
9. Một CoreDNS replica hoặc NodeLocal cache bị khác trạng thái?

Đừng sửa NetworkPolicy khi DNS server đã **trả NXDOMAIN có nội dung** cho một tên không tồn tại; lúc đó query đã tới resolver đủ để trả lời, vấn đề ưu tiên là name/zone/record.

## 32. Khi DNS PASS nhưng truy cập Service FAIL

Đây là ranh giới bắt buộc phân biệt:

```text
DNS A: orders.shop.svc.cluster.local -> 10.96.120.15
                                                  |
                                                  v
                                          Service TCP/8080
                                                  |
                                kube-proxy/eBPF service dataplane
                                                  |
                                       EndpointSlice ready Pods
                                                  |
                                            targetPort 9090
                                                  |
                                          application listener
```

Thử từ Pod có quyền, endpoint được phép:

```sh
# Ví dụ dịch vụ HTTP, không phải mọi Service đều có endpoint này
curl --connect-timeout 3 --max-time 10 \
  http://orders.shop.svc.cluster.local:8080/health
```

Nếu không có `curl` trong image, dùng application client/log hoặc probe đã được owner duyệt; không cài gói vào Pod production.

Các lỗi sau DNS có thể gồm:

- Service port 8080 không đúng; dùng nhầm targetPort 9090.
- EndpointSlice rỗng/không có ready backends.
- CNI/kube-proxy Service translation lỗi.
- NetworkPolicy egress caller hoặc ingress backend chặn TCP/8080/9090 theo implementation.
- Backend Pod chỉ listen loopback, app crash/Readiness fail.
- TLS verify/SNI/Host mismatch khi dùng URL khác.
- HTTP status 401/403/404/502 từ app/ingress — không phải DNS lookup fail.
- HTTP/2/gRPC hoặc QUIC/UDP có protocol và ports riêng.

**Tách bảng đo:** DNS rcode và answer, TCP connect, TLS, HTTP status, request ID, Pod endpoint/ready. Một IP ClusterIP là dấu hiệu bắt đầu giai đoạn mạng tiếp theo, không phải đáp án cuối.

## 33. Ma trận giả thuyết và bằng chứng phân biệt

| Quan sát | Giả thuyết có thể kiểm | Bằng chứng cụ thể |
|---|---|---|
| `orders` trong namespace payments fail, FQDN shop PASS | Sai namespace tên ngắn | Pod search path, Service namespace |
| Pod dnsPolicy Default, external PASS/internal fail | Pod dùng node DNS | Effective resolv.conf, PodSpec |
| Pod dnsPolicy None có public nameserver | Custom DNS không biết zone | dnsConfig và resolver query |
| FQDN absolute NXDOMAIN, Service không tồn tại | Sai resource name/namespace | `kubectl get svc -n...` |
| FQDN headless NODATA, no ready endpoints | No eligible endpoint records | EndpointSlice conditions/publishNotReady |
| ClusterIP A PASS, TCP 8080 fail | Backend/dataplane/policy | EndpointSlice, port/targetPort, network trace |
| Chỉ một node DNS timeout | NodeLocal agent/CNI node path | Node placement, DaemonSet logs, captures |
| Internal PASS, external SERVFAIL | Upstream CoreDNS forward/stub | Corefile, forward metrics/logs |
| Cả internal/external timeout | DNS Service/NodeLocal/egress or DNS pods | Pod nameserver, ClusterIP/backend tests |
| A PASS, AAAA NODATA | IPv4-only Service | Service IP families, record types |
| DoT/DoH app fail, dig UDP/53 PASS | App resolver path khác | App DNS config, network/sidecar logs |
| Chỉ TCP DNS fail | DNS TCP/53 policy | `dig +tcp` vs UDP, CNI filter |
| External query nhiều NXDOMAIN suffix | `ndots:5` + search expansion | QNAME logs, Pod resolv.conf |
| Một CoreDNS replica SERVFAIL | Replica-specific sync/CPU/cache | Per-Pod logs, endpoints, targeted tests |
| Service mới tạo vẫn NXDOMAIN một số clients | Negative cache/replication timing | TTL, NodeLocal cache, API changes |
| DNS timeout khi peak load | CoreDNS throttling/query burst/upstream slow | Latency/QPS metrics, CPU, retries |

Bảng này chọn phép đo tiếp theo, **không** dùng làm bảng chẩn đoán chắc chắn. Cần cùng thời gian, qname, qtype, DNS server, source Pod và route phù hợp.

## 34. Quy trình chẩn đoán DNS Service và CoreDNS theo 12 bước

### Bước 1 — Chốt triệu chứng và phạm vi

Ghi Pod, namespace, node, app/version, timestamp, raw hostname, qtype, DNS/HTTP error, request ID. Một Pod lỗi hay cả namespace/cluster? Phân biệt chỉ tên ngắn vs FQDN.

### Bước 2 — Kiểm tra kubectl context và resource identity

Xác nhận đúng cluster/environment, Pod namespace, target Service name/namespace. Không chỉnh YAML hay DNS chỉ vì `kubectl get svc` thiếu `-n`.

### Bước 3 — Đọc effective DNS configuration trong Pod

`/etc/resolv.conf`, `dnsPolicy`, `dnsConfig` và `hostNetwork`. Xác định nameserver Pod thật dùng, search path và `ndots`.

### Bước 4 — Đối chứng tên ngắn với FQDN tuyệt đối

Hỏi `orders`, `orders.shop.svc.cluster.local.` và tùy trường hợp `orders.payments.svc.cluster.local.`, đọc rcode/qtype/server. Nếu chỉ tên ngắn fail, ưu tiên namespace/search logic.

### Bước 5 — Kiểm tra Service object, type và ports

Xác minh Service target tồn tại, ClusterIP/headless/ExternalName, selector, `port/targetPort` và IP families. Không dùng Service port thay Pod port.

### Bước 6 — Kiểm tra EndpointSlice và readiness nếu kết nối ứng dụng fail

Với ClusterIP DNS PASS, xem endpoints/ready/addressType/port. Đừng gọi Service DNS fail khi vấn đề thực là không có backend.

### Bước 7 — Kiểm tra DNS Service path

Nameserver là kube-dns ClusterIP hay NodeLocal? Xem DNS Service/EndpointSlices/CoreDNS pods, so test từ cùng Pod/node và server chỉ định phù hợp.

### Bước 8 — So UDP/TCP 53 và NetworkPolicy

Nếu DNS timeout, kiểm tra CNI enforcement, egress caller, DNS ingress, node firewall, translations; thử protocol theo quyền. Không sửa policy chỉ vì probe thiếu response.

### Bước 9 — Đọc Corefile và xác định plugin/zone

Ghi `kubernetes` zone, `forward` upstream, `cache`, `rewrite/stub`, `fallthrough` và `loop`. Phân biệt internal vs external query path.

### Bước 10 — Đọc DNS Pod/NodeLocal logs/metrics cùng timestamp

CoreDNS replicas, readiness/events, QPS/latency/rcode, upstream errors, API watch/RBAC. Không suy không có query từ `errors` log nếu không bật query log.

### Bước 11 — Kết nối tầng DNS với TCP/TLS/HTTP

Khi đã có IP/alias, dùng Service port, EndpointSlice và client app logs để kiểm tra transport/identity/status. Không tắt TLS verification để “sửa” lỗi CoreDNS.

### Bước 12 — Kết luận và hậu kiểm có kiểm soát

Lập chuỗi bằng chứng và giả thuyết chưa loại trừ; để owner phê duyệt mọi thay đổi Pod dnsPolicy, Corefile, NodeLocal, NetworkPolicy hoặc deployment. Sau đó kiểm tra FQDN/short names, UDP/TCP 53, Service response, nhiều namespaces/nodes và tác động bảo mật.

## 35. Ca thực hành A — tên ngắn chỉ dùng được trong namespace shop

**Triệu chứng:** Pod `frontend` ở `shop` kết nối `orders:8080` thành công; Pod `checkout` ở `payments` báo NXDOMAIN với cùng tên ngắn.

**Bằng chứng giả định:**

```text
shop/frontend /etc/resolv.conf search:
  shop.svc.cluster.local svc.cluster.local cluster.local
payments/checkout /etc/resolv.conf search:
  payments.svc.cluster.local svc.cluster.local cluster.local
Service:
  orders exists in shop namespace only
Query:
  orders.shop.svc.cluster.local. A -> 10.96.120.15
  orders.payments.svc.cluster.local. A -> NXDOMAIN
```

**Diễn giải:** Tên ngắn phụ thuộc namespace caller; CoreDNS trả kết quả đúng theo hai QNAME khác nhau. **Không cần restart CoreDNS** để “chia sẻ tên”. Chủ ứng dụng cần dùng Service FQDN cross-namespace hoặc cơ chế discovery phù hợp.

## 36. Ca thực hành B — Pod dnsPolicy Default dùng node resolver

**Triệu chứng:** Pod `job-legacy` không phân giải được `orders.shop.svc.cluster.local.`, nhưng các Pods khác cùng namespace vẫn PASS.

**Bằng chứng:**

```text
job-legacy spec: dnsPolicy: Default
job-legacy resolv.conf nameserver: 192.0.2.53
healthy Pod: dnsPolicy: ClusterFirst
healthy Pod nameserver: 10.96.0.10
```

**Diễn giải:** Pod lỗi có thể dùng node resolver không biết cluster zone. Xem app requirements, node DNS config, Pod owner và effective resolv.conf. Không tự đổi CoreDNS ConfigMap khi DNS query từ Pod không đến cluster DNS.

## 37. Ca thực hành C — Pod dùng dnsPolicy None và search path không có namespace

**Dữ liệu:** Pod có `dnsPolicy: None` và `dnsConfig.nameservers` đúng Cluster DNS nhưng `searches` thiếu `payments.svc.cluster.local`. FQDN `orders.shop.svc.cluster.local.` PASS, tên rút gọn `orders` FAIL.

**Phân tích:** Custom DNS policy có thể khiến search expansion không khớp tên mong đợi. Việc FQDN PASS chứng minh DNS server xử lý tên đúng; lỗi nằm ở cấu hình/resolver usage của Pod.

**Bước tiếp:** Đọc PodSpec, effective resolv.conf và runtime resolver. Owner quyết định điều chỉnh tên gọi/config; không sửa CoreDNS cho một Pod có search domain khác.

## 38. Ca thực hành D — ClusterIP A vẫn có dù không có backend Ready

**Dữ liệu:**

```text
orders.shop.svc.cluster.local. A -> 10.96.120.15
kubectl get service orders -n shop:
  ClusterIP 10.96.120.15, port 8080, targetPort 9090
EndpointSlice:
  no ready endpoints
curl http://orders.shop.svc.cluster.local:8080:
  TCP connect fails or times out
```

**Phân tích:** DNS trả đúng **Service ClusterIP**. Không có ready backend khiến Service forwarding không phục vụ request. Kiểm tra selector, readiness, targetPort, deployment/Pods; đừng tăng CoreDNS replicas làm giải pháp cho TCP failure.

## 39. Ca thực hành E — headless Service không trả địa chỉ như ClusterIP

**Dữ liệu:** `db.shop` là headless Service (`clusterIP: None`) với ba backend Pods, chỉ một endpoint hiện Ready. Query A không trả một virtual ClusterIP mà trả tập eligible endpoint IPs theo state/conditions.

**Phân tích:** Đây có thể là behavior mong đợi của headless. Nếu chỉ một IP được trả, kiểm tra EndpointSlice readiness và `publishNotReadyAddresses` trước khi gọi lỗi CoreDNS. Khi client chọn IP Pod trực tiếp, đường mạng/NetworkPolicy khác Service ClusterIP; phải kiểm tra từng endpoint.

## 40. Ca thực hành F — ExternalName trả CNAME, HTTPS mismatch

**Dữ liệu:**

```text
Service partner.shop: type ExternalName
externalName: api.partner.example
DNS query partner.shop.svc.cluster.local. -> CNAME api.partner.example.
TLS to https://partner.shop.svc.cluster.local -> hostname mismatch
```

**Phân tích:** CoreDNS đang trả CNAME đúng theo Service. ExternalName **không terminate TLS và không rewrite Host/SNI**. Chứng thư origin có thể chỉ hợp lệ cho `api.partner.example`; cần chủ ứng dụng/API thiết kế hostname/TLS phù hợp, không bỏ verification hoặc đổi CoreDNS zone mù quáng.

## 41. Ca thực hành G — chỉ Pod trên node-A DNS timeout

**Bằng chứng:**

```text
Pod payments/A on node-A: nameserver 169.254.20.10, timeout
Pod payments/B on node-B: nameserver 169.254.20.10, PASS
CoreDNS Pods: Ready; kube-dns DNS Service reachable from node-B
```

**Phân tích:** Có thể NodeLocal DNSCache của node-A, node-specific CNI/firewall hoặc node pressure. Không chứng minh CoreDNS global hỏng. Xem NodeLocal DaemonSet Pod/log đúng node, cache/upstream, node-local route và bounded query capture.

## 42. Ca thực hành H — NetworkPolicy chặn DNS egress

**Triệu chứng:** Pod thuộc app label `tier=restricted` DNS timeout tới cả internal/external, Pod cùng namespace với label khác vẫn PASS.

**Bằng chứng dự kiến:** Effective egress-deny policy chọn Pod lỗi, không có allow DNS path hợp lệ theo CNI, packet probe rời app nhưng không đến resolver hoặc bị policy counter drop. Đọc NetworkPolicy và actual Pod/namespace labels, CNI enforcement trước/sau Service translation.

**Kết luận:** Đây là giả thuyết policy có thể kiểm chứng, **không tự thêm egress allow 0.0.0.0/0:53**. Chủ security/network phải đưa ra allow DNS resolver phù hợp cả UDP/TCP 53, IP/labels thực và NodeLocal nếu áp dụng.

## 43. Ca thực hành I — external DNS SERVFAIL, Service DNS PASS

**Triệu chứng:** Pod có thể phân giải `kubernetes.default.svc.cluster.local.` và `orders.shop.svc.cluster.local.`, nhưng `api.partner.example.` trả SERVFAIL.

**Bằng chứng dự kiến:**

```text
Internal A -> NOERROR
External A -> SERVFAIL
CoreDNS Corefile (illustrative):
  kubernetes cluster.local ...
  forward . /etc/resolv.conf
CoreDNS log:
  upstream DNS lookup failed / timeout at relevant timestamp
```

**Phân tích:** Có thể plugin Kubernetes phục vụ đúng internal zone, trong khi upstream forwarder hoặc conditional stub zone gặp lỗi. Cần đọc actual Corefile, CoreDNS Pod resolver file, upstream DNS reachability/RBAC/counters, không tự sửa `kubernetes` plugin hoặc đổi tên namespace.

**Giới hạn:** External SERVFAIL chưa tự chứng minh upstream unreachable; có thể zone authoritative/DNSSEC/chính sách hoặc CoreDNS resource pressure.

## 44. Ca thực hành J — CoreDNS Corefile cấu hình sai cluster domain

**Dữ liệu:** Kubelet cấp Pod search suffix `shop.svc.company.internal`, nhưng CoreDNS `kubernetes` plugin đang phục vụ một zone khác theo một cấu hình bất thường sau migration.

**Triệu chứng:** FQDN theo Pod search path nhận NXDOMAIN hoặc bị forward sai nơi; external domain vẫn resolve được.

**Phân tích:** Pod và CoreDNS **không thống nhất cluster domain/zone ownership**. Cần đối chiếu kubelet DNS settings, effective Pod resolv.conf, Service records và Corefile được load bởi từng replica. Chỉ chủ platform mới thay cluster DNS domain hoặc Corefile sau khi đánh giá mọi workloads và rollout plan; không đổi từng Pod để che bất nhất kiến trúc.

## 45. Ca thực hành K — ndots:5 tạo nhiều query NXDOMAIN nhưng request cuối thành công

**Dữ liệu:** Một client gọi `api.partner.example`. CoreDNS metrics/logs thấy nhiều query có suffix `.payments.svc.cluster.local` và trả NXDOMAIN; cuối cùng tên absolute `api.partner.example.` trả A, ứng dụng kết nối thành công.

**Phân tích:** Với `ndots:5` và search list, các biến thể có thể được hỏi trước. **Một vài NXDOMAIN trong logs không có nghĩa user request fail**, cũng không chứng minh DNS record `api.partner.example` bị xóa.

**Phép thử:** Ghi exact qnames, qtypes, source Pod, resolver config, full request timeline và cache hits. Nếu QPS cao, owner có thể cân nhắc optimization có đo đạc; không đổi `ndots` cho cả cluster theo một ví dụ.

## 46. Ca thực hành L — tên Service mới tạo vẫn NXDOMAIN trên một số nodes

**Bối cảnh:** Sau rollout Service `offers.shop`, CoreDNS đã có data từ Kubernetes API, nhưng một số NodeLocal DNSCache hoặc app cache còn giữ negative response từ trước lúc Service tồn tại.

**Giả thuyết:** Negative caching/timing propagation, khác node/resolver path hoặc plugin sync.

**Phép thử:** Ghi creation time, DNS TTL/rcode, Pod nameserver, CoreDNS/NodeLocal source, query từng node trong cùng khoảng và Service identity. Không chạy hàng loạt flush/restart NodeLocal/CoreDNS, vì sẽ mất bằng chứng và ảnh hưởng toàn cluster.

**Kết luận:** Một query sau rollout có thể khác query trước rollout; phải có chronology, không kết luận “CoreDNS luôn trả sai” từ hai ảnh chụp khác thời điểm.

## 47. Ca thực hành M — chỉ CoreDNS replica thứ hai trả SERVFAIL

**Triệu chứng:** Truy vấn DNS qua Service ClusterIP có lúc PASS lúc SERVFAIL; CoreDNS có nhiều replicas.

**Bằng chứng dự kiến:** Khi kiểm tra theo endpoint được phép, Pod CoreDNS replica A trả đúng; replica B có lỗi API watch/RBAC/CPU hoặc timeout, còn EndpointSlice vẫn liệt kê replica B trong một khoảng.

**Phân tích:** Một lệnh `kubectl logs deployment/coredns` có thể chỉ đọc một replica và bỏ sót phần tử lỗi. Cần chọn đúng Pod logs, trạng thái ready, timing và nếu được phép hỏi từng DNS Pod endpoint để cô lập. **Không scale down ngẫu nhiên** hoặc xóa Pod B khi chưa có owner và bằng chứng.

**Giới hạn:** Trả lời thay đổi giữa các lượt cũng có thể do NodeLocal cache, QNAME khác, suffix hoặc query rơi vào path khác, không phải chắc chắn replica lỗi.

## 48. Ca thực hành N — DNS qua UDP PASS, TCP/53 FAIL

**Dữ liệu:** Một Pod query A nhỏ qua UDP bình thường, nhưng khi client/tool yêu cầu TCP DNS, kết nối/response thất bại. Workload có DNS response lớn hoặc bị truncate có thể xuất hiện lỗi ngẫu nhiên.

**Phân tích:** NetworkPolicy hoặc firewall/CNI có thể cho UDP/53 mà chặn TCP/53, hoặc CoreDNS Service/endpoint chưa sẵn sàng cho TCP protocol theo thiết kế. Kiểm tra `kubectl get svc kube-dns` và `dig +tcp` trong Pod thực, logs/counters và actual policy.

**Kết luận:** Một UDP query PASS không chứng minh toàn bộ DNS resolution đủ khả năng xử lý TCP fallback. Owner mới điều chỉnh ACL đúng DNS endpoint và scope.

## 49. Ca thực hành O — DNS A trả ClusterIP nhưng HTTP 503

**Bối cảnh:** `orders.shop.svc.cluster.local.` trả `10.96.120.15` NOERROR, TCP kết nối tới Service thành công qua proxy/ingress, nhưng HTTP trả `503`. EndpointSlice hiển thị backend không ready hoặc upstream application quá tải.

**Phân tích:** DNS đã hoàn thành vai trò trả địa chỉ Service. Ưu tiên logs proxy/app, EndpointSlice/readiness, HTTP status, targetPort, network policy theo flow và request ID; không đổi CoreDNS cache TTL để sửa 503.

**Điểm lưu ý:** Tùy cách triển khai, TCP có thể kết nối tới sidecar/proxy trước khi backend có vấn đề; cần vẽ lại từng connection thay vì giả định mọi 503 đều từ Service kube-proxy.

## 50. Ca thực hành P — Java app giữ IP cũ dù nslookup đã trả IP mới

**Triệu chứng:** Trong cùng Pod, `nslookup orders.shop.svc.cluster.local.` trả Service IP mới, nhưng ứng dụng Java vẫn gửi traffic tới IP cũ sau recreate/migration, làm requests timeout.

**Giả thuyết:** Runtime DNS cache/connection pool, app config hardcoded IP, service mesh DNS intercept hoặc log đang ghi một request cũ.

**Phép thử:** Lấy remote IP thực trong app logs/socket khi request xảy ra, xác minh JVM DNS cache settings được phép đọc, connection pool lifetime, records/TTL và CoreDNS response timeline. Nếu dùng ClusterIP Service thường, IP có thể thay khi recreate Service; một Pod app chưa restart có thể vẫn giữ old address qua cache. Không restart hàng loạt trước khi xác nhận owner và rollback.

**Kết luận:** Phép test `nslookup` đúng ở hiện tại không chứng minh socket của app đã đổi IP; root cause có thể ở caching/pooling ứng dụng, không phải CoreDNS đang trả sai.

## 51. Bài tập tự kiểm tra có đáp án

### Bài 1 — Cấu trúc DNS Service FQDN

**Đề:** Service `orders` nằm trong namespace `shop` của cluster domain `cluster.local`. Tên DNS FQDN là gì?

**Đáp án:** `orders.shop.svc.cluster.local`, dạng absolute có dấu chấm cuối là `orders.shop.svc.cluster.local.`. Với cluster domain custom, phải thay phần `cluster.local` cho đúng.

### Bài 2 — Tại sao tên ngắn orders dùng được ở shop nhưng không ở payments?

**Đáp án:** Search domains theo namespace của caller: `orders` có thể mở rộng tới `orders.shop.svc.cluster.local` từ Pod shop, nhưng Pod payments thử `orders.payments.svc.cluster.local`. Dùng FQDN target hoặc cách discovery được thiết kế; chưa đủ kết luận CoreDNS lỗi.

### Bài 3 — Mỗi Pod đều dùng nameserver ClusterIP kube-dns?

**Đáp án:** Không. `dnsPolicy`, `dnsConfig`, hostNetwork, NodeLocal DNSCache, custom DNS implementations và network setup ảnh hưởng file resolv.conf. Phải đọc trong **đúng Pod** hoặc bằng chứng tương đương.

### Bài 4 — ndots:5 có ý nghĩa gì?

**Đáp án:** Một số resolver dùng số dấu chấm trong tên để chọn khi nào thử tên nguyên dạng so với search suffixes. Tên với ít hơn 5 dấu chấm có thể thử các search-expanded names trước; behavior chi tiết tùy libc/runtime/tool.

### Bài 5 — FQDN có dấu chấm cuối dùng để làm gì?

**Đáp án:** Tên có dấu chấm cuối biểu thị DNS absolute name và giúp loại search path khỏi phép thử DNS. Không tự thay production HTTPS URL bằng trailing dot khi chưa đánh giá Host/SNI/TLS.

### Bài 6 — ClusterIP A record còn khi Service không có endpoint?

**Đáp án:** Service ClusterIP thông thường có thể vẫn có A record trỏ virtual ClusterIP, ngay cả khi EndpointSlice không có ready backends. DNS PASS không chứng minh TCP/HTTP sẽ PASS.

### Bài 7 — Headless Service trả IP kiểu nào?

**Đáp án:** Thường trả A/AAAA của các endpoints phù hợp, không trả một virtual ClusterIP. Tập địa chỉ phụ thuộc EndpointSlice, readiness và `publishNotReadyAddresses` theo cấu hình.

### Bài 8 — ExternalName tạo IP forwarding không?

**Đáp án:** Không. ExternalName thường cung cấp CNAME tới external hostname, không tự tạo virtual ClusterIP/TCP proxy. TLS Host/SNI/cert có thể cần được thiết kế riêng.

### Bài 9 — SRV record yêu cầu gì?

**Đáp án:** Service phải có named port phù hợp (và protocol). Query ví dụ `_http._tcp.orders.shop.svc.cluster.local.`; nhiều HTTP clients không sử dụng SRV tự động.

### Bài 10 — dnsPolicy Default khác ClusterFirst?

**Đáp án:** Default thường kế thừa node DNS settings qua kubelet; ClusterFirst nhằm dùng cluster DNS cho service names. Pod Default có thể không biết zone nội bộ. Phải xem effective resolv.conf, không suy từ tên policy một mình.

### Bài 11 — Với hostNetwork, dnsPolicy nào thường dùng để có cluster DNS?

**Đáp án:** `ClusterFirstWithHostNet` là lựa chọn dành cho Pod hostNetwork cần cluster-first DNS. Đọc config hiệu lực và test trong Pod thực; không ép sửa DaemonSet production không có change plan.

### Bài 12 — NXDOMAIN khác SERVFAIL thế nào?

**Đáp án:** NXDOMAIN báo tên không tồn tại trong zone/view đã hỏi; SERVFAIL nói DNS server không xử lý hoàn tất. SERVFAIL không có nghĩa tên chắc không tồn tại. Cần QNAME/QTYPE, DNS server và logs/rcode.

### Bài 13 — NOERROR với A answer rỗng có chứng minh Service không tồn tại?

**Đáp án:** Không. Có thể không có A nhưng có AAAA, hoặc query type/Service type khác. Đọc Service IP families, CNAME/headless records, qtype và authoritative zone.

### Bài 14 — CoreDNS plugin kubernetes vs forward?

**Đáp án:** Plugin `kubernetes` phục vụ những zone Kubernetes nó được cấu hình, ví dụ `cluster.local`; `forward` thường chuyển các queries còn lại tới upstream theo Corefile. Không suy từ plugin order text rằng mọi query đi qua forward.

### Bài 15 — CoreDNS Deployment Ready có đủ để chốt DNS khỏe toàn cluster?

**Đáp án:** Không. Pod caller có thể bị NetworkPolicy chặn, node-local agent lỗi, replica DNS bị lỗi từng phần, hoặc một tên/zone trả NXDOMAIN đúng thiết kế. Cần DNS probes và scope theo namespace/node.

### Bài 16 — Kube-dns Service có IP nhưng không có ready DNS EndpointSlice?

**Đáp án:** Có khả năng DNS Service traffic không được phục vụ đúng. Kiểm tra CoreDNS pod availability/readiness, DNS Service/EndpointSlice, dataplane và logs; không kết luận app DNS policy sai chỉ từ ClusterIP tồn tại.

### Bài 17 — NodeLocal cache làm sao gây sự cố chỉ một node?

**Đáp án:** Mỗi node có agent/cache/path riêng; node-A agent hoặc node egress lỗi có thể làm Pods ở node-A timeout, node-B khỏe. So placement, nameserver, daemonset pod/log per node và queries.

### Bài 18 — CNI NetworkPolicy cho UDP/53 đã đủ chưa?

**Đáp án:** Chưa chắc. DNS có thể dùng TCP/53 cho response lớn/truncated hoặc client ép TCP. Còn phải biết policy enforcement trước/sau Service DNAT, NodeLocal và CoreDNS selectors/labels thực.

### Bài 19 — dig @10.96.0.10 có đại diện cho Pod dùng NodeLocal 169.254.20.10?

**Đáp án:** Không. Chỉ định DNS server bỏ qua nameserver default của phép thử; muốn kiểm tra đường Pod thực, query không ép server và ghi SERVER, hoặc so hai servers như các phép đối chứng rõ ràng.

### Bài 20 — Nếu internal Service DNS PASS, external DNS SERVFAIL, kiểm tra gì?

**Đáp án:** Nghi CoreDNS forwarding/upstream/stub zone, node resolver, DNSSEC hoặc upstream ACL, đồng thời đọc Corefile và logs. Không khẳng định CoreDNS Kubernetes plugin hỏng nếu internal records được phục vụ bình thường.

### Bài 21 — Nếu A trả đúng ClusterIP nhưng curl timeout, có phải CoreDNS lỗi?

**Đáp án:** Chưa đủ. Cần kiểm tra Service port/targetPort, EndpointSlice, ready Pods, CNI/NetworkPolicy, service dataplane, route/TCP/TLS và application logs. DNS đã trả record.

### Bài 22 — Vì sao dig +short không đủ cho DNS error?

**Đáp án:** Nó có thể giấu DNS rcode, TTL, server/timing và một số record details. Dùng dig output đầy đủ/comments/answer để phân biệt NXDOMAIN, SERVFAIL, NODATA và timeout.

### Bài 23 — Pod debug mới PASS có chứng minh workload Pod cũng PASS?

**Đáp án:** Không. Pod debug có thể khác namespace, labels, ServiceAccount, sidecar, Node, NetworkPolicy và dnsPolicy. Nếu phải dùng debug Pod có approval, ghi differences và giới hạn kết luận.

### Bài 24 — Có nên restart CoreDNS sau một lỗi resolve orders?

**Đáp án:** Không tự động. Trước tiên xác minh tên/namespace, Pod resolv.conf, Service, DNS rcode, Corefile, NodeLocal, NetworkPolicy và CoreDNS logs. Restart có thể làm mất evidence và ảnh hưởng toàn cluster.

### Bài 25 — Khi nào đủ cơ sở nói root cause là CoreDNS configuration?

**Đáp án:** Khi có chuỗi bằng chứng: QNAME/QTYPE thuộc zone lẽ ra được CoreDNS phục vụ; đúng Pod và nameserver đã được xác minh; DNS query tới CoreDNS path, không chỉ cache/app; Corefile thực load có zone/plugin/forward/rewrite sai so với thiết kế; logs/metrics và phép thử có đối chứng loại bỏ naming/NetworkPolicy/Service dataplane; sau thay đổi có phê duyệt, query và application workflow hoạt động mà không hồi quy. Nếu thiếu mắt xích, báo “nghi CoreDNS config”, không khẳng định tuyệt đối.

## 52. Mẫu báo cáo sự cố DNS Kubernetes

```text
Incident: checkout cannot resolve cross-namespace orders service
Cluster/context: approved staging cluster-01
Time window: 2026-12-08T10:10:00+07:00 -> 10:20:00+07:00
Caller:
  Pod=checkout-7d9; namespace=payments; node=node-A
  dnsPolicy=ClusterFirst; hostNetwork=false
  image/runtime and ServiceAccount recorded if relevant
Target:
  Service=orders, namespace=shop, ClusterIP=10.96.120.15
  servicePort=8080/tcp, targetPort=9090
Application QNAME: orders
Expected FQDN: orders.shop.svc.cluster.local.
Pod resolver:
  nameserver=10.96.0.10
  search=payments.svc.cluster.local svc.cluster.local cluster.local
  ndots=5
DNS tests from same Pod:
  orders (short name): NXDOMAIN or failed in app resolver
  orders.shop.svc.cluster.local. A: NOERROR 10.96.120.15
  queried resolver IP, query time and qtype documented
Kubernetes objects:
  Service exists in shop namespace
  EndpointSlice ready conditions checked separately
CoreDNS path:
  kube-dns Service/EndpointSlices and Pod readiness observed
  Corefile actual zone verified
  No evidence of CoreDNS server outage for exact FQDN
NetworkPolicy:
  caller egress and kube-system DNS ingress reviewed
Transport:
  FQDN HTTP/TCP test to Service port pending
Hypothesis:
  short name looked up relative to caller namespace,
  while target Service is in another namespace
Confirmed:
  exact FQDN resolves to expected ClusterIP from caller Pod
Not confirmed:
  application-selected IP, full HTTP transaction after change
Recommended:
  app owner review service discovery name; make approved config fix
Post-change verification:
  verify app query, DNS rcode, TCP/TLS/HTTP status,
  check cross-namespace traffic policy and request ID
Safety:
  no CoreDNS ConfigMap, dnsPolicy or NetworkPolicy edits performed
```

**Mẫu giả định**: các kết quả chỉ dùng giảng dạy. Không điền “network policy checked”, “CoreDNS healthy” hoặc “IP selected” nếu chưa thực đo. Khi cần log DNS có QNAME nội bộ, giới hạn phạm vi/timestamp, làm sạch dữ liệu và tuân retention policy.

### 52.1. Mẫu câu kết luận dựa trên bằng chứng

> “Pod checkout trong namespace payments query tên ngắn orders không tìm được Service cùng namespace. Truy vấn absolute FQDN orders.shop.svc.cluster.local. tới resolver đã cấu hình trả ClusterIP đúng; Service orders tồn tại tại namespace shop. Bằng chứng ủng hộ lỗi đặt tên cross-namespace/search path, chưa ủng hộ lỗi CoreDNS global. Chưa có kết quả end-to-end HTTP sau khi đổi tên trong ứng dụng; cần owner xác minh.”

Câu đó phân biệt **đã quan sát**, **giả thuyết** và **bước chưa xác minh**, không tuyên bố sửa xong chỉ vì một DNS query PASS.

## 53. Checklist trước khi kết luận

- [ ] Đã ghi cluster/context, Pod, namespace caller, node, runtime/app, timestamp, request ID.
- [ ] Ghi hostname QNAME thật, QTYPE, DNS server được tool hỏi và IP family.
- [ ] Phân biệt tên ngắn, tên namespace khác, FQDN Service và trailing-dot absolute query.
- [ ] Xác định cluster domain thực; không hardcode `cluster.local` nếu cluster tùy chỉnh.
- [ ] Đọc effective `/etc/resolv.conf` của đúng Pod, nhất là `nameserver`, `search`, `ndots`.
- [ ] Đã kiểm tra `dnsPolicy`, `dnsConfig`, `hostNetwork` và DNS behavior của ứng dụng.
- [ ] Đã phân biệt result mặc định của app resolver với `dig @server` và `dig +short`.
- [ ] So A/AAAA/SRV/CNAME đúng kiểu Service và record, không coi NODATA là NXDOMAIN.
- [ ] Đã xác minh Service tên/namespace/type, ClusterIP/headless/ExternalName, ports.
- [ ] Đã xem EndpointSlice/readiness và `port/targetPort` khi DNS PASS nhưng TCP/HTTP FAIL.
- [ ] Đã phân biệt lỗi CoreDNS Service với lỗi ứng dụng Service.
- [ ] Xác định Pod dùng kube-dns ClusterIP hay NodeLocal DNSCache; so theo node.
- [ ] Kiểm tra kube-dns Service/EndpointSlice/CoreDNS replicas và server Pod readiness.
- [ ] Đã đọc Corefile thật với `kubernetes` zone, `forward`, `cache`, `fallthrough`/rewrite.
- [ ] Đã xem CoreDNS logs/metrics đúng replica/timestamp; không suy từ log `errors` không có query.
- [ ] Xem NetworkPolicy và CNI enforcement/labels thực, tách UDP/TCP 53.
- [ ] Nếu DNS timeout, khoanh ranh giới Pod→DNS Service/NodeLocal→CoreDNS→upstream→reply.
- [ ] Nếu chỉ external fail, kiểm tra forwarding/upstream/stub zone; không tự sửa cluster plugin.
- [ ] Nếu chỉ một node fail, xem NodeLocal/CNI/node pressure trước khi kết luận global outage.
- [ ] Nếu ndots gây nhiều NXDOMAIN, xem QNAME sequence và request outcome, không chỉ một log line.
- [ ] Đã xét negative cache, TTL, application DNS cache và connection reuse theo timeline.
- [ ] DNS record PASS không được thay thế kiểm tra Service dataplane, TCP/TLS/HTTP.
- [ ] Không dùng debug Pod mới như bằng chứng tương đương khi khác labels/policy/namespace.
- [ ] Không chỉnh DNSConfig/Corefile/NetworkPolicy, restart Pods hay xóa cache khi chưa có owner/rollback.
- [ ] Báo cáo rõ evidence, uncertainty, owner thay đổi và kiểm chứng sau sửa trên nhiều nodes/namespaces.

**Kết luận:** Chẩn đoán DNS trong Kubernetes phải bắt đầu từ **QNAME và namespace của Pod đang lỗi**, rồi kiểm tra search path/ndots và nameserver trong `/etc/resolv.conf`. Sau đó đối chiếu tên Service FQDN với Service object, loại Service (ClusterIP/headless/ExternalName) và EndpointSlice; phân biệt kube-dns Service, CoreDNS plugin zone và forwarding/upstream, NodeLocal DNSCache cùng NetworkPolicy/CNI. Một truy vấn NXDOMAIN có thể chỉ phản ánh sai namespace hoặc search suffix; DNS timeout không tự chứng minh CoreDNS crash; A record hợp lệ không chứng minh backend HTTP hoạt động. Khi đọc đúng query/rcode, Pod DNS policy, Corefile, logs và từng ranh giới kết nối, chúng ta mới xác định được nguồn lỗi mà không phải sửa cấu hình theo phỏng đoán. Đó là quy trình troubleshooting dựa trên bằng chứng của module `NETWORK_TROUBLESHOOTING`.




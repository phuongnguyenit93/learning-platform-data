# DNS không phân giải hoặc trả kết quả không như mong đợi

> **Chương:** Chẩn đoán hạ tầng
>
> **Bối cảnh:** Trong Kubernetes, DNS cho phép workload tìm Service và các tên bên ngoài cluster. Khi một ứng dụng gặp lỗi phân giải tên, trả IP bất ngờ hoặc kết nối sai đích, cần điều tra theo chuỗi **ứng dụng → bộ phân giải DNS trong Pod → DNS Service/CoreDNS → bản ghi Service/EndpointSlice hoặc upstream DNS** để xác định đúng nguyên nhân và khôi phục theo trạng thái mong muốn.

## 1. Nhận diện đúng sự cố DNS

Một request của ứng dụng có thể thất bại với những thông báo như:

~~~text
java.net.UnknownHostException: payment-api
curl: (6) Could not resolve host: payment-api
nslookup: can't resolve 'payment-api'
;; connection timed out; no servers could be reached
~~~

Những thông báo này chưa đủ để kết luận “CoreDNS hỏng”. Có ít nhất ba câu hỏi riêng:

1. **Ứng dụng đang truy vấn tên nào?** Tên ngắn, tên đầy đủ, nhầm namespace hoặc nhầm cluster domain?
2. **DNS trả về điều gì?** Không có bản ghi, lỗi máy chủ, hết thời gian chờ hay trả IP hợp lệ nhưng không phải IP mong muốn?
3. **Sau khi có IP, kết nối đến ứng dụng đích có thành công không?** DNS chỉ giải quyết một phần của đường truyền; DNS thành công không bảo đảm Service có endpoint khỏe.

Ví dụ: frontend ở namespace `web` gọi tên `payment-api`, nhưng Service nằm ở namespace `payments`. Với cấu hình DNS thông thường, tên ngắn `payment-api` từ Pod namespace `web` sẽ được tìm theo namespace hiện tại, như `payment-api.web.svc.cluster.local`. Nếu chỉ có `payment-api.payments.svc.cluster.local`, lỗi nằm ở **tên truy vấn**, không nhất thiết ở CoreDNS.

Ngược lại, nếu cả `kubernetes.default.svc.cluster.local` và tên ngoài cluster đều timeout từ nhiều Pod, phạm vi điều tra chuyển sang DNS Service, CoreDNS, NodeLocal DNSCache, đường mạng hoặc chính sách egress.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích Kubernetes DNS giải quyết tên Service qua `kube-dns` Service/CoreDNS, bộ phân giải trong Pod và quy tắc search domain.
- Phân biệt lỗi `NXDOMAIN`, `SERVFAIL`, timeout, bản ghi sai, cache cũ và lỗi kết nối sau phân giải.
- Dùng `kubectl`, `nslookup`/`dig`, Pod `/etc/resolv.conf`, Service, EndpointSlice và log CoreDNS để khoanh vùng.
- Kiểm tra tác động của `dnsPolicy`, `hostNetwork`, NetworkPolicy, NodeLocal DNSCache và upstream DNS.
- Xử lý theo nguồn cấu hình được quản lý, giảm tác động production, xác nhận kết quả bằng truy vấn từ đúng Pod và kiểm tra ứng dụng.

## 2. Mô hình DNS trong Kubernetes

### 2.1. Đường đi của một truy vấn

~~~mermaid
flowchart LR
    A["Ứng dụng trong Pod"] --> R["Resolver của Pod<br/>/etc/resolv.conf"]
    R --> D{"DNS đích<br/>của Pod"}
    D -->|ClusterIP DNS Service| S["Service kube-dns<br/>thường ở kube-system"]
    D -->|NodeLocal DNSCache| N["Cache DNS trên node"]
    N --> S
    S --> C["CoreDNS pods"]
    C -->|Tên thuộc cluster zone| K["Plugin kubernetes<br/>Service / EndpointSlice"]
    C -->|Tên ngoài cluster| F["Plugin forward<br/>upstream resolver"]
    F --> X["DNS bên ngoài"]
    K --> C
    X --> F
    C --> A
~~~

Sơ đồ mang tính khái niệm: NodeLocal DNSCache có thể chuyển tiếp truy vấn theo cấu hình riêng, và cluster có thể dùng DNS add-on khác CoreDNS. Trong nhiều cluster, một Service tên `kube-dns` ở namespace `kube-system` đại diện cho các Pod CoreDNS. Pod ứng dụng gửi truy vấn đến IP được ghi trong `/etc/resolv.conf`, thường là ClusterIP của DNS Service hoặc IP local do NodeLocal DNSCache cung cấp.

CoreDNS thường có các nhiệm vụ:

- Trả lời bản ghi cho Service và một số tên Kubernetes khác trong zone của cluster, ví dụ `cluster.local`, thông qua plugin `kubernetes`.
- Chuyển tiếp tên ngoài cluster, chẳng hạn `api.example.org`, đến upstream resolver qua `forward` hoặc plugin tương đương.
- Cache kết quả theo cấu hình và TTL; trong một số môi trường, NodeLocal DNSCache còn có lớp cache gần Pod.

**Đừng mặc định:** mọi cluster đều dùng domain `cluster.local`, tên Deployment `coredns`, DNS Service `kube-dns`, port quản trị hoặc IP DNS giống nhau. Đây là giá trị thường gặp; kiểm tra cấu hình thực tế trước khi can thiệp.

### 2.2. Pod dùng /etc/resolv.conf để tìm DNS

Ví dụ nội dung trong một Pod thuộc namespace `web`:

~~~text
nameserver 10.96.0.10
search web.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
~~~

- `nameserver`: nơi resolver gửi truy vấn DNS. IP trên chỉ là ví dụ; cluster khác có thể dùng IP khác, đặc biệt khi bật NodeLocal DNSCache.
- `search`: hậu tố được thử cho tên không tuyệt đối. Tên ngắn `payment-api` có thể lần lượt được xét với hậu tố namespace, zone Service và zone cluster.
- `ndots:5`: tên có ít hơn 5 dấu chấm thường bị thử với search suffix trước khi thử như tên tuyệt đối; hành vi chi tiết tùy resolver, và có thể tạo nhiều truy vấn DNS.
- Dấu chấm ở cuối, ví dụ `payment-api.payments.svc.cluster.local.`, diễn đạt một tên DNS tuyệt đối, giúp tránh việc thêm search suffix.

Tên đầy đủ **không có dấu chấm cuối** vẫn có thể được resolver thử với search path trước, ngay cả khi người đọc nghĩ rằng đó đã là FQDN. Khi chẩn đoán, dùng tên có dấu chấm cuối để kiểm tra chính xác một bản ghi, sau đó kiểm tra lại cách ứng dụng thực sự gọi.

**Lưu ý:** `ndots` ảnh hưởng đến thứ tự truy vấn và độ trễ, không trực tiếp biến một tên Service đúng thành Service khác. Đừng thay `ndots` trên diện rộng trước khi xác minh tên, domain, cache và kết quả thực tế.

### 2.3. dnsPolicy và hostNetwork

| Cấu hình Pod | Ý nghĩa vận hành | Lỗi dễ gặp |
|---|---|---|
| `dnsPolicy: ClusterFirst` | Mặc định thường dùng cho Pod bình thường; ưu tiên DNS của cluster | Không phân giải Service nếu DNS Service hoặc đường mạng đến DNS lỗi |
| `dnsPolicy: Default` | Kế thừa resolver của node theo cấu hình kubelet | Node không có search domain/không truy cập cluster DNS nên tên Service không giải được |
| `dnsPolicy: None` | Không dùng cơ chế thiết lập DNS mặc định; cấu hình qua `dnsConfig` | Thiếu hoặc sai nameserver/search khi cấu hình thủ công |
| `dnsPolicy: ClusterFirstWithHostNet` | Dành cho Pod `hostNetwork: true` cần dùng DNS của cluster | Nếu dùng `ClusterFirst` với `hostNetwork`, có thể rơi về hành vi DNS của node |

Tên `Default` ở đây nói về chính sách DNS của Pod, khác với namespace `default`. Phân biệt rõ hai khái niệm khi ghi báo cáo sự cố.

Kiểm tra trực tiếp:

~~~bash
kubectl -n web get pod <TEN_POD> -o jsonpath='{.spec.dnsPolicy}{"\n"}'
kubectl -n web get pod <TEN_POD> -o jsonpath='{.spec.hostNetwork}{"\n"}'
kubectl -n web get pod <TEN_POD> -o yaml
kubectl -n web exec <TEN_POD> -c <TEN_CONTAINER> -- cat /etc/resolv.conf
~~~

`/etc/resolv.conf` trong container mới là dữ liệu resolver mà ứng dụng thông thường nhìn thấy. Với ứng dụng có DNS library riêng, sidecar, service mesh hoặc JVM cache, đường đi thực tế có thể phức tạp hơn.

## 3. Tên và bản ghi DNS của Service

### 3.1. Tên ngắn, tên theo namespace và FQDN

Giả sử Service có:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: payment-api
  namespace: payments
spec:
  selector:
    app: payment-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
~~~

Với cluster domain mặc định thường gặp là `cluster.local`:

| Tên truy vấn | Ý nghĩa thông thường |
|---|---|
| `payment-api` | Tìm Service cùng namespace với **Pod gọi** qua search suffix |
| `payment-api.payments` | Thường được mở rộng thành Service `payment-api` trong namespace `payments`, tùy cấu hình search |
| `payment-api.payments.svc.cluster.local` | Tên đầy đủ thông dụng cho Service ở namespace `payments` |
| `payment-api.payments.svc.cluster.local.` | Tên tuyệt đối, không cần search suffix |
| `payment-api.web.svc.cluster.local.` | Service `payment-api` trong namespace `web`; là tên **khác** |

Đừng suy namespace đích từ tên ứng dụng. Nếu caller ở `web` còn Service ở `payments`, cách ổn định là dùng `payment-api.payments.svc.cluster.local` hoặc một tên rõ ràng được cấu hình cho môi trường.

### 3.2. Service ClusterIP, headless và ExternalName

| Loại Service | Trả về DNS thường gặp | Lưu ý khi diễn giải |
|---|---|---|
| `ClusterIP` bình thường | A/AAAA trỏ đến ClusterIP tương ứng với IP family có trên Service | Có DNS record **không bảo đảm** có Pod backend sẵn sàng |
| `Headless` với `clusterIP: None` và selector | A/AAAA cho những địa chỉ endpoint phù hợp, thường phụ thuộc trạng thái ready và EndpointSlice | Có thể không có record address khi không có endpoint công bố |
| `ExternalName` | CNAME trỏ đến hostname cấu hình | Không tạo proxy IP hoặc kiểm tra TLS hộ ứng dụng |
| Service có port được đặt tên | Có thể có SRV record như `_http._tcp.payment-api.payments.svc.cluster.local.` | SRV chứa thông tin cổng và tên đích; semantics khác nhau giữa Service thường và headless |

Khi truy vấn loại A/AAAA, đừng khẳng định phải nhận cả IPv4 và IPv6. Cluster chỉ có một IP family có thể không trả record của family còn lại; một phản hồi “không có AAAA” chưa phải lỗi nếu ứng dụng có thể dùng A.

**Bẫy phổ biến:** `nslookup payment-api.payments.svc.cluster.local` trả đúng ClusterIP, nhưng `curl` đến Service vẫn timeout. Nguyên nhân có thể là EndpointSlice rỗng, Pod chưa Ready, port/`targetPort` sai, NetworkPolicy, CNI hoặc ứng dụng không lắng nghe. Đây là lỗi **sau DNS**, cần chuyển hướng điều tra.

### 3.3. EndpointSlice và readiness có liên quan thế nào?

Với Service có selector, EndpointSlice đại diện cho các backend được liên kết với Service. Nếu container mới khởi động nhưng readiness probe chưa đạt, endpoint chưa sẵn sàng phục vụ lưu lượng. Với headless Service, điều này còn ảnh hưởng đến địa chỉ mà DNS công bố; `publishNotReadyAddresses` có thể điều chỉnh hành vi cho trường hợp đặc biệt như một số StatefulSet.

~~~bash
kubectl -n payments get service payment-api -o wide
kubectl -n payments describe service payment-api
kubectl -n payments get endpointslices -l kubernetes.io/service-name=payment-api -o wide
kubectl -n payments get pods -l app=payment-api -o wide
~~~

Nếu Service không có selector, EndpointSlice có thể được quản lý thủ công hoặc bởi controller khác; không thể giả định mọi backend đến từ Pod mang nhãn `app=payment-api`. Khi có selector, so sánh **selector của Service với label thực tế của Pod** trước khi kết luận lỗi DNS.

## 4. Phân biệt các kiểu phản hồi DNS

Khi có công cụ `dig`, xem phần `status` trong phản hồi. Công cụ `nslookup` có thể biểu diễn những mã trạng thái khác nhau thành thông báo đơn giản, đặc biệt ở bản BusyBox.

| Kết quả quan sát | Ý nghĩa chính | Điều tra ưu tiên |
|---|---|---|
| `NOERROR` + A/AAAA đúng | Phân giải tên thành công | Nếu request vẫn lỗi: kiểm tra endpoint, port, kết nối và ứng dụng |
| `NXDOMAIN` | Resolver/authority báo tên DNS không tồn tại | Sai tên, sai namespace, sai cluster domain, Service chưa có, search path |
| `NOERROR` nhưng không có record kiểu yêu cầu | Tên có thể tồn tại nhưng không có record phù hợp (NODATA) | Hỏi đúng A/AAAA/SRV; IP family và kiểu Service |
| `SERVFAIL` | DNS server không hoàn tất xử lý truy vấn | CoreDNS plugin/forward, upstream DNS, loop, vấn đề nội bộ |
| `REFUSED` | DNS server từ chối truy vấn | Chính sách hoặc cấu hình của resolver/upstream |
| Timeout / không truy cập được DNS | Không nhận phản hồi trong thời gian quy định | Nameserver, NetworkPolicy, firewall, CNI, CoreDNS quá tải, NodeLocal cache |
| IP khác dự kiến hoặc thỉnh thoảng đổi | Có thể hợp lệ với headless Service, nhiều IP family, cache/rollout; cũng có thể sai đích | Loại Service, EndpointSlice, TTL, cache, nguồn DNS |
| DNS trả IP nhưng kết nối lỗi | Bản ghi DNS có thể đúng, lỗi nằm sau lookup | Service/EndpointSlice, app port, TLS, policy, routing |

Một `NXDOMAIN` không tự chứng minh CoreDNS “đang chết”; CoreDNS khỏe mạnh có thể trả NXDOMAIN rất nhanh cho tên không tồn tại. Ngược lại, timeout khác bản chất với “không có tên”. Dùng sự phân biệt này để tránh sửa sai thành phần.

Các câu lệnh tham khảo nếu container có `dig`:

~~~bash
dig payment-api.payments.svc.cluster.local. A
dig payment-api.payments.svc.cluster.local. AAAA
dig +short payment-api.payments.svc.cluster.local. A
dig +tcp payment-api.payments.svc.cluster.local. A
~~~

`dig +tcp` buộc truy vấn DNS qua TCP và giúp so sánh với đường UDP thông thường. Thiếu TCP/53 đôi khi chỉ bộc lộ khi phản hồi lớn hoặc client fallback sang TCP, vì vậy cả UDP và TCP 53 đều cần được xét trong chính sách mạng.

## 5. Runbook chẩn đoán theo thứ tự

Giả sử Pod `frontend` trong namespace `web` gọi Service `payment-api` ở namespace `payments` nhưng báo `UnknownHostException`. Thay tên namespace, Pod, container và cluster domain theo môi trường thực tế.

### Bước 1 — Khoanh vùng và ghi lại tên lỗi

Thu thập:

- Tên DNS **đúng như ứng dụng sử dụng**, gồm namespace, dấu chấm, port và cách cấu hình hostname.
- Pod/namespace/node/version của caller; lỗi xảy ra ở một Pod, một node hay toàn bộ cluster.
- Lỗi từ lúc nào, có trùng rollout ứng dụng, deploy CoreDNS, thay NetworkPolicy hoặc sửa cấu hình CNI không.
- Lỗi với tên Kubernetes nội bộ, tên ngoài cluster hay cả hai.

~~~bash
kubectl -n web get pods -o wide
kubectl -n web describe pod <TEN_POD>
kubectl -n web get deployment frontend -o yaml
~~~

Nếu ứng dụng có log lỗi Java `UnknownHostException`, ghi lại hostname trước dấu “:” nhưng tránh để lộ URL chứa token, header hoặc thông tin nhạy cảm.

### Bước 2 — Thử tên Kubernetes đã biết và tên đích

Từ **chính Pod lỗi** (nếu có công cụ DNS):

~~~bash
kubectl -n web exec <TEN_POD> -c <TEN_CONTAINER> -- nslookup kubernetes.default.svc.cluster.local.
kubectl -n web exec <TEN_POD> -c <TEN_CONTAINER> -- nslookup payment-api.payments.svc.cluster.local.
kubectl -n web exec <TEN_POD> -c <TEN_CONTAINER> -- nslookup payment-api
~~~

Hai kiểu truy vấn cuối kiểm tra hai điều khác nhau: FQDN của Service đúng namespace và tên ngắn từ namespace của caller. Nếu FQDN hoạt động nhưng tên ngắn không, xét search domain và namespace. Nếu cả tên chuẩn `kubernetes.default...` cũng timeout, vấn đề rộng hơn một Service.

Để phân biệt DNS nội bộ và upstream, có thể hỏi thêm một tên công khai đã được tổ chức cho phép:

~~~bash
kubectl -n web exec <TEN_POD> -c <TEN_CONTAINER> -- nslookup example.org.
~~~

Nếu container tối giản không có `nslookup` hoặc `dig`, dùng Pod chẩn đoán tạm trong cùng namespace/chính sách mạng hoặc ephemeral debug container được tổ chức cho phép. **Không kết luận DNS lỗi chỉ vì lệnh báo “executable file not found”.** Kết quả từ debug Pod khác có thể khác Pod thật nếu DNS policy, node, service account, network policy hoặc sidecar khác nhau.

### Bước 3 — Xem resolver bên trong Pod

~~~bash
kubectl -n web exec <TEN_POD> -c <TEN_CONTAINER> -- cat /etc/resolv.conf
kubectl -n web get pod <TEN_POD> -o jsonpath='{.spec.dnsPolicy}{"\n"}'
kubectl -n web get pod <TEN_POD> -o jsonpath='{.spec.dnsConfig}{"\n"}'
kubectl -n web get pod <TEN_POD> -o jsonpath='{.spec.hostNetwork}{"\n"}'
~~~

Hỏi:

- `nameserver` có phải IP DNS đúng cho Pod hay là resolver của node không biết zone cluster?
- Search domain có chứa namespace và đúng cluster domain?
- `dnsPolicy: None` có `dnsConfig.nameservers` hợp lệ không?
- Pod có `hostNetwork: true` nhưng lại dùng `ClusterFirst` thay vì `ClusterFirstWithHostNet`?
- Pod lỗi và Pod hoạt động có `/etc/resolv.conf` khác nhau không?

Một địa chỉ `169.254.x.x` có thể là NodeLocal DNSCache trong một cấu hình cụ thể; **không** tự xem địa chỉ link-local là sai mà chưa kiểm tra kiến trúc DNS.

### Bước 4 — Kiểm tra tên Service, namespace và endpoints

~~~bash
kubectl -n payments get svc payment-api -o yaml
kubectl -n payments get endpointslices -l kubernetes.io/service-name=payment-api -o yaml
kubectl -n payments get pods -l app=payment-api -o wide
~~~

So sánh `metadata.name`, `metadata.namespace`, `spec.type`, `spec.clusterIP`, `spec.clusterIPs`, `spec.selector`, `spec.ports` và `EndpointSlice.endpoints[].conditions.ready`.

Với Service ClusterIP, **có ClusterIP nhưng EndpointSlice rỗng** thường không làm DNS Service biến mất, tuy nhiên request đến IP đó có thể thất bại. Với headless Service, endpoint chưa Ready hoặc không tồn tại có thể khiến không có địa chỉ backend được công bố. Nếu `ExternalName`, xác minh `spec.externalName` và quá trình phân giải CNAME ở upstream.

### Bước 5 — Kiểm tra DNS Service và CoreDNS

Trong cluster phổ biến:

~~~bash
kubectl -n kube-system get service kube-dns -o wide
kubectl -n kube-system get endpointslices -l kubernetes.io/service-name=kube-dns -o wide
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get deployments
kubectl -n kube-system logs deployment/coredns --tail=100 --since=15m
~~~

Lệnh `logs deployment/coredns` giả định workload tên `coredns` và được triển khai dưới dạng Deployment. Với môi trường managed hoặc addon DNS tùy chỉnh, hãy tìm đúng workload trước; không đổi manifest hệ thống chỉ vì tên Deployment khác ví dụ.

Các dấu hiệu đáng kiểm tra:

- CoreDNS replica có `Ready` hay đang Pending/CrashLoopBackOff.
- DNS Service có endpoints khỏe và port DNS đúng không.
- Sự kiện rollout gần đây; CoreDNS có thiếu CPU/RAM, bị OOMKilled hoặc probe lỗi không.
- Log có lỗi `plugin/errors`, upstream timeout, `SERVFAIL` hay sự cố truy cập Kubernetes API không.
- Nếu chỉ tên ngoài cluster lỗi, đường `forward` và upstream resolver có hoạt động không.

CoreDNS không nhất thiết log mọi truy vấn trong cấu hình mặc định. Việc log không có dòng `NXDOMAIN` hoặc timeout không đủ kết luận truy vấn chưa tới server.

### Bước 6 — Kiểm tra mạng đến DNS và chính sách

~~~bash
kubectl -n web get networkpolicies
kubectl -n kube-system get networkpolicies
kubectl -n web describe networkpolicy <TEN_POLICY>
~~~

Với default-deny egress, Pod có thể không được gửi DNS qua UDP/TCP 53. Kiểm tra cả chính sách CNI ngoài NetworkPolicy chuẩn nếu cluster dùng Cilium, Calico hoặc lớp policy khác; đừng mặc định tất cả rule đều thể hiện trong `kubectl get networkpolicy`.

Nếu Pod truy vấn IP DNS Service nhưng DNS Pod khỏe, xem thêm Service routing, kube-proxy hoặc eBPF dataplane, CNI, firewall và network policy giữa namespace caller với DNS backend. Khi bật NodeLocal DNSCache, cần kiểm tra cache agent trên **node đang chạy Pod lỗi** và đường chuyển tiếp tiếp theo, không chỉ trạng thái CoreDNS trung tâm.

### Bước 7 — So sánh theo node và thời điểm

Nếu chỉ Pod trên node A lỗi:

~~~bash
kubectl -n web get pods -o wide
kubectl -n kube-system get pods -o wide
kubectl get nodes -o wide
~~~

So sánh node của caller, node của CoreDNS, NodeLocal DNSCache (nếu có), đường CNI và thời điểm lỗi. Không vội drain node hoặc restart CoreDNS cluster-wide. Nếu lỗi chỉ bùng lên ở thời điểm tải cao, xem DNS QPS, latency, CPU, memory, cache hit/miss, rate limiting, số truy vấn phát sinh do search path và tình trạng upstream.

## 6. Dùng sơ đồ quyết định để khoanh vùng

~~~mermaid
flowchart TD
    A["Ứng dụng báo lỗi DNS"] --> B{"Từ Pod lỗi, hỏi FQDN<br/>kubernetes.default... được không?"}
    B -- "Không / timeout" --> C["Kiểm tra resolv.conf,<br/>DNS Service, CoreDNS,<br/>NodeLocal cache và mạng"]
    B -- "Được" --> D{"FQDN Service đích<br/>có giải được không?"}
    D -- "NXDOMAIN / NODATA" --> E["Kiểm tra tên, namespace,<br/>cluster domain, loại Service,<br/>endpoints của headless"]
    D -- "SERVFAIL / timeout" --> F["Kiểm tra DNS plugin,<br/>policy, upstream, tải và route"]
    D -- "Được, trả IP" --> G{"IP và loại bản ghi<br/>phù hợp không?"}
    G -- "Không" --> H["So sánh Service type,<br/>EndpointSlice, TTL/cache,<br/>DNS server được hỏi"]
    G -- "Có" --> I["Kiểm tra HTTP/TCP,<br/>Service endpoint, port,<br/>readiness và network policy"]
~~~

Đây là trình tự điều tra, không phải quy tắc bắt buộc. Trong sự cố production, có thể kiểm tra song song các nguồn **read-only** để giảm thời gian xác nhận phạm vi ảnh hưởng.

## 7. Những nguyên nhân cụ thể và cách nhận biết

### 7.1. Sai tên, sai namespace hoặc cluster domain

**Tình huống:** container ở namespace `web` gọi `redis` nhưng Service nằm ở namespace `cache`.

- `redis` có thể bị mở rộng theo `web.svc.<domain>` và nhận `NXDOMAIN`.
- `redis.cache.svc.cluster.local.` là tên tuyệt đối đúng nếu domain cluster là `cluster.local`.
- `redis.cache` có thể giải được qua search suffix của resolver Kubernetes, nhưng nên dùng tên đầy đủ trong cấu hình liên namespace để giảm mơ hồ.

**Khắc phục:** sửa hostname tại nguồn manifest/ConfigMap/Helm values và triển khai lại theo cách ứng dụng nhận cấu hình mới. Với env var, cần Pod mới; với file mount, cần xác nhận ứng dụng có reload hay không.

### 7.2. CoreDNS khỏe nhưng cấu hình resolver Pod sai

**Tình huống:** một Pod dùng `dnsPolicy: Default` và node chỉ cấu hình DNS doanh nghiệp không có zone `cluster.local`.

Kiểm tra Pod template. Với Pod bình thường cần DNS của cluster, `ClusterFirst` thường phù hợp. Với Pod có `hostNetwork: true`, xem `ClusterFirstWithHostNet`. Với `dnsPolicy: None`, phải cung cấp `dnsConfig` hợp lệ; không sao chép cấu hình tùy tiện vì có thể mất phân giải external.

Ví dụ Pod template cho workload thông thường:

~~~yaml
spec:
  dnsPolicy: ClusterFirst
  containers:
    - name: app
      image: registry.example.invalid/app:1.0.0
~~~

Đây chỉ là phần minh họa. Không thay đổi `dnsPolicy` nếu ứng dụng thực sự có yêu cầu dùng resolver riêng mà chưa đánh giá tác động.

### 7.3. Headless Service chưa có endpoint phù hợp

**Tình huống:** ứng dụng tìm `db-headless.database.svc.cluster.local`, Service có `clusterIP: None` nhưng các Pod backend chưa Ready.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: db-headless
  namespace: database
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: tcp
      port: 5432
      targetPort: 5432
~~~

Kiểm tra:

~~~bash
kubectl -n database get svc db-headless -o yaml
kubectl -n database get endpointslices -l kubernetes.io/service-name=db-headless -o yaml
kubectl -n database get pods -l app=database -o wide
~~~

Một Service headless có thể hợp lệ về mặt API nhưng chưa công bố địa chỉ backend vì không có endpoint đáp ứng điều kiện. Nếu dùng StatefulSet và DNS theo Pod cụ thể, cần xem thêm `serviceName`, `hostname`, `subdomain` và chính sách publish địa chỉ chưa Ready. Không bật `publishNotReadyAddresses` chỉ để làm bản ghi “xuất hiện”; cần hiểu khả năng kết nối trước khi readiness của backend đạt.

### 7.4. Bản ghi trả về khác do caching, rollout hoặc IP family

Trường hợp người vận hành gọi “DNS trả sai IP” thực tế có thể là:

- Đang hỏi Service **headless**, DNS trả một trong nhiều IP của backend.
- Đang hỏi Service ClusterIP cũ hoặc mới trong lúc tái tạo Service; cache giữ record đến hết TTL.
- Ứng dụng hoặc JVM đang cache tên lâu hơn dự kiến.
- Pod hỏi DNS server khác nhau, cache hoặc upstream khác nhau.
- Một bên truy vấn A, bên kia AAAA trong môi trường dual-stack.
- Có namespace/search suffix khác khiến cùng tên ngắn phân giải thành đối tượng khác.

Cách kiểm chứng: hỏi **FQDN tuyệt đối** trực tiếp từ cùng Pod; ghi thời gian truy vấn, record type, DNS server, IP trả về và giá trị Service/EndpointSlice ngay tại thời điểm đó. Nếu dùng Java, xem cơ chế cache của `InetAddress`/networkaddress.cache.ttl` và cấu hình JVM thực tế. Không tự động đổ lỗi cho CoreDNS khi một process tiếp tục dùng IP đã cache.

### 7.5. Sai lệch giữa nslookup và ứng dụng

`nslookup`/`dig` thường thực hiện truy vấn DNS trực tiếp. Ứng dụng có thể dùng OS name service, `/etc/hosts`, `nsswitch.conf`, Java resolver, proxy hoặc thư viện cache riêng. Pod cũng có thể được khai báo `hostAliases` bổ sung ánh xạ vào `/etc/hosts`.

Nếu `nslookup` trả đúng IP nhưng ứng dụng vẫn gọi sai IP, kiểm tra:

- `/etc/hosts` và `hostAliases`;
- giá trị hostname được cấu hình thực tế, có khác hostname vừa thử không;
- env var/file cấu hình đã được reload chưa;
- DNS cache của ứng dụng và kết nối keep-alive đang giữ;
- HTTP proxy, service mesh, sidecar hoặc service discovery khác DNS thuần;
- sự khác biệt record A/AAAA và cách thư viện lựa chọn địa chỉ.

Ngược lại, `nslookup` lỗi nhưng ứng dụng còn kết nối thành công có thể do cache hoặc kết nối đang mở từ trước.

## 8. NetworkPolicy có thể chặn truy vấn DNS

Một policy `Egress` mặc định chặn hết lưu lượng ra khỏi Pod có thể làm mất DNS ngay cả khi CoreDNS vẫn Ready. Với Kubernetes NetworkPolicy chuẩn, xét rule áp dụng lên **Pod caller**, các điều kiện namespace/Pod đích và cổng.

Ví dụ **chỉ minh họa phần cho phép truy vấn DNS** từ Pod `frontend` ở namespace `web` đến CoreDNS có label `k8s-app: kube-dns` trong namespace `kube-system`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-dns
  namespace: web
spec:
  podSelector:
    matchLabels:
      app: frontend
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

**Trước khi dùng:** kiểm tra label thực tế của DNS Pod và namespace. Không phải mọi cluster đều dùng `k8s-app: kube-dns`, và NamespaceSelector cần khớp namespace thật.

~~~bash
kubectl -n kube-system get pods --show-labels
kubectl get namespace kube-system --show-labels
kubectl -n web get networkpolicy -o yaml
~~~

Một NetworkPolicy có hiệu lực là tập hợp các rule cho phép từ những policy áp dụng, và không tự động cho ứng dụng đi đến backend hoặc API khác. Nếu bạn áp dụng policy mẫu vào Pod chưa có policy egress tương ứng, các kết nối ngoài DNS có thể bị chặn. Trong môi trường production, cập nhật chính sách mạng tại nguồn quản lý và kiểm tra đầy đủ luồng cần thiết.

**Ngoại lệ kiến trúc:** với NodeLocal DNSCache, Pod có thể gửi DNS đến IP local trên node thay vì trực tiếp đến CoreDNS Pod. Cách policy áp dụng cho lưu lượng này phụ thuộc CNI, chế độ triển khai và dataplane. Rule cho CoreDNS Pod ở trên **không bảo đảm** mở đường đến NodeLocal DNSCache; cần xác định IP/đường đi thật trước khi thiết kế policy.

## 9. Điều tra lỗi phân giải tên ngoài cluster

Giả sử:

~~~text
nslookup kubernetes.default.svc.cluster.local.  -> thành công
nslookup api.example.org.                       -> SERVFAIL hoặc timeout
~~~

Điều này gợi ý plugin Kubernetes vẫn trả lời bản ghi nội bộ, nhưng tuyến **forward đến upstream DNS** hoặc chính upstream có vấn đề. Các bước hợp lý:

1. Từ Pod lỗi, xác nhận tên nội bộ và tên external bằng truy vấn riêng, cùng thời điểm.
2. Từ DNS Pod, xem log/error của CoreDNS và kiểm tra cấu hình Corefile nếu môi trường cho phép.
3. Kiểm tra upstream resolver mà plugin `forward` sử dụng và khả năng kết nối từ DNS Pod/node đến upstream bằng UDP/TCP 53.
4. Kiểm tra NetworkPolicy, firewall, route, NAT và cấu hình DNS của node. Nếu CoreDNS forwarding đến resolver không hoạt động hoặc có vòng lặp, truy vấn external có thể timeout/SERVFAIL.
5. Đối chiếu hoạt động với những node/DNS Pod khác; xem thời gian lỗi có trùng thay đổi CNI, firewall hoặc DNS doanh nghiệp không.

Các lệnh đọc tham khảo:

~~~bash
kubectl -n kube-system get configmaps
kubectl -n kube-system get configmap coredns -o yaml
kubectl -n kube-system logs deployment/coredns --tail=200 --since=15m
~~~

Tên ConfigMap `coredns` và Deployment `coredns` là ví dụ phổ biến; cluster khác có thể dùng tên hoặc cơ chế quản trị DNS khác. Đọc Corefile để biết các plugin `kubernetes`, `forward`, `cache`, `errors`, `loop` hoặc `reload` được dùng như thế nào, thay vì giả định mọi Corefile giống nhau.

**Không dùng DNS public như biện pháp chữa tạm vô điều kiện.** Chuyển Pod hoặc CoreDNS sang resolver ngoài có thể phá phân giải zone nội bộ, đi ngược chính sách egress và làm lộ tên truy vấn. Điều chỉnh upstream cần theo cấu hình mạng và bảo mật của cluster.

## 10. NodeLocal DNSCache và lỗi chỉ xảy ra trên một node

Một số cluster chạy **NodeLocal DNSCache** dưới dạng DaemonSet. Pod ứng dụng có thể truy vấn cache local trước, giúp giảm độ trễ và tải DNS trung tâm. Khi một node có cache agent lỗi, những Pod chỉ trên node đó có thể thấy timeout, trong khi Pod ở node khác hoạt động bình thường.

Dấu hiệu cần đối chiếu:

| Quan sát | Hướng điều tra |
|---|---|
| Pod trên node A không giải được DNS, node B vẫn được | NodeLocal agent trên A, route/iptables/eBPF trên A, trạng thái node |
| Pod cùng node dùng `nameserver` là IP link-local | Kiểm tra có NodeLocal DNSCache và IP nào được cấu hình |
| CoreDNS trung tâm Ready nhưng query Pod timeout | Kiểm tra đường Pod → NodeLocal hoặc Pod → DNS Service; log/metrics NodeLocal |
| Tên external lỗi theo node, tên cluster vẫn được | Cache/local forwarding, upstream/network path theo node |
| Lỗi thoáng qua khi tải tăng | CPU, memory, packet loss, query rate, timeout/retry, số query do `ndots` |

Câu lệnh quan sát chung:

~~~bash
kubectl -n web get pod <TEN_POD> -o wide
kubectl -n kube-system get daemonsets
kubectl -n kube-system get pods -o wide
kubectl get node <TEN_NODE> -o wide
~~~

Tên DaemonSet/Pod của NodeLocal DNSCache khác nhau theo distribution; tìm theo workload thực tế. Nếu cluster dùng node-local-agent được quản lý bởi nhà cung cấp, nên theo đúng runbook của nền tảng, tránh xóa tài nguyên hệ thống hoặc thay đổi cấu hình kubelet trong lúc chưa xác nhận ảnh hưởng.

## 11. Bài thực hành: quan sát DNS Service và lỗi tên sai

**Mục tiêu lab:** kiểm tra tên ngắn, FQDN, ClusterIP Service, headless Service và EndpointSlice từ một Pod trong namespace riêng. Bài này chỉ yêu cầu quyền tạo tài nguyên lab, không thay đổi CoreDNS hoặc chính sách của cluster.

**Điều kiện:** cluster có DNS addon hoạt động; namespace lab được phép chạy image NGINX và BusyBox đã được phê duyệt. Nếu registry bị hạn chế, thay bằng image tương đương có sẵn trong môi trường.

### Bước 1 — Tạo manifest trong file lab-dns.yaml

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-dns
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: dns-backend
  namespace: lab-dns
spec:
  replicas: 1
  selector:
    matchLabels:
      app: dns-backend
  template:
    metadata:
      labels:
        app: dns-backend
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
---
apiVersion: v1
kind: Service
metadata:
  name: demo-api
  namespace: lab-dns
spec:
  selector:
    app: dns-backend
  ports:
    - name: http
      port: 80
      targetPort: 80
---
apiVersion: v1
kind: Service
metadata:
  name: demo-api-headless
  namespace: lab-dns
spec:
  clusterIP: None
  selector:
    app: dns-backend
  ports:
    - name: http
      port: 80
      targetPort: 80
---
apiVersion: v1
kind: Pod
metadata:
  name: dns-client
  namespace: lab-dns
  labels:
    app: dns-client
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
~~~

### Bước 2 — Triển khai và xác minh backend sẵn sàng

~~~bash
kubectl apply -f lab-dns.yaml
kubectl -n lab-dns rollout status deployment/dns-backend --timeout=120s
kubectl -n lab-dns wait --for=condition=Ready pod/dns-client --timeout=120s
kubectl -n lab-dns get pods -o wide
kubectl -n lab-dns get svc -o wide
kubectl -n lab-dns get endpointslices -l kubernetes.io/service-name=demo-api -o wide
kubectl -n lab-dns get endpointslices -l kubernetes.io/service-name=demo-api-headless -o wide
~~~

Nếu Pod chưa sẵn sàng do kéo image thất bại, đó là lỗi image/registry cần sửa trước; không diễn giải thất bại này thành lỗi DNS nếu chưa có bằng chứng.

### Bước 3 — Xem search domain và truy vấn FQDN

~~~bash
kubectl -n lab-dns exec dns-client -- cat /etc/resolv.conf
kubectl -n lab-dns exec dns-client -- nslookup kubernetes.default.svc.cluster.local.
kubectl -n lab-dns exec dns-client -- nslookup demo-api.lab-dns.svc.cluster.local.
kubectl -n lab-dns exec dns-client -- nslookup demo-api
kubectl -n lab-dns exec dns-client -- nslookup demo-api-headless.lab-dns.svc.cluster.local.
~~~

Đối chiếu các kết quả:

| Truy vấn | Kỳ vọng trên cluster có domain `cluster.local` |
|---|---|
| `kubernetes.default.svc.cluster.local.` | Trả IP của Kubernetes API Service nếu DNS cluster hoạt động |
| `demo-api.lab-dns.svc.cluster.local.` | Trả ClusterIP của Service `demo-api` |
| `demo-api` từ namespace `lab-dns` | Giải được qua search suffix trong Pod |
| `demo-api-headless.lab-dns.svc.cluster.local.` | Trả địa chỉ IP backend đang được công bố, có thể nhiều giá trị khi tăng replica |

Đừng đòi headless trả cùng IP như ClusterIP Service: đó là hai cơ chế khác nhau. Nếu cluster domain được tùy biến, thay `cluster.local` theo `/etc/resolv.conf` và cấu hình DNS thực tế.

### Bước 4 — Tạo tình huống sai tên

~~~bash
kubectl -n lab-dns exec dns-client -- nslookup does-not-exist.lab-dns.svc.cluster.local.
kubectl -n lab-dns exec dns-client -- nslookup demo-api.default.svc.cluster.local.
~~~

Kỳ vọng: tên không tồn tại có thể nhận `NXDOMAIN`; tên `demo-api.default...` là một Service **khác** với `demo-api.lab-dns...`. Kết quả có thể khác nếu cluster đã có Service trùng tên ở namespace `default`.

So sánh với truy vấn đúng; giải thích tại sao cấu hình ứng dụng sai namespace sẽ không được khắc phục bằng cách restart CoreDNS.

### Bước 5 — Thử trường hợp không có endpoint (tùy chọn)

Trong **lab riêng**, giảm số replica về 0:

~~~bash
kubectl -n lab-dns scale deployment/dns-backend --replicas=0
kubectl -n lab-dns get pods
kubectl -n lab-dns get endpointslices -l kubernetes.io/service-name=demo-api -o yaml
kubectl -n lab-dns exec dns-client -- nslookup demo-api.lab-dns.svc.cluster.local.
kubectl -n lab-dns exec dns-client -- nslookup demo-api-headless.lab-dns.svc.cluster.local.
~~~

Quan sát:

- `demo-api` là Service ClusterIP nên DNS có thể vẫn trả ClusterIP dù không còn backend.
- `demo-api-headless` không có endpoint address được công bố, nên truy vấn A có thể không trả địa chỉ backend. Mã phản hồi chi tiết phụ thuộc cách DNS plugin xử lý và cache.
- Một lần lookup thành công không đồng nghĩa request TCP đến backend sẽ thành công.

Khôi phục lab nếu muốn thử tiếp:

~~~bash
kubectl -n lab-dns scale deployment/dns-backend --replicas=1
kubectl -n lab-dns rollout status deployment/dns-backend --timeout=120s
~~~

### Bước 6 — Dọn dẹp

Chỉ xóa namespace được tạo riêng cho bài lab và sau khi chắc chắn không có tài nguyên khác cần giữ:

~~~bash
kubectl delete namespace lab-dns
~~~

### Tiêu chí hoàn thành

- Phân biệt được FQDN Service với tên ngắn và thấy tác động của namespace.
- Đọc và giải thích được `nameserver`, `search`, `ndots` của Pod.
- Nhận diện được IP trả về cho ClusterIP Service so với headless Service.
- Giải thích được vì sao ClusterIP có record DNS ngay cả khi endpoint backend rỗng.
- Từ sự cố `NXDOMAIN`/timeout/`SERVFAIL`, chọn đúng nhánh điều tra thay vì restart hệ thống tùy tiện.

## 12. Vận hành an toàn khi xảy ra sự cố DNS production

### 12.1. Xác định phạm vi trước khi can thiệp

Chia theo **Pod, namespace, node, loại tên, thời gian**:

- Chỉ một Pod lỗi: ưu tiên `dnsPolicy`, `/etc/resolv.conf`, hostname ứng dụng, cache, Pod-specific NetworkPolicy.
- Nhiều Pod cùng namespace lỗi: kiểm tra policy namespace, cấu hình release, DNS search và Service đích.
- Nhiều Pod trên một node lỗi: kiểm tra node network/NodeLocal cache.
- Nhiều namespace và node đều lỗi DNS cluster: kiểm tra DNS Service, CoreDNS, CNI, API watch và capacity.
- Chỉ external DNS lỗi: kiểm tra CoreDNS forward và upstream.
- Chỉ một Service lỗi: kiểm tra tên, namespace, kiểu Service, EndpointSlice và cache.

Không thay Corefile, xóa toàn bộ Pod CoreDNS, restart kube-proxy hay sửa cluster-wide DNS config chỉ vì một lookup đơn lẻ thất bại. Trước thao tác ảnh hưởng hệ thống, lưu lại các quan sát read-only và đánh giá khả năng làm gián đoạn nhiều workload.

### 12.2. Cấu hình và kiểm soát thay đổi

Một thay đổi DNS có thể nằm ở Helm/GitOps của ứng dụng, NetworkPolicy, CoreDNS ConfigMap, kubelet/node configuration hoặc CNI. Cần sửa tại **nguồn quản lý có thẩm quyền** để controller không ghi đè bản vá thủ công. Theo dõi rollout của ứng dụng và DNS addon nếu có thay đổi.

Khi xử lý cache, nhớ rằng bản ghi cũ có thể tồn tại ở CoreDNS, NodeLocal cache và process ứng dụng với TTL khác nhau. Không kết luận sửa thất bại ngay chỉ vì một JVM vẫn giữ IP cũ; kiểm tra trực tiếp DNS và xác định cache tầng nào chưa hết hạn.

### 12.3. Quan sát để phát hiện sớm

Nếu hệ thống có metrics cho CoreDNS, nên theo dõi:

- Tỷ lệ `NOERROR`, `NXDOMAIN`, `SERVFAIL` và lỗi theo zone/record type.
- Độ trễ truy vấn, số request, timeout hoặc lỗi forward.
- Tải CPU/RAM, số replica Ready, restart count và lỗi readiness của CoreDNS.
- Chênh lệch giữa các node khi có NodeLocal DNSCache.
- Tỷ lệ lỗi phân giải từ phía ứng dụng (ví dụ `UnknownHostException`), tách khỏi lỗi HTTP/TCP sau khi đã phân giải.
- Thời điểm thay đổi NetworkPolicy, CoreDNS/Corefile, CNI và các giá trị DNS của Pod.

Tên metric và nhãn cụ thể khác nhau theo phiên bản CoreDNS, Prometheus exporter và cách triển khai. Không dựa vào tên metric đoán trước khi xác minh endpoint metrics hiện có.

### 12.4. Đừng biến lỗi DNS thành lỗ hổng bảo mật

Giữ nguyên phạm vi egress tối thiểu; không mở tất cả cổng hoặc mọi IP chỉ để xử lý DNS. Nếu dùng resolver external, xét chính sách dữ liệu và zone nội bộ. Tránh đưa tên miền nhạy cảm, request chứa secret hoặc dữ liệu khách hàng vào ticket công khai. Với DNS-over-TLS/HTTPS ở ứng dụng hoặc egress gateway, cần xác định chính xác tuyến resolver thay vì mặc định mọi truy vấn đều đi UDP/53.

## 13. Tự kiểm tra qua tình huống

**Tình huống A:** `kubernetes.default.svc.cluster.local.` giải được, `payment-api.payments.svc.cluster.local.` trả NXDOMAIN.

**Phân tích:** DNS cluster có thể hoạt động, nhưng tên Service đích không tồn tại trong zone/namespace đang hỏi, domain sai hoặc khác loại record. Kiểm tra Service `payment-api` ở `payments` và FQDN chính xác trước.

**Tình huống B:** `nslookup payment-api.payments.svc.cluster.local.` trả đúng ClusterIP; ứng dụng HTTP timeout.

**Phân tích:** DNS đã cung cấp địa chỉ. Kiểm tra EndpointSlice, readiness, Service port/targetPort, NetworkPolicy và ứng dụng backend.

**Tình huống C:** Pod trên node A timeout DNS, Pod tương tự trên node B hoạt động; cả hai dùng IP DNS link-local.

**Phân tích:** nghi vấn NodeLocal DNSCache hoặc đường mạng trên node A; cần xem workload DNS cache và cấu hình node tương ứng, không quy toàn bộ lỗi cho upstream.

**Tình huống D:** DNS nội bộ hoạt động, còn tên bên ngoài trả SERVFAIL.

**Phân tích:** kiểm tra CoreDNS forward, upstream resolver, firewall/route đến upstream và log DNS server.

**Tình huống E:** Ứng dụng Java tiếp tục gọi IP cũ sau khi Service được tái tạo; `dig` cho IP mới.

**Phân tích:** có thể do cache trong process JVM, proxy hoặc kết nối còn mở. Ghi nhận TTL và hành vi của client, xác minh nó thật sự dùng hostname giống truy vấn đã thử.

**Tình huống F:** Headless Service không trả A record khi mọi backend Pod đều chưa Ready.

**Phân tích:** cần kiểm tra EndpointSlice và điều kiện Ready/publishNotReadyAddresses. Không suy rằng plugin DNS hỏng chỉ vì record backend không được công bố.

## 14. Checklist điều tra có thể tái sử dụng

| Thứ tự | Câu hỏi | Bằng chứng hoặc lệnh |
|---|---|---|
| 1 | Tên thật sự ứng dụng hỏi là gì, từ Pod/namespace nào? | Log ứng dụng, env, manifest, `kubectl get pod -o wide` |
| 2 | FQDN tuyệt đối có giải được từ Pod đó không? | `nslookup ...svc.<domain>.`, `dig` nếu có |
| 3 | Tên chuẩn `kubernetes.default...` có giải được không? | Truy vấn DNS nội bộ chuẩn |
| 4 | Pod đang dùng resolver nào? | `cat /etc/resolv.conf`, `dnsPolicy`, `dnsConfig`, `hostNetwork` |
| 5 | Service và endpoint có đúng không? | `kubectl get svc`, `kubectl get endpointslices`, readiness |
| 6 | DNS Service và CoreDNS có khỏe không? | `kube-system` Service/EndpointSlice, Deployment/Pod, Events, logs, metrics |
| 7 | Mạng và chính sách có cho phép DNS không? | NetworkPolicy, CNI, UDP/TCP 53, NodeLocal, route |
| 8 | Chỉ external DNS lỗi? | CoreDNS forwarding, upstream DNS, node resolvers |
| 9 | Có cache hoặc truy vấn A/AAAA khác nhau không? | `dig`/record type/TTL, JVM cache, Service type |
| 10 | Sửa ở đâu và xác nhận thế nào? | Source of truth, rollout, truy vấn lại từ Pod lỗi, kiểm tra kết nối ứng dụng |

## 15. Những nguyên tắc cần nhớ

1. **Không có kết quả DNS là một nhóm triệu chứng, không phải một nguyên nhân duy nhất.** Phân biệt tên không tồn tại, lỗi server, timeout và kết quả đúng nhưng không kết nối được.
2. **Tên Service phụ thuộc namespace và cluster domain.** Dùng FQDN tuyệt đối trong lúc chẩn đoán để tách lỗi search path khỏi lỗi bản ghi.
3. **Đọc resolver từ Pod lỗi.** `dnsPolicy`, `/etc/resolv.conf` và NodeLocal DNSCache quyết định truy vấn thực sự đi đến đâu.
4. **Đừng nhầm Service DNS với trạng thái endpoint.** ClusterIP Service có thể có bản ghi ngay khi không có backend; headless Service thường phụ thuộc endpoint có thể công bố.
5. **Tách đường DNS nội bộ và external.** Cả hai có thể đi qua CoreDNS nhưng khác plugin, upstream và rule mạng.
6. **So sánh theo node, namespace và thời gian.** Điều này giúp phân biệt lỗi cục bộ của ứng dụng, policy, NodeLocal cache với sự cố DNS hệ thống.
7. **Sửa cấu hình tại nguồn và kiểm chứng end-to-end.** Một truy vấn `nslookup` thành công là điều kiện cần để truy cập qua hostname, nhưng phải xác nhận thêm readiness, kết nối và hành vi ứng dụng.

Với cách tiếp cận từ **hostname thực tế → resolver trong Pod → DNS server → Service/EndpointSlice hoặc upstream → kết nối ứng dụng**, bạn có thể chẩn đoán DNS Kubernetes bằng bằng chứng, khắc phục đúng thành phần và duy trì vận hành an toàn cho cluster.

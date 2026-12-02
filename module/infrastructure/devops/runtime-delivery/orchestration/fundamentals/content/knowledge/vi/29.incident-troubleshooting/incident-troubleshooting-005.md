# Không kết nối được dịch vụ do DNS, tuyến mạng hoặc chính sách truy cập

Khi một ứng dụng không kết nối được dịch vụ khác trong Kubernetes, thông báo lỗi ở client thường chỉ cho biết request thất bại. Nguyên nhân có thể nằm ở phân giải tên DNS, cấu hình Service, endpoint của Pod, tuyến mạng giữa các node, CNI, NetworkPolicy, firewall hoặc gateway. Nếu xử lý theo phỏng đoán, đội vận hành dễ thay đổi sai lớp, mở quyền quá rộng hoặc làm sự cố lan sang workload khác.

Quy trình chẩn đoán hiệu quả bắt đầu từ đúng Pod nguồn và đúng đích mà ứng dụng đang gọi. Trước tiên phân biệt lỗi phân giải tên, lỗi thiết lập kết nối TCP, lỗi giao thức HTTP/TLS và lỗi authorization. Sau đó lần theo đường đi từ DNS tới Service, EndpointSlice, Pod IP, node và chính sách mạng. Mỗi bước cần một bằng chứng có thể kiểm tra lại.

## 1. Phân loại triệu chứng trước khi thay đổi cấu hình

Thông báo từ ứng dụng thường gợi ý lớp gặp lỗi:

| Triệu chứng | Lớp nghi ngờ | Kiểm tra đầu tiên |
| --- | --- | --- |
| `no such host`, `NXDOMAIN` | DNS hoặc tên đích | Tên Service, namespace, cluster domain và DNS response |
| DNS query timeout | Đường tới DNS resolver | Pod egress UDP/TCP 53, CoreDNS/NodeLocal DNSCache và route |
| `SERVFAIL` | DNS server/upstream | CoreDNS logs, plugin, upstream resolver và API watch |
| `connection refused` | TCP đã tới đích nhưng không có listener phù hợp hoặc port sai | Service port, targetPort, container listener và endpoint |
| `i/o timeout`, TCP timeout | Packet bị drop, route lỗi hoặc backend không phản hồi | NetworkPolicy, CNI, firewall, route và Pod IP |
| `no route to host` | Routing hoặc đường mạng | Pod/node route, CNI, node condition và firewall |
| `connection reset` | Kết nối bị đóng giữa chừng | Ứng dụng, proxy, conntrack, MTU hoặc thiết bị mạng |
| HTTP `401` hoặc `403` | Authentication/authorization ở gateway hoặc ứng dụng | Token, identity, role và policy ứng dụng |
| HTTP `502`, `503`, `504` | Proxy/gateway không gọi được backend hoặc backend không khỏe | Route, Service, EndpointSlice, health check và upstream logs |
| TLS handshake/SAN error | TLS, SNI hoặc certificate | Hostname, certificate chain, trust bundle và thời hạn |

Các dấu hiệu trên là hướng khoanh vùng, không phải kết luận tuyệt đối. Ví dụ `connection refused` có thể do ứng dụng không listen, `targetPort` sai hoặc dataplane trả reject khi không có backend; cần đối chiếu EndpointSlice và kiểm tra trực tiếp Pod.

Phân biệt ba tầng:

1. **Name resolution:** hostname có được phân giải thành địa chỉ mong muốn không?
2. **Network transport:** từ Pod nguồn có mở được kết nối tới địa chỉ và port đích không?
3. **Application protocol và authorization:** dịch vụ có nhận TLS/HTTP/gRPC request và cho phép identity hiện tại không?

HTTP `403` không phải bằng chứng NetworkPolicy chặn packet. NetworkPolicy thường làm traffic bị drop hoặc không thể kết nối; quyền ở API server hoặc ứng dụng được kiểm tra ở tầng authorization riêng.

## 2. Quy trình triage an toàn

Trước khi thay đổi policy hoặc route, ghi nhận phạm vi ảnh hưởng và thời điểm bắt đầu:

- Một Pod, một Deployment, một namespace hay nhiều namespace bị ảnh hưởng?
- Chỉ một đích hay mọi dịch vụ trong cluster?
- Chỉ traffic cùng node, traffic liên node hay traffic đi ra ngoài cluster?
- Chỉ một phiên bản mới hoặc sau một thay đổi DNS, CNI, firewall, NetworkPolicy?
- Lỗi liên tục hay theo từng đợt, theo zone hoặc theo node?
- Request thất bại ở bước phân giải tên, mở TCP, TLS hay nhận HTTP response?

Trình tự triage:

1. Ghi lại source Pod, namespace, labels, node, Service/FQDN đích, port, protocol và timestamp.
2. Kiểm tra DNS từ chính network namespace của Pod nguồn.
3. Nếu DNS đúng, kiểm tra Service, port mapping và EndpointSlice.
4. Thử kết nối tới ClusterIP/Service DNS và Pod IP để tách lỗi Service dataplane khỏi Pod network.
5. Kiểm tra NetworkPolicy ở cả phía egress của nguồn và ingress của đích.
6. Nếu lỗi liên node hoặc liên zone, kiểm tra CNI, route, MTU và hạ tầng mạng.
7. Nếu kết nối TCP thành công, kiểm tra TLS, HTTP status và quyền ứng dụng.
8. Chỉ thay đổi một lớp đã có bằng chứng; kiểm tra lại từ cùng nguồn và ghi nhận kết quả.

Trong sự cố production, ưu tiên khôi phục theo thay đổi gần nhất đã biết là nguyên nhân. Không xóa hàng loạt NetworkPolicy, restart toàn bộ CoreDNS hoặc thay đổi route trên nhiều node khi chưa xác định blast radius.

## 3. Kiểm tra từ đúng Pod nguồn

DNS và NetworkPolicy có thể phụ thuộc namespace, Pod labels, node và CNI. Vì vậy, kiểm tra từ laptop, node shell hoặc một Pod debug bất kỳ có thể cho kết quả khác với ứng dụng thực tế.

Thu thập danh tính Pod nguồn:

~~~bash
kubectl get pod <source-pod> -n <source-namespace> -o wide
kubectl get pod <source-pod> -n <source-namespace> --show-labels
kubectl describe pod <source-pod> -n <source-namespace>
~~~

Ghi lại namespace, labels, node, container/image version, ServiceAccount nếu gọi Kubernetes API, nội dung `/etc/resolv.conf` và hostname/port/protocol thực tế từ config hoặc logs.

Nếu image ứng dụng không có `dig`, `curl` hoặc `nc`, dùng ephemeral container nếu cluster cho phép:

~~~bash
kubectl debug -it pod/<source-pod> -n <source-namespace> \
  --image=<approved-debug-image> --target=<container-name> -- sh
~~~

Ephemeral container chia sẻ network namespace của Pod nên hữu ích để kiểm tra route và kết nối trong cùng Pod. Cần dùng image debug đã được phê duyệt và tuân thủ quyền truy cập của cluster.

Nếu không thể dùng ephemeral container, tạo Pod debug trong cùng namespace và gắn labels tương ứng để kiểm tra NetworkPolicy theo selector. Pod debug riêng vẫn có thể khác ServiceAccount, node, sidecar hoặc security context; ghi rõ khác biệt trước khi kết luận. Không dùng kết quả từ một Pod không cùng identity để chứng minh policy của workload gốc đang đúng.

## 4. Kiểm tra DNS

### 4.1. Đọc resolver cấu hình trong Pod

~~~bash
cat /etc/resolv.conf
~~~

Thông thường sẽ thấy:

- `nameserver`: địa chỉ DNS resolver mà Pod sử dụng; có thể là kube-dns Service IP hoặc NodeLocal DNSCache.
- `search`: các suffix được resolver thử tự động, thường bao gồm namespace, `svc` và cluster domain.
- `options ndots`: số dấu chấm cần có trước khi tên được coi là tên tuyệt đối.

Không giả định cluster domain luôn là `cluster.local`. Đây là giá trị phổ biến nhưng có thể được cấu hình khác. Khi cần tên tuyệt đối, dùng FQDN với dấu chấm cuối nếu công cụ/client hỗ trợ, ví dụ `orders-api.orders.svc.<cluster-domain>.`.

### 4.2. Phân giải Service theo FQDN

Tên Service dạng thông dụng:

~~~text
<service>.<namespace>.svc.<cluster-domain>
~~~

Ví dụ, Service `catalog` trong namespace `store` có thể được truy vấn bằng:

~~~bash
nslookup catalog.store.svc.<cluster-domain>
dig catalog.store.svc.<cluster-domain>
getent hosts catalog.store.svc.<cluster-domain>
~~~

Từ cùng namespace, tên ngắn như `catalog` có thể hoạt động nhờ search domains. Từ namespace khác, tên ngắn có thể trỏ tới Service cùng tên trong namespace của Pod nguồn hoặc không tìm thấy. Dùng FQDN trong kiểm thử liên namespace để loại bỏ sự mơ hồ.

### 4.3. Diễn giải DNS response

| Kết quả | Ý nghĩa | Hướng kiểm tra |
| --- | --- | --- |
| `NOERROR` kèm A/AAAA | Có bản ghi phù hợp | Tiếp tục kiểm tra TCP tới địa chỉ nhận được |
| `NXDOMAIN` | Tên không tồn tại trong vùng DNS được hỏi | Kiểm tra spelling, namespace, Service, cluster domain và search suffix |
| `NOERROR` nhưng không có answer | Tên có thể tồn tại nhưng không có record phù hợp | Kiểm tra headless Service, endpoint, loại query A/AAAA và readiness |
| `SERVFAIL` | Resolver không xử lý được truy vấn | CoreDNS logs, plugin Kubernetes, API connectivity hoặc upstream |
| `REFUSED` | Resolver từ chối query | DNS server policy, ACL hoặc cấu hình |
| Timeout | Không nhận được response | Route, NetworkPolicy, resolver availability, UDP/TCP 53 và node-local path |

Service kiểu ClusterIP thông thường có DNS record trỏ tới ClusterIP ngay cả khi chưa có Pod backend Ready. Vì vậy, DNS trả IP đúng nhưng kết nối không thành công có thể là lỗi EndpointSlice, selector hoặc network dataplane.

Headless Service (`clusterIP: None`) trả record dựa trên endpoint/Pod theo cấu hình publish readiness. Nếu chưa có endpoint phù hợp, kết quả DNS có thể không có địa chỉ. Đây là khác biệt quan trọng khi chẩn đoán StatefulSet và service discovery.

### 4.4. Kiểm tra cả UDP và TCP 53

DNS thường dùng UDP, nhưng TCP cũng cần thiết cho response lớn, truncation và một số tình huống retry. NetworkPolicy egress chỉ cho UDP 53 có thể khiến query bình thường chạy nhưng query lớn hoặc TCP fallback thất bại.

Nếu có `dig`:

~~~bash
dig +time=2 +tries=1 catalog.store.svc.<cluster-domain>
dig +tcp +time=2 +tries=1 catalog.store.svc.<cluster-domain>
~~~

Nếu chỉ có `nslookup`, dùng truy vấn cơ bản rồi kiểm tra resolver và đường tới DNS bằng các công cụ mạng có sẵn. Không kết luận DNS hoạt động chỉ từ việc ping địa chỉ resolver; ICMP có thể bị chặn dù UDP/TCP 53 vẫn hoạt động, hoặc ngược lại.

### 4.5. Kiểm tra CoreDNS và NodeLocal DNSCache

~~~bash
kubectl get svc kube-dns -n kube-system -o wide
kubectl get endpointslice -n kube-system \
  -l kubernetes.io/service-name=kube-dns -o wide
kubectl get pods -n kube-system -o wide
kubectl describe pod <coredns-pod> -n kube-system
kubectl logs <coredns-pod> -n kube-system --since=15m
kubectl get events -n kube-system --sort-by=.metadata.creationTimestamp
~~~

Tên label của CoreDNS Pod thay đổi theo cách cài đặt. Xác định đúng Deployment/Pod rồi kiểm tra:

- CoreDNS Pod Ready và có đủ replica không?
- kube-dns Service có EndpointSlice trỏ tới CoreDNS Pod không?
- CoreDNS có lỗi đọc Kubernetes API hoặc watch Service/EndpointSlice không?
- Có lỗi forward tới upstream resolver khi truy vấn external domain không?
- CPU/memory throttling, restart hoặc saturation có tăng không?
- CoreDNS ConfigMap có thay đổi gần thời điểm sự cố không?

Nếu cluster dùng NodeLocal DNSCache, Pod có thể gửi query tới địa chỉ link-local trên node thay vì ClusterIP kube-dns. Khi đó cần kiểm tra DaemonSet NodeLocal DNSCache, logs và route local. NetworkPolicy với selector Pod có thể không mô tả đầy đủ đường tới một resolver hostNetwork; hành vi phụ thuộc CNI và cấu hình node-local. Kiểm tra tài liệu dataplane đang dùng trước khi thêm rule theo IP.

### 4.6. Search path và `ndots`

Một tên không có dấu chấm có thể được resolver thử với nhiều search suffix trước khi query tên tuyệt đối. Với `ndots:5`, hostname có ít hơn năm dấu chấm thường được thử qua search domains trước. Điều này có thể tạo nhiều DNS query, tăng latency hoặc làm lộ lỗi khi suffix không đúng.

Đối với external hostname, kiểm tra query thực tế bằng `dig` và `/etc/resolv.conf`. Nếu cần, dùng FQDN có dấu chấm cuối trong cấu hình client để tránh thử search suffix ngoài ý muốn. Chỉ thay `ndots` sau khi đo tác động tới ứng dụng và DNS load.

## 5. Kiểm tra Service và EndpointSlice

Nếu DNS trả về IP hợp lệ, xác nhận Service có đúng selector và port mapping:

~~~bash
kubectl get svc <service-name> -n <service-namespace> -o yaml
kubectl describe svc <service-name> -n <service-namespace>
kubectl get pods -n <service-namespace> --show-labels -o wide
kubectl get endpointslice -n <service-namespace> \
  -l kubernetes.io/service-name=<service-name> -o yaml
~~~

### 5.1. Kiểm tra selector và endpoint

Service selector phải khớp labels của Pod backend. Nếu selector sai, Service có thể tồn tại và DNS vẫn trả ClusterIP nhưng EndpointSlice không có endpoint phù hợp.

Kiểm tra selector trong Service, labels thực tế trên Pod, Pod condition `Ready=True`, địa chỉ/port trong EndpointSlice, các condition `ready`/`serving`/`terminating` và `publishNotReadyAddresses` nếu workload cần hành vi đó.

Với Service không có selector, EndpointSlice có thể được quản lý thủ công hoặc bởi controller khác. Không mặc định rằng mọi endpoint đều được tạo từ Pod selector.

### 5.2. Kiểm tra port mapping

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: store
spec:
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Nếu `targetPort` là tên, container backend phải khai báo containerPort có cùng tên và đúng số port. `port` là cổng Service mà client gọi; `targetPort` là cổng backend. Không nhầm `containerPort` với việc ứng dụng chắc chắn đang listen ở port đó: khai báo containerPort không tự mở socket.

~~~bash
kubectl get pod <backend-pod> -n store -o yaml
kubectl exec <backend-pod> -n store -- sh -c 'ss -lnt'
~~~

Lệnh `ss` có thể không có trong image. Dùng debug container hoặc công cụ phù hợp nếu cần.

### 5.3. Tách lỗi Service VIP khỏi Pod network

Từ Pod nguồn, thử lần lượt Service DNS name/port, ClusterIP/Service port, rồi Pod IP/targetPort của từng backend:

~~~bash
nc -vz -w 3 catalog.store.svc.<cluster-domain> 80
nc -vz -w 3 <cluster-ip> 80
nc -vz -w 3 <pod-ip> <target-port>
curl -sv --connect-timeout 3 http://catalog.store.svc.<cluster-domain>:80/healthz
~~~

Diễn giải:

- Pod IP thành công nhưng ClusterIP thất bại: kiểm tra Service dataplane, kube-proxy hoặc eBPF service implementation, port mapping và conntrack.
- ClusterIP thành công nhưng DNS name thất bại: tập trung vào resolver/search path hoặc client DNS cache.
- Pod IP và ClusterIP đều thất bại: kiểm tra backend listener, NetworkPolicy, Pod routing và node firewall.
- Một backend thành công, backend khác thất bại: kiểm tra Pod readiness, node/zone, image/config và network path của từng backend.

`kubectl port-forward` tạo tunnel qua API server tới Pod/Service và có thể bỏ qua đường Service dataplane hoặc NetworkPolicy mà traffic Pod-to-Pod sử dụng. Port-forward thành công không chứng minh ứng dụng khác trong cluster có thể kết nối bình thường.

## 6. Kiểm tra NetworkPolicy

NetworkPolicy điều khiển traffic tới/từ Pod dựa trên namespace, Pod selector, IP block, port và protocol. Policy chỉ có hiệu lực khi CNI/plugin của cluster hỗ trợ và thực thi NetworkPolicy. Tạo object NetworkPolicy trong API mà CNI không hỗ trợ không đồng nghĩa traffic đã được lọc.

### 6.1. Cơ chế ingress và egress

- Nếu Pod được chọn bởi policy có `policyTypes: [Ingress]`, traffic vào Pod bị giới hạn theo các ingress rules áp dụng.
- Nếu Pod được chọn bởi policy có `policyTypes: [Egress]`, traffic ra khỏi Pod bị giới hạn theo các egress rules áp dụng.
- Nhiều NetworkPolicy cùng chọn một Pod có quy tắc allow mang tính cộng gộp; traffic được phép nếu ít nhất một rule phù hợp trong nhóm policy áp dụng cho hướng đó cho phép.
- Với kết nối Pod A tới Pod B, nếu A bị egress-isolated thì egress policy của A phải cho phép; nếu B bị ingress-isolated thì ingress policy của B cũng phải cho phép. Cả hai phía đều phải cho phép khi cùng bị cô lập.

Policy ingress không tự cho phép egress và ngược lại. Một policy cho phép TCP 8080 vào backend không tự mở đường DNS hoặc kết nối từ backend tới database.

### 6.2. Kiểm tra policy đang chọn Pod nào

~~~bash
kubectl get networkpolicy -A
kubectl describe networkpolicy <policy-name> -n <namespace>
kubectl get pod <source-pod> -n <source-namespace> --show-labels
kubectl get pod <destination-pod> -n <destination-namespace> --show-labels
~~~

Đọc `podSelector`, `namespaceSelector`, `policyTypes`, `ingress`, `egress` và ports. Xác minh selector có thực sự chọn Pod nguồn/đích không. Label namespace chuẩn `kubernetes.io/metadata.name` thường hữu ích để chọn namespace theo tên.

Trong một peer, `namespaceSelector` và `podSelector` cùng xuất hiện được hiểu là phép AND: Pod phải thuộc namespace được chọn và đồng thời khớp Pod selector. Hai peer riêng biệt trong danh sách `from` hoặc `to` là các lựa chọn OR. Nhầm AND/OR là nguyên nhân phổ biến khiến rule quá rộng hoặc không khớp.

### 6.3. Default deny và cho phép DNS

Một policy egress default-deny có thể chặn cả DNS. Nếu workload cần phân giải tên, phải cho phép đường tới resolver thực tế bằng UDP và TCP 53.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: store
spec:
  podSelector:
    matchLabels:
      app: catalog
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

Đây là ví dụ cần điều chỉnh theo labels CoreDNS thực tế và CNI. `namespaceSelector` cùng `podSelector` trong một peer yêu cầu cả hai selector cùng khớp. Nếu cluster dùng NodeLocal DNSCache hoặc resolver khác, đích thực tế có thể không phải Pod CoreDNS; xác minh `/etc/resolv.conf`, route và cách CNI áp dụng policy trước khi dùng rule này.

Vì policy này chọn Pod cho egress isolation và chỉ cho phép DNS, các kết nối egress khác vẫn cần được cho phép bởi rule phù hợp. Có thể đặt các rule allow ứng dụng trong policy này hoặc trong NetworkPolicy khác cùng chọn Pod; các rule allow được cộng gộp.

### 6.4. Cho phép traffic giữa hai nhóm workload

Ví dụ backend `catalog` chỉ nhận TCP 8080 từ Pod `frontend` trong namespace `web`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-web-to-catalog
  namespace: store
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
              kubernetes.io/metadata.name: web
          podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Rule trên chọn Pod đích `app=catalog` trong namespace `store`; nguồn phải là Pod `app=frontend` trong namespace `web`; port 8080 là port của Pod đích. Cần kiểm tra frontend có egress isolation hay không. Nếu có, phải có egress rule tương ứng ở namespace `web`.

### 6.5. Kiểm tra DNS egress và ứng dụng egress độc lập

Một Pod có thể phân giải tên thành công nhưng kết nối dịch vụ vẫn bị egress policy chặn. Kiểm tra từng đích và port:

- DNS resolver: UDP/TCP 53.
- API backend: port thực tế của Service/Pod.
- Database/cache/queue: port tương ứng.
- External API: egress gateway, NAT hoặc FQDN policy của CNI nếu có.

NetworkPolicy chuẩn Kubernetes không có selector FQDN. Rule `ipBlock` chỉ khớp CIDR; nếu external IP thay đổi, policy có thể nhanh chóng lỗi thời. Một số CNI cung cấp FQDN policy như tính năng riêng; không giả định cú pháp hoặc semantics của extension đó áp dụng cho mọi cluster.

### 6.6. Kiểm tra policy theo hướng traffic

Với kết nối frontend → backend:

1. Xác nhận frontend Pod có bị egress-isolated không.
2. Xác nhận egress rule của frontend cho phép backend IP/Pod/namespace và port.
3. Xác nhận backend Pod có bị ingress-isolated không.
4. Xác nhận ingress rule của backend cho phép frontend identity và port.
5. Kiểm tra CNI có enforce policy trên node nguồn và node đích không.
6. Kiểm tra route và firewall bên dưới nếu cả hai policy đã cho phép.

Không mở `0.0.0.0/0` hoặc cho phép toàn bộ namespace chỉ để làm hết lỗi. Dùng rule tối thiểu theo source identity, destination identity, port và protocol.

## 7. Kiểm tra tuyến mạng và CNI

Nếu DNS, Service selector, EndpointSlice và policy đều đúng nhưng kết nối vẫn timeout hoặc không có route, chuyển sang lớp Pod/node network.

### 7.1. Xác định lỗi cùng node hay liên node

So sánh source Pod gọi backend trên cùng node, trên node khác, ở zone khác nếu cluster nhiều zone, và từ Pod khác cùng node/namespace.

Nếu cùng node thành công nhưng liên node thất bại, tập trung vào overlay/underlay route, tunnel, MTU, security group, NACL, firewall và CNI node agent.

### 7.2. Kiểm tra node và Pod placement

~~~bash
kubectl get pods -n <namespace> -o wide
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl get pods -n kube-system -o wide
kubectl get ds -n kube-system
~~~

Kiểm tra:

- Node `Ready` và network-related conditions.
- Pod source/destination có bị đặt lên node mới hoặc node vừa upgrade không?
- CNI DaemonSet có Pod Ready trên mọi node liên quan không?
- CNI agent có restart, crash hoặc lỗi cấp IP/route không?
- Node có `NetworkUnavailable` hoặc route/interface bất thường không?
- Sự cố chỉ xảy ra với một subnet, node pool hoặc zone không?

Tên và namespace của CNI DaemonSet phụ thuộc sản phẩm triển khai. Xác định Pod agent đúng trên node bị ảnh hưởng rồi đọc logs/events; không giả định mọi cluster đều dùng cùng CNI hoặc cùng lệnh chẩn đoán.

### 7.3. Kiểm tra route bên trong Pod và node

~~~bash
ip addr
ip route
ip route get <destination-ip>
ss -nt
nc -vz -w 3 <destination-ip> <port>
~~~

Trong Pod, route mặc định thường trỏ tới gateway của Pod network. Địa chỉ gateway và cách chuyển tiếp phụ thuộc CNI. Trên node, route có thể dùng tunnel, route trực tiếp hoặc eBPF dataplane. Không chỉnh route thủ công khi CNI đang quản lý chúng; thay đổi ngoài controller có thể bị ghi đè hoặc làm mất kết nối node.

### 7.4. MTU và packet fragmentation

MTU không phù hợp có thể làm handshake nhỏ thành công nhưng request lớn bị treo hoặc reset, đặc biệt trong overlay/tunnel. Dấu hiệu thường là TCP connect thành công nhưng TLS handshake hoặc response lớn bị treo; chỉ một số đường liên node/zone bị lỗi; lỗi xuất hiện sau thay đổi encapsulation, VPN hoặc network path.

Kiểm tra MTU của interface Pod, veth, tunnel và underlay theo CNI/cloud network design. `ping` với DF/packet size có thể hữu ích khi ICMP được cho phép; kết quả ping không thay thế kiểm tra TCP/HTTP. Không giảm MTU ngẫu nhiên trên node production.

### 7.5. Conntrack, SNAT và firewall

Service dataplane có thể dùng conntrack/NAT. Bảng conntrack đầy, entry stale hoặc SNAT port exhaustion có thể gây lỗi kết nối theo đợt. Firewall, security group và NACL có thể chặn traffic dù NetworkPolicy cho phép.

Kiểm tra theo hạ tầng đang dùng: node conntrack usage/drop counters; kube-proxy logs/rules nếu dùng kube-proxy; eBPF service map/counters nếu CNI thay kube-proxy; SNAT/NAT gateway capacity; security group/NACL/firewall giữa subnet; route table và return path.

Không chạy lệnh flush conntrack hoặc restart dataplane trên diện rộng như bước thử đầu tiên. Các thao tác này có thể làm rớt kết nối đang hoạt động; cần xác định node/phạm vi và có kế hoạch phục hồi.

## 8. Kiểm tra Ingress, Gateway và đường vào cluster

Nếu lỗi chỉ xuất hiện từ bên ngoài cluster, kiểm tra đường đi:

~~~text
Client
  -> DNS public/private
  -> Load Balancer / firewall
  -> Ingress Controller hoặc Gateway
  -> Route / VirtualService
  -> Kubernetes Service
  -> EndpointSlice
  -> Backend Pod
~~~

~~~bash
kubectl get ingressclass,ingress -A
kubectl describe ingress <ingress-name> -n <namespace>
kubectl get svc -n <gateway-namespace>
kubectl get endpointslice -n <backend-namespace> \
  -l kubernetes.io/service-name=<service-name> -o wide
~~~

Nếu dùng Gateway API, kiểm tra `Gateway`, `HTTPRoute`/`GRPCRoute` và các conditions `Accepted`, `Programmed`, `ResolvedRefs` theo controller hỗ trợ. Không giả định mọi cluster đã cài Gateway API CRD.

Phân loại:

- DNS public/private sai: kiểm tra zone, record, TTL và resolver của client.
- Load Balancer không healthy: kiểm tra health check, listener, target group, node/Pod mode và firewall.
- Gateway/Ingress không nhận route: kiểm tra host/path, class/controller, backend reference và TLS.
- Gateway nhận request nhưng trả 502/503: kiểm tra Service/EndpointSlice và upstream connection.
- Backend trả 401/403: kiểm tra auth policy, identity và application authorization.

## 9. Phân biệt NetworkPolicy với RBAC và quyền ứng dụng

Ba loại quyền thường bị nhầm:

| Cơ chế | Bảo vệ gì? | Ví dụ lỗi |
| --- | --- | --- |
| NetworkPolicy/CNI | Pod nào được gửi/nhận packet tới địa chỉ, port, protocol nào | TCP timeout hoặc traffic bị drop |
| Kubernetes RBAC | Identity nào được gọi Kubernetes API và thao tác resource nào | `kubectl`/client API nhận 403 Forbidden |
| Application/Gateway authorization | User/service identity nào được phép thực hiện API operation | HTTP 401/403 từ gateway hoặc ứng dụng |

Nếu ứng dụng gọi Kubernetes API và nhận 403, kiểm tra ServiceAccount, token và Role/RoleBinding:

~~~bash
kubectl auth can-i get services \
  --as=system:serviceaccount:<namespace>:<service-account> \
  -n <namespace>
~~~

Lệnh trên kiểm tra quyền với Kubernetes API theo identity được chỉ định; nó không kiểm tra NetworkPolicy hoặc quyền trong database/API nghiệp vụ. Không tăng quyền ServiceAccount chỉ để xử lý lỗi TCP timeout.

## 10. Bảng quyết định theo kết quả kiểm tra

| Kết quả | Khoanh vùng tiếp theo |
| --- | --- |
| FQDN sai, DNS NXDOMAIN | Tên Service, namespace, cluster domain, search path, object Service |
| DNS timeout từ một Pod | Egress DNS policy, route/resolver local, Pod labels và node |
| DNS timeout từ nhiều namespace/node | CoreDNS/NodeLocal, DNS Service endpoint, CNI hoặc node network |
| DNS trả ClusterIP, EndpointSlice rỗng | Service selector, Pod labels/readiness, target controller |
| Pod IP hoạt động, ClusterIP lỗi | Service port mapping, kube-proxy/eBPF, conntrack |
| Cùng node được, liên node lỗi | CNI tunnel/route, MTU, node firewall, cloud SG/NACL |
| Egress tới một external CIDR lỗi | Egress policy, NAT, route table, firewall và return path |
| TCP hoạt động, HTTP 403 | Gateway/application auth, token, role/permission |
| TLS handshake lỗi | SNI, certificate, trust chain, protocol/cipher và gateway TLS config |
| Chỉ một backend lỗi | Pod/node cụ thể, listener, readiness, CNI agent và local policy |
| Chỉ sau rollout mới lỗi | Manifest, labels, Service selector, policy selector, port và image/config |

## 11. Ví dụ runbook: một ứng dụng không gọi được API nội bộ

Giả sử Pod `checkout` trong namespace `shop` không gọi được `catalog` trong namespace `store` qua TCP 8080.

### Bước 1: Ghi nhận đích thực tế

Xác nhận config ứng dụng dùng:

~~~text
catalog.store.svc.<cluster-domain>:8080
~~~

Ghi Pod nguồn, labels, node, ServiceAccount, image và thời điểm bắt đầu lỗi.

### Bước 2: Kiểm tra DNS từ Pod nguồn

~~~bash
cat /etc/resolv.conf
nslookup catalog.store.svc.<cluster-domain>
~~~

Nếu NXDOMAIN, xác nhận Service có tồn tại:

~~~bash
kubectl get svc catalog -n store
~~~

Nếu timeout, kiểm tra DNS egress policy, resolver, CoreDNS/NodeLocal và route. Không chuyển sang chỉnh Service port khi chưa chứng minh DNS trả đúng địa chỉ.

### Bước 3: Kiểm tra Service và endpoint

~~~bash
kubectl describe svc catalog -n store
kubectl get endpointslice -n store \
  -l kubernetes.io/service-name=catalog -o yaml
kubectl get pods -n store --show-labels -o wide
~~~

Nếu EndpointSlice không có endpoint Ready, kiểm tra Service selector và Pod readiness trước. DNS ClusterIP đúng không chứng minh backend đã sẵn sàng.

### Bước 4: Thử TCP qua Service và Pod IP

~~~bash
nc -vz -w 3 catalog.store.svc.<cluster-domain> 8080
nc -vz -w 3 <catalog-pod-ip> <target-port>
~~~

Nếu Pod IP hoạt động nhưng Service IP thất bại, kiểm tra port mapping và Service dataplane. Nếu cả hai thất bại, tiếp tục kiểm tra policy và đường Pod network.

### Bước 5: Kiểm tra policy hai phía

Kiểm tra egress policy chọn Pod `checkout` và ingress policy chọn Pod `catalog`. Xác nhận cả namespace selector, Pod selector, port TCP và CNI enforcement. Nếu có default deny, cần rule allow tương ứng ở cả hai hướng khi cả nguồn và đích bị cô lập.

### Bước 6: So sánh cùng node và khác node

Thử với backend trên cùng node và backend trên node khác. Nếu chỉ liên node lỗi, kiểm tra CNI agent, route, MTU, node firewall và cloud network controls.

### Bước 7: Xác minh ở tầng HTTP

Khi TCP đã thành công, gửi request health hoặc API test. Nếu nhận 401/403, chuyển sang kiểm tra token và quyền ứng dụng. Nếu nhận 502/503, kiểm tra proxy/gateway và backend health.

### Bước 8: Xác nhận khôi phục

- Gửi lại request từ đúng Pod nguồn.
- Kiểm tra DNS, TCP, TLS và HTTP theo từng lớp.
- Theo dõi error rate và latency.
- Xác nhận policy vẫn giới hạn đúng phạm vi.
- Ghi thay đổi, evidence và thời điểm kết thúc sự cố.

## 12. Các sai lầm khi xử lý sự cố kết nối

- **Kiểm tra DNS từ laptop rồi kết luận Pod cũng phân giải được.** Pod có resolver, search path và NetworkPolicy riêng.
- **Dùng tên Service ngắn khi gọi liên namespace.** Search path có thể trỏ sai namespace; dùng FQDN để xác minh.
- **Coi DNS trả ClusterIP là dịch vụ khỏe.** Cần kiểm tra EndpointSlice và backend readiness.
- **Chỉ kiểm tra UDP 53.** DNS có thể cần TCP 53 cho response lớn hoặc fallback.
- **Nhầm Service `port` với backend `targetPort`.** Client gọi Service port; dataplane chuyển tới targetPort.
- **Chỉ xem NetworkPolicy phía đích.** Egress của nguồn và ingress của đích đều có thể chặn.
- **Cho rằng policy object có nghĩa CNI đã enforce.** Xác minh CNI hỗ trợ và agent đang hoạt động.
- **Mở toàn bộ ingress/egress để thử.** Điều này che nguyên nhân và tạo quyền truy cập quá rộng.
- **Dùng `kubectl port-forward` làm bằng chứng Pod-to-Pod hoạt động.** Tunnel qua API server không tái hiện đầy đủ dataplane thông thường.
- **Ping thất bại nên kết luận TCP thất bại.** ICMP có thể bị chặn độc lập với TCP/UDP.
- **Restart CoreDNS khi chưa xem metrics/logs.** Có thể làm gián đoạn DNS nhiều workload mà không sửa nguyên nhân.
- **Sửa route trực tiếp trên node đang do CNI quản lý.** Có thể gây drift hoặc làm mất đường mạng.
- **Nhầm HTTP 403 với NetworkPolicy.** Đây thường là authorization ở API/gateway/application sau khi đã có kết nối.
- **Chỉ kiểm tra một Pod backend.** Một node/replica lỗi có thể khiến kết quả chập chờn.
- **Không ghi nhận thay đổi gần nhất.** DNS, policy, CNI, chart hoặc firewall change có thể liên quan trực tiếp tới thời điểm bắt đầu sự cố.

## 13. Thu thập evidence và phối hợp xử lý

Một incident record tối thiểu nên có:

| Nhóm | Evidence |
| --- | --- |
| Source | Namespace, Pod name/UID, labels, node, image, ServiceAccount |
| Destination | FQDN, namespace, Service, ClusterIP, EndpointSlice, Pod IP, port/protocol |
| DNS | `/etc/resolv.conf`, query name/type, response code, resolver IP, latency |
| Network | TCP result, source/destination IP, same-node/cross-node, route, MTU |
| Policy | NetworkPolicy được áp dụng, selector match, CNI/plugin và policy logs nếu có |
| Platform | CoreDNS/NodeLocal/CNI/kube-proxy or eBPF status, node conditions, events |
| Application | TLS error, HTTP status, logs, trace ID, request timestamp |
| Change | Commit/release, policy/route/DNS/firewall changes, operator action |

Chụp trạng thái trước khi sửa khi có thể. Nếu cần mitigation khẩn cấp, ghi lại chính xác rule/route đã thay đổi, phạm vi, người thực hiện và kế hoạch hoàn nguyên.

## 14. Thực hành và tiêu chí hoàn thành

### Bài 1: DNS sai namespace

Tạo hai namespace và một Service cùng tên ở một namespace. Gọi bằng short name từ namespace còn lại, sau đó dùng FQDN đúng. Quan sát search path và DNS response.

### Bài 2: EndpointSlice không có backend

Triển khai Service có selector không khớp labels Pod. Xác nhận DNS ClusterIP vẫn có thể tồn tại nhưng EndpointSlice không có endpoint phù hợp. Sửa selector và kiểm tra request.

### Bài 3: Egress DNS bị chặn

Trong namespace lab, tạo default-deny egress rồi chỉ cho phép DNS UDP 53. Kiểm tra query cơ bản và TCP fallback; bổ sung TCP 53 và xác nhận. Dùng resolver/CNI thực tế của lab khi chọn peer.

### Bài 4: Ingress policy chặn backend

Tạo default-deny ingress cho backend và chỉ cho phép frontend theo namespaceSelector + podSelector. Thử từ frontend đúng labels và Pod khác labels. Xác nhận policy cho phép đúng nguồn.

### Bài 5: Phân biệt Service VIP và Pod routing

Thử ClusterIP, Service DNS và Pod IP từ cùng Pod nguồn. Thay đổi targetPort trong lab để quan sát lỗi. Khôi phục manifest và kiểm tra EndpointSlice.

### Bài 6: Lỗi liên node

Dùng cluster lab có ít nhất hai node. So sánh kết nối tới backend cùng node và khác node. Thu thập CNI logs, node conditions và route evidence.

Điều kiện hoàn thành:

- [ ] Xác định được đúng Pod nguồn và đích.
- [ ] Phân biệt DNS failure, TCP/network failure và application authorization.
- [ ] Đọc được `/etc/resolv.conf`, FQDN, search path và DNS response code.
- [ ] Kiểm tra được Service selector, port/targetPort và EndpointSlice.
- [ ] Kiểm tra được egress policy nguồn và ingress policy đích.
- [ ] Hiểu selector AND/OR và tính cộng gộp của NetworkPolicy.
- [ ] Biết kiểm tra CNI, node route, MTU, firewall và đường liên node.
- [ ] Không dùng port-forward hoặc ping làm bằng chứng duy nhất cho Pod-to-Pod connectivity.
- [ ] Thay đổi policy tối thiểu và xác minh lại từ đúng nguồn.
- [ ] Ghi evidence, mitigation, rollback và kết quả khôi phục.

Người học nắm vững chủ đề khi có thể lần theo một request từ hostname tới resolver, Service, EndpointSlice và backend Pod; xác định chính xác lớp DNS, routing hoặc access policy gây lỗi; đồng thời khôi phục kết nối mà vẫn giữ nguyên nguyên tắc least privilege và có bằng chứng xác minh sau thay đổi.

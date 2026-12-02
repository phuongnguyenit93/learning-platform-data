# Chẩn đoán TLS, hostname, route condition và cấu hình controller

Trong Kubernetes, một ứng dụng có Pod `Running` và Service tồn tại vẫn có thể không truy cập được qua tên miền. Request từ Internet phải đi qua DNS, điểm nhận kết nối (load balancer hoặc địa chỉ của proxy), bắt tay TLS, quy tắc định tuyến theo hostname/path, Service và cuối cùng là endpoint của Pod. Một lỗi tại bất kỳ lớp nào đều có thể xuất hiện bên ngoài dưới dạng “không vào được website”.

Bài này thuộc chương **Chẩn đoán hạ tầng** của học phần **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mục tiêu là chẩn đoán sự cố thực tế trong cơ chế điều phối Kubernetes theo **trạng thái mong muốn**: khai báo tài nguyên là một bước, controller phải tiếp nhận và lập trình data plane, rồi lưu lượng thực sự phải đi được tới workload. Cách tiếp cận này áp dụng khi triển khai, cập nhật, giám sát và khắc phục sự cố cluster một cách an toàn.

Sau bài học, người học có thể:

- Phân biệt sự cố phân giải DNS, kết nối TCP, chứng chỉ TLS, hostname, route, controller và backend.
- Đọc các `conditions` của Gateway API, kiểm tra quy tắc của Ingress và nhận diện `Admitted` trong OpenShift Route khi dùng nền tảng này.
- Kiểm tra controller có quản lý đúng tài nguyên, đã đồng bộ cấu hình và có đường đi đến Service/Pod hay chưa.
- Thực hiện quy trình khoanh vùng bằng `kubectl`, `curl`, `openssl` và các tín hiệu quan sát được, đồng thời tránh thay đổi cấu hình thiếu căn cứ.

## 1. Mô hình đường đi của request

```text
Client / browser
    |
    | DNS: app.example.com -> địa chỉ public
    v
Load balancer / IP / firewall
    |
    | TCP 443 và TLS handshake (SNI = app.example.com)
    v
Ingress hoặc Gateway data plane (proxy)
    |
    | HTTP Host / :authority, path, method, rule, filter
    v
Service: cổng dịch vụ -> EndpointSlice
    |
    | endpoint sẵn sàng, cổng đích, kết nối mạng
    v
Pod / container / ứng dụng
```

**Control plane** lưu các đối tượng như Ingress, Gateway, HTTPRoute, Service; **controller** theo dõi và chuyển chúng thành cấu hình thực tế của proxy hoặc hạ tầng mạng; **data plane** xử lý lưu lượng. Do đó `kubectl apply` thành công chỉ xác nhận API server đã nhận khai báo, **không xác nhận route đã được controller chấp nhận hoặc người dùng đã truy cập được**.

Khi TLS được kết thúc ở proxy, quá trình chọn chứng chỉ diễn ra trong lúc TLS handshake, trước khi proxy đọc HTTP request. **SNI** trong TLS và `Host`/`:authority` trong HTTP là hai dữ liệu khác nhau. Gửi riêng HTTP header `Host` không tự thay đổi SNI; đây là nguyên nhân phổ biến khiến kiểm thử hostname cho kết quả sai.

Có thể phân loại vị trí lỗi theo thứ tự sau:

| Lớp | Câu hỏi cần xác minh | Bằng chứng điển hình |
| --- | --- | --- |
| DNS | Tên miền có trỏ tới địa chỉ dự kiến? | `nslookup`, `dig`, bản ghi A/AAAA/CNAME |
| Network | Client kết nối được TCP 80/443 đến điểm vào? | `curl -v`, LB listener, firewall, security group |
| TLS | Chứng chỉ có hợp lệ với SNI, thời hạn và chuỗi tin cậy? | `openssl s_client`, thông báo xác thực TLS |
| Hostname/route | Có listener và rule phù hợp host, path, namespace? | Ingress/Gateway/HTTPRoute spec và status |
| Controller | Controller có nhận đối tượng và lập trình proxy? | class, `conditions`, events, controller logs |
| Backend | Service có đúng cổng, endpoint và Pod khỏe? | Service, EndpointSlice, readiness, Pod logs |

## 2. Xác định API và controller đang sử dụng

Kubernetes có nhiều cách cung cấp lưu lượng HTTP(S); trước khi sửa cấu hình phải xác định **tài nguyên nào thực sự điều khiển dataplane**:

| Cơ chế | Tài nguyên chính | Cách chọn controller | Tín hiệu trạng thái cần chú ý |
| --- | --- | --- | --- |
| Ingress (`networking.k8s.io/v1`) | `Ingress`, `IngressClass` | `spec.ingressClassName` và `IngressClass.spec.controller` | `status.loadBalancer`, events, logs của controller; Ingress không có bộ `Accepted`/`ResolvedRefs` chuẩn như Gateway API |
| Gateway API (`gateway.networking.k8s.io/v1`) | `GatewayClass`, `Gateway`, `HTTPRoute` | `Gateway.spec.gatewayClassName` → `GatewayClass.spec.controllerName` | `Gateway.status.conditions`, `listeners[].conditions`, `HTTPRoute.status.parents[].conditions` |
| OpenShift Route (nếu dùng OpenShift) | `route.openshift.io/v1`, `Route` | Router/IngressController của OpenShift | `Route.status.ingress[].conditions` với kiểu `Admitted` |

Không suy rằng có đủ cả ba cơ chế trên trong mọi cluster. Gateway API còn cần CRD và controller triển khai tương thích; chỉ cài CRD không tạo ra proxy. Trong OpenShift, `Route` là tài nguyên riêng, không đồng nghĩa với `HTTPRoute` của Gateway API.

```bash
kubectl config current-context
kubectl get ingressclass
kubectl get ingress -A
kubectl get gatewayclass
kubectl get gateway -A
kubectl get httproute -A
```

Nếu lệnh `get gatewayclass`/`get httproute` trả về lỗi “the server doesn't have a resource type”, trước hết kiểm tra cluster có hỗ trợ và cài Gateway API hay không; không xem đây là lỗi của workload đang phục vụ bằng Ingress. Nếu không thấy `IngressClass`/`GatewayClass` được tham chiếu hoặc controller tương ứng không hoạt động, đối tượng có thể hợp lệ về mặt YAML nhưng không được reconcile.

## 3. Chẩn đoán DNS và TLS theo từng lớp

### 3.1. Xác minh DNS và địa chỉ điểm vào

Giả sử client báo lỗi ở `https://app.example.com`:

```bash
nslookup app.example.com
curl -vI https://app.example.com/
```

Đối chiếu địa chỉ DNS với địa chỉ thực mà controller/load balancer công bố, chẳng hạn `Ingress.status.loadBalancer.ingress` hoặc `Gateway.status.addresses` **nếu controller có cập nhật**. Không phải mọi cách cài đặt đều điền các trường này; giá trị trống cần đối chiếu thêm với Service loại `LoadBalancer`, cấu hình LB hoặc thông tin mạng thực tế.

Lưu ý bản ghi AAAA có thể đưa client qua IPv6 trong khi bạn chỉ thử IPv4. DNS cache và TTL cũng có thể làm các client nhận địa chỉ khác nhau sau khi đổi LB. Dùng `curl -4` hoặc `curl -6` để tách hai đường khi cần.

Để thử một IP cụ thể nhưng vẫn **giữ đúng SNI và HTTP Host**, sử dụng:

```bash
curl -v --resolve app.example.com:443:203.0.113.10 \
  https://app.example.com/health
```

`203.0.113.10` là địa chỉ ví dụ dành cho tài liệu, phải thay bằng IP thực. `--resolve` chỉ thay kết quả phân giải tên ở phía `curl`, không chỉnh DNS thật. Nếu truy cập bằng `--resolve` thành công nhưng truy cập thông thường lỗi, tập trung vào DNS/đường mạng đến IP thay vì chỉnh route ngay.

### 3.2. Kiểm tra chứng chỉ theo SNI

```bash
openssl s_client \
  -connect app.example.com:443 \
  -servername app.example.com \
  -verify_hostname app.example.com \
  -verify_return_error </dev/null
```

Đọc chứng chỉ mà server thực sự trả về, thời hạn và SAN:

```bash
openssl s_client -connect app.example.com:443 \
  -servername app.example.com </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName
```

Các trường hợp cần phân biệt:

- **Hostname mismatch:** SAN không chứa `app.example.com`, hoặc proxy chọn chứng chỉ mặc định vì SNI không khớp listener/cấu hình TLS. `CN` đơn lẻ không thay thế kiểm tra SAN theo thông lệ xác minh hostname hiện đại.
- **Expired/not yet valid:** `notAfter` đã qua hoặc `notBefore` chưa tới; kiểm tra đồng hồ client/server và luồng gia hạn chứng chỉ.
- **Unknown CA/incomplete chain:** client không tin CA hoặc server chưa gửi chuỗi intermediate cần thiết. Phải xác định vấn đề ở trust store, chain hay cơ chế phát hành chứng chỉ.
- **Handshake failure:** phiên bản TLS/cipher, listener, chính sách TLS, thiết bị trung gian hoặc cấu hình passthrough/termination không tương thích. Đây chưa chắc là lỗi chứng chỉ.
- **Sai nơi kết thúc TLS:** LB ngoài cluster có thể terminate TLS trước khi gửi HTTP vào controller; ở mô hình này chứng chỉ mà client nhìn thấy thuộc LB ngoài, không nhất thiết là Secret mà Ingress/Gateway tham chiếu.

Có thể dùng `curl -vk ...` **chỉ để tách lỗi kiểm tra độ tin cậy chứng chỉ khỏi lỗi định tuyến**: cờ `-k` bỏ qua xác thực chứng chỉ, không phải cách sửa vận hành. Sau khi thử, kiểm tra lại bằng `curl -v` không có `-k`.

Với TLS termination bằng Secret của Kubernetes, kiểm tra đúng namespace và loại Secret:

```bash
kubectl -n demo get secret app-tls -o jsonpath='{.type}{"\n"}'
kubectl -n demo describe secret app-tls
```

Secret TLS thường có `type: kubernetes.io/tls` và dữ liệu `tls.crt`/`tls.key`. Không đưa private key vào log, ticket, tài liệu công khai; tránh in toàn bộ giá trị Secret khi chẩn đoán. Với Ingress, Secret TLS được tham chiếu trong namespace của Ingress. Với Gateway, `certificateRefs` cũng mặc định tham chiếu tài nguyên cùng namespace; tham chiếu chéo namespace cần cơ chế cấp quyền phù hợp của Gateway API, thường là `ReferenceGrant`, và controller hỗ trợ.

### 3.3. Tách TLS, hostname và path

Một kết quả `curl` thành công TLS nhưng trả `404` chứng minh kết nối và bắt tay TLS đã đi xa hơn bước đầu; **không chứng minh backend ứng dụng đã nhận request**. `404` có thể đến từ rule mặc định ở proxy hoặc từ ứng dụng. So sánh body/headers và access logs ở proxy và Pod để phân biệt. Khi trả `502`/`503`, cần kiểm tra proxy đã chọn backend chưa, có endpoint sẵn sàng hay không, lỗi kết nối/timeout hoặc đáp ứng lỗi từ upstream.

## 4. Chẩn đoán hostname và route trong Gateway API

Một `HTTPRoute` chỉ được áp dụng khi nhiều điều kiện cùng thỏa: `parentRefs` chỉ đúng Gateway/listener, loại route được listener cho phép, namespace được phép gắn, hostname của route **giao nhau** với hostname listener, các reference hợp lệ và controller lập trình data plane.

Ví dụ cấu hình tối giản để đọc và thử nghiệm trong namespace `demo` (giả sử đã có Service `webapp` cổng **8080**, Secret TLS `app-tls`, GatewayClass phù hợp và DNS trỏ đúng điểm vào):

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: web-gateway
  namespace: demo
spec:
  gatewayClassName: replace-with-installed-class
  listeners:
    - name: https
      hostname: app.example.com
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: app-tls
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web-route
  namespace: demo
spec:
  parentRefs:
    - name: web-gateway
      sectionName: https
  hostnames:
    - app.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: webapp
          port: 8080
```

`replace-with-installed-class` là vị trí cần thay bằng tên GatewayClass **đang có controller quản lý**. Cổng `backendRefs.port` là **cổng của Service**, không phải giá trị bất kỳ được sao chép từ `containerPort`. Trong ví dụ, Gateway và HTTPRoute cùng namespace nên có thể gắn theo quy tắc mặc định của listener; khi tách namespace phải kiểm tra `allowedRoutes.namespaces`.

Kiểm tra spec và trạng thái hiện tại:

```bash
kubectl get gatewayclass
kubectl -n demo get gateway web-gateway -o yaml
kubectl -n demo get httproute web-route -o yaml
kubectl -n demo describe httproute web-route
kubectl -n demo get events --sort-by=.lastTimestamp
```

### 4.1. Cách đọc `conditions` đúng ngữ cảnh

Không chỉ tìm một chữ `True` trong output. Với HTTPRoute, đọc **đúng mục của controller và parent** tại `status.parents[]`; với Gateway, đọc `status.conditions` và `status.listeners[]`:

| Nơi quan sát | Condition thường gặp | Ý nghĩa và giới hạn |
| --- | --- | --- |
| `HTTPRoute.status.parents[].conditions` | `Accepted=True` | Controller chấp nhận route đối với parent tương ứng; chưa xác nhận request đi tới ứng dụng |
| `HTTPRoute.status.parents[].conditions` | `ResolvedRefs=True` | Các tham chiếu của route được controller xử lý hợp lệ; chưa chứng minh Pod khỏe hoặc TLS hợp lệ với client |
| `Gateway.status.conditions` | `Accepted=True` | Controller chấp nhận cấu hình Gateway theo GatewayClass |
| `Gateway.status.conditions` | `Programmed=True` | Controller báo đã lập trình cấu hình Gateway vào data plane; vẫn cần kiểm tra lưu lượng thực tế |
| `Gateway.status.listeners[].conditions` | `Accepted`, `ResolvedRefs`, `Programmed`, đôi khi `Conflicted` | Trạng thái từng listener: khả năng nhận cấu hình, tham chiếu TLS, xung đột và triển khai tùy controller/phiên bản |

Không phải controller nào cũng thể hiện đầy đủ mọi condition ở mọi thời điểm. Đọc cả `status`, `reason`, `message`, `lastTransitionTime` và `observedGeneration` (khi có). So sánh `observedGeneration` với `metadata.generation`: nếu controller chưa quan sát thế hệ cấu hình mới thì một condition `True` cũ **chưa phản ánh thay đổi vừa áp dụng**.

Ví dụ khi `HTTPRoute` có `Accepted=False`, tìm nguyên nhân ở parent/listener, giao nhau hostname, route kind và `allowedRoutes`. Khi `ResolvedRefs=False`, kiểm tra tên Service, namespace, port, loại reference và quyền tham chiếu chéo namespace. Khi `Gateway Programmed=False` hoặc condition lâu không được cập nhật, kiểm tra controller, GatewayClass, trạng thái proxy và các lỗi reconcile; một `Gateway.status.addresses` tồn tại riêng lẻ không bảo đảm listener đã nhận traffic.

### 4.2. Các lỗi matching thường gặp

- Gateway listener nhận `shop.example.com`, HTTPRoute khai báo `api.example.com`: không có hostname giao nhau để gắn vào listener đó.
- `parentRefs.sectionName` chỉ đến listener tên `http` trong khi Gateway chỉ khai báo `https`: sai listener mục tiêu.
- HTTPRoute ở namespace `team-a`, Gateway ở `edge`: route phải khai báo `parentRefs.namespace: edge` và listener phải cho namespace `team-a` gắn theo `allowedRoutes`; không được suy ra quyền từ việc hai đối tượng cùng cluster.
- Route tham chiếu backend Service ở namespace khác: ngoài namespace được phép gắn Gateway, reference đến backend còn cần `ReferenceGrant` ở **namespace đích** theo quy tắc Gateway API.
- `backendRefs.port: 8080` nhưng Service chỉ khai báo `port: 80`: controller không thể giải quyết đúng reference; dù Pod nghe cổng 8080, route phải tham chiếu `Service.port`.
- Gateway có listener `HTTP` cổng 80 nhưng người dùng gọi HTTPS cổng 443: chưa có TLS listener để phục vụ kết nối đó.

Nếu có nhiều HTTPRoute, hostname rộng/hẹp hoặc path chồng nhau, phải xem precedence và hành vi của controller theo Gateway API được triển khai, sau đó xác minh bằng request thật. Không suy đường đi chỉ từ tên resource.

## 5. Chẩn đoán Ingress và OpenShift Route

### 5.1. Với Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web-ingress
  namespace: demo
spec:
  ingressClassName: replace-with-installed-ingress-class
  tls:
    - hosts:
        - app.example.com
      secretName: app-tls
  rules:
    - host: app.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: webapp
                port:
                  number: 8080
```

Đọc Ingress và IngressClass được chỉ định:

```bash
kubectl get ingressclass -o yaml
kubectl -n demo describe ingress web-ingress
kubectl -n demo get ingress web-ingress -o yaml
```

Kiểm tra `spec.rules[].host`, đường dẫn và `pathType`, cổng Service, `spec.tls[].hosts`, `secretName`, cùng namespace của Ingress và Secret. `ingressClassName` phải trỏ đến class mà controller mong muốn theo dõi. Các annotation về rewrite, redirect HTTP→HTTPS, backend protocol, timeout hoặc TLS có thể **phụ thuộc vào từng controller**: chỉ kết luận sau khi đọc tài liệu và log đúng controller đã cài. Một số controller có ingress default class hoặc chính sách nhận Ingress không khai báo class; không mặc định rằng tất cả đều có hành vi giống nhau.

Ingress không có các route condition chuẩn như HTTPRoute; `ADDRESS` hiển thị trong `kubectl get ingress` cũng không nói rằng chứng chỉ, đường đi hay endpoint hoạt động. Lấy bằng chứng từ event, logs của controller và request thử nghiệm.

### 5.2. Với OpenShift Route, nếu cluster sử dụng

```bash
oc -n demo get route
oc -n demo describe route web
oc -n demo get route web -o yaml
```

Trong `status.ingress[]`, condition `Admitted=True` cho biết router tương ứng đã nhận route. `Admitted=False` cần đọc `reason/message`, xem có xung đột hostname, chính sách router hoặc cấu hình IngressController. `Admitted=True` cũng **không thay thế** kiểm tra chứng chỉ và backend.

Đặc biệt, OpenShift Route có các cách xử lý TLS như `edge`, `reencrypt` và `passthrough`. `edge` kết thúc TLS tại router; `reencrypt` tạo kết nối TLS tiếp tới backend, nên cần kiểm tra xác thực phía backend; `passthrough` giữ TLS tới backend, vì vậy router không thể dựa vào HTTP path đã giải mã để định tuyến. Không áp dụng giả định “TLS kết thúc ở controller” cho mọi loại Route.

## 6. Controller không reconcile: kiểm tra ở đâu?

Controller là cầu nối giữa trạng thái mong muốn và cấu hình thật. Khi không có route hoặc chứng chỉ đúng trên proxy, đi từ **class → tiến trình controller → cấu hình listener/data plane**:

1. **Chọn đúng controller:** xem `IngressClass.spec.controller` hoặc `GatewayClass.spec.controllerName`, cùng trường class trong Ingress/Gateway.
2. **Controller có chạy và có quyền?** kiểm tra Deployment/Pod của controller ở namespace được cài đặt, các cảnh báo RBAC và lỗi đọc Secret/Route/Gateway trong logs.
3. **Cấu hình có được chấp nhận?** đọc `conditions`, events, log reconcile, lỗi cấu hình xung đột, port bị chiếm, TLS Secret không hợp lệ.
4. **Proxy hoặc Service public có nhận lưu lượng?** kiểm tra LB Service, listener 443, địa chỉ public, target health check, firewall/network policy nếu phù hợp.
5. **Đang xem đúng thế hệ và đúng cluster?** đối chiếu context/namespace, `metadata.generation` với `observedGeneration` và version cấu hình rollout.

Lệnh quan sát cơ bản sau khi **đã xác định chính xác namespace và tên Deployment của controller**:

```bash
kubectl -n <controller-namespace> get deploy,pods,svc
kubectl -n <controller-namespace> logs deploy/<controller-deployment> --since=15m
kubectl -n <controller-namespace> describe deploy <controller-deployment>
```

Trong các lệnh trên, `<...>` là placeholder phải thay trước khi chạy. Không mặc định controller nằm trong `kube-system`, có tên `nginx` hoặc có cùng mô hình log với tất cả sản phẩm. Nếu controller có hơn một replica, cần so sánh log ở replica liên quan và trạng thái của proxy thực tế.

**Các mẫu lỗi thường thấy:**

| Triệu chứng | Nơi kiểm tra trước |
| --- | --- |
| Không có condition mới, `observedGeneration` cũ | Controller không chạy, sai class, không thấy resource hoặc lỗi reconcile/RBAC |
| `Gateway Accepted=False` | GatewayClass, cấu hình Gateway, chính sách hoặc khả năng hỗ trợ của controller |
| Listener `ResolvedRefs=False` | Secret TLS hoặc tham chiếu không tồn tại/không được phép |
| Route `Accepted=False` | Parent/listener, `allowedRoutes`, hostname, loại route |
| Route `ResolvedRefs=False` | Service/port/backendRef, quyền cross-namespace, ReferenceGrant |
| `Programmed=True` nhưng không truy cập được | DNS, LB, firewall, TLS, dataplane thực tế hoặc backend; condition không phải phép thử end-to-end |

## 7. Service và Pod: khi route đúng mà vẫn báo lỗi

Sau khi TLS, listener và route đã hợp lệ, xác minh mạng nội bộ:

```bash
kubectl -n demo get svc webapp -o yaml
kubectl -n demo get endpointslice \
  -l kubernetes.io/service-name=webapp -o wide
kubectl -n demo get pods -o wide
kubectl -n demo describe svc webapp
```

Đọc `Service.spec.ports[].port` (cổng route trỏ vào), `targetPort` (cổng chuyển vào Pod), selector và địa chỉ endpoint. EndpointSlice trống hoặc endpoint không sẵn sàng thường dẫn tới không có backend khỏe. Kiểm tra label selector có khớp Pod, readiness probe có đạt, ứng dụng có lắng nghe trên đúng địa chỉ/cổng, restart/CrashLoop, NetworkPolicy và kết nối pod-to-pod. Với Service không có selector, endpoint có thể được quản lý thủ công; phải xem cấu hình thực tế.

Khi cần xác nhận trực tiếp ứng dụng có đáp ứng qua Service mà không đi qua ingress, có thể mở port-forward trong phiên làm việc chẩn đoán:

```bash
kubectl -n demo port-forward svc/webapp 18080:8080
# Ở terminal khác:
curl -v http://127.0.0.1:18080/health
```

Kiểm thử này **bỏ qua** DNS public, TLS tại proxy và rule Ingress/Gateway. Nếu port-forward thành công nhưng public URL lỗi, tiếp tục xét các lớp trước Service. Ngược lại, port-forward lỗi chưa tự động khẳng định lỗi ở Gateway; hãy xem cổng Service, Pod và ứng dụng trước.

## 8. Bảng tra nhanh theo triệu chứng

| Hiện tượng phía client | Khả năng cao | Kiểm tra để khẳng định |
| --- | --- | --- |
| `NXDOMAIN`/không phân giải | Bản ghi DNS thiếu/sai, resolver khác nhau | `nslookup`, zone DNS, A/AAAA/CNAME |
| TCP timeout hoặc connection refused | Sai địa chỉ, LB/listener, firewall, network path | `curl -v`, IP thực, LB target, cổng 443 |
| Chứng chỉ cho miền khác | SNI hoặc TLS Secret/listener sai, LB dùng cert khác | `openssl -servername`, SAN, nơi TLS termination |
| Chứng chỉ hết hạn/CA không tin | Gia hạn/chain/trust store | `notBefore/notAfter`, issuer, verify result |
| TLS OK nhưng HTTP `404` | Không match host/path hoặc app tự trả `404` | Spec route, request URL, proxy/app access logs |
| HTTP `421` | Có thể do bất nhất authority/SNI hoặc host routing theo proxy | SNI, `Host`, cấu hình proxy và logs |
| HTTP `502`/`503` | Upstream kết nối lỗi, endpoint thiếu/không khỏe, timeout | Controller/proxy logs, Service, EndpointSlice, readiness |
| Chỉ một số client lỗi | DNS cache, IPv4/IPv6, CA store hoặc cân bằng tải nhiều node | So sánh resolver, `curl -4/-6`, IP và cert từng điểm vào |
| `HTTPRoute Accepted=False` | Parent/listener/hostname/namespace không phù hợp | `status.parents[]` `reason/message`, listener spec |
| `HTTPRoute ResolvedRefs=False` | BackendRef/ReferenceGrant/service port lỗi | `backendRefs`, Service port, quyền reference |

Mã HTTP là tín hiệu **định hướng**, không phải quy tắc xác định tuyệt đối nguồn lỗi: từng controller và ứng dụng có thể trả mã khác nhau. Luôn kết hợp status của Kubernetes với quan sát trên đường đi của request.

## 9. Quy trình xử lý sự cố có thể lặp lại

Áp dụng chuỗi bước sau cho một hostname và một thời điểm cụ thể. Ghi nhận context, namespace, URL, thời điểm, kết quả và request ID nếu hệ thống có cấp để đối chiếu log.

1. **Tái hiện có kiểm soát:** chạy `curl -vI https://<hostname>/...`; ghi nhận DNS IP, lỗi TLS hay HTTP status; nếu là `HEAD` không được ứng dụng hỗ trợ, thử `GET`.
2. **Tách DNS khỏi proxy:** thử `curl --resolve` với địa chỉ điểm vào được xác thực; so sánh kết quả và cân nhắc IPv4/IPv6.
3. **Tách TLS khỏi HTTP:** kiểm tra SNI, chain, SAN, thời hạn và nơi termination bằng `openssl s_client`; không giữ `-k` trong phép thử cuối.
4. **Đối chiếu khai báo:** xác định Ingress hay Gateway/HTTPRoute hoặc OpenShift Route; kiểm tra host, path, listener, TLS Secret, namespace và class.
5. **Đọc phản hồi controller:** xem condition đúng parent/listener, `reason/message`, generation, events và logs để biết controller đã chấp nhận/cài cấu hình hay chưa.
6. **Kiểm tra backend:** so khớp Service port, targetPort, endpoint readiness, Pod và network policy; dùng port-forward khi phù hợp để cô lập ứng dụng.
7. **Thay đổi nhỏ và xác minh end-to-end:** sửa đúng nguồn cấu hình được quản lý, chờ reconcile, đọc lại condition/status, rồi thử lại cả TLS và HTTP từ đường client ban đầu.

### Tình huống mẫu A: Route được nhận nhưng không giải quyết backend

Giả sử người vận hành thấy `HTTPRoute.status.parents[]` có `Accepted=True`, `ResolvedRefs=False`. `reason/message` chỉ ra backend port không tìm thấy. Route khai báo:

```yaml
backendRefs:
  - name: webapp
    port: 8080
```

Nhưng `kubectl -n demo get svc webapp -o yaml` cho thấy:

```yaml
spec:
  ports:
    - port: 80
      targetPort: 8080
```

Ở đây `HTTPRoute.backendRefs.port` phải là **80** vì đó là cổng của Service; `targetPort: 8080` do Service đảm trách. Sửa `backendRefs.port: 80` trong manifest nguồn, áp dụng theo quy trình của hệ thống, rồi xem `ResolvedRefs` có chuyển thành `True` ở generation mới và request thực có thành công không. Không cần thay cổng container nếu ứng dụng đã nghe 8080.

### Tình huống mẫu B: TLS báo sai chứng chỉ dù route đã `Accepted=True`

Client gọi `https://app.example.com`, chứng chỉ trả về chỉ có SAN `old.example.com`. Kiểm tra `openssl s_client -servername app.example.com` xác nhận proxy đang đưa ra chứng chỉ sai. `Accepted=True` của HTTPRoute chỉ nói route đã được nhận, **không xác thực chứng chỉ client nhìn thấy**. Cần xác định TLS chấm dứt ở Gateway/Ingress hay LB phía trước, kiểm tra hostname listener, Secret được tham chiếu và cấu hình certificate mapping tại đúng điểm termination. Sau khi cấu hình đúng, kiểm lại cả `openssl -verify_hostname` và `curl` không có `-k`.

## 10. Nguyên tắc vận hành an toàn và tự luyện tập

Ưu tiên `get`, `describe`, `logs`, kiểm thử request và đối chiếu trạng thái trước khi thay đổi. Với môi trường dùng GitOps, sửa manifest tại nguồn được quản lý và để controller đồng bộ; chỉnh trực tiếp tài nguyên có thể bị công cụ quản lý ghi đè. Giới hạn phạm vi thử nghiệm theo namespace/hostname, ghi nhận cấu hình trước khi sửa; tránh xóa/restart controller, vô hiệu hóa TLS verification hoặc mở `allowedRoutes` cho mọi namespace chỉ để “thử cho nhanh”. Cân nhắc rollback manifest nếu thay đổi tác động các hostname khác trên cùng listener.

Tự kiểm tra bằng ba câu hỏi sau:

1. Vì sao `kubectl apply` thành công và `Gateway Programmed=True` vẫn chưa đủ kết luận website hoạt động? Hãy liệt kê ít nhất bốn lớp ngoài Gateway cần xác minh.
2. Một `HTTPRoute` ở namespace `team-a` tham chiếu Gateway `edge/public` và Service `payments` ở `team-b`. Hai cơ chế cấp quyền nào có thể cần được kiểm tra, ở những phía nào?
3. Kết quả `curl -H 'Host: app.example.com' https://203.0.113.10` có thể khác `curl --resolve app.example.com:443:203.0.113.10 https://app.example.com` vì sao?

**Tiêu chí hoàn thành chẩn đoán:** xác nhận đường DNS đúng, kết nối và TLS hợp lệ với hostname, listener/route được controller áp dụng ở generation hiện tại, backend có endpoint khỏe, và request thực từ phía client nhận đúng phản hồi mong muốn. Đây là chuỗi bằng chứng cần thiết để đóng một sự cố hạ tầng Kubernetes, thay vì dừng ở việc một Pod đang `Running`.

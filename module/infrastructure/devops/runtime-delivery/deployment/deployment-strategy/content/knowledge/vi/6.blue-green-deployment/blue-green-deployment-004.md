# Lựa chọn điểm chuyển đổi tại load balancer, proxy hoặc cơ chế định tuyến

Trong Blue-Green, hai môi trường được chuẩn bị song song: **Blue** đang phục vụ phiên bản hiện tại và **Green** chứa phiên bản mới. Khi Green đã vượt qua kiểm tra, đội vận hành chuyển đường đi của request từ Blue sang Green tại một điểm điều khiển lưu lượng. Điểm chuyển đổi có thể nằm ở load balancer, reverse proxy, Kubernetes Service, Ingress/Gateway, service mesh hoặc DNS. Vị trí được chọn quyết định tốc độ hội tụ, phạm vi ảnh hưởng, cách drain kết nối và khả năng quay lại Blue.

Bài học này thuộc chương **Triển khai Blue-Green** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Nội dung giúp người học lựa chọn điểm cutover dựa trên kiến trúc và yêu cầu vận hành, cấu hình tuyến tới từng môi trường, xác minh lưu lượng sau khi chuyển, xử lý kết nối còn mở và thực hành rollback trên Kubernetes hoặc cloud.

## 1. Điểm chuyển đổi nằm ở đâu trong đường đi của request?

Một request thường đi qua nhiều lớp trước khi tới Pod. Điểm chuyển đổi là lớp mà tại đó đội vận hành thay đổi backend đích từ Blue sang Green.

```text
Client / Mobile / Browser
          |
          v
DNS / CDN
          |
          v
Cloud Load Balancer / API Gateway
          |
          v
Reverse Proxy / Ingress / Gateway / Service Mesh
          |
          v
Kubernetes Service / Backend Pool
          |
          +-------------------+
          |                   |
          v                   v
      BLUE (v1)            GREEN (v2)
      đang phục vụ         đã chuẩn bị và kiểm thử
```

Không phải kiến trúc nào cũng có đầy đủ các lớp trên. Một ứng dụng chạy trong Kubernetes có thể đi từ cloud load balancer tới Ingress rồi Service. Một ứng dụng VM có thể đi từ load balancer tới reverse proxy trên các máy chủ. Hệ thống serverless có thể chuyển alias hoặc revision tại nền tảng. Hãy xác định chính xác lớp nào đang quyết định backend trước khi lập kế hoạch.

Ví dụ, nếu DNS trỏ tới một load balancer cố định và load balancer chọn target group, việc đổi DNS không cần thiết; chỉ cần chuyển target group. Nếu Ingress controller gửi request tới Kubernetes Service, có thể giữ Ingress ổn định và đổi selector của Service hoặc backend trong route. Thay đổi ở lớp thấp hơn thường giúp giữ nguyên địa chỉ truy cập công khai và tránh phải chờ cache DNS.

## 2. Tiêu chí lựa chọn điểm cutover

Không có một điểm chuyển đổi tối ưu cho mọi hệ thống. Cần so sánh theo các tiêu chí sau:

| Tiêu chí | Câu hỏi cần trả lời | Ý nghĩa khi lựa chọn |
| --- | --- | --- |
| Tốc độ chuyển | Cấu hình thay đổi mất bao lâu để có hiệu lực trên mọi node/zone? | Quyết định độ dài khoảng chuyển tiếp và khả năng rollback nhanh |
| Phạm vi điều khiển | Có thể chuyển đúng một host, path, tenant hay toàn bộ dịch vụ? | Giảm phạm vi ảnh hưởng và tránh chuyển nhầm ứng dụng khác |
| Tính nhất quán | Các thành phần data plane có cùng nhận cấu hình mới không? | Tránh một phần request vào Blue, phần khác vào Green ngoài dự kiến |
| Health check | Có thể kiểm tra Green trước khi nhận traffic thật không? | Ngăn route tới backend chưa sẵn sàng |
| Kết nối đang mở | Có thể drain request, WebSocket và gRPC stream không? | Hạn chế lỗi khi đổi tuyến và dừng môi trường cũ |
| Session và trạng thái | Session, cookie, cache và token có dùng chung được không? | Tránh người dùng mất phiên hoặc bị đưa tới backend không có trạng thái |
| Khả năng rollback | Có thể chuyển lại Blue nhanh và xác minh được không? | Rút ngắn thời gian khôi phục khi Green có lỗi |
| Phụ thuộc nền tảng | Cần controller, plugin, quyền hay dịch vụ nào? | Tránh chọn cơ chế không được cluster/cloud hỗ trợ |
| Chi phí và tài nguyên | Có phải giữ hai môi trường và thêm tầng định tuyến không? | Tính được chi phí trong thời gian Blue-Green cùng tồn tại |

Trước khi chọn, hãy vẽ request path thực tế và đánh dấu nơi có quyền thay backend. Nếu một dịch vụ có nhiều đường vào (public API, internal API, worker callback, websocket), phải liệt kê từng đường. Chuyển tuyến cho HTTP không có nghĩa các job nền hoặc kết nối dài đã được chuyển theo.

## 3. So sánh các điểm chuyển đổi phổ biến

| Điểm chuyển | Cách đổi Blue sang Green | Ưu điểm | Hạn chế và rủi ro |
| --- | --- | --- | --- |
| **Cloud load balancer** | Đổi backend pool/target group hoặc listener rule | Giữ endpoint công khai; health check và phân vùng backend thường tích hợp sẵn | Thời gian áp dụng phụ thuộc nhà cung cấp; cần hiểu connection draining, stickiness và cấu hình nhiều zone |
| **Reverse proxy** | Đổi upstream từ Blue sang Green rồi reload cấu hình | Kiểm soát chi tiết theo host/path/header; có thể giữ proxy và địa chỉ client ổn định | Phải phân phối cấu hình tới mọi proxy; reload không kết thúc ngay các kết nối của worker cũ |
| **Kubernetes Service selector** | Đổi label selector của Service từ Pod Blue sang Pod Green | Đơn giản, dùng API Kubernetes cơ bản; giữ nguyên Service DNS và ClusterIP | EndpointSlice và dataplane hội tụ bất đồng bộ; không phải thao tác chuyển request toàn cục tức thời |
| **Ingress / Gateway route** | Đổi backend Service trong route hoặc listener rule | Điều khiển theo host/path/header; có thể tích hợp health policy và traffic policy | Phụ thuộc controller/Gateway implementation; cấu hình route cần được kiểm tra và quan sát |
| **Service mesh** | Đổi destination/subset hoặc routing rule | Có thể định tuyến theo service, header, identity và chính sách kết nối | Cần mesh/control plane vận hành tốt; cấu hình sai có thể ảnh hưởng nhiều service |
| **DNS** | Đổi record sang địa chỉ của Green hoặc LB mới | Dễ hiểu, hữu ích khi chuyển giữa endpoint độc lập hoặc môi trường/vùng | Cache resolver/client, TTL và kết nối đang mở làm chuyển đổi/rollback khó dự đoán |

**Nguyên tắc thực tế:** nếu đã có load balancer, gateway hoặc proxy ổn định ở phía trước, ưu tiên chuyển backend tại lớp đó khi nó cung cấp health check, quan sát và rollback phù hợp. DNS thường là lựa chọn ít chính xác hơn cho cutover cần thời gian phục hồi ngắn vì không thể ép mọi resolver và client cập nhật cùng lúc.

### Phân biệt Blue-Green với Canary

Blue-Green thường chuyển phần lớn hoặc toàn bộ lưu lượng từ Blue sang Green sau khi Green được kiểm tra. Một số load balancer và service mesh cho phép đặt trọng số tạm thời, nhưng khi chia traffic theo tỷ lệ để đánh giá bản mới qua nhiều giai đoạn, quy trình đó đã sử dụng kỹ thuật progressive delivery/Canary. Cần ghi rõ mục tiêu: đổi môi trường hoàn chỉnh hay thử nghiệm phiên bản mới trên một phần lưu lượng.

## 4. Chuyển backend tại cloud load balancer

Load balancer thường là lựa chọn thuận tiện khi cả Blue và Green được đăng ký thành hai backend pool hoặc target group riêng. Listener giữ nguyên hostname/port công khai; nhóm vận hành đổi rule để listener gửi request tới Green.

```text
Trước cutover                         Sau cutover

Client                                Client
  |                                     |
  v                                     v
Load Balancer                         Load Balancer
  |                                     |
  v                                     v
Target Group BLUE                     Target Group GREEN
  |                                     |
  v                                     v
App v1                                App v2

Target Group GREEN                    Target Group BLUE
  |                                     |
  v                                     v
App v2 (test / standby)               App v1 (giữ để rollback)
```

Quy trình tổng quát:

1. Tạo backend pool riêng cho Blue và Green; gắn đúng instance/Pod/IP hoặc endpoint.
2. Cấu hình health check cho Green bằng endpoint phản ánh khả năng phục vụ thật, ví dụ `/readyz`.
3. Chờ Green được đánh dấu healthy trên các zone/node liên quan; chạy synthetic test qua đường nội bộ.
4. Kiểm tra listener rule, host/path, TLS certificate, security group/firewall và session affinity.
5. Thay listener rule hoặc backend attachment sang Green theo quy trình của nhà cung cấp.
6. Quan sát request mới, mã lỗi, latency, số kết nối và trạng thái từng target.
7. Giữ Blue trong thời gian quan sát và chỉ gỡ khi hết cửa sổ rollback.

Tên gọi cụ thể như backend pool, target group, backend service, listener rule hoặc URL map thay đổi theo cloud provider. Không dùng lệnh của một nhà cung cấp trên nền tảng khác. Cần xác minh hành vi cập nhật cấu hình, thời gian phân phối tới các điểm hiện diện và cách provider xử lý kết nối hiện tại.

### Health check và draining

Health check của load balancer thường kiểm tra một endpoint theo chu kỳ. Một backend được đánh dấu healthy không nhất thiết chứng minh mọi luồng nghiệp vụ hoạt động. Nên có cả:

- **Readiness/health check:** xác nhận process đã nạp cấu hình và có thể nhận traffic.
- **Smoke test:** gọi API qua đường tương tự người dùng, kiểm tra mã phản hồi và kết quả nghiệp vụ.
- **Dependency check:** xác nhận database, cache hoặc dịch vụ thiết yếu hoạt động theo mức cần thiết.
- **Metric theo phiên bản:** phân biệt request tới Blue và Green để phát hiện lỗi riêng ở Green.

Khi bỏ Blue khỏi backend pool, bật hoặc kiểm tra chính sách connection draining/deregistration delay. Cơ chế này thường ngừng gửi kết nối mới tới target cũ và cho kết nối đang hoạt động một khoảng thời gian hoàn tất. Nó không thể giữ một kết nối vô thời hạn; request vượt timeout có thể bị đóng. Thời gian drain cần phù hợp với timeout ứng dụng, proxy, client và thời lượng tác vụ.

## 5. Chuyển upstream tại reverse proxy

Reverse proxy như NGINX, HAProxy hoặc Envoy có thể định tuyến tới upstream Blue hoặc Green. Cách này phù hợp khi đội vận hành quản lý proxy và cần điều khiển theo host, path hoặc header.

Ví dụ NGINX rút gọn:

```nginx
upstream checkout_backend {
    server checkout-green.internal:8080;
}

server {
    listen 443 ssl;
    server_name checkout.example.com;

    location / {
        proxy_pass http://checkout_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Đây là cấu hình minh họa, cần ghép vào cấu hình TLS, timeout và logging của hệ thống thật. Quy trình chuyển đổi:

1. Chuẩn bị upstream Green và kiểm tra DNS/service discovery từ chính proxy.
2. Xác nhận proxy có thể kết nối Green và nhận phản hồi đúng.
3. Cập nhật upstream hoặc biến cấu hình tham chiếu từ Blue sang Green.
4. Kiểm tra cú pháp bằng `nginx -t` trước khi reload.
5. Reload graceful theo quy trình của proxy và theo dõi log/error/connection.
6. Xác minh mọi proxy instance đã nhận cấu hình mới; nếu có nhiều node, không được chỉ reload một node.

Ví dụ các lệnh kiểm tra/reload cho NGINX:

```bash
nginx -t
nginx -s reload
```

Reload graceful thường cho worker mới nhận cấu hình và worker cũ hoàn tất kết nối đang phục vụ theo cơ chế của NGINX. Vì vậy, sau reload có thể vẫn còn request chạy qua upstream Blue trong một khoảng thời gian. Cần theo dõi kết nối cũ và không tắt Blue ngay sau khi lệnh reload trả về.

Với HAProxy hoặc Envoy, cách cập nhật có thể là reload, runtime API hoặc xDS/control plane. Hãy dùng cơ chế được triển khai hỗ trợ, xác minh cấu hình đã được áp dụng trên mọi proxy và chuẩn bị cách quay về cấu hình trước.

## 6. Chuyển backend bằng Kubernetes Service selector

Trong Kubernetes, có thể duy trì một Service ổn định và hai Deployment độc lập. Pod Blue và Green có label phân biệt `slot: blue` và `slot: green`; Service selector quyết định nhóm Pod nào nhận request.

Ví dụ hai Pod template:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-blue
  namespace: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
      slot: blue
  template:
    metadata:
      labels:
        app: checkout-api
        slot: blue
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v1
          ports:
            - containerPort: 8080
```

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-green
  namespace: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
      slot: green
  template:
    metadata:
      labels:
        app: checkout-api
        slot: green
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - containerPort: 8080
```

Service chính ban đầu chọn Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
  namespace: checkout
spec:
  selector:
    app: checkout-api
    slot: blue
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Sau khi Green đã sẵn sàng và vượt qua kiểm thử, đổi selector:

```bash
kubectl patch service checkout-api -n checkout --type=merge -p '{"spec":{"selector":{"app":"checkout-api","slot":"green"}}}'
```

Kiểm tra selector và endpoint:

```bash
kubectl get service checkout-api -n checkout -o yaml
kubectl get endpointslice -n checkout -l kubernetes.io/service-name=checkout-api
kubectl get pods -n checkout -l app=checkout-api -L slot
```

Nếu cần rollback về Blue, cập nhật selector về `slot: blue`:

```bash
kubectl patch service checkout-api -n checkout --type=merge -p '{"spec":{"selector":{"app":"checkout-api","slot":"blue"}}}'
```

**Giới hạn quan trọng:** thay selector là thay đổi object trong Kubernetes API; EndpointSlice controller, kube-proxy hoặc dataplane eBPF/CNI và các node cần thời gian hội tụ. Không nên coi lệnh patch thành công là bằng chứng mọi request lập tức đi tới Green. Kết nối hiện tại có thể tiếp tục tới Pod Blue; DNS của Service vẫn giữ nguyên nhưng đường chuyển tiếp trên từng node có thể cập nhật lệch thời điểm. Theo dõi EndpointSlice, dataplane và request thực từ nhiều vị trí trong cluster.

Ví dụ trên dùng một Service cho traffic chính. Có thể tạo Service riêng `checkout-green` để kiểm thử Green trực tiếp mà không đưa Green vào tuyến production. Tránh để selector chính vô tình khớp cả hai slot; nếu selector chỉ là `app: checkout-api`, Service sẽ chọn cả Pod Blue và Green.

## 7. Chuyển tuyến bằng Ingress, Gateway API hoặc service mesh

Khi có nhiều ứng dụng hoặc cần điều khiển theo host/path, điểm chuyển đổi có thể nằm ở route thay vì selector của Service. Blue và Green có thể có Service riêng; Ingress/Gateway giữ địa chỉ truy cập và thay backend đích.

Ví dụ Gateway API `HTTPRoute` trỏ toàn bộ request tới Service Green:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
  namespace: checkout
spec:
  parentRefs:
    - name: edge-gateway
  hostnames:
    - checkout.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: checkout-green
          port: 80
```

Ví dụ giả định Gateway, listener, controller và hai Service đã được cấu hình. Gateway API là API chuẩn, nhưng khả năng và thời gian áp dụng route phụ thuộc controller và các tính năng được hỗ trợ. Cần kiểm tra trạng thái route (ví dụ Accepted/Programmed), backend health và request qua hostname thực tế.

Ingress controller truyền thống có thể dùng annotation hoặc cấu hình controller riêng để đổi Service backend. Service mesh có thể dùng VirtualService/DestinationRule hoặc cơ chế tương đương để đổi subset đích. Cú pháp và semantics khác nhau giữa sản phẩm; không sao chép cấu hình của một controller sang controller khác nếu chưa xác minh.

Ưu điểm của lớp route là có thể giới hạn cutover theo host, path hoặc header. Ví dụ, chỉ chuyển `/checkout` sang Green trong khi `/catalog` vẫn giữ tuyến cũ. Tuy nhiên, nếu hai path dùng chung session, API hoặc dữ liệu, cần kiểm tra tương thích giữa chúng. Chuyển một path riêng có thể tạo ra tổ hợp phiên bản mới/cũ ở cấp nghiệp vụ.

Với service mesh, cần theo dõi cả control plane lẫn proxy data plane. Cấu hình route đã được control plane chấp nhận chưa có nghĩa mọi sidecar/gateway đã nhận cấu hình. Quan sát trạng thái phân phối cấu hình, route thực tế và metric theo cluster/zone trước khi kết thúc cutover.

## 8. Vì sao DNS thường không phải điểm cutover nhanh?

DNS có thể đổi record của `checkout.example.com` từ địa chỉ Blue sang địa chỉ Green. Cách này dễ hiểu và có ích khi chuyển giữa hai endpoint độc lập, nhưng độ trễ chuyển đổi phụ thuộc nhiều cache.

Các yếu tố ảnh hưởng:

- Resolver recursive có thể cache record tới hết TTL.
- Client, runtime, JVM, trình duyệt hoặc thư viện có thể giữ cache riêng hoặc áp dụng TTL khác.
- Kết nối TCP/TLS, HTTP keep-alive, HTTP/2, WebSocket và gRPC đang mở tiếp tục dùng endpoint cũ.
- Một số client truy cập trực tiếp IP hoặc dùng DNS cache dài hơn dự kiến.
- Sau khi rollback DNS, client có thể vẫn tiếp tục tới Green trong thời gian cache cũ còn hiệu lực.

Giảm TTL trước khi cutover có thể giúp rút ngắn thời gian cache ở các resolver tuân thủ TTL, nhưng cần thực hiện trước đủ lâu để TTL cũ hết hạn. TTL thấp không bảo đảm chuyển đổi tức thì. Nếu cần rollback trong vài phút, nên cân nhắc giữ một load balancer/proxy cố định và đổi backend phía sau thay vì thay địa chỉ DNS.

## 9. Kết nối đang mở, session và trạng thái người dùng

Chuyển tuyến thường tác động rõ nhất tới **kết nối mới**. Kết nối đã được thiết lập có thể vẫn gắn với backend cũ cho tới khi hoàn tất hoặc bị đóng. Điều này đặc biệt quan trọng với:

- HTTP keep-alive và HTTP/2 có nhiều request trên cùng kết nối.
- WebSocket và gRPC streaming.
- Request dài, upload/download và tác vụ đồng bộ lâu.
- Session lưu trong memory của Pod thay vì kho dùng chung.
- Sticky session hoặc cookie affinity gắn người dùng với một backend.

Trước cutover, xác định thời gian tối đa cho request và kết nối, chính sách drain, timeout tại từng lớp và hành vi reconnect của client. Nếu Blue bị tắt quá sớm, người dùng có thể thấy connection reset dù request mới đã tới Green thành công.

Nếu session lưu trong bộ nhớ Blue, Green có thể không biết trạng thái đăng nhập hoặc giỏ hàng. Nên dùng session store dùng chung, token có thể xác minh bởi cả hai phiên bản hoặc cơ chế migrate session đã kiểm thử. Nếu bắt buộc phải giữ sticky session, cần hiểu người dùng có thể tiếp tục bị ghim vào Blue sau cutover và cách kết thúc affinity đó.

Với tác vụ nền, chuyển HTTP route không chuyển consumer. Phải điều phối riêng producer, worker, scheduler và queue. Trước khi dừng Blue, xác nhận job đang chạy đã hoàn tất hoặc có checkpoint/retry an toàn; bảo đảm không có hai scheduler cùng phát cùng một tác vụ.

## 10. Quy trình cutover và rollback có kiểm soát

Một lần chuyển Blue-Green nên được thực hiện theo các giai đoạn có tiêu chí rõ ràng.

### Trước cutover

1. **Định danh bản phát hành:** ghi image digest, cấu hình, manifest, migration và release ID của Green.
2. **Dựng môi trường Green:** kiểm tra capacity, network policy, secret, certificate, quyền truy cập và phụ thuộc.
3. **Chuẩn bị dữ liệu:** xác nhận schema tương thích; đồng bộ dữ liệu cần thiết và xử lý khác biệt nếu Green dùng database riêng.
4. **Kiểm thử riêng:** gọi Green qua endpoint nội bộ hoặc Service thử nghiệm; chạy smoke test và các luồng nghiệp vụ đại diện.
5. **Làm nóng:** warm cache, connection pool và các tài nguyên cần thiết; kiểm tra tải gần với thực tế.
6. **Chuẩn bị route:** xác định lệnh/cấu hình chuyển, người thực hiện, người xác nhận và cách hoàn nguyên.
7. **Ghi baseline:** lưu request rate, 5xx, timeout, p95/p99, số giao dịch, queue lag và tình trạng Blue.

### Tại thời điểm cutover

1. Xác nhận Green vẫn healthy và không có thay đổi cấu hình ngoài kế hoạch.
2. Thực hiện thay đổi tại đúng điểm đã chọn: listener/backend pool, proxy upstream, Service selector hoặc route.
3. Chờ cấu hình hội tụ theo cơ chế của nền tảng; kiểm tra từ nhiều node/zone hoặc điểm quan sát.
4. Gửi request thử qua hostname/đường vào production và xác minh request thực tới Green.
5. Theo dõi tỷ lệ request, lỗi, latency, connection reset, session và dữ liệu nghiệp vụ.
6. Giữ Blue sẵn sàng trong cửa sổ quan sát để có thể chuyển lại nếu cần.

### Khi cần rollback

1. Dừng mở rộng thay đổi hoặc kích hoạt tính năng mới nếu việc đó an toàn.
2. Xác định lỗi thuộc ứng dụng, cấu hình, dữ liệu hay tuyến mạng; lưu log/trace và mốc thời gian.
3. Chuyển điểm cutover về Blue bằng đúng cơ chế đã diễn tập.
4. Chờ route/dataplane hội tụ; xác minh request mới tới Blue và các kết nối cũ được xử lý.
5. Kiểm tra Blue có đọc được dữ liệu do Green ghi và queue/event có tương thích không.
6. Đối chiếu số request/giao dịch và tiếp tục quan sát sau khi Blue nhận lại traffic.

Chuyển route về Blue không đảo ngược dữ liệu đã ghi ở Green. Nếu Green đã tạo dữ liệu theo schema hoặc format mà Blue không hiểu, cần roll forward hoặc phục hồi dữ liệu có kiểm soát. Trước cutover phải xác định rõ giới hạn rollback của schema, event, cache và session.

## 11. Quan sát sau chuyển đổi

Dashboard nên phân biệt Blue và Green bằng nhãn release, slot hoặc backend. Các chỉ số tổng hợp có thể che khuất lỗi nếu một phần request vẫn đi tới Blue hoặc Green.

| Nhóm | Chỉ số / bằng chứng | Câu hỏi cần trả lời |
| --- | --- | --- |
| Lưu lượng | Request/giây theo backend, route, zone và release | Request mới đã chuyển tới Green chưa? Còn traffic ngoài dự kiến ở Blue không? |
| Lỗi | 4xx/5xx, timeout, reset, lỗi TLS và lỗi nghiệp vụ | Green có phát sinh lỗi mới hoặc mất request không? |
| Độ trễ | p50, p95, p99 và thời gian end-to-end | Có tăng độ trễ do cache lạnh hoặc phụ thuộc không? |
| Kết nối | Số kết nối đang mở, drain, reconnect và session affinity | Còn người dùng hoặc job đang gắn với Blue không? |
| Sức khỏe | Health check, Pod Ready, restart, endpoint và capacity | Green có đủ sức phục vụ tải production không? |
| Dữ liệu | Lỗi DB, số bản ghi, giao dịch thành công, event và queue lag | Hai môi trường có ghi/đọc nhất quán không? |
| Định tuyến | Listener/route version, EndpointSlice, trạng thái controller | Cấu hình mới đã tới toàn bộ data plane chưa? |

Không kết luận thành công chỉ vì Green healthy hoặc load balancer hiển thị target xanh. Cần có traffic thật hoặc synthetic traffic qua đúng đường truy cập và kiểm tra kết quả nghiệp vụ. Nếu lưu lượng thấp, hãy xác định số mẫu tối thiểu và thời gian quan sát đủ dài.

## 12. Thực hành: chọn điểm chuyển Blue sang Green

**Bối cảnh:** `checkout-api:v1` đang phục vụ qua một địa chỉ cố định. Nhóm dựng `checkout-api:v2` thành môi trường Green với ba Pod. Cả hai phiên bản dùng chung database tương thích; hệ thống có Kubernetes Service và Ingress/Gateway trong môi trường thực hành.

### Phần A — Vẽ kiến trúc và chọn điểm chuyển

1. Vẽ request path từ client qua DNS, load balancer, gateway/Ingress, Service tới Pod.
2. Xác định lớp nào đang chọn backend và ai có quyền thay đổi cấu hình.
3. So sánh đổi Service selector với đổi route tại Gateway; ghi ưu/nhược điểm về hội tụ, phạm vi và rollback.
4. Xác định vì sao DNS không phải lựa chọn phù hợp nếu yêu cầu rollback nhanh.

### Phần B — Chuẩn bị Blue và Green

1. Xác nhận Deployment Blue và Green có label riêng, Service không chọn nhầm cả hai slot.
2. Kiểm tra Green qua Service/endpoint thử nghiệm riêng.
3. Chạy readiness, smoke test, kiểm tra database và các phụ thuộc.
4. Ghi baseline metric theo release và xác định ngưỡng dừng.
5. Kiểm tra session, sticky connection, request dài và worker nền.

### Phần C — Thực hiện cutover

1. Cập nhật Service selector hoặc Gateway route theo phương án đã chọn.
2. Quan sát EndpointSlice/route status và xác nhận request mới đi tới Green.
3. Tạo các thao tác đọc/ghi thử nghiệm, đối soát dữ liệu và theo dõi lỗi/latency.
4. Theo dõi kết nối còn lại tới Blue và chỉ kết thúc Blue khi hết thời gian drain và cửa sổ rollback.

### Phần D — Thử rollback

Trong môi trường thử nghiệm, tạo một lỗi có kiểm soát ở Green, ví dụ làm smoke test nghiệp vụ thất bại hoặc đưa ngưỡng lỗi vượt tiêu chí dừng. Chuyển route về Blue, đo thời gian từ quyết định tới khi request mới ổn định ở Blue. Kiểm tra Blue có đọc được dữ liệu Green đã ghi và các kết nối cũ được xử lý như dự kiến.

### Phiếu ghi kết quả

| Phép kiểm | Bằng chứng cần lưu |
| --- | --- |
| Điểm cutover đã chọn | Load balancer, proxy, Service selector, route, mesh hay DNS; lý do lựa chọn |
| Green trước cutover | Health, smoke test, capacity, cấu hình và release ID |
| Thời gian hội tụ | Timestamp cập nhật cấu hình, route/EndpointSlice và request đầu tiên tới Green |
| Kết nối đang mở | Số kết nối còn ở Blue, drain/reconnect và lỗi timeout/reset |
| Kết quả sau chuyển | Traffic theo slot, 5xx, p95/p99, giao dịch và queue |
| Rollback | Thời điểm đổi về Blue, thời gian hội tụ và kết quả smoke test |
| Dữ liệu | Khả năng Blue đọc dữ liệu Green đã ghi; sai lệch cần đối soát |

## 13. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Chỉ ra điểm quyết định backend trong request path của một kiến trúc cụ thể.
2. So sánh load balancer, reverse proxy, Kubernetes Service, Gateway/service mesh và DNS theo hội tụ, phạm vi, health check và rollback.
3. Chuẩn bị Green, kiểm thử trước khi nhận traffic và giữ Blue trong cửa sổ rollback.
4. Thực hiện cutover, xác minh route/data plane và request thực.
5. Giải thích ảnh hưởng của connection draining, session affinity, WebSocket/gRPC và DNS cache.
6. Đo được thời gian chuyển và rollback; phân biệt cấu hình đã cập nhật với traffic đã thực sự hội tụ.
7. Xác minh dữ liệu tương thích và giải thích vì sao chuyển tuyến không tự hoàn tác dữ liệu.

Điểm cutover tốt là điểm mà đội vận hành có thể quan sát, kiểm soát và hoàn nguyên với thời gian phù hợp yêu cầu dịch vụ. Blue-Green chỉ đạt mục tiêu khi Green đã được kiểm tra, tuyến mới hội tụ, kết nối cũ được xử lý và dữ liệu vẫn an toàn nếu phải quay lại Blue.

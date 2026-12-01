# Tìm nguyên nhân người dùng vẫn tới phiên bản cũ sau chuyển lưu lượng

> **Chương: Sự cố và chẩn đoán.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này là runbook điều tra khi thao tác cutover đã báo thành công nhưng một số người dùng vẫn nhận response từ phiên bản cũ.

## 1. Mô tả sự cố và mục tiêu chẩn đoán

Một lần chuyển traffic có thể thay đổi selector của Service, weight của Gateway route, target group của load balancer, alias hoặc DNS record. Tuy vậy, người dùng vẫn có thể thấy hành vi hoặc response của bản phát hành trước.

Hiện tượng này không nhất thiết có một nguyên nhân duy nhất. Request có thể vẫn đi tới phiên bản cũ vì:

- Một lớp routing chưa nhận cấu hình mới.
- Endpoint phía sau Service hoặc load balancer vẫn chứa backend cũ.
- Kết nối đã mở trước cutover tiếp tục được tái sử dụng.
- Sticky session giữ người dùng ở backend cũ.
- DNS resolver hoặc CDN còn giữ kết quả cũ.
- Cache trả lại response được tạo bởi phiên bản cũ.
- Một region, cluster hoặc ingress path chưa được chuyển.
- Client retry hoặc gọi endpoint khác.
- Telemetry gắn nhầm version hoặc đang hiển thị dữ liệu cũ.

Mục tiêu là xác định **request cụ thể đã đi qua những lớp nào, được route tới backend nào và backend thực sự chạy release nào**. Không kết luận chỉ dựa trên số Pod, trạng thái pipeline hoặc thông báo cutover thành công.

## 2. Hiểu đường đi của một request

Với ứng dụng Kubernetes hoặc cloud, request thường đi qua nhiều lớp:

~~~text
Browser / Mobile / API Client
            |
            v
DNS resolver / Client cache
            |
            v
CDN / Edge cache / WAF
            |
            v
External Load Balancer
            |
            v
Ingress / Gateway / API Gateway
            |
            v
Service Mesh / Proxy (nếu có)
            |
            v
Kubernetes Service / Cloud service discovery
            |
            v
Endpoint / Target group
            |
            v
Pod / VM / Function instance
            |
            v
Application response
~~~

Mỗi lớp có thể có cấu hình, cache, connection pool và thời gian hội tụ riêng. Chuyển route ở Gateway không tự động xóa cache CDN; đổi Service selector không đóng mọi TCP connection đang mở; cập nhật DNS không làm mọi resolver bỏ cache ngay lập tức.

### 2.1. Phân biệt các cơ chế cutover

| Cơ chế chuyển traffic | Thành phần thay đổi | Thành phần thường giữ nguyên |
| --- | --- | --- |
| Kubernetes Service selector | Tập Pod endpoint được Service chọn | ClusterIP và DNS name của Service |
| Ingress/Gateway route | Backend hoặc tỷ lệ weight | DNS hostname bên ngoài thường không đổi |
| External load balancer | Target group/backend pool | Hostname có thể không đổi |
| DNS cutover | Địa chỉ đích mà resolver trả về | Resolver/client có thể cache record cũ |
| CDN/origin switch | Origin hoặc routing rule ở edge | Edge location có thể cập nhật không đồng thời |
| Service mesh | Destination/cluster/route policy | Connection hiện tại có thể tiếp tục tới upstream cũ |
| Function alias/stage | Version nhận invocation mới | Invocation đang chạy có thể vẫn hoàn tất trên version cũ |

Trước khi điều tra, ghi rõ cơ chế đã dùng. Nếu cutover chỉ đổi Service selector mà DNS record không đổi, không nên bắt đầu bằng việc sửa TTL DNS.

## 3. Xác nhận người dùng thực sự nhận phiên bản cũ

Đầu tiên cần loại trừ nhầm lẫn giữa response cũ và dữ liệu cũ.

Một response có nội dung cũ có thể đến từ:

- Backend thực sự chạy image cũ.
- Backend mới nhưng đang đọc cache/database chưa cập nhật.
- CDN/browser cache response cũ.
- Feature flag hoặc cohort khiến người dùng vẫn thấy hành vi cũ.
- Request được route tới một region chưa deploy.
- Log/metric không gắn đúng release identity.

### 3.1. Gắn release identity vào response và telemetry

Ứng dụng nên expose metadata không nhạy cảm để xác định release đang phục vụ, ví dụ:

~~~http
X-Service-Name: orders-api
X-Release-Version: 3.2.0
X-Release-Id: orders-api-2026-11-30.42
~~~

Có thể dùng endpoint nội bộ như /version hoặc /build-info để trả:

- Service name.
- Release ID.
- Image digest rút gọn hoặc build identifier.
- Config revision.
- Region/zone và instance identity nếu cần.

Không đưa secret, token, hostname nội bộ nhạy cảm hoặc thông tin hạ tầng không cần thiết vào response công khai. Header debug nên được kiểm soát hoặc chỉ bật ở môi trường phù hợp.

### 3.2. So sánh cùng một request qua nhiều đường

Thu thập:

- URL/hostname và path.
- Thời điểm, region và client type.
- Request ID/trace ID.
- Release header hoặc build ID.
- Cache status và Age header nếu có.
- Backend/target identity trong access log.
- Có dùng cookie affinity hoặc authorization context đặc biệt không.

Thử cùng một request qua public endpoint, internal preview endpoint và direct backend health/version endpoint. Dùng cùng method, header và payload an toàn. Không dùng request có side effect thật để thử routing.

### 3.3. Đừng dùng một request đơn lẻ để kết luận

Load balancer, sticky session và connection reuse có thể khiến request lặp lại từ một client luôn đi cùng backend. Kiểm tra nhiều client/session, request mới và connection mới. So sánh tỷ lệ theo release version trong một khoảng thời gian đủ dài.

## 4. Phân loại nhanh theo triệu chứng

| Triệu chứng | Nơi cần kiểm tra đầu tiên | Dấu hiệu gợi ý |
| --- | --- | --- |
| Mọi người dùng đều nhận bản cũ | Route, Service selector, target group, release controller | Cutover chưa được áp dụng ở lớp routing chính |
| Chỉ một số người dùng nhận bản cũ | Sticky session, cookie, client connection, cohort | Request bị giữ theo session hoặc nhóm người dùng |
| Chỉ một region nhận bản cũ | Regional LB, regional Gateway, cluster rollout, DNS | Một vùng chưa hội tụ hoặc chưa được promote |
| Chỉ browser nhận bản cũ | Browser cache, service worker, CDN | Response hoặc asset cũ được cache ở client/edge |
| Request mới vào bản mới, request đang mở vẫn ở bản cũ | Keep-alive, HTTP/2, WebSocket, gRPC, connection pool | Connection cũ chưa drain |
| EndpointSlice chỉ có Pod mới nhưng response vẫn cũ | Gateway/LB khác, mesh, cache, đường gọi trực tiếp | Request không đi qua Service vừa kiểm tra |
| Pipeline báo cutover thành công nhưng route status chưa cập nhật | Gateway/Ingress controller reconciliation | Control plane đã nhận yêu cầu nhưng dataplane chưa áp dụng |
| Version header mới nhưng nội dung nghiệp vụ cũ | Cache dữ liệu, feature flag, database state | Backend mới nhưng state hoặc flag chưa đổi |

## 5. Chẩn đoán theo thứ tự từ ngoài vào trong

Đi từ request người dùng về Pod giúp xác định lớp đầu tiên còn trỏ tới backend cũ. Mỗi bước cần ghi bằng chứng trước khi thay đổi cấu hình.

### Bước 1 — DNS và client resolver

Kiểm tra khi cutover có đổi DNS record hay không. Nếu DNS không thay đổi, DNS không phải nghi phạm chính.

Với DNS cutover:

- Kiểm tra authoritative record và TTL hiện tại.
- So sánh kết quả từ nhiều resolver/region.
- Xem resolver cache, JVM/runtime DNS cache và client cache.
- Xem record cũ còn được trả trong khoảng TTL hoặc do negative caching không.
- Xác định có split-horizon DNS hoặc private/public zone không.

Lệnh kiểm tra mẫu:

~~~bash
nslookup orders.example.com
dig orders.example.com
dig @1.1.1.1 orders.example.com
dig @8.8.8.8 orders.example.com
~~~

Các resolver công cộng chỉ hữu ích nếu hostname có thể truy vấn công khai. Với private DNS, dùng resolver trong đúng VPC/VNet hoặc mạng nội bộ. Kết quả resolver khác nhau không tự chứng minh lỗi; cần đối chiếu với TTL, authoritative answer và vị trí client.

Không thể buộc tất cả resolver/client cập nhật ngay bằng cách sửa TTL sau khi cutover. TTL mới thường không xóa cache record đã được lưu theo TTL cũ. Nếu cần chuyển tức thời, dùng routing layer phù hợp và chấp nhận giới hạn connection/cache đã tồn tại.

### Bước 2 — CDN, browser cache và service worker

Kiểm tra:

- Cache-Control, ETag, Last-Modified và Age.
- CDN cache hit/miss và origin selected.
- Cache key có bao gồm host/path/query/header cần thiết không.
- HTML cũ có tham chiếu asset bundle cũ không.
- Service worker có cache response hoặc giữ app shell cũ không.
- Edge location nào chưa nhận invalidation/routing update.

Thử request với cache bypass có kiểm soát, ví dụ query nonce chỉ khi cache key được thiết kế để xử lý đúng. Không mặc định thêm query string sẽ bypass mọi CDN; nhiều cache policy bỏ qua query string hoặc chuẩn hóa nó.

Nếu response có Age lớn hoặc CDN báo cache hit, so sánh response từ edge với origin trực tiếp trong môi trường an toàn. Invalidate cache chỉ khi xác định cache là nguyên nhân và đã đánh giá tải origin có thể tăng đột ngột.

### Bước 3 — External load balancer

Kiểm tra:

- Listener/rule có trỏ target group mới không.
- Target health và target registration.
- Drain/deregistration delay.
- Stickiness/session persistence.
- Connection reuse và idle timeout.
- Region/zone và failover target.
- Có target cũ còn healthy nên vẫn được chọn không.

Một target cũ còn trong pool có thể tiếp tục nhận request mới nếu rule hoặc target group chưa thay đổi hoàn toàn. Nếu target đã bị deregister nhưng còn connection đang drain, request trên connection đó có thể tiếp tục tới backend cũ trong khoảng được cấu hình.

### Bước 4 — Ingress, Gateway và API Gateway

Kiểm tra desired route và trạng thái controller:

- Backend Service/target đúng không?
- Weight có đúng tổng và đúng candidate không?
- Hostname/path/method match rule nào?
- Có rule ưu tiên cao hơn đang bắt request trước không?
- Route đã Accepted/Programmed chưa?
- Controller có lỗi reconcile hoặc thiếu quyền không?
- Có nhiều Gateway/Ingress controller hoặc nhiều class không?
- Có region/namespace dùng một route object khác không?

Với Gateway API, kiểm tra trạng thái HTTPRoute và các condition của parent:

~~~bash
kubectl get httproute orders-api -n production -o yaml
kubectl describe httproute orders-api -n production
kubectl get gateway -n gateway-system
kubectl describe gateway public-gateway -n gateway-system
~~~

Không chỉ xem YAML trong Git. Git là desired state; cần kiểm tra object live và status của controller. Một manifest đã merge không chứng minh dataplane đã áp dụng.

### Bước 5 — Service mesh và proxy

Nếu dùng service mesh, kiểm tra:

- VirtualService/HTTPRoute/DestinationRule hoặc resource tương đương.
- Subset/version label và endpoint membership.
- Proxy sidecar/gateway đã nhận config mới chưa.
- xDS/config sync status hoặc proxy sync error.
- Locality-aware routing, outlier detection và retry policy.
- Connection pool và upstream keep-alive.

Control plane có thể đã cập nhật route nhưng một số proxy chưa nhận config hoặc không thể kết nối endpoint mới. So sánh trạng thái route ở control plane với trạng thái thực tế của proxy tại các node/region bị ảnh hưởng.

### Bước 6 — Kubernetes Service và EndpointSlice

Nếu dùng Kubernetes Service selector để cutover Blue-Green, kiểm tra live selector:

~~~bash
kubectl get service orders-api -n production -o yaml
kubectl describe service orders-api -n production
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api
kubectl get pods -n production -l app=orders-api --show-labels
~~~

Giả sử Blue có label slot=blue và Green có label slot=green. Sau cutover, stable Service phải chọn đúng slot=green. EndpointSlice phải chỉ có endpoint Ready của Green.

Các trường hợp thường gặp:

- Selector vẫn là slot=blue: patch chưa được thực hiện hoặc controller đã reconcile ngược lại.
- Selector là slot=green nhưng EndpointSlice còn endpoint Blue: kiểm tra label Pod, controller cập nhật EndpointSlice và trạng thái Pod.
- EndpointSlice chỉ có Green nhưng user vẫn thấy Blue: request có thể đi qua Gateway/LB khác, connection cũ hoặc cache.
- Không có endpoint Ready: Green chưa Ready, selector sai hoặc Pod không được chọn.

EndpointSlice là bằng chứng về endpoint của Service tại thời điểm kiểm tra; nó không cho biết mọi connection đang mở đã chuyển sang endpoint mới.

### Bước 7 — Pod, VM hoặc function instance

Kiểm tra phiên bản thực tế của backend:

~~~bash
kubectl get pods -n production -l app=orders-api -o wide
kubectl get pods -n production -l app=orders-api -L slot,release
kubectl rollout status deployment/orders-api-green -n production
kubectl describe deployment orders-api-green -n production
~~~

Đối chiếu:

- Image digest thực tế trong Pod spec/status.
- Label release/slot.
- Container restart và readiness.
- Node/zone placement.
- Log khởi động và release ID.
- Endpoint/version response nội bộ.

Nếu có nhiều Deployment, StatefulSet hoặc ReplicaSet cho cùng service, liệt kê toàn bộ owner. Đừng chỉ kiểm tra Deployment candidate rồi giả định không còn workload cũ nào đang nhận traffic.

## 6. Kubernetes: phân biệt selector, endpoint và connection

Khi Service selector đổi từ Blue sang Green:

1. API server lưu Service spec mới.
2. EndpointSlice controller phát hiện selector thay đổi và cập nhật endpoint phù hợp.
3. Node dataplane (kube-proxy hoặc implementation tương đương) nhận thay đổi endpoint.
4. Connection mới được chuyển theo trạng thái routing đã hội tụ.
5. Connection đã thiết lập có thể tiếp tục tới Pod cũ cho đến khi đóng hoặc drain.

Quá trình này không phải một giao dịch nguyên tử trên toàn bộ cluster.

### 6.1. Kiểm tra Service selector và Pod label

~~~bash
kubectl get svc orders-api -n production -o jsonpath='{.spec.selector}'
kubectl get pods -n production -l app=orders-api --show-labels
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api -o wide
~~~

Đối chiếu đúng key/value của label. Một typo như slot=green-v2 trong Pod nhưng Service chọn slot=green sẽ khiến endpoint không xuất hiện. Nếu Service selector chỉ lọc app=orders-api trong khi cả Blue và Green cùng mang label này, Service có thể chọn cả hai pool.

### 6.2. Kiểm tra endpoint readiness

Pod Running không đồng nghĩa Pod Ready. EndpointSlice có thể đánh dấu endpoint chưa sẵn sàng hoặc loại nó khỏi traffic theo trạng thái readiness và cấu hình Service.

~~~bash
kubectl get pods -n production -l app=orders-api -o wide
kubectl describe pod <pod-name> -n production
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api -o yaml
~~~

Kiểm tra readiness probe, startup probe, termination state và endpoint conditions. Không sửa readiness probe để ép Pod cũ/nghi lỗi nhận traffic.

### 6.3. Connection tracking và keep-alive

Service selector đổi không đóng ngay:

- TCP connection đang mở.
- HTTP keep-alive connection.
- HTTP/2 multiplexed connection.
- WebSocket.
- gRPC stream.
- Connection pool trong client hoặc proxy.

Một client có thể tiếp tục gửi request qua cùng connection tới backend cũ. Vì vậy, nếu endpoint mới đã đúng nhưng một số request vẫn đến Blue, hãy so sánh request trên connection mới và connection cũ.

Có thể cần connection draining, graceful shutdown, maximum connection age hoặc giới hạn thời gian giữ stream. Cấu hình cụ thể phụ thuộc ingress, proxy, client và giao thức.

## 7. Sticky session và affinity

Sticky session cố định một client/session vào backend trong một khoảng thời gian. Sau cutover, cookie affinity hoặc consistent hash có thể tiếp tục chọn backend cũ nếu backend đó vẫn tồn tại trong pool.

Kiểm tra:

- Kubernetes Service sessionAffinity.
- Cookie-based stickiness ở load balancer/Ingress.
- Consistent hashing theo header/cookie/IP.
- Service mesh consistent hash policy.
- Session store và token chứa routing hint.
- Affinity timeout/TTL.

Với Kubernetes Service:

~~~bash
kubectl get service orders-api -n production -o yaml
~~~

Kiểm tra trường sessionAffinity và các thiết lập liên quan. Nếu có sticky session ở tầng khác, Service YAML không thể cho biết toàn bộ hành vi.

Không tắt affinity một cách vội vàng nếu ứng dụng phụ thuộc local session hoặc cache cục bộ. Trước tiên xác minh session có thể được chia sẻ hoặc phục hồi trên phiên bản mới.

## 8. DNS, CDN và cache: tránh nhầm routing với response cache

Có ba loại cache thường bị nhầm:

| Cache | Lưu gì? | Tác động |
| --- | --- | --- |
| DNS cache | Hostname → IP/record | Client tiếp tục kết nối tới endpoint cũ |
| CDN/HTTP cache | Response hoặc asset | Client nhận nội dung được tạo trước cutover |
| Application cache | Data/business object | Backend mới vẫn trả dữ liệu cũ |

Đối chiếu header và telemetry:

- Age: thời gian response nằm trong cache, nếu cache thêm header này.
- X-Cache hoặc header vendor tương đương: HIT/MISS/BYPASS.
- ETag/Last-Modified: validator của representation.
- X-Release-Version: phiên bản backend đã tạo response.
- X-Cache-Key/debug metadata: chỉ khi được phép và không lộ thông tin nhạy cảm.

Một response có version header mới nhưng dữ liệu cũ thường gợi ý application cache hoặc database state. Response không có version header chưa đủ để kết luận backend cũ.

### 8.1. Invalidation có thể làm tăng tải origin

Purge CDN hoặc flush application cache diện rộng có thể làm mọi request trở thành cache miss. Trước khi invalidate:

- Xác định cache key/prefix cần xóa.
- Ước lượng origin QPS sau purge.
- Có rate limit hoặc stale-while-revalidate nếu phù hợp.
- Ưu tiên invalidate theo path/version/tenant.
- Theo dõi database, cache và origin latency.

Không flush toàn bộ cache như bước chẩn đoán đầu tiên.

## 9. Kiểm tra multi-region và nhiều cluster

Một lần release có thể hoàn tất ở region A nhưng chưa ở region B. Người dùng ở B vẫn nhận phiên bản cũ dù dashboard toàn cục báo thành công.

Kiểm tra theo từng vùng:

- Release ID và image digest của workload.
- Gateway/Ingress route và weight.
- Load balancer target group.
- DNS/health-based routing.
- Service mesh policy.
- EndpointSlice và Pod readiness.
- Cache/CDN edge location.
- Rollout controller reconciliation.

Lập bảng quan sát:

| Region/cluster | Route target | Backend version | Endpoint healthy | Traffic thực tế |
| --- | --- | --- | --- | --- |
| ap-southeast-1 | Green | 3.2.0 | 3/3 | 100% |
| ap-southeast-2 | Blue | 3.1.0 | 3/3 | 100% |
| ap-northeast-1 | Green | 3.2.0 | 2/3 | 100% |

Đây là ví dụ minh họa. Region thứ hai chưa cutover, còn region thứ ba đã route nhưng candidate thiếu một replica. Không kết luận chỉ từ trạng thái global; phải có release/route evidence theo region.

## 10. Phân biệt traffic cũ do connection với traffic mới do route

Đây là bước quan trọng để tránh thay đổi sai lớp.

1. Gửi request mới bằng một client/process mới.
2. Tạo TCP connection mới và gọi version endpoint.
3. So sánh với request trên connection hiện tại.
4. Kiểm tra access log tại proxy và backend.
5. Xem backend connection age và drain state.
6. Lặp lại từ nhiều node/region.

Nếu request trên connection mới tới Green nhưng connection cũ vẫn tới Blue, route mới có thể đã hoạt động; phần còn lại là connection draining. Nếu cả connection mới đều tới Blue, tiếp tục kiểm tra routing, affinity hoặc một path khác.

### 10.1. HTTP/2 và gRPC

Một HTTP/2 connection có thể multiplex nhiều request trên cùng kết nối. Một client lâu sống có thể giữ connection tới proxy/backend cũ lâu hơn dự kiến. Với gRPC streaming, stream có thể tiếp tục tới backend cũ cho đến khi kết thúc hoặc bị drain.

Kế hoạch cutover cần quy định:

- Maximum connection age.
- Graceful shutdown timeout.
- GOAWAY behavior cho HTTP/2 nếu hỗ trợ.
- Drain timeout cho stream dài.
- Client reconnect/backoff.
- Retry semantics và idempotency.

Đừng force close mọi connection ngay lập tức nếu thao tác đó làm mất request hoặc giao dịch đang xử lý.

## 11. Kiểm tra service discovery và đường gọi nội bộ

Người dùng có thể nhận response từ phiên bản cũ vì frontend mới gọi một backend nội bộ chưa được chuyển:

- API gateway đã route tới frontend mới nhưng frontend gọi orders-api cũ.
- Service A gọi DNS name của một service khác.
- Một worker dùng endpoint hoặc connection string cũ.
- Một internal client cache địa chỉ IP.
- Một service mesh route nội bộ có rule riêng.

Trace distributed cần ghi upstream service, destination cluster/host, release ID và request ID. Đừng chỉ kiểm tra đường vào public endpoint; theo trace tới dependency thực tế.

## 12. Runbook xử lý theo bằng chứng

### Giai đoạn A — Xác định phạm vi

1. Ghi thời điểm cutover, release ID và target mong muốn.
2. Chọn một số request bị ảnh hưởng, lấy request/trace ID.
3. Xác minh response version từ backend, loại trừ cache/flag/data cũ.
4. Xác định client, region, hostname, path và session.
5. So sánh request mới với connection hiện tại.

### Giai đoạn B — Khoanh vùng lớp sai

1. Kiểm tra DNS nếu có đổi DNS.
2. Kiểm tra CDN/cache nếu response có cache hit.
3. Kiểm tra external LB target group.
4. Kiểm tra Ingress/Gateway route và status controller.
5. Kiểm tra Service mesh route/proxy sync.
6. Kiểm tra Kubernetes Service selector và EndpointSlice.
7. Xác minh Pod/VM/function version thực tế.

Ghi rõ lớp đầu tiên có cấu hình hoặc trạng thái khác với release plan. Không sửa đồng thời nhiều lớp vì sẽ khó xác định nguyên nhân và có thể tạo thêm sự cố.

### Giai đoạn C — Giảm tác động

Tùy nguyên nhân:

- Nếu route chưa hội tụ: pause promotion và chờ controller/dataplane áp dụng hoặc xử lý lỗi reconcile.
- Nếu endpoint sai: sửa selector/label theo release plan sau khi xác minh ownership.
- Nếu sticky session giữ backend cũ: giảm affinity theo policy hoặc chờ hết TTL, đồng thời bảo đảm session tương thích.
- Nếu connection cũ chưa drain: dùng graceful drain và theo dõi request in-flight.
- Nếu CDN cache cũ: invalidate phạm vi cần thiết sau khi đánh giá origin capacity.
- Nếu một region chưa chuyển: giữ region đó ở trạng thái đã biết, không tăng traffic toàn cục.

### Giai đoạn D — Xác minh và kết thúc

1. Kiểm tra request mới từ nhiều client/region.
2. Xác nhận tỷ lệ response theo release version đạt target.
3. Xác nhận không còn request mới tới backend cũ ngoài drain window.
4. Theo dõi error rate, latency, retry và business outcome.
5. Ghi nguyên nhân gốc, lớp gây lỗi và thời gian hội tụ.
6. Cập nhật runbook, timeout/drain/TTL hoặc automation gate nếu cần.

## 13. Khi nào nên rollback?

Không rollback ứng dụng chỉ vì một vài connection cũ còn sống trong khoảng drain đã dự kiến. Cần phân biệt lỗi routing với lỗi candidate.

| Tình huống | Hành động phù hợp |
| --- | --- |
| Connection cũ còn tới Blue nhưng request mới tới Green, trong drain window | Theo dõi drain; không rollback chỉ vì hiện tượng này |
| Route mới chưa được controller áp dụng | Pause promotion, sửa reconcile/routing; giữ backend stable an toàn |
| Green trả lỗi hoặc business metric xấu | Dừng promotion và route về stable theo runbook |
| CDN trả response cache cũ | Xác minh cache key/TTL/invalidation; đánh giá origin load |
| Một region chưa cutover | Cô lập vùng đó và hoàn tất/hoãn theo regional plan |
| Green mới nhưng dữ liệu/feature flag cũ | Điều tra state/config; không nhầm với routing |
| Blue không còn tương thích với dữ liệu Green đã ghi | Không route-back mù; roll-forward hoặc data repair |

Trước khi route-back, xác minh Blue còn chạy, đủ capacity, đọc được state hiện tại và có quyền/secret hợp lệ. Nếu Green đã ghi schema hoặc state không tương thích, chuyển traffic về Blue có thể gây lỗi dữ liệu.

## 14. Những thao tác dễ làm sự cố nặng hơn

- Purge toàn bộ CDN/cache khi chưa biết cache có phải nguyên nhân.
- Hạ DNS TTL sau cutover rồi kỳ vọng mọi resolver cập nhật tức thì.
- Xóa Pod cũ trước khi drain connection hoặc giữ rollback window.
- Xóa backend cũ khỏi load balancer khi còn request in-flight.
- Tắt sticky session khi session nằm trong local memory và chưa có phương án chuyển.
- Patch Service selector nhiều lần liên tục khi EndpointSlice chưa kịp hội tụ.
- Sửa cả DNS, Gateway, Service và mesh cùng lúc mà không ghi lại trạng thái trước đó.
- Dùng một request từ một client để kết luận toàn bộ traffic.
- Dựa vào pipeline status mà không kiểm tra live data plane.
- Route-back về phiên bản cũ mà không kiểm tra data/schema compatibility.

## 15. Bộ lệnh kiểm tra nhanh trên Kubernetes

Các lệnh dưới đây chủ yếu đọc trạng thái. Thay namespace, resource và label theo môi trường thực tế.

~~~bash
# Workload và release labels
kubectl get deployments,replicasets,pods -n production -l app=orders-api -o wide
kubectl get pods -n production -l app=orders-api --show-labels

# Service selector và endpoints
kubectl get svc orders-api -n production -o yaml
kubectl describe svc orders-api -n production
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api -o yaml

# Route và Gateway state
kubectl get httproute orders-api -n production -o yaml
kubectl describe httproute orders-api -n production
kubectl get gateway -n gateway-system

# Pod health và logs
kubectl describe pod <pod-name> -n production
kubectl logs <pod-name> -n production --since=15m

# Rollout status
kubectl rollout status deployment/orders-api-green -n production
kubectl rollout history deployment/orders-api-green -n production
~~~

Không chạy patch, delete, rollout undo hoặc restart chỉ để “thử”. Trước thao tác ghi, lưu trạng thái hiện tại, xác định owner, kiểm tra approval và chọn đúng lớp cần sửa.

## 16. Bài thực hành: Service đã chuyển selector nhưng vẫn thấy Blue

### Bối cảnh

Một service orders-api chạy Blue v3.1.0 và Green v3.2.0. Stable Service được patch selector sang slot=green. Pipeline báo thành công. Một số request vẫn nhận response header version 3.1.0.

Kết quả kiểm tra:

- Live Service selector là app=orders-api, slot=green.
- EndpointSlice chỉ có Pod Green Ready.
- Request mới từ Pod debug nội bộ trả v3.2.0.
- Browser của một số người dùng trả v3.1.0.
- Access log cho thấy browser đó dùng một HTTP/2 connection đã mở trước cutover.

### Nhiệm vụ

1. Service selector và EndpointSlice có cho thấy cutover đã được áp dụng ở lớp Service không?
2. Vì sao browser vẫn nhận v3.1.0?
3. Nên kiểm tra thêm những thông tin nào?
4. Có cần patch Service lần nữa hoặc xóa Pod Blue ngay không?
5. Khi nào có thể kết luận cutover đã hoàn tất?

### Gợi ý lời giải

Service selector và EndpointSlice cho thấy các connection mới qua Service đã chọn Green. Browser đang tái sử dụng HTTP/2 connection đã thiết lập trước cutover, nên request trên connection đó có thể tiếp tục tới Blue. Kiểm tra connection age, upstream Pod trong access log, drain timeout và hành vi GOAWAY/reconnect. Không patch Service lặp lại và không xóa Pod Blue khi còn request in-flight.

Sau khi connection cũ kết thúc hoặc được drain an toàn, xác minh request mới từ nhiều client và region đều nhận release 3.2.0. Kết thúc cutover khi tỷ lệ traffic mới đạt target, không còn request mới vào Blue ngoài drain window đã quy định, business/technical metric ổn định và rollback window vẫn được quản lý.

## 17. Bài thực hành: chỉ một region còn phiên bản cũ

### Bối cảnh

Release Blue-Green đã cutover ở hai region. Region ap-southeast-2 vẫn trả version 3.1.0. DNS hostname giống nhau; CDN có edge ở cả ba vùng. Dashboard global cho thấy 100% traffic vào Green.

### Nhiệm vụ

1. Tại sao dashboard global có thể che region chưa cutover?
2. Những lớp nào cần so sánh theo region?
3. Làm sao phân biệt CDN cache cũ với route target cũ?
4. Có nên invalidate toàn bộ CDN ngay không?

### Gợi ý lời giải

Phân tách metric theo region, cluster, Gateway, target group, backend version và cache status. Gửi request từ mạng/region bị ảnh hưởng, ghi Age/cache status và release header. So sánh response edge với origin nội vùng. Kiểm tra route/EndpointSlice và load balancer target group của ap-southeast-2. Chỉ invalidate cache có phạm vi sau khi xác định cache là nguyên nhân và đánh giá origin capacity. Nếu region chưa cutover, giữ hoặc hoàn tất theo kế hoạch regional; không suy luận từ dashboard tổng.

## 18. Checklist xác nhận cutover hoàn tất

### Release identity

- [ ] Có release ID/version header hoặc build identity đáng tin cậy.
- [ ] Request/trace ID nối được access log, proxy và backend.
- [ ] Phân biệt response cache, feature flag và backend version.

### Routing

- [ ] DNS được kiểm tra nếu có thay DNS.
- [ ] CDN/cache status và origin được xác minh.
- [ ] Load balancer target group đúng.
- [ ] Ingress/Gateway route Accepted/Programmed.
- [ ] Service mesh proxy đã nhận route mới.
- [ ] Service selector và EndpointSlice chỉ chọn backend mong muốn.
- [ ] Mỗi region/cluster đều được kiểm tra.

### Connection và session

- [ ] Sticky session/affinity được hiểu rõ.
- [ ] HTTP keep-alive/HTTP2/gRPC/WebSocket có drain plan.
- [ ] Connection cũ được theo dõi tới khi kết thúc hoặc hết drain window.
- [ ] Session tương thích giữa hai phiên bản.

### Business và recovery

- [ ] Request mới từ nhiều client nhận đúng version.
- [ ] Không còn traffic mới vào backend cũ ngoài drain window.
- [ ] Error rate, latency, retry và business outcome đạt.
- [ ] Blue/stable vẫn đủ capacity trong rollback window.
- [ ] Data/schema compatibility cho route-back đã được xác minh.
- [ ] Live state, nguyên nhân và thời gian hội tụ được ghi lại.

## Ghi nhớ

Khi người dùng vẫn nhận phiên bản cũ sau cutover, hãy theo dõi request từ client qua DNS, CDN, load balancer, Ingress/Gateway, service mesh, Service/EndpointSlice tới backend. Xác minh release identity trong response và trace; phân biệt backend cũ với cache dữ liệu hoặc feature flag cũ.

Service selector và EndpointSlice chỉ mô tả endpoint mà Service chọn tại thời điểm kiểm tra. Connection TCP/HTTP2/WebSocket đã mở, sticky session, DNS cache và CDN cache có thể tiếp tục giữ trạng thái cũ. Kiểm tra theo region và dùng request mới để phân biệt route chưa hội tụ với connection đang drain. Chỉ sửa lớp đã có bằng chứng sai, không purge cache hoặc xóa Pod cũ theo phản xạ. Rollback khi candidate thực sự lỗi và chỉ route về stable sau khi xác minh dữ liệu tương thích.

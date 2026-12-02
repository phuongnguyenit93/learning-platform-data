# Xác định cơ chế khôi phục tuyến đường khi hệ thống định tuyến gặp lỗi

## 1. Vì sao cần kế hoạch khôi phục routing?

Hệ thống định tuyến đưa request từ người dùng tới đúng dịch vụ và phiên bản đang phục vụ. Trong kiến trúc cloud-native, đường đi này có thể qua DNS, CDN/WAF, load balancer, API Gateway, Kubernetes Ingress/Gateway, service mesh, Service và Pod. Một thành phần trong chuỗi bị lỗi có thể khiến người dùng không truy cập được ứng dụng dù các Pod vẫn khỏe.

**Khôi phục tuyến đường (routing recovery)** là khả năng đưa request trở lại một đường đi đã được xác minh khi route hiện tại, bộ điều khiển định tuyến hoặc dataplane gặp sự cố. Kế hoạch này phải trả lời:

- Thành phần nào đang lỗi: DNS, control plane, proxy/data plane, load balancer, Gateway/Ingress, service mesh hay backend?
- Traffic nào bị ảnh hưởng và còn đường đi dự phòng nào?
- Có thể chuyển sang route ổn định gần nhất (last-known-good) hay cần failover sang region/cluster khác?
- Ai có quyền thay route, cách xác minh cấu hình mới và tiêu chí dừng là gì?
- Làm sao bảo đảm fallback vẫn giữ TLS, authentication, authorization, rate limit và các chính sách bảo mật?

Không phải mọi lỗi đều cần đổi route. Nếu backend không khỏe, chuyển traffic sang một backend khác có thể hữu ích; nếu DNS hoặc gateway control plane lỗi, thay image ứng dụng không giải quyết được nguyên nhân. Chẩn đoán đúng lớp giúp giảm thời gian khôi phục và tránh thay đổi dây chuyền.

## 2. Hiểu các lớp trong đường đi của request

Một đường đi phổ biến:

~~~mermaid
flowchart LR
    U[Client] --> D[DNS]
    D --> E[CDN / WAF]
    E --> L[Load Balancer]
    L --> G[Ingress / Gateway]
    G --> M[Service Mesh / Proxy]
    M --> S[Kubernetes Service]
    S --> P[Pod Backend]
    P --> X[Database / Queue / API phụ thuộc]
~~~

Các lớp có vai trò khác nhau:

| Lớp | Nhiệm vụ | Ví dụ lỗi |
| --- | --- | --- |
| DNS | Phân giải hostname thành địa chỉ/đích | NXDOMAIN, record sai, resolver không truy cập được |
| CDN/WAF | Chấm dứt TLS, lọc request, cache và chuyển tiếp | Origin unreachable, policy sai, certificate lỗi |
| Load balancer | Chọn backend, health check, phân phối kết nối | Listener/target lỗi, backend bị loại hết |
| Gateway/Ingress | Áp dụng host/path/header rule, auth và routing | Route invalid, controller không reconcile |
| Service mesh | Định tuyến east-west, retry, timeout, mTLS | Proxy lỗi, xDS/config không cập nhật, policy chặn |
| Kubernetes Service/EndpointSlice | Chọn endpoint Pod phù hợp | Selector sai, endpoint rỗng hoặc Pod không Ready |
| Backend | Xử lý request nghiệp vụ | Crash, saturation, lỗi database hoặc dependency |

### 2.1. Phân biệt control plane và data plane

**Control plane** tạo, kiểm tra, phân phối và đồng bộ cấu hình định tuyến. Ví dụ Kubernetes API server, Gateway controller, Ingress controller, service mesh control plane hoặc cloud management API.

**Data plane** trực tiếp nhận và chuyển tiếp request. Ví dụ Envoy proxy, ingress proxy, cloud load balancer hoặc network appliance.

Hai lớp có thể hỏng độc lập:

- Control plane không truy cập được nhưng dataplane còn chạy cấu hình cuối cùng đã nhận. Một số implementation tiếp tục phục vụ theo last-known config; hành vi này phụ thuộc sản phẩm, thời hạn cache và tình trạng dataplane.
- Control plane vẫn khỏe nhưng dataplane bị crash, mất kết nối mạng hoặc hết tài nguyên; cấu hình hợp lệ không giúp request đi qua proxy đã hỏng.
- Control plane phân phối nhầm cấu hình; nhiều dataplane khỏe nhưng cùng áp dụng route sai.

Vì vậy, kiểm tra cả khả năng điều khiển cấu hình và khả năng chuyển tiếp request thực tế. Một API trả về trạng thái healthy không chứng minh traffic path đang hoạt động.

## 3. Phân loại lỗi trước khi chọn cơ chế khôi phục

### 3.1. Lỗi DNS

Triệu chứng:

- Hostname không phân giải hoặc phân giải ra địa chỉ cũ.
- Một số client truy cập được, một số client không do cache khác nhau.
- Health check của DNS provider chưa phản ánh đúng tình trạng origin.

Hướng xử lý:

- Kiểm tra authoritative record, resolver, TTL, health check và DNS provider.
- Xác nhận endpoint thay thế có TLS certificate đúng hostname.
- Nếu dùng DNS failover, xác định TTL và thời gian cache thực tế của resolver/client.
- Không kỳ vọng đổi record sẽ chuyển mọi kết nối ngay lập tức; connection pool và DNS cache có thể giữ địa chỉ cũ.

### 3.2. Lỗi load balancer hoặc gateway

Triệu chứng:

- Listener không nhận request, target/backend bị đánh dấu unhealthy.
- Route host/path không khớp hoặc gateway trả 404/503.
- Controller không thể tạo/cập nhật listener, target hoặc route.
- Chứng chỉ, TLS policy, WAF hoặc authentication policy không hợp lệ.

Hướng xử lý:

- Kiểm tra listener, certificate, backend health, target registration và route status.
- Xác minh controller có reconcile được cấu hình hay không.
- Nếu dataplane vẫn chạy, kiểm tra route cuối cùng đang được áp dụng.
- Khôi phục route revision gần nhất đã được xác minh hoặc chuyển sang gateway dự phòng.

### 3.3. Lỗi service mesh hoặc proxy

Triệu chứng:

- Sidecar/gateway proxy crash hoặc không nhận được cấu hình mới.
- mTLS handshake, certificate hoặc authorization policy thất bại.
- Retry/timeout làm tăng tải hoặc circuit breaker mở quá rộng.
- Proxy có cấu hình khác nhau giữa các replica.

Hướng xử lý:

- Kiểm tra trạng thái proxy, kết nối control plane, config sync và certificate.
- Xác định lỗi ở một proxy, một zone hay toàn bộ mesh.
- Giữ route cuối cùng còn hợp lệ nếu implementation hỗ trợ.
- Chuyển qua gateway/route dự phòng chỉ khi đường thay thế vẫn thực thi được security policy tương đương.

### 3.4. Lỗi Kubernetes Service hoặc EndpointSlice

Triệu chứng:

- Service tồn tại nhưng không có endpoint Ready.
- Selector không khớp label Pod sau thay đổi manifest.
- Readiness probe sai khiến mọi Pod bị loại khỏi Service.
- EndpointSlice controller hoặc node networking có vấn đề.

Hướng xử lý:

- Kiểm tra selector, Pod labels, Ready condition và EndpointSlice.
- Phân biệt backend không Ready với Service routing bị lỗi.
- Nếu chỉ selector bị thay nhầm, khôi phục selector đã xác minh.
- Không thêm Pod chưa khỏe vào endpoint chỉ để làm số endpoint tăng lên.

### 3.5. Lỗi backend hoặc dependency

Triệu chứng:

- Gateway nhận request nhưng backend trả 5xx/timeout.
- Database, queue, cache hoặc API ngoài quá tải.
- Một phiên bản mới gây lỗi dữ liệu hoặc lỗi nghiệp vụ.

Hướng xử lý:

- Kiểm tra health và telemetry theo backend/version/region.
- Chuyển traffic sang backend ổn định nếu backend đó còn capacity và tương thích dữ liệu.
- Nếu dependency dùng chung đang lỗi, route sang một Pod khác có thể không giúp ích.
- Không chuyển sang region khác nếu region đó vẫn phụ thuộc cùng database hoặc dependency đang lỗi.

## 4. Các kiểu phục hồi tuyến đường

### 4.1. Last-known-good route

Last-known-good là cấu hình định tuyến cuối cùng đã được kiểm tra và biết là hoạt động. Khi một thay đổi route mới gây lỗi, đội vận hành khôi phục cấu hình này.

Điều kiện:

- Route config có version/revision rõ ràng.
- Có lịch sử thay đổi và người phê duyệt.
- Có cách xác minh route đã được dataplane nhận.
- Route cũ vẫn trỏ tới backend còn tồn tại, healthy và tương thích.
- Security policy, certificate và dependency vẫn còn hiệu lực.

Last-known-good không nhất thiết là route cũ nhất; đó là route gần nhất đã vượt qua kiểm tra thực tế. Nếu backend cũ đã bị xóa hoặc credential đã bị thu hồi, quay lại cấu hình cũ có thể tạo thêm sự cố.

### 4.2. Failover sang backend hoặc zone dự phòng

Một route có thể có primary và secondary backend. Khi health check đủ điều kiện loại primary, traffic được chuyển sang secondary.

Phải xác minh:

- Secondary thật sự độc lập với lỗi đang xảy ra.
- Capacity đủ nhận tải chuyển sang.
- Data replication và consistency phù hợp.
- Session, cache và connection có thể được tái tạo hoặc tiếp tục.
- Health check không quá nhạy khiến failover qua lại liên tục.

Nếu cả hai backend dùng chung database đã hỏng, failover compute không khôi phục được nghiệp vụ.

### 4.3. Failover giữa region hoặc cluster

Multi-region failover có thể chuyển hostname hoặc load balancer target sang region khác. Đây là phương án có phạm vi ảnh hưởng lớn và cần diễn tập:

- Region dự phòng đã được triển khai và nhận được artifact/config đúng version.
- DNS, certificate, WAF, route, secret và IAM đã sẵn sàng.
- Database replication lag nằm trong RPO đã thống nhất.
- Có quy tắc xác định region nào là writer để tránh split-brain.
- Queue, scheduler, webhook và background worker không xử lý trùng ở hai region.
- Có quy trình failback khi region chính phục hồi.

Không thực hiện failover hai chiều tự động nếu chưa có cơ chế fencing/leader election và ownership rõ ràng. Hai region cùng nhận ghi có thể gây xung đột hoặc mất nhất quán dữ liệu.

### 4.4. Fallback route và trang bảo trì

Khi backend chính không thể phục vụ, có thể:

- Trả trang bảo trì tĩnh qua CDN/object storage.
- Chuyển một số thao tác đọc sang read-only backend nếu dữ liệu còn nhất quán.
- Đưa request có thể xử lý sau vào durable queue.
- Trả lỗi có cấu trúc kèm Retry-After để client retry có kiểm soát.

Fallback cần giới hạn chức năng và nói rõ trạng thái. Không giả vờ request đã thành công nếu chưa ghi dữ liệu. Không chuyển sang một endpoint không có auth hoặc bỏ qua WAF/TLS chỉ để làm request đi qua.

### 4.5. Fail-open và fail-closed

Đây là quyết định bảo mật và nghiệp vụ, không phải lựa chọn hiệu năng đơn thuần:

- **Fail-closed:** khi thành phần xác thực/ủy quyền hoặc policy quan trọng không sẵn sàng, từ chối request. Phù hợp với thao tác nhạy cảm như thanh toán, dữ liệu cá nhân hoặc quản trị.
- **Fail-open:** cho phép một số request đi tiếp khi bộ phận phụ trợ lỗi. Chỉ cân nhắc cho chức năng có rủi ro thấp và đã được phê duyệt, ví dụ một số nội dung cache công khai.

Không dùng fallback route để bỏ qua authentication, authorization, mTLS, kiểm tra tenant hoặc giới hạn rate. Nếu không thể áp dụng chính sách bảo mật tương đương ở route dự phòng, nên từ chối có kiểm soát.

## 5. Thiết kế routing có khả năng phục hồi

### 5.1. Loại bỏ điểm lỗi đơn

Tùy yêu cầu availability, cân nhắc:

- Nhiều gateway/proxy replica và phân tán qua node/zone.
- Load balancer hoặc ingress có health check độc lập.
- Control plane có nhiều replica và quyền truy cập API ổn định.
- DNS provider có cơ chế health-based failover hoặc authoritative redundancy.
- Backend stable/secondary ở zone hoặc region khác.
- Network path và certificate renewal không phụ thuộc một máy hoặc một người.

Nhiều replica không tự động tạo HA nếu tất cả nằm trên cùng node, zone, subnet, control plane hoặc cùng một dependency. Kiểm tra failure domain thực tế.

### 5.2. Health check phải phản ánh khả năng phục vụ

Phân biệt:

- **Liveness:** process có bị kẹt và cần restart không?
- **Readiness:** backend có thể nhận request mới không?
- **Startup:** ứng dụng đã hoàn tất khởi động chưa?
- **Gateway/LB health check:** backend có đáp ứng được điều kiện phục vụ qua đường kiểm tra của router không?
- **Synthetic check:** request mô phỏng đi qua toàn bộ traffic path có thành công không?

Health check quá đơn giản có thể đánh dấu backend healthy dù nó không kết nối được database. Health check quá rộng có thể loại toàn bộ backend khi một dependency không thiết yếu lỗi. Chọn dependency theo mức độ cần thiết cho request đang phục vụ.

Đặt ngưỡng failure threshold, interval và recovery threshold để tránh flapping. Khi backend vừa hồi phục, có thể cần warm-up và slow-start thay vì đưa toàn bộ traffic vào ngay lập tức.

### 5.3. Quản lý timeout, retry và circuit breaker

Retry có thể giúp request đi qua một backend khác khi lỗi tạm thời, nhưng retry không giới hạn tạo tải nhân lên. Thiết kế:

- Timeout từng hop và deadline tổng thể.
- Retry chỉ với lỗi tạm thời và thao tác an toàn/idempotent.
- Exponential backoff và jitter.
- Giới hạn retry budget theo request hoặc dịch vụ.
- Circuit breaker để ngừng gọi backend đang lỗi trong một khoảng thời gian.
- Outlier detection/ejection nếu router hỗ trợ, kèm giới hạn tỷ lệ endpoint bị loại.

Không retry vô hạn thao tác thanh toán hoặc tạo đơn nếu chưa có idempotency key. Một request timeout có thể đã được backend xử lý thành công trước khi response bị mất.

### 5.4. Version hóa route config và dùng last-known-good

Mỗi thay đổi route nên có:

- Revision hoặc commit ID.
- Diff giữa cấu hình trước/sau.
- Lý do và người phê duyệt.
- Kết quả syntax/schema validation.
- Kết quả kiểm tra route status và dataplane sync.
- Kết quả synthetic request sau khi áp dụng.
- Lệnh hoặc thao tác khôi phục revision trước.

Ưu tiên GitOps hoặc cấu hình khai báo có version control. Khi cần rollback, khôi phục đúng commit/revision đã biết tốt và để controller reconcile. Nếu phải thao tác khẩn cấp trực tiếp trên cloud console, ghi lại thay đổi và đồng bộ trở lại nguồn khai báo sau khi ổn định để tránh controller ghi đè.

## 6. Khôi phục route trên Kubernetes

### 6.1. Kiểm tra trạng thái trước khi thay đổi

Các lệnh đọc sau giúp xác định lớp lỗi trong namespace prod:

~~~bash
kubectl config current-context
kubectl -n prod get gateway,httproute
kubectl -n prod get ingress
kubectl -n prod get services
kubectl -n prod get endpointslices
kubectl -n prod get pods -o wide
kubectl -n prod get events --sort-by=.lastTimestamp
kubectl -n prod describe gateway
kubectl -n prod describe httproute
~~~

Gateway API resource có thể thuộc namespace khác hoặc không được cài trong cluster; điều chỉnh lệnh theo API resource hiện có. Đọc status conditions như Accepted và Programmed nếu controller cung cấp, đồng thời kiểm tra log của controller và dataplane.

### 6.2. Kiểm tra Service và EndpointSlice

~~~bash
kubectl -n prod get service orders -o yaml
kubectl -n prod get endpointslice -l kubernetes.io/service-name=orders -o wide
kubectl -n prod get pods -l app=orders --show-labels
kubectl -n prod get pods -l app=orders
~~~

Nếu Service selector là app=orders, nhưng Pod mới chỉ có label app=orders-v2, EndpointSlice có thể rỗng. Khôi phục selector hoặc label theo manifest đã xác minh. Không sửa nhãn tùy tiện khi có nhiều phiên bản cùng tồn tại; phải chắc chắn route trỏ đúng track.

### 6.3. Ví dụ HTTPRoute trỏ về backend stable

Ví dụ rút gọn Gateway API route toàn bộ traffic orders tới Service stable:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders
  namespace: prod
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - orders.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: orders-stable
          port: 80
          weight: 100
~~~

Đây là trạng thái fallback minh họa; cần Gateway, Service, listener, namespace policy và controller tương ứng tồn tại. API Gateway/implementation có thể yêu cầu cấu hình bổ sung. HTTPRoute backend weight mô tả phân phối theo trọng số khi có nhiều backend; không tự bảo đảm health-aware failover cho mọi controller. Phải kiểm tra tính năng health/failover riêng của implementation.

### 6.4. Khôi phục route theo GitOps

Quy trình:

1. Xác định commit/revision route cuối cùng đã vượt qua kiểm tra.
2. Kiểm tra diff và xác nhận backend trong revision đó vẫn tồn tại.
3. Khôi phục nguồn khai báo về revision đã biết tốt theo quy trình GitOps của tổ chức.
4. Chờ controller reconcile và xác nhận status condition.
5. Kiểm tra EndpointSlice/backend health và gửi synthetic request qua hostname production.
6. Theo dõi error rate, latency và traffic distribution sau khi khôi phục.

Không giả định lệnh rollback Deployment cũng khôi phục Gateway/Ingress. Route, workload, ConfigMap/Secret và database migration là các tài nguyên có lịch sử riêng.

### 6.5. Khi Gateway controller không hoạt động

Nếu controller lỗi nhưng dataplane vẫn phục vụ cấu hình cuối cùng, tránh thay đổi route liên tục vì controller có thể không áp dụng được. Xác minh:

- Proxy/gateway data plane còn nhận request không?
- Cấu hình đang chạy là revision nào?
- Có thể khôi phục controller replica hoặc API access không?
- Có gateway dự phòng đã được cấu hình và kiểm tra không?

Nếu dataplane cũng lỗi, chuyển sang phương án gateway/load balancer dự phòng hoặc fallback page đã được diễn tập. Không tạo route mới liên tục khi controller không reconcile được; điều đó chỉ làm tăng khoảng cách giữa desired state và actual state.

## 7. Khôi phục routing trên cloud

Các nền tảng cloud có tên gọi và khả năng khác nhau, nhưng quy trình chung gồm:

1. Kiểm tra health của listener, target/backend pool và load balancer.
2. Xác định route/rule/certificate revision cuối cùng hoạt động.
3. Kiểm tra quota, IP, target registration, subnet và network policy.
4. Chuyển sang target group/backend pool dự phòng nếu đã được cấu hình và health check đạt.
5. Nếu lỗi DNS, kích hoạt failover record theo quy trình đã định và xác nhận TTL/cache.
6. Gửi synthetic request từ các vùng mạng khác nhau.
7. Theo dõi tỷ lệ lỗi, latency, backend distribution và kết nối tồn đọng.

Ví dụ với mô hình primary/secondary target group:

~~~text
Public Listener
    |
    +-- Primary target group (orders-blue)
    |
    +-- Secondary target group (orders-green)

Khi primary không đạt health gate:
    1. Xác minh secondary healthy và đủ capacity
    2. Cập nhật listener rule hoặc failover policy
    3. Xác minh request thực tế đi tới secondary
    4. Theo dõi lỗi, latency và dữ liệu
~~~

Tên thao tác và khả năng tự động failover tùy nhà cung cấp. Không áp dụng lệnh của một cloud vào nền tảng khác nếu chưa xác minh semantics.

### 7.1. DNS failover và giới hạn thực tế

DNS failover có thể thay đổi record để trỏ tới region hoặc endpoint dự phòng. Tuy nhiên:

- Resolver và client có thể cache record lâu hơn TTL khai báo.
- Một số client giữ connection pool và không tra DNS lại ngay.
- DNS health check có thể kiểm tra endpoint nhưng không kiểm tra được toàn bộ giao dịch nghiệp vụ.
- Record dự phòng phải có certificate đúng hostname và route/security policy đầy đủ.
- Failback cần tránh đổi qua lại liên tục khi region chính chập chờn.

Với dịch vụ cần chuyển nhanh, có thể cần global load balancer hoặc traffic manager có health-aware routing thay vì chỉ dựa vào DNS. Dù dùng công cụ nào, vẫn phải diễn tập thời gian chuyển thực tế từ client.

## 8. Bảo đảm dữ liệu và phiên người dùng trong lúc route recovery

### 8.1. Route switch không đồng nghĩa data rollback

Chuyển request từ backend A sang B chỉ thay đường đi. Nó không tự:

- Hoàn tác transaction đã commit.
- Thu hồi message đã phát vào queue.
- Đảo email, SMS, payment hoặc webhook đã gửi.
- Đồng bộ session hoặc cache giữa hai region.
- Khôi phục dữ liệu bị ghi sai.

Trước khi chuyển route, xác định backend dự phòng dùng chung hay database riêng, writer ở đâu và replication lag bao nhiêu. Nếu backend mới ghi dữ liệu mà backend cũ không hiểu, route rollback có thể khiến lỗi nghiệp vụ tiếp tục.

### 8.2. Session và kết nối dài

Các request có thể giữ trạng thái qua nhiều lần gọi:

- Cookie/session lưu ở memory của một backend.
- WebSocket hoặc gRPC stream tồn tại lâu.
- HTTP keep-alive giữ connection tới target cũ.
- Upload/download dài chưa hoàn tất.
- Client giữ DNS cache hoặc IP cũ.

Khi route switch:

- Dùng shared session store hoặc token stateless nếu kiến trúc cho phép.
- Thiết kế connection draining và graceful shutdown.
- Có thời gian overlap đủ để request đang mở kết thúc.
- Chọn thời gian stickiness phù hợp; tránh giữ user ở backend lỗi quá lâu.
- Kiểm tra WebSocket reconnect và retry behavior.

Không cắt kết nối đang xử lý giao dịch không idempotent nếu chưa có cách xác định kết quả. Client có thể retry sau timeout và tạo giao dịch trùng.

### 8.3. Tương thích schema và dữ liệu

Nếu route recovery chuyển từ v2 về v1, cần bảo đảm v1 hiểu schema và giá trị dữ liệu hiện tại. Mô hình Expand–Migrate–Contract giúp giữ khả năng tương thích:

- Expand schema trước khi triển khai phiên bản mới.
- Migrate dữ liệu có kiểm soát và kiểm tra invariant.
- Chỉ Contract sau khi không còn backend/consumer cũ và hết cửa sổ rollback.

Nếu dữ liệu đã thay đổi không tương thích, cân nhắc roll forward, chuyển đổi dữ liệu hoặc phục hồi có đánh giá RPO. Đừng thực hiện route rollback chỉ vì một dashboard báo lỗi mà chưa xem xét trạng thái dữ liệu.

## 9. Observability và tiêu chí xác nhận khôi phục

### 9.1. Tín hiệu cần theo dõi

| Nhóm | Metric/log/event | Mục đích |
| --- | --- | --- |
| Availability | Request success, 5xx, timeout, synthetic check | Xác nhận người dùng truy cập lại được |
| Routing | Route revision, backend distribution, target health, controller sync | Xác nhận cấu hình được áp dụng đúng |
| Latency | p50/p95/p99, connect time, TLS handshake | Phát hiện đường đi mới chậm hơn |
| Capacity | RPS, concurrency, CPU/memory, connection pool | Xác nhận backend dự phòng chịu được tải |
| Dependency | DB, queue, cache, API ngoài, DNS | Phân biệt lỗi routing với lỗi phụ thuộc |
| Security | TLS errors, auth failures, denied policy, WAF events | Bảo đảm fallback không làm suy yếu bảo mật |
| Data/business | Duplicate, failed transaction, invalid state, reconciliation | Xác nhận route recovery không gây sai dữ liệu |

### 9.2. Synthetic test phải đi qua đường thực

Health endpoint nội bộ chỉ kiểm tra backend. Để xác minh routing, synthetic test cần đi qua đúng hostname/listener/gateway mà client sử dụng, từ các vùng mạng phù hợp.

Nên kiểm tra:

- DNS phân giải đúng endpoint dự kiến.
- TLS certificate và hostname hợp lệ.
- Authentication/authorization vẫn hoạt động.
- Request tới đúng backend/release ID.
- Một thao tác đọc an toàn thành công.
- Một thao tác ghi synthetic được kiểm soát nếu cần xác minh write path.
- Không có redirect loop, 404/503 hoặc retry storm.

### 9.3. Điều kiện kết thúc incident

Chỉ tuyên bố routing đã khôi phục khi:

- Route revision đúng đã được dataplane áp dụng.
- Synthetic request qua public path thành công từ các vùng cần thiết.
- Error rate và latency trở về trong SLO trong một cửa sổ ổn định.
- Backend distribution đúng mục tiêu và không còn endpoint unhealthy bất thường.
- Authentication, TLS, WAF và policy không bị bỏ qua.
- Database, queue và business KPI không cho thấy side effect hoặc dữ liệu sai.
- Có kế hoạch xử lý cấu hình tạm và đồng bộ lại GitOps/cloud desired state.

## 10. Runbook xử lý sự cố routing

### Bước 1 – Xác nhận phạm vi ảnh hưởng

1. Ghi thời điểm bắt đầu, hostname, route, region, client và loại request bị lỗi.
2. Kiểm tra synthetic monitoring và dashboard theo từng lớp.
3. Xác định lỗi toàn hệ thống hay chỉ một zone/backend/route.
4. Đóng băng các thay đổi route không liên quan trong lúc điều tra.

### Bước 2 – Khoanh vùng lớp lỗi

1. DNS có phân giải đúng không?
2. CDN/WAF/LB có nhận request và chọn target không?
3. Gateway/Ingress/mesh controller có reconcile và dataplane có sync không?
4. Service có endpoint Ready không?
5. Backend và dependency có hoạt động không?

Không chuyển route trước khi xác định backend đích có thể phục vụ và có đủ capacity.

### Bước 3 – Chọn phương án phục hồi

| Nguyên nhân | Hành động ưu tiên |
| --- | --- |
| Route config mới sai | Khôi phục last-known-good revision |
| Gateway controller lỗi, dataplane còn chạy | Giữ config đang hoạt động, phục hồi controller và kiểm tra sync |
| Gateway/data plane lỗi | Chuyển sang gateway/LB dự phòng đã diễn tập |
| Backend chính lỗi | Failover sang backend stable/secondary đã xác minh |
| DNS lỗi | Khôi phục record hoặc kích hoạt DNS failover đã chuẩn bị |
| Dependency dùng chung lỗi | Giảm tải, fallback chức năng hoặc trả lỗi có kiểm soát; không đổi backend mù quáng |
| Region lỗi | Failover theo runbook multi-region, kiểm tra writer/fencing và replication lag |

### Bước 4 – Áp dụng và xác minh

1. Ghi lại route revision hiện tại và bằng chứng trước khi thay đổi.
2. Dùng identity được phép và thao tác đã phê duyệt.
3. Chờ controller/dataplane nhận cấu hình.
4. Kiểm tra target health, EndpointSlice, route status và certificate.
5. Gửi synthetic request qua public path.
6. Theo dõi metric, log, trace và business KPI sau thay đổi.

### Bước 5 – Ổn định và kết thúc

1. Xác nhận SLO ổn định đủ lâu.
2. Kiểm tra dữ liệu, queue, transaction và session.
3. Đồng bộ route tạm vào desired state hoặc hoàn nguyên thay đổi khẩn cấp theo kế hoạch.
4. Ghi timeline, nguyên nhân gốc, thời gian phát hiện/khôi phục và tác động.
5. Bổ sung kiểm thử failover, alert hoặc guardrail còn thiếu.

## 11. Bài thực hành: khôi phục route cho dịch vụ orders

**Bối cảnh:** dịch vụ orders chạy trên Kubernetes, public traffic đi qua Gateway API và Service orders-stable. Nhóm vừa thay route để trỏ tới orders-canary nhưng Gateway controller không cập nhật được cấu hình; một số request nhận 503. Stable backend vẫn Ready.

### Phần A – Chẩn đoán

1. Kiểm tra DNS và TLS của hostname production.
2. Đọc Gateway/HTTPRoute status conditions và log controller.
3. Kiểm tra Service và EndpointSlice của stable/canary.
4. Xác minh dataplane đang áp dụng route revision nào.
5. Xác nhận stable backend healthy, đủ capacity và có thể truy cập.

### Phần B – Khôi phục

1. Đối chiếu route hiện tại với last-known-good revision.
2. Khôi phục HTTPRoute về backend stable theo nguồn khai báo được quản lý.
3. Chờ controller reconcile hoặc xác nhận dataplane nhận cấu hình.
4. Kiểm tra route status, EndpointSlice và backend health.
5. Gửi synthetic request qua hostname production từ ít nhất hai vùng mạng.

### Phần C – Kiểm tra tác động

1. So sánh 5xx, timeout và p95/p99 trước/sau route recovery.
2. Kiểm tra request đã vào canary có ghi dữ liệu hay phát message không.
3. Đối soát duplicate order/payment và queue backlog.
4. Xác nhận auth, TLS, WAF và rate limit vẫn được thực thi.

### Phần D – Diễn tập tình huống khác

1. Giả lập stable backend unhealthy nhưng Gateway vẫn khỏe.
2. Giả lập DNS record trỏ sai hoặc resolver cache giữ IP cũ.
3. Giả lập Gateway controller mất kết nối API nhưng dataplane vẫn phục vụ.
4. Giả lập mất một zone và đánh giá capacity của zone dự phòng.
5. Ghi thời gian phát hiện, thời gian route switch, thời gian client phục hồi và giới hạn dữ liệu.

**Tiêu chí hoàn thành:** người học phân biệt được lỗi control plane/data plane/backend/DNS; chọn đúng fallback hoặc failover; khôi phục route có version; chứng minh request thực qua đường production hoạt động; và xác nhận bảo mật, dữ liệu, session vẫn an toàn.

## 12. Checklist thiết kế và kiểm thử routing recovery

### Thiết kế

- [ ] Sơ đồ traffic path và failure domain đã được ghi nhận.
- [ ] Control plane và data plane có health check/alert riêng.
- [ ] Có route revision và last-known-good đã xác minh.
- [ ] Backend/zone/region dự phòng có capacity và dependency phù hợp.
- [ ] DNS TTL, cache, connection draining và session behavior đã được đánh giá.
- [ ] Fallback không bỏ qua TLS, authentication, authorization, WAF hoặc rate limit.

### Vận hành

- [ ] Runbook xác định người quyết định, quyền thực thi và điều kiện rollback.
- [ ] Có synthetic test qua public traffic path.
- [ ] Retry, timeout, circuit breaker và health threshold có giới hạn hợp lý.
- [ ] Multi-region có writer ownership, fencing, RPO/RTO và failback plan.
- [ ] Route change được version hóa và đồng bộ với GitOps/cloud desired state.

### Diễn tập

- [ ] Đã thử route config sai và khôi phục last-known-good.
- [ ] Đã thử control plane unavailable và data plane unavailable.
- [ ] Đã thử backend failover, DNS failover và zone/region failover phù hợp.
- [ ] Đã kiểm tra dữ liệu, queue, session và side effect sau route switch.
- [ ] Đã đo thời gian phát hiện, chuyển route và phục hồi từ client.

**Ghi nhớ:** khôi phục routing không chỉ là đổi một backend URL. Cần xác định đúng lớp lỗi, chọn đường dự phòng độc lập với sự cố, khôi phục cấu hình đã biết tốt và xác minh request thực tế qua toàn bộ traffic path. Fallback phải giữ nguyên bảo mật, tương thích dữ liệu và khả năng quan sát; nếu không có đường đi an toàn, trả lỗi có kiểm soát tốt hơn chuyển traffic sang một đích chưa được xác minh.

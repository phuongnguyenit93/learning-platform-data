# Ingress

## Mục tiêu bài học

Sau bài này, bạn có thể mô tả đường đi của request từ Internet hoặc mạng nội bộ đến workload trong container/Kubernetes; phân biệt Ingress resource, Ingress controller, Service, Gateway API và load balancer; đánh giá rủi ro từ host/path routing, TLS termination, annotation, default backend và quyền truy cập controller; đồng thời thiết kế ingress có phạm vi rõ ràng, xác thực phù hợp, giới hạn tài nguyên và phân đoạn backend. Bạn cũng sẽ biết cách quản lý thay đổi, theo dõi exposure, kiểm thử trong môi trường được phê duyệt và xác minh cấu hình thực tế sau triển khai.

## 1. Ingress là gì?

Trong Kubernetes, **Ingress** là một API resource mô tả cách định tuyến HTTP và HTTPS từ bên ngoài cluster đến Service bên trong cluster, thường dựa trên hostname và path. Ingress resource khai báo ý định định tuyến; một **Ingress controller** theo dõi resource đó và cấu hình data plane như reverse proxy hoặc load balancer để thực hiện việc định tuyến.

Ingress là một phần của bề mặt tấn công vì nó tạo ra các điểm vào ứng dụng, quyết định hostname/path nào được công khai, backend nào nhận request và những chính sách nào được áp dụng trước khi traffic đến pod.

Các thành phần liên quan:

- **Ingress resource:** khai báo host, path, backend Service và cấu hình TLS cơ bản.
- **Ingress controller:** triển khai hành vi định tuyến; ví dụ controller dựa trên NGINX, HAProxy, Traefik hoặc cloud load balancer.
- **Service:** cung cấp địa chỉ ổn định và chọn các pod backend.
- **EndpointSlice:** thể hiện các endpoint thực tế mà Service có thể chuyển traffic đến.
- **Load balancer:** nhận traffic bên ngoài và chuyển đến controller hoặc node.
- **Gateway API:** bộ API Kubernetes mở rộng mô hình gateway/listener/route và phân quyền giữa platform owner với application owner.
- **NetworkPolicy:** kiểm soát một phần traffic ở lớp mạng giữa pod/namespace; không thay thế host/path routing hoặc xác thực ứng dụng.

Một Ingress resource không tự tạo ra listener hoặc route nếu không có controller phù hợp đang xử lý nó. Ngược lại, controller có thể được cấu hình bằng nhiều nguồn ngoài Ingress resource, vì vậy cần kiểm kê cả object Kubernetes lẫn cấu hình controller và load balancer.

## 2. Đường đi của request

Một đường đi thường gặp:

```mermaid
flowchart LR
    C[Client] --> D[DNS]
    D --> L[Cloud load balancer / edge]
    L --> IC[Ingress controller]
    IC --> S[Kubernetes Service]
    S --> P[Backend Pod]
    P --> A[Application authentication and authorization]
```

Tùy kiến trúc, load balancer có thể chuyển traffic đến controller qua NodePort, host port hoặc network endpoint; một service mesh có thể thêm proxy ở giữa; TLS có thể kết thúc ở edge, controller hoặc được chuyển tiếp đến backend.

Khi review, hãy xác định:

- DNS record nào trỏ đến load balancer hoặc địa chỉ ingress?
- Load balancer public hay internal? Có listener IPv4 và IPv6 không?
- Listener mở port nào và dùng TLS policy nào?
- Controller nào xử lý Ingress resource và thuộc ingress class nào?
- Host/path được ánh xạ đến Service và port nào?
- Service chọn pod nào qua selector hoặc EndpointSlice?
- Backend có được gọi trực tiếp từ nguồn khác ngoài controller không?
- Xác thực, authorization, rate limit và WAF được thực thi ở lớp nào?
- Header client và source IP được chuyển tiếp, chuẩn hóa và tin cậy ra sao?
- Có đường truy cập thay thế qua NodePort, LoadBalancer Service, port-forward, mesh hoặc public pod IP không?

Không nên suy luận rằng backend chỉ có thể được truy cập qua Ingress vì ứng dụng được công bố qua Ingress. Hãy kiểm tra các Service type, node listener, network route và quyền vận hành thực tế.

## 3. Ingress resource và Ingress controller

Ingress resource là cấu hình mong muốn; controller là thành phần hiện thực hóa cấu hình đó. Hai cluster có thể dùng cùng một Ingress manifest nhưng có hành vi khác nhau nếu controller, version, annotation hoặc mặc định khác nhau.

### 3.1. IngressClass

`IngressClass` chỉ định controller dự kiến xử lý Ingress. Trường `ingressClassName` trên resource liên kết nó với class tương ứng. Một cluster có thể có nhiều controller phục vụ các mục đích khác nhau, ví dụ public, internal, staging hoặc một nhóm ứng dụng riêng.

Kiểm tra:

- Ingress có khai báo `ingressClassName` rõ ràng không?
- Class có trỏ đến controller dự kiến không?
- Có controller nào nhận Ingress không khai báo class hoặc class không xác định không?
- Controller có watch toàn cluster hay chỉ namespace được phép?
- Ai có quyền tạo hoặc sửa IngressClass và tham số controller?
- Public và internal ingress có được tách riêng về network, identity và policy không?

Không dựa vào tên class như `internal` hoặc `private` để kết luận exposure. Phải kiểm tra Service/load balancer, listener và route thực tế được controller tạo ra.

### 3.2. Default backend

Default backend xử lý request không khớp host/path đã khai báo hoặc trường hợp controller được cấu hình chuyển về backend mặc định. Nếu backend mặc định hiển thị trang debug, thông tin phiên bản hoặc ứng dụng nội bộ, request đến hostname lạ có thể làm lộ thông tin.

Nên dùng backend mặc định tối giản, trả lỗi chung, không tiết lộ stack trace hoặc service inventory. Kiểm tra hành vi với Host header không khớp và path không được khai báo.

### 3.3. Controller scope và multi-tenancy

Controller có thể theo dõi resource trong một namespace hoặc toàn cluster. Controller có quyền rộng có thể đọc Ingress, Secret và Service ở nhiều namespace. Cần xác định quyền thực tế của service account, phạm vi watch, cách tách controller và ai được phép tạo route.

Trong cluster dùng chung nhiều nhóm hoặc tenant, cần ranh giới rõ giữa platform team và application team. Không để một namespace không tin cậy tạo Ingress có thể thay đổi cấu hình dùng chung hoặc chiếm hostname của namespace khác.

## 4. Host và path routing

Ingress thường định tuyến dựa trên hostname và path. Một rule có thể đưa nhiều hostname hoặc đường dẫn đến các Service khác nhau.

Ví dụ cấu hình minh họa:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-web
  namespace: production
spec:
  ingressClassName: public
  rules:
    - host: orders.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 8080
```

Đây là ví dụ cấu trúc. Controller, DNS, TLS và các policy liên quan vẫn cần được cấu hình và kiểm tra riêng.

### 4.1. PathType

Kubernetes Ingress định nghĩa các kiểu path chính:

- **Exact:** khớp chính xác path.
- **Prefix:** khớp theo từng segment của path, không đơn giản là so khớp chuỗi prefix tùy ý.
- **ImplementationSpecific:** cách khớp phụ thuộc controller.

Khi nhiều rule cùng khớp, quy tắc ưu tiên của API và hành vi cụ thể của controller cần được hiểu rõ. Với Kubernetes Ingress, path dài hơn được ưu tiên; nếu cùng độ dài thì Exact được ưu tiên hơn Prefix. `ImplementationSpecific` có thể tạo khác biệt giữa controller.

Tránh dùng `ImplementationSpecific` nếu không cần tính năng riêng của controller. Nếu phải dùng, ghi rõ controller/version và có test xác minh. Đặc biệt kiểm tra khác biệt chuẩn hóa dấu gạch chéo, percent-encoding, dấu chấm, path segment và rewrite để tránh một lớp bảo vệ kiểm tra path khác với backend.

### 4.2. Host header và wildcard

Host header là đầu vào do client gửi và có thể bị giả mạo. Ingress routing theo host không thay thế xác minh danh tính hoặc authorization. Nếu ứng dụng dùng Host header để tạo absolute URL, kiểm tra redirect hoặc chọn tenant, cần xác định nguồn host đáng tin cậy và cấu hình trusted proxy đúng cách.

Wildcard host có thể mở rộng phạm vi hơn dự kiến. Ví dụ `*.example.com` có thể bao gồm subdomain được nhóm khác quản lý hoặc tenant có thể tự tạo. Xác định ai được phép sở hữu hostname, ai được cấp DNS record và cách ngăn một namespace chiếm host của namespace khác.

### 4.3. Route overlap và shadowing

Các Ingress resource khác nhau có thể khai báo host/path chồng lấn. Controller có thể hợp nhất cấu hình, chọn rule theo thứ tự hoặc xử lý xung đột theo cách riêng. Điều này có thể khiến request đến backend khác với dự kiến.

Đưa kiểm tra route conflict vào review và CI. Kiểm tra cùng hostname, path overlap, wildcard, default backend và annotation rewrite. Sau triển khai, xác minh route thực tế bằng request test từ đúng network zone.

## 5. TLS termination và chứng thư

Ingress thường kết thúc TLS ở load balancer hoặc controller rồi chuyển traffic đến backend. Trường `tls` trong Ingress có thể tham chiếu Kubernetes Secret chứa certificate và private key cho hostname.

Các câu hỏi cần kiểm tra:

- TLS kết thúc ở edge, controller hay backend?
- Kết nối từ edge đến controller và backend có được mã hóa không?
- Certificate SAN có khớp hostname không?
- Secret chứa private key có namespace, RBAC và encryption phù hợp không?
- Ai được đọc hoặc thay đổi TLS Secret?
- Certificate rotation có cập nhật mọi replica và listener không?
- Controller có fallback certificate nào cho host không khớp?
- TLS protocol/cipher policy có đáp ứng baseline không?
- Có đường HTTP không mã hóa hoặc redirect không nhất quán không?

### 5.1. TLS termination tại ingress

Nếu TLS kết thúc tại ingress controller, traffic từ controller đến backend có thể là HTTP nếu không cấu hình TLS upstream. Điều này có thể chấp nhận trong một số môi trường mạng được bảo vệ, nhưng cần đánh giá threat model, node trust và khả năng quan sát traffic trong cluster.

Với dữ liệu nhạy cảm hoặc ranh giới trust giữa node/namespace, cân nhắc TLS hoặc mTLS từ ingress đến backend. Nếu dùng mTLS, xác minh certificate identity và authorization tại backend; không chỉ bật mã hóa.

### 5.2. TLS passthrough

TLS passthrough không phải hành vi chuẩn được mọi Kubernetes Ingress controller hỗ trợ theo cùng cách. Một số controller có tính năng riêng để chuyển tiếp TLS mà không giải mã ở ingress. Cần xác minh khả năng của controller và tác động đến host/path routing, WAF, logging và policy L7. Không giả định có thể vừa passthrough end-to-end vừa áp dụng đầy đủ HTTP path routing tại cùng lớp.

## 6. Authentication và authorization tại ingress

Ingress có thể tích hợp xác thực hoặc chuyển request đến external authentication service. Đây là lớp bảo vệ bổ sung; backend vẫn cần kiểm tra quyền cho tài nguyên và hành động cụ thể.

Phân biệt:

- **Network access:** client có thể kết nối đến listener.
- **Authentication:** hệ thống xác định client/user là ai.
- **Authorization:** xác định danh tính đó được phép làm gì.
- **Backend authorization:** service kiểm tra quyền trên resource, tenant và hành động ở thời điểm xử lý.

Các kiểm soát cần xem xét:

- Public route nào yêu cầu authentication?
- Route health check hoặc readiness có thực sự cần public không?
- External auth service có được gọi qua kênh bảo vệ và timeout phù hợp không?
- Header danh tính do ingress thêm có bị client giả mạo không?
- Backend chỉ tin identity header từ proxy đáng tin hay chấp nhận trực tiếp từ mọi nguồn?
- Session/cookie/token có được xử lý nhất quán qua redirect và subdomain không?
- Có endpoint admin/debug vô tình được đưa vào cùng ingress không?

Nếu ingress thêm header như `X-User`, `X-Forwarded-User` hoặc header chứa role, cần xóa giá trị do client gửi trước khi đặt giá trị đã xác minh. Backend chỉ nên tin header identity từ proxy hoặc network path được xác thực; nếu backend có thể được gọi trực tiếp, phải có cơ chế ngăn giả mạo.

## 7. Header forwarding và source IP

Reverse proxy thường thêm hoặc chuyển tiếp header như `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host` hoặc `Forwarded`. Backend dùng chúng để xác định IP client, scheme gốc hoặc host yêu cầu.

Rủi ro phát sinh nếu ứng dụng tin header do client có thể tự gửi. Kẻ tấn công có thể giả mạo IP, làm sai audit log, vượt rate limit hoặc tác động logic allowlist.

Nguyên tắc:

- Xác định proxy/load balancer nào được tin cậy.
- Cấu hình controller chuẩn hóa hoặc ghi đè header forwarding theo đúng topology.
- Backend chỉ tin header từ hop được xác thực hoặc dải proxy cụ thể.
- Không dùng IP header làm yếu tố xác thực duy nhất.
- Kiểm tra `externalTrafficPolicy`, proxy protocol và source NAT theo nền tảng.
- Ghi log cả source quan sát ở lớp mạng và giá trị client IP đã chuẩn hóa khi cần.

`externalTrafficPolicy: Local` trong một số môi trường có thể giữ source IP client tốt hơn, nhưng ảnh hưởng đến phân phối traffic và health check. Cần kiểm tra semantics của cloud load balancer/CNI thay vì bật theo mẫu mà không test.

## 8. Annotation và cấu hình riêng của controller

Nhiều controller mở rộng Ingress bằng annotation hoặc custom resource. Annotation có thể điều khiển rewrite, timeout, body size, authentication, rate limit, whitelist, snippet, upstream protocol hoặc hành vi proxy khác.

Annotation là một bề mặt cấu hình có thể tác động trực tiếp đến proxy. Cần:

- Duy trì allowlist annotation được phép cho application owner.
- Chặn hoặc giới hạn annotation có khả năng chèn cấu hình tùy ý.
- Review thay đổi rewrite, auth, TLS, upstream và timeout.
- Không cho tenant hoặc namespace không tin cậy cấu hình snippet tùy ý trong proxy context dùng chung.
- Ghi rõ controller và version mà annotation phụ thuộc.
- Kiểm tra annotation cũ đã bị deprecated hoặc đổi semantics.
- Đưa cấu hình hiệu lực của controller vào kiểm tra sau triển khai.

Một annotation cho phép chèn snippet cấu hình có thể mở rộng quyền từ một route sang toàn controller hoặc ảnh hưởng các host khác, tùy cách controller áp dụng. Chỉ bật tính năng này khi có nhu cầu, phạm vi và quy trình review chặt chẽ.

### 8.1. Timeout, body size và buffering

Timeout quá dài có thể giữ connection và worker, làm tăng nguy cơ resource exhaustion. Body size quá lớn có thể tiêu thụ disk hoặc memory ở controller. Buffering và upload behavior ảnh hưởng đến nơi dữ liệu được lưu tạm.

Đặt giới hạn theo loại API và nghiệp vụ: request body size, header size, connection/request timeout, upstream timeout, response buffering và retry. Không áp dụng một cấu hình quá rộng cho mọi route nếu endpoint upload hoặc streaming có yêu cầu khác.

### 8.2. Rewrite và path normalization

Rewrite có thể khiến controller chuyển `/public/api/v1/x` thành `/internal/x`. Nếu WAF, auth middleware và backend diễn giải path khác nhau, có thể tạo bypass hoặc route nhầm. Test path có dấu gạch chéo lặp, percent-encoding, segment tương đối và ký tự đặc biệt trong môi trường thử nghiệm.

## 9. WAF, rate limiting và chống lạm dụng

Ingress là vị trí thuận tiện để áp dụng một số biện pháp bảo vệ L7:

- WAF hoặc rule phát hiện request bất thường.
- Rate limit theo client, route, credential hoặc tenant.
- Giới hạn request body/header và số kết nối.
- Timeout và concurrency limit.
- Giới hạn phương thức HTTP và content type theo route.
- Chặn đường dẫn quản trị hoặc debug không được công khai.
- Bot protection hoặc challenge khi phù hợp.

WAF không thay thế sửa lỗi ứng dụng. Rule WAF có thể có false positive hoặc false negative; cần test theo route và dữ liệu thực tế. Rate limit dựa trên IP có thể bị sai nếu proxy header không đáng tin hoặc nhiều người dùng chia sẻ NAT. Kết hợp identity, API key, tenant và route khi có thể.

## 10. Backend Service và NetworkPolicy

Ingress controller thường chuyển request đến Service, sau đó Service chọn pod backend. Cần xác minh Service selector, EndpointSlice, port mapping và readiness để tránh gửi traffic đến pod không mong muốn hoặc endpoint cũ.

Các nguyên tắc:

- Service chỉ expose port cần thiết.
- Backend không cần public LoadBalancer/NodePort nếu chỉ nhận traffic từ ingress hoặc service nội bộ.
- Dùng NetworkPolicy để giới hạn pod nào được kết nối đến backend khi CNI hỗ trợ.
- Cho phép traffic từ controller/namespace được xác định thay vì toàn cluster.
- Kiểm tra hostNetwork, node-level traffic và các đường truy cập ngoài phạm vi NetworkPolicy.
- Backend vẫn xác thực và authorization độc lập.
- Readiness/liveness endpoint không nên tiết lộ dữ liệu hoặc thao tác nhạy cảm.

NetworkPolicy chủ yếu kiểm soát traffic ở lớp mạng theo pod/namespace/IP/port tùy CNI. Nó không hiểu host/path, JWT claim hoặc quyền nghiệp vụ. Cần kết hợp với ingress route, service identity và backend policy.

## 11. Public và internal ingress

Không phải mọi ứng dụng đều cần public ingress. Tách public và internal traffic giúp giảm số endpoint có thể tiếp cận từ Internet và giới hạn blast radius.

Đối với public ingress:

- Chỉ công khai hostname và route cần thiết.
- Dùng TLS hợp lệ, security header và WAF/rate limit phù hợp.
- Không expose admin, metrics, debug và health detail không cần thiết.
- Có quy trình quản lý DNS, certificate và owner.
- Kiểm tra IPv4/IPv6 và public load balancer exposure.

Đối với internal ingress:

- Dùng internal load balancer hoặc private address theo kiến trúc.
- Giới hạn nguồn bằng network policy/firewall và identity.
- Không giả định traffic nội bộ luôn đáng tin.
- Yêu cầu authentication và authorization cho endpoint nhạy cảm.
- Kiểm tra peering, VPN, transit route và corporate network access.

Tên class `internal` không làm endpoint trở thành private. Phải xác minh loại load balancer, IP, route và DNS.

## 12. Multi-tenant ingress và hostname ownership

Trong cluster dùng chung, nhiều team hoặc tenant có thể tạo route. Nếu không có policy, một nhóm có thể khai báo hostname trùng, chiếm wildcard hoặc trỏ route đến Service không thuộc phạm vi của họ.

Các kiểm soát:

- Gán hostname/domain cho owner và namespace rõ ràng.
- Dùng admission policy để kiểm tra host, class, annotation và backend namespace.
- Ngăn route conflict và hostname takeover.
- Tách controller hoặc Gateway theo trust boundary khi cần.
- Không cho application owner đọc Secret TLS của namespace khác.
- Hạn chế quyền tạo Service/Ingress và thay đổi label selector.
- Dùng quota và policy theo namespace/tenant.
- Audit thay đổi DNS, certificate, route và ownership.

Không dùng tên namespace hoặc label tự khai báo làm bằng chứng duy nhất về quyền sở hữu domain. Hostname phải được phân bổ bởi quy trình platform/domain owner.

## 13. Gateway API

Gateway API là bộ API Kubernetes cho networking, cung cấp các khái niệm như GatewayClass, Gateway, listener và các loại Route (ví dụ HTTPRoute). Nó tách rõ hơn vai trò platform operator quản lý gateway/listener với application owner quản lý route được phép gắn vào gateway.

Gateway API có thể hỗ trợ các mô hình routing và delegation phức tạp hơn Ingress API. Tuy nhiên, khả năng thực tế phụ thuộc Gateway controller và version. Cần kiểm tra:

- GatewayClass và controller implementation.
- Listener address, port, hostname và TLS mode.
- Route được phép attach vào listener nào qua allowedRoutes.
- Namespace selector và policy cross-namespace.
- ReferenceGrant hoặc cơ chế tương đương khi tham chiếu tài nguyên khác namespace.
- Status condition cho Accepted, Programmed và các trạng thái liên quan.
- Quyền ai được tạo Gateway, HTTPRoute, TLS Secret và policy.

Không coi Gateway API tự động an toàn hơn Ingress. Nó cung cấp mô hình phân quyền và biểu đạt rõ hơn, nhưng cần cấu hình attachment, hostname và RBAC đúng.

## 14. RBAC và bảo vệ control plane ingress

Người có quyền tạo hoặc sửa Ingress, Service, Secret, IngressClass, Gateway hoặc annotation có thể thay đổi bề mặt truy cập của ứng dụng. Quyền với controller Deployment, ConfigMap, CRD và service account còn có tác động lớn hơn.

Kiểm kê các quyền:

- Create/update/delete Ingress hoặc HTTPRoute.
- Tạo/sửa Service type LoadBalancer hoặc NodePort.
- Đọc, tạo hoặc sửa TLS Secret.
- Sửa IngressClass, GatewayClass, Gateway và controller configuration.
- Sửa controller Deployment, image, args, ConfigMap và service account.
- Tạo admission policy hoặc thay đổi policy validation.
- Thay DNS record, load balancer listener, certificate và firewall.

Áp dụng least privilege theo namespace và vai trò. Tách quyền platform admin khỏi application route owner. Không cấp quyền đọc mọi Secret cho nhóm chỉ cần tạo route. Bảo vệ service account của controller, giới hạn token, image và quyền Kubernetes API cần thiết.

## 15. IaC, admission policy và drift

Ingress, Gateway, Service, controller và load balancer nên được quản lý qua manifest/IaC có version và review. CI/CD có thể kiểm tra host conflict, class, TLS, backend, annotation và exposure trước khi apply.

Các kiểm soát hữu ích:

- Yêu cầu `ingressClassName` hoặc Gateway reference rõ ràng.
- Chặn host không thuộc domain/namespace được phân bổ.
- Chặn annotation không được allowlist hoặc snippet nguy hiểm.
- Yêu cầu TLS cho route public theo baseline.
- Chặn public Service type ngoài policy.
- Kiểm tra route conflict, wildcard và default backend.
- Giới hạn backend Service/port được tham chiếu.
- Review thay đổi controller image, version, ConfigMap và RBAC.
- So sánh manifest với trạng thái thực tế và phát hiện drift.

Admission policy giúp ngăn cấu hình không hợp lệ trước khi được lưu, nhưng không thay thế kiểm tra runtime. Controller có thể không xử lý object, load balancer có thể chưa cập nhật hoặc trạng thái thực tế có thể khác do lỗi đồng bộ. Theo dõi status condition và xác minh data plane sau triển khai.

## 16. Kiểm thử ingress có kiểm soát

Kiểm thử cần xác định cluster, namespace, ingress class/controller, hostname, route, môi trường, tài khoản và nguồn test. Không gửi traffic gây tải hoặc thử route trên domain không thuộc phạm vi.

Quy trình tham khảo:

1. **Xác nhận scope:** ghi cluster, namespace, domain, public/internal listener và backend thử nghiệm.
2. **Inventory resource:** thu thập Ingress/IngressClass, Gateway/Route nếu dùng, Service, EndpointSlice, Secret metadata và controller version.
3. **Kiểm tra exposure:** xác định load balancer, IP, DNS, listener, IPv4/IPv6 và Service type.
4. **Kiểm tra route:** xác minh host, pathType, overlap, wildcard, default backend và rewrite.
5. **Kiểm tra TLS:** xác minh certificate SAN, chain, expiry, TLS policy và upstream encryption.
6. **Kiểm tra identity:** xác minh auth, header forwarding, trusted proxy và backend authorization.
7. **Kiểm tra annotation:** đối chiếu allowlist, timeout, body size, auth, rate limit và snippet.
8. **Kiểm tra backend reachability:** xác minh Service selector, EndpointSlice và NetworkPolicy.
9. **Kiểm tra control plane:** review RBAC, service account, Secret access và admission policy.
10. **Kiểm tra hành vi:** dùng test account và request vô hại để xác minh allow/deny, Host/path conflict và default response.
11. **Kiểm tra logging:** xác nhận request ID, source identity, route/backend và lỗi được ghi nhận mà không lộ dữ liệu nhạy cảm.
12. **Retest:** xác minh route, load balancer và backend sau khi khắc phục.

Ưu tiên đọc cấu hình, policy scanner, test manifest và môi trường staging. Với connectivity test, dùng hostname và backend do tổ chức kiểm soát. Không thử bypass auth, fuzz parser hoặc tạo tải trên production nếu chưa có kế hoạch và phê duyệt riêng.

## 17. Monitoring và ứng phó sự cố

Các nguồn log/telemetry:

- Load balancer access log và listener metrics.
- Ingress controller access/error log.
- Kubernetes audit log cho Ingress, Service, Secret, Gateway và RBAC changes.
- Controller event/status và configuration reload result.
- DNS change log và certificate lifecycle telemetry.
- WAF/rate-limit events.
- Backend application log và trace.
- NetworkPolicy/CNI flow log và cloud flow log.

Các tín hiệu cần theo dõi:

- Hostname hoặc public listener mới.
- Route mới trỏ đến Service nhạy cảm hoặc namespace khác.
- Annotation hoặc controller config thay đổi ngoài quy trình.
- TLS Secret bị đọc/thay đổi hoặc certificate sắp hết hạn.
- Request tăng đột biến, nhiều 4xx/5xx hoặc rate-limit event bất thường.
- Host header lạ, route conflict hoặc default backend nhận nhiều traffic.
- Backend nhận traffic trực tiếp ngoài ingress path dự kiến.
- Controller restart/reload thất bại hoặc status không được Programmed/Accepted.
- Service type LoadBalancer/NodePort được tạo ngoài baseline.

Khi phát hiện route bị thay đổi trái phép:

1. Xác định object, namespace, principal, change time và controller.
2. Xác minh load balancer listener, DNS, route và backend thực tế.
3. Đánh giá dữ liệu và endpoint có thể đã bị công khai.
4. Thu hồi route hoặc listener theo quy trình ứng phó, tránh tác động dịch vụ ngoài dự kiến.
5. Kiểm tra Secret, service account, controller config và quyền RBAC liên quan.
6. Bảo toàn audit/access log và change history.
7. Kiểm tra đường truy cập thay thế như NodePort, public Service hoặc IPv6.
8. Khôi phục manifest/controller config đã xác minh và retest.
9. Cập nhật policy, owner và detection để ngăn tái diễn.

## 18. Ví dụ: public ingress cho ứng dụng SaaS

Một cluster chạy ba ứng dụng: website công khai, API khách hàng và dashboard quản trị nội bộ. Platform team triển khai hai ingress controller: public và internal. Public controller nhận HTTPS từ Internet; internal controller chỉ gắn với internal load balancer.

Website và API có Ingress class `public`, TLS Secret riêng theo namespace, host được phân bổ từ domain inventory và WAF/rate limit tại edge. Dashboard dùng class `internal`, hostname nội bộ và yêu cầu SSO/MFA. Backend Service không có public LoadBalancer hoặc NodePort; NetworkPolicy chỉ cho phép traffic từ controller tương ứng và các service cần thiết.

Trong review, nhóm phát hiện namespace của một team có thể tạo Ingress dùng wildcard host và annotation snippet không giới hạn. Điều này có thể gây xung đột route hoặc ảnh hưởng cấu hình proxy dùng chung. Nhóm áp dụng admission policy để kiểm tra domain ownership, giới hạn annotation, tách controller scope và giảm quyền RBAC. Họ xác minh default backend không tiết lộ thông tin và backend không nhận request trực tiếp từ Internet.

Sau triển khai, nhóm kiểm tra DNS, listener, TLS, host/path routing, access log và NetworkPolicy bằng tài khoản thử nghiệm. Họ đối chiếu Ingress status với cấu hình load balancer thực tế và xác nhận dashboard không thể truy cập từ public network.

## 19. Những hiểu lầm thường gặp

- **“Tạo Ingress resource là đủ để công khai ứng dụng.”** Cần controller và đường mạng thực tế; resource đơn lẻ không tự tạo listener.
- **“Ingress class tên internal nghĩa là private.”** Exposure phụ thuộc load balancer, IP, route và DNS.
- **“TLS tại ingress bảo vệ cả đường đến backend.”** TLS termination có thể khiến upstream là HTTP nếu không cấu hình thêm.
- **“Ingress authentication thay thế backend authorization.”** Backend vẫn phải kiểm tra quyền trên resource và tenant.
- **“Host header là danh tính đáng tin.”** Client có thể gửi Host tùy ý; cần quản lý domain ownership và trusted proxy.
- **“Mọi controller xử lý annotation giống nhau.”** Annotation và semantics phụ thuộc implementation/version.
- **“NetworkPolicy kiểm soát host/path.”** NetworkPolicy chủ yếu kiểm soát traffic mạng, không thay thế L7 route hoặc auth.
- **“WAF chặn mọi lỗi ứng dụng.”** WAF là lớp bổ sung, không thay thế sửa lỗi và kiểm tra quyền.
- **“Backend không public vì đã có Ingress.”** NodePort, LoadBalancer Service, public IP hoặc route khác có thể vẫn mở.
- **“Gateway API tự động giải quyết multi-tenancy.”** Attachment, hostname, namespace và RBAC vẫn cần policy rõ ràng.

## 20. Checklist ingress review

- [ ] Đã lập bản đồ DNS, load balancer, listener, controller, Service và backend pod chưa?
- [ ] Ingress resource có class/controller rõ ràng và được xử lý đúng không?
- [ ] Public và internal ingress có tách network và trust boundary không?
- [ ] Host/path, wildcard, PathType và route overlap có được kiểm tra không?
- [ ] Default backend có trả lỗi tối giản và không lộ thông tin không?
- [ ] TLS certificate, Secret access, termination point và upstream encryption có rõ ràng không?
- [ ] Authentication, trusted header và backend authorization có được kiểm tra độc lập không?
- [ ] Source IP và forwarding header chỉ tin proxy được xác định chưa?
- [ ] Annotation có allowlist; snippet và rewrite có được review không?
- [ ] Request size, timeout, buffering, rate limit và WAF có phù hợp không?
- [ ] Backend Service không có public exposure ngoài nhu cầu không?
- [ ] NetworkPolicy giới hạn traffic đến backend theo khả năng CNI chưa?
- [ ] Hostname ownership và namespace/tenant isolation có được thực thi không?
- [ ] RBAC và service account controller có least privilege không?
- [ ] Gateway API attachment/allowedRoutes/ReferenceGrant có được kiểm tra nếu sử dụng không?
- [ ] IaC, admission policy và drift detection có được áp dụng không?
- [ ] Load balancer, controller, Kubernetes audit và backend log có đủ để điều tra không?
- [ ] Kiểm thử dùng hostname, account và backend thuộc scope được phê duyệt chưa?
- [ ] Sau thay đổi đã xác minh data plane, DNS, TLS và mọi đường truy cập thay thế chưa?

## Kết luận

Ingress là điểm vào quan trọng của ứng dụng container/Kubernetes, nơi DNS, load balancer, controller, host/path route, TLS và backend kết hợp thành một đường truy cập. Khi kiểm kê toàn bộ đường đi, giới hạn hostname và annotation, bảo vệ TLS Secret và controller, tách public/internal ingress, kiểm soát header và identity, giới hạn backend bằng NetworkPolicy, quản lý RBAC/IaC và xác minh data plane sau triển khai, đội ngũ có thể giảm phơi lộ dịch vụ và kiểm soát tốt hơn cách request đi vào cluster.

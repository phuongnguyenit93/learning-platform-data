# Phiên bản mới hoạt động khi gọi trực tiếp nhưng người dùng vẫn gặp lỗi

Một phiên bản ứng dụng mới có thể trả lời thành công khi kỹ sư gọi trực tiếp Pod hoặc instance, nhưng người dùng vẫn nhận lỗi qua domain production. Hai kết quả này không mâu thuẫn: chúng đi qua những đường xử lý khác nhau.

Lệnh gọi trực tiếp thường bỏ qua một phần hoặc toàn bộ các thành phần nằm trước workload như DNS, CDN, WAF, load balancer, ingress, API gateway, service mesh, xác thực ở edge, routing theo host/path, session affinity và cache. Người dùng thực tế phải đi qua chuỗi thành phần đó, với header, cookie, token, DNS resolver và network path riêng. Vì vậy, một phép thử trực tiếp thành công chỉ chứng minh một phần của hệ thống hoạt động.

Khi gặp tình huống này, nhóm cần lần theo đúng request path mà người dùng sử dụng, xác định điểm đầu tiên có hành vi khác với phép thử trực tiếp, rồi kiểm tra cấu hình, phiên bản, routing và policy tại điểm đó. Không nên kết luận ứng dụng đã khỏe chỉ từ một lệnh gọi tới Pod, cũng không nên rollback ngay khi chưa biết lỗi nằm ở edge, gateway, service discovery hay workload.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài học này giúp nhóm xử lý sự cố sau phát hành khi direct test đạt nhưng trải nghiệm người dùng thất bại. Trọng tâm là so sánh hai đường đi bằng cùng một request context, dùng telemetry để xác định lớp gây lỗi và xác minh lại bằng giao dịch từ bên ngoài sau khi sửa.

## 1. Vì sao direct call thành công chưa chứng minh người dùng truy cập được?

Một request gọi trực tiếp Pod có thể trông như sau:

~~~text
Engineer / debug container
        |
        v
Pod IP :8080
        |
        v
Application process
~~~

Trong khi request production có thể đi qua:

~~~text
Browser / Mobile client
        |
        v
DNS resolver
        |
        v
CDN / WAF / DDoS protection
        |
        v
External Load Balancer
        |
        v
Ingress / API Gateway
        |
        v
Service Mesh / Internal Load Balancer
        |
        v
Kubernetes Service / EndpointSlice
        |
        v
Application Pod
        |
        v
Downstream dependencies
~~~

Phép thử trực tiếp có thể bỏ qua TLS termination, host-based routing, path rewrite, authentication, rate limiting, cookie, header forwarding hoặc một backend pool cụ thể. Nó cũng có thể chạy từ trong cluster nên không chịu cùng firewall, DNS hoặc network policy như người dùng bên ngoài.

Một direct call thành công chỉ chứng minh rằng:

- Process có thể nhận request ở địa chỉ và port được gọi.
- Route được thử có thể xử lý request đó.
- Những dependency được sử dụng trong lần thử đó phản hồi đủ tốt.
- Môi trường từ nơi thử tới Pod có đường kết nối.

Nó chưa chứng minh rằng domain production phân giải đúng, chứng chỉ hợp lệ, gateway chọn đúng backend, token/cookie được chấp nhận, mọi replica đều khỏe hoặc response có thể quay về client.

## 2. Vẽ request path thực tế trước khi thay đổi cấu hình

Bước đầu tiên là mô tả đường đi của một request lỗi. Không nên bắt đầu bằng việc sửa Service, Ingress hoặc DNS theo phỏng đoán.

Ghi lại:

- Client type: browser, mobile app, partner API hay batch caller.
- Domain, scheme, port và path được gọi.
- DNS resolver và kết quả phân giải.
- CDN/WAF hoặc proxy có tham gia không.
- Load balancer, listener và target group.
- Ingress class, gateway route và host/path rule.
- Service name, port, targetPort và EndpointSlice.
- Service mesh sidecar, virtual service hoặc destination rule.
- Pod, container, application port và version.
- Dependency được gọi trong request.
- Những bước xử lý response trên đường quay về.

Đường đi thực tế có thể khác nhau theo region, client network, tenant, cookie hoặc header. Một người dùng có thể tới edge location A, trong khi người trực thử từ VPN đi qua edge location B.

Nếu kiến trúc có nhiều nhánh, hãy vẽ riêng cho từng nhóm client hoặc region bị ảnh hưởng. Mục tiêu là biết phép thử trực tiếp đã bỏ qua những thành phần nào.

## 3. Xác định chính xác triệu chứng người dùng gặp

Cụm từ “người dùng vẫn lỗi” cần được chuyển thành biểu hiện có thể kiểm tra.

Thu thập:

- URL và thao tác cụ thể.
- Thời điểm xảy ra, timezone và region.
- HTTP status hoặc mã lỗi hiển thị.
- Response body đã loại bỏ dữ liệu nhạy cảm.
- Request ID, trace ID hoặc correlation ID.
- Browser/app version và loại thiết bị nếu liên quan.
- Tenant, account segment hoặc cohort.
- Lỗi xảy ra với mọi người dùng hay chỉ một nhóm.
- Lỗi liên tục hay ngắt quãng.
- Có khác biệt giữa request GET, POST hoặc các route khác không.
- Người dùng có thể tải trang nhưng không gửi được form, hay không kết nối được ngay từ đầu.

Cần phân biệt các triệu chứng:

- DNS lookup thất bại.
- TCP connection timeout hoặc reset.
- TLS handshake/certificate error.
- HTTP 301/302 redirect sai.
- HTTP 401/403 do xác thực hoặc phân quyền.
- HTTP 404 do route/path hoặc backend.
- HTTP 429 do rate limit.
- HTTP 502/503/504 do gateway hoặc upstream.
- HTTP 200 nhưng nội dung hoặc nghiệp vụ sai.
- Trang tải được nhưng asset/API call thất bại.
- Chỉ một số request bị lỗi do routing tới một replica.

Mỗi loại lỗi gợi ý một lớp điều tra khác nhau. Status code là bằng chứng ban đầu, không phải kết luận chắc chắn về nguyên nhân.

## 4. So sánh cùng một request qua hai đường đi

So sánh có giá trị nhất khi direct test và user-path test dùng cùng route, method, payload hợp lệ, identity, header và thời điểm gần nhau.

Nếu direct test gọi GET /health nhưng người dùng gọi POST /checkout, hai phép thử không tương đương. Nếu direct test không có Authorization header trong khi production dùng OAuth token, kết quả cũng không thể so sánh trực tiếp.

Một bộ thông tin cần giữ:

| Thuộc tính | Direct test | User-path test |
|---|---|---|
| Host | Pod IP hoặc service DNS | Domain production |
| Scheme | HTTP nội bộ hoặc HTTPS | HTTPS qua edge |
| Path/method | Route đã thử | Route người dùng thực sự gọi |
| Identity | Debug identity hoặc không có | User/service identity thực tế |
| Headers | Có thể tối giản | Forwarded/auth/cookie headers |
| Network origin | Trong cluster/VPN | Internet, mobile hoặc partner network |
| Backend | Có thể chọn một Pod | Do gateway/load balancer chọn |
| Version | Pod được chỉ định | Replica thực tế nhận traffic |
| Cache | Thường bỏ qua | CDN, gateway hoặc application cache |
| Routing | Bỏ qua một số rule | Host/path/weight/session rule đầy đủ |

Không sao chép token, cookie hoặc dữ liệu cá nhân vào ticket hoặc log công khai. Nếu cần tái hiện bằng identity thật, dùng tài khoản kiểm thử và secret handling theo quy trình.

## 5. Điều tra từ ngoài vào trong

Một cách điều tra có hệ thống là kiểm tra theo thứ tự người dùng đi qua:

1. DNS và endpoint công khai.
2. CDN, WAF và lớp bảo vệ edge.
3. Load balancer và listener.
4. Ingress hoặc API gateway.
5. TLS, authentication, authorization và request transformation.
6. Service mesh hoặc proxy nội bộ.
7. Service, EndpointSlice và backend selection.
8. Pod readiness, application route và replica consistency.
9. Dependency và dữ liệu nghiệp vụ.
10. Đường trả response về client.

Ở mỗi lớp, xác định request đã tới chưa, rule nào được áp dụng, upstream nào được chọn và response được tạo ở đâu. Nếu lớp trước không có log, dùng access log, trace hoặc metric để khoanh vùng trước khi đi sâu hơn.

~~~mermaid
flowchart TD
    A["Người dùng báo lỗi"] --> B["Tái hiện qua domain production"]
    B --> C["Kiểm tra DNS / CDN / WAF"]
    C --> D["Kiểm tra Load Balancer"]
    D --> E["Kiểm tra Ingress / Gateway / TLS / Auth"]
    E --> F["Kiểm tra Mesh / Service / Endpoints"]
    F --> G["Kiểm tra Pod / Version / Readiness"]
    G --> H["Kiểm tra Dependency và nghiệp vụ"]
    H --> I["Đối chiếu trace, request ID và response"]
    I --> J["Xác định lớp đầu tiên có sai khác"]
    J --> K["Sửa có phạm vi và xác minh từ ngoài vào trong"]
~~~

Đừng bỏ qua các lớp chỉ vì chúng “không thay đổi trong release”. Một cấu hình cũ có thể trở nên không tương thích với route hoặc header mà phiên bản mới yêu cầu.

## 6. DNS và endpoint công khai

Direct call tới Pod không đi qua DNS public. Nếu người dùng không tới được hệ thống, kiểm tra domain trước.

Các câu hỏi cần trả lời:

- Domain phân giải tới IP hoặc CNAME nào?
- Có khác nhau giữa resolver của người dùng, public resolver và resolver nội bộ không?
- Record A/AAAA có trỏ tới endpoint đúng không?
- CNAME chain có hợp lệ và không tạo vòng lặp không?
- TTL và cache resolver có giữ giá trị cũ không?
- Region hoặc edge location nào bị ảnh hưởng?
- Có thay đổi DNS gần thời điểm deploy không?
- Health-based DNS routing có loại endpoint ngoài ý muốn không?

Có thể dùng các lệnh sau từ môi trường phù hợp:

~~~bash
dig +short app.example.com
dig app.example.com
nslookup app.example.com
~~~

Kết quả từ máy người trực không đại diện cho mọi resolver. Khi lỗi chỉ xảy ra ở một ISP, quốc gia hoặc region, cần kiểm tra từ vị trí hoặc probe tương ứng.

Nếu DNS vừa thay đổi, một số client có thể vẫn dùng record cũ trong thời gian cache. Không nên đổi record liên tục vì có thể làm tình trạng khó dự đoán hơn. Ghi lại giá trị trước/sau và thời gian propagation dự kiến.

## 7. CDN và WAF có thể xử lý request khác với Pod

CDN có thể cache response, phục vụ asset từ edge hoặc chuyển request tới origin. WAF có thể chặn request theo rule, header, body, IP reputation hoặc rate.

Các lỗi có thể gặp:

- CDN vẫn cache HTML hoặc JavaScript của release cũ.
- Asset mới được tải cùng HTML cũ hoặc ngược lại.
- Origin hostname hoặc origin port bị cấu hình sai.
- Cache key bỏ qua một header hoặc query parameter cần thiết.
- WAF chặn payload mới vì rule kiểm tra body.
- Request body lớn vượt giới hạn edge.
- WAF chỉ chặn một số IP, user agent hoặc region.
- CDN gửi header Host khác với origin mong đợi.
- Cache không được purge sau khi release.
- Edge rule rollout không đồng bộ giữa các location.

Kiểm tra response header như Age, Via, X-Cache hoặc header chẩn đoán riêng của nhà cung cấp nếu có. Không dựa vào một header duy nhất vì tên và ý nghĩa khác nhau theo nền tảng.

Khi cần kiểm tra origin trực tiếp, dùng cơ chế được phép để chỉ định origin nhưng vẫn giữ Host/SNI phù hợp. Không thay đổi DNS production chỉ để thử.

## 8. Load balancer và target health

Load balancer có thể tiếp nhận request nhưng chọn target không khỏe hoặc target pool chứa cả phiên bản cũ và mới.

Kiểm tra:

- Listener và port có đúng không.
- Rule theo host/path có chọn target group đúng không.
- Target health có phản ánh readiness thực tế không.
- Health check path và expected status có đúng không.
- Timeout và connection draining có phù hợp không.
- Có target cũ còn trong pool không.
- Có target mới chưa đăng ký hoặc chưa healthy không.
- Security group/firewall có cho phép health checker tới target không.
- Cross-zone routing hoặc zone capacity có gây lệch không.
- TLS termination và backend protocol có khớp không.

Một target có thể trả 200 cho /health nhưng lỗi ở route nghiệp vụ. Health check nên đo điều kiện phục vụ tối thiểu, còn smoke test cần kiểm tra các hành vi quan trọng hơn.

Nếu load balancer đánh dấu target healthy quá sớm, request thật có thể tới Pod trước khi cache, connection pool hoặc dependency initialization hoàn tất. Cần xem startup/readiness contract.

## 9. Ingress và API gateway: host, path, method và rewrite

Ingress hoặc API gateway thường là nơi direct call khác user path rõ nhất. Gateway có thể chọn route theo host, path, method, header hoặc query.

Kiểm tra:

- Host rule có khớp domain người dùng gọi không.
- Path prefix có đúng không.
- Path rewrite có làm mất hoặc thêm segment không.
- Trailing slash có ảnh hưởng route không.
- Method có được cho phép không.
- Header forwarding có đầy đủ không.
- Request body size limit có phù hợp không.
- Timeout và retry policy có đúng không.
- Upstream service/port có trỏ đúng không.
- Route precedence có khiến rule tổng quát bắt request trước không.
- Có nhiều ingress controller hoặc gateway class cùng tồn tại không.

Ví dụ, gateway route /api/orders/* tới orders-api nhưng rewrite thành /orders/*, trong khi ứng dụng mới chỉ đăng ký /api/orders/*. Direct call tới Pod với path /api/orders vẫn thành công; qua gateway request bị 404 vì path đã thay đổi.

Cần xem cả route config đã render và route config thực tế được controller nạp. Manifest hợp lệ không chứng minh gateway đã hội tụ tới cấu hình đó.

## 10. TLS, SNI và chứng chỉ

Direct call nội bộ có thể dùng HTTP hoặc TLS với hostname khác domain public. Người dùng qua HTTPS phải hoàn tất TLS handshake ở CDN, load balancer, gateway hoặc Pod.

Kiểm tra:

- Certificate có đúng domain/SAN không.
- Certificate còn hạn và chain đầy đủ không.
- SNI có khớp hostname client gửi không.
- Gateway có chọn đúng certificate theo host không.
- TLS version và cipher có tương thích client không.
- TLS termination ở đâu và backend protocol là gì.
- Nếu re-encrypt, certificate upstream có được xác minh không.
- mTLS có yêu cầu client certificate không.
- Trust bundle đã được cập nhật trên mọi replica/gateway chưa.

Có thể dùng:

~~~bash
openssl s_client -connect app.example.com:443 -servername app.example.com -showcerts
~~~

Lệnh này giúp quan sát certificate chain và TLS negotiation. Nó không thay thế kiểm tra từ browser hoặc client thực tế nếu có proxy, certificate pinning hoặc trust store riêng.

Nếu chỉ một nhóm client lỗi, xem xét OS/browser trust store, certificate pinning, proxy doanh nghiệp hoặc TLS inspection.

## 11. Authentication, authorization và header forwarding

Direct test có thể chạy từ debug container với quyền nội bộ cao, trong khi người dùng cần đi qua OAuth, session hoặc API key.

Kiểm tra:

- Token có đúng issuer, audience, scope và thời hạn không.
- Gateway có chuyển Authorization header tới backend không.
- Header có bị xóa hoặc ghi đè bởi proxy không.
- Cookie có đúng Domain, Path, Secure và SameSite không.
- Redirect URI có khớp domain production không.
- Clock skew có làm token bị xem là chưa hợp lệ hoặc hết hạn không.
- Authorization policy có khác giữa route public và route nội bộ không.
- Principal được gateway chuyển tiếp có được tin cậy và xác minh không.
- Phiên bản mới có yêu cầu scope hoặc claim mới không.
- CORS preflight có bị chặn không.

401 thường gợi ý xác thực thất bại; 403 thường gợi ý caller đã được nhận diện nhưng không có quyền. Tuy nhiên, gateway hoặc WAF cũng có thể tạo các status này. Cần xác định thành phần phát response qua access log và trace.

Không tin cậy một header danh tính do client tự gửi. Nếu gateway truyền identity header, phải bảo đảm gateway xóa header cùng tên từ client trước khi thêm giá trị đã xác minh.

## 12. Cookie, session affinity và state giữa các replica

Một số lỗi chỉ xảy ra sau login hoặc khi người dùng chuyển qua nhiều request. Direct test có thể không mang cookie hoặc chỉ gọi một Pod.

Kiểm tra:

- Session cookie có được phát với domain/path phù hợp không.
- Cookie có Secure/SameSite đúng với luồng redirect không.
- Gateway có giữ cookie qua redirect không.
- Sticky session có ghim người dùng vào replica lỗi không.
- Session store có dùng chung giữa các replica không.
- Phiên bản mới có thay đổi session serialization format không.
- Một phiên bản có thể đọc session do phiên bản kia ghi không.
- Session key hoặc encryption key có đồng nhất không.
- WebSocket hoặc long-lived connection có đi qua backend cũ không.

Nếu session chỉ lưu trong memory của Pod, load balancing có thể khiến request kế tiếp tới Pod khác và không tìm thấy session. Direct call lặp vào cùng Pod không phát hiện được vấn đề này.

Trong rolling deployment, phiên bản cũ và mới cần tương thích với session format hoặc dùng session versioning có kế hoạch. Không nên thay đổi format đột ngột nếu người dùng đang có session hoạt động.

## 13. Cache có thể khiến người dùng thấy phiên bản cũ hoặc dữ liệu sai

Cache tồn tại ở nhiều lớp:

- Browser cache.
- CDN/edge cache.
- API gateway cache.
- Reverse proxy cache.
- Application cache.
- Redis hoặc distributed cache.
- DNS cache.
- Service discovery cache.

Một direct call tới Pod thường bỏ qua nhiều cache. Người dùng có thể nhận HTML cũ trỏ tới asset mới, JavaScript mới gọi API cũ, hoặc response cache không chứa field mà code mới mong đợi.

Kiểm tra:

- Cache key có bao gồm host, path, query và header cần thiết không.
- Cache-Control, ETag, Last-Modified và Vary có đúng không.
- Có purge hoặc versioned asset strategy không.
- TTL có phù hợp với thay đổi không.
- Cache có trộn dữ liệu giữa tenant hoặc user không.
- Cache schema có tương thích giữa phiên bản cũ và mới không.
- Cache invalidation có hoàn tất trên mọi edge location không.

Ưu tiên asset có tên chứa content hash và cache lâu dài cho nội dung bất biến. Với HTML hoặc API response cần cập nhật nhanh, dùng policy cache phù hợp. Không xóa toàn bộ cache production theo phản xạ vì có thể gây thundering herd và tăng tải backend.

## 14. Service, EndpointSlice và backend selection

Nếu request đã tới cluster nhưng không tới đúng Pod, kiểm tra Service và endpoint.

Với Kubernetes, xem:

~~~bash
kubectl get svc -n commerce orders-api -o yaml
kubectl get endpointslice -n commerce -l kubernetes.io/service-name=orders-api
kubectl get pods -n commerce -l app=orders-api -o wide
~~~

Cần xác minh:

- Service selector có khớp label của Pod mới không.
- targetPort có trỏ đúng container port không.
- EndpointSlice có chứa Pod mong đợi không.
- Pod có Ready condition không.
- Terminating Pod còn nhận traffic không.
- Readiness gate hoặc service mesh có ảnh hưởng endpoint không.
- Có nhiều Service cùng tên ở namespace khác không.
- DNS service name có phân giải tới đúng service không.

Một lỗi label có thể khiến Service vẫn có endpoint cũ hoặc không có endpoint nào. Direct call Pod mới vẫn thành công vì phép thử bỏ qua Service selector.

## 15. Readiness và health check phải phản ánh khả năng phục vụ

Liveness, readiness và startup probe có mục đích khác nhau:

- Startup probe cho phép ứng dụng có thời gian khởi động.
- Readiness xác định Pod có nên nhận traffic hay chưa.
- Liveness xác định process cần được restart hay không.

Nếu readiness chỉ kiểm tra process đang chạy, Pod có thể được đưa vào endpoint dù chưa tải cấu hình, chưa kết nối dependency bắt buộc hoặc chưa sẵn sàng phục vụ request thật.

Ngược lại, readiness phụ thuộc vào một dependency tùy chọn có thể làm toàn bộ Pod bị loại khỏi Service dù phần lớn request vẫn xử lý được.

Cần xác định dependency nào là bắt buộc cho từng luồng. Probe nên nhanh, có timeout, tránh tạo side effect và không tạo tải lớn. Health check của load balancer, gateway và Kubernetes có thể dùng path hoặc semantics khác nhau; cần bảo đảm chúng không mâu thuẫn.

## 16. Một số replica mới có thể lỗi dù direct test thành công

Direct test thường gọi một Pod cụ thể. Production load balancer có thể phân phối request tới nhiều replica với cấu hình hoặc trạng thái khác nhau.

Các nguyên nhân thường gặp:

- Rollout chưa hoàn tất, một số Pod còn version cũ.
- Pod mới được tạo với config hoặc secret khác.
- Một node không tải được image đúng digest.
- Một replica thiếu environment variable.
- ConfigMap/Secret volume chưa được cập nhật như mong đợi.
- Một Pod bị lỗi DNS hoặc network path.
- Một node có clock skew.
- Một replica dùng certificate hết hạn.
- Có hai ReplicaSet cùng nhận traffic ngoài kế hoạch.

Kiểm tra tất cả replica theo version, image digest, config revision và readiness. Không chỉ xem một Pod đại diện.

Có thể lọc log theo Pod name và version để tìm lỗi chỉ xuất hiện ở một replica. Nếu gateway có upstream selection log, đối chiếu request lỗi với backend được chọn.

## 17. Version skew và mixed-version routing

Trong rolling deployment, phiên bản cũ và mới cùng tồn tại. Nếu gateway hoặc service routing không được cập nhật đồng bộ, một request có thể đi qua thành phần không tương thích.

Ví dụ:

- Gateway mới phát header mà backend cũ không hiểu.
- Backend mới yêu cầu header mà gateway cũ không chuyển.
- API response mới không tương thích với frontend đang được CDN cache.
- Producer mới phát event mà consumer cũ không xử lý.
- Service mesh subset trỏ nhầm label hoặc destination.
- Sticky session ghim một user vào backend cũ sau khi frontend mới đã được tải.

Cần lập ma trận tương thích cho client, edge config, gateway, frontend, backend và dependency. Nếu frontend/backend được phát hành độc lập, API contract phải hỗ trợ các tổ hợp phiên bản có thể cùng tồn tại.

Không nên giả định tất cả request của người dùng được xử lý bởi một phiên bản đồng nhất.

## 18. Service mesh, sidecar và proxy

Service mesh có thể thêm một lớp định tuyến và bảo mật giữa Service và Pod. Direct call vào application container có thể bỏ qua sidecar, trong khi traffic production đi qua proxy.

Kiểm tra:

- Sidecar đã được inject vào Pod mới chưa.
- Proxy có sẵn sàng trước khi application nhận traffic không.
- DestinationRule hoặc subset có chọn đúng version label không.
- VirtualService có route weight hoặc header match đúng không.
- mTLS mode có tương thích giữa source và destination không.
- AuthorizationPolicy có cho phép principal mới không.
- Retry/timeout/circuit breaker có làm thay đổi hành vi không.
- Proxy có cluster/endpoint cập nhật đúng không.
- Sidecar và control plane có phiên bản tương thích không.

Một lệnh gọi localhost tới port ứng dụng không kiểm tra proxy path. Hãy thử qua Service hoặc sidecar path theo đúng kiến trúc và xem proxy access log/metrics.

## 19. Network policy và firewall theo nguồn thực tế

Một Pod có thể gọi dependency trực tiếp từ trong namespace nhưng request từ gateway hoặc ingress controller bị chặn.

Cần xác định source identity thực tế của kết nối. Sau NAT, proxy hoặc service mesh, địa chỉ nguồn có thể khác IP client hoặc Pod ban đầu.

Kiểm tra:

- NetworkPolicy ingress/egress áp dụng cho Pod nào.
- Firewall/security group giữa subnet hoặc node.
- Gateway egress tới Service.
- DNS resolver access.
- Service mesh mTLS và authorization.
- Egress gateway hoặc proxy bắt buộc.
- Network ACL và route table.
- IP allowlist ở dependency ngoài cluster.

Không mở toàn bộ network chỉ để thử. Hãy xác định source, destination, protocol và port rồi tạo rule tối thiểu. Nếu policy vừa thay đổi cùng release, đối chiếu policy revision với thời điểm lỗi.

## 20. Request transformation, forwarded headers và client behavior

Proxy có thể thêm, xóa hoặc sửa header. Ứng dụng có thể dựa vào các giá trị đó để tạo redirect URL, xác định scheme hoặc xác thực request.

Các header thường liên quan:

- Host.
- X-Forwarded-For.
- X-Forwarded-Host.
- X-Forwarded-Proto.
- Forwarded.
- Authorization.
- Cookie.
- Content-Type.
- Content-Length.
- Traceparent hoặc correlation ID.

Nếu X-Forwarded-Proto không được đặt đúng, ứng dụng có thể tạo redirect từ HTTPS về HTTP. Nếu Host bị thay đổi, URL callback hoặc cookie domain có thể sai. Nếu X-Forwarded-For được tin cậy từ nguồn không đáng tin, audit IP có thể sai.

Cần cấu hình danh sách trusted proxy rõ ràng. Không tin mọi forwarded header từ Internet. Gateway phải chuẩn hóa và ghi đè header nhạy cảm từ client trước khi chuyển tiếp.

Ngoài ra, browser có thể áp dụng CORS, CSP, mixed content và cookie policy. Lệnh curl không thực thi đầy đủ các chính sách browser, nên API call thành công bằng curl chưa chắc trang web hoạt động.

## 21. Rate limiting, timeout và retry ở nhiều lớp

Một request có thể bị giới hạn hoặc hết thời gian ở CDN, gateway, mesh, load balancer hoặc application. Mỗi lớp có thể có timeout và retry riêng.

Kiểm tra:

- Rate limit key được tính theo IP, token, user hay tenant.
- Retry có tạo request trùng hoặc khuếch đại tải không.
- Gateway timeout có ngắn hơn thời gian xử lý hợp lệ không.
- Upstream connect timeout và response timeout.
- Client timeout có thấp hơn gateway timeout không.
- Retry budget và backoff.
- Circuit breaker có mở chỉ ở một số upstream không.
- Request body/response size limit.
- Concurrent connection limit.

Một phiên bản mới có thể xử lý chậm hơn một chút, khiến gateway timeout trước khi ứng dụng hoàn tất. Direct call từ trong cluster có timeout dài hơn nên vẫn thành công.

Không nên chỉ tăng timeout trên mọi lớp. Hãy xác định lớp nào kết thúc request, thời gian thực tế của dependency và liệu retry có tạo side effect lặp hay không.

## 22. Dependency và business flow chỉ xuất hiện trên user path

Một health endpoint thường không chạy toàn bộ luồng nghiệp vụ. Người dùng có thể gọi API cần database, cache, payment provider, object storage hoặc event broker trong khi direct health test chỉ trả 200.

Cần kiểm tra:

- Dependency nào được gọi theo route.
- Dependency có endpoint khác theo environment không.
- Credential/identity của request thực tế.
- Connection pool và quota.
- Retry, timeout và circuit breaker.
- Schema/data compatibility.
- Queue publish và consumer lag.
- Side effect có được commit hay chưa.
- Có lỗi chỉ xuất hiện với tenant hoặc dữ liệu cụ thể không.

Smoke test nên kiểm tra một luồng nghiệp vụ đại diện bằng tài khoản và dữ liệu thử nghiệm có kiểm soát. Không dùng thao tác tạo đơn, thanh toán hoặc gửi thông báo thật nếu chưa có sandbox hoặc cơ chế cleanup.

## 23. Dùng correlation ID và distributed tracing

Để tìm điểm đầu tiên xảy ra lỗi, cần theo dõi cùng một request qua các lớp.

Một trace tốt có thể có span:

- Client/gateway ingress.
- WAF/CDN hoặc load balancer.
- API gateway route.
- Service mesh proxy.
- Service handler.
- Database/cache/dependency call.
- Response serialization và gateway egress.

Dùng trace ID hoặc correlation ID để nối log giữa các thành phần. Nếu gateway tạo request ID mới, cần giữ quan hệ với ID từ client hoặc truyền trace context chuẩn.

Các trường nên quan sát:

- Request ID, trace ID.
- Host, route, method.
- Release version và artifact digest.
- Backend/Pod/instance được chọn.
- Status code ở từng hop.
- Upstream latency và total latency.
- Retry count.
- Auth principal ID đã được chuẩn hóa, không phải token.
- Region/edge location.
- Policy decision nếu có.

Nếu trace dừng ở gateway, có thể request chưa tới backend hoặc instrumentation bị thiếu. Nếu backend span thành công nhưng gateway trả 502, hãy điều tra response path, timeout, reset và proxy protocol.

## 24. So sánh access log ở edge và application

Edge log cho biết request người dùng gửi tới đâu và gateway xử lý thế nào. Application log cho biết backend nhận gì và phản hồi ra sao.

Đối chiếu theo request ID:

| Edge/Gateway | Application | Hướng điều tra |
|---|---|---|
| Không có log request | Không có log | DNS, CDN, WAF, network hoặc client |
| Có request, không có upstream | Không có log | Gateway route, auth, rate limit, WAF |
| Có upstream 503 | Không có log | Service endpoint, connection hoặc network |
| Có upstream request, app 404 | Có log 404 | Path rewrite, host hoặc route ứng dụng |
| App 200, gateway 502 | Có log thành công | Response reset, timeout, protocol hoặc connection |
| Edge 200, browser vẫn lỗi | App có thể 200 | CORS, CSP, asset, JavaScript, cache hoặc response content |
| Chỉ một backend lỗi | Log lỗi theo Pod | Replica/config/version skew |

Một số gateway không log request bị chặn ở WAF hoặc DNS. Khi thiếu log, hãy dùng metric, firewall log hoặc probe bên ngoài để xác định lớp gần nhất đã nhận request.

## 25. Phân biệt lỗi do routing với lỗi do phiên bản

Để xác định có phải phiên bản mới gây lỗi, so sánh request tới từng backend bằng cùng host/path/header và cùng dependency context.

Có thể:

- Gọi domain production và ghi lại backend được chọn.
- Dùng gateway route hoặc header thử nghiệm để chọn cohort nếu hệ thống hỗ trợ an toàn.
- Gọi Service DNS để kiểm tra service path.
- Gọi Pod cụ thể qua debug mechanism được phê duyệt.
- So sánh response header/version từ nhiều replica.
- Kiểm tra rollout status và endpoint membership.

Không nên thêm query parameter hoặc header bí mật để bypass policy trong production nếu chưa được thiết kế. Dùng cơ chế canary routing chính thức hoặc môi trường staging tương đương.

Nếu chỉ một version/replica lỗi, tập trung vào rollout, config và application behavior. Nếu mọi version đều lỗi qua domain nhưng direct service call thành công, tập trung vào edge/gateway/routing/auth/cache.

## 26. Ví dụ: direct Pod trả 200 nhưng domain production trả 404

Giả sử phiên bản 3.4 của catalog-api chạy khỏe. Kỹ sư gọi trực tiếp Pod:

~~~bash
curl -i http://10.20.4.17:8080/api/catalog/items
~~~

Kết quả là HTTP 200. Người dùng gọi domain production lại nhận HTTP 404.

Điều tra cho thấy:

1. DNS trỏ đúng load balancer.
2. Load balancer đánh dấu gateway healthy.
3. Gateway nhận host app.example.com và path /api/catalog/items.
4. Route cấu hình rewrite path thành /catalog/items.
5. Phiên bản 3.4 đã bỏ route cũ và chỉ đăng ký /api/catalog/items.
6. Direct call không đi qua gateway nên không có rewrite.

Sửa đúng là điều chỉnh path rewrite hoặc route contract theo thiết kế đã review. Sau đó kiểm tra route đã được gateway nạp, chạy smoke test qua domain và xác nhận các client đang dùng path cũ/mới được xử lý tương thích.

Không cần thay đổi Service selector hoặc tăng replica vì các lớp đó không gây ra lỗi 404 này.

## 27. Ví dụ: direct Pod trả 200 nhưng người dùng nhận 403

Giả sử API nội bộ trả 200 khi gọi từ debug Pod, nhưng request production qua gateway nhận 403.

Các khả năng:

- Debug Pod dùng service account có quyền cao hơn user.
- Gateway không chuyển Authorization header.
- Token có audience không khớp API đích.
- Policy mới yêu cầu scope mà client chưa có.
- Gateway authorization policy chưa được cập nhật cùng phiên bản.
- Một header identity do gateway thêm bị thiếu hoặc bị ghi đè.
- User thuộc tenant hoặc role không được phép truy cập resource.

Điều tra theo thứ tự:

1. Xác định thành phần phát 403 qua response header và access log.
2. Kiểm tra principal thực tế ở gateway và application.
3. Kiểm tra issuer, audience, scope, expiry và claim.
4. Đối chiếu policy revision và route.
5. Thử positive/negative test bằng tài khoản kiểm thử.
6. Chỉ cấp quyền cần thiết hoặc khôi phục policy tương thích.

Không khắc phục bằng cách bỏ authorization hoặc cấp role quản trị rộng.

## 28. Ví dụ: chỉ một số người dùng lỗi do sticky session

Phiên bản 6.1 được rollout trên một phần Pod. Phần lớn người dùng hoạt động bình thường, nhưng một nhóm nhận lỗi sau login.

Điều tra cho thấy:

- Gateway dùng cookie để giữ session affinity.
- Một số cookie cũ ghim người dùng vào Pod còn chạy version 6.0.
- Frontend mới ghi session format mà backend 6.0 không hiểu.
- Direct call tới Pod 6.1 thành công vì không có session cũ.

Cách xử lý có thể gồm dừng rollout, khôi phục tương thích session giữa hai version, migrate session theo kế hoạch hoặc xóa session chỉ khi nghiệp vụ cho phép. Cần xác định tác động tới người dùng và tránh logout toàn bộ người dùng như một phản ứng mặc định.

Bài học là một request không chỉ phụ thuộc Pod; nó còn phụ thuộc state được giữ trong cookie, cache hoặc session store.

## 29. Lỗi chỉ xảy ra ở browser dù curl thành công

Một API có thể trả 200 qua curl nhưng giao diện web vẫn lỗi vì browser áp dụng các chính sách riêng.

Kiểm tra:

- CORS preflight OPTIONS và Access-Control-Allow-Origin.
- Credentials mode và Access-Control-Allow-Credentials.
- CSP có chặn script, frame hoặc connect-src không.
- Mixed content khi HTTPS page gọi HTTP resource.
- Cookie SameSite/Secure/Domain.
- JavaScript bundle cache và asset hash.
- Redirect login và callback URL.
- Service worker cache.
- Browser certificate trust và client-side validation.

Dùng Developer Tools của browser để xem request thất bại, console error, response headers và initiator. Curl không mô phỏng đầy đủ CORS, CSP, cookie policy hoặc JavaScript runtime.

Không mở CORS cho mọi origin hoặc tắt CSP chỉ để làm lỗi biến mất. Cần cấu hình origin, method, header và credential chính xác.

## 30. Xác minh sau khi sửa từ ngoài vào trong

Sau khi thay đổi cấu hình hoặc triển khai bản sửa, kiểm tra lại theo cùng đường đi của người dùng.

Một trình tự xác minh:

1. DNS trả endpoint dự kiến từ resolver liên quan.
2. TLS handshake và certificate validation thành công.
3. CDN/WAF không chặn request hợp lệ.
4. Load balancer chọn target healthy.
5. Gateway chọn đúng host/path/method route.
6. Authentication và authorization xử lý đúng principal.
7. Network path tới Service và Pod thông suốt.
8. Service chọn đúng EndpointSlice/replica.
9. Pod có readiness và version/config mong đợi.
10. Dependency và business flow hoàn tất.
11. Response quay lại client với status/header/body đúng.
12. Browser/mobile client hoàn tất thao tác thực tế.

Xác minh bằng synthetic transaction hoặc tài khoản thử nghiệm. Chạy từ region/network đại diện cho nhóm người dùng bị ảnh hưởng nếu sự cố có phạm vi địa lý.

Sau đó quan sát error rate, latency, retry, saturation và business outcome trong một cửa sổ ổn định. Một request thành công ngay sau sửa chưa đủ chứng minh sự cố đã hết.

## 31. Runbook khi direct test thành công nhưng user path thất bại

Người trực có thể theo trình tự sau:

1. Ghi nhận URL, method, thời điểm, client, region và request ID của lỗi.
2. Tái hiện request qua domain production bằng dữ liệu và identity kiểm thử phù hợp.
3. Ghi lại DNS, TLS, response status và response headers.
4. Xác định edge/CDN/WAF và load balancer đã nhận request chưa.
5. Tra edge/gateway access log để biết route, upstream và backend.
6. Đối chiếu request ID với application log và trace.
7. So sánh host, path, method, headers, cookies và auth context với direct test.
8. Kiểm tra endpoint membership, Pod version, config revision và readiness của mọi replica.
9. Kiểm tra cache, session, network policy, mesh và dependency theo route.
10. Xác định lớp đầu tiên có sai khác và phạm vi ảnh hưởng.
11. Chọn sửa route/policy/config, dừng rollout hoặc rollback theo bằng chứng.
12. Xác minh lại qua domain và client path thực tế.
13. Theo dõi SLI/SLO và business transaction.
14. Lưu timeline, diff, release revision và nguyên nhân.

Nếu request chưa tới gateway, không nên sửa application code. Nếu application đã trả 200 nhưng client lỗi, cần xem response path và browser behavior trước khi đổi backend.

## 32. Những thay đổi cần thận trọng khi xử lý sự cố

Một số thao tác có thể làm tình hình xấu hơn nếu thực hiện khi chưa xác định lớp gây lỗi:

- Thay DNS liên tục làm tăng thời gian propagation và khó đối chiếu.
- Purge toàn bộ CDN cache có thể gây tải đột biến lên origin.
- Mở toàn bộ egress/ingress làm tăng phạm vi truy cập.
- Tắt authentication hoặc WAF có thể tạo lỗ hổng bảo mật.
- Tăng timeout ở mọi lớp có thể giữ connection lâu và làm cạn tài nguyên.
- Retry vô hạn có thể khuếch đại tải hoặc lặp side effect.
- Xóa cookie/session toàn cục có thể làm gián đoạn người dùng.
- Đổi Service selector khi rollout đang chạy có thể loại nhầm Pod khỏe.
- Rollback code mà không kiểm tra API/schema/config có thể tạo lỗi mới.
- Chỉnh nhiều lớp cùng lúc làm mất khả năng xác định thay đổi nào đã giải quyết sự cố.

Ưu tiên thay đổi nhỏ, có phạm vi, có thể quan sát và có cách quay lại. Ghi lại giá trị trước/sau và người thực hiện.

## 33. Observability cần có để phát hiện lỗi khác biệt giữa direct và user path

Một hệ thống đủ khả năng điều tra nên có:

- External synthetic checks từ nhiều region hoặc network.
- DNS resolution và TLS certificate monitoring.
- CDN/WAF request and deny metrics.
- Load balancer target health và upstream latency.
- Gateway access log với route và upstream.
- Service mesh proxy metrics và authorization decisions.
- Kubernetes Service/EndpointSlice và Pod readiness.
- Application logs có request ID, version và config revision.
- Distributed tracing qua các hop.
- Error rate và latency theo route, version, region và cohort.
- Business transaction success rate.
- Cache hit/miss và stale response indicators.
- Browser real-user monitoring khi phù hợp.

Không đưa token, cookie, secret hoặc dữ liệu cá nhân thô vào log/trace. Dùng principal identifier đã chuẩn hóa và redaction. Kiểm soát cardinality của metric label; request ID và user ID nên ở log/trace, không phải label metric.

Dashboard cần cho phép đối chiếu cùng thời điểm giữa edge, gateway, service và application. Nếu mỗi lớp dùng clock hoặc timezone khác nhau, cần đồng bộ thời gian và ghi timestamp rõ ràng.

## 34. Những nhầm lẫn thường gặp

**“Pod trả 200 nghĩa là production khỏe.”** Direct call có thể bỏ qua edge, gateway, auth, routing và cache. Cần kiểm tra từ domain tới response cuối.

**“Gateway trả 404 chắc chắn application không có route.”** Gateway có thể rewrite path, chọn route sai hoặc trả 404 trước khi gọi backend.

**“403 chỉ là thiếu quyền ở ứng dụng.”** WAF, gateway hoặc service mesh cũng có thể phát 403. Xác định thành phần tạo response.

**“Curl thành công nghĩa browser phải thành công.”** Browser còn áp dụng CORS, CSP, cookie, mixed-content và JavaScript behavior.

**“Chỉ một Pod direct test thành công là đủ.”** Load balancer có thể chọn replica khác với version hoặc config lỗi.

**“Health check 200 chứng minh business flow hoạt động.”** Health endpoint có thể không gọi database, payment, queue hoặc dependency nghiệp vụ.

**“Tăng timeout sẽ sửa 504.”** Timeout có thể do upstream treo, route sai hoặc dependency quá tải. Tăng timeout có thể kéo dài sự cố.

**“Purge cache luôn giải quyết bản cũ.”** Cache purge có thể tăng tải origin và không sửa được API route hoặc config sai.

**“Mọi request production đều dùng cùng một đường đi.”** Region, ISP, edge, tenant, cookie và session có thể tạo đường đi khác nhau.

## 35. Checklist điều tra và xác minh

Khi direct test đạt nhưng người dùng gặp lỗi, nhóm nên xác nhận:

- Có URL, method, thời điểm, client, region và request ID cụ thể chưa?
- Đã tái hiện qua domain production chưa?
- Đã vẽ request path từ client tới backend và đường response chưa?
- DNS và endpoint public có đúng không?
- CDN/WAF có cache hoặc block request không?
- Load balancer có target healthy và listener đúng không?
- Ingress/gateway có host/path/method rewrite đúng không?
- TLS, SNI và certificate chain có hợp lệ không?
- Auth header, token, cookie và forwarded header có được chuyển đúng không?
- CORS/CSP/browser policy có liên quan không?
- Service selector và EndpointSlice có chứa đúng Pod không?
- Mọi replica có cùng image digest, config revision và readiness không?
- Sticky session, cache và mixed-version compatibility có được kiểm tra không?
- Service mesh, network policy và firewall có cho phép đúng flow không?
- Trace có chỉ ra hop đầu tiên thất bại không?
- Business dependency và dữ liệu có được kiểm tra không?
- Sau sửa đã xác minh lại từ ngoài vào trong chưa?
- SLI/SLO và business outcome có ổn định trong cửa sổ quan sát không?
- Timeline, diff và nguyên nhân đã được lưu lại chưa?

## 36. Kết nối direct test với xác minh sau phát hành

Direct test là một công cụ chẩn đoán hữu ích để kiểm tra process hoặc một Pod cụ thể. User-path test xác nhận trải nghiệm qua toàn bộ chuỗi phân giải tên, edge, gateway, bảo mật, routing, service và ứng dụng. Hai phép thử trả lời hai câu hỏi khác nhau và cần được dùng cùng nhau.

Khi phiên bản mới hoạt động trực tiếp nhưng người dùng vẫn gặp lỗi, hãy tái hiện bằng request thực tế, lần theo từng hop và đối chiếu request ID, version, backend, policy và response. Sửa lớp đầu tiên có sai khác, sau đó xác minh lại qua domain và client path đại diện. Theo dõi cả chất lượng kỹ thuật lẫn kết quả nghiệp vụ trước khi kết thúc incident.

Một release chỉ được xác minh khi request thực tế của người dùng đi qua đúng đường, tới đúng phiên bản, được xác thực và phân quyền đúng, xử lý thành công dependency, rồi trả response đúng về client. Đây là bằng chứng đầy đủ hơn một status 200 từ Pod IP.


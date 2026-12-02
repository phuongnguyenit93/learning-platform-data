# Khoanh vùng lỗi portal, kết nối trung gian và hệ thống ngoài trước phục hồi

Backstage là một portal gồm frontend, backend và nhiều plugin có thể phụ thuộc vào các hệ thống khác nhau: identity provider, Git provider, CI/CD, Kubernetes API, kho tài liệu, cơ sở dữ liệu và dịch vụ nội bộ. Khi người dùng báo “portal bị lỗi”, nguyên nhân có thể nằm ở bất kỳ chặng nào của request. Khởi động lại toàn bộ portal khi chưa xác định được chặng lỗi có thể làm mất bằng chứng, kéo dài sự cố hoặc khiến lỗi phụ thuộc bên ngoài xuất hiện trở lại.

Bài học này thuộc chương **Xử lý sự cố** của module **DEVOPS_BACKSTAGE**. Module hướng dẫn xây dựng cổng thông tin lập trình viên với Software Catalog, metadata sở hữu, Software Templates, TechDocs, plugin và tích hợp công cụ DevOps; đồng thời quản lý danh tính và triển khai portal an toàn. Trọng tâm ở đây là lần theo đường đi của request, tách lỗi frontend, ingress/proxy, Backstage backend, plugin, identity và hệ thống ngoài; thu thập bằng chứng trước khi thay đổi; sau đó phục hồi đúng thành phần và xác minh portal hoạt động trở lại.

## 1. Mục tiêu và nguyên tắc khoanh vùng

Sau bài này, người học có thể:

1. Mô tả các chặng chính của một request từ trình duyệt đến Backstage backend, plugin và hệ thống ngoài.
2. Phân biệt lỗi trình duyệt/frontend, DNS/TLS, load balancer/Ingress, service routing, backend, plugin, identity và dependency.
3. Dùng HTTP status, thời gian phản hồi, request ID, log, metric, trace và Kubernetes events để thu hẹp phạm vi.
4. Kiểm tra riêng từng hop bằng request có kiểm soát và so sánh đường đi qua ingress với đường đi nội bộ.
5. Chẩn đoán các nhóm chức năng Backstage như Software Catalog, TechDocs, Software Templates và proxy tích hợp.
6. Lập thứ tự phục hồi có kiểm soát, xác minh sau phục hồi và lưu bằng chứng cho post-incident review.

**Nguyên tắc quan trọng:** trước khi phục hồi, cần xác định triệu chứng, phạm vi ảnh hưởng và chặng đầu tiên có bằng chứng bất thường. Một trang trắng có thể do bundle frontend hoặc CDN; một trang tải được nhưng plugin lỗi có thể do backend route hoặc dependency riêng; một entity không xuất hiện có thể do catalog ingestion chứ không phải do portal không kết nối được.

Không giả định mọi Backstage deployment có cùng plugin, route, tên Kubernetes Service hoặc cách lưu TechDocs. Dùng cấu hình, phiên bản Backstage và topology thực tế của môi trường đang xử lý để thay các tên minh họa trong bài.

## 2. Nhìn request như một chuỗi phụ thuộc

Một thao tác trên portal thường đi qua nhiều thành phần. Sơ đồ dưới đây là mô hình tham khảo; một số triển khai có thể dùng CDN, API gateway, service mesh hoặc backend tách riêng.

~~~mermaid
flowchart TD
    U[Developer browser] --> DNS[DNS / CDN / WAF]
    DNS --> LB[Load balancer / Ingress]
    LB --> FE[Backstage frontend assets]
    FE -->|API request| SVC[Backstage backend Service]
    SVC --> BE[Backend process]
    BE --> AUTH[Identity provider / auth]
    BE --> CAT[Catalog plugin + database]
    BE --> DOC[TechDocs plugin + document storage]
    BE --> SCAF[Scaffolder plugin]
    BE --> PROXY[Proxy / integration plugin]
    PROXY --> EXT[Git / CI / Kubernetes / internal APIs]
    SCAF --> SCM[SCM provider / repository]
    SCAF --> CI[CI pipeline]
~~~

Hãy xác định chặng tương ứng với triệu chứng trước khi sửa:

| Chặng | Thành phần cần kiểm tra | Dấu hiệu thường gặp |
|---|---|---|
| Trình duyệt | JavaScript bundle, cache, extension, browser console | Trang trắng, lỗi render, chỉ một browser hoặc một nhóm user gặp lỗi |
| DNS/CDN/WAF | DNS record, certificate edge, cache, WAF rule | Không phân giải tên, certificate error, 403/429 ở edge, asset cũ |
| Load balancer/Ingress | Listener, host/path rule, TLS termination, rewrite | 404/502/503, redirect sai host hoặc sai scheme |
| Kubernetes Service/network | Service selector, EndpointSlice, NetworkPolicy, DNS nội bộ | Backend không có endpoint, connection refused, timeout |
| Backstage backend | Process, config, database connection, auth middleware | Nhiều API cùng lỗi, startup failure, 5xx |
| Plugin | Route, plugin initialization, permission, plugin database | Chỉ Catalog, TechDocs, Scaffolder hoặc một trang plugin lỗi |
| Identity | OIDC/SAML provider, callback, token, sign-in resolver | Login loop, 401, 403, user/group không khớp |
| Hệ thống ngoài | Git, CI, Kubernetes API, object storage, service nội bộ | Một thao tác tích hợp lỗi dù portal và backend vẫn khỏe |

Có thể dùng ma trận sau để phân biệt lỗi lan rộng và lỗi cục bộ:

- **Tất cả người dùng, tất cả plugin:** ưu tiên kiểm tra DNS, TLS, Ingress, backend process, cấu hình chung và database dùng chung.
- **Tất cả người dùng, một plugin:** kiểm tra route/plugin initialization, quyền, cấu hình plugin và dependency riêng của plugin.
- **Một nhóm người dùng:** kiểm tra identity, group/role, permission policy, tenant hoặc network path của nhóm đó.
- **Một thao tác cụ thể:** kiểm tra API endpoint, input, quyền và hệ thống ngoài mà thao tác gọi.
- **Chỉ môi trường production:** so sánh config, secret reference, egress, certificate, identity app registration và phiên bản giữa các môi trường; không sao chép secret production sang staging để thử.

## 3. Triage: xác định phạm vi trước khi thay đổi

Khi nhận cảnh báo hoặc ticket, ghi nhận tối thiểu:

- Thời điểm bắt đầu, thời điểm phát hiện và múi giờ.
- URL, trang/plugin, thao tác và HTTP method gây lỗi.
- Người dùng hoặc nhóm bị ảnh hưởng; xác định đây là một user, một team hay toàn bộ portal.
- Môi trường, cluster, namespace, region và phiên bản release nếu biết.
- Status code, thông báo lỗi hiển thị, thời gian phản hồi và request/correlation ID.
- Thao tác gần đây: deploy, đổi config, rotate credential, thay DNS/certificate, đổi policy hoặc nâng cấp dependency.
- Tác động tới công việc: chỉ xem catalog, hay không thể tạo service mới, đọc tài liệu, đăng nhập hoặc truy cập công cụ DevOps.

### 3.1. Chọn mức độ sự cố

| Mức ảnh hưởng | Ví dụ | Hướng xử lý |
|---|---|---|
| Toàn portal không truy cập được | DNS/TLS/Ingress hoặc backend chung ngừng phục vụ | Điều phối incident, ưu tiên khôi phục đường truy cập và bảo toàn log |
| Nhiều API cốt lõi lỗi | Login, Catalog và nhiều plugin cùng 5xx | Kiểm tra backend, database, identity và thay đổi chung gần nhất |
| Một năng lực quan trọng lỗi | Scaffolder không tạo repository, Catalog không ingest entity | Khoanh plugin và dependency của thao tác |
| Lỗi giới hạn người dùng | Một nhóm không thấy entity hoặc bị từ chối quyền | Kiểm tra identity, group membership, ownership và permission |
| Lỗi không liên tục | Timeout theo thời điểm hoặc region | So sánh latency, connection pool, rate limit, DNS và dependency health |

### 3.2. Giữ bằng chứng trước khi phục hồi

Trước khi restart, scale, rollback hoặc sửa cấu hình, hãy lưu:

1. Screenshot hoặc HAR đã loại bỏ cookie, token và dữ liệu nhạy cảm.
2. Thời điểm, request ID, URL/method/status và thời gian phản hồi.
3. Log backend/Ingress trong cùng cửa sổ thời gian.
4. Trạng thái Pod, Deployment, Service, EndpointSlice và Kubernetes events.
5. Phiên bản image digest, ConfigMap revision và lần thay đổi gần nhất.
6. Trạng thái dependency: DNS, TLS, database, identity provider, SCM, object storage hoặc API ngoài.

Không đính kèm bearer token, cookie, OAuth authorization code, private key, secret hoặc toàn bộ request body có dữ liệu cá nhân vào ticket. Nếu cần HAR hoặc trace, redaction trước khi chia sẻ.

## 4. Thu thập tín hiệu từ browser, ingress và backend

### 4.1. Browser DevTools

Trong tab Network, chọn request lỗi và ghi:

- Request URL, method, status code và redirect chain.
- Response headers có ích như content-type, server, via, x-request-id hoặc header trace do hệ thống đang dùng cung cấp.
- Timing: DNS, connect, TLS, waiting/TTFB và download.
- Request initiator để biết request phát sinh từ trang hoặc plugin nào.
- Response body đã loại bỏ dữ liệu nhạy cảm.

Trong Console, tìm lỗi JavaScript, lỗi tải chunk, CSP, CORS hoặc lỗi khởi tạo plugin. Nếu asset JavaScript trả về HTML trang đăng nhập hoặc trang lỗi của Ingress, kiểm tra rewrite/cache trước khi kết luận code frontend bị lỗi.

Thử cửa sổ riêng tư hoặc browser khác chỉ giúp phân biệt cache/extension/session ở client. Không dùng việc “browser khác chạy được” làm bằng chứng rằng backend hoàn toàn khỏe.

### 4.2. Kubernetes: kiểm tra trạng thái trước

Các lệnh dưới đây là ví dụ đọc trạng thái. Thay namespace, tên Deployment và Service theo môi trường thực tế.

~~~bash
# Trạng thái workload, Service, Ingress và EndpointSlice
kubectl -n backstage get pods,deployments,services,ingresses -o wide
kubectl -n backstage get endpointslices
kubectl -n backstage get events --sort-by=.lastTimestamp

# Chi tiết một workload và các lần rollout
kubectl -n backstage describe deployment backstage
kubectl -n backstage rollout history deployment/backstage

# Log gần thời điểm xảy ra lỗi
kubectl -n backstage logs deployment/backstage --all-containers=true --since=15m --prefix
~~~

Kiểm tra:

- Pod có Ready không; có CrashLoopBackOff, ImagePullBackOff, OOMKilled hoặc restart tăng bất thường không?
- Deployment có đủ replica khả dụng và đúng image digest không?
- Service selector có khớp label Pod không?
- EndpointSlice có endpoint sẵn sàng không?
- Ingress có đúng host, path, TLS secret và backend Service/port không?
- Events có lỗi scheduling, mount secret, probe, image pull hoặc NetworkPolicy liên quan không?

Một Pod Running chưa chắc đã phục vụ request. Cần đối chiếu Ready, EndpointSlice và request thật. Ngược lại, một plugin lỗi không nhất thiết khiến toàn bộ Pod backend NotReady.

### 4.3. Kiểm tra đường nội bộ để tách Ingress khỏi backend

Nếu có quyền vận hành phù hợp, có thể port-forward Service hoặc Pod để kiểm tra backend trực tiếp. Ví dụ dưới đây giả định Service expose port 7007; hãy thay bằng port thực tế.

~~~bash
kubectl -n backstage port-forward service/backstage 7007:7007
~~~

Trong terminal khác:

~~~bash
curl -sS -D - -o /dev/null http://127.0.0.1:7007/api/catalog/entities?limit=1
~~~

Endpoint có thể yêu cầu xác thực hoặc trả về lỗi quyền nếu không có token hợp lệ; điều đó vẫn khác với lỗi kết nối TCP. Nếu request trực tiếp tới backend hoạt động nhưng URL công khai lỗi, tập trung vào DNS, TLS, Ingress, path rewrite, forwarded headers và gateway. Nếu cả hai cùng lỗi, tiếp tục kiểm tra backend, plugin và dependency.

Chỉ dùng token lấy từ secret manager hoặc quy trình xác thực được phê duyệt. Không đưa token vào lệnh được lưu trong shell history hoặc dán vào ticket.

### 4.4. Đối chiếu log bằng request ID

Nếu ingress và backend cùng ghi request ID/correlation ID, dùng ID đó để ghép các sự kiện. Nếu chưa có ID chung, đối chiếu timestamp, method, path đã chuẩn hóa, status và upstream latency; không dùng dữ liệu cá nhân làm khóa tìm kiếm.

Ví dụ truy vấn log dạng khái niệm:

~~~text
timestamp within incident window
AND request_id = "<request-id>"
AND service in ("ingress", "backstage-backend")
~~~

Một request có thể xuất hiện ở Ingress nhưng không có log backend nếu route không tới Service, kết nối bị từ chối trước khi ứng dụng nhận request hoặc log sampling loại bỏ sự kiện. Hãy kiểm tra thêm access log và metric của tầng trung gian.

## 5. Đọc HTTP status và thời gian phản hồi đúng ngữ cảnh

Status code là tín hiệu để định hướng, không tự nó chứng minh nguyên nhân. Ingress, WAF, backend hoặc plugin có thể cùng trả một mã.

| Tín hiệu | Nguyên nhân cần kiểm tra | Bằng chứng tiếp theo |
|---|---|---|
| DNS NXDOMAIN / không phân giải | Record, resolver, split-horizon DNS, cache DNS | Tra cứu từ client và từ network của cluster |
| TLS/certificate error | Certificate hết hạn, SAN/hostname, chain, SNI, clock | Certificate ở edge và đường TLS tới upstream |
| 301/302 lặp hoặc redirect sai | Scheme/host không khớp, callback URL, forwarded headers | Redirect chain và cấu hình base URL |
| 400 | Request sai định dạng, path rewrite, header hoặc body không hợp lệ | Request đã redacted và log parser |
| 401 | Chưa xác thực, token hết hạn/sai audience, callback/session lỗi | Auth flow, token metadata không chứa token, backend auth log |
| 403 | Đã xác thực nhưng thiếu quyền, permission policy hoặc group mapping | Principal, permission decision và group membership |
| 404 | Sai route, plugin chưa mount, rewrite/path prefix, entity/document không tồn tại | Kiểm tra URL public và URL backend |
| 408 / timeout | Client hoặc gateway chờ quá lâu, upstream treo | DNS/connect/TLS/TTFB và timeout từng hop |
| 429 | Rate limit tại WAF, gateway, plugin hoặc API ngoài | Header retry, quota và rate-limit metric |
| 500 | Exception trong backend/plugin hoặc lỗi xử lý | Stack trace theo request ID và plugin log |
| 502 | Gateway không kết nối được upstream hoặc upstream đóng kết nối | Service endpoints, port, readiness, TLS upstream |
| 503 | Không có upstream khả dụng, backend quá tải hoặc maintenance | EndpointSlice, replica, queue/pool, overload signal |
| 504 | Gateway hết thời gian chờ upstream | Upstream latency, dependency timeout và deadline |
| 200 nhưng nội dung sai | Cache cũ, response lỗi bị bọc trong HTML/JSON, sai identity hoặc dữ liệu | Content type, payload đã redacted và semantic check |

### 5.1. Phân biệt timeout ở từng chặng

Một thao tác có thể bị giới hạn bởi nhiều timeout: browser, CDN/WAF, Ingress, service mesh, backend HTTP client và API ngoài. Nếu tất cả đều đặt gần nhau, tầng ngoài có thể trả timeout trước khi tầng trong ghi log hoàn chỉnh.

Hãy ghi rõ:

- Thời gian từ lúc browser gửi đến lúc nhận response.
- Thời gian Ingress chờ upstream.
- Thời gian backend xử lý request.
- Thời gian backend chờ database hoặc hệ thống ngoài.
- Timeout/retry của client plugin.

Không tăng timeout đồng loạt để “chữa” lỗi. Nếu API ngoài bị treo, tăng timeout có thể giữ connection lâu hơn, làm cạn pool và khiến nhiều request khác thất bại.

## 6. Khoanh vùng cấu hình DNS, TLS, Ingress và reverse proxy

### 6.1. DNS và TLS

Kiểm tra record mà người dùng thực sự phân giải, TTL, DNS resolver và khác biệt giữa mạng công ty/VPN/mạng công cộng. Nếu chỉ một mạng bị lỗi, có thể là split DNS, proxy doanh nghiệp hoặc resolver cục bộ.

Với TLS, kiểm tra:

- Certificate còn hạn, đúng hostname/SAN và chain đầy đủ.
- Ingress đang tham chiếu đúng secret TLS.
- TLS termination ở edge hay tiếp tục mã hóa tới backend.
- SNI và hostname upstream có khớp khi dùng TLS nội bộ.
- Đồng hồ node/container không lệch đáng kể.

Không tắt xác minh TLS để khắc phục tạm thời. Nếu cần kiểm tra certificate, dùng công cụ hiển thị metadata certificate và không xuất private key.

### 6.2. Host, path và forwarded headers

Portal có thể chạy ở root path hoặc sau một prefix. Ingress rewrite sai có thể biến /api/catalog/... thành path mà backend không mount; cấu hình host/scheme sai có thể tạo redirect hoặc callback URL không khớp.

Đối chiếu:

- Public URL mà người dùng truy cập.
- app.baseUrl và backend.baseUrl của cấu hình Backstage.
- Backend route prefix và path rewrite ở Ingress/gateway.
- Host, X-Forwarded-Host, X-Forwarded-Proto và forwarded headers mà backend tin cậy.
- CORS origin thực tế của frontend.
- Redirect/callback URL đã đăng ký ở identity provider.

Ví dụ cấu hình minh họa khi frontend và backend dùng cùng origin:

~~~yaml
app:
  baseUrl: https://portal.example.internal

backend:
  baseUrl: https://portal.example.internal
  cors:
    origin: https://portal.example.internal
    credentials: true
~~~

Đây không phải cấu hình đầy đủ cho mọi kiến trúc. Nếu backend có hostname riêng hoặc chạy sau prefix, cần đặt URL, CORS và proxy route theo đúng topology. Không mở CORS thành wildcard để né lỗi credentials; xác định origin hợp lệ và chỉ cho phép đúng phạm vi cần thiết.

### 6.3. Backend không có endpoint khả dụng

Nếu Ingress báo 502/503:

1. Kiểm tra Ingress backend Service và port.
2. Kiểm tra Service selector có khớp Pod label.
3. Kiểm tra EndpointSlice có địa chỉ endpoint sẵn sàng.
4. Kiểm tra targetPort có trỏ đúng cổng process đang lắng nghe.
5. Kiểm tra NetworkPolicy/service mesh có chặn đường đi.
6. Kiểm tra backend process có bind vào interface phù hợp trong container hay chỉ bind loopback.

Không sửa selector hoặc mở NetworkPolicy diện rộng trước khi xác định endpoint và nguồn lưu lượng hợp lệ. Một rule quá rộng có thể làm portal hoạt động nhưng mở thêm đường truy cập ngoài dự kiến.

## 7. Chẩn đoán Backstage backend và plugin

Backstage frontend thường gọi các API backend theo namespace plugin, ví dụ /api/catalog, /api/techdocs hoặc /api/scaffolder. Tên và phiên bản route có thể thay đổi theo plugin và phiên bản đang triển khai; lấy request thực tế từ Network tab và đối chiếu với backend đang chạy.

### 7.1. Backend process và cấu hình chung

Nếu nhiều plugin cùng lỗi, kiểm tra những thành phần dùng chung:

- Backend startup log và lỗi khởi tạo plugin.
- Cấu hình được load theo đúng environment.
- Secret reference và quyền đọc secret.
- Database connectivity, migration và connection pool.
- Authentication middleware và token handling.
- CPU, memory, event loop, connection count và restart.
- Phiên bản image và sự tương thích giữa frontend bundle với backend API.

Một config key sai có thể khiến plugin không khởi tạo hoặc route không được đăng ký. So sánh cấu hình đã render trong môi trường deploy với cấu hình mong đợi; không in giá trị secret ra log. Chỉ thay đúng key đã xác định và lưu lại revision trước/sau.

### 7.2. Plugin lỗi riêng lẻ

Nếu các API chung hoạt động nhưng một plugin lỗi, hãy kiểm tra:

1. Plugin có được cài và đăng ký trong backend/frontend đúng phiên bản không?
2. Backend log có lỗi khi plugin khởi tạo hoặc xử lý request không?
3. Route có được mount đúng prefix không?
4. Permission policy có chặn thao tác không?
5. Plugin có phụ thuộc database, credential hoặc API ngoài riêng không?
6. Thay đổi gần đây có làm lệch cấu hình hoặc contract của plugin không?

Không restart toàn backend chỉ vì một tác vụ plugin thất bại. Nếu plugin có thể được cô lập hoặc tắt theo cơ chế hỗ trợ của phiên bản đang dùng, đánh giá ảnh hưởng tới các trang và API phụ thuộc trước khi thực hiện.

## 8. Các nhóm chức năng Backstage thường gặp

### 8.1. Software Catalog: entity không xuất hiện hoặc dữ liệu cũ

Catalog không chỉ là trang hiển thị. Entity được đưa vào catalog qua location, provider hoặc cơ chế ingest; sau đó được xử lý, validate và lưu trong catalog backend/database.

Khi entity không xuất hiện:

- Kiểm tra URL/source của catalog-info.yaml hoặc location được đăng ký.
- Kiểm tra repository có truy cập được bằng credential hiện tại không.
- Kiểm tra catalog provider/refresh schedule và log của processor.
- Kiểm tra entity YAML có hợp lệ, kind, metadata.name, namespace và spec cần thiết.
- Kiểm tra trạng thái processing/error của entity và quan hệ owner/system/component.
- Kiểm tra permission hoặc filter của giao diện nếu API trả entity nhưng UI không hiển thị.
- Kiểm tra catalog database và thời điểm refresh gần nhất.

**Phân biệt hai trường hợp:** API catalog không trả lời thường là vấn đề backend/route/database; API trả lời bình thường nhưng một entity thiếu có thể là vấn đề location, provider, processor, validation hoặc quyền. Không đăng ký lặp cùng một location chỉ để ép refresh; điều đó có thể tạo bản ghi hoặc tác vụ trùng và làm khó truy vết.

Khi nguồn Git không truy cập được, entity đã ingest có thể vẫn tồn tại trong database nhưng không được cập nhật. Ghi rõ dữ liệu đang hiển thị là snapshot cũ hay ingestion đã thất bại.

### 8.2. TechDocs: trang tài liệu lỗi hoặc không tìm thấy

TechDocs có thể gồm bước tạo tài liệu, backend phục vụ metadata/URL và publisher lưu output vào storage. Lỗi có thể ở bất kỳ bước nào:

- Build docs thất bại do cấu trúc docs, generator hoặc dependency.
- Backend không truy cập được publisher/storage.
- Object path hoặc entity metadata không khớp.
- Quyền đọc object storage hoặc credential hết hạn.
- URL sau proxy/Ingress bị rewrite sai.
- Cache/CDN còn giữ bản cũ hoặc asset không đồng bộ.

Cách tách lỗi:

1. Xác minh entity có annotation/cấu hình TechDocs đúng theo quy ước của portal.
2. Kiểm tra build log để biết tài liệu có được tạo thành công không.
3. Nếu build thành công, kiểm tra output đã publish và object tồn tại ở đúng path.
4. Kiểm tra backend có thể đọc object và trả đúng content type không.
5. So sánh URL trực tiếp và URL qua ingress để phát hiện path rewrite/cache.
6. Nếu chỉ một tài liệu lỗi, kiểm tra source/docs build của entity đó trước khi can thiệp storage dùng chung.

Không xóa bucket hoặc toàn bộ cache để xử lý một tài liệu lỗi. Nếu cần purge cache, xác định chính xác path và cách invalidate có thể hoàn tác.

### 8.3. Software Templates / Scaffolder: task không hoàn thành

Scaffolder thường phối hợp template, input, action, credential SCM và hệ thống CI/CD. Khi task thất bại:

- Xác định task ID và trạng thái cuối cùng.
- Đọc log từng step của task, không chỉ thông báo tổng.
- Kiểm tra template đã resolve đúng input, parameter và action chưa.
- Kiểm tra action có được cài/đăng ký trong backend đang chạy không.
- Kiểm tra credential, OAuth scope, repository permission và rate limit của SCM.
- Kiểm tra API/runner CI nhận được request và trả trạng thái không.
- Kiểm tra network egress, DNS và TLS từ backend tới hệ thống ngoài.

Không retry task có side effect nếu chưa biết step nào đã hoàn thành. Repository có thể đã được tạo, pipeline có thể đã chạy hoặc secret đã được ghi dù giao diện báo task thất bại ở bước cuối. Trước khi retry, xác minh trạng thái tài nguyên ngoài và dùng idempotency/deduplication nếu workflow hỗ trợ.

### 8.4. Proxy và plugin tích hợp công cụ DevOps

Backstage proxy hoặc plugin tích hợp có thể gọi API bên ngoài thay cho browser. Lỗi thường liên quan:

- target hoặc base URL sai.
- DNS/egress từ cluster không tới được host đích.
- Certificate CA nội bộ chưa được trust.
- Credential thiếu, hết hạn hoặc sai scope.
- API ngoài rate limit hoặc đổi contract.
- Header/path rewrite không đúng.
- Proxy endpoint không được cấu hình hoặc không được mount trong backend.

Thử nghiệm từ browser không giống thử nghiệm từ backend: browser có thể truy cập được host nhưng Pod không có egress; hoặc backend truy cập được nhưng browser bị CORS. Hãy thử đúng từ network namespace và identity của thành phần gọi API, theo quyền vận hành được cấp.

## 9. Identity, sign-in và permission

Khi người dùng không đăng nhập được hoặc bị từ chối:

| Triệu chứng | Kiểm tra |
|---|---|
| Login redirect loop | Callback URL, host/scheme, cookie domain, SameSite/Secure, forwarded headers |
| Provider báo redirect URI mismatch | Redirect URI thực tế so với URI đăng ký trong IdP |
| 401 sau khi login | Token hết hạn, audience/issuer, session, backend auth middleware |
| 403 ở một plugin | Permission policy, role/group membership, resource permission |
| User đăng nhập được nhưng không thấy owner/group | Identity resolver và ánh xạ user/group với Catalog |
| Một số môi trường lỗi | Client ID, callback, allowed origin và secret reference theo environment |

Phân biệt **authentication** (xác định danh tính) với **authorization** (quyết định được phép làm gì). Người dùng có thể đăng nhập thành công nhưng không có quyền tạo template, đọc entity hoặc gọi API plugin.

Không khắc phục 403 bằng cách cấp quyền admin cho mọi user hoặc tắt permission policy. Xác minh principal, policy decision, group membership và quyền trên đúng resource. Nếu thay mapping, kiểm thử với một tài khoản đại diện cho từng vai trò trước khi mở rộng.

Không log raw access token, refresh token, authorization code, session cookie hoặc client secret. Khi cần xác minh token, chỉ ghi metadata không nhạy cảm như issuer, audience, expiry và scope sau khi đã redacted.

## 10. Kiểm tra hệ thống ngoài từ đúng vị trí gọi

Một API ngoài có thể khỏe với laptop của người vận hành nhưng không truy cập được từ Backstage backend. Phải kiểm tra từ đúng network, DNS, service account và credential mà plugin sử dụng.

| Dependency | Tín hiệu lỗi | Kiểm tra |
|---|---|---|
| Git provider | Repository fetch/clone lỗi, webhook hoặc catalog refresh thất bại | DNS/TLS, token scope, repository permission, rate limit |
| CI/CD | Scaffolder task tạo pipeline thất bại hoặc không nhận trạng thái | API endpoint, service account, project permission, quota |
| Kubernetes API | Plugin không liệt kê cluster/resource | Cluster URL, CA, token, RBAC, network egress |
| Object storage | TechDocs publish/read lỗi | Bucket/container, IAM, path, region, endpoint và TLS |
| Database | Nhiều API chậm/lỗi, pool cạn, query timeout | DNS, connection, credentials, pool, locks và migration |
| Identity provider | Login/token exchange lỗi | Discovery URL, issuer, client config, callback, clock và scope |
| Internal API | Một integration plugin lỗi | Service discovery, mTLS/CA, egress policy, auth và API contract |

### 10.1. Kiểm tra DNS và TLS từ Pod

Nếu có công cụ chẩn đoán được phê duyệt trong image hoặc debug container, kiểm tra hostname và TLS từ môi trường gọi thực tế. Không cài thêm công cụ vào production container chỉ để tiện debug nếu chưa có quy trình.

~~~bash
# Ví dụ: kiểm tra phân giải DNS trong một pod đã được phê duyệt
kubectl -n backstage exec deploy/backstage -- getent hosts git.example.internal

# Kiểm tra kết nối HTTPS và thời gian phản hồi; không gửi token trong URL
kubectl -n backstage exec deploy/backstage -- \
  curl -sS -o /dev/null -w 'status=%{http_code} connect=%{time_connect} ttfb=%{time_starttransfer}\\n' \
  https://git.example.internal/api/status
~~~

Tên lệnh getent hoặc curl có thể không có trong image. Khi đó dùng ephemeral debug container theo quy trình của cluster hoặc một pod chẩn đoán có cùng NetworkPolicy/DNS path. Đảm bảo pod debug không được cấp quyền rộng hơn workload cần kiểm tra.

### 10.2. Phân biệt lỗi xác thực và lỗi mạng

- DNS resolve thất bại: kiểm tra resolver, record, CoreDNS và DNS policy.
- TCP connect timeout/refused: kiểm tra route, egress, firewall, NetworkPolicy và listener.
- TLS handshake lỗi: kiểm tra CA, hostname, SNI, certificate chain và thời gian hệ thống.
- HTTP 401/403: kết nối đã tới dịch vụ; kiểm tra credential, scope và quyền.
- HTTP 429: kiểm tra quota/rate limit và retry policy.
- HTTP 5xx: kiểm tra trạng thái dịch vụ ngoài và request ID phía họ nếu có.

Không retry liên tục một API ngoài đang trả 429/5xx. Dùng exponential backoff có jitter, giới hạn retry và circuit breaker phù hợp để tránh khuếch đại sự cố.

## 11. Phân biệt lỗi một chặng với lỗi dây chuyền

Lỗi dependency có thể lan thành lỗi portal:

~~~mermaid
flowchart TD
    A[External API slows down] --> B[Backend requests wait]
    B --> C[HTTP connection pool fills]
    C --> D[Plugin requests queue]
    D --> E[Ingress upstream latency rises]
    E --> F[Portal users see 504 / 5xx]
    F --> G[Retries increase load]
    G --> B
~~~

Dấu hiệu của lỗi dây chuyền:

- Latency tăng dần trước khi tỷ lệ lỗi tăng.
- Số connection đang dùng tăng, pool chạm giới hạn.
- Request tới nhiều plugin cùng chậm vì dùng chung backend/process.
- Retry tăng dù tỷ lệ thành công không cải thiện.
- CPU không cao nhưng request vẫn treo do I/O hoặc pool cạn.
- Một dependency cụ thể có latency/error tăng trước các dịch vụ còn lại.

Cách xử lý:

1. Xác định dependency có tín hiệu bất thường đầu tiên.
2. Ngăn retry không giới hạn và giới hạn concurrency tới dependency đó.
3. Dùng timeout phù hợp với deadline tổng của request.
4. Nếu có thể, tắt hoặc chuyển degraded mode cho chức năng phụ thuộc; không làm ảnh hưởng luồng độc lập.
5. Theo dõi connection pool, queue depth và tỷ lệ request đang chờ.
6. Chỉ mở lại traffic sau khi dependency ổn định và retry backlog đã giảm.

Một plugin có thể có circuit breaker hoặc timeout riêng; không giả định Backstage tự cung cấp chính sách này cho mọi plugin. Cần xác minh implementation cụ thể.

## 12. Quy trình phục hồi có kiểm soát

Phục hồi nên đi từ phạm vi hẹp đến rộng và giữ khả năng quay lại trạng thái trước:

### Bước 1 — Chặn tác động đang tăng

- Dừng promotion/release đang diễn ra nếu có liên quan.
- Tạm ngưng thao tác scaffolder có side effect hoặc integration đang gây tải.
- Giảm concurrency/retry tới dependency lỗi nếu có cơ chế cấu hình an toàn.
- Giữ nguyên dữ liệu và log phục vụ điều tra.

### Bước 2 — Chọn đúng lớp cần phục hồi

- Lỗi DNS/TLS/Ingress: sửa record, certificate reference hoặc route đã xác định.
- Lỗi config backend/plugin: khôi phục revision cấu hình đã biết là tốt.
- Lỗi identity: sửa callback/issuer/scope hoặc mapping đã xác định.
- Lỗi API ngoài: phối hợp owner dependency, dùng degraded mode nếu đã thiết kế.
- Lỗi code/release: rollback đúng workload về artifact đã biết là tốt, sau khi kiểm tra migration và tương thích dữ liệu.

### Bước 3 — Thay đổi nhỏ, có thể quan sát

Trước khi thay đổi, ghi lại giá trị cũ và revision. Thực hiện một thay đổi mỗi lần nếu có thể, ghi timestamp và kiểm tra tín hiệu sau thay đổi. Tránh thay đồng thời Ingress, auth, plugin config và backend image vì sẽ không biết yếu tố nào giải quyết hoặc làm nặng sự cố.

### Bước 4 — Xác minh đường đi đầy đủ

- Request qua URL công khai có status và latency đúng.
- Login và sign-in callback hoàn tất.
- Catalog API trả dữ liệu hợp lệ và entity mong đợi được cập nhật.
- TechDocs có thể đọc một tài liệu đại diện.
- Scaffolder chạy một task kiểm thử không tạo tài nguyên ngoài ý muốn.
- Plugin tích hợp gọi được dependency đã phục hồi.
- Log không còn exception liên quan và metric trở về ngưỡng chấp nhận.

### Bước 5 — Mở lại hoạt động theo phạm vi

Nếu có thể, mở trước cho operator/nhóm kiểm thử, sau đó cho nhóm nhỏ rồi toàn bộ người dùng. Theo dõi error rate, latency, queue/pool, dependency quota và business outcome. Đừng xóa bản ghi lỗi hoặc cache có giá trị điều tra trước khi xác nhận phục hồi.

## 13. Khi nào nên restart, rollback hoặc chờ dependency?

| Hành động | Chỉ cân nhắc khi | Rủi ro cần đánh giá |
|---|---|---|
| Restart Pod | Có bằng chứng process bị treo/leak hoặc config chỉ được nạp lúc startup và revision mới đã xác minh | Mất trạng thái tạm, restart storm, gián đoạn request đang chạy |
| Scale backend | Đã xác định thiếu capacity và dependency phía sau còn đủ khả năng chịu tải | Tăng tải lên database/API ngoài, làm cạn pool hoặc quota nhanh hơn |
| Rollback image | Lỗi gắn với release và artifact trước còn tương thích config/schema/data | Rollback code không tự rollback database, event hoặc side effect |
| Rollback config | Revision mới gây lỗi và revision cũ còn hợp lệ với image hiện tại | Config cũ có thể không tương thích image mới |
| Tắt plugin/feature | Có cơ chế disable/degraded mode được hỗ trợ và hiểu rõ phụ thuộc | Người dùng mất chức năng, route hoặc API liên quan có thể tiếp tục lỗi |
| Chờ dependency phục hồi | Dịch vụ ngoài đang incident và không có fallback an toàn | Cần truyền thông tác động và ngăn retry gây quá tải |
| Xóa cache | Đã xác định cache key/path cụ thể gây lỗi và có cách tái tạo | Cache miss storm, tăng tải hệ thống ngoài |

**Không dùng restart như một bước chẩn đoán mặc định.** Restart có thể làm mất dấu hiệu process, reset connection pool tạm thời rồi gây bùng tải trở lại. Nếu cần restart, lưu log/event trước, giới hạn theo từng Pod và quan sát từng bước.

Rollback cũng cần xem xét dữ liệu. Ví dụ, phiên bản plugin mới đã ghi entity annotation hoặc tạo tài nguyên qua Scaffolder; đưa image cũ trở lại không tự xóa những thay đổi đó. Với database migration, ưu tiên migration tương thích và kế hoạch roll-forward/restore riêng thay vì giả định đổi image là đủ.

## 14. Các kịch bản thực hành khoanh vùng

### Kịch bản A — Portal mở được nhưng API plugin trả 502

**Triệu chứng:** frontend tải bình thường, trang Catalog hiển thị lỗi; Network tab cho thấy request /api/catalog/... trả 502.

**Cách làm:**

1. Ghi URL, method, request ID và thời gian lỗi.
2. Kiểm tra access log Ingress: upstream Service/port nào được chọn?
3. Kiểm tra Service, selector, EndpointSlice và Pod readiness.
4. Port-forward Service để thử request nội bộ.
5. Nếu nội bộ thành công, tập trung Ingress rewrite, upstream protocol và forwarded headers.
6. Nếu nội bộ cũng thất bại, kiểm tra backend log, process và dependency catalog/database.
7. Sau khi sửa, xác minh cả API và giao diện Catalog.

**Kết quả cần có:** xác định được chặng đầu tiên gây 502 và bằng chứng request hoạt động trở lại.

### Kịch bản B — Đăng nhập thành công nhưng user bị 403 khi tạo component

**Triệu chứng:** user thấy portal và đọc một số trang được, nhưng thao tác tạo component bị từ chối.

**Cách làm:**

1. Xác nhận sign-in hoàn tất; ghi principal/identity đã redacted.
2. Xác định API cụ thể trả 403 và plugin/action liên quan.
3. Kiểm tra permission decision, role/group membership và mapping identity tới Catalog.
4. Kiểm tra quyền của user trên action/resource, không chỉ quyền hiển thị trang.
5. So sánh với tài khoản có vai trò hợp lệ trong môi trường tương đương.
6. Sửa đúng group/policy sau khi xác minh nguồn dữ liệu và quy trình phê duyệt.
7. Thử lại bằng user đại diện và xác nhận user không có quyền vẫn bị từ chối.

**Kết quả cần có:** phân biệt được lỗi authentication và authorization, chứng minh quyền được cấp đúng phạm vi.

### Kịch bản C — Entity không được cập nhật sau khi đổi repository

**Triệu chứng:** Catalog vẫn hiển thị metadata cũ sau khi repository đã cập nhật catalog-info.yaml.

**Cách làm:**

1. Kiểm tra location/provider đang trỏ đúng repository, branch và path không.
2. Kiểm tra backend có truy cập Git provider bằng credential hiện tại không.
3. Kiểm tra refresh/processing log và lỗi parse/validation.
4. Kiểm tra entity ref và metadata identity có thay đổi ngoài dự kiến không.
5. Xác nhận refresh thành công và entity được xử lý lại.
6. Nếu Git provider rate limit hoặc unavailable, giữ snapshot hiện tại và phối hợp owner dependency.

**Kết quả cần có:** chỉ ra được lỗi nguồn, quyền truy cập, refresh hay validation; xác nhận entity mới được ingest.

### Kịch bản D — Scaffolder báo thất bại nhưng repository đã được tạo

**Triệu chứng:** task thất bại ở step cuối, nhưng repository đã xuất hiện trong SCM.

**Cách làm:**

1. Ghi task ID và log từng step.
2. Xác định step tạo repository đã hoàn tất hay chưa.
3. Kiểm tra CI pipeline, webhook và tài nguyên ngoài đã được tạo.
4. Không chạy lại toàn bộ task trước khi xác định step có idempotent không.
5. Dùng task recovery hoặc thực hiện bước tiếp theo theo runbook đã phê duyệt.
6. Xác minh repository, branch, permission và pipeline ở SCM/CI.

**Kết quả cần có:** không tạo repository/pipeline trùng; trạng thái task và tài nguyên ngoài được đối chiếu.

### Kịch bản E — TechDocs trả 404 sau khi build thành công

**Triệu chứng:** build log báo thành công nhưng portal không hiển thị tài liệu.

**Cách làm:**

1. Xác minh entity và TechDocs metadata/annotation.
2. Kiểm tra publisher đã ghi output vào đúng storage path chưa.
3. Kiểm tra backend đọc được object bằng identity hiện tại không.
4. Kiểm tra URL public, path prefix, proxy rewrite và cache.
5. So sánh một tài liệu đã biết hoạt động với tài liệu lỗi.
6. Chỉ invalidate đúng path/cache nếu có bằng chứng cache sai.

**Kết quả cần có:** xác định được lỗi ở publish, storage permission, backend read hay route/cache.

## 15. Thiết kế dashboard và cảnh báo để rút ngắn thời gian chẩn đoán

Một dashboard hữu ích nên chia tín hiệu theo tầng thay vì chỉ hiển thị CPU/memory của backend.

| Tầng | Tín hiệu nên theo dõi |
|---|---|
| Edge/Ingress | Request rate, status theo upstream, upstream latency, TLS expiry, 4xx/5xx |
| Backend | Request rate, error rate, latency p50/p95/p99, restart, saturation |
| Plugin | Error/latency theo route hoặc plugin, task failure, catalog processing errors |
| Identity | Login success/failure, token exchange error, callback mismatch |
| Catalog | Entity processing status, refresh age, provider error, entity count trend |
| TechDocs | Build success/failure, publish success, storage read error, document fetch latency |
| Scaffolder | Task queue age, step failure, task duration, external action error |
| Dependency | DNS/TLS/connectivity, API latency, 429/5xx, quota, database pool/locks |

Nên dùng các chiều có cardinality phù hợp: environment, service, plugin, route template, status class, release và dependency. Không dùng user ID, token, repository secret hoặc URL chứa thông tin nhạy cảm làm metric label.

### 15.1. Correlation và distributed tracing

Nếu hệ thống có OpenTelemetry hoặc tracing tương đương, truyền trace context qua Ingress, backend và client gọi dependency. Trace giúp trả lời:

- Request dành bao lâu ở mỗi span?
- Span nào gọi hệ thống ngoài?
- Lỗi phát sinh trong Backstage hay được trả từ dependency?
- Retry có làm một request thực hiện nhiều lần không?

Nếu dependency không truyền trace context, vẫn ghi request ID và thời gian gọi/nhận ở backend. Không giả định một trace đầy đủ nếu hệ thống ngoài không hỗ trợ instrumentation.

### 15.2. SLO và cảnh báo

Chọn SLI theo hành vi người dùng, ví dụ tỷ lệ API Catalog thành công, thời gian tải trang TechDocs hoặc tỷ lệ Scaffolder task hoàn thành. Đặt ngưỡng theo SLO của tổ chức và baseline thực tế; không sao chép một con số chung cho mọi plugin.

Cảnh báo nên phân biệt:

- Portal không truy cập được.
- Backend có thể truy cập nhưng một plugin suy giảm.
- Dependency chậm nhưng backend còn phục vụ bằng degraded mode.
- Lỗi chỉ ảnh hưởng một identity group hoặc một region.
- Task đã tạo side effect nhưng chưa hoàn tất.

## 16. Mẫu ghi nhận incident

Dùng mẫu sau để bàn giao giữa người trực và nhóm phụ trách:

~~~text
Incident ID:
Environment / cluster / namespace:
Start time / detected time:
Affected URL / plugin / operation:
Affected users / teams:
Release ID / image digest / config revision:
HTTP method / status / latency:
Request ID / trace ID:
First failing hop:
Evidence:
  - Browser Network / Console:
  - Ingress access/error log:
  - Backstage backend/plugin log:
  - Kubernetes Pod / Service / EndpointSlice / Events:
  - Dependency health:
Recent changes:
Hypothesis and confidence:
Containment action:
Recovery action and revision:
Post-recovery verification:
Data / side effects to reconcile:
Remaining risk / owner / next update:
~~~

Phân biệt rõ **fact**, **hypothesis** và **action**. Ví dụ: “EndpointSlice không có endpoint Ready” là fact; “readiness probe sai path” là hypothesis cho tới khi log/probe xác nhận; “khôi phục revision cấu hình trước” là action đã thực hiện. Cách ghi này giúp nhóm khác tiếp tục điều tra mà không nhầm giả thuyết với kết luận.

## 17. Lỗi thường gặp khi troubleshooting

| Cách làm chưa tốt | Vì sao nguy hiểm | Cách làm tốt hơn |
|---|---|---|
| Restart tất cả Pod ngay | Mất bằng chứng, có thể gây restart storm | Thu log/events, xác định process hoặc config lỗi rồi thao tác có phạm vi |
| Chỉ kiểm tra trang chủ | Trang chủ khỏe không chứng minh plugin API khỏe | Kiểm tra API và workflow đại diện từng plugin |
| Dùng laptop để kết luận API ngoài hoạt động | Network và identity khác với Pod backend | Kiểm tra từ đúng runtime/network/identity |
| Mở CORS wildcard hoặc tắt TLS verification | Mở rộng bề mặt tấn công | Sửa origin, certificate chain và trust đúng |
| Cấp quyền admin để xử lý 403 | Che lỗi mapping và vi phạm least privilege | Kiểm tra principal, group, policy và resource |
| Retry Scaffolder task ngay | Có thể tạo repository hoặc pipeline trùng | Xác minh side effect và trạng thái từng step |
| Xóa cache/bucket dùng chung | Có thể gây cache miss storm hoặc mất dữ liệu | Xác định path/entry cụ thể và cách khôi phục |
| Tăng timeout ở mọi tầng | Giữ connection lâu hơn và làm cạn pool | Đo latency từng hop, đặt deadline và retry hợp lý |
| Tắt permission/plugin không có kế hoạch | Có thể làm hỏng chức năng phụ thuộc hoặc mở quyền sai | Kiểm tra dependency và cơ chế degraded mode được hỗ trợ |
| Đóng incident khi trang chủ tải được | Workflow quan trọng có thể vẫn hỏng | Chạy kiểm tra end-to-end cho các năng lực bị ảnh hưởng |

## 18. Bài thực hành tổng hợp

**Bối cảnh:** một Backstage portal chạy trên Kubernetes. Người dùng báo Catalog thỉnh thoảng trả 502; TechDocs tải chậm; một số Scaffolder task thất bại khi tạo repository. Portal frontend vẫn mở được và một số người dùng vẫn đăng nhập bình thường.

### Phần A — Lập bản đồ request

1. Vẽ đường đi từ browser tới Ingress, backend Service, backend process, plugin và dependency.
2. Liệt kê URL/API tương ứng với Catalog, TechDocs và Scaffolder trong môi trường lab.
3. Ghi namespace, Deployment, Service, Ingress và EndpointSlice liên quan.
4. Xác định identity provider, Git provider và storage mà các plugin sử dụng.

### Phần B — Thu thập bằng chứng

1. Dùng Browser Network ghi status, timing và request ID của từng thao tác lỗi.
2. Thu access/error log Ingress và backend trong cùng cửa sổ thời gian.
3. Kiểm tra Pod readiness, restart, Service selector, EndpointSlice và events.
4. Kiểm tra dependency latency, DNS/TLS, credential scope và rate limit.
5. Tách fact khỏi hypothesis trong incident note.

### Phần C — Cô lập từng lỗi

1. So sánh request Catalog qua URL công khai và backend nội bộ.
2. Xác định 502 phát sinh trước backend hay trong backend/plugin.
3. Với TechDocs, kiểm tra riêng build, publish, storage read và route.
4. Với Scaffolder, xác định step cuối đã tạo side effect nào trước khi thất bại.
5. Chỉ ra dependency chung nào có thể gây lỗi dây chuyền.

### Phần D — Phục hồi và xác minh

1. Chọn một thay đổi nhỏ có bằng chứng hỗ trợ.
2. Ghi revision trước/sau và timestamp.
3. Kiểm tra lại API, trang và workflow đại diện.
4. Xác minh không tạo repository/task trùng và không mất entity/docs.
5. Theo dõi error rate, latency và dependency quota sau phục hồi.
6. Ghi rủi ro còn lại, owner và việc cần theo dõi.

### Phiếu kết quả

| Hạng mục | Bằng chứng cần nộp |
|---|---|
| Request path | Sơ đồ các hop và tên thành phần thực tế |
| Phạm vi | User/team/plugin/region bị ảnh hưởng |
| First failing hop | Chặng đầu tiên có bằng chứng bất thường |
| HTTP/network | Status, timing, DNS/TLS/connectivity |
| Kubernetes | Pod, Service, EndpointSlice, Ingress và events |
| Backstage | Backend/plugin logs và request correlation |
| External dependency | Git/CI/storage/identity/API status và credential scope |
| Root cause | Fact hỗ trợ kết luận và loại trừ giả thuyết khác |
| Recovery | Hành động, revision, người thực hiện và timestamp |
| Verification | API + workflow đầu cuối sau phục hồi |
| Residual risk | Side effect/dữ liệu cần đối soát, owner và thời hạn |

## 19. Tiêu chí hoàn thành

Người học hoàn thành bài khi có thể chứng minh:

- Phân biệt được lỗi frontend, edge, Ingress, Service, backend, plugin, identity và hệ thống ngoài.
- Dùng request ID, HTTP status, timing, log, metric và events để khoanh vùng một request.
- Kiểm tra được đường công khai và đường nội bộ để xác định lỗi ở proxy hay backend.
- Chẩn đoán được tối thiểu các tình huống Catalog ingestion, TechDocs storage/publish và Scaffolder side effect.
- Phân biệt authentication với authorization và không khắc phục 403 bằng cách mở quyền quá rộng.
- Kiểm tra dependency từ đúng network và identity của workload.
- Chọn được hành động phục hồi có phạm vi, giữ bằng chứng và xác minh sau thay đổi.
- Bàn giao incident note có fact, hypothesis, recovery revision và rủi ro còn lại.

## 20. Ghi nhớ

Troubleshooting Backstage hiệu quả bắt đầu từ đường đi của request và bằng chứng tại từng chặng. Frontend tải được không có nghĩa backend/plugin khỏe; backend khỏe không có nghĩa Git, CI, Kubernetes API, identity provider hay object storage truy cập được. Hãy tách lỗi theo phạm vi người dùng và plugin, đối chiếu browser–Ingress–backend–dependency, rồi phục hồi đúng thành phần.

Đặc biệt, hãy giữ lại bằng chứng trước restart/rollback, kiểm tra side effect trước khi retry Scaffolder task, bảo vệ token và dữ liệu nhạy cảm, và xác minh workflow đầu cuối sau khi phục hồi. Portal chỉ thực sự trở lại bình thường khi các thao tác mà lập trình viên cần dùng hoạt động ổn định, quyền vẫn đúng và dữ liệu được bảo toàn.

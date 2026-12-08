# Chia sẻ đường dẫn trace ổn định qua proxy hoặc ingress

Khi điều tra sự cố, nhóm vận hành thường cần gửi một trace cụ thể cho đồng nghiệp, đính kèm vào incident hoặc lưu trong ticket. Một đường dẫn tốt phải mở đúng trace trong Jaeger UI từ mạng mà người nhận được phép truy cập, không phụ thuộc hostname nội bộ của Pod và không làm lộ credential. Với Jaeger v2, UI và Query service thường nằm sau reverse proxy, ingress hoặc API gateway; vì vậy đường dẫn chia sẻ cần được thiết kế cùng hostname công khai, route của UI, base path và chính sách truy cập.

Jaeger UI thường mở trang chi tiết trace theo route `/trace/<trace-id>`. Ví dụ đường dẫn canonical có thể là `https://tracing.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736`. Proxy cần chuyển nguyên route này đến Jaeger Query/UI, đồng thời phục vụ các API và tài nguyên giao diện mà UI gọi. Nếu triển khai dưới subpath như `/observability/`, cần bảo đảm frontend, API và rewrite của proxy cùng hiểu prefix đó; chỉ rewrite một URL đơn lẻ chưa đủ để một SPA hoạt động đúng.

## 1. Thành phần của một trace link

Một URL chia sẻ thường gồm:

```text
https://tracing.example.com/trace/<trace-id>
|------ public origin ------| |--- UI route ---|
```

- **Scheme:** nên là `https` để bảo vệ trace data và session.
- **Host:** hostname canonical mà người nhận có thể truy cập, ví dụ `tracing.example.com`.
- **Base path (nếu có):** prefix do ingress/proxy công bố, ví dụ `/observability`.
- **UI route:** thường là `/trace/` theo Jaeger UI.
- **Trace ID:** định danh trace cần mở; giữ nguyên giá trị lấy từ Jaeger hoặc telemetry.

Ví dụ khi UI chạy ở root path:

```text
https://tracing.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736
```

Ví dụ khi deployment có base path được hỗ trợ và cấu hình nhất quán:

```text
https://observability.example.com/jaeger/trace/4bf92f3577b34da6a3ce929d0e0e4736
```

Đường dẫn thứ hai chỉ đúng nếu Jaeger UI ở phiên bản triển khai hỗ trợ base path tương ứng và proxy đã rewrite cả UI route, API route lẫn static assets đúng cách. Không giả định rằng thêm `/jaeger` vào đầu URL là đủ.

## 2. Vì sao nên dùng hostname canonical?

Không chia sẻ URL nội bộ như `http://jaeger-query.observability.svc:16686/trace/...` hoặc địa chỉ Pod/NodePort. Các địa chỉ đó có thể chỉ hoạt động trong cluster, thay đổi khi triển khai lại hoặc không phân giải được từ máy người nhận.

Hãy chọn một hostname ổn định, được DNS và TLS quản lý, rồi định tuyến đến Query service qua ingress hoặc gateway. Ví dụ:

| Thành phần | Giá trị ví dụ | Vai trò |
|---|---|---|
| Public DNS | `tracing.example.com` | Địa chỉ được chia sẻ với người dùng |
| Ingress/Gateway | HTTPS listener trên 443 | TLS, auth, policy và routing |
| Kubernetes Service | `jaeger-query.observability.svc` | Endpoint nội bộ của Jaeger Query |
| Jaeger Query | Port HTTP được cấu hình, thường là 16686 trong deployment phổ biến | Phục vụ UI và Query API |

DNS có thể trỏ đến load balancer của ingress; người dùng không cần biết Pod nào đang phục vụ request. Khi thay đổi cluster hoặc số replica, chỉ cần giữ hostname và route public ổn định.

Nếu có nhiều môi trường, dùng hostname riêng như `tracing-staging.example.com` và `tracing.example.com`. Không tạo một URL chung rồi dựa vào query parameter tùy ý để chuyển giữa môi trường production và staging; tách origin giúp tránh chia sẻ nhầm dữ liệu.

## 3. Reverse proxy cần chuyển tiếp những route nào?

Jaeger UI không chỉ tải route `/trace/<trace-id>`. Trang giao diện còn gọi Query API, thường dưới `/api/*`, và tải các tài nguyên frontend như JavaScript, CSS, font hoặc icon. Một proxy chỉ chuyển route `/trace/*` có thể mở trang ban đầu nhưng UI không tải được dữ liệu trace hoặc asset.

Ở cấu hình host root đơn giản, chuyển tiếp toàn bộ request path đến Jaeger Query:

```text
Browser
  |
  | https://tracing.example.com/trace/<trace-id>
  | https://tracing.example.com/api/...
  | https://tracing.example.com/static/...
  v
Ingress / Reverse proxy
  |
  | giữ path và query string
  v
Jaeger Query Service
```

Nếu có route khác trên cùng host, cấu hình location/path cụ thể cho Jaeger và tránh để route catch-all của ứng dụng khác chiếm `/trace`, `/api` hoặc static assets. Kiểm tra cả request HTML, API và asset trong browser developer tools hoặc access log của gateway.

## 4. Ví dụ Nginx reverse proxy ở root path

Đây là cách triển khai thường dễ vận hành nhất: dành một hostname cho Jaeger và proxy nguyên path đến Query service.

```nginx
server {
    listen 443 ssl;
    server_name tracing.example.com;

    ssl_certificate     /etc/nginx/tls/tls.crt;
    ssl_certificate_key /etc/nginx/tls/tls.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        # Không thêm URI sau upstream để giữ nguyên request path.
        proxy_pass http://jaeger-query.observability.svc:16686;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Real-IP $remote_addr;

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
}
```

Trong ví dụ, request `/trace/<id>` đến upstream dưới cùng path; `/api/...` và static asset cũng được chuyển tiếp. Các header `X-Forwarded-*` cung cấp thông tin origin bên ngoài cho upstream hoặc log. Chỉ tin các header này khi chúng được proxy đáng tin cậy ghi đè; không để client trực tiếp cung cấp giá trị giả rồi dùng làm cơ sở tạo link hoặc audit.

Ví dụ trên chưa thêm authentication. Nếu Jaeger UI/API cần đăng nhập, thêm OIDC/auth gateway hoặc cơ chế phù hợp trước khi public. Đồng thời giới hạn network để người dùng không thể truy cập trực tiếp Query service và bỏ qua proxy.

## 5. Cấu hình Kubernetes Ingress ở root path

Với hostname riêng, Ingress có thể định tuyến toàn bộ `/` đến Jaeger Query Service mà không rewrite path:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger
  namespace: observability
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - tracing.example.com
      secretName: tracing-tls
  rules:
    - host: tracing.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: jaeger-query
                port:
                  number: 16686
```

Service name, port, ingress class và TLS Secret phải khớp deployment. Nếu Jaeger Query lắng nghe port khác, sửa cả Service và Ingress. Ingress này chỉ minh họa routing và TLS; authentication, authorization, rate limit và network policy cần cấu hình theo controller hoặc gateway đang dùng.

Với Ingress root path, trace link được chia sẻ theo dạng:

```text
https://tracing.example.com/trace/<trace-id>
```

Đây là lựa chọn ít phụ thuộc vào khả năng base path của frontend. Nếu tổ chức cần nhiều ứng dụng dùng chung một hostname, cân nhắc host riêng hoặc xác minh hỗ trợ subpath của đúng Jaeger UI release trước khi áp dụng rewrite.

## 6. Triển khai dưới subpath cần đồng bộ frontend và proxy

Một số tổ chức muốn Jaeger nằm dưới URL như `https://tools.example.com/observability/jaeger/`. Việc này phức tạp hơn host riêng vì frontend có thể phát sinh các URL tuyệt đối như `/api/...` hoặc `/static/...`. Nếu proxy chỉ loại prefix ở request HTML nhưng không xử lý API/asset, trang có thể hiện khung UI nhưng không tải được trace.

Trước khi chọn subpath, kiểm tra trong đúng Jaeger v2 release:

1. UI có tùy chọn base path hoặc public path hay không.
2. Query API có được frontend gọi dưới prefix hay vẫn gọi từ root `/api`.
3. Static asset URL được sinh tương đối hay tuyệt đối.
4. Redirect, deep link `/trace/<id>` và route fallback của SPA có giữ prefix không.
5. Proxy có thể rewrite request và response location/header mà không làm hỏng route khác không.

Nếu UI không hỗ trợ base path đầy đủ, dùng hostname riêng là giải pháp an toàn hơn. Không tuyên bố subpath hoạt động chỉ vì `curl` đến `/observability/trace/<id>` trả HTML 200; cần mở UI thực tế, tải trace và kiểm tra toàn bộ request network.

### Ví dụ rewrite path với Nginx Ingress

Một cấu hình regex rewrite có thể bỏ prefix `/jaeger` trước khi gửi đến upstream:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger-subpath
  namespace: observability
  annotations:
    nginx.ingress.kubernetes.io/use-regex: "true"
    nginx.ingress.kubernetes.io/rewrite-target: /$2
spec:
  ingressClassName: nginx
  rules:
    - host: tools.example.com
      http:
        paths:
          - path: /jaeger(/|$)(.*)
            pathType: ImplementationSpecific
            backend:
              service:
                name: jaeger-query
                port:
                  number: 16686
```

Đây chỉ là ví dụ rewrite request path ở ingress-nginx. Nó không tự sửa các URL tuyệt đối mà HTML/JavaScript của UI tạo ra, cũng không tự cấu hình base path trong Jaeger. Cần kiểm tra tài liệu Jaeger UI và ingress controller version; nếu frontend không thể chạy dưới prefix, không dùng cấu hình này cho production.

## 7. Forwarded headers và URL bên ngoài

Khi TLS kết thúc tại ingress, kết nối từ ingress đến Query có thể là HTTP nội bộ. Upstream vì thế có thể nhìn thấy scheme là `http`, dù người dùng truy cập `https`. Forwarded headers giúp các thành phần nhận biết origin bên ngoài:

| Header | Ý nghĩa | Lưu ý |
|---|---|---|
| `Host` | Host được client yêu cầu | Proxy có thể giữ host public hoặc đặt upstream host tùy ứng dụng |
| `X-Forwarded-Host` | Host bên ngoài trước proxy | Chỉ tin từ proxy đã xác thực |
| `X-Forwarded-Proto` | Scheme bên ngoài, thường `https` | Proxy cần ghi đè giá trị do client gửi |
| `X-Forwarded-Port` | Port public | Hữu ích khi origin có port không mặc định |
| `X-Forwarded-For` | Chuỗi địa chỉ client/proxy | Cần cấu hình trusted proxy hops để tránh spoofing |
| `X-Real-IP` | Địa chỉ client theo proxy | Phụ thuộc cấu hình proxy và load balancer |

Không phải mọi Jaeger Query release đều dùng các header này để tự sinh trace URL. Dù vậy, cấu hình chúng nhất quán giúp redirect, logging và các thành phần đứng sau proxy hiểu đúng request origin khi có hỗ trợ. URL chia sẻ nên được tạo từ public origin đã quy định, không lấy host tùy ý từ header không đáng tin.

## 8. Tạo và kiểm tra deep link theo Trace ID

Trace ID có thể được lấy từ Jaeger UI, log ứng dụng hoặc OpenTelemetry context. Khi tạo link:

1. Lấy Trace ID chính xác từ nguồn đáng tin cậy.
2. Dùng public scheme và hostname canonical.
3. Ghép route UI của phiên bản đang chạy, thường là `/trace/<trace-id>`.
4. Nếu có base path, thêm prefix đã được cấu hình và kiểm chứng.
5. Không thêm access token, session cookie hoặc credential vào URL.
6. Mở link trong cửa sổ trình duyệt mới hoặc môi trường người nhận để xác nhận.

Ví dụ:

```bash
TRACE_ID="4bf92f3577b34da6a3ce929d0e0e4736"
TRACE_URL="https://tracing.example.com/trace/${TRACE_ID}"
printf '%s\n' "$TRACE_URL"
```

Trace ID thường được biểu diễn bằng chuỗi hex; độ dài phụ thuộc định dạng ID được instrumentation sử dụng. Không tự cắt bớt hoặc thêm dấu phân cách. Nếu nguồn log đưa Trace ID có prefix, dấu ngoặc hoặc whitespace, chuẩn hóa theo định dạng mà Jaeger UI/API mong đợi trước khi tạo URL.

Đường dẫn UI và endpoint API có mục đích khác nhau:

- UI deep link: `/trace/<trace-id>` mở trang giao diện có waterfall và metadata.
- Query API: `/api/traces/<trace-id>` trả dữ liệu trace cho client lập trình.

Khi gửi cho con người để điều tra, ưu tiên UI deep link. Khi viết integration hoặc script, dùng API theo schema/version và xử lý JSON response.

## 9. Link ổn định không có nghĩa dữ liệu được lưu vĩnh viễn

Một URL có hostname và route ổn định vẫn có thể không mở được trace sau một thời gian. Các nguyên nhân phổ biến:

- Trace đã hết retention và bị xóa khỏi storage.
- Trace chưa được ingest đầy đủ hoặc một phần span bị sampling/drop.
- Người nhận không có quyền truy cập môi trường hoặc tenant chứa trace.
- Trace ID được sao chép sai hoặc thuộc môi trường khác.
- Storage backend, index hoặc tenant routing đã thay đổi.
- Jaeger UI được nâng cấp và route public thay đổi.

Do đó, trace link nên đi kèm timestamp sự cố, service/operation và môi trường. Nếu incident cần bằng chứng lâu dài, tuân thủ retention/archival policy và lưu thêm thông tin sự kiện trong hệ thống quản lý incident. Không giả định URL có thể thay thế việc lưu trữ trace.

## 10. Bảo vệ link và dữ liệu trace khi chia sẻ

Trace URL không nhất thiết chứa secret, nhưng người mở link có thể xem dữ liệu nhạy cảm nếu họ được xác thực. Một link được đăng trong ticket công khai, chat ngoài tổ chức hoặc email gửi nhầm có thể tiết lộ topology và metadata nội bộ.

Thực hành an toàn:

- Chỉ chia sẻ qua hệ thống có kiểm soát quyền truy cập.
- Yêu cầu người nhận đăng nhập qua identity provider hoặc VPN theo chính sách.
- Không nhúng bearer token, API key, cookie hoặc username/password trong URL.
- Không dùng query parameter để mang tenant identity nếu client có thể tự sửa.
- Redact PII, token và dữ liệu nghiệp vụ nhạy cảm ngay từ instrumentation/Collector.
- Dùng authorization policy ở gateway/backend, không xem URL khó đoán là biện pháp bảo mật.
- Xem xét access log của ingress; trace ID có thể là dữ liệu liên kết đến incident nhạy cảm.

Nếu dùng multi-tenancy, gateway phải xác định tenant từ danh tính đã xác thực hoặc policy đáng tin cậy. Một header `X-Tenant-ID` do trình duyệt tự gửi không đủ để cách ly dữ liệu. Đảm bảo tenant context được áp dụng nhất quán cho UI, Query API và storage.

## 11. Nhiều replica Query và tính nhất quán của link

Có thể chạy nhiều Jaeger Query replica sau load balancer để phục vụ UI/API, miễn là các replica có cấu hình tương thích và truy cập cùng trace storage/tenant scope. Một trace link không nên phụ thuộc vào session của một Pod cụ thể.

Kiểm tra:

- Mọi Query replica dùng cùng backend và cùng index/prefix cần thiết.
- Các replica có cùng UI config, base path và phiên bản tương thích.
- Load balancer chuyển request `/trace/<id>`, `/api/*` và asset đến cùng dịch vụ Query.
- Không có replica trỏ sang storage staging trong khi replica khác trỏ production.
- Authentication/authorization policy giống nhau trên mọi đường vào.
- Không dùng sticky session để che giấu cấu hình storage không đồng nhất.

Nếu mỗi tenant hoặc môi trường có backend riêng, cần routing rõ ràng ở gateway. Trace ID tự nó không xác định tenant hoặc môi trường; link nên mang origin hoặc route đã được tổ chức quy định cho đúng phạm vi.

## 12. Cache, redirect và URL normalization

Proxy có thể cache static assets, nhưng không nên cache trace response hoặc Search API một cách rộng rãi nếu chưa đánh giá freshness, authorization và tenant isolation. Cache dùng chung có thể khiến người dùng nhận dữ liệu của tenant khác nếu cache key không bao gồm identity/tenant phù hợp.

Các quy tắc route cần nhất quán:

- Chuẩn hóa slash cuối ở host/base path nhưng không làm thay đổi Trace ID.
- Không redirect từ HTTPS về HTTP.
- Nếu redirect sang canonical hostname, giữ nguyên path và query string hợp lệ.
- Tránh rewrite `/trace/<id>` thành route của ứng dụng khác.
- Đảm bảo query string được giữ nguyên khi proxy chuyển API Search.
- Không đưa token hoặc session identifier vào query string để tránh lưu trong lịch sử và log.

Nếu dùng CDN hoặc cache layer, đặt policy `no-store` hoặc cache riêng theo endpoint/identity cho dữ liệu trace nhạy cảm; chỉ cache asset tĩnh có version/hash rõ ràng. Kiểm tra response header thực tế thay vì dựa vào cấu hình mặc định.

## 13. Kiểm thử link qua proxy hoặc ingress

Một trace link chỉ được coi là hoạt động khi người nhận có thể mở trang, tải trace và truy cập các API cần thiết. Kiểm tra theo thứ tự:

1. DNS public resolve đến load balancer/ingress đúng.
2. TLS certificate hợp lệ với hostname canonical.
3. Request `/` trả UI HTML hoặc redirect đúng.
4. Request `/trace/<trace-id>` trả trang UI và không bị route khác chiếm.
5. Các request static asset tải thành công, không trả 404/redirect sai.
6. Các request `/api/*` trả response từ Jaeger Query.
7. Trace ID thử nghiệm tồn tại trong storage và hiển thị đủ span.
8. Người dùng chưa đăng nhập bị chặn theo policy; người có quyền mở được trace.
9. Không có request nào đi vòng qua gateway đến Query service.
10. Link hoạt động từ mạng/thiết bị mà người nhận dự kiến sử dụng.

Có thể kiểm tra nhanh response header:

```bash
curl -I https://tracing.example.com/
curl -I https://tracing.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736
curl -I https://tracing.example.com/api/services
```

Các lệnh trên chỉ kiểm tra kết nối/HTTP headers. API có thể yêu cầu authentication và trả 401/403 là hành vi đúng. Muốn xác nhận trace thực sự tải được, cần gọi bằng credential hợp lệ và mở UI trong browser để kiểm tra request `/api/traces/...` cùng các asset.

## 14. Chẩn đoán lỗi deep link

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Link mở hostname nội bộ | Chia sẻ URL lấy từ Pod/Service hoặc proxy không dùng canonical host | Tạo link từ public origin đã quy định |
| Trang chủ mở nhưng `/trace/<id>` 404 | Proxy route không chuyển tiếp trace path hoặc rewrite sai | Kiểm tra ingress path rule và upstream path |
| HTML tải được nhưng UI trắng | Static asset path/base path sai hoặc asset bị 404 | Kiểm tra browser network, frontend base path và proxy rewrite |
| UI mở nhưng trace không tải | `/api/*` không được proxy, auth header/cookie không được chuyển tiếp hoặc Query lỗi | Kiểm tra API request, gateway log và Query log |
| Redirect sang HTTP hoặc hostname nội bộ | Forwarded headers/origin config không đúng | Ghi đè `Host`/`X-Forwarded-Proto` tại proxy và kiểm tra redirect |
| Link hoạt động từ cluster nhưng không từ laptop | DNS/VPN/firewall hoặc ingress allowlist | Kiểm tra public DNS và network policy theo người nhận |
| Trace ID hợp lệ nhưng không tìm thấy | Hết retention, sai tenant/môi trường hoặc trace chưa được ghi | Kiểm tra storage, thời gian và tenant context |
| Một số replica trả trace, replica khác không | Query replicas trỏ đến backend/index khác nhau | Đồng bộ cấu hình và storage reference |
| Subpath tải UI nhưng API gọi root `/api` | Frontend không hỗ trợ base path hoặc proxy chưa xử lý API root | Dùng host riêng hoặc cấu hình base path được hỗ trợ |
| Người nhận có link nhưng bị 401/403 | Chưa đăng nhập hoặc không có quyền | Cấp quyền qua quy trình identity/access, không nhúng token vào URL |

## 15. Bài thực hành: chia sẻ trace link qua Ingress

Thực hiện trong môi trường staging:

1. Triển khai Jaeger v2 với Query Service nội bộ và một trace thử nghiệm đã được ghi vào storage.
2. Ghi lại Trace ID từ Jaeger UI hoặc log của ứng dụng.
3. Tạo DNS hostname `tracing-staging.example.com` trỏ đến ingress load balancer.
4. Cấu hình TLS Secret và Ingress host riêng, path `/` chuyển tiếp đến `jaeger-query` Service.
5. Bật authentication tại ingress/gateway và giới hạn network truy cập trực tiếp Query.
6. Mở `https://tracing-staging.example.com/trace/<trace-id>` từ trình duyệt của người dùng thử nghiệm.
7. Kiểm tra UI, static assets và API `/api/*` trong browser network panel.
8. Thử link từ một user không có quyền và xác nhận bị chặn.
9. Thử truy cập từ mạng bên ngoài phạm vi được phép và xác nhận network policy hoạt động.
10. Lưu link vào ticket staging cùng timestamp, service và môi trường; xác nhận người khác trong nhóm mở được sau khi đăng nhập.
11. Nếu thử subpath, kiểm tra riêng base path của UI và mọi route API/asset trước khi công bố.

Kết quả đạt yêu cầu khi link dùng public hostname ổn định, route trace mở đúng dữ liệu, UI tải được API/assets, TLS và authentication hoạt động, đồng thời người không có quyền không thể truy cập trace. Ghi nhận rõ link phụ thuộc retention và quyền truy cập của môi trường.

## 16. Checklist production

- [ ] Có hostname canonical được quản lý qua DNS và TLS.
- [ ] Trace link dùng public origin, không dùng Pod IP, ClusterIP hoặc hostname nội bộ.
- [ ] Proxy/Ingress chuyển tiếp nguyên route `/trace/<trace-id>`.
- [ ] UI static assets và `/api/*` cùng được route đúng.
- [ ] Nếu dùng subpath, Jaeger UI release hỗ trợ base path và đã kiểm thử toàn bộ route.
- [ ] `Host` và `X-Forwarded-*` được proxy đáng tin cậy ghi đè.
- [ ] TLS certificate hợp lệ; không redirect HTTPS về HTTP.
- [ ] Authentication/authorization bảo vệ UI và API.
- [ ] Query service không thể bị truy cập vòng qua gateway.
- [ ] Multi-tenant routing lấy tenant từ identity/policy đáng tin cậy.
- [ ] Nhiều Query replica dùng cùng storage và cấu hình tương thích.
- [ ] Cache không làm lộ trace giữa user/tenant.
- [ ] URL không chứa bearer token, password hoặc session secret.
- [ ] Có kiểm tra link từ mạng và thiết bị của người nhận.
- [ ] Tài liệu chia sẻ ghi kèm môi trường, thời điểm và service liên quan.
- [ ] Người dùng hiểu link chỉ tồn tại hữu ích trong thời gian trace còn trong retention và họ còn quyền truy cập.

Đường dẫn trace ổn định cần một public hostname có quản lý, route UI được proxy bảo toàn và các API/static assets hoạt động cùng origin. Dùng host riêng với path root thường đơn giản hơn subpath; nếu dùng prefix, phải xác minh Jaeger UI hỗ trợ base path và kiểm thử mọi request frontend. Link chỉ là con đường đến dữ liệu: authentication, authorization, tenant routing và retention vẫn quyết định ai mở được trace và trong bao lâu. Không đưa credential vào URL; hãy để gateway kiểm soát truy cập và chia sẻ canonical deep link cùng ngữ cảnh incident.

## Tài liệu tham khảo

- [Jaeger v2 - APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2 - Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Kubernetes - Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)
- [NGINX - Reverse proxy](https://docs.nginx.com/nginx/admin-guide/web-server/reverse-proxy/)
- [Kubernetes - Services and networking](https://kubernetes.io/docs/concepts/services-networking/)

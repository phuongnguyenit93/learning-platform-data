# Dùng reverse proxy hoặc cổng xác thực và ngăn truy cập đi vòng

Jaeger v2 Query service cung cấp giao diện web và API để tìm kiếm, xem chi tiết trace, liệt kê service và phân tích quan hệ giữa các service. Dữ liệu trace có thể chứa URL, thông tin người dùng, SQL, exception, tên hệ thống nội bộ và thuộc tính nghiệp vụ. Vì vậy, không nên mở trực tiếp Query endpoint cho mọi client trong cluster hoặc Internet.

Một mô hình phổ biến là đặt reverse proxy, ingress hoặc API gateway trước Jaeger Query. Gateway xác thực người dùng/service, kiểm tra quyền, áp dụng rate limit và chuyển tiếp request đến Query. Tuy nhiên, gateway chỉ có tác dụng khi mọi đường truy cập đến Query đều đi qua nó. Nếu Query vẫn được mở qua một LoadBalancer, NodePort, Pod IP hoặc một Ingress khác không có xác thực, client có thể bỏ qua gateway và truy cập thẳng dữ liệu.

Mục tiêu của bài này là xây dựng một ranh giới truy cập có thể kiểm chứng: Query chỉ nhận traffic từ gateway được tin cậy; gateway xác thực và phân quyền trước khi chuyển tiếp; các đường truy cập thay thế bị loại bỏ hoặc kiểm soát bằng network policy, firewall và Kubernetes RBAC.

## 1. Phân biệt authentication, authorization và network isolation

Ba lớp này bổ sung cho nhau:

| Lớp | Câu hỏi | Ví dụ kiểm soát |
|---|---|---|
| Authentication | Client là ai? | OIDC login, bearer token, mTLS client certificate |
| Authorization | Danh tính đó được phép xem dữ liệu nào? | Role/scope, policy theo team hoặc tenant, quyền truy cập môi trường |
| Network isolation | Client có thể kết nối đến Query hay không? | ClusterIP, NetworkPolicy, firewall, security group, private load balancer |

TLS server xác thực server và mã hóa đường truyền; nó không tự quyết định người dùng được xem trace nào. NetworkPolicy có thể chặn một Pod kết nối Query nhưng không xác định user đang ngồi sau Pod đó. Gateway có thể xác thực user nhưng không bảo vệ được Query nếu một đường mạng khác vẫn mở.

Jaeger Query chủ yếu cung cấp API truy vấn. Không mặc định rằng mọi bản Jaeger v2 đều có user login, RBAC hoặc tenant isolation tích hợp. Trong nhiều kiến trúc, reverse proxy/API gateway đảm nhận authentication và authorization. Hãy xác minh khả năng bảo mật của đúng Jaeger release và các extension đang bật trước khi dựa vào cơ chế native.

## 2. Kiến trúc truy cập qua gateway

Mô hình tham khảo:

```text
Người dùng / automation
          |
          | HTTPS + OIDC / bearer token
          v
   DNS public hoặc private
          |
          v
    Ingress / API Gateway
    - xác minh danh tính
    - kiểm tra quyền
    - rate limit / audit
    - chuẩn hóa header
          |
          | chỉ gateway được phép kết nối
          v
  jaeger-query.observability.svc
          |
          v
       Jaeger Query
          |
          v
       Trace storage

Pod ứng dụng hoặc client không được phép
          |
          X  không có đường trực tiếp đến Query
```

Gateway công bố hostname người dùng truy cập, ví dụ `tracing.example.com`. Jaeger Query nằm trong mạng nội bộ, được công bố bằng Service `ClusterIP`. NetworkPolicy chỉ cho phép gateway kết nối đến port Query; các nguồn khác bị từ chối. Không tạo NodePort hoặc public LoadBalancer cho Query nếu không có một lớp kiểm soát tương đương.

Trong mô hình này, UI, deep link `/trace/<trace-id>` và Query API `/api/*` đều phải đi qua cùng gateway. Không bảo vệ trang HTML nhưng để API mở trực tiếp; người dùng có thể gọi API mà không cần giao diện.

## 3. Đặt Jaeger Query sau reverse proxy

Jaeger Query thường lắng nghe HTTP trên port `16686` trong cấu hình phổ biến. Port thực tế phụ thuộc file cấu hình và Jaeger v2 release đang chạy. Reverse proxy nhận HTTPS ở phía client rồi chuyển tiếp request đến Query service nội bộ.

Một ví dụ Nginx dùng `auth_request` để gọi dịch vụ xác thực bên ngoài:

```nginx
server {
    listen 443 ssl;
    server_name tracing.example.com;

    ssl_certificate     /etc/nginx/tls/tls.crt;
    ssl_certificate_key /etc/nginx/tls/tls.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    # Endpoint nội bộ để Nginx hỏi auth service.
    location = /_auth {
        internal;
        proxy_pass http://oauth2-proxy.auth.svc.cluster.local/oauth2/auth;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
        proxy_set_header X-Original-URL $scheme://$http_host$request_uri;
        proxy_set_header X-Original-Method $request_method;
        proxy_set_header Cookie $http_cookie;
    }

    # Bảo vệ toàn bộ UI, API và static assets.
    location / {
        auth_request /_auth;
        auth_request_set $authenticated_user $upstream_http_x_auth_request_user;

        proxy_pass http://jaeger-query.observability.svc.cluster.local:16686;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Real-IP $remote_addr;

        # Ghi đè header do client gửi bằng giá trị auth service đã xác minh.
        proxy_set_header X-Authenticated-User $authenticated_user;

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
}
```

Đây là ví dụ minh họa; endpoint `/oauth2/auth` và response header `X-Auth-Request-User` phải khớp cấu hình auth service thực tế. Với Nginx `auth_request`, response 2xx cho phép request đi tiếp; 401/403 từ auth subrequest sẽ chặn request. Cơ chế redirect đăng nhập có thể cần `error_page` hoặc cấu hình riêng theo sản phẩm xác thực.

Directive `internal` ngăn client gọi trực tiếp location `/_auth` như một route thông thường. `location /` áp dụng xác thực cho cả trang UI, API và static assets. Không đặt một `location /api/` riêng không có `auth_request`, vì điều đó tạo đường vòng cho Query API.

Ví dụ không cấu hình authorization policy cụ thể bên trong Nginx. Auth service phải xác minh user/group/scope và quyết định ai được truy cập Jaeger. Header `X-Authenticated-User` chỉ là metadata do gateway tạo; Jaeger Query không tự động thực thi RBAC dựa trên header này trừ khi có extension hoặc lớp policy được cấu hình rõ ràng. Nếu không có authorization theo từng tenant ở Query/storage, mọi user qua gateway có thể đang nhìn cùng một tập trace.

## 4. Cấu hình Ingress với external authentication

Với ingress-nginx, có thể dùng annotation external auth để xác minh request trước khi proxy đến Query. Ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: jaeger-query
  namespace: observability
  annotations:
    nginx.ingress.kubernetes.io/auth-url: "http://oauth2-proxy.auth.svc.cluster.local/oauth2/auth"
    nginx.ingress.kubernetes.io/auth-signin: "https://$host/oauth2/start?rd=$escaped_request_uri"
    nginx.ingress.kubernetes.io/proxy-connect-timeout: "3"
    nginx.ingress.kubernetes.io/proxy-read-timeout: "30"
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

Các annotation trên đặc thù ingress-nginx, không phải thuộc tính Ingress chuẩn và không áp dụng cho mọi controller. Cần triển khai route `/oauth2/*` riêng đến auth proxy để login/sign-in hoạt động; route này không được gắn lại policy khiến auth service tự gọi vòng lặp. Xác minh cách controller xử lý cookie, redirect, auth response và forwarded headers theo phiên bản đang dùng.

Ingress chỉ là một điểm vào. Nó không tự ngăn truy cập trực tiếp đến Service `jaeger-query` từ Pod khác. Phải kết hợp Service private và NetworkPolicy hoặc cơ chế network authorization tương đương.

## 5. Tạo Query Service chỉ dùng nội bộ

Kubernetes Service cho Query nên dùng `ClusterIP`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-query
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: jaeger
  ports:
    - name: query-http
      port: 16686
      targetPort: 16686
      protocol: TCP
```

Selector `app: jaeger` chỉ là ví dụ; phải khớp label của Pod đang chạy Query. Nếu Query được tách thành Deployment riêng, dùng selector riêng như `app: jaeger-query`. Kiểm tra EndpointSlice để xác nhận Service chỉ trỏ đến các Pod đúng vai trò.

Không cấu hình `type: NodePort` hoặc `type: LoadBalancer` cho Query nếu gateway là đường vào duy nhất. Nếu Service đã từng có loại public, đổi về `ClusterIP` chưa chắc xóa ngay mọi tài nguyên cloud cũ trong mọi môi trường; kiểm tra load balancer, firewall rule, DNS và tài nguyên do cloud controller tạo.

Không dùng `externalIPs`, `hostPort` hoặc `hostNetwork` để vô tình tạo thêm đường truy cập. Hạn chế quyền tạo Service/Ingress trong namespace observability bằng Kubernetes RBAC và admission policy nếu tổ chức có cơ chế đó.

## 6. NetworkPolicy chỉ cho gateway truy cập Query

Service `ClusterIP` cung cấp địa chỉ nội bộ nhưng Pod khác trong cluster vẫn có thể kết nối nếu network policy không chặn. Với CNI hỗ trợ Kubernetes NetworkPolicy, có thể chọn Pod Query và chỉ cho phép ingress controller truy cập port Query:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-ingress-to-jaeger-query
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: jaeger-query
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-nginx
          podSelector:
            matchLabels:
              app.kubernetes.io/component: controller
      ports:
        - protocol: TCP
          port: 16686
```

Policy này minh họa cách chọn controller Pod trong namespace `ingress-nginx`; labels thực tế của ingress controller có thể khác. `namespaceSelector` và `podSelector` trong cùng một phần tử `from` được kết hợp theo phép AND. Nếu controller chạy ở namespace hoặc label khác, thay bằng giá trị thực tế.

Khi policy ingress được áp dụng, cần kiểm tra cả traffic health probe, metrics scrape và service mesh sidecar nếu có. NetworkPolicy không tự động hiểu khái niệm “Ingress đã xác thực”; nó chỉ thấy nguồn network/Pod. Một số CNI hoặc ingress controller dùng host networking/SNAT có thể làm địa chỉ nguồn mà Query nhìn thấy khác với Pod IP dự kiến. Kiểm tra packet path và test thực tế trước khi áp dụng production.

NetworkPolicy cũng không thay thế authorization tại gateway. Nó giới hạn nguồn kết nối đến Query ở mức workload, trong khi gateway vẫn cần xác minh user và quyền của từng request.

## 7. Loại bỏ các đường truy cập đi vòng

Một gateway chỉ bảo vệ được Query khi không còn đường vào khác. Rà soát các khả năng sau:

| Đường truy cập | Vì sao có thể bypass | Biện pháp kiểm soát |
|---|---|---|
| NodePort | Mở port trên địa chỉ node, có thể đi vòng Ingress | Không dùng NodePort cho Query; kiểm tra firewall và Service cũ |
| LoadBalancer | Tạo địa chỉ public/internal riêng trỏ trực tiếp đến Query | Dùng ClusterIP; rà soát cloud LB và security group |
| Pod IP | Pod khác có thể gọi trực tiếp IP Query nếu network cho phép | NetworkPolicy, CNI policy và không chia sẻ Pod network ngoài nhu cầu |
| ClusterIP DNS | Bất kỳ Pod nào trong cluster có network path đều có thể thử kết nối | NetworkPolicy chỉ cho gateway và nguồn vận hành được phê duyệt |
| Ingress/Gateway thứ hai | Có route cùng backend nhưng thiếu auth hoặc policy yếu hơn | Liệt kê toàn bộ Ingress/Gateway và kiểm tra mọi host/path |
| HostPort/hostNetwork | Mở listener trực tiếp trên node network | Tránh dùng cho Query; kiểm tra Pod spec và firewall |
| `kubectl port-forward` | Người có quyền Kubernetes có thể tạo tunnel đến Service/Pod | Giới hạn RBAC `pods/portforward`, `pods/exec` và quyền truy cập namespace |
| Service mesh route | VirtualService/Gateway hoặc policy khác có thể mở thêm đường | Rà soát mesh routes, AuthorizationPolicy và PeerAuthentication |
| Debug Pod/ephemeral container | Người có quyền tạo workload/debug có thể truy cập mạng nội bộ | Giới hạn RBAC, admission policy và audit thao tác debug |

Không thể ngăn mọi quản trị viên cluster có quyền cao truy cập dữ liệu nếu họ có quyền tạo Pod, exec hoặc port-forward. Đây là ranh giới đặc quyền của Kubernetes. Nếu cần kiểm soát cả administrator, cần quy trình break-glass, audit, separation of duties và quản trị cluster phù hợp.

## 8. Bảo vệ Kubernetes RBAC và thao tác port-forward

Một user có quyền `create` trên subresource `pods/portforward` có thể mở tunnel đến Pod hoặc Service mà không đi qua public Ingress. Tương tự, quyền tạo Pod trong namespace có thể cho phép chạy một workload debug gọi đến Query ClusterIP.

Vì vậy:

- Không cấp `cluster-admin` cho người chỉ cần xem trace.
- Chỉ nhóm platform/on-call được phép truy cập namespace observability theo nhu cầu.
- Hạn chế `create` trên `pods/portforward`, `pods/exec`, `pods/attach` và quyền tạo Pod/Deployment trong namespace.
- Audit thao tác port-forward và exec nếu nền tảng hỗ trợ.
- Tách role đọc Jaeger UI khỏi role quản trị Kubernetes.
- Dùng break-glass role có thời hạn và ghi nhận lý do khi cần truy cập trực tiếp.

Kubernetes RBAC không phân quyền nội dung trace trong Jaeger. Nó kiểm soát ai được thao tác tài nguyên cluster. User có quyền xem trace nên được đi qua identity/auth policy của gateway, không cần được cấp quyền Kubernetes.

## 9. Chuẩn hóa header và danh tính qua proxy

Gateway có thể chuyển tiếp header để downstream log hoặc policy engine biết user đã xác thực. Nhưng header identity chỉ đáng tin khi gateway xóa giá trị client gửi và ghi lại từ kết quả xác thực.

Ví dụ các header thường dùng:

| Header | Cách dùng | Quy tắc |
|---|---|---|
| `X-Authenticated-User` | User ID đã xác minh | Gateway phải ghi đè giá trị từ client |
| `X-Authenticated-Groups` | Nhóm/role đã xác minh | Không lấy trực tiếp từ header do browser gửi |
| `X-Forwarded-Proto` | Scheme bên ngoài | Proxy tin cậy ghi `https` sau TLS termination |
| `X-Forwarded-Host` | Host public | Proxy ghi đè theo host đã nhận và xác thực |
| `X-Forwarded-For` | Chuỗi địa chỉ client/proxy | Cấu hình trusted proxy hops để tránh spoofing |

Không chuyển tiếp bearer token đến Jaeger Query nếu Query không cần token đó. Không ghi token/cookie vào access log. Nếu có tenant context, chỉ lấy tenant từ identity hoặc policy đáng tin cậy; không tin `X-Tenant-ID` tùy ý do client tự gửi.

Quan trọng: chuyển `X-Authenticated-User` đến Query không tự tạo authorization. Nếu Jaeger không thực thi policy dựa trên header, header chỉ có ích cho audit/logging. Authorization phải được thực hiện tại gateway hoặc một policy enforcement point thực sự.

## 10. TLS giữa gateway và Jaeger Query

TLS termination ở gateway bảo vệ đoạn client → gateway. Nếu gateway gọi Query qua HTTP, đoạn gateway → Query vẫn là plaintext trong mạng nội bộ. Mức chấp nhận được phụ thuộc trust boundary và hạ tầng.

Các lựa chọn:

- **HTTP nội bộ trong cluster:** chỉ cân nhắc khi network được cô lập, không có untrusted workload trong đường đi và policy được kiểm chứng.
- **TLS upstream:** gateway xác minh certificate của Query; cần trust CA và hostname/SAN chính xác.
- **mTLS upstream:** cả gateway và Query xác thực certificate của nhau; phù hợp với yêu cầu workload identity mạnh.
- **Service mesh mTLS:** mesh có thể mã hóa và xác thực workload traffic; cần đảm bảo policy mesh không mở đường truy cập khác.

Không tắt certificate verification để tránh lỗi handshake. Nếu dùng service mesh, hiểu rõ traffic từ ingress gateway đến Query có được mã hóa hay không, và policy có cho phép workload khác gọi Query trực tiếp hay không.

## 11. Bảo vệ mọi route của UI và Query API

Jaeger UI gọi nhiều endpoint. Gateway cần áp dụng auth cho ít nhất:

- Trang UI và route deep link `/trace/<trace-id>`.
- Query API dưới `/api/*`, gồm tìm trace và metadata.
- Static assets nếu chính sách yêu cầu toàn bộ UI phải đăng nhập.
- Các endpoint bổ sung mà Jaeger release/deployment expose.

Không chỉ bảo vệ `/` rồi để `/api/*` public. Cũng không tạo một Ingress riêng cho `/api` mà thiếu annotation auth. Khi dùng nhiều Ingress object cùng hostname, controller có thể hợp nhất route theo quy tắc riêng; phải kiểm tra cấu hình render cuối cùng, không chỉ từng YAML file riêng lẻ.

Các endpoint health/metrics có thể cần được scrape nội bộ. Nếu phải mở chúng, giới hạn nguồn truy cập riêng và không vô tình expose cùng policy public của UI. Không cho rằng endpoint không có giao diện HTML thì không chứa thông tin nhạy cảm.

## 12. Rate limit, audit và bảo vệ storage

Gateway nên áp dụng rate limit theo user/service identity, giới hạn concurrency và timeout cho truy vấn tốn tài nguyên. Điều này giảm khả năng một client gửi truy vấn time range quá rộng làm ảnh hưởng người dùng khác.

Ghi audit tối thiểu gồm:

- Danh tính đã xác thực hoặc service principal.
- Thời điểm, request ID, route và HTTP status.
- Nguồn truy cập theo trusted proxy chain.
- Policy/role được áp dụng nếu gateway cung cấp.
- Lý do từ chối ở mức không làm lộ token hoặc trace payload.

Không ghi bearer token, cookie, mật khẩu hoặc toàn bộ span attributes vào gateway log. Jaeger storage cũng cần credential riêng: gateway không nên dùng database credential, và Query chỉ có quyền cần thiết để đọc dữ liệu. Tách network và secret giữa gateway, Query và storage giúp giảm phạm vi khi một thành phần bị xâm nhập.

## 13. Kiểm thử negative path để chứng minh không bypass

Kiểm thử chỉ mở được UI qua gateway là chưa đủ. Cần chứng minh các đường truy cập khác bị từ chối.

| Phép thử | Kết quả mong đợi |
|---|---|
| Truy cập public hostname không có session/token | Gateway trả 401 hoặc chuyển đến login |
| Truy cập bằng token hợp lệ nhưng thiếu role | Gateway trả 403 |
| Truy cập public hostname có quyền | UI và API hoạt động |
| Gọi Query ClusterIP từ Pod ứng dụng không được phép | NetworkPolicy/CNI từ chối |
| Gọi Query Pod IP trực tiếp từ Pod không được phép | NetworkPolicy/CNI từ chối |
| Truy cập NodePort/LoadBalancer Query | Không có listener/đường public trực tiếp |
| Gọi route `/api/*` không xác thực | Bị gateway chặn như route UI |
| Gọi qua Ingress/Gateway thứ hai | Không tồn tại hoặc áp dụng cùng auth policy |
| User thường thử `kubectl port-forward` | Kubernetes RBAC từ chối |
| Truy cập bằng header `X-Authenticated-User` giả | Gateway không tin header do client cung cấp |

Thực hiện các phép thử mạng từ Pod/namespace được kiểm soát và môi trường staging trước. Không dùng thao tác phá hủy hoặc thay đổi firewall production để kiểm chứng.

## 14. Quy trình triển khai theo từng bước

1. Xác định các listener Query và UI đang expose trong Jaeger v2 deployment.
2. Tạo Query Service kiểu `ClusterIP`; loại bỏ NodePort/LoadBalancer/hostPort không cần thiết.
3. Triển khai gateway/Ingress với TLS và OIDC hoặc bearer token validation.
4. Bảo vệ toàn bộ UI, `/trace/*`, `/api/*` và các route liên quan.
5. Cấu hình authorization theo user/team/tenant tại policy enforcement point phù hợp.
6. Chuẩn hóa forwarded/identity headers; xóa header identity do client gửi.
7. Áp dụng NetworkPolicy chỉ cho gateway và nguồn vận hành được phê duyệt đến Query.
8. Giới hạn Kubernetes RBAC cho port-forward, exec và tạo Pod trong namespace observability.
9. Kiểm tra không còn Ingress, LoadBalancer, NodePort hoặc mesh route thay thế.
10. Kiểm tra TLS/mTLS upstream và quyền đọc storage của Query.
11. Bật rate limit, audit log và request ID.
12. Chạy cả positive tests và negative bypass tests trước khi công bố endpoint.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Gateway yêu cầu login nhưng Query vẫn truy cập trực tiếp được | Query Service hoặc Pod còn đường mạng khác | Kiểm tra Service type, NodePort/LB, NetworkPolicy, hostPort và ingress khác |
| Gateway trả 401 liên tục | Cookie/token sai, auth subrequest không đến được hoặc issuer/audience không khớp | Kiểm tra auth service logs, token claims, clock và cookie domain |
| User đăng nhập được nhưng không được phép xem trace | Authentication thành công nhưng authorization policy thiếu role/scope | Kiểm tra mapping user/group/tenant và policy enforcement |
| UI tải được nhưng `/api/*` trả 401/404 | Route API không dùng cùng auth hoặc rewrite sai | Kiểm tra Ingress location và controller config cuối cùng |
| NetworkPolicy chặn cả ingress controller | Namespace/pod labels sai hoặc source IP bị SNAT | Kiểm tra labels, CNI flow logs và source address thực tế |
| Health probe thất bại sau khi bật NetworkPolicy | Probe traffic từ node/kubelet bị chặn theo CNI | Xác minh probe path và bổ sung rule tối thiểu phù hợp |
| Port-forward vẫn truy cập được | Người dùng có quyền `pods/portforward` hoặc role quá rộng | Kiểm tra Kubernetes RBAC và audit log |
| Header user có thể bị giả mạo | Gateway không ghi đè header client hoặc Query tin header không được bảo vệ | Xóa header đầu vào, chỉ thêm identity sau xác thực và giới hạn network |
| Một hostname khác vẫn mở Query | DNS/Ingress/Gateway cũ hoặc cloud LB chưa bị xóa | Liệt kê toàn bộ DNS, Ingress, Gateway, Service và LB |
| Gateway 502/504 | Query không Ready, network policy chặn hoặc storage chậm | Kiểm tra EndpointSlice, gateway logs, Query logs và storage latency |

## 16. Bài thực hành: chặn đường truy cập trực tiếp đến Query

Thực hiện trong cluster staging có Jaeger v2:

1. Triển khai Jaeger Query với Service `ClusterIP` trên port đã xác minh.
2. Tạo Ingress host `tracing-staging.example.com` và cấu hình TLS.
3. Tích hợp auth proxy/OIDC để bảo vệ toàn bộ UI và Query API.
4. Xác nhận user chưa đăng nhập bị chặn, user được cấp quyền mở được trace thử nghiệm.
5. Tạo một Pod trong namespace ứng dụng và thử gọi Query ClusterIP; ghi nhận kết quả trước khi áp dụng NetworkPolicy.
6. Áp dụng NetworkPolicy chỉ cho ingress controller namespace/Pod truy cập port Query.
7. Thử lại từ Pod ứng dụng và từ Pod gateway; nguồn không được phép phải bị chặn, gateway vẫn hoạt động.
8. Kiểm tra Service không có NodePort/LoadBalancer và Pod không dùng hostPort/hostNetwork cho Query.
9. Dùng một user Kubernetes không có quyền `pods/portforward` thử tạo port-forward; thao tác phải bị RBAC từ chối.
10. Thử gửi header `X-Authenticated-User` giả; gateway phải ghi đè hoặc bỏ qua header đó.
11. Kiểm tra access log, audit log, NetworkPolicy/CNI flow logs và Query logs để đối chiếu đường request.

Kết quả đạt yêu cầu khi mọi request hợp lệ đi qua gateway, request thiếu credential/role bị chặn, Pod không được phép không kết nối trực tiếp đến Query, và user thông thường không thể tạo port-forward. Ghi rõ những nhóm quản trị vẫn có quyền break-glass và cơ chế audit tương ứng.

## 17. Checklist production

- [ ] Query service chỉ là `ClusterIP` hoặc endpoint private có kiểm soát tương đương.
- [ ] Không có NodePort, public LoadBalancer, external IP hoặc hostPort ngoài thiết kế.
- [ ] Tất cả UI, trace route và Query API đều đi qua gateway có auth.
- [ ] Authentication xác minh user/service bằng OIDC, token hoặc mTLS.
- [ ] Authorization kiểm tra role/scope/tenant thực sự, không chỉ xác thực login.
- [ ] Gateway xóa/ghi đè identity headers do client gửi.
- [ ] Jaeger Query không được giả định tự thực thi RBAC nếu chưa cấu hình cơ chế đó.
- [ ] NetworkPolicy/CNI chỉ cho gateway và nguồn vận hành được phê duyệt đến Query.
- [ ] Đã kiểm tra đường đi thực tế khi ingress controller dùng hostNetwork hoặc SNAT.
- [ ] Kubernetes RBAC hạn chế port-forward, exec, attach và tạo Pod.
- [ ] Mọi Ingress/Gateway/mesh route khác đã được rà soát.
- [ ] TLS được xác minh ở client-gateway và gateway-Query theo trust boundary.
- [ ] Storage credential được tách khỏi gateway credential.
- [ ] Rate limit, timeout, audit log và request ID đã được bật.
- [ ] Có positive và negative test cho ClusterIP, Pod IP, NodePort, API path và port-forward.
- [ ] Có quy trình break-glass, audit và thu hồi quyền.

Reverse proxy hoặc API gateway chỉ tạo được ranh giới bảo mật khi mọi đường truy cập đến Jaeger Query đều đi qua nó. Hãy kết hợp authentication và authorization tại gateway với Query Service private, NetworkPolicy, firewall và Kubernetes RBAC để ngăn truy cập trực tiếp hoặc port-forward ngoài quyền hạn. Bảo vệ cả UI lẫn `/api/*`, chuẩn hóa identity header và kiểm thử các đường bypass bằng negative tests. Khi đó, nhóm vận hành có thể chia sẻ khả năng truy vấn trace theo danh tính và phạm vi được phê duyệt mà không vô tình để một endpoint nội bộ trở thành đường vòng.

## Tài liệu tham khảo

- [Jaeger v2 - Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 - APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Kubernetes - NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes - RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [NGINX - Authentication based on subrequest result](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html)
- [ingress-nginx - External authentication](https://kubernetes.github.io/ingress-nginx/examples/auth/oauth-external-auth/)
- [OWASP - Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

# Thiết lập DNS, ingress, TLS và base URL nhất quán

## Mục tiêu học tập

Sau bài học thuộc chương **Triển khai**, bạn có thể:

1. Chọn một FQDN ổn định để người dùng truy cập Developer Portal.
2. Cấu hình DNS trỏ hostname tới load balancer hoặc ingress controller.
3. Thiết lập Kubernetes Service và Ingress để chuyển tiếp HTTP request tới Backstage backend.
4. Cấp, gắn và gia hạn TLS certificate cho hostname của portal.
5. Phân biệt public URL với địa chỉ listener nội bộ của backend.
6. Đồng bộ `app.baseUrl`, `backend.baseUrl`, `backend.listen` và `backend.cors.origin`.
7. Cấu hình OAuth callback URL và kiểm tra redirect qua reverse proxy.
8. Kiểm tra DNS, TLS, ingress routing, health endpoint và luồng đăng nhập sau triển khai.

Trong mô-đun **DEVOPS_BACKSTAGE**, Backstage kết hợp Software Catalog, Software Templates, TechDocs và các plugin DevOps thành một Developer Portal. Người dùng truy cập portal qua trình duyệt; backend phục vụ API, xác thực và plugin; ingress hoặc load balancer tiếp nhận traffic bên ngoài. Nếu DNS, certificate, reverse proxy và URL trong `app-config.production.yaml` không khớp nhau, portal có thể tải được giao diện nhưng API, OAuth callback hoặc plugin vẫn lỗi.

## 1. Hiểu luồng truy cập từ DNS đến Backstage

Một deployment tiêu chuẩn thường đóng gói frontend cùng backend trong một container. Plugin `@backstage/plugin-app-backend` phục vụ frontend build, còn backend xử lý các API dưới cùng một origin. Backstage được thiết kế để chạy như ứng dụng Node.js stateless, kết nối tới PostgreSQL bên ngoài. Xem [Deploying to production](https://backstage.io/docs/golden-path/deployment/deploying/) và [Building the Docker image](https://backstage.io/docs/next/golden-path/deployment/docker/).

Luồng truy cập một hostname duy nhất:

```mermaid
flowchart LR
  U["Browser / Developer"]
  DNS["DNS<br/>backstage.example.com"]
  LB["Load balancer / Ingress<br/>TLS termination"]
  SVC["Kubernetes Service<br/>port 80"]
  POD["Backstage Pod<br/>Node.js :7007"]
  DB[("PostgreSQL")]
  U -->|"HTTPS :443"| DNS
  DNS --> LB
  LB -->|"HTTP :80"| SVC
  SVC -->|"TCP :7007"| POD
  POD --> DB
```

Trong mô hình này:

- DNS ánh xạ hostname công khai tới địa chỉ load balancer hoặc ingress controller.
- Ingress nhận request HTTPS, kiểm tra hostname/path và chuyển request tới Kubernetes Service.
- Service chọn Pod Backstage đang sẵn sàng và chuyển traffic tới port backend.
- Backstage phục vụ frontend và API từ cùng một hostname.
- Backend kết nối PostgreSQL bằng địa chỉ nội bộ riêng.

Ingress là điểm vào HTTP/HTTPS, không phải DNS server và cũng không tự chạy nếu cluster chưa có Ingress controller. Kubernetes yêu cầu một controller thực thi các rule của Ingress; controller cụ thể quyết định nhiều chi tiết vận hành và annotation. Xem [Kubernetes Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/).

## 2. Chọn hostname và cấu hình DNS

Trước khi tạo record DNS, thống nhất một hostname chuẩn, ví dụ:

`backstage.example.com`

Hostname này cần nhất quán giữa:

| Thành phần | Giá trị mẫu |
| --- | --- |
| DNS record | `backstage.example.com` |
| Ingress `spec.rules.host` | `backstage.example.com` |
| TLS certificate SAN | `backstage.example.com` |
| `app.baseUrl` | `https://backstage.example.com` |
| `backend.baseUrl` | `https://backstage.example.com` |
| `backend.cors.origin` | `https://backstage.example.com` |
| OAuth application homepage | `https://backstage.example.com` |
| OAuth callback | `https://backstage.example.com/api/auth/github/handler/frame` |

Đây là ví dụ single-origin. Nếu frontend và backend có hostname riêng, dùng bảng và cấu hình split-origin ở phần 4.

### Chọn loại DNS record

| Record | Dùng khi | Ví dụ |
| --- | --- | --- |
| A | Load balancer có IPv4 tĩnh | `backstage.example.com A 203.0.113.20` |
| AAAA | Load balancer có IPv6 được cấp và phục vụ ổn định | `backstage.example.com AAAA 2001:db8::20` |
| CNAME | Nhà cung cấp load balancer cung cấp hostname đích | `backstage.example.com CNAME lb-123.region.example.net` |

Không trỏ DNS tới Pod IP hoặc ClusterIP vì các địa chỉ đó không phải điểm vào ổn định cho người dùng bên ngoài. Dùng địa chỉ hoặc hostname do ingress controller, cloud load balancer hay network team cung cấp.

### Public DNS và split-horizon DNS

Nếu portal chỉ truy cập qua VPN hoặc mạng công ty, có thể dùng private DNS zone. Cùng một FQDN có thể phân giải tới load balancer nội bộ khi client ở trong mạng doanh nghiệp; bên ngoài có thể nhận NXDOMAIN hoặc không có route. Điều quan trọng là browser, OAuth provider, webhook sender và các hệ thống tích hợp phải truy cập được đúng hostname theo thiết kế.

Với split-horizon DNS:

- Giữ hostname chuẩn giống nhau giữa các mạng.
- Bảo đảm mọi địa chỉ trả về đều có route tới ingress và certificate phù hợp.
- Không để một số client nhận địa chỉ cũ sau khi chuyển load balancer.
- Hạ TTL trước một đợt chuyển DNS có kế hoạch; sau khi ổn định mới nâng TTL theo chuẩn vận hành.

Kiểm tra phân giải DNS từ đúng mạng mà người dùng sẽ truy cập:

```bash
dig +short A backstage.example.com
dig +short AAAA backstage.example.com
dig +short CNAME backstage.example.com
```

Trên Windows có thể dùng:

```powershell
Resolve-DnsName backstage.example.com
```

Kết quả phải trỏ tới địa chỉ hoặc hostname của load balancer dự kiến. Nếu DNS đúng ở máy quản trị nhưng sai ở máy người dùng, kiểm tra resolver, VPN, split-horizon zone và cache DNS.

## 3. Hiểu các URL trong Backstage

Điểm quan trọng nhất của cấu hình public URL là phân biệt địa chỉ mà browser/caller sử dụng với địa chỉ mà Node.js lắng nghe trong container.

| Key | Ý nghĩa | Ví dụ trong production |
| --- | --- | --- |
| `app.baseUrl` | Public origin của frontend Backstage | `https://backstage.example.com` |
| `backend.baseUrl` | Public URL mà browser và client dùng để gọi backend | `https://backstage.example.com` |
| `backend.listen.host` | Interface mà Node backend bind bên trong container | `0.0.0.0` |
| `backend.listen.port` | Port nội bộ mà Node backend lắng nghe | `7007` |
| `backend.cors.origin` | Origin frontend được phép gọi backend khi request khác origin | `https://backstage.example.com` |

Trong cấu hình production mẫu của Backstage, `app.baseUrl` và `backend.baseUrl` trỏ tới URL công khai mà người dùng truy cập. Backend listener vẫn dùng port nội bộ, thường là `7007`. Đặt `backend.baseUrl` thành Kubernetes Service DNS như `http://backstage.backstage.svc.cluster.local:80` là sai nếu browser hoặc OAuth provider không thể truy cập địa chỉ nội bộ đó. Xem [Deploying to production](https://backstage.io/docs/golden-path/deployment/deploying/) và [Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/).

### Mô hình một hostname

Đây là mô hình đơn giản khi frontend được phục vụ bởi backend app:

```yaml
# app-config.production.yaml
app:
  title: Developer Portal
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://backstage.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

Ở ví dụ này:

- Browser mở `https://backstage.example.com`.
- Ingress chuyển cả frontend route và backend API route tới Service Backstage.
- Service chuyển port `80` tới port `7007` trong Pod.
- TLS được kết thúc tại ingress/load balancer; backend nhận HTTP nội bộ.
- `backend.baseUrl` vẫn là HTTPS public URL để URL sinh ra cho browser và auth callback dùng đúng origin.

Nếu deployment phục vụ frontend và backend từ cùng origin, CORS thường không tham gia vào request same-origin. Tuy vậy, cấu hình origin cần khớp nếu plugin hoặc thành phần frontend gọi backend theo cross-origin. CORS không phải cơ chế xác thực hay phân quyền.

### Mô hình tách frontend và backend

Một số tổ chức chủ động phục vụ frontend và backend qua hai hostname:

| Thành phần | URL |
| --- | --- |
| Frontend | `https://portal.example.com` |
| Backend API | `https://api.portal.example.com` |
| `app.baseUrl` | `https://portal.example.com` |
| `backend.baseUrl` | `https://api.portal.example.com` |
| `backend.cors.origin` | `https://portal.example.com` |
| GitHub callback | `https://api.portal.example.com/api/auth/github/handler/frame` |

Trong mô hình này, DNS và TLS certificate phải bao phủ cả hai hostname. Ingress cần rule riêng để chuyển frontend tới frontend service và API tới backend service. Cấu hình CORS phải cho phép chính xác origin frontend. Chỉ dùng mô hình này khi kiến trúc thực sự tách frontend/backend; không tách hostname chỉ vì backend chạy ở port `7007`.

### Không trộn public URL với listener URL

Ví dụ sai:

```yaml
backend:
  baseUrl: http://backstage:7007
  listen:
    port: 7007
```

`backstage` có thể là tên Kubernetes Service chỉ phân giải bên trong cluster. Browser không thể gọi URL đó. Cấu hình đúng cần giữ public URL ở `backend.baseUrl`, còn `backend.listen` dùng địa chỉ/port nội bộ.

## 4. Thiết lập Kubernetes Service và Ingress

Ví dụ dưới đây giả định:

- Namespace là `backstage`.
- Deployment có label `app: backstage`.
- Container backend lắng nghe port `7007`.
- Cluster đã cài một Ingress controller và có `IngressClass` tên `public`.
- Ingress controller cung cấp một load balancer có thể được DNS trỏ tới.

Thay namespace, service name, ingress class và port theo cluster thực tế.

### Kubernetes Service

Service nhận traffic tại port `80` và chuyển tới port `7007` của Pod:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: backstage
  namespace: backstage
spec:
  selector:
    app: backstage
  ports:
    - name: http
      port: 80
      targetPort: 7007
```

Service giúp ingress gửi request tới Pod đang được chọn bởi selector. Kiểm tra selector trùng label của Pod và targetPort trùng port backend thực tế. Backstage Kubernetes guide cũng dùng Service để ánh xạ port của Service tới HTTP port `7007` trong Pod. Xem [Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/).

### Kubernetes Ingress

Nếu cluster đã có certificate Secret tên `backstage-tls`, Ingress tối thiểu có thể như sau:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: backstage
  namespace: backstage
spec:
  ingressClassName: public
  tls:
    - hosts:
        - backstage.example.com
      secretName: backstage-tls
  rules:
    - host: backstage.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: backstage
                port:
                  number: 80
```

Với một Backstage backend phục vụ cả frontend và API, rule `/` chuyển tất cả HTTP paths tới cùng Service. Không tạo rule riêng `/api` trỏ tới một backend khác nếu kiến trúc không có backend service riêng. Tránh rewrite hoặc strip `/api` không chủ đích vì có thể làm hỏng đường dẫn auth, Catalog, Search và các plugin API.

`ingressClassName: public` là tên ví dụ; phải thay bằng `IngressClass` có trong cluster. Kubernetes Ingress cần controller để thực thi, và controller có thể khác nhau về annotation, redirect, timeout, header và TLS behavior. Xem [Ingress rules and controllers](https://kubernetes.io/docs/concepts/services-networking/ingress/).

Chọn Ingress controller đang được duy trì và nhận bản vá bảo mật. Tại thời điểm viết bài, cert-manager ghi chú ingress-nginx đã kết thúc vòng đời từ tháng 3 năm 2026 và không còn nhận bug fix/security patch; nếu cluster còn dùng controller này, cần xem xét lộ trình chuyển sang controller được hỗ trợ hoặc Gateway API. Xem [cert-manager Ingress guidance](https://cert-manager.io/docs/usage/ingress/).

### Chuyển tiếp header qua reverse proxy

Ingress/load balancer cần giữ đúng hostname và scheme public khi chuyển tiếp request. Kiểm tra controller có chuyển tiếp `Host` và các forwarded headers như `X-Forwarded-Proto` theo cách được hỗ trợ hay không. Nếu TLS kết thúc tại ingress, request từ ingress tới Pod có thể là HTTP, nhưng public origin vẫn là HTTPS.

Không tin các forwarded headers do client Internet tự gửi. Ingress/reverse proxy phải xóa hoặc ghi đè header nhận từ client theo cấu hình của controller, sau đó thiết lập giá trị đáng tin cậy cho upstream. Việc này giúp redirect, auth callback và URL sinh ra không bị đổi sang host hoặc scheme giả mạo.

## 5. Cấp và gắn TLS certificate

Certificate cần có Subject Alternative Name (SAN) khớp chính xác với hostname trong DNS và `Ingress.spec.rules.host`. Với một hostname `backstage.example.com`, certificate phải bao gồm hostname đó. Nếu dùng hai hostname frontend/backend, certificate phải bao phủ cả hai hoặc cấp certificate riêng.

### TLS Secret

Kubernetes Ingress dùng Secret kiểu `kubernetes.io/tls`, chứa hai key:

- `tls.crt`: certificate và certificate chain theo định dạng PEM.
- `tls.key`: private key tương ứng.

Secret phải nằm trong cùng namespace với Ingress đang tham chiếu nó. Không commit private key vào Git repository hoặc đưa nội dung key vào log. Xem [Kubernetes Ingress TLS](https://kubernetes.io/docs/concepts/services-networking/ingress/#tls).

### Tự động cấp certificate bằng cert-manager

Nếu cluster đã cài cert-manager và có `ClusterIssuer` phù hợp, có thể yêu cầu cert-manager tạo và duy trì TLS Secret bằng annotation trên Ingress:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: backstage
  namespace: backstage
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
spec:
  ingressClassName: public
  tls:
    - hosts:
        - backstage.example.com
      secretName: backstage-tls
  rules:
    - host: backstage.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: backstage
                port:
                  number: 80
```

`letsencrypt-prod` chỉ là tên minh họa; phải thay bằng tên `ClusterIssuer` có sẵn. cert-manager ingress-shim theo dõi annotation và tạo Certificate tương ứng với `tls.secretName`. Với `Issuer` theo namespace, Issuer phải nằm trong cùng namespace với Ingress. Xem [cert-manager: Annotated Ingress](https://cert-manager.io/docs/usage/ingress/).

Với portal nội bộ, certificate có thể được cấp từ private CA hoặc cơ chế PKI của doanh nghiệp. Nếu dùng ACME HTTP-01, DNS và ingress phải cho phép challenge đi tới đúng controller; nếu dùng DNS-01, cần quyền cập nhật TXT record cho zone. Chọn challenge phù hợp với khả năng truy cập của hostname.

### TLS termination và mã hóa đoạn nội bộ

Kubernetes Ingress TLS chuẩn giả định TLS được kết thúc tại ingress; traffic từ ingress tới Service/Pod là plaintext trừ khi controller được cấu hình thêm để mã hóa upstream. Điều này có thể phù hợp trong cluster có network boundary đáng tin cậy, nhưng không đáp ứng mọi yêu cầu bảo mật.

Nếu chính sách yêu cầu mã hóa cả đoạn nội bộ, cấu hình TLS re-encryption tới backend hoặc dùng service mesh/mTLS theo chuẩn nền tảng. Cấu hình này phụ thuộc ingress controller và workload; không chỉ thêm `tls` vào Ingress là tự động mã hóa từ ingress tới Pod. Xem [Kubernetes Ingress TLS behavior](https://kubernetes.io/docs/concepts/services-networking/ingress/#tls).

### Redirect HTTP sang HTTPS

Public endpoint nên dùng HTTPS. Cấu hình redirect HTTP sang HTTPS tại ingress controller hoặc load balancer theo cơ chế của nền tảng. Annotation redirect không giống nhau giữa các controller nên không có một annotation YAML chung cho mọi cluster.

Sau khi bật redirect:

- `app.baseUrl` và `backend.baseUrl` vẫn phải là `https://`.
- OAuth callback phải là HTTPS.
- Browser không được tải API hoặc asset qua HTTP mixed content.
- Không để HTTP endpoint nội bộ vô tình trở thành public entry point thay thế.

## 6. Đồng bộ OAuth callback và CORS

### OAuth callback URL

Auth provider chuyển trình duyệt về callback URL của Backstage auth backend. Với một hostname duy nhất và GitHub provider, callback thường có dạng:

`https://backstage.example.com/api/auth/github/handler/frame`

Nếu backend dùng hostname riêng, callback phải dùng `backend.baseUrl`, ví dụ:

`https://api.portal.example.com/api/auth/github/handler/frame`

Đăng ký chính xác callback URL tại OAuth application của provider. Kiểm tra cả scheme (`https`), hostname, port và path; `http://localhost:7007/...` của môi trường local không phải callback hợp lệ cho production. Backstage auth docs mô tả cấu hình provider theo `auth.environment` và provider-specific settings; xem [Authentication in Backstage](https://backstage.io/docs/auth/) và [GitHub authentication setup](https://backstage.io/docs/getting-started/config/authentication/).

Ví dụ cấu hình provider:

```yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

Đưa `AUTH_GITHUB_CLIENT_ID` và `AUTH_GITHUB_CLIENT_SECRET` vào secret manager hoặc secret store của nền tảng. Không ghi giá trị thật vào file config được commit. `auth.environment` phải trùng key environment dùng trong block provider, ở đây là `production`.

### CORS origin

Nếu frontend và backend khác origin, `backend.cors.origin` phải khớp origin frontend, gồm scheme, hostname và port nếu có. Ví dụ:

```yaml
backend:
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

Origin không bao gồm path. Không dùng `*` khi request cần credentials/cookie; hãy khai báo origin cụ thể. Nếu frontend và backend cùng origin, browser không cần CORS cho request same-origin, nhưng vẫn cần bảo đảm cấu hình origin không xung đột với các plugin hoặc client khác.

CORS chỉ là quy tắc browser cho phép JavaScript gọi cross-origin. Nó không thay thế authentication, authorization hay kiểm soát truy cập ở backend.

## 7. Triển khai theo thứ tự và xác minh từng lớp

Thực hiện theo thứ tự để mỗi lớp có thể được kiểm tra trước khi lớp tiếp theo phụ thuộc vào nó:

1. **Chốt hostname và topology:** quyết định single-origin hay split-origin, hostname public, namespace, ingress class và Service đích.
2. **Chuẩn bị DNS:** tạo A/AAAA/CNAME tới load balancer; xác minh phân giải từ mạng người dùng.
3. **Chuẩn bị certificate:** xác nhận issuer/PKI, hostname SAN và quy trình renewal.
4. **Tạo Service và Ingress:** kiểm tra selector, target port, host rule, path và TLS Secret reference.
5. **Cấu hình Backstage:** đặt `app.baseUrl`, `backend.baseUrl`, `backend.listen` và `backend.cors.origin` theo topology.
6. **Cấu hình OAuth provider:** đăng ký homepage/callback URL công khai và cấp client credentials qua secret store.
7. **Deploy image và config:** rollout Backstage backend; theo dõi readiness và log.
8. **Kiểm tra end-to-end:** DNS, HTTPS, redirect, frontend assets, API, OAuth sign-in và plugin routes.
9. **Mở traffic:** chỉ đưa hostname vào danh sách người dùng sau khi các kiểm tra bắt buộc đạt.

Nếu dùng ACME HTTP-01, DNS và ingress cần hoạt động để certificate authority truy cập challenge endpoint. Nếu dùng DNS-01, quyền ghi TXT record và quyền truy cập DNS API phải được chuẩn bị trước. cert-manager có thể tự tạo Certificate từ Ingress annotation, nhưng việc cấp thành công vẫn phụ thuộc issuer, challenge và DNS/HTTP routing.

### Kiểm tra config trước rollout

Chạy config validation trong CI hoặc trước khi rollout:

```bash
yarn backstage-cli config:check --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Nếu môi trường kiểm tra không có production secrets, có thể dùng `--lax` để kiểm tra cấu trúc trong khi cho phép environment variable chưa resolve. Bước này không chứng minh secret đã được cấp; xác minh việc resolve và khởi động ở môi trường deploy bằng cơ chế không in secret ra log.

### Readiness và liveness probe

Backstage có health endpoints cho Kubernetes và các orchestrator:

- `/.backstage/health/v1/readiness`: backend đã sẵn sàng nhận traffic.
- `/.backstage/health/v1/liveness`: process backend còn sống.

Ví dụ probe trong Pod template:

```yaml
containers:
  - name: backstage
    image: registry.example.com/platform/backstage:1.4.2
    ports:
      - name: http
        containerPort: 7007
    readinessProbe:
      httpGet:
        path: /.backstage/health/v1/readiness
        port: http
      initialDelaySeconds: 10
      periodSeconds: 10
      timeoutSeconds: 3
    livenessProbe:
      httpGet:
        path: /.backstage/health/v1/liveness
        port: http
      initialDelaySeconds: 20
      periodSeconds: 20
      timeoutSeconds: 3
```

Đây là ví dụ cho phần `containers` trong Deployment, không phải một Deployment hoàn chỉnh. Thay image tag bằng artifact đã được build và kiểm thử. Readiness quyết định Pod có được đưa vào Service endpoints hay không; liveness giúp runtime khởi động lại process khi process không còn khỏe. Không dùng liveness probe để kiểm tra mọi dependency bên ngoài vì sự cố tạm thời của dependency có thể gây restart loop. Xem [Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/).

### Kiểm tra Kubernetes resources

```bash
kubectl get ingress,service,endpoints -n backstage
kubectl describe ingress backstage -n backstage
kubectl get pods -n backstage -o wide
```

Xác nhận:

- Ingress có ADDRESS của load balancer và đúng HOST.
- Service có endpoints trỏ tới Pod Ready.
- Service port `80` map tới container port `7007`.
- Pod Ready, không bị restart liên tục.

Nếu cluster dùng cert-manager, kiểm tra thêm Certificate và Secret:

```bash
kubectl get certificate -n backstage
kubectl describe certificate backstage-tls -n backstage
```

Certificate cần ở trạng thái Ready và Secret phải được tạo trong namespace `backstage`. Nếu certificate được cấp ngoài cert-manager, kiểm tra TLS Secret metadata theo quy trình PKI của nền tảng.

Không in dữ liệu của TLS Secret hoặc application Secret vào terminal log hay CI artifact. Chỉ kiểm tra metadata, trạng thái và tên key cần thiết.

### Kiểm tra DNS, TLS và HTTP

Kiểm tra DNS:

```bash
dig +short backstage.example.com
```

Kiểm tra certificate chain và SNI:

```bash
openssl s_client \
  -connect backstage.example.com:443 \
  -servername backstage.example.com \
  -verify_return_error </dev/null
```

Kiểm tra HTTPS response và redirect:

```bash
curl -sS -D - -o /dev/null https://backstage.example.com/
curl -sS -D - -o /dev/null http://backstage.example.com/
```

Kết quả mong đợi là HTTPS trả response phù hợp (thường `200` hoặc redirect sign-in), còn HTTP được redirect sang HTTPS theo policy của ingress/load balancer. Kiểm tra response `Location` không trỏ về hostname nội bộ hoặc `http://`.

Kiểm tra health endpoint từ bên trong cluster hoặc qua đường probe nội bộ:

```bash
kubectl exec -n backstage deploy/backstage -- \
  node -e "fetch('http://127.0.0.1:7007/.backstage/health/v1/readiness').then(r => { console.log(r.status); process.exit(r.ok ? 0 : 1); })"
```

Lệnh trên cần runtime Node.js có hỗ trợ global `fetch`. Nếu image dùng Node version cũ, thay bằng health-check command phù hợp. Không cần công khai health endpoints cho toàn Internet nếu probe có thể gọi nội bộ.

### Kiểm tra OAuth và CORS

- Mở sign-in flow và xác nhận provider chuyển về đúng callback URL HTTPS.
- Kiểm tra callback URL đã đăng ký ở OAuth provider trùng chính xác path mà Backstage auth backend sử dụng.
- Với split-origin, kiểm tra browser preflight và response có header Access-Control-Allow-Origin đúng frontend origin.
- Không cho phép wildcard origin khi request cần credentials.
- Dùng browser DevTools kiểm tra request API, redirect chain và lỗi mixed content.
- Kiểm tra mọi URL trong response, redirect và plugin config không chứa localhost, Service DNS hoặc port nội bộ.

## 8. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| DNS trả NXDOMAIN | Thiếu record, sai zone hoặc private DNS chưa được phân phối | Kiểm tra authoritative zone, resolver và VPN |
| DNS trỏ IP cũ | Cache DNS hoặc TTL chưa hết | Kiểm tra record authoritative và resolver cache |
| Ingress trả 404/default backend | Host/path không khớp hoặc chưa có controller xử lý Ingress | Kiểm tra ingressClassName, host rule và controller events |
| Ingress trả 502/503 | Service không có endpoint, sai selector hoặc targetPort | Kiểm tra Pod Ready, Service selector và port 7007 |
| Browser báo certificate name mismatch | SAN không chứa hostname hoặc SNI/Ingress host sai | Cấp lại certificate cho đúng hostname và kiểm tra TLS rule |
| Certificate chưa Ready | Issuer sai, challenge không hoàn tất, DNS chưa trỏ đúng | Xem CertificateRequest, challenge và cert-manager logs |
| Giao diện tải nhưng API lỗi | backend.baseUrl sai hoặc Ingress không route /api | So sánh public URL và kiểm tra route tới backend |
| OAuth báo redirect URI mismatch | Callback URL khác scheme, hostname, port hoặc path đã đăng ký | Cập nhật OAuth app và backend.baseUrl |
| OAuth redirect về HTTP | Proxy không truyền đúng scheme hoặc URL backend dùng HTTP | Kiểm tra X-Forwarded-Proto, public base URL và proxy config |
| CORS error khi gọi API | backend.cors.origin không đúng frontend origin | Khai báo origin chính xác gồm scheme, host và port |
| Browser báo mixed content | Một plugin hoặc URL config vẫn dùng HTTP | Tìm URL HTTP trong config và response của plugin |
| API hoạt động nội bộ nhưng không hoạt động ngoài | DNS/Ingress route, firewall hoặc load balancer chưa mở | Kiểm tra đường đi từ client tới load balancer và ingress |
| Callback/redirect dùng Service DNS | Dùng internal address trong backend.baseUrl | Đặt public URL có thể truy cập từ browser/provider |
| Certificate hết hạn sau một thời gian | Không có automation renewal hoặc Secret không được cập nhật | Kiểm tra cert-manager Certificate/Issuer và alert hết hạn |
| Request vào nhầm backend | Host/path rule trùng hoặc IngressClass sai | Kiểm tra thứ tự rule, host, path và ingress controller |

## 9. Checklist nghiệm thu

- [ ] Có một hostname chuẩn và đã thống nhất topology single-origin hoặc split-origin.
- [ ] DNS A/AAAA/CNAME trỏ tới đúng load balancer hoặc ingress entry point.
- [ ] DNS phân giải đúng từ mạng người dùng và các hệ thống tích hợp.
- [ ] Ingress.spec.rules.host khớp hostname chuẩn.
- [ ] ingressClassName tham chiếu IngressClass đang được controller quản lý.
- [ ] Kubernetes Service selector trùng label Pod và targetPort trùng port backend.
- [ ] TLS certificate SAN bao phủ hostname; chain hợp lệ và Secret ở đúng namespace.
- [ ] Có quy trình gia hạn certificate và cảnh báo khi cấp/renew thất bại.
- [ ] HTTP được redirect sang HTTPS theo policy của controller.
- [ ] app.baseUrl là public frontend URL.
- [ ] backend.baseUrl là public backend URL mà browser/client có thể truy cập.
- [ ] backend.listen dùng host/port nội bộ của container.
- [ ] backend.cors.origin khớp frontend origin khi cần cross-origin.
- [ ] OAuth homepage và callback URL đã đăng ký đúng ở provider.
- [ ] Secrets được lấy từ secret manager hoặc secret store, không commit vào Git.
- [ ] Forwarded host/proto headers được ingress thiết lập đáng tin cậy.
- [ ] Readiness/liveness probe dùng đúng health endpoints.
- [ ] API, Catalog, Search, TechDocs và plugin routes hoạt động qua public hostname.
- [ ] Browser không có lỗi CORS, mixed content hoặc redirect tới hostname nội bộ.
- [ ] Có runbook xử lý DNS, TLS renewal, ingress route và rollback.

## 10. Bài thực hành

**Bối cảnh:** nhóm Platform triển khai Backstage trên Kubernetes. Backend lắng nghe port 7007, Service mở port 80, người dùng truy cập qua https://portal.example.com. GitHub được dùng làm sign-in provider. Ingress controller và cert-manager đã được cài trong cluster.

**Yêu cầu:**

1. Tạo DNS record trỏ portal.example.com tới load balancer của ingress controller.
2. Xác minh DNS từ máy trong mạng người dùng và từ môi trường CI.
3. Tạo Kubernetes Service map port 80 tới port 7007.
4. Tạo Ingress rule cho portal.example.com, path /, và TLS Secret portal-tls.
5. Dùng ClusterIssuer có sẵn để cấp certificate hoặc gắn certificate do PKI cấp.
6. Cấu hình app.baseUrl, backend.baseUrl, backend.listen và backend.cors.origin.
7. Đăng ký OAuth callback https://portal.example.com/api/auth/github/handler/frame trong GitHub OAuth application.
8. Cấp client ID/secret bằng secret store và deploy Backstage.
9. Kiểm tra readiness/liveness, Service endpoints và certificate status.
10. Kiểm tra DNS, TLS chain, HTTP-to-HTTPS redirect, frontend assets và API response.
11. Đăng nhập qua GitHub và xác nhận callback không dùng hostname hoặc port nội bộ.
12. Mô phỏng sai backend.baseUrl hoặc sai backend.cors.origin, quan sát lỗi và khôi phục cấu hình đúng.

**Tiêu chí hoàn thành:** hostname phân giải đúng; TLS certificate hợp lệ; ingress route tới Pod Ready; app.baseUrl/backend.baseUrl/CORS nhất quán; OAuth sign-in hoàn tất; API và plugin không tạo mixed content hoặc redirect tới địa chỉ nội bộ.

## 11. Câu hỏi tự kiểm tra

1. Vì sao DNS không nên trỏ trực tiếp tới Pod IP hoặc ClusterIP?
2. Ingress controller có vai trò gì so với Ingress resource?
3. app.baseUrl và backend.baseUrl đại diện cho hai địa chỉ nào?
4. Vì sao backend.baseUrl không nên dùng Kubernetes Service DNS?
5. backend.listen khác backend.baseUrl ở điểm nào?
6. Khi nào cần đặt backend.cors.origin khác app.baseUrl?
7. TLS Secret của Kubernetes Ingress cần có những key nào?
8. TLS termination tại ingress có tự động mã hóa traffic từ ingress tới Pod không?
9. OAuth callback URL cần khớp những thành phần nào?
10. Health readiness khác liveness như thế nào?

**Gợi ý:** DNS trỏ tới load balancer; Ingress controller thực thi rule; app URL là frontend public origin, backend URL là backend public origin; Service DNS chỉ dùng trong cluster; listen là interface/port nội bộ; CORS khác khi split-origin; TLS Secret có tls.crt và tls.key; Ingress TLS mặc định kết thúc ở ingress và upstream plaintext; callback phải khớp scheme/host/port/path; readiness cho biết Pod có nhận traffic, liveness cho biết process còn sống.

## Tài liệu tham khảo

- [Backstage – Deploying to production](https://backstage.io/docs/golden-path/deployment/deploying/) — public base URLs, HTTPS entry point, secrets, health checks và deployment targets.
- [Backstage – Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/) — Kubernetes namespace, PostgreSQL, Deployment, Service và Ingress.
- [Backstage – Writing Configuration Files](https://backstage.io/docs/conf/writing/) — cấu trúc app-config.yaml và environment variable substitution.
- [Backstage – Authentication](https://backstage.io/docs/auth/) — cấu hình auth provider và auth environment.
- [Backstage – GitHub Authentication Setup](https://backstage.io/docs/getting-started/config/authentication/) — homepage và OAuth callback URL.
- [Backstage – Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/) — readiness/liveness health endpoints.
- [Kubernetes – Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — host/path routing, IngressClass, TLS và controller behavior.
- [cert-manager – Annotated Ingress](https://cert-manager.io/docs/usage/ingress/) — tự động tạo Certificate từ Ingress annotation.

Tên IngressClass, annotation, TLS upstream mode, DNS record và quy trình cấp certificate phụ thuộc nền tảng doanh nghiệp. Hãy thay các giá trị minh họa bằng cấu hình thực tế của cluster. Trước khi mở portal cho người dùng, xác minh từ đúng mạng truy cập và thử toàn bộ luồng đăng nhập, frontend, API và plugin qua public hostname.

# Xác định frontend URL, backend URL và các cổng dịch vụ

## 1. Mục tiêu bài học

Trong giai đoạn **Khởi tạo** module **DEVOPS_BACKSTAGE**, một quyết định nhỏ nhưng ảnh hưởng đến hầu hết tính năng là **Backstage được truy cập ở URL nào và mỗi thành phần lắng nghe ở cổng nào**. Cấu hình sai có thể khiến trang chủ vẫn mở được nhưng Software Catalog không tải entity, Software Templates không tạo được task, TechDocs báo lỗi, hoặc luồng đăng nhập chuyển hướng đến sai địa chỉ.

Backstage đóng vai trò **cổng thông tin lập trình viên tự phục vụ**, kết nối Software Catalog, metadata sở hữu, Software Templates, TechDocs và các công cụ DevOps. Frontend hiển thị trải nghiệm; backend cung cấp API, xử lý tích hợp và quản lý danh tính; database và các hệ thống ngoài có địa chỉ riêng. Vì vậy phải xác định **địa chỉ trình duyệt có thể mở**, **địa chỉ backend có thể được gọi**, **cổng tiến trình thật sự lắng nghe** và **cách proxy chuyển tiếp lưu lượng**.

Sau bài này, bạn có thể:

1. Giải thích ý nghĩa của `app.baseUrl`, `backend.baseUrl`, `backend.listen` và `backend.cors.origin`.
2. Phác họa sơ đồ cổng của Backstage khi chạy local, trong container và sau reverse proxy/Ingress.
3. Cấu hình URL cho mô hình **hai cổng local**, **một domain production** và **hai domain production**.
4. Phân biệt đường dẫn HTTP công khai với địa chỉ nội bộ của pod/container/database.
5. Kiểm tra được các lỗi cơ bản về sai host, sai port, CORS, HTTPS, API routing và callback đăng nhập.

> **Phạm vi:** Các ví dụ dùng các cổng thường thấy trong dự án Backstage: frontend development server `3000`, backend `7007` và PostgreSQL `5432`. Đây là **giá trị minh họa/phổ biến**, không phải quy định bắt buộc. Địa chỉ thực tế phụ thuộc cách dựng và triển khai portal.

## 2. Phân biệt URL, origin, host, port và path

Một địa chỉ như:

```text
http://localhost:3000/catalog/default/component/payments-api
|__|   |_______| |__| |_____________________________________|
scheme    host   port                  path
```

gồm bốn phần cần tách bạch:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Scheme** | Giao thức truy cập | `http` khi local, `https` cho production |
| **Host** | Tên miền hoặc địa chỉ mạng mà client phân giải | `localhost`, `portal.example.com` |
| **Port** | Cổng TCP tại đích | `3000`, `7007`, `443` |
| **Path** | Đường dẫn tài nguyên hoặc route | `/catalog/default/component/payments-api`, `/api/catalog/entities` |
| **Origin** | Bộ ba scheme + host + port | `http://localhost:3000`; dùng trong chính sách CORS |

**Hai URL khác port là hai origin khác nhau**, ngay cả khi cả hai đều dùng `localhost`. Ví dụ, `http://localhost:3000` và `http://localhost:7007` là khác origin. `https://portal.example.com` sử dụng cổng mặc định `443` nên thường không cần ghi `:443` trong URL.

Cũng cần phân biệt hai góc nhìn:

- **Public/client-facing URL:** địa chỉ mà **trình duyệt của lập trình viên** hoặc bên thứ ba (ví dụ identity provider) có thể truy cập. URL cấu hình cho frontend/backend cần phản ánh đúng điểm vào công khai của từng thành phần.
- **Internal service address:** địa chỉ chỉ có giá trị trong mạng container, Kubernetes hoặc VPC, chẳng hạn `http://backstage-backend:7007`. Tên service nội bộ thường không phân giải được từ máy của người dùng, nên không thể thay thế trực tiếp URL backend công khai.

Một trình duyệt đang chạy trên laptop sẽ hiểu `localhost` là **laptop đó**, không phải pod đang chạy trên Kubernetes hay container trên máy chủ khác. Đây là nguyên nhân phổ biến khiến cấu hình “chạy được trong container” nhưng UI không gọi được API.

## 3. Các trường cấu hình quan trọng trong Backstage

Backstage đọc cấu hình ứng dụng từ các tệp cấu hình tương ứng với cách dự án khởi chạy, thường gồm `app-config.yaml` và cấu hình bổ sung theo môi trường. Các trường sau có vai trò khác nhau:

| Khóa cấu hình | Trả lời câu hỏi | Ví dụ local |
| --- | --- | --- |
| `app.baseUrl` | Người dùng mở **frontend** qua URL nào? | `http://localhost:3000` |
| `backend.baseUrl` | Client có thể gọi **backend API** qua base URL nào? | `http://localhost:7007` |
| `backend.listen.port` | Tiến trình backend thực sự **lắng nghe** ở cổng nào? | `7007` |
| `backend.listen.host` | Tiến trình lắng nghe trên giao diện mạng nào? | `0.0.0.0` khi cần nhận kết nối qua mạng container |
| `backend.cors.origin` | Origin frontend nào được backend cho phép thực hiện yêu cầu cross-origin? | `http://localhost:3000` |

### 3.1. `app.baseUrl`: URL của portal

`app.baseUrl` là địa chỉ cơ sở của **giao diện Backstage**. Trong môi trường local thường là `http://localhost:3000`; ở production có thể là `https://portal.example.com`.

Địa chỉ này phải phù hợp với **route mà người dùng thực sự truy cập**. Nếu người dùng vào portal bằng HTTPS nhưng cấu hình vẫn dùng HTTP, liên kết, redirect hoặc luồng xác thực có thể gặp lỗi. Nếu ứng dụng được xuất bản dưới một path prefix khác `/`, cần đối chiếu thêm cấu hình build và routing phù hợp với cách phục vụ frontend.

### 3.2. `backend.baseUrl`: URL công khai của API

`backend.baseUrl` mô tả base URL mà frontend dùng để truy cập các API do Backstage backend cung cấp. Với bố cục phổ biến, API được mount dưới `/api/<plugin-id>`. Ví dụ:

```text
http://localhost:7007/api/catalog/entities
http://localhost:7007/api/scaffolder/...
http://localhost:7007/api/techdocs/...
http://localhost:7007/api/auth/...
```

Giá trị `backend.baseUrl` thông thường là `http://localhost:7007`, **không nối sẵn `/api`** vào cuối. Client/plugin sẽ tự xác định route API cần gọi. Khi đặt portal cùng một domain phía sau proxy, `backend.baseUrl` có thể bằng `app.baseUrl`; khi tách API domain, nó là domain API tương ứng.

Backend URL cũng có thể ảnh hưởng đến callback/redirect của các tích hợp xác thực. Vì thế địa chỉ này cần tương thích với đường truy cập công khai mà identity provider hoặc trình duyệt có thể gọi, không chỉ đường kết nối nội bộ giữa hai container.

### 3.3. `backend.listen`: cổng tiến trình bên trong

`backend.listen.port` quyết định cổng mà **process Node.js** mở socket để nhận request. Ví dụ backend lắng nghe ở cổng `7007`. Khi dùng Docker/Kubernetes, cần đảm bảo ứng dụng lắng nghe trên network interface phù hợp; nếu chỉ bind loopback `127.0.0.1` trong container, các container/pod khác không thể kết nối tới cổng đó.

`backend.baseUrl` và `backend.listen.port` **có thể khác cổng** vì reverse proxy hoặc load balancer đứng phía trước.

Ví dụ production:

```text
Trình duyệt: https://portal.example.com/api/catalog/entities
         ↓ HTTPS :443 (Ingress / reverse proxy)
Mạng nội bộ: http://backstage-backend:7007/api/catalog/entities
         ↓ HTTP :7007 (process Node.js)
Backstage backend
```

Ở đây `backend.baseUrl` là `https://portal.example.com`, còn `backend.listen.port` vẫn là `7007`. Backend không cần trực tiếp bind cổng `443` khi TLS được kết thúc tại reverse proxy.

### 3.4. `backend.cors.origin`: frontend origin được phép

Khi frontend `http://localhost:3000` gọi backend `http://localhost:7007`, trình duyệt coi đây là **cross-origin request**. Backend phải cấu hình CORS phù hợp:

```yaml
backend:
  cors:
    origin: http://localhost:3000
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

`origin` phải phù hợp với scheme, host và port của frontend. Ví dụ `http://127.0.0.1:3000` **khác** `http://localhost:3000`. Khi thay domain frontend, cần cập nhật cấu hình CORS nếu backend nằm ở origin khác.

CORS là cơ chế do **trình duyệt thực thi**, không phải xác thực người dùng và cũng không thay cho permission policy. Việc trả header CORS đúng không tự cấp quyền gọi Catalog, Scaffolder hoặc custom API.

## 4. Sơ đồ và cấu hình cho môi trường local

Một dự án Backstage local thường có frontend development server và backend Node.js chạy trên hai cổng:

```mermaid
flowchart LR
    B["Trình duyệt"] -->|"http://localhost:3000"| F["Frontend dev server<br/>:3000"]
    F -->|"http://localhost:7007/api/*"| E["Backstage backend<br/>:7007"]
    E -->|"TCP :5432"| P[("PostgreSQL<br/>(nếu sử dụng)")]
    E -->|"HTTPS APIs"| X["Git/CI/CD/Cloud<br/>IdP"]
```

Tệp cấu hình minh họa:

```yaml
# app-config.yaml — ví dụ cho môi trường phát triển trên máy cá nhân
app:
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  listen:
    port: 7007
  cors:
    origin: http://localhost:3000
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

Bảng truy cập:

| Thành phần | Địa chỉ/cổng | Người dùng hoặc dịch vụ nào truy cập? |
| --- | --- | --- |
| Frontend local | `http://localhost:3000` | Trình duyệt |
| Backend local | `http://localhost:7007` | Frontend, công cụ thử API và các client được phép |
| Catalog API | `http://localhost:7007/api/catalog/entities` | Frontend Catalog, client có quyền |
| Scaffolder API | Prefix `http://localhost:7007/api/scaffolder` | Frontend Software Templates |
| TechDocs API | Prefix `http://localhost:7007/api/techdocs` | Frontend TechDocs |
| Auth API | Prefix `http://localhost:7007/api/auth` | Luồng xác thực với provider được cấu hình |
| PostgreSQL | `localhost:5432` hoặc hostname DB nội bộ | **Backend**; trình duyệt không truy cập database trực tiếp |

Cổng `3000` chỉ tồn tại như một process frontend riêng khi bạn đang dùng kiểu chạy development server. Trong nhiều deployment production, frontend được build thành static assets rồi phục vụ thông qua backend hoặc một web server/CDN; lúc ấy không nhất thiết có service frontend riêng lắng nghe cổng `3000`.

### 4.1. Kiểm tra bằng trình duyệt và terminal

Khi ứng dụng đã chạy, thử:

```bash
# Frontend nên phục vụ HTML hoặc trả redirect hợp lệ.
curl -i http://localhost:3000/

# API sẽ trả JSON hoặc lỗi xác thực/phân quyền có cấu trúc.
curl -i http://localhost:7007/api/catalog/entities

# Kiểm tra preflight CORS khi hai cổng khác origin.
curl -i -X OPTIONS \
  -H 'Origin: http://localhost:3000' \
  -H 'Access-Control-Request-Method: GET' \
  http://localhost:7007/api/catalog/entities
```

Các lệnh `curl` chỉ giúp quan sát HTTP; một số API yêu cầu token và có thể trả `401 Unauthorized` hoặc `403 Forbidden` ngay cả khi router hoạt động tốt. Ngược lại, `connection refused` cho thấy không kết nối được tới host/port, cần kiểm tra process/backend trước khi xem permission. Trên Windows PowerShell có thể dùng `curl.exe` để bảo đảm gọi đúng chương trình curl.

Mở DevTools → **Network** trên trình duyệt, tải trang Catalog rồi tìm URL thực tế của request `/api/catalog/entities`. So sánh URL đó với `backend.baseUrl` đang mong đợi; đây là cách nhanh nhất phát hiện frontend đang gọi API về sai domain hoặc cổng.

## 5. Chọn mô hình URL cho production

Việc xác định URL cần bắt đầu từ **trải nghiệm truy cập mong muốn**, sau đó mới ánh xạ đến các cổng nội bộ. Hai mô hình sau đều có thể dùng với Backstage.

### 5.1. Một domain cho frontend và backend

Người dùng truy cập `https://portal.example.com`. Reverse proxy/Ingress cung cấp giao diện tại `/` và định tuyến API tại `/api/*`.

```mermaid
flowchart TB
    U["Trình duyệt / Identity Provider"]
    U -->|"HTTPS :443<br/>portal.example.com"| I["Reverse proxy / Ingress"]
    I -->|"GET /, /catalog, assets..."| F["Frontend static assets<br/>hoặc app được backend phục vụ"]
    I -->|"GET/POST /api/*"| B["Backstage backend<br/>HTTP :7007"]
    B -->|"TCP :5432 nội bộ"| DB[("PostgreSQL")]
```

Cấu hình phía Backstage:

```yaml
# app-config.production.yaml — URL công khai mẫu
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com
```

**Tại sao hai baseUrl trùng nhau?** Vì một domain công khai có thể phục vụ cả frontend và API theo **path**; backend plugin vẫn dùng các route dưới `/api/*`. Ở phía mạng nội bộ, Ingress chuyển tiếp API đến port `7007`. Nếu backend cũng phục vụ assets đã build, proxy có thể chuyển toàn bộ lưu lượng đến backend; nếu assets nằm ở CDN/web server, chỉ route `/api/*` đi đến backend.

Ưu điểm của cùng origin là giảm cấu hình CORS và cookie giữa nhiều domain. Nhưng vẫn phải hoàn thành cấu hình authentication/authorization, TLS và các HTTP headers phù hợp.

### 5.2. Hai domain riêng cho frontend và backend

Trong một số hệ thống, nhóm frontend triển khai ở `https://portal.example.com` còn nhóm platform vận hành API ở `https://api.portal.example.com`:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://api.portal.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

Bản đồ kết nối:

```text
Browser ── HTTPS :443 ──► portal.example.com       (frontend)
   │
   └────── HTTPS :443 ──► api.portal.example.com   (reverse proxy)
                              │
                              └── HTTP :7007 ──► Backstage backend
```

Lúc này browser thực hiện yêu cầu **cross-origin**, nên CORS, cookie/credentials, DNS, chứng chỉ TLS và redirect URI của nhà cung cấp đăng nhập cần nhất quán. Nếu frontend `https` cố gọi backend `http`, trình duyệt có thể chặn dưới dạng **mixed content**. Vì thế production nên sử dụng HTTPS cho cả hai URL công khai dù lưu lượng nội bộ proxy → pod có thể đi HTTP.

Không được đặt `backend.baseUrl: http://backstage-backend:7007` trong frontend được phục vụ cho laptop ở ngoài cluster, trừ khi hostname đó thực sự phân giải được và có thể truy cập từ laptop. Địa chỉ service nội bộ thuộc về cấu hình proxy/routing giữa các thành phần server.

### 5.3. So sánh nhanh

| Thuộc tính | Local hai cổng | Production một domain | Production hai domain |
| --- | --- | --- | --- |
| `app.baseUrl` | `http://localhost:3000` | `https://portal.example.com` | `https://portal.example.com` |
| `backend.baseUrl` | `http://localhost:7007` | `https://portal.example.com` | `https://api.portal.example.com` |
| `backend.listen.port` | `7007` | `7007` (nội bộ) | `7007` (nội bộ) |
| CORS | Cần do khác port | Cùng origin với frontend | Cần do khác host |
| Cổng người dùng truy cập | `3000` và `7007` | `443` | `443` trên hai tên miền |
| Cổng PostgreSQL | `5432`, nội bộ | `5432`, nội bộ | `5432`, nội bộ |

Tên miền trong bảng là **ví dụ**. Khi áp dụng, dùng domain, certificate, routing và môi trường DNS thực tế của tổ chức.

## 6. Docker, Kubernetes và cổng được ánh xạ

Trong container, có ba khái niệm cần phân biệt:

1. **Application listen port:** cổng mà process Backstage lắng nghe, ví dụ `7007`.
2. **Container/Service port:** cổng mà runtime container hoặc Kubernetes Service phơi bày cho các thành phần trong mạng nội bộ.
3. **Public port:** cổng client truy cập qua Ingress/load balancer, thường `443` cho HTTPS.

Ví dụ Docker development, biểu diễn ánh xạ `hostPort:containerPort`:

```yaml
# Một phần cấu hình Docker Compose minh họa
services:
  backstage-backend:
    image: example/backstage-backend:dev
    ports:
      - "7007:7007"
    # backend.listen.host cần nhận kết nối từ ngoài container
```

Mapping này cho phép máy host gọi `http://localhost:7007`; chính process trong container vẫn phải lắng nghe ở cổng `7007` trên interface phù hợp. Ở production, thông thường chỉ proxy/Ingress cần có kết nối đến backend; không cần công khai port `7007` ra Internet.

Ví dụ Kubernetes Service nội bộ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: backstage-backend
spec:
  type: ClusterIP
  selector:
    app: backstage-backend
  ports:
    - name: http
      port: 80
      targetPort: 7007
```

Đoạn này **chỉ tạo Service**, giả định Deployment đã có pod mang label `app: backstage-backend`, container thực sự lắng nghe ở `7007`, và Ingress được cấu hình riêng. Trong cluster, proxy có thể gọi `http://backstage-backend:80`; từ bên ngoài, người dùng gọi `https://portal.example.com`. Trường `backend.baseUrl` phải phản ánh URL công khai, **không lấy nguyên giá trị ClusterIP hay service port 80**.

Đối với PostgreSQL:

- Backend kết nối qua hostname PostgreSQL nội bộ và cổng `5432` hoặc cổng DB thực tế.
- Frontend không mở kết nối database và không cần biết hostname/port PostgreSQL.
- Secrets và thông tin DB được cấp cho backend qua cơ chế cấu hình/secret phù hợp, không nhúng vào bundle JavaScript của frontend.
- Nếu dùng managed PostgreSQL, cổng hoặc yêu cầu TLS có thể khác, nhưng nguyên tắc chỉ cho backend truy cập vẫn giữ nguyên.

## 7. URL ảnh hưởng thế nào đến Catalog, Templates, TechDocs và đăng nhập?

### 7.1. Software Catalog và metadata sở hữu

Catalog frontend gọi API Catalog của backend để tìm entity, quan hệ ownership và metadata. Ví dụ khi frontend hiển thị `payments-api`, client có thể gọi:

```text
GET {backend.baseUrl}/api/catalog/entities?filter=kind=component
```

Nếu `backend.baseUrl` sai, Catalog UI không lấy được entity dù PostgreSQL và nguồn `catalog-info.yaml` vẫn đúng. Nên kiểm tra endpoint đã gọi trong DevTools trước khi thay đổi metadata hoặc luồng đồng bộ Catalog.

### 7.2. Software Templates (Scaffolder)

Software Templates frontend sử dụng API Scaffolder để liệt kê template, tạo và theo dõi task. Một lỗi URL sẽ khiến biểu mẫu vẫn hiển thị nhưng quá trình tạo task thất bại ngay khi gửi request hoặc khi lấy trạng thái task. Sau khi xác nhận URL và route đúng, mới kiểm tra quyền, template actions, Git credentials và các integration mà task cần.

### 7.3. TechDocs

TechDocs frontend hiển thị nội dung thông qua API TechDocs/backend hoặc cơ chế phục vụ tương ứng. Nếu backend URL sai, giao diện Reader không tải được nội dung dù CI đã build và publish tài liệu lên object storage thành công. Cần phân biệt **lỗi đường gọi API** với **lỗi artifacts không tồn tại** tại kho tài liệu.

### 7.4. Identity provider và redirect/callback

Một luồng đăng nhập thường đi qua frontend, các endpoint auth của backend và identity provider (IdP). Backend URL công khai có thể tham gia cấu thành callback URL của provider, tùy cách tích hợp và cấu hình auth.

Ví dụ sơ đồ logic:

```mermaid
sequenceDiagram
    actor User as Lập trình viên
    participant Web as Frontend
    participant Auth as Backend Auth API
    participant IdP as Identity Provider

    User->>Web: Mở portal.example.com
    Web->>Auth: Gọi endpoint đăng nhập
    Auth-->>Web: Bắt đầu luồng xác thực
    Web->>IdP: Chuyển hướng/hiển thị trang đăng nhập
    IdP->>Auth: Callback về URL đã đăng ký
    Auth-->>Web: Trả kết quả phiên/định danh theo flow
```

Với các provider dùng redirect URI, phải đăng ký **đúng URL callback mà cấu hình Backstage/provider yêu cầu**, gồm scheme, hostname, cổng (nếu khác mặc định) và path. Không tự suy đoán callback bằng cách thêm một suffix chung cho mọi provider; mỗi provider/plugin có đường dẫn và flow riêng. Sai URL có thể gây `redirect_uri_mismatch` hoặc quay vòng đăng nhập. Các chi tiết cookies, SameSite, Secure và CORS cần phù hợp topology hai domain nếu sử dụng.

## 8. Quy trình xác định URL và cổng trước khi khởi chạy

Với mỗi môi trường `local`, `staging`, `production`, ghi các giá trị vào bảng kiểm thiết kế:

| Câu hỏi | Ví dụ production một domain |
| --- | --- |
| Trình duyệt mở portal ở đâu? | `https://portal.example.com` |
| Trình duyệt gọi API Backstage ở đâu? | `https://portal.example.com/api/*` |
| DNS công khai giải quyết tới đâu? | IP/load balancer của Ingress |
| Ai kết thúc TLS cổng 443? | Reverse proxy hoặc Ingress |
| Process backend lắng nghe cổng nào? | `7007` |
| Proxy route `/api/*` tới đích nào? | `backstage-backend:7007` hoặc Service tương ứng |
| Frontend được phục vụ thế nào? | Static assets qua backend hoặc web server/CDN |
| DB kết nối từ đâu? | Backend đến PostgreSQL nội bộ `5432` |
| Có cross-origin request không? | Không, nếu frontend và API cùng scheme/host/port |
| Callback đăng nhập trỏ về URL nào? | URL thực tế provider yêu cầu trên domain backend công khai |

Một chuỗi quyết định có thể áp dụng:

1. **Chọn URL công khai** cho portal và backend. Xác nhận DNS và chứng chỉ TLS.
2. **Chọn topology**: chung origin hay khác origin; frontend static assets chạy ở đâu.
3. **Cấu hình Backstage**: `app.baseUrl`, `backend.baseUrl`, `backend.listen` và CORS.
4. **Cấu hình network**: local port mapping, Service, Ingress, path forwarding, firewall.
5. **Cấu hình auth và integration**: callback redirect, allowed origins, các endpoint ngoài và secrets.
6. **Xác minh end-to-end**: mở UI bằng browser thật, gọi API, thử Catalog/Template/TechDocs và đăng nhập.

Nếu ứng dụng chạy sau reverse proxy, cần forward thông tin host/protocol phù hợp để xử lý redirect và xác định nguồn request đúng. Kiểm tra cấu hình trusted proxy/forwarded headers theo hạ tầng đang dùng, đặc biệt khi TLS dừng tại proxy còn backend nhận HTTP.

## 9. Kiểm tra và xử lý sự cố theo triệu chứng

### 9.1. Các bước kiểm tra từ ngoài vào trong

**Bước 1 — URL frontend:** Mở `app.baseUrl` trong trình duyệt. Nếu không tải được, kiểm tra DNS, TLS, port công khai và route web/static assets.

**Bước 2 — Backend:** Mở hoặc gọi endpoint API công khai qua `backend.baseUrl`. Chú ý rằng endpoint có thể trả `401/403` nếu cần đăng nhập; đây là dấu hiệu khác hoàn toàn với lỗi network `ECONNREFUSED` hoặc DNS.

**Bước 3 — Network panel:** Trên DevTools, xem request URL, status và response. Kiểm tra frontend có đang gọi nhầm `localhost`, port `7007` không được expose hay path `/api` bị lặp/mất.

**Bước 4 — CORS/HTTPS:** Nếu trình duyệt báo CORS, so sánh chính xác origin (scheme + host + port) và header response. Nếu báo mixed content, đổi sang URL API HTTPS công khai.

**Bước 5 — Router/plugin:** Nếu API có kết nối nhưng trả `404`, kiểm tra proxy route `/api/*`, plugin backend đã đăng ký, path yêu cầu đúng và có cấu hình rewrite không mong muốn.

**Bước 6 — Auth và phụ thuộc:** Khi request đã tới API, mới kiểm tra `401/403`, token, quyền, PostgreSQL, SCM, TechDocs publisher và task logs.

### 9.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân liên quan URL/port | Hướng xử lý |
| --- | --- | --- |
| Frontend chạy nhưng Catalog chỉ hiện lỗi tải dữ liệu | `backend.baseUrl` chỉ tới host/port không truy cập được | Kiểm tra Request URL trong Network và URL API công khai |
| Browser gọi `http://localhost:7007` khi portal ở cloud | “localhost” trỏ tới máy người dùng | Dùng domain backend có thể truy cập từ browser |
| `ECONNREFUSED` tới backend | Process chưa chạy, bind sai interface, port mapping sai | Kiểm tra `backend.listen`, container port, Service và proxy |
| `404` cho `/api/catalog/entities` | Ingress chưa route `/api`, path rewrite sai hoặc Catalog backend chưa đăng ký | Xem mapping route và plugin registration |
| Lỗi CORS khi frontend `:3000` gọi backend `:7007` | `backend.cors.origin` khác origin thực của frontend | Sửa scheme/host/port; kiểm tra preflight và credentials |
| Browser báo “Mixed Content” | Frontend HTTPS gọi API HTTP | Truy cập backend qua HTTPS công khai |
| Login báo `redirect_uri_mismatch` | Callback đăng ký tại IdP khác URL thực tế | Đối chiếu cấu hình provider, backend URL và callback |
| Backend khỏe nhưng TechDocs không đọc được | Có thể sai API URL **hoặc** thiếu artifacts | Xác minh API routing trước, sau đó kiểm tra build/publisher/storage |
| `502 Bad Gateway` qua Ingress | Proxy không gọi được upstream, nhầm `port`/`targetPort` | Kiểm tra địa chỉ service và cổng lắng nghe trong container |
| Local dùng `127.0.0.1` nhưng CORS cho `localhost` | Hai host là hai origin khác nhau | Chọn một hostname nhất quán hoặc cấu hình origin được hỗ trợ |

Lưu ý: không dùng việc tắt bảo vệ CORS trong trình duyệt hay đặt wildcard origin một cách tùy tiện để “sửa” sự cố. Cần đưa cấu hình về đúng URL công khai và chính sách nguồn được phép, đồng thời giữ nguyên cơ chế authentication/authorization phù hợp.

## 10. Bài thực hành: thiết kế và chứng minh bản đồ cổng

### Tình huống A — Local developer portal

Bạn cần mở Catalog ở laptop và backend dùng port `7007`.

- Cấu hình `app.baseUrl = http://localhost:3000`.
- Cấu hình `backend.baseUrl = http://localhost:7007`, `backend.listen.port = 7007`.
- Cấu hình `backend.cors.origin = http://localhost:3000`.
- Mở frontend; xem Network khi vào Catalog; xác minh request gọi `localhost:7007/api/catalog/...`.
- Thử thay URL frontend thành `http://127.0.0.1:3000` trong khi CORS vẫn là `localhost`. Ghi nhận khác biệt origin và khôi phục cấu hình nhất quán.

**Kết quả mong đợi:** bạn chỉ ra được vì sao hai tiến trình có hai cổng và vì sao CORS cần thiết ngay cả khi chạy trên cùng laptop.

### Tình huống B — Production qua Ingress

Doanh nghiệp cung cấp portal tại `https://portal.example.com`. Frontend assets và Backstage API được đưa ra bằng cùng domain; backend container chạy `7007`.

- Chọn `app.baseUrl` và `backend.baseUrl` cùng bằng `https://portal.example.com`.
- Giữ backend lắng nghe `0.0.0.0:7007` trong container.
- Phơi bày HTTPS `443` qua Ingress; route `/api/*` tới backend service, và `/` tới nơi phục vụ frontend.
- Kiểm tra trong DevTools rằng API URL là `https://portal.example.com/api/...`, không có `:7007` và không có hostname nội bộ.
- Thử truy cập Catalog, mở TechDocs và bắt đầu một Software Template; theo dõi route API tương ứng.

**Kết quả mong đợi:** browser chỉ cần biết domain công khai; cổng backend nội bộ và cổng DB không lộ ra Internet.

### Tình huống C — Tìm lỗi khi thay đổi môi trường

Ban đầu frontend ở `https://portal.example.com`, API chuyển sang `https://api.portal.example.com` nhưng người vận hành chỉ thay DNS/Ingress mà không cập nhật Backstage.

Hãy chỉ rõ các giá trị phải đối chiếu: `backend.baseUrl` cần trỏ tới domain API mới; `backend.cors.origin` vẫn cho phép origin của frontend; callback/redirect liên quan auth và cookies cần được kiểm tra; Network panel phải cho thấy API đi đến đúng hostname. Không giải quyết sự cố bằng cách thay `backend.listen.port` sang `443` nếu proxy vẫn chuyển lưu lượng vào container ở `7007`.

**Tiêu chí đạt:** bạn tự vẽ được tuyến `browser → public URL → proxy/Ingress → backend port → plugin API → database/hệ thống ngoài`, biết phân biệt lỗi tuyến mạng với lỗi quyền, và giải thích được vị trí của mỗi cấu hình.

## 11. Ghi nhớ khi khởi tạo Backstage

- `app.baseUrl` là URL **frontend mà người dùng mở**; `backend.baseUrl` là URL **API mà browser/client có thể gọi**.
- `backend.listen.port` là **cổng của process backend**. Cổng HTTPS công khai qua Ingress/reverse proxy có thể hoàn toàn khác.
- Khi frontend và backend khác origin, `backend.cors.origin` phải khớp với origin frontend. CORS chỉ xử lý yêu cầu cross-origin của browser; không thay thế đăng nhập hay phân quyền.
- Frontend có thể dùng `3000` khi phát triển; backend thường dùng `7007`; database như PostgreSQL thường ở `5432` **trong mạng riêng**. Không bắt buộc giữ các cổng mẫu nếu tổ chức có quy ước khác.
- Backstage tích hợp Catalog, Scaffolder, TechDocs và identity provider qua backend API, nên thay đổi URL/domain phải được kiểm tra cùng **API routing, redirect/callback, TLS, DNS và cấu hình mạng**.

## Tài liệu tham khảo

- [Backstage — Configuration](https://backstage.io/docs/conf/): hệ thống cấu hình và cách áp dụng cấu hình theo môi trường.
- [Backstage — Deployment](https://backstage.io/docs/deployment/): các cách triển khai Backstage ngoài môi trường local.
- [Backstage — Architecture Overview](https://backstage.io/docs/overview/architecture-overview/): frontend, backend, plugin và database.
- [Backstage — Authentication](https://backstage.io/docs/auth/): cấu hình provider và luồng xác thực.

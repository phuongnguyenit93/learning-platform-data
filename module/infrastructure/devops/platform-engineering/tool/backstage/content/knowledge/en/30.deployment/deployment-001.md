# Chọn mô hình triển khai backend phục vụ frontend hoặc các phần tách riêng

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Triển khai  
> **Mục tiêu:** Chọn topology triển khai Backstage phù hợp với quy mô, hiệu năng và yêu cầu vận hành. Bài học so sánh backend phục vụ cả frontend, frontend static tách riêng, backend scale ngang và backend chia theo nhóm plugin; đồng thời giải thích routing, discovery, database, container, Kubernetes và lộ trình chuyển đổi.

## 1. Vì sao cần chọn topology trước khi triển khai?

Backstage là developer portal gồm frontend app, backend plugins, core services và các hệ thống dữ liệu/phụ trợ. Trong môi trường phát triển, frontend và backend thường chạy thành hai process để thuận tiện hot reload. Khi triển khai production, hai process này có thể được đóng gói vào một deployment, tách thành các deployment riêng hoặc chia backend thành nhiều nhóm dịch vụ.

Topology quyết định:

- Request từ browser đi tới frontend và backend qua đường nào.
- Thành phần nào phục vụ file tĩnh của ứng dụng.
- Backend nào sở hữu plugin và xử lý API tương ứng.
- Các backend replica chia sẻ database, cache và search service ra sao.
- Plugin tìm địa chỉ backend khác bằng cơ chế discovery nào.
- Cách triển khai, scale, rollback, quan sát và xử lý sự cố.

Không có một topology đúng cho mọi tổ chức. Hãy bắt đầu từ số lượng người dùng, lưu lượng API, khối lượng Catalog processing, Scaffolder task, yêu cầu cô lập và năng lực vận hành của platform team.

## 2. Các thành phần trong một Backstage deployment

| Thành phần | Trách nhiệm | Có thể triển khai ở đâu |
| --- | --- | --- |
| Frontend app | Giao diện React, navigation và frontend plugins | Backend app server, NGINX, CDN hoặc static hosting |
| Backend app | Khởi tạo backend instance và đăng ký plugin/module | Một hoặc nhiều container/process |
| Backend plugins | API, nghiệp vụ, tích hợp Catalog, Scaffolder, TechDocs, Search, Auth | Một backend chung hoặc các backend tách riêng |
| Database | Lưu state do plugin quản lý | PostgreSQL hoặc DBMS được hỗ trợ, thường là dịch vụ ngoài |
| Cache/search | Giảm tải và phục vụ truy vấn | Redis/Valkey, search engine hoặc dịch vụ riêng khi cần |
| Ingress/reverse proxy | TLS termination, route và load balancing | Kubernetes Ingress, gateway hoặc load balancer |
| Object storage | Lưu artifact như TechDocs đã build | S3, GCS, Azure Blob hoặc dịch vụ tương đương |

Frontend và backend là hai vai trò triển khai khác nhau. Backend package là nơi tập hợp plugin và core services; plugin vẫn giữ ranh giới logic riêng và giao tiếp qua HTTP. Một backend instance có thể chứa nhiều plugin, còn một plugin có thể được triển khai trên nhiều replica.

## 3. Bốn topology thường gặp

Có thể chia các lựa chọn chính thành bốn mô hình. Chúng có thể kết hợp với nhau:

~~~mermaid
flowchart TD
  Choice{"Chọn topology"}
  Combined["1. Frontend được backend phục vụ"]
  Static["2. Frontend static riêng"]
  Replicas["3. Một backend, nhiều replica"]
  Split["4. Nhiều backend theo nhóm plugin"]
  Choice --> Combined
  Choice --> Static
  Choice --> Replicas
  Choice --> Split
  Combined --> Note1["Đơn giản, ít thành phần"]
  Static --> Note2["CDN/static hosting, config build-time"]
  Replicas --> Note3["Scale ngang, dùng chung external state"]
  Split --> Note4["Cô lập workload, discovery và routing phức tạp"]
~~~

- **Backend phục vụ frontend:** một backend deployment phục vụ cả API và static frontend thông qua App Backend plugin.
- **Frontend static riêng:** frontend được build thành static bundle và phục vụ bởi NGINX/CDN; backend chỉ phục vụ API.
- **Một backend, nhiều replica:** nhiều instance giống nhau chạy sau load balancer và chia sẻ database cùng các dịch vụ ngoài.
- **Nhiều backend theo nhóm plugin:** Catalog, Search, Scaffolder, TechDocs hoặc các nhóm nghiệp vụ chạy trên backend deployment riêng.

Lựa chọn frontend riêng và backend nhiều nhóm plugin là hai quyết định độc lập. Có thể giữ một backend chung nhưng tách frontend; hoặc giữ frontend được backend phục vụ trong khi chia backend thành nhiều deployment và dùng gateway/reverse proxy.

## 4. Mô hình 1 — Backend phục vụ cả frontend và API

Đây là mô hình mặc định phổ biến của ứng dụng Backstage được tạo bằng create-app. Backend cài plugin @backstage/plugin-app-backend; plugin này phục vụ static frontend app cùng các API backend.

~~~mermaid
flowchart TD
  Browser["Browser"]
  Ingress["HTTPS Ingress / Load Balancer"]
  Backend["Backstage backend<br/>App Backend + API plugins"]
  DB[("PostgreSQL")]
  Cache[("Cache / Search nếu cần")]
  Browser --> Ingress --> Backend
  Backend --> DB
  Backend --> Cache
~~~

Ưu điểm:

- Một image và một backend deployment cần build, phát hành và vận hành.
- Cùng một origin phục vụ frontend và API, thường không cần cấu hình CORS cho browser.
- App Backend có thể inject frontend configuration theo cơ chế runtime của Backstage.
- Ít thành phần mạng, ít điểm phải cấu hình discovery.
- Phù hợp với portal mới, quy mô nhỏ đến vừa và đội vận hành muốn giữ kiến trúc đơn giản.

Đánh đổi:

- Frontend static traffic đi qua backend process.
- Frontend và backend có cùng chu kỳ phát hành.
- Scale frontend traffic cũng làm tăng số backend replica dù API workload có thể không tăng tương ứng.
- Nếu một plugin nặng tài nguyên, nó có thể ảnh hưởng các plugin khác trong cùng backend instance.

Ví dụ backend entrypoint:

~~~typescript
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-search-backend'));

// App Backend serves the frontend and should be registered last.
backend.add(import('@backstage/plugin-app-backend'));

backend.start();
~~~

Đăng ký App Backend sau các API plugin vì nó phục vụ nội dung frontend và fallback cho HTML5 navigation. Kiểm tra cấu trúc entrypoint thực tế của ứng dụng, vì một số app có thể đăng ký thêm module hoặc plugin khác.

## 5. Khi nào nên bắt đầu bằng mô hình backend phục vụ frontend?

Chọn mô hình này khi:

- Portal mới triển khai và chưa có số liệu chứng minh cần tách frontend.
- Một nhóm platform chịu trách nhiệm cả frontend và backend.
- Lưu lượng static asset chưa tạo áp lực đáng kể lên backend.
- Muốn giảm số deployment, route và pipeline phát hành.
- Cần cơ chế runtime config đơn giản của App Backend.

Đừng tách frontend chỉ vì frontend và backend là hai package khác nhau trong monorepo. Package boundary trong source code không bắt buộc phải trở thành deployment boundary.

## 6. Mô hình 2 — Frontend static riêng, backend chỉ phục vụ API

Khi muốn phục vụ static assets từ CDN hoặc static hosting, có thể build frontend thành một thư mục static và deploy riêng. Backend tiếp tục chạy các plugin API.

~~~mermaid
flowchart TD
  Browser["Browser"]
  CDN["CDN / NGINX<br/>Frontend static bundle"]
  Ingress["Ingress / API Gateway"]
  Backend["Backstage backend<br/>API plugins"]
  DB[("PostgreSQL")]
  Browser --> CDN
  Browser --> Ingress
  Ingress --> Backend
  Backend --> DB
~~~

Lợi ích:

- CDN có thể cache static assets gần người dùng.
- Frontend có thể scale và phát hành độc lập với API backend.
- Static traffic không chiếm connection/process capacity của backend.
- Backend deployment tập trung vào API, integration và nghiệp vụ.

Đổi lại:

- Cần quản lý hai artifact/deployment.
- Cần cấu hình routing giữa static host và backend API.
- Cần đồng bộ public URL, auth callback, CORS nếu khác origin và cache headers.
- Frontend config không còn được App Backend inject runtime; cấu hình frontend phải được cung cấp khi build bundle.

## 7. Tách App Backend đúng cách

Theo hướng dẫn Docker của Backstage, khi frontend được phục vụ riêng, thực hiện các bước sau:

1. Xóa file plugin registration của App Backend nếu ứng dụng có file đó, ví dụ packages/backend/src/plugins/app.ts.
2. Bỏ dòng đăng ký backend.add(import('@backstage/plugin-app-backend')) khỏi backend entrypoint.
3. Bỏ dependency @backstage/plugin-app-backend và dependency app workspace khỏi packages/backend/package.json nếu không còn được dùng ở backend.
4. Build frontend package thành static bundle.
5. Đưa thư mục output của frontend, thường là packages/app/dist, vào NGINX hoặc static hosting.
6. Cấu hình reverse proxy để request API đi tới backend.

Nếu vẫn giữ app workspace dependency trong backend, frontend có thể tiếp tục được build/bundle cùng backend dù App Backend đã bị bỏ. Kiểm tra dependency graph và image contents sau khi tách.

## 8. Build và phục vụ frontend static

Trong ứng dụng dùng Backstage CLI package roles, frontend production bundling tạo web bundle trong thư mục dist của frontend package. Với app package chuẩn, có thể gọi script build của workspace:

~~~bash
yarn --cwd packages/app build
~~~

Kiểm tra script trong packages/app/package.json và dùng đúng Node/Yarn version của repository. Không dùng lệnh build package library để thay cho frontend bundling; frontend package có role frontend và được CLI xử lý như app bundle.

Ví dụ NGINX tối giản:

~~~nginx
server {
  listen 8080;
  server_name _;

  root /usr/share/nginx/html;
  index index.html;

  location / {
    try_files $uri $uri/ /index.html;
  }
}
~~~

Copy nội dung của packages/app/dist vào document root của NGINX image. Dòng try_files hỗ trợ client-side routing của SPA khi browser tải trực tiếp một URL như /catalog/default/component/payments-api.

Trong production, bổ sung cấu hình cache headers theo loại asset. Các file tên chung như index.html cần cache ngắn hoặc không cache để browser nhận phiên bản mới. Asset có hash trong tên file có thể cache dài hơn vì nội dung thay đổi sẽ tạo URL mới.

## 9. Frontend configuration khi tách khỏi backend

Khi App Backend phục vụ frontend, frontend configuration có thể được inject lúc runtime. Khi static hosting, frontend config được ghi vào bundle trong quá trình build.

Điều đó dẫn tới ba quy tắc:

- Build bundle với đúng frontend config của môi trường đích, hoặc thiết kế một cơ chế config bootstrap riêng đã được kiểm thử.
- Mọi giá trị frontend nhận được đều có thể bị người dùng xem; chỉ đưa public configuration vào bundle.
- Secret, database password, OAuth client secret và token tích hợp chỉ được cấu hình ở backend/secret manager.

Ví dụ public frontend config:

~~~yaml
app:
  title: DEVOPS_BACKSTAGE
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
~~~

Ví dụ này chỉ minh họa các URL công khai. Các khóa config thực tế còn phụ thuộc plugin đang cài và schema của ứng dụng. Không đưa secret vào frontend config chỉ vì build cần giá trị đó.

Nếu cùng một frontend bundle được dùng ở nhiều môi trường, hãy xác định rõ cách inject runtime config an toàn. Đây là custom deployment concern; không giả định bundle mặc định sẽ tự đọc lại toàn bộ app-config.yaml từ backend sau khi đã tách App Backend.

## 10. Route frontend và API qua cùng origin

Một cách triển khai đơn giản là static frontend và backend API dùng chung hostname:

~~~text
Browser
  |
  | HTTPS https://portal.example.com
  v
Ingress / Reverse proxy
  |-- /, /static/* ------> CDN / NGINX
  |
  |-- /api/* ------------> Backstage backend Service
                              |
                              +--> PostgreSQL
                              +--> Redis / Search
                              +--> SCM / CI/CD / Kubernetes
~~~

Same-origin giúp tránh phần lớn cấu hình CORS giữa frontend và Backstage API. Ingress vẫn phải định tuyến đúng:

- Static route / và asset path đi tới frontend.
- API route /api/* đi tới backend.
- Các callback/webhook URL được công bố phải trỏ tới public endpoint phù hợp.
- WebSocket hoặc streaming endpoint, nếu plugin sử dụng, phải được proxy hỗ trợ đúng.

Nếu frontend và backend dùng hai origin khác nhau, cấu hình CORS allowlist theo origin thực, bật credentials chỉ khi cần và kiểm thử auth callback. CORS không thay authentication hoặc network access control.

## 11. Mô hình 3 — Một backend, nhiều replica sau load balancer

Nếu backend response chậm hoặc cần high availability, cách scale đơn giản nhất thường là chạy nhiều instance giống nhau sau load balancer.

~~~mermaid
flowchart TD
  Users["Users / Frontend"]
  LB["Load Balancer"]
  A["Backstage backend replica 1"]
  B["Backstage backend replica 2"]
  C["Backstage backend replica 3"]
  DB[("Shared external PostgreSQL")]
  Cache[("Shared cache / search services")]
  Users --> LB
  LB --> A
  LB --> B
  LB --> C
  A --> DB
  B --> DB
  C --> DB
  A --> Cache
  B --> Cache
  C --> Cache
~~~

Các replica chạy cùng phiên bản ứng dụng và cùng tập plugin. Chúng chia sẻ external database, cùng cache/search service nếu có. Backend plugins dùng database để phối hợp state và công việc giữa các instance.

Trong Kubernetes, scale có thể bắt đầu bằng tăng spec.replicas:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
  namespace: backstage
spec:
  replicas: 3
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      containers:
        - name: backstage
          image: registry.example.com/platform/backstage:1.0.0
          ports:
            - name: http
              containerPort: 7007
          envFrom:
            - secretRef:
                name: backstage-secrets
~~~

Đây là phần Deployment minh họa. Trong môi trường thực tế cần thêm resource requests/limits, security context, probes trỏ tới health endpoint đã bật, rollout strategy và secret management phù hợp.

## 12. Backend cần stateless ở cấp instance

Để scale ngang an toàn:

- Không giữ business state duy nhất trong memory của một replica.
- Dùng external PostgreSQL cho dữ liệu bền vững.
- Dùng shared cache nếu các replica cần cùng cache namespace.
- Dùng shared object storage cho artifact mà nhiều replica phải đọc.
- Đảm bảo file upload hoặc file sinh ra không chỉ tồn tại trên local filesystem của một pod.
- Xem xét scheduler/task concurrency và idempotency khi chạy nhiều replica.
- Đặt timeout và connection pool phù hợp với tổng số replica.

Nếu mỗi replica dùng SQLite in-memory hoặc local file làm nguồn dữ liệu, request được load balancer chuyển sang replica khác có thể nhìn thấy trạng thái khác hoặc mất dữ liệu sau restart.

Backend stateless không có nghĩa mọi dữ liệu đều nằm trong database. Nó có nghĩa instance có thể bị thay thế mà không làm mất state nghiệp vụ cần bảo toàn.

## 13. Khi nào scale ngang là đủ?

Ưu tiên thêm replica trước khi chia backend thành nhiều deployment. Backstage khuyến nghị đây là cách đơn giản và đáp ứng phần lớn nhu cầu tăng trưởng.

Theo dõi các tín hiệu:

- API response time tăng.
- Catalog processing bị chậm, có thể quan sát qua metric catalog.processing.duration.
- Scaffolder task chờ lâu trong queue.
- Người dùng phản ánh page load chậm.
- CPU/memory backend tăng ổn định theo tải.
- Database connection pool hoặc query latency trở thành nút thắt.

Nếu tăng replica không cải thiện do database hoặc upstream đã bão hòa, thêm backend instance có thể làm vấn đề nặng hơn. Hãy kiểm tra bottleneck trước khi tăng số lượng pod.

## 14. Mô hình 4 — Tách backend theo nhóm plugin

Với hệ thống lớn, có thể tạo nhiều backend package/deployment, mỗi backend chỉ đăng ký một nhóm plugin.

~~~mermaid
flowchart TD
  Browser["Browser / Frontend"]
  Gateway["Reverse proxy / Gateway"]
  Core["Core backend<br/>Auth + Proxy"]
  Catalog["Catalog backend<br/>Catalog + Search"]
  Automation["Automation backend<br/>Scaffolder"]
  Docs["Docs backend<br/>TechDocs"]
  DB[("External database services")]
  Storage[("Object storage")]
  Browser --> Gateway
  Gateway --> Core
  Gateway --> Catalog
  Gateway --> Automation
  Gateway --> Docs
  Core --> DB
  Catalog --> DB
  Automation --> DB
  Docs --> DB
  Docs --> Storage
~~~

Ví dụ nhóm workload:

| Backend | Plugin group | Lý do tách |
| --- | --- | --- |
| Core | Auth, Proxy và plugin nền | Đường truy cập chung của portal |
| Catalog/Search | Catalog processors, entity providers, Search | Catalog ingestion hoặc indexing nặng |
| Automation | Scaffolder và task workers | Template/task có tải CPU hoặc queue riêng |
| Documentation | TechDocs backend | Đọc artifact, cache và truy cập object storage |

Không cần chia đúng các nhóm này. Hãy tách theo workload, ranh giới bảo mật và nhu cầu release thực tế của tổ chức.

Lợi ích:

- Scale Catalog độc lập với Scaffolder.
- Deploy hoặc rollback một nhóm plugin mà ít ảnh hưởng nhóm khác.
- Cô lập tài nguyên và credential của workload.
- Có thể đặt network policy riêng cho backend truy cập hệ thống nhạy cảm.
- Dễ phân bổ team ownership và SLO theo workload.

Đánh đổi:

- Nhiều backend package, image, deployment và pipeline hơn.
- Phải định tuyến request tới đúng backend.
- Cần discovery cho giao tiếp backend-to-backend.
- Cần xử lý frontend-to-backend routing.
- Debug distributed request, authentication và tracing phức tạp hơn.
- Cần phối hợp database migration và phiên bản API giữa các nhóm.

## 15. Tạo nhiều backend package trong monorepo

Mỗi backend deployment là một backend package riêng, có entrypoint và dependency riêng. Ví dụ:

~~~text
packages/
  app/
  backend-core/
    package.json
    src/index.ts
  backend-catalog/
    package.json
    src/index.ts
  backend-automation/
    package.json
    src/index.ts
~~~

Ví dụ Catalog backend:

~~~typescript
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-search-backend'));

backend.start();
~~~

Ví dụ Automation backend:

~~~typescript
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));

backend.start();
~~~

Mỗi package chỉ cài dependency cần thiết cho backend đó. Module mở rộng một plugin phải được đăng ký trong cùng backend có plugin mục tiêu. Ví dụ Catalog module phải được đưa vào backend chứa Catalog plugin.

Build và deploy từng backend package thành artifact riêng. Với Docker, có thể dùng cùng quy trình host build/backend bundle của Backstage nhưng cần Dockerfile/build context phù hợp cho từng package. Không mặc định Dockerfile của packages/backend sẽ tự build các package backend mới.

## 16. DiscoveryService cho backend-to-backend routing

Khi các plugin ở các backend khác nhau cần gọi nhau, chúng không thể dùng import nội bộ hoặc giả định tất cả plugin nằm trong cùng process. Chúng giao tiếp qua HTTP.

DiscoveryService cung cấp URL cho plugin khác:

- getBaseUrl(pluginId) trả internal URL phù hợp cho backend-to-backend communication.
- getExternalBaseUrl(pluginId) trả URL mà frontend hoặc hệ thống bên ngoài có thể truy cập.

Trong mô hình split backend, cần custom implementation hoặc cấu hình discovery để ánh xạ plugin ID tới đúng backend service. Ví dụ, request tới plugin catalog phải được gửi tới Catalog backend thay vì Core backend.

Backstage có HostDiscovery và cấu hình discovery.endpoints cho một số cách override URL. Khi topology phức tạp, kiểm tra API của phiên bản dự án và xác định rõ internal/external endpoint cho từng plugin.

Không cache discovery URL quá sớm nếu deployment có thể đổi endpoint. Discovery API được thiết kế để hỏi URL ngay trước khi gửi request để hỗ trợ routing linh hoạt.

## 17. Frontend-to-backend routing khi backend đã tách

Ngay cả khi backend plugin biết URL của nhau, frontend vẫn cần biết request tới plugin nào phải đi đâu.

Có hai hướng phổ biến:

1. **Reverse proxy/gateway:** frontend gọi một base URL chung; proxy định tuyến /api/<pluginId> tới backend sở hữu plugin đó.
2. **Custom DiscoveryApi:** frontend hỏi discovery implementation để nhận base URL của backend tương ứng với plugin ID.

Ví dụ route qua reverse proxy:

~~~nginx
location /api/catalog/ {
  proxy_pass http://backstage-catalog-backend:7007/api/catalog/;
}

location /api/search/ {
  proxy_pass http://backstage-catalog-backend:7007/api/search/;
}

location /api/scaffolder/ {
  proxy_pass http://backstage-automation-backend:7007/api/scaffolder/;
}

location /api/ {
  proxy_pass http://backstage-core-backend:7007/api/;
}
~~~

Đây là cấu hình minh họa. Kiểm tra trailing slash, path rewrite, request headers, streaming, timeout và WebSocket nếu plugin cần. Tất cả public routes phải đi qua cùng lớp xác thực/TLS đã thiết kế.

Backstage cũng có Gateway Backend plugin trong tài liệu hiện hành để tập trung frontend request routing trong deployment gateway. Nếu chọn hướng này, xác minh package và API được hỗ trợ trong đúng Backstage release. Gateway không thay thế việc cấu hình DiscoveryService cho internal calls.

## 18. Plugin giao tiếp qua HTTP và service-to-service auth

Plugin Backstage có ranh giới runtime độc lập. Khi plugin cần dữ liệu từ plugin khác, dùng API/network call theo contract được công bố.

Trong split backend:

- Giữ default authentication policy của backend.
- Dùng service-to-service authentication của Backstage cho request giữa plugin.
- Cấu hình internal service URL chỉ có thể truy cập trong private network.
- Không dùng static token quyền rộng chung cho mọi backend.
- Bảo đảm reverse proxy/gateway không bỏ Authorization header hoặc làm sai route.
- Đặt timeout, retry và idempotency cho lời gọi liên backend.
- Propagate request ID/trace context để điều tra request xuyên nhiều deployment.

Tách backend không làm mất nhu cầu authorization. Backend nhận request vẫn phải kiểm tra credential và permission theo hành động/resource.

## 19. Database và dữ liệu khi chia backend

Mỗi plugin có logical database riêng theo plugin scope. Nhiều plugin thường có thể dùng chung một DBMS instance PostgreSQL, nhưng không nên truy cập trực tiếp bảng của plugin khác.

Khi chia backend:

- Dùng external database service có độ sẵn sàng phù hợp.
- Giữ plugin database name/prefix nhất quán giữa các replica của cùng plugin.
- Không để mỗi replica tạo một database riêng không chia sẻ.
- Quản lý migration theo release của plugin/backend sở hữu schema.
- Xác định thứ tự migration khi deploy nhiều backend.
- Chọn connection pool theo tổng số replica để tránh vượt giới hạn DB.
- Backup database và kiểm thử restore độc lập với backend container.

Nếu hai backend package cài cùng plugin ID trong cùng một deployment environment, hãy kiểm tra cách đặt plugin database và schema để tránh hai nhóm code cùng quản lý một schema theo các phiên bản không tương thích.

## 20. TechDocs là ví dụ về tách workload và artifact

TechDocs có thể minh họa một kiểu tách khác: tách quá trình build tài liệu khỏi request-time backend.

Trong môi trường nhỏ, TechDocs có thể build tài liệu và phục vụ file theo cấu hình cơ bản. Với production, Backstage khuyến nghị CI/CD build tài liệu từ repository, publish static files lên cloud object storage, còn techdocs-backend chỉ đọc artifact để phục vụ TechDocs Reader.

~~~mermaid
flowchart LR
  Repo["Docs in Git repository"]
  CI["CI/CD build TechDocs"]
  Storage[("S3 / GCS / Azure Blob")]
  Backend["techdocs-backend"]
  Reader["TechDocs Reader"]
  Repo --> CI --> Storage
  Reader --> Backend --> Storage
~~~

Phân quyền storage:

- CI pipeline cần quyền write để publish tài liệu.
- techdocs-backend chỉ cần quyền read để phục vụ tài liệu.
- Browser không nên được cấp quyền đọc trực tiếp object storage nếu tài liệu không public.
- Có thể cache response từ storage nếu độ trễ lớn.

Đây là cách tách workload build và read path; không bắt buộc phải tách toàn bộ Backstage backend chỉ để dùng TechDocs.

## 21. Build Docker image cho backend

Backstage cung cấp Dockerfile mẫu trong packages/backend/Dockerfile. Hướng dẫn chính thức khuyến nghị host build vì build nhanh hơn và cache hiệu quả hơn trong nhiều trường hợp.

Quy trình thường dùng từ repository root:

~~~bash
yarn install --immutable
yarn tsc
yarn build:backend
docker image build . -f packages/backend/Dockerfile --tag backstage:1.0.0
~~~

Build context phải là repository root để Docker truy cập root package.json, yarn.lock, .yarn và các package cần thiết.

Node version dùng khi build phải khớp Node base image của Dockerfile. Native modules có thể lỗi runtime nếu hai môi trường dùng Node version không tương thích.

Nếu backend được chia thành nhiều package, mỗi package cần backend bundle và image artifact tương ứng. Có thể tái sử dụng quy trình build chung bằng tham số package, Dockerfile template hoặc build pipeline nội bộ, nhưng phải xác minh bundle cuối chỉ chứa plugin/module cần thiết.

## 22. Kubernetes Service và Ingress

Trong Kubernetes, Deployment quản lý pod replica; Service cung cấp địa chỉ ổn định trong cluster; Ingress hoặc load balancer nhận traffic bên ngoài.

Ví dụ Service nội bộ cho backend:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: backstage-backend
  namespace: backstage
spec:
  type: ClusterIP
  selector:
    app: backstage
  ports:
    - name: http
      port: 7007
      targetPort: 7007
~~~

Ví dụ Ingress route cùng origin khi backend phục vụ cả frontend:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: backstage
  namespace: backstage
spec:
  rules:
    - host: portal.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: backstage-backend
                port:
                  number: 7007
~~~

Khi frontend static được tách riêng, tạo Service cho NGINX/static hosting và route frontend tới Service đó; route /api tới backend Service. Khi backend split, route /api/catalog, /api/search, /api/scaffolder tới đúng backend Service.

Các manifest trên là skeleton để hiểu routing, không phải bộ manifest production hoàn chỉnh. Bổ sung TLS, secret, resource limits, security context, probes, NetworkPolicy, autoscaling và policy của ingress controller đang dùng.

## 23. Bảo mật và network boundary cho từng mô hình

| Vùng | Yêu cầu |
| --- | --- |
| Browser-facing frontend | HTTPS, CSP, public config không chứa secret |
| Ingress/gateway | TLS, route allowlist, header forwarding và access logging |
| Backend Service | Private network; chỉ nhận traffic từ ingress/gateway và backend được phép |
| Backend-to-backend | Service authentication, authorization, timeout và tracing |
| PostgreSQL | Không public; credential riêng và backup |
| Cache/search | Private network, authentication và giới hạn truy cập |
| Object storage | CI write, backend read; browser chỉ truy cập nếu tài liệu được phép public |
| Container image | Pin version/digest, scan vulnerability, chạy non-root khi phù hợp |

Một topology nhiều backend không tự động an toàn hơn. Nếu mọi service đều mở public hoặc dùng credential chung, ranh giới bảo mật vẫn yếu. Chia backend chỉ tạo lợi ích khi đi kèm network policy, permission và credential riêng phù hợp.

Không bật Guest auth provider trong production. Không expose trực tiếp backend port, database hoặc internal service ra Internet chỉ để frontend truy cập; hãy route qua ingress/gateway có kiểm soát.

## 24. Quy trình chọn topology theo tín hiệu vận hành

| Tình huống | Lựa chọn nên đánh giá trước |
| --- | --- |
| Portal mới, tải thấp, ít nhóm vận hành | Backend phục vụ frontend |
| Static page load chậm do frontend asset traffic | Tách frontend lên CDN/static host |
| Backend API chậm nhưng plugin chưa có bottleneck riêng | Scale ngang cùng backend |
| Catalog processing nặng làm Scaffolder bị ảnh hưởng | Tách Catalog/Search backend sau khi đo tải |
| Scaffolder task có queue và resource profile riêng | Tách Automation backend |
| Yêu cầu cô lập credential/network theo workload | Tách backend theo trust boundary |
| TechDocs build nặng | Đưa build sang CI và publish object storage |
| Chưa có metrics hoặc tracing | Giữ topology đơn giản và bổ sung observability trước |

Đừng chia backend chỉ để mô phỏng microservices. Mỗi deployment mới thêm chi phí routing, release, alert, ownership và incident response. Hãy tách khi có một mục tiêu đo được như giảm latency, cô lập workload, cải thiện availability hoặc giới hạn quyền truy cập.

## 25. Lộ trình chuyển từ một backend sang topology tách riêng

Một lần chuyển đổi an toàn có thể theo các bước:

1. **Đo baseline:** ghi API latency, CPU/memory, Catalog processing duration, Scaffolder queue và frontend load time.
2. **Chọn workload:** xác định plugin nào cần scale/cô lập riêng và lý do.
3. **Tạo backend package mới:** chỉ đăng ký plugin/module thuộc workload đó; dọn dependencies không còn dùng ở backend cũ.
4. **Chuẩn bị database:** dùng database plugin-scoped ổn định, kiểm tra migration và quyền kết nối.
5. **Cấu hình discovery:** ánh xạ plugin ID tới internal/external URL đúng.
6. **Cấu hình routing:** ingress/gateway định tuyến frontend request; backend discovery xử lý internal calls.
7. **Kiểm tra auth:** xác minh service-to-service auth, user identity, permission và webhook callback.
8. **Deploy thử:** chạy backend mới với traffic giới hạn hoặc môi trường staging.
9. **Chuyển traffic:** đổi route cho plugin đã tách và theo dõi error/latency.
10. **Rollback:** giữ image, route và config cũ để chuyển lại nếu migration hoặc integration lỗi.

Tránh thay đổi database schema và chuyển route cùng một thời điểm nếu không có compatibility plan. Ưu tiên migration theo kiểu expand/contract để phiên bản cũ và mới có thể cùng hoạt động trong thời gian rollout.

## 26. Troubleshooting lỗi triển khai

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Frontend trả 404 sau khi tách | Static host thiếu SPA fallback | Fallback route về index.html |
| API trả 404 qua ingress | Route prefix hoặc path rewrite sai | Kiểm tra /api/<pluginId> và trailing slash |
| Frontend tải được nhưng API lỗi | backend.baseUrl hoặc proxy route sai | Kiểm tra public URL và route API |
| Config frontend không đổi sau deploy | Static bundle đã bake config từ build trước | Build lại bundle với frontend config đúng |
| Secret xuất hiện trong bundle | Đưa backend-only config vào frontend | Xóa secret, rotate credential và chuyển sang backend secret |
| Catalog backend không được gọi | DiscoveryService map plugin ID sai | Kiểm tra URL của catalog và internal/external routing |
| Plugin A gọi Plugin B trả 401 | Service-to-service auth hoặc proxy header sai | Kiểm tra credentials, auth policy và header |
| Chia backend nhưng frontend không tìm được API | Chưa custom DiscoveryApi hoặc gateway routing | Cấu hình frontend discovery hoặc reverse proxy/gateway |
| Backend replica có dữ liệu khác nhau | Dùng local SQLite/file hoặc memory làm state | Chuyển state sang external DB/shared storage |
| Thêm replica làm DB quá tải | Connection pool nhân theo replica | Tính tổng connection và điều chỉnh pool/DB capacity |
| Catalog processing không cải thiện | Bottleneck nằm ở DB hoặc upstream | Đo query, provider latency và processing duration |
| App Backend không phục vụ đúng page | App router đăng ký trước API router hoặc route conflict | Đăng ký App Backend cuối và kiểm tra route |
| TechDocs lỗi khi tách backend | Storage permissions hoặc object path sai | Kiểm tra backend read, CI write và TechDocs metadata |
| Image split backend thiếu plugin | Package dependency hoặc bundle build chưa đúng | Kiểm tra package entrypoint, dependencies và bundle contents |
| Rolling update gây lỗi request | API/schema không tương thích giữa hai version | Dùng expand/contract và rollout có kiểm soát |

## 27. Bài thực hành: chọn topology cho DEVOPS_BACKSTAGE

### Tình huống

DEVOPS_BACKSTAGE tích hợp Software Catalog, Software Templates, TechDocs, Search và nhiều DevOps provider. Ban đầu portal chạy một backend phục vụ cả frontend. Khi số Component và số lần tạo template tăng, Catalog processing bắt đầu chiếm tài nguyên backend.

### Bước 1 — Bắt đầu từ mô hình đơn giản

- Đóng gói frontend và backend trong một image.
- Đăng ký App Backend sau các API plugin.
- Dùng PostgreSQL bên ngoài.
- Đưa backend sau ingress và bật HTTPS/auth provider production.
- Thu thập metrics cho Catalog, Scaffolder và API latency.

### Bước 2 — Scale ngang trước

- Chạy hai hoặc ba backend replica giống nhau.
- Dùng chung PostgreSQL.
- Cấu hình cache/search service dùng chung nếu plugin cần.
- Kiểm tra scheduler task, Catalog processing và Scaffolder task không chạy lặp ngoài ý muốn.
- So sánh latency và resource utilization trước/sau.

### Bước 3 — Đánh giá tách Catalog

Nếu Catalog vẫn gây ảnh hưởng Scaffolder:

- Tạo packages/backend-catalog.
- Chỉ cài Catalog và Search plugin/module liên quan.
- Build/deploy image riêng.
- Đặt Catalog backend sau private Service.
- Cấu hình DiscoveryService để plugin khác tìm được Catalog backend.
- Cấu hình ingress/gateway để frontend route /api/catalog và /api/search tới backend mới.

### Bước 4 — Cân nhắc frontend static riêng

Nếu frontend asset traffic tăng:

- Bỏ App Backend khỏi backend package.
- Build packages/app thành static bundle.
- Deploy bundle lên CDN hoặc NGINX.
- Route /api/* qua gateway tới backend tương ứng.
- Build frontend với public config của đúng môi trường.
- Kiểm tra auth callback, SPA fallback và cache headers.

### Bước 5 — Kiểm thử topology mới

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Browser mở portal root | Frontend tải được |
| Browser mở trực tiếp entity URL | Static host trả index.html |
| Frontend gọi Catalog API | Gateway route tới Catalog backend |
| Scaffolder gọi Catalog nếu cần | Backend discovery tìm đúng endpoint |
| Service-to-service request | Authentication hợp lệ |
| User thiếu permission | Backend trả 403 |
| Restart một backend replica | Load balancer chuyển request tới replica còn sẵn sàng |
| Catalog backend restart | Core backend và frontend vẫn hoạt động theo mức phụ thuộc đã thiết kế |
| Database migration | Schema tương thích với rollout |
| Frontend bundle được build lại | Public config đúng môi trường, không có secret |

### Tiêu chí hoàn thành

- Mô hình triển khai được chọn dựa trên tải và yêu cầu vận hành.
- Đường đi frontend/API được thể hiện bằng sơ đồ.
- App Backend được bật/tắt đúng với mô hình.
- Database/cache/search được chia sẻ đúng giữa replica.
- Split backend có DiscoveryService và frontend routing phù hợp.
- Network/auth boundary được kiểm tra.
- Có phương án rollout và rollback.
- Có metrics để xác nhận topology mới cải thiện vấn đề ban đầu.

## 28. Checklist trước khi chốt topology production

- [ ] Đã phân biệt frontend app, backend instance, plugin và external services.
- [ ] Đã ghi rõ lý do chọn backend phục vụ frontend hay frontend static riêng.
- [ ] Đã đánh giá scale ngang trước khi chia backend.
- [ ] Đã đo Catalog processing, Scaffolder queue, API latency và frontend load.
- [ ] Nếu dùng App Backend, plugin được đăng ký sau các API routes.
- [ ] Nếu tách frontend, đã bỏ App Backend và dependency app khỏi backend.
- [ ] Frontend config được build đúng môi trường và không chứa secret.
- [ ] Static host hỗ trợ SPA fallback và cache headers phù hợp.
- [ ] API route và frontend route dùng cùng origin hoặc CORS được cấu hình cụ thể.
- [ ] Backend replicas dùng external database và shared state cần thiết.
- [ ] Không dùng local SQLite hoặc local file làm state chung cho replicas.
- [ ] Mỗi backend split chỉ cài plugin/module cần thiết.
- [ ] DiscoveryService map đúng internal/external URL theo plugin ID.
- [ ] Frontend DiscoveryApi hoặc gateway/reverse proxy định tuyến đúng.
- [ ] Service-to-service authentication và permission được giữ hoạt động.
- [ ] Database migrations tương thích trong giai đoạn rolling deployment.
- [ ] Connection pool phù hợp với tổng replica.
- [ ] Docker image được build từ đúng commit và Node version tương thích.
- [ ] Kubernetes Service chỉ mở backend trong private network.
- [ ] Ingress có TLS, route và timeout phù hợp.
- [ ] Secrets được lấy từ secret manager hoặc Kubernetes Secret.
- [ ] TechDocs artifact dùng storage phù hợp khi scale.
- [ ] Có monitoring, logs, traces và alert theo plugin/workload.
- [ ] Có rollout/rollback plan và smoke tests sau deploy.
- [ ] Có owner cho từng backend deployment và API contract.

## Tài liệu tham khảo

- [Backstage — Scaling your deployment](https://backstage.io/docs/golden-path/deployment/scaling/): horizontal scaling, separate frontend và split backend.
- [Backstage — Building a Docker image](https://backstage.io/docs/deployment/docker/): host build, multi-stage build và frontend/backend images riêng.
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/): Deployment, Service, database, Secret và Ingress.
- [Backstage — Building Backends](https://backstage.io/docs/backend-system/building-backends/): nhiều backend package, DiscoveryService và split backend routing.
- [Backstage — Backend Architecture](https://backstage.io/docs/next/backend-system/architecture/): backend instance, plugin isolation và service communication.
- [Backstage API — DiscoveryService](https://backstage.io/api/next/interfaces/_backstage_backend-plugin-api.index.DiscoveryService.html): internal và external plugin endpoint discovery.
- [Backstage API — DiscoveryApi](https://backstage.io/api/stable/types/_backstage_frontend-plugin-api.index.DiscoveryApi.html): frontend plugin backend URL discovery.
- [Backstage — Gateway Backend Plugin](https://backstage.io/api/next/modules/_backstage_plugin-gateway-backend.html): gateway routing cho distributed backend deployments.
- [Backstage — Build System](https://backstage.io/docs/tooling/cli/build-system/): frontend static bundle, backend bundle và package roles.
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/): CI-generated docs, cloud storage và TechDocs backend read path.

> **Lưu ý phiên bản:** Ví dụ dùng New Backend System và Backstage CLI package roles. Cấu hình discovery, gateway plugin, Dockerfile và package scripts có thể thay đổi theo release. Kiểm tra đúng Backstage version, dependency graph và config schema của ứng dụng trước khi triển khai.

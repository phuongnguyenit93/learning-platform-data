# Phân biệt cấu hình frontend, backend và trường nhạy cảm

## Mục tiêu học tập

Sau bài học thuộc chương **Cấu hình**, bạn có thể:

1. Phân biệt cấu hình dành cho giao diện Backstage, cấu hình chỉ dùng ở backend và dữ liệu bí mật.
2. Tổ chức cấu hình theo môi trường bằng `app-config.yaml`, file cấu hình bổ sung và biến môi trường.
3. Xác định những giá trị nào được phép gửi xuống trình duyệt, giá trị nào phải được giữ trong backend hoặc secret manager.
4. Cấu hình ví dụ cho URL ứng dụng, backend, database và tích hợp Git mà không làm lộ credential.
5. Kiểm tra cấu hình, quản lý vòng đời secret và xử lý lỗi khi triển khai portal.

Mô-đun **DEVOPS_BACKSTAGE** xây dựng developer portal với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates, TechDocs và plugin DevOps. Cấu hình là ranh giới quan trọng giữa trải nghiệm người dùng và các hệ thống thực thi phía sau. Một giá trị đặt sai phạm vi có thể làm giao diện không hoạt động, kết nối backend thất bại hoặc làm lộ credential của Git, database và nền tảng hạ tầng.

## 1. Ba nhóm cấu hình cần phân biệt

Trong Backstage, nên phân loại cấu hình theo **nơi sử dụng** và **mức độ nhạy cảm**. Hai câu hỏi này liên quan nhưng không giống nhau: một giá trị có thể chỉ được backend sử dụng và đồng thời là bí mật; một giá trị khác chỉ dành cho backend nhưng không phải bí mật.

| Nhóm | Nơi sử dụng | Ví dụ | Quy tắc |
| --- | --- | --- | --- |
| **Frontend configuration** | Giao diện chạy trong trình duyệt | Tên portal, URL ứng dụng, cấu hình hiển thị công khai, feature flag không nhạy cảm | Người dùng có thể xem qua trình duyệt; không chứa secret |
| **Backend configuration** | Backend process và plugin server-side | Port, database pool, catalog provider, địa chỉ hệ thống nội bộ, timeout | Chỉ backend cần truy cập; không expose nếu frontend không cần |
| **Secret configuration** | Backend hoặc tiến trình có trách nhiệm thực thi | Git token, OAuth client secret, database password, signing key | Cấp qua secret store/biến môi trường; giới hạn người đọc, không log và không gửi xuống browser |

Có thể hình dung ranh giới như sau:

```mermaid
flowchart TB
  CFG["app-config.yaml + config nguồn triển khai"]
  CFG --> VIS["Kiểm tra schema và visibility"]
  VIS --> FE["Frontend config"]
  VIS --> BE["Backend config"]
  VIS --> SEC["Secret values"]
  FE --> BROWSER["Trình duyệt người dùng"]
  BE --> SERVER["Backstage backend"]
  SEC --> SERVER
  SERVER --> EXT["Git / IdP / Database / CI/CD / Cloud"]
  BROWSER -. "API qua backend" .-> SERVER
```

Frontend chạy trên máy người dùng. Vì thế mọi giá trị được gửi đến frontend phải được xem là **công khai đối với người dùng có thể truy cập portal**, kể cả khi giá trị đó được viết trong file cấu hình nội bộ. Việc đặt một key dưới tên `private`, `internal` hoặc `token` không tự làm cho nó bí mật.

Backend là nơi phù hợp để giữ credential và gọi hệ thống ngoài. Frontend nên gọi API của Backstage hoặc plugin backend đã được bảo vệ; backend thực hiện xác thực, kiểm tra quyền và gọi dịch vụ đích bằng credential được quản lý.

## 2. Cấu trúc cấu hình của Backstage

Một ứng dụng Backstage thường có file `app-config.yaml` ở thư mục gốc ứng dụng. File này chứa các nhóm cấu hình có cấu trúc như `app`, `backend`, `integrations`, `auth`, `catalog`, `scaffolder`, `techdocs` và các plugin khác.

Ví dụ rút gọn:

```yaml
app:
  title: Developer Portal
  baseUrl: ${APP_BASE_URL}

backend:
  baseUrl: ${BACKEND_BASE_URL}
  listen:
    port: 7007
  cors:
    origin: ${APP_BASE_URL}
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true

catalog:
  rules:
    - allow: [Component, API, System, Domain, Resource, Location]

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Đây là ví dụ khung để giải thích các nhóm cấu hình. Một ứng dụng thật cần cấu hình đầy đủ theo phiên bản Backstage, plugin đã cài và môi trường triển khai. `APP_BASE_URL`, `BACKEND_BASE_URL` và `GITHUB_TOKEN` phải được cung cấp từ môi trường chạy; không nên đưa token thật vào file được commit.

### Vai trò của các nhóm phổ biến

| Nhóm | Trách nhiệm thường gặp | Phạm vi cần kiểm soát |
| --- | --- | --- |
| `app` | Tiêu đề, URL và cấu hình giao diện | Frontend-visible nếu được gửi đến browser |
| `backend` | URL, listen, CORS, database, auth backend và server runtime | Backend |
| `integrations` | Kết nối GitHub/GitLab và các nhà cung cấp nguồn | Token là secret; host và thông tin định tuyến có thể không nhạy cảm |
| `auth` | Nhà cung cấp đăng nhập, client ID, callback và secret | Client secret/keys phải giữ ở backend |
| `catalog` | Provider, location, rules và xử lý entity | Backend; một số dữ liệu kết quả được hiển thị qua Catalog API |
| `scaffolder` | Template locations, action và tích hợp tạo tài nguyên | Backend; credential và action có tác động cần bảo vệ |
| `techdocs` | Builder, generator, publisher và storage | Backend; credential của kho lưu trữ là secret |
| `proxy` | Định tuyến API từ frontend qua backend | Backend; xác thực và header cần kiểm soát |

Tên nhóm không tự xác định độ nhạy cảm của mọi trường con. Hãy xem schema của cấu hình/plugin và cách Backstage phân phối config sang frontend để biết một giá trị có bị lộ hay không.

## 3. Frontend configuration: chỉ đưa những gì trình duyệt cần

Frontend configuration phục vụ những quyết định giao diện mà browser cần biết. Ví dụ:

- Tên và thông tin nhận diện portal.
- URL công khai của frontend và các URL điều hướng cần thiết.
- Cấu hình giao diện hoặc feature flag không nhạy cảm.
- Thông tin hiển thị về một tích hợp, nếu người dùng cần biết và giá trị đó không cấp quyền truy cập.

Ví dụ:

```yaml
app:
  title: My Developer Portal
  baseUrl: https://portal.example.com
```

Giá trị `app.title` giúp giao diện hiển thị tên portal; `app.baseUrl` dùng làm URL gốc của ứng dụng. Hai giá trị này không phải thông tin xác thực.

**Không đặt các giá trị sau vào frontend configuration:**

- Git personal access token hoặc deploy key.
- OAuth `clientSecret`, signing key hoặc private key.
- Mật khẩu database, cloud credential và Kubernetes token.
- Token có thể gọi API nội bộ với quyền của service account.
- Thông tin kết nối chứa username/password hoặc query string bí mật.

Không có cách che giấu secret trong JavaScript bundle, request, response hay browser storage trước người dùng có quyền mở portal. Minify, encode Base64 hoặc đổi tên biến cũng không phải biện pháp bảo mật.

### Frontend gọi API như thế nào?

Khi một trang cần trạng thái pipeline, luồng nên là:

1. Frontend gửi request tới API của Backstage backend.
2. Backend xác định identity và kiểm tra permission phù hợp.
3. Backend lấy credential từ cấu hình bí mật hoặc secret manager.
4. Backend gọi API CI/CD với quyền tối thiểu.
5. Backend trả về dữ liệu đã lọc cho người dùng.

```mermaid
sequenceDiagram
  actor User as Người dùng
  participant FE as Backstage Frontend
  participant BE as Plugin Backend
  participant CI as CI/CD API
  User->>FE: Mở trang service
  FE->>BE: GET /api/pipeline/status
  BE->>BE: Xác thực identity và permission
  BE->>CI: Request với token server-side
  CI-->>BE: Pipeline status
  BE-->>FE: Dữ liệu đã lọc
  FE-->>User: Hiển thị trạng thái
```

Frontend không nhận token CI/CD. Nếu request không đủ quyền, backend trả lỗi phù hợp thay vì dựa vào việc ẩn component trên giao diện.

## 4. Backend configuration: cấu hình cho tiến trình server

Backend configuration kiểm soát cách Backstage khởi động, lưu trữ dữ liệu, xác thực request và tích hợp các hệ thống khác.

Ví dụ cấu hình database:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
```

Các biến `POSTGRES_*` được cung cấp khi backend khởi chạy. Password là secret; host, port, username và tên database cũng cần được giới hạn theo môi trường và chính sách nội bộ, dù chúng không phải lúc nào cũng là secret theo nghĩa credential.

Backend cũng cần URL chính xác để tạo callback, xử lý CORS và phục vụ request. Ví dụ:

```yaml
backend:
  baseUrl: https://api.portal.example.com
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

`backend.baseUrl` phải phản ánh địa chỉ mà client thực sự dùng để gọi backend. `cors.origin` nên giới hạn đúng origin frontend; tránh wildcard khi bật credentials. Nếu triển khai sau reverse proxy hoặc ingress, cần thống nhất URL ngoài, TLS termination và header proxy tin cậy.

Backend configuration có thể chứa cả giá trị không bí mật lẫn secret. Không nên mặc định rằng toàn bộ nhánh `backend` đều nhạy cảm hoặc đều an toàn để hiển thị; cần dựa vào schema và visibility của từng trường.

## 5. Secret configuration: quản lý bí mật theo vòng đời

Secret là giá trị mà người không có thẩm quyền không được đọc, nhưng tiến trình cần sử dụng để xác thực hoặc ký dữ liệu. Ví dụ:

| Secret | Nơi sử dụng | Rủi ro khi lộ |
| --- | --- | --- |
| `GITHUB_TOKEN` | Git integration, Scaffolder action | Đọc/ghi repository theo scope của token |
| OAuth `clientSecret` | Backend auth provider | Giả mạo client hoặc làm sai luồng xác thực |
| `POSTGRES_PASSWORD` | Kết nối database | Đọc/sửa dữ liệu portal |
| `BACKEND_SECRET` hoặc signing key | Ký/kiểm tra token hoặc session theo cấu hình | Giả mạo hoặc làm mất tính tin cậy của phiên |
| Cloud/service credential | Plugin hoặc workflow provision tài nguyên | Truy cập tài nguyên ngoài phạm vi dự kiến |
| Storage credential | TechDocs publisher hoặc object storage | Đọc hoặc ghi nội dung tài liệu |

### Lưu secret ở đâu?

Trong phát triển local, có thể dùng biến môi trường được nạp từ file `.env` nằm ngoài Git hoặc cơ chế quản lý secret của máy phát triển. Trong staging/production, ưu tiên secret manager hoặc cơ chế secret của nền tảng triển khai, ví dụ Kubernetes Secret được bảo vệ phù hợp, cloud secret manager hoặc hệ thống vault của tổ chức.

File cấu hình chỉ tham chiếu tên biến:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Giá trị thật được cấp khi chạy backend, chẳng hạn thông qua môi trường của container hoặc secret volume theo cách triển khai. Không commit token thật vào `app-config.yaml`, `.env`, Docker image, manifest công khai hoặc file mẫu.

### Dùng cấu hình visibility

Backstage có cơ chế **configuration visibility** để giới hạn cấu hình được phân phối cho frontend, backend hoặc được coi là secret. Khi khai báo cấu hình, hãy đánh dấu rõ phạm vi theo cú pháp được hỗ trợ bởi phiên bản `@backstage/config`/config loader và schema tương ứng:

- `frontend`: trường có thể được frontend sử dụng và do đó được xem là công khai với người dùng portal.
- `backend`: trường chỉ cần ở backend.
- `secret`: giá trị bí mật, không được chuyển xuống frontend.

Không nên dựa vào vị trí của key hoặc tên plugin để suy luận visibility. Hãy kiểm tra config schema và kết quả cấu hình frontend thực tế. Một trường backend-only vẫn không tự động trở thành secret; một giá trị secret vẫn phải được giữ an toàn trong hệ thống cấp phát và log.

## 6. Biến môi trường và nhiều lớp cấu hình

Backstage có thể nạp nhiều file cấu hình và hợp nhất chúng theo thứ tự ưu tiên. Cách làm phổ biến:

```text
app-config.yaml             Cấu hình mặc định, có thể commit
app-config.local.yaml       Ghi đè cho môi trường phát triển local
app-config.production.yaml  Ghi đè cho môi trường production
Environment variables      Giá trị phụ thuộc môi trường / secret
```

Khi khởi động, có thể truyền nhiều file bằng các tùy chọn `--config` của lệnh Backstage CLI. File được nạp sau có thể ghi đè giá trị trước theo quy tắc hợp nhất cấu hình. Cần xác minh thứ tự và hành vi merge của lệnh chạy thực tế, nhất là với mảng provider, rule hoặc integration.

Ví dụ:

```bash
yarn backstage-cli config:check --config app-config.yaml
yarn backstage-cli config:check --config app-config.yaml --config app-config.local.yaml
```

Đây là lệnh kiểm tra cấu hình; khi dùng trong monorepo hoặc workspace khác, chạy từ thư mục ứng dụng Backstage và dùng đúng CLI/script của dự án.

### Ví dụ cấu hình theo môi trường

`app-config.yaml`:

```yaml
app:
  title: Developer Portal
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  listen:
    port: 7007
```

`app-config.production.yaml`:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://api.portal.example.com
  cors:
    origin: https://portal.example.com
```

Khi triển khai production, cấp các secret qua môi trường:

```text
APP_BASE_URL=https://portal.example.com
BACKEND_BASE_URL=https://api.portal.example.com
GITHUB_TOKEN=<được cấp từ secret manager>
POSTGRES_PASSWORD=<được cấp từ secret manager>
```

Các dòng có dấu `<...>` chỉ mô tả nguồn cấp, không phải giá trị có thể dùng trực tiếp. Tránh ghi secret vào shell history, log pipeline hoặc output chẩn đoán.

### Quy tắc thay thế biến

Giá trị cấu hình có thể tham chiếu biến môi trường theo cú pháp hỗ trợ của config loader, ví dụ `${GITHUB_TOKEN}`. Khi biến bắt buộc không tồn tại, quá trình tải/kiểm tra cấu hình cần thất bại rõ ràng để tránh chạy với credential rỗng hoặc sai. Với secret production, không đặt giá trị mặc định yếu chỉ để ứng dụng khởi động được.

Không dùng một file cấu hình chứa token production chung cho local, CI và production. Mỗi môi trường nên có identity, quyền, endpoint và secret riêng; token thử nghiệm cũng nên có scope tối thiểu.

## 7. Ví dụ cấu hình đăng nhập và tích hợp Git

### Đăng nhập OAuth

Một provider OAuth thường cần client ID, client secret và callback URL. Client ID thường là định danh công khai của ứng dụng OAuth; **client secret phải ở backend**.

Ví dụ khái niệm:

```yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${GITHUB_CLIENT_ID}
        clientSecret: ${GITHUB_CLIENT_SECRET}
```

Tên provider, cấu trúc và các trường bắt buộc tùy theo plugin auth được cài. Cần cấu hình callback URL trùng với URL mà nhà cung cấp OAuth đã đăng ký, dùng HTTPS trong production và xác định đúng cơ chế sign-in resolver/identity mapping của tổ chức.

Không nhầm `clientId` với `clientSecret`: client ID có thể xuất hiện trong luồng OAuth phía browser tùy loại ứng dụng, còn client secret không được đưa xuống frontend. Cũng không đưa signing key, session key hay private key vào file được commit.

### GitHub integration

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Git token cho phép backend truy cập GitHub thay mặt integration. Cần:

- Chỉ cấp scope hoặc repository permission thật sự cần.
- Ưu tiên credential theo ứng dụng/tổ chức có khả năng thu hồi và luân chuyển.
- Tách token cho Catalog discovery, Scaffolder publish và tác vụ vận hành nếu quyền khác nhau.
- Theo dõi hạn dùng, rate limit và lỗi xác thực.
- Không in token vào log, task output hoặc thông báo lỗi.

Một token backend có quyền ghi repository không nên được dùng trực tiếp bởi frontend. Scaffolder phải kiểm tra người chạy tác vụ, template/action được phép và phạm vi repository trước khi sử dụng credential.

## 8. Cấu hình plugin và nguy cơ lộ dữ liệu

Mỗi plugin có schema riêng. Ví dụ, Catalog cần nguồn entity và provider; TechDocs cần builder/publisher; Scaffolder cần action và tích hợp SCM; plugin CI/CD cần endpoint và credential. Không nên sao chép cấu hình của plugin khác chỉ vì tên trường trông giống nhau.

| Thành phần | Giá trị cấu hình thường gặp | Lưu ý bảo mật |
| --- | --- | --- |
| Software Catalog | Git locations, entity providers, refresh interval | Giới hạn nguồn được phép ingest; tránh tin mọi location do người dùng tự khai báo |
| Scaffolder | Template locations, action, SCM integration | Action có thể tạo tài nguyên; kiểm tra permission, input và log |
| TechDocs | Builder, publisher, storage | Bảo vệ credential ghi object storage và nội dung tài liệu nội bộ |
| Auth | Provider, client ID/secret, callback | Secret ở backend; kiểm tra redirect/callback và identity resolver |
| Proxy | Target API, header, token | Tránh tạo proxy mở tới host tùy ý; lọc header và giới hạn đích |
| CI/CD plugin | Base URL, project mapping, token | Credential tối thiểu; backend kiểm tra quyền người gọi |

Đặc biệt, cấu hình proxy cần giới hạn host đích và đường dẫn để tránh biến backend thành điểm truy cập tùy ý vào mạng nội bộ. Cấu hình Catalog location và Scaffolder template cũng cần quy tắc tin cậy: nguồn được ingest và action được thực thi có thể ảnh hưởng đến toàn bộ tổ chức.

## 9. Kiểm tra cấu hình trước khi triển khai

Một quy trình kiểm tra tốt nên bao gồm:

1. **Kiểm tra cú pháp và schema:** chạy `config:check` với đúng tập file cấu hình sẽ dùng khi triển khai.
2. **Kiểm tra biến môi trường:** xác nhận mọi biến bắt buộc có mặt và không bị rỗng; không in giá trị secret khi kiểm tra.
3. **Kiểm tra visibility:** xác minh config frontend chỉ chứa trường công khai; secret và backend-only không xuất hiện trong response cấu hình frontend hoặc bundle.
4. **Kiểm tra kết nối:** backend kết nối được database, Git, IdP và storage bằng credential của đúng môi trường.
5. **Kiểm tra quyền:** tài khoản thường không chạy được action quản trị; token integration chỉ có quyền cần thiết.
6. **Kiểm tra URL và TLS:** frontend base URL, backend base URL, callback, CORS và proxy phù hợp domain triển khai.
7. **Kiểm tra log:** log lỗi không chứa password, token, authorization header hoặc nội dung nhạy cảm.

Ví dụ một số lệnh kiểm tra:

```bash
# Chạy tại thư mục ứng dụng Backstage
yarn backstage-cli config:check --config app-config.yaml

# Kiểm tra thêm lớp production
yarn backstage-cli config:check \
  --config app-config.yaml \
  --config app-config.production.yaml
```

`config:check` kiểm tra cấu hình theo schema có sẵn; nó không thay thế kiểm tra kết nối, kiểm thử permission, rà soát secret leak hoặc xác minh nghiệp vụ của plugin. Các plugin tùy chỉnh cần khai báo schema phù hợp để nhận được kiểm tra đầy đủ.

### Kiểm tra frontend có lộ secret hay không

Trong môi trường kiểm thử, kiểm tra response cấu hình frontend và các request mà browser thực hiện. Tìm những giá trị nhạy cảm đã biết ở dạng kiểm thử hoặc dấu hiệu token, password và private key. Không sử dụng token production thật làm dữ liệu dò tìm.

Nếu phát hiện secret trong frontend:

1. Thu hồi/rotate secret đã lộ theo quy trình của nhà cung cấp.
2. Gỡ giá trị khỏi frontend config và bundle.
3. Chuyển thao tác cần credential sang backend API.
4. Rà soát log, cache, artifact build và lịch sử commit có thể đã chứa secret.
5. Bổ sung kiểm tra tự động để ngăn tái diễn.

Chỉ xóa secret khỏi file hiện tại không làm mất các bản sao đã được commit, build hoặc phát tán.

## 10. Quản lý vòng đời secret

Secret cần có chủ sở hữu, mục đích, phạm vi, thời hạn và quy trình thu hồi. Một quy trình thực tế gồm:

**Cấp phát:** tạo credential trong hệ thống nguồn, gắn với service identity phù hợp và cấp quyền tối thiểu.

**Phân phối:** đưa secret vào runtime qua secret manager, workload identity hoặc cơ chế bảo mật của nền tảng. Hạn chế người và tiến trình có quyền đọc.

**Sử dụng:** backend chỉ đọc secret khi cần; tránh copy sang log, task output, metric label hoặc error message.

**Luân chuyển:** thay credential trước khi hết hạn, cập nhật nơi cấp phát, xác minh kết nối rồi thu hồi credential cũ.

**Thu hồi:** khi nghi ngờ bị lộ, nhân sự rời nhóm hoặc tích hợp không còn sử dụng, thu hồi và kiểm tra hoạt động bất thường.

Không nên dùng một token quản trị toàn quyền cho tất cả plugin. Tách danh tính theo tác vụ giúp giảm ảnh hưởng nếu một tích hợp bị lỗi hoặc credential bị lộ.

## 11. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Browser không gọi được backend | `backend.baseUrl`, CORS hoặc reverse proxy sai | Kiểm tra network request, origin và URL ngoài |
| OAuth callback lỗi | Callback URL không khớp, provider config sai hoặc secret không hợp lệ | Đối chiếu provider console, auth backend log đã lọc secret |
| Git integration trả 401/403 | Token thiếu quyền, hết hạn hoặc sai host | Kiểm tra scope, repository access và token rotation |
| Catalog không thấy entity | Location/provider sai hoặc file descriptor không hợp lệ | Kiểm tra backend config, provider status và entity processing errors |
| Database không kết nối | Biến môi trường thiếu, sai endpoint hoặc TLS | Kiểm tra sự hiện diện biến, connectivity và cấu hình database |
| Frontend không đọc được setting | Trường bị đánh dấu backend/secret hoặc key không đúng schema | Kiểm tra config visibility và config schema |
| Plugin hoạt động local nhưng lỗi production | Khác file config, secret, URL hoặc network policy | So sánh tên biến, config đã merge và quyền runtime |

Khi debug, trước tiên xác định lỗi xảy ra ở browser, Backstage backend hay hệ thống ngoài. Chỉ đọc những phần log cần thiết và luôn che giá trị credential. Không bật log dump toàn bộ config trong môi trường production.

## 12. Bài thực hành

**Bối cảnh:** bạn triển khai Backstage cho nhóm Platform Engineering. Portal dùng GitHub để đọc Catalog và tạo repository qua Scaffolder, PostgreSQL để lưu dữ liệu, GitHub OAuth để đăng nhập và TechDocs publisher để lưu tài liệu.

**Yêu cầu:**

1. Chia các trường sau thành frontend, backend và secret: `app.title`, `app.baseUrl`, `backend.baseUrl`, `POSTGRES_PASSWORD`, `GITHUB_TOKEN`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, storage credential.
2. Viết khung `app-config.yaml` dùng biến môi trường cho mọi credential; không đưa giá trị thật vào file.
3. Tách cấu hình production khỏi local bằng file cấu hình bổ sung và biến môi trường.
4. Mô tả request để frontend hiển thị pipeline status mà không nhận GitHub token.
5. Đề xuất cách kiểm tra config schema, visibility, quyền token, CORS, OAuth callback và log trước khi phát hành.

**Tiêu chí hoàn thành:** một reviewer có thể xác định mỗi trường được đọc ở đâu, ai cấp giá trị, secret được phân phối thế nào, browser nhìn thấy gì và cách thu hồi credential khi có sự cố. Bản cấu hình mẫu không chứa secret thật và có thể kiểm tra schema trong ứng dụng đã cài các plugin tương ứng.

## 13. Câu hỏi tự kiểm tra

1. Vì sao một giá trị nằm trong `app-config.yaml` vẫn có thể bị lộ cho người dùng browser?
2. `backend-only` khác `secret` ở điểm nào?
3. Vì sao GitHub token nên được backend sử dụng thay vì frontend?
4. Client ID và client secret của OAuth có cùng mức độ nhạy cảm không?
5. `config:check` xác nhận được điều gì và không xác nhận được điều gì?
6. Khi đổi secret trong secret manager, cần xác minh và thu hồi credential cũ như thế nào?

**Gợi ý:** browser-visible nghĩa là người dùng có thể đọc; backend-only xác định nơi sử dụng còn secret xác định độ nhạy cảm; token cần nằm server-side; client ID thường công khai còn client secret phải giữ kín; schema check không kiểm tra toàn bộ kết nối hay permission; rotation phải kiểm tra credential mới hoạt động trước khi thu hồi credential cũ.

## Tài liệu tham khảo

- [Backstage – Configuration](https://backstage.io/docs/conf/) — tổng quan cấu hình ứng dụng và backend.
- [Backstage – Writing Configuration](https://backstage.io/docs/conf/writing/) — file cấu hình, biến môi trường và cách tổ chức cấu hình.
- [Backstage – Configuration Visibility](https://backstage.io/docs/conf/writing/#configuration-visibility) — phạm vi frontend, backend và secret.
- [Backstage – Configuration Schema](https://backstage.io/docs/conf/defining/) — khai báo và kiểm tra schema cấu hình.
- [Backstage – Reading Configuration](https://backstage.io/docs/conf/reading/) — đọc và sử dụng cấu hình trong code.
- [Backstage – Authentication](https://backstage.io/docs/auth/) — thiết lập xác thực và identity.

Ví dụ trong bài là khung cấu hình minh họa. Tên trường, schema, cách đánh dấu visibility và hành vi plugin cần được đối chiếu với phiên bản Backstage cùng các package thực tế của ứng dụng trước khi triển khai.

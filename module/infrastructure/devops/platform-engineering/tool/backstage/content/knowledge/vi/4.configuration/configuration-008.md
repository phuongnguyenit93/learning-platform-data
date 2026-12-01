# Phân biệt cấu hình lúc build với cấu hình lúc khởi động theo cách đóng gói Backstage

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **build-time configuration** (cấu hình được đưa vào artifact khi build) với **startup/runtime configuration** (cấu hình được nạp khi ứng dụng khởi động).
2. Giải thích vì sao cùng một file `app-config.yaml` có thể chứa cấu hình dùng cho frontend và backend, nhưng không phải mọi giá trị đều được gửi xuống trình duyệt.
3. Mô tả khác biệt giữa cách đóng gói Backstage mặc định, trong đó backend phục vụ frontend, và cách tách frontend thành static bundle.
4. Chọn đúng nơi cung cấp URL, endpoint, thông tin tích hợp và secret theo từng môi trường.
5. Thiết kế Docker/CI/CD để tái sử dụng artifact an toàn, kiểm tra cấu hình và tránh đưa bí mật vào bundle frontend.
6. Chẩn đoán các lỗi thường gặp khi chuyển cấu hình giữa local, staging và production.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Portal tích hợp Software Catalog, metadata sở hữu, Software Templates, TechDocs, plugin DevOps, danh tính và các hệ thống vận hành. Các năng lực này phụ thuộc vào URL, nguồn dữ liệu, credential, chính sách và địa chỉ API. Nếu không xác định cấu hình được nạp ở thời điểm nào, portal có thể hoạt động ở local nhưng lỗi sau khi đóng gói hoặc triển khai sang môi trường khác.

## 1. Ba thời điểm cần phân biệt

Trong một ứng dụng Backstage, từ “runtime config” đôi khi được dùng để chỉ cấu hình khi chạy ứng dụng, nhưng cần tách rõ ba thời điểm:

| Thời điểm | Điều xảy ra | Ví dụ |
| --- | --- | --- |
| **Build time** | CI biên dịch mã nguồn, bundle frontend, đóng gói backend hoặc tạo Docker image | Tạo JavaScript/CSS tĩnh, bundle backend, ghi các giá trị cấu hình frontend vào bundle nếu chế độ build yêu cầu |
| **Startup time** | Tiến trình backend hoặc web container khởi động, đọc file cấu hình và environment variables | Nạp `app-config.yaml`, `app-config.production.yaml`, kết nối database, đọc token từ secret |
| **Request/runtime** | Ứng dụng đang phục vụ yêu cầu | Backend gọi API Git/CI, frontend nhận cấu hình được backend inject, plugin truy vấn Catalog |

**Build-time config** trở thành một phần của artifact hoặc static frontend bundle. Muốn thay giá trị đã được đóng vào bundle, thông thường phải build lại bundle đó.

**Startup config** được cung cấp cho tiến trình khi container hoặc process khởi động. Nếu cùng một Docker image được triển khai ở staging và production, mỗi môi trường có thể cung cấp file cấu hình hoặc environment variables riêng mà không cần build lại image, miễn là mọi giá trị cần thay đổi đều được đọc ở startup.

Trong Backstage, lựa chọn thời điểm cung cấp cấu hình frontend còn phụ thuộc cách đóng gói và phục vụ frontend. Đây là điểm quan trọng nhất của bài học.

## 2. Hai cách đóng gói frontend làm thay đổi thời điểm nạp cấu hình

### 2.1. Cách mặc định: backend phục vụ frontend

Một ứng dụng Backstage thông thường đăng ký `@backstage/plugin-app-backend` trong backend. Backend vừa cung cấp API/plugin, vừa phục vụ các static assets của frontend. Theo cơ chế mặc định, **app backend inject cấu hình frontend-visible vào frontend lúc runtime**.

Luồng tổng quát:

```mermaid
flowchart TD
    CI[CI build mã nguồn] --> ART[Backend bundle / Docker image]
    ART --> START[Backend container khởi động]
    CFG[app-config.yaml + app-config.production.yaml] --> LOAD[Backstage config loader]
    ENV[Environment variables / secrets] --> LOAD
    LOAD --> START
    START --> APPBE[plugin-app-backend]
    APPBE -->|Phục vụ static assets| BROWSER[Trình duyệt]
    APPBE -->|Inject frontend-visible config| BROWSER
    START --> PLUGINS[Backend plugins]
    PLUGINS --> DB[(Database)]
    PLUGINS --> SCM[Git / CI / DevOps APIs]
```

Trong cách này:

- Frontend bundle được tạo trong giai đoạn build.
- Backend nạp cấu hình của môi trường khi khởi động.
- Những cấu hình được schema cho phép hiển thị ở frontend có thể được app backend cung cấp cho trình duyệt.
- Các giá trị chỉ dành cho backend vẫn ở phía máy chủ.
- Có thể triển khai cùng một image ở nhiều môi trường và thay đổi cấu hình theo môi trường bằng file hoặc environment variables.

Ví dụ, image `devops-backstage:2026.11.30` có thể được triển khai ở staging với URL staging và database staging, rồi triển khai cùng image đó ở production với URL production và database production. Điều này chỉ đúng khi các giá trị khác nhau được nạp ở startup và frontend đang dùng cơ chế runtime injection.

### 2.2. Cách tách frontend: static hosting hoặc CDN

Một số tổ chức muốn frontend chạy ở container riêng hoặc static hosting/CDN để phân phối tài nguyên tĩnh. Khi đó, frontend không còn được app backend phục vụ và **không còn nhận cấu hình runtime injection từ `plugin-app-backend`**.

Luồng tổng quát:

```mermaid
flowchart TD
    FC[Frontend build] --> STATIC[Static bundle]
    STATIC --> CDN[NGINX / CDN / Static host]
    BC[Backend build] --> BE[Backend image]
    CFG[Frontend config được cung cấp khi build] --> FC
    ENV[Backend config và secrets khi deploy] --> BE
    USER[Trình duyệt] --> CDN
    USER -->|API requests| BE
    BE --> DB[(Database)]
    BE --> SCM[Git / CI / DevOps APIs]
```

Khi phục vụ frontend tách riêng, cần cung cấp đúng frontend configuration tại build time cho static bundle, hoặc dùng cơ chế thay thế được triển khai cụ thể hỗ trợ. Tài liệu Backstage có ví dụ NGINX container với entrypoint hỗ trợ inject environment variables cho frontend ở bước khởi động container. Đây là cơ chế của cách đóng gói đó; static hosting bất kỳ không tự có khả năng này.

Nếu bundle đã chứa `app.baseUrl` hoặc `backend.baseUrl` của staging, đưa bundle ấy lên production có thể làm trình duyệt tiếp tục gọi nhầm staging. Nếu muốn dùng cùng một bundle cho nhiều môi trường, cần có cơ chế runtime injection do frontend hosting hỗ trợ và phải kiểm tra cách hoạt động của nó.

### 2.3. Tắt runtime config injection

Cấu hình `app.disableConfigInjection: true` yêu cầu frontend dùng cấu hình đã được nhúng ở build time thay vì nhận cấu hình được app backend inject lúc runtime.

Đây là lựa chọn ảnh hưởng trực tiếp đến khả năng tái sử dụng artifact. Khi đã tắt injection:

- Giá trị frontend phải được cung cấp đúng ở thời điểm build.
- Thay đổi các giá trị frontend trong config của backend khi khởi động không tự thay đổi giá trị đã nhúng trong frontend bundle.
- Không dùng đồng thời `app.publicConfig` để lọc cấu hình public entry point, vì cơ chế lọc này cần runtime injection.

Tài liệu hiện hành cũng lưu ý rằng `app.publicConfig` được hỗ trợ với Rspack build mặc định; legacy webpack build có thể nhúng frontend configuration trực tiếp vào JavaScript bundle và không áp dụng allowlist theo cùng cách. Khi dự án dùng build cũ hoặc đang nâng cấp, hãy xác minh cấu hình build thực tế trước khi dựa vào cơ chế lọc.

### 2.4. Bảng so sánh theo cách đóng gói

| Tiêu chí | Backend phục vụ frontend (mặc định) | Frontend tách riêng |
| --- | --- | --- |
| Nơi phục vụ HTML/JS/CSS | `plugin-app-backend` trong backend | NGINX, CDN hoặc static host |
| Nơi nạp cấu hình backend | Backend khi khởi động | Backend khi khởi động |
| Cách frontend nhận config | Thông thường được app backend inject lúc runtime | Thường phải cung cấp lúc build; có thể dùng cơ chế runtime của static host nếu đã cấu hình |
| Dùng chung image/bundle giữa staging và production | Có thể dùng chung image, thay cấu hình lúc deploy | Bundle có config đã nhúng thường phải build theo môi trường |
| Secret backend | Đọc ở backend runtime | Đọc ở backend runtime |
| Rủi ro nổi bật | Vô tình đưa config nhạy cảm vào nhóm frontend-visible | Đóng nhầm URL/config môi trường vào static bundle |
| Khi phù hợp | Portal tiêu chuẩn, vận hành đơn giản | Cần CDN, phân phối static riêng hoặc tách tải frontend/backend |

## 3. `app-config.yaml` dùng chung, nhưng config có phạm vi hiển thị

Tài liệu Backstage định nghĩa cấu hình trong YAML và cho phép dùng chung giữa frontend/backend. Tuy nhiên, **phạm vi mà frontend được đọc được xác định theo schema của từng cấu hình**. Cấu hình mặc định thuộc phạm vi backend; package/plugin có thể đánh dấu các trường được phép hiển thị ở frontend.

Điều này có nghĩa:

- File cấu hình có thể chứa cả `app.title`, `backend.baseUrl`, `catalog`, `integrations.github` và cấu hình plugin.
- Frontend chỉ nhận những giá trị được khai báo là frontend-visible.
- Token Git, private key, mật khẩu database và credential của hệ thống DevOps phải thuộc phạm vi backend-only.
- Việc một key nằm trong cùng file YAML với `app.title` không khiến nó tự động trở thành dữ liệu public.

### 3.1. Phân loại cấu hình thường gặp

| Nhóm | Ví dụ | Nơi sử dụng | Cần đưa xuống browser? |
| --- | --- | --- | --- |
| Thông tin portal | `app.title`, `app.baseUrl` | Frontend và một số thành phần backend | Thường có |
| Địa chỉ API backend | `backend.baseUrl` | Frontend để gọi API | Có thể frontend-visible theo schema |
| Địa chỉ lắng nghe | `backend.listen.port`, host | Backend | Không |
| Database | `backend.database.*` | Backend | Không |
| SCM credential | `integrations.github.token` | Backend plugin/integration | Không |
| OAuth client secret | `auth.providers.*.clientSecret` | Backend auth flow | Không |
| OAuth client ID hoặc provider metadata | Một số trường `auth.providers.*` | Có thể được frontend và backend dùng | Chỉ theo schema và cấu hình được công bố |
| Plugin config | `catalog.*`, `scaffolder.*`, `techdocs.*` | Tùy plugin | Kiểm tra schema từng trường |

Không phân loại chỉ dựa trên tên key. Dùng lệnh sau tại root của Backstage app để sinh tài liệu cấu hình của đúng tập package/plugin đang cài:

```bash
yarn backstage-cli config:docs
```

Tài liệu được sinh ra giúp biết key nào tồn tại, kiểu dữ liệu, bắt buộc hay tùy chọn, và có cần cho frontend hay không.

### 3.2. Ví dụ cấu hình chung và cấu hình máy chủ

File `app-config.yaml` minh họa:

```yaml
app:
  title: DEVOPS Backstage
  baseUrl: ${APP_BASE_URL:-http://localhost:3000}

backend:
  baseUrl: ${BACKEND_BASE_URL:-http://localhost:7007}
  listen:
    port: 7007
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      user: ${POSTGRES_USER}
      password:
        $env: POSTGRES_PASSWORD

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Đây là ví dụ để minh họa cách phân chia cấu hình, không phải bộ config production hoàn chỉnh. Cấu hình database, Git integration và các key cần thiết phụ thuộc plugin và schema của phiên bản dự án.

- `app.title` và `app.baseUrl` là thông tin portal có thể cần ở frontend.
- `backend.baseUrl` thường được frontend sử dụng để định vị API; cần xác minh visibility trong schema của bản cài.
- `backend.listen` và database connection phục vụ tiến trình backend.
- `POSTGRES_PASSWORD` và `GITHUB_TOKEN` là dữ liệu nhạy cảm, chỉ được backend xử lý.
- Cú pháp thay thế biến môi trường dùng ký hiệu `$` cùng tên biến trong dấu ngoặc nhọn; `$env` đọc nội dung một biến môi trường qua cơ chế include của Backstage.

**Không đặt credential thật vào file được commit.** Ví dụ trên chỉ nêu tên biến; secret thực tế cần được cấp từ secret manager, Kubernetes Secret hoặc hệ thống quản lý bí mật tương ứng.

## 4. Nguồn cấu hình và thứ tự ưu tiên

Backstage có thể hợp nhất nhiều file cấu hình. Nắm đúng thứ tự ưu tiên giúp tránh trường hợp local chạy đúng nhưng staging hoặc production đọc nhầm giá trị.

### 4.1. Các file cấu hình thường gặp

| File | Mục đích |
| --- | --- |
| `app-config.yaml` | Cấu hình mặc định/chung |
| `app-config.local.yaml` | Override local, thường được `.gitignore` trong scaffold |
| `app-config.development.yaml` | Cấu hình môi trường development nếu dự án dùng |
| `app-config.staging.yaml` | Cấu hình môi trường staging |
| `app-config.production.yaml` | Cấu hình môi trường production |
| `app-config.production.local.yaml` | Override local cho production context nếu quy trình cho phép |

Không bắt buộc phải tạo tất cả các file. Chỉ thêm môi trường mà quy trình triển khai thực sự sử dụng và giữ quy ước tên nhất quán.

### 4.2. Chọn file bằng BACKSTAGE_ENV

Tài liệu Static Configuration mô tả biến `BACKSTAGE_ENV` để xếp chồng các file theo môi trường. Ví dụ:

```bash
BACKSTAGE_ENV=e2e-test,production
```

Theo thứ tự mô tả, hệ thống tìm các file:

1. `app-config.yaml`
2. `app-config.e2e-test.yaml`
3. `app-config.production.yaml`
4. `app-config.local.yaml`
5. `app-config.e2e-test.local.yaml`
6. `app-config.production.local.yaml`

Các file môi trường được nạp trước file local; các file local có mức ưu tiên cao hơn. Với môi trường production, cần bảo đảm không vô tình nạp override local không được kiểm soát.

### 4.3. Chọn file bằng --config

Có thể chỉ định nhiều file bằng tham số `--config`:

```bash
yarn start \
  --config app-config.yaml \
  --config app-config.staging.yaml
```

Lưu ý quan trọng: **khi truyền bất kỳ `--config` nào, các file mặc định không tự động được nạp**. Vì vậy, nếu cần cấu hình chung, phải đưa `app-config.yaml` vào danh sách một cách tường minh.

Các file được hợp nhất theo thứ tự ưu tiên: file truyền sau có mức ưu tiên cao hơn file truyền trước. Object được hợp nhất sâu; primitive và array được thay thế toàn bộ; `null` biểu thị giá trị không có cấu hình thay vì quay về giá trị cũ.

### 4.4. Override bằng APP_CONFIG_

Một key có thể được ghi đè bằng biến môi trường có tiền tố `APP_CONFIG_`. Ví dụ:

```bash
APP_CONFIG_app_baseUrl=https://backstage.staging.example.com
```

Tên key phía sau tiền tố dùng `_` thay cho dấu chấm phân cấp. Giá trị được parse như JSON; nếu không parse được thì được xem là chuỗi. Nếu cần truyền chuỗi `"false"` thay vì boolean `false`, phải đặt dấu nháy phù hợp để giá trị được parse đúng.

Thứ tự ưu tiên tổng quát:

1. Biến môi trường `APP_CONFIG_` có mức ưu tiên cao nhất.
2. Các file được chỉ định qua `--config`, file đứng sau ghi đè file đứng trước.
3. Nếu không truyền `--config`, `app-config.local.yaml` ưu tiên cao hơn `app-config.yaml`.

Nên dùng file cấu hình cho nhóm giá trị lớn, dùng environment variable để đưa cấu hình theo môi trường hoặc giá trị nhạy cảm vào deployment. Không tạo hàng trăm biến `APP_CONFIG_` nếu một file cấu hình có cấu trúc sẽ dễ kiểm soát hơn.

## 5. Đọc secret và dữ liệu động lúc khởi động

Backstage hỗ trợ một số cách nạp dữ liệu từ environment variable hoặc file thông qua include key bắt đầu bằng `$`.

### 5.1. Environment variable substitution

```yaml
backend:
  baseUrl: ${BACKEND_BASE_URL}
```

Có thể cung cấp giá trị mặc định:

```yaml
app:
  baseUrl: ${APP_BASE_URL:-http://localhost:3000}
```

Nếu không có giá trị mặc định và biến môi trường bắt buộc chưa tồn tại, giá trị cấu hình có thể trở thành `undefined`, khiến ứng dụng không khởi động được hoặc lỗi khi plugin đọc key.

### 5.2. Env include

```yaml
integrations:
  github:
    - host: github.com
      token:
        $env: GITHUB_TOKEN
```

Cách này đọc giá trị biến môi trường vào config. Với cấu hình GitHub thực tế, hãy đối chiếu kiểu dữ liệu theo schema tích hợp được cài; ví dụ trên chỉ minh họa cú pháp include.

### 5.3. File include và include file cấu hình

Có thể đọc nội dung một file:

```yaml
backend:
  examplePlugin:
    privateKey:
      $file: ./secrets/plugin-private-key.pem
```

Hoặc nạp một file YAML/JSON khác:

```yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: ./secrets/github-app.yaml
```

Đường dẫn file được tính tương đối với file cấu hình nguồn. File secret phải được mount hoặc cấp bởi secret manager vào container khi deploy, có quyền đọc tối thiểu và không nằm trong artifact public.

### 5.4. Cấu hình được resolve khi nào?

Các include như `$env` và `$file` được resolve **khi cấu hình được nạp lúc khởi động**. Nếu thay đổi environment variable hoặc file secret khi process đang chạy, Backstage không tự đọc lại các giá trị include đó.

Vì vậy:

- Cập nhật secret trong secret manager thường cần rollout/restart process để ứng dụng nạp giá trị mới.
- Không giả định plugin tự nhận giá trị mới chỉ vì Kubernetes Secret đã đổi.
- Nếu muốn thay đổi config mà không restart, phải có cơ chế runtime/config service cụ thể và được thiết kế riêng; đừng nhầm điều đó với config loader mặc định.

## 6. Cấu hình theo cách đóng gói

### 6.1. Một image backend phục vụ cả frontend và backend

Đây là cách triển khai phổ biến. Pipeline tạo backend bundle rồi đóng gói cùng các file `app-config*.yaml` cần dùng trong container. Khi container khởi động, lệnh có thể chỉ định rõ file cấu hình:

```dockerfile
CMD ["node", "packages/backend", "--config", "app-config.yaml", "--config", "app-config.production.yaml"]
```

Đường dẫn trên được tính từ working directory của container. Tên file và cấu trúc thực tế cần khớp với Dockerfile và thư mục làm việc của image.

Ví dụ cách cấp override khi deploy:

```yaml
env:
  - name: APP_CONFIG_app_baseUrl
    value: https://backstage.example.com
  - name: POSTGRES_PASSWORD
    valueFrom:
      secretKeyRef:
        name: backstage-database
        key: password
  - name: GITHUB_TOKEN
    valueFrom:
      secretKeyRef:
        name: backstage-github
        key: token
```

Trong ví dụ Kubernetes:

- `APP_CONFIG_app_baseUrl` ghi đè URL portal.
- `POSTGRES_PASSWORD` và `GITHUB_TOKEN` lấy từ Secret.
- Secret được đọc bởi backend khi nạp cấu hình.
- Frontend được app backend phục vụ và nhận frontend-visible config theo cơ chế runtime injection.

Nếu cùng một image được dùng ở nhiều môi trường, giữ image digest giống nhau và thay đổi config/secret theo deployment. Đây là cách giúp bản build được kiểm thử trước khi promotion sang production.

### 6.2. Frontend bundle tách riêng

Với frontend được phục vụ bằng static hosting:

1. Chọn config frontend đúng cho môi trường cần build.
2. Build `packages/app` thành static assets.
3. Đóng gói thư mục output vào NGINX hoặc static host.
4. Triển khai backend riêng, nạp cấu hình backend và secret ở startup.
5. Kiểm tra URL API mà bundle frontend sử dụng trỏ đúng backend của môi trường.

Nếu quy trình dùng NGINX image/entrypoint hỗ trợ inject config qua environment variables, kiểm thử đúng entrypoint và format config của image. Nếu upload static bundle lên CDN thuần, không có entrypoint, phải build với config đúng hoặc tự xây dựng một cơ chế runtime config có kiểm soát.

**Đừng đưa secret backend vào biến build frontend.** Giá trị nhúng trong JavaScript hoặc HTML có thể được người dùng tải xuống và đọc. Frontend chỉ nhận các thông tin công khai cần cho UI và địa chỉ API; backend mới giữ token tích hợp, private key, mật khẩu và thông tin truy cập.

### 6.3. Bảng quyết định nơi cấp giá trị

| Giá trị | Backend-served frontend | Static frontend tách riêng |
| --- | --- | --- |
| `app.title` | Config backend startup, app backend inject cho frontend | Cung cấp cho frontend lúc build hoặc cơ chế injection của hosting |
| `app.baseUrl` | Config backend startup được frontend sử dụng | Phải đúng với URL portal ở bundle/runtime host |
| `backend.baseUrl` | Config được inject để frontend biết địa chỉ API | Phải đúng với URL backend trong bundle/runtime host |
| Database host/password | Backend startup | Backend startup |
| GitHub/SCM token | Backend startup từ secret | Backend startup từ secret |
| OAuth client secret | Backend/auth startup | Backend/auth startup |
| Feature flags chỉ dành cho UI | Config frontend-visible theo schema | Build-time hoặc runtime config của static host |
| Plugin backend endpoint/credential | Backend startup | Backend startup |

## 7. Build pipeline và deployment pipeline

Cần phân biệt **pipeline tạo artifact** với **pipeline triển khai artifact**. Nếu cấu hình runtime được quản lý đúng, pipeline build không cần biết secret production.

### 7.1. Pipeline build

Các bước thường gặp:

```mermaid
flowchart LR
    SRC[Source code + lockfile] --> DEP[Install dependencies]
    DEP --> CHECK[Lint / type check / tests]
    CHECK --> CFG[Validate config schema]
    CFG --> BUILD[Build packages / backend bundle]
    BUILD --> IMAGE[Create immutable Docker image]
    IMAGE --> REG[Publish image by tag and digest]
```

Các lệnh thường được dùng trong CI, tùy scripts và phiên bản repository:

```bash
yarn install --immutable
yarn tsc:full
yarn backstage-cli repo lint
yarn backstage-cli repo test
yarn build:all
```

Không phải dự án nào cũng có chính xác các scripts trên; hãy xem `package.json` và CI hiện có trước khi dùng.

### 7.2. Kiểm tra cấu hình

Có thể xác thực schema cấu hình bằng:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

- `--strict` yêu cầu cấu trúc khớp schema của các package/plugin.
- `--lax` cho phép environment variable chưa được resolve trong môi trường CI, hữu ích khi CI không có secret production.
- Truyền từng file muốn kiểm tra; lệnh trên không mặc định tự nạp mọi file cấu hình khác.

Cần kiểm tra config của từng môi trường, nhưng tránh in giá trị secret ra log. Kiểm tra schema không chứng minh endpoint bên ngoài đang truy cập được hoặc credential còn hiệu lực; những việc đó cần kiểm thử tích hợp phù hợp.

### 7.3. Pipeline deploy

Với cách backend phục vụ frontend, luồng triển khai có thể là:

```mermaid
flowchart TD
    IMAGE[Image đã kiểm thử] --> STAGE[Deploy staging]
    STAGE --> STCFG[Config + Secret staging]
    STCFG --> SMOKE[Smoke test: URL, DB, auth, Catalog]
    SMOKE --> APPROVE[Promotion]
    APPROVE --> PROD[Deploy cùng image digest lên production]
    PROD --> PCFG[Config + Secret production]
    PCFG --> VERIFY[Verify health và plugin integrations]
```

Điểm cần giữ:

- Dùng cùng image digest giữa staging và production nếu không có lý do phải build khác.
- Config và secret được cấp bởi deployment environment.
- Thay đổi config phải có review, lịch sử và khả năng rollback.
- Health check cần xác nhận cả backend lẫn những phụ thuộc trọng yếu.
- Khi secret thay đổi, rollout/restart process để config loader nạp lại.

Với static frontend bundle chứa config build-time, promotion cần đi kèm đúng bundle của môi trường hoặc cơ chế runtime injection đã được kiểm thử. Không đưa bundle staging lên production chỉ vì backend image đã được promotion thành công.

## 8. Tác động tới các năng lực trong DEVOPS_BACKSTAGE

Cấu hình của portal ảnh hưởng trực tiếp đến các use case chính:

| Năng lực | Cấu hình thường liên quan | Thời điểm cần có |
| --- | --- | --- |
| Software Catalog | `catalog.locations`, processor/provider, database, URL backend | Backend startup; một số địa chỉ API cần frontend-visible |
| Metadata sở hữu | Nguồn entity, identity provider, group mapping, catalog rules | Backend startup và đồng bộ dữ liệu |
| Software Templates | `scaffolder`, action, tích hợp Git, credential, quyền | Backend startup; template metadata được nạp theo cơ chế của plugin |
| TechDocs | `techdocs`, builder/publisher, storage, docs source | Backend startup; frontend nhận địa chỉ/route cần thiết |
| Plugin CI/CD | API base URL, credential, timeout, mapping Component→pipeline | Backend startup; UI nhận API route công khai |
| SSO/Identity | Provider ID, callback URL, client ID/secret, session config | Backend startup và frontend-visible provider metadata theo schema |
| Deployment portal | `app.baseUrl`, `backend.baseUrl`, CORS, listen, database | Startup của backend; frontend theo cơ chế đóng gói |

### 8.1. Ví dụ: tích hợp GitHub cho Catalog và Scaffolder

Giả sử portal cần đọc metadata từ GitHub và cho phép người dùng tạo repository qua Software Templates.

- URL portal và URL backend phải khớp với ingress/DNS thực tế.
- GitHub integration token hoặc GitHub App private key phải nằm trong cấu hình backend.
- Nếu dùng GitHub App, App ID, client ID, client secret, private key và webhook secret cần được cấp theo yêu cầu từng plugin.
- Callback URL của OAuth phải trỏ đúng hostname môi trường và được khai báo trong cấu hình provider.
- Scaffolder action chỉ được phép tạo repository trong organization/project đã duyệt.
- Không expose token trong frontend config, HTML, source map hoặc log.

Nếu staging hoạt động nhưng production không import được entity, cần kiểm tra secret, host integration, quyền GitHub App, cấu hình Catalog location và network egress của backend. Build lại frontend thường không sửa được lỗi credential backend.

### 8.2. Ví dụ: TechDocs

Với TechDocs, cấu hình builder/publisher và storage là mối quan tâm của backend. Frontend cần hiển thị đường dẫn và gọi API phục vụ tài liệu theo cấu hình. Khi đổi môi trường lưu trữ, hãy xác định phần nào thuộc backend runtime và phần nào là frontend-visible; không nhúng credential storage vào bundle.

## 9. Bảo mật khi quản lý build config và runtime config

### 9.1. Không biến frontend config thành secret store

Mọi giá trị đưa vào browser có thể được người dùng xem thông qua network panel, JavaScript bundle, HTML hoặc runtime payload. Do đó:

- Không đặt GitHub token, database password, private key hoặc OAuth client secret vào trường frontend-visible.
- Không dùng `REACT_APP_*`, `VITE_*` hay biến build tương tự để đưa secret vào frontend bundle.
- Không coi minify/obfuscate JavaScript là biện pháp bảo mật.
- Kiểm tra source map, log build và artifact để bảo đảm không có credential.

### 9.2. Giới hạn frontend-visible configuration

Backstage sử dụng config schema để quyết định key nào có thể được dùng ở frontend. Nếu app có public entry point cho người chưa đăng nhập, có thể dùng `app.publicConfig.allowedConfig` và `allowedExtensions` để giới hạn nội dung được inject vào public entry point theo cơ chế được hỗ trợ.

Ví dụ cấu hình minh họa:

```yaml
app:
  publicConfig:
    allowedConfig:
      - app.title
      - backend.baseUrl
      - auth.environment
      - auth.providers
    allowedExtensions:
      - sign-in-page:app
```

Allowlist này điều chỉnh config/extension được gửi ở public entry point; nó không thay thế phân quyền backend và không biến một config nhạy cảm thành an toàn. Cần rà soát các extension/template có render giá trị cấu hình ra HTML.

Không kết hợp `app.publicConfig` với `app.disableConfigInjection: true`; hai cơ chế có mục đích khác nhau.

### 9.3. Secret manager và quyền tối thiểu

Đối với production:

- Lưu secret trong Kubernetes Secret, Vault hoặc secret manager do tổ chức phê duyệt.
- Cấp quyền đọc secret theo service account và namespace cần thiết.
- Phân tách credential theo môi trường; không dùng chung token staging và production nếu không có chủ đích được duyệt.
- Thiết lập quy trình luân chuyển, thu hồi và kiểm tra credential.
- Giới hạn log để không ghi request header, token, private key hay chuỗi kết nối có mật khẩu.
- Không mount toàn bộ thư mục secret cho mọi plugin nếu chỉ một plugin cần một phần trong đó.

## 10. Chẩn đoán lỗi liên quan đến thời điểm cấu hình

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Backend không khởi động sau deploy | Thiếu env var, file config không được copy, key sai schema | Kiểm tra command `--config`, mounted files, env names và `config:check` |
| Backend đọc giá trị cũ sau khi đổi Secret | Config include được resolve khi startup | Xác nhận Secret đã cập nhật và rollout/restart đúng process |
| Frontend gọi nhầm staging API khi chạy production | Static bundle đã nhúng `backend.baseUrl` của staging | Kiểm tra config được dùng lúc build hoặc cơ chế injection của hosting |
| Local đúng, Docker sai | Working directory khác, file không được copy, env chưa truyền vào container | Kiểm tra Dockerfile, `CMD`, đường dẫn config và container env |
| Thêm `--config` rồi mất cấu hình chung | Các file mặc định không tự nạp khi có flag | Liệt kê đầy đủ `app-config.yaml` và các file override |
| Giá trị không bị override như mong muốn | Thứ tự file/biến môi trường không đúng | Kiểm tra `APP_CONFIG_` và thứ tự các file được nạp |
| Frontend không thấy key config | Schema đánh dấu backend-only hoặc key chưa được khai báo frontend-visible | Chạy `config:docs`, kiểm tra schema plugin và app config |
| Secret xuất hiện trong bundle hoặc browser | Secret đặt nhầm ở config frontend-visible/build-time | Loại bỏ khỏi frontend, chuyển sang backend secret config, rotate secret đã lộ |
| `app.publicConfig` không lọc như mong đợi | Legacy webpack build hoặc đã tắt runtime injection | Xác minh build system, `app.disableConfigInjection` và cơ chế app backend |
| Thay đổi `app-config.production.yaml` không có hiệu lực | Container chạy command không nạp file đó hoặc file không được copy | Kiểm tra `CMD`, đường dẫn tương đối và file trong image |

Khi điều tra, hãy xác định theo thứ tự: **artifact nào đang chạy → cách frontend được phục vụ → config file nào được nạp → environment variable nào được cấp → key có frontend-visible không → process đã restart chưa**.

## 11. Bài thực hành: một artifact, hai môi trường

**Bối cảnh:** Nhóm nền tảng đã build Backstage portal, có Software Catalog, TechDocs, Software Templates và plugin trạng thái CI. Nhóm muốn triển khai staging và production. Backend kết nối PostgreSQL, GitHub App và hệ thống CI nội bộ.

**Nhiệm vụ:**

1. Vẽ sơ đồ packaging hiện tại: backend phục vụ frontend hay frontend được host riêng? Chỉ ra `plugin-app-backend` có được đăng ký hay không.
2. Phân loại các giá trị sau theo frontend-visible, backend-only hoặc cần kiểm tra schema: `app.title`, `app.baseUrl`, `backend.baseUrl`, PostgreSQL password, GitHub token, OAuth client ID, OAuth client secret, CI API token.
3. Thiết kế `app-config.yaml` chứa giá trị chung và `app-config.production.yaml` chứa override production; dùng placeholder environment variable cho secret.
4. Chỉ ra biến nào nên cấp qua deployment environment và biến nào có thể nằm trong config file được quản lý bằng Git.
5. Viết command khởi động backend có chỉ định file config; giải thích thứ tự ưu tiên khi dùng nhiều `--config`.
6. Mô tả pipeline CI kiểm tra config schema mà không cần secret production; đề xuất smoke test sau deploy để xác nhận Catalog, TechDocs, Template và plugin CI.
7. Giả sử frontend được tách ra CDN: xác định các giá trị cần có lúc build và cách tránh đóng nhầm URL staging vào production.
8. Giải thích điều gì xảy ra khi secret GitHub được xoay vòng trong lúc backend đang chạy và cách bảo đảm process nạp secret mới.

Mẫu ghi chép:

```markdown
# Configuration and packaging decision

- Packaging mode: ...
- Frontend served by: ...
- Runtime config injection: enabled / disabled / not applicable
- Backend startup command: ...

| Config key | Scope | Source | Loaded at | Secret? |
| --- | --- | --- | --- | --- |
| app.baseUrl | ... | ... | ... | ... |
| backend.baseUrl | ... | ... | ... | ... |
| backend.database.connection.password | ... | ... | ... | ... |
| integrations.github.token | ... | ... | ... | ... |

Staging:
- Artifact/image digest: ...
- Config files: ...
- Environment variables / secret references: ...

Production:
- Artifact/image digest: ...
- Config files: ...
- Environment variables / secret references: ...

Validation:
- Schema check: ...
- Smoke test: ...
- Rollback plan: ...
- Frontend bundle inspected for secrets: ...
```

### Tiêu chí tự đánh giá

- Giải thích được vì sao backend-served frontend có thể dùng runtime injection, trong khi static frontend tách riêng cần config tại build time hoặc cơ chế hosting thay thế.
- Phân biệt backend-only config với frontend-visible config bằng schema.
- Hiểu đúng thứ tự nạp file và ưu tiên environment variable.
- Chỉ ra cách restart/rollout để nhận giá trị secret mới.
- Có thể promotion cùng một image qua staging và production mà không đóng secret vào artifact.
- Có cách kiểm tra config và smoke test sau deploy.

## 12. Kết nối với các chủ đề tiếp theo

Khi đã hiểu thời điểm cấu hình, bạn có thể thiết kế an toàn các tích hợp của **DEVOPS_BACKSTAGE**. Software Catalog cần nguồn entity và database phù hợp; metadata sở hữu phụ thuộc identity/group mapping; Software Templates cần quyền và credential để tạo tài nguyên; TechDocs cần builder/publisher/storage; plugin DevOps cần endpoint và secret của hệ thống nguồn.

Mỗi key cấu hình nên có chủ sở hữu, schema, phạm vi hiển thị, nguồn cấp, môi trường áp dụng và cách kiểm tra. Khi các thuộc tính này rõ ràng, nhóm nền tảng có thể thay đổi môi trường triển khai mà không làm rò rỉ bí mật hoặc vô tình kết nối nhầm hệ thống.

## Tài liệu tham khảo

Các đường dẫn chính thức sau mô tả cấu hình và đóng gói Backstage. Cần đối chiếu với phiên bản CLI, frontend build system và template deployment của repository thực tế:

- [Static Configuration in Backstage](https://backstage.io/docs/conf/): file cấu hình mặc định, `BACKSTAGE_ENV`, config schema và cách đọc cấu hình.
- [Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/): `APP_CONFIG_`, thứ tự merge, `--config`, `$env`, `$file`, `$include`, frontend-visible config và public config.
- [Building a Docker Image](https://backstage.io/docs/deployment/docker/): build backend bundle, Docker image, runtime command và tùy chọn tách frontend.
- [Scaling your deployment](https://backstage.io/docs/next/golden-path/deployment/scaling/): mặc định backend phục vụ frontend và yêu cầu cấu hình khi frontend tách riêng.
- [Setting up CI](https://backstage.io/docs/getting-started/ci/): kiểm tra build, test và `backstage-cli config:check`.
- [Build System](https://backstage.io/docs/tooling/cli/build-system/): vai trò package và quy trình build frontend/backend.

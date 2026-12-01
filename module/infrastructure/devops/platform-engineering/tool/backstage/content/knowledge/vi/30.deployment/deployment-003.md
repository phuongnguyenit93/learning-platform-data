# Cấp cấu hình production và bí mật lúc khởi động

## 1. Mục tiêu bài học

Một Backstage portal thường kết nối tới PostgreSQL, nhà cung cấp đăng nhập, GitHub/GitLab, hệ thống CI/CD, Kubernetes, cloud provider và kho tài liệu. Những thành phần này cần endpoint, client ID, token, mật khẩu, private key hoặc webhook secret. Khi triển khai production, các giá trị phải được cấp đúng môi trường, đúng thời điểm và đúng tiến trình có quyền sử dụng.

Backstage dùng hệ thống cấu hình tĩnh dựa trên YAML. Cấu hình được ghép từ nhiều file, biến môi trường và dữ liệu được nạp từ file. Các package/plugin đóng góp schema; config loader đọc cấu hình khi ứng dụng khởi động và plugin lấy giá trị qua config service. Vì vậy, thiết kế cấu hình production cần quan tâm đến thứ tự ưu tiên, schema, visibility, nguồn secret, cách khởi động container và quy trình xoay vòng credential.

Bài học thuộc chương **Triển khai** của module **DEVOPS_BACKSTAGE**. Module xây dựng Developer Portal với Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; các plugin CI/CD, SCM, authentication và TechDocs cần kết nối tới hệ thống thật khi portal chạy production. Sau bài này, bạn có thể:

- Phân biệt cấu hình dùng chung, cấu hình theo môi trường và secret runtime.
- Tổ chức `app-config.yaml`, `app-config.production.yaml` và file local override.
- Giải thích thứ tự nạp file với `BACKSTAGE_ENV` và `--config`.
- Hiểu cách object, array, `null` và environment override được hợp nhất.
- Sử dụng `${VAR}`, `$env`, `$file` và `$include` để nạp giá trị từ bên ngoài.
- Dùng `APP_CONFIG_` để override một số config key khi cần.
- Khai báo schema và visibility để secret không đi xuống frontend.
- Cấp database password, OAuth client secret, SCM token và private key lúc khởi động.
- Triển khai cấu hình bằng Kubernetes Secret, mounted file và external secret manager.
- Tránh đưa secret vào Docker image, Git, build argument hoặc frontend bundle.
- Kiểm tra biến bắt buộc và kết nối dependency trước khi nhận traffic.
- Xoay vòng secret và khởi động lại workload an toàn.
- Chẩn đoán lỗi thiếu biến môi trường, sai thứ tự config, secret file và quyền truy cập.

## 2. Mô hình cấu hình production

### 2.1. Ba nhóm dữ liệu

Cấu hình production nên được chia thành ba nhóm:

| Nhóm | Ví dụ | Nơi quản lý |
| --- | --- | --- |
| Cấu hình chung, không bí mật | Tên portal, public URL, CORS origin, tên organization | `app-config.yaml` trong source control |
| Cấu hình theo môi trường | Database host, callback URL, publisher bucket, endpoint production | `app-config.production.yaml` hoặc environment overlay |
| Secret runtime | Database password, OAuth client secret, SCM token, private key | Secret manager, Kubernetes Secret, mounted secret file hoặc runtime environment |

Các file YAML trong repository nên chứa những giá trị cần review và có thể chia sẻ giữa developer. Secret nên được lưu trong hệ thống quản lý bí mật và được inject vào process lúc triển khai.

Không xem file production config là secret store. `app-config.production.yaml` có thể được commit nếu chỉ chứa URL, tên môi trường và các giá trị không nhạy cảm. Nếu file có token hoặc private key, nó đã trở thành secret file và phải được quản lý theo chính sách secret của tổ chức.

### 2.2. Luồng cấp cấu hình và secret

```mermaid
flowchart TD
    A[Source control: config không bí mật] --> D[Container / Backstage process]
    B[Secret manager hoặc platform secret store] --> C[Runtime inject env / mount file]
    C --> D
    D --> E[Backstage config loader]
    E --> F[Merge file và resolve env/file includes]
    F --> G[Validate schema và required values]
    G --> H[Khởi tạo database, auth và plugin]
    H --> I[Readiness thành công]
    I --> J[Nhận traffic]
```

Quy trình triển khai cần đảm bảo secret đã có mặt trước khi process khởi động. Config loader đọc các include và environment substitution lúc startup; thay đổi giá trị trong environment hoặc file sau đó không tự cập nhật config object đang chạy. Khi xoay vòng secret, cần có kế hoạch restart hoặc rollout workload để ứng dụng nạp giá trị mới.

### 2.3. Cấu hình không phải cơ chế phân quyền

Config visibility quyết định field nào được gửi tới frontend. Nó không thay thế IAM, Kubernetes RBAC, database grants hoặc quyền của GitHub App. Ví dụ, `integrations.github.token` cần được giữ ở backend; GitHub token cũng cần giới hạn organization/repository theo nhu cầu của plugin.

## 3. Tổ chức file cấu hình

### 3.1. File nền tảng

`app-config.yaml` thường chứa các giá trị dùng chung giữa môi trường và không chứa secret:

```yaml
app:
  title: Developer Portal
  baseUrl: http://localhost:3000

organization:
  name: Example Engineering

backend:
  listen:
    host: 0.0.0.0
    port: 7007
```

File này thường được commit cùng ứng dụng. Trong production, `app.baseUrl`, `backend.baseUrl`, CORS origin và database endpoint có thể được ghi đè bởi file production hoặc runtime environment.

### 3.2. File theo môi trường

Tạo `app-config.production.yaml` cho các giá trị chỉ đúng trong production:

```yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://backstage.example.com
    methods:
      - GET
      - POST
      - PUT
      - PATCH
      - DELETE
      - OPTIONS
    credentials: true
```

Các giá trị trên là ví dụ cho một portal được public qua cùng một domain và reverse proxy. Nếu backend dùng subdomain hoặc path riêng, hãy đặt `app.baseUrl`, `backend.baseUrl`, CORS origin, auth callback URL và ingress route theo kiến trúc thật. Không dùng `localhost` cho public URL của production.

### 3.3. File local override

`app-config.local.yaml` thường được `.gitignore` trong app scaffold. File này phù hợp cho cấu hình developer local như endpoint mock hoặc secret dùng khi chạy máy cá nhân.

Không copy file local vào Docker image production. Kiểm tra `.dockerignore` loại `*.local.yaml` và pipeline không upload file này như artifact. Không dùng file local để truyền secret giữa các môi trường hoặc chia sẻ credential qua chat/repository.

### 3.4. Chọn file bằng BACKSTAGE_ENV

Có thể đặt `BACKSTAGE_ENV` để config loader tự chọn environment overlay. Ví dụ:

```bash
BACKSTAGE_ENV=production
```

Với cấu hình môi trường `production`, hệ thống nạp file nền tảng rồi file môi trường production; các file local override tương ứng có ưu tiên cao hơn nếu tồn tại. `BACKSTAGE_ENV` cũng nhận danh sách môi trường phân tách bằng dấu phẩy. Ví dụ `BACKSTAGE_ENV=e2e-test,production` ghép base, `app-config.e2e-test.yaml`, `app-config.production.yaml`, sau đó các file local tương ứng.

Không đặt một biến `BACKSTAGE_ENV` tùy ý mà không có file tương ứng và không kiểm tra kết quả merge. File môi trường không tồn tại thường được bỏ qua; file base `app-config.yaml` là file mặc định bắt buộc.

### 3.5. Chọn file bằng --config

Có thể truyền trực tiếp file cấu hình khi khởi động backend:

```bash
node packages/backend --config app-config.yaml --config app-config.production.yaml
```

Các file được nạp theo thứ tự truyền vào; file sau có ưu tiên cao hơn file trước. **Khi đã truyền một hoặc nhiều `--config`, các file mặc định không tự động được nạp.** Vì vậy, phải chỉ rõ cả file nền tảng nếu muốn dùng nó cùng file production.

Đường dẫn `--config` được phân giải theo working directory của process. Nếu backend chạy từ `packages/backend`, đường dẫn tới file ở root repository cần được tính tương ứng. Cần kiểm tra command thực tế trong Dockerfile, Helm chart hoặc process manager để tránh dùng nhầm working directory.

### 3.6. Quy tắc merge

Backstage merge nhiều nguồn cấu hình theo các quy tắc:

- Object được merge sâu theo từng key.
- Primitive như string, number và boolean được thay thế hoàn toàn bởi giá trị có ưu tiên cao hơn.
- Array được thay thế toàn bộ; không nối thêm phần tử giữa các file.
- `null` biểu thị giá trị không có cấu hình và không làm fallback về giá trị thấp hơn.
- Environment override `APP_CONFIG_` có ưu tiên cao hơn file.
- Với các file truyền qua `--config`, file cuối có ưu tiên cao nhất.

Ví dụ file nền tảng:

```yaml
catalog:
  rules:
    - allow:
        - Component
        - API
  locations:
    - type: url
      target: https://github.com/example/platform/blob/main/catalog-info.yaml
```

File production:

```yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Template
```

Sau merge, `catalog.rules` của production thay toàn bộ array ở file nền tảng. `catalog.locations` vẫn được giữ vì hai file merge sâu theo object và production không khai báo key này. Nếu muốn giữ phần tử cũ trong array, cần khai báo đầy đủ danh sách trong file có ưu tiên cao hơn.

## 4. Nạp biến môi trường và file secret

### 4.1. Environment variable substitution

Cấu hình YAML hỗ trợ cú pháp `${VAR}`:

```yaml
backend:
  database:
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
```

Biến môi trường phải tồn tại khi config được load. Nếu biến không có, giá trị cấu hình có thể trở thành `undefined`, và plugin sẽ thất bại khi đọc field bắt buộc. Không dùng substitution cho giá trị có thể để trống nếu plugin không hỗ trợ trường hợp đó.

Có thể khai báo fallback cho giá trị không nhạy cảm:

```yaml
app:
  baseUrl: https://${BACKSTAGE_HOST:-localhost:3000}
```

Không đặt default password, token hoặc private key trong cấu hình. Default cho secret có thể khiến production vô tình chạy bằng credential yếu hoặc không đúng môi trường.

### 4.2. Dùng $env để đọc biến môi trường

Ngoài substitution, config loader hỗ trợ include `$env`:

```yaml
integrations:
  github:
    - host: github.com
      token:
        $env: GITHUB_TOKEN
```

`$env` đọc toàn bộ giá trị của biến môi trường thành string. Cách này hữu ích khi muốn biểu diễn rõ một field được lấy từ environment. Với cấu hình đơn giản, `${GITHUB_TOKEN}` cũng có thể được dùng.

### 4.3. Dùng $file cho secret được mount

Nếu secret manager hoặc orchestrator mount private key thành file, có thể dùng `$file` để đọc nội dung file:

```yaml
integrations:
  github:
    - host: github.com
      apps:
        - appId: 123456
          clientId: example-client-id
          clientSecret: ${GITHUB_APP_CLIENT_SECRET}
          privateKey:
            $file: /var/run/backstage-secrets/github-app-private-key.pem
          webhookSecret: ${GITHUB_WEBHOOK_SECRET}
```

`$file` đọc nội dung của file text thành string. Đường dẫn tương đối được phân giải theo file config nguồn; dùng đường dẫn tuyệt đối khi secret được mount tại một vị trí ổn định trong container.

Không copy private key vào source tree hoặc Docker build context. Cấp quyền đọc file chỉ cho user chạy Backstage, mount read-only và không ghi nội dung file vào log.

### 4.4. Dùng $include cho file cấu hình tách riêng

`$include` nạp và parse file JSON/YAML rồi chèn dữ liệu tại vị trí khai báo:

```yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: /var/run/backstage-secrets/github-app.yaml
```

Cách này phù hợp khi secret manager cung cấp một file cấu hình có cấu trúc. File include có thể chứa nhiều giá trị nhạy cảm; quản lý toàn bộ file như secret và kiểm soát quyền đọc. Đường dẫn include phải tồn tại trong container tại thời điểm startup.

### 4.5. Chọn env hay file mount?

| Cách cấp | Phù hợp với | Điểm cần kiểm soát |
| --- | --- | --- |
| Environment variable | Token ngắn, password, client secret | Process environment, quyền đọc metadata/process và log |
| Mounted secret file | Private key, certificate, cấu hình nhiều dòng | File permission, mount read-only, path và restart |
| Secret manager SDK/agent | Credential cần rotation/lease hoặc audit tập trung | Identity workload, quyền secret, agent availability |
| Runtime config service | Cấu hình cần quản lý tập trung | Authentication, integrity, availability và cache |

Backstage config loader hỗ trợ environment và file includes. Nó không tự động biến mọi Vault/KMS/secret manager thành config provider; thường platform agent, CSI driver, external secrets controller hoặc entrypoint sẽ cấp giá trị vào environment/file trước khi Backstage khởi động.

## 5. Environment override bằng APP_CONFIG_

### 5.1. Cú pháp override

Có thể override một config key bằng biến có prefix `APP_CONFIG_`. Phần sau prefix được chuyển thành config path, dấu gạch dưới được đổi thành dấu chấm.

Ví dụ:

```bash
APP_CONFIG_app_baseUrl=https://backstage.example.com
APP_CONFIG_backend_listen_port=7007
```

Giá trị environment được parse như JSON; nếu không parse được thì được hiểu là string. Vì vậy, khi muốn truyền string có nội dung giống boolean/number hoặc một JSON string, cần chú ý cách quote. Ví dụ string `"false"` phải được truyền dưới dạng JSON string có dấu nháy.

### 5.2. Dùng APP_CONFIG_ có chọn lọc

`APP_CONFIG_` có ưu tiên cao nhất và có thể override cả cấu hình frontend. Nên dùng nó cho một số giá trị runtime cần tái sử dụng cùng image giữa staging và production, không dùng để thay thế toàn bộ cấu hình YAML.

Không truyền secret bằng một biến `APP_CONFIG_` nếu có thể dùng `$env`/`$file` và secret manager rõ ràng hơn. Nếu bắt buộc dùng, phải bảo đảm schema đánh dấu field là `backend` hoặc `secret`, không bị expose ở frontend và không bị in trong diagnostic output.

## 6. Schema và visibility của secret

### 6.1. Ba mức visibility

Config schema Backstage có các mức visibility:

| Visibility | Có thể đọc ở đâu? | Ví dụ |
| --- | --- | --- |
| `frontend` | Frontend và backend | Portal title, public base URL |
| `backend` | Chỉ backend; mặc định | Database host, provider endpoint |
| `secret` | Chỉ backend, được xử lý thận trọng hơn trong một số ngữ cảnh | Token, password, private key |

`secret` không phải secret manager và không tự mã hóa giá trị khi lưu. Nó đánh dấu dữ liệu nhạy cảm để không được đưa xuống frontend và có thể được loại khỏi một số log context.

### 6.2. Khai báo Config interface

Ví dụ package nội bộ có namespace riêng để lưu cấu hình integration. Đây chỉ là ví dụ về visibility; với `integrations.github` của Backstage, hãy dùng schema do package `@backstage/integration` công bố và không khai báo lại namespace đó trong package khác:

```ts
export interface Config {
  platformIntegrations: {
    githubApp: {
      appId: number;
      clientId: string;

      /** @visibility secret */
      clientSecret: string;

      /** @visibility secret */
      privateKey: string;

      /** @visibility secret */
      webhookSecret?: string;
    };
  };
}
```

Với plugin bên thứ ba, dùng schema do package đó công bố và chỉ mở rộng nếu plugin cho phép. Không tạo schema trùng lặp hoặc xung đột với package sở hữu config key.

### 6.3. Đặt visibility ở đúng field

Chỉ đánh dấu leaf field chứa secret là `secret`. Không đánh dấu toàn bộ object chứa cả dữ liệu cần hiển thị ở frontend bằng `@deepVisibility frontend`.

Ví dụ:

```ts
export interface Config {
  app: {
    /** @visibility frontend */
    baseUrl: string;
  };

  ciIntegration: {
    provider: {
      /** @visibility frontend */
      displayName: string;

      /** @visibility secret */
      token: string;
    };
  };
}
```

`displayName` có thể được hiển thị trong UI; `token` chỉ được dùng ở backend. Kiểm tra schema bằng `config:check` và xem config frontend bằng `config:print --frontend` trong môi trường an toàn. Không dùng `--with-secrets` trong CI log.

### 6.4. Public entry point và cấu hình frontend

Một số app có public entry point cho người dùng chưa đăng nhập. Nếu cần giới hạn cấu hình gửi cho public entry point, có thể cấu hình `app.publicConfig.allowedConfig` và `allowedExtensions` theo tài liệu Backstage. Cơ chế này lọc payload config được inject cho public entry point; các rule visibility vẫn áp dụng.

Không coi allow-list public config là cách bảo vệ secret đã đánh dấu sai visibility. Cần khai báo schema đúng trước, sau đó mới giới hạn public entry point. Nếu frontend được build và serve riêng, cần xem lại cách frontend config được inject vì không còn dùng app backend để cấp runtime config như mô hình bundled frontend.

## 7. Cấu hình production cho PostgreSQL và integration

### 7.1. Ví dụ app-config.production.yaml

File production có thể chứa endpoint và tên database, trong khi password được đọc từ environment:

```yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://backstage.example.com
    credentials: true

  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT:-5432}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${GITHUB_AUTH_CLIENT_ID}
        clientSecret: ${GITHUB_AUTH_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
```

Resolver này cần User entity trong Catalog có annotation `github.com/user-id` tương ứng với GitHub user ID. Cấu hình client secret chỉ hoàn tất OAuth provider; nó không tự tạo danh tính người dùng trong Catalog.

Đây là ví dụ cấu hình, không phải config hoàn chỉnh cho mọi Backstage version. Cấu trúc auth provider, integration, database SSL và plugin-specific keys cần khớp schema của package thực tế. Với PostgreSQL production, dùng TLS theo chính sách database provider và giới hạn database user vào database/schema cần thiết.

### 7.2. Secret cần có trước startup

Trước khi process chạy, platform phải cấp tối thiểu các biến được cấu hình:

- `POSTGRES_HOST`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `GITHUB_TOKEN`
- `GITHUB_AUTH_CLIENT_ID` nếu dùng GitHub sign-in
- `GITHUB_AUTH_CLIENT_SECRET` nếu dùng GitHub sign-in
- `GITHUB_APP_CLIENT_SECRET` và `GITHUB_WEBHOOK_SECRET` nếu dùng GitHub App integration
- Client secret của auth provider đang sử dụng

Không cần mọi biến đều là secret. Host và port thường không nhạy cảm; password và token là secret. Đừng đặt một credential giả trong file production để làm cho app khởi động được.

### 7.3. Kiểm tra schema và cấu hình trước deploy

Trong CI, có thể kiểm tra cấu hình bằng placeholder environment variables:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

`--lax` cho phép các environment variable chưa được resolve trong CI, còn `--strict` vẫn kiểm tra cấu trúc theo schema. Bước này không chứng minh secret production đã được cấp hoặc có quyền đúng. Deployment cần kiểm tra riêng biến bắt buộc và kết nối tới dependency.

Khi chạy kiểm tra ở môi trường có đầy đủ secrets, có thể chạy config check nghiêm ngặt mà không dùng `--lax`. Không in config đã resolve có secret vào CI artifact.

## 8. Cấp secret khi chạy Docker

### 8.1. Không bake secret vào image

Docker image cần chứa code, production dependencies và cấu hình không bí mật. Không đặt secret trong:

- `ARG` hoặc `ENV` của Dockerfile.
- `RUN echo ...` trong Docker build.
- File `.env` hoặc `app-config.local.yaml` được COPY vào image.
- Build log, build cache hoặc layer.
- Static frontend bundle.

Secret được cấp khi container chạy thông qua orchestrator, Docker secret hoặc secret file mount. Cùng một image có thể được dùng ở staging và production nếu runtime config và secret được inject theo môi trường.

### 8.2. Build và chạy image

Backstage Dockerfile mặc định nằm ở `packages/backend/Dockerfile`, nhưng build context thường là root repository để truy cập `yarn.lock`, root `package.json`, `.yarn` và backend bundle.

Ví dụ build:

```bash
yarn install --immutable
yarn tsc
yarn build:backend

docker image build . \
  -f packages/backend/Dockerfile \
  --tag backstage:release
```

Host build cần dùng cùng Node.js version với base image để tránh lỗi native dependency lúc runtime. Dockerfile mẫu chạy backend bằng user ít quyền `node`; không đổi sang root nếu không có yêu cầu cụ thể. `.dockerignore` nên loại `.git`, `node_modules`, `*.local.yaml` và các file secret local.

### 8.3. Chạy container với runtime environment

Ví dụ chạy minh họa với các biến đã được cấp bởi runtime:

```bash
docker run --rm \
  -p 7007:7007 \
  -e BACKSTAGE_ENV=production \
  -e POSTGRES_HOST="$POSTGRES_HOST" \
  -e POSTGRES_USER="$POSTGRES_USER" \
  -e POSTGRES_PASSWORD="$POSTGRES_PASSWORD" \
  -e GITHUB_TOKEN="$GITHUB_TOKEN" \
  backstage:release
```

Đoạn lệnh giả định shell hiện tại đã nhận secret từ một secret manager an toàn. Không dùng giá trị thật trong command history, ticket hoặc tài liệu. Với Docker Compose/Swarm, ưu tiên secret mount thay vì đặt credential dạng literal trong file compose được commit.

### 8.4. Config files trong Docker image

Dockerfile host-build của Backstage thường copy `app-config*.yaml` vào image và chạy backend với `app-config.yaml` cùng `app-config.production.yaml`. Điều đó cho phép đóng gói config không bí mật vào image.

Nếu command khởi động có `--config`, hãy truyền rõ cả file base và production. Nếu dùng `BACKSTAGE_ENV=production`, xác minh file `app-config.production.yaml` có trong image và runtime config loader đang dùng cơ chế environment-based config tương ứng.

## 9. Cấp secret lúc khởi động trên Kubernetes

### 9.1. Secret phải được tạo bởi kênh tin cậy

Kubernetes Secret có thể được tạo bởi pipeline bảo mật, External Secrets Operator, Secrets Store CSI Driver hoặc quy trình quản trị cluster. Manifest Deployment chỉ tham chiếu tên Secret; không chứa giá trị thật.

Dữ liệu `data` trong Kubernetes Secret được base64-encode, nhưng base64 không phải mã hóa. Cần bật encryption at rest cho cluster, giới hạn RBAC đọc Secret, hạn chế quyền list/watch, dùng namespace phù hợp và không commit manifest có giá trị secret dạng plaintext hoặc base64 vào Git.

### 9.2. Inject biến môi trường bằng secretKeyRef

Ví dụ Deployment tham chiếu Secret đã tồn tại:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
  namespace: backstage
spec:
  replicas: 2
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
          image: registry.example.com/platform/backstage:release
          env:
            - name: BACKSTAGE_ENV
              value: production
            - name: GITHUB_AUTH_CLIENT_ID
              value: example-client-id
            - name: POSTGRES_HOST
              value: postgres.database.svc.cluster.local
            - name: POSTGRES_PORT
              value: "5432"
            - name: POSTGRES_USER
              valueFrom:
                secretKeyRef:
                  name: backstage-runtime
                  key: postgres-user
            - name: POSTGRES_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: backstage-runtime
                  key: postgres-password
            - name: GITHUB_TOKEN
              valueFrom:
                secretKeyRef:
                  name: backstage-runtime
                  key: github-token
            - name: GITHUB_AUTH_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: backstage-runtime
                  key: github-auth-client-secret
            - name: GITHUB_APP_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: backstage-runtime
                  key: github-app-client-secret
            - name: GITHUB_WEBHOOK_SECRET
              valueFrom:
                secretKeyRef:
                  name: backstage-runtime
                  key: github-webhook-secret
          ports:
            - name: http
              containerPort: 7007
```

Các giá trị nhạy cảm được lấy từ Secret object `backstage-runtime` do platform tạo trước. Dùng `secretKeyRef` cho từng biến giúp nhìn rõ key nào được đưa vào container. `envFrom.secretRef` cũng có thể dùng khi Secret được thiết kế với key names an toàn và không gây trùng tên environment variable.

### 9.3. Mount private key thành file

Với private key hoặc certificate nhiều dòng, mount Secret thành volume:

```yaml
spec:
  containers:
    - name: backstage
      volumeMounts:
        - name: github-app-key
          mountPath: /var/run/backstage-secrets
          readOnly: true
  volumes:
    - name: github-app-key
      secret:
        secretName: backstage-github-app
        defaultMode: 0440
```

Config production tham chiếu file:

```yaml
integrations:
  github:
    - host: github.com
      apps:
        - appId: 123456
          clientId: example-client-id
          privateKey:
            $file: /var/run/backstage-secrets/private-key.pem
          clientSecret: ${GITHUB_APP_CLIENT_SECRET}
```

Chỉ mount secret vào container cần dùng. Không mount toàn bộ secret của namespace vào mọi pod. Kiểm tra UID/GID của process `node` có thể đọc file và không có quyền ghi vào mount.

### 9.4. Readiness và startup probe

Không để ingress gửi traffic khi Backstage chưa nạp cấu hình, chưa kết nối database hoặc chưa khởi tạo các service bắt buộc. Cấu hình startup/readiness probe theo health endpoint thật mà ứng dụng đã bật, ví dụ endpoint từ observability plugin hoặc health check route nội bộ.

Không giả định mọi Backstage app đều có `/healthcheck` mặc định. Xác minh route đã được đăng ký, response code phản ánh trạng thái cần thiết và probe không yêu cầu thông tin xác thực từ public ingress.

Readiness cần phản ánh app có thể phục vụ request. Liveness chỉ nên kiểm tra process có còn hoạt động; không dùng lỗi tạm thời từ một provider ngoài để khiến Kubernetes restart liên tục nếu app vẫn có thể phục vụ các chức năng khác.

## 10. Kiểm tra bắt buộc trước khi nhận traffic

### 10.1. Fail fast khi thiếu biến

Trong ví dụ này Deployment đã đặt `BACKSTAGE_ENV=production`, vì vậy startup wrapper để config loader tự chọn file môi trường và không truyền thêm `--config`. Có thể dùng wrapper kiểm tra biến bắt buộc mà không in giá trị:

```bash
#!/usr/bin/env sh
set -eu

: "${POSTGRES_HOST:?POSTGRES_HOST is required}"
: "${POSTGRES_USER:?POSTGRES_USER is required}"
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
: "${GITHUB_TOKEN:?GITHUB_TOKEN is required}"
: "${GITHUB_AUTH_CLIENT_ID:?GITHUB_AUTH_CLIENT_ID is required}"
: "${GITHUB_AUTH_CLIENT_SECRET:?GITHUB_AUTH_CLIENT_SECRET is required}"
: "${GITHUB_APP_CLIENT_SECRET:?GITHUB_APP_CLIENT_SECRET is required}"
: "${GITHUB_WEBHOOK_SECRET:?GITHUB_WEBHOOK_SECRET is required}"
test -r /var/run/backstage-secrets/github-app-private-key.pem

exec node packages/backend
```

Wrapper chỉ kiểm tra biến tồn tại và không rỗng. Không dùng `set -x`, `env`, `printenv` hoặc lệnh debug có thể in secret. Nếu plugin không bắt buộc GitHub integration trong một deployment, đừng bắt buộc `GITHUB_TOKEN`; hãy phân loại theo feature được bật.

### 10.2. Schema validation

Schema giúp xác định kiểu và field bắt buộc. Plugin backend nên đọc config bằng `getString`, `getNumber`, `getBoolean` hoặc `getConfig` tương ứng để lỗi thiếu cấu hình xuất hiện ngay khi init.

Trong CI, dùng `config:check --lax --strict` để xác minh schema khi không có secret production. Ở deployment, kiểm tra secret injection và thực hiện startup preflight. Nếu chạy `config:check` ở runtime, cần bảo đảm CLI có mặt trong image và command dùng đúng bộ file config; thông thường schema validation chính được thực hiện ở CI.

### 10.3. Kiểm tra dependency

Trước khi đánh dấu pod Ready, kiểm tra các dependency thực sự bắt buộc:

- Database DNS, TCP/TLS và credential có thể kết nối.
- Database user có quyền migration và query cần thiết.
- Auth provider có client ID/secret và callback URL đúng.
- SCM integration token còn hiệu lực và có scope cần thiết.
- Object storage/TechDocs publisher có thể truy cập.
- Secret file tồn tại và process đọc được.
- Public URL, CORS và ingress route khớp nhau.

Không nhất thiết phải fail startup khi một integration tùy chọn tạm thời không truy cập được. Phân loại dependency bắt buộc và tùy chọn; log lỗi theo plugin/provider và cung cấp health/metric phù hợp.

## 11. Xoay vòng secret và cập nhật cấu hình

### 11.1. Quy trình rotation

Một quy trình rotation an toàn thường gồm:

1. Tạo credential mới trong provider hoặc secret manager.
2. Cấp quyền tối thiểu cho credential mới.
3. Cập nhật secret object hoặc mounted file ở môi trường đích.
4. Kiểm tra workload có thể đọc phiên bản secret mới.
5. Rollout restart Backstage để config loader nạp giá trị mới.
6. Xác minh database/auth/SCM/TechDocs hoạt động.
7. Thu hồi credential cũ sau khi các replica đã chạy ổn định.
8. Ghi lại thời điểm rotation và owner chịu trách nhiệm.

Nếu provider hỗ trợ hai credential đồng thời, duy trì một khoảng overlap để rollout không làm gián đoạn các replica cũ.

### 11.2. Vì sao cần restart?

Config include `$env` và `$file` được resolve khi Backstage khởi động. Thay đổi environment variable trong Secret không sửa environment của container đang chạy. Secret volume có thể được Kubernetes cập nhật file theo cơ chế projection, nhưng config object của Backstage không tự reload nội dung file đã đọc.

Vì vậy, sau khi thay secret cần rollout restart hoặc cơ chế reload được plugin hỗ trợ rõ ràng. Không chỉ cập nhật Secret object rồi giả định process đã dùng credential mới.

### 11.3. Rolling update và nhiều replica

Khi chạy nhiều replica:

- Dùng readiness probe để chỉ chuyển traffic tới replica đã nạp config mới.
- Chọn `maxUnavailable`/`maxSurge` phù hợp để vẫn còn replica phục vụ.
- Đảm bảo database migration tương thích giữa phiên bản cũ và mới trong giai đoạn rollout.
- Nếu credential cũ bị thu hồi trước khi replica mới sẵn sàng, request đang chạy có thể thất bại.
- Theo dõi lỗi auth/provider trong toàn bộ thời gian rollout.

Không xoay vòng database password mà không kiểm tra connection pool và các replica cũ. Với PostgreSQL, có thể tạo role/password mới hoặc cơ chế chuyển tiếp phù hợp trước khi thu hồi credential cũ.

## 12. Chẩn đoán lỗi cấu hình production

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Backend báo missing config | Environment variable chưa được inject hoặc sai tên | Kiểm tra key trong Deployment/secretRef; không in giá trị |
| Config có giá trị cũ | File override không được nạp hoặc thứ tự ưu tiên sai | Kiểm tra `BACKSTAGE_ENV` và toàn bộ `--config` |
| Production vẫn dùng localhost | File production không có trong image hoặc command không load file | Kiểm tra Docker COPY và startup command |
| Config key không được nhận diện | Plugin/schema bị thiếu hoặc sai phiên bản | Chạy `config:check --strict`, kiểm tra package schema |
| Secret không được frontend đọc | Field visibility là backend/secret | Chỉ đưa giá trị public cần thiết vào field frontend |
| Secret xuất hiện ở browser | Schema đánh dấu nhầm frontend hoặc frontend build/config sai | Sửa visibility, kiểm tra bundle và config injection |
| `$file` báo ENOENT | Secret volume chưa mount hoặc path sai | Kiểm tra mountPath, file key và startup order |
| Permission denied khi đọc key | UID/GID hoặc file mode không cho process node đọc | Điều chỉnh owner/mode theo least privilege |
| Database connection refused | Host, port, network policy hoặc service chưa sẵn sàng | Kiểm tra DNS, Service, NetworkPolicy và database status |
| Authentication callback lỗi | Public URL, proxy header hoặc callback URL lệch | Đồng bộ app/backend baseUrl, ingress và provider settings |
| Token hết hạn sau rotation | Replica vẫn giữ config cũ | Rollout restart và xác minh từng pod |
| CI pass nhưng production fail | `--lax` cho phép biến chưa resolve | Kiểm tra secret preflight và runtime startup logs |
| Secret có trong log | Debug config hoặc serialize object nhạy cảm | Loại bỏ log, rotate credential đã lộ và kiểm tra quyền log |

## 13. Bài thực hành: cấp cấu hình production cho Developer Portal

### Bối cảnh

Portal Backstage chạy trong Kubernetes, dùng PostgreSQL managed service, GitHub App để truy cập repository và OIDC provider cho đăng nhập. Docker image được build một lần và promote qua staging tới production. Nhóm Platform muốn cấu hình public URL theo môi trường, cấp secret lúc startup và có thể rotation mà không phải build lại image.

### Các bước thực hiện

1. Tạo `app-config.yaml` cho cấu hình chung không bí mật.
2. Tạo `app-config.production.yaml` với public URL, backend URL, CORS origin và endpoint production.
3. Không đưa password, token, private key hoặc client secret vào hai file đã commit.
4. Khai báo config schema của package nội bộ và kiểm tra visibility của từng field.
5. Đánh dấu token/private key/client secret là `secret`; chỉ đánh dấu field thực sự public là `frontend`.
6. Chọn `BACKSTAGE_ENV=production` hoặc truyền tường minh hai file qua `--config`.
7. Kiểm tra command khởi động không vô tình bỏ qua `app-config.yaml` khi có `--config`.
8. Tạo secret trong secret manager hoặc External Secrets/CSI integration của cluster.
9. Cấp `POSTGRES_USER`, `POSTGRES_PASSWORD`, `GITHUB_TOKEN` và OIDC client secret cho đúng workload.
10. Mount GitHub App private key read-only tại `/var/run/backstage-secrets`.
11. Dùng ${VAR}` hoặc `$env` cho environment và `$file` cho private key.
12. Thêm pre-start validation cho các biến bắt buộc, không in giá trị.
13. Chạy `config:check --lax --strict` trong CI với base và production config.
14. Chạy frontend config check và xác nhận không có secret nào được gửi tới browser.
15. Build Docker image không chứa `.local.yaml`, `.env` hoặc secret file.
16. Deploy vào staging với cùng image và secret staging.
17. Xác minh database, OIDC, GitHub App, Catalog, Scaffolder và TechDocs.
18. Promote cùng image digest sang production và cấp secret production.
19. Chờ readiness thành công trước khi nhận traffic.
20. Thực hành rotation GitHub token: cập nhật secret, rollout restart, kiểm tra API call rồi thu hồi token cũ.
21. Kiểm tra log, audit và metric không chứa secret.
22. Ghi lại config owner, secret owner, rotation schedule và rollback procedure.

### Tiêu chí hoàn thành

- Cấu hình không bí mật được lưu trong file có thể review.
- Secret được cấp từ secret manager hoặc platform secret store lúc runtime.
- `BACKSTAGE_ENV` hoặc `--config` chọn đúng bộ file.
- Không bỏ sót file base khi dùng explicit `--config`.
- Merge priority và array replacement được hiểu đúng.
- Environment variable/file includes được resolve khi startup.
- Secret field không xuất hiện ở frontend.
- Docker image không chứa secret hoặc file local.
- Kubernetes Deployment tham chiếu Secret object, không chứa secret value.
- Startup fail fast khi thiếu biến bắt buộc.
- Readiness chỉ thành công khi ứng dụng sẵn sàng.
- Rotation có rollout/restart và xác minh credential mới.
- Có quy trình thu hồi credential cũ và điều tra lỗi.

### Câu hỏi tự kiểm tra

1. Khác nhau giữa `app-config.yaml` và `app-config.production.yaml` là gì?
2. `BACKSTAGE_ENV=production` ảnh hưởng việc chọn file cấu hình như thế nào?
3. Khi dùng `--config`, vì sao phải chỉ rõ file base?
4. Object và array được merge khác nhau như thế nào?
5. ${VAR}` khác `$env` ở cách khai báo ra sao?
6. Khi nào nên dùng `$file` thay cho environment variable?
7. Vì sao config include không tự reload sau khi secret file thay đổi?
8. `APP_CONFIG_` có thứ tự ưu tiên thế nào và cần dùng thận trọng vì sao?
9. `visibility: secret` khác việc lưu secret trong Vault/Kubernetes Secret như thế nào?
10. Vì sao không được dùng `@deepVisibility frontend` cho object chứa token?
11. Vì sao base64 trong Kubernetes Secret không được xem là encryption?
12. Vì sao Docker build không nên nhận credential production?
13. Readiness probe khác liveness probe như thế nào?
14. Vì sao phải rollout restart sau khi rotation environment-based secret?
15. Làm thế nào để rotation không làm gián đoạn các replica đang phục vụ?

## 14. Nguyên tắc cấp cấu hình production và secret

- Giữ cấu hình chung và cấu hình môi trường trong YAML; lưu secret ở secret manager hoặc runtime secret store.
- Dùng `BACKSTAGE_ENV` hoặc explicit `--config` có chủ đích và kiểm tra thứ tự file.
- Nhớ rằng explicit `--config` làm mất việc tự nạp file mặc định.
- Hiểu object merge sâu, array replacement và ưu tiên environment override.
- Dùng ${VAR}`, `$env`, `$file` và `$include` đúng mục đích.
- Chỉ dùng `APP_CONFIG_` cho một số runtime override cần thiết.
- Khai báo schema visibility chính xác; không đưa credential xuống frontend.
- Không commit secret, không bake secret vào Docker image và không in secret vào log.
- Cấp secret trước startup và kiểm tra biến bắt buộc mà không tiết lộ giá trị.
- Dùng Kubernetes Secret với encryption at rest, RBAC và namespace phù hợp.
- Mount private key read-only và giới hạn process có thể đọc.
- Phân loại dependency bắt buộc và tùy chọn để startup có hành vi phù hợp.
- Dùng readiness để điều khiển traffic và rollout.
- Rotation phải cập nhật secret, restart workload, xác minh rồi mới thu hồi credential cũ.
- Lưu lại owner, thời hạn, rotation schedule và bằng chứng vận hành.

## Tài liệu tham khảo

- [Backstage — Static Configuration](https://backstage.io/docs/conf/): file cấu hình, `BACKSTAGE_ENV`, schema và cách cung cấp config.
- [Backstage — Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/): file merge, environment override, `$env`, `$file`, `$include` và variable substitution.
- [Backstage — Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/): config schema, `frontend`, `backend`, `secret` visibility.
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/): Kubernetes Secret, environment injection, PostgreSQL và Deployment.
- [Backstage — Building a Docker Image](https://backstage.io/docs/deployment/docker/): host build, backend bundle, Dockerfile và runtime config files.
- [Backstage — Deploying Backstage to Production](https://backstage.io/docs/golden-path/deployment/): Docker image, production database, authentication, deployment và observability.

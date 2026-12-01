# Xử lý cấu hình sai, biến môi trường thiếu và base URL không khớp

Khi Backstage khởi động lỗi, một số plugin không kết nối được, đăng nhập OAuth quay vòng hoặc trình duyệt báo CORS, nguyên nhân thường nằm ở cấu hình được nạp, biến môi trường chưa được cấp hoặc URL công khai giữa frontend, backend và reverse proxy không thống nhất. Các lỗi này có thể xuất hiện sau khi đổi môi trường, deploy container mới, đổi domain/TLS, chuyển ingress hoặc cập nhật secret.

Backstage có nhiều lớp cấu hình. `app.baseUrl` mô tả địa chỉ công khai của giao diện; `backend.baseUrl` mô tả địa chỉ công khai của backend; `backend.listen.port` là cổng process backend lắng nghe bên trong môi trường chạy; `backend.cors.origin` xác định origin frontend được phép gọi backend từ trình duyệt. Những giá trị này có liên hệ nhưng không thay thế cho nhau. Nếu cấu hình một URL nội bộ thành URL công khai, hoặc ngược lại, ứng dụng có thể chạy nhưng tạo callback, link, request hoặc redirect sai.

Bài học hướng dẫn điều tra theo thứ tự: xác định cấu hình nào thực sự được nạp, kiểm tra schema và precedence, xác minh biến môi trường/secret, sau đó đối chiếu URL công khai với ingress/proxy, CORS và OAuth callback. Các ví dụ dùng Backstage portal có frontend và backend chạy trong Kubernetes hoặc container; điều chỉnh tên host, namespace và provider theo môi trường của tổ chức.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt cấu hình frontend, backend, listener nội bộ và URL công khai.
2. Xác định file cấu hình và thứ tự override thực tế của process Backstage.
3. Chẩn đoán YAML sai, key sai, kiểu dữ liệu sai hoặc config overlay ghi đè ngoài ý muốn.
4. Phát hiện biến môi trường thiếu, sai tên, không được inject hoặc chưa reload sau khi đổi secret.
5. Phân biệt config substitution với `APP_CONFIG_` override và cấu hình đã đóng gói trong frontend build.
6. Sửa `app.baseUrl`, `backend.baseUrl`, `backend.cors.origin` và listener theo topology thực tế.
7. Chẩn đoán CORS, redirect, OAuth callback và reverse proxy path mismatch.
8. Kiểm tra an toàn mà không in secret ra log, terminal hoặc task output.
9. Xây dựng runbook, test matrix và quality gate trước khi đưa cấu hình vào production.

## 1. Nhận diện triệu chứng

### 1.1. Triệu chứng ở thời điểm khởi động

- Backend dừng ngay sau khi start với lỗi config validation.
- Log báo thiếu một config key hoặc không tìm thấy biến môi trường.
- Một plugin không khởi tạo vì thiếu token, client ID, client secret hoặc URL.
- Backend lắng nghe cổng khác với cổng Service/Container đang forward.
- Frontend tải được nhưng các API call trả 404, 502 hoặc không kết nối.
- Cấu hình local chạy được nhưng container production lỗi.
- Thay biến môi trường/Secret rồi nhưng process vẫn dùng giá trị cũ.

### 1.2. Triệu chứng ở trình duyệt

- Trang portal tải được nhưng catalog, scaffolder hoặc TechDocs không hoạt động.
- Browser console báo CORS hoặc preflight `OPTIONS` bị từ chối.
- OAuth provider trả `redirect_uri_mismatch`, callback URL không khớp hoặc đăng nhập quay lại trang ban đầu.
- Sau đăng nhập, browser chuyển về `localhost`, HTTP thay vì HTTPS hoặc domain cũ.
- API call đi tới host nội bộ như `backstage:7007` mà browser bên ngoài không truy cập được.
- Link repository, catalog entity hoặc TechDocs trỏ tới hostname/path sai.
- Cookie/session bị mất do domain, scheme hoặc proxy headers không nhất quán.

### 1.3. Triệu chứng theo nơi chạy

| Nơi chạy | Dấu hiệu thường gặp | Hướng kiểm tra đầu tiên |
|---|---|---|
| Local development | Chạy được trên máy lập trình viên nhưng không chạy trong container | Config local, `.env`, shell environment và script start |
| Docker/Compose | Biến có trên host nhưng process container báo thiếu | `environment`, `env_file`, secret mount và tên biến bên trong container |
| Kubernetes | ConfigMap/Secret đúng nhưng Pod vẫn dùng giá trị cũ | Deployment env mapping, Pod template revision và restart/rollout |
| Reverse proxy/Ingress | Portal mở được nhưng API/OAuth sai host hoặc path | `app.baseUrl`, `backend.baseUrl`, rewrite `/api`, forwarded headers và TLS |
| Split frontend/backend | Browser bị CORS hoặc request gọi nhầm origin | Frontend origin, backend public URL và `backend.cors.origin` |

Một triệu chứng có thể do nhiều lớp cùng lúc. Không sửa nhiều URL ngẫu nhiên trước khi xác định request nào đang sai, được tạo bởi lớp nào và process đã nạp config từ nguồn nào.

## 2. Hiểu mô hình cấu hình Backstage

### 2.1. Cấu hình nền và cấu hình theo môi trường

Một repository Backstage thường có các file như:

```text
app-config.yaml
app-config.local.yaml
app-config.production.yaml
```

- `app-config.yaml` chứa giá trị nền và cấu hình không bí mật dùng chung.
- `app-config.local.yaml` thường chứa override phục vụ phát triển trên máy cá nhân; không nên đưa secret hoặc hostname local vào cấu hình production.
- `app-config.production.yaml` chứa các override dành cho production, ví dụ domain công khai, CORS origin và cấu hình triển khai.

Không giả định file `app-config.production.yaml` tự động được nạp chỉ vì nó tồn tại. Kiểm tra chính xác command/entrypoint khởi chạy backend và frontend, các tham số `--config` được truyền vào và thứ tự của chúng. Với các lệnh Backstage CLI, cấu hình được truyền qua nhiều `--config` sẽ được hợp nhất theo thứ tự; giá trị trong lớp sau có thể override lớp trước.

Ví dụ lệnh chạy backend với hai lớp cấu hình:

```bash
yarn backstage-cli backend --config app-config.yaml --config app-config.production.yaml
```

Command thực tế phụ thuộc script và phiên bản Backstage của repository. Hãy kiểm tra `package.json`, Docker entrypoint hoặc manifest deployment để biết process đang chạy lệnh nào; ví dụ trên minh họa nguyên tắc nạp lớp config, không phải command bắt buộc cho mọi dự án.

### 2.2. Thứ tự override có thể tạo ra cấu hình ngoài dự kiến

Giả sử `app-config.yaml` đặt `app.baseUrl` là `http://localhost:3000`, còn production overlay đặt là `https://portal.example.com`. Nếu production process không nạp overlay, nó vẫn dùng localhost. Ngược lại, nếu local config bị nạp cuối trong production, nó có thể ghi đè domain production.

Khi gặp lỗi, ghi lại:

1. Tên file config mà command truyền vào.
2. Thứ tự các `--config`.
3. Biến môi trường được dùng để thay placeholder.
4. Các override `APP_CONFIG_` nếu có.
5. Process nào đang đọc config: frontend build, backend startup hay sidecar/proxy.

Không gửi toàn bộ output cấu hình đã resolve lên ticket/chat nếu trong đó có secret. Chỉ ghi path, tên biến, hostname không nhạy cảm và trạng thái đã/thiếu.

### 2.3. Cấu hình frontend và backend có thời điểm nạp khác nhau

Backend thường đọc cấu hình khi process khởi động. Thay env var hoặc Secret sau khi Pod đã chạy không tự thay giá trị bên trong process; cần tạo Pod/process mới để nhận môi trường mới.

Với mô hình frontend static truyền thống, nhiều giá trị cấu hình được đọc khi build bundle. Nếu đổi `app.baseUrl` hoặc cấu hình frontend sau khi static assets đã được build, chỉ thay env var ở container runtime có thể không làm bundle cũ thay đổi. Cần xác định quy trình build/deploy của portal hoặc cơ chế runtime config injection mà tổ chức đã triển khai.

Không đưa credential, token hoặc private key vào cấu hình frontend. Bất kỳ giá trị nào được đóng gói và gửi xuống browser đều có thể được người dùng xem.

### 2.4. Kiểm tra schema và kiểu dữ liệu

Backstage config có schema. Lỗi có thể đến từ:

- Sai tên key hoặc đặt nhầm cấp YAML.
- Giá trị chuỗi được đặt ở nơi cần số/boolean/list.
- Indentation làm key trở thành con của section khác.
- Plugin chưa cài nhưng config của plugin vẫn được khai báo, hoặc plugin yêu cầu key chưa có.
- Config overlay tạo cấu trúc không tương thích với schema của phiên bản hiện tại.
- Giá trị bắt buộc bị bỏ trống hoặc placeholder không được resolve.

Ví dụ cấu hình listener cần giữ `port` là số:

```yaml
backend:
  listen:
    port: 7007
```

Không đặt `port: "seven-thousand-seven"` hoặc lồng `listen` bên dưới `cors`. YAML parse được không đồng nghĩa config schema hợp lệ.

### 2.5. Chạy kiểm tra cấu hình

Trong repository Backstage, dùng CLI của phiên bản đang cài để validate các file sẽ được nạp:

```bash
yarn backstage-cli config:check --config app-config.yaml --config app-config.production.yaml
```

Nếu repository dùng script wrapper, truyền cùng các lớp config vào đúng script đó. Xem lỗi schema và path được báo, sửa nguồn cấu hình rồi chạy lại. Không dùng output `config:print` ở nơi chia sẻ nếu chưa kiểm soát việc redact secret.

## 3. Chẩn đoán biến môi trường thiếu

### 3.1. Cách config substitution hoạt động

Backstage hỗ trợ tham chiếu biến môi trường trong file cấu hình bằng cú pháp `${VARIABLE}`. Ví dụ:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

auth:
  providers:
    github:
      production:
        clientId: ${GITHUB_CLIENT_ID}
        clientSecret: ${GITHUB_CLIENT_SECRET}
```

Nếu process không có biến được tham chiếu, config loader có thể báo lỗi ngay lúc load. Tên biến phân biệt chữ hoa/chữ thường trên Linux; `GITHUB_TOKEN` khác `Github_Token`.

Một số cấu hình hỗ trợ giá trị mặc định qua cú pháp placeholder như `${VARIABLE:-default}`. Chỉ dùng default cho giá trị không bí mật và có default an toàn, ví dụ một timeout phù hợp. Không đặt default cho token, client secret, signing key hoặc backend auth secret.

### 3.2. Lập danh sách biến bắt buộc

Trước khi kiểm tra runtime, tạo inventory gồm:

| Biến | Dùng cho | Nguồn cấp | Bắt buộc ở môi trường nào? |
|---|---|---|---|
| `GITHUB_TOKEN` | GitHub integration | Secret manager/Kubernetes Secret | Môi trường cần đọc GitHub API |
| `GITHUB_CLIENT_ID` | OAuth GitHub | OAuth application config | Môi trường bật GitHub sign-in |
| `GITHUB_CLIENT_SECRET` | OAuth GitHub | Secret manager | Môi trường bật GitHub sign-in |
| `BACKEND_SECRET` | Secret backend theo cấu hình triển khai | Secret manager | Nếu config có tham chiếu |
| `POSTGRES_HOST` | Database plugin | Config/secret runtime | Nếu backend dùng PostgreSQL |
| `TECHDOCS_STORAGE_URL` | Publisher/storage tùy kiến trúc | Config runtime | Nếu publisher cần endpoint riêng |

Đây là ví dụ tên biến; dùng đúng tên mà config thực tế tham chiếu. Không thêm biến vào danh sách bắt buộc nếu plugin hoặc môi trường không dùng chúng.

### 3.3. Kiểm tra biến có tồn tại mà không in giá trị

PowerShell:

```powershell
$required = @("GITHUB_TOKEN", "GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET")
foreach ($name in $required) {
  $value = [Environment]::GetEnvironmentVariable($name)
  if ([string]::IsNullOrWhiteSpace($value)) {
    Write-Output "$name=MISSING"
  } else {
    Write-Output "$name=SET"
  }
}
```

Linux shell:

```bash
for name in GITHUB_TOKEN GITHUB_CLIENT_ID GITHUB_CLIENT_SECRET; do
  if printenv "$name" >/dev/null 2>&1 && [ -n "$(printenv "$name")" ]; then
    printf '%s=SET\n' "$name"
  else
    printf '%s=MISSING\n' "$name"
  fi
done
```

Các lệnh chỉ in trạng thái. Không dùng `env`, `printenv` không đối số hoặc `echo $GITHUB_TOKEN` trong log chia sẻ; chúng có thể làm lộ toàn bộ secret.

### 3.4. Biến có trên host nhưng thiếu trong container

Biến môi trường của terminal/host không tự động xuất hiện trong container. Với Docker Compose, kiểm tra `environment`, `env_file` hoặc secret integration. Ví dụ khai báo mapping tới secret được cấp bên ngoài:

```yaml
services:
  backstage:
    image: backstage-portal:latest
    environment:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      GITHUB_CLIENT_ID: ${GITHUB_CLIENT_ID}
      GITHUB_CLIENT_SECRET: ${GITHUB_CLIENT_SECRET}
```

Compose đọc các biến ở phía deploy để tạo môi trường container. Không commit file `.env` chứa secret vào repository. Với production, ưu tiên secret manager hoặc cơ chế secret của nền tảng thay vì file `.env` lâu dài.

### 3.5. Inject secret vào Kubernetes

Khai báo Secret được quản lý riêng, sau đó map key thành env var trong Pod:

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
        - name: backend
          image: registry.example.com/platform/backstage@sha256:<verified-digest>
          ports:
            - name: http
              containerPort: 7007
          env:
            - name: GITHUB_TOKEN
              valueFrom:
                secretKeyRef:
                  name: backstage-secrets
                  key: github-token
            - name: GITHUB_CLIENT_ID
              valueFrom:
                secretKeyRef:
                  name: backstage-secrets
                  key: github-client-id
            - name: GITHUB_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: backstage-secrets
                  key: github-client-secret
```

Manifest này chỉ minh họa mapping, không chứa giá trị Secret. Secret `backstage-secrets` phải được tạo và quản lý bằng quy trình bảo mật của cluster, ví dụ external secret controller hoặc secret manager integration. Không đưa secret value vào Git.

Kiểm tra tên key và env mapping:

```bash
kubectl -n backstage describe deployment backstage
kubectl -n backstage get pods -l app=backstage
kubectl -n backstage describe pod <backstage-pod>
```

Để xác minh env trong container mà không in giá trị:

```bash
kubectl -n backstage exec deploy/backstage -- sh -c \
  'test -n "$GITHUB_TOKEN" && echo GITHUB_TOKEN=SET || echo GITHUB_TOKEN=MISSING'
```

Nếu image không có shell, dùng startup diagnostic an toàn trong ứng dụng hoặc init check đã được review. Không in giá trị env trong log.

### 3.6. Secret đã đổi nhưng process vẫn dùng giá trị cũ

Env var được gắn vào process khi container khởi động. Cập nhật Kubernetes Secret không tự thay env var của container đang chạy. Nếu Secret được map thành env, cần tạo Pod mới qua rollout/restart theo quy trình deploy. Nếu Secret được mount thành file, ứng dụng phải hỗ trợ reload file và cần xác minh behavior của volume projection.

Kiểm tra revision và Pod creation time sau khi đổi Secret. Không restart tất cả replica cùng lúc nếu điều đó làm mất capacity hoặc gây downtime; dùng rolling restart và quan sát readiness.

### 3.7. Phân biệt lỗi thiếu biến với lỗi giá trị không hợp lệ

| Tình huống | Dấu hiệu | Cách xử lý |
|---|---|---|
| Biến không tồn tại | Config loader báo placeholder chưa được resolve | Cấp đúng env var cho process và restart |
| Biến tồn tại nhưng rỗng | Startup hoặc plugin báo credential rỗng | Kiểm tra secret source/key mapping và rotation |
| Sai tên biến | Host có biến nhưng process không có biến config tham chiếu | Đối chiếu tên chính xác, case và deployment manifest |
| Sai credential | Plugin khởi tạo nhưng API trả 401/403 | Xác minh token/client secret, scope, expiry và provider |
| Credential đúng nhưng host sai | TLS/DNS/connection error | Kiểm tra integration host, proxy và network |
| Secret mới chưa nạp | Một số Pod dùng secret cũ, Pod mới dùng secret mới | So sánh Pod revision và rollout state; thay Pod có kiểm soát |

## 4. Phân biệt các URL trong Backstage

### 4.1. Vai trò từng URL

| Config | Ý nghĩa | Ví dụ production |
|---|---|---|
| `app.baseUrl` | URL công khai của frontend portal | `https://portal.example.com` |
| `backend.baseUrl` | URL công khai mà browser/provider dùng để gọi backend | `https://portal.example.com` hoặc `https://backstage-api.example.com` |
| `backend.listen.port` | Cổng process backend lắng nghe trong container/VM | `7007` |
| `backend.cors.origin` | Origin frontend được phép gọi backend từ browser | `https://portal.example.com` |
| Ingress/Proxy upstream | Địa chỉ nội bộ nơi proxy chuyển request | `http://backstage:7007` |

Các giá trị ví dụ giả định frontend và backend dùng cùng host hoặc backend có host riêng. `backend.baseUrl` phải là địa chỉ mà client bên ngoài có thể truy cập theo topology thực tế; `backend.listen.port` có thể là cổng nội bộ không được public trực tiếp.

### 4.2. Cùng một host, backend nằm sau `/api`

Một topology phổ biến:

```text
Browser
  |
  v
https://portal.example.com
  |
  +-- /             -> Frontend static app
  |
  +-- /api/*        -> Reverse proxy -> http://backstage:7007/api/*
```

Config minh họa:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  listen:
    port: 7007
  cors:
    origin: https://portal.example.com
    credentials: true
```

Trong mô hình same-origin này, browser gọi API qua host portal; proxy route `/api/*` tới backend. Proxy cần giữ hoặc rewrite path đúng theo cấu hình thực tế. Không tự thêm `/api` vào `backend.baseUrl` nếu routing và callback construction của ứng dụng đã thêm `/api` ở phần endpoint; kiểm tra URL cuối cùng trong browser network và OAuth provider.

### 4.3. Frontend và backend dùng hai host

Một topology khác:

```text
Frontend: https://portal.example.com
Backend:  https://backstage-api.example.com
```

Config minh họa:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://backstage-api.example.com
  listen:
    port: 7007
  cors:
    origin: https://portal.example.com
    credentials: true
```

Ở đây `backend.cors.origin` là origin của frontend, không phải URL backend. Nếu có nhiều frontend origin được phép, khai báo theo schema và policy của phiên bản Backstage đang chạy; chỉ cho phép các origin cần thiết.

### 4.4. Listener nội bộ không phải base URL công khai

`backend.listen.port: 7007` chỉ quyết định cổng process lắng nghe trong runtime. Kubernetes Service có thể expose port 80 và targetPort 7007; Ingress có thể expose HTTPS 443. Không đặt `backend.baseUrl` thành `http://backstage:7007` nếu browser ngoài cluster không thể resolve hostname `backstage`.

Ngược lại, không để backend bind vào một cổng khác với `containerPort`, Service targetPort hoặc port được process start script cấp. Nếu container chạy ở port 7007 nhưng Service chuyển tới 7000, portal có thể mở được frontend nhưng API trả 502.

### 4.5. URL phải thống nhất về scheme, host và port

Kiểm tra ba phần:

- Scheme: production public URL thường là `https`; không để callback hoặc link sinh ra `http` sau TLS termination.
- Host: dùng domain canonical, không trộn `localhost`, service DNS nội bộ và public domain.
- Port: public URL thường dùng 443/80 ngầm định; internal listener có thể là 7007.

Tránh trailing slash không cần thiết trong base URL để giảm lỗi ghép URL hoặc double slash. Với path prefix, xác định rõ proxy giữ prefix hay rewrite prefix và đối chiếu URL thực tế.

## 5. Cấu hình CORS và reverse proxy

### 5.1. CORS origin phải khớp origin frontend

Origin gồm scheme, host và port; path không thuộc origin. `https://portal.example.com` khác `http://portal.example.com`, và khác `https://portal.example.com:8443`.

Ví dụ cấu hình:

```yaml
backend:
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

Nếu frontend và backend cùng host qua reverse proxy, request browser có thể là same-origin và không cần CORS cho route đó. Nếu browser gọi backend host khác, backend cần trả CORS header cho đúng frontend origin. Không dùng wildcard `*` cùng credentialed request; browser sẽ từ chối cấu hình này.

### 5.2. Kiểm tra preflight OPTIONS

Dùng browser DevTools để xác định request `OPTIONS` nào bị fail. Có thể kiểm tra thủ công:

```bash
curl -i -X OPTIONS \
  'https://backstage-api.example.com/api/catalog/entities' \
  -H 'Origin: https://portal.example.com' \
  -H 'Access-Control-Request-Method: GET' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

Kiểm tra response có `Access-Control-Allow-Origin` khớp origin được phép, methods/headers phù hợp và `Access-Control-Allow-Credentials` đúng khi dùng cookie/credential. Nếu request đi qua ingress, proxy có thể chặn OPTIONS trước khi tới backend; kiểm tra cả access log của proxy.

### 5.3. HTTPS termination và forwarded headers

Khi TLS kết thúc ở ingress/load balancer, backend có thể nhận request nội bộ bằng HTTP. Reverse proxy cần truyền đúng thông tin public request, đặc biệt host và scheme, thường qua các header `X-Forwarded-Host` và `X-Forwarded-Proto` theo topology. Nếu proxy gửi scheme `http`, backend hoặc auth provider có thể tạo redirect HTTP dù người dùng truy cập HTTPS.

Không tin forwarded headers từ mọi client trực tiếp. Chỉ nhận các header này từ proxy/load balancer tin cậy; chặn đường truy cập bypass proxy nếu policy yêu cầu.

### 5.4. Path rewrite sai

Các lỗi phổ biến:

- Browser gọi `/api/catalog/...` nhưng ingress route sang frontend service thay vì backend.
- Proxy strip `/api` trong khi backend route vẫn mong đợi `/api`.
- Proxy thêm `/api` lần thứ hai làm backend nhận `/api/api/...`.
- `backend.baseUrl` trỏ tới path prefix khác với ingress.
- Health check dùng sai path hoặc bị auth middleware chặn.

Đối chiếu request path trong browser, ingress access log và backend access log. Xác định request bị đổi path ở hop nào; không sửa plugin endpoint trước khi xác minh proxy rewrite.

## 6. Chẩn đoán OAuth và redirect URL không khớp

### 6.1. Callback URL phải trỏ tới backend public route

OAuth provider cần callback URL đã đăng ký chính xác. Với GitHub provider, callback thường có dạng:

```text
https://portal.example.com/api/auth/github/handler/frame
```

Đường dẫn callback phụ thuộc provider/flow và cấu hình Backstage. Dùng URL mà Backstage thực tế tạo ra hoặc tài liệu provider tương ứng; không tự thay `frame` bằng `redirect` nếu flow đang dùng không hỗ trợ.

Ví dụ config:

```yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${GITHUB_CLIENT_ID}
        clientSecret: ${GITHUB_CLIENT_SECRET}
        callbackUrl: https://portal.example.com/api/auth/github/handler/frame
```

Nếu frontend và backend ở hai host, callback thường nằm trên backend public URL, ví dụ `https://backstage-api.example.com/api/auth/github/handler/frame`. Kiểm tra cấu hình auth provider, `backend.baseUrl`, proxy route và callback URL đã đăng ký ở provider phải khớp nhau.

### 6.2. Dấu hiệu OAuth URL mismatch

- Provider báo `redirect_uri_mismatch`.
- Provider quay về host cũ hoặc `localhost`.
- Callback trả 404/502 do ingress không route `/api/auth/*` tới backend.
- Callback chạy HTTP trong khi provider yêu cầu HTTPS.
- Login bắt đầu được nhưng state/cookie validation fail sau redirect.
- Login thành công nhưng frontend không nhận session do origin/cookie khác.

### 6.3. Kiểm tra theo thứ tự

1. Ghi public frontend URL thực tế trên browser address bar.
2. Mở Network tab, tìm request bắt đầu OAuth và xem `redirect_uri` đã gửi tới provider.
3. So sánh với callback URL trong provider console.
4. Xác minh `backend.baseUrl` và `callbackUrl` trong config đã nạp.
5. Kiểm tra ingress route `/api/auth/*`, TLS và forwarded headers.
6. Sau callback, kiểm tra response, cookie domain/secure/same-site và frontend origin theo cấu hình auth.

Không copy authorization code, state, cookie hoặc access token vào ticket. Chỉ ghi hostname/path, status code, timestamp và request ID đã được làm sạch.

## 7. Cấu hình production mẫu tổng hợp

Ví dụ dưới đây dùng cùng host public cho frontend/backend, backend chạy nội bộ port 7007 và GitHub integration/auth. Các secret chỉ được tham chiếu qua env var:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  listen:
    port: 7007
  cors:
    origin: https://portal.example.com
    credentials: true
  auth:
    keys:
      - secret: ${BACKEND_SECRET}

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${GITHUB_CLIENT_ID}
        clientSecret: ${GITHUB_CLIENT_SECRET}
        callbackUrl: https://portal.example.com/api/auth/github/handler/frame
```

Đây là cấu hình khung. Các plugin và phiên bản Backstage có thể yêu cầu thêm cấu hình auth, catalog, database, TechDocs hoặc proxy. Không copy nguyên mẫu vào production nếu chưa đối chiếu schema và topology thật. `BACKEND_SECRET` phải là secret mạnh, ổn định và được quản lý/rotate theo quy trình; không dùng chuỗi ví dụ.

## 8. Quy trình chẩn đoán từng bước

```mermaid
flowchart TD
    A[Portal hoặc plugin lỗi] --> B{Backend có khởi động?}
    B -->|Không| C[Kiểm tra config layers, schema và env vars]
    B -->|Có| D{Browser gọi đúng URL?}
    D -->|Không| E[Đối chiếu app.baseUrl, backend.baseUrl và frontend build]
    D -->|Có| F{Request bị CORS hoặc redirect?}
    F -->|CORS| G[Kiểm tra cors.origin, OPTIONS và proxy]
    F -->|OAuth| H[Kiểm tra callbackUrl, provider và forwarded scheme]
    F -->|Không| I[Kiểm tra listener, Service targetPort và API route]
    C --> J[Validate config và kiểm tra secret an toàn]
    E --> J
    G --> K[Deploy có kiểm soát]
    H --> K
    I --> K
    J --> K
    K --> L[Smoke test portal, API, auth và plugin]
```

### Bước 1 — Xác định impact và phạm vi

- Portal không truy cập được, hay chỉ một plugin bị lỗi?
- Lỗi xuất hiện sau deploy, đổi secret, đổi domain, đổi ingress hay thay provider config?
- Tất cả replica bị lỗi hay chỉ một Pod?
- Local/staging/production khác nhau ở điểm nào?
- Có user đang đăng nhập hoặc tạo task bị ảnh hưởng không?

Ghi thời điểm, release/build ID, namespace, Pod revision và một request ID. Nếu sự cố ảnh hưởng toàn portal, dùng trang status/incident channel của tổ chức để thông báo theo quy trình.

### Bước 2 — Kiểm tra process và listener

```bash
kubectl -n backstage get pods -l app=backstage -o wide
kubectl -n backstage get deployment backstage -o yaml
kubectl -n backstage logs deployment/backstage --since=20m
kubectl -n backstage get service backstage -o yaml
```

Kiểm tra Pod Ready, restart count, image digest, env mapping, containerPort, Service port/targetPort và startup log. Nếu backend lắng nghe 7007 nhưng Service targetPort 7000, sửa mapping sau khi xác minh process config.

### Bước 3 — Xác định config overlay thực tế

- Kiểm tra command/entrypoint có các `--config` nào.
- Xác định thứ tự overlay.
- Xác minh file config được mount vào đúng container path.
- So sánh cấu hình nền và production overlay theo từng key bị lỗi.
- Kiểm tra có `app-config.local.yaml` bị nạp trong production không.
- Kiểm tra frontend bundle được build từ lớp config nào.

Không đọc/in toàn bộ config đã resolve nếu chưa redact. Đối chiếu có mục tiêu các path liên quan như `app.baseUrl`, `backend.baseUrl`, `backend.listen.port` và `backend.cors.origin`.

### Bước 4 — Kiểm tra biến môi trường

- Lấy danh sách placeholder `${...}` từ đúng file config đang nạp.
- Đối chiếu tên với Secret key, env mapping và process.
- Chỉ log `SET/MISSING`, không log value.
- Kiểm tra secret có rỗng, hết hạn hoặc sai scope không.
- Kiểm tra Pod đã được tạo lại sau khi secret/env đổi chưa.

### Bước 5 — Kiểm tra public URL và proxy

- So sánh browser URL với `app.baseUrl`.
- Xác minh backend public URL và `backend.baseUrl`.
- Kiểm tra `backend.cors.origin` khớp frontend origin.
- Kiểm tra ingress `/` và `/api/*` route đúng service/path.
- Kiểm tra TLS, forwarded host/proto và redirect.
- Kiểm tra port nội bộ, Service targetPort và readiness path.

### Bước 6 — Kiểm tra auth/provider

- So sánh OAuth callback URL thực tế với provider console.
- Kiểm tra client ID/secret có được inject đúng không.
- Kiểm tra provider environment key có khớp `auth.environment` không.
- Kiểm tra backend auth route và callback path qua proxy.
- Kiểm tra CORS/cookie/session sau callback.

### Bước 7 — Validate, deploy và xác minh

1. Sửa đúng config source hoặc secret mapping.
2. Chạy `config:check` với đúng config layers.
3. Review diff, đặc biệt URL và secret references.
4. Deploy canary/rolling theo quy trình của tổ chức.
5. Xác minh Pod mới nạp config, listener và health.
6. Mở portal bằng domain public, kiểm tra API, auth và plugin liên quan.
7. Quan sát error rate và rollback nếu regression vượt gate.

## 9. Bảng triệu chứng và hướng khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Bằng chứng phân biệt | Hướng xử lý |
|---|---|---|---|
| Backend không start, báo missing config | Placeholder env var thiếu | Startup log nêu config path/biến | Cấp env/secret đúng process, validate lại |
| Config parse/schema error | YAML indentation, key sai hoặc type sai | `config:check` chỉ path lỗi | Sửa file nguồn và overlay |
| Chạy local được, production fail | Production overlay không được nạp hoặc env khác | Command args và Pod env mapping | Sửa entrypoint/deployment config |
| Secret đổi nhưng không có hiệu lực | Pod env cũ hoặc process chưa restart | Pod creation time/revision | Rollout restart có kiểm soát |
| Portal gọi `localhost` | Frontend build dùng base URL local | Browser Network URL và build config | Rebuild frontend với config đúng hoặc sửa runtime injection |
| Browser báo CORS | Origin/scheme/port không khớp | OPTIONS response và browser console | Sửa `backend.cors.origin`/proxy route |
| OAuth `redirect_uri_mismatch` | Callback URL khác provider registration | `redirect_uri` trong network request | Đồng bộ backend base URL/callback/provider |
| OAuth redirect về HTTP | Proxy không truyền proto hoặc config base URL sai | Location header, forwarded proto | Sửa TLS termination/forwarded headers |
| API 502 | Backend listener/Service targetPort/ingress upstream sai | Proxy log, Pod port và Service targetPort | Đồng bộ listener và routing |
| API 404 `/api/api/...` | Proxy rewrite hoặc base path bị nhân đôi | Request path từng hop | Sửa rewrite/base path theo topology |
| GitHub plugin 401 | Token sai/hết hạn/thiếu quyền | Provider response và secret version | Rotate token đúng scope, restart Pod |
| Catalog link sai host | Base URL hoặc annotation/source URL sai | Link được render và catalog entity | Sửa URL nguồn/canonical base URL |

## 10. Kiểm thử sau khi sửa

### 10.1. Config validation

- [ ] Các file config đúng environment được nạp theo thứ tự đã định.
- [ ] `config:check` pass với cùng lớp config như production process.
- [ ] Không có placeholder bắt buộc chưa resolve.
- [ ] Không có secret bị in trong startup log hoặc config diagnostic.
- [ ] Schema/key/type khớp phiên bản Backstage và plugin đã cài.

### 10.2. Runtime và network

- [ ] Backend lắng nghe đúng port nội bộ.
- [ ] Service targetPort trỏ đúng listener.
- [ ] Pod Ready và health endpoint hoạt động.
- [ ] Frontend domain trả static app đúng.
- [ ] API request tới đúng public backend route.
- [ ] Ingress/proxy giữ hoặc rewrite path theo thiết kế.
- [ ] TLS và forwarded scheme/host đúng.

### 10.3. Browser, CORS và auth

- [ ] `app.baseUrl` khớp URL browser dùng.
- [ ] `backend.baseUrl` truy cập được từ client/provider theo topology.
- [ ] `backend.cors.origin` khớp frontend origin khi cross-origin.
- [ ] Preflight OPTIONS pass với methods/headers cần thiết.
- [ ] OAuth `redirect_uri` khớp provider callback registration.
- [ ] Cookie/session được lưu và gửi đúng domain/scheme.
- [ ] Không còn redirect tới localhost hoặc host nội bộ.

### 10.4. Plugin và portal workflow

- [ ] Catalog load entities.
- [ ] GitHub integration đọc repository theo quyền được cấp.
- [ ] Scaffolder tải template và chạy task sandbox.
- [ ] TechDocs tải/build tài liệu.
- [ ] Plugin proxy gọi đúng upstream.
- [ ] Link entity/repository/docs dùng domain/path hợp lệ.

### 10.5. Quan sát sau deploy

Theo dõi tối thiểu qua observation window phù hợp:

- Backend startup/restart và health.
- 4xx/5xx, timeout và latency theo route.
- CORS preflight failure.
- OAuth callback failure và login completion.
- Plugin initialization/API error.
- Catalog refresh và Scaffolder task failure.
- Secret/authentication provider 401/403.

Nếu portal tải được nhưng một workflow quan trọng chưa được kiểm tra, ghi rõ phần đó còn Hold thay vì đánh dấu toàn bộ cấu hình Pass.

## 11. Kubernetes và container checklist

### 11.1. Deployment/Service/Ingress

Đối chiếu các giá trị sau:

| Thành phần | Cần khớp với |
|---|---|
| Container process port | `backend.listen.port` |
| Container port declaration | Listener thực tế |
| Service `targetPort` | Container port/listener |
| Ingress backend service port | Service `port` |
| Public TLS host | `app.baseUrl` và backend public host nếu cùng domain |
| Ingress `/api` route | Backend API path và rewrite policy |
| Frontend route `/` | Frontend static service |

Khai báo `containerPort` không tự làm process lắng nghe cổng đó; cấu hình listener và command vẫn phải đúng.

### 11.2. Secret rotation

Khi rotate token/client secret:

1. Tạo secret version mới trong secret manager.
2. Cập nhật Kubernetes Secret/external secret reference.
3. Tạo rollout mới để process nhận env mới nếu dùng env injection.
4. Chờ Pod mới Ready.
5. Kiểm tra provider call bằng health/synthetic test an toàn.
6. Theo dõi 401/403 và chỉ thu hồi credential cũ khi rollout ổn định.

Không xóa credential cũ trước khi xác minh tất cả replica đã chuyển sang version mới, trừ trường hợp credential bị lộ cần revoke khẩn cấp theo incident procedure.

### 11.3. Rollback config

Nếu cấu hình mới làm backend không start:

- Revert config revision/Secret reference về bản đã biết tốt.
- Redeploy theo rolling policy.
- Xác minh Pod nạp lại cấu hình và service health.
- Kiểm tra frontend bundle nếu lỗi nằm ở static config; rollback backend không tự sửa bundle đã build sai.
- Lưu diff và nguyên nhân để tránh lặp lại.

Không rollback secret value đã bị lộ; phải rotate/revoke theo quy trình bảo mật.

## 12. Runbook xử lý incident cấu hình Backstage

| Bước | Hành động | Evidence cần lưu |
|---|---|---|
| 1. Detect | Phân loại startup, API, CORS, OAuth hay plugin issue | Alert, request ID, timestamp |
| 2. Scope | Xác định environment, release, replica và workflow bị ảnh hưởng | Pod revision, build ID, impact |
| 3. Config source | Xác định file và thứ tự config thực sự được nạp | Command args/entrypoint, config revision |
| 4. Env check | Kiểm tra placeholder và secret mapping, chỉ ghi SET/MISSING | Variable inventory, secret version |
| 5. URL map | Đối chiếu app/backend/listener/CORS/ingress | URL matrix, proxy route, TLS state |
| 6. Provider | Kiểm tra callback URL, OAuth provider và integration | Callback path, status code, provider config revision |
| 7. Validate | Chạy schema/config validation và review diff | `config:check` output đã redact |
| 8. Recover | Deploy config/secret đúng hoặc rollback revision | Deployment revision, Pod health |
| 9. Verify | Test portal, API, auth và plugin workflow | Synthetic result, browser/network evidence |
| 10. Close | Ghi root cause, impact và action owner | Incident report, follow-up |

### 12.1. Điều kiện đóng incident

- Backend và frontend đang dùng đúng config revision.
- Không còn placeholder bắt buộc thiếu.
- Secret đúng version đã được nạp vào mọi replica.
- Base URL, CORS, ingress path và TLS thống nhất.
- OAuth callback và sign-in workflow thành công.
- Catalog/Scaffolder/TechDocs hoặc plugin bị ảnh hưởng đã được kiểm tra.
- Error rate và latency trở về trong ngưỡng qua observation window.
- Không có secret bị lộ trong log/ticket; nếu có, đã xử lý rotation/revocation.

### 12.2. Phân loại root cause

- **Confirmed:** có log/config diff/request chứng minh nguyên nhân.
- **Contributing factor:** làm lỗi nặng hơn nhưng không phải trigger đầu tiên.
- **Hypothesis:** có dấu hiệu nhưng cần thêm test hoặc telemetry.
- **Unknown:** thiếu log, config revision hoặc request trace để kết luận.

Ví dụ: “Production frontend được build từ `app-config.yaml` có `app.baseUrl` là localhost vì build pipeline không nạp production overlay. Backend đang dùng public URL đúng, nên API backend hoạt động nhưng browser gọi nhầm localhost. Đã build lại frontend với overlay production, kiểm tra Network request và đăng nhập thành công.” Chỉ dùng kết luận này nếu build manifest và browser trace chứng minh.

## 13. Bài tập thực hành

### Bài 1 — Biến môi trường thiếu trong Kubernetes

Backend start thất bại với lỗi không resolve được `${GITHUB_TOKEN}`. Token có trong secret manager nhưng Pod không nhận biến. Hãy nêu các điểm cần kiểm tra theo thứ tự.

**Gợi ý:** kiểm tra Secret sync/controller, Secret name/key, Deployment `secretKeyRef`, tên env var, Pod revision và process container. Chỉ xác minh `SET/MISSING`, không in token. Sau khi mapping đúng, tạo Pod mới để env được nạp.

### Bài 2 — CORS sai origin

Frontend chạy `https://portal.example.com`, backend public là `https://backstage-api.example.com`, nhưng `backend.cors.origin` đang là `http://localhost:3000`. Browser báo CORS. Hãy xác định giá trị cần đổi và cách kiểm tra.

**Gợi ý:** origin phải là `https://portal.example.com`; kiểm tra OPTIONS preflight, Access-Control-Allow-Origin và credentials. Không đặt wildcard khi gửi credential.

### Bài 3 — OAuth callback về HTTP

Người dùng mở portal bằng HTTPS nhưng OAuth provider nhận callback `http://portal.example.com/api/auth/github/handler/frame`. Hãy tìm các lớp có thể tạo URL sai.

**Gợi ý:** `backend.baseUrl`, `callbackUrl`, ingress TLS termination và `X-Forwarded-Proto`. So sánh redirect_uri thực tế với provider registration và kiểm tra proxy trust.

### Bài 4 — Service port không khớp listener

Backstage backend lắng nghe port 7007 nhưng Kubernetes Service targetPort là 7000. Portal tải được nhưng API trả 502. Hãy nêu cách xác minh và sửa.

**Gợi ý:** kiểm tra process listener, containerPort, Service port/targetPort, ingress upstream và access log. Đồng bộ targetPort với port process thực sự lắng nghe; `containerPort` chỉ là metadata, không tự đổi listener.

### Bài 5 — Secret mới chưa được áp dụng

GitHub token đã rotate trong Kubernetes Secret nhưng một số replica vẫn trả 401. Hãy xác định nguyên nhân có thể và quy trình hoàn tất an toàn.

**Gợi ý:** env injection không cập nhật process đang chạy; một số Pod chưa restart hoặc rollout không đồng nhất. Tạo rollout có kiểm soát, xác minh tất cả replica dùng Secret version mới qua synthetic GitHub API call, rồi revoke token cũ theo policy.

## 14. Checklist phòng ngừa

### Configuration management

- [ ] Có file config nền và overlay rõ ràng theo môi trường.
- [ ] Production entrypoint nạp đúng file và đúng thứ tự.
- [ ] Config được validate bằng schema trước deploy.
- [ ] Không để local config override production.
- [ ] Frontend build và backend runtime dùng đúng nguồn config.

### Environment và secrets

- [ ] Mọi placeholder bắt buộc có inventory và nguồn cấp.
- [ ] Tên biến, Secret key và env mapping khớp chính xác.
- [ ] Secret không nằm trong Git, frontend bundle, log hoặc task output.
- [ ] Secret rotation có rollout/reload và xác minh mọi replica.
- [ ] Không có default yếu cho credential hoặc signing secret.

### URL, proxy và auth

- [ ] `app.baseUrl` khớp frontend public URL.
- [ ] `backend.baseUrl` là URL backend public có thể truy cập.
- [ ] `backend.listen.port` khớp process và Service targetPort.
- [ ] `backend.cors.origin` khớp frontend origin khi cross-origin.
- [ ] Ingress route/rewrite `/api` đúng.
- [ ] TLS và forwarded host/proto đúng.
- [ ] OAuth callback URL khớp provider registration.
- [ ] Không có redirect tới localhost hoặc host nội bộ.

### Verification và operations

- [ ] Có smoke test cho portal, backend API, catalog và auth.
- [ ] Có alert cho startup failure, 5xx, CORS/OAuth và plugin error.
- [ ] Có release/config revision trong log và deployment metadata.
- [ ] Có rollback config và frontend bundle riêng khi cần.
- [ ] Có owner duy trì config schema, secret rotation và canonical domains.

## Ghi nhớ

- Xác định config file và thứ tự override thực tế trước khi sửa giá trị.
- Backend thường nạp config lúc process start; env/Secret đổi cần process mới nếu được inject thành env.
- Frontend static bundle truyền thống có thể giữ config từ build time; runtime env change không nhất thiết cập nhật bundle.
- Không in secret để kiểm tra; chỉ ghi trạng thái SET/MISSING và version nguồn cấp.
- `app.baseUrl`, `backend.baseUrl`, `backend.listen.port` và `backend.cors.origin` có vai trò khác nhau.
- Public URL phải khớp scheme, host và port; listener nội bộ không phải địa chỉ để browser truy cập.
- CORS origin phải khớp origin frontend; không dùng wildcard với credentialed request.
- OAuth callback, ingress path, TLS termination và forwarded headers phải tạo ra cùng một URL công khai.
- Kiểm tra request trong browser, proxy log và backend log theo cùng timestamp/request ID để xác định hop gây sai.
- Chỉ đóng incident khi portal, API, auth và workflow plugin liên quan đã được kiểm tra sau deploy.

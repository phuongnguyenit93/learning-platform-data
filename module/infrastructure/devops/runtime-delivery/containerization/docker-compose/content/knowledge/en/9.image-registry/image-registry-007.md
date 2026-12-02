# Xử lý image không tồn tại, quyền truy cập bị từ chối và lỗi mạng

## 1. Ba nhóm lỗi cần phân biệt khi Compose lấy image

Khi vận hành một ứng dụng nhiều container bằng **Docker Compose**, lệnh `docker compose up` hoặc `docker compose pull` có thể thất bại trước khi API, database hoặc cache khởi động. Những thông báo thường gặp:

```text
manifest unknown
pull access denied for ...
repository does not exist or may require 'docker login'
unauthorized: authentication required
denied: requested access to the resource is denied
lookup registry.example.com: no such host
context deadline exceeded
x509: certificate signed by unknown authority
You have reached your pull rate limit
```

Các thông báo này thuộc ba nhóm nguyên nhân chính:

1. **Không tìm thấy image**: sai registry/repository/tag/digest, CI chưa push image, image chỉ có ở Engine khác, hoặc image không hỗ trợ kiến trúc đích.
2. **Xác thực/phân quyền**: tài khoản chưa đăng nhập, token sai/hết hạn, thiếu quyền `pull/read` với namespace/repository hoặc credential không có trong runner.
3. **Mạng/hạ tầng**: DNS, firewall, proxy, TLS/CA, timeout, sự cố registry hoặc giới hạn số yêu cầu.

Bài thuộc chương **Image và registry** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là xử lý các lỗi image trong stack phát triển và kiểm thử tích hợp có service, network, volume, biến môi trường, healthcheck, secrets và dữ liệu bền vững mà không sửa sai lớp hoặc xóa nhầm tài nguyên.

> **Nguyên tắc chẩn đoán:** lỗi lấy image xảy ra ở tầng **registry/build**, trước lỗi **runtime** của chương trình trong container. Đừng thay `healthcheck`, `depends_on` hay xóa volume nếu vấn đề đầu tiên là Compose chưa pull/build được image.

## 2. Hiểu tham chiếu image và vị trí thực hiện pull

Ví dụ service dùng image từ một registry private:

```yaml
services:
  api:
    image: registry.example.com:5000/team/catalog-api:1.4.0
    pull_policy: missing
```

Phân tích:

```text
registry.example.com:5000/team/catalog-api:1.4.0
└───── Registry host ───┘ └ repository ┘ └tag
```

| Phần của image ref | Ví dụ | Điều cần xác minh |
|---|---|---|
| Registry host và port | `registry.example.com:5000` | Đúng địa chỉ registry môi trường đang chạy, DNS, TCP port. |
| Namespace/repository | `team/catalog-api` | Đúng tên nhóm và đường dẫn repository; quyền truy cập áp dụng đúng namespace. |
| Tag | `1.4.0` | Tag đã được publish, không chỉ mới build trong CI. |
| Digest | `@sha256:<digest-thật>` | Digest đúng với artifact đã qua kiểm thử và tồn tại trong repository đó. |
| Platform | `linux/amd64`, `linux/arm64` | Registry có manifest phù hợp hệ điều hành và kiến trúc Engine không. |

Khi bỏ registry host, Docker thường giải quyết các tên phổ biến như `nginx:alpine` qua Docker Hub. Khi bỏ tag/digest, Docker thường dùng tag mặc định `latest`; **latest không phải cam kết về bản release mới nhất hay bản build bất biến**.

Một cách cố định image theo artifact phát hành là dùng digest thực:

```yaml
services:
  api:
    image: registry.example.com/team/catalog-api@sha256:<digest-thuc-te>
```

Chỉ dùng mẫu này sau khi thay placeholder bằng **digest có thật**. Với image đa kiến trúc, digest có thể tham chiếu manifest index; kết quả chạy còn tùy platform được chọn.

### Ai thực sự kết nối registry?

```mermaid
flowchart TD
    User["Người dùng hoặc CI"]
    Compose["Docker Compose<br/>compose.yaml, image, pull_policy"]
    Engine["Docker Engine được chọn<br/>image store, runtime"]
    Reg["Registry<br/>manifest, blobs, auth"]
    App["Container API/DB/cache"]
    User --> Compose
    Compose -->|"Yêu cầu pull/chạy"| Engine
    Engine -->|"HTTP(S), DNS, TLS, auth"| Reg
    Reg -->|"Image hoặc mã lỗi"| Engine
    Engine -->|"Nếu đã có image"| App
```

Nếu `docker context` trỏ tới Engine staging từ xa, kho image trên laptop **không phải** kho image staging. Proxy, DNS, chứng chỉ CA và kết nối từ phía Engine/builder có thể khác môi trường terminal đang nhập lệnh.

## 3. Quy trình kiểm tra ban đầu, chưa thay đổi dữ liệu

Chạy trong thư mục có `compose.yaml`:

```bash
docker context show
docker info --format 'Server={{.Name}} | OS={{.OperatingSystem}}'
docker compose version
docker compose config --quiet
docker compose config --images
docker compose ps -a
```

Những câu hỏi cần trả lời:

- **Engine đích:** `docker info` xác minh daemon thực sự trả lời. Cần xem `DOCKER_HOST`, `DOCKER_CONTEXT` hoặc `--context` nếu có ghi đè.
- **File Compose:** `config --quiet` kiểm tra cú pháp, cấu trúc và nhiều lỗi nội suy; không chứng minh image tồn tại ở registry.
- **Image ref:** `config --images` in các image sau khi Compose giải quyết cấu hình nếu bản Compose hỗ trợ; nếu không, dùng `docker compose config` và tìm `image`. Không chia sẻ output chứa thông tin cấu hình nhạy cảm.
- **Container:** `ps -a` cho thấy tình trạng project đã triển khai, không phải kết quả trực tiếp của việc xác thực registry.

Nếu service tên `api` được cấu hình **pull**:

```bash
docker compose pull api
```

Lệnh này có thể liên hệ registry và tải image, nhưng **không tạo lại container**. Cần phân biệt service build từ source; `docker compose build api` có thể là thao tác đúng hơn trong trường hợp đó.

Kiểm tra image đã tồn tại trong Engine hay chưa:

```bash
docker image ls
docker image inspect registry.example.com/team/catalog-api:1.4.0
```

Tham chiếu private ở đây chỉ là **ví dụ**; `image inspect` sẽ thất bại nếu image tương ứng không có trên Engine. Image hiện diện cục bộ không chứng minh registry còn giữ tag đó, hay image có trên một Engine khác.

### Sơ đồ chẩn đoán

```mermaid
flowchart TD
    Start["docker compose pull/up lỗi"]
    Verify["Xác minh context và image ref"]
    Kind{"Nhóm lỗi?"}
    NotFound["manifest/name unknown<br/>repo, tag, digest, platform"]
    Access["unauthorized/denied<br/>token, tài khoản, scope"]
    Net["DNS, timeout, x509<br/>proxy, route, CA"]
    Limits["429 hoặc HTTP 5xx<br/>giới hạn hoặc registry lỗi"]
    Finish["Thử pull một service<br/>rồi up/ps/logs"]
    Start --> Verify --> Kind
    Kind --> NotFound --> Finish
    Kind --> Access --> Finish
    Kind --> Net --> Finish
    Kind --> Limits --> Finish
```

**Chú ý:** một số registry có thể che giấu repository private khi client không đủ quyền. Vì vậy, dòng `repository does not exist or may require docker login` **không đủ** để khẳng định repository đã bị xóa.

## 4. Image không tồn tại: sửa đúng tên, tag hoặc nguồn build

### 4.1. Phân biệt manifest unknown và name unknown

Theo Docker Registry HTTP API V2:

- `MANIFEST_UNKNOWN`: registry không tìm được manifest theo tag/digest trong repository được hỏi.
- `NAME_UNKNOWN`: registry không biết repository đó.
- `NAME_INVALID`: tên repository không hợp lệ.

Ví dụ output minh họa:

```text
manifest for nginx:tag-khong-ton-tai not found: manifest unknown
```

Các nguyên nhân có thể gặp:

1. Gõ `catalog-api:1.4.0` trong khi CI chỉ push `catalog-api:1.4.0-rc1`.
2. Bỏ thiếu namespace `team/` hoặc trỏ sai registry host/port.
3. CI chỉ `docker build` mà chưa `docker push`; image chỉ ở máy builder.
4. Registry xóa tag theo chính sách retention, hoặc tag chưa từng được publish.
5. Đang dùng Docker context trỏ tới Engine không có image preload.
6. Image có manifest nhưng không có bản cho nền tảng đang chạy.

### 4.2. Lần theo image reference được nội suy

Một cấu hình có thể phụ thuộc biến môi trường:

```yaml
services:
  api:
    image: "${REGISTRY_HOST:?Set registry}/team/api:${IMAGE_TAG:?Set tag}"
    pull_policy: always
```

Ở CI, `REGISTRY_HOST` hoặc `IMAGE_TAG` có thể khác trên laptop. Dùng:

```bash
docker compose config --quiet
docker compose config --images
```

`config --quiet` phát hiện biến bắt buộc thiếu, còn `config --images` giúp nhìn thấy image ref thực tế. Đối chiếu ref này với artifact/tag/digest mà **pipeline đã push thành công**. Đừng đoán một tag khác chỉ vì nó trông hợp lệ.

### 4.3. Thử pull đúng image

Sau khi xác minh registry/repository/tag và quyền truy cập:

```bash
docker pull registry.example.com/team/catalog-api:1.4.0
```

Đây là lệnh minh họa, chỉ dùng khi bạn sở hữu hoặc được cấp quyền tới repository. Nếu sau khi xác minh quyền vẫn báo `manifest unknown`, cần publish đúng artifact hoặc sửa tham chiếu. Đăng nhập lại không thể tạo ra manifest chưa được publish.

Sau khi sửa cấu hình:

```bash
docker compose config --quiet
docker compose pull api
docker compose up -d api
docker compose ps
```

`pull` tải image; `up` áp dụng image cho container (tạo mới hoặc recreate khi cần).

### 4.4. Build source hay pull registry?

Nếu ứng dụng **được build trong repository hiện tại**, dùng mẫu sau để biểu đạt ý định:

```yaml
services:
  api:
    build:
      context: ./api
    image: local-api:dev
    pull_policy: build
```

```bash
docker compose build api
docker compose up -d api
```

Khi service đồng thời có `image` và `build` mà không khai báo `pull_policy`, Compose có thể **thử pull trước** rồi mới build nếu không tìm thấy image phù hợp. Nếu bạn muốn chạy source đang sửa, hãy chủ động dùng `pull_policy: build` hoặc `docker compose up --build`. Việc build có thể vẫn cần truy cập registry để lấy **base image trong Dockerfile**.

### 4.5. Có image nhưng không đúng platform

Output minh họa:

```text
no matching manifest for linux/arm64/v8 in the manifest list entries
```

Image/tag có thể tồn tại, nhưng không có artifact tương thích kiến trúc của Engine. Kiểm tra:

```bash
docker info --format 'OSType={{.OSType}} | Architecture={{.Architecture}}'
docker buildx imagetools inspect registry.example.com/team/catalog-api:1.4.0
```

`imagetools inspect` yêu cầu Buildx và quyền truy cập registry. Nên ưu tiên image hỗ trợ đúng platform đích. Chỉ thêm `platform: linux/amd64` khi image có bản AMD64 và host hỗ trợ chạy, có đánh giá tác động giả lập; ép platform không phải phương thuốc chung.

## 5. Quyền truy cập bị từ chối: đăng nhập và kiểm tra scope

### 5.1. Ý nghĩa UNAUTHORIZED và DENIED

```text
unauthorized: authentication required
denied: requested access to the resource is denied
pull access denied for team/api, repository does not exist or may require 'docker login'
```

- `UNAUTHORIZED` thường là chưa xác thực, credential không đúng, hết hạn hoặc không được registry chấp nhận.
- `DENIED` thường là tài khoản/token không có quyền thực hiện thao tác trên repository.
- `pull access denied` có thể xuất phát từ **sai tên repository** hoặc **thiếu quyền**; cần kiểm tra cả hai hướng.

Những trường hợp phổ biến gồm: credential dev không có trong CI runner, token thiếu scope pull/read, đang login sai registry host, tổ chức thay đổi quyền repository, token hết hạn/thu hồi hoặc dùng sai danh tính dịch vụ.

### 5.2. Login vào đúng registry host

```bash
docker login registry.example.com
```

Với registry sử dụng cổng riêng:

```bash
docker login registry.example.com:5000
```

Không đưa path repository vào địa chỉ login: `docker login registry.example.com/team/api` không phải cách xác định server đúng. Với Docker Hub, `docker login` không đối số có thể dùng luồng xác thực trình duyệt/device code, tùy phiên bản CLI.

Trong CI, nếu hệ thống đã cấp token bảo mật, ví dụ **Bash**:

```bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
```

`REGISTRY_TOKEN` và `REGISTRY_USER` phải được cấp từ kho secret/CI, không hard-code. Tránh bật `set -x` khi chạy lệnh chứa dữ liệu nhạy cảm; không dùng `--password <token>` vì có thể lộ qua lịch sử lệnh hoặc log.

`docker login` thành công **không khẳng định** tài khoản đọc được tất cả repository. Sau login, thử pull đúng image và đối chiếu scope `pull/read`, namespace, membership và quyền service account với người quản trị registry.

### 5.3. Credential nằm ở đâu?

Docker CLI có thể dùng credential store/helper; cấu hình thường ở `~/.docker/config.json` hoặc thư mục được chọn bởi `DOCKER_CONFIG`. Docker Desktop thường tích hợp kho credential của hệ điều hành. Nếu không có helper, credential có thể nằm trong `config.json` dưới dạng Base64 — **không phải mã hóa an toàn**.

Khi CI báo denied còn laptop pull được, kiểm tra:

1. Job CI và laptop có đang dùng **cùng registry host và repository** không?
2. CI đang chạy dưới tài khoản nào, có token hợp lệ không?
3. `DOCKER_CONFIG` và credential helper có đúng trên runner không?
4. Token có scope đọc image và chưa hết hạn không?
5. Chính sách tổ chức/registry có áp dụng SSO hoặc hạn chế bổ sung không?

Không sao chép file credential của dev vào image, Git hoặc log. `docker logout registry.example.com` chỉ xóa thông tin đăng nhập lưu cục bộ cho registry, không thu hồi token ở phía nhà cung cấp.

### 5.4. Registry auth khác Compose runtime secrets

Hai loại bí mật không cùng mục đích:

| Loại secret | Giai đoạn sử dụng | Ví dụ |
|---|---|---|
| Credential registry | **Trước khi container chạy**, để pull/push image | Token cấp cho `docker login`. |
| Compose `secrets` | **Trong container runtime**, ứng dụng đọc file secret | `/run/secrets/db_password` của PostgreSQL. |
| Build secrets | **Trong quá trình build**, khi Dockerfile cần truy cập tài nguyên riêng | BuildKit secret mount cho token tải package. |

Thêm `secrets:` vào service **không tự sửa lỗi pull unauthorized**. Ngược lại, login registry không tự cấp mật khẩu database cho ứng dụng. Đừng xử lý lỗi quyền bằng cách tự công khai repository private hoặc tắt bảo vệ registry.

## 6. Lỗi mạng, DNS, proxy và TLS

### 6.1. Phân loại theo lỗi nguyên văn

| Thông báo | Vùng cần kiểm tra | Nguyên nhân thường gặp |
|---|---|---|
| `lookup ... no such host` | DNS | Sai host, DNS của daemon, VPN hoặc vùng DNS nội bộ chưa truy cập. |
| `connection refused` | TCP | Host/port registry không lắng nghe hoặc dịch vụ/LB lỗi. |
| `i/o timeout` / `context deadline exceeded` | Mạng | Firewall, proxy, đường truyền hoặc registry phản hồi chậm. |
| `407 Proxy Authentication Required` | Proxy | Proxy yêu cầu credential hoặc daemon cấu hình sai. |
| `x509: certificate signed by unknown authority` | TLS | Docker daemon chưa tin CA nội bộ hoặc chứng chỉ của proxy. |
| `certificate has expired` / mismatch hostname | TLS | Cert quá hạn, thiếu SAN đúng host hoặc sai hostname. |
| `unexpected EOF` / `connection reset by peer` | Kết nối | Proxy/firewall/registry đóng kết nối giữa chừng. |
| HTTP `502/503/504` | Registry/upstream | Dịch vụ đích hoặc reverse proxy đang lỗi/tải cao. |
| HTTP `429` | Rate limit | Quá nhiều pull/request hoặc vượt hạn mức registry. |

Các dấu hiệu này giúp khoanh vùng, nhưng **không phải ánh xạ một-một**. Cần xem log đầy đủ đã loại bỏ token, URL ký số hoặc thông tin nhạy cảm.

### 6.2. Kiểm tra registry endpoint an toàn

Trên môi trường có quyền truy cập mạng phù hợp:

```bash
nslookup registry.example.com
curl -I https://registry.example.com/v2/
```

Registry ở đây là host giả định. HTTP **200** hoặc **401** từ `/v2/` thường cho thấy kết nối tới API Registry V2 đã tới nơi. HTTP **401 có thể là authentication challenge bình thường**, không mặc nhiên là lỗi mạng và cũng không bảo đảm bạn có quyền pull một repository.

Ví dụ Docker Hub:

```bash
curl -I https://registry-1.docker.io/v2/
```

Không bỏ kiểm tra TLS bằng `curl -k` để “sửa” lỗi chứng chỉ. Không gắn token vào URL hoặc lệnh debug được ghi log.

**Quan trọng:** `curl` trên laptop chỉ đo **mạng laptop**. Nếu Docker Engine chạy trên server từ xa, Docker Desktop VM hoặc qua remote builder, nơi pull image có proxy, DNS và trust store khác. Phải kiểm tra lớp mạng tại **đúng daemon/builder đang tải image**.

### 6.3. Proxy thuộc daemon, không phải service environment

Đặt:

```yaml
services:
  api:
    environment:
      HTTP_PROXY: http://proxy.example.com:3128
```

chỉ truyền biến cho container API; nó **không tự cấu hình đường ra registry của Docker daemon**.

Với Docker Engine Linux được quản trị qua cấu hình daemon, ví dụ một phần cấu hình proxy:

```json
{
  "proxies": {
    "http-proxy": "http://proxy.example.com:3128",
    "https-proxy": "http://proxy.example.com:3128",
    "no-proxy": "registry.internal.example.com,.internal.example.com"
  }
}
```

Đây chỉ là **minh họa**, không thay thế nội dung `daemon.json` đang có. Người quản trị cần hợp nhất cấu hình, kiểm tra policy và áp dụng/restart daemon khi phù hợp. Với **Docker Desktop**, cấu hình proxy qua Desktop Settings; tài liệu Docker nêu rằng phần `proxies` trong `daemon.json` không được Docker Desktop dùng theo cùng cách.

Một số hệ thống dùng biến `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` trong **môi trường khởi động daemon**. Registry nội bộ có thể cần `NO_PROXY` hợp lệ. Không chỉnh proxy bằng phỏng đoán khi không sở hữu cấu hình hạ tầng.

### 6.4. Lỗi TLS CA

Khi gặp:

```text
x509: certificate signed by unknown authority
```

kiểm tra chuỗi chứng chỉ, tên host, CA, thời hạn và cấu hình trust của Docker daemon. Với registry nội bộ dùng CA riêng, cài certificate theo hướng dẫn quản trị Docker và chính sách tổ chức. **Không** thêm registry vào danh sách insecure hoặc tắt TLS verification chỉ để vượt lỗi; hành vi đó làm giảm bảo vệ image và credential.

### 6.5. 429 khác 5xx

Docker Hub có thể trả HTTP `429` khi vượt pull rate limit hoặc abuse rate limit. Thông báo dài có hướng dẫn tăng hạn mức thường liên quan pull rate, còn `Too Many Requests` ngắn có thể chỉ giới hạn chống lạm dụng. Hạn mức phụ thuộc nhà cung cấp, tài khoản và thời điểm.

Cách xử lý là đăng nhập hợp lệ, giảm pull lặp, dùng cache/registry mirror được quản lý và retry **có backoff**. Tránh retry vòng lặp không giới hạn vì dễ làm tình trạng nặng hơn.

Với HTTP `5xx`, kiểm tra status page/log của registry hoặc proxy, thử lại có kiểm soát, liên hệ chủ hệ thống nếu kéo dài.

## 7. Đọc pull_policy trước khi quyết định sửa gì

`pull_policy` thay đổi thời điểm Compose liên hệ registry:

| Chính sách | Hành vi chính | Tác động tới chẩn đoán |
|---|---|---|
| `always` | Cố gắng pull mỗi lần chính sách áp dụng | Dễ bộc lộ lỗi network/auth mới; tag không tự bảo đảm reproducibility. |
| `missing` / `if_not_present` | Dùng image local khi có, pull khi thiếu; `latest` có ngoại lệ | Registry lỗi nhưng image đã cache có thể vẫn chạy; image cũ có thể bị dùng. |
| `never` | Không pull, yêu cầu image local | Nếu không có image ở Engine đích sẽ thất bại dù registry hoạt động. |
| `build` | Build từ `build:`, có thể dùng BuildKit cache | Build có thể vẫn cần pull base image hoặc dependency mạng. |
| `daily`, `weekly`, `every_<duration>` | Kiểm tra registry khi tới chu kỳ (nếu Compose hỗ trợ) | Không phải scheduler tự cập nhật container đang chạy. |

Ví dụ môi trường phát triển ưu tiên source:

```yaml
services:
  api:
    build: ./api
    image: my-api:dev
    pull_policy: build
```

Ví dụ môi trường offline đã chuẩn bị image:

```yaml
services:
  api:
    image: approved-api:stable
    pull_policy: never
```

`never` **không tự mang image từ laptop lên Engine remote**. Chuẩn bị image trên đúng Engine bằng cơ chế `docker load`, registry nội bộ hoặc quy trình triển khai đã được phê duyệt.

## 8. Lab: tách lỗi registry khỏi lỗi runtime

Lab dùng hai service công khai là **Nginx** và **Redis**, đủ để quan sát đường đi của image, network, volume, healthcheck và cleanup. Không cần credentials registry private để thực hành.

### 8.1. Tạo compose.yaml

Trong thư mục lab riêng, tạo:

```yaml
name: registry-triage-lab

services:
  web:
    image: nginx:1.27-alpine
    pull_policy: missing
    ports:
      - "127.0.0.1:18080:80"
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: redis:7.4-alpine
    pull_policy: missing
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  cache_data: {}
```

`web` và `cache` tham gia default network theo Compose. Redis dùng named volume `cache_data` để giữ dữ liệu. Healthcheck chạy `redis-cli ping` trong container Redis; Nginx đợi Redis healthy khi khởi động nhưng ví dụ **không xây dựng logic HTTP kết nối Redis**. Hai tag image minh họa có thể đổi theo vòng đời phát hành; với bài lab dài hạn nên chọn bản/digest còn được registry hỗ trợ.

### 8.2. Xác định Engine rồi pull từng service

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose config --images
docker image ls

docker compose pull web
docker compose pull cache
```

Nếu pull thành công:

```bash
docker compose up -d
docker compose ps
curl http://127.0.0.1:18080/
```

Nginx dự kiến trả HTTP thành công trên host cục bộ. Với PowerShell:

```powershell
(Invoke-WebRequest -Uri 'http://127.0.0.1:18080/').StatusCode
```

Nếu context trỏ tới Engine từ xa, cổng `127.0.0.1:18080` nằm ở **host Engine đó** chứ không phải loopback laptop.

### 8.3. Tái hiện lỗi tag không tồn tại bằng override

Tạo thêm file `compose.bad-image.yaml` trong chính thư mục lab:

```yaml
services:
  web:
    image: nginx:tag-khong-ton-tai-cho-demo
    pull_policy: always
```

Chạy:

```bash
docker compose -f compose.yaml -f compose.bad-image.yaml config --quiet
docker compose -f compose.yaml -f compose.bad-image.yaml pull web
```

Lệnh pull dự kiến thất bại ở nhóm **tag/manifest không tồn tại**; wording có thể là `manifest unknown` hoặc `not found` tùy CLI/registry. Đừng sửa image của môi trường khác chỉ để mô phỏng lỗi.

Bỏ override và thử lại với cấu hình gốc:

```bash
docker compose pull web
docker compose up -d
```

**Bài học:** lỗi tag không có không đòi hỏi xóa container database, xóa volume hoặc sửa healthcheck.

### 8.4. Tình huống private registry (mẫu, cần quyền thật)

Khi có repository do nhóm sở hữu:

```bash
docker login registry.example.com
docker pull registry.example.com/team/catalog-api:1.4.0
```

Nếu login thành công nhưng pull bị denied, kiểm tra scope `pull/read`; nếu manifest unknown sau khi quyền đã được xác minh, đối chiếu tag/digest đã push. Bài lab này không yêu cầu tự tạo registry private hoặc thay đổi quyền của bất kỳ repository nào.

### 8.5. Dừng lab và hiểu phạm vi dữ liệu

```bash
docker compose down
```

Lệnh dừng/xóa container và network của project, nhưng mặc định giữ named volume `cache_data`. Khi cố ý hủy toàn bộ dữ liệu lab trên đúng Engine/project:

```bash
docker compose down -v
```

`down -v` có thể xóa dữ liệu volume; đừng dùng với database/cache có dữ liệu cần giữ chỉ vì lỗi pull.

## 9. Các tình huống thực tế trong dev, CI và staging

### Tình huống A — CI build thành công, staging không pull được

CI báo build thành công, staging báo `manifest unknown`.

Cần kiểm tra: **đã push chưa**, push đến **registry/namespace/tag nào**, và deployment có dùng đúng **digest của artifact đã test** không. `docker build` không tự push image. Một tag như `1.4.0-ci-327` khác `1.4.0` dù cùng source.

Hướng bền vững: pipeline build/test/push, lưu digest thật, staging/production tham chiếu đúng artifact đã được chấp nhận.

### Tình huống B — Developer pull được, runner bị denied

Developer đã login bằng tài khoản cá nhân; runner CI dùng user/token khác hoặc chưa có credential helper. Kiểm tra registry host, identity của runner, token expiry, scope và quyền repository. Không sao chép credential cá nhân vào repo hay image.

### Tình huống C — Laptop có Internet, Docker Engine lại timeout

`curl` trên laptop trả kết quả nhưng `docker compose pull` timeout. Engine có thể ở VM/remote host với DNS, proxy hoặc CA khác. Xác minh `docker info`, kiểm tra cấu hình daemon/Docker Desktop và network tại đúng nơi tải image.

### Tình huống D — Pull thành công nhưng DB unhealthy

Khi image đã được tải và container chạy, lỗi chuyển sang **runtime**:

```bash
docker compose ps
docker compose logs --tail=100 db
docker compose config --quiet
```

Kiểm tra healthcheck, biến môi trường, secrets, quyền mount, named volume và network. Không mặc định thay tag hay lặp login nếu bằng chứng cho thấy lỗi nằm trong container.

### Tình huống E — CI pull đồng thời bị 429

Nhiều job sau NAT cùng một địa chỉ có thể chạm giới hạn pull hoặc abuse của registry. Cần kiểm tra thông báo, số lượt pull, token đăng nhập hợp lệ và chiến lược cache. Dùng retry có backoff, giới hạn đồng thời và registry mirror được quản lý; tránh vòng lặp pull liên tục.

## 10. Bảng tra cứu nhanh

| Dấu hiệu | Câu hỏi đầu tiên | Hướng xử lý |
|---|---|---|
| `manifest unknown` | Tag/digest có thật ở repo đã chọn không? | Đối chiếu release/push log, sửa image ref hoặc publish đúng artifact. |
| `name unknown` | Registry có biết repository đó không? | Kiểm tra host, namespace, repo và quyền. |
| `pull access denied` | Sai repo **hay** chưa có quyền? | Đối chiếu tên và token, không kết luận repo đã bị xóa. |
| `unauthorized` | Registry đã nhận credential hợp lệ chưa? | Login đúng host, kiểm tra expiry/credential helper. |
| `denied` hoặc `403` | Tài khoản có scope read/pull không? | Cấp quyền đúng repository theo chính sách. |
| `no matching manifest` | Image có bản cho platform đích không? | Kiểm tra manifest/kiến trúc, phát hành multi-platform khi cần. |
| `no such host` | DNS của daemon có giải tên registry không? | Kiểm tra DNS, VPN, domain, proxy. |
| `connection refused` | Đúng host/port và registry có lắng nghe không? | Kiểm tra registry service, LB, firewall. |
| `timeout` hoặc `unexpected EOF` | Mạng/proxy/registry có ngắt kết nối? | Kiểm tra route, proxy, trạng thái dịch vụ, retry phù hợp. |
| `x509 unknown authority` | CA/TLS chain đã được daemon tin cậy chưa? | Cấu hình CA hợp lệ, không tắt kiểm chứng TLS. |
| HTTP `429` | Pull quá thường xuyên hay rate limit? | Xác thực, cache, backoff, giảm request. |
| HTTP `5xx` | Registry/proxy có gặp sự cố? | Xem log/status, retry có kiểm soát. |
| Image có ở laptop nhưng remote không thấy | Context có trỏ Engine khác không? | Kiểm tra `docker info` và image store của Engine đích. |
| Pull xong nhưng container vẫn image cũ | Đã chạy `up` để cập nhật container chưa? | `docker compose up -d <service>`, xem `ps`/`images`. |

## 11. Checklist chẩn đoán không phá dữ liệu

Trước khi tác động tới stack:

1. **Đúng Engine và project:** context/endpoint/CI runner là gì?
2. **Đúng image ref:** Compose đã giải quyết registry/repository/tag/digest ra sao?
3. **Đúng chiến lược:** service cần pull hay build? `pull_policy` có phù hợp?
4. **Đúng nhóm lỗi:** not found, auth, platform, DNS/TLS/proxy hay 429/5xx?
5. **Bằng chứng từ registry/CI:** image đã push, token có scope, registry đang hoạt động?
6. **Thử riêng một service:** chạy `docker compose pull <service>` hoặc `docker pull <image>` khi phù hợp.
7. **Áp dụng và quan sát:** `docker compose up -d`, `ps`, `logs`, healthcheck.
8. **Bảo vệ dữ liệu:** không xóa volume, tắt TLS, đăng công khai repo private hoặc chạy prune diện rộng chỉ để sửa lỗi pull.

Khi báo cáo lỗi cho nhóm, cung cấp thời điểm, Engine/context, phiên bản Compose, image ref không nhạy cảm và **error nguyên văn đã che secret**. Không dán token, tệp Docker credential, URL ký số hoặc biến môi trường chứa mật khẩu vào log.

## 12. Bài tập tự kiểm tra

**Câu 1.** CI chỉ push `registry.example.com/team/api:2.1.0-rc3`, trong khi Compose yêu cầu `:2.1.0` và báo `manifest unknown`. Nên làm gì?

**Đáp án:** Dùng tag/digest thực sự đã được phát hành hoặc xuất bản tag `2.1.0` theo quy trình. Đăng nhập lại không tạo được manifest chưa tồn tại.

**Câu 2.** `docker login registry.example.com` thành công nhưng pull `team/api:stable` báo `denied`. Có thể kết luận quyền đã hợp lệ chưa?

**Đáp án:** Chưa. Login chỉ xác nhận credential tại registry; cần kiểm tra scope `pull/read` cho đúng namespace/repository.

**Câu 3.** `curl -I https://registry.example.com/v2/` trả HTTP 401. Có chứng minh registry bị lỗi mạng không?

**Đáp án:** Không. 401 có thể là challenge xác thực bình thường. Cần xem quá trình pull với credential/scope phù hợp và nguồn request từ Engine.

**Câu 4.** Local đã có image `team/api:dev` nhưng chạy Compose qua `staging` với `pull_policy: never` báo image không tồn tại. Vì sao?

**Đáp án:** Image store của Engine staging độc lập với laptop. Kiểm tra `docker --context staging image inspect team/api:dev`, sau đó preload hoặc chọn chính sách phù hợp.

**Câu 5.** Khi gặp `x509: certificate signed by unknown authority`, có nên thêm insecure registry?

**Đáp án:** Không. Kiểm tra hostname, chain và CA; cài CA cho Docker daemon theo chính sách để giữ xác thực TLS.

**Câu 6.** `docker compose pull db` thành công nhưng PostgreSQL unhealthy. Tiếp tục sửa registry có đúng không?

**Đáp án:** Chưa có cơ sở. Chuyển sang `docker compose ps`, `logs db`, healthcheck, quyền dữ liệu và secrets để điều tra runtime.

**Câu 7.** Vì sao `pull_policy: missing` đôi khi chạy khi registry đang gián đoạn?

**Đáp án:** Nếu image tag cụ thể đã có ở image store của Engine, Compose thường dùng image local; `latest` là trường hợp pull ngoại lệ. Đây không phải bảo đảm image là bản mới nhất hoặc toàn bộ stack không cần mạng.

---

## Tài liệu tham khảo

- [Docker Docs — Docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/)
- [Docker Docs — docker login và credential store](https://docs.docker.com/reference/cli/docker/login/)
- [Docker Docs — Compose pull_policy](https://docs.docker.com/reference/compose-file/services/#pull_policy)
- [Docker Docs — Compose Build Specification](https://docs.docker.com/reference/compose-file/build/)
- [Docker Docs — Cấu hình proxy cho Docker daemon](https://docs.docker.com/engine/daemon/proxy/)
- [Docker Docs — Troubleshoot Docker Hub](https://docs.docker.com/docker-hub/troubleshoot/)
- [CNCF Distribution — Registry HTTP API V2 và mã lỗi](https://distribution.github.io/distribution/spec/api/)

**Ghi nhớ:** khi `docker compose pull` hoặc `up` không lấy được image, hãy kiểm tra **context/Engine → image ref và build/pull policy → xác thực/quyền → DNS/TLS/proxy/rate limit**. Một thông báo `pull access denied` không đủ để phân biệt tag không tồn tại với thiếu quyền. Chỉ khi image đã được lấy và container chạy mới chuyển sang lớp healthcheck, network, secrets và dữ liệu trong volume. Cách phân loại này giúp sửa đúng lỗi và giữ stack Docker Compose có thể tái tạo.

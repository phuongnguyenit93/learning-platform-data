# Pull thất bại do tên image, xác thực, mạng hoặc chứng chỉ

## 1. Một thông báo `docker pull` thất bại có thể che giấu nhiều nguyên nhân

Trong một quy trình Docker, bước lấy image thường diễn ra trước khi tạo container: trực tiếp bằng `docker pull`, gián tiếp khi chạy `docker run`/`docker compose up` hoặc trong lúc BuildKit xử lý lệnh `FROM`. Nếu không kéo được image, cả quá trình triển khai có thể dừng lại dù ứng dụng chưa chạy một dòng mã nào.

Ví dụ:

```bash
docker pull registry.example.com/team/orders-api:1.4.2
```

Thông báo lỗi có thể xuất phát từ một trong nhiều lớp:

- **Tên image/reference:** sai cú pháp, registry, namespace, repository, tag hoặc digest; manifest không tồn tại; platform không có bản image phù hợp.
- **Xác thực và phân quyền:** chưa đăng nhập, token hết hạn, thiếu quyền đọc repository hoặc registry policy từ chối.
- **Mạng:** DNS không phân giải, proxy/firewall chặn, routing/VPN sai, timeout, registry mirror không tới được.
- **TLS và chứng chỉ:** CA chưa được tin cậy, chứng chỉ hết hạn, hostname không khớp, thiếu intermediate certificate, proxy TLS inspection.
- **Những nguyên nhân khác:** rate limiting, registry outage, local disk hết chỗ, builder/daemon không kết nối được, lỗi policy hoặc manifest format không tương thích.

Điểm quan trọng: **một lỗi nhìn như “pull access denied” không chứng minh chắc chắn mật khẩu sai**. Registry có thể trả thông báo mơ hồ để không tiết lộ repository riêng tư có tồn tại hay không. Ngược lại, HTTP `401` ở bước trao đổi thử thách xác thực (*auth challenge*) đôi khi là hành vi bình thường của Registry API, không phải kết luận cuối cùng rằng pull đã thất bại.

```mermaid
flowchart TD
    A["docker pull IMAGE"] --> B["Parse image reference"]
    B --> C["Xác định registry / DNS / endpoint"]
    C --> D["TLS handshake và trust CA"]
    D --> E["Registry auth challenge / token"]
    E --> F["Authorize repository pull"]
    F --> G["Resolve tag/digest và platform"]
    G --> H["Download blobs/layers"]
    H --> I["Verify content, lưu trong image store"]
    B -.->|"Tên sai"| X["Pull error"]
    C -.->|"DNS, proxy, timeout"| X
    D -.->|"x509"| X
    E -.->|"Login / token"| X
    F -.->|"Access denied"| X
    G -.->|"manifest unknown / platform"| X
    H -.->|"429, 5xx, disk / transfer"| X
```

**Mục tiêu học tập:** chẩn đoán có bằng chứng thay vì thử ngẫu nhiên; phân biệt tên/tag/digest, authentication và authorization, mạng Docker daemon và mạng client, lỗi chứng chỉ; biết lệnh đọc trạng thái và runbook xử lý an toàn cho development, Docker Compose, BuildKit và CI/CD.

## 2. Hiểu chính xác image reference trước khi tìm lỗi mạng

Một Docker image reference thường có dạng:

```text
registry.example.com/team/orders-api:1.4.2
└─── registry ───┘└── repository ──┘└tag┘
```

Hoặc theo digest:

```text
registry.example.com/team/orders-api@sha256:<64-hex>
```

Trong thực tế, phải thay `<64-hex>` bằng đúng digest được registry phát hành. Không thể dùng chuỗi placeholder để pull.

| Thành phần | Ví dụ | Ý nghĩa | Lỗi hay gặp |
|---|---|---|---|
| Registry hostname | `registry.example.com` | Server OCI/Docker Registry cần truy cập | Sai host, DNS không tồn tại, không đúng cổng |
| Registry port | `registry.example.com:5000` | Cổng dịch vụ registry nếu khác mặc định | Quên port, sai scheme hoặc firewall chặn |
| Repository path | `team/orders-api` | Namespace và tên repository | Nhầm tổ chức, sai chữ, thiếu quyền |
| Tag | `1.4.2` | Nhãn trỏ tới manifest/index | Tag chưa push, viết hoa/thường không đúng, tag bị đổi |
| Digest | `sha256:...` | Tham chiếu theo content hash | Copy sai digest hoặc repo không có manifest tương ứng |
| Platform | `linux/amd64`, `linux/arm64` | Nền tảng được chọn từ manifest/index | Không có image cho kiến trúc cần chạy |

### 2.1. Khi bỏ registry hoặc tag

Ví dụ:

```bash
docker pull alpine:3.20
docker pull docker.io/library/alpine:3.20
```

Thông thường, reference `alpine:3.20` được Docker hiểu theo Docker Hub và namespace mặc định của image chính thức. Nhưng với `registry.example.com/team/alpine:3.20`, Docker đang yêu cầu **repository khác hẳn**.

Khi không chỉ định tag, Docker thường dùng `latest`. **`latest` chỉ là tên tag**, không bảo đảm phiên bản mới nhất, an toàn nhất hoặc thậm chí tồn tại. Có những repository chỉ phát hành tag phiên bản rõ ràng và hoàn toàn không có `latest`.

### 2.2. Không nhầm port của registry với port của container ứng dụng

Trong:

```text
registry.example.com:5000/team/api:1.4.2
```

`5000` là cổng registry mà Docker Engine cần kết nối. Nó **không phải** cổng HTTP mà API bên trong container sẽ lắng nghe. Khả năng pull image không phụ thuộc trực tiếp vào cấu hình `ports: "8080:80"` của container sau này.

### 2.3. Tên repository và tag có quy tắc cú pháp riêng

Một số nguyên nhân bị từ chối ngay tại bước parse:

- Có khoảng trắng hoặc dấu nháy bị ghép sai vào reference.
- Dùng ký tự `/`, `:`, `@` ở vị trí sai.
- Tên repository chứa chữ hoa khi Docker yêu cầu repository name hợp lệ dạng chữ thường.
- Gõ `https://registry.example.com/team/api:1.0` vào vị trí image name; URI có scheme không phải Docker image reference hợp lệ.
- Coi tên image có dấu `:` cuối là tag rỗng, hoặc copy thêm dấu chấm/dấu phẩy từ tài liệu.

```bash
# Cú pháp ví dụ hợp lệ:
docker pull registry.example.com/team/api:1.4.2

# Ví dụ minh họa SAI; KHÔNG cần chạy:
# docker pull "https://registry.example.com/team/api:1.4.2"
# docker pull "Team/API:1.0"
```

Lỗi `invalid reference format` là dấu hiệu nên xem **chuỗi image thực** trước khi điều tra firewall hay chứng chỉ.

### 2.4. Tag không tồn tại khác lỗi login

`manifest unknown`, `manifest not found` hoặc thông báo tương tự thường gợi ý registry không tìm được manifest ứng với reference đã yêu cầu, nhưng vẫn có thể chịu ảnh hưởng registry policy. Ngược lại, `pull access denied` có thể do repository không tồn tại **hoặc** không được phép đọc.

Để phân biệt, cần so sánh với registry catalog/tags qua công cụ hoặc giao diện có quyền phù hợp, kiểm tra tên đầy đủ và kết quả đăng nhập. Không dựa chỉ vào một câu lỗi tiếng Anh để tự quyết định “phải login lại”.

## 3. Nhận dạng lỗi theo triệu chứng

| Dấu hiệu trong thông báo | Giả thuyết ưu tiên | Cần xác minh tiếp |
|---|---|---|
| `invalid reference format` | Reference sai cú pháp | Đường dẫn, ký tự, dấu `:`/`@`, biến Compose |
| `repository name must be lowercase` | Repository path có chữ hoa | Chuẩn hóa tên repository theo quy định |
| `manifest unknown` / `manifest not found` | Tag/digest không tồn tại hoặc không tra cứu được | Tên repo, tag đã push, registry và quyền |
| `no matching manifest for linux/arm64` | Registry không có bản phù hợp với platform | Xem manifest list/index và `--platform` |
| `pull access denied` / `repository does not exist or may require 'docker login'` | Sai repo hoặc quyền đọc | Đăng nhập đúng registry, permission và repo path |
| `unauthorized: authentication required` | Thiếu/không dùng được credentials | Auth flow, token, credential helper, registry host |
| `denied: requested access to the resource is denied` | Authenticated nhưng không đủ quyền hoặc policy chặn | Scope `pull`, group membership, policy |
| HTTP `401` | Có thể là auth challenge hoặc lỗi xác thực cuối | Xem toàn bộ giao dịch và token, không kết luận từ mã đơn lẻ |
| HTTP `403` | Thường là từ chối authorization/policy | RBAC, repo visibility, network allowlist |
| HTTP `404` | Tag/repository không có hoặc bị registry ẩn khi thiếu quyền | Reference và policy của registry |
| `toomanyrequests` / HTTP `429` | Rate limit/quota/policy hoặc quá nhiều yêu cầu | Registry account/quota, CI concurrency, retry |
| `lookup ... no such host` | DNS của daemon/builder không phân giải được | Resolver, proxy, host và Docker context |
| `i/o timeout` / `context deadline exceeded` | Mạng/proxy/registry chậm hoặc không tới được | DNS, TCP/TLS, firewall, registry status |
| `connection refused` | Địa chỉ/cổng đích không có service đang lắng nghe | Registry endpoint và proxy routing |
| `proxyconnect tcp` / `407 Proxy Authentication Required` | Proxy không kết nối được hoặc thiếu xác thực proxy | Daemon proxy, proxy credentials, allowlist |
| `x509: certificate signed by unknown authority` | CA chain chưa được trust ở nơi kết nối | CA registry/proxy, daemon trust store |
| `x509: certificate is valid for ..., not ...` | Hostname/SAN của cert không khớp | DNS, registry FQDN, certificate SAN |
| `certificate has expired or is not yet valid` | Thời hạn cert hoặc đồng hồ hệ thống sai | NotBefore/NotAfter, NTP, chain |
| `unexpected EOF` / `TLS handshake timeout` | Kết nối bị cắt, proxy/MTU/TLS/registry gặp lỗi | Thời điểm lỗi, mạng, proxy, registry logs |
| `no space left on device` | Image store/host hết dung lượng hoặc inode | Docker Root Dir, disk, quota; không prune bừa |
| HTTP `500`/`502`/`503` | Registry/mirror/proxy đang lỗi | Registry health và log upstream, thử lại có backoff |

**Bảng này đưa ra giả thuyết, không phải ánh xạ lỗi → một nguyên nhân duy nhất.** Ví dụ `context deadline exceeded` có thể do DNS, TLS handshake, layer download, proxy hoặc chính registry; cần tìm **bước cuối còn thành công**.

## 4. Quy trình 5 phút đầu: thu thập bằng chứng trước khi sửa

Một quy trình xử lý an toàn thường bắt đầu bằng **đọc trạng thái và tái hiện có giới hạn**.

### 4.1. Xác nhận chính xác lệnh và reference

Ghi lại (ẩn thông tin nhạy cảm):

1. Lệnh đầy đủ nhưng **không kèm mật khẩu/token**.
2. Registry hostname, repository path, tag hoặc digest.
3. OS/architecture và nền tảng bạn muốn chạy.
4. Thời điểm lỗi, error message và request ID nếu registry trả về.
5. Lệnh phát sinh từ `docker pull`, `docker compose pull` hay `docker buildx build`.

Trong pipeline, hãy xem **giá trị image reference sau nội suy biến**. Một biến rỗng như `IMAGE_TAG` có thể biến reference dự kiến `repo:<tag>` thành `repo:` và gây lỗi cú pháp, không liên quan mạng.

### 4.2. Kiểm tra Docker Engine thực đang được dùng

```bash
docker context show
docker context ls
docker version
docker info --format 'Engine={{.Name}} OS={{.OSType}} Architecture={{.Architecture}}'
```

Nếu `docker version` không thấy Server hoặc báo không kết nối daemon, đó là **lỗi kết nối Docker Engine** cần giải quyết trước khi khẳng định registry lỗi.

Quan trọng khi dùng remote Docker context:

- Docker CLI chạy trên laptop nhưng Docker Engine có thể nằm trên server.
- `docker pull` yêu cầu **Engine đích** tải image; kết nối mạng, CA và proxy tại daemon/builder có thể khác laptop.
- Docker Desktop thường có Engine nằm trong môi trường Linux/VM do Desktop quản lý.

Không dùng việc browser của laptop mở được URL registry làm bằng chứng daemon từ xa cũng pull được.

### 4.3. Thử image công khai đã biết và image mục tiêu

```bash
# Nếu có Internet/registry access và bạn được phép tải image:
docker pull docker.io/library/alpine:3.20

# Thay bằng tham chiếu thực cần xử lý:
docker pull registry.example.com/team/orders-api:1.4.2
```

Kết quả có ích:

| Alpine công khai | Image mục tiêu | Gợi ý điều tra |
|---|---|---|
| Pull thành công | Fail `unauthorized` | Khả năng cao là credentials/repository/policy của registry mục tiêu |
| Pull thành công | Fail `manifest unknown` | Xem tag/digest và tên repo; chưa cần sửa DNS toàn host |
| Cả hai fail DNS/timeout | Cả hai không kết nối được | Xem daemon networking/proxy/DNS/đường ra |
| Alpine fail `429` | Registry private vẫn pull được | Có thể là rate limit riêng Docker Hub |
| Cả hai fail `x509` | Có thể proxy TLS inspection/CA trên Engine | Kiểm tra certificate chain theo từng registry |

Đây chỉ là **tín hiệu khoanh vùng**, không chứng minh tuyệt đối. Hai registries có routing, proxy, ACL và tình trạng availability khác nhau.

### 4.4. Giữ nguyên cấu hình khi chưa rõ nguyên nhân

Trong 5 phút đầu **không**:

- Đặt registry thành `insecure-registries` chỉ để bỏ qua x509.
- Sửa `/etc/docker/daemon.json` hoặc restart daemon trên production khi chưa có change plan.
- Dùng `docker system prune -a` để thử sửa lỗi login hoặc timeout.
- Đưa mật khẩu lên dòng lệnh hoặc đăng error log chứa token công khai.
- Chuyển sang một registry/image có tên gần giống mà chưa kiểm chứng nguồn phát hành.

Ưu tiên một đường điều tra có khả năng **quay lui** và ít làm thay đổi hệ thống nhất.

## 5. Nhánh A — Tên image, tag, digest hoặc platform sai

Khi reference sai, sửa mạng hoặc login nhiều lần hiếm khi giải quyết được. Hãy bắt đầu bằng câu hỏi: **“Registry và repository này có đúng đối tượng được pipeline phát hành không?”**

### 5.1. So sánh reference trong build và deploy

Một release có thể được build bằng:

```bash
# Ví dụ cú pháp trong pipeline; không push thật khi chưa có quyền.
docker buildx build \
  -t registry.example.com/team/orders-api:1.4.2 \
  --push .
```

Nhưng file Compose lại viết:

```yaml
services:
  api:
    image: registry.example.com/teams/orders-api:1.4.2
```

`team` và `teams` là **hai repository paths khác nhau**. Lỗi có thể hiển thị như không tồn tại hoặc cần đăng nhập, nhưng thay password không chữa được sai tên. Tương tự, `orders-api:1.4.2` trên Docker Hub không tự là image `registry.example.com/team/orders-api:1.4.2`.

Checklist đối chiếu:

1. Registry hostname và port chính xác?
2. Namespace/team/organization có đúng?
3. Repository name đúng chữ và dấu gạch nối?
4. Tag đã được push thành công, hay CI dừng trước bước push?
5. Có quy tắc tag suffix cho môi trường, branch, commit hoặc platform?
6. Reference được nội suy từ biến nào và có bị rỗng/ghép sai?

### 5.2. Phân biệt tag mutable và digest

```text
registry.example.com/team/orders-api:1.4.2
registry.example.com/team/orders-api@sha256:<DIGEST_THUC>
```

Tag là một nhãn trỏ tới image manifest/index theo registry tại thời điểm tra cứu; nó có thể được đổi mục tiêu nếu policy cho phép. Digest `sha256:...` định danh nội dung của manifest hoặc image index, nhưng **không tự xác thực nguồn phát hành**.

Nếu pipeline đã ghi digest của artifact được kiểm thử, triển khai theo reference digest giúp giảm rủi ro tag bị đổi giữa build và deploy:

```yaml
services:
  api:
    image: registry.example.com/team/orders-api@sha256:<DIGEST_DA_VERIFY>
```

Đây là template; digest phải được lấy từ release metadata/registry và kiểm chứng theo policy. `manifest unknown` khi pull theo digest có thể vì digest bị copy sai, repository không có object đó, artifact bị xóa/garbage-collected, sai quyền hoặc registry/mirror thay đổi cách lưu artifact.

### 5.3. Kiểm tra manifest/index trên registry

Nếu máy có Docker Buildx:

```bash
# Yêu cầu có quyền truy cập registry; sử dụng tag thật thay ví dụ.
docker buildx imagetools inspect \
  registry.example.com/team/orders-api:1.4.2
```

Lệnh có thể cho biết digest và danh sách platform manifests mà registry trả về. Khi không truy xuất được do `unauthorized`, chưa thể kết luận tag thiếu; cần xử lý quyền trước. Khi output cho thấy image chỉ có `linux/amd64`, ta có bằng chứng về phạm vi platform.

Không đánh đồng `docker image inspect .Id` với registry manifest/index digest. `.Id` thường biểu thị image config digest trong local store, còn manifest/index digest đại diện object khác. Các thông tin `RepoDigests` cũng tùy trạng thái local image store và quá trình pull.

### 5.4. `no matching manifest` là bài toán kiến trúc

Ví dụ Engine chạy `linux/arm64` nhưng registry chỉ chứa image `linux/amd64`. Pull mặc định có thể thất bại với thông báo:

```text
no matching manifest for linux/arm64/v8 in the manifest list entries
```

Kiểm tra Engine:

```bash
docker info --format 'OS={{.OSType}} Arch={{.Architecture}}'
```

Kiểm tra các platform trên registry qua `imagetools inspect` (nếu có và được cấp quyền), rồi quyết định:

- **Phương án ưu tiên:** publish image phù hợp platform thực tế bằng pipeline multi-platform đã được kiểm thử.
- **Phương án thử nghiệm:** chỉ định `docker pull --platform linux/amd64 ...` nếu manifest tồn tại. Việc pull được **không đảm bảo chạy được** trên arm64 nếu thiếu cơ chế tương thích/emulation.
- **Không tự sửa:** `--platform` không tạo ra manifest mà registry không có và không tự bảo đảm tính đúng đắn của binary cross-architecture.

```bash
# Chỉ khi registry thực sự có image cho linux/amd64.
docker pull --platform linux/amd64 \
  registry.example.com/team/orders-api:1.4.2
```

### 5.5. Tránh “sửa” bằng cách chuyển sang image trôi nổi

Nếu `api:1.4.2` không tồn tại, không mặc định thay bằng `api:latest` để deployment thành công. Có thể bạn đã vô tình chạy một build khác, chưa được test hoặc không phù hợp database schema.

Hướng đúng là kiểm tra release pipeline, tag/digest được phê duyệt, quyền truy cập registry và artifact retention; nếu release chưa được push, phải hoàn tất quy trình phát hành.

## 6. Nhánh B — Authentication và authorization của registry

**Authentication (xác thực)** trả lời “bạn là ai?”. **Authorization (phân quyền)** trả lời “danh tính đó có quyền `pull` repository này không?”. Một danh tính có thể đăng nhập thành công nhưng vẫn bị từ chối đọc một image riêng tư.

### 6.1. Phân biệt `docker login` và `docker pull`

```bash
# Registry riêng, có thể yêu cầu username/password/token tương tác:
docker login registry.example.com

# Registry ở cổng riêng:
docker login registry.example.com:5000
```

`docker login` xác thực với **registry host**, không kèm scheme `https://` hay đường dẫn `/team/orders-api`. Với Docker Hub, phiên bản CLI và chính sách account có thể hỗ trợ luồng đăng nhập trình duyệt hoặc username/token.

Đăng nhập thành công chỉ chứng minh thông tin xác thực được chấp nhận theo luồng đó; nó **không xác nhận quyền đọc mọi repository** trên registry.

### 6.2. Token và quyền tối thiểu

Registry có thể dùng:

- Tài khoản cá nhân hoặc service/robot account.
- Access token / personal access token.
- Token ngắn hạn được CI/OIDC exchange.
- OAuth/OIDC/SSO hoặc token registry theo phạm vi repository.

Trong mô hình Registry HTTP API phổ biến, token có thể chứa scope tương đương:

```text
repository:team/orders-api:pull
```

Một token chỉ có `push` hoặc chỉ có quyền tới `team/another-api` có thể không pull được `team/orders-api`. Token hết hạn, bị thu hồi, thiếu quyền đọc package hoặc account không thuộc team tương ứng cũng gây lỗi.

**Nguyên tắc:** cấp quyền `pull` đúng repository cho identity deploy; quyền `push` chỉ dành cho pipeline phát hành cần ghi. Không cấp admin/owner rộng chỉ để xử lý `unauthorized`.

### 6.3. Không ghi password/token trong dòng lệnh hoặc log

Đối với automation, Docker hỗ trợ `--password-stdin`:

```bash
# TEMPLATE: file/pipe secret phải được tạo an toàn bởi secret manager.
# Không commit, không in và không đặt token vào dòng lệnh.
cat /secure/runtime/registry-token |
  docker login registry.example.com \
    --username ci-pull-bot \
    --password-stdin
```

Đường dẫn `/secure/runtime/registry-token` chỉ là **placeholder minh họa**; phải thay bằng kênh cấp secret thực của CI. Dùng stdin tránh đưa token vào tham số lệnh có thể xuất hiện trong process list hoặc shell history, nhưng credentials vẫn cần được bảo vệ ở nơi chúng được cấp phát/lưu.

Tránh:

```text
docker login -u admin -p MY_SUPER_SECRET_PASSWORD registry.example.com
```

Đây là anti-pattern, **không phải lệnh cần chạy**. Nếu một token đã xuất hiện trong CI log, chat hoặc ticket, phải xử lý theo quy trình revoke/rotate của tổ chức, không chỉ xóa dòng log rồi coi như an toàn.

### 6.4. Credentials của CLI và kết nối mạng của daemon là hai lớp

Docker CLI thường quản lý registry authentication trong cấu hình client và **credential helper/store** dưới profile người gọi, ví dụ `~/.docker/config.json` hoặc vị trí theo `DOCKER_CONFIG`.

Khi người A login, người B hoặc một CI runner khác **không tự có credentials giống A**. Tương tự:

- Chạy `docker login` dưới tài khoản shell cá nhân không chắc giúp service CI dùng `DOCKER_CONFIG` của user khác.
- Chạy `sudo docker pull` có thể làm luồng tìm credentials khác với `docker pull` không sudo, tùy cách CLI được gọi và môi trường.
- Remote daemon có thể thực hiện network request, trong khi credential được Docker client cung cấp theo cơ chế API; vì vậy phải kiểm tra cả client auth context lẫn daemon network.
- Buildx có thể dùng builder riêng; registry auth còn phụ thuộc build client/session, builder và driver.

Không đọc hoặc chia sẻ nguyên file client config nếu chứa token dạng có thể giải mã hoặc thông tin credential helper. Trong một ticket, chỉ cần chỉ ra **có/không có credential và registry host đúng hay sai**, không cung cấp secret.

### 6.5. Các nguyên nhân authorization vẫn fail sau login

Nếu `docker login registry.example.com` báo thành công nhưng pull vẫn fail:

1. **Sai repository path**: account có quyền `team-a` nhưng lệnh pull `team-b`.
2. **Sai registry hostname/port**: login `registry.example.com` nhưng pull `registry.example.com:5000`; hai endpoint có thể là hai auth scopes/config khác nhau.
3. **Token scope thiếu pull**: có quyền push hoặc metadata nhưng thiếu read repository.
4. **Policy namespace/package visibility**: repository tồn tại nhưng private, cần group membership hoặc được cấp access.
5. **CI dùng identity khác**: job deploy và job build không dùng cùng service account.
6. **Registry chính sách bổ sung**: giới hạn IP, tag, vulnerability policy, geo, quotas hoặc trạng thái organization.
7. **Credential helper lỗi**: CLI không lấy được credential đã lưu hoặc helper không hoạt động trong headless runner.

Chẩn đoán đúng bằng **tên host + repo + identity + scope + policy**, thay vì lặp `docker login` với mật khẩu có quyền cao hơn.

### 6.6. HTTP 401 có thể chỉ là bước đầu của Registry API

Với Docker Registry v2, client có thể gửi request tới `/v2/` và nhận `401 Unauthorized` cùng header `WWW-Authenticate`, cho biết phải lấy token từ một auth service. Sau đó client xin token theo scope và gửi request đã xác thực.

Vì vậy:

```bash
# Chỉ kiểm tra HTTP headers/TLS, KHÔNG gửi credentials.
curl -I https://registry.example.com/v2/
```

Nếu trả `401` với auth challenge phù hợp, nó có thể chứng minh **registry endpoint đang phản hồi**, không phải bằng chứng registry hỏng. Nếu `docker pull` cuối cùng vẫn fail `unauthorized`, cần kiểm tra token, scope và policy.

### 6.7. 403, 404 và việc che giấu repository

Một registry có thể trả `403 Forbidden` vì danh tính được xác thực nhưng không được phép đọc. Registry khác có thể trả `404 Not Found` cho tài nguyên riêng tư để không tiết lộ sự tồn tại.

Không lấy sự khác nhau giữa HTTP 403/404 làm cơ sở cho kỹ thuật “liệt kê repository của người khác”. Trong tình huống được cấp phép, hỏi owner/pipeline để đối chiếu repository/tag và quyền `pull` tương ứng.

## 7. Nhánh C — DNS, route, proxy, firewall và registry mirror

Lỗi mạng cần điều tra theo vị trí **thực sự gửi request tới registry**, không chỉ theo terminal người vận hành.

### 7.1. Sơ đồ các đường kết nối có thể khác nhau

```mermaid
flowchart LR
    U["Laptop / CI CLI"] -->|"Docker API"| D["Docker Engine host"]
    D -->|"DNS/TCP/TLS"| R["Registry"]
    U -->|"docker buildx build"| B["Buildx builder khác"]
    B -->|"DNS/TCP/TLS"| R
    D --> P["Corporate proxy / registry mirror"]
    P --> R
```

`docker pull` thường do daemon/Image service kết nối registry. BuildKit có thể hoạt động trong daemon hoặc builder `docker-container`/remote, nên `FROM` thất bại ở builder dù `docker pull` trực tiếp thành công.

**Một container ứng dụng không liên quan có DNS hoạt động không chứng minh daemon có DNS đúng.** Thêm `dns: 8.8.8.8` vào Compose service thường không chữa được một lỗi khi daemon pull image **trước khi container được tạo**.

### 7.2. Kiểm tra phân giải tên tại host phù hợp

Trên **Linux host của Docker Engine**, hoặc host/builder tương ứng nếu được phép:

```bash
# Lệnh đọc. Chạy tại nơi thực sự có kết nối tới registry.
getent hosts registry.example.com
nslookup registry.example.com
```

Không phải mọi host có cả `getent` và `nslookup`. Kết quả nên được so với DNS policy, private DNS zone, VPN và máy chủ proxy được cấp phép. Trên Windows có thể dùng `Resolve-DnsName` và `Test-NetConnection` trong PowerShell.

Nếu hostname chỉ phân giải được khi kết nối VPN, phải kiểm tra **Engine host/builder có dùng VPN hoặc private DNS phù hợp không**. Tên private registry có thể không được DNS công cộng biết.

### 7.3. Kiểm tra HTTP/TLS endpoint, hiểu đúng kết quả

```bash
# Chạy trên host có kết nối, không gửi token.
curl -I --connect-timeout 5 https://registry.example.com/v2/
```

Kết quả cần diễn giải:

- `200 OK` hoặc `401` có `WWW-Authenticate` có thể là bằng chứng registry API đang phản hồi.
- `Could not resolve host` gợi ý DNS/endpoint.
- `Connection timed out` có thể do firewall/routing/proxy, không chỉ do registry down.
- `SSL certificate problem` dẫn tới nhánh certificate trust.
- HTTP `407` gợi ý proxy authentication.
- `301`/`302` có thể cần xem đích redirect có hợp lệ hay bị proxy sửa, không tự gửi credential sang host lạ.

Một HTTP request từ host vẫn **không kiểm tra toàn bộ luồng pull**: các blob có thể tải từ CDN/endpoint chuyển hướng khác cần firewall egress riêng.

### 7.4. Proxy của Docker daemon khác proxy của terminal

Trong mạng doanh nghiệp, laptop có thể có `HTTPS_PROXY` nhưng Docker daemon là service khác với environment và proxy settings riêng.

Các vị trí cấu hình có thể là:

- Daemon proxy settings qua cấu hình Engine được phiên bản hỗ trợ.
- Service manager environment, ví dụ systemd drop-in trên Linux rootful.
- Docker Desktop proxy settings.
- Cấu hình riêng của BuildKit builder/CI runner.

Nếu proxy dùng authentication, không đưa password trực tiếp vào ticket, `daemon.json` trong repository public hoặc output debug. Dùng secret storage và chính sách vận hành phù hợp.

`NO_PROXY` cần phản ánh **đúng registry nội bộ**, endpoint service và cách công cụ hiểu hostname/domain; đặt quá rộng có thể đưa traffic ra sai đường. Đừng bỏ qua proxy tổ chức chỉ vì một lệnh `curl` từ laptop hoạt động.

### 7.5. Registry mirror và lỗi khác nhau giữa các máy

Docker daemon có thể cấu hình mirror cho một số luồng pull, ví dụ Docker Hub. Khi mirror gặp sự cố hoặc có nội dung cũ, pull có thể fail dù registry gốc vẫn hoạt động. Docker Desktop và CI builders cũng có thể dùng đường pull khác nhau.

Kiểm tra:

```bash
docker info
```

Trong output, xem các phần về registry mirrors, HTTP/HTTPS proxy và Docker Root Dir nếu có. **Rà soát/ẩn thông tin nhạy cảm** trước khi chia sẻ output. Đừng sửa `registry-mirrors` hoặc restart daemon trong lúc chẩn đoán nếu chưa có change approval.

### 7.6. Timeout, MTU và tải layer

Phân biệt lỗi xảy ra khi:

1. Resolve registry hostname.
2. Kết nối TCP tới 443/port riêng.
3. TLS handshake.
4. Lấy token/manifest.
5. Download các layer blobs, có thể từ CDN/redirect khác.

Nếu manifest đã lấy được nhưng tải layer treo hoặc `unexpected EOF`, cần điều tra firewall, proxy body-size/idle timeout, CDN egress, VPN MTU, packet loss, disk hoặc rate limiting. Không kết luận “DNS hỏng” chỉ vì cuối cùng lệnh trả `context deadline exceeded`.

### 7.7. Sửa mạng có phạm vi và khả năng rollback

Thay DNS của toàn host, cấu hình proxy daemon hoặc firewall rules có thể ảnh hưởng mọi container. Vì vậy:

- Thu thập trước–sau hostname, IP, latency và error message.
- Xác nhận host/builder cần egress tới những registry/auth/CDN endpoints nào.
- Thử trên môi trường có kiểm soát nếu thay đổi rộng.
- Có backup cấu hình, người phê duyệt và rollback.
- Không dùng `network_mode: host` hay cấp `--privileged` cho container chỉ để thử sửa lỗi pull.

## 8. Nhánh D — TLS, x509 và chuỗi chứng chỉ

Registry HTTPS xác thực danh tính server qua chứng chỉ và **chuỗi tin cậy CA**. Nếu TLS handshake không đủ tin cậy, Docker có thể dừng trước khi kiểm tra token hay manifest.

### 8.1. Phân loại lỗi TLS quan trọng

| Thông báo | Nghi vấn | Hướng khắc phục đúng |
|---|---|---|
| `x509: certificate signed by unknown authority` | CA nội bộ/proxy chưa được trust hoặc thiếu intermediate | Cấp đúng CA chain từ PKI tin cậy tại Engine/builder |
| `certificate is valid for X, not Y` | Registry hostname không nằm trong SAN | Sửa hostname hoặc phát hành cert có SAN đúng |
| `certificate has expired or is not yet valid` | Cert hết hạn/chưa hiệu lực hoặc đồng hồ sai | Kiểm tra thời gian NTP và renew cert/chain |
| `remote error: tls: handshake failure` | TLS policy/version/cipher/certificate hai bên không tương thích | Kiểm tra server/proxy và daemon/client logs |
| `server gave HTTP response to HTTPS client` | Endpoint HTTP trần khi client kỳ vọng HTTPS hoặc proxy cấu hình sai | Sửa endpoint/TLS, không vội tắt xác minh |
| `tls: first record does not look like a TLS handshake` | Traffic nhận về không phải TLS phù hợp | Kiểm tra scheme, port, reverse proxy và firewall |

**Không dùng `curl -k`, `--insecure` hoặc khai báo `insecure-registries` làm cách “khắc phục” mặc định**. Chúng loại bỏ hoặc làm giảm xác minh TLS, có thể mở đường cho giả mạo registry/MITM và kéo image không đúng nguồn.

### 8.2. Kiểm tra chứng chỉ và hostname tại endpoint thật

Nếu host có OpenSSL và bạn có quyền điều tra:

```bash
# Kiểm tra cert chain mà endpoint thực cung cấp.
openssl s_client \
  -connect registry.example.com:443 \
  -servername registry.example.com \
  -showcerts
```

Kiểm tra `subjectAltName`, issuer, thời hạn, intermediate chain và trạng thái xác minh. `-servername` rất quan trọng khi registry dùng SNI và một IP phục vụ nhiều hostnames.

Bạn có thể kiểm tra một CA cụ thể đã được cấp qua kênh đáng tin:

```bash
# CA path là ví dụ: phải dùng file CA chính thức của tổ chức.
curl --cacert /path/to/corporate-root-ca.crt \
  -I https://registry.example.com/v2/
```

Nếu trả HTTP 401, TLS có thể đã thành công và Registry API yêu cầu auth. Điều đó khác `x509` thất bại; không nhầm HTTP authentication với TLS trust.

### 8.3. Cấp CA cho registry trên Docker Engine Linux

Với registry HTTPS sử dụng private CA, Docker Engine Linux hỗ trợ cấu hình CA theo registry hostname/port, ví dụ:

```text
/etc/docker/certs.d/registry.example.com:5000/ca.crt
```

Đường dẫn này **minh họa cấu trúc**, không có file thực trong lab. Tên thư mục phải khớp endpoint registry mà daemon sử dụng; với cổng mặc định HTTPS, quy tắc tên thư mục có thể khác với endpoint dùng port riêng.

Quy trình đúng:

1. Lấy **CA certificate** và chain hợp lệ từ PKI/registry owner qua kênh xác thực; không tải ngẫu nhiên certificate từ endpoint đang bị nghi giả mạo rồi tự đánh dấu tin cậy.
2. Xác định Docker Engine đang pull ở đâu: Linux rootful, rootless, Desktop VM hay builder khác.
3. Cài CA vào trust store/config path tương ứng **theo hướng dẫn phiên bản Engine**.
4. Kiểm tra hostname/SAN, thời hạn, permissions và chain.
5. Chỉ áp dụng restart/reload nếu cơ chế của nền tảng yêu cầu và đã có change plan.
6. Pull lại image đã xác minh tên và quyền, không hạ xác thực TLS.

Docker Desktop và rootless Docker có thể có cơ chế trust, file location và restart riêng; **không sao chép mù quáng** đường dẫn rootful Linux vào host macOS/Windows hoặc tài khoản user khác.

### 8.4. Phân biệt TLS dùng kết nối tới Docker API và TLS dùng registry

Hai kết nối riêng:

```text
CLI ── (Docker API TLS/SSH, nếu có) ──► Docker daemon
Docker daemon / builder ── (registry HTTPS/TLS) ──► Registry
```

Nếu `docker version` báo lỗi TLS khi kết nối Docker API, cần kiểm tra `DOCKER_HOST`, context, chứng chỉ CLI–daemon. Nếu `docker version` hoạt động nhưng `docker pull` báo `x509` khi truy cập `registry.example.com`, hãy kiểm tra **chuỗi TLS tới registry**.

Các tùy chọn `tlscacert` trong cấu hình endpoint Docker daemon/client không tự là lời giải cho private CA của mọi registry. Phải biết **kết nối nào đang bị xác minh thất bại**.

### 8.5. Proxy chặn/giải mã TLS có thể làm đổi issuer

Ở một số mạng, HTTPS traffic đi qua proxy TLS inspection của tổ chức. Client có thể nhận chứng chỉ được cấp bởi CA nội bộ thay vì CA công cộng của registry. Nếu chính sách cho phép cơ chế này, Docker Engine/builder phải có trust chain hợp lệ cho CA đó.

Không nên chấp nhận một issuer lạ chỉ vì proxy “có vẻ là của công ty”. Hãy xác nhận với security/network team, kiểm tra thumbprint hoặc CA qua nguồn chính thức, và áp dụng quyền quản lý certificate có audit.

## 9. Nhánh E — Rate limit, lỗi registry và dung lượng local

Không phải mọi lỗi pull đều thuộc bốn nhánh chính. Khi tên đúng, auth đúng, DNS và TLS đã hoạt động, vẫn cần phân tích request/layer download hoặc trạng thái image store.

### 9.1. HTTP 429 là bài toán quota/chính sách

Một registry có thể giới hạn số lượt pull theo tài khoản, IP, token, loại gói dịch vụ hoặc quy định riêng. CI có nhiều runner dùng chung public IP có thể chạm quota dù mỗi pipeline chỉ pull ít lần.

Biện pháp hợp lý:

- Đọc thông báo quota/`Retry-After` khi registry cung cấp; xác định giới hạn áp dụng cho **danh tính hoặc IP nào**.
- Dùng đúng identity được cấp phép, không cố lách quota bằng cách tạo hàng loạt tài khoản.
- Giảm pulls không cần thiết, cache/mirror theo chính sách, quản lý concurrency.
- Dùng retry có **exponential backoff, jitter và tổng deadline** cho lỗi tạm thời được phân loại phù hợp.
- Xem xét đăng ký gói dịch vụ/quota được tổ chức phê duyệt khi workload có nhu cầu lớn.

Đừng lặp:

```text
while pull fails:
    immediately retry forever
```

Mô hình trên có thể tạo retry storm, làm registry/mirror thêm quá tải và che giấu nguyên nhân quota.

### 9.2. HTTP 5xx, 502/503 và registry outage

`500`, `502`, `503` thường cần kiểm tra dịch vụ registry, reverse proxy, object storage hoặc cache upstream. Hãy ghi nhận:

- Registry hostname, request path đã **ẩn token**, thời điểm và correlation/request ID.
- Có ảnh hưởng nhiều repository/namespace không?
- Manifest request có thành công nhưng blob download thất bại không?
- Mirror/registry status và thay đổi hạ tầng gần đây.

Khi sự cố nằm ở provider, quản trị image retention và **sẵn có của digest đã phát hành** giúp giảm khả năng phải dùng tag chưa được xác minh làm fallback.

### 9.3. Local image store thiếu disk/inodes

`docker pull` tải manifests/layers rồi ghi dữ liệu vào image store. `no space left on device` có thể xuất hiện do disk, quota, inode hoặc giới hạn filesystem/container runtime; không phải lỗi registry.

Các lệnh quan sát:

```bash
docker system df
docker info --format 'DockerRootDir={{.DockerRootDir}} Driver={{.Driver}}'

# Chỉ trên Linux host có quyền đọc filesystem tương ứng:
df -h
df -i
```

`docker system df` giúp nhìn sơ bộ dung lượng Docker objects, không đo toàn bộ disk usage của host. **Không tự chạy `docker system prune -a --volumes`** trên máy dùng chung: có thể xóa image cache, container và volumes quan trọng. Cần chính sách retention, inventory và backup trước cleanup.

### 9.4. Khác nhau giữa lỗi tải layer và lỗi xác minh digest

Trong cơ chế OCI/content-addressing, các blobs được định danh bằng digest. Khi nội dung tải về khác với digest mong đợi, runtime có thể từ chối artifact. Nguyên nhân có thể là transfer bị lỗi, proxy/cache sửa nội dung hoặc registry/storage bị sự cố.

**Không sửa bằng cách tắt kiểm tra digest.** Hãy kiểm tra registry storage, CDN/proxy, mirror và error logs; khi cần thử lại, dùng đường phân phối tin cậy và tham chiếu release digest đã xác minh.

## 10. Vì sao `docker pull` thành công nhưng Compose hoặc BuildKit vẫn thất bại?

Điểm gốc là **khác môi trường thực thi, credentials, image reference hoặc builder**.

### 10.1. Docker Compose nội suy image khác với điều bạn tưởng

Ví dụ Compose:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
  worker:
    image: registry.example.com/team/worker:1.4.2
```

Một môi trường khác có thể dùng Compose override, `.env` hoặc biến CI để thay version, registry hoặc image name. Phải xem **kết quả cuối**:

```bash
# Tại đúng thư mục project, cùng -f / -p như lệnh thực:
docker compose config

# Phiên bản Compose hỗ trợ tùy chọn này:
docker compose config --images
```

`docker compose config` có thể hiển thị giá trị đã nội suy và cả thông tin nhạy cảm được cấu hình trong environment, nên **không chia sẻ nguyên output khi có secret**.

Sau khi xác minh image:

```bash
# Chỉ pull service API của project hiện tại:
docker compose pull api
```

Nếu `docker pull registry.example.com/team/api:1.4.2` thành công nhưng `docker compose pull api` fail, cần đối chiếu Compose config thực, Docker context, khác biệt credential/environment và kết quả từng request. Không nên kết luận Compose “không hỗ trợ private registry”.

### 10.2. `docker compose up` có thể phải pull image ngoài ý muốn

`docker compose up` có thể pull image chưa có hoặc theo pull policy được cấu hình; nó cũng có thể build image khi service khai báo `build`. Vì vậy thông báo pull failure khi chạy `up` cần được truy về **service nào, image nào, thao tác pull hay build**.

```yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: team-web:local
```

Ngay cả khi `team-web:local` là local output, Dockerfile có thể chứa `FROM python:3.13-alpine` và BuildKit vẫn phải resolve/pull **base image**. Lỗi khi resolve `FROM` không đồng nghĩa registry lưu image cuối của `web` bị hỏng.

### 10.3. BuildKit có thể chạy trên builder riêng

Với Buildx:

```bash
docker buildx ls
docker buildx inspect
```

Đây là các bước quan sát builder hiện được chọn. Nếu builder chạy trong container/remote host, mạng DNS, proxy, CA và khả năng truy cập registry có thể khác với Docker daemon mặc định.

Ví dụ BuildKit log:

```text
failed to solve: failed to resolve source metadata for
docker.io/library/python:3.13-alpine
```

Nguyên nhân vẫn phải phân loại theo nhánh A–E: sai tag/platform, auth, DNS, TLS, rate limit hoặc registry outage. `failed to solve` là thông báo của **build pipeline**, chưa chỉ ra nguyên nhân gốc nếu thiếu dòng error bên dưới.

**Không tạo hoặc bootstrap builder mới trên production** chỉ để quan sát; một số lệnh có `--bootstrap` có thể khởi động builder resources. Đọc trạng thái hiện có trước, dùng môi trường thử nghiệm khi cần thay builder.

### 10.4. `Dockerfile FROM` và chính sách base image

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py /app/app.py
CMD ["python", "/app/app.py"]
```

Dockerfile này là **ví dụ cấu trúc**, cần file `app.py` để build. Nếu BuildKit pull base image fail, kiểm tra Docker Hub access, nền tảng, builder credentials và mirror. Không gắn lỗi vào source code Python khi chưa resolve xong base image.

Đối với release quan trọng, pin base image theo digest đã được phê duyệt:

```dockerfile
# Template: thay digest bằng giá trị thực đã kiểm chứng.
FROM python:3.13-alpine@sha256:<DIGEST_THUC>
```

Pin digest giảm rủi ro tag bị đổi nhưng **không tạo ra quyền pull**, không tự cấp CA và không sửa lỗi mạng.

### 10.5. Runner CI và người vận hành dùng hai credentials khác nhau

Một lệnh `docker login` thành công trên máy cá nhân không đảm bảo:

- CI runner có credentials trong đúng user/`DOCKER_CONFIG`.
- CI token còn hiệu lực khi job chạy.
- Deployment runner và build runner cùng có quyền repository.
- Buildx remote builder truy cập được registry/private CA.
- Service account trong registry đã được thêm quyền cho package mới.

Một pipeline nên xác nhận tách bạch: **identity của job nào**, **registry endpoint nào**, **repository nào**, **token scope nào**, và **builder/Engine ở đâu**.

### 10.6. Không dùng “bỏ qua lỗi pull” như phương án chữa production

Một số tùy chọn Compose/automation cho phép bỏ qua lỗi pull hoặc tiếp tục khi một image chưa tải được. Điều này hữu ích trong kịch bản rất cụ thể, nhưng **không giải quyết nguyên nhân gốc** và có thể khiến deployment dùng image cache cũ hoặc thiếu service.

Release pipeline cần fail rõ ràng khi image digest không lấy được hoặc provenance/permissions không đạt, trừ khi có quy trình fallback đã được thiết kế và phê duyệt.

## 11. Lab an toàn: tạo lỗi có chủ đích rồi khoanh vùng

Lab dành cho Docker Engine riêng hoặc môi trường phát triển. **Không thay `daemon.json`, không restart daemon, không sửa registry policy, không xóa image/volume và không nhập secret**.

Một vài ví dụ có thể thất bại vì lý do khác nếu máy không có Internet, proxy hoặc DNS đặc biệt. Chính việc đọc **lỗi thực tế** và so với giả thuyết là mục tiêu của bài, không phải bắt buộc tái hiện từng câu lỗi chính xác.

### 11.1. Preflight

```bash
docker context show
docker version
docker info --format 'OS={{.OSType}} Arch={{.Architecture}}'
```

Nếu Docker Engine không kết nối được, dừng lab ở đây; không tiếp tục phân tích registry khi đường CLI–daemon chưa hoạt động.

### 11.2. Bài A — Reference không hợp lệ

```bash
# Cố ý SAI: scheme https:// không phải cú pháp image reference.
docker pull 'https://registry.example.com/team/api:1.0'
```

Kỳ vọng: bị từ chối khi parse reference (hoặc một thông báo tương đương tùy CLI/version). Đây là nhóm lỗi **sửa chuỗi image**, không phải sửa DNS hoặc cấp quyền registry.

### 11.3. Bài B — Tag không có trong repository công khai

```bash
# Tag minh họa được chọn để khó trùng với release thực.
docker pull docker.io/library/alpine:tag-lab-does-not-exist-999999
```

Khi registry có thể truy cập và không bị rate limit/policy chặn, kỳ vọng lỗi dạng `manifest unknown` hoặc không tìm thấy tag. Nếu bạn nhận `no such host`, `x509`, `429` hoặc `unauthorized`, phải xử lý lớp đó **trước khi kết luận tag thiếu**.

Không thay lệnh bằng một private repository ngẫu nhiên của tổ chức để “thử xem có tồn tại không”.

### 11.4. Bài C — Tên registry cố ý không hợp lệ

```bash
# .invalid là top-level domain dành cho ví dụ không hợp lệ.
docker pull registry.example.invalid/lab/demo:1.0
```

Thông thường, bước phân giải tên không thành công, dẫn tới `no such host` hoặc lỗi tương đương. Ở môi trường dùng DNS/proxy đặc thù, triệu chứng có thể khác. Dù vậy, lab cho thấy **hostname registry sai** là vấn đề trước khi auth và manifest được xử lý.

Không thay cấu hình DNS toàn host chỉ vì tên `.invalid` không phân giải được: đây là **tình huống cố ý**.

### 11.5. Bài D — Một pull được kỳ vọng thành công

```bash
docker pull docker.io/library/alpine:3.20
docker image inspect docker.io/library/alpine:3.20 \
  --format 'ImageID={{.Id}} RepoDigests={{json .RepoDigests}}'
```

Nếu thành công, bạn có bằng chứng Engine này truy cập được Docker Hub và lưu được image. Nếu fail, phân loại thông báo bằng bảng ở phần 3 — không tự cho rằng môi trường sai vì lab hướng dẫn “kỳ vọng thành công”.

`docker image inspect` đọc **metadata local**; nó không thay thế việc xác minh signature/provenance của image.

### 11.6. Bài E — Platform khác với platform Engine

Với image multi-platform có manifest tương ứng:

```bash
# Chỉ định platform khi thử nghiệm; không đòi chạy image.
docker pull --platform linux/amd64 docker.io/library/alpine:3.20
```

Lệnh minh họa rằng pull có thể lựa chọn manifest của một kiến trúc. Một image chỉ có `linux/amd64` trên Engine `linux/arm64` có thể pull được bằng `--platform linux/amd64` nhưng **không tự đảm bảo execute được** nếu runtime thiếu hỗ trợ. Khi cần kiểm chứng platform list, dùng `docker buildx imagetools inspect` nếu có và được phép.

### 11.7. Tự đối chiếu kết quả thay vì thử random fixes

| Thí nghiệm | Nhóm nguyên nhân muốn quan sát | Không nên sửa theo hướng |
|---|---|---|
| Reference có `https://` | Cú pháp image name | Login, CA, firewall |
| Tag minh họa không có | Manifest/tag lookup | Xóa Docker cache hoặc đổi credentials vô cớ |
| Hostname `.invalid` | DNS/endpoint | Tắt xác minh TLS |
| Alpine hợp lệ | Khả năng truy cập và lưu image từ Docker Hub | Suy luận mọi private registry cũng hoạt động |
| `--platform linux/amd64` | Platform selection | Khẳng định sẽ chạy native trên mọi CPU |

Lab không yêu cầu cleanup bằng prune. Những image được tải thành công có thể được giữ làm cache; nếu cần dọn, chỉ dùng quy trình cleanup local theo quyền và chính sách, không xóa dữ liệu người khác.

## 12. Bốn tình huống điều tra thực tế

### 12.1. Case A — Dev pull thành công, CI báo `pull access denied`

**Hiện tượng:** lập trình viên chạy:

```bash
docker pull registry.example.com/team/orders-api:1.4.2
```

thành công trên laptop. Nhưng pipeline triển khai chạy cùng reference và nhận `pull access denied`.

**Các giả thuyết đáng ưu tiên:**

1. Laptop đang dùng user cá nhân, CI dùng robot/service account khác.
2. CI job không có quyền đọc package hoặc token thiếu `pull`.
3. CI đã login vào registry host khác/port khác so với image reference.
4. Runner dùng `DOCKER_CONFIG` khác hoặc credential helper không hoạt động.
5. Tag/repository chỉ được cấp quyền cho tổ chức hoặc môi trường nhất định.
6. CI variable trống làm registry/repository thực khác với lệnh của lập trình viên.

**Trình tự chẩn đoán:**

```text
Đối chiếu reference sau nội suy trong CI
        ↓
Xác định identity đang pull (không in token)
        ↓
Kiểm tra registry host + repository + pull scope
        ↓
Kiểm tra credential store trong đúng job context
        ↓
Thử lại bằng identity CI đã được cấp phép
```

**Cách xử lý:** cấp quyền tối thiểu cho service account CI đúng repository và sửa bước login/secret injection. Không copy credential cá nhân vào pipeline, không dùng admin token chung và không chuyển sang public image cùng tên.

### 12.2. Case B — Laptop tới registry được, remote Docker Engine báo timeout

**Hiện tượng:** trình duyệt trên laptop truy cập `https://registry.example.com` thành công; `docker pull` qua remote context thất bại với `i/o timeout`.

**Giải thích:** trình duyệt và daemon không nhất thiết đi cùng một đường mạng. Daemon từ xa có thể không có VPN/private DNS, proxy corporate policy hoặc firewall egress đến registry/CDN.

**Kiểm tra:**

```bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
```

Sau đó **nhờ người quản trị host daemon** kiểm tra DNS, TCP/TLS, proxy và firewall ở server đó; không dùng kết quả `curl` từ laptop để kết luận remote host không lỗi.

**Cách xử lý:** cấp network route/egress và DNS/CA hợp lệ cho Engine host; chỉ sửa daemon proxy hoặc network rules theo change process. Nếu dùng remote Buildx builder, phải kiểm tra đúng builder, không chỉ Engine.

### 12.3. Case C — Registry private tự ký certificate, Docker báo x509

**Hiện tượng:**

```text
x509: certificate signed by unknown authority
```

**Câu hỏi cần trả lời:**

- Registry endpoint chính xác có phải host/port mà certificate đại diện không?
- Certificate thực tế do CA nào phát hành? Có đúng PKI của tổ chức không?
- Chain có thiếu intermediate certificate hay cert đã hết hạn không?
- Engine đang pull ở Linux rootful, rootless, Docker Desktop hay builder riêng?
- Có corporate TLS inspection không? Nếu có, CA đó có được security team xác nhận?

**Cách xử lý:** sửa certificate chain hoặc cấp CA được tin cậy vào đúng daemon/builder trust store, rồi kiểm tra lại kết nối và image reference. **Không dùng `insecure-registries` hay tắt TLS verification** chỉ để bỏ qua cảnh báo.

### 12.4. Case D — Pipeline build multi-platform bị lỗi manifest

**Hiện tượng:** image `orders-api:1.4.2` chạy trên máy `amd64` nhưng node `arm64` báo `no matching manifest`.

**Điều tra:**

```bash
docker info --format 'OS={{.OSType}} Arch={{.Architecture}}'
docker buildx imagetools inspect \
  registry.example.com/team/orders-api:1.4.2
```

Nếu registry chỉ chứa một platform manifest, giải pháp là **build/publish image cho platform còn thiếu** hoặc thay đổi deployment target theo thiết kế. Đừng tưởng rằng đặt `platform: linux/amd64` trong Compose sẽ tạo ra binary ARM. Nếu dùng emulation, đánh giá hỗ trợ và hiệu năng riêng.

## 13. Runbook xử lý `docker pull` lỗi trong production

Một sự cố production cần phân vai và lưu bằng chứng. Không nên sửa nhiều thứ cùng lúc vì sau đó không còn biết thay đổi nào thực sự có tác dụng.

| Bước | Hành động | Bằng chứng/đầu ra |
|---|---|---|
| **1. Xác định tác động** | Deployment nào bị chặn, service nào đang chạy ổn? | Môi trường, project, mức độ gián đoạn |
| **2. Chốt reference** | Ghi registry/repo/tag hoặc digest đã duyệt | Reference đầy đủ, không có secret |
| **3. Ghi lỗi gốc** | Lấy dòng lỗi cuối và bước fail | Error class, timestamp, request ID |
| **4. Định vị execution** | Xác định CLI, Engine, Buildx builder và platform | `docker context show`, `docker info`, `buildx ls` |
| **5. Khoanh vùng** | Phân loại name/auth/network/TLS/other | Giả thuyết có thể kiểm chứng |
| **6. So sánh đối chứng** | Image công khai và image mục tiêu, endpoint có quyền | Bước cuối thành công, khác biệt |
| **7. Kiểm chứng an toàn** | Đọc registry metadata, IAM scope, DNS, TLS chain, proxy | Không thay cấu hình khi chưa cần |
| **8. Sửa nguyên nhân** | Sửa reference/quyền/route/CA theo owner | Thay đổi có review, hạn chế blast radius |
| **9. Thử lại giới hạn** | Pull đúng digest/reference đã phê duyệt | Thành công có bằng chứng, không lộ token |
| **10. Hậu kiểm** | Verify digest/platform, khởi động service, smoke tests | Trạng thái ứng dụng và log/metrics |
| **11. Phòng ngừa** | Cập nhật pipeline, access, alert hoặc runbook | Action items có owner |

### 13.1. Một sơ đồ quyết định thay vì thử hết các mẹo

```mermaid
flowchart TD
    A["Pull image thất bại"] --> B{"CLI kết nối Engine được?"}
    B -->|"Không"| C["Sửa Docker context / daemon connection"]
    B -->|"Có"| D{"Reference hợp cú pháp?"}
    D -->|"Không"| E["Sửa tên registry/repository/tag/digest"]
    D -->|"Có"| F{"Lỗi DNS/TCP/proxy/timeout?"}
    F -->|"Có"| G["Kiểm tra mạng tại Engine hoặc builder"]
    F -->|"Không"| H{"Lỗi TLS/x509?"}
    H -->|"Có"| I["Kiểm tra CA, SAN, expiry, clock; không tắt TLS"]
    H -->|"Không"| J{"Auth denied / 401 / 403?"}
    J -->|"Có"| K["Login identity, token scope, repo policy"]
    J -->|"Không"| L{"Manifest/platform không có?"}
    L -->|"Có"| M["Đối chiếu repo/tag/digest/platform đã publish"]
    L -->|"Không"| N{"429 / 5xx / disk / layer transfer?"}
    N -->|"Có"| O["Quota/registry health/disk/backoff"]
    N -->|"Không"| P["Thu logs, request ID, escalation có bằng chứng"]
```

Lưu ý thứ tự nhánh không phải lời khẳng định mọi request đi đúng thứ tự đó. Một lỗi auth có thể che giấu việc tag có tồn tại hay không; một lỗi TLS có thể chặn trước khi biết HTTP status. **Chỉ kết luận sau khi lớp điều tra trước đã đủ bằng chứng.**

### 13.2. Những dữ liệu nên gửi cho nhóm registry/network

Một ticket tốt cần:

- Docker Engine OS/architecture và phiên bản (không bắt buộc gửi nguyên `docker info`).
- Docker context/builder kind và host bị ảnh hưởng (dùng ID nội bộ phù hợp).
- Registry FQDN/port, repository path, tag/digest **không chứa credentials**.
- Timestamp có timezone, lỗi chính xác đã che thông tin nhạy cảm.
- Xảy ra ở resolve manifest, auth challenge, blob download hay unpack?
- DNS result và loại kết nối (VPN/proxy/mirror), không gửi các network secrets.
- Nếu có x509: issuer, SAN, thời hạn và chain fingerprint theo chính sách; không gửi private key.
- Nếu có 401/403: danh tính service account/role và scope mong đợi, **không gửi token**.
- Request ID/correlation ID của registry nếu có.
- Những thay đổi đã thử, rollback đã thực hiện và tác động hiện tại.

Với những thông tin này, đội tiếp nhận có thể phân loại vấn đề nhanh hơn nhiều so với câu “Docker pull không được, giúp em”.

### 13.3. Tiêu chí dừng điều tra và rollback

Ngừng thử các thay đổi mới nếu:

- Đang phải giảm xác thực TLS hoặc cấp quyền admin để kéo image.
- Thay daemon config có thể gián đoạn workload khác và chưa có approval.
- Cần truy cập hệ thống mạng/registry ngoài phạm vi được cấp.
- Registry trả 429 hoặc service outage; retry dày hơn chỉ làm trầm trọng sự cố.
- Có bằng chứng registry/digest bị compromise hoặc artifact không thuộc release được phê duyệt.
- Disk hoặc Docker data-root có dấu hiệu corruption; không thể cleanup an toàn.

Trong các trường hợp này, giữ workload hiện đang chạy nếu phù hợp, dừng rollout ảnh hưởng và chuyển tới owner có quyền xử lý. **Không dùng một image tag khác làm fallback nếu chưa có bằng chứng phát hành và tương thích.**

## 14. Hướng phòng ngừa trong Docker image delivery

### 14.1. Làm rõ naming convention trong CI/CD

Sử dụng quy tắc nhất quán cho:

- Registry FQDN và namespace chính thức.
- Repository names dạng chữ thường.
- Tag gắn release version hoặc commit, không đặt ngẫu nhiên.
- Digest được lấy từ registry sau push và ghi vào release metadata.
- Platform manifests cần build/test.

Một pipeline nên in **reference không chứa secret** và digest đã publish, không chỉ in tên tag rồi bỏ qua bước xác minh.

### 14.2. Dùng identity riêng và scope tối thiểu

CI build/push và môi trường deploy/pull nên sử dụng identities phù hợp:

| Vai trò | Quyền gợi ý | Không nên cấp mặc định |
|---|---|---|
| Build/publish pipeline | Push/pull đúng repository phát hành | Admin tất cả registries |
| Deployment runner | Pull đúng repository/digest | Push/delete/retag |
| Scanner/SBOM processor | Read image và metadata cần thiết | Quyền đổi release tag |
| Developer local | Quyền theo team/project | Production robot token dài hạn |
| Registry operator | Quản trị theo thay đổi được phê duyệt | Credential dùng chung cho mọi ứng dụng |

Kiểm soát thời hạn token, rotation, revocation và audit. Nếu dùng OIDC short-lived credentials, cần đảm bảo workflow identity/issuer được kiểm chứng và scope không vượt quyền cần thiết.

### 14.3. Duy trì registry trust và network allowlist

Với private registry:

- Chứng chỉ có SAN đúng hostname và chain hợp lệ.
- CA được phân phối qua kênh đáng tin, có kế hoạch rotation và cảnh báo hết hạn.
- Đường egress từ Docker Engine **và BuildKit builders** tới registry, token service, mirror/CDN được định nghĩa.
- Proxy/`NO_PROXY` của daemon và builder được kiểm thử.
- Registry uptime, storage capacity và rate limits được giám sát.

Không cần thay network của container nghiệp vụ để sửa đường pull của daemon; xác định đúng lớp ngay từ đầu.

### 14.4. Pin và kiểm chứng image nhưng vẫn cập nhật bảo mật

`image@sha256:digest` làm giảm rủi ro tag bị đổi mục tiêu, nhưng không tự kiểm chứng publisher/nguồn mã. Kết hợp chữ ký số, provenance/SBOM và chính sách phát hành khi yêu cầu, rồi chủ động cập nhật digest khi có bản vá.

Registry retention và backup/mirroring phải giữ được **manifest, layers và metadata verification** đủ lâu cho rollout/rollback. Một digest cố định không giúp pull nếu repository đã xóa artifact.

### 14.5. Quản lý cache và retry có kỷ luật

Cache có thể giảm số lần pull, nhưng:

- Không dùng một cache image chưa kiểm chứng làm thay thế release digest.
- Tránh xóa cache hàng loạt lúc production đang triển khai.
- Không retry vô hạn khi gặp auth failure, sai tag hoặc lỗi x509; chúng thường cần sửa cấu hình/quyền.
- Với timeout/HTTP 5xx/429 tạm thời, dùng retry có giới hạn, backoff và log correlation.

**Lỗi không tạm thời** phải fail nhanh và có chẩn đoán; **lỗi tạm thời** có thể thử lại có kiểm soát.

## 15. Checklist điều tra theo đúng loại lỗi

### 15.1. Trước khi chẩn đoán

1. Đã ghi **exact image reference**, không tự thay registry/tag chưa được phép?
2. Đã kiểm tra reference đúng cú pháp và không có scheme `https://`/khoảng trắng?
3. Đã phân biệt registry hostname/port với repository name/tag?
4. Đã kiểm tra Docker context và Engine đang thực sự xử lý pull?
5. Nếu dùng Buildx, đã xác định builder/driver và nơi builder chạy?
6. Đã đọc phần Server của `docker version`, tránh nhầm lỗi Docker API với registry?
7. Đã xác định OS/architecture/platform và loại manifest/index?
8. Đã ghi thời điểm, request ID và error nguyên văn sau khi che secret?
9. Đã biết pipeline/Compose có nội suy/override image reference không?
10. Đã tránh mọi lệnh xóa hàng loạt hoặc restart daemon khi chưa có lý do?

### 15.2. Khi thấy lỗi tên hoặc manifest

1. Có đúng namespace/repository được publish trong CI không?
2. Tag đã thực sự được push và còn trong registry chưa?
3. `latest` có thực sự tồn tại hay đã bị đoán mặc định?
4. Digest lấy từ registry đúng repo/index/manifest chưa, hay nhầm với local image ID?
5. Registry có platform mà node yêu cầu không?
6. Có lỗi authorization đang che giấu kết quả manifest lookup không?
7. Đã kiểm tra release metadata thay vì chuyển sang tag tùy tiện?

### 15.3. Khi thấy lỗi `unauthorized`/`denied`

1. Identity được dùng bởi **đúng job/process** là gì?
2. Login vào đúng registry hostname và port chưa?
3. Token còn hạn, chưa bị thu hồi và có scope `pull` đúng repository không?
4. Registry owner đã cấp membership/package permission chưa?
5. Credential helper/`DOCKER_CONFIG` trong CI có khác laptop không?
6. Có policy account, IP, namespace hoặc environment chặn pull không?
7. Đã bảo vệ secret, không đưa token vào log/dòng lệnh chưa?
8. Việc tăng quyền có được review và giới hạn tối thiểu không?

### 15.4. Khi thấy lỗi mạng hoặc proxy

1. DNS được kiểm tra **ở Engine/builder host** hay chỉ laptop?
2. Registry có cần VPN/private DNS không?
3. Egress firewall có cho phép registry, auth service và blob CDN không?
4. Proxy của daemon/builder có được cấu hình chính xác, `NO_PROXY` phù hợp không?
5. Có HTTP 407 hoặc proxy timeout không?
6. Vấn đề xảy ra ở resolve, token, manifest hay blob download?
7. Có mirror nào trong đường đi và mirror đang hoạt động không?
8. Thay network rule/daemon config có change window và rollback chưa?

### 15.5. Khi thấy lỗi chứng chỉ

1. Chứng chỉ có SAN đúng registry FQDN và port route hợp lệ không?
2. Thời hạn NotBefore/NotAfter và đồng hồ hệ thống đúng không?
3. Chain có thiếu intermediate hoặc corporate CA chưa được trust?
4. Có TLS inspection/proxy thay issuer không, và CA đã được xác thực qua kênh an toàn chưa?
5. CA được cài ở **đúng daemon/builder trust store** chưa?
6. Có nhầm TLS của Docker API với TLS của registry không?
7. Đã từ chối giải pháp tắt verification hoặc cấu hình insecure registry bừa bãi chưa?

### 15.6. Sau khi khắc phục

1. Pull đúng **image reference/digest đã được phê duyệt** thành công?
2. Digest/platform thực sự khớp release metadata?
3. Không có credential/tokens bị lộ trong logs hay tickets?
4. Nếu thay cấu hình daemon, container/workload khác còn hoạt động?
5. Docker Compose/BuildKit đã dùng đúng builder/context và image?
6. Smoke test sau triển khai đã thành công, không chỉ có lệnh pull trả mã 0?
7. Registry owner/network/security team đã ghi nhận thay đổi?
8. Có nguyên nhân gốc, bằng chứng và preventive action trong runbook?

## 16. Câu hỏi tự kiểm tra

1. Những nhóm nguyên nhân chính nào có thể làm `docker pull` thất bại?
2. Vì sao thông báo `pull access denied` không khẳng định chắc chắn mật khẩu sai?
3. Nếu một lệnh báo `invalid reference format`, nên xem gì trước khi sửa mạng?
4. Tại sao `https://registry.example.com/team/api:1.0` không phải Docker image reference chuẩn?
5. `registry.example.com:5000/team/api:1.0` có hai dấu `:` với ý nghĩa gì?
6. Vì sao `alpine:3.20` và `registry.example.com/team/alpine:3.20` có thể là hai image khác nhau?
7. Nếu chỉ dùng `app` thay vì `app:1.0`, Docker thường tra cứu tag nào? Có bảo đảm tồn tại không?
8. `manifest unknown` và `unauthorized` khác nhau về giả thuyết ban đầu như thế nào?
9. Vì sao registry private có thể trả 404 dù repository thật sự tồn tại?
10. HTTP 401 từ `curl -I .../v2/` có luôn nghĩa registry đang hỏng không?
11. Authentication và authorization khác nhau ra sao với quyền `repository:team/api:pull`?
12. Vì sao đăng nhập thành công dưới user cá nhân không đảm bảo CI runner pull được?
13. Vì sao nên sử dụng `docker login --password-stdin` trong automation?
14. Token `push` có tự đồng nghĩa đủ quyền `pull` mọi repository không?
15. Tại sao Docker context rất quan trọng khi laptop kết nối tới remote Docker Engine?
16. Vì sao `curl` chạy tốt trên laptop không chứng minh BuildKit builder kéo được image?
17. Cấu hình `dns` của một service Compose có thường giải quyết lỗi DNS khi daemon pull image trước khi service tồn tại không?
18. Nếu `docker pull` báo `no matching manifest for linux/arm64`, cần kiểm tra gì?
19. `--platform linux/amd64` có tạo ra image ARM mới hoặc đảm bảo chạy native trên ARM không?
20. Digest giúp cố định điều gì? Nó có chứng minh image được build bởi CI hợp lệ không?
21. Vì sao `docker image inspect .Id` không thể luôn dùng thay registry manifest digest?
22. HTTP 429 khác HTTP 503 ở cách chẩn đoán và kế hoạch retry thế nào?
23. Vì sao retry liên tục không giới hạn có thể làm sự cố registry nặng hơn?
24. Nếu manifest request thành công nhưng blob download bị `unexpected EOF`, nên điều tra những lớp nào?
25. Docker daemon proxy và proxy environment của terminal có luôn giống nhau không?
26. Nếu `docker pull` lỗi `x509: certificate signed by unknown authority`, giải pháp an toàn là gì?
27. Vì sao không nên tự động thêm registry vào `insecure-registries` khi gặp x509?
28. Với chứng chỉ có hostname mismatch, việc cài thêm root CA có đủ sửa lỗi không?
29. Docker Desktop, Linux rootful, rootless và remote builder có thể khác nhau về nơi đặt CA/proxy không?
30. Tại sao một Docker Engine báo `no space left on device` không nên được “sửa” bằng `docker system prune -a --volumes` ngay?
31. Vì sao `docker compose config` nên được xem trước khi kết luận Compose pull sai image?
32. Một Dockerfile có `FROM` private image có thể thất bại trong BuildKit dù image cuối được gắn tag local không?
33. Sau khi sửa quyền registry, điều kiện nào cho thấy sự cố thực sự đã khắc phục?
34. Trong một ticket hỗ trợ registry, những thông tin nào hữu ích và những thông tin nào tuyệt đối không gửi?
35. Nếu không thể verify publisher/provenance của image fallback, có nên đổi sang tag đó chỉ để rollout tiếp không?

### Gợi ý đối chiếu

- **Câu 1–5:** Các lớp chính là reference, auth, network, TLS; port registry thuộc endpoint, dấu `:` còn lại là tag separator. `invalid reference format` yêu cầu sửa cú pháp trước.
- **Câu 6–10:** Registry và repository tạo ra identities khác nhau; `latest` chỉ là tag; registry có thể che repository private. HTTP 401 auth challenge có thể là hoạt động bình thường.
- **Câu 11–14:** Authentication xác định danh tính, authorization giới hạn scope. CI có credential context riêng; dùng stdin và secret manager, không tự cấp admin quyền.
- **Câu 15–19:** Engine/builder mới là nơi quyết định network cần truy cập registry. DNS của container ứng dụng không thay daemon DNS. Multi-platform cần manifest phù hợp, không phải chỉ một cờ `--platform`.
- **Câu 20–23:** Digest định danh content, không chứng minh source. 429 thường liên quan quota/rate; 5xx thường gợi ý server; retry có backoff, jitter, deadline.
- **Câu 24–29:** Blob download có thể đi qua CDN/proxy; daemon proxy khác terminal. X509 đòi trust đúng CA/chain/hostname; không tắt TLS; CA location phụ thuộc Engine/builder.
- **Câu 30–35:** Không prune bừa vì có thể mất dữ liệu/cache dùng chung. Đọc Compose config và Dockerfile FROM; chứng minh kết quả sau sửa bằng đúng digest/platform, không gửi secret và không fallback image chưa được duyệt.

## 17. Tóm tắt: sửa đúng lớp, không giảm bảo mật

| Câu hỏi đầu tiên | Cách xác minh không phá hoại | Hướng giải quyết |
|---|---|---|
| Tên image có đúng? | Đọc reference sau nội suy, đối chiếu CI và registry | Sửa repository/tag/digest |
| Image có bản cho CPU/OS? | `docker info`, manifest/index metadata | Build/publish platform được hỗ trợ |
| Ai đang pull và có quyền không? | Đối chiếu client/CI identity và repository scope | Cấp `pull` tối thiểu, sửa credential flow |
| Engine/builder có tới registry không? | Docker context, DNS/TCP/HTTPS từ host phù hợp | Sửa route, firewall, proxy/mirror đúng phạm vi |
| TLS có xác thực được registry không? | Kiểm tra SAN, issuer, chain, expiry và CA trust | Cấp/renew CA/certificate tin cậy, không tắt TLS |
| Registry hoặc host có đủ tài nguyên? | 429/5xx, registry status, `docker system df` | Quota, backoff, storage/availability plan |
| Pipeline đã triển khai đúng image? | Compose config, digest/platform và smoke test | Pin/verify release artifact, rollout có kiểm soát |

**Kết luận:** Khi `docker pull` thất bại, hãy bắt đầu bằng **chuỗi image chính xác**, **Docker Engine hoặc builder thực sự xử lý pull**, rồi lần lượt kiểm tra **quyền registry**, **đường mạng/proxy** và **chứng chỉ TLS**. Phân biệt lỗi tag/manifest với lỗi auth; phân biệt HTTP 401 auth challenge với lỗi authentication cuối cùng; phân biệt mạng terminal với mạng Docker daemon và mạng BuildKit. Một quy trình chẩn đoán có bằng chứng, retry có giới hạn, quyền tối thiểu và certificate trust đúng sẽ khôi phục khả năng phân phối image mà không phải hy sinh bảo mật chuỗi cung ứng hoặc gây gián đoạn không cần thiết cho các container khác.

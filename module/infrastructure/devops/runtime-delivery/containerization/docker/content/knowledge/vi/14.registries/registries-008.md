# Phân quyền đọc, ghi và phạm vi thông tin xác thực

## Mục tiêu và bối cảnh

Trong chương **Registry** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, image không chỉ được build trên một máy: nó còn được gắn tag, push lên registry, kéo xuống máy triển khai và có thể trở thành artifact chính thức của một bản phát hành. Mỗi bước đó chạm tới **danh tính**, **quyền thao tác trên repository** và **phạm vi được phép sử dụng thông tin xác thực**.

Vì Docker Engine, Dockerfile, BuildKit/Buildx và Compose thường xuất hiện trong cùng pipeline, một token dùng sai phạm vi có thể ảnh hưởng cả bảo mật chuỗi cung ứng: token triển khai chỉ cần pull nhưng lại được phép ghi đè image; token CI chỉ cần push vào một repository nhưng có quyền xóa nhiều dự án; hoặc credential có phạm vi phù hợp nhưng bị đưa vào Dockerfile và vô tình nằm trong image layers. Ngược lại, cấu hình quá hạn chế có thể khiến `docker pull`/`push` thất bại hoặc builder không lấy được base image.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **authentication** (xác thực), **authorization** (phân quyền) và việc **lưu trữ/luân chuyển credential**.
2. Đọc đúng image reference gồm registry host, namespace, repository, tag và digest; xác định phạm vi tài nguyên mà một thao tác pull/push cần truy cập.
3. Giải thích mô hình quyền **read/pull**, **write/push**, **delete** và **admin/manage**; nhận biết rằng tên role và quyền cụ thể phụ thuộc sản phẩm registry.
4. Hiểu cơ chế Registry HTTP API Bearer challenge với các thuộc tính `realm`, `service`, `scope`, ví dụ `repository:team/api:pull,push`.
5. Dùng `docker login --password-stdin`, `docker logout`, `DOCKER_CONFIG` và credential helpers theo hướng hạn chế lộ secret.
6. Thiết kế credential riêng cho workstation, build CI, publish pipeline, deploy host và các workload cần kéo image, kể cả Buildx và Kubernetes.
7. Điều tra lỗi `401 Unauthorized`, `403 Forbidden`, `denied`, `insufficient_scope`, `404`, `429` mà không tùy tiện tăng quyền hoặc tắt TLS.
8. Đề xuất chính sách least privilege, rotation, audit và quy trình xử lý khi credential hoặc artifact bị lộ.

> **Nguyên tắc:** Một lần `docker login` thành công chỉ chứng minh registry chấp nhận phương thức xác thực tương ứng. Nó **không cấp quyền push, xóa hoặc quản trị mặc định**. Quyền thực tế phụ thuộc chính sách registry, repository, identity và token được cấp cho từng yêu cầu.

## 1. Registry lưu trữ và phục vụ những đối tượng nào?

Một **container registry** lưu và phân phối image manifests, image indexes (nhiều kiến trúc), layer blobs và các artifact OCI khác nếu registry hỗ trợ. Người dùng thường tham chiếu image theo cấu trúc:

```text
registry.example.com/team/payments-api:1.4.2
|------------------| |---------------| |---|
     registry host      repository       tag
```

Trong đó `team/payments-api` là **repository path**, có thể gồm nhiều thành phần namespace; tag `1.4.2` là một tên tham chiếu tới manifest và có thể bị thay đổi nếu chính sách cho phép. Một tham chiếu theo digest có dạng:

```text
registry.example.com/team/payments-api@sha256:<digest-hex>
```

`<digest-hex>` là placeholder, không phải digest hợp lệ để pull nguyên văn. Digest định danh nội dung của manifest/index được tham chiếu; việc deploy theo digest giúp tránh rủi ro tag bị đổi sau khi kiểm thử, nhưng không thay thế xác minh nguồn gốc, chữ ký hoặc việc registry giữ artifact.

Ví dụ hai image:

```text
registry.example.com/team/payments-api:1.4.2
registry.example.com/team/orders-api:1.4.2
```

Có thể cùng registry host nhưng thuộc **hai repository khác nhau**, vì thế một tài khoản được pull `team/payments-api` chưa chắc được pull `team/orders-api`.

### 1.1. Registry host, repository và tag khác nhau về quyền

| Thành phần | Ví dụ | Ý nghĩa đối với cấp quyền |
| --- | --- | --- |
| Registry host | `registry.example.com` | Nơi kết nối, TLS và cơ chế xác thực |
| Namespace/project | `team` | Đơn vị tổ chức, có thể gắn chính sách RBAC |
| Repository | `team/payments-api` | Tài nguyên thường được cấp quyền pull/push |
| Tag | `1.4.2`, `stable` | Tên tham chiếu, có thể được bảo vệ theo rule riêng |
| Digest | `sha256:...` | Nội dung chính xác của image/index |
| OCI artifact | SBOM, signature, attestation | Có thể cần quyền đọc/ghi riêng hoặc cùng repository tùy registry |

**Không có một mô hình quyền tag/namespace chung bắt buộc cho mọi registry.** Một số sản phẩm hỗ trợ role theo project, repository hoặc policy tag bất biến; sản phẩm khác có granular permissions khác. Cần đọc chính sách của registry đang vận hành.

### 1.2. Kéo image và push image không phải cùng một tác vụ

Khi thực hiện:

```bash
docker pull registry.example.com/team/payments-api:1.4.2
docker push registry.example.com/team/payments-api:1.4.2
```

`pull` cần đọc manifest/index và layers được tham chiếu. `push` thường cần upload các blobs chưa có và ghi manifest/tag vào repository; build đa nền tảng còn có thể push OCI image index, manifests theo kiến trúc và metadata liên quan. Vì thế policy cần phân biệt quyền đọc và ghi; một token chỉ pull không thể được dùng thay cho token publish.

## 2. Ba câu hỏi khác nhau: ai, được làm gì và ở đâu?

### 2.1. Authentication: bạn là ai?

**Authentication** xác minh danh tính hoặc vật mang credential: tài khoản, token, service account, workload identity hoặc một cơ chế được registry hỗ trợ. Docker CLI có thể lấy thông tin đăng nhập từ credential store để tham gia handshake xác thực với registry.

Ví dụ `docker login registry.example.com` có thể thành công dù tài khoản chỉ có quyền **đọc một repository**. Một registry cũng có thể cho phép anonymous pull những image public mà không cần đăng nhập; quyền ghi thường cần identity được cấp.

### 2.2. Authorization: danh tính này được làm gì?

**Authorization** quyết định hành động cụ thể có được phép trên tài nguyên cụ thể hay không. Registry có thể dùng RBAC, ACL, IAM policy, robot/service account hoặc chính sách theo project. Cần phân biệt các quyền sau:

| Quyền logic | Hoạt động ví dụ | Không được tự suy ra |
| --- | --- | --- |
| **Read / Pull** | Đọc manifest/index và blob, `docker pull` | Được ghi tag mới hoặc xóa image |
| **Write / Push** | Upload layers/manifests, tạo/cập nhật tag | Được xóa repository hoặc quản lý user |
| **Delete** | Xóa manifest/tag theo API hoặc công cụ được hỗ trợ | Được quản trị toàn registry |
| **Admin / Manage** | Quản lý repository, policy, users, retention hoặc quyền | Chỉ có quyền push là đủ để làm các việc này |

Tên role như `reader`, `writer`, `maintainer`, `owner` hoặc `admin` **không đồng nhất giữa Docker Hub, GHCR, ECR, ACR, Harbor, Artifactory và các registry khác**. Ví dụ có registry gắn delete vào role write, có registry tách delete thành quyền riêng; có registry chặn ghi đè tag dù token có quyền push. Không áp một bảng role cố định cho tất cả.

### 2.3. Credential scope: quyền áp dụng cho phạm vi nào, trong bao lâu?

Một **phạm vi thông tin xác thực** nên bao gồm:

1. **Registry/tenant:** credential được chấp nhận bởi dịch vụ nào?
2. **Resource:** project, namespace, repository hoặc repository pattern nào?
3. **Action:** pull, push, delete hay quản trị?
4. **Identity/boundary:** người, robot account hay workload/pipeline nào được dùng?
5. **Thời hạn và điều kiện:** token hết hạn khi nào, có ràng buộc IP/workload/environment hay không?
6. **Khả năng thu hồi:** ai có thể revoke và kiểm tra audit logs?

Đây là các **chiều của chính sách** cần thiết kế, không phải tất cả đều nằm trong một chuỗi `scope` theo giao thức OCI. Token server, IAM hoặc registry policy quyết định và thi hành những ràng buộc thực tế.

```mermaid
flowchart LR
    I["Identity<br/>CI release job"] --> P["Policy registry"]
    Q["Request<br/>repository:team/api<br/>action: push"] --> P
    P --> D{"Có đủ quyền<br/>trên resource?"}
    D -- "Có" --> ALLOW["Cấp token/cho phép thao tác<br/>trong giới hạn được chấp nhận"]
    D -- "Không" --> DENY["Từ chối hoặc chỉ cấp<br/>scope hẹp hơn"]
```

Ví dụ **một thiết kế an toàn**:

```text
Credential A (deployment):
  registry: registry.example.com
  repository: team/payments-api
  actions: pull
  lifetime: ngắn / được xoay vòng

Credential B (release CI):
  registry: registry.example.com
  repository: team/payments-api
  actions: pull,push
  lifetime: theo job hoặc TTL ngắn

Credential C (registry operator):
  scope: quản trị theo vai trò riêng
  usage: vận hành có kiểm soát và audit
```

Không dùng credential C cho ứng dụng runtime chỉ cần pull. Cũng không cấp token của release pipeline cho mọi container trong production vì việc triển khai không cần quyền ghi tag.

## 3. Giao thức: Registry trả lời yêu cầu xác thực như thế nào?

OCI Distribution / Docker Registry HTTP API thường dùng một **Bearer token authentication flow**. Quy trình tổng quát:

1. Docker client yêu cầu API của registry, ví dụ manifest của `team/payments-api`.
2. Registry trả `401 Unauthorized` kèm header `WWW-Authenticate` nêu token service và scope yêu cầu, khi yêu cầu chưa có credential phù hợp.
3. Client liên hệ **authentication/token service** ở `realm`, sử dụng credential danh tính nếu cần.
4. Token service kiểm tra policy, trả token ngắn hạn chứa **quyền được chấp nhận**.
5. Client gửi lại request tới registry bằng `Authorization: Bearer <token>`; registry kiểm tra tính hợp lệ/audience/expiration/scope.

```mermaid
sequenceDiagram
    participant C as Docker client
    participant R as Registry API
    participant A as Auth/token service
    C->>R: GET /v2/team/payments-api/manifests/1.4.2
    R-->>C: 401 + WWW-Authenticate Bearer realm/service/scope
    C->>A: Request token cho repository:team/payments-api:pull
    A-->>C: Token có quyền được cấp
    C->>R: GET manifest + Bearer token
    R-->>C: 200 manifest, hoặc từ chối nếu thiếu quyền
```

### 3.1. Đọc một Bearer challenge

Header minh họa:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.registry.example.com/token",service="registry.example.com",scope="repository:team/payments-api:pull"
```

Ý nghĩa:

| Thuộc tính | Diễn giải |
| --- | --- |
| `Bearer` | Registry yêu cầu token dùng trong header Authorization |
| `realm` | Endpoint của token service |
| `service` | Audience/tên dịch vụ registry mà token dành cho |
| `scope` | Resource và action mà request cần, ví dụ `repository:team/payments-api:pull` |

Với push, scope thường có thể yêu cầu dạng:

```text
repository:team/payments-api:pull,push
```

**Đây là scope được yêu cầu, không phải lời khẳng định token đã có từng quyền đó.** Token server có thể chỉ cấp phần giao nhau giữa quyền yêu cầu và quyền danh tính thật sự có; registry sẽ từ chối thao tác đòi quyền còn thiếu. Một request tới `/v2/` ban đầu có thể trả challenge **chưa kèm scope**, rồi các request thao tác repository mới cần scope cụ thể.

### 3.2. Đừng nhầm login thành công với được cấp toàn bộ scope

Ví dụ:

```text
robot-deploy:
  policy: pull trên team/payments-api

request:
  scope=repository:team/payments-api:pull,push

effective privileges:
  pull (push không được cấp)
```

Client vẫn có thể đăng nhập thành công hoặc nhận token hợp lệ **nhưng thao tác push sẽ bị từ chối**. Không nên chữa lỗi bằng cách biến deploy robot thành admin. Hãy kiểm tra action cần thiết, resource, token identity, policy và trạng thái repository.

### 3.3. Giao thức và CLI không giống nhau ở mọi registry

Các sản phẩm có thể sử dụng Bearer token service, Basic authentication, OAuth/OIDC, cloud IAM token exchange hoặc cơ chế riêng kết hợp. Docker CLI là client; điều kiện cấp quyền cuối cùng do registry và nhà cung cấp identity quyết định.

Một ứng dụng nhận `401` không tự chứng minh mật khẩu sai: credential có thể hết hạn, thiếu scope hoặc challenge/endpoint/TLS không đúng. `403` thường cho thấy request được hiểu nhưng không được cho phép, tuy nhiên **mã lỗi và thông báo khác nhau giữa sản phẩm**. Bảng chẩn đoán ở phần sau cần kết hợp với audit logs phía registry.

## 4. Docker CLI: đăng nhập an toàn và quản lý credential

### 4.1. `docker login` sử dụng credential nào?

Đối với private registry:

```bash
docker login registry.example.com
```

Docker CLI yêu cầu xác thực theo quy trình mà registry hỗ trợ. Người dùng có thể nhập username và password/token tương ứng; với Docker Hub, phương thức đăng nhập tương tác có thể khác so với private registry (chẳng hạn device authorization). Trong môi trường CI/headless, nên dùng **token phù hợp và `--password-stdin`**.

Ví dụ Bash, với biến môi trường được hệ thống secret manager/CI cung cấp:

```bash
# REGISTRY_USER và REGISTRY_TOKEN phải được cấp từ hệ thống quản lý secret.
# Không gán giá trị bí mật thực vào tài liệu hoặc source code.
set +x
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
```

**Không** đưa token vào `docker login -p <token>`: tham số command line có thể lộ qua shell history, process listing, log CI hoặc tooling thu thập lệnh. `--password-stdin` tránh đặt token trong tham số CLI; tuy nhiên biến môi trường/token trong memory hoặc log shell vẫn là dữ liệu nhạy cảm cần bảo vệ. Nếu CI hỗ trợ cung cấp secret dưới dạng file descriptor hoặc secret store, ưu tiên cơ chế đó và giới hạn phạm vi đọc.

`docker login` thành công không chứng minh tài khoản có quyền ghi tag. Sau login, `docker pull`/`push` được phân quyền theo **repository đang truy cập**; không có lệnh `docker login` tiêu chuẩn để “chọn `pull,push` cho cả registry” một cách độc lập với policy của nhà cung cấp.

### 4.2. Registry hostname phải được xác định chính xác

```bash
# Hostname, có thể kèm port:
docker login registry.example.com
docker login registry.example.com:5000

# Tránh dùng URL chứa protocol/path như đối tượng login private registry:
# docker login https://registry.example.com/team
```

Credential thường được tra theo registry server key, trong khi **repository path** nằm trong image reference. Nếu bạn login `registry.example.com` nhưng push `registry.internal.example.com/team/app`, CLI có thể xem chúng là **hai registry servers khác nhau**, kể cả khi proxy chuyển tới cùng backend. Cần thống nhất hostname, port, TLS certificate, DNS và cấu hình registry mirror/proxy.

Docker Hub dùng cách ánh xạ server/credential đặc thù; đừng suy diễn key lưu trong config của Docker Hub áp dụng nguyên xi cho mọi private registry.

### 4.3. Docker lưu thông tin login ở đâu?

Thông thường Docker CLI tìm cấu hình tại:

```text
~/.docker/config.json
```

hoặc thư mục do `DOCKER_CONFIG`/`docker --config` chỉ định. Cách lưu phụ thuộc cấu hình:

| Cơ chế | Cách hoạt động | Rủi ro/lưu ý |
| --- | --- | --- |
| `credsStore` | Chọn một credential helper mặc định cho registry logins | Helper phải được cài/khởi tạo và bảo vệ bởi OS |
| `credHelpers` | Chọn helper **theo registry hostname** | Key hostname và helper phải khớp chính xác |
| `auths` trong `config.json` | Có thể chứa dữ liệu xác thực được mã hóa Base64 khi không có helper thích hợp | **Base64 không phải mã hóa bảo mật**; không commit file này |

Ví dụ **cấu hình minh họa** cho một helper đã được cài đúng:

```json
{
  "credHelpers": {
    "registry.example.com": "pass"
  }
}
```

Ví dụ chỉ hoạt động nếu hệ thống đã có `docker-credential-pass` và backend `pass` được khởi tạo đúng. Trên Docker Desktop, credential store có thể dùng helper tích hợp khác. **Không dùng tên helper theo ví dụ một cách máy móc** nếu môi trường không có hoặc chính sách tổ chức sử dụng store khác.

Không chia sẻ nội dung thật của `~/.docker/config.json`, file credentials trong helper hoặc output chứa token lên issue tracker/chat. Khi chẩn đoán, chỉ cần kiểm tra **có cấu hình helper hay không** theo cách không tiết lộ giá trị.

### 4.4. Cô lập credential cho từng CI job bằng `DOCKER_CONFIG`

Một cách đơn giản để tránh trộn credential của CI publish với credential của người dùng hoặc job khác là tạo thư mục cấu hình Docker tạm riêng:

```bash
#!/usr/bin/env bash
set -euo pipefail
set +x
umask 077

# Các biến này do CI cung cấp bằng secret store.
: "${REGISTRY_USER:?missing registry user}"
: "${REGISTRY_TOKEN:?missing registry token}"

ci_docker_config="$(mktemp -d)"
export DOCKER_CONFIG="$ci_docker_config"

cleanup() {
  docker logout registry.example.com >/dev/null 2>&1 || true
  # Chỉ xóa đúng thư mục tạm do chính job này tạo, không phải ~/.docker.
  if [ -n "${ci_docker_config:-}" ] && [ -d "$ci_docker_config" ]; then
    rm -r -- "$ci_docker_config"
  fi
}
trap cleanup EXIT

printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" --password-stdin

# Sau đây job sẽ thực hiện đúng những thao tác đã được cấp phép.
docker info --format '{{.ServerVersion}}'
```

Đây là mẫu **shell Linux/Bash minh họa**, không thay thế tính năng quản lý secret và container sandbox của CI. `mktemp -d` phải tạo thư mục trên filesystem phù hợp; helper được cấu hình toàn cục có thể sử dụng store nằm ngoài `DOCKER_CONFIG`. Cleanup bằng `rm -r` không bảo đảm xóa vật lý dữ liệu khỏi mọi filesystem/snapshot; mục tiêu chính là không giữ credential trong workspace sau job. CI runner vẫn cần chính sách isolation, filesystem encryption và log retention.

`docker logout` xóa thông tin xác thực cục bộ cho registry tương ứng theo cấu hình CLI/helper đang dùng; **nó không thu hồi một token đã bị lộ** ở phía nhà cung cấp. Khi token bị lộ phải revoke/rotate tại hệ thống cấp phát.

### 4.5. Không đưa credential vào Dockerfile hoặc image

**Anti-pattern**:

```dockerfile
# KHÔNG làm với token thực.
ARG REGISTRY_TOKEN
ENV REGISTRY_TOKEN=$REGISTRY_TOKEN
RUN echo "$REGISTRY_TOKEN" > /tmp/registry-token
```

Các giá trị `ARG`/`ENV`, build history, cache, build logs hoặc file được COPY có thể làm lộ secret. Xóa file ở layer sau không chắc loại bytes từ layer trước. Docker credential dành cho **kết nối registry** nên đi qua cơ chế xác thực của Docker client/BuildKit hoặc workload identity; secret cần dùng trong bước `RUN` nên đi qua **BuildKit secrets** với scope phù hợp, không qua image layers.

## 5. Thiết kế quyền theo vai trò và vòng đời artifact

Một chính sách registry tốt bắt đầu từ **ai cần làm hành động nào trên repository nào**; rồi mới lựa chọn sản phẩm token/service account cụ thể.

### 5.1. Ma trận phân quyền tham khảo

| Danh tính | Repo hoặc phạm vi | Quyền tối thiểu thường cần | Không nên cấp chỉ vì tiện |
| --- | --- | --- | --- |
| Developer cá nhân | Repo dev/test của nhóm | Pull; push vào khu vực dev nếu công việc yêu cầu | Delete mọi repo; registry admin |
| CI chạy unit/integration tests | Private base images, test dependencies | Pull | Push release; đổi tag production |
| CI release pipeline | Repo output release và cache cần thiết | Pull base, push output trong repo/namespace được duyệt | Admin; delete; ghi lên repo không liên quan |
| Docker host triển khai | Repo artifact đã phê duyệt | Pull | Push và delete |
| Kubernetes workload image pull | Repo image cụ thể | Pull qua imagePullSecret/identity của node | Quyền push tới registry |
| Scanner/SBOM job | Repo cần kiểm tra | Pull và đọc metadata/artifacts phù hợp | Quản lý permission hoặc xóa artifact |
| Retention/cleanup job | Các repo đã giao | Delete theo policy đã phê duyệt nếu cần | Toàn quyền registry không giới hạn |
| Registry operator | Tài nguyên quản trị được phân công | Quyền quản trị riêng, có MFA/audit khi hỗ trợ | Token admin dùng làm credential triển khai |

Ma trận này mang tính **thiết kế logic**. Ví dụ một scanner có thể cần thêm quyền đọc metadata/artifact của nhà cung cấp; cache exporter có thể đòi push vào một repository cache riêng; việc xóa manifest/tag có chính sách khác nhau. Không gắn tên role cụ thể nếu chưa kiểm tra sản phẩm registry.

### 5.2. Tách dev, staging và production

Ví dụ tổ chức repository:

```text
registry.example.com/dev/payments-api
registry.example.com/staging/payments-api
registry.example.com/prod/payments-api
```

Một mô hình policy:

- Developer push vào `dev/*`, không trực tiếp push `prod/*`.
- Release pipeline đã được phê duyệt push/copy digest sang `prod/payments-api` và phát hành metadata kiểm chứng.
- Production nodes chỉ pull từ `prod/payments-api`, không có quyền tạo hoặc cập nhật tag.
- Dịch vụ cleanup được cấp delete riêng, bảo vệ digest/tag đang được triển khai bằng retention và rollback policy.

Cấu trúc namespace chỉ giúp diễn đạt ý định. **Phân cách thật sự phải được thực thi bằng ACL/IAM policy**; đặt tên `prod/` không tự tạo kiểm soát truy cập.

### 5.3. Tag và digest: quyền ghi ảnh hưởng tính toàn vẹn phát hành

Một người có quyền push lên repository có thể cập nhật tag nếu registry cho phép tag mutable. Vì vậy, tag `stable` hoặc `1.4.2` không phải luôn là bằng chứng bytes bất biến. Để giảm rủi ro:

1. Bật tag immutability/retention phù hợp nếu registry hỗ trợ.
2. Lưu và triển khai theo **digest** của image/index đã được kiểm tra.
3. Áp dụng chữ ký, provenance, SBOM và chính sách xác minh nguồn cung khi yêu cầu.
4. Giới hạn người được ghi vào repo production; tách token release khỏi token deploy.
5. Giám sát sự kiện push/delete/retag và lưu audit logs.

**Lưu ý:** Digest giúp tham chiếu nội dung cụ thể nhưng không đảm bảo rằng artifact không thể bị registry xóa, cũng không chứng minh artifact an toàn nếu nguồn build đã bị xâm nhập.

### 5.4. Token cá nhân, service account và token ngắn hạn

| Loại credential | Khi phù hợp | Khuyến nghị |
| --- | --- | --- |
| User credential/PAT | Developer thao tác thủ công | Scope hẹp, MFA khi hỗ trợ, không chia sẻ giữa người dùng |
| Robot/service-account token | Pipeline hoặc máy triển khai | Một identity cho mỗi workload/chức năng; owner và rotation rõ ràng |
| Temporary token/workload identity | CI/CD hoặc cloud registry hỗ trợ federated auth | TTL ngắn, giới hạn repo/actions, không lưu secret tĩnh lâu dài |
| Admin/root token | Bảo trì registry được duyệt | Dùng hiếm, kiểm toán, không gắn vào runtime |

Nếu nhà cung cấp hỗ trợ OIDC federation hoặc identity của nền tảng (ví dụ IAM role của CI runner), ưu tiên trao đổi danh tính để lấy credential **ngắn hạn** thay vì lưu mật khẩu dài hạn trong biến môi trường. Tên service và quyền cần cấu hình theo nhà cung cấp cụ thể, không có một lệnh `docker login` chung tự cấu hình federation cho mọi registry.

## 6. Kết nối registry credentials với BuildKit, Buildx và CI/CD

BuildKit có thể cần truy cập nhiều registry trong cùng một build:

- **Pull base image** từ `FROM registry.example.com/base/runtime:...`.
- **Pull additional build contexts** hoặc dependency artifact nếu build được cấu hình như vậy.
- **Push image** vào một repository release khi dùng `--push`.
- **Push/pull remote build cache** khi cấu hình `--cache-to`/`--cache-from` dùng registry.
- **Push attestation/SBOM/signature artifacts** nếu pipeline có bước tạo và xuất metadata liên quan.

Mỗi nhóm thao tác có thể cần quyền trên **repository khác nhau**. Một token có push trên `team/payments-api` không nhất thiết được pull `base/runtime` hoặc push cache vào `team/build-cache`.

### 6.1. Tách credential đọc base image và ghi release image

Giả sử Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM registry.example.com/base/runtime:1.0
COPY ./app /app
CMD ["/app"]
```

Ở đây `registry.example.com/base/runtime:1.0` là **image minh họa**, và `./app` phải tồn tại trong build context để ví dụ có thể build. CI cần tối thiểu:

| Repository | Action | Mục đích |
| --- | --- | --- |
| `base/runtime` | pull | Tải base image trong `FROM` |
| `team/payments-api` | push (và quyền đọc nếu quy trình yêu cầu) | Xuất image đã build |
| `team/build-cache` | pull/push theo chức năng cache | Dùng registry-backed BuildKit cache |

Mẫu lệnh phát hành, sau khi **đã đăng nhập bằng credential CI phù hợp**:

```bash
# Chỉ là mẫu: registry.example.com phải được thay bằng registry thật
# có repo thử nghiệm và quyền push.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/payments-api:1.4.2 \
  --push .
```

`--push` yêu cầu registry chấp nhận việc ghi manifest/index và blobs; `linux/arm64` còn đòi builder có native worker, emulation hoặc cross-compilation hợp lệ. **Token push không giải quyết lỗi kiến trúc**; ngược lại builder có thể build thành công nhưng bước export bị registry từ chối vì thiếu quyền.

### 6.2. Quyền cho BuildKit cache cũng cần tính riêng

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/build-cache:payments \
  --cache-to type=registry,ref=registry.example.com/team/build-cache:payments,mode=max \
  -t registry.example.com/team/payments-api:1.4.2 \
  --push .
```

Đây là cú pháp minh họa, yêu cầu Buildx driver/exporter tương thích và quyền truy cập hai repository. `--cache-from` cần đọc cache; `--cache-to` cần ghi cache. Một số cache backends hoặc registry không hỗ trợ mọi chế độ, nên xác minh trên hạ tầng thật.

Không đặt cache có chứa artifact chưa kiểm soát vào một repository public chỉ để tránh lỗi `denied`. Registry cache có thể lưu intermediate build outputs; đừng đưa secrets vào `RUN`/layer rồi tin rằng final image sạch đồng nghĩa cache an toàn.

### 6.3. Builder ở xa có tự biết credential của workstation không?

**Không được giả định như vậy.** Với Buildx, registry credentials có thể được lấy từ Docker client config/credential helper và truyền tới BuildKit trong phiên build qua session xác thực, tùy driver, exporter và cấu hình backend. Nhưng một remote builder còn có chính sách mạng, CA trust, registry mirror, IAM/workload identity hoặc credential độc lập.

Khi builder ở Kubernetes hay remote daemon, kiểm tra:

1. **Client** đang dùng credential nào, qua `DOCKER_CONFIG`/helper hoặc identity của CI?
2. **Builder node** có truy cập DNS/TLS/registry endpoint không?
3. **Base image repository** có cho phép pull bằng identity đó không?
4. **Output/cache repository** có cho phép push với cùng hoặc identity riêng không?
5. **Logs/build provenance** có vô tình tiết lộ thông tin xác thực không?

Không sao chép `~/.docker/config.json` từ laptop vào image/container BuildKit như giải pháp mặc định. Nếu hạ tầng cung cấp workload identity hoặc secret mount cho builder, dùng cơ chế có phạm vi và rotation rõ ràng.

### 6.4. Khác biệt giữa registry credentials và BuildKit secret mount

`docker login` chủ yếu cung cấp thông tin xác thực để Docker client/BuildKit lấy hoặc xuất image/artifact qua registry. Còn `RUN --mount=type=secret` cấp một secret **cho một bước build cụ thể**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN --mount=type=secret,id=package_token,required=true \
    sh -c 'test -r /run/secrets/package_token && echo token-available'
```

Lệnh trên chỉ minh họa kiểm tra mount; phải cấp secret từ môi trường build và không in giá trị thật. Không trộn token kéo image từ registry với token truy cập private package repository nếu không có yêu cầu; tách secret theo backend và hành động làm giảm hậu quả khi bị lộ.

## 7. Quyền registry trong Docker Compose và Kubernetes

### 7.1. Docker Compose: Compose không cấp quyền từ Dockerfile

Ví dụ service:

```yaml
services:
  api:
    image: registry.example.com/team/payments-api:1.4.2
    restart: unless-stopped
    read_only: true
```

Đây chỉ là mẫu cấu hình, image reference phải tồn tại và máy triển khai phải được cấp pull. Khi chạy:

```bash
docker compose pull api
docker compose up -d api
```

Docker CLI/Compose cần credential để **pull** image private tại daemon đang được điều khiển. Quyền login của developer ở máy cá nhân không tự chuyển sang máy triển khai khác. Một file `compose.yaml` không nên nhúng username/password/token; cũng không nên thêm token vào `environment:` của service chỉ vì service cần được pull.

`read_only: true` là chính sách **root filesystem của container chạy**, không có quan hệ với quyền **pull-only** trên registry. Một container có rootfs read-only vẫn có thể được tạo từ image được kéo bằng token pull, và có thể ghi ra volume nếu mount cho phép.

### 7.2. Kubernetes: imagePullSecrets khác với quyền trong Pod

Với Kubernetes, kubelet trên node cần quyền kéo image private; nó có thể dùng `imagePullSecrets`, cấu hình credential provider của kubelet hoặc cơ chế identity được nền tảng hỗ trợ. Ví dụ Pod spec:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-demo
spec:
  imagePullSecrets:
    - name: registry-pull
  containers:
    - name: api
      image: registry.example.com/team/payments-api:1.4.2
```

Secret `registry-pull` cần tồn tại trong namespace phù hợp và được tạo qua quy trình quản lý secret an toàn (chẳng hạn tích hợp secret manager/operator). **Không** chèn base64 token thật vào manifest Git repository. Tùy nền tảng, credential pull cũng có thể gắn với ServiceAccount hoặc identity của node.

`imagePullSecrets` phục vụ **kéo image trước khi chạy container**. Nó không tự trao quyền push lên registry cho process bên trong Pod. Nếu Pod chạy một công cụ cần truy cập registry API khi runtime, đó là một nhu cầu riêng, cần credential/runtime identity riêng.

### 7.3. Registry pull auth và ứng dụng runtime credentials là hai lớp

Một service API có thể cần truy cập database và các API khác sau khi chạy. Credential DB thuộc phạm vi riêng, không dùng token registry để thay. Tách các danh tính:

```mermaid
flowchart TB
    CI["CI builder<br/>pull base + push release"] --> REG["Container registry"]
    DEP["Deployment node/kubelet<br/>pull release"] --> REG
    REG --> IMG["OCI image"]
    DEP --> APP["Runtime container/Pod"]
    APP --> DB["Database / object storage"]
    SEC["Runtime secrets / workload identity"] --> APP
```

Không bake registry credential, DB password hoặc token CI vào Docker image, vì image có thể được phân phối rộng hơn môi trường ban đầu.

## 8. Bài thực hành: xác minh quyền pull-only và push trong một repository test

**Điều kiện:** Có một registry thử nghiệm dùng HTTPS, một repository test **riêng** (không phải production), và hai identities/token **đã được admin tạo trước**: `reader` chỉ được pull, `writer` được push vào repository test. Các biến tên chỉ là placeholder, phải thay bằng thông tin an toàn của hạ tầng thật. Nếu không có registry hỗ trợ cấp các quyền này, hãy thực hiện phần **ma trận kiểm thử trên giấy**; không cần dựng registry không xác thực hoặc tự tăng quyền trên môi trường chung.

Không ghi token thật vào tài liệu, issue tracker, screenshot, `Dockerfile` hoặc shell history. Bài dùng một image public nhỏ để minh họa luồng phát hành; thao tác push chỉ được thực hiện trong repository đã được phép.

### Bước 1 — Xác định target và quyền đã được cấp

```bash
# Bash trên máy học, các giá trị dưới đây PHẢI được thay bằng
# registry/repo test đã được quản trị viên cấp quyền.
REGISTRY=registry.example.com
REPO=training/registry-permissions
TAG="lab-$(date +%Y%m%d%H%M%S)-${RANDOM}"
IMAGE="$REGISTRY/$REPO:$TAG"

docker context show
docker version
printf 'Image test: %s\n' "$IMAGE"
```

Trước khi push, xác nhận repository được tạo/quản lý theo chính sách test, và token reader/writer thực sự được scoped tới repository này. Không chạy với repo production hoặc tag `latest`/`stable` vốn có thể bị các hệ thống khác theo dõi.

### Bước 2 — Chuẩn bị image thử nghiệm mà không đưa secret vào image

```bash
# Pull từ Docker Hub public nếu môi trường cho phép.
docker pull alpine:3.22

# Retag vào repository test; không làm thay đổi nội dung image.
docker tag alpine:3.22 "$IMAGE"
docker image inspect "$IMAGE" --format '{{.Id}}'
```

Không cần Dockerfile chứa token. Lệnh `tag` chỉ đặt thêm reference local, chưa đẩy image lên registry.

### Bước 3 — Đăng nhập writer bằng Docker config riêng và push

Giả sử `WRITER_USER`/`WRITER_TOKEN` đã được cung cấp an toàn từ hệ thống secret management:

```bash
set +x
umask 077
writer_cfg="$(mktemp -d)"

printf '%s' "$WRITER_TOKEN" |
  docker --config "$writer_cfg" login "$REGISTRY" \
    --username "$WRITER_USER" --password-stdin

docker --config "$writer_cfg" push "$IMAGE"
```

Push thành công chứng minh credential có khả năng ghi **đối với thao tác cụ thể trên repository test tại thời điểm kiểm tra**; nó không chứng minh được phép push repo khác, delete hay admin.

### Bước 4 — Đăng nhập reader riêng và kiểm tra pull

Với `READER_USER`/`READER_TOKEN` được cấp sẵn:

```bash
reader_cfg="$(mktemp -d)"
printf '%s' "$READER_TOKEN" |
  docker --config "$reader_cfg" login "$REGISTRY" \
    --username "$READER_USER" --password-stdin

# Xóa riêng local tag test để chắc chắn lệnh pull cần lấy từ registry.
docker image rm "$IMAGE"
docker --config "$reader_cfg" pull "$IMAGE"
```

Kết quả mong đợi: reader pull thành công, không cần quyền push. Nếu image local vẫn được tham chiếu bởi container hoặc manifest khác, `docker image rm` có thể thất bại; hãy xử lý trong host thử nghiệm, **không** dùng `--force` chỉ để hoàn thành lab trên daemon dùng chung.

### Bước 5 — Thử phủ định quyền push một cách có kiểm soát

Chỉ trong repository test được phép kiểm thử, tạo một tag canary riêng:

```bash
DENY_TAG="${TAG}-reader-should-not-push"
DENY_IMAGE="$REGISTRY/$REPO:$DENY_TAG"
docker tag "$IMAGE" "$DENY_IMAGE"

# Dự kiến lỗi denied/insufficient_scope với token read-only.
if docker --config "$reader_cfg" push "$DENY_IMAGE"; then
  echo "CANH BAO: reader push duoc — phai kiem tra lai ACL/IAM"
else
  echo "PASS: reader khong duoc push vao repo test"
fi
```

Nếu push **bất ngờ thành công**, không coi đó là kết quả đạt: policy reader có thể đã bị cấp quá rộng hoặc đang trỏ sai identity, thậm chí tag có thể đã được tạo ở repository test. Cần ghi nhận sự kiện, điều chỉnh quyền và dọn canary theo quy trình repository test. **Không chạy phép thử phủ định trên repo production.**

Lưu ý: lỗi push cũng có thể do network, token hết hạn, tag policy hoặc giới hạn khác; chỉ kết luận “reader bị chặn do thiếu quyền” khi có thông tin từ server/audit logs hoặc policy được kiểm chứng.

### Bước 6 — Đối chiếu manifest và dọn credential test

Nếu repository test hỗ trợ API chuẩn và credential phù hợp, có thể kiểm tra manifest/index đã được push:

```bash
docker --config "$reader_cfg" buildx imagetools inspect "$IMAGE"
```

Sau lab:

```bash
docker --config "$reader_cfg" logout "$REGISTRY"
docker --config "$writer_cfg" logout "$REGISTRY"

# Chỉ xóa các config directories do chính lab tạo, nếu chắc chắn đúng path.
if [ -n "${reader_cfg:-}" ] && [ -d "$reader_cfg" ]; then rm -r -- "$reader_cfg"; fi
if [ -n "${writer_cfg:-}" ] && [ -d "$writer_cfg" ]; then rm -r -- "$writer_cfg"; fi

# Dọn reference local do lab tạo, nếu không còn dùng.
docker image rm "$DENY_IMAGE" "$IMAGE"
```

Trước khi làm bài, đội quản trị nên có quy trình xóa tag test theo chính sách; xóa reference local **không xóa artifact đã push trên registry**. Nếu token đã được phát cho lab, có thể cần revoke/expire sau buổi học. Những thao tác cleanup trên không bảo đảm xóa an toàn mọi dấu vết credential từ shell/session/CI; ưu tiên token TTL ngắn và kiểm soát host.

## 9. Phân tích lỗi đăng nhập, pull và push theo đúng ranh giới

Khi thao tác registry thất bại, cần phân biệt **tên image sai**, **registry không truy cập được**, **credential không hợp lệ**, **thiếu quyền** và **chính sách tag/repository**. Những lỗi này có cách xử lý rất khác nhau.

| Triệu chứng / thông báo | Những khả năng cần kiểm tra | Hướng điều tra |
| --- | --- | --- |
| `unauthorized: authentication required` | Chưa có credential phù hợp, token hết hạn, sai hostname hoặc repo private | Xác nhận host và identity; login qua stdin; kiểm tra policy pull |
| `401 Unauthorized` | Bearer challenge bình thường hoặc xác thực chưa thành công | Đọc `WWW-Authenticate` không chứa secret; kiểm tra realm/service |
| `403 Forbidden` | Identity không được phép thao tác; policy hoặc proxy chặn | Kiểm tra scope action/resource và audit logs |
| `denied: requested access to the resource is denied` | Thiếu push/pull permission, repo sai hoặc chưa được tạo theo chính sách | So sánh image reference và repository ACL |
| `insufficient_scope` | Token không có action/resource cần thiết | Xác định `repository:<path>:<action>` và effective rights |
| `manifest unknown` / `404` | Tag/digest không tồn tại, sai repo/arch hoặc registry che sự tồn tại | Kiểm tra tag, manifest/index, repository và access |
| `429 Too Many Requests` | Rate limit, quota hoặc chính sách registry | Kiểm tra quota/token, backoff và cache; không tăng quyền mù quáng |
| `x509: certificate signed by unknown authority` | Registry certificate/CA trust chưa đúng | Thiết lập CA trust trên client/daemon/builder phù hợp |
| `server gave HTTP response to HTTPS client` | Endpoint/proxy cấu hình HTTP trong khi client yêu cầu HTTPS | Kiểm tra URL, reverse proxy và TLS termination |
| Login thành công nhưng push thất bại | Token chỉ pull hoặc policy chống ghi tag | Thử repo/tag test đã phê duyệt, xem server audit |
| Pull được repo A nhưng không được repo B | ACL repository khác nhau | Kiểm tra identity và permission từng repo |
| Build thành công nhưng `--push` fail | BuildKit có thể build nhưng exporter không được ghi | Kiểm tra output repo, cache repo, token expiration và mạng |
| Worker pull private base fail trong Buildx | Builder/client auth session hoặc network/CA thiếu | Kiểm tra credentials của client và endpoint BuildKit |
| CI pull được, production node không pull được | Credential của CI không được cấp cho deploy node/kubelet | Cấp identity pull-only riêng cho deployment |
| Credential hoạt động ở laptop nhưng không ở server | Docker context, registry host, helper hoặc cấu hình khác | So sánh endpoint, `DOCKER_CONFIG`, repo scope và TLS |
| Không xóa được tag/manifest | Role thiếu delete hoặc API/product không hỗ trợ | Xem chính sách delete/retention; không dùng quyền admin tùy tiện |

### 9.1. Dùng lệnh quan sát trước khi thay đổi quyền

```bash
docker context show
docker version
docker info --format '{{.Name}} / {{.ServerVersion}}'
docker image ls

# Với registry private và tag có thật (đã có quyền phù hợp):
docker buildx imagetools inspect \
  registry.example.com/team/payments-api:1.4.2
```

Các lệnh trên không chứng minh toàn bộ ACL nhưng xác định đang thao tác ở daemon nào và image reference nào. `imagetools inspect` truy vấn registry (cần kết nối và quyền đọc nếu private), không phải công cụ quản lý token.

Có thể quan sát Bearer challenge **mà không gửi credential**:

```bash
# Chỉ là mẫu trên một registry HTTPS test đã được phép truy vấn.
# Không thêm header Authorization hoặc token vào lệnh này.
curl -sS -D - -o /dev/null \
  -H 'Accept: application/vnd.oci.image.manifest.v1+json' \
  "https://registry.example.com/v2/team/payments-api/manifests/1.4.2"
```

Với repository private, có thể thấy `401` và `WWW-Authenticate`. Với public repository, response có thể là `200`/`404` hoặc thông báo khác; đừng mặc định mọi registry sẽ gửi header giống ví dụ. **Không log request/response chứa Authorization hoặc token thực** khi bật debug HTTP.

### 9.2. Quy trình xác định nguyên nhân

```mermaid
flowchart TD
    A["Pull/push bị từ chối"] --> B["Xác nhận registry host,<br/>repo, tag/digest, Docker context"]
    B --> C{"TLS/DNS/network<br/>ổn định?"}
    C -- "Không" --> D["Sửa DNS, CA trust, proxy,<br/>endpoint — không tắt TLS"]
    C -- "Có" --> E{"Danh tính/token<br/>hợp lệ?"}
    E -- "Không" --> F["Kiểm tra helper, login,<br/>TTL, revoke/rotation"]
    E -- "Có" --> G{"Action có được cấp<br/>trên repository này?"}
    G -- "Không" --> H["Chỉnh policy theo least privilege,<br/>không cấp admin mặc định"]
    G -- "Có" --> I["Kiểm tra tag immutability,<br/>quota, manifest, registry logs"]
    D --> J["Chạy lại thử nghiệm tối thiểu<br/>trên repo test và ghi audit"]
    F --> J
    H --> J
    I --> J
```

### 9.3. Vì sao không nên “chữa lỗi” bằng insecure registry?

Docker Engine có tùy chọn cấu hình **insecure registries** trong những môi trường hạn chế, nhưng dùng nó để bỏ qua xác minh TLS khiến client khó bảo vệ khỏi giả mạo endpoint hoặc đánh cắp thông tin xác thực khi truyền tải. Với registry nội bộ, ưu tiên triển khai HTTPS, CA trust và certificate chain đúng cho Docker daemon/client/builder.

Nếu lỗi chỉ xuất hiện ở Docker Desktop, remote BuildKit hoặc Kubernetes, certificate trust cần được kiểm tra **ở thành phần thực sự kết nối registry**, không chỉ trên shell của developer. Tắt TLS verification hoặc chuyển private registry sang HTTP không phải cách xử lý chuẩn cho pipeline production.

## 10. Ứng phó khi credential bị lộ hoặc image bị ghi đè

Khi nghi ngờ PAT/robot token/CI secret bị lộ, `docker logout` chỉ giải quyết bản sao credential **trong môi trường CLI hiện tại**. Các bản sao trong log, screenshot, image layers, CI caches hoặc máy khác có thể còn.

Một quy trình ứng phó có thể gồm:

1. **Cô lập:** tạm dừng pipeline đang dùng credential bị nghi lộ và chặn thao tác ghi nguy hiểm nếu cần.
2. **Revoke tại nguồn:** vô hiệu hóa token ở registry/identity provider; không chỉ logout.
3. **Rotate:** tạo credential mới với scope nhỏ hơn, TTL ngắn; cập nhật secret store/CI/deploy theo thứ tự có kiểm soát.
4. **Audit:** kiểm tra ai đã pull/push/delete, repository và mốc thời gian, tag/digest nào bị thay.
5. **Xác minh artifact:** đối chiếu digest release đã phê duyệt, chữ ký/provenance và trạng thái host/node đang chạy.
6. **Khôi phục:** phát hành lại image có nguồn gốc xác minh được nếu cần, bảo vệ tag hoặc pin digest trước khi rollout.
7. **Ngăn lặp lại:** rà quyền, masking log, helper, secret scopes, approval gates và chính sách tag bất biến.

Không mặc định xóa tag sẽ xóa ngay mọi blob khỏi storage: các registry có cơ chế garbage collection/retention riêng. Khi điều tra tấn công chuỗi cung ứng, cần bảo toàn bằng chứng trước khi dọn artifact bị nghi ngờ.

### 10.1. Phân loại mức độ ảnh hưởng theo scope

| Token bị lộ | Hậu quả có thể xảy ra | Phản ứng chính |
| --- | --- | --- |
| Pull-only một repository | Lộ image private/layers nếu attacker truy cập được | Revoke, đánh giá dữ liệu trong image, rà truy cập |
| Push vào repo dev | Có thể thêm hoặc thay tag trong repo dev | Revoke, kiểm tra manifests/digests, ngăn tiêu thụ artifact không tin cậy |
| Push vào repo production | Có thể chèn artifact không được duyệt vào luồng deploy | Cô lập phát hành, audit toàn diện, xác minh rollout/rollback |
| Delete repository hoặc retention | Có thể mất khả năng pull hoặc rollback | Revoke, kiểm tra backup/replication và phục hồi |
| Registry admin | Có thể thay đổi users/policy và mở rộng quyền | Xử lý sự cố mức hệ thống, điều tra thay đổi policy và mọi credential liên quan |

Ngay cả token **chỉ pull** vẫn có rủi ro nếu image chứa mã độc quyền hoặc vô tình chứa secret trong layers. Scope hẹp giảm *blast radius*, không biến việc lộ credential thành vô hại.

## 11. Bài tập vận dụng

### Bài tập A — Thiết kế quyền cho hệ thống hai môi trường

Một đội có `registry.example.com/dev/billing` và `registry.example.com/prod/billing`. Developer build image thử; CI release phát hành bản đã duyệt; production nodes pull image để triển khai. Hãy đề xuất quyền cho từng identity:

- Developer được pull base image và push vào repo dev.
- CI release được pull base/repo dev phù hợp, push vào repo prod.
- Production node chỉ pull từ repo prod.
- Registry operator có quyền quản lý nhưng không dùng credential operator trong CI.

Giải thích vì sao nên dùng digest và bảo vệ các tag release quan trọng, ngay cả khi tài khoản CI có push.

### Bài tập B — Phân biệt lỗi `docker login` và `docker push`

Cho log giả định:

```text
Login Succeeded
The push refers to repository [registry.example.com/team/orders-api]
denied: requested access to the resource is denied
```

Hãy nêu ít nhất bốn giả thuyết: credential chỉ pull, scope ghi ở repo khác, repo/tag bị policy chặn, hoặc hostname/namespace trong image reference khác dự định. Chỉ ra bằng chứng nào từ image reference, policy registry và audit logs giúp phân biệt chúng. Không đề xuất cấp quyền admin ngay lập tức.

### Bài tập C — Đọc Bearer challenge

```http
WWW-Authenticate: Bearer realm="https://auth.example.com/token",service="registry.example.com",scope="repository:team/app:pull,push"
```

Hãy xác định token service, audience, tài nguyên và actions đang **được yêu cầu**. Nếu identity thực tế chỉ có `pull`, token có nhất thiết được cấp `push` không? Vì sao một pull có thể thành công nhưng push thất bại?

### Bài tập D — Credential scope của Buildx

Dockerfile kéo base image từ `base/runtime`. Job Buildx publish vào `prod/api` và export cache sang `cache/api`. Hãy liệt kê quyền logic tối thiểu trên từng repository, chọn cách cấp token ngắn hạn theo job, thiết kế `DOCKER_CONFIG` tạm và giải thích tại sao secret trong `RUN --mount=type=secret` không đồng nhất với registry authentication của Buildx.

### Bài tập E — Kubernetes pull-only

Pod tham chiếu `registry.example.com/prod/api@sha256:<digest>` nhưng xuất hiện `ImagePullBackOff`. Hãy phân biệt: secret không tồn tại trong namespace, identity thiếu pull, token hết hạn, repository/digest sai, DNS/TLS hoặc node không có network. Nêu lý do không nên dùng token có push để “cứu” mọi trường hợp.

### Bảng tự đánh giá

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Phân biệt authentication/authorization | Giải thích vì sao login thành công không bảo đảm push |
| Đọc repository scope | Đọc đúng `repository:team/app:pull,push` |
| Thiết kế least privilege | Có identity tách biệt cho build, release, deploy và admin |
| Bảo vệ credential | Dùng `--password-stdin`, helper/DOCKER_CONFIG, không commit `config.json` |
| Phân biệt môi trường | Không dùng credential workstation thay cho kubelet/production node |
| Kiểm soát tag/digest | Biết mutable tags, digest và chính sách phát hành |
| Xử lý lỗi | Phân biệt network/TLS, token, ACL và tag policy |
| Khả năng ứng phó | Biết logout khác revoke, biết rotate/audit |

## 12. Những điều cần ghi nhớ

**Xác thực** chứng minh identity; **phân quyền** quyết định pull/push/delete/admin trên tài nguyên cụ thể; **scope của credential** giới hạn những quyền đó theo registry, repository, action, thời hạn và điều kiện áp dụng. `docker login` không tự cấp quyền, cũng không bảo vệ token khỏi việc bị lưu hoặc lộ ở môi trường khác.

Để xây dựng pipeline Docker đáng tin cậy, CI chỉ cần quyền đọc base image và ghi những repository release/cache đã được cấp; còn deployment nodes, Compose hosts hoặc kubelet thường chỉ cần pull. Không chuyển credential giữa các môi trường một cách tùy tiện. Dùng TLS, credential helpers hoặc cấu hình Docker cô lập, token thời hạn ngắn, chính sách tag/digest và audit logs để bảo vệ chuỗi cung ứng.

Khi push/pull gặp lỗi, xác minh **đúng registry và repository, danh tính, action, hiệu lực token, TLS và trạng thái artifact** trước khi cấp thêm quyền. Phương pháp này vừa giải quyết sự cố có bằng chứng vừa tránh mở rộng phạm vi thiệt hại nếu credential bị lộ.

## Tài liệu tham khảo

- [Docker Docs — `docker login`](https://docs.docker.com/reference/cli/docker/login/): cách đăng nhập, `--password-stdin`, credential store và Docker Hub.
- [Docker Docs — `docker logout`](https://docs.docker.com/reference/cli/docker/logout/): xóa credential đăng nhập cục bộ.
- [Docker Docs — `docker image pull`](https://docs.docker.com/reference/cli/docker/image/pull/) và [`docker image push`](https://docs.docker.com/reference/cli/docker/image/push/): pull/push image references và registry.
- [Docker Docs — `docker buildx build`](https://docs.docker.com/reference/cli/docker/buildx/build/): exporter `--push`, cache-to/from, target platforms và BuildKit.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): phân biệt secret mounts ở build stage với credential trong image.
- [Docker Docs — `docker buildx imagetools inspect`](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): xác minh image index/manifests của image ở registry.
- [Docker Distribution — Token authentication specification](https://distribution.github.io/distribution/spec/auth/token/): `WWW-Authenticate`, token service và repository scope.
- [Docker Distribution — Registry HTTP API V2](https://distribution.github.io/distribution/spec/api/): giao thức truy cập manifests/blobs và mã lỗi.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): mô hình pull/push, artifact và chuẩn Distribution.
- [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/): `imagePullSecrets`, private registries và credentials của kubelet.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): quyền truy cập daemon, TLS và bảo vệ hạ tầng Docker.

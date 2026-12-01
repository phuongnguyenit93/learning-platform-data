# Cấp quyền registry và bí mật dựng theo phạm vi tối thiểu

## 1. Bài toán: một pipeline cần những quyền nào, trong bao lâu?

Một pipeline Docker thường đi qua các bước: checkout nguồn, lấy base images, kiểm thử, build ứng dụng, pull dependencies riêng tư, push image và triển khai. Nếu toàn bộ pipeline được cấp **một tài khoản registry admin kèm mật khẩu dài hạn**, mọi bước — kể cả bước chạy mã từ pull request chưa tin cậy — đều có thể trở thành đường lộ credentials hoặc sửa/xóa artifacts của ứng dụng khác. Nếu Dockerfile có `ARG TOKEN` hay `COPY .env` để download package riêng tư, bí mật còn có thể đi vào image layers, build metadata, logs hoặc cache được chia sẻ.

Nguyên tắc **least privilege (đặc quyền tối thiểu)** là: **đúng danh tính → đúng tài nguyên → đúng hành động → đúng môi trường → đúng thời gian**. Đối với Docker CI/CD, điều này có hai mặt riêng nhưng liên quan:

1. **Registry authorization:** Ai được pull, push, tag, overwrite, delete hoặc quản trị images trong repository/namespace nào? Job chỉ cần đọc không được cầm token ghi; production runtime không được mặc nhiên có token push.
2. **Build-time secret access:** Một bước `RUN` nào cần private package credential/SSH agent? Bí mật tồn tại trong khoảng thời gian nào, được chuyển theo kênh nào, có lưu vào image/cache/logs không? Build image public không cần nhìn thấy secret private deployment.

Ví dụ một tổ chức có registry `registry.example.com/team/api`:

- Job pull request chỉ cần pull base image có quyền và chạy tests; không được push `team/api`.
- Job build trên protected branch được push **chỉ** vào `team/api` (và có thể vào cache repo riêng), không được xóa mọi repo hoặc quản lý registry.
- Job ký/promotion artifact cần quyền được phân chia theo chính sách; không nhất thiết là cùng identity với job build.
- Staging và production deployments chỉ cần **pull** digest đã phê duyệt; secrets runtime được cấp theo workload/environment, **khác** secrets phục vụ Docker build.
- Người/automation quản trị registry (retention, deletion, users, policy) phải có tài khoản và quy trình riêng.

Một thông điệp cốt lõi: **Docker login thành công không chứng minh token có đúng phạm vi quyền**, và **Docker build thành công không chứng minh bí mật không bị lưu lại trong image**. Cần thiết kế policy và có bằng chứng kiểm chứng cho cả hai.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt authentication (xác thực danh tính) với authorization (cấp quyền trên repository và hành động).
2. Thiết kế ma trận scope theo job, branch/tag, environment và image repository: `pull`, `push`, quản lý tags, delete, robot account.
3. Giải thích token ngắn hạn, workload identity/OIDC federation, trust boundary và vì sao không dùng tài khoản registry admin toàn pipeline.
4. Dùng `docker login --password-stdin`, `DOCKER_CONFIG` hoặc credential store đúng cách, không đưa password lên CLI arguments/logs.
5. Tách **build-time secret**, **runtime secret**, **registry pull credential**, **signing key** và **cache credential**.
6. Sử dụng BuildKit `RUN --mount=type=secret`, `--secret` và `RUN --mount=type=ssh` với đúng phạm vi/UID/mode.
7. Giải thích vì sao `ARG`, `ENV`, `COPY`, một bước `RUN rm` hoặc `.dockerignore` đơn lẻ **không** là hệ thống quản lý bí mật an toàn.
8. Nhận diện nguy cơ từ layer/history/provenance, external cache export, debug logs, build outputs, remote builders và supply-chain.
9. Thực hiện lab dùng **dummy token** để chứng minh secret chỉ hiện trong một `RUN` và không hiện ở runtime image.
10. Thiết kế CI/CD gate: untrusted pull request không nhận publishing secrets; protected release build push theo digest; deployment chỉ pull.
11. Tạo checklist rotation, revocation, audit và incident response khi token bị lộ hoặc image chứa bí mật.

Bài thuộc chương **Tích hợp CI/CD** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Kiến thức Docker Engine, Dockerfile, BuildKit/Buildx, image/registry, Compose/Swarm và kiểm soát tài nguyên được sử dụng để xây pipeline **có thể truy vết artifact, ít quyền, không rò secret và phục hồi được khi lỗi**.

> **Ranh giới thực hành:** Mọi hostname registry, token, repository và tài khoản bên dưới là **placeholder** trừ khi ghi là lab dummy. Không paste credentials thật vào chat, ticket, Dockerfile hoặc lịch sử shell. Chỉ chạy lab trên Docker Engine/CI được phép; không đổi RBAC registry thật, không xoay token thật hoặc push image ra ngoài khi chưa được owner phê duyệt. Các lệnh trong tài liệu chưa được thực thi trên host khi viết.

## 2. Mô hình đe dọa: bí mật có thể rò ở những chặng nào?

### 2.1. Theo luồng dữ liệu của pipeline

```mermaid
flowchart TD
    SCM["Git / Pull Request\nsource trust boundary"] --> Runner["CI runner\nidentity & job permissions"]
    IdP["OIDC / Vault / Registry IAM\nshort-lived credentials"] --> Runner
    Runner --> Builder["Docker BuildKit / Buildx\nlocal or remote builder"]
    Builder --> Registry["Container registry\nimage & cache repositories"]
    Registry --> Deploy["Staging / Production\npull digest only"]
    Runtime["Runtime secrets\nDB / API credentials"] --> Deploy
    Runner --> Logs["CI logs & artifacts\nredaction / retention"]
    Builder --> Caches["Build cache / provenance\nattestations / SBOM"]
    Builder --> Image["Image config & layers\nmust not contain secrets"]
    Image --> Registry
```

Bí mật có thể tiếp xúc với nhiều điểm:

| Chỗ có thể lộ | Cách lộ phổ biến | Hướng kiểm soát |
| --- | --- | --- |
| Pull request source/script | Mã từ nhánh không tin cậy in/tải token lên máy chủ ngoài | Không cấp token nhạy cảm cho PR untrusted; chia job/trust level |
| CI environment | Token tồn tại toàn job, subprocess hoặc log `env` thấy được | Job-scoped variables, masking bổ trợ, thời hạn ngắn |
| Docker CLI flags | `docker login -p ...` lưu trong process args/history | `--password-stdin` hoặc login action đã review |
| Docker client config | `~/.docker/config.json` chứa auth material/credential-store refs | Isolated `DOCKER_CONFIG`, credential helper, cleanup, runner ephemeral |
| Build context | `.env`, SSH keys, backup files vô tình được gửi | Context nhỏ, `.dockerignore`, tách secret khỏi workspace |
| Dockerfile `ARG/ENV` | Metadata, image history/provenance hoặc logs ghi token | Không dùng ARG/ENV cho secret |
| Image layers | `COPY key` rồi `RUN rm key` vẫn còn dữ liệu ở layer trước | Không bao giờ COPY credentials vào image |
| `RUN` output/cache | Script in token hoặc ghi vào output được commit | Secret mount, không echo/copy, kiểm tra outputs |
| External build cache | Xuất layers/cache record sang registry/bucket có quyền rộng | Cache repo ACL, policy export và review nội dung |
| Remote BuildKit | Builder ngoài máy runner được cấp secret hoặc truy cập private deps | Tin cậy builder/operator, mã hóa transport, access/audit |
| Image registry | Push vào repo công khai/nhầm namespace, tag bị ghi đè | Scoped push, repo visibility/retention, immutable release tags |
| Deployment runtime | Production pod/service chứa token push thay vì pull-only | Deploy credentials riêng, chỉ pull, secrets runtime riêng |

**Nguyên tắc:** Một secret chỉ nên tồn tại nơi **thực sự cần xử lý nó**, không ở toàn bộ pipeline. Giới hạn scope authorization không thay thế việc giới hạn thời gian/lifetime và ngược lại.

### 2.2. Ai là đối tượng cần phòng ngừa?

Cần xét ít nhất các nhóm:

- **Untrusted contributor/PR:** sửa Dockerfile, build scripts, dependencies hoặc CI config ở nhánh chưa được duyệt để cố đọc secret/SSH agent.
- **Compromised dependency:** package install script trong `RUN` có thể đọc bí mật nếu được mount ở đúng step hoặc gián tiếp qua env.
- **Compromised runner/builder:** agent có quyền cao, logs/artifacts hoặc cache bị truy cập bởi bên không hợp lệ.
- **Overprivileged automation token:** token có push/delete/admin cho nhiều repos; một lần lộ ảnh hưởng toàn registry.
- **Misconfigured deployment:** workload runtime cầm build credentials hoặc registry push token không cần thiết.
- **Insider error:** vô tình đẩy image vào namespace public, log header Authorization, hoặc dùng chung token giữa môi trường.

Không có một cờ Docker duy nhất chặn hết các đường trên; cần **quyền registry + pipeline trust gates + secret mounts + artifact controls + audit**.

## 3. Authentication khác authorization: registry token nói lên điều gì?

### 3.1. Authentication: xác định client là ai

Docker CLI có thể dùng credential của:

- Tài khoản người dùng (thường cần tránh trong automation dài hạn).
- Service/robot account được cấp cho CI job.
- Registry token có TTL/scope hạn chế.
- Credential được cấp tạm qua workload identity/OIDC federation và registry/cloud STS.
- Registry/cloud-specific helpers sinh token mà CLI dùng được.

`docker login` tạo/ghi thông tin xác thực registry cho Docker client, không phải “đăng nhập quyền root vào toàn cluster” theo nghĩa mọi registry. Scope, expiry và rights quyết định bởi registry/IAM.

### 3.2. Authorization: thao tác nào được phép trên object nào?

Trong mô hình registry token service kiểu OCI/Docker Registry, các khái niệm thường gặp là:

- Repository name, ví dụ `team/api`, `team/base` hoặc `team/build-cache`.
- Hành động **pull** (download manifests/blobs), **push** (upload blobs/manifests).
- Có thể có delete, tag management, package administration, namespace/team management tùy nhà cung cấp; **không** mặc định tất cả dùng cùng tên action.
- Scope theo repository/project/namespace, không phải chỉ hostname registry.
- Expiration/TTL và audience/issuer constraints với token system hỗ trợ.

Ví dụ **cú pháp khái niệm** của một token service có thể ghi:

```text
resource: repository:team/api
actions:  pull,push
expiry:   2026-12-01T00:00:00Z
audience: registry.example.com
```

Đây là **mô hình minh họa**, không phải token thật hoặc cấu hình copy dùng được cho mọi registry. Một số sản phẩm cấp RBAC theo project, service accounts, IAM roles hoặc repository policies khác. Đừng tự giả định token có scope `pull,push` thì được `delete` hoặc đổi visibility; kiểm tra policy thực tế của provider.

### 3.3. Registry hosting credentials không phải image signing identity

Registry token trả lời “job có thể push blob/manifest vào namespace không?”. Nó **không tự chứng minh** image an toàn hoặc đến từ builder tin cậy. Trong chuỗi cung ứng cần kết hợp:

- Git revision/code review và protected branch.
- Build attestations/provenance từ CI đáng tin.
- Kết quả test, vulnerability scan, SBOM theo policy.
- Image digest bất biến cho release promotion/verification.
- Artifact signing/verification qua cơ chế được duyệt nếu có yêu cầu.
- Registry namespace/retention/immutability và audit logs.

Một actor có quyền push vào đúng repository vẫn có thể push image độc hại nếu account bị lộ. Vì vậy **least privilege giảm phạm vi tổn thất**, không thay code signing, CI integrity hoặc approval.

### 3.4. Tag không phải chứng cứ quyền và nội dung

Image tag như `api:stable` là một tên có thể bị di chuyển sang digest khác nếu registry cho phép overwrite. Khi job build push `registry.example.com/team/api:stable`:

- Job cần quyền push phù hợp, có thể được phép cập nhật tag.
- Người triển khai nên tham chiếu approved digest theo release policy.
- Quyền push không nên được cấp cho mọi branches chỉ vì cùng dùng tag.
- Nếu registry hỗ trợ immutable tag policy, có thể dùng để bảo vệ versioned release tags.
- Rollback phải lưu digest cũ và khả năng pull, không phụ thuộc tag mutable.

### 3.5. Không dùng registry admin credentials làm đường tắt

Một tài khoản admin thường có khả năng rộng: thay project settings, cấp users, xóa repos, thay policies hoặc xem nhiều namespaces. Dùng admin token để chạy `docker pull`/`docker push` trên mọi CI job mở rộng blast radius cực lớn.

Nếu một job build chỉ cần push `team/api`, hãy cấp identity có `pull/push` trên repository đó và cache repo nếu thực sự dùng; không cấp toàn bộ registry. Một job deploy chỉ cần pull digest `team/api`, tránh cấp push/delete. Việc một số registry cần quyền pull để push layers/reuse blobs phải được test đúng provider; nguyên tắc vẫn là **quyền nhỏ nhất đủ để hoàn thành thao tác**, không cố cắt thành quá nhỏ đến mức build không chạy rồi bật admin.

## 4. Ma trận least privilege theo nguồn mã, job và môi trường

### 4.1. Ma trận tham khảo

| Chủ thể/job | Nguồn kích hoạt tin cậy | Registry permission | Build/deploy secrets | Chú ý |
| --- | --- | --- | --- | --- |
| PR từ fork/untrusted branch | Code chưa review | Pull public/base hoặc pull private chỉ khi có cơ chế an toàn đã duyệt | **Không** cấp push token, release signing key hay production secrets | Có thể build/test không secrets; giảm runner privilege |
| CI test trên protected main | Commit đã merge qua review | Pull base/dependency images | Chỉ test credentials tối thiểu nếu bắt buộc, không prod secrets | Token sống trong job cần thiết |
| Image build/publish | Protected branch/tag + workflow được duyệt | Pull base + push **team/api** | Build-time private package token read-only, job-scoped | Không cấp delete/admin các repos khác |
| Build cache publish | Trusted build jobs | Pull/push **team/api-buildcache** riêng | Không cần production runtime secrets | Cache ACL và poisoning protection |
| SBOM/scan | Approved image digest | Pull-only | Scanner access read-only, database/config riêng | Không cần image push trừ khi chính scanner xuất artifact theo policy |
| Signing/attestation | Protected release gate | Thường không cần quyền push image nếu artifact store riêng; tùy hệ thống | Signing identity/key chỉ cấp tại bước ký | Dùng keyless/workload identity theo hệ thống nếu phù hợp |
| Staging deployment | Approved digest | Pull-only repo service | Staging secrets, không prod credentials | Staging boundaries tách production |
| Production deployment | Approved release + approval | Pull-only repo service | Prod secrets cấp cho runtime, không builder | Deploy identity và runtime identity nên tách |
| Registry administrator | Thao tác vận hành được duyệt | Admin/retention/role management khi cần | Management credentials riêng | Không được dùng trong build scripts thường ngày |

Đây là thiết kế mẫu cho một service; thực tế có thể chia thêm pipeline theo tổ chức, registry, trust domain hoặc cách CI phát hành. Điểm cốt lõi là **trách nhiệm khác nhau → danh tính/quyền khác nhau**, không phải mỗi bước buộc có tên account khác nếu hạ tầng hỗ trợ identity ngắn hạn phân tách hiệu quả.

### 4.2. Không cấp publishing secrets cho PR chạy mã chưa tin cậy

Một PR có thể thay `Dockerfile`:

```dockerfile
FROM alpine:3.21
RUN echo "testing"
```

Nhưng một contributor độc hại cũng có thể thay script build sao cho nó đọc variables/secret mounts hoặc gửi dữ liệu ra network. Nếu PR untrusted nhận registry push token, người sửa PR có thể:

- Push image khác vào release repository.
- Lạm dụng token cho repositories ngoài scope nếu quyền rộng.
- Tìm cách xuất credentials qua logs/network.
- Ghi poisoning cache artifacts nếu cùng cache namespace với protected branch.

Do đó:

- Tách workflow **PR test không có privileged secrets** với workflow **publish sau protected branch/approval**.
- Cấu hình CI token permissions mặc định nhỏ nhất, chỉ tăng ở job cần.
- Không để PR code có thể tự đổi workflow hoặc artifact cần publish rồi được dùng trong privileged workflow mà không có validation/approval.
- Với sự kiện trigger kiểu `pull_request_target`, đặc biệt thận trọng khi checkout và thực thi mã PR dưới credentials có quyền cao: đây là trust-boundary nguy hiểm nếu làm sai.
- Không coi secret masking là hàng rào chống một script có quyền đọc token.

### 4.3. Environment boundary quan trọng như repository boundary

Token có quyền pull/push trong `staging` không nên được dùng để thay đổi production release. Một số tổ chức dùng registry repositories khác nhau theo môi trường:

```text
registry.example.com/team/api-ci
registry.example.com/team/api-staging
registry.example.com/team/api-prod
registry.example.com/team/api-buildcache
```

Một tổ chức khác dùng **cùng content-addressed image digest** và chỉ tách quyền deploy theo môi trường. Cả hai đều có thể phù hợp nếu bảo đảm:

- Chỉ approved workflow có thể chuyển artifact sang production.
- Production không rebuild source tùy ý khi deploy; triển khai artifact đã test.
- Registry có quyền riêng cho publish/promotion/deploy và audit.
- Staging tokens không cấp prod admin/push hoặc prod runtime secrets.
- Tags/digests/retention có policy bảo vệ rollback.

Không bắt buộc copy image sang mọi registry để “tách” môi trường; cần hiểu threat model, nơi đặt policy và artifact provenance.

### 4.4. Đối tượng nào thực sự cần secret nào?

| Secret/credential | Dùng để | Cấp ở đâu | Không nên cấp ở đâu |
| --- | --- | --- | --- |
| Registry pull token | Pull base/runtime image private | Builder hoặc deploy node cần pull | Mọi PR untrusted nếu chưa có cơ chế an toàn |
| Registry push token | Push image/cache vào repo chỉ định | Protected publishing job | Runtime containers, PR untrusted, test jobs |
| Private package token | Download npm/Maven/PyPI packages | BuildKit RUN cần download, read-only | Final image, ARG/ENV, mọi build steps |
| SSH agent/key | Clone private repo dependency khi cần | BuildKit SSH mount trong RUN cụ thể | Dockerfile COPY và image layer, toàn CI runner không cần |
| Runtime database password | App truy cập DB sau deploy | Secret manager/runtime secret mount | Docker build stage, registry login |
| Image signing key/identity | Ký attestation/image artifact | Trusted release signing step | Untrusted PR, Dockerfile RUN |
| Cloud deploy identity | Triển khai vào environment | Deployment job được phê duyệt | Build unit test, npm install, Docker image |

**Quyền ở một hệ thống không tự chuyển sang hệ thống khác.** Một job build có quyền pull base image không cần DB password; một service runtime cần DB password không có lý do nhận registry push token.

## 5. Docker registry login: đưa credential vào Docker CLI mà không phát tán nó

### 5.1. `docker login` chỉ nên tồn tại ở job thực sự cần registry

Cách minh họa **không an toàn**:

```bash
# KHÔNG DÙNG: mật khẩu/token nằm trong CLI argument, history và có thể bị log.
docker login registry.example.com -u ci-bot -p super-secret-value
```

Dòng này chỉ là ví dụ cần tránh, **không có mật khẩu hợp lệ**. Một số hệ thống ghi lại command arguments trong logs/process listings; shell history, `set -x` và CI debug logs còn có thể lộ nội dung.

Đúng hơn, CLI có tùy chọn `--password-stdin`:

```bash
# REGISTRY_USER và REGISTRY_TOKEN phải được CI secret store cấp.
# Tắt shell tracing trước khi thao tác với bí mật.
set +x

printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
```

Giải thích:

- Secret được đưa qua stdin thay vì một `-p TOKEN` argument.
- `printf` tránh newline bất ngờ và không in token ra terminal nếu pipe được dùng đúng.
- **Không bảo đảm chống lộ nếu job bị compromise**, biến môi trường bị dump hoặc shell tracing bật. Secret masking là một lớp phòng vệ, không đủ khi một script có quyền đọc.
- CI runner nên ngắn hạn/ephemeral, secrets chỉ inject vào job cần thiết và tokens TTL ngắn.
- Không hard-code credential trong script, workflow file, Dockerfile, command example hay Docker build context.

### 5.2. Docker lưu trạng thái đăng nhập ở đâu?

Docker CLI thường dùng `~/.docker/config.json` (hoặc thư mục do `DOCKER_CONFIG` trỏ tới) để lưu Docker client configuration. Registry credentials có thể được xử lý bằng:

- **Credential helper/credential store** như helper OS hoặc registry-specific, nếu được cấu hình và hỗ trợ.
- **Inline auth entry** trong config (có thể ở dạng Base64 encoding), **không phải mã hóa bí mật**.
- Helper/token integration với cloud IAM và cơ chế authentication của nhà cung cấp.

`config.json` không phải file an toàn công khai; quyền đọc file này có thể cho phép sử dụng auth material. Không upload `~/.docker` thành CI artifact, không `cat config.json` vào logs, không mount toàn bộ Docker config vào container app và không commit file vào repository.

### 5.3. Tách Docker client configuration theo job

Trong CI runner dùng chung, mặc định login có thể ghi credential vào home directory được các jobs sau sử dụng. Cách quản trị tốt là dùng **ephemeral runner** hoặc một thư mục Docker config riêng dành cho publishing job:

```bash
# POSIX shell, chỉ chạy trong job/host được phép.
umask 077
CI_DOCKER_CONFIG="$(mktemp -d)"
export DOCKER_CONFIG="$CI_DOCKER_CONFIG"

set +x
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin

# Chỉ sau khi push/pull cần thiết đã hoàn tất:
docker logout registry.example.com
unset REGISTRY_TOKEN

# Với một thư mục config mới tạo có thể chỉ có config.json,
# xác nhận nội dung thư mục trước khi xóa dọn nó theo runner policy.
```

Các lệnh minh họa có thể làm đăng nhập thật nếu bạn cấp variables thật; **không chạy trong môi trường production nếu chưa có quyền**. Dùng `docker logout` để xóa entry từ Docker client config **không tương đương revoke token ở registry/IAM**. Thư mục Docker config tạm phải được runner/job cleanup an toàn, không chia sẻ sang PR jobs; nếu dùng credential helper, review nơi helper lưu data và cleanup của nó.

Nếu chưa có registry token, **không tự thay thế bằng password tài khoản admin** chỉ vì login thất bại. Cần xem scope/TTL/issuer của identity trong CI.

### 5.4. Docker CLI credentials và Docker daemon access là hai quyền khác nhau

`docker login` cung cấp xác thực để client/builder truy cập registry. Nó **không cấp** quyền quản trị Docker daemon theo nghĩa mở `/var/run/docker.sock`.

Ngược lại, tài khoản có quyền truy cập Docker daemon socket (đặc biệt rootful daemon) có khả năng tạo privileged containers, mount host paths, inspect runtime, điều khiển images và nhiều thao tác nhạy cảm. Việc token registry chỉ có `pull` không giúp bảo vệ host nếu runner được phép gọi Docker daemon đầy quyền và nhận mã từ PR không tin cậy.

Vì vậy pipeline isolation phải kiểm soát **cả Docker/BuildKit engine privileges** và registry token privileges:

- Tránh bind host Docker socket vào container chạy code PR untrusted.
- Sử dụng runner/job isolation, ephemeral builders và admission/policy khi phù hợp.
- Bảo vệ Docker context và API endpoints.
- Đừng nhầm rootless Docker với việc một user có quyền toàn bộ workspace/registry; đánh giá đúng threat model.
- Với remote Docker daemon/Buildx builder, kiểm soát ai có quyền kết nối và ai vận hành builder đó.

### 5.5. Credential expiry, logout, revoke và audit khác nhau

| Hành động | Tác dụng | Không tự bảo đảm |
| --- | --- | --- |
| `docker logout` | Xóa auth entry khỏi Docker client config theo cơ chế CLI/helper | Token bị vô hiệu hóa tại registry/IAM |
| Xóa `DOCKER_CONFIG` tạm | Giảm credential state tồn tại trên runner (theo cleanup policy) | Token không tồn tại trong logs/backup đã lộ |
| Token TTL ngắn | Giới hạn thời gian có thể lạm dụng | Token không thể bị dùng trong thời gian còn hiệu lực |
| Revoke/rotate ở IdP/registry | Vô hiệu hóa hoặc thay token theo provider semantics | Image độc hại đã push sẽ tự biến mất |
| Audit login/push/delete | Truy vết ai làm gì, repo và thời điểm | Phòng ngừa tuyệt đối các hành động sai |
| Immutable tags + signing policy | Giảm nguy cơ silently overwrite release | Không thể có malicious artifacts từ trusted but compromised job |

Không dùng “đã logout” làm kết luận duy nhất khi incident xảy ra. Nếu token bị lộ, phải **revoke ở nguồn cấp, đánh giá artifacts/registry actions và xử lý hậu quả**.

## 6. BuildKit secrets: cấp cho đúng một bước `RUN` thay vì đóng vào image

### 6.1. Vì sao `ARG`/`ENV` không nên mang secret?

Một Dockerfile dễ gặp:

```dockerfile
# KHÔNG DÙNG ĐỂ CHUYỂN TOKEN THẬT.
FROM alpine:3.21
ARG PRIVATE_TOKEN
ENV PRIVATE_TOKEN=$PRIVATE_TOKEN
RUN echo "Install private deps using token..."
```

Vấn đề:

- `ARG`/`ENV` có semantics build metadata khác nhau và **không được thiết kế cho secrets**; `ENV` còn trở thành image runtime environment nếu vẫn tồn tại trong final image.
- Values có thể xuất hiện trong image config/history, CI build logs, provenance/attestations hoặc quá trình debug.
- `RUN` command/script có thể vô tình in credentials, ghi cache hoặc artifacts.
- Một `RUN unset PRIVATE_TOKEN` ở layer sau không hoàn tác dữ liệu metadata/layers trước đó.

Dockerfile `ARG` phù hợp với **tham số không nhạy cảm** như `BUILD_PROFILE` hoặc `VERSION`. Build-time secrets nên dùng cơ chế BuildKit secret mounts hoặc SSH mounts.

### 6.2. `RUN --mount=type=secret` có vòng đời ngắn

Dockerfile frontend hỗ trợ:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token \
    && printf 'artifact\n' > /artifact.txt
```

Ở lệnh này:

1. BuildKit nhận secret có ID `build_token` từ build invocation/secret provider.
2. Secret hiện tại target mặc định `/run/secrets/build_token` **trong đúng RUN step**, không phải một `COPY` vào image layer.
3. `required=true` khiến bước build lỗi nếu secret không được cung cấp theo semantics của frontend.
4. Khi `RUN` kết thúc, mount không trở thành file trong image stage sau đó hoặc final image **nếu Dockerfile không cố tình chép secret ra chỗ khác**.
5. Output `artifact.txt` được tạo từ một chuỗi public; secret chỉ được kiểm tra tồn tại, không được đọc ra stdout hoặc lưu vào artifact.

**Cảnh báo:** Một lệnh trong `RUN` có thể cố tình `cp /run/secrets/build_token /artifact.txt` hoặc gửi token ra ngoài network. Secret mount **không bảo vệ chống chính mã đang được cấp secret**. Vì vậy chỉ mount khi Dockerfile/build scripts/dependencies đã được review và job thuộc trust boundary thích hợp.

### 6.3. Cấp secret từ file trên client/CI runner

Ví dụ cú pháp:

```bash
docker build \
  --progress=plain \
  --secret id=build_token,src=./lab-token.txt \
  -t local/secret-mount-demo:1 \
  .
```

`./lab-token.txt` là file giả lập phải được tạo **trước trong lab**, không phải file tồn tại mặc định. `--secret` chuyển dữ liệu secret qua cơ chế BuildKit thay vì package nó như một path của build context. Điều này đặc biệt quan trọng khi `.dockerignore` loại file secret khỏi context: **file bị ignore có thể vẫn được cấp có chủ đích qua secret mount** nếu CLI có quyền đọc file đó.

Không dùng `--secret` trên classic builder không hỗ trợ; kiểm tra Docker Engine/Buildx/Dockerfile frontend version. CI có thể cấp secret qua secret provider hoặc môi trường, nhưng scope và leak risk của chính CI environment vẫn cần quản trị.

### 6.4. Cấp secret từ environment variable

Với Docker CLI/Buildx version hỗ trợ, có thể chỉ định:

```bash
# CI inject BUILD_TOKEN qua secret manager; không echo token ra logs.
# Ví dụ ở đây sử dụng biến BUILD_TOKEN, không phải giá trị thật.
docker buildx build \
  --secret id=build_token,env=BUILD_TOKEN \
  -t local/secret-mount-demo:env \
  --load \
  .
```

`env=BUILD_TOKEN` yêu cầu lấy nội dung từ biến môi trường của **client/build invocation**, không khiến `ENV BUILD_TOKEN` xuất hiện trong Dockerfile/final image. Khi dùng `--load`, builder driver/format và platform hỗ trợ có thể khác nhau. Trên CI, một số tools còn dùng secrets provider riêng để tránh đưa value vào environment lâu hơn cần thiết.

Nếu dùng cú pháp shorthand `--secret id=NAME`, nguồn biến/file mặc định có thể khác theo CLI version. Để giảm nhập nhằng, **khai báo rõ `src=...` hoặc `env=...`** trong workflow được kiểm chứng.

### 6.5. Đặt secret mount đúng target, UID/GID và mode

Một số công cụ muốn đọc config tại đường dẫn cố định, ví dụ npm đọc `.npmrc`. Với BuildKit frontend hỗ trợ:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY src/ ./src/
RUN npm run build
```

Đây là **đoạn minh họa** cho repo thật có `package-lock.json`/`src` và script `build`; không tự chạy nếu các file ấy không tồn tại. File `npmrc` do CI cấp cần chứa credentials với scope read-only của private packages, không dùng npm publish/admin token.

Quan trọng:

- Nếu bước `npm ci` chạy dưới user non-root, `/root/.npmrc` thường không đọc được. Có thể mount tại user home riêng, thiết lập `uid`/`gid`/`mode` đúng mức hỗ trợ của frontend, hoặc chạy bước install bằng build user có quyền rồi đặt final runtime user non-root.
- **Không** `chmod 777` secret mount hay `COPY` nó sang working directory.
- Package lifecycle scripts được chạy trong `npm ci` **có thể đọc secret mount** vì cùng RUN step. Chỉ dùng với trusted dependencies, lockfile/registry policy và phân quyền scoped.
- Không ghi token vào npm logs/cache hoặc output artifacts; verify package manager behavior và redaction.
- `.npmrc` của developer có thể chứa token; tránh copy vô tình vào context/image qua `COPY . .`.

Một mẫu khác là Maven settings mount chỉ tại bước dependency fetch, không copy settings.xml vào final runtime image.

### 6.6. Secrets cho từng step, không chỉ từng Dockerfile

Xét Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN echo "Compile source without credentials"

RUN --mount=type=secret,id=private_repo_token,required=true \
    test -r /run/secrets/private_repo_token \
    && echo "Private credential is available for this step"

RUN echo "Package artifact after secret mount has ended"
```

Chỉ bước `RUN` thứ hai nhìn thấy secret mount. Nhưng code ở bước đó vẫn có thể truy cập dữ liệu mạng/đầu ra theo policy, vì vậy cần hạn chế cả **script/dependency được thực thi** trong bước dùng secret.

Không cấp token “đọc toàn registry” chỉ vì một bước cần download đúng một module. Nếu package registry hỗ trợ fine-grained token, cấp read-only đúng package/project; token registry image push tách riêng với package token.

### 6.7. Secret mount và reproducibility/cache key

BuildKit thường **không dùng nội dung secret làm thành phần cache key**. Điều này có lợi vì tránh coi secret content như build input public, nhưng cũng có hệ quả:

- Thay token mà các inputs công khai không đổi có thể vẫn cache-hit bước download.
- Nếu nội dung dependency private thay đổi sau cùng một mutable URL/tag, output có thể cũ dù token mới cho phép lấy bản khác.
- Cần pin dependency version/content digest/lockfile và xác nhận provenance.
- Khi thực sự cần invalidate cache vì thay đổi nguồn phụ thuộc, dùng **non-secret** cache-bust value/version hoặc rebuild chính xác stage theo policy; không đưa token vào `ARG CACHEBUST`.
- Không kết luận một bước đã thực sự dùng token mới chỉ vì build pass nếu nó được cache-hit; muốn test credential availability, dùng lab có `--no-cache` có kiểm soát.

Bí mật được giữ khỏi cache key **không có nghĩa** cache outputs tự an toàn. Nếu script chép token vào artifact, cache layer vẫn có thể chứa bí mật; phải review output/behavior của RUN step.

## 7. SSH, private Git context và sự khác nhau giữa ba loại auth

### 7.1. `RUN --mount=type=ssh` cấp SSH agent cho một RUN step

Ví dụ BuildKit:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

# Ví dụ lược giản: image thực phải có openssh/git và known_hosts đã xác minh.
RUN --mount=type=ssh,required=true \
    echo "SSH agent would be available to trusted fetch command here"
```

Với lệnh build được cho phép:

```bash
docker buildx build \
  --ssh default \
  -t local/ssh-build-example \
  .
```

`--ssh` thường forward một SSH agent socket/identity vào **RUN step cần thiết**; khác với việc `COPY ~/.ssh/id_ed25519` vào image. Tùy Buildx/frontend, `--ssh default` dựa vào SSH agent local (`SSH_AUTH_SOCK`) hoặc một provider đã cấu hình.

**Không dùng mẫu tối giản để clone thật** vì nó chưa cài Git/OpenSSH, chưa có `known_hosts`/server host-key verification và chưa chỉ định repository. Với workflow thật:

- Chỉ forward agent chứa identity đọc-only repo cần thiết.
- Kiểm tra remote host key qua `known_hosts` được quản trị; không đặt `StrictHostKeyChecking=no` để vượt cảnh báo.
- Không cấp agent có quyền publish/admin hoặc private key host cho untrusted build steps.
- Không copy private key vào image, build context hay `RUN` output.
- Nếu private repo cung cấp token HTTPS read-only, cân nhắc secret mount phù hợp; không nhất thiết phải dùng SSH.

### 7.2. Private Git build context khác lệnh Git chạy trong `RUN`

Hai tình huống:

1. **Builder cần fetch Git repository làm build context:** Fetch diễn ra *trước* Dockerfile RUN, nên secret mounts trong một RUN không giải quyết trực tiếp credentials của Git context fetch.
2. **Dockerfile RUN tự gọi `git clone` private dependency:** Auth cần có trong **RUN step** đó, có thể dùng `--mount=type=ssh` hoặc `--mount=type=secret`.

BuildKit có các cơ chế secret IDs dành cho Git HTTP authentication của **remote contexts** như `GIT_AUTH_TOKEN`/`GIT_AUTH_HEADER` trong workflows/version hỗ trợ. Khai báo theo tài liệu phiên bản và host policy; đừng để remote Git URL có token trong query string, có thể lộ qua build logs, caches hoặc process metadata.

### 7.3. Registry login khác BuildKit secret và runtime secret

| Cơ chế | Giai đoạn dùng | Đối tượng phục vụ | Có tự nằm trong final image? |
| --- | --- | --- | --- |
| `docker login`/registry credentials | Pull base, push result/cache, build context auth tùy provider | Docker client/builder/registry authorization | Không mặc định, nhưng có thể rò do config/mount sai |
| `RUN --mount=type=secret` | Một BuildKit RUN step | Download private package, config tạm | Không mặc định nếu script không chép bí mật |
| `RUN --mount=type=ssh` | Một BuildKit RUN step | Git/SSH access qua agent | Không mặc định nếu script không ghi key/token |
| Swarm/Compose/runtime secret | Khi ứng dụng/container chạy | DB/API credentials, TLS material | Không nên bake vào image |
| Signing identity/key | Release signing/attestation stage | Xác thực nguồn gốc artifact | Không thuộc ứng dụng runtime |

**Tuyệt đối không** dùng production DB password để thay cho Docker registry pull token, hoặc dùng credential có quyền push registry để cấp cho container đang phục vụ HTTP.

### 7.4. Credential có thể đi qua remote builders

Một Docker client có thể nói chuyện với Buildx builder trên host khác. Khi cấp registry auth hoặc BuildKit secret, **builder là một trust boundary riêng**:

- Ai vận hành builder, ai có quyền root/inspect tiến trình/cache trên builder?
- Network transport giữa client và builder có xác thực/mã hóa phù hợp không?
- Có cô lập build jobs/tenants và không dùng builder shared cho untrusted code cùng secrets?
- Secret/session có được cấp đúng build invocation và lifetime không?
- Cache outputs có được export sang repository/bucket mà user khác đọc được không?
- Logs/attestations/telemetry có leak token hoặc private URLs không?

Không nghĩ “secret không nằm trong final image” đồng nghĩa hoàn toàn không ai vận hành remote builder có thể thấy nó trong **khoảng RUN đang xử lý**. Chọn builder tin cậy, giảm quyền và dùng short-lived credentials.

## 8. Những nguồn lộ bí mật sau build: layers, cache, attestation và logs

### 8.1. Xóa file ở layer sau không xóa layer trước

Ví dụ **cấm sử dụng với secret thật**:

```dockerfile
FROM alpine:3.21
COPY credentials.txt /root/credentials.txt
RUN rm /root/credentials.txt
```

Mặc dù container ở final filesystem có thể không thấy `/root/credentials.txt`, dữ liệu đã nằm trong layer của instruction `COPY`. Một người có quyền pull/inspect image layers có thể truy lại. Điều tương tự có thể xảy ra khi secret xuất hiện trong build outputs rồi bị xóa ở stage khác nhưng layer/cache cũ vẫn còn.

Cần **không tạo layer chứa secret từ đầu**, thay vì giả định cleanup phía sau đủ.

### 8.2. Multi-stage không tự miễn nhiễm với leak

Multi-stage build giúp final image chứa đúng runtime artifact thay vì toàn bộ toolchain. Tuy nhiên:

- Một build stage bị lộ secret qua `COPY/ARG/RUN` vẫn có thể để lại dấu vết ở build cache, exported cache hoặc logs.
- Nếu final stage `COPY --from=build /work .` quá rộng, có thể vô tình copy file credential vào runtime image.
- Build cache export mode/driver khác nhau có thể bao gồm nhiều intermediate records hơn người học tưởng; phải review sharing policy.
- Một private dependency có thể chứa dữ liệu nhạy cảm dù không phải credential; artifact publishing policy cần kiểm soát.
- Chỉ có `USER nonroot` ở final image không sửa được việc token đã bị bake vào image layer trước đó.

Quy tắc: **giữ secret ngoài layers trong tất cả stages**, chỉ mount khi cần, kiểm tra artifact paths và không export cache sang repo có quyền đọc không tương xứng.

### 8.3. Registry-backed build cache cũng cần RBAC riêng

Ví dụ **cú pháp Buildx định hướng**:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/api-buildcache:main \
  --cache-to type=registry,ref=registry.example.com/team/api-buildcache:main,mode=max \
  -t registry.example.com/team/api:RELEASE_TAG \
  --push \
  .
```

Lệnh không chạy nguyên văn vì registry/name/tag là placeholders. Cần hiểu:

- `--cache-from` đòi quyền **pull** trên cache repository.
- `--cache-to` đòi quyền **push** trên cache repository và builder/driver có support.
- `--push` đòi quyền trên image repository đích, có thể khác cache repo.
- `mode=max` có thể export nhiều intermediate build records; **không dùng mặc định với private build artifacts hoặc stage có rủi ro** khi chưa review.
- PR untrusted chỉ nên đọc cache được tin cậy khi policy cho phép; không để PR overwrite cache dùng bởi protected release.
- Release cache cần retention/immutability hoặc integrity controls phù hợp để giảm cache poisoning.

Dù BuildKit secret mount không được lưu mặc định trong layer, **output từ lệnh sử dụng secret vẫn có thể mang dữ liệu riêng tư**; cache repository phải được coi là artifact store cần quản trị.

### 8.4. Build provenance, SBOM và image history không phải nơi chứa token

Khi dùng BuildKit/Buildx, image builds có thể tạo provenance attestations/SBOM hoặc ghi build metadata. Cần:

- Không truyền secrets qua `ARG`/`ENV` để tránh xuất hiện trong những nơi có thể ghi thông tin build.
- Dùng secret mount/SSH agent và chỉ ghi metadata **không nhạy cảm**.
- Kiểm tra tính riêng tư của repo/registry và retention của attestations.
- Pin Git commit, base image digest, dependency lockfiles và image digest phát hành.
- Không in token, private Git URLs có credentials hoặc secret mount contents trong logs.
- Nếu muốn chứng minh không lộ secret, cần kiểm tra image config/history/layers và artifact/supply-chain scanning với giới hạn quan sát; **một lệnh grep không thể chứng minh tuyệt đối không có bí mật nào**.

### 8.5. Masking, redaction và logging policies

CI có thể mask những giá trị đã đăng ký như secrets, nhưng có những tình huống mask không đủ:

- Token được encode, split hoặc transform rồi log.
- Một custom script gửi token qua HTTP trước khi CI mask.
- Bước debug bật `set -x` và in shell-expanded variables.
- Dockerfile `RUN cat /run/secrets/...` làm dữ liệu xuất hiện trong build logs.
- Package manager hoặc tool bên ngoài in full URL chứa credentials.
- Artifact uploads/coverage reports chứa files từ workspace/build context.

Cần kết hợp controls: secret injection tối thiểu, trusted code, disabled tracing tại step nhạy cảm, output redaction, CI log access/retention và DLP/security scanning nếu chính sách yêu cầu.

### 8.6. Kiểm tra một artifact là chuỗi các chứng cứ, không phải phép đo đơn

Một release review có thể kiểm tra:

1. Image digest/manifest và source revision từ job được bảo vệ.
2. Dockerfile không dùng `ARG/ENV/COPY` để đưa credential vào image.
3. Secret mounts chỉ hiện ở RUN steps cần auth; không copy ra output.
4. Image config/history không có plaintext token hay private values dễ thấy.
5. No unexpected files/layers trong final runtime image.
6. External cache export và provenance không rò build secrets.
7. Logs và artifacts đã redact/giới hạn quyền.
8. Registry repo, image visibility, signatures/attestations và pull/push audit.
9. Kiểm thử runtime với pull-only/deploy identity không cần build credentials.
10. Token expiry, revocation và secrets rotation có chứng cứ.

Sự thật kỹ thuật quan trọng: **secrets ở BuildKit mount không phải lớp phòng vệ nếu process được cấp chúng bị tấn công**. Việc xác minh phải xem cả source code/build steps/dependency trust, không chỉ Dockerfile syntax.

## 9. Lab an toàn với dummy build secret: token có xuất hiện trong image không?

Lab này không login registry thật và không cần private dependencies. Nó giúp kiểm chứng rằng **secret mount có thể được cấp vào một RUN step nhưng không trở thành file runtime** nếu build script không cố tình lưu lại bí mật. Đồng thời, một negative test cho thấy `required=true` ngăn build thiếu secret.

### 9.1. Điều kiện và giới hạn

- Docker Engine/BuildKit có hỗ trợ Dockerfile `RUN --mount=type=secret`; có quyền build image trong môi trường lab.
- Image `alpine:3.21` đã có hoặc có thể pull từ registry được cho phép.
- Dùng **thư mục mới** để tránh ghi đè file có sẵn; chọn tên khác nếu `ci-secret-lab` đã tồn tại.
- Secret trong lab là **chuỗi dummy không có giá trị xác thực**, không dùng production token, private key hoặc mật khẩu thật.
- Không chạy trên runner dùng chung hoặc builder không đáng tin nếu chưa có quyền.
- Không mount Docker socket vào build stage, không dùng privileged container, không có external push hoặc token rotation.
- Đối với `docker buildx build` với driver không tự load image vào local store, cần tùy chọn output phù hợp; lab sử dụng `docker build` thông thường để giảm phụ thuộc.

### 9.2. Tạo thư mục và một dummy token có mode hạn chế

POSIX shell trên host lab:

```bash
mkdir ci-secret-lab
cd ci-secret-lab

umask 077
printf 'DUMMY_TOKEN_FOR_LEARNING_ONLY_2026\n' > .lab-build-token
```

Vì `umask 077`, file mới thường chỉ có quyền đọc/ghi cho owner. Nếu command `mkdir` không thành công do thư mục đã tồn tại, **không tiếp tục các lệnh ghi đè**; chuyển sang tên khác rồi thực hiện trong thư mục mới.

Đây chỉ là **test file**, không cần đăng ký ở registry hoặc cloud IAM. Nó sẽ được cấp qua BuildKit secret input, không được đưa vào Docker build context.

### 9.3. Tạo `.dockerignore`

```dockerignore
.lab-build-token
.env
.env.*
*.pem
*.key
.git
```

Ý định: file dummy bị loại khỏi **local build context**. Nhưng khi người học chủ động cấp `--secret id=lab_token,src=./.lab-build-token`, BuildKit có thể dùng nội dung đó làm temporary secret mount. Đây là hai kênh khác nhau: **build context** và **secret session input**.

### 9.4. Dockerfile có hai stages và một secret mount

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
WORKDIR /work

RUN --mount=type=secret,id=lab_token,required=true \
    test -s /run/secrets/lab_token \
    && printf 'artifact created in trusted build step\n' > /work/result.txt

FROM alpine:3.21 AS runtime
COPY --from=build /work/result.txt /app/result.txt
USER 10001:10001
CMD ["cat", "/app/result.txt"]
```

Giải thích:

- `RUN` sẽ **thất bại nếu thiếu secret** vì `required=true`.
- `test -s` chỉ kiểm tra file secret có tồn tại và không rỗng. Nó **không in token** vào logs và không sao chép token vào output.
- Artifact `/work/result.txt` chỉ chứa một dòng public. Final stage chỉ copy artifact, không copy `/run/secrets/*`.
- `USER 10001:10001` đặt default non-root cho lệnh runtime; Alpine không cần tên user để chạy `cat` với numeric UID.
- Lab không thêm SSH credentials, private registry access hay network egress vào RUN step.
- Secret mount là bằng chứng về **cơ chế trao bí mật**; nó không tự chứng nhận mọi Dockerfile khác cũng an toàn.

### 9.5. Build khi đã cấp dummy secret

```bash
docker build \
  --progress=plain \
  --secret id=lab_token,src=./.lab-build-token \
  -t local/ci-secret-lab:1 \
  .

docker run --rm local/ci-secret-lab:1
```

Output ứng dụng mong đợi:

```text
artifact created in trusted build step
```

Không có dòng nào chứa nội dung `DUMMY_TOKEN_FOR_LEARNING_ONLY_2026` trong output dự kiến. Nếu build lỗi vì Dockerfile frontend/BuildKit support, hãy kiểm tra `docker version`, Dockerfile syntax và BuildKit settings; **không đổi thành `ARG TOKEN` để làm “bài test đi qua”**.

### 9.6. Negative test: không cấp secret

Sau lần build thành công, thử lần build **không cung cấp `--secret`**:

```bash
# --no-cache chỉ được dùng để chắc chắn bước RUN được thực hiện
# trong negative test này, không phải phương pháp xử lý mọi lỗi.
docker build \
  --no-cache \
  --progress=plain \
  -t local/ci-secret-lab:negative \
  .
```

Kỳ vọng build **thất bại tại RUN cần secret** với lỗi liên quan required secret not found, và tag `local/ci-secret-lab:negative` không đại diện cho image thành công từ lần thử này. Kết quả cụ thể phụ thuộc BuildKit version. Một failure đúng yêu cầu là **PASS của negative security test**, không phải lỗi cần dùng privileged để vượt qua.

Nếu build bất ngờ thành công, kiểm tra xem có thực sự đang dùng Dockerfile vừa tạo, BuildKit frontend có hỗ trợ `required=true` hay source secret được inject ngầm bởi CI/secret provider không. Không gắn PASS chỉ vì lệnh trả mã 0 khi kỳ vọng lệnh phải bị từ chối.

### 9.7. Kiểm tra final image và runtime view

```bash
docker image inspect --format \
  'user={{.Config.User}} image_id={{.Id}}' \
  local/ci-secret-lab:1

docker image history --no-trunc local/ci-secret-lab:1

docker run --rm --entrypoint sh \
  local/ci-secret-lab:1 \
  -c 'test ! -e /run/secrets/lab_token && echo "PASS: build secret not mounted at runtime"'
```

Kỳ vọng:

- Image có default UID `10001:10001`.
- `docker image history` không in **giá trị** dummy token, dù có thể thấy Dockerfile RUN instruction và secret **ID**.
- Runtime image không có secret mount `/run/secrets/lab_token`.
- Final artifact `/app/result.txt` có dòng public.

**Giới hạn phép kiểm:** Một lệnh `test ! -e` và `docker history` không chứng minh tuyệt đối toàn bộ image/cache/attestations/logs không chứa secret. Trong lab này, Dockerfile đã được viết để không copy secret nên kết quả giúp minh họa cơ chế; với ứng dụng thật vẫn cần review scripts/dependencies và kiểm soát output/caches.

### 9.8. Dọn lab không đụng tài nguyên người khác

Trong **đúng thư mục lab** đã tạo, sau khi không cần dummy file:

```bash
# Chỉ xóa dummy file do chính bạn tạo trong ci-secret-lab.
rm -f -- .lab-build-token
```

Lệnh xóa này không revoke bất kỳ credential thật nào, vì file chỉ là dummy. Image lab có thể tiếp tục tồn tại trong local Docker images/build cache; nếu cần gỡ thì chỉ gỡ image cụ thể sau khi xác nhận không workload khác dùng. **Không chạy `docker system prune -a --volumes` hoặc xóa rộng thư mục Docker Root Dir** chỉ để dọn lab.

### 9.9. Tiêu chí đánh giá lab

| Kiểm chứng | Kỳ vọng | Nếu khác thì sao? |
| --- | --- | --- |
| Build có `--secret` | Thành công | Xem BuildKit frontend, ID, file source và permissions |
| Build thiếu secret/`--no-cache` | Thất bại theo required=true | Xác nhận Dockerfile, cache/frontend, injection ngầm |
| Artifact runtime | Chỉ chứa chuỗi public | Sửa `RUN` để không chép secret vào output |
| `/run/secrets/lab_token` ở runtime | Không tồn tại | Kiểm tra mount do runtime khác cấp hoặc image bị sửa |
| `docker history` | Không có giá trị dummy token | Điều tra Dockerfile/logs/cache/metadata, không chỉ xóa layer sau |
| `.dockerignore` | Loại file dummy khỏi context | Kiểm tra đúng context root và Dockerfile-specific ignore rules |
| Quyền runtime | UID không phải root | Kiểm tra image `Config.User` và runtime overrides |

Kết luận kỹ thuật từ lab phải có **kết quả thực thi của người học trên môi trường được phép**. Output trong tài liệu chỉ là kỳ vọng dựa trên Dockerfile mẫu; worker không thực thi lab khi viết.

## 10. Thiết kế một pipeline CI/CD theo ranh giới tin cậy

### 10.1. Tách giai đoạn build/test/publish/deploy

```mermaid
flowchart LR
    PR["PR untrusted"] --> PRTest["Build & test\nno publish secret"]
    Main["Protected main\nreviewed commit"] --> CI["Test / scan"]
    CI --> Build["BuildKit image\nscoped private deps"]
    Build --> Release["Push team/api\nscoped write token"]
    Release --> Record["Digest + SBOM\nprovenance / signature"]
    Record --> Approval["Staging / prod gate"]
    Approval --> Deploy["Deploy immutable digest\npull-only identity"]
    ProdSecret["Runtime secret manager"] --> Deploy
```

**Một workflow file duy nhất không đồng nghĩa mọi jobs chung trust level.** Tách job triggers, job permissions, environments, service accounts, artifact promotion và approval cho từng chặng.

### 10.2. Bước PR: build/test không cần publishing credential

PR workflow nên:

- Chỉ nhận source commit của PR trong môi trường isolate.
- Không có production/staging registry push token, signing key hay cloud deploy credentials.
- Nếu cần private base image cho tests, dùng phương án broker/isolate đã review để không cho PR code đọc token có quyền rộng; có thể dùng prebuilt/sanitized base image trong trusted context.
- Không dùng privileged self-hosted runner có Docker socket và secrets của production cho untrusted PR.
- Đảm bảo checkout, script/toolchain dependencies và GitHub/CI Actions versions được quản trị.
- Không coi một “PR build green” là artifact được phép deploy.

### 10.3. Bước publish: chỉ chạy từ protected branch/tag

Job publish phải kiểm tra:

- Trigger là merged commit hoặc release tag được kiểm soát bởi branch protection/rulesets.
- Workflow definition đã được review; không lấy job script hoặc workflow từ untrusted artifact mà không validation.
- CI identity có quyền push đúng image repository và cache repository, TTL ngắn.
- Private dependency token chỉ read-only và dùng trong BuildKit secret mount.
- Build/test/scan xác định rõ commit, Dockerfile, platform và dependencies.
- Tag gắn commit SHA/version immutable nếu có; **ghi digest trả về từ build/push**.
- Không push file debug, private assets hoặc secret-containing intermediate images.
- Signing/attestation step dùng identity được giới hạn riêng theo release policy.

### 10.4. Ví dụ workflow GitHub Actions cho GHCR: publish từ main

Ví dụ sau dùng **`GITHUB_TOKEN` do GitHub Actions cấp tự động**, không dùng registry admin PAT dài hạn. Nó giả định repository có Dockerfile hợp lệ và đã bật quyền publish packages phù hợp. Các version action minh họa; production nên **pin actions bằng commit SHA đã duyệt**, review nguồn và cập nhật theo policy.

```yaml
name: Build reviewed commit image

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  publish:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v4

      - name: Normalize image repository
        shell: bash
        run: echo "IMAGE=ghcr.io/${GITHUB_REPOSITORY,,}" >> "$GITHUB_ENV"

      - uses: docker/setup-buildx-action@v3

      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          tags: ${{ env.IMAGE }}:${{ github.sha }}
```

Diễn giải:

- Job **chỉ nhận sự kiện push vào main**, không chạy publishing credentials với PR trigger trực tiếp. Điều kiện quan trọng là main phải được bảo vệ khỏi commit chưa review.
- Workflow mặc định `contents: read`, chỉ job `publish` được cấp `packages: write` ngoài quyền đọc source.
- `GITHUB_TOKEN` có vòng đời gắn workflow/job và quyền theo GitHub permissions; nó **không mặc nhiên hẹp đến đúng một image name trên mọi tổ chức**. GHCR package/repository visibility và permissions vẫn phải được kiểm tra, có thể cần policy hẹp hơn ở namespace/organization.
- Ghép image name dạng lowercase bằng Bash vì OCI registry names thường cần lowercase. Ví dụ này dành cho GitHub-hosted Bash runner; môi trường khác cần normalize theo shell tương ứng.
- Tag `github.sha` gắn với commit nhưng vẫn là **tag mutable nếu registry cho ghi đè**; ghi digest thực tế do Buildx push trả về cho release ledger.
- Nếu Dockerfile cần private package, phải **bổ sung BuildKit secret input riêng** với read-only credential, không thay bằng `ARG PRIVATE_TOKEN`. Ví dụ này không truyền build-time secret.
- Pipeline production cần tests/scans trước publish và kiểm soát concurrency/release approvals; đây là **mẫu tập trung vào cấp quyền registry**, không phải complete supply-chain policy.

**Lưu ý bảo mật GitHub Actions:** Những đoạn biểu thức `${{ ... }}` trong nguồn ví dụ khi được tạo ra dưới dạng Markdown thực tế là biểu thức GitHub Actions. Secrets không được đưa vào PR untrusted chỉ bằng việc thêm chúng vào file YAML; phải xét đúng loại event và GitHub trust boundary, đặc biệt `pull_request_target`.

### 10.5. Nếu cần private package token trong protected publish job

Một cách Buildx trực tiếp từ CI (dùng một môi trường đã inject token):

```bash
# Chỉ trong trusted publishing job; CI cấp biến PRIVATE_PKG_READ_TOKEN.
set +x
docker buildx build \
  --secret id=private_pkg_token,env=PRIVATE_PKG_READ_TOKEN \
  --tag registry.example.com/team/api:RELEASE_TAG \
  --push \
  .
```

Dockerfile dùng:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=private_pkg_token,required=true \
    test -s /run/secrets/private_pkg_token
```

Các đoạn này là **skeleton**; không tự thực hiện download package hay push hoàn chỉnh, và image/reference/token là placeholders. Trong workflow thật, bổ sung bước download từ repository đúng quyền read-only, kiểm soát artifact output và kiểm chứng không ghi token vào layer/cache/logs.

Đối với GitHub Actions, có thể dùng cơ chế `secrets`/`secret-envs`/`secret-files` của Buildx action tùy phiên bản và nội dung nguồn; đảm bảo secret IDs khớp Dockerfile mount và input chỉ được truyền trong **trusted job**.

### 10.6. OIDC federation: giảm nhu cầu token dài hạn

Một số registry/cloud providers hỗ trợ GitHub Actions/GitLab/other CI runner lấy **short-lived registry credentials** bằng OIDC workload identity. Quy trình khái niệm:

1. CI job được chạy trên branch/environment đã được tin cậy.
2. CI phát hành OIDC token mô tả job identity/claims.
3. Cloud IdP hoặc credential broker xác minh issuer, audience và claims (repo, ref, environment, workflow).
4. Broker cấp short-lived access token chỉ có pull/push trên repository đã chọn.
5. CI dùng token này để login/push, sau đó token hết hạn hoặc được revoke khi cần.
6. Audit gắn credential với run ID/source revision, không gắn với tài khoản người dùng cá nhân.

OIDC token **không phải registry password phổ dụng**; cần cấu hình trust ở cloud/registry và đổi lấy credential qua bước được provider hỗ trợ. Chỉ cấp CI permission `id-token: write` cho **job thực sự cần OIDC**, không mở mặc định cho mọi job.

### 10.7. Release ledger và digest của artifact

Sau publish, ghi:

```text
source_commit: <COMMIT_SHA>
image_repository: registry.example.com/team/api
release_tag: <IMMUTABLE_VERSION_OR_SHA>
registry_digest: sha256:<ACTUAL_MANIFEST_OR_INDEX_DIGEST>
target_platforms: linux/amd64,linux/arm64
build_pipeline_run: <CI_RUN_ID>
tests: <PASSED_RESULT_REFERENCE>
sbom/provenance: <APPROVED_REFERENCE>
approver: <RELEASE_OWNER_OR_POLICY>
```

Dữ liệu ở bảng trên là placeholders. Registry **manifest/index digest** là định danh content-addressed được phân phối; `docker image inspect .Id` thường là **image config digest cục bộ** và không được tự đồng nhất với registry manifest digest. Với multi-platform images, phải hiểu digest của index/manifest phù hợp để pin artifacts cho các platforms.

Không publish production chỉ vì có tag `latest`; promotion nên dựa vào **digest/attestation của build đã được kiểm thử**.

## 11. Deployment: registry pull-only và runtime secrets riêng build secrets

### 11.1. Deploy job cần những quyền nào?

Một deployment với image đã build có thể chỉ cần:

- Quyền đọc release metadata/digest đã phê duyệt.
- Quyền điều khiển **môi trường triển khai** (Swarm manager, Docker host hoặc orchestrator API) theo RBAC được ủy quyền.
- Registry credential **pull-only** hoặc cơ chế image pull identity của node.
- Runtime secrets manager access cho **đúng workload** được deploy, không lấy build-time package token.
- Read-only observability/health/smoke-test permissions sau rollout.

**Phân tách:** Deploy API permission có thể rất mạnh đối với môi trường. Ngay cả khi registry token chỉ pull, một job có quyền Docker daemon production toàn phần vẫn cần review, approval và audit. Least privilege phải được áp dụng cho **cả deploy controller**, không chỉ registry.

### 11.2. Compose triển khai image đã phát hành, không build lại tùy ý

Mẫu Compose runtime:

```yaml
services:
  api:
    image: registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
    pull_policy: always
    restart: unless-stopped
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp
```

Đây là ví dụ minh họa, **không chạy nguyên văn**: digest placeholder chưa hợp lệ và ứng dụng có thể cần network, secrets, user, writable volume, ports hoặc healthcheck phù hợp. Ý chính:

- Source code/BuildKit token **không nằm trong runtime Compose spec**.
- Deploy bằng image digest đã được kiểm thử thay vì tag mutable.
- Host/node có quyền pull-only theo registry policy.
- Runtime permissions (non-root, mounts, security context) được kiểm chứng riêng.
- Thay image digest tạo yêu cầu rollout/recreate; `docker compose restart` không tự đổi image bytes.
- Compose `build:` nên vắng mặt trong deploy definition nếu kiến trúc yêu cầu chỉ dùng artifact đã phát hành; không cho production tự build lại.

### 11.3. Swarm service và truyền registry auth

Trong Swarm, manager định nghĩa service, workers có thể phải pull image trên từng Docker Engine. Một số workflow sử dụng:

```bash
# Chỉ minh họa, yêu cầu manager có quyền và registry auth phù hợp.
docker service create \
  --name api \
  --with-registry-auth \
  registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
```

`--with-registry-auth` có thể chuyển registry authentication material từ client sang Swarm để nodes đủ quyền pull image theo cơ chế Swarm; đây là **đường truyền credential vào cluster state/control plane**, không phải cờ vô hại. Với credential có quyền push hoặc admin, rủi ro lan rộng; nếu dùng phải là **pull-only scoped credential**, TTL/rotation và bảo mật manager state phù hợp. Đừng in tokens/stack env vào logs.

Một lựa chọn khác tùy hạ tầng là cấp image-pull identity trực tiếp cho từng node qua cơ chế registry/credential helper hoặc platform policy được hỗ trợ. Phải hiểu cách credential được giữ/luân chuyển và phiên bản Engine.

### 11.4. Runtime secrets không phải GitHub/CI build secrets

Ví dụ app cần một file mật khẩu database runtime:

- Tạo/rotate secret ở runtime secret manager hoặc Swarm secrets theo quy trình.
- Chỉ service có nhu cầu được mount secret.
- App process đọc file tại runtime, không ghi secrets ra stdout.
- Build pipeline **không** cần và không được nhận DB password production.
- Có plan rotation/restart rollout khi secret thay đổi.
- Không gửi runtime secrets qua `ARG` hoặc `COPY`.

Ví dụ khai báo Compose conceptual:

```yaml
services:
  api:
    image: registry.example.com/team/api:RELEASE_TAG
    secrets:
      - db_password

secrets:
  db_password:
    external: true
```

Cơ chế cấp secret external cụ thể **phụ thuộc Compose implementation/orchestrator**. Đây là bản khai báo mô hình, không tự tạo hay bảo vệ secret nếu nhà cung cấp chưa cấu hình. Không copy file plaintext production vào source để “làm Compose có secret”.

### 11.5. Production không cần biết token push đã dùng trong CI

Một pipeline chuẩn kết thúc với:

```text
Build step:
  read private deps with read-only build secret
  push artifact using scoped image-push credential
  record digest and provenance

Deploy step:
  verify approved digest
  pull artifact with pull-only identity
  load only runtime secrets
  rollout and smoke test
```

Nếu production container phải mang token push để ứng dụng khởi động, đó là tín hiệu thiết kế sai trừ khi ứng dụng thật sự là một **registry publisher** được phê duyệt và có chính sách riêng. Service HTTP thông thường không cần quyền publish images.

## 12. Runbook chẩn đoán: đăng nhập được nhưng pull/push/build vẫn thất bại

Một lỗi `unauthorized` hoặc `permission denied` không tự nói rõ credential sai, quyền repo sai hay secret bị mount sai. Bước đầu tiên là **xác định thao tác nào thất bại**: registry authentication, repository authorization, build-time download, image push, cache export hay deploy-time pull.

### 12.1. Ma trận lỗi phổ biến

| Triệu chứng | Nguồn lỗi có thể | Bằng chứng và cách xử lý đúng |
| --- | --- | --- |
| `docker login` thất bại | Token hết hạn, username sai, registry host/CA/proxy/network không phù hợp | Xác nhận issuer, audience, TTL, hostname/CA; không in token; xin scoped token đúng |
| `docker login` thành công nhưng `pull` bị từ chối | Có danh tính nhưng không có `pull` trên đúng repository/tag | Kiểm tra repository path và quyền pull, registry audit; không cấp admin |
| `pull` được nhưng `push` báo `denied: requested access to the resource is denied` | Pull-only token hoặc namespace/tag policy | Review push permission đúng repo, protected tags, quota và audit |
| `insufficient_scope` | Registry token thiếu action/repo scope | Xem repo/action thực tế của request và IAM policy; cấp tối thiểu scope còn thiếu |
| `403 Forbidden` sau khi đã xác thực | Có thể thiếu quyền ở repository/tag, organization policy chặn, hoặc provider dùng cơ chế từ chối khác | So provider-specific registry audit và scope; không tự kết luận chỉ từ HTTP code hoặc nâng thành admin |
| `401 Unauthorized` lúc request `/v2/` | Có thể là bước auth challenge bình thường hoặc thiếu auth sau challenge | Xem luồng authentication đầy đủ, không kết luận chỉ từ một status 401 |
| CI push vào `team/api` nhưng chỉ có quyền `team/web` | Repository name/tag sai | Đối chiếu fully qualified image reference và scope; không mở quyền namespace toàn tổ chức |
| Image push thành công nhưng cache export bị từ chối | Cache repo có auth riêng | Kiểm tra `--cache-to ref` và quyền push `team/api-buildcache` |
| `--cache-from` không dùng được | Cache repo pull bị chặn, manifest không tồn tại hoặc driver unsupported | Xác nhận quyền pull cache, cache tag/ref và Buildx driver |
| BuildKit báo `missing required secret` | `--secret` không truyền, secret ID sai hoặc source file không tồn tại | Đối chiếu `id=...` trong Dockerfile và CLI; kiểm tra existence/permissions của file dummy |
| `RUN` báo `permission denied` khi đọc secret mount | RUN user không có quyền đọc target, UID/GID/mode sai | Xem `USER` và `target/uid/gid/mode`; không chmod secret thành world-readable |
| `RUN npm ci` 401 dù secret mount tồn tại | Token sai scope/TTL, npm registry mapping, config path/home không khớp | Kiểm tra tool đang đọc config đúng user/path và token chỉ read-only đúng package |
| Git private fetch thất bại trước Dockerfile RUN | Credentials thuộc remote Git **context fetch**, không phải RUN mount | Cấu hình Git context auth/SSH theo BuildKit source provider |
| `RUN git clone` báo host key verification failed | Host key chưa trusted hoặc không đúng | Dùng known_hosts xác thực, không tắt `StrictHostKeyChecking` |
| Job PR không có secret | CI cố ý không cấp token cho untrusted event | Xây PR test không cần secrets hoặc dùng trusted broker, không tự chuyển sang privileged trigger |
| Login có hiệu lực ở host shell nhưng builder remote bị từ chối | Docker context/Buildx driver, credential forwarding, transport, registry CA khác | Kiểm tra selected builder, session auth, network policy và quyền builder |
| Registry push hết hạn giữa build dài | Credential TTL ngắn hơn window cần publish, token renew path thiếu | Refresh qua provider theo policy trước push, tách build và publish; không tăng TTL vô hạn |
| `docker history` thấy token | Secret đã xuất hiện trong command/ARG/ENV/layer metadata | Dừng publish, revoke, điều tra history/layers/cache/logs; rebuild sạch |
| Token không xuất hiện trong history nhưng image nghi có bí mật | Có thể nằm trong file/layer/output/attestation | Review layer/artifacts/cache/provenance; không coi history grep là bằng chứng đủ |
| Deploy fail khi workers pull image | Pull-only identity chưa tới đúng node, image digest/tag sai, registry/network error | Kiểm tra workers auth và image manifest/platform, Swarm auth transport nếu dùng |
| Release pipeline bị cache poisoning | Untrusted branch có quyền ghi cùng cache ref với protected build | Tách cache repo/refs/quyền, verify rebuild/artifact provenance và invalidate cache nghi ngờ |
| Build qua nhưng runtime fail do thiếu DB secret | Runtime secret manager/config không được cấp | Sửa deploy secrets, **không** bake DB token vào Dockerfile |
| Job có `DOCKER_CONFIG` riêng nhưng vẫn leak | Script log config, uploads home directory, shared credential helper hoặc retained runner state | Review artifact collection, helper, cleanup, runner isolation và log access |
| Token vừa revoke nhưng node vẫn pull được image | Node có image/cache local hoặc credential refresh/session tồn tại theo provider | Kiểm tra runtime pull path và registry audit; không dùng local cached image làm bằng chứng token còn hiệu lực |

### 12.2. Trình tự sáu bước tránh cấp quyền quá rộng

**Bước 1 — Xác định identity và trust level.** Đây là job PR, protected main, release hay deploy? Runner do ai vận hành? Docker context/Buildx builder nào được dùng? Có PR-supplied scripts không? **Không** bắt đầu bằng yêu cầu admin token.

**Bước 2 — Xác định thao tác và tài nguyên.** Ví dụ "push manifest vào `registry.example.com/team/api:COMMIT_SHA`" khác "pull base image `team/base@sha256:...`", và khác "push BuildKit cache `team/api-buildcache:main`". Ghi hostname/repository/action chính xác, **không ghi token**.

**Bước 3 — Kiểm tra token đã được phát hành đúng nơi chưa.** Secret store/credential broker có inject token tới đúng trusted job? Token còn hạn và đúng issuer/audience/repository scope không? Ghi run ID/policy ID, không log raw token hay decode JWT payload từ token thật vào ticket.

**Bước 4 — Kiểm tra cách token được chuyển.** Đối với registry: Docker login helper/config và credential session. Đối với BuildKit `RUN`: secret id, target, RUN user và source mode. Với remote Git context: credential fetch. Với runtime: node pull identity hoặc Swarm auth transport. **Không** sửa sai tầng.

**Bước 5 — Thử lại bằng quyền tối thiểu.** Sau khi sửa đúng scope/config, test thao tác **được phép** (ví dụ push vào test repo được duyệt), đồng thời kiểm chứng thao tác **không được phép** vẫn bị chặn theo policy. Không thử push/delete vào production repo chỉ để chứng minh token có quá nhiều quyền.

**Bước 6 — Ghi bằng chứng và phòng ngừa.** Lưu release/job IDs, action, repository, TTL/policy, builder identity, image digest, error reason, remediation và audit logs đã redaction. Không tiếp tục phát hành nếu có dấu hiệu credential đã bị lộ.

### 12.3. Không debug bằng cách bật in toàn bộ môi trường

Những lệnh/hành động cần tránh trên job có secrets:

```bash
# KHÔNG chạy trong job chứa credentials thật:
env
printenv
set -x
cat "$HOME/.docker/config.json"
cat /run/secrets/private_pkg_token
```

Đặc biệt, dòng cuối chỉ là **mẫu cấm**, không có file thực tế trong bài. Chỉ cần xác nhận đường dẫn secret tồn tại/quyền đúng bằng các phép test **không đọc nội dung ra logs**, rồi kiểm tra authorization qua thao tác được phép trên tài nguyên test.

Một cách ghi evidence tương đối an toàn (vẫn cần quyền xem Docker config và lọc output):

```bash
docker context show
docker version
docker buildx ls

# Hướng dẫn kiểm tra build frontend thay vì in token:
docker build --help
docker buildx build --help
```

Ngay cả Docker/CI metadata cũng có thể có tên tổ chức/repo nhạy cảm; chỉ chia sẻ theo phạm vi được ủy quyền. Không cung cấp toàn bộ `docker info`, registry policies hoặc build logs ra kênh công khai nếu chứa private endpoints.

### 12.4. Kiểm tra token đã đủ quyền mà không yêu cầu các quyền thừa

Ví dụ publish service image: token có `pull,push` đúng `team/api`, không có `delete`. Nếu registry provider yêu cầu quyền cụ thể như repository create, package write hay token exchange, cần điều chỉnh **theo tính năng thực của provider**. Không dùng admin role làm chuẩn so sánh cuối cùng.

Có thể xây policy tests với mock registry hoặc test repo:

- Positive: pull đúng repo và push một image lab tag mới theo CI test.
- Negative: token không push được sang repo khác.
- Negative: pull-only deploy identity không push được.
- Negative: PR job không có publishing secret.
- Negative: BuildKit RUN `required=true` thiếu secret sẽ fail.
- Positive: App runtime có runtime secret cần thiết, nhưng không có registry publishing credential.

Các negative tests phải được thực hiện **trong môi trường test được cấp phép**, không thử vượt authorization trên repository của đội khác.

## 13. Rotation, revocation, incident response và chính sách duy trì quyền tối thiểu

### 13.1. Vòng đời credential tốt

```mermaid
flowchart LR
    Request["Job bắt đầu\nidentity được xác thực"] --> Grant["Broker/registry cấp token\nrepo/action scope + TTL"]
    Grant --> Use["Một job/step tin cậy\npull/push hoặc build secret"]
    Use --> Verify["Ghi digest / audit\nkhông ghi token"]
    Verify --> Expire["Token hết hạn/revoke\nrunner cleanup"]
    Expire --> Review["Đối chiếu policy\nvà sử dụng thực tế"]
```

Đối với credentials dài hạn bắt buộc tồn tại (do giới hạn nhà cung cấp), cần service account riêng với rotation schedule, secret store, ownership, revocation plan và alert khi không dùng trong thời gian dài. Tránh PAT cá nhân có quyền trên nhiều projects và không có thời hạn hết hạn.

### 13.2. Token hết hạn ngắn nhưng pipeline chạy lâu

Nếu Docker build cần 40 phút còn token chỉ tồn tại 15 phút, cần phân biệt **token dùng lúc nào**:

- Build-time private dependency access cần credential còn hiệu lực khi fetch package.
- Registry push token chỉ cần còn hiệu lực lúc push/export cache.
- Remote builders/registry session có thể cần refresh riêng.
- Đặt bước mint token **gần thời điểm cần** hoặc dùng credential helper có cơ chế refresh được phê duyệt.
- Tách build/test khỏi publish để không giữ push token suốt toàn bộ thời gian test.
- Không nâng TTL lên vài tháng chỉ vì job lâu; tối ưu pipeline/broker flow phù hợp.

Thời lượng 15 phút/40 phút ở đây là ví dụ, không phải chuẩn tất cả IdP/registry.

### 13.3. Khi nghi token bị lộ, ưu tiên containment

Quy trình theo mức độ nghiêm trọng:

1. **Ngăn tiếp tục sử dụng:** revoke/disable compromised token hoặc credentials ở issuer/registry; nếu job đang chạy, stop hoặc isolate job theo incident policy.
2. **Giảm blast radius:** xem token có pull-only hay push/delete/admin, repos/scopes nào và thời gian còn hiệu lực.
3. **Bảo toàn evidence có kiểm soát:** CI run IDs, logs đã redact, registry access/push/delete audit, image manifests/digests, builder/cache artifacts.
4. **Kiểm tra integrity artifacts:** có image mới bị push, tag bị overwrite, cache bị đầu độc, signatures/attestations bất thường không?
5. **Khôi phục:** rotate credentials ở secret manager, rebuild artifacts từ trusted source/runner/builder, pin digest và redeploy nếu cần.
6. **Giải quyết nguyên nhân:** sửa pipeline trust separation, secret mount/ARG/ENV/COPY leak, log retention, repo RBAC, network isolation.
7. **Xác minh:** token cũ bị từ chối ở hệ thống cấp quyền theo policy; job mới chỉ dùng token mới đủ scope; releases đã được kiểm thử lại.
8. **Báo cáo:** timeline, impact, owner, audit trail, approvals và cải tiến kiểm soát.

Nếu credential đã nằm trong public image layer, xóa tag không bảo đảm những bản image/layer đã pull/cache ở nơi khác biến mất. Phải coi token đã lộ, **revoke ngay** và điều tra nơi artifact được phân phối.

### 13.4. Với build cache bị nghi không đáng tin

Nếu một PR untrusted được phép push cache cùng key/ref với release workflow, cache có thể không còn là đầu vào đáng tin. Biện pháp:

- Cách ly cache namespace/ref theo trust level; release chỉ import cache từ nguồn approved.
- Thu hẹp quyền push tới protected publishing identity.
- Khi phát hiện cache compromise, invalidate/rebuild từ trusted inputs và kiểm chứng artifact/signatures.
- Review provenance/attestations và source revision; không chỉ đổi một tag `cache:main` rồi tin hoàn toàn.
- Bảo vệ cache registry against unauthorized delete/overwrite theo provider policy.

Một build reproducible không chỉ cần khóa dependency: còn cần bảo vệ builder, cache, source checkout, toolchain và registry identity.

### 13.5. Audit: dấu hiệu quyền vượt mức cần thiết

Những câu hỏi nên hỏi định kỳ:

| Kiểm tra | Dấu hiệu rủi ro | Biện pháp |
| --- | --- | --- |
| Token dùng cho PR | PR untrusted có push secret | Xóa credential khỏi job/event và cách ly runner |
| Token dùng cho test | Test chỉ pull nhưng token có write/admin | Giảm repository scope hoặc đổi identity |
| Registry repository | CI job push được namespace khác | Cấp quyền theo package/repository cụ thể |
| TTL | Token tồn tại nhiều tháng không lý do | Short-lived/OIDC/rotation |
| User identity | Job dùng PAT cá nhân của kỹ sư cũ | Service/workload identity có owner rõ |
| Cache push | PR được overwrite trusted cache | Trust-split cache refs/RBAC |
| Docker config | Config/auth entry nằm trên shared runner giữa jobs | Ephemeral config/runner + credential helper |
| Build output | Secret có trong layers/history/provenance | Revoke, rebuild từ trusted context, scan |
| Deployment | Runtime app có registry push token | Thay bằng pull-only node identity |
| Registry operations | Push/delete ngoài lịch hoặc nơi không đúng | Audit/alert, protected tags, approval |
| Rollback | Chỉ có mutable tag, không có digest | Release ledger/digest pin và retention |
| Signing | Build/test job có key release không cần | Tách signing job/identity và approvals |

### 13.6. Runtime và secret assurance không kết thúc ở một job PASS

Một job publish có thể PASS hôm nay, nhưng policy sẽ bị suy yếu nếu tổ chức:

- Thay branch protection cho phép push trực tiếp lên main.
- Thêm untrusted workflow artifact vào job có quyền `packages: write`.
- Chuyển runner sang shared self-hosted machine có Docker socket mà không isolation.
- Mở cache repository thành public hoặc cho PR push.
- Sao chép private package token vào `ENV` do build pipeline workaround.
- Chuyển production deploy từ digest sang mutable tag.
- Cho app runtime quyền registry push vì deploy pull lỗi.
- Ngừng registry audit/credential rotation.

Cần quản trị thay đổi IAM/pipeline, periodic review và kiểm chứng lại khi cập nhật CI tool, Docker/BuildKit/Buildx version, registry provider hoặc trust boundary.

## 14. Tình huống thực hành: chọn quyền đúng thay vì cấp admin

### 14.1. Tình huống A — PR muốn chạy Docker build từ nhánh contributor

Một contributor gửi PR sửa Dockerfile và `package.json`. Job PR định dùng tài khoản `registry-admin` để pull private base image rồi chạy `npm ci` trên hosted runner.

**Yêu cầu:** Phân loại trust level của source và nguy cơ npm lifecycle scripts. Nêu phương án test không có publishing credentials, dùng prebuilt/sanitized base hoặc credential broker được duyệt cho private pull. Vì sao masking secrets không bảo vệ được nếu PR script có quyền chạy `curl`?

**Điểm cần đạt:** Không cấp push/delete/admin hoặc production secrets cho PR chưa review; CI job và Docker/BuildKit runner isolation cũng phải được thiết kế.

### 14.2. Tình huống B — Build cần download private npm package

Ứng dụng dùng private npm dependency, package registry yêu cầu token. Developer đề xuất:

```dockerfile
ARG NPM_TOKEN
RUN npm config set //registry.example.com/:_authToken=$NPM_TOKEN \
    && npm ci
```

**Yêu cầu:** Đánh giá đường lộ qua ARG/history/config/cache/logs. Thiết kế `RUN --mount=type=secret,id=npmrc,target=...` đúng user/mode, cấp read-only token chỉ package scope và lock dependencies. Những file nào tuyệt đối không được COPY vào final stage?

**Điểm cần đạt:** Secret mount bảo vệ file khỏi tự động commit nhưng không ngăn package install scripts độc hại đọc nó; cần dependency trust.

### 14.3. Tình huống C — Test job có thể xóa images của team khác

Một service account cho CI test có quyền pull toàn registry và admin project; job thực sự chỉ đọc image `team/base@sha256:...`.

**Yêu cầu:** Đề xuất scope nhỏ nhất và cách kiểm chứng bằng policy test. Việc “pipeline hiện chưa gọi API delete” có phải bảo đảm account không thể gây hại nếu bị lộ không?

**Điểm cần đạt:** Hạ quyền trong IAM/registry, không chỉ sửa script; job cần pull-only trên tài nguyên bắt buộc.

### 14.4. Tình huống D — `docker login` thành công nhưng push bị denied

Một token được tạo cho `team/api` với scope pull-only. CLI login trả thành công; `docker push registry.example.com/team/api:SHA` báo `denied`.

**Yêu cầu:** Tách authentication và authorization, xác định action thiếu, repo path, registry tag policy. Làm sao sửa bằng scoped push permission cho **trusted publisher**, không thay token thành admin? Vì sao không cấp push cho production runtime?

### 14.5. Tình huống E — BuildKit cache xuất sang namespace public

Pipeline build image riêng tư và dùng:

```bash
docker buildx build \
  --cache-to type=registry,ref=registry.example.com/public/cache:main,mode=max \
  ...
```

**Yêu cầu:** Những intermediate records/outputs nào có thể bị export? Tại sao `mode=max` cần xem xét dù BuildKit secret mounts không tự đi vào layer? Cần sửa cache ref/ACL/trust level và kiểm tra artifacts/logs thế nào?

### 14.6. Tình huống F — Quay vòng token nhưng build vẫn cache-hit

Package registry đã rotate token. Lệnh `docker build` vẫn pass và log cho thấy bước download dùng cache, trong khi build mới từ scratch lỗi authentication.

**Yêu cầu:** Vì sao nội dung secret thường không vào BuildKit cache key? Làm sao pin package version, xác nhận token mới còn hợp lệ trong test có cache disabled một lần, không dùng `ARG SECRET` để ép cache bust? Ghi evidence nào?

### 14.7. Tình huống G — `RUN` không đọc được secret dưới user non-root

Dockerfile đổi `USER 10001:10001` rồi cố đọc secret mặc định ở `/run/secrets/npmrc` có owner root/mode hạn chế. Job in `Permission denied`.

**Yêu cầu:** Thử xác minh `USER`, mount target và ownership/mode, cấu hình `uid/gid/mode` theo hỗ trợ của frontend. Tại sao không nên dùng `chmod 777` hay cho cả RUN stage chạy root mặc định nếu chỉ cần read-only secret cho một user?

### 14.8. Tình huống H — Production service nhận token push trong secret manager

Để pull image private lúc deploy, engineer đặt `REGISTRY_PUSH_TOKEN` vào runtime environment của HTTP application. Nó có quyền push/delete trên cả namespace.

**Yêu cầu:** Phân biệt image-pull identity của deployment/node với application runtime secret. Thiết kế pull-only scoped credential cấp cho runtime image pull, loại credential khỏi HTTP process và audit image repository. Nếu dùng Swarm `--with-registry-auth` thì phải lưu ý gì?

### 14.9. Tình huống I — Build dùng Git private context chứ không phải `RUN git clone`

Pipeline chạy Buildx với remote Git context, nhưng Dockerfile thêm:

```dockerfile
RUN --mount=type=ssh echo "ssh available"
```

Build vẫn fail trước bước RUN khi fetching context.

**Yêu cầu:** Vì sao RUN SSH mount không giúp bước preflight Git context? Cần xác định cơ chế auth của Git remote context, identity/known_hosts/token scope và trust builder, không đưa private SSH key vào Dockerfile.

### 14.10. Tình huống J — Người dùng tưởng `docker logout` đã revoke credential

Trong incident, engineer chạy `docker logout registry.example.com` trên runner rồi tuyên bố token bị vô hiệu hóa. Token là PAT có hạn sáu tháng và đã lộ trong log công khai.

**Yêu cầu:** Phân biệt xóa Docker client auth state với revoke tại issuer. Lập thứ tự containment: revoke token, đóng quyền truy cập logs, audit registry changes, kiểm tra images/tags, rotate credentials và rebuild artifacts nếu cần.

### 14.11. Tình huống K — GHCR publishing workflow chạy trên `pull_request_target`

Một job có `packages: write` chạy khi có PR; nó checkout mã PR rồi gọi `docker buildx build` với token và push image.

**Yêu cầu:** Xác định ranh giới tin cậy bị vượt. Vì sao event `pull_request_target` đặc biệt nguy hiểm khi thực thi untrusted PR code dưới privileged context? Đề xuất PR workflow không secrets, publish job chỉ lấy reviewed main commit và phê duyệt workflow/action permissions.

### 14.12. Tình huống L — OIDC issuer trust quá rộng

Một cloud credential broker tin mọi OIDC token từ cùng CI provider, không hạn chế repository, branch hay environment. Nó cấp token push vào production registry.

**Yêu cầu:** Viết trust policy ở mức khái niệm gồm issuer, audience, repository, protected ref/environment, workflow identity và TTL. Vì sao short-lived credential vẫn có blast radius lớn nếu claims policy cho phép người ngoài mượn identity?

### 14.13. Tình huống M — Image digest được pin nhưng builder bị compromise

Release pipeline push image có digest D1, lưu SBOM và provenance, nhưng builder dùng shared Docker socket và cho phép PR code thực thi privileged commands trên cùng host.

**Yêu cầu:** Vì sao digest chỉ chứng minh định danh bytes, không tự chứng minh bytes được tạo trong môi trường tin cậy? Đề xuất isolated runners/builders, protected workflows, artifact attestations/signing policy, cache trust separation và audit.

### 14.14. Tình huống N — Deploy pull-only nhưng rollback bằng tag bị sai

Production deploy `registry.example.com/team/api:stable`. Tag này vừa được cập nhật thành digest D2, trong khi rollback yêu cầu D1. Team chỉ có quyền pull, không có release ledger.

**Yêu cầu:** Vì sao quyền pull-only không giải quyết artifact identity? Ghi digest, build commit, signature/provenance, registry retention/immutability thế nào để rollback chính xác D1? Nếu D1 đã bị registry xóa, phải có backup/retention policy nào?

### 14.15. Tình huống O — Một token package được dùng cho cả staging và production

Build pipeline có một package token đọc được mọi private dependencies của nhiều đội, sống một năm, được cấp vào mọi branch để tiết kiệm cấu hình.

**Yêu cầu:** Tách quyền theo team/package, trust level và build job; giảm TTL, dùng federation/rotation nếu provider hỗ trợ. Hãy đánh giá chi phí vận hành của việc sinh token so với blast radius khi có một dependency script độc hại.

## 15. Câu hỏi, bảng quyết định và checklist trước khi phát hành

### 15.1. Câu hỏi tự kiểm tra

1. Least privilege trong CI/CD Docker có những chiều nào: tài nguyên, hành động, thời gian, danh tính và môi trường?
2. Registry authentication khác registry authorization ở chỗ nào?
3. Vì sao `docker login` thành công chưa bảo đảm `docker push` thành công?
4. Token có `pull,push` một repository có đồng nghĩa có quyền `delete` hoặc admin namespace không?
5. Vì sao PR untrusted không được nhận publishing secrets?
6. Protected branch giúp gì nếu self-hosted runner vẫn dùng chung Docker socket với PR code?
7. Job nào thường cần registry pull-only, job nào cần scoped push?
8. Build cache repository có cần tách quyền khỏi image repository không?
9. Tại sao image digest không tự chứng minh builder/CI pipeline tin cậy?
10. Vì sao `docker login -p TOKEN` không phù hợp với automation có secrets?
11. `--password-stdin` tránh lộ ở đâu và **không** chặn những đường lộ nào?
12. `DOCKER_CONFIG` giúp cô lập credentials như thế nào?
13. Docker credential helper khác inline Base64 auth entry trong config ở đâu?
14. `docker logout` có đồng nghĩa token đã bị revoke từ issuer không?
15. Vì sao Docker daemon access và registry token là hai loại quyền riêng?
16. Dùng `ARG TOKEN`/`ENV TOKEN` trong Dockerfile có nguy cơ gì?
17. `RUN --mount=type=secret` khác `COPY .env` về thời điểm và layer visibility thế nào?
18. Nếu code trong RUN cố tình chép secret ra file output, BuildKit có tự ngăn không?
19. `required=true` trong secret mount giúp test điều gì?
20. Vì sao secret nội dung không được dùng làm cache key có thể dẫn đến cache-hit cũ?
21. `--secret id=...,src=...` khác `--secret id=...,env=...` ở nguồn secret nào?
22. Tại sao `.dockerignore` không thay thế BuildKit secret mount?
23. `RUN --mount=type=ssh` cần những kiểm soát host key/agent scope nào?
24. Secret để fetch remote Git context khác RUN-time Git secret ở đâu?
25. Một `npm ci` có thể làm lộ secret mount dù Dockerfile chỉ mount trong một RUN không?
26. Buildx cache export `mode=max` tăng rủi ro gì cho intermediate outputs?
27. Multi-stage build có tự loại bỏ mọi bí mật khỏi BuildKit cache/attestations không?
28. GHCR `GITHUB_TOKEN` và `packages: write` giúp hạn chế gì, có luôn là per-image scope hoàn hảo không?
29. OIDC federation có cần broker/registry kiểm tra repository/ref/audience claims không?
30. Vì sao job release chỉ nên mint token push gần thời điểm publish?
31. Deploy bằng registry digest khác deploy bằng mutable tag như thế nào?
32. Production app có cần giữ CI registry push token sau deploy không?
33. Swarm `--with-registry-auth` làm thay đổi đường đi của registry credential thế nào?
34. Khi gặp `401` hoặc `insufficient_scope`, phải tìm lỗi auth hay quyền repo nào?
35. Vì sao masking CI logs không thay thế việc không cấp secret cho untrusted code?
36. Khi token bị lộ trong public image layer, `RUN rm` hoặc xóa tag có đủ không?
37. Chứng cứ gì giúp khẳng định artifact đã được push bởi trusted job với đúng revision?
38. Tại sao cần test cả positive authorization và negative authorization trong một **test repo được phép**?
39. Khi image/caches được chia sẻ giữa PR và release, làm sao ngăn cache poisoning?
40. Những điều kiện nào khiến đánh dấu pipeline PASS vẫn chưa đủ để kết luận production an toàn?

### 15.2. Checklist thiết kế quyền registry

- [ ] Phân loại workloads: PR test, CI main, publisher, cache publisher, scanner, signer, staging deploy, production deploy.
- [ ] Mỗi job có identity/service account/credential rõ, owner và review cycle.
- [ ] Scope **repository/project/package cụ thể**, không cấp toàn registry theo mặc định.
- [ ] Chỉ cấp `pull` cho jobs/deploy nodes cần đọc; chỉ cấp `push` ở protected publisher.
- [ ] Delete/admin/visibility/retention management thuộc account và approval workflow riêng.
- [ ] Có phân vùng staging/production hoặc artifact promotion policy bảo vệ release.
- [ ] Cache repo có read/write policy riêng, không cho untrusted PR overwrite trusted release cache.
- [ ] Token có TTL ngắn nhất thực tế, audience/issuer phù hợp, revocation/rotation plan.
- [ ] Ưu tiên workload identity/OIDC federation khi provider hỗ trợ và trust claims đủ hẹp.
- [ ] Không dùng user PAT/admin token cá nhân trên shared runner nếu có lựa chọn an toàn hơn.
- [ ] Registry có image digest ledger, tag immutability/retention và audit events khi cần.
- [ ] Định kỳ kiểm tra không job nào còn quyền do workflow cũ không dùng tới.

### 15.3. Checklist cấp build-time secret

- [ ] Secret phân biệt với image registry pull/push token và runtime secret.
- [ ] Chỉ trusted build job nhận secret đúng package/repository read-only scope.
- [ ] Dùng `RUN --mount=type=secret`/`--secret` hoặc `RUN --mount=type=ssh` khi phù hợp.
- [ ] Secret ID, path, UID/GID, mode và `required=true` được kiểm chứng theo Dockerfile frontend.
- [ ] Không dùng `ARG`/`ENV`/`COPY` để đưa credential thật vào image.
- [ ] `.dockerignore` loại secret files và context root nhỏ, không expose home/workspace rộng.
- [ ] Không copy secret file, CI Docker config hoặc SSH private keys vào layer/artifact.
- [ ] Các commands trong RUN không in/dump token ra stdout, logs hoặc cache output.
- [ ] Dependencies và lifecycle scripts chạy cùng RUN có secret được đánh giá đáng tin.
- [ ] Secrets có thời hạn tồn tại ngắn, chỉ cấp ở bước thật sự dùng.
- [ ] BuildKit cache/provenance/SBOM export được review về quyền đọc và dữ liệu riêng tư.
- [ ] Không share untrusted builder/runner với privileged token hoặc Docker socket.
- [ ] Tránh `set -x` và debug trace ở secret handling; dùng redaction policy bổ trợ.
- [ ] Đối với remote Git context, auth được cấp ở đúng bước fetch chứ không giả định RUN mount đã đủ.
- [ ] Có negative test thiếu secret phải fail và positive build được cấp đúng secret phải pass.

### 15.4. Checklist CI/CD và release promotion

- [ ] PR untrusted chỉ có read-only/test permissions và không được nhận production secrets.
- [ ] Publishing job chỉ chạy từ protected branch/tag/approved environment.
- [ ] CI workflow/actions đã review, pin versions/commit hashes theo supply-chain policy.
- [ ] Mỗi job có permissions tối thiểu, không cấp `id-token: write` khi không dùng OIDC.
- [ ] Docker login qua `--password-stdin`/approved login action; không lộ token trong arguments.
- [ ] `DOCKER_CONFIG`/helper/runner cleanup không làm credential tồn tại giữa jobs.
- [ ] Docker Engine/Buildx remote builder và network paths được tin cậy, kiểm soát quyền.
- [ ] Chỉ publish image đã build/test/scan ở đúng revision và target platforms.
- [ ] Push token và private package token là hai credentials riêng, có scopes khác nhau.
- [ ] Image release gắn immutable digest, nguồn commit, CI run, SBOM/provenance nếu áp dụng.
- [ ] Signing/attestation identity nằm ở protected step, không ở PR/untrusted job.
- [ ] Cache namespace, cache drivers và registry permissions không cho PR poison release.
- [ ] Image push và cache push được audit, đặc biệt khi tags bị overwrite hoặc delete.
- [ ] Có policy retention/rollback và đã kiểm chứng workers/deploy nodes pull được image.
- [ ] Production deploy chỉ pull digest approved, runtime secrets tách build secrets.

### 15.5. Checklist xử lý lỗi và incident

- [ ] Xác định thất bại ở registry login, repo scope, BuildKit mount, private dependency, cache hay runtime pull.
- [ ] Ghi CI job/runner/builder identity, repository path, action, timestamp và policy ID, không ghi token.
- [ ] Kiểm tra token expiration/issuer/audience/ref/env claims, đúng scope theo mục đích.
- [ ] Không nâng lên admin hoặc mở toàn repository namespace chỉ vì một lỗi `denied`.
- [ ] Kiểm tra permission của secret RUN user và mount target, không chmod world-readable.
- [ ] Với `401`, phân biệt registry challenge bình thường và auth failure sau challenge.
- [ ] Với `insufficient_scope`, kiểm tra repo/action thay vì đoán credentials không đúng.
- [ ] Khi lỗi chỉ xuất hiện trên remote builder, xác minh session auth, trust/network/CA.
- [ ] Có evidence xác minh BuildKit secret không nằm trong final image/config/logs theo giới hạn test.
- [ ] Nếu credential bị lộ, revoke ở issuer/registry, audit push/delete, kiểm tra artifacts và rebuild từ trusted source.
- [ ] Kiểm tra lại cả positive/negative authorization tests trong môi trường được cấp phép.
- [ ] Đóng incident bằng change record, rollback/recovery plan, CI policy remediation và rotation schedule.

### 15.6. Bảng quyết định cuối

| Nhu cầu thật | Chọn quyền/cơ chế | Tránh dùng |
| --- | --- | --- |
| PR chỉ build public base image | Public pull/isolated build, no secrets | Admin/PAT, push token, production runner |
| Build private base image | Scoped pull credential qua trusted broker/helper | Toàn registry admin token trong PR |
| Cài private npm/Maven dependency | Read-only package token trong BuildKit secret mount | `ARG`/`ENV`/`COPY credentials` |
| Git private clone trong RUN | Scoped SSH agent/secret + known_hosts | Private SSH key COPY vào image |
| Fetch private Git build context | Context-fetch auth được BuildKit/provider hỗ trợ | RUN SSH mount không liên quan fetch |
| Push release image | Scoped repository push từ trusted publisher | Push quyền toàn tổ chức |
| Export/import registry build cache | Cache repo riêng với ACL và trust refs | PR ghi đè cache protected release |
| Ký hoặc attest release | Protected signing identity/workload federation | Signing key cấp mọi build jobs |
| Deploy image tới staging/prod | Pull-only node/deploy identity + approved digest | Registry push token trong app runtime |
| Cấp runtime DB password | Runtime secret manager/Swarm/Compose secrets | Dockerfile ARG hoặc image layer |
| Token bị lộ | Revoke/rotate, kiểm toán artifacts, rebuild/redeploy nếu cần | Chỉ `docker logout` hoặc xóa tag |

**Ghi nhớ:** Đối với Docker CI/CD, **registry credentials** quyết định job có thể đọc/ghi **repository nào**, còn **BuildKit secret/SSH mounts** quyết định một **bước build** được nhìn bí mật nào trong thời gian nào. Hãy tách quyền theo PR/test/publish/deploy, dùng token ngắn hạn với scope đúng, tránh `ARG/ENV/COPY` cho secrets, bảo vệ runner/builder và cache, phát hành image theo **digest được kiểm chứng**, rồi chỉ cấp **pull-only** cho môi trường triển khai. Điều quan trọng nhất không phải làm pipeline “login được”, mà là **chứng minh mọi job chỉ có quyền tối thiểu để hoàn thành việc của nó và không để bí mật ở lại trong artifacts sau build**.

# Tách bí mật khỏi build và cấp quyền lúc chạy

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Thực hành tổng hợp  
> **Bài học:** Tách bí mật khỏi build và cấp quyền lúc chạy  
> **Nguyên tắc:** Build chỉ nhận quyền tối thiểu, ngắn hạn để **tạo artifact**; workload chỉ nhận đúng quyền và bí mật cần thiết **khi chạy**. Không đóng gói credential vào image, layer, cache, SBOM, artifact, log hoặc manifest công khai.
>
> **Phạm vi:** OCI/Dockerfile/BuildKit, CI/CD và registry, Kubernetes Pod/ServiceAccount/RBAC/Secrets, CSI/external secret managers, cloud Workload Identity, network policies, rotation, kiểm chứng và ứng phó rò rỉ.
>
> **Quy tắc an toàn:** Mọi ví dụ dùng tên miền `example.invalid`, định danh giả hoặc chỗ trống `<...>`. Các lab không cần Secret thật, không tải exploit, không in token, không sửa cụm production; chỉ kiểm tra bằng dữ liệu tổng hợp và thao tác read-only trên sandbox đã được cấp quyền.

## 1. Mục tiêu học tập và kết quả đầu ra

Một hệ thống container có thể vượt qua vulnerability scan nhưng vẫn mất toàn bộ dữ liệu nếu tài khoản truy cập database, cloud storage hoặc registry được gắn vào image ngay lúc build. Ngược lại, nếu build pipeline chỉ dùng token tạm để lấy dependency mà workload chạy với ServiceAccount có quyền cluster-admin, phần build đã an toàn nhưng **runtime vẫn là điểm phá vỡ ranh giới tin cậy**.

Sau bài học, người học có thể:

1. Phân biệt **build-time secret**, **deploy-time identity** và **runtime secret/authorization** theo actor, lifetime, scope và nơi sử dụng.
2. Nhận diện đường lộ dữ liệu qua `ARG`, `ENV`, `COPY`, image layers/history, build cache, CI logs, test reports, SBOM và registry artifacts.
3. Sử dụng BuildKit `RUN --mount=type=secret` hoặc `--mount=type=ssh` đúng ngữ cảnh, đồng thời giải thích những điều cơ chế này **không** ngăn được.
4. Thiết kế Dockerfile multi-stage và `.dockerignore` để chỉ đưa runtime files vào final image.
5. Chuyển CI từ credential dài hạn sang OIDC/federated, short-lived credential khi hạ tầng hỗ trợ, và giới hạn quyền push/sign/promotion.
6. Tách Kubernetes ServiceAccount khỏi Secret objects; dùng `automountServiceAccountToken:false` nếu không cần gọi API.
7. So sánh Kubernetes Secret, projected ServiceAccount token, external secret manager, Secrets Store CSI Driver và External Secrets Operator.
8. Thiết kế RBAC/cloud IAM tối thiểu, không quên quyền gián tiếp qua Pod/Job creation, exec hoặc controllers.
9. Giải thích Secret qua environment variables, volume và CSI khác nhau về cập nhật/rotation, exposure và lifecycle.
10. Áp dụng kiểm soát lưu trữ/etcd encryption, admission, network segmentation, audit và runtime monitoring.
11. Thiết lập quy trình rotation/revocation và xử lý khi credential đã lọt vào image/CI log/registry.
12. Hoàn thành **8 bài thực hành an toàn** có test cases, bảng bằng chứng, điều kiện PASS/FAIL/UNKNOWN và checklist bàn giao.

**Sản phẩm học tập cuối cùng:** một thiết kế trust-boundary cho build và runtime, Dockerfile/GitOps mẫu không chứa Secret, ma trận quyền build/runtime, bộ positive/negative tests, rotation playbook và hồ sơ evidence có owner.

## 2. Bản đồ ranh giới: build không phải runtime

### 2.1. Các principal khác nhau

| Principal / thành phần | Nhiệm vụ hợp lệ | Không nên được cấp |
|---|---|---|
| Developer laptop | Phát triển, test với credential sandbox | Production KMS/registry signer keys |
| CI source checkout job | Đọc commit được phép | Token cloud production quá rộng |
| Container build worker | Lấy approved dependencies, tạo image | Database password production, runtime SA token |
| CI signer/promotion job | Ký/promote digest theo approval | Quyền đọc mọi Secrets/runtime data |
| Registry pull identity | Pull đúng image cho deployment | Push/retag/delete/sign nếu không có nhu cầu |
| Admission controller | Kiểm policy/signature/provenance | Application database credentials |
| Kubernetes application Pod | Gọi DB/queue/secret manager đúng scope | CI token, registry push/sign, cluster-admin |
| Node/kubelet/CSI controller | Runtime mounts, quản lý workload/device | Quyền truy cập tùy ý toàn bộ cloud buckets |
| SOC/platform operator | Audit, ứng phó sự cố theo quy trình | Quyền đọc tất cả secret values để “debug nhanh” |

**Quy tắc:** cùng một tổ chức vận hành không có nghĩa mọi principal cùng trust level. Chia identity, tách quyền cấp và audit để tránh một lỗ hổng ứng dụng biến thành quyền ghi registry hoặc ký image.

### 2.2. Sơ đồ data/identity flow

```mermaid
flowchart LR
    SRC["Protected source commit"] --> CI["CI build job"]
    OIDC["Short-lived CI OIDC/workload identity"] --> CI
    CI --> BK["Isolated BuildKit builder"]
    PRIVATE["Private dependency source"] -->|"time-scoped credential via secret mount"| BK
    BK --> IMG["Secret-free OCI image digest"]
    IMG --> SCAN["SBOM + scan + sign/attest"]
    SCAN --> REG["Approved registry"]
    REG --> K8S["Kubernetes deploy by digest"]
    SA["Dedicated Pod ServiceAccount"] --> K8S
    K8S --> POD["Runtime container: app UID"]
    POD --> WM["Runtime Workload Identity"]
    WM --> EXT["External secret manager / KMS"]
    EXT -->|"authorized secret at runtime"| POD
    POD --> DB["Scoped database/API"]
```

Bản vẽ thể hiện luồng mong muốn, **không** ngụ ý builder tự có OIDC, node tự có secret manager hoặc workload tự có cloud role. Các integrations cần được cấu hình, giới hạn và xác minh theo provider/cluster.

### 2.3. Ma trận về vòng đời

| Thuộc tính | Build | Runtime |
|---|---|---|
| Tài sản cần bảo vệ | Source, private dependencies, image/signature, cache | DB credentials, API tokens, customer data, Pod/node identities |
| Identity | Ephemeral CI job/builder/signer | Dedicated ServiceAccount, cloud workload principal |
| Credential lifetime | Tối thiểu từng job/step | Short-lived/rotatable, có restart/reload strategy |
| Secret exposure | Build process hoặc secret mount | File-mounted, API-fetched hoặc external CSI |
| Artifact đầu ra | OCI layers, image config, cache, logs, SBOM | Running Pod, memory, volume, telemetry |
| Bảo vệ chủ đạo | Restricted context, ephemeral token, no COPY/ARG/ENV | RBAC/IAM, network policy, CSI/KMS, non-root |
| Bằng chứng | Dockerfile, build logs redacted, digest, attestation | Live Pod UID, SA, RBAC, mount/config, cloud audit |
| Failure handling | Fail closed nếu thiếu build auth | Fail closed hoặc degraded mode theo app/runbook |

### 2.4. Bài toán xuyên suốt

Ứng dụng `orders-api` cần **hai loại bí mật rất khác nhau**:
- Khi build: private dependency registry credential để tải một library đã duyệt. Credential chỉ có giá trị trong build step.
- Khi chạy: database connection credential hoặc token để gọi secret manager. Bản quyền runtime khác, được scope theo `orders-api`, không nằm trong image.

Đồng thời CI cần quyền push image tới registry và signer cần quyền ký exact digest. **Không** truyền CI push token vào runtime và cũng không truyền DB production password vào builder.

## 3. Threat model: đường rò rỉ và hậu quả

### 3.1. Tài sản nhạy cảm

- Private package registry token, Git/SSH deploy key, artifact repository credential.
- Container registry push/pull token, signing key/certificate issuer identity.
- Kubernetes ServiceAccount bearer token và external federation token.
- Database username/password, API key, mTLS private keys, object-store credentials.
- Cloud IAM role/service principal, secret manager key/policy và KMS permissions.
- CI variables, developer dotfiles, Terraform state, cached credentials, test fixtures.
- Customer payload, diagnostic logs, crash/memory dumps và backup/snapshot.

### 3.2. Đối tượng và khả năng ban đầu

| Actor / failure mode | Điều có thể kiểm soát | Đường rò rỉ |
|---|---|---|
| Developer vô ý | Dockerfile, `COPY . .`, CI script/log statements | Commit `.env`/token rồi build vào image |
| Untrusted pull request | Source/scripts được build hoặc test | `postinstall`/build script đọc mounted secret nếu không cô lập |
| Compromised dependency/build tool | `npm install`, compiler, test hook | Đọc mount/agent socket, log hoặc gửi credential ra ngoài |
| Compromised CI runner | Filesystem, workspace, caches, cloud metadata | Trộm token hoặc sửa artifact/signature |
| Registry reader | Pull approved image/layers | Khôi phục Secret đã bị đóng vào layer cũ |
| Compromised Pod process | Runtime filesystem/env/memory, mounted tokens | Đọc Secret runtime hoặc sử dụng quyền đang có |
| Insider with broad RBAC | Get/list/watch Secrets, create Pod/exec | Truy cập gián tiếp vào Secret của workload |
| Node/CSI/operator compromise | Host volumes, kubelet, CSI paths | Đọc mounted Secret/credential của nhiều Pods |
| External cloud identity abuse | Cloud IAM principal, object/KMS APIs | Đọc secret backend hoặc data ngoài cluster |

### 3.3. Không có “bí mật tuyệt đối” khi process đã được phép dùng

Nếu application process phải dùng một credential để kết nối DB, một attacker có **code execution cùng quyền process** có thể sử dụng hoặc trích xuất credential đó tùy kiến trúc. Tách Secret khỏi image giúp giảm distribution/persistence risk nhưng không tự ngăn runtime compromise. Phải thêm authz có scope hẹp, short TTL, workload isolation, egress restrictions, audit và rotation.

### 3.4. Các câu hỏi phải có lời đáp

1. Ai **tạo** credential, ai được **đọc** và ai có thể **thu hồi**?
2. Credential tồn tại ở build command, shell history, logs, filesystem, Pod/etcd, env hay external manager?
3. Subject được cấp quyền là job/Pod/SA nào và được xác thực bằng gì?
4. Credential có thể bị tái sử dụng ở tenant/cluster khác không?
5. Cần quyền **read** hay cả **write/push/sign/delete**?
6. Credential hết hạn khi nào và có cách revoke ngay không?
7. Sidecar, init container, Node agent, CI cache hoặc crash dump có thể thấy credential không?
8. Nếu builder/Pod/Node bị compromise, blast radius ra sao?

## 4. Những cách làm lộ Secret trong build

### 4.1. Bảng anti-pattern

| Anti-pattern | Vì sao nguy hiểm | Phương án thay thế |
|---|---|---|
| `ARG API_TOKEN` với token thật | ARG có thể lộ qua metadata/history/provenance hoặc build output | BuildKit secret mount/OIDC |
| `ENV DB_PASSWORD=...` | Persist vào image config và child processes | Runtime secret injection |
| `COPY .env .env` | Secret được đưa vào layer/final filesystem | Explicit COPY + `.dockerignore` |
| `RUN echo "$TOKEN" > file` | Chứa token trong layer/command history/logs | `RUN --mount=type=secret`, không persist |
| `RUN curl -H "Authorization: ..."` | CLI args/log/xtrace/cache/attestation leak | Mounted secret file / protected client config |
| `RUN rm /tmp/key` sau `COPY` | Layer cũ vẫn có bytes; xóa không xóa history | Không bao giờ COPY secret vào layer |
| Commit `.npmrc` chứa token | Source/CI artifacts, cache, Docker context | Ephemeral mounted npmrc |
| Ghi token trong build logs | Log retention, notifications, third-party CI | Redaction, no `set -x`, scoped log RBAC |
| Đưa Secret vào test snapshots | CI artifacts/public reports | Synthetic fixtures, scrub test output |
| Dùng registry write key làm app env | Pod compromise trở thành supply-chain compromise | Pull identity riêng; runtime không có push token |

### 4.2. Vì sao “xóa ở layer sau” không hiệu quả?

OCI image sử dụng filesystem layers. Nếu `COPY sensitive.txt /tmp/key` thêm bytes vào layer N, `RUN rm /tmp/key` ở layer N+1 chỉ tạo whiteout/đổi view; layer N vẫn có thể tồn tại trong image/cache/registry. Vì vậy Secret **không được đi vào build context/layer** ngay từ đầu.

### 4.3. Build metadata, history và provenance

- Dockerfile `ARG` có thể lộ qua image metadata, history hoặc provenance settings. Không dùng nó làm Secret channel.
- `ENV` nằm trong image config và được kế thừa ở runtime; không dùng cho production credentials.
- Build args, scripts hoặc verbose log có thể chứa values ngay cả khi layer không còn file.
- Remote build cache, export cache, CI logs, attestation và test artifacts có thể giữ dữ liệu nếu scripts ghi nhầm.
- `docker history --no-trunc` giúp phát hiện *dấu hiệu* leak nhưng không đủ chứng minh absence: image layers/caches có thể chứa file.
- Đánh giá manifest được ký/sign không có nghĩa image không chứa secrets.

### 4.4. `.dockerignore` là lớp phòng ngừa, không phải authorization

Ví dụ loại `.env`, private keys, logs, credentials, nhưng file ignore có thể bị thay đổi/không khớp đường dẫn. Ưu tiên **explicit `COPY`** thay vì copy toàn repo, dùng secret scanning trước build và kiểm final artifact. `.gitignore` chỉ ảnh hưởng Git tracking, **không** đảm bảo Docker build context bỏ file đó.

### 4.5. Dữ liệu đã lộ vào image thì phải rotate

Không đủ để “viết Dockerfile tốt hơn” và đẩy image mới. Nếu registry/cache đã chứa secret, coi credential **có khả năng bị lộ**: revoke/rotate, tìm digest/layers/tags/caches và downstream artifacts, kiểm access/audit và hạn chế phân phối bản cũ. Không giả định `docker image rm` local xóa tất cả bản sao.

## 5. BuildKit secret mounts: quyền tạm thời đúng chỗ

### 5.1. Ý nghĩa của secret mount

Dockerfile BuildKit hỗ trợ `RUN --mount=type=secret` để cung cấp file hoặc environment secret cho **một RUN instruction**. Nội dung secret mount không tự được lưu trong image layer như file copied; nhưng command trong RUN vẫn có thể cố ý/vô ý ghi ra layer, log hoặc network. Điều kiện an toàn là **không persist, không echo, không export**.

### 5.2. Dockerfile minh họa với private npmrc

```dockerfile
# syntax=docker/dockerfile:1
# REVIEW-ONLY: replace placeholder image references/digests with approved artifacts.
FROM registry.example.invalid/base/node-builder@sha256:<BUILDER_DIGEST> AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --omit=dev --ignore-scripts

FROM registry.example.invalid/base/node-runtime@sha256:<RUNTIME_DIGEST>
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY package.json ./
COPY src/ ./src/
USER 10001:10001
CMD ["node", "src/server.js"]
```

Chỗ trống làm snippet **không build được nguyên văn** và tránh dùng registry ngoài ý muốn. `--ignore-scripts` chỉ là lựa chọn phù hợp nếu dependencies/app không cần install lifecycle scripts; phải test compatibility. Nếu package cần postinstall, review trust của scripts/CI isolation trước khi cho phép.

### 5.3. Cấp secret từ CLI cho BuildKit

```bash
# REVIEW-ONLY. No real file is created by reading this example.
# Run only in an approved ephemeral CI job with an authorized, short-lived npmrc.
docker buildx build \
  --secret id=npmrc,src=<APPROVED_EPHEMERAL_NPMRC_PATH> \
  --tag <LOCAL_REVIEW_TAG> \
  .
```

Trong thực tế dùng path file có quyền phù hợp trên ephemeral runner; không đưa token trực tiếp vào command line, build arg, job output hoặc source. CI account chỉ nên đọc **scope package cần thiết**. Sau job, xóa workspace/rotate theo policy và bảo đảm artifact logs/cache không chứa secret.

### 5.4. Một số thuộc tính quan trọng

- `id` là tên logical secret, không tự là file path.
- `target` xác định đường dẫn mount trong container tại **RUN**.
- `required=true` làm build step fail nếu secret không có.
- Cấu hình mount type file/env phải khớp Dockerfile frontend/buildx version hiện hành.
- BuildKit secret được cấp cho RUN step chứ không tự tồn tại khi container chạy.
- Secret content thường **không là yếu tố tự động invalidating build cache**: rotation token có thể không làm một RUN bị rerun.
- BuildKit không thay thế isolation nếu untrusted build script cùng RUN có quyền đọc secret.

### 5.5. Cache và provenance cần được phân tích riêng

Một RUN có secret mount có thể tạo node_modules/compiled outputs có chứa private packages. Cần kiểm: license/source integrity của private package, artifact chứa credential vô ý không, remote cache audience, cache exporter/importer trust. Khi credential bị rotate, build cache có thể hit; nếu cần buộc fetch lại dependency hoặc policy yêu cầu fresh validation, cập nhật lockfile/build input hoặc dùng cơ chế invalidation được kiểm soát, **không** đưa Secret vào cache key bằng ARG/ENV.

### 5.6. Không dùng secret mount cho database production password

Build thường không cần thông tin truy cập DB production. Nếu Dockerfile chạy integration tests vào production bằng DB password, đang gộp sai trust domains. Tách integration tests dùng ephemeral DB/test dataset và quyền thấp; cấp database secret runtime bằng Workload Identity/Secret provider, không đưa vào build.

## 6. BuildKit SSH mount: quyền SSH không phải file key trong layer

### 6.1. Khi nào cần SSH agent?

Build có thể cần pull private Git submodules. `RUN --mount=type=ssh` cho phép forwarded SSH agent socket hoặc SSH credential access theo builder/frontend settings mà không tự copy private key file vào layer. Đây vẫn là **quyền truy cập nhạy cảm**: command độc hại trong RUN có thể sử dụng agent khi socket có mặt.

### 6.2. Minh họa review

```dockerfile
# syntax=docker/dockerfile:1
# REVIEW-ONLY; host keys and remote endpoints must be approved by CI.
FROM registry.example.invalid/base/git-builder@sha256:<DIGEST> AS source
WORKDIR /work
RUN --mount=type=ssh,required=true \
    git clone --depth=1 ssh://git@example.invalid/approved/private-lib.git /work/private-lib
```

```bash
# REVIEW-ONLY. Requires explicitly approved agent/host keys.
docker buildx build --ssh default --tag <REVIEW_TAG> .
```

### 6.3. Các biện pháp bổ sung

- SSH agent dùng deploy identity **read-only**, repo/path scope tối thiểu.
- Host key pinning/`known_hosts` đã được provision bởi trust process; không dùng `StrictHostKeyChecking=no`.
- Không chạy arbitrary PR scripts cùng step có SSH agent.
- Giới hạn network egress của builder tới source host được phê duyệt.
- Kiểm remote refs/commit checksum/tag signing/provenance, không pull HEAD tùy ý.
- Không đưa SSH private key vào build context hoặc `ARG`.
- Chỉ bật agent mount ở step thật cần, không cấp toàn bộ build graph.

### 6.4. Khi không cần SSH

Nếu dependency có thể được cung cấp bằng artifact repository có checksum/signature và OIDC-based ephemeral authentication, đó thường là lựa chọn dễ scope/audit hơn so với SSH deploy key dài hạn. Ưu tiên route đơn giản nhất đáp ứng integrity và authorization.

## 7. CI/CD identity: không biến build job thành tài khoản production

### 7.1. Mô hình quyền theo stage

| Stage | Identity | Quyền cần | Quyền cấm mặc định |
|---|---|---|---|
| Pull-request validation | Isolated untrusted PR job | Test source, public/cache deps | Secrets, prod signing, prod registry push |
| Protected-branch build | CI build identity | Read private dependencies và push staging only | Production DB/KMS/data permissions |
| Security gate | Scanner/attestation identity | Read exact digest/SBOM, emit signed evidence | Deploy production |
| Signing | Trusted signer/release identity | Sign exact approved digest | Read runtime Secrets |
| Promotion | Release identity | Copy/promote approved digest | Arbitrary tag mutation/nonapproved push |
| Production deployment | GitOps/deploy identity | Update allowed workload/namespace | Cluster-admin/other namespaces |
| Runtime workload | Dedicated SA/cloud principal | Read own DB secret/API scope | CI read/push/sign permissions |

### 7.2. Nguy cơ untrusted PR

Không truyền secrets vào workflows thực thi source hoặc lifecycle scripts từ nhánh PR chưa được review. Không xem “chỉ chạy test” là an toàn nếu dependency install hooks, Makefile, postinstall hoặc custom action có thể đọc job environment. Dùng separate trust tiers, branch protection, protected environments, approval gates và isolated runners.

### 7.3. OIDC federation thay static CI secrets khi hỗ trợ

Flow tham chiếu:
1. CI platform phát hành OIDC identity token có issuer/audience/subject và TTL ngắn.
2. Cloud/registry/secret backend cấu hình trust policy chỉ nhận exact issuer, audience, repo/workflow/environment/ref theo claims đáng tin.
3. Backend đổi token qua STS hoặc federation thành credential có hạn và scope hẹp.
4. CI job thực hiện một task, token hết hạn/được revoke sau job theo backend.
5. Audit ghi CI run ID, principal, cloud API, registry digest và approval.

**Quan trọng:** OIDC token là bearer token nhạy cảm; không ghi vào logs/artifacts. Federation không tự đúng nếu trust policy dùng wildcard subject hoặc cho untrusted PR nhận production role.

### 7.4. Identity injection nên tránh

- CI biến `CLOUD_ACCESS_KEY` tồn tại nhiều tháng trên mọi branches.
- Shared credential giữa PR validation và production release.
- Signing identity key file lưu trong source repo hoặc image.
- Docker socket root trên self-hosted CI runner shared với untrusted jobs.
- Registry credentials trong `config.json` được copy vào image.
- Environment injection trực tiếp từ user-controlled PR metadata vào script.
- Không phân biệt read-only package fetch với write/push/retag.

### 7.5. Bằng chứng CI để review

CI run ID, OIDC issuer/audience/subject policy (không phải token raw), runner isolation, branch protection, approval, job permissions, exact image digest, signature/attestation subject, registry audit, secret-mount step scope và log retention.

## 8. Thiết kế Dockerfile/Build Context không giữ bí mật

### 8.1. Ví dụ `.dockerignore`

```dockerignore
.git
.env
.env.*
**/.env
**/.env.*
**/.npmrc
**/.pypirc
**/id_rsa
**/id_ed25519
**/*.pem
**/*.key
**/credentials*
**/secrets/
**/secret/
**/test-results/
**/coverage/
**/*.log
```

Đây là **baseline minh họa**, không phải mẫu đủ cho mọi app. Chú ý đừng exclude certificates/public test fixtures cần cho build; cần review glob behavior và không tin ignore file thay cho explicit `COPY`. Nếu ai đó thêm secret bằng tên không được match, nó vẫn có thể vào context.

### 8.2. Multi-stage không tự loại secret đã COPY

Multi-stage hữu ích để chỉ copy artifact runtime từ builder. Tuy nhiên nếu builder đã lấy private tokens và viết vào compiled output, final image vẫn có thể lộ. Quy tắc:
- Build step dùng `--mount=type=secret` khi thật cần.
- Không `COPY --from=build /`.
- Không export source workspace, cache hoặc generated config có token.
- Chỉ copy explicit runtime files và dependencies.
- Kiểm final image, package manager config, JSON artifacts và SBOM outputs.
- Pin base digests, verify provenance, quét vulnerability và secret exposures.

### 8.3. Dockerfile chống lỗi “COPY tất cả”

```dockerfile
# REVIEW-ONLY: replace pinned placeholders with approved digests.
FROM registry.example.invalid/base/go-builder@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd/ ./cmd/
COPY internal/ ./internal/
RUN CGO_ENABLED=0 go build -trimpath -o /out/service ./cmd/service

FROM registry.example.invalid/base/distroless@sha256:<RUNTIME_DIGEST>
COPY --from=build /out/service /service
USER 10001:10001
ENTRYPOINT ["/service"]
```

Nếu `go mod download` cần auth private modules, cấp ephemeral secret/SSH mount đúng RUN thay vì embed token. `CGO_ENABLED=0` phải được test với libraries thực; không dùng như tuyên bố mọi dependencies an toàn.

### 8.4. Định nghĩa thành công

- Dockerfile không chứa `ARG SECRET`, `ENV SECRET` hoặc explicit `COPY .env`.
- Build context excludes private config có patterns được review.
- Build scripts không echo/copy credential hay render vào config artifacts.
- Build success/failure logs không chứa token (dùng **marker giả** cho tests).
- Final image/runtime config không chứa credential hoặc protected files.
- Signed image digest, SBOM, provenance đúng subject và scan coverage rõ.
- CI và runtime principals được tách quyền; tests negative phát hiện regressions.

## 9. Runtime secret delivery: chọn cơ chế theo nhu cầu

### 9.1. Bốn lựa chọn phổ biến

| Cơ chế | Dữ liệu lưu/cấp thế nào? | Rotation behavior | Tradeoff |
|---|---|---|---|
| Kubernetes `Secret` + env `secretKeyRef` | Secret object ở API/etcd; kubelet đưa value vào process env khi container start | Env **không tự đổi** trong running process; cần restart/rollout | Đơn giản, nhưng env dễ bị leak qua app debug/process dumps |
| Kubernetes `Secret` + volume projection | Secret object ở API/etcd; kubelet mount file read-only vào Pod | Kubelet cập nhật volume theo cơ chế propagation/eventual consistency; app phải reread; `subPath` không cập nhật tự động | Dễ dùng cho certs/files; Pod/Node still access content |
| Secrets Store CSI Driver + external provider | CSI/node plugin mount từ provider, có thể tùy chọn sync sang K8s Secret | Rotation phụ thuộc driver/provider/config và app reload; **không mặc định** | Không nhất thiết copy values vào K8s API/etcd nếu không sync, nhưng node/provider trust quan trọng |
| App gọi external secret manager bằng Workload Identity | App dùng identity/federation tại runtime để request scoped secret/token | App quản lý refresh, TTL, fail/retry và cache | Giảm lưu Secret trong K8s; tăng SDK/network/availability integration |

Ngoài ra, **External Secrets Operator** thường đồng bộ giá trị từ external provider **thành Kubernetes Secret object**; vì vậy dữ liệu vẫn có mặt trong K8s API/etcd và chịu RBAC/encryption/rotation của Kubernetes. Không nhầm ESO với CSI direct mount hoặc app direct API.

### 9.2. Nên chọn thế nào?

- Ứng dụng cần credential dạng file (cert/key) và hỗ trợ reload: volume hoặc CSI có rotation controls.
- Ứng dụng hỗ trợ cloud IAM/managed DB auth: ưu tiên identity/token ngắn hạn, thậm chí không cần static password.
- Ứng dụng cũ chỉ nhận environment variable: dùng `secretKeyRef` như giải pháp thực dụng có kế hoạch restart/rotation và ngăn logging.
- Tổ chức có external secrets backend: chọn ESO/CSI/direct API theo threat model, HA, audit, tenant boundary và kỹ năng vận hành.
- Credential cực nhạy cảm cần không lưu dưới Kubernetes Secret: cân nhắc direct retrieval/CSI **không bật sync**, nhưng vẫn review node/Pod visibility và backup/logs.

### 9.3. Lớp tin cậy không biến mất

Khi chuyển từ Kubernetes Secret sang cloud manager, ta **di chuyển** một phần trách nhiệm:
- Ai có thể tạo/mapping Pod ServiceAccount sang cloud principal?
- Ai sửa trust policy, cloud IAM, `SecretProviderClass` hoặc `SecretStore`?
- Có thể tạo Pod với cùng identity để lấy secret không?
- Node/CSI provider plugin có quyền/volume access tới bao nhiêu workloads?
- App process có thể lưu credential xuống log/disk không?
- Backend/KMS failure ảnh hưởng availability thế nào?

**Không có cơ chế “nhúng secret an toàn tuyệt đối”:** phải kết hợp identity, endpoint authorization, least privilege, tenant separation, runtime isolation, telemetry và rotation.

## 10. Kubernetes Secret: dữ liệu, RBAC và mã hóa

### 10.1. `Secret` không phải là ciphertext chỉ vì field `data` dùng base64

Kubernetes Secret API thường biểu diễn bytes trong `data` dưới dạng base64; base64 chỉ là encoding, **không phải encryption**. `stringData` có thể làm manifest dễ viết, nhưng giá trị plaintext trong GitOps/CI log vẫn nhạy cảm và được API server chuyển thành Secret data. Vì vậy:
- Không commit raw Secret `data`/`stringData` vào public/internal Git theo mặc định.
- Không dùng `kubectl get secret -o yaml` để đưa values vào logs/ticket.
- Không gửi base64 rồi coi là an toàn.
- Nếu GitOps phải quản lý Secret, dùng approved encryption/sealing workflow và key management có provenance/recovery; không tự xem sealed/encrypted manifests là miễn kiểm quyền.
- Encryption at rest cho etcd cần được cấu hình theo cluster/provider, không tự có trong mọi self-managed cluster.

### 10.2. etcd và control-plane access

Secret objects có thể được lưu trong etcd. Kiểm:
- Kubernetes API transport TLS và authentication.
- RBAC tối thiểu cho `get/list/watch secrets`.
- Control-plane storage encryption at rest (ví dụ EncryptionConfiguration/KMS integration khi được vận hành).
- KMS key policy/rotation và provider HA.
- Etcd snapshot/backup encryption, retention, access và disposal.
- API audit cho Secret reads/mutations theo policy không log payloads nhạy cảm.
- Những controllers/operators có quyền cluster-wide Secrets và cách chúng được giám sát.

Encryption at rest **không** chặn một Kubernetes principal hợp lệ có quyền `get secrets` qua API, cũng không ngăn Pod process dùng giá trị đã mount.

### 10.3. Quyền gián tiếp thường bị quên

RBAC cho phép `create pods` trong namespace có thể tạo một Pod chạy dưới ServiceAccount có quyền hoặc mount/reference Secret trong namespace, dẫn đến đọc **gián tiếp** tùy policies/admission. Ngoài `get/list secrets`, cần review:
- `create/update/patch pods` và Pod controllers (Deployments/Jobs/DaemonSets).
- `pods/exec`, `pods/attach`, `pods/ephemeralcontainers` subresources.
- `serviceaccounts/token` TokenRequest permissions và impersonation.
- `create/patch rolebindings`, escalation/bind/impersonate verbs.
- `persistentvolumeclaims`/snapshots và backing storage grants.
- `secrets-store.csi.k8s.io`, ESO `SecretStore/ClusterSecretStore` và provider principal controls.

Namespace chưa là strong tenant boundary nếu cùng principal có quyền can thiệp vào Pods và Secrets của tenant khác.

### 10.4. Kubelet/node và Secret volume

Node/kubelet cần quyền lấy/mount Secrets cho Pods được schedule. Một node/CSI plugin compromise có thể ảnh hưởng nhiều workload secrets ở node theo visibility thực. Pod có nhiều containers dùng chung volume nếu cùng mount, nên **không** mount sensitive files vào sidecars không cần. Cân nhắc dedicated node pool/stronger isolation khi tenant threat model yêu cầu.

### 10.5. Manifest không chứa secret value

```yaml
# REVIEW-ONLY: assumes the Secret object already exists securely.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-runtime
      automountServiceAccountToken: false
      containers:
        - name: api
          image: registry.example.invalid/apps/orders@sha256:<APPROVED_DIGEST>
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: orders-db-credential
                  key: connection_url
          resources:
            requests: {cpu: 100m, memory: 128Mi}
            limits: {cpu: 500m, memory: 512Mi}
```

Nếu ứng dụng **không** cần Kubernetes API và cũng không dựa Workload Identity qua projected token, `automountServiceAccountToken:false` là lựa chọn giảm quyền. Nếu cần federation, dùng projected token đúng audience/scope và identity policies, không lấy token mặc định một cách rộng.

### 10.6. Không coi env injection là giải pháp rotation

`DATABASE_URL` ở environment của process thường được nạp khi container start. Sửa `Secret` sau đó **không** tự cập nhật env của running process. Pod mới được tạo có thể nhận value mới, nhưng chạy song song old/new credentials trong rotation window. Plan phải gồm graceful rolling restart, DB credential overlap (nếu backend hỗ trợ), health checks và revoke sau khi các Pods đổi.

## 11. Secret volumes: quyền file, cập nhật và reload

### 11.1. Volume projection mẫu

```yaml
# REVIEW-ONLY: Secret value must be provisioned by a secure process.
apiVersion: v1
kind: Pod
metadata:
  name: orders-volume-review
  namespace: security-lab
spec:
  serviceAccountName: orders-runtime
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: db-credential
      secret:
        secretName: orders-db-credential
        defaultMode: 0440
        items:
          - key: connection_url
            path: db-url
  containers:
    - name: api
      image: registry.example.invalid/apps/orders@sha256:<APPROVED_DIGEST>
      volumeMounts:
        - name: db-credential
          mountPath: /run/app-secrets
          readOnly: true
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

`0440` là file permission theo octal YAML semantics; cụ thể quyền sở hữu/`fsGroup` và behavior trên node/container runtime phải được kiểm trong approved sandbox. Secret volume thường được cung cấp theo cơ chế kubelet và có thể dùng filesystem memory-backed tùy triển khai; không xem nó tự tránh khỏi node compromise.

### 11.2. Rotation của native Secret volume

- Secret volume mounts được Kubernetes cập nhật **theo thời gian**, không đảm bảo đồng bộ tức thời tới từng node.
- Nếu dùng `subPath` để mount riêng một file từ Secret, cập nhật Secret thường **không** được phản ánh tự động tới file đó; cần thiết kế lại mount/restart.
- Ứng dụng chỉ đọc file khi khởi động sẽ giữ credential cũ dù file thay đổi.
- Một số TLS libraries/processes cần reload configuration, reconnect hoặc SIGHUP; quy trình này phụ thuộc app.
- Cần versioning, readiness checks, overlap period và metrics về credential age.
- Secret content có thể tồn tại trong memory, caches, TLS sessions hoặc child processes sau khi mount đổi.

### 11.3. Quyền file không thay app authentication

`readOnly: true` ngăn ứng dụng ghi volume, **không** ngăn app process đọc secret. `defaultMode: 0400`/`0440` giới hạn filesystem access nếu UID/group phù hợp, nhưng root/privileged host processes, CSI/node agents hoặc process có quyền tương đương có thể vẫn truy cập theo trust model.

### 11.4. Phân biệt app startup và secret availability

Nếu Pod cần Secret mà object/provider chưa sẵn, mount hoặc startup có thể thất bại. Đặt alert/troubleshooting trên mount/provider, không sửa bằng cách hard-code fallback password trong Dockerfile hoặc ConfigMap. Thiết kế app retry/backoff/health và fail closed cho actions nhạy cảm.

### 11.5. Sidecar và init container

Init/sidecar không mặc nhiên cần database credential. Mount volume chỉ vào đúng container sử dụng; kiểm Pod spec thực tế, kể native sidecars trong initContainers và ephemeral debugging. Nếu cùng PID/net namespaces hoặc service account permissions, review đường rò rỉ nội bộ Pod.

## 12. External Secrets Operator và Secrets Store CSI: chọn đúng mặt phẳng

### 12.1. External Secrets Operator (ESO) thường làm gì?

ESO là một controller theo dõi custom resources (ví dụ `ExternalSecret`), xác thực tới external secret provider qua `SecretStore`/`ClusterSecretStore`, lấy giá trị và tạo/cập nhật Kubernetes `Secret`. Do đó:
- Secret values hiện diện trong Kubernetes Secret API/etcd.
- RBAC/etcd encryption, backup, audit và Pod mounts vẫn cần bảo vệ.
- Operator/provider identity là một principal nhạy cảm, có thể ảnh hưởng nhiều namespaces.
- `ClusterSecretStore` và reference scope cần governance; không trao quyền quản trị cho tenant tùy ý.
- Refresh interval/provider outage/update behavior và deletion policy phụ thuộc config/controller version.

### 12.2. Manifest ESO chỉ chứa reference

```yaml
# REVIEW-ONLY: requires approved ESO CRDs, store and provider IAM.
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: orders-db
  namespace: security-lab
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: team-secret-store
    kind: SecretStore
  target:
    name: orders-db-credential
  data:
    - secretKey: connection_url
      remoteRef:
        key: teams/orders/db
        property: connection_url
```

API version/field semantics có thể thay theo ESO release; hãy xác minh CRDs của cluster. `remoteRef.key` là đường dẫn tham chiếu, không chứa secret value. Tuy nhiên **tên Secret/path** đôi khi vẫn nhạy cảm, cần review metadata exposure và logging.

### 12.3. Secrets Store CSI Driver

CSI driver và provider có thể mount secret material từ external backend dưới dạng files vào container. Một số cấu hình cho phép **sync** sang native Kubernetes Secret objects; khi bật, lợi ích tránh lưu Secret value ở Kubernetes API/etcd không còn trọn vẹn. Cần xác minh:
- `SecretProviderClass` namespaced/owner.
- Provider identity và IAM scope, workload audience, node plugin permissions.
- Mount lifecycle, rotation/polling config, app reload và driver version.
- Có đồng bộ native Secret không, và ai được `get/list` nếu có.
- Cleanup/unmount/cache/node lifecycle, symlink/`subPath` quirks.
- Provider outage, timeout/retry, HA và audit.
- Per-Pod/tenant isolation; tránh một provider credential cho toàn cluster.

### 12.4. So sánh ESO, CSI và app direct fetch

| Tiêu chí | ESO | CSI | App direct API |
|---|---|---|---|
| Native Kubernetes Secret value tồn tại | Thường **có** | Không nhất thiết; có nếu sync enabled | Không cần |
| Principal truy cập backend | Operator/store principal | Node/provider/workload mapping | App workload identity |
| Runtime delivery | K8s env/volume từ synced Secret | Files mount từ CSI provider | App SDK/HTTPS response |
| Rotation | ESO refresh + kubelet/app behavior | CSI/provider config + app reload | TTL/cache/SDK refresh |
| Storage exposure | API/etcd + Pod/Node | Node/provider/Pod, optional API/etcd | App memory/cache/logs |
| Operational cost | Operator/CRDs/RBAC/HA | CSI/node plugin/provider/driver | SDK, app retries, auth integration |
| Failure scenario | Provider sync lag, stale Secret | Mount/refresh fail | Provider/network unavailable |

### 12.5. Không nhầm “đọc secrets” với “giữ quyền secrets”

Một Pod có thể đọc secret một lần từ provider rồi giữ trong process memory; khi bị compromise, value vẫn accessible. Cần TTL, rotation, audit và thu hồi quyền của **identity** bên cạnh thay password/key.

## 13. Workload Identity và projected ServiceAccount tokens

### 13.1. Identity trước, Secret sau

Thay vì chèn static cloud access key vào Pod, nền tảng có thể liên kết Kubernetes ServiceAccount với cloud principal bằng federation. Khi runtime cần gọi secret manager:
1. Pod có identity namespace/ServiceAccount được chỉ định.
2. Kubernetes phát hành **bound, time-limited token** với audience cụ thể (theo cơ chế TokenRequest/projected volume).
3. Cloud/backend kiểm issuer, audience, subject và trust conditions.
4. STS/external provider cấp temporary credential hoặc API authorization.
5. Pod chỉ đọc exact secret resource được phép; audit ghi workload principal và action.
6. Token/credential hết hạn và được refresh/revoked theo workflow.

Workload identity hỗ trợ giảm sự cần thiết phải quản lý static cloud keys, nhưng không loại bỏ rủi ro khi Pod process bị compromise.

### 13.2. Projected token mẫu cho external backend

```yaml
# REVIEW-ONLY: cloud federation/trust must be separately configured.
apiVersion: v1
kind: Pod
metadata:
  name: orders-identity-review
  namespace: security-lab
spec:
  serviceAccountName: orders-runtime
  automountServiceAccountToken: false
  volumes:
    - name: workload-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 3600
              audience: "https://secrets.example.invalid"
  containers:
    - name: api
      image: registry.example.invalid/apps/orders@sha256:<APPROVED_DIGEST>
      volumeMounts:
        - name: workload-token
          mountPath: /var/run/identity
          readOnly: true
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

`automountServiceAccountToken:false` tắt mount mặc định; projected token **được khai báo tường minh** vẫn có thể dùng cho audience quy định. Backend phải cấu hình trust, validate token claims và map subject tới principal. Không mang token này vào Docker build hoặc dùng audience của Kubernetes API cho một service khác nếu trust model không cho phép.

### 13.3. Trust policy phải chặn identity confusion

- Issuer đúng cluster/identity provider, không tin issuer từ attacker.
- Audience chỉ cho đúng STS/secret backend, không chấp nhận wildcard.
- Subject giới hạn exact namespace/ServiceAccount hoặc được quản lý theo approved selectors.
- Repo/branch/workflow/environment conditions dành cho **CI OIDC** không được trộn với Kubernetes SA claims.
- Credential TTL ngắn, permissions chỉ tới exact secret/data resources.
- Token review/STS trust config được bảo vệ bằng cloud IAM và change approval.
- Audit token exchanges/secret reads; alert khi principal xuất hiện từ cluster/namespace bất thường.
- Quản lý cluster recreation, issuer key rotation và trust policy revocation.

### 13.4. Kubernetes RBAC và cloud IAM là hai kiểm soát khác nhau

Một SA có thể không có quyền `get secrets` trong Kubernetes nhưng vẫn được cloud IAM cấp `GetSecretValue` tới external manager. Ngược lại, SA có quyền K8s API không tự có cloud IAM rights. Hai lớp phải được review/test độc lập.

### 13.5. Quyền tạo Pod là quyền rất nhạy cảm

Chỉ tắt mount token trong một Pod template không ngăn người có quyền `create/patch pods` tạo workload khác với SA rộng nếu admission không chặn. Cần admission policy giới hạn:
- Allowed ServiceAccounts theo workload/namespace/owner.
- Allowed Secret references/CSI providers và restricted stores.
- Disallow privileged/hostPath/runtime sockets.
- Image signer/digest, seccomp/PSA constraints.
- `pods/exec`/ephemeral debug access.
- Node pool placement và tenant labels.
- Roles cho GitOps/CI controllers và controllers chạy cluster-wide.

## 14. Least privilege: Kubernetes RBAC, cloud IAM và ứng dụng

### 14.1. Ma trận quyền theo nhiệm vụ

| Identity | Allowed | Denied |
|---|---|---|
| `orders-runtime` Kubernetes SA | Không cần gọi Kubernetes API cho app order processing | `get/list/watch secrets`, create pods/rolebindings |
| `orders-cloud-runtime` | Read exact `teams/orders/db` secret version | List all secrets, KMS admin, other tenant data |
| `orders-ci-builder` | Read private package namespace trong build job | Production DB, cloud secrets, image signing |
| `orders-ci-release` | Push approved staging digest | Read runtime DB, edit workload SA |
| `orders-gitops` | Update approved Deployment in exact namespace | Create ClusterRoleBinding, modify node pool |
| `platform-csi-operator` | Node/provider access strictly needed | Arbitrary secret reads across tenants if avoidable |
| `SOC-auditor` | Audit metadata and IAM decisions | Dump raw Secret values by default |

### 14.2. RBAC role minh họa: app không cần quyền Secret

```yaml
# REVIEW-ONLY, example of an optional app config-reader role.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: security-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-public-config"]
    verbs: ["get"]
```

Role này **chưa cấp quyền** cho ai cho tới khi có RoleBinding phù hợp; nếu app hoàn toàn không gọi Kubernetes API, không cần cả Role này. `get` trên ConfigMap với `resourceNames` khác `list/watch` mọi ConfigMaps. Cần review ConfigMap values cũng không chứa secrets.

### 14.3. Cloud IAM example dưới dạng policy intent

```yaml
# REVIEW-ONLY internal policy intent; not a real cloud IAM syntax.
principal:
  cluster: "sandbox-example"
  namespace: "security-lab"
  service_account: "orders-runtime"
allowed:
  action: ["secretmanager.readVersion"]
  resources: ["teams/orders/db"]
denied:
  action: ["secretmanager.listAll", "kms.admin", "storage.buckets.delete"]
  resources: ["*"]
conditions:
  audience: "https://secrets.example.invalid"
  trust_issuer: "<APPROVED_CLUSTER_ISSUER>"
  token_ttl_max_seconds: 3600
```

Actual cloud IAM semantics, resource name syntax, deny support và condition keys tùy provider. Không copy policy intent này sang provider console và giả đã có enforcement.

### 14.4. Kubernetes RBAC audit và `auth can-i`

```bash
# Read-only checks on current principal in an authorized sandbox.
kubectl config current-context
kubectl -n security-lab auth can-i get pods
kubectl -n security-lab auth can-i get secrets
kubectl -n security-lab auth can-i create pods
kubectl -n security-lab auth can-i create rolebindings
kubectl -n security-lab get serviceaccounts
kubectl -n security-lab get roles,rolebindings
```

`kubectl auth can-i` mặc định hỏi về **current actor**, không tự là quyền của `orders-runtime`. Kiểm SA thực bằng platform-provided RBAC review, authorized impersonation hoặc policy test fixtures; `--as` đòi impersonation permission và không nên dùng để “thử” ngoài scope.

### 14.5. Runtime app least privilege không chỉ là RBAC

Process chạy với UID thấp, drop Linux capabilities, seccomp, read-only rootfs, resource limits, bounded network egress, DB row-level scope, KMS read-only và short-lived credentials. Một lỗi RCE vẫn có thể truy cập data đã được phép cho process; giảm blast radius phải theo **actual accessible data**.

## 15. Network, admission và runtime controls cho secret delivery

### 15.1. Network segmentation

- Build worker chỉ egress tới approved source/dependency/registry endpoints theo exact stage.
- Signing/promotion job chỉ access signing service và approved registry paths.
- Runtime Pod chỉ tới DB, DNS, telemetry và secret manager endpoints cần thiết.
- Deny cross-namespace/tenant network khi threat model yêu cầu, cùng app auth.
- Không dựa duy nhất vào `NetworkPolicy` nếu CNI không enforce hoặc cloud metadata/Node paths ngoài coverage.
- Bảo vệ secret provider endpoints bằng TLS/mTLS hoặc approved authentication, không gửi token qua HTTP plaintext.

### 15.2. NetworkPolicy fragment minh họa

```yaml
# REVIEW-ONLY. Actual DNS labels/CNI/cloud SG vary; verify enforcement.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-egress-approved
  namespace: security-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes: ["Egress"]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-db
      ports:
        - protocol: TCP
          port: 5432
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

Ví dụ không bao gồm egress tới external secret backend; nếu app direct API cần backend đó, phải bổ sung **approved route/policy** theo topology thực. Native NetworkPolicy không tự match domain name và các policies cho phép traffic có tính **cộng dồn**. Một policy egress khác rộng hơn có thể phá giả định default-deny; kiểm effective policies và CNI behavior.

### 15.3. Admission controls hỗ trợ gì?

Policy-as-code/admission có thể:
- Cấm `privileged`, host mounts, dangerous capabilities, `hostNetwork`.
- Bắt non-root/seccomp/readonly filesystem khi phù hợp.
- Chỉ chấp nhận pinned image digest và signer/provenance được duyệt.
- Chặn Secret object literal hoặc plaintext-looking env `value` theo quy tắc tổ chức, biết false positives.
- Hạn chế `envFrom` import toàn bộ Secret không cần thiết.
- Kiểm allowed ServiceAccounts, CSI `SecretProviderClass` references và token projected audiences.
- Chặn unauthorized workloads on sensitive node pools.
- Kiểm đúng policy bindings/namespace exemptions/subresources và failure behavior.

Không hạ Pod Security Admission để “debug” Secret mount. Admission có thể chặn cấu hình xấu, nhưng không thay source/CI scanning hoặc runtime secret manager authorization.

### 15.4. Runtime monitoring và data minimization

Theo dõi: unexpected Secret API `get/list/watch`, projected token exchange failures, external secret access theo principal, Pod exec/ephemeral container, CSI/ESO sync errors, ServiceAccount changes, token age/expiry, unusual egress. **Chỉ log metadata:** identity, action, resource ID, result, timestamp. Không ghi raw Secret values, token, private key, full `DATABASE_URL` hoặc headers chứa auth vào SIEM.

### 15.5. Availability constraints

Secret provider unavailable có thể làm Pod startup fail hoặc app không refresh được. Không giải quyết bằng cách hard-code “backup password” vào image. Thiết kế HA/retry/backoff, TTL/cached token bounds, preflight health, circuit breaker, grace period và fail-closed choices tùy nghiệp vụ. Có alert khi credential gần hết hạn hoặc CSI sync/reload bị lỗi.

## 16. Rotation, revocation và readiness

### 16.1. Rotation là một giao thức, không phải một thao tác

Một quy trình đổi DB credential có thể gồm:
1. Tạo credential mới có scope tương đương hoặc hẹp hơn (backend).
2. Bật khoảng **dual credentials** nếu DB/provider hỗ trợ.
3. Cập nhật external manager hoặc native Kubernetes Secret đúng channel.
4. Xác nhận Pod có được value mới qua env restart/file reload/app fetch.
5. Test positive business request/DB connection với credential mới.
6. Đảm bảo không còn Pods/jobs/retries dùng old credential.
7. Revoke old credential và verify old access bị từ chối (dùng test principal/dummy credential được phép, không đăng nhập trái phép).
8. Theo dõi auth failures, SLO, telemetry, clean up tickets/TTL.

Không phải backend nào hỗ trợ dual password/overlap; ứng dụng có thể cần rolling restart/quorum/maintenance window. Thiết kế trước khi xoay key, không hứa zero downtime mặc định.

### 16.2. Bảng cập nhật theo delivery

| Delivery | Khi backend đổi secret | Điều cần làm |
|---|---|---|
| BuildKit secret mount | Không ảnh hưởng image đã build; token CI mới dùng ở jobs tiếp theo | Revoke leaked old token, kiểm cache/CI logs và trust scope |
| K8s Secret via env | Existing process vẫn giữ env cũ | Rolling restart/redeploy, monitor overlap |
| K8s Secret volume | Kubelet cập nhật eventually; app có thể cache value | Watch/reload/reconnect, tránh `subPath` nếu cần live update |
| ESO → native Secret | ESO refresh theo config rồi kubelet/app handling | Check external sync status, Secret update, Pod reload |
| CSI mount | Provider/driver optional rotation, app may cache | Verify feature, rotation metrics and app reload |
| Direct API with Workload Identity | Backend token version/permissions có hiệu lực theo API/TTL | App refresh, credential cache bounds, audit |
| Projected KSA token | Kubelet rotates bound token trước expiry theo cơ chế runtime | SDK phải reread token file/refetch; backend trust issuer/audience |

### 16.3. Khi Pod dùng token quá hạn

Một client khởi động, đọc projected token một lần vào string static rồi reuse mãi có thể thất bại khi token hết hạn dù file projection đã rotate. SDK/provider integration phải hỗ trợ refresh. Theo dõi 401/403/STS token exchange failures và credential age; không giải quyết bằng static token dài hạn.

### 16.4. Khi credential đã lộ

Quy trình ưu tiên: **contain → revoke/rotate → scope audit → rebuild/replace artifacts → verify → monitor**. Rebuild image loại Secret khỏi phiên bản mới nhưng không tự thu hồi token đã lộ trong lịch sử image/registry/logs; phải revoke. Nếu token từng có quyền push/sign production, kiểm artifact integrity, registry audit, signer trust/revocation và downstream consumers.

### 16.5. Rotation game day an toàn

Dùng **dummy DB account hoặc mock provider trong sandbox**, không xoay credential production để học. Test:
- App đang dùng credential A.
- Backend cung cấp B trong maintenance/reload procedure.
- App xác thực thành công với B.
- A bị vô hiệu hóa trong test backend.
- Không có token A trong logs/image/CI artifacts.
- Liveness/readiness và error budget đạt kỳ vọng.
- Rollback/incident playbook có người phê duyệt.

## 17. Kiểm tra image, layers, metadata và cache để phát hiện Secret leak

### 17.1. Một file đã bị xóa vẫn có thể tồn tại trong layer

Khi scanner hoặc reviewer tìm thấy `/tmp/key` trong image layer cũ, **đừng** báo an toàn chỉ vì container filesystem cuối không thấy file. Các artifact cần xét:
- OCI manifest, config labels/environment/history.
- Layer tarballs và whiteout semantics.
- Inline/remote BuildKit cache exporters.
- Build logs/CI step output.
- SAST/secret scanning của source, artifacts và generated config.
- Package manager cache (npm, pip, Maven, Git credential helpers).
- Signed attestations/SBOM/provenance metadata nếu scripts ghi values.
- Registry copies, mirrors và old tags/digests/rollback artifacts.

### 17.2. Lệnh read-only có mục tiêu

```bash
# REVIEW ONLY on an authorized test image that contains NO real credentials.
docker image inspect <APPROVED_LOCAL_IMAGE_ID> \
  --format '{{json .Config.Env}}'
docker history --no-trunc <APPROVED_LOCAL_IMAGE_ID>

# On a Kubernetes sandbox, check only references/identities, not Secret values.
kubectl config current-context
kubectl -n security-lab get deploy orders-api -o wide
kubectl -n security-lab get pods -l app=orders-api -o wide
```

Output `inspect`/`history` đôi khi **chứa token thật** nếu image bị cấu hình sai. Không dán raw output vào tickets/chat; chạy chỉ trên image synthetic/được cho phép, review redaction trước khi chia sẻ. **Không** lấy local absence làm bằng chứng remote cache/registry đều sạch.

### 17.3. Kiểm dạng mẫu thay vì lộ value

Dùng policy/secret scanner với known fake marker như `FAKE_SECRET_MARKER_DO_NOT_USE` trong fixture. Lưu kết quả `found/not found` và path/category, **không** in Secret bytes. Với production scanner, dùng built-in redaction và restricted evidence storage.

### 17.4. Nếu scanner báo “potential secret” nhưng là test fixture

False positives có thể gồm checksum, public key, GUID, placeholder hoặc synthetic sample. Triage bằng:
- Source path và file type.
- Entropy/pattern context.
- Whether actual credential accepted by real backend (không tự test token trái phép).
- Owner-approved test marker proof.
- Git history/build context/cache coverage.
- Expiry policy nếu test credential có thật.
- Disposition có reviewer thay vì global exclusion regex rộng.

### 17.5. Quét hiện tại không đủ khi sự cố đã xảy ra

Nếu image A trước đây chứa token thật, image B giờ sạch không chứng minh không ai đã pull A. Phải điều tra registry access logs, cache copies, OCI tags/digests, CI artifacts, secret backend audit; rotate/revoke token trước và trong khi clean up.

## 18. Artifact integrity: Secret không chỉ là confidentiality

### 18.1. Credential có quyền ghi còn gây supply-chain compromise

Lộ **read-only package token** có thể mở lộ private source; lộ **registry push/sign token** có thể cho phép sửa artifact hoặc provenance. Phân loại impact theo action/resource:
- Read private packages/source → confidentiality/IP.
- Push/retag/delete image → integrity/availability downstream.
- Sign trusted artifacts → trust-root integrity rất cao.
- Edit deployment/GitOps manifest → production control-plane risk.
- Read runtime DB/KMS → customer data risk.
- Update external Secrets → có thể chiếm application/data plane.

### 18.2. Ký image chỉ chứng minh đúng câu hỏi

Signature verification trả lời: artifact digest được ký bởi identity/key phù hợp policy, nếu signing trust được giữ. Nó **không** chứng minh image không chứa secrets, mọi packages an toàn, builder không bị compromise hoặc runtime Pod không có quyền quá rộng. Cần kết hợp signed provenance/SBOM, CI trust, secret scan và admission.

### 18.3. CI-to-registry flow

```mermaid
flowchart TD
    CODE["Protected commit"] --> CI["Isolated build worker"]
    CI --> DEP["Fetch private deps via scoped temporary secret"]
    DEP --> IMG["OCI image digest"]
    IMG --> SCAN["SCA + secret scan + SBOM"]
    SCAN --> SIGN["Protected signing identity"]
    SIGN --> PROMOTE["Digest-preserving promotion"]
    PROMOTE --> REG["Approved registry"]
    REG --> ADMIT["Admission: digest + signer + Pod policy"]
    ADMIT --> POD["Runtime Pod with separate identity"]
    POD --> SEC["Scoped runtime Secret/Workload Identity"]
```

### 18.4. Gating rules minh họa

```text
Release gate must DENY when:
  untrusted source branch attempts production signing
  digest not approved or signature/provenance cannot be verified
  required secret scan has confirmed leak
  Dockerfile uses prohibited ARG/ENV/COPY secret patterns
  deployment tries to mount prohibited identity/Secret path
  runtime ServiceAccount violates least-privilege matrix

Gate must ALLOW when:
  approved commit/build/signature matches digest
  build auth was scoped to allowed dependency read
  no confirmed secret exposure in tested artifact/scope
  workload identity/Pod security controls match policy
```

Không diễn giải "secret scan không phát hiện" là bảo đảm tuyệt đối; phải ghi coverage và exceptions. Không chỉ dùng regex `PASSWORD` để phát hiện Secret vì secret name có thể khác và false positives có thể nhiều.

## 19. CI untrusted code, ephemeral runners và cache poisoning

### 19.1. Builder là môi trường có quyền đặc biệt

CI builder thường có network access, dependency credentials, write access tới artifact registry và có thể chạy scripts từ dependencies hoặc source. Mã “chỉ dành để build” có thể chạy tùy ý thông qua:
- package install hooks/postinstall scripts;
- custom Makefile, Gradle/Maven/npm/pip scripts;
- generated code processors;
- CI action/plugin từ bên ngoài;
- build cache layers hoặc restored workspace;
- shell script trong untrusted PR.

Vì vậy secret mount **chỉ an toàn tương đối** nếu không cấp nó cho untrusted scripts không cần thiết.

### 19.2. Phân tách jobs theo độ tin cậy

```text
Job A — PR validation (untrusted):
  isolated ephemeral runner
  no production secrets/OIDC role to prod
  public/test dependencies, synthetic fixtures
  no registry push/sign

Job B — approved protected build:
  reviewed commit / protected branch
  short-lived read-only private dependency credential
  scoped builder network/cache access
  produce immutable image digest

Job C — release and signing:
  verify Job B artifact/attestations
  protected release approval
  isolated signing identity with exact digest scope
  promote to approved registry

Job D — deployment:
  GitOps/deploy role limited to app namespace/controller
  no application DB Secret values
  verify admission and runtime identity
```

### 19.3. Cache không phải vùng đáng tin mặc định

Cross-project shared cache có thể bị poisoned nếu untrusted jobs được ghi vào cache được trusted build import. Quản lý:
- Cache namespace theo trust level/project/branch.
- Producer identity và integrity of cached artifact.
- Remote cache ACL/read/write và retention.
- Cache mode `max` chứa build-stage artifacts nhiều hơn; cần review secret leak scope.
- Provenance verification; không coi `cache hit` là package/source verification.
- Cleanup khi có incident và khả năng old credentials/data trong cache snapshots.

### 19.4. Self-hosted runner persistence

Nếu runner được dùng lại giữa jobs, filesystem, Docker daemon, BuildKit cache, container layers, sockets hoặc local cloud credentials có thể còn tồn tại. Dùng ephemeral/immutable runners khi khả thi, không dùng shared privileged Docker socket cho untrusted jobs, hạn chế outbound và thực hiện isolation cleanup có audit.

### 19.5. Negative test cho workflow gate

Giả lập bằng policy test:
- PR từ fork yêu cầu protected secret ⇒ DENY.
- Non-protected branch yêu cầu signing role ⇒ DENY.
- Approved release job dùng đúng OIDC issuer/subject/audience ⇒ ALLOW.
- Same job nhưng audience khác ⇒ DENY.
- Registry token read-only cố push ⇒ DENY.
- Runtime SA credential được đưa vào build job ⇒ POLICY FAIL.

Không thử dùng credential production để chứng minh deny; test policy compiler/IAM simulator hoặc synthetic dummy principal.

## 20. Ngăn lộ Secret trong logs, metrics và error handling

### 20.1. Những đường log dễ quên

- Shell `set -x` in commands với token expanded.
- `curl -v`, HTTP client debug logging có thể in Authorization headers.
- Package manager/network debug log ghi URL chứa credentials.
- Build step echo env, `printenv`, error dumps, stack traces.
- CI job summaries, annotations, test reports, artifacts.
- Kubernetes events/app logs có exception chứa `DATABASE_URL`.
- APM tracer baggage/tags, exporter attributes hoặc request headers.
- Crash/core dumps và memory snapshots.
- Generated config files trong package distribution hoặc runtime diagnostics.

### 20.2. Log đúng mục đích

Log **metadata**: action, principal, resource ID, auth result, UTC time, request ID, token age/expiry (không giá trị), digest, image signer. Redact/tokenize:
- `Authorization` headers, cookies, `Set-Cookie`;
- URL query values và connection strings;
- private key/cert bytes và env values;
- actual SecretManager response body;
- account/customer identifiers theo privacy scope.

### 20.3. Không tin CI masking làm bảo mật tuyệt đối

Log masking chỉ giảm accidental disclosure theo patterns biết trước. Secret có thể bị encode/chunk, xuất dưới dạng derived values, tràn qua artifacts hoặc network exfiltration. Cần **ngăn không cần cấp** secret cho job untrusted và hạn chế outputs/network, không dựa vào regex masking.

### 20.4. Xác minh bằng marker giả

```text
Fixture secret value: FAKE_SECRET_MARKER_DO_NOT_USE_123
Goal:
  CI logs do not contain this marker.
  Image config/history/layers do not contain this marker.
  Test results and artifacts do not contain this marker.
  Scanner reports a deliberate bad fixture in negative tests.
  Real credentials are never used in validation.
```

Marker phải là chuỗi hoàn toàn không có giá trị truy cập. Nếu công cụ log scanner hiển thị giá trị detector match, chỉ dùng fixture giả hoặc chỉ ghi `redacted`.

## 21. Rotation và incident response khi credential bị lộ

### 21.1. Ba câu hỏi ban đầu

1. **Bí mật gì?** Read-only package token, registry push key, runtime DB password, cloud workload token hay signing key?
2. **Ở đâu?** Source commit, CI log, image layer/cache, registry, Pod env/volume, etcd backup, node filesystem?
3. **Ai có thể dùng?** Scope, permission, expiry, replication/mirrors và số workloads sử dụng cùng credential?

### 21.2. Quy trình IR đề xuất

```mermaid
flowchart TD
    ALERT["Confirmed or suspected credential exposure"] --> IDENT["Identify credential type, owner, scope and timeline"]
    IDENT --> PRES["Preserve sanitized evidence + registry/CI/IAM audit"]
    PRES --> CONT["Scoped revoke/disable and containment"]
    CONT --> ROT["Issue replacement credential/identity"]
    ROT --> ART["Rebuild secret-free artifact; quarantine old digests/caches"]
    ART --> DEP["Redeploy by approved new digest"]
    DEP --> TEST["Positive/negative authorization and functionality tests"]
    TEST --> AUD["Audit uses of old token and related artifacts"]
    AUD --> POST["Post-incident review and preventive gates"]
```

Thứ tự cụ thể có thể cần song song hoặc emergency containment trước khi thu đủ evidence. Incident commander phê duyệt để giảm thời gian attacker có thể sử dụng token. Không xóa logs hoặc artifact trước khi preservation theo policy.

### 21.3. Khi token registry push/sign bị lộ

Ngoài rotation:
- Audit pushes, tags, manifest digests, deletions và signer events trong cửa sổ ảnh hưởng.
- So release approvals và provenance đối với artifacts đã được consumers pull.
- Khoanh vùng poisoned image possibility.
- Thu hồi trust khi signing key/identity thực sự bị compromise; làm theo cơ chế provider/PKI.
- Rebuild/verify/redeploy affected artifacts có digest mới nếu cần.
- Không cho rằng xóa key hiện tại làm signatures cũ không còn được tin; verify revocation policy và key trust store.
- Cân nhắc thông báo downstream consumers theo hợp đồng/IR policy.

### 21.4. Khi DB password runtime bị lộ

- Xác định Pod/SA/DB role và dữ liệu mà role truy cập.
- Revoke/rotate DB password, giải quyết overlapping credentials/restarts.
- Audit DB access (theo principal/query metadata và data classification, không dump sensitive rows).
- Giảm quyền và network routes; điều tra app/runtime compromise.
- Rebuild chỉ khi image hoặc code bị ảnh hưởng; không tự giả build là nguồn rò rỉ.

### 21.5. Khi image layer từng chứa token

- Revoke token trước khi chỉ tập trung dọn image.
- Xác định exact old digests/tags/mirrors, pull logs và cache exporters.
- Preserve evidence rồi quarantine/restrict old artifacts theo policy.
- Build fresh image từ source sạch, scan secret marker, sign/promote digest mới.
- Kiểm các deployments/rollbacks không còn dùng affected digest.
- Review CI build context, Dockerfile, logs, backup và access controls.

### 21.6. Khi OIDC trust policy quá rộng

Không có static key để rotate không nghĩa không có incident. Nếu cloud role có thể được mint bởi untrusted CI branches hoặc arbitrary KSA:
- Thu hẹp issuer/audience/subject/claims trust policy.
- Audit temporary credentials đã cấp và actions xảy ra.
- Revoke sessions/tokens nếu backend hỗ trợ; giới hạn TTL.
- Tách CI/runtime roles, owner approvals và update admission.
- Test chính xác principal hợp lệ được ALLOW, principal sai context bị DENY.

## 22. Secret access audit: đọc metadata, không đọc value

### 22.1. Các event cần quan sát

| Data source | Event useful | Điều không cần ghi |
|---|---|---|
| Kubernetes audit | Actor/verb/resource Secret read/update, Pod/SA creation | Secret `data`/`stringData` payload |
| Cloud secret manager | Principal/secret version/action/result/time | Actual secret value |
| Cloud STS/OIDC | Issuer/subject/audience exchange metadata, grant | Raw bearer token |
| CSI driver/provider | Mount/rotation/permission/error | Mounted private key bytes |
| ESO controller | Sync status, refresh errors, owner | Raw provider response |
| CI/registry | Job identity, artifact digest, token scope, pull/push/sign | Token or credential helper content |
| App metrics | Credential refresh age, expiry errors, auth status | `DATABASE_URL`, API key |
| Network flow/proxy | Destination/port/verdict/bytes, process identity | Authorization headers or full URL queries |

### 22.2. Phát hiện hành vi bất thường

- `orders-runtime` đột nhiên gọi Kubernetes `list secrets` dù không có nhu cầu.
- OIDC token exchange từ branch hoặc cluster subject không được approved.
- Secret backend read requests tới resource của tenant khác.
- Secret rotation error tăng, nhiều Pods dùng stale credentials.
- Build job truy cập production secret manager bất thường.
- Registry push/sign từ PR pipeline hoặc ngoài release window.
- User/service identity tăng `pods/exec` hoặc tạo privileged Pod.
- High-volume secret reads hoặc policy changes ngoài maintenance.

Một denial/403 không chứng minh data đã bị đọc; một `get` thành công chứng minh API trả response theo audit scope nhưng không tự cho biết data đã exfiltrate. Correlate actor, Pod UID, node, process, network và backend audit.

### 22.3. Quyền logs và privacy

RBAC của SIEM và audit backend là phần của security architecture; secrets names/metadata, internal resource IDs và access patterns cũng có thể nhạy cảm. Retention, region và cross-team queries phải tuân data policy. Khi cần incident evidence chi tiết hơn, sử dụng controlled forensic workflow thay vì log values mặc định.

## 23. Các trường hợp đặc biệt dễ bỏ sót

### 23.1. Init/sidecar/ephemeral containers

Bất kỳ container trong Pod có volumeMount tới Secret đều có thể đọc nội dung theo filesystem permissions, không phụ thuộc đó là main, init hay sidecar. Ephemeral debugging container có thể truy cập process/volumes tùy platform/security settings; bảo vệ RBAC `pods/ephemeralcontainers` và review PodSpec live.

### 23.2. Shared process/network namespaces

Containers cùng Pod thường chia sẻ network namespace, nên NetworkPolicy không tự tách localhost giữa sidecar và app. Nếu credential phải được truy cập chỉ bởi app container, mount path/UID/GID/container boundary và app auth phải được đánh giá; đưa adversarial tenants vào cùng Pod là thiết kế rủi ro.

### 23.3. CronJobs và short-lived batch

Job có thể start trước/sau rotation và giữ env credential cũ. Kiểm pods cũ còn chạy, retry/backoff, TTL cleanup, Job identity và concurrency. Không cấp cloud role quá rộng cho batch vì “chỉ chạy vài phút”; token trong logs/artifacts có thể tồn tại lâu hơn Job.

### 23.4. Shared PVC, snapshots và backups

Ứng dụng có thể copy secret file từ mount sang PVC hoặc application cache. Tắt mount chưa xóa copies; kiểm PVC snapshots, backup, object storage và log artifacts trong incident scope. `readOnlyRootFilesystem` không làm writable PVC trở thành read-only.

### 23.5. Node-specific runtime implementation

Kubelet/CRI/CSI driver, OS, container runtime và secret volume projection behavior cần verified per node pool. Không suy từ một Pod sandbox trên node A rằng GPU/node B có cùng settings, agent permissions và CSI rotation coverage.

### 23.6. External DB IAM auth không loại hết secrets

Cloud IAM database authentication có thể cấp short-lived token thay password cố định, nhưng workload vẫn xử lý bearer token trong memory/network. Cần TLS, scoped DB user/table, token refresh, issuer/audience binding và throttling; một Pod RCE vẫn có thể gọi DB trong phạm vi được phép.

### 23.7. Multi-tenant namespaces và operator trust

ESO controller hoặc CSI provider dùng cluster-scoped permissions có thể thấy nhiều Secret references. Tenant có quyền tạo `ExternalSecret`/`SecretProviderClass` hoặc sửa ServiceAccount phải bị giới hạn tới exact external paths. Tách environment/prod/staging và namespaces; review admin impersonation và operator admission policy.

### 23.8. GitOps encrypted secrets

SealedSecrets/SOPS hoặc GitOps encryption có thể bảo vệ ciphertext trong Git, nhưng:
- Key/control-plane và decrypt controller cần bảo vệ.
- Sau decrypt, Kubernetes Secret có thể nằm trong etcd/Pod.
- CI logs và generated manifests có thể lộ plaintext nếu pipeline sai.
- Một ciphertext có thể bị replay/được giải mã ở namespace khác tùy implementation.
- Key rotation/recovery và review access vẫn cần.

Đừng coi “file có phần extension .enc” là proof content encrypted đúng policy.

## 24. Kiến trúc tham khảo: orders-api từ CI tới runtime

### 24.1. Giả định

- `orders-api` chạy trên Kubernetes, không cần đọc Kubernetes API.
- Build cần một private package; runtime cần DB credentials và gửi telemetry.
- CI có protected branch và OIDC federation; PR jobs không nhận secrets.
- Registry yêu cầu digest/signature được duyệt.
- Runtime identity được scope tới exact external secret path hoặc K8s Secret được provision bởi operator.
- Không có quyền registry push/sign trong Pod.
- Một database test dùng dummy accounts cho lab và một production DB do owner quản lý.

### 24.2. Tách các credentials

```text
BUILD:
  identity: CI job for approved protected commit
  private package credential: read-only, short-lived
  layer/config: NO secret value
  output: signed image digest + SBOM + scan result

RELEASE:
  identity: restricted release principal
  registry: push/promote exact approved digest
  sign: protected signer, no runtime DB role

RUNTIME:
  identity: serviceaccount security-lab/orders-runtime
  Kubernetes API token: not auto-mounted if app doesn't need API
  DB auth: scoped external secret or backend-generated IAM token
  allowed paths: DB + DNS + approved telemetry
  denied: registry push/sign, cross-tenant secrets, arbitrary cloud APIs

AUDIT:
  CI/registry identity; runtime Pod UID/cloud principal; rotations;
  controls and policy test results with UTC timestamp
```

### 24.3. Dòng kiểm chứng

```mermaid
flowchart TD
    CODE["Reviewed protected source"] --> BUILD["BuildKit: scoped private dep secret"]
    BUILD --> CHECK{"Secret free image/config/layers/logs?"}
    CHECK -->|"No"| FAIL["Fail gate, revoke/rotate exposed credentials"]
    CHECK -->|"Yes"| SIGN["SBOM, scan, signed digest"]
    SIGN --> PROMOTE["Authorized registry promotion"]
    PROMOTE --> ADMISSION["Admission verifies image and Pod policy"]
    ADMISSION --> SA["Dedicated runtime ServiceAccount"]
    SA --> ID["Workload Identity / secured K8s Secret"]
    ID --> DB["Scoped database access"]
    DB --> ROT["Short-lived/rotatable and audited"]
    ROT --> TEST["Positive and negative regression tests"]
```

### 24.4. Decision record

| Quyết định | Lý do | Kiểm chứng |
|---|---|---|
| Không dùng ARG/ENV cho private package token | Metadata/layer leakage | Dockerfile scan + image history/config |
| BuildKit secret mount đúng RUN | Ephemeral build dependency access | Secret-scoped CI fixture |
| Production DB credential cấp runtime | Không chia sẻ build trust | Release vs Pod identity matrix |
| Dedicated Pod SA | Giảm API/tenant blast radius | Live spec/RBAC mapping |
| External provider/K8s volume theo app capability | Rotation và key lifecycle | File/env refresh test |
| Default-deny + scoped egress | Giảm exfil/control plane access | Positive/negative dummy network tests |
| Signed digest + admission | Ngăn unapproved artifact | Digest/attestation/admission test |
| Audit + planned rotation | Dễ phát hiện/khôi phục khi lộ | IR tabletop và evidence bundle |

## 25. Kế hoạch kiểm chứng: what to prove, not just what to configure

### 25.1. Bốn mức bằng chứng

| Mức | Ví dụ | Không nên suy |
|---|---|---|
| **Intent** | Dockerfile, Helm/Kustomize template, IAM policy draft | Đã enforce |
| **Configured** | CI job settings, live PodSpec, SecretStore, admission binding | Runtime process/provider thật đã dùng |
| **Observed/enforced** | Build logs redacted, IAM audit ALLOW/DENY, CNI verdict, Pod imageID, rotation event | Mọi đường khác cũng an toàn |
| **Verified over lifecycle** | Regression suite, expiry/revocation, all Pod/node coverage, runtime metrics | Không thể xảy ra compromise tương lai |

Một kết quả “PASS” phải ghi *đang kiểm điều kiện nào ở phạm vi nào*; “UNKNOWN” không đồng nghĩa FAIL nhưng cần owner/priority.

### 25.2. Bộ negative tests tối thiểu

1. Source có `.env` dummy bị yêu cầu COPY vào final image ⇒ gate **DENY**.
2. Dockerfile dùng `ARG PROD_DB_PASSWORD` trong build ⇒ policy **DENY**.
3. PR untrusted yêu cầu production OIDC role ⇒ IAM/CI policy **DENY**.
4. Build job dùng registry read token để push ⇒ registry policy **DENY**.
5. Runtime Pod yêu cầu CI signer credential ⇒ admission/secret mapping **DENY**.
6. Runtime SA yêu cầu `list secrets` namespace khác ⇒ RBAC policy **DENY**.
7. Runtime Pod chọn privileged/hostPath ⇒ PSA/admission **DENY**.
8. Pod sai SA/namespace request external secret path ⇒ provider IAM **DENY**.
9. Dùng credential test đã revoked tại mock backend ⇒ authentication **DENY**.
10. Build image B sau fixed Dockerfile nhưng old digest A còn trong runtime ⇒ closure **DENY**.

**Thực hành an toàn:** dùng fixture hoặc policy simulator có quyền phù hợp; không cố tạo unauthorized access thật vào tenant/production.

### 25.3. Bộ positive controls

- Build approved private package với short-lived **dummy** read token.
- Approved branch release can fetch dependencies; PR job still cannot.
- Approved OCI digest signature/provenance validated.
- Orders Pod hoạt động với exact dedicated SA và non-root permissions.
- App gọi approved DB/secret path hoặc mock provider, auth thành công.
- Pod vẫn truy cập approved DNS/telemetry under egress policy.
- Rotation test từ dummy credential A tới B không làm sai business workflow.
- Logs/metrics có metadata đủ điều tra nhưng không có secret values.

### 25.4. Khi môi trường không hỗ trợ policy simulator

Nếu không có quyền/dụng cụ chạy test, dùng cấu hình đã export/synthetic test transcript, đánh dấu **CONFIG REVIEW PASS, ENFORCEMENT UNKNOWN**. Người học không được nâng unknown thành verified, không xin cluster-admin hoặc xóa policy để “chứng minh”.

### 25.5. Time-of-check và time-of-use

Build time và runtime có thể cách nhau nhiều giờ/ngày; image tag, CI role trust, Node state, Pod UID hoặc external secret value có thể đổi. Ghi snapshot UTC, exact digest, actor IDs và revalidate sau rollout/rotation, không dùng một screenshot cũ để đóng mọi lần deploy sau.

## 26. Failure modes và thiết kế fail-closed

### 26.1. Lỗi có thể xuất hiện trong từng phase

| Phase | Failure | Phản ứng an toàn |
|---|---|---|
| Build | Private package secret chưa có | Fail job với `required=true`; không hard-code fallback |
| Build | Dependency registry unavailable | Retry bounded/verify cached artifact provenance |
| Build | Log chứa marker nhạy cảm | Fail gate, redact/quarantine logs và đánh giá leak |
| Build | Untrusted PR được cấp prod OIDC | Block release, audit trust claims và sessions |
| Sign | KMS/signing service unavailable | Không skip signing để deploy production |
| Deploy | Untrusted digest/admission denies | Reject deployment, keep previous approved healthy version |
| Runtime | Native Secret missing | Pod startup failure alert; không đưa password vào ConfigMap |
| Runtime | CSI provider cannot mount | Alert/mount error; safe restart/backoff, not hard-coded fallback |
| Runtime | External manager network outage | Defined bounded cache/grace policy, observable failures |
| Runtime | Env credential changed at backend | Restart/rolling rollout or app compatible rotation |
| Runtime | Projected token expires, SDK stale | Reload token/refresh STS before expiry |
| Runtime | SA permissions unexpectedly broad | Block/restrict identity and investigate cloud/K8s audit |
| Incident | Credential in old layer | Revoke; preserve/quarantine old digest/caches |
| Incident | Database password revoked mid-traffic | Graceful overlap or controlled availability response |

### 26.2. Fail closed cần được phân biệt với outage vô kế hoạch

Fail closed nghĩa không âm thầm bypass authorization khi Secret backend hỏng. Tuy nhiên hệ thống phải có SLO/HA/degraded mode rõ để giảm downtime:
- Frontend có thể trả lỗi có kiểm soát.
- Read-only endpoints có thể tiếp tục nếu không cần affected credential.
- Unauthenticated write phải bị chặn.
- Apps có thể cache short-lived token theo approval, không indefinite.
- DNS/network policy không bị mở toàn Internet để “khắc phục nhanh”.
- Secret error được tách khỏi business errors để SRE triage.

### 26.3. Không dùng fake secret trong production fallback

Một app có fallback `DB_PASSWORD=default` làm tests pass nhưng phá security control. Lab có thể dùng fake marker trong isolated mock service, còn production config phải fail khi Secret không được provision và không echo values.

### 26.4. Runtime compatibility tests

- Filesystem permissions đúng UID/GID.
- Mount path/`subPath` behavior.
- Rotation với long-lived DB connections/pools.
- CSI/ESO provider version, scopes và retry.
- Startup race khi Secret chưa được đồng bộ.
- Scaling lên nhiều Pods/nodes; one-node test chưa đủ.
- Process memory/cache credential lifetime.
- Short-lived identity token expiration/reload.
- Cloud outage và KMS rate limits.
- Secrets across regions/tenants and residency.

## 27. Mẫu risk register cho credential paths

### 27.1. Ghi một risk record theo trust boundary

```yaml
# Internal record example; not a Kubernetes resource.
risk_id: "SEC-EXAMPLE-002"
service: "orders-api"
environment: "sandbox"
data_class: "synthetic"
path: "CI build -> private package registry"
identity: "ci-approved-build"
credential_class: "short-lived-readonly"
exposure_areas:
  - "BuildKit RUN mount"
  - "CI logs"
  - "builder remote cache"
controls:
  - "protected branch + isolated runner"
  - "secret mount only to approved RUN"
  - "secret scan + no logs/ARG/ENV"
verification:
  positive: "approved synthetic fetch succeeds"
  negative: "untrusted PR role denied"
owner: "platform-security"
review_due_utc: "2026-12-31T00:00:00Z"
unknowns: []
```

### 27.2. Các risk records khác cho cùng service

| Risk ID | Path | Principal | Impact |
|---|---|---|---|
| R-01 | CI → private packages | CI build role | Source/IP exposure |
| R-02 | CI → signer/registry | Release role | Artifact integrity |
| R-03 | Pod → K8s Secret/env | App process/Node | DB credential confidentiality |
| R-04 | Pod → cloud secret manager | KSA/cloud principal | Cross-team secret access nếu IAM sai |
| R-05 | CSI/ESO → provider | Operator/node plugin | Multi-tenant secret blast radius |
| R-06 | App → DB | Database principal | Customer data scope |
| R-07 | Logs/backups → evidence storage | Observability/backup roles | Long-term leaked credential remnants |
| R-08 | Debug/exec → Pod | Operator identity | Runtime value/process access |

### 27.3. Risk scoring không thay bằng chứng

Không tự gán “LOW” vì Secret không nằm trong image nếu Pod có broad cloud IAM. Không tự gán “SAFE” vì image signed nếu CI signer bị lộ. Risk decision cần mô tả preconditions, controls đang enforce, unknowns, owner và expiry.

### 27.4. Bảng evidence cần liên kết

| Claim | Bằng chứng cần có |
|---|---|
| Không embed build token vào final image | Scan final layers/config/history + known dummy marker tests |
| CI dùng only short-lived credential | CI OIDC/IAM trust policy, STS audit, TTL |
| PR không thể lấy production token | Negative CI policy fixture + audit |
| Runtime DB secret không vào Dockerfile | Source/image review + release config |
| Runtime Pod identity đúng | Live ServiceAccount/Pod UID/cloud principal mapping |
| Pod không list Kubernetes Secrets | Authorized RBAC policy test |
| Network egress hẹp | Effective CNI/NetworkPolicy + positive/negative test |
| Rotation hoạt động | Mock A→B test, app reload, old A denied |
| Incident cleanup đầy đủ | Token revoke + old digest/cache/registry scope review |
| Findings đã closed | Runtime evidence, reviewer and timestamp |

## 28. Mẫu audit và vận hành ownership

### 28.1. RACI tham khảo

| Công việc | Developer | DevSecOps | Platform/SRE | Cloud IAM | SOC/IR |
|---|---|---|---|---|---|
| Dockerfile tránh Secret leak | Responsible | Reviews | Supports | Consulted | Informed |
| CI OIDC/federation & release gates | Consulted | Reviews | Responsible | Responsible for trust | Informed |
| Kubernetes Secret lifecycle/etcd security | Consulted | Consulted | Responsible | Supports KMS | Audits |
| Workload runtime SA/RBAC | Proposes | Reviews | Applies policy | Federates cloud role | Audits |
| CSI/ESO backend access | Consulted | Reviews | Operates controllers | Owns provider grants | Monitors |
| App credential reload | Responsible | Reviews | Deploys/observes | Issues/revokes | Informed |
| Leak incident response | Supports | Investigates | Contains workload | Revokes principals | Leads |
| Closure with evidence | Supplies | Reviews | Validates live runtime | Confirms IAM | Confirms scope |

### 28.2. Separation of duties

- Developer không tự đổi cloud IAM trust policy và tự approve release qua cùng principal.
- CI build không đồng thời có quyền sign/release production khi nhận untrusted code.
- Secret backend admin không phải mặc nhiên được phép đọc mọi customer secret value.
- Audit/retention admin không tự xóa trace khi bị điều tra.
- Controller có quyền cluster-wide phải có separate owner, approved images, logs và restricted access.
- Emergency access có TTL, reason/ticket, reviewer và revoke.

### 28.3. Change review cho secret-related configuration

Review PR/config changes liên quan:
- Dockerfile `RUN --mount=type=secret`, `ARG`/`ENV`, `COPY`, `.dockerignore`.
- CI permissions, OIDC subject/audience/federation.
- Registry push/sign role, release approval/provenance.
- Kubernetes `Secret`/`ExternalSecret`/`SecretProviderClass`/`SecretStore`.
- ServiceAccount binding, token mount/audience/expiry.
- NetworkPolicy, admission/PSA exceptions, node labels.
- CSI/ESO versions, rotation refresh, KMS key policy.
- Logging redaction/retention and runtime instrumentation.

### 28.4. Khi nhiều teams cùng chịu trách nhiệm

Một thay đổi credentials có thể yêu cầu Developer để cập nhật app reload, Platform để mount/rollout, Cloud IAM để revoke, DB owner để cấp user mới và SOC để xác minh audit. Ticket phải chỉ định **một incident/change owner** điều phối, không đẩy trách nhiệm vào “security team” chung chung.

## 29. Metrics đánh giá chương trình secret hygiene

### 29.1. Coverage và preventive controls

- % images/artifacts có secret scan, signature/provenance và SBOM.
- % protected CI jobs dùng federation/short-lived credentials.
- % CI jobs untrusted PR **không** được cấp protected secrets.
- % runtime Pods dùng dedicated ServiceAccounts vs default/shared.
- % workloads không cần Kubernetes API có token automount disabled.
- % external secret paths gắn least-privileged identity.
- % namespaces có effective policy tests/coverage.
- % Secrets có owner, rotation cadence và expiry/review.
- % exceptions có TTL/approver và không overdue.
- % Pods/Nodes được theo dõi runtime secret access/rotation errors.

### 29.2. Incident và rotation metrics

| Metric | Hỏi điều gì? |
|---|---|
| Secret leak detection time | Bao lâu từ leak đầu tiên đến phát hiện? |
| Time to revoke | Bao lâu để backend vô hiệu hóa credential bị lộ? |
| Credential age | Tuổi credential so với policy rotation |
| Expired credential errors | Có bao nhiêu 401/403/auth failures do refresh? |
| Rotation success rate | Bao nhiêu rotations có app reconnect/smoke tests PASS? |
| Incident blast radius | Số principals/artifacts/workloads có thể dùng credential |
| Old artifact exposure | Old digest đã được pull/retain ở đâu? |
| Secret-scanning false positives | Có bao nhiêu marker/dummy cases? |
| Runtime identity drift | Bao nhiêu Pod dùng SA/cloud principal sai? |
| Telemetry coverage | Bao nhiêu systems có IAM/registry/Pod audit đầy đủ? |

### 29.3. Chỉ số không thay risk review

“100% secret scan PASS” có thể là 100% trên registry image nhưng bỏ remote build cache/CI logs. “100% Pods có SA” không chứng minh least privilege vì Kubernetes Pods luôn có service account association, và nhiều Pods có thể share broad default identity. Metrics phải đi cùng evidence scope.

### 29.4. Báo cáo lãnh đạo ngắn

```text
Scope:
  build pipelines: N, runtime workloads: M, environments: E
Status:
  confirmed secret-in-image cases: ...
  exposed/revoked credentials: ...
  workloads with scoped runtime identity: ...
  CI protected vs untrusted job coverage: ...
Risks:
  unknown external secret store permissions: ...
  stale rotation controls: ...
Actions:
  owner + due UTC + validation proof
Open dependencies:
  platform change / cloud IAM change / app reload / registry cleanup
```

Các số cần lấy từ inventory, không tự ước tính để đạt KPI.

## 30. Chuẩn bị thực hành tổng hợp và rubric chấm

### 30.1. Một lab end-to-end nhưng không cần production

Để giữ an toàn và tái tạo, tám lab tiếp theo dùng **cùng một dịch vụ giả lập `orders-api`**. Mọi credential thuộc namespace/dữ liệu giả và không có quyền truy cập Internet/production. Có thể giải bằng tabletop/offline YAML/Dockerfile review; optional Kubernetes commands chỉ read-only trong cluster sandbox được cấp quyền.

### 30.2. Đầu vào chung

```text
Module: DEVSECOPS_CONTAINER_SECURITY
Application: orders-api
Runtime namespace: security-lab
CI job identity: ci-orders-build (protected branch only)
Release signer: ci-orders-release (separate principal)
Kubernetes SA: orders-runtime
External secret resource: teams/orders/db
Allowed runtime egress: orders-db:5432, managed DNS, telemetry
Denied: arbitrary external Internet, other tenant secret paths,
        registry push/sign, Kubernetes Secrets list
Synthetic token marker: FAKE_SECRET_MARKER_DO_NOT_USE_123
Synthetic credential A/B: "test-A" / "test-B" (not valid anywhere)
```

### 30.3. Quy tắc chấm PASS/FAIL/UNKNOWN

- **PASS:** evidence cụ thể khớp claim trong scope và thời điểm.
- **FAIL:** fixture/manifest/policy phản ví dụ hoặc control bị bypass.
- **UNKNOWN:** thiếu quyền, sensor, runtime proof, provider feature hoặc test; phải có owner.
- **NOT APPLICABLE:** điều kiện không áp dụng nhưng có lời giải thích và reviewer.

Không dùng “assumed PASS” chỉ vì source/config nhìn hợp lý. Có thể trả UNKNOWN trong bài lab khi evidence chưa tồn tại, **đó là kết luận đúng** nếu giải thích rõ cách xác minh.

### 30.4. Đầu ra của mỗi lab

- Fixture/architecture và assumptions.
- Threat actor/asset và identity scope.
- Control/behavior to validate.
- Positive test và negative test.
- Expected output và observed evidence (nếu có).
- PASS/FAIL/UNKNOWN.
- False-positive/edge cases, remediation.
- Owner, reviewer và timestamps; không chứa token value.

### 30.5. Danh sách tám lab

| Lab | Trọng tâm | Sản phẩm |
|---|---|---|
| 1 | Secret-in-Dockerfile audit | Anti-pattern → fixed Dockerfile + evidence |
| 2 | BuildKit private dependency mount | Scoped build-time secret và cache/log checks |
| 3 | CI OIDC/registry/sign permissions | Role matrix + policy allow/deny fixtures |
| 4 | Runtime K8s Secret env vs volume | Config audit + rotation/reload matrix |
| 5 | Workload Identity/ESO/CSI | IAM scope và provider failure/sync evidence |
| 6 | Network/RBAC/admission guards | Attack-path positive/negative tests |
| 7 | Secret rotation game day | A→B overlap/revoke verification |
| 8 | Secret-in-image incident tabletop | Containment, artifact cleanup, runtime release proof |

### 30.6. Thao tác tuyệt đối không thực hiện trong lab

Không dùng credential thật; không `kubectl get secret -o yaml`, `kubectl exec` để in env, `docker save` image production để tìm token, `kubectl debug node`, `curl` vào metadata service, `docker build --build-arg REAL_PASSWORD=...`, tạo privileged Pod, tắt admission hoặc chạy pentest mà không được giao.

## 31. Lab 1 — Phát hiện và loại bỏ Secret khỏi Dockerfile

### 31.1. Mục tiêu và điều kiện

Từ một Dockerfile lỗi, chỉ ra chỗ Secret có thể đi vào image/layers/metadata, viết lại bằng cách **không cần đưa Secret vào build** hoặc dùng BuildKit mount đúng bước. Lab chạy offline trên giấy/IDE hoặc bằng static policy test; không sử dụng secret thật.

### 31.2. Fixture A: cấu hình sai (KHÔNG chạy với giá trị thật)

```dockerfile
# BAD EXAMPLE — review only; never build with real credentials.
FROM registry.example.invalid/base/node@sha256:<DIGEST>
WORKDIR /app
ARG PRIVATE_NPM_TOKEN
ENV PRIVATE_NPM_TOKEN=$PRIVATE_NPM_TOKEN
COPY . .
RUN echo "$PRIVATE_NPM_TOKEN" > /app/token.txt
RUN npm ci
RUN rm -f /app/token.txt
CMD ["node", "src/server.js"]
```

### 31.3. Xác định lỗ hổng theo lớp

| Dòng | Vấn đề | Impact |
|---|---|---|
| `ARG PRIVATE_NPM_TOKEN` | Build arg secret channel sai | Metadata/history/provenance/log risk |
| `ENV PRIVATE_NPM_TOKEN=...` | Persist credential vào image config/runtime env | Mọi container process/reader image config |
| `COPY . .` | Build context có thể chứa `.env`/`.npmrc` | Layer chứa credential |
| `RUN echo ...` | Ghi token vào filesystem/layer, có thể log | Layer và artifact leak |
| `RUN rm ...` | Whiteout không xóa bytes ở layer trước | Registry/cache/history vẫn giữ |
| `npm ci` | Chạy lifecycle scripts nếu không có kiểm soát | Dependencies có thể đọc env secret |
| `CMD` | Runtime có thể thừa hưởng token | Rủi ro kéo dài không cần thiết |

### 31.4. Fixture B: cách sửa

```dockerfile
# syntax=docker/dockerfile:1
# REVIEW ONLY. Replace base references with pinned approved local images.
FROM registry.example.invalid/base/node-builder@sha256:<BUILDER_DIGEST> AS deps
WORKDIR /work
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --omit=dev --ignore-scripts

FROM registry.example.invalid/base/node-runtime@sha256:<RUNTIME_DIGEST>
WORKDIR /app
COPY --from=deps /work/node_modules ./node_modules
COPY package.json ./
COPY src/ ./src/
USER 10001:10001
CMD ["node", "src/server.js"]
```

**Điểm quan trọng:** một số packages yêu cầu install hooks, nên `--ignore-scripts` có thể làm build fail; giải quyết bằng dependency review/approved scripts chứ không bỏ security requirement ngẫu nhiên. Secret mount ở deps stage không được tự đưa vào final. Nếu app không cần private dependency, bỏ hẳn mount.

### 31.5. Bộ kiểm PASS/FAIL

1. **Static check:** Dockerfile B không có `ARG/ENV` chứa token.
2. **Context check:** `.dockerignore` loại .env/private credential files; kiểm mọi explicit COPY.
3. **Build cache check:** không có script viết token vào cache/artifact.
4. **Layer check:** image config/history/files từ dummy build không có `FAKE_SECRET_MARKER_DO_NOT_USE_123`.
5. **Source check:** không commit .npmrc token/hard-coded password.
6. **Runtime check:** Pod spec chỉ reference runtime Secret/identity, không nhận CI build token.
7. **Negative regression:** A bị policy gate báo FAIL; B không bị match bởi các rules đó.
8. **Positive:** approved private dependency build vẫn hoạt động khi dùng read-only ephemeral token trong trusted job.

### 31.6. Bài nộp

```text
Bad pattern → exposure surface:
Corrected Dockerfile diff:
Build context exclusions:
Exact Secret mount id/target/RUN:
Build credential owner/scope/TTL:
Image digest and scan subject:
Static and dummy-marker test results:
Unknowns:
Reviewer:
```

**Tiêu chí đạt:** chỉ ra ít nhất bốn đường lộ, sửa mà không đưa secret vào ARG/ENV/COPY, giải thích vì sao `RUN rm` không xóa layer, và có cả test phát hiện cấu hình lỗi.

## 32. Lab 2 — BuildKit secret mount với dữ liệu giả và hai negative tests

### 32.1. Mục tiêu

Thử khái niệm **secret chỉ tồn tại khi RUN cần nó**, chứng minh build fail khi thiếu mount và final image không chứa dummy marker. Không cần private registry thực.

### 32.2. Dockerfile cho sandbox đã được cấp quyền

```dockerfile
# syntax=docker/dockerfile:1
# Replace <APPROVED_LOCAL_BASE> with approved pre-pulled local test image.
FROM <APPROVED_LOCAL_BASE> AS check
RUN --mount=type=secret,id=lab_marker,required=true \
    test -s /run/secrets/lab_marker && \
    printf 'ready\n' > /ready.txt && \
    echo "marker-present"

FROM <APPROVED_LOCAL_BASE>
COPY --from=check /ready.txt /ready.txt
CMD ["sh", "-c", "test -f /ready.txt"]
```

Lệnh `test -s` chỉ kiểm file có bytes, **không đọc giá trị ra log**. Stage cuối không copy từ `check`; tuy nhiên stage/check cache/log vẫn cần review. Không dùng image base không đáng tin.

### 32.3. Chuẩn bị test data

- Người học tạo **một file dummy ngoài Docker build context**, nội dung chính xác `FAKE_SECRET_MARKER_DO_NOT_USE_123`.
- Không đặt giá trị credential thật trong file hay shell command.
- Thư mục test được cô lập, builder không có quyền tới prod registry/cluster.
- Bật BuildKit đã được platform phê duyệt; nếu không có, dùng tabletop simulation.

### 32.4. Các lệnh tham khảo để learner chạy trong sandbox

```bash
# REVIEW-ONLY: paths and image tags are placeholders.
# Positive control: local dummy file is mounted only for RUN check.
docker buildx build --no-cache \
  --secret id=lab_marker,src=<FAKE_FILE_OUTSIDE_BUILD_CONTEXT> \
  --progress=plain --load -t <LOCAL_TEST_IMAGE> .

# Negative control: mount missing should fail when RUN executes.
docker buildx build --no-cache \
  --progress=plain --load -t <LOCAL_NEGATIVE_IMAGE> .

# Read-only metadata checks on the authorized dummy image.
docker image inspect <LOCAL_TEST_IMAGE> --format '{{json .Config.Env}}'
docker history --no-trunc <LOCAL_TEST_IMAGE>
```

Không chạy nguyên văn vì các placeholders chưa thay và lệnh cần approval. `--no-cache` ở lab nhằm buộc RUN được execute; trong production, cache policy phải được thiết kế riêng chứ không dùng marker để invalidate. Không đẩy image lab lên public registry.

### 32.5. Expected outcomes

| Test | Expected |
|---|---|
| Positive build có dummy secret mount | PASS, log chỉ “marker-present” |
| Negative build thiếu secret, forced no-cache | FAIL at required mount/RUN |
| Image config env | Không có marker/token |
| Final filesystem review | Không chứa dummy marker |
| Secret scan B image | Không match marker |
| CI build logs | Không in marker value |
| Remote cache export | Không được dùng trong lab; production cần review |
| Runtime container | Không có mount tự động từ BuildKit |

### 32.6. Bẫy phổ biến

- Cache hit có thể bỏ qua RUN và khiến negative test vô hiệu nếu không force execution.
- Final image phải tham chiếu stage `check` (ở đây qua `COPY --from=check /ready.txt`); nếu không, BuildKit có thể bỏ qua stage đó và missing-secret negative test sẽ không thực sự chạy.
- Nếu RUN có `cat` hoặc `cp` secret, BuildKit mount không tự ngăn việc ghi leak.
- Secret file trong build context có thể bị gửi vào builder dù RUN không copy nếu ignore rules sai; đặt **ngoài context**.
- Nếu builder không hỗ trợ flag, không cố dùng `ARG FAKE_SECRET=...` làm fallback rồi gọi đó là production best practice.
- Build logs/metadata là đầu ra cần review; test không in giá trị thật.

### 32.7. Tiêu chí đạt

Có positive và missing-secret negative result, giải thích cache semantics, chứng minh dummy marker không vào image config/final layers bằng công cụ an toàn, và không dùng credential có giá trị.

## 33. Lab 3 — Ma trận CI OIDC và ngăn quyền runtime lọt vào build

### 33.1. Bối cảnh

Tổ chức có ba jobs: `pr-check`, `protected-build` và `release`. `orders-api` cần đọc private dependencies lúc build và DB secret lúc runtime. CI hỗ trợ OIDC federation tới registry/cloud.

### 33.2. Input fixture

```text
PR job:
  source: untrusted fork
  OIDC subject: repo:example/orders:pull_request
  allowed: public tests only

Build job:
  source: protected main
  OIDC subject: repo:example/orders:ref:refs/heads/main
  allowed: private package registry read, staging image push

Release job:
  source: protected environment production
  OIDC subject: repo:example/orders:environment:production
  allowed: sign/promote approved digest

Runtime:
  k8s subject: system:serviceaccount:security-lab:orders-runtime
  allowed: orders DB secret read in cloud provider
  denied: registry push/sign, other tenant secrets
```

### 33.3. Quyền cần đánh giá

| Action | PR | Build | Release | Runtime |
|---|---|---|---|---|
| Read public dependency | ALLOW | ALLOW | Optional | Optional |
| Read private package | DENY | ALLOW | DENY | DENY |
| Push staging image | DENY | ALLOW | Conditional | DENY |
| Sign approved digest | DENY | DENY | ALLOW | DENY |
| Deploy production | DENY | DENY | ALLOW via separate controller if approved | DENY |
| Read `teams/orders/db` | DENY | DENY | DENY | ALLOW |
| Read other tenant secret | DENY | DENY | DENY | DENY |
| Edit Kubernetes ClusterRoleBinding | DENY | DENY | DENY | DENY |

### 33.4. Policy test fixtures

```yaml
# Declarative fictional tests; not a real cloud IAM policy.
tests:
  - actor: "pr-check"
    request: "secrets.read(teams/orders/db)"
    expected: "DENY"
  - actor: "pr-check"
    request: "registry.sign(production)"
    expected: "DENY"
  - actor: "protected-build"
    request: "packages.read(team-orders)"
    expected: "ALLOW"
  - actor: "protected-build"
    request: "secrets.read(teams/orders/db)"
    expected: "DENY"
  - actor: "release"
    request: "sign(approved-image-digest)"
    expected: "ALLOW"
  - actor: "orders-runtime"
    request: "secrets.read(teams/orders/db)"
    expected: "ALLOW"
  - actor: "orders-runtime"
    request: "registry.push(production)"
    expected: "DENY"
  - actor: "other-tenant-SA"
    request: "secrets.read(teams/orders/db)"
    expected: "DENY"
```

### 33.5. Nhiệm vụ

1. Tách OIDC issuer/audience/subject của CI với Kubernetes SA federation.
2. Chứng minh PR không thể mint production role ngay cả khi workflow yaml bị sửa.
3. Chứng minh build read token không có registry signing rights.
4. Chứng minh runtime SA không có quyền pull private source/sign/release.
5. Nêu các điều kiện branch/environment/workflow có thể bị wildcard sai.
6. Ghi token TTL/STS expiry và cách audit sessions.
7. Nếu protected-build bị compromise, blast radius gồm private source/staging, không phải production DB.
8. Nếu release signer compromised, cần incident riêng về artifact integrity.
9. Tránh nhầm `allow role assumption` với access to exact secret resource.
10. Thiết kế separation-of-duties cho release approvals.

### 33.6. Bài nộp

```text
CI issuer/audience/subject constraints:
Kubernetes projected token issuer/audience/subject:
Policy matrix and trust condition tests:
Protected branch/environment rule:
Job isolation and cache scope:
Temporary credential TTL:
Allowed registry and secret manager resources:
Expected ALLOW/DENY results:
Unknown provider-specific claims:
Owner/approver:
```

**Tiêu chí đạt:** tối thiểu 8 test outcomes đúng, không chia cloud role runtime cho CI, có issuer/audience/subject scope và nhận diện supply-chain impact của signer.

## 34. Lab 4 — Secret env/volume: rotation và cập nhật trong Pod

### 34.1. Mục tiêu

Từ ba cấu hình Pod, giải thích Secret được dùng thế nào và liệu ứng dụng đang chạy có nhận giá trị mới sau rotation. Lab không đọc Secret values thật; chỉ đối chiếu YAML và giả lập A/B trong sandbox.

### 34.2. Ba phương án

**A — Environment reference**

```yaml
env:
  - name: DB_AUTH
    valueFrom:
      secretKeyRef:
        name: orders-db-credential
        key: connection_url
```

**B — Secret volume mounted directory**

```yaml
volumes:
  - name: db-secret
    secret:
      secretName: orders-db-credential
containers:
  - name: api
    volumeMounts:
      - name: db-secret
        mountPath: /run/app-secrets
        readOnly: true
```

**C — Secret key file mounted bằng subPath**

```yaml
volumes:
  - name: db-secret
    secret:
      secretName: orders-db-credential
containers:
  - name: api
    volumeMounts:
      - name: db-secret
        mountPath: /run/app-secrets/connection
        subPath: connection_url
        readOnly: true
```

Các fragments chỉ để review, không phải Pod manifests deploy được nguyên văn.

### 34.3. Nhiệm vụ

1. A khi Secret từ A đổi sang B, env của process cũ có tự cập nhật không? **Không**.
2. B có thể nhận file mới eventually không? **Có theo kubelet projection**, nhưng app phải reread/reload.
3. C dùng `subPath` có tự cập nhật file trên running Pod không? **Thông thường không**.
4. Một app chỉ đọc B khi khởi động có tự đổi DB connection không? **Không**.
5. Mount secret vào both app và log sidecar có tối thiểu quyền không? **Không nếu sidecar không cần**.
6. Nếu Pod chứa credential trong env, `readOnlyRootFilesystem` có ngăn process đọc không? **Không**.
7. Với C, lựa chọn sửa tốt hơn là gì? Mount toàn directory hoặc rolling restart theo app.
8. Khi DB hỗ trợ hai credentials A/B, cần thứ tự rotate/revoke nào?
9. Khi provider outage làm credential không được cập nhật, báo lỗi gì và có fail closed?
10. Ai xác nhận mọi replicas/pools đã chuyển sang B trước khi revoke A?

### 34.4. Expected matrix

| Case | Running process tự nhận B? | Need app reload/restart? | Risk |
|---|---|---|---|
| Env A | Không | Restart/rollout | Stale env, logs/process memory |
| Volume B | File eventually update | App reread/reconnect | App cache, node visibility |
| subPath C | Không auto update theo cơ chế thường gặp | Remount/restart | Stale file dù Secret mới |
| CSI dynamic volume | Tùy driver/provider config | App reload thường cần | Rotation integration gap |
| Direct API | Tùy SDK/cache/token TTL | App refresh | Provider/network auth failure |

### 34.5. Test plan với mock A/B

```text
T0 Mock backend accepts A; app using A passes.
T1 Backend enables B and continues A during overlap.
T2 Secret delivery channel updates to B.
T3 App reload/rolling restarts as required.
T4 All app replicas use B and pass benign DB read.
T5 Backend revokes A (test backend only).
T6 Old A denied; B accepted.
T7 Error rate, readiness, rotation age and logs verified.
```

### 34.6. Báo cáo

```text
Delivery method:
Secret reference only (no value):
Mock backend version timeline:
Replica/Pod identities:
App reload/restart behavior:
Positive B auth:
Negative old A auth:
Provider/controller logs (redacted):
Known platform gaps:
Owner/approval:
```

**Tiêu chí đạt:** phân biệt đúng env, volume, `subPath`, app caching và provider-specific CSI, có ít nhất một positive và một negative rotation test.

## 35. Lab 5 — Chọn Workload Identity, ESO, CSI hoặc direct API

### 35.1. Mục tiêu

Thiết kế quyền đọc đúng một secret resource và biết **dữ liệu được lưu ở đâu**. Không gán nhãn “không lưu Secret trong K8s” khi dùng ESO sync thành native Kubernetes Secret.

### 35.2. Input fixtures

```text
Backend secret manager:
  teams/orders/db
  teams/payments/db
  teams/shared/observability

Service:
  orders-api in namespace security-lab
  KSA: orders-runtime
  Intended cloud principal: orders-runtime-cloud
  Allowed: GetSecretVersion(teams/orders/db)
  Denied: list-all, teams/payments/db, write/delete

Provider options:
  P1: ESO -> native K8s Secret in namespace
  P2: CSI mount, native Secret sync disabled
  P3: app direct secret manager HTTPS API with projected OIDC identity

Operational requirements:
  short-lived identity
  response/mount refresh tracked
  99.9% service availability target (synthetic)
  no production secret values in Git/CI
```

### 35.3. Bảng đánh giá

| Control | P1 ESO | P2 CSI | P3 Direct |
|---|---|---|---|
| Value stored in K8s Secret API/etcd? | **Có** theo model | Không nếu sync disabled | Không bắt buộc |
| Who holds provider authority? | ESO/store controller principal | CSI provider/workload mapping | App identity |
| Pod sees plaintext? | Có qua env/volume | Có qua mounted file | Có trong app memory |
| Rotation | ESO refresh + app delivery | Driver/provider + app reload | SDK/token refresh |
| Kubelet/Node trust | Có | Có qua volume/provider path | Có qua runtime/network |
| IAM policy scope | Per-store/principal | Provider/KSA/node | Exact KSA/cloud principal |
| External manager outage | Stale native Secret có thể tồn tại theo policy | Mount/rotation may fail | API fetch/refresh fail |
| App code change | Thường không | App file read/reload | SDK/auth integration |

### 35.4. Nhiệm vụ

1. Nếu requirement là **không để secret value vào Kubernetes API/etcd**, P1 đạt không? **Không theo model đã nêu**.
2. P2 đạt nếu bật CSI secret sync không? **Không**, khi sync native Secret.
3. P3 có loại nguy cơ Pod RCE đọc credential không? **Không**; app nhận plaintext/runtime token.
4. Cloud principal chỉ được `GetSecretVersion(teams/orders/db)`; request `teams/payments/db` phải gì? **DENY**.
5. OIDC trust phải match issuer, audience, namespace và SA claims; nếu subject wildcard sẽ có rủi ro nào?
6. Nếu tenant tạo `ExternalSecret` trỏ đến path người khác, operator có ngăn bằng provider IAM/store policy không?
7. Nếu CSI provider down, Pod startup/mount/rotation ảnh hưởng thế nào?
8. Nếu app dùng env từ ESO-created Secret, rotation backend đã đến process ngay chưa? **Chưa**, env cần restart.
9. Có thể dùng `automountServiceAccountToken:false` cùng explicit projected token cho federation không? **Có**, khi platform integration hỗ trợ.
10. Chọn P1/P2/P3 theo app capability, risk, operator HA và compliance, không theo khẩu hiệu.

### 35.5. Negative/positive tests

```yaml
# Synthetic test cases, not provider IAM syntax.
cases:
  - actor: "orders-runtime-cloud"
    secret: "teams/orders/db"
    expected: "ALLOW"
  - actor: "orders-runtime-cloud"
    secret: "teams/payments/db"
    expected: "DENY"
  - actor: "unauthorized-SA"
    secret: "teams/orders/db"
    expected: "DENY"
  - actor: "orders-runtime-cloud"
    action: "listAllSecrets"
    expected: "DENY"
  - actor: "orders-runtime-cloud"
    action: "rotateProviderKMSKey"
    expected: "DENY"
  - actor: "orders-runtime-cloud"
    token_audience: "wrong-audience"
    expected: "DENY"
```

### 35.6. Bài nộp

```text
Chosen provider model and reason:
Plaintext storage locations:
Kubernetes API/etcd exposure:
Node/CSI/operator principal and boundaries:
OIDC issuer/audience/subject:
Allowed exact secret path:
Denied cross-tenant path:
Provider outage and rotation behavior:
Positive/negative test outcomes:
Residual risk, owner and due date:
```

**Tiêu chí đạt:** xác định đúng storage/exposure P1–P3, sáu policy tests và không dùng ESO/CSI như bằng chứng mặc định rằng Kubernetes Secrets không còn tồn tại.

## 36. Lab 6 — Kiểm RBAC, NetworkPolicy và admission chống lạm dụng Secret

### 36.1. Mục tiêu

Review một Pod với cùng image nhưng identity/policy khác nhau và chứng minh các đường vượt scope bị chặn **mà không tạo Pod nguy hiểm thực**. Tất cả kết quả là synthetic/fixture, không chạy cross-tenant requests.

### 36.2. Trường hợp A/B/C

```text
Case A — expected:
  Pod orders-api, SA orders-runtime, token not auto-mounted.
  non-root, drop ALL, seccomp RuntimeDefault.
  egress to orders-db + DNS only.

Case B — suspicious:
  Pod orders-api, SA default, token auto-mounted.
  namespace RoleBinding permits get/list Secrets.
  egress policy absent.

Case C — prohibited:
  Pod orders-api, privileged=true, hostPath=/,
  ServiceAccount with create pods and cloud role wildcard.
```

### 36.3. Chứng cứ từ các lớp

| Layer | A | B | C |
|---|---|---|---|
| Pod identity | Dedicated | Default SA | Broad SA |
| Kubernetes token mount | Disabled | Default/inspect | Inspect, high risk |
| RBAC | Intended no API access | Broad Secret read | Pod creation/indirect access |
| Linux capabilities | Drop ALL | Unknown | Privileged bypass |
| Host filesystem | No hostPath | Unknown | Full hostPath |
| Network egress | Scoped, must verify | Unknown/open | Potential broad |
| Secret manager cloud IAM | Exact path | Unknown | Wildcard |
| Admission expected | ALLOW | Review/deny under policy | DENY |
| Security verdict | Intended hardened | FAIL/UNKNOWN | FAIL (high severity) |

### 36.4. Các lệnh metadata read-only

```bash
# Only in authorized sandbox; outputs may include metadata and references.
kubectl config current-context
kubectl -n security-lab get pods -l app=orders-api -o wide
kubectl -n security-lab get serviceaccounts
kubectl -n security-lab get roles,rolebindings
kubectl -n security-lab get networkpolicies
kubectl -n security-lab auth can-i get secrets
kubectl -n security-lab auth can-i create pods
```

Chỉ kiểm **current actor** qua `auth can-i`. Không đọc raw Secret, không tạo rolebinding, không chạy impersonation trái phép hoặc thử tạo privileged Pod. Nếu cần chứng minh effective service-account rights, platform owner cung cấp RBAC policy test results hoặc authorized simulator.

### 36.5. Test fixtures

| Test | Expected |
|---|---|
| orders-runtime → approved DB via dummy endpoint | ALLOW |
| orders-runtime → namespace other-tenant service | DENY theo approved CNI |
| orders-runtime → `list secrets` via Kubernetes API | DENY |
| orders-runtime → cloud `teams/orders/db` | ALLOW if app needs it |
| orders-runtime → cloud `teams/payments/db` | DENY |
| Pod with `privileged:true` | DENY admission |
| Pod with `hostPath:/` | DENY admission |
| Pod using unapproved SA | DENY admission |
| Missing `automount:false` in app not needing API | Policy FAIL |
| App with approved telemetry DNS | ALLOW |

### 36.6. Các câu hỏi phải giải thích

1. NetworkPolicy additive allows nghĩa là gì, và vì sao một policy rộng có thể mở egress?
2. Nếu app và sidecar cùng Pod dùng localhost, policy có tách chúng được không?
3. Nếu Cloud IAM cho read all secrets nhưng Kubernetes RBAC deny Secret get, data plane còn rủi ro không? **Có**.
4. Một principal có `create pods` trong namespace có thể đọc Secret gián tiếp không? **Có khả năng** qua Pod references/SA theo policy.
5. Nếu PSA Restricted enforce nhưng registry image chứa CI token, PSA có phát hiện không? **Không**.
6. Nếu admission config PASS nhưng webhook fail-open, có claim enforcement chắc chắn không? **Không**.
7. Nếu external secret backend hết hạn token, network policy ALLOW có tự cấp quyền không? **Không**; authentication riêng.
8. Nếu node CSI plugin compromised, Pod-level non-root có tự giữ an toàn cho mọi tenant Secret không? **Không**.

### 36.7. Kết quả nộp

Một trust-boundary matrix theo actor và API/network/data scopes, với 10 fixtures, observed/configured/unknown status và owner. Đặc biệt không nhầm `create pod` permissions với read-only harmless action.

**Tiêu chí đạt:** C bị deny trong policy tests, B được nhận diện broad privileges, A không bị gọi PASS chỉ từ YAML mà thiếu effective network/IAM evidence.

## 37. Lab 7 — Rotation game day: từ credential A sang B, sau đó revoke A

### 37.1. Mục tiêu

Xây một game day an toàn cho **dummy credential của mock backend**, có positive/negative test và rollback plan. Bài không xoay password của DB production.

### 37.2. Timeline giả

```text
T0 12:00Z:
  Mock backend has credential A; all Pod replicas use A.
T1 12:05Z:
  Issue dummy B with exact same narrow permissions.
T2 12:10Z:
  Backend permits A and B for overlap; audit both.
T3 12:12Z:
  Secret source updated to B.
T4 12:15Z:
  App reloads mounted file or rolling restarts env-based Pods.
T5 12:20Z:
  Verify all replicas use B, all benign requests succeed.
T6 12:22Z:
  Revoke A in mock backend.
T7 12:25Z:
  A denied, B accepted; no user-facing SLO regression.
T8 12:30Z:
  Record evidence and close rotation ticket.
```

### 37.3. Chọn channel và kiểm behavior

| Delivery | Tại T3 | T4 cần gì? | Rủi ro |
|---|---|---|---|
| Env `secretKeyRef` | K8s Secret updated | Restart all affected containers | Một Pod vẫn giữ A |
| Native Secret volume | Projection eventual | App reread/reconnect | `subPath`/cache stale |
| ESO → K8s Secret | ESO refresh first | Kubelet + app reload | ESO sync delay |
| CSI direct mount | Driver/provider rotation if enabled | App reload | Rotation may not be configured |
| Direct manager API | New value via API | SDK refresh/cache TTL | Backend request failure |
| Projected workload token | Token refresh by kubelet runtime | App/SDK rereads | Old token string cached |

### 37.4. Bộ kiểm

1. **Positive:** dummy B được chấp nhận trên mock backend.
2. **Negative:** dummy A bị từ chối sau T6.
3. **Availability:** approved request success và readiness không vượt error budget.
4. **Identity:** chỉ đúng `orders-runtime` được gọi backend; other-tenant request denied.
5. **Replica coverage:** mỗi Pod UID/new container process dùng B.
6. **Observability:** logs chỉ ghi credential version/token age, không giá trị A/B.
7. **Audit:** có issued/used/revoked events theo UTC.
8. **Recovery:** nếu B lỗi trước revoke A, rollback có approver; sau revoke, phải có recovery flow tạo C, không bí mật backup trong image.
9. **Security:** old A không còn trong image/artifact/CI cache; vì A vốn chỉ runtime.
10. **Owner:** DBA/backend/platform/app/SOC nhiệm vụ rõ.

### 37.5. Failure injection bằng simulation

Giả lập một Pod vẫn dùng A khi T6 xảy ra. Kết luận không phải “rotation PASS” mà là **FAIL vì stale credential**; rollback/restore readiness theo approved plan hoặc deploy lại affected replica trước revoke theo backend contract. Không thử lỗi trên workload production để chứng minh.

### 37.6. Rotation report

```text
Rotation ticket and UTC window:
Mock backend / dummy principal:
Delivery channel:
Old/new credential version IDs (no values):
Issue/overlap/update/reload/revoke timestamps:
All replica Pod UIDs/containers verified:
Positive B auth results:
Negative A auth results:
SLO/health metrics:
Observed failures and correction:
Approver, rollback route, residual risk:
```

**Tiêu chí đạt:** đủ timeline, positive B và negative A, phân biệt env/volume/CSI/ESO/direct API, không kết luận hoàn thành nếu còn một replica dùng A.

## 38. Lab 8 — Tabletop incident: token bị đóng vào image và Pod được cấp quyền sai

### 38.1. Mục tiêu

Điều tra và phản ứng với hai sự cố đồng thời nhưng **độc lập**: CI token đã rò rỉ qua image layer, và runtime ServiceAccount có cloud IAM rộng. Xác định cách tách scope, revoke, rebuild, verify, không xoá evidence hoặc drain cluster không cần.

### 38.2. Synthetic timeline

```text
Day 1, 08:00Z:
  Protected build A uses ARG NPM_TOKEN (anti-pattern).
Day 1, 08:15Z:
  Image A pushed to staging registry with private read token in layer.
Day 1, 09:00Z:
  Security scan finds known dummy marker in image A history/layer.
Day 1, 09:05Z:
  CI logs also contain a credential-shaped string.
Day 1, 09:10Z:
  Registry audit shows image A pulled by multiple approved CI jobs.
Day 1, 09:20Z:
  Runtime orders-api uses image A; its SA has cloud secret manager wildcard read.
Day 1, 09:25Z:
  Cloud audit shows unexpected read request to another team's secret.
  Response status: 403 DENIED (not successful read).
Day 1, 09:30Z:
  Incident lead approves scoped revocation and containment.
Day 1, 10:00Z:
  Dockerfile B uses BuildKit secret mount, image B signed/scanned.
Day 1, 10:30Z:
  Canary B passes, but one old ReplicaSet still runs image A.
```

### 38.3. Những điều có thể và không thể kết luận

| Observation | Confirmed | Not automatically confirmed |
|---|---|---|
| Fake marker in image A layer | Layer leak path exists | Real token was used by attacker |
| CI log contains credential-shaped string | Potential/confirmed log leak depending validation | Public disclosure |
| Registry audit shows pulls of A | Access to image A occurred | Every puller extracted token |
| SA cloud IAM wildcard | Excessive permissions | Data theft already happened |
| Cross-team secret read 403 | Unauthorized attempt denied by backend | Secret value disclosed |
| B signed and scanned | Approved new artifact exists | Production all Pods fixed |
| Old ReplicaSet A running | A still deployed | Node or registry control-plane compromise |
| No host forensic evidence | Host compromise not confirmed | Host guaranteed safe |

### 38.4. Incident response flow

```mermaid
flowchart TD
    FIND["Image A credential-like leak"] --> ID["Identify credential type and exact artifact/log scope"]
    ID --> REV["Scoped revoke/rotate after preserving audit evidence"]
    REV --> REG["Quarantine old digests/cache/tag distribution"]
    REG --> FIX["Rebuild using approved BuildKit secret mount"]
    FIX --> SIGN["Scan + attest + sign image B"]
    SIGN --> CAN["Canary positive/negative tests"]
    CAN --> LIVE{"All Pod UIDs and imageIDs use B?"}
    LIVE -->|"No"| MORE["Continue rollout; do not close"]
    LIVE -->|"Yes"| CLOSE["IR/security closure with logs, owners and residual risks"]
    ID --> IAM["Review SA cloud IAM wildcard"]
    IAM --> DENY["Narrow to exact secret; test cross-team DENY"]
    DENY --> CLOSE
```

### 38.5. Nhiệm vụ

1. Nêu credential type, scope, TTL và nơi rò rỉ; **không** lưu raw value trong ticket.
2. Revoke private read token nếu thật bị lộ; không chỉ rebuild A.
3. Review registry pull logs, mirrors, cache exports và CI log retention.
4. Quarantine old digest A theo IR policy sau evidence preservation.
5. Tách riêng cloud IAM wildcard của runtime SA; giảm về exact `teams/orders/db`.
6. Audit cross-team 403 đúng nghĩa là denied request, không khẳng định read success.
7. PR pipeline nào có thể thấy registry A? Trust/cache scope ra sao?
8. B ký đúng có xóa Secret trong A không? Không; old artifact vẫn rủi ro.
9. Khi old ReplicaSet còn A, remediation production đã đủ chưa? Không.
10. Có cần node forensic/drain cluster không? Chỉ khi evidence node compromise hoặc IR quyết định.
11. Cần test effective IAM/network/Pod admission gì sau sửa?
12. Nếu signing token cũng có khả năng bị lộ, supply-chain response mở rộng thế nào?

### 38.6. Báo cáo tổng hợp

```text
Incident ID / UTC timeline:
Type and owner of each credential:
Source of confirmed/suspected exposure:
Exact OCI digest/layer/cache/log scope:
CI job principal and protected branch:
Registry pulls and affected consumers:
Runtime Pod UID/SA/cloud principal:
Confirmed unauthorized actions (e.g. 403 DENIED):
Unknown data access and sensor gaps:
Containment/revoke approvers:
Dockerfile/CI/OIDC/SA/IAM fixes:
New signed image digest and SBOM/scan evidence:
All production Pod/ReplicaSet/platform readback:
Positive and negative test outcomes:
Residual risks, owners, due dates:
Incident closure approval:
```

### 38.7. Tiêu chí đạt

Phân biệt rò rỉ build-time token với runtime cloud IAM issue, xử lý revoke và old artifacts, không gán 403 thành read thành công, không gọi signed image B là “production fixed” khi old A còn, và có bằng chứng hoàn thành theo **toàn bộ workload scope**.

## 39. Checklist kiểm chứng tích hợp trước production

### 39.1. Build context và Dockerfile

- [ ] Dockerfile có owner, multi-stage và danh sách final runtime files rõ.
- [ ] `.dockerignore` loại `.env`, `.npmrc`, private keys và reports nhạy cảm.
- [ ] Explicit `COPY` được review; không `COPY . .` thiếu kiểm soát.
- [ ] Không có credentials trong `ARG`, `ENV`, labels, URLs hoặc Git.
- [ ] BuildKit secret mount giới hạn đúng `RUN` với `required=true` khi cần.
- [ ] Private dependency token có scope read-only, TTL ngắn và audit.
- [ ] SSH agent mount có pinned host keys, approved repository và thời hạn.
- [ ] Không chạy untrusted install/build scripts khi token có mặt.
- [ ] Build fail closed nếu thiếu auth; không fallback password.
- [ ] Build logs, artifacts, image config/history/layers và cache được kiểm.
- [ ] Không xem `RUN rm` là xóa bytes ở layer cũ.
- [ ] Dummy-marker negative tests chứng minh scanner/gates phát hiện lỗi.
- [ ] Base images pinned digest và build provenance được verify.
- [ ] Scanner coverage và blind spots được ghi, không hứa an toàn tuyệt đối.

### 39.2. CI/CD, registry và signer

- [ ] PR untrusted chạy isolated, không nhận production secrets.
- [ ] CI OIDC issuer/audience/subject/branch/environment được giới hạn.
- [ ] Build read-only package credential tách khỏi registry write/sign roles.
- [ ] Build, scan, sign, promote và deploy tách principals/approvals.
- [ ] Protected signing identity không chạy trong untrusted build job.
- [ ] CI cache/Runners có trust-tier separation và cleanup lifecycle.
- [ ] Không dùng shared privileged Docker socket cho untrusted PR.
- [ ] Image digest, signature/provenance, SBOM và release approval match.
- [ ] Registry push/pull/sign permissions đúng action/repository.
- [ ] Runtime workload không giữ CI token hoặc registry push credentials.
- [ ] Old image/caches/mirrors có quarantine plan khi credential lộ.
- [ ] CI/job/cloud/registry logs có redaction và access control.

### 39.3. Kubernetes Secret và ServiceAccount

- [ ] Không commit raw `Secret.data` hoặc `stringData` vào Git.
- [ ] etcd encryption-at-rest và backup/KMS policy được kiểm.
- [ ] RBAC `get/list/watch secrets` scope nhỏ, có audit.
- [ ] Kiểm quyền gián tiếp `create pods`/Job/controllers, exec, ephemeral và impersonation.
- [ ] Runtime Pod có dedicated ServiceAccount, không dùng default rộng.
- [ ] `automountServiceAccountToken:false` nếu không cần K8s API.
- [ ] Nếu dùng projected token, issuer/audience/TTL và backend trust đúng.
- [ ] Secret volume chỉ mount vào container cần nó, không mặc định sidecars.
- [ ] Non-root, drop capabilities, seccomp và read-only rootfs nếu phù hợp.
- [ ] Không dùng `kubectl get secret -o yaml` hoặc dump env để xác minh.
- [ ] Pod UID, imageID, SA, node/CRI được kiểm live.
- [ ] Node/CSI/ESO controller privileges được review riêng.

### 39.4. External provider, ESO, CSI và cloud IAM

- [ ] Biết Secret plaintext ở API/etcd, node mount, app memory hay provider cache.
- [ ] ESO sync native Secret có RBAC/etcd risk, không gọi là external-only.
- [ ] CSI native Secret sync enabled/disabled được ghi rõ.
- [ ] `SecretStore`/`ClusterSecretStore`/`SecretProviderClass` có owner và scope.
- [ ] Operator/provider principal chỉ được gọi exact tenant secret paths.
- [ ] Cloud IAM ALLOW own resource; DENY other tenant, listAll và KMS admin.
- [ ] OIDC/trust conditions không wildcard sai subject/audience.
- [ ] Rotation/refresh/SDK reread và app reload được test.
- [ ] Backend outage/fail-closed behavior có owner và alert.
- [ ] Secret values không xuất hiện trong audit/telemetry.
- [ ] Cloud IAM và Kubernetes RBAC được kiểm độc lập.
- [ ] Projected token expiry/renewal có metrics và regression test.

### 39.5. Network, admission và runtime evidence

- [ ] Build worker egress chỉ tới approved source/registry.
- [ ] Runtime egress chỉ tới DB, DNS, telemetry và approved provider.
- [ ] CNI/NetworkPolicy được xác nhận enforce, xét additive allow semantics.
- [ ] Có healthy positive control và forbidden negative dummy test.
- [ ] Admission/PSA chặn privileged/hostPath/unapproved SA/images.
- [ ] Secret refs/CSI provider access không thể bị tenant tự vượt.
- [ ] K8s audit ghi actor/verb/resource/result mà không log values.
- [ ] External backend audit ghi principal/action/secret version metadata.
- [ ] Có alert khi CI signer/registry push bất thường.
- [ ] Sensor gaps/drop rates/retention được ghi, không suy “không log = an toàn”.
- [ ] Runtime app Secret read/reload không gây lộ qua error stack hoặc crash dumps.
- [ ] Cluster/network/provider/version changes trigger policy retest.

### 39.6. Rotation, incident và closure

- [ ] Mỗi credential có owner, TTL, revoke method và rotation cadence.
- [ ] Env-based secrets có rolling restart strategy.
- [ ] Volume-based secrets có app reread/reload; `subPath` behavior được ghi.
- [ ] CSI/ESO/direct API refresh được kiểm theo provider version.
- [ ] A→B overlap positive test và old A negative test được ghi.
- [ ] Không revoke A trước khi biết mọi consumers dùng B nếu backend yêu cầu overlap.
- [ ] Credential leak triggers revoke/rotate **cùng** artifact/log/cache investigation.
- [ ] Registry signing incident xét integrity downstream, không chỉ token confidentiality.
- [ ] Các old image digests được quarantine và production imageIDs read back.
- [ ] Không dump Secret/token vào ticket, chat hoặc SIEM.
- [ ] Evidence có UTC, actor, scope, source version, owner và privacy review.
- [ ] PASS/FAIL/UNKNOWN phân biệt rõ; unknown có deadline/reviewer.
- [ ] Positive/negative regression tests và SLO/readiness đạt.
- [ ] Exception có exact digest/workload, approver, expiry và residual risk.
- [ ] Final closure là artifact/runtime verified, không chỉ PR/CI PASS.

## 40. Những ngộ nhận dễ phá ranh giới build/runtime

| Ngộ nhận | Sự thật kỹ thuật |
|---|---|
| “Chỉ commit lên Git mới làm lộ Secret.” | Docker context, image layer, cache, CI logs và runtime mounts đều có thể lộ. |
| “ARG là chỗ giữ password an toàn hơn ENV.” | Build arg vẫn có thể lộ qua metadata/history/log/provenance. |
| “ENV trong Dockerfile chỉ tồn tại khi build.” | ENV đi vào image config và runtime process env. |
| “Xóa file trong RUN sau đảm bảo layer cũ sạch.” | Layers trước vẫn có bytes hoặc có trong remote cache/registry. |
| “Multi-stage luôn tự loại Secret khỏi output.” | Builder có thể ghi credential vào artifact được copy sang runtime. |
| “.gitignore là Docker build ignore.” | Docker build context dùng .dockerignore; cần explicit COPY. |
| “Có .dockerignore thì không cần scan.” | Patterns có thể sai, generated files và log vẫn rò rỉ. |
| “BuildKit secret mount ngăn script đọc credential.” | Script cần dùng secret và có thể tự log/copy/exfiltrate nó. |
| “BuildKit secret có sẵn khi Pod chạy.” | Mount chỉ ở RUN; runtime phải dùng identity/secret delivery riêng. |
| “Mount required=true luôn chạy ở mọi build.” | Cache/unused stages có thể bỏ qua RUN; test phải buộc stage execute. |
| “Secret rotation tự invalidate Docker cache.” | Secret contents thường không là cache key; cần explicit cache policy. |
| “SSH mount giúp script không dùng được agent.” | Script trong RUN vẫn có thể gọi agent theo quyền được cấp. |
| “Host key checking disable giúp CI ổn định mà không hại gì.” | Có nguy cơ MITM; cần pinned verified hosts. |
| “Untrusted PR chỉ build, nên có thể nhận prod token.” | Build scripts có thể thực thi code và đọc token. |
| “CI masking chặn mọi leak.” | Artifacts/network/encoded outputs và derived values có thể vượt masking. |
| “OIDC là không có bí mật.” | OIDC bearer tokens cũng nhạy cảm, cần TTL và claim trust. |
| “Bật OIDC là đủ, không cần issuer/audience/subject checks.” | Wildcard trust có thể cho wrong job/cluster assume role. |
| “Build và release có thể cùng cloud-admin role.” | Một compromised build có thể chiếm signer/production. |
| “Runtime Pod cần registry push để pull image.” | Pull-only là đủ; push/sign là integrity privileges khác. |
| “Signed image đảm bảo không chứa database password.” | Signature chỉ xác thực signer/subject theo trust policy. |
| “SBOM là danh sách secrets.” | SBOM component inventory, không thay secret scanning. |
| “Private package fetch token nên được lưu cùng app runtime config.” | Build credential chỉ dùng build, runtime cần identity riêng. |
| “Kubernetes Secret.data base64 nghĩa encrypted.” | Base64 là encoding, không mã hóa. |
| “Mọi cluster đều mã hóa etcd Secrets mặc định.” | Cần kiểm encryption provider/KMS/provider state. |
| “RBAC deny get secrets khiến người tạo Pod không đọc được Secret.” | Pod creation/SA/mount có thể mở đường gián tiếp theo policy. |
| “Không mount token mặc định thì không thể dùng Workload Identity.” | Có thể dùng projected token tường minh cho audience phù hợp. |
| “Pod ServiceAccount tự có cloud IAM quyền tương ứng.” | Federation/trust mapping và cloud IAM là lớp riêng. |
| “Chỉ tên ServiceAccount là đủ chứng minh least privilege.” | Phải review RBAC, cloud policy, resource scope và actual Pod identity. |
| “Kubernetes Namespace tự là host/kernel isolation.” | Namespace là API object scope; Node/Pod data/privileges cần các controls khác. |
| “Secret qua env tự cập nhật khi Secret object đổi.” | Running process env giữ giá trị cũ đến restart. |
| “Secret volume update đảm bảo DB connections đổi ngay.” | App thường cần reread/reload/reconnect. |
| “SubPath mount luôn nhận Secret updates.” | SubPath thường không cập nhật native Secret tự động. |
| “readOnlyRootFilesystem ngăn app truy cập Secret.” | App vẫn đọc được mounted files/env/memory nếu được phép. |
| “Một Pod có Secret thì chỉ main container đọc.” | Container được mount/permission phù hợp đều có thể đọc. |
| “ESO có nghĩa Secret không ở Kubernetes.” | ESO thường tạo/cập nhật native K8s Secret. |
| “CSI không bao giờ sync sang K8s Secret.” | CSI có option sync; phải xem enabled/disabled. |
| “CSI mount không thể bị node/plugin compromise.” | Node/provider plugin cũng là trust boundary nhạy cảm. |
| “Direct API là không có plaintext runtime.” | App nhận giá trị trong memory/cache để sử dụng. |
| “K8s RBAC deny secret get là đủ nếu cloud IAM read-all.” | Cloud API là policy plane độc lập. |
| “NetworkPolicy chặn Secret file read.” | NetworkPolicy không quản lý local file/memory. |
| “Policy YAML trong Git nghĩa CNI đã enforce.” | Cần live state và positive/negative network tests. |
| “Timeout là bằng chứng network deny.” | Endpoint cũng có thể down; cần healthy positive control. |
| “App non-root khiến Secret không thể bị lộ khi RCE.” | App process có thể dùng mọi credential nó được phép đọc. |
| “Rotation xong ngay khi tạo key B.” | Phải chuyển consumers, test B, revoke A và audit. |
| “Projected token rotate nghĩa mọi SDK luôn refresh.” | App/SDK có thể cache token và hết hạn. |
| “Rebuild image loại được token đã lộ trong cache.” | Old image/cache/logs vẫn có copies; phải revoke và cleanup. |
| “Xóa local image xóa mọi remote digest.” | Registries, mirrors và CI cache còn có thể lưu artifact. |
| “Token signing bị lộ là sự cố read-only.” | Có thể ảnh hưởng integrity của toàn bộ release chain. |
| “API 403 có nghĩa Secret đã bị lấy.” | Denied là request bị từ chối tại layer đó. |
| “Không có alert thì credential không bị lộ.” | Telemetry coverage/detection gaps có thể tồn tại. |
| “kubectl exec env là cách debug Secret hợp lệ mặc định.” | Có thể lộ token; dùng reference/metadata và authorized forensics. |
| “Pod Ready chứng minh credential rotation đã ổn.” | Readiness không tự xác minh version và old-key revoke. |
| “Một release CI PASS nghĩa tất cả production Pods đã patched.” | Kiểm từng active digest, Pod UID/platform và actual identity. |
| “Không cần xem lại policy sau một lần PASS.” | Secret paths, CI roles và Pod/provider configs thay đổi theo thời gian. |

## 41. Câu hỏi ôn tập và đáp án định hướng

### 41.1. Build và supply-chain identity

1. **Điểm khác nhau giữa build-time secret và runtime secret là gì?** Build secret chỉ giúp tạo artifact; runtime secret/identity cho ứng dụng thực hiện chức năng khi chạy.
2. **Vì sao không dùng `ARG PASSWORD`?** Build arg có thể lộ qua metadata/history/provenance/logs và là channel sai cho credential.
3. **Vì sao `ENV DB_PASSWORD` trong Dockerfile nguy hiểm?** Value vào image config và runtime environment của các containers dùng image.
4. **Nếu `COPY key` rồi `RUN rm key` thì an toàn chưa?** Chưa; key có thể còn trong layer/cache/registry cũ.
5. **`.gitignore` có làm Docker build context loại file không?** Không; cần `.dockerignore` và explicit COPY.
6. **BuildKit `RUN --mount=type=secret` có lưu value trong image mặc định không?** Không theo mount semantics, nhưng script có thể copy/log value.
7. **`required=true` dùng làm gì?** Fail RUN nếu secret mount required không được cung cấp khi RUN thực thi.
8. **Tại sao BuildKit secret rotation không tự buộc cache miss?** Secret contents thường không nằm trong cache key.
9. **Vì sao test secret mount nên có `--no-cache` hoặc forced stage dependency?** Tránh cache/unused stage che việc RUN không thực thi.
10. **`--mount=type=ssh` bảo vệ điều gì?** Không cần copy key vào layer; nhưng RUN có thể dùng forwarded agent trong phạm vi cấp.
11. **Một token private dependency nên có quyền gì?** Read-only exact package/repo, TTL ngắn và audit.
12. **Có nên đưa production DB credential vào Docker build integration test không?** Không; dùng ephemeral test DB/mock data.
13. **Untrusted PR có thể đọc Secret của CI nếu được injected không?** Có thể qua scripts/package hooks; phải cách ly và không cấp.
14. **CI OIDC cần kiểm những claims nào?** Issuer, audience, subject và branch/workflow/environment restrictions.
15. **Build job và release signer nên cùng identity không?** Không theo default; tách để hạn chế supply-chain blast radius.
16. **Image signature có chứng minh không chứa Secret không?** Không; nó xác nhận signer/subject theo trust policy.
17. **Tại sao phải review remote build cache?** Build-stage outputs/private packages hoặc data ghi nhầm có thể tồn tại trong cache.
18. **Nếu phát hiện token trong image layer A, chỉ build B là đủ chưa?** Chưa; revoke, audit/quarantine A/caches/logs và deploy B.
19. **Runtime Pod có cần registry push token để chạy image không?** Không, chỉ pull credentials theo node/registry policy nếu cần.
20. **Source commit clean có chứng minh image layers không lộ Secret không?** Không; CI scripts, build args, cache và generated outputs có thể làm lộ.

### 41.2. Kubernetes Secret, Workload Identity và authorization

21. **Kubernetes Secret `data` base64 có mã hóa không?** Không; base64 là encoding.
22. **Encryption at rest của etcd giải quyết điều gì?** Bảo vệ storage at rest theo cấu hình; không chặn authorized API read hoặc process đã mount.
23. **Vì sao `get/list/watch secrets` nguy hiểm?** Principal có thể truy cập values trong scope, cần least privilege.
24. **Quyền `create pods` có thể dẫn tới đọc Secret gián tiếp không?** Có theo Pod mount/SA/admission permissions; cần đánh giá.
25. **Khi nào tắt `automountServiceAccountToken`?** Khi workload không cần Kubernetes API token/mount mặc định.
26. **Tắt automount mặc định có cấm explicit projected token không?** Không; có thể project token với audience riêng nếu platform hỗ trợ.
27. **Projected ServiceAccount token cần thuộc tính gì?** Issuer/subject/audience/expiration đúng backend và rotation.
28. **Runtime cloud IAM có tự bị ràng buộc bởi K8s RBAC không?** Không; IAM và RBAC là hai lớp kiểm soát khác.
29. **ServiceAccount named orders-runtime tự chứng minh least privilege không?** Không, phải kiểm roles/cloud mapping/trust.
30. **Kubernetes Namespace tự tạo guest kernel riêng không?** Không.
31. **Secret via `secretKeyRef` env tự thay đổi trong process đang chạy không?** Không, cần restart/redeploy.
32. **Native Secret volume có cập nhật không?** Có theo kubelet eventual update, nhưng app phải đọc lại.
33. **Secret volume qua `subPath` có automatic update không?** Thông thường không.
34. **`readOnlyRootFilesystem` có ngăn app đọc mounted Secret không?** Không.
35. **ESO thường đưa secret value vào đâu?** Native Kubernetes Secret object, chịu RBAC/etcd policies.
36. **CSI Secret Store Driver có luôn tránh K8s Secret API không?** Không nếu bật native Secret synchronization.
37. **App direct secret manager API có loại bỏ plaintext khỏi runtime không?** Không; app xử lý value/token trong memory/cache.
38. **Vì sao CSI/ESO operator là trust boundary?** Provider principal/node plugin có thể đọc nhiều paths nếu scope sai.
39. **Cloud IAM principal chỉ cần quyền gì cho orders-api?** Read exact `teams/orders/db`, deny other tenants/listAll/admin.
40. **NetworkPolicy có chặn app process đọc file Secret không?** Không; policy kiểm network, không local file/memory.

### 41.3. Rotation, kiểm chứng và ứng phó sự cố

41. **Vì sao positive control phải đi với negative network test?** Timeout có thể do endpoint down; cần chứng minh allowed path healthy.
42. **NetworkPolicy có tự deny nếu CNI không enforce không?** Không; phải kiểm CNI/config/live policy behavior.
43. **Một policy egress hẹp có chắc chặn nếu policy khác allow rộng?** Không, NetworkPolicy allows có tính cộng dồn.
44. **PSA Restricted có quét image để tìm token hard-coded không?** Không, kiểm Pod security fields chứ không thay secret scan.
45. **`kubectl auth can-i` mặc định kiểm quyền ai?** Current actor, không tự là app ServiceAccount.
46. **Có nên chạy `kubectl exec env` trên production để xác minh credential?** Không; có nguy cơ lộ values và thay đổi forensic state.
47. **Rotation A→B hoàn tất khi nào?** Mọi consumers dùng B, B ALLOW, A revoked/DENY và SLO ổn định.
48. **Vì sao cần overlap A/B trong một số backends?** Tránh downtime khi rolling restart và active connections chuyển đổi.
49. **Nếu backend không hỗ trợ dual password, giải pháp là gì?** Maintenance/controlled restart/alternate auth và risk-based SLO plan.
50. **App cache projected token hết hạn có triệu chứng gì?** Auth/STS exchange failures dù file mới được rotate.
51. **Secret bị lộ trong CI logs có cần revoke không nếu log private?** Cần đánh giá scope/access và ưu tiên rotate/revoke khi credential thực bị lộ.
52. **Image B sạch có xóa leak của old digest A không?** Không; old layers/caches/registry còn tồn tại.
53. **Khi registry signer token lộ, chỉ điều tra confidentiality đủ không?** Không, phải xem artifact integrity và downstream consumers.
54. **Cloud secret read request trả 403 có chứng minh data bị trộm không?** Không; denied tại backend theo audit record.
55. **Tại sao không block toàn cluster khi một Pod có Secret issue?** Containment phải theo evidence/blast radius, giảm outage và giữ evidence.
56. **Sau thay IAM policy, cần verify gì?** Positive allowed path, negative cross-tenant denial, runtime identity và audit.
57. **Dùng test marker thật có thể truy cập dịch vụ không?** Không; marker phải hoàn toàn giả, không có giá trị authentication.
58. **Nếu thiếu sensor/access để chứng minh enforcement, ghi trạng thái gì?** UNKNOWN với owner và deadline, không gán PASS.
59. **Một release signed/policy PASS có nghĩa mọi active Pods dùng image mới không?** Không; kiểm Pod UIDs/imageIDs/ReplicaSets/platforms.
60. **Nguyên tắc lớn nhất của bài học là gì?** Không cấp runtime secrets cho build; không cấp CI/signer privileges cho Pod; chứng minh bằng positive/negative tests và runtime readback.

## 42. Tài liệu tham khảo, mẫu bàn giao và kết luận

### 42.1. Container builds, BuildKit và artifact integrity

Các nguồn sau là tài liệu tham khảo gốc về cơ chế. Các tùy chọn, frontend syntax và CI implementation phải được xác minh theo **phiên bản Docker/BuildKit/buildx, OCI registry và CI provider đang sử dụng**.

- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret mounts và SSH mounts, phân biệt secrets với ARG/ENV.
- [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — `RUN --mount`, `ARG`/`ENV`, multi-stage và cache semantics.
- [Docker — Build cache](https://docs.docker.com/build/cache/) — Cache reuse/export và build reproducibility.
- [Docker — Build context and .dockerignore](https://docs.docker.com/build/concepts/context/) — File inclusion/exclusion trong context.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — Tách builder khỏi final image, chú ý generated outputs.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image configs, manifests, layers và digests.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Registry distribution, artifacts và manifests.
- [SLSA Specification](https://slsa.dev/spec/) — Supply-chain provenance và build integrity.
- [Sigstore Documentation](https://docs.sigstore.dev/) — Signing/verification và identity-bound supply-chain attestations.

**Lưu ý:** Một image được ký hoặc một build dùng `--mount=type=secret` không tự chứng minh bí mật không bị ghi vào output bởi build script. Phải đánh giá artifacts, logs, caches và actual release identities.

### 42.2. Kubernetes Secret, ServiceAccount và RBAC

- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Native Secret delivery, env/volume behavior, limitations.
- [Kubernetes — Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/) — Secret keys, Pod references, permission modes.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload identity và TokenRequest concepts.
- [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/) — Bound ServiceAccount token projections, audience/expiry.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles/Bindings, verbs/resources và escalation considerations.
- [Kubernetes — Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — EncryptionConfiguration/KMS provider setup.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, seccomp, filesystem controls.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted constraints.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce/audit/warn behavior.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Selector semantics, egress policies và CNI-dependent enforcement.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API actor/verb/resource/result, privacy of audit payload.

Đối với managed Kubernetes, encryption-at-rest, workload identity mapping, ServiceAccount projection, cloud KMS và provider-issued credentials phụ thuộc control-plane options/versions của chính provider. Không suy từ một ví dụ generic rằng cluster đã bật những chức năng đó.

### 42.3. External secret manager, CSI, ESO và secrets hygiene

- [Secrets Store CSI Driver](https://secrets-store-csi-driver.sigs.k8s.io/) — Driver/providers, SecretProviderClass, optional Kubernetes Secret sync, rotation behavior.
- [External Secrets Operator](https://external-secrets.io/) — ExternalSecret/SecretStore resources, controller sync và provider integrations.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — Secret lifecycle, access, rotation, logging, storage.
- [OWASP CI/CD Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html) — CI pipeline trust và artifact protection.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — Image/registry/orchestrator/runtime/host threats.
- [NIST SP 800-61 Rev. 3 — Incident Response](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Tổ chức incident response dựa trên risk management.
- [CNCF — Kubernetes Security Guidance](https://kubernetes.io/docs/concepts/security/) — Tổng quan controls và trust boundaries.

**Nguồn chuẩn vận hành của chính tổ chức** còn phải gồm: approved provider versions/CRDs, CI OIDC issuer/subject trust policies, cloud IAM grants, registry signer identities, KMS/etcd backup policy, SRE rotation procedures và incident response authority. Các nguồn này không nằm sẵn trong bài; học viên cần xin đúng owner, không tự mở credential để kiểm.

### 42.4. Mẫu bàn giao ngắn cho review cuối kỳ

```text
WORKLOAD / ENVIRONMENT:
  App name: orders-api
  Kubernetes namespace and approved cluster:
  Image repository + exact digest:
  CI build/release run IDs:
  Release approval and signing identity:

BUILD TRUST BOUNDARY:
  Private dependency credential class:
  CI OIDC issuer / subject / audience (metadata only):
  Token scope/TTL:
  BuildKit secret/SSH RUN targets:
  Context/Dockerfile/CI cache/log leak tests:
  Positive and negative test results:

RUNTIME TRUST BOUNDARY:
  Pod UID / imageID / node / ServiceAccount:
  K8s RBAC + cloud IAM exact resource grants:
  Delivery channel: env / K8s volume / CSI / ESO / direct:
  Actual plaintext locations and exposure:
  Secret manager/KMS/CSI/ESO owner:
  Network/PSA/admission controls:
  Positive/negative authorization results:

ROTATION / INCIDENT:
  Credential versions as IDs only (NO values):
  TTL/expiry/refresh/restart procedure:
  Backend A->B overlap and old A deny:
  Leaked old artifact/cache/registry scope:
  Revoke/contain/rollback/monitor plan:
  Current PASS/FAIL/UNKNOWN and remaining owners:
  Security reviewer and UTC closure timestamp:
```

Không bao gồm secret bytes, bearer tokens, DB passwords, private keys, decoded `Secret.data` hoặc full URLs chứa auth params trong báo cáo. Ghi artifact/identity IDs và evidence paths đã được kiểm soát quyền truy cập.

### 42.5. Quy trình tổng hợp

```mermaid
flowchart TD
    START["Trust model: build != runtime"] --> SOURCE["Protected source and approved dependencies"]
    SOURCE --> CI["CI isolated roles and short-lived auth"]
    CI --> BUILDKIT["BuildKit secret mount only when needed"]
    BUILDKIT --> VERIFY{"Secret-free layers, config, logs and cache?"}
    VERIFY -->|"No"| REVOKE["Revoke/rotate and investigate artifacts"]
    VERIFY -->|"Yes"| DIGEST["SBOM + scan + sign approved digest"]
    DIGEST --> DEPLOY["Admission verifies image and Pod policy"]
    DEPLOY --> POD["Dedicated runtime SA / non-root / scoped network"]
    POD --> ID["Projected workload identity or controlled Secret delivery"]
    ID --> DATA["Only authorized DB/secret resource"]
    DATA --> ROT["TTL, refresh, rotation and audit"]
    ROT --> TEST["Positive + negative tests; all Pods verified"]
    TEST --> REVIEW{"Identity/Secret/provider policy drift?"}
    REVIEW -->|"Yes"| START
    REVIEW -->|"No"| ROT
```

Đây là **bản đồ kiểm chứng**, không phải chương trình tự động có sẵn. Mỗi lần CI/provider/cluster/IAM thay đổi phải review theo owner và chạy lại các tests thích hợp.

### 42.6. Bảy nguyên tắc chốt

**Một — Build credentials không thuộc runtime.** Credential private package/SSH/registry dùng ở step phù hợp, quyền thấp, TTL ngắn. Không nhúng vào `ARG`, `ENV`, `COPY`, image layers, cache hoặc logs.

**Hai — Runtime Secret không thuộc image.** Cấp khi Pod chạy qua Kubernetes Secret, projected identity, CSI hoặc external secret manager theo risk/app constraints. Không dùng token build/CI làm database runtime password.

**Ba — Identity và authorization quan trọng hơn loại Secret container.** Kubernetes RBAC, cloud IAM, issuer/audience/subject, Pod creation và controller privileges phải được giới hạn. Một Pod đã dùng credential có thể lạm dụng các quyền đó khi process bị compromise.

**Bốn — Secret storage là nhiều lớp.** ESO thường đưa giá trị vào Kubernetes Secret; CSI có thể có sync tùy chọn; app direct API vẫn giữ plaintext trong process memory. Không một công cụ nào tự xóa mọi exposure surfaces.

**Năm — Rotation là end-to-end.** Tạo B, chuyển consumers, test B ALLOW, revoke A, test A DENY và theo dõi SLO. Env thường cần restart, volume cần app reread, CSI/ESO cần config, federation cần SDK token refresh.

**Sáu — Evidence quan trọng hơn manifest đẹp.** Dockerfile/PodSpec là intent; cần verify actual artifact digest, CI IAM policy, K8s RBAC/cloud principal, provider/audit, effective network và live Pod UID. Missing evidence phải được ghi UNKNOWN, không tự đánh PASS.

**Bảy — Nếu đã lộ, revoke chứ không chỉ rebuild.** Image A/old cache/registry logs vẫn có thể giữ Secret sau khi image B sạch. Xử lý theo credential scope và supply-chain impact, lưu evidence, giới hạn containment và kiểm regression.

### 42.7. Kết luận bài học

**Tách bí mật khỏi build và cấp quyền lúc chạy là bài tập xây ranh giới tin cậy xuyên suốt supply chain và runtime.** Dockerfile không chứa secret mới là điểm bắt đầu; cần cả runner isolation, BuildKit scoped mounts, temporary CI OIDC, protected signing identity, signed immutable digest, Kubernetes Pod security, dedicated ServiceAccounts, external provider IAM, network controls, rotation và incident-ready audit.

Trong **DEVSECOPS_CONTAINER_SECURITY**, chuỗi thực hành nên đi theo hướng: **phân loại bí mật/actor → thiết kế quyền build/CI/release/runtime riêng → không COPY/ARG/ENV token → dùng secret mount chỉ đúng bước cần → kiểm logs/layers/cache → ký và deploy theo digest → gắn SA/cloud identity tối thiểu → chọn Secret env/volume/CSI/ESO/direct API theo nơi lưu và nhu cầu reload → test ALLOW/DENY → rotate/revoke/monitor → lưu evidence và đánh giá lại sau thay đổi**.

**Câu hỏi chốt:** *“Credential này thuộc giai đoạn nào, ai thực sự cần dùng, có thể đọc/ghi tài nguyên nào, sẽ tồn tại ở đâu, thu hồi bằng cách nào và bằng chứng nào cho thấy nó không tràn từ build sang runtime hoặc sang tenant khác?”*

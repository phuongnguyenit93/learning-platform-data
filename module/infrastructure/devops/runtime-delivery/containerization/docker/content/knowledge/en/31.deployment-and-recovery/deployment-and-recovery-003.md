# Kiểm tra digest và cấu hình trước khi tạo phiên bản mới

Một lần triển khai Docker không đơn thuần là thay `image: app:v1` thành `image: app:v2` rồi chạy `docker compose up -d`. Tên tag có thể được trỏ sang image khác; image đã kiểm thử trên CI có thể khác image mà server pull; file cấu hình production có thể được nội suy từ một `.env` khác; hoặc một bản cập nhật tưởng chỉ thay image lại vô tình đổi port, mount path, database endpoint và quyền của container. Khi xảy ra sự cố, rollback image cũng không tự phục hồi dữ liệu đã được ứng dụng mới ghi theo schema khác.

Để tạo một **phiên bản phát hành mới** an toàn, cần kiểm tra hai đối tượng độc lập nhưng liên quan:

1. **Artifact bất biến:** image repository, digest, nền tảng OS/CPU, nguồn xây dựng, chữ ký/provenance, SBOM và trạng thái đã qua kiểm thử.
2. **Cấu hình sẽ chạy thật:** Compose/service model sau nội suy, image reference được chọn, biến môi trường, secrets, network, ports, mounts/volumes, healthcheck, resource limits, restart policy, user và quyền truy cập.

Trong module Docker (`DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`), chủ đề thuộc chương **Triển khai và phục hồi** và liên kết trực tiếp với Docker Engine, Dockerfile/BuildKit, Compose, bảo mật chuỗi cung ứng, kiểm soát tài nguyên và xử lý lỗi khi vận hành. Người học sẽ xây dựng một **pre-deployment gate** dựa trên bằng chứng, biết khi nào nên **dừng triển khai**, cách dùng digest để rollback có thể tái lập và cách xác nhận container mới thực sự chạy artifact đã duyệt.

> **Phạm vi an toàn:** Các lệnh `inspect`, `config` và kiểm tra registry trong bài chủ yếu là đọc-only, nhưng có thể hiển thị thông tin nội bộ hoặc truy cập registry từ xa. Những lệnh `pull`, `up`, `create`, `service update`, `rollback` hoặc dọn tài nguyên chỉ thực hiện trên **Docker Engine/VM lab riêng** hay môi trường đã được phê duyệt. Không thay production tags, không xóa volumes, không chạy `prune` để “sửa” lỗi preflight. Các tên registry/digest dạng mẫu là **placeholder cần được thay bằng giá trị đã xác minh**, không phải image thật.

## 1. Preflight là cổng trước rollout, không chỉ là kiểm tra YAML

Một quy trình kiểm tra hợp lý phải trả lời đủ sáu câu hỏi:

| Câu hỏi | Bằng chứng cần có | Khi nào phải dừng? |
| --- | --- | --- |
| **Đúng môi trường?** | Docker context, daemon/cluster và Compose project | Sai Docker context/project, không chắc đối tượng sẽ bị đổi |
| **Đúng image?** | Repository + digest được pipeline phát hành, artifact có thể pull theo digest | Chỉ biết mutable tag, digest không khớp release record |
| **Đúng nền tảng?** | `linux/amd64`, `linux/arm64` hoặc target platform khác | Artifact không có manifest tương thích node/Engine |
| **Đúng nguồn gốc?** | Test gate, provenance/chữ ký, SBOM, policy scan | Publisher/identity không tin cậy hoặc chưa qua security policy |
| **Đúng cấu hình?** | Mô hình Compose đã merge/nội suy, diff với baseline đã duyệt | Port/mount/secret/DB endpoint/permissions đổi ngoài phạm vi |
| **Có phục hồi được?** | Digest cũ, cấu hình cũ, backup/restore test, migration plan | Không có cách rollback tương thích dữ liệu hoặc có thao tác phá hủy chưa duyệt |

**Nếu một trong các điều kiện bắt buộc chưa đạt, kết quả phải là NO-GO**, không phải triển khai trước rồi xử lý sau. Ngược lại, cấu hình hợp lệ và digest chính xác cũng **không tự chứng minh ứng dụng sẵn sàng**; vẫn cần smoke tests, readiness/health metrics và quan sát sau rollout.

```mermaid
flowchart TD
    START["Đề nghị phát hành version mới"] --> CONTEXT["1. Xác định Docker context / project / owner"]
    CONTEXT --> DIGEST["2. Kiểm tra digest + platform"]
    DIGEST --> TRUST["3. Chữ ký / provenance / test / scan"]
    TRUST --> CONFIG["4. Compose config đã resolve + diff"]
    CONFIG --> DATA["5. Volume / migration / backup / rollback"]
    DATA --> GATE{"Tất cả policy gates PASS?"}
    GATE -->|"Không"| HOLD["NO-GO: lưu evidence + sửa nguyên nhân"]
    GATE -->|"Có"| PLAN["6. Rollout giới hạn + theo dõi"]
    PLAN --> VERIFY["Kiểm tra container image ID/digest<br/>health, logs, SLO"]
    VERIFY -->|"Không đạt"| RESTORE["Rollback có kiểm soát<br/>và xử lý dữ liệu riêng"]
    VERIFY -->|"Đạt"| CLOSE["Ghi release record và đóng thay đổi"]
```

### 1.1. Phân biệt “tạo phiên bản mới” với “tạo container mới”

- **Tạo release artifact:** build/test image, xuất lên registry, ghi digest và provenance. Đó là **version của artifact**.
- **Thay service configuration:** đổi image reference, env, network, limits, secrets/mounts hoặc scaling. Đó là **version của deployment configuration**.
- **Recreate container:** tạo runtime instance mới từ image/config đã chọn. Đó là **thay một instance**, không nhất thiết thay artifact version.
- **Database migration:** thay **data schema/state**, có vòng đời/rollback riêng với image.

Một release record nên liên kết bốn lớp ấy thay vì chỉ ghi “deploy v2 thành công”.

## 2. Tag, digest, image ID và multi-platform image index

### 2.1. Tag là tên có thể thay đổi

Image reference có dạng:

```text
registry.example.invalid/team/payments-api:2.7.0
registry.example.invalid/team/payments-api:stable
registry.example.invalid/team/payments-api@sha256:<64-hex-characters>
```

Trong ba dòng này, hai dòng có `:tag` là **nhãn** được registry dùng để trỏ đến một manifest/index. Registry operator có thể đẩy lại tag, hoặc một pipeline có thể vô ý ghi đè tag nếu không có immutable-tag policy. Vì vậy tag `2.7.0` thường tiện cho con người, nhưng **không phải bằng chứng mật mã rằng nó vẫn trỏ tới đúng bytes đã được kiểm thử**.

Digest `sha256:...` là **hash của nội dung đối tượng OCI/Docker manifest hoặc image index được tham chiếu**, cho phép chọn đúng artifact đó theo nội dung. Tuy nhiên, **digest đúng không tự chứng minh publisher đáng tin**: ai cũng có thể tính SHA-256 của một image độc hại. Muốn tin nguồn gốc phải kiểm tra chữ ký/attestations và policy riêng.

### 2.2. Ba loại định danh khác nhau

| Định danh | Ví dụ | Nó nhận diện cái gì? |
| --- | --- | --- |
| **Tag** | `repo/api:2.7.0` | Alias registry, có thể thay đổi nếu không khóa |
| **Image index/manifest list digest** | `repo/api@sha256:<INDEX_HASH>` | Danh sách manifests cho các nền tảng (có thể kèm attestations) |
| **Platform image manifest digest** | `repo/api@sha256:<AMD64_MANIFEST_HASH>` | Một image manifest cho nền tảng cụ thể |
| **Local image ID** | `sha256:<CONFIG_HASH>` từ `docker image inspect .Id` | Digest của **image configuration object** ở image store |
| **Container .Image** | `sha256:<CONFIG_HASH>` từ `docker inspect CONTAINER` | Image ID mà container đã được tạo từ đó |

**Không so sánh máy móc image ID với registry manifest digest.** Trong nhiều trường hợp chúng là hai hash **khác nhau nhưng cùng thuộc một artifact**: image ID hash config object; manifest digest hash manifest, trong khi index digest hash manifest list. Cần ánh xạ đúng thông qua **registry reference, platform, manifest và image configuration**.

### 2.3. Vì sao multi-platform image có nhiều digest?

Một tag `repo/api:2.7.0` có thể trỏ đến **image index**:

```mermaid
flowchart TD
    TAG["repo/api:2.7.0<br/>Tag có thể đổi"] --> IDX["OCI image index<br/>Digest I"]
    IDX --> AMD["linux/amd64 manifest<br/>Digest A"]
    IDX --> ARM["linux/arm64 manifest<br/>Digest B"]
    IDX -. "Attestation manifest<br/>tùy publisher" .-> ATT["Provenance / SBOM"]
    AMD --> CONF1["Image config<br/>Image ID C"]
    ARM --> CONF2["Image config<br/>Image ID D"]
```

Nếu CI phê duyệt **index digest I**, một node `linux/amd64` sẽ chọn manifest A phù hợp, còn node `linux/arm64` chọn manifest B. Cùng index digest **không có nghĩa** hai node có cùng local image ID. Ngược lại, nếu chỉ pin **amd64 child manifest A**, việc kéo image đó trên arm64 không tự có artifact phù hợp.

Một image index có thể chứa các entries `unknown/unknown` gắn với attestations trong một số build outputs. **Không đếm mọi manifest trong index như nền tảng có thể chạy**; hãy kiểm tra trường `platform.os` và `platform.architecture`.

### 2.4. Quy tắc kiểm chứng

1. Nhận digest từ **release pipeline được tin cậy** sau khi image được push. Không tự lấy một tag từ Internet rồi coi digest hiện tại mặc nhiên đã được phê duyệt.
2. Xác định digest ghi trong release record là **index digest** hay **platform manifest digest**.
3. Kiểm tra image có nền tảng phục vụ đúng Docker hosts/Swarm nodes.
4. Gắn kiểm thử, scan và chữ ký vào đúng artifact/digest; nếu source/tag được republish, yêu cầu lại release approval.
5. Dùng `repository@sha256:<DIGEST>` khi triển khai; giữ tag như metadata tham khảo nếu cần.

## 3. Lệnh kiểm tra digest trước khi kéo hoặc triển khai

### 3.1. Xác định đúng Docker daemon và quyền truy cập registry

```bash
# Đọc-only trong Docker context hiện hành.
docker context show
docker context ls
docker version
docker info --format 'Server={{.ServerVersion}} OS={{.OSType}} Arch={{.Architecture}}'
```

Docker CLI có thể trỏ đến remote Engine hoặc Docker Desktop VM. **Thông tin từ local laptop không chứng minh các nodes triển khai dùng cùng platform hoặc cùng credentials.** Với registry riêng, cần xác nhận DNS/TLS, quyền pull read-only và certificate trust trên nơi thực sự tải image.

### 3.2. Kiểm tra image trong registry không cần tạo container

Giả sử pipeline đã cung cấp biến `APP_IMAGE_REF` có giá trị `registry.example.invalid/team/api@sha256:<DIGEST_DA_DUYET>`:

```bash
# APP_IMAGE_REF phải lấy từ release record đã phê duyệt.
: "${APP_IMAGE_REF:?Cần image reference đã pin digest}"

case "$APP_IMAGE_REF" in
  *@sha256:*) echo "Reference có cú pháp digest" ;;
  *) echo "NO-GO: chỉ có tag hoặc thiếu digest" >&2; exit 1 ;;
esac

# Tra cứu registry manifest/index, không chạy service.
docker buildx imagetools inspect "$APP_IMAGE_REF"
```

Đoạn shell `case` **chỉ kiểm tra định dạng đơn giản**, không xác minh độ dài SHA-256, nguồn tin hoặc chữ ký. Bước kiểm tra thật phải so **digest đầy đủ** với release attestation được phê duyệt; nếu không thể fetch digest hoặc registry trả lỗi xác thực, coi là NO-GO và điều tra, **không fallback sang `:latest`**.

Lệnh `docker buildx imagetools inspect` truy vấn **registry metadata** và có thể liệt kê child manifests/platforms; nó không tự kiểm tra quá trình runtime, migration, chữ ký publisher hay policy vulnerabilities.

### 3.3. Xem manifest JSON khi cần kiểm toán platform

```bash
# Output này có thể dài; lọc thông tin theo quyền được cấp.
docker buildx imagetools inspect --raw "$APP_IMAGE_REF"
```

Với index JSON, kiểm tra `.manifests[].platform.os`, `.manifests[].platform.architecture`, `.manifests[].digest` và `.mediaType`. Một image chỉ có `linux/amd64` không thể được coi là đã kiểm thử/được phép chạy cho toàn bộ fleet `linux/arm64`.

**Không dùng một digest 64 ký tự tự nghĩ ra để test production.** Chuỗi SHA-256 ví dụ chỉ minh họa vị trí cú pháp; khi cần làm lab, hãy dùng image công khai và ghi lại digest **thực tế tại thời điểm lab** từ nguồn được tin cậy.

### 3.4. Kiểm tra image đã tải về Docker Engine

Sau khi được phép pull một image cụ thể, có thể quan sát:

```bash
# Chỉ trên Docker Engine lab/được phép; pull có tác dụng ghi image store.
docker pull --platform linux/amd64 "$APP_IMAGE_REF"

# Xem image ID, OS/architecture và những RepoDigests đã được ghi nhận.
docker image inspect "$APP_IMAGE_REF" \
  --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}'
docker image inspect "$APP_IMAGE_REF" \
  --format '{{json .RepoDigests}}'
```

`RepoDigests` có thể rỗng cho image build/tag local hoặc thay đổi cách trình bày theo image store và thao tác pull. Không lấy việc trường này rỗng làm bằng chứng image bị tấn công; cần đối chiếu **đường đi build/pull, digest từ registry, image ID và container runtime**.

Nếu image là multi-platform index, `--platform` phải phù hợp máy/runner đang được kiểm tra; ví dụ `linux/amd64` chỉ đúng khi bạn chủ ý xác minh nền tảng đó. Trong nhiều hệ thống phải chạy thêm kiểm tra `linux/arm64` hoặc nền tảng của từng node.

## 4. Digest đúng nhưng chưa đủ: chữ ký, provenance, SBOM và test

### 4.1. Digest giải quyết integrity, không giải quyết identity

Digest trả lời câu hỏi **“artifact bytes có đúng đối tượng được chỉ định không?”**, nhưng không tự trả lời **“ai đã xuất bản artifact, được xây từ source nào, chạy tests nào và có đáp ứng policy không?”**.

| Bằng chứng | Nó giúp xác minh điều gì? | Không thể kết luận gì chỉ từ bằng chứng đó? |
| --- | --- | --- |
| Image digest | Đúng manifest/index content được chỉ định | Publisher/CI được tin cậy |
| Chữ ký image | Một identity/key hợp lệ theo chính sách đã ký artifact digest | Source code hoặc runtime không có lỗ hổng |
| Provenance attestation | Build inputs, source revision, builder, workflow/materials tùy mức | Mọi script đều an toàn hoặc metadata không bị giả nếu không xác minh signer |
| SBOM | Components/packages đã được khai báo/phát hiện | Không có component ẩn hoặc CVE mới |
| Vulnerability scan | Findings theo DB/policy tại thời điểm quét | Không bao giờ phát sinh CVE mới |
| Test results | Bộ test cụ thể đã đạt trên artifact/environment cụ thể | Tương đương production 100% |
| Release approval | Một chủ thể có thẩm quyền đã chấp thuận version và config | Không loại bỏ nhu cầu monitor/rollback |

Docker Buildx có thể tạo provenance/SBOM attestations theo cách build; chỉ khi được publish/lưu đúng cách và **kiểm tra nguồn gốc/identity** thì attestations mới có giá trị làm gate. Image `sha256` đúng nhưng test report thuộc **một digest khác** phải coi là FAIL.

### 4.2. Chuỗi bằng chứng release

```mermaid
flowchart LR
    COMMIT["Git commit SHA + lockfiles"] --> BUILD["Trusted CI build"]
    BUILD --> IMG["Image index/manifest digest"]
    IMG --> TEST["Unit/integration/smoke<br/>cùng digest & platform"]
    IMG --> SBOM["SBOM + vulnerability policy"]
    IMG --> SIGN["Signature + provenance<br/>identity verified"]
    TEST --> APPROVE["Release record<br/>go/no-go"]
    SBOM --> APPROVE
    SIGN --> APPROVE
    APPROVE --> PIN["Deploy repo@sha256:..."]
```

**Kiểm tra đúng thứ tự:** Trước hết lấy digest từ trusted build, gắn evidence lên digest ấy, sau đó chọn cùng digest để triển khai. Nếu chỉ biết tag trước, hãy resolve tag thành digest, so với release approval rồi đóng băng ref; đừng để pipeline vừa kiểm tra tag xong thì tag bị thay (TOCTOU).

### 4.3. Chữ ký và attestations: dùng policy của tổ chức

Công cụ như Sigstore Cosign, Notation hoặc một registry/admission system hỗ trợ kiểm tra chữ ký theo key/certificate identity/workflow restrictions. Vì cấu hình trust root khác nhau, **không nên đưa một lệnh `cosign verify` thiếu `--key` hoặc thiếu identity/issuer policy rồi coi kết quả là xác thực đầy đủ**.

Một policy thực tế cần xác định: allowed repositories, build workflow identity, OIDC issuer, signing key/certificate, source ref, vulnerability threshold, expiry/revocation và cấp phê duyệt ngoại lệ. Không hạ policy chỉ để digest đã chọn vượt qua bước kiểm tra.

## 5. Kiểm tra cấu hình sẽ thực sự được dùng bởi Docker Compose

`compose.yaml` bạn nhìn trong editor **không nhất thiết là mô hình cuối**: Docker Compose có thể merge nhiều `-f` files, nội suy biến shell/`.env`, áp dụng profiles và mở rộng cú pháp ngắn. Lệnh `docker compose config` hiển thị **mô hình Compose đã được parse và resolve**, không phải bản mô tả thô ban đầu.

### 5.1. Các lệnh preflight chỉ đọc

```bash
# Ví dụ dùng đúng hai file ở môi trường đã được phân quyền.
docker compose \
  -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env \
  -p payments-prod config --quiet

# Liệt kê image names trong mô hình đã resolve.
docker compose \
  -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env \
  -p payments-prod config --images

# Hash cấu hình theo từng service, dùng làm tín hiệu diff.
docker compose \
  -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env \
  -p payments-prod config --hash
```

Các file `compose.prod.yaml` và `config/release.env` là **ví dụ**; không tồn tại trong bài lab trừ khi người học tạo tương ứng. Trên production phải dùng **đúng bộ file và project name mà CD thực sự sẽ triển khai**, không kiểm tra môi trường local rồi deploy bằng một tổ hợp flag khác.

**Phạm vi của từng tùy chọn:**

- `config -q`: parse/validate model, **không kết nối container, không kiểm tra DB readiness hoặc chữ ký image**.
- `config --images`: liệt kê các image references từ model, giúp phát hiện `latest` hoặc image repo ngoài allowlist.
- `config --hash`: in service configuration hashes, hữu ích so drift **cùng phiên bản Compose/cùng các inputs đã resolve**; không phải chữ ký mật mã bảo đảm quyền triển khai hoặc digest của image.
- `config --environment`: liệt kê biến môi trường dùng nội suy; **có thể làm lộ giá trị nhạy cảm**, không lưu trực tiếp output này vào CI logs công khai.
- `config --format json`: phục vụ máy đọc/policy checks, nhưng JSON vẫn có thể chứa environment/secrets.

### 5.2. Khóa image theo digest trong Compose

Docker Compose CLI hiện hành có:

```text
docker compose config --resolve-image-digests
docker compose config --lock-image-digests
```

- `--resolve-image-digests` resolve image tags trong mô hình thành digest-pinned references khi có thể, có thể cần truy cập registry.
- `--lock-image-digests` tạo **một file override chứa các image digests**, phục vụ lưu/đánh giá và áp dụng lại theo release workflow.

**Cẩn thận:** Resolve tag sang digest tại thời điểm preflight **không tự biến digest vừa tìm được thành artifact được phê duyệt**. Cần **so sánh** với digest ghi trong release record; nếu khác thì **NO-GO**. Khi dùng override từ `--lock-image-digests`, phải kiểm tra nội dung, kiểm soát quyền ghi/commit và bảo đảm **bước deploy thật dùng cùng override**. Đừng ghi đè cấu hình đang chạy ngoài change control.

### 5.3. Interpolation: một file nhưng nhiều kết quả

```yaml
services:
  api:
    image: "${IMAGE_REF:?Bắt buộc cung cấp image đã duyệt}"
    environment:
      APP_ENV: "${APP_ENV:-staging}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
```

Nếu shell của CI có `APP_ENV=production`, kết quả có thể khác khi chạy trên máy lập trình có `APP_ENV` rỗng. Với Docker Compose, nguồn nội suy có precedence giữa shell env, `--env-file` và `.env` theo tài liệu; **khác** với precedence của `environment` lúc container chạy.

`${IMAGE_REF:?}` khiến Compose báo lỗi nếu thiếu hoặc rỗng; đây là **guard cấu hình** hữu ích để tránh fallback sang `:latest`. Nhưng nó **không** xác minh chuỗi được cấp là digest đã duyệt; CI cần kiểm tra riêng.

### 5.4. Đừng nhầm .env interpolation với runtime secrets

- File `.env` hoặc `--env-file` dùng cho Compose interpolation, **không tự là secret store**.
- `services.api.env_file` truyền những biến vào **environment của container**; secrets có thể hiển thị ở process/container metadata và logs tùy cách dùng.
- `services.api.secrets` cấp runtime secret theo Compose model, thường dưới dạng file mount; nguồn file/env vẫn phải được bảo vệ bên ngoài Compose.
- BuildKit `build.secrets` phục vụ **lúc build image** và không tự được cấp trong runtime container.

**Không in secrets trong `docker compose config`, `docker inspect` hoặc CI failure reports.** Nếu cần diff cấu hình, dùng đầu ra đã loại nhạy cảm, chỉ so các key/paths/boolean/tên secret và lưu evidence ở nơi có quyền.

## 6. Ma trận cấu hình bắt buộc kiểm tra trước recreate

| Thành phần | Cần so với baseline nào? | Nếu sai, có thể xảy ra |
| --- | --- | --- |
| `image` / digest | Release record + registry/platform | Triển khai image khác bản đã test |
| `platform` | Docker host architecture + manifest | Pull fail hoặc chạy sai nền tảng/không có binary tương thích |
| `environment`, `env_file` | Schema biến config đã duyệt | Nhầm DB URL/feature flag, bật debug ngoài ý muốn |
| `secrets` / `configs` | Scope, owner, version, mount destination | Startup lỗi hoặc lộ credential nếu nhầm đường dẫn |
| `ports` / `expose` | Network/ingress contract, firewall | Mở cổng ra ngoài hoặc xung đột host port |
| `networks` / aliases | DNS/ACL, external networks | App không truy cập dependency hoặc mở rộng trust boundary |
| `volumes` / `tmpfs` / bind | Backup, driver, source/destination, permissions | Che file trong image, ghi sai dữ liệu, mất state khi recreate |
| `user`, `group_add` | Quyền file/volume, threat model | Permission denied hoặc chạy root không chủ ý |
| `read_only`, `cap_drop/add`, `privileged` | Security baseline | Giảm cô lập, đòi quyền rộng hơn yêu cầu |
| `resources` / memory/cpus/pids | Capacity và sizing đã đo | OOM, CPU starvation, node overload |
| `healthcheck` | Startup/readiness contract, timeout/retries | FALSE healthy hoặc lặp restart/không được giám sát |
| `depends_on` | Thứ tự và health dependency | Request lỗi trong giai đoạn startup |
| `restart` / stop grace | Shutdown SIGTERM, graceful drain, retry | Mất dữ liệu đang xử lý hoặc crash loop |
| `command` / `entrypoint` | Runtime contract và cấu hình migration | Start nhầm command/skip init logic |
| `profiles` / `scale` | Service nào cần được bật | Thiếu service hoặc thừa workload |
| `labels` / release metadata | Owner, commit, ticket, environment | Mất khả năng truy vết/retention |

### 6.1. Ports: một thay đổi nhỏ có thể mở đường tấn công

```yaml
services:
  api:
    ports:
      - "127.0.0.1:18080:8080"
```

Binding host `127.0.0.1` thường giới hạn truy cập vào loopback trên host, trái với published port không có host IP cụ thể có thể bind rộng theo daemon/Compose config. Với Docker Desktop/host network có khác biệt môi trường, vẫn phải xác minh firewall/proxy thực tế. Không thay thành `18080:8080` chỉ vì cấu hình ngắn hơn mà không review phạm vi exposed.

Trong Compose network, service khác có thể gọi `http://api:8080` không cần publish ra host. Khi deploy production, kiểm tra ingress/reverse proxy/TLS, tránh nhầm `EXPOSE` trong Dockerfile với việc công bố cổng ra ngoài.

### 6.2. Mounts: config đúng cú pháp vẫn có thể làm dữ liệu “biến mất”

```yaml
services:
  api:
    volumes:
      - app-data:/var/lib/app
volumes:
  app-data:
```

`/var/lib/app` được **volume che nội dung sẵn có trong image** tại destination khi mount. Nếu release mới ghi dữ liệu vào đường dẫn mới hoặc đổi volume name, người dùng có thể tưởng “mất dữ liệu” trong khi thực tế app trỏ tới volume khác.

Kiểm tra `source`, `target`, driver, external/managed ownership, access mode, permission và backup; không dùng `docker compose down -v` hay `docker volume prune` để giải quyết lỗi cấu hình trước khi điều tra.

### 6.3. Health, readiness và resource limits

`docker compose up --wait` đợi services ở trạng thái running/healthy theo điều kiện của Compose, **không thay thế acceptance test nghiệp vụ**. Một endpoint `/health` trả HTTP 200 chỉ chứng minh điều nó được lập trình để kiểm tra. Ngoài health, cần quan sát startup logs, request success, latency, queue backlog, DB migrations và error budgets.

CPU/memory/pids limits phải được kiểm chứng trên target Engine phù hợp; một setting hợp lệ nhưng thấp hơn nhu cầu thực có thể gây OOM sau release. Đặc biệt với stateful workloads, xác nhận stop grace, backups và migration trước khi recreate.

## 7. So sánh cấu hình mới với cấu hình đang chạy

Một bản release có thể cố ý đổi image nhưng **không được phép đổi DB endpoint hoặc volume mount**. Vì vậy cần phân loại **expected diff** và **unexpected diff**.

### 7.1. Hai đối tượng so sánh khác nhau

| Đối tượng A | Đối tượng B | Câu hỏi |
| --- | --- | --- |
| Release manifest version cũ đã duyệt | Release manifest version mới đã duyệt | Đã phê duyệt đổi những key nào? |
| Compose model sau nội suy của bản mới | Compose model đã được áp dụng/ghi lại trong release trước | Diff cấu hình triển khai dự kiến là gì? |
| Mô hình mong muốn bản mới | `docker inspect` của containers hiện chạy | Có drift do chỉnh tay, overrides hoặc runtime khác model không? |
| Image ID/digest hiện chạy | Approved digest mới | Đang thay image nào, có đúng platform không? |
| Migration/schema cũ | Migration/schema tương thích với code mới | Rollback code có còn đọc được dữ liệu mới không? |

Chỉ so hai YAML nguyên gốc là chưa đủ nếu chúng được dùng với các `-f`, profiles, `--env-file` hoặc biến shell khác nhau.

### 7.2. Kiểm tra container hiện hữu trên đúng daemon

```bash
# Chỉ đọc; PROJECT/SERVICE là ký hiệu ví dụ.
docker compose -p PROJECT ps -a
CID="$(docker compose -p PROJECT ps -q SERVICE)"

docker inspect --format \
  'container={{.Id}} image_id={{.Image}} created={{.Created}} status={{.State.Status}}' \
  "$CID"
docker inspect --format '{{json .Mounts}}' "$CID"
docker inspect --format '{{json .HostConfig.PortBindings}}' "$CID"
```

`docker inspect` có thể chứa raw environment và metadata nhạy cảm; ưu tiên truy vấn trường cụ thể, không đẩy toàn bộ JSON vào CI log công khai.

**So sánh image ID container với image ID local tag** giúp phát hiện container chưa recreate khi tag đã đổi. Nhưng không được suy image ID chính là registry digest; cần release record để nối ảnh đã pull với artifact đã duyệt.

### 7.3. Hash cấu hình không phải chữ ký bảo mật

```bash
docker compose -p PROJECT config --hash
```

Một hash thay đổi là tín hiệu nên điều tra configuration drift. Tuy nhiên nó:

- Phụ thuộc cấu hình đã merge/interpolate và semantics/phiên bản CLI.
- Không tự xác nhận nguồn image, identity signer hoặc vulnerability policy.
- Không thể hiện state của external DB, config bên ngoài Compose, secret rotation hay dữ liệu volume.
- Không phải bản sao lưu/undo và không xác minh health của container.

Hãy giữ release manifest đã duyệt cùng digest và bản diff đã loại thông tin nhạy cảm thay vì chỉ lưu duy nhất một chuỗi hash.

## 8. Lab riêng: kiểm tra image ID và Compose config trước khi recreate

Lab này minh họa **cách kiểm tra quyết định**, không giả vờ biến image build local thành registry-signed artifact. Nó dùng Docker Engine được phép, Python chuẩn thư viện và một image local tên `release-preflight-lab:local`. Digest registry chưa được sử dụng trong lab; phần production workflow ở mục sau mới yêu cầu `repo@sha256:...`.

### 8.1. Tạo thư mục lab và Dockerfile

Trong thư mục mới (không chứa dữ liệu thật), tạo `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY app.py /app/app.py
USER 10001:10001
EXPOSE 8080
CMD ["python", "/app/app.py"]
```

Tạo `app.py`:

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            code, body = 200, "ok\n"
        elif self.path == "/version":
            code = 200
            body = os.environ.get("APP_VERSION", "unset") + "\n"
        else:
            code, body = 404, "not found\n"
        raw = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Trong lab, `APP_VERSION` là **cấu hình runtime**, không phải hash của image. Nó giúp quan sát sự khác biệt giữa **giá trị env đang chạy** và **image ID đã build**, nhưng một actor có thể đặt version bất kỳ; endpoint version chỉ là một bằng chứng hỗ trợ, không thay thế digest.

### 8.2. Tạo compose.yaml có guard cho image ref

```yaml
services:
  api:
    image: "${IMAGE_REF:?Phải chọn image rõ ràng}"
    environment:
      APP_ENV: "${APP_ENV:-lab}"
      APP_VERSION: "${APP_VERSION:?Phải có version}"
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=16m
    ports:
      - "127.0.0.1:18080:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s
    restart: "no"
```

Compose file này không có `build:`; image được build trước rồi mới được sử dụng. Cách này tách **artifact selection** khỏi **runtime configuration**. Bind port vào loopback để hạn chế public exposure; nếu host port `18080` đã có service khác chiếm, cần đổi sang port trống **đã kiểm tra**, không stop service của người khác.

### 8.3. Tạo lab.env không chứa bí mật

```dotenv
IMAGE_REF=release-preflight-lab:local
APP_VERSION=lab-v1
APP_ENV=lab
```

File `lab.env` chỉ dùng nội suy Compose; **không chứa token/mật khẩu**. Trên các dự án thật, đưa những biến không nhạy cảm vào versioned release config, còn runtime secrets dùng secret manager/Compose secrets phù hợp.

### 8.4. Kiểm tra mô hình trước khi tạo container

```bash
# Chỉ chạy trên Docker Engine/VM lab có quyền.
docker context show
docker compose --env-file lab.env -p release-preflight-lab config --quiet
docker compose --env-file lab.env -p release-preflight-lab config --images
docker compose --env-file lab.env -p release-preflight-lab config --hash

# Hãy kiểm tra đúng image reference và các key quan trọng,
# không đăng full config lên kênh công khai nếu nó có dữ liệu nhạy cảm.
docker compose --env-file lab.env -p release-preflight-lab config
```

Kết quả mong đợi: model hợp lệ, image `release-preflight-lab:local`, APP_ENV `lab`, APP_VERSION `lab-v1`, host port `127.0.0.1:18080`, user `10001:10001`, `read_only` bật và healthcheck có cấu hình.

**Lưu ý:** `config --quiet` không kết nối registry và không xác minh image tồn tại trong local daemon. Nó **không bảo đảm** port 18080 đang trống, image sẽ start được hoặc app health tốt.

### 8.5. Build đúng image local và ghi nhận image ID

Chỉ trong thư mục lab riêng:

```bash
docker build --progress=plain -t release-preflight-lab:local .

# Một image ID do Docker Engine tính cho image configuration.
docker image inspect release-preflight-lab:local \
  --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}'
docker image inspect release-preflight-lab:local \
  --format 'ENV={{json .Config.Env}} USER={{.Config.User}}'
```

Kỳ vọng image ID là `sha256:...`; việc Dockerfile dùng `USER` non-root và `CMD` phù hợp có thể xác minh từ config. Không đăng output image inspect chứa env thật ở dự án có secrets.

**Đây chưa phải bước release:** Image local chưa có registry manifest digest, chữ ký/provenance hay evidence test release chính thức. Mục đích là hiểu image ID và config trước khi chuyển sang registry-pinned workflow.

### 8.6. Tạo container lab sau khi preflight PASS

Nếu bạn đã xác nhận Docker context là môi trường lab, port 18080 chưa được dùng và image thuộc bài này:

```bash
docker compose --env-file lab.env -p release-preflight-lab \
  up -d --no-build --pull never --wait --wait-timeout 60

docker compose --env-file lab.env -p release-preflight-lab ps
CID="$(docker compose --env-file lab.env -p release-preflight-lab ps -q api)"
docker inspect --format 'container_image_id={{.Image}}' "$CID"
docker inspect --format '{{json .Mounts}}' "$CID"

# Bỏ qua proxy hệ thống khi gọi endpoint loopback trong VM lab.
curl --noproxy '*' --fail --silent http://127.0.0.1:18080/health
curl --noproxy '*' --fail --silent http://127.0.0.1:18080/version
```

Kỳ vọng: `/health` trả `ok`, `/version` trả `lab-v1`, và `docker inspect` cho thấy container image ID tương ứng image local đã build. Nếu host của bạn không cài `curl`, có thể dùng một HTTP client khác; **không bắt buộc cài curl trong image** chỉ để kiểm tra từ host.

**Không chạy bước này nếu port trùng hoặc project name đã có owner khác.** `--wait` đợi container health/running nhưng không bảo đảm API nghiệp vụ đúng. Nếu timeout, xem `docker compose ... ps` và `logs`, không tự tăng tài nguyên production.

### 8.7. Đổi một giá trị cấu hình mà không đổi image

Sửa **duy nhất** một dòng trong `lab.env`:

```dotenv
APP_VERSION=lab-v2
```

Giữ `IMAGE_REF=release-preflight-lab:local` và `APP_ENV=lab`. Sau đó:

```bash
docker compose --env-file lab.env -p release-preflight-lab config --quiet
docker compose --env-file lab.env -p release-preflight-lab config --hash
docker image inspect release-preflight-lab:local --format '{{.Id}}'

# Chỉ lab; Compose sẽ so sánh cấu hình và recreate nếu cần.
docker compose --env-file lab.env -p release-preflight-lab \
  up -d --no-build --pull never --wait --wait-timeout 60

CID="$(docker compose --env-file lab.env -p release-preflight-lab ps -q api)"
docker inspect --format 'container_image_id={{.Image}}' "$CID"
curl --noproxy '*' --fail --silent http://127.0.0.1:18080/version
```

Kỳ vọng: `/version` trả `lab-v2`, service configuration hash đổi, nhưng **image ID vẫn không đổi**. Container có thể đã được recreate bởi Compose vì environment thay đổi, dù Docker không hề build image mới.

**Bài học:** Một “phiên bản triển khai” có thể thay do config, không phải code/image. Release record cần ghi **cả artifact digest và configuration revision**; chỉ so image hash là bỏ sót nguyên nhân sự cố.

### 8.8. Dọn đúng phạm vi lab

```bash
docker compose --env-file lab.env -p release-preflight-lab down

# Chỉ xóa image do lab tạo, sau khi xác nhận không container khác dùng.
docker image rm release-preflight-lab:local
```

Không chạy `docker system prune`, `docker volume prune`, `docker compose down -v` hoặc lệnh xóa hàng loạt. Sau khi dọn, thư mục source lab trên host vẫn còn để học viên tự kiểm tra/diff.

## 9. Preflight release thật: tách “đọc bằng chứng” khỏi “triển khai”

Ở môi trường staging/production, **đầu vào được tin cậy phải đến từ CI release record**, không được lấy từ việc người vận hành tự gõ tag:

```text
Release ID:       REL-2026-XXX             (mã ví dụ)
Source commit:    <FULL_COMMIT_SHA>
Image repo:       registry.example.invalid/team/api
Image digest:     sha256:<APPROVED_DIGEST>
Digest kind:      OCI index / platform manifest
Platforms:        linux/amd64, linux/arm64
Test evidence:    <CI_JOB_OR_ATTESTATION_ID>
Signature/policy: <VERIFIED_SIGNER_AND_RESULT>
SBOM/scan:        <REPORT_REF_AND_POLICY_RESULT>
Config revision:  <GIT_COMMIT_OF_DEPLOYMENT_CONFIG>
Compose inputs:   <FILES + PROFILES + ENV_SOURCE + PROJECT>
Data plan:        <MIGRATION_AND_RESTORE_PLAN>
Rollback:         <PREVIOUS_DIGEST_AND_CONFIG>
Approval:         <CHANGE_TICKET + OWNERS>
```

Các giá trị trong dấu `<...>` là **mẫu điền** trong hồ sơ, không phải image IDs thật. Chỉ lưu identifiers và link đến secret store, **không ghi token, mật khẩu hay private keys vào release record**.

### 9.1. Dùng expected digest làm nguồn chuẩn

Một người triển khai cần biết **điều gì được phê duyệt** trước khi truy vấn registry; nếu dùng output registry hiện tại làm expected digest, một tag đã bị thay có thể “được xác minh” bằng chính trạng thái bị sửa ấy.

```mermaid
flowchart LR
    E["Expected digest từ CI trusted release"] --> CMP{"So với actual digest<br/>của image ref trên registry"}
    R["Registry manifest của tag/ref"] --> CMP
    CMP -->|"Khớp"| PROV["Verify provenance, signer,<br/>platform, scan"]
    CMP -->|"Không khớp"| STOP["NO-GO: giữ nguyên release cũ"]
    PROV -->|"PASS"| CONF["Resolve/diff Compose config"]
    PROV -->|"FAIL"| STOP
    CONF -->|"PASS"| ALLOW["Đủ điều kiện phê duyệt rollout"]
    CONF -->|"FAIL"| STOP
```

Nếu phát hành image theo `repository@sha256:<DIGEST>` ngay từ đầu, không cần dựa vào mutable tag để chọn runtime artifact. Vẫn cần kiểm tra digest có **được ký, được duyệt và được registry phục vụ cho platform mong muốn**.

### 9.2. Bash preflight skeleton: kiểm tra cú pháp digest và registry

Đây là **mẫu logic**, không phải pipeline đã được cấu hình signing/policy đầy đủ:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${APPROVED_REPO:?Thiếu repository được phê duyệt}"
: "${APPROVED_DIGEST:?Thiếu digest trong release record}"

# Bắt buộc đúng dạng sha256: + 64 ký tự hex.
if [[ ! "$APPROVED_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]; then
  echo "NO-GO: digest sai định dạng" >&2
  exit 1
fi

APP_IMAGE_REF="${APPROVED_REPO}@${APPROVED_DIGEST}"
export APP_IMAGE_REF

echo "Kiểm tra registry artifact đã pin (không in secrets)..."
docker buildx imagetools inspect "$APP_IMAGE_REF" >/dev/null

# Chú ý: bước tiếp theo là kiểm tra signature/provenance/platform/scan
# qua các policy gates của tổ chức, chưa được thực hiện trong skeleton.
echo "Registry manifest exists; security/config gates are still required."
```

Đoạn này giúp **fail-fast nếu thiếu/sai định dạng ref hoặc registry không cung cấp digest**, nhưng `imagetools inspect` **không tự ký/xác minh chữ ký**. Nếu security gate chưa có, **không phát hành production chỉ dựa vào kết quả script này**.

### 9.3. Kiểm tra model Compose với cùng input mà deploy sẽ dùng

```bash
# Ví dụ, các file phải tồn tại trong deployment repository thật.
# Biến IMAGE_REF bắt buộc được gắn với APP_IMAGE_REF từ release record.
IMAGE_REF="$APP_IMAGE_REF"
export IMAGE_REF

docker compose \
  -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env \
  -p payments-prod config --quiet

docker compose \
  -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env \
  -p payments-prod config --images

docker compose \
  -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env \
  -p payments-prod config --hash
```

Khi làm thật, verify **service nào** dùng `IMAGE_REF` và service nào còn image tags khác. Nếu `compose.prod.yaml` có `image` override, giá trị cuối có thể không phải `APP_IMAGE_REF`. **Đừng chỉ chạy config -q rồi tự tin image đã pin**; bắt buộc kiểm tra output `--images` và policy về những images phụ trợ.

### 9.4. Những bước này không được thực hiện “bí mật” trong preflight

- Không tự pull/tag/push image nếu người dùng chỉ yêu cầu kiểm tra không thay đổi môi trường.
- Không cập nhật `.env` production hoặc file secrets chỉ để “cho config -q qua”.
- Không tự xóa/recreate containers/volumes/networks khi model chưa được phê duyệt.
- Không tự chuyển sang tag `:latest` khi digest bị thiếu.
- Không bật `--privileged`, host networking hoặc mount Docker socket để test image.
- Không biến untrusted CI workspace thành nguồn độc quyền của release manifests và signing credentials.

## 10. Quan sát thay đổi trước triển khai: plan, diff và cạm bẫy TOCTOU

### 10.1. Dry run giúp quan sát nhưng không phải bằng chứng an toàn đầy đủ

Những phiên bản Compose v2 hỗ trợ tùy chọn toàn cục `--dry-run` có thể mô phỏng một số thao tác, ví dụ:

```text
# Chỉ tham khảo khi Docker Compose CLI đang dùng hỗ trợ.
docker compose --dry-run -p payments-prod up -d
```

Tùy phiên bản, dry-run có thể hiển thị dự kiến pull, tạo network/volume, recreate service... nhưng **không cam kết kiểm tra mọi side effect, quyền truy cập, migration hoặc health**. Đặc biệt, đừng coi một dry-run trên laptop/context A là plan hợp lệ của server/context B.

**Một plan không phải snapshot giao dịch nguyên tử.** Giữa lúc bạn kiểm tra digest và lúc deploy, operator khác có thể sửa Compose inputs, rotate secrets, chuyển tag, chiếm host port hoặc thay đổi Docker daemon/network. Giảm rủi ro bằng cách pin digest, cố định config revision, ghi approval, khóa concurrency/maintenance window và tái kiểm tra ngay trước bước ghi.

### 10.2. Phân loại diff theo mức độ rủi ro

| Thay đổi | Rủi ro thường gặp | Cần phê duyệt/kiểm tra |
| --- | --- | --- |
| Chỉ image digest đổi | Runtime dependencies/API thay đổi | Tests, scan, platform, startup, rollback image |
| `APP_ENV` hoặc DB endpoint đổi | Gửi traffic/data sang môi trường khác | Owner DB, access scope, synthetic/prod safety |
| Volume source/destination đổi | App đọc dữ liệu khác, che file, mất state | Volume owner, backup/restore, migration |
| Host port/interface đổi | Expose ngoài Internet hoặc xung đột cổng | Ingress/firewall/TLS/security review |
| `user` hoặc capabilities đổi | Permission denied hoặc giảm cô lập | Runtime/file permissions, least privilege |
| Healthcheck timeout đổi | False unhealthy hoặc phát hiện lỗi chậm | Startup baseline, retries, readiness |
| Memory/CPU limits đổi | OOM, scheduler chưa đủ capacity | Sizing, load test, error budgets |
| `depends_on`/network đổi | Race startup, mất kết nối | DNS, dependency readiness, network policy |
| Restart/stop grace đổi | Task bị kill khi chưa flush dữ liệu | Graceful shutdown, drain, messaging |
| Database migration có phá vỡ schema | Rollback code không còn tương thích | Expand/contract, backup, migration rehearsal |

### 10.3. CI/CD không nên auto-approve mọi diff

Một cấu hình hợp lệ có thể **hợp lệ về schema nhưng nguy hiểm về nghiệp vụ**: Docker Compose không biết service “payments-api” không được dùng database staging, hoặc một named volume là dữ liệu không thể mất. Cần policy engine, allowlist và/hoặc phê duyệt của owner cho thay đổi nhạy cảm.

## 11. Kế hoạch phát hành: thứ tự thao tác ít rủi ro

Với Compose single-host, một kế hoạch điển hình:

1. **Freeze release inputs:** commit/source, image digest, config files, env sources và rollback record.
2. **Preflight đọc-only:** context, registry manifest/platform, signatures/attestations, scans, config -q/images/hash, diff và data plan.
3. **Phê duyệt GO/NO-GO:** owner application, SRE/security và DBA khi có migration.
4. **Kiểm tra backup/restore:** đặc biệt với persistent volumes và migration.
5. **Chuẩn bị nơi chạy:** capacity, Docker Engine version, network, volumes, secrets và pull permission. Chỉ thao tác nếu được phép.
6. **Triển khai có kiểm soát:** chọn canary/blue-green nếu cần tránh thay cả fleet; Compose trên một host không tự có rolling strategy như orchestrator.
7. **Xác minh sau triển khai:** image ID, health, startup logs, API smoke, latency/error rate, data state.
8. **Commit release record:** actual artifact/config, thời gian và kết quả, ai phê duyệt, rollback plan.

### 11.1. Compose single-host không phải hệ thống rolling deployment đầy đủ

`docker compose up -d` tạo/recreate containers khi config hoặc image thay đổi và có thể gây gián đoạn cho service cần thay. `--wait` hỗ trợ chờ running/healthy nhưng không tự tạo canary split traffic hay blue-green routing. Nếu cần zero/near-zero downtime, thiết kế reverse proxy/canary slot, graceful stop, health/readiness gate và dữ liệu tương thích; hoặc dùng orchestrator thích hợp.

Ví dụ **chỉ minh họa cú pháp thực thi sau khi đã được duyệt**:

```text
docker compose -f compose.yaml -f compose.prod.yaml \
  --env-file ./config/release.env -p payments-prod \
  up -d --no-build --pull always --wait --wait-timeout 120
```

Với các image references đã pin digest, `--pull always` có thể giúp kiểm tra registry/pull availability khi triển khai; **nó không thay thế signature verification**. `--no-build` tránh âm thầm tạo artifact local khác digest đã được duyệt.

**Không copy-paste lệnh production ở trên vào terminal chỉ để thử:** nó có thể recreate containers. Bước này chỉ hợp lệ sau khi các gates PASS và có change authorization.

### 11.2. Giữ config và deployment đi cùng một release unit

Nếu image digest A được duyệt với `DB_SCHEMA_VERSION=5` nhưng operator vô tình triển khai A với `DB_SCHEMA_VERSION=4`, image integrity vẫn PASS nhưng ứng dụng có thể fail. Tốt hơn là lưu một release manifest hoặc commit **chứa digest + non-secret config revision + references tới secrets versions**, dùng chính manifest đó để deploy/rollback.

**Đừng lưu raw secrets trong manifest Git.** Ghi **secret name/version reference** và quản lý actual value qua secret manager; verify secret mount scope mà không dump giá trị.

## 12. Xác minh sau rollout: container có thực sự chạy image đã duyệt?

### 12.1. So image ID/container ID đúng tầng

```bash
# Thực hiện đọc-only sau rollout được phê duyệt.
docker compose -p PROJECT ps -a
CID="$(docker compose -p PROJECT ps -q SERVICE)"
docker inspect --format \
  'id={{.Id}} image_id={{.Image}} state={{.State.Status}}' \
  "$CID"

# Dùng image ref đã pin digest (hoặc tag local đúng release).
docker image inspect "$APP_IMAGE_REF" --format '{{.Id}}'
docker image inspect "$APP_IMAGE_REF" --format '{{json .RepoDigests}}'
```

So sánh `container .Image` với `docker image inspect .Id` **trên cùng daemon/platform** giúp khẳng định container được tạo từ image ID đã pull. Sau đó đối chiếu đường ánh xạ image ID ↔ manifest digest từ nguồn registry và evidence lúc pull. **Không so image ID trực tiếp với index digest như hai chuỗi phải bằng nhau.**

### 12.2. Kiểm tra những thứ image ID không phản ánh

- Runtime config: `docker inspect .Config.Env` có thể chứa secrets, nên chỉ truy vấn keys/values không nhạy cảm hoặc so dữ liệu đã redacted.
- Mounts và volumes: `docker inspect .Mounts`, volume labels/owner, file permissions; không đọc dữ liệu người dùng khi không cần.
- Network/port: service DNS, published host interface, firewall và TLS endpoint.
- Health/readiness: `docker compose ps`, health details, app-level readiness, dependency state.
- Resources: memory/CPU/pids limits của container và host capacity.
- Release marker: app version endpoint và release ID; giúp quan sát nhưng **không thay digest/attestation**.

### 12.3. Thành công theo kỹ thuật chưa đồng nghĩa thành công theo người dùng

`docker compose up --wait` trả 0 chỉ chứng minh điều kiện running/healthy được Compose kiểm tra. Một ứng dụng có thể trả HTTP 200 ở `/health` nhưng ghi sai DB, gây lỗi phân quyền hoặc tăng latency. Đặt **observability window** có ngưỡng lỗi, latency, throughput, queue backlog và các nghiệp vụ quan trọng; nếu vượt ngưỡng thì dừng rollout/rollback theo runbook.

## 13. Rollback: cần khôi phục cả artifact lẫn cấu hình

Rollback có hiệu quả phải trả về **một cặp đã biết hoạt động**:

```text
Before release:
  image_digest = sha256:<D_OLD>
  config_revision = C_OLD
  database_schema = S_OLD

After release:
  image_digest = sha256:<D_NEW>
  config_revision = C_NEW
  database_schema = S_NEW
```

Nếu S_NEW không tương thích ngược với code tại D_OLD, rollback Docker image sẽ **không khôi phục khả năng hoạt động**. Các migration cần chiến lược **expand/contract**, triển khai tương thích, backup và runbook restore được kiểm thử.

### 13.1. Quy trình rollback có kiểm soát

1. Xác định failure và impact; tạm ngưng các thay đổi phụ thuộc, giữ logs/evidence.
2. Kiểm tra `D_OLD` còn truy xuất được trong registry (pin digest, không giả định tag cũ chưa đổi).
3. Khôi phục **C_OLD** từ release manifest/commit đã duyệt, bao gồm mounts/ports/resources/secrets references phù hợp.
4. Đánh giá schema/data `S_NEW`: có được phép chạy D_OLD không? Có cần restore/sửa migration?
5. Thực hiện rollback theo cơ chế của Compose/Swarm sau approval.
6. Xác minh container image ID, app health, data integrity và error budget sau rollback.
7. Ghi audit/incident và chặn pipeline liên tục rollout lại phiên bản lỗi.

### 13.2. Compose rollback không có nút Undo cho mọi thay đổi

Với Compose, thường rollback bằng cách **tái áp dụng file/config release trước đã pin digest**, không phải bằng một lệnh `docker compose rollback` phổ quát. Docker image cũ có thể đã bị local prune nhưng còn trong registry; nếu registry không truy xuất được, rollback plan cần biết trước khả năng cache/pull và retention.

**Không dùng `docker compose down -v` để “rollback sạch”**: `-v` có thể xóa named/anonymous volumes được quản lý và làm mất dữ liệu. Không xóa network/volume để sửa lỗi image digest chưa khớp.

### 13.3. Với Docker Swarm

Swarm service có `UpdateConfig` và hỗ trợ `docker service rollback SERVICE`, cũng như `--update-failure-action rollback` cho một số tình huống task update fail. Nhưng rollback đó **quay về service specification**, không tự đảo ngược database schema hay khôi phục volume data. Kiểm tra `docker service inspect`, `docker service ps` và service health trước/sau.

```text
# Chỉ đọc.
docker service inspect --pretty SERVICE
docker service ps --no-trunc SERVICE

# ĐÂY LÀ THAO TÁC GHI, chỉ sau approval.
docker service rollback SERVICE
```

Swarm cũng có tính năng pin image digest khi resolving service image phù hợp quyền registry/manager; dù vậy vẫn phải **xác minh digest đích đã duyệt** và khả năng workers pull image trên đúng platform.

## 14. Bảng chẩn đoán trước khi tạo phiên bản mới

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng và hướng xử lý |
| --- | --- | --- |
| `config -q` PASS nhưng deployment chạy image lạ | Image reference được nội suy/override từ file khác | `docker compose config --images`, so approved digest |
| Cùng tag nhưng digest vừa thay đổi | Tag bị republish hoặc registry policy cho phép overwrite | `imagetools inspect`, release record, tag immutability; NO-GO nếu lệch |
| Local image ID khác hash trên registry | Đang so **config digest** với **manifest/index digest** | Kiểm tra image ID ↔ manifest/platform, không so trực tiếp hai hash khác loại |
| CI test amd64 PASS nhưng arm64 pull/start lỗi | Platform manifest thiếu hoặc binary không tương thích | Registry manifest list, target node arch, per-platform tests |
| `imagetools inspect` chạy được nhưng chữ ký verify fail | Registry có artifact nhưng identity/signature policy không đạt | Dừng release, điều tra provenance/signer; không bỏ qua gate |
| `RepoDigests` rỗng ở local image | Image chỉ build/tag local, chưa nhận RepoDigest từ pull/push | Kiểm tra đường đi build/export; không suy là bị tấn công |
| Compose image pin đúng, app dùng DB staging | Env interpolation hoặc override sai, fallback env không an toàn | Config đã resolve, allowlist endpoint, guard `:?` |
| Runtime lỗi dù YAML hợp lệ | Thiếu secrets, permissions, health/entrypoint hoặc mount path | Inspect service config, secret references, logs và permissions |
| Image mới chứa file đúng nhưng container thấy file cũ | Bind/named volume che filesystem image | Inspect mounts, owner/source/target; không xóa volume để thử |
| Port public bất ngờ sau thay đổi | `ports` không giới hạn bind interface, override khác | Resolved ports, listener/firewall/TLS review |
| Health PASS nhưng khách hàng vẫn lỗi | Healthcheck quá nông, lỗi DB/traffic/query | Smoke nghiệp vụ, error rate, latency, dashboards |
| Container đang chạy image ID cũ | Image/tag có thể mới nhưng container chưa recreate | Compare `docker inspect .Image` với image ID mong đợi |
| `docker compose up --wait` timeout | App startup/healthcheck/resources/network | Service logs, inspect health, config diff; không ép force-recreate liên tục |
| Rollback image cũ vẫn lỗi | Data migration không tương thích hoặc config cũ không được khôi phục | Schema plan, config revision, restore test |
| Registry trả digest nhưng không pull được trên node đích | Registry auth/TLS/network hoặc platform không phù hợp | Node/Engine network, credentials tối thiểu, manifest platform |
| `config --hash` giữ nguyên nhưng hành vi khác | Data/secret/external endpoint thay đổi ngoài Compose | Kiểm tra external dependencies/version/secret rotation |
| Mẫu `--lock-image-digests` sinh override khác mong đợi | Registry tag thay đổi hoặc resolve ở môi trường khác | So expected digest, review file override, không tự áp dụng |

### 14.1. Phân biệt ba tình huống cùng hiện tượng “không đúng phiên bản”

**Trường hợp A — tag sai:** CI phát hành `api:2.7` nhưng server resolve tag tới digest khác. Việc recreate container từ tag ấy chỉ làm deploy một artifact không được duyệt nhanh hơn. Giải pháp: so với trusted release digest, dừng và khôi phục ref chính xác.

**Trường hợp B — config sai:** Image đã đúng digest nhưng file `--env-file` khác khiến `DATABASE_URL` hoặc feature flag đổi. Build lại image hoặc prune cache không sửa được. Giải pháp: kiểm tra model đã merge/interpolate và đánh giá lại cấu hình.

**Trường hợp C — runtime chưa cập nhật:** Registry và config đã đúng, nhưng container đang chạy image ID từ release trước. Giải pháp: thực hiện rollout/reconcile đúng service sau phê duyệt, kiểm tra sự hội tụ và readiness. **Đừng gọi đây là “image cache hỏng” nếu chưa có bằng chứng.**

## 15. Tình huống mô phỏng: release mới đổi image và đổi cấu hình DB

Giả sử một hệ thống thanh toán đang dùng:

| Thành phần | Release R1 (đã chạy) | Release R2 (đề xuất) |
| --- | --- | --- |
| Image | `payments-api@sha256:<D1>` | `payments-api@sha256:<D2>` |
| Source | Commit `A1` | Commit `B2` |
| Image platforms | `linux/amd64`, `linux/arm64` | CI chỉ test `linux/amd64` |
| Database URL | `db-primary.internal:5432` | `db-staging.internal:5432` |
| Named volume | `payments_attachments` | `payments_attachments-v2` |
| Host port | `127.0.0.1:18080` | `0.0.0.0:18080` |
| Memory limit | 1 GiB | 256 MiB |
| Migration | Schema version 5 | Thêm cột, xóa cột cũ |
| Rollback | D1/C1/S5 | D1 không còn đọc schema mới |

**Bài toán:** Docker Compose config của R2 hoàn toàn có thể hợp lệ về mặt cấu trúc, và D2 có thể tồn tại với SHA-256 đầy đủ. Nhưng đó **không phải một release được phép đi tiếp**.

### 15.1. Những điểm phải đánh dấu NO-GO

1. **Multi-platform test thiếu:** target arm64 chưa được kiểm chứng theo release policy.
2. **DB endpoint đổi ngoài ý định:** có khả năng gửi production traffic sang staging hoặc làm rò dữ liệu.
3. **Volume name đổi:** service có thể thấy dataset mới rỗng, hoặc ghi sai nơi cần lưu trữ.
4. **Port mở rộng:** đổi loopback thành mọi interface có thể làm tăng bề mặt truy cập.
5. **Giảm memory chưa có sizing test:** rủi ro OOM/crash loop.
6. **Migration phá rollback:** D1/C1 có thể không tương thích schema mới, không có đường hồi phục đã thử nghiệm.

**Kết luận mô phỏng:** Đặt trạng thái R2 là **NO-GO** cho tới khi có test arm64 hoặc chấp thuận giới hạn target nodes, sửa DB/port/volume diff, đo memory và lập migration/rollback tương thích. Việc `imagetools inspect D2` PASS không xóa được bất kỳ rủi ro cấu hình nào trong sáu điểm trên.

### 15.2. Những điều kiện có thể làm release chuyển thành GO

- D2 được xác minh nguồn gốc, chữ ký/attestations và test matrix phù hợp architecture đích.
- Diff chỉ còn các thay đổi trong change ticket được owner phê duyệt.
- DB URL đã được whitelist đúng environment; secrets được cấp đúng scope và version.
- Named volume cũ được giữ; nếu thực sự chuyển storage thì đã thử migration/copy/restore.
- Memory limit qua load/smoke tests và có giám sát OOM.
- Schema migration có chiến lược expand/contract; rollback image/config vẫn hoạt động hoặc restore plan đã thử.
- Image digest cũ D1 vẫn truy xuất được; release manifests và backup evidence sẵn có.

## 16. CI/CD gate: tự động hóa điều kiện có thể kiểm tra, không tự đoán nghiệp vụ

### 16.1. Chia thành nhiều bước rõ trách nhiệm

```mermaid
flowchart TD
    INPUT["Signed CI release metadata<br/>repo + approved digest + commit"] --> REGISTRY["Registry manifest / platform"]
    REGISTRY --> SIG["Signer/provenance/SBOM<br/>policy gate"]
    SIG --> COMPOSE["Render Compose with exact<br/>files, env sources and project"]
    COMPOSE --> POLICY["Validate image refs, ports,<br/>mounts, secrets, resources"]
    POLICY --> DATA["Migration, backup, restore<br/>manual owner approval if needed"]
    DATA --> GONOGO{"GO / NO-GO"}
    GONOGO -->|"NO-GO"| STOP["Do not push, recreate or deploy"]
    GONOGO -->|"GO"| RELEASE["Controlled rollout by digest"]
    RELEASE --> CHECK["Container ID, health,<br/>app smoke, SLO and data"]
    CHECK --> AUDIT["Record actual artifact + config"]
```

Mỗi gate phải **trả exit code khác 0 khi FAIL**. Một bước được ghi “kiểm tra digest” nhưng chỉ chạy `docker compose config -q` **không kiểm tra digest**; một bước “verify image signature” chỉ gọi `imagetools inspect` **không kiểm tra chữ ký**.

### 16.2. Checklist tối thiểu có thể tự động hóa

| Automated check | Kết quả PASS cần có |
| --- | --- |
| Required release vars | Approved digest, repo, source SHA, config revision không rỗng |
| Digest format | `sha256:` + 64 hex và repo thuộc allowlist |
| Registry access | Resolve được chính digest được duyệt |
| Target platforms | Có manifests cho các nền tảng triển khai |
| Artifact identity | Signature/provenance identity đúng policy và gắn digest |
| Release tests | Test report/binary identity gắn cùng digest/platform |
| Security scan | SBOM/scan findings đáp ứng policy đã công bố |
| Compose syntax | `config --quiet` PASS với đúng `-f`, `--env-file`, project |
| Compose images | Service images đều pin digest hoặc nằm trong ngoại lệ được phê duyệt |
| Sensitive configuration | Không `privileged`, không host socket/binds nhạy cảm ngoài allowlist |
| Ports & mounts | Không đổi ngoài approved diff và không đụng production data |
| Health/resources | Có readiness/health, limits phù hợp contract |
| Data compatibility | Migration/backup/restore approval nếu schema thay đổi |
| Rollback | Previous digest + config + storage plan có thể phục hồi |

### 16.3. Pseudocode cho release pipeline

```text
release = load_trusted_release_record()
assert release.digest_is_approved
assert release.source_revision_is_approved

manifest = registry.fetch_by_digest(release.repo, release.digest)
assert manifest.digest == release.digest
assert all_target_platforms_are_available(manifest, release.nodes)

assert verify_signature_and_builder_identity(release.digest, trusted_policy)
assert verify_tests_scan_provenance_for_same_digest(release)

model = compose.render_with_exact_inputs(release.compose_files,
                                         release.env_sources,
                                         release.project)
assert model.is_valid
assert model.images_match_approved_digests
assert policy.check_ports_mounts_secrets_resources(model)
assert approved_diff_matches_expected_changes(model)
assert data_compatibility_and_restore_plan_is_approved

if not all_gates_pass:
    stop_without_creating_new_containers()
else:
    request_approval_and_execute_controlled_rollout()
    verify_actual_images_configuration_and_application_health()
    record_audit_or_trigger_approved_rollback()
```

Đây là **pseudocode mô tả thiết kế**, không phải một script executable; các hàm `registry.fetch_by_digest` và `verify_signature_and_builder_identity` cần được triển khai bằng những công cụ thực tế của tổ chức. Tuyệt đối không giả vờ các hàm kiểm tra signature/scan đã chạy nếu chỉ có Docker Compose CLI.

### 16.4. Khi nào cần người phê duyệt?

Một policy engine có thể tự phát hiện image digest không thuộc allowlist hoặc port mở `0.0.0.0`, nhưng thường **không thể tự xác minh** việc xóa một cột database có an toàn về nghiệp vụ hay không. Thay đổi dữ liệu/secret/network public exposure cần owner rõ ràng. Khi có ngoại lệ, lưu ai phê duyệt, thời hạn và điều kiện giám sát/rollback.

## 17. Bảo mật trong preflight và ranh giới quyền hạn

### 17.1. Những đầu vào không đáng tin

- Tag image hoặc `.env` do một job/PR chưa tin cậy tạo ra.
- Dockerfile build scripts có thể dùng credential trong `RUN` để gửi ra ngoài.
- Registry cache từ CI branch chưa được duyệt.
- Compose config cho phép mount `/var/run/docker.sock`, host root, `--privileged` hoặc host namespaces.
- Attestation do một identity khác policy ký.
- File override cũ được tái sử dụng cho environment khác.

Không để **cùng một job** vừa kiểm tra một release PR không tin cậy vừa có quyền registry push, production deploy hoặc đọc production secrets. Tách **test/build**, **verify/approve**, **deploy** thành các trust boundaries.

### 17.2. Kiểm tra digest không thay thế kiểm tra quyền thực thi

Một image được ký bởi team hợp lệ vẫn có thể yêu cầu quyền quá rộng, chứa vulnerability hoặc gửi dữ liệu đi sai endpoint nếu config được cấp nhầm. Vì thế security review phải bao trùm cả image artifact và deployment model:

| Lớp | Kiểm soát |
| --- | --- |
| Artifact | Digest, signatures, source provenance, SBOM/scan |
| Docker runtime | Non-root, `cap_drop`, `read_only`, seccomp/LSM, không privileged |
| Secrets | Secret manager/Compose secrets, scope theo service, rotate, không ghi log |
| Network | Minimize published ports, TLS, service network isolation |
| Storage | Named volume/bind owner, backup, encryption, permissions |
| Supply chain | Trusted CI, pinned dependencies, no untrusted cache writers |
| Rollout | Approval, rate limiting/canary, monitoring và rollback evidence |

### 17.3. Tránh rò dữ liệu ngay trong bước kiểm tra

`docker compose config` hoặc `docker inspect` có thể hiển thị env vars, internal hostnames, credential-bearing URLs hoặc secrets được đặt sai trong env. Không đẩy full config/inspect lên logs công khai. **So sánh giá trị nhạy cảm thông qua secret names/versions và kết quả policy**, không hiển thị plaintext.

Với script Bash, tránh `set -x` khi đang xử lý credentials, không nhúng token vào URL command line, không in `docker login` credentials. Cần phân quyền audit artifacts và có retention chính thức.

## 18. Checklist GO/NO-GO trước khi tạo container/release mới

| Mục kiểm tra | PASS khi nào? |
| --- | --- |
| Docker context/daemon | Đúng target đã được owner phê duyệt |
| Project/service | Đúng Compose project/profile và services sẽ đổi |
| Source revision | Full commit SHA trùng release record |
| Digest từ CI | Repository và `sha256` đúng được phê duyệt |
| Registry/manifest | Digest tồn tại, không thay bằng tag mới nhất |
| Platform | Image tương thích fleet và có test tương ứng |
| Chữ ký/provenance | Đúng trusted signer/builder/source và policy |
| Security/SBOM | Scan gate đạt ngưỡng đã định; exception được duyệt |
| Compose config | `config -q` PASS với đúng `-f/--env-file` |
| Image references | `config --images` cho thấy digest đúng, không có tag ngoài policy |
| Expected diff | Không có thay đổi port/volumes/env/resources ngoài ticket |
| Runtime privileges | Không có privileged/host socket/extra caps không được duyệt |
| Network & TLS | Ingress/firewall/DNS đã sẵn sàng và đúng môi trường |
| Secrets | Có đúng secret references và quyền tối thiểu, không lộ plaintext |
| Volumes | Owner/source/driver/backups/restore plan rõ ràng |
| Health/readiness | Healthcheck, smoke test và monitoring thresholds được xác định |
| Capacity | Host/cluster đủ memory/CPU/disk và ports, registry pull khả dụng |
| Database migration | Đã rehearsal và có backward-compatibility/restore plan |
| Rollback artifact | Previous image digest còn truy xuất được |
| Rollback config | Previous config revision và secrets references còn phù hợp |
| Change approval | GO/NO-GO có người chịu trách nhiệm, maintenance window |
| Post-rollout verify | Kế hoạch kiểm tra container image ID, health, SLO, dữ liệu |
| Audit | Ghi release ID, digest, config revision, người phê duyệt và kết quả |

**Khi một check bắt buộc không có evidence, ghi FAIL/UNKNOWN và dừng.** Không nâng UNKNOWN thành PASS bằng cách đoán hoặc “đã deploy lần trước nên chắc ổn”.

## 19. Bài tập thực hành và câu hỏi tự đánh giá

### 19.1. Bài thực hành

1. **Chỉ đọc:** chạy `docker context show` và xác định daemon đích; giải thích vì sao laptop context khác CI release context có thể dẫn tới kết luận sai.
2. So sánh `repo/app:2.7.0`, `repo/app@sha256:<INDEX>`, `repo/app@sha256:<PLATFORM_MANIFEST>` và local `sha256:<IMAGE_CONFIG>`; nêu đối tượng mà từng chuỗi băm nhận diện.
3. Dùng `docker buildx imagetools inspect` với **một image được phép đọc trên registry** và ghi nhận các platforms; chỉ dùng digest thật do registry trả, không phát minh hash.
4. Trên giấy, xây rule CI bắt buộc digest `sha256:` 64 hex cùng repository allowlist và so với trusted release record.
5. Phân tích vì sao digest đúng không tự chứng minh artifact do CI hợp lệ xây; bổ sung signature/provenance identity policy.
6. Tạo Dockerfile, `app.py`, `compose.yaml` và `lab.env` ở mục 8 trong thư mục lab riêng.
7. Chạy `docker compose --env-file lab.env -p release-preflight-lab config -q`, `--images`, `--hash`. Nêu điều mà từng tùy chọn **không kiểm tra**.
8. Build image `release-preflight-lab:local`; dùng `docker image inspect` để lấy image ID, OS/arch và non-root user.
9. Chỉ trên VM lab, chạy `docker compose up -d --no-build --pull never --wait`, gọi `/health` và `/version`; đối chiếu container .Image với image ID local.
10. Đổi `APP_VERSION` từ `lab-v1` sang `lab-v2`, so `config --hash` trước/sau và giải thích vì sao container mới có thể dùng **cùng image ID**.
11. Phân tích hai file Compose có `image` khác nhau do override `-f`; tìm cách xác minh image cuối bằng `config --images`.
12. Đọc một cấu hình `ports: ["8080:8080"]` và đề xuất giới hạn loopback khi chỉ dùng reverse proxy/local testing.
13. Với một named volume `db-data` sắp được thay tên, mô tả cách phát hiện rủi ro dữ liệu bị che/không tìm thấy trước khi recreate.
14. Đặt release R2 trong bảng mục 15 vào trạng thái GO hoặc NO-GO và viết biên bản lý do theo từng check.
15. Thiết kế migration có **expand/contract** để D_OLD có thể tiếp tục chạy trong lúc đổi schema; nêu khi nào không thể rollback.
16. Viết sơ đồ pipeline: build/test → push digest → signature/provenance/scan → Compose model validation → approval → deploy → runtime verification.
17. Phân biệt `docker service rollback` trong Swarm với việc áp dụng lại cấu hình Compose cũ đã pin digest; giải thích giới hạn đối với database data.
18. Viết mẫu release record gồm digest mới/cũ, config revision mới/cũ, platforms, CI test report và restore plan **không lưu secrets**.

### 19.2. Câu hỏi suy luận

1. Vì sao tag `latest` hoặc `2.7.0` không phải định danh bất biến?
2. Registry manifest digest, index digest và image ID khác nhau ở đâu?
3. Khi pin index digest, tại sao two nodes amd64/arm64 có thể có image IDs khác nhau?
4. Vì sao chỉ so `docker image inspect .Id` với một registry digest có thể báo “khác” dù image đúng?
5. Digest có thể chứng minh publisher identity hoặc không có CVE không?
6. `docker buildx imagetools inspect` và `docker compose config -q` kiểm tra hai tầng nào khác nhau?
7. Tại sao `--resolve-image-digests` không tự thay thế release approval?
8. `--lock-image-digests` được dùng vào việc gì và vì sao phải review file override?
9. Tại sao hai môi trường cùng `compose.yaml` nhưng dùng `--env-file` khác nhau lại có runtime config khác?
10. `services.api.env_file` và top-level CLI `--env-file` có vai trò giống nhau không?
11. Điều gì có thể xuất hiện trong output `docker compose config` khiến không được log toàn bộ công khai?
12. Tại sao `config --hash` không phải chữ ký bảo mật và không cho biết DB state?
13. Vì sao `docker compose up --wait` PASS vẫn cần smoke tests?
14. Mount volume lên path có dữ liệu sẵn trong image gây hậu quả gì?
15. Khi nào đổi port `127.0.0.1:18080` thành `18080` là thay đổi bảo mật?
16. Vì sao một release chỉ đổi env version vẫn có thể làm Compose recreate container mà image ID không đổi?
17. Cách xác minh container đang chạy đúng image artifact đã duyệt là gì?
18. Một bản release có image đúng digest nhưng DB endpoint sai có nên GO không?
19. Vì sao image rollback không tự hoàn tác migration dữ liệu?
20. Sự khác biệt giữa Compose single-host và Swarm về cơ chế rollback/cập nhật là gì?
21. Vì sao cần giữ previous digest, previous config và backup plan trong cùng release record?
22. Khi dry-run cho thấy không có lỗi, có thể bỏ bước approval và post-deploy monitoring không?

## 20. Tổng kết và tài liệu tham khảo

### 20.1. Mẫu tư duy trước mỗi phiên bản mới

```text
EXPECTED = trusted release record:
  repo + digest + platform + source + signature + tests
  config revision + env source + secrets references
  data migration plan + rollback/backup

OBSERVED = registry manifest + resolved Compose model
  + Docker Engine/cluster target + currently running state

CHECK:
  EXPECTED artifact == OBSERVED artifact (đúng loại digest/platform)
  EXPECTED config changes == APPROVED config diff
  security/test/data/rollback gates == PASS

ONLY THEN:
  controlled rollout
  verify actual container image ID + health + app SLO
  record or roll back under approved procedure
```

**Kết luận:** Muốn tạo phiên bản Docker mới một cách kiểm soát, hãy **pin đúng image theo digest, xác minh nguồn gốc và nền tảng, render đúng cấu hình sẽ áp dụng, đánh giá diff dữ liệu/quyền/network, chuẩn bị rollback rồi mới cho phép recreate**. Digest làm artifact bất biến; cấu hình quyết định artifact đó sẽ chạy **ở đâu, với quyền nào và sử dụng dữ liệu nào**. Chỉ khi cả hai được kiểm chứng mới có cơ sở tin cậy cho release mới.

### 20.2. Tài liệu Docker chính thức

- [Docker Docs — Docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): tag, pulling by digest và pin immutable references.
- [Docker CLI — docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): image manifest/index digest, platforms, `--raw` và attestations.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): image ID, configuration, OS/architecture và RepoDigests.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): container image ID, ports, mounts và runtime state.
- [Docker CLI — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): canonical model, `--quiet`, `--images`, `--hash`, `--resolve-image-digests` và `--lock-image-digests`.
- [Docker Docs — Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): cách merge và nội suy variables từ shell/`.env`/`--env-file`.
- [Docker Docs — Compose environment precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): precedence của runtime env vars.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): runtime/build secrets và quản lý thông tin nhạy cảm.
- [Docker Docs — Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` và healthcheck semantics.
- [Docker CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): `--no-build`, `--pull`, `--wait`, `--wait-timeout` và recreate.
- [Docker CLI — docker compose dry-run](https://docs.docker.com/reference/cli/docker/compose/dry-run/): mô phỏng thao tác để rà soát kế hoạch.
- [Docker CLI — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): phạm vi container/network/volume khi dỡ một project.
- [Docker Docs — Provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): nguồn build, source, builder và metadata của image.
- [Docker Docs — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): phần mềm/thành phần trong image và cách tạo SBOM.
- [Docker Docs — Image digests and multi-platform](https://docs.docker.com/build/building/multi-platform/): khác biệt giữa manifest index và platform-specific images.
- [Docker Docs — Storage volumes](https://docs.docker.com/engine/storage/volumes/): volume persistence và che dữ liệu image khi mount.
- [Docker Docs — Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): Swarm service spec, rolling update và rollback.
- [Docker CLI — docker service update](https://docs.docker.com/reference/cli/docker/service/update/): `--image`, update/failure/rollback policies.
- [Docker Docs — Content trust and signatures](https://docs.docker.com/engine/security/trust/): lịch sử Docker content trust và các khái niệm xác thực publisher; chọn cơ chế ký hiện hành theo policy tổ chức.

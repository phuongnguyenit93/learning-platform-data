# Ứng phó khi image hoặc container đã chứa bí mật bị lộ

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Quản lý bí mật  
> **Phạm vi:** Xử lý sự cố lộ mật khẩu, token, khóa riêng hoặc vật liệu mật mã trong chuỗi build image, registry, CI/CD và container/Kubernetes đang chạy.

## 1. Mục tiêu và tình huống mở đầu

Một nhóm DevSecOps phát hiện image `registry.example.internal/payment-api:1.7` đã từng chứa file cấu hình với mật khẩu cơ sở dữ liệu production. Dockerfile cũ thực hiện:

```dockerfile
FROM alpine:3.24
COPY db-credentials.txt /opt/app/db-credentials.txt
RUN rm /opt/app/db-credentials.txt
```

Nhóm cho rằng image đã an toàn vì file không còn xuất hiện khi chạy container. Tuy nhiên, **lệnh `COPY` tạo ra lớp (layer) chứa file, còn `RUN rm` tạo lớp tiếp theo ghi nhận việc xóa**. Dữ liệu có thể vẫn tồn tại trong lớp cũ và được trích xuất từ image. Hơn nữa, image đã được đẩy lên registry, có thể đã được tải về máy phát triển, node Kubernetes, cache builder hoặc mirror.

Sự cố này không được xử lý chỉ bằng cách sửa Dockerfile hoặc xóa một tag. Tổ chức cần **vô hiệu hóa bí mật đã lộ, xác định các bản sao và quyền có thể bị lợi dụng, xây dựng lại image sạch, thay workload và theo dõi hành vi bất thường**.

Sau bài học, người học có thể:

1. Phân biệt **bí mật nằm trong image** với **bí mật được cấp ở runtime nhưng lộ qua container**.
2. Xác định phạm vi ảnh hưởng theo credential, image digest, registry, các môi trường triển khai và khoảng thời gian có khả năng lộ.
3. Áp dụng quy trình ứng phó từ phát hiện, cô lập, thu hồi, thay thế, phục hồi đến hậu kiểm.
4. Kiểm chứng bằng lab rằng “xóa file ở lớp sau” không loại bỏ secret khỏi lớp image trước đó.
5. Thiết kế kiểm soát phòng ngừa, checklist vận hành và bằng chứng đóng sự cố.

**Lưu ý thực hành:** Mọi credential trong bài là **giả lập**. Không sao chép mật khẩu, token, private key thật vào terminal chia sẻ, log, issue, báo cáo, công cụ quét không được cho phép hoặc môi trường lab.

## 2. Mô hình đe dọa: secret có thể nằm ở đâu?

### 2.1. Image là hiện vật có thể được sao chép

Image OCI/Docker gồm manifest, cấu hình và tập các lớp filesystem. Tùy quy trình build, dữ liệu nhạy cảm có thể xuất hiện ở:

| Vị trí | Ví dụ gây lộ | Tại sao đáng lo |
|---|---|---|
| **Image layer** | `COPY .env /app/.env`; một bước sau thực hiện `rm .env` | Layer cũ vẫn có thể chứa bytes của file |
| **Image config/environment** | `ENV DATABASE_PASSWORD=...` | Giá trị có thể đi theo image và hiển thị qua công cụ inspect |
| **Build history / metadata** | Lệnh `RUN` hoặc `ARG` chứa token, thông tin build | Câu lệnh, tham số hoặc metadata có thể bị ghi lại tùy builder/chế độ |
| **Build cache và remote cache** | Cache lớp build dùng secret, cache export | Image mới “sạch” không tự xóa cache cũ |
| **Build context** | Gửi cả thư mục có `id_rsa`, `.npmrc`, `.env` | Builder hoặc các bước build có thể tiếp cận dữ liệu ngoài nhu cầu |
| **Artifact khác** | Archive image `.tar`, SBOM chứa metadata nhạy cảm, log CI | Xóa image registry không xóa các bản sao ngoài registry |
| **Registry, mirror, CDN** | Tag/digest đã được pull hoặc replicate | Bản sao và layer có thể tồn tại trên hệ thống khác |

Không phải mọi cơ chế ghi secret đều tồn tại như nhau trên mọi builder. Khi điều tra phải dựa trên **cách build thực tế, image digest và bằng chứng**. Không kết luận an toàn chỉ từ việc `docker run` không còn thấy file.

### 2.2. Runtime có ranh giới lộ lọt khác

Image có thể hoàn toàn không chứa secret ở thời điểm build, nhưng container đang chạy lại nhận:

- Biến môi trường `DB_PASSWORD` hoặc `API_TOKEN` từ orchestrator.
- Kubernetes Secret được mount thành file; token ServiceAccount projected vào Pod.
- File TLS private key, SSH key hoặc chứng thư truy cập dịch vụ được cấp qua volume.
- Credential ngắn hạn từ IAM/OIDC/Vault hoặc cloud workload identity.
- Secret xuất hiện trong log, crash dump, process memory, thư mục tạm hoặc công cụ debug.

Nếu kẻ tấn công chiếm được container, khả năng đọc secret phụ thuộc quyền tiến trình, đường mount, namespace, cấu hình kernel và kiểm soát runtime. **Xây dựng image mới không tự vô hiệu hóa credential đã bị đọc từ container cũ.**

### 2.3. Phân biệt ba kiểu sự cố

| Kiểu sự cố | Dấu hiệu | Trọng tâm xử lý |
|---|---|---|
| **A. Secret bị nhúng trong image** | Scanner phát hiện chuỗi trong layer, env hoặc history | Thu hồi secret, truy vết digest và mọi bản sao image, rebuild sạch |
| **B. Secret runtime bị lộ từ container** | Container bị xâm nhập, lộ env/volume/service token, truy xuất Vault bất thường | Cô lập workload, thu hồi phiên/token, điều tra kẻ tấn công và nguồn rò |
| **C. Secret lộ ở CI/registry quanh quá trình build** | Token trong job log, cache, artifact, Docker config của runner | Thu hồi quyền CI/registry, giới hạn artifact, kiểm tra image/tag có bị thay thế |

Một sự cố thực tế có thể gồm cả A, B và C. Ví dụ job CI có quyền push registry bị đánh cắp token, kẻ tấn công sửa tag, rồi workload kéo image độc hại đọc secret runtime.

## 3. Các nguyên tắc quyết định trước khi thao tác

1. **Giả định credential còn hiệu lực đã lộ là không còn đáng tin.** Không chờ bằng chứng có người sử dụng trái phép mới lên kế hoạch revoke/rotate.
2. **Thu hồi quyền có giá trị hơn che giấu dấu vết.** Xóa tag hoặc commit không làm token mất quyền và không thu hồi những bản sao đã tải.
3. **Giữ bằng chứng ở nơi kiểm soát truy cập.** Log, digest, thời gian, manifest và metadata cần cho điều tra; tránh nhân bản secret thật sang kênh không an toàn.
4. **Khôi phục từ đầu vào đáng tin.** Cần thay cả credential, pipeline gây rò và image/workload bị ảnh hưởng; tránh sử dụng lại cache nghi nhiễm.
5. **Xác nhận bằng trạng thái thực tế.** Một deployment thành công không đủ: phải kiểm tra digest workload đang chạy, quyền của credential cũ, log truy cập và artifact tại registry.
6. **Quy trình khẩn cấp phải tính đến tính sẵn sàng.** Với dịch vụ trọng yếu, phối hợp cấp credential mới, chuyển ứng dụng sang credential mới, sau đó vô hiệu hóa credential cũ nhanh nhất theo mức rủi ro; trường hợp đang bị khai thác có thể cần khóa quyền ngay.

### 3.1. Sơ đồ phản ứng tổng quát

```mermaid
flowchart TD
    A["Phát hiện secret trong image / container"] --> B["Mở incident, ghi thời gian và bằng chứng tối thiểu"]
    B --> C{"Credential còn hiệu lực và có quyền?"}
    C -- "Có / chưa rõ" --> D["Cô lập đường truy cập, thu hồi / rotate credential"]
    C -- "Không" --> E["Xác minh hết hiệu lực, đánh giá ảnh hưởng lịch sử"]
    D --> F["Lập bản đồ digest, registry, CI, workload, bản sao"]
    E --> F
    F --> G["Sửa nguyên nhân, build lại từ đầu vào tin cậy"]
    G --> H["Đẩy image digest mới, xác minh / ký / kiểm thử"]
    H --> I["Thay workload, chặn digest cũ"]
    I --> J["Xử lý bản sao và cache theo chính sách, điều tra truy cập"]
    J --> K{"Bằng chứng khôi phục đạt?"}
    K -- "Chưa" --> F
    K -- "Đạt" --> L["Đóng incident, hậu kiểm, diễn tập phòng ngừa"]
```

## 4. Phát hiện và phân loại mức độ nghiêm trọng

### 4.1. Nguồn tín hiệu

- Công cụ dò secret trong repository, image, layer, build artifact hoặc registry báo phát hiện nội dung giống token/khóa.
- Review Dockerfile thấy `COPY .env`, `ARG API_KEY`, `ENV REGISTRY_TOKEN` hoặc `RUN echo token`.
- Registry audit ghi nhận pull bất thường, tag bị đẩy lại hoặc account CI truy cập không đúng giờ.
- CI log, cache, SBOM/provenance có metadata chứa dữ liệu nhạy cảm.
- Container runtime phát sinh kết nối ra ngoài bất thường, shell/exec lạ, đọc file secret trái với hành vi ứng dụng, truy cập API tăng đột biến.
- Nhà cung cấp credential gửi cảnh báo sử dụng token từ vị trí/địa chỉ bất thường.

**Không phải mọi cảnh báo chuỗi là secret thật.** Phân loại xem đó là credential có khả năng sử dụng, dummy, giá trị đã hết hạn, public certificate hay private key. Nếu chưa xác minh, giữ mức nghi ngờ đủ cao để bảo vệ tài nguyên liên quan.

### 4.2. Đánh giá rủi ro theo tác động thực

| Tiêu chí | Câu hỏi phải trả lời |
|---|---|
| **Bản chất** | Mật khẩu DB, access token, refresh token, registry push token, TLS key, signing key, cloud key hay dữ liệu mẫu? |
| **Hiệu lực** | Credential còn dùng được không? Có thể xin token khác từ nó không? |
| **Đặc quyền** | Read-only, push, sửa tag, quản trị cluster, truy vấn dữ liệu production, ký artifact? |
| **Đối tượng có thể tiếp cận** | Image công khai, registry private nhiều người, runner nhiều tenant, node runtime? |
| **Thời gian** | Commit/build/push đầu tiên lúc nào, được tải bao lâu, revoke lúc nào? |
| **Bán kính ảnh hưởng** | Một Pod, một namespace, một repository, toàn registry, tài khoản cloud hay CA nội bộ? |
| **Dấu hiệu lạm dụng** | Có pull bất thường, đăng nhập lạ, sửa image hoặc truy vấn API nghi vấn? |
| **Khả năng thu hồi** | Token revoke được ngay hay khóa dùng để giải mã dữ liệu lịch sử? |

Ví dụ phân mức **minh họa**, cần chỉnh theo chính sách tổ chức: token registry có quyền push production còn hiệu lực → **nghiêm trọng**; CA private key hoặc signing key phát hành bị lộ → **rất nghiêm trọng**; marker giả không có quyền truy cập → **không phải lộ credential thật**, nhưng vẫn là cơ hội kiểm tra pipeline.

## 5. Runbook từ phát hiện đến khôi phục

### 5.1. Pha 0 — Phân vai và lập hồ sơ sự cố

Chỉ định người điều phối, người quản lý credential, người phụ trách registry/CI, người phụ trách workload và người quản lý bằng chứng. Bản ghi ban đầu nên có:

```text
Incident ID: IR-CONTAINER-2026-EXAMPLE
Phat hien luc: [timestamp va timezone]
Nguon phat hien: [scanner / audit / runtime / con nguoi]
Credential type: [password/token/private key/...]
Issuer va principal: [he thong phat hanh va danh tinh]
Quyen duoc cap: [read/push/admin/sign/decrypt...]
Trang thai: [con hieu luc / het han / chua ro]
Image: [registry/repository:tag]
Digest: [sha256:<digest da xac minh>]
CI run / commit / build: [reference]
Namespace / workload: [neu da trien khai]
Nguoi phu trach: [owner]
Bieu hien truy cap bat thuong: [chua ket luan / co bang chung]
Trang thai revoke va thoi diem: [planned/completed]
```

**Không điền giá trị secret thật** vào hồ sơ. Có thể lưu ID, fingerprint không nhạy cảm, tham chiếu Vault và nguồn chứng cứ. Nhật ký điều tra nên được quản lý quyền đọc, TTL và tính toàn vẹn; tránh paste log thô lên kênh công cộng.

### 5.2. Pha 1 — Khoanh vùng đường phát tán

Lập danh sách artifact theo **digest**, không chỉ theo tag. Tag có thể thay đổi trỏ sang digest mới; digest xác định nội dung image. Cần xem:

- Registry gốc, registry mirror, repository/tag liên quan, manifest list với nhiều architecture.
- Các job/commit đã tạo hoặc sử dụng layer nghi vấn, local/remote build cache.
- CI artifact, log, release bundle, image tar và hệ thống sao lưu.
- Cluster/namespace/workload đang dùng tag/digest nào; node nào đã pull.
- Máy phát triển, môi trường staging, vendor hoặc khách hàng đã nhận image.
- Các nơi credential được dùng ngoài image: DB, cloud IAM, registry, API, certificate authority.

**Lệnh hỗ trợ điều tra (read-only)** với điều kiện đã được cấp quyền và đang dùng đúng cluster:

```bash
# Liệt kê image tham chiếu bởi container đang chạy / đã được định nghĩa.
kubectl get pods -A \
  -o custom-columns='NS:.metadata.namespace,POD:.metadata.name,IMAGES:.spec.containers[*].image'

# Với một namespace đã chọn, lấy imageID thực tế (có thể chứa digest).
namespace="sample-app"
kubectl -n "$namespace" get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"  "}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Hai lệnh trên không đọc trực tiếp giá trị Kubernetes Secret, nhưng danh sách tên và image vẫn có thể là thông tin nội bộ. Kiểm tra quyền và nơi lưu đầu ra. ImageID có thể có định dạng khác nhau tùy container runtime; đối chiếu registry và manifest khi xác định digest chính xác.

Một lệnh điều tra image khác là `docker image history --no-trunc IMAGE` hoặc `docker image inspect IMAGE`. **Đầu ra có thể chứa secret thật** nếu image đã lộ. Chỉ thực hiện trong môi trường điều tra có quyền hẹp, có redaction và chính sách lưu giữ; không dán nguyên đầu ra vào CI log hoặc ticket.

### 5.3. Pha 2 — Cô lập và ngăn tiếp tục phát tán

Tùy ảnh hưởng và khả năng duy trì dịch vụ:

1. Dừng pipeline có khả năng tiếp tục build/publish image lỗi hoặc sử dụng credential đã lộ.
2. Chặn deploy/pull image theo **digest bị ảnh hưởng** bằng admission policy, quy định deploy hoặc kiểm soát registry nếu hạ tầng hỗ trợ.
3. Hạn chế quyền registry, danh tính CI và endpoint được credential cho phép truy cập; thu hồi session phát hành khi cần.
4. Với container đang bị xâm nhập, cô lập mạng/danh tính, hạn chế egress và chặn sử dụng secret; phối hợp bảo tồn bằng chứng trước khi xóa Pod nếu cần điều tra.
5. Ghi rõ ngoại lệ khẩn cấp nếu việc khóa quyền làm dừng dịch vụ quan trọng; xác định chủ thể chấp thuận và kế hoạch chuyển đổi credential.

Không coi “xóa tag” là cô lập hoàn chỉnh. Digest cũ có thể còn ở mirror, cache hoặc bên đã pull; token trong image có thể vẫn được sử dụng dù registry không còn chứa image.

### 5.4. Pha 3 — Thu hồi hoặc thay credential ngay tại nơi cấp quyền

**Mục tiêu tối quan trọng:** credential lộ không còn khả năng xác thực/ký/giải mã ngoài phạm vi đã chấp nhận.

| Loại bị lộ | Hành động phản ứng | Xác nhận |
|---|---|---|
| **Mật khẩu DB / dịch vụ** | Đổi mật khẩu hoặc vô hiệu hóa account; cập nhật application secret; xem xét phiên/kết nối cũ | Credential cũ không đăng nhập mới; app kết nối được bằng credential mới; rà audit DB |
| **API token / PAT / registry token** | Revoke, giảm scope hoặc vô hiệu hóa principal; cấp token mới đúng quyền | Token cũ bị từ chối; các tác vụ có quyền cao được kiểm tra |
| **Refresh token / cloud access key** | Thu hồi token/khóa, revoke session hoặc trust policy, rà token con đã phát | Không còn đường tạo phiên hợp lệ; rà sự kiện truy cập |
| **TLS private key** | Tạo keypair mới, xin certificate mới, thay trên endpoint; xử lý revocation phù hợp PKI | Endpoint phục vụ key/cert mới, chain/SAN đúng; key cũ không còn dùng |
| **Khóa mã hóa dữ liệu** | Rotate khóa, đánh giá re-encryption dữ liệu cũ, thu hẹp quyền KMS | Dữ liệu cần bảo vệ không còn phụ thuộc khóa đã lộ khi chưa chấp nhận rủi ro |
| **Khóa ký image / CA private key** | Ngừng tin khóa bị lộ, phát hành khóa/trust mới, rà và tái ký/tái cấp theo chính sách | Verifier từ chối chữ ký đáng ngờ, artifact tin cậy có provenance mới |
| **ServiceAccount token K8s** | Cô lập Pod, revoke khả năng dùng token theo cơ chế hỗ trợ; thay danh tính/quyền và tạo Pod mới | Token cũ không còn được chấp nhận hoặc hết hạn; RBAC đã thu hẹp |

Nếu credential nằm trong container nhưng đã bị sao chép ra ngoài, xóa container **không thu hồi** credential. Nếu khóa mã hóa dữ liệu bị lộ, chỉ “tạo khóa mới” cũng **không làm dữ liệu cũ đã mã hóa dưới khóa đó tự an toàn trở lại**. Quy trình phải tùy theo tác dụng vật liệu bị lộ.

**Về thứ tự:** thường cần tạo credential thay thế, đưa workload sử dụng giá trị mới rồi vô hiệu hóa giá trị cũ để giảm gián đoạn. Khi có dấu hiệu đang bị khai thác hoặc secret cho quyền lớn, ưu tiên cắt quyền ngay và chấp nhận chuyển hướng dịch vụ khẩn cấp theo quy trình incident.

### 5.5. Pha 4 — Loại bỏ nguyên nhân khỏi đường build và cấu hình

Tìm và sửa nguồn đưa credential vào image:

```dockerfile
# KHÔNG AN TOÀN: secret có thể nằm trong layer/config/history.
FROM alpine:3.24
COPY .env /app/.env
RUN rm /app/.env
ENV DEPLOYMENT_TOKEN=dummy-example-value
```

Biện pháp sửa:

- Xóa mọi `COPY`/`ADD` secret và cấu hình `ENV`/`ARG` nhúng credential khỏi Dockerfile.
- Giới hạn build context; dùng `.dockerignore` để chặn `.env`, `*.key`, token file, backup không cần thiết. Kiểm tra ngoại lệ và file có tên khác.
- Với secret **bắt buộc** cho thao tác build đáng tin cậy, dùng BuildKit `RUN --mount=type=secret` hoặc cơ chế tương đương và chỉ cấp cho đúng bước.
- Với secret ứng dụng dùng khi chạy, nhận qua Kubernetes Secret/CSI/Vault/workload identity **tại runtime**, không đưa vào image.
- Rà CI logs, Docker login config, history, artifact, remote cache và quyền truy cập của builder. Một file đã xóa khỏi repo hiện tại vẫn có thể tồn tại trong lịch sử Git hoặc build trước.
- Không lấy “scan đã qua” làm bằng chứng duy nhất; secret scanner có false negative và không đảm bảo đã quan sát mọi tầng lưu trữ.

### 5.6. Pha 5 — Build lại, phát hành và thay workload

Một quy trình an toàn bao gồm:

1. Chọn commit và dependency đã được review, khóa phiên bản phù hợp; build trong môi trường đáng tin cậy với quyền tối thiểu.
2. **Không dựa vào cache có thể chứa secret** nếu chưa được xác minh; sử dụng cache mới/tách miền tin cậy hoặc build không cache khi cần.
3. Quét image mới, kiểm tra config/history/layer bằng công cụ trong môi trường kiểm soát, rà SBOM và provenance.
4. Tạo image digest mới, ký và phát hành chứng cứ theo chính sách chuỗi cung ứng; không chỉ gắn tag mới vào digest cũ.
5. Cập nhật deployment, job, Helm chart/GitOps reference để workload chạy bằng digest mới; áp dụng rollout/canary nếu phù hợp.
6. Xác minh runtime nhận secret **mới**, khả năng kết nối, readiness, log an toàn và không còn container tham chiếu digest bị ảnh hưởng.

Ví dụ kiểm chứng rollout sau khi đội vận hành **đã triển khai** image mới:

```bash
namespace="sample-app"
deployment="payment-api"

kubectl -n "$namespace" rollout status "deployment/$deployment"

# Kiểm tra tham chiếu image được cấu hình.
kubectl -n "$namespace" get deployment "$deployment" \
  -o jsonpath='{.spec.template.spec.containers[*].image}{"\n"}'

# Kiểm tra imageID của Pod thực chạy, đối chiếu với digest mới.
kubectl -n "$namespace" get pods \
  -o custom-columns='POD:.metadata.name,IMAGE_ID:.status.containerStatuses[*].imageID'
```

Những lệnh này chỉ minh họa, giả định đã chọn đúng namespace và tên deployment; lệnh liệt kê Pod có thể bao gồm workload khác, nên cần lọc theo label của deployment khi xác minh thực tế. Một rollout thành công chưa chứng minh tất cả CronJob, DaemonSet, ephemeral workload và node cache đã thay image cũ.

### 5.7. Pha 6 — Xử lý bản sao, lưu trữ và cache còn sót

Sau khi đã thu hồi secret và chuyển workload, rà:

| Nơi tồn tại | Cách xử lý |
|---|---|
| **Registry gốc** | Xác minh tag/digest bị ảnh hưởng, áp dụng chính sách gỡ/quarantine; đánh giá garbage collection theo registry |
| **Mirror, repository thứ cấp** | Liên hệ owner và đồng bộ cơ chế chặn/gỡ bản sao |
| **Node image cache** | Đảm bảo workload không dùng digest cũ; xử lý cache theo công cụ và chính sách vận hành |
| **CI local/remote cache** | Thu hồi quyền cache, xóa cache bị ảnh hưởng theo công cụ builder nếu được phép |
| **Artifact, image tar, backup** | Ghi nhận retention, quyền đọc và lịch dọn theo chính sách; không phát tán thêm trong quá trình điều tra |
| **Máy nhà phát triển/đối tác** | Thông báo phạm vi phù hợp, yêu cầu thay image; không giả định có thể ép xóa hết |
| **Git history, CI log, issue** | Thu hẹp quyền, dọn nội dung nhạy cảm theo quy trình; vẫn phải revoke secret |

**Giới hạn kỹ thuật:** không có thao tác xóa registry nào đảm bảo thu hồi mọi bản sao đã được pull, export, backup hoặc chụp snapshot. Đây là lý do **revoke/rotate credential là bước cốt lõi**.

Không chạy `docker system prune -a`, xóa namespace hay registry garbage collection bừa bãi trên hệ thống dùng chung. Các thao tác có thể làm mất cache, image và dữ liệu của workload không liên quan; xác định chính xác đích, retention và ảnh hưởng trước khi thực hiện.

### 5.8. Pha 7 — Điều tra lạm dụng và kết thúc incident

Tập trung vào câu hỏi liệu kẻ tấn công **đã dùng được quyền** hay chưa:

- Token registry có được dùng để push tag/manifest không mong đợi? Digest cũ và mới có khớp release đã ký?
- Credential DB có phát sinh phiên mới, đọc dữ liệu nhạy cảm hoặc tạo user khác?
- Cloud credential có gọi IAM, tạo access key phụ hoặc thay policy?
- TLS/signing key có ảnh hưởng trust chain, certificate hoặc artifact đã phát hành?
- ServiceAccount có dùng RBAC để xem Secret khác hoặc sửa workload trong cluster?
- Hệ thống giám sát runtime có ghi nhận truy cập file secret, shell lạ, egress bất thường hoặc hoạt động từ địa chỉ không hợp lệ?

Phân biệt ba kết luận: **“đã phát hiện secret trong artifact”**, **“artifact có thể bị truy cập”**, và **“đã có bằng chứng sử dụng trái phép”**. Không suy diễn từ trạng thái này sang trạng thái khác khi chưa có bằng chứng.

## 6. Ứng phó riêng khi container runtime bị xâm nhập

Giả sử image sạch, nhưng attacker có quyền thực thi lệnh trong Pod và đọc `/var/run/secrets/...` hoặc `/app/secrets/db-password`. Kịch bản này cần quy trình bổ sung ngoài việc rebuild:

| Hành động | Vì sao cần |
|---|---|
| Cô lập Pod/nút hoặc quyền mạng ở mức phù hợp | Hạn chế egress và lateral movement |
| Thu hồi secret đã mount và phiên ứng dụng liên quan | Ngăn reuse credential sau khi container đã bị xóa |
| Kiểm tra ServiceAccount, RBAC, admission policies | Attacker có thể dùng token để truy cập Kubernetes API |
| Kiểm tra mount, capability, rootless/non-root, seccomp | Xác định có khả năng vượt container hay leo thang quyền |
| Lưu bằng chứng tiến trình/mạng/filesystem có kiểm soát | Hỗ trợ xác định nguyên nhân và phạm vi xâm nhập |
| Tạo Pod trên nền tảng đáng tin, từ image được xác minh | Tránh tái sử dụng tiến trình hoặc tài nguyên bị thay đổi |
| Kiểm tra phiên/side effect ngoài Pod | Attacker có thể đã tạo token phụ hoặc sửa dữ liệu ngoài cluster |

Đối với Pod không cần gọi Kubernetes API, cân nhắc:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-no-api-token
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: alpine:3.24
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
```

Đây chỉ là **mẫu minh họa hạn quyền**, không phải Pod sản xuất hoàn chỉnh. Policy `NetworkPolicy`, RBAC, Pod Security, resource limits, image admission và cách cấp secret cần thiết kế theo workload.

**Cần biết:** Kubernetes Secret dạng `data` sử dụng Base64 encoding, không tự động bảo mật dữ liệu. Encryption at rest chỉ có khi cluster được cấu hình; RBAC và quyền đọc secret vẫn quan trọng. Đừng dùng `kubectl get secret -o yaml` để “thu thập chứng cứ” vào một ticket không được bảo vệ.

## 7. Thực hành A — Chứng minh xóa file trong container chưa xóa secret khỏi image

**Mục tiêu:** tạo image chứa **chuỗi giả lập vô hại**, xóa file ở layer sau, xác minh container không thấy file nhưng image archive vẫn có chuỗi. Sau đó build image sạch và xác nhận archive mới không chứa chuỗi.

**Yêu cầu:** Docker Engine/CLI, shell Bash trên Linux/macOS hoặc WSL, quyền chạy Docker phù hợp và mạng để pull base image. Chỉ thực hành trên máy lab hoặc môi trường được cấp phép, không chạy trên runner production. Ví dụ dùng `alpine:3.24` để minh họa; production cần chọn base image được duy trì và ghim digest đã kiểm chứng.

### 7.1. Tạo thư mục và credential giả

```bash
lab_dir="$(mktemp -d)"
chmod 700 "$lab_dir"

printf '%s\n' 'LAB_ONLY_FAKE_TOKEN_2026_DO_NOT_USE' > "$lab_dir/dummy.txt"

cat > "$lab_dir/Dockerfile.leaky" <<'EOF'
FROM alpine:3.24
COPY dummy.txt /tmp/dummy.txt
RUN rm -f /tmp/dummy.txt
CMD ["sh", "-c", "test ! -e /tmp/dummy.txt && echo 'file absent in running container'"]
EOF
```

Chuỗi `LAB_ONLY_FAKE_TOKEN_2026_DO_NOT_USE` không phải token thật, không có quyền truy cập. Không thay nó bằng mật khẩu hay token production.

### 7.2. Build và kiểm tra filesystem cuối

```bash
docker build \
  --pull \
  --tag local/secret-incident-lab:leaky \
  --file "$lab_dir/Dockerfile.leaky" \
  "$lab_dir"

docker run --rm local/secret-incident-lab:leaky
```

**Kỳ vọng:** container in `file absent in running container`. Điều đó chỉ chứng minh file đã biến mất ở filesystem cuối, **chưa chứng minh bí mật đã biến mất khỏi image**.

### 7.3. Kiểm tra archive image trong lab

```bash
docker image save \
  -o "$lab_dir/leaky-image.tar" \
  local/secret-incident-lab:leaky

# Chi tim gia tri GIA trong lab; khong tim token that bang lenh nay.
if grep -a -q 'LAB_ONLY_FAKE_TOKEN_2026_DO_NOT_USE' \
    "$lab_dir/leaky-image.tar"; then
  echo "PASS: du lieu gia van con trong image archive"
else
  echo "CHECK: khong tim thay marker, kiem tra archive va layer"
fi
```

**Kỳ vọng:** xuất hiện dòng `PASS`. `docker image save` tạo tar chứa metadata và layer; dữ liệu trong lớp chứa `COPY` vẫn có thể xuất hiện dù bước sau đã xóa file. Kết quả quét trực tiếp archive có thể phụ thuộc cách image/layer được lưu trữ và định dạng builder; nếu không tìm thấy chuỗi, cần kiểm tra các layer và phương pháp phân tích thay vì kết luận mặc nhiên an toàn.

**Cảnh báo thực tế:** `docker save` một image production nghi chứa secret sẽ tạo ra **một bản sao nhạy cảm mới**. Không thực hiện trên máy cá nhân, ổ dùng chung hoặc hệ thống tự động ghi log. Phân tích pháp chứng trong môi trường được kiểm soát và hạn chế quyền truy cập.

### 7.4. Tạo image mới không đưa secret vào build context

Viết Dockerfile đã sửa và dùng `.dockerignore` chặn file/token giả:

```bash
cat > "$lab_dir/Dockerfile.fixed" <<'EOF'
FROM alpine:3.24
RUN printf '%s\n' 'safe demo image' > /about.txt
CMD ["cat", "/about.txt"]
EOF

cat > "$lab_dir/.dockerignore" <<'EOF'
dummy.txt
*.tar
Dockerfile.leaky
EOF

docker build \
  --pull \
  --no-cache \
  --tag local/secret-incident-lab:fixed \
  --file "$lab_dir/Dockerfile.fixed" \
  "$lab_dir"

docker image save \
  -o "$lab_dir/fixed-image.tar" \
  local/secret-incident-lab:fixed

if grep -a -q 'LAB_ONLY_FAKE_TOKEN_2026_DO_NOT_USE' \
    "$lab_dir/fixed-image.tar"; then
  echo "FAIL: marker gia van xuat hien trong image moi"
else
  echo "PASS: image moi khong chua marker gia"
fi
```

**Kỳ vọng:** image mới in `safe demo image` khi chạy; marker giả không có trong archive mới. `--no-cache` giúp tránh reuse lớp cũ trong lab nhưng **không xóa** image `:leaky`, archive cũ, cache remote hoặc bất kỳ bản sao nào đã phát tán. `.dockerignore` giảm dữ liệu gửi vào build context, nhưng phải kết hợp sửa Dockerfile và thu hồi credential thật khi xảy ra sự cố.

### 7.5. Dọn tài nguyên của bài lab

```bash
docker image rm \
  local/secret-incident-lab:leaky \
  local/secret-incident-lab:fixed

# Chi xoa dung thu muc ngau nhien da tao trong lab.
test -n "$lab_dir" && test -d "$lab_dir" && rm -r -- "$lab_dir"
```

Đừng sử dụng `docker system prune` để dọn lab trên máy chia sẻ vì ảnh hưởng tài nguyên của người khác. Nếu lệnh `docker image rm` báo image đang được sử dụng thì dừng và kiểm tra container, không cưỡng chế xóa tài nguyên không thuộc lab.

### 7.6. Bảng kết quả cần nộp

| Kiểm tra | Bằng chứng dự kiến | Ý nghĩa |
|---|---|---|
| Container sau `RUN rm` không thấy file | Lệnh `docker run` xác nhận không tồn tại file | Filesystem cuối không phản ánh toàn bộ layer |
| Archive image cũ vẫn có marker | Lệnh tìm marker trả `PASS` | Secret đã nhúng trong image có thể trích xuất |
| Dockerfile mới không COPY secret | Review `Dockerfile.fixed` | Sửa nguyên nhân từ nguồn build |
| Image mới không có marker | Quét archive mới trả `PASS` | Một phần kiểm chứng image sạch |
| Image/archive cũ chưa tự biến mất | Kiểm tra bằng hành vi dọn lab | Rebuild không thu hồi bản sao cũ |
| Credential thực tế vẫn phải revoke | Giải thích bằng văn bản | Quét image sạch không làm credential lộ hết quyền |

## 8. Thực hành B — Phân tích kịch bản CI/CD và Kubernetes

### 8.1. Kịch bản

Một ứng dụng `payment-api` chạy trong namespace `payments`, image được kéo từ registry nội bộ. Trong một bản phát hành, job build vô tình dùng `ARG PROD_DB_PASSWORD` rồi ghi nó vào file ở bước `RUN`; image được push dưới hai tag `v2.3` và `stable`. Registry private cho phép khoảng vài chục người có quyền pull. Sau hai ngày, hệ thống quét image phát hiện một chuỗi có định dạng mật khẩu.

Thông tin ban đầu:

- Mật khẩu DB production vẫn còn hiệu lực.
- Một vài Pod đang chạy với image tag `stable`.
- CI runner có remote cache và artifact build.
- Nhóm không biết image đã được ai pull và credential có bị sử dụng trái phép không.

### 8.2. Bài tập phân vai

Điền bảng sau dựa trên runbook, giả định tất cả tác vụ nhạy cảm được thực hiện bởi người có quyền:

| Vai trò | Nhiệm vụ đầu tiên | Bằng chứng cần để xác nhận |
|---|---|---|
| Incident commander | ... | ... |
| Chủ DB/credential | ... | ... |
| Nhóm CI/build | ... | ... |
| Chủ registry | ... | ... |
| Nhóm platform/Kubernetes | ... | ... |
| Nhóm giám sát/an ninh | ... | ... |

**Lời giải tham khảo:**

| Vai trò | Nhiệm vụ đầu tiên | Bằng chứng xác minh |
|---|---|---|
| Điều phối | Mở incident, đặt mức ưu tiên, ghi timeline và owner | Incident ID, danh sách quyết định, thời gian |
| Chủ DB | Chuẩn bị/đổi credential, khóa credential cũ, rà session | DB audit, trạng thái credential cũ, kết nối app mới |
| CI/build | Dừng pipeline lỗi, sửa Dockerfile, kiểm tra cache/log | Commit đã sửa, build run, scan của image mới |
| Registry | Xác định digests và các tag trỏ tới image lộ, kiểm soát pull/publish | Audit pulls, tag history, digest list/quarantine |
| Platform | Xác định Pod/workload đang dùng imageID cũ, thay image | Rollout status, image digest mới, Pod inventory |
| An ninh | Điều tra quyền, dấu hiệu lạm dụng và bản sao bên ngoài | Access logs, alerts, kết luận có/không có bằng chứng |

### 8.3. Thứ tự xử lý đề xuất

1. Xác nhận credential thực, mức quyền và những digest bị ảnh hưởng; mở incident.
2. Ưu tiên kế hoạch thu hồi/rotate DB password và hạn chế phân phối image lỗi ngay.
3. Đối chiếu registry audit, CI cache, manifest, commit và cluster workloads; không chỉ dựa trên tag `stable`.
4. Sửa Dockerfile, tránh truyền secret qua `ARG`, rebuild sạch, quét và xuất bản digest mới.
5. Chuyển workload sang image mới và DB credential mới, kiểm chứng health và imageID thực tế.
6. Thu hẹp hoặc gỡ các bản sao mà tổ chức kiểm soát, thông báo owner liên quan và tiếp tục điều tra lạm dụng.
7. Chốt hồ sơ bằng bằng chứng revoke, rollout, scan và biện pháp phòng ngừa.

**Câu hỏi mở:** Nếu DB password đã được rotate nhưng token registry push của job build cũng bị rò trong log, incident đã kết thúc chưa? **Chưa.** Cần phân loại và thu hồi từng credential bị ảnh hưởng, đồng thời kiểm tra integrity của image/manifest vì token push có thể cho phép thay image.

## 9. Cách ngăn secret lọt lại vào image

### 9.1. Dùng BuildKit secret mounts đúng phạm vi

Ví dụ **chỉ dành cho build tin cậy** cần token tạm để tải package:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.24
RUN --mount=type=secret,id=package_token,required=true \
    test -s /run/secrets/package_token && \
    echo "secret mount co mat (khong in noi dung)"
```

Ví dụ build (file `lab-token.txt` chỉ chứa chuỗi giả lập vô hại, không dùng token production):

```bash
printf '%s\n' 'LAB_ONLY_FAKE_TOKEN_2026_DO_NOT_USE' > lab-token.txt

docker buildx build \
  --secret id=package_token,src=./lab-token.txt \
  -t local/build-secret-lab:demo .
```

**Điều kiện:** Dockerfile cho ví dụ phải được dùng ở context lab riêng, tránh ảnh hưởng repository thật; không lưu file lab trong repo hoặc bỏ qua chính sách của nhóm. BuildKit secret mount được thiết kế để secret không bị tự động lưu vào layer, song **bất kỳ lệnh `RUN` nào có quyền đọc secret vẫn có thể cố tình ghi nó ra log, output hoặc gửi ra mạng**. Với mã PR hoặc dependency chưa đáng tin, không cấp secret.

Không sử dụng `ARG SECRET`, `ENV SECRET`, `RUN echo "$SECRET"` như giải pháp thay thế. Cần sửa cả quyền CI/runner, secret injection và mạng egress.

### 9.2. Kiểm soát theo từng chặng

| Chặng | Kiểm soát ưu tiên | Điểm kiểm chứng |
|---|---|---|
| **Repository** | Secret scanner trước commit/PR, .gitignore, review Dockerfile và workflow | Không có secret thật mới được commit; false positive được kiểm tra |
| **CI** | Job PR không có secret production; runner tạm thời, log redaction, quyền tối thiểu | Token CI chỉ có quyền cần thiết; không lộ trong output/artifact |
| **Build** | BuildKit secret mount khi cần; context nhỏ, multi-stage, không dùng ARG/ENV secret | Image config/history/layer không chứa credential |
| **Registry** | Quyền pull/push tách biệt, tag/digest policy, audit, ký và verify image | Không cho release lại digest bị chặn, đẩy bằng danh tính hợp lệ |
| **Kubernetes** | Secret at runtime, RBAC tối thiểu, encryption at rest, no auto SA token nếu không cần | Pod dùng image digest mới, secret được cấp đúng quyền |
| **Runtime** | Seccomp, capabilities tối thiểu, network policy, egress monitoring | Bất thường truy cập secret hoặc kết nối được phát hiện và xử lý |
| **Giám sát/IR** | Alerting, owner, playbook revoke, drill theo lịch | Có thể xác minh end-to-end credential cũ không còn quyền |

### 9.3. Vì sao chỉ dựa vào secret scanner là chưa đủ?

- Scanner dựa regex/entropy có thể bỏ sót secret mã hóa, secret chia nhỏ, biến thể định dạng hoặc private key không có marker quen thuộc.
- Dữ liệu public giống token có thể bị báo nhầm; xác minh phải được thực hiện an toàn, không copy secret ra kênh lạ.
- Scan chỉ image cuối có thể bỏ sót cache remote, image cũ, CI artifact hoặc secret xuất hiện trong runtime.
- Secret đã bị revoke có thể vẫn còn trong image; vẫn nên loại bỏ để giảm lộ metadata và tránh nhầm khi tái sử dụng.
- Một image scan PASS không bảo đảm toàn bộ registry, mirror và cluster đã được chuyển sang digest sạch.

## 10. Checklist đóng sự cố

Chỉ đánh dấu hoàn tất khi có bằng chứng cho từng mục liên quan:

- [ ] Xác định được **loại credential**, issuer, owner, quyền, môi trường và thời điểm nghi lộ.
- [ ] Ghi nhận image digest, tag, registry, builder, CI run/commit và cách secret đi vào artifact.
- [ ] Khoanh vùng những người/hệ thống đã pull, mirror, node và workload có thể bị ảnh hưởng.
- [ ] Thu hồi hoặc thay credential cũ ở **hệ thống cấp quyền**, có bằng chứng không còn sử dụng được.
- [ ] Nếu là signing key/CA/TLS private key, có kế hoạch thay cặp khóa, cập nhật trust và xử lý certificate/chữ ký.
- [ ] Dừng đường phát tán image cũ, hạn chế quyền CI/registry và cô lập runtime bị xâm nhập khi cần.
- [ ] Sửa Dockerfile, build context, secret injection, CI log và cache là nguyên nhân gây lộ.
- [ ] Xây dựng image mới từ nguồn đáng tin, kiểm tra layer/config/history và quét lại.
- [ ] Có digest mới; ký/xác minh provenance theo chính sách tổ chức.
- [ ] Tất cả workload liên quan đã chuyển image/credential; kiểm tra imageID thực tế và trạng thái health.
- [ ] Rà registry mirror, image export, remote cache, log và backup; có ghi nhận phần tồn dư không thể thu hồi.
- [ ] Kiểm tra log truy cập bất thường ở DB, registry, cloud, K8s API và dịch vụ nhận token.
- [ ] Duy trì bằng chứng trong kho bảo vệ và ghi nhận ngày kết thúc, chủ thể phê duyệt, rủi ro còn lại.
- [ ] Cập nhật playbook, ngăn tái diễn bằng policy/CI gate và diễn tập với credential giả.

**Không được ghi “không còn bí mật bị lộ ở bất kỳ đâu” nếu không thể kiểm chứng bản sao bên ngoài.** Kết luận có thể là “credential cũ đã vô hiệu; hệ thống do tổ chức quản lý chạy image mới; tồn dư của bản sao từng phân phối đã được đánh giá và quản lý”.

## 11. Bộ câu hỏi tự kiểm tra

1. Tại sao `COPY secret.txt` rồi `RUN rm secret.txt` không xóa secret khỏi tất cả các layer?
2. Tại sao xóa image tag trong registry không thể thay thế thao tác revoke token?
3. Khác biệt lớn nhất giữa secret nhúng trong image và secret bị lộ qua container runtime là gì?
4. Khi một registry push token bị lộ, cần kiểm tra điều gì ngoài việc rotate token?
5. Vì sao image digest hữu ích hơn tag khi điều tra một release đã bị phát tán?
6. BuildKit secret mount giải quyết rủi ro nào và không giải quyết rủi ro nào?
7. Một certificate TLS chỉ hết hạn có bắt buộc xem như private key đã bị lộ không?
8. Nếu secret là khóa mã hóa dữ liệu đã dùng nhiều năm, rotation khóa mới có bảo vệ dữ liệu cũ ngay không?
9. Nếu rollout báo thành công, còn phải kiểm tra những gì trước khi đóng incident?
10. Vì sao không nên sử dụng secret thật để kiểm thử khả năng scan hoặc dò credential?

### Gợi ý đáp án

1. Lệnh xóa thường tạo thay đổi ở layer sau; bytes trong layer trước vẫn có thể được trích xuất.
2. Bản sao đã pull và credential còn hiệu lực vẫn tồn tại độc lập với registry tag.
3. Image có thể phân phối secret tới nhiều nơi; runtime có thể lộ secret được cấp tạm hoặc quyền workload khi bị xâm nhập; cả hai đều cần revoke và điều tra nguồn.
4. Audit push/tag/manifest, kiểm tra integrity và signature của artifact, xem khả năng thay image độc hại.
5. Tag có thể đổi mục tiêu; digest đại diện cho nội dung xác định.
6. Giảm việc lưu secret vào layer do build thông thường; không ngăn mã `RUN` độc hại tự đọc và gửi secret ra ngoài.
7. Không; gia hạn chứng thư và xử lý compromise private key là hai tình huống khác nhau.
8. Không; có thể cần re-encrypt, thu hồi khả năng giải mã dữ liệu lịch sử và đánh giá bản sao ciphertext.
9. ImageID Pod, CronJob/DaemonSet, registry/mirror, credential cũ, log truy cập, tình trạng health và chính sách chặn digest cũ.
10. Việc thử trên hệ thống chung tạo thêm bản sao secret và nguy cơ lộ không cần thiết; dùng marker giả có thể kiểm chứng hành vi kỹ thuật tương ứng.

## 12. Tài liệu tham khảo và điểm nhớ

- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): dùng secret mount trong build, phân biệt với ARG/ENV.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): cách tách artifact build khỏi runtime image.
- [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): hành vi các lệnh COPY, RUN, ENV, ARG.
- [OCI — Image Specification](https://github.com/opencontainers/image-spec): cấu trúc manifest, configuration và image layers.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): cấp secret cho Pod, Base64 và các giới hạn.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): RBAC, kiểm soát truy cập và giảm rủi ro credential.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, tag, digest và pulling.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle, rotation, revocation, audit.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): thực hành phối hợp ứng phó và quản lý sự cố.

**Ghi nhớ:** **Image sạch mới chỉ giải quyết phần vật liệu sẽ được phân phối từ nay về sau.** Khi một secret thật đã hiện diện trong image hoặc bị đọc từ container, việc khôi phục chỉ có cơ sở khi **quyền của credential cũ đã được thu hồi**, nguyên nhân bị loại bỏ, workload đã thay thế, bản sao được quản lý và các dấu hiệu sử dụng trái phép đã được điều tra.

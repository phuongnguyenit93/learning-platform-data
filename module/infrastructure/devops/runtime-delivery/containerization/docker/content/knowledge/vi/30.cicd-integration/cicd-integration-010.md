# Giữ artifact và bằng chứng để truy vết hoặc quay lại phiên bản trước

Một ứng dụng được build trong CI và triển khai thành công lúc 09:00. Đến 10:15, tỷ lệ lỗi HTTP 500 tăng mạnh, nhóm vận hành muốn quay về phiên bản sáng nay. Tuy nhiên, pipeline chỉ ghi `image:latest`, tag `latest` đã bị ghi đè bởi bản build mới; logs CI bị xóa theo chính sách retention; Dockerfile đã thay đổi và registry đã dọn image cũ. Nhóm biết commit Git nào từng chạy nhưng không có bằng chứng rằng **image được build lại từ commit đó** trùng byte-for-byte với image đã từng phục vụ khách hàng.

Một tình huống còn nguy hiểm hơn: image cũ vẫn còn trong registry, nhưng thay đổi deploy đã chạy database migration không tương thích ngược. Quay lại image cũ khôi phục process nhưng làm ứng dụng lỗi do schema mới. Ở đây cần phân biệt **rollback artifact**, **rollback cấu hình** và **khôi phục trạng thái dữ liệu**.

Bài thuộc chương **Tích hợp CI/CD** của module Docker. Nội dung hướng tới quy trình có thể truy vết từ commit, Dockerfile, BuildKit/Buildx, kiểm thử, SBOM/provenance, registry image digest, release approval cho tới runtime container/Compose/Swarm và các lần rollback. Mục tiêu không phải lưu “mọi thứ mãi mãi”, mà là lưu **đủ đúng đối tượng, đúng định danh, đúng thời hạn, có thể xác minh** để chứng minh thứ gì đã được triển khai và khôi phục an toàn khi cần.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **build artifact**, **deployment artifact**, **bằng chứng kiểm thử**, **metadata truy vết**, **backup dữ liệu** và **runtime state**.
2. Giải thích vì sao Git commit, Docker image tag, image ID và registry digest không thể dùng hoán đổi cho nhau.
3. Thiết kế chuỗi **build once → test/scan/verify → promote the same digest → deploy → record**.
4. Thu và giữ Docker/Buildx metadata, image digest, platform, SBOM, provenance, chữ ký/attestations và kết quả kiểm thử theo release.
5. Quản lý registry retention, immutability, quyền xóa, garbage collection, replicas, storage backup và chính sách bảo vệ các bản phát hành cần rollback.
6. Tạo **release manifest** và **deployment record** đủ để xác định ai triển khai gì, khi nào, ở đâu và dưới cấu hình nào.
7. Phân biệt rollback image/container/Compose/Swarm với rollback migration, secrets, database, queue và persistent volumes.
8. Thiết lập tiêu chí go/no-go, rollback triggers, smoke tests, SLO monitoring, audit và phương án disaster recovery.
9. Thực hành trong Docker sandbox: tạo hai image local, quan sát image IDs, lưu archive/hash, chọn lại phiên bản cũ mà không push registry hay sửa daemon.
10. Giải quyết những lỗi thường gặp: tag trôi, digest bị registry xóa, bằng chứng không gắn đúng artifact, multi-platform mismatch và CI logs hết hạn.

## 1. Nguyên tắc: khả năng quay lui phải được thiết kế trước khi có sự cố

Rollback không phải phép màu được tạo ra khi production đã lỗi. Bạn chỉ có thể quay về một phiên bản đã biết khi những điều sau còn khả dụng:

- **Đúng artifact**: nội dung image/layers và platform tương ứng vẫn truy xuất được.
- **Đúng cấu hình**: deployment spec, environment key references, network, mounts và resource limits được biết.
- **Đúng dữ liệu**: schema và trạng thái persistent storage tương thích hoặc có kế hoạch phục hồi.
- **Đúng quyền và kết nối**: runner/registry/daemon có thể lấy artifact, xác minh và triển khai.
- **Đúng bằng chứng**: release được phê duyệt/kiểm thử, trùng digest đã từng chạy và thỏa policy.
- **Đúng kịch bản**: tiến trình rollback đã được tập dượt và có người chịu trách nhiệm.

Một ảnh chụp màn hình ghi “pipeline xanh” không thay thế sáu điều kiện này.

### RPO và RTO ảnh hưởng đến thứ phải giữ

- **RTO (Recovery Time Objective)**: thời gian khôi phục dịch vụ chấp nhận được.
- **RPO (Recovery Point Objective)**: mức mất dữ liệu theo thời gian mà hệ thống có thể chấp nhận.
- Rollback stateless API bằng digest cũ có thể rất nhanh; khôi phục database sang snapshot trước migration có thể mất lâu và **mất các writes phát sinh sau snapshot**.
- Cần quyết định các mục tiêu trên **trước khi incident** để biết phải lưu bao nhiêu phiên bản, dữ liệu và log.

Một release có thể không cần giữ mọi bản build từ PR, nhưng các bản đang/đã chạy production và các bản rollback dự phòng thường cần retention dài hơn.

## 2. Ba tầng khác nhau: artifact, evidence và state

| Tầng | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Artifact bất biến** | “Ta có thể chạy lại đúng phần mềm đã phê duyệt không?” | OCI image manifest/digest, platform manifests, binary/package, release bundle |
| **Evidence / metadata** | “Ai tạo, kiểm tra, chấp thuận và triển khai artifact đó?” | Commit SHA, CI run ID, test report, SBOM, provenance, scan result, signature, deployment log |
| **Runtime / persistent state** | “Ứng dụng đã vận hành với cấu hình và dữ liệu nào?” | Compose/Swarm spec, env/secret versions, volume/backups, DB schema, migration state, traffic routing |

Giữ image mà không ghi **digest và nơi triển khai** thì thiếu truy vết. Giữ logs CI mà image đã bị registry garbage-collect thì không đảm bảo rollback. Giữ image + digest nhưng database đã nâng schema phá backward compatibility thì rollback software chưa đủ.

### Chuỗi truy vết tiêu chuẩn

```mermaid
flowchart TD
  C["Git commit + lockfiles + Dockerfile"] --> B["CI BuildKit/Buildx"]
  B --> I["OCI image/index @ sha256:digest"]
  B --> E["Build metadata / provenance / SBOM"]
  T["Tests + policy scans"] --> A["Release approval"]
  I --> A
  E --> A
  A --> R["Release manifest đã khóa"]
  R --> P["Promote cùng digest qua environments"]
  P --> D["Deployment record: env, config, runtime IDs"]
  D --> O["SLO / health / logs / traces"]
  D --> Q["Rollback decision"]
  Q --> OLD["Image digest trước + compatible config"]
  Q --> DATA["DB migration/data restore plan nếu cần"]
```

**Build once, deploy many** có nghĩa môi trường staging và production dùng **cùng artifact đã định danh**, chứ không build lại cùng Git commit rồi hy vọng output giống nhau.

## 3. Bảng kiểm kê các đối tượng phải giữ

| Đối tượng | Dùng cho | Định danh/chứng cứ cần giữ | Nơi lưu phù hợp |
| --- | --- | --- | --- |
| Source revision | Truy cứu mã được build | Git commit SHA, repo URI, branch/tag, submodules | Git server với chính sách bảo vệ |
| Dockerfile và build context inputs | Phục dựng cách build | Dockerfile path/hash, lockfiles, base digest, build parameters | Git/provenance/build metadata |
| Image/index | Triển khai hoặc rollback | Fully qualified repository + `@sha256:...`, platform | OCI-compatible registry |
| Multi-platform manifests | Chạy đúng CPU/OS | Index digest, per-platform manifest digest, OS/arch | Registry và release manifest |
| Test results | Chứng minh gate | Run ID, test suite/version, status, duration, artifact digest | CI artifacts + lâu dài nếu cần |
| Security scan | Quyết định cho phép deploy | Scanner/db version, findings, waiver/expiry, **subject digest** | Evidence store và policy system |
| SBOM | Điều tra dependencies/CVE | SPDX/CycloneDX, subject digest, generator/version | OCI attestations và evidence store |
| Provenance/build attestation | Ai/ở đâu/bằng gì đã build | Builder identity, source revision, materials, subject digest | OCI registry/trust backend |
| Signature/verification result | Kiểm tra danh tính artifact | Signer identity/trust policy, subject digest, thời điểm verify | Registry/trust store và evidence |
| Release manifest | Cố định “bản phát hành” | Release ID, image ref/digest, checksums, config revision | Release repository/object store |
| Deployment record | Truy vết đã chạy ở đâu | Environment, host/context, rollout time, deploy actor, image digest | CD system/audit log |
| Resolved runtime spec | Phục hồi cấu hình | Compose/Swarm spec revision, resource/network/mount refs | Protected versioned config store |
| Database migration metadata | Quyết định rollback dữ liệu | Schema version, migration ID, backwards-compatibility note | DB migration tool/release record |
| Backup/restore evidence | Phục hồi persistent data | Backup ID, restore point, checksum, tested restore time | Backup system riêng |
| Logs/traces/metrics | Điều tra sự cố sau deploy | Incident window, release ID, trace ID, retention | Observability system có ACL |

Không nhất thiết lưu một bản sao artifact **ở mọi nơi**, nhưng mỗi bản release phải có một đường truy xuất đủ tin cậy, và các evidence cần được liên kết theo **cùng subject digest**, không chỉ theo tag.

## 4. Tag, image ID, manifest digest và commit SHA: tuyệt đối không đánh đồng

Docker image tag là **tên tham chiếu có thể được cập nhật**, ví dụ:

```text
registry.example.com/acme/api:2026.11.30
registry.example.com/acme/api:latest
```

Một image dùng cho production nên có bản ghi bất biến dạng:

```text
registry.example.com/acme/api@sha256:<64_ky_tu_hex_da_xac_minh>
```

### Các định danh khác nhau

| Định danh | Ý nghĩa | Có thể dùng để deploy lặp lại? |
| --- | --- | --- |
| Git commit SHA | Trạng thái source repo | Không tự chỉ ra image/build output |
| Docker image tag | Alias trỏ tới artifact trong repository | Có, nhưng **có nguy cơ trôi** nếu tag bị ghi đè |
| Image ID trong `docker image inspect .Id` | Thường là digest của image configuration cục bộ | Hữu ích để kiểm tra local; **không** là registry manifest digest |
| Registry manifest digest | Hash nội dung manifest OCI/Docker | Có; pin artifact theo content |
| OCI image index digest | Digest top-level index đa nền tảng | Có; resolver chọn manifest platform |
| Per-platform manifest digest | Artifact cho OS/architecture cụ thể | Có; phù hợp kiểm chứng theo platform |
| Archive `.tar` checksum | Hash bytes của bản lưu `docker save` | Giúp kiểm tra file archive, **không** bằng registry digest |
| CI run ID | Lần thực thi pipeline | Giúp audit, **không** định danh artifact content |

**Git SHA không phải image digest.** Hai lần build cùng commit có thể có output khác nếu base image tag đổi, build phụ thuộc timestamp/registry dependencies, hoặc môi trường build/architecture khác.

### Xem artifact từ registry

```bash
# Lệnh chỉ đọc, đòi quyền registry phù hợp:
docker buildx imagetools inspect \
  registry.example.com/acme/api:2026.11.30
```

Lệnh này có thể cho biết digest/index và các manifests theo platform. Hãy lưu digest **ngay tại thời điểm build/push và verify**, đừng đợi tới lúc tag bị ghi đè mới truy vấn lại.

## 5. Lưu ý riêng với multi-platform images

Một build đa nền tảng có thể xuất một **OCI index/manifest list** với nhiều per-platform manifests:

```text
acme/api@sha256:INDEX_DIGEST
  ├── linux/amd64  -> sha256:AMD64_MANIFEST
  └── linux/arm64  -> sha256:ARM64_MANIFEST
```

Khi deploy bằng **index digest**, runtime chọn variant tương thích platform. Nếu chỉ lưu một per-platform manifest mà sau này triển khai sang architecture khác, rollback có thể không chạy được.

Với ứng dụng có cả Docker Engine x86_64 và ARM64:

1. Ghi **index digest top-level**, nếu multi-platform.
2. Ghi danh sách các platform đã build/test và per-platform digests khi cần.
3. Ghi architecture/OS thực của nodes tại thời điểm triển khai.
4. Xác minh các node mới có thể kéo artifact từ registry.
5. Không kết luận container có image ID khác nhau giữa hai kiến trúc là sai release nếu chúng thuộc cùng index digest.

Một OCI image có thêm attestations/referrers hoặc annotations có thể có cấu trúc registry khác “một manifest trỏ vài layers”; khi kiểm chứng phải dùng tooling hiểu index/manifest/referrers.

## 6. Nguyên tắc phát hành: build một lần, promote cùng digest

Một pipeline nên xây một image candidate rồi **giữ nguyên digest qua các environments**:

```text
Commit 8f4...d2a
    |
    +--> build image -> api@sha256:AAA...
    |
    +--> unit/integration/security tests on AAA...
    |
    +--> staging uses AAA...
    |
    +--> approval + release manifest
    |
    +--> production uses AAA... (KHÔNG rebuild)
    |
    +--> deployment record + monitoring
```

Điểm lợi:

- Nếu staging pass artifact `AAA`, production cũng chạy `AAA`, tránh “staging test một image, prod chạy image khác”.
- Có thể rollback về `ZZZ` đã từng ở production, miễn còn artifact và dữ liệu/cấu hình tương thích.
- Kết quả scan, SBOM, signature và attestation gắn chính xác digest.
- Sự cố có thể được so theo release ID và config version thay vì “tag giờ đang trỏ đâu”.

### Những việc phá nguyên tắc này

- Mỗi environment tự chạy `docker build` lại từ source.
- Deploy bằng `latest` không chụp lại resolved digest.
- Stage chạy image `:staging` nhưng prod build lại image `:production` khác nội dung.
- Ký một digest nhưng triển khai tag có thể bị ghi đè.
- Scan image tag trước, deploy tag sau khi registry đã thay nội dung.
- Quên ghi platform digest khi multi-platform và environment architecture khác nhau.

## 7. Registry immutability và retention: tag không phải bản sao lưu

Một registry có thể có chính sách **immutable tags**, retention và garbage collection; chi tiết phụ thuộc loại registry/quản trị.

Cần phân biệt:

- **Tag immutability**: ngăn cập nhật tham chiếu của một tag theo chính sách (nếu registry hỗ trợ và bật).
- **Manifest/layer retention**: bảo đảm bytes của digest còn tồn tại và được phép kéo.
- **Garbage collection**: có thể xóa manifests/layers không còn được giữ qua tham chiếu/chính sách.
- **Authorization**: dù digest còn trong storage, runner/production node có thể mất quyền pull.
- **Backup/replication**: registry outages, account compromise hay retention policy sai vẫn có thể làm mất artifact.

**Một digest là địa chỉ nội dung, không phải cam kết lưu trữ vĩnh viễn.** Địa chỉ `sha256:AAA...` chính xác nhưng registry đã xóa manifest thì rollout có thể báo “manifest unknown”.

### Chính sách giữ tối thiểu theo trạng thái phát hành

| Loại release | Mục tiêu retention ví dụ | Lưu ý |
| --- | --- | --- |
| Pull request/test image | Ngắn, theo CI retention | Không mặc định có thể rollback prod bằng image PR |
| Release candidate | Qua thời gian kiểm thử/phê duyệt | Khóa digest và bằng chứng |
| Production đang chạy | Trong suốt thời gian còn được triển khai | Không dọn khi tag thay đổi |
| Previous known-good | Đủ dài cho rollback window | Bảo vệ khỏi GC/retention nhầm |
| LTS/regulated/audited release | Theo policy và nghĩa vụ tổ chức | Cần phân quyền, checksum và thử restore |
| Recalled/compromised release | Theo security/legal hold policy | **Có thể không được phép chạy lại** dù còn artifact |

Thời gian giữ phải được suy từ rollback window, SLA/RTO, compliance và chi phí lưu trữ; không nên tùy tiện đặt một con số chung cho mọi tổ chức.

## 8. Registry hoặc CI artifacts đều có thể bị xóa: cần hai đường bảo vệ

CI logs/artifacts thường có retention riêng với container registry. Một nhà cung cấp có thể tự xóa logs sau số ngày cấu hình; registry cũng có retention rules khác.

Thiết kế hợp lý:

1. Registry giữ **OCI image/index và attestations** của các releases cần thiết.
2. Hệ thống evidence giữ release manifest, scan/test results, approvals và deployment records theo thời hạn đã định.
3. Git/release repo giữ source revisions/lockfiles/desired deployment specs.
4. Backup system độc lập giữ stateful data và kết quả restore test.
5. Monitoring/audit system giữ incident logs liên quan theo quy định.
6. Có một **recovery path** nếu registry chính mất kết nối: mirror/replica/backup đã được kiểm chứng và có quyền truy cập dự phòng.

**Không xem CI build cache là bản lưu artifact.** Cache có thể bị eviction, thay builder, đổi namespace hoặc bị cleanup bất cứ lúc nào; nó phục vụ tốc độ build, không phải nghĩa vụ rollback.

## 9. Build metadata: biến một lần build thành artifact có địa chỉ

Docker Buildx hỗ trợ đẩy image trực tiếp lên registry và xuất metadata máy có thể đọc:

```bash
# Ví dụ mô phỏng pipeline; yêu cầu registry và credential được cấp quyền.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/acme/api:sha-8f4d2a1 \
  --label org.opencontainers.image.revision=8f4d2a1... \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file build-metadata.json \
  --push \
  .
```

`registry.example.com`, tag, commit và Dockerfile ở đây là **placeholders**. Không chạy vào registry thật hoặc quay file `build-metadata.json` ra console công khai trước khi xác định quyền và contents.

### `--metadata-file` có vai trò gì?

Buildx xuất JSON metadata của **lần build** (tùy exporter/phiên bản). Một trường đáng quan tâm là:

```text
containerimage.digest
```

Digest nhận từ output của build/push nên được ghi trong release manifest và truyền qua các bước kiểm thử, ký, deploy. Khi metadata có thông tin build provenance/warnings, cần kiểm soát redaction và retention riêng.

Ví dụ Bash với `jq` nếu sẵn:

```bash
jq -r '."containerimage.digest"' build-metadata.json
```

Trước khi dùng kết quả, kiểm tra nó là một digest `sha256:...` hợp lệ và đúng registry repository/build target. Không thay bằng việc parse chuỗi “latest” hoặc commit SHA.

### Tại sao phải push khi dùng attestations?

Theo cách BuildKit/Buildx và Docker Engine image store mặc định, provenance/SBOM attestations có thể **không được giữ đầy đủ khi chỉ `--load` vào image store cũ**. Đẩy trực tiếp lên OCI registry hoặc sử dụng image store hỗ trợ attestations giúp giữ chúng gắn với artifact.

Không lấy `docker image ls` trên CI runner làm bằng chứng duy nhất rằng attestations đã được đẩy, có thể pull và verify từ production.

## 10. Image labels: thuận tiện truy cứu, nhưng không đủ để chống giả mạo

Các nhãn OCI phổ biến:

```dockerfile
LABEL org.opencontainers.image.source="https://git.example.com/acme/api"
LABEL org.opencontainers.image.version="1.4.0"
LABEL org.opencontainers.image.revision="<FULL_GIT_SHA>"
```

Trong build thực, có thể truyền các label values từ CI/release context đáng tin. Nhưng:

- Image labels là metadata **nằm trong image**, không tự là chữ ký hoặc bằng chứng danh tính builder.
- Một người có quyền build image giả có thể tự gắn `org.opencontainers.image.revision` sai.
- Giá trị commit SHA chỉ mang nghĩa khi được liên kết với **digest đã ký/xác minh** và CI pipeline identity.
- Không nhét secrets, access tokens hoặc personal data vào labels.

Dùng labels để hỗ trợ con người/công cụ tìm release; dùng **digest + verification policy + immutable evidence** để quyết định có thể tin và triển khai nó không.

## 11. Kiểm thử phải gắn vào đúng artifact được phát hành

Một release có thể cần nhiều gates:

- Source-level lint/unit tests.
- Container build/test (entrypoint, permissions, port/listener, healthcheck, OS platform).
- Integration tests với database/queue có phiên bản/schema tương ứng.
- Dependency/CVE/license policy.
- Security baseline (non-root user, restricted capabilities, no secrets in layers).
- Smoke tests sau khi push và pull bằng **digest**, không chỉ chạy image tag cục bộ.
- Staging/canary tests dưới tải đại diện, rồi approval.

### Tránh thử artifact A nhưng triển khai artifact B

Quy trình yếu:

```text
CI test: registry.example.com/acme/api:main
Deploy:  registry.example.com/acme/api:main
```

Trong khoảng hai thao tác, `main` có thể được ghi đè. Cùng tên tag chưa đủ để chứng minh cùng artifact.

Quy trình mạnh hơn:

```text
CI build output:  api@sha256:AAA...
CI tests subject: api@sha256:AAA...
Staging subject:  api@sha256:AAA...
Prod subject:     api@sha256:AAA...
```

Cả ba bước đều phải **verify** digest từ registry/runtime, không chỉ copy một chuỗi do log in ra. Một pipeline pass tests trước khi image được build cuối cùng cũng có giá trị, nhưng không thay yêu cầu kiểm tra **final release artifact**.

### Lưu gì từ test gate?

| Bằng chứng | Trường tối thiểu |
| --- | --- |
| Unit/integration test | Suite/version, test revision, run ID, pass/fail, timestamp |
| Container smoke test | Image digest, platform, runtime flags, probe/response, result |
| Load/performance gate | Workload profile, p95/p99, RPS, error rate, baseline, giới hạn môi trường |
| Policy gate | Policy version, scanner version, subject digest, decision, waiver |
| Approval | Release ID, approver/role, time, phạm vi environment |
| Fail logs | Error message, artifact ID, redacted diagnostics, link tới full restricted log |

Lưu kết quả **failed** đủ để điều tra tại sao release bị chặn; không chỉ lưu các pipeline green.

## 12. SBOM: biết bên trong image có những gì

**Software Bill of Materials (SBOM)** là danh sách các thành phần/phụ thuộc trong artifact, có thể ở định dạng SPDX hoặc CycloneDX tùy công cụ. SBOM giúp trả lời: “Image đã chạy production ngày hôm đó có chứa thư viện/OS package đang xuất hiện CVE không?”

Ví dụ Buildx:

```bash
docker buildx build \
  --tag registry.example.com/acme/api:sha-8f4d2a1 \
  --sbom=true \
  --push \
  .
```

BuildKit/Buildx có thể sinh SBOM attestation đi cùng image ở registry có khả năng lưu loại metadata đó. Hãy xác minh **thực tế có SBOM cho digest đã push**, vì hỗ trợ lưu trữ/hiển thị phụ thuộc Buildx builder, OCI registry và image store.

### SBOM không phải bằng chứng image an toàn tuyệt đối

- SBOM có thể thiếu dependencies động hoặc nội dung do ứng dụng tự tải khi chạy.
- Quét SBOM cần nguồn CVE cập nhật; một scan pass hôm nay có thể khác tháng sau.
- Có false positives và false negatives.
- Không phải mọi rủi ro supply chain được liệt kê trong SBOM.
- Một tài liệu SBOM không gắn subject digest có thể bị nhầm giữa hai releases.

**Gắn SBOM với chính image digest**, giữ generator/version/time và kết quả kiểm tra, thay vì lưu một tệp `sbom.json` duy nhất bị ghi đè qua các builds.

## 13. Provenance: ai build, từ đâu và theo cách nào?

**Build provenance** mô tả nguồn và quy trình tạo artifact: source repository/revision, builder/workflow identity, build materials và các tham số được ghi nhận theo chế độ.

Buildx có hỗ trợ:

```bash
docker buildx build \
  --tag registry.example.com/acme/api:sha-8f4d2a1 \
  --provenance=mode=min \
  --push \
  .
```

Các version hiện hành của BuildKit thường tạo **minimal provenance** theo mặc định trong nhiều đường build. Tuy nhiên, có thể không được export hoặc persisted khi dùng image store/runner khác nhau. Luôn kiểm tra attestations trong registry theo release digest.

### `mode=min` và `mode=max`

| Chế độ | Thông tin điển hình | Rủi ro/ý nghĩa |
| --- | --- | --- |
| `min` | Nguồn, build platform, materials và metadata tối thiểu | Phù hợp nhiều luồng phát hành, ít dữ liệu nhạy cảm hơn |
| `max` | Thông tin build chi tiết hơn, **có thể gồm giá trị build arguments** | Hữu ích điều tra sâu nhưng rủi ro lộ dữ liệu nếu dùng build args sai |
| Không ghi/export provenance | Không đủ chuỗi bằng chứng | Khó kiểm chứng nguồn/runner sau này |

**Không truyền password/token qua `--build-arg`.** Dùng BuildKit secrets/SSH mounts và scope quyền phù hợp. `mode=max` không tự sinh secret an toàn nếu secret đã bị đưa vào build args trước đó.

### Provenance không phải trust policy

Một attestation chứa nội dung “builder = X, source = Y” cần được **xác thực danh tính bên ký/issuer, subject digest và chính sách tin cậy**. Không phải cứ có JSON provenance là có thể chứng minh nó do CI đáng tin tạo ra.

## 14. Chữ ký và attestations: lưu bằng chứng nhưng phải kiểm chứng

Một image digest có thể được ký bằng cơ chế chữ ký OCI/Sigstore/cosign hoặc backend phù hợp. Ý nghĩa của chữ ký phụ thuộc **đúng identity/key/issuer/repository/workflow** mà tổ chức cho phép.

### Các bước chính sách hợp lý

1. Build/push image; thu **digest do registry xác nhận**.
2. Sinh SBOM/provenance theo tooling đã chọn.
3. Ký hoặc attest **subject digest**, không ký tag trôi.
4. Đưa identity/trust policy vào release gate.
5. Verify signature/attestation **ngay trước promotion/deploy**, không chỉ lúc build.
6. Lưu verification result, trust policy version, timestamp và nơi phân phối evidence.
7. Khi rotate keys/revoke signer/rotate OIDC trust, có kế hoạch verify releases cũ.

### Một lệnh mang tính khuôn mẫu

```text
verify-signature <image>@sha256:<digest>
  --expected-identity <CI_WORKFLOW_IDENTITY>
  --expected-issuer <TRUSTED_ISSUER>
  --policy <POLICY_VERSION>
```

Đây là **pseudocode**, không phải lệnh của một sản phẩm cụ thể. Các flags thật phải theo phiên bản cosign/verification tool và chính sách tổ chức. Đừng viết CI step chỉ kiểm tra có “signature object” tồn tại rồi coi mọi artifact đáng tin.

### Chữ ký không thay vulnerability scan

Signature xác nhận danh tính/nguồn/integrity theo policy, **không chứng minh image không chứa CVE hoặc logic bug**. Ngược lại, scan pass không chứng minh artifact do pipeline tin cậy xây dựng.

## 15. Security scans và ngoại lệ phải có vòng đời riêng

Một kết quả quét từ `docker scout`, Trivy, Grype hoặc scanner được tổ chức chấp nhận là **ảnh chụp tại thời điểm** với vulnerability database và policy version khi ấy.

Cần giữ:

- Subject image digest + platform.
- Tool version và vulnerability DB timestamp/version nếu có.
- Findings theo severity, fix availability và affected components.
- Decision pass/fail, risk acceptance/waiver, owner, expiry.
- Policy revision và có hay không compensating controls.
- Liên kết ticket remediation/follow-up.
- Kết quả kiểm chứng khi scan lại bản cũ.

### Tại sao cần scan lại artifacts cũ?

Image từng đạt policy vào ngày phát hành có thể sau đó bị phát hiện CVE mới. Khi rollback về bản cũ, có thể bạn đang đưa **lỗ hổng đã biết** trở lại production.

Nên có hai đánh giá độc lập:

- **Functional rollback eligibility:** phiên bản cũ tương thích schema/config, từng phục vụ ổn định.
- **Security rollback eligibility:** phiên bản cũ vẫn được policy cho phép hoặc có **ngoại lệ khẩn cấp được phê duyệt**.

Không tự đặt “rollback luôn ưu tiên hơn bảo mật” hay “scan fail thì cứ giữ phiên bản mới đang phá dữ liệu”. Đây là quyết định rủi ro do owner có thẩm quyền đưa ra, dựa trên mức độ ảnh hưởng, exploitability và đường khôi phục.

## 16. Release manifest: một bản ghi máy đọc được, không chứa secret

Release manifest là **chỉ mục** liên kết mọi artifact/evidence, được đóng băng tại thời điểm phát hành. Tổ chức có thể dùng YAML/JSON, database release system hoặc signed release bundle.

Mẫu bên dưới là **schema minh họa** với placeholders, không phải hợp đồng bắt buộc của Docker:

```yaml
schema_version: "1"
release_id: "api-2026-11-30-001"
application: "acme-api"
repository: "https://git.example.com/acme/api"
source_revision: "<FULL_GIT_COMMIT_SHA>"
build:
  workflow: "ci-image-release"
  run_id: "<CI_RUN_ID>"
  builder: "<BUILDER_ID>"
  dockerfile_revision: "<DOCKERFILE_GIT_SHA>"
  platforms:
    - linux/amd64
    - linux/arm64
image:
  repository: "registry.example.com/acme/api"
  index_digest: "sha256:<INDEX_DIGEST>"
  immutable_ref: "registry.example.com/acme/api@sha256:<INDEX_DIGEST>"
evidence:
  test_report: "evidence://api-2026-11-30-001/tests"
  sbom: "oci://api-2026-11-30-001/sbom"
  provenance: "oci://api-2026-11-30-001/provenance"
  security_decision: "evidence://api-2026-11-30-001/policy"
  signature_policy: "trust-policy-v3"
deploy_compatibility:
  schema_min: "20261129_01"
  schema_max: "20261215_02"
  config_revision: "<DEPLOY_CONFIG_COMMIT>"
approval:
  decision: approved
  approver_ref: "<APPROVER_ID>"
  approved_at_utc: "<ISO8601_UTC>"
```

Giá trị `evidence://`/`oci://` là minh họa **đường dẫn logic**, không tự được Docker/GitHub tạo ra. Trong hệ thống thật, thay bằng URI/ID chính xác cùng ACL/retention/sha256 kiểm chứng tương ứng.

### Không điền dữ liệu nhạy cảm vào release manifest

- Không đưa plaintext tokens, passwords, private keys, kubeconfig, Docker registry credentials.
- Tránh in toàn bộ `docker compose config` có biến môi trường đã nội suy.
- Chỉ ghi **secret name/version/reference**, không ghi giá trị secret.
- Nếu manifest có nguồn metadata không tin cậy (branch/tag/tên PR), validate/sanitize khi render vào shell/logs.
- Lưu manifest ở immutable/versioned storage hoặc ký/checksum có kiểm chứng.

### Liên kết release manifest với image

Tên `api-2026-11-30-001` chỉ hữu ích nếu nó dẫn tới **digest đã verify**. Nếu manifest có sai digest, pipeline phải fail thay vì tự sửa bằng cách resolve tag mới.

## 17. Deployment record: câu trả lời “prod lúc 10:07 đang chạy gì?”

Release manifest mô tả một artifact **được phép triển khai**. Deployment record mô tả **hành động triển khai thực tế**.

Tối thiểu nên ghi:

```text
deployment_id:
release_id:
environment: staging/production/...
region / cluster / node group:
started_at_utc:
completed_at_utc:
initiated_by: human/bot/workflow identity
change_ticket / approval reference:
previous_release_id + immutable image ref:
target_release_id + immutable image ref:
deploy_spec_revision + config/secret version refs:
runtime container IDs / service IDs / image IDs:
rollout strategy + canary percentage:
migration version before/after:
verification: health + smoke tests + SLO window
final_state: success / failed / rolled_back / partial
rollback_id/reason (if any):
```

### Desired state và actual state phải được tách

Ví dụ deployment system ghi:

```text
desired: registry.example.com/acme/api@sha256:AAA...
actual:  container image ID sha256:BBB...
```

Điều này **chưa tự là mismatch** vì registry manifest digest và local image configuration ID là hai định danh khác nhau. Cần dùng đúng công cụ để đối chiếu container/image origin với manifest/index đã pull, platform được chọn và registry provenance.

Một pipeline không nên đánh dấu “success” chỉ vì lệnh `docker compose up -d` trả exit 0; phải kiểm tra containers thực sự được recreate khi cần, health/readiness, user-facing smoke test và các error/latency metrics.

## 18. Xây timeline xuyên CI → registry → deployment → runtime

Một timeline điều tra có thể như sau (số liệu minh họa):

```text
08:10:00Z  commit 8f4...d2a merged
08:11:10Z  CI #4102 begins
08:13:20Z  image api@sha256:AAA pushed
08:14:00Z  SBOM/provenance attached; signature verified
08:16:00Z  integration + policy gates passed for AAA
08:40:00Z  staging deploy AAA / data schema 42
09:30:00Z  approval production AAA
09:40:10Z  production rollout AAA (replacing ZZZ)
09:45:00Z  verification passed
10:15:00Z  error rate breached rollback threshold
10:16:00Z  rollback eligibility checked for ZZZ
10:18:00Z  production reselects ZZZ + compatible config
10:23:00Z  user-facing tests and data consistency verified
```

Trong incident report, xác định:

- Logs/traces gắn release ID/image digest nào.
- Sự cố bắt đầu **trước hay sau** deploy/migration/traffic shift.
- Các thay đổi độc lập khác: certificates, DNS, network policy, DB jobs, node upgrades.
- Ai phê duyệt rollback và dựa trên risk/security/data policy nào.
- Có bao nhiêu người dùng/requests/data writes bị ảnh hưởng.

**Trùng thời gian không tự chứng minh quan hệ nhân quả.** Một pipeline release cùng phút với network outage có thể không phải nguyên nhân. Traces/metrics/deployment evidence giúp phân biệt.

## 19. Ví dụ GitHub Actions: build, giữ digest và evidence pointer

Workflow sau **chỉ minh họa** cho một dự án có Dockerfile, script `ci/test.sh` và GHCR. Nó **không tự deploy production**. Deployment phải có gate/approval riêng, dùng chính digest đã tạo.

```yaml
name: build-image-with-evidence

on:
  push:
    branches: [main]

permissions:
  contents: read
  packages: write

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v6

      - name: Project test gate
        run: ./ci/test.sh

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v4

      - name: Log in to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push immutable candidate
        id: build
        uses: docker/build-push-action@v7
        with:
          context: .
          push: true
          platforms: linux/amd64
          tags: ghcr.io/example-org/api:sha-${{ github.sha }}
          labels: |
            org.opencontainers.image.revision=${{ github.sha }}
            org.opencontainers.image.source=${{ github.server_url }}/${{ github.repository }}
          provenance: mode=min
          sbom: true

      - name: Capture image digest and CI identity
        env:
          IMAGE_DIGEST: ${{ steps.build.outputs.digest }}
          SOURCE_REVISION: ${{ github.sha }}
        run: |
          test -n "$IMAGE_DIGEST"
          printf 'source_revision=%s\n' "$SOURCE_REVISION" > release-pointer.txt
          printf 'image_ref=ghcr.io/example-org/api@%s\n' "$IMAGE_DIGEST" >> release-pointer.txt
          printf 'ci_run_id=%s\n' "$GITHUB_RUN_ID" >> release-pointer.txt

      - name: Upload short-lived evidence pointer
        uses: actions/upload-artifact@v7
        with:
          name: release-pointer-${{ github.run_id }}
          path: release-pointer.txt
          retention-days: 30
```

### Điều kiện trước khi dùng workflow

- `example-org/api` là **placeholder**: thay bằng namespace/repository GHCR có quyền publish.
- `./ci/test.sh` là script **do dự án phải triển khai**; ví dụ không tự tạo test coverage.
- `main` cần branch protection/review và hạn chế người có quyền sửa workflow.
- Build job dùng token với `packages: write` để push; job chạy code PR chưa tin cậy không được phát credentials.
- Actions `@vN` minh họa major đang được tài liệu hỗ trợ; môi trường production nên **pin tới full-length commit SHA đã review** và kiểm tra runner compatibility.
- Nếu GHES/self-hosted runner không hỗ trợ version này, chọn compatible version có căn cứ.
- `actions/upload-artifact` chỉ giữ **evidence pointer** theo `retention-days` và policy tổ chức; **không lưu image bytes**.
- Ký/verify, scan policy, staging/prod approval và deployment records **chưa có trong workflow**. Không gọi đây là một secure supply-chain pipeline hoàn chỉnh.

### Vì sao không deploy ngay bằng tag `sha-<GIT_SHA>`?

Ngay cả tag chứa commit SHA vẫn có thể bị ghi đè nếu registry không khóa immutability. Job deploy nên nhận `ghcr.io/example-org/api@sha256:...` từ output build đã verify, không resolve tag lại.

Nếu tách jobs/workflows, truyền digest và CI run identity qua protected outputs/evidence store. **Đừng build lần nữa ở job deploy.**

### Buildx Git context và Path context

Với `docker/build-push-action` dùng **Git context mặc định**, BuildKit lấy snapshot từ Git reference của workflow; những sửa đổi file ở các steps trước có thể không được đưa vào build context. Ví dụ chọn `context: .` để dùng **Path context đã checkout**, phù hợp khi bước trước tạo files cần build.

## 20. Chính sách retention của CI, registry và backup cần phối hợp

CI logs/artifacts có retention riêng với registry images. Một provider có thể xóa logs sau số ngày được cấu hình; registry có retention rules và garbage collection riêng.

| Dữ liệu | Thời hạn minh họa | Owner | Phép kiểm tra định kỳ |
| --- | --- | --- | --- |
| PR build logs | 14–30 ngày | Platform/dev owner | Có đủ cho debug PR không? |
| Release test evidence | Theo rollback/audit window | Release/compliance | CI run/report còn truy cập? |
| Production OCI image | Đang chạy + rollback window | Registry/release | Có pull được digest? |
| Known-good rollback images | Ít nhất toàn bộ rollback window | SRE | Không bị registry GC? |
| SBOM, provenance, signatures | Theo image/compliance | Security | Subject/identity còn verify? |
| Deployment records | Theo incident/audit SLA | SRE/compliance | Ai triển khai gì, ở đâu? |
| DB backups | Theo RPO/legal policy | DBA/data owner | Restore test thành công? |

Các con số chỉ là **ví dụ thiết kế**, không phải mặc định của mọi CI/registry. `retention-days: 30` còn bị giới hạn bởi cấu hình repository/org/provider.

### Bốn thử nghiệm retention nên thực hiện

1. Chọn một release còn trong rollback window, kéo **bằng digest** trên sandbox.
2. Verify SBOM/provenance/signatures và đọc test reports qua đúng quyền.
3. So registry GC/retention rules với danh sách image digests đang chạy ở **mọi environments**.
4. Thử recovery khi registry chính offline: mirror/backup phải có manifests, layers và attestations cần dùng.

Không xem **CI build cache** là bản lưu release. Cache có thể bị eviction/thay builder và không được thiết kế để đáp ứng rollback.

## 21. Triển khai Docker Compose theo digest và ghi actual runtime

Giả sử một Compose service nhận image reference từ release manifest:

```yaml
services:
  api:
    image: ${API_IMAGE:?Set API_IMAGE to approved immutable image ref}
    restart: unless-stopped
    ports:
      - "127.0.0.1:18080:8080"
    environment:
      APP_ENV: production
    volumes:
      - api_data:/var/lib/app/data

volumes:
  api_data:
```

`API_IMAGE` phải là image ref dạng `registry.example.com/acme/api@sha256:<digest>` được phê duyệt. `<digest>` là placeholder trong bài, **không phải digest hợp lệ**.

### Trước rollout

```bash
# Minh họa: THAY placeholder bằng digest thật từ release manifest.
export API_IMAGE='registry.example.com/acme/api@sha256:<APPROVED_DIGEST>'

docker compose -f compose.yaml -p catalog config --quiet
docker compose -f compose.yaml -p catalog config --images
docker compose -f compose.yaml -p catalog ps --all
```

Chỉ sau khi chọn đúng Docker context/daemon host, kiểm tra schema/config/secrets/volume và được phê duyệt thay đổi mới triển khai:

```bash
# LỆNH THAY ĐỔI production: chỉ chạy trong change window được duyệt.
docker compose -f compose.yaml -p catalog pull api
docker compose -f compose.yaml -p catalog up -d api

# Quan sát:
docker compose -f compose.yaml -p catalog ps --all
docker compose -f compose.yaml -p catalog ps -q api
```

Khi có container ID thực tế:

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} created={{.Created}} image_id={{.Image}} state={{.State.Status}}'

docker inspect CONTAINER_ID \
  --format 'image_ref={{.Config.Image}}'
```

`.Config.Image` là reference gắn với container khi tạo, còn `.Image` là local image ID. **Không so literal local image ID với registry index digest** rồi kết luận mismatch: chúng là loại hash khác nhau. Khi cần bằng chứng nguồn, đối chiếu registry manifest/platform/image config và chữ ký/provenance.

### `docker compose restart` không áp dụng image/config mới

`docker compose restart api` thường chỉ restart containers hiện tại; nó không tự thay image/environment/mounts/limits của container đã tạo. Nếu release manifest đổi `API_IMAGE` nhưng pipeline chỉ restart, runtime có thể vẫn dùng image cũ.

Sau `up -d`, kiểm tra container ID/image ref mới **và** readiness/user-facing smoke test, không chỉ exit code của lệnh Compose.

### Không dùng `down -v` cho rollback

`docker compose down -v` có thể xóa named/anonymous volumes và mất dữ liệu. `docker system prune` cũng không thuộc đường rollback an toàn.

## 22. Rollback Docker Compose: dùng release trước, không rebuild

Một rollback được chuẩn bị từ **previous known-good release manifest**:

```text
CURRENT:  api@sha256:AAA...
PREVIOUS: api@sha256:ZZZ...
DB SCHEMA: v42
COMPATIBILITY: previous app supports v42
CONFIG: release config revision <...>
SECURITY ELIGIBILITY: approved / exception documented
```

Quy trình:

1. Thu thập bằng chứng lỗi và quyết định rollback theo SLO/error policy.
2. Verify signature/trust/scan eligibility của digest `ZZZ`.
3. Kiểm tra registry **còn pull được đúng artifact** trên platform cần chạy.
4. Xác nhận schema/config/secrets/network/volumes của release cũ tương thích.
5. Chọn immutable ref của release cũ trong source-of-truth/`API_IMAGE`.
6. `docker compose pull` + `up -d` theo change plan.
7. Verify runtime identity/health, smoke tests, error/latency và data correctness.
8. Ghi rollback deployment record và liên kết release lỗi/release khôi phục.

Rollback Compose tạo hoặc tái tạo container dùng **image trước đó**. Nó **không quay ngược thời gian** của named volumes, external DB, queue, secrets hoặc downstream API state.

Nếu release mới đã ghi dữ liệu theo định dạng không tương thích, quay image cũ **có thể làm vấn đề tệ hơn**; cần data/DB runbook.

## 23. Docker Swarm: rollback previous spec và quay về digest chỉ định

Docker Swarm lưu service spec, update/rollback policy và task history. Từ manager có quyền:

```bash
docker service ls
docker service inspect catalog_api --pretty
docker service ps --no-trunc catalog_api
docker service inspect catalog_api \
  --format 'image={{.Spec.TaskTemplate.ContainerSpec.Image}}'
```

Khi có phê duyệt:

```bash
# THAY ĐỔI Swarm service (không chạy thử trên production).
docker service rollback catalog_api
```

`docker service rollback` khôi phục cấu hình **trước lần service update gần nhất** theo lịch sử Swarm. Nó không có nghĩa “tự chọn bản an toàn nhất trong ba tháng trước”. Cần kiểm tra previous spec có đúng digest/config cần khôi phục không.

### Rollback về một digest do release manifest chỉ định

```bash
# Minh họa; thay placeholder bằng digest thực được approve.
docker service update \
  --image 'registry.example.com/acme/api@sha256:<PREVIOUS_DIGEST>' \
  --update-parallelism 1 \
  --update-delay 10s \
  catalog_api
```

Phải cân nhắc:

- Node availability, scheduler placement constraints và resource reservations.
- Per-node replica cap và capacity của `start-first`/`stop-first`.
- Published ports, ingress/host network và load balancer.
- Local volumes, bind mounts, plugin và image architecture.
- Manager Raft quorum, registry access, secrets/configs.
- Update/rollback policies và xác minh service task health.

Nếu dùng `docker stack deploy`, source-of-truth Stack YAML cần được đồng bộ với **digest đã rollback**. Sửa service qua CLI mà quên cập nhật Stack repo sẽ gây configuration drift; lần deploy sau có thể đưa image hỏng quay trở lại.

### Giới hạn của Swarm rollback

- Không hoàn nguyên DB schema, dữ liệu volume hoặc messages.
- Không tự khôi phục artifact đã bị registry garbage-collect.
- Không khôi phục quorum nếu manager cluster mất majority.
- Không bảo đảm 100% requests thành công chỉ vì `docker service ls` báo `3/3`.

## 24. Database migration: image cũ có thể không chạy trên schema mới

Ví dụ:

```text
App v1: đọc customer.full_name
App v2: migration xóa full_name, thay first_name + last_name
Rollback App v1: SELECT full_name thất bại
```

Image v1 còn nguyên và đã ký vẫn **không tương thích** với DB v2.

### Expand → migrate → contract

1. **Expand:** thêm columns/tables mới theo cách app cũ vẫn hoạt động.
2. **Migrate/backfill:** chuyển dữ liệu, chạy kiểm tra tính nhất quán.
3. **Switch:** app mới dùng schema mới, theo dõi cả old/new compatibility nếu thiết kế cho phép.
4. **Contract:** chỉ loại schema cũ sau khi rollback window khép lại và có phê duyệt.

Một số migration không đảo ngược được; release manifest phải ghi rõ **rollback không an toàn**, cần forward-fix hoặc data restore plan riêng.

### “Down migration” không phải nút Undo tự động

Down migration có thể xóa dữ liệu mới, mất writes trong thời gian app mới phục vụ hoặc tạo inconsistency với events đã phát ra.

Trước khi rollback schema:

- Xác định backup point/RPO được chấp nhận và trạng thái giao dịch.
- Đánh giá writes mới, outbox/queue/events, external side effects.
- Kiểm tra dual-write/replication và mapping hai chiều nếu có.
- Có owner/phê duyệt từ DBA/data team.
- Tập restore trên staging với dữ liệu đại diện.
- Chỉ dùng down migration đã được chứng minh an toàn.

## 25. Named volume, bind mount và external state phải được bảo vệ riêng

Dữ liệu ứng dụng có thể nằm ở:

- Named volume do Docker Engine/volume driver quản lý.
- Bind mount trên filesystem của daemon host.
- Container writable layer (mất khi container bị xóa/recreate).
- External database, object storage, shared filesystem hoặc message queue.
- Tmpfs (không bền vững).

`docker save` lưu **image**, không lưu named volumes hay database state, và không chắc bảo toàn đầy đủ OCI attestations như registry. `docker export` có semantics khác và cũng **không** là bản backup thích hợp cho named volumes.

### Backup evidence cần có

| Thuộc tính | Câu hỏi |
| --- | --- |
| Backup ID + URI + checksum | Có thể tìm/verify bản sao lưu? |
| Time point + consistency | Snapshot có nhất quán transaction? |
| DB schema/migration revision | Có tương thích app release mục tiêu? |
| Storage driver/region | Có phục hồi trên host/zone dự phòng? |
| Restore validation | Lần khôi phục thử gần nhất pass chưa? |
| Encryption/key access | Khi incident có quyền giải mã không? |
| RPO/RTO | Mức mất dữ liệu/thời gian restore được phê duyệt? |

Việc `docker volume inspect` cho thấy volume còn tồn tại **không chứng minh** dữ liệu đã được backup hoặc có thể phục hồi.

## 26. Secrets, feature flags và config cũng cần truy vết theo phiên bản

Rollback image không tự rollback các dependencies sau:

- Secret đã rotate/revoke, app cũ không hỗ trợ authentication mới.
- Feature flag đã thay đổi data model hoặc thông số cache.
- Config schema được upgrade và không tương thích ngược.
- Network policies/ports/proxy/DNS hoặc CA certificate đã đổi.
- External API ngừng hỗ trợ contract cũ.
- Logging driver và healthcheck đã thay đổi qua deploy.

Nên giữ **secret references/version IDs**, không giữ plaintext secret trong release manifest. Không tự khôi phục credentials đã bị thu hồi vì lộ lọt.

### Ghi cả desired và actual

1. **Desired:** Git/IaC/Compose/Stack revision đã review.
2. **Actual:** container IDs/image IDs, mounts, networks, limits và config fingerprint tại runtime.

Chỉ lưu desired không chứng minh đã được deploy; chỉ lưu actual không giải thích nguồn review/approval.

### Chụp runtime có chọn lọc

```bash
docker context show
docker version
docker compose ps --all

docker inspect CONTAINER_ID \
  --format 'id={{.Id}} image_ref={{.Config.Image}} image_id={{.Image}} state={{.State.Status}}'

docker inspect CONTAINER_ID \
  --format 'mounts={{json .Mounts}} networks={{json .NetworkSettings.Networks}}'
```

**Không công bố toàn bộ `docker inspect` hay `docker compose config` chưa lọc:** chúng có thể chứa credentials qua `Config.Env`, commands, filesystem paths và topology.

## 27. Runbook: quyết định rollback khi deployment gây lỗi

Khi release vừa triển khai gây gián đoạn, mục tiêu không phải “quay về tag cũ càng nhanh càng tốt”, mà là **giảm thiểu ảnh hưởng với dữ liệu và quyền tin cậy được bảo vệ**.

### Quy trình go/no-go

```mermaid
flowchart TD
  A["SLO/error/data integrity alarm"] --> B["Khoanh vùng impact và giữ evidence tối thiểu"]
  B --> C["Xác định actual release digest/config/schema"]
  C --> D{"Cần containment trước không?"}
  D -->|"Có"| E["Rút traffic / hạn chế writes theo runbook"]
  D -->|"Không"| F["Xác định previous known-good release"]
  E --> F
  F --> G{"Artifact còn pull và verify được?"}
  G -->|"Không"| H["Registry recovery/mirror hoặc forward-fix"]
  G -->|"Có"| I{"Schema/config/secrets compatible?"}
  I -->|"Không"| J["Data migration/restore/forward-fix plan"]
  I -->|"Có"| K{"Security policy cho phép?"}
  K -->|"Không"| L["Risk owner quyết định ngoại lệ/biện pháp khác"]
  K -->|"Có"| M["Rollback có phê duyệt theo digest"]
  M --> N["Verify container identity, health, data correctness"]
  N --> O{"SLO đạt và không có lỗi dữ liệu?"}
  O -->|"Không"| P["Dừng/thu thập thêm/điều tra"]
  O -->|"Có"| Q["Ghi deployment record + postmortem"]
```

### Trước khi can thiệp

```text
Incident ID / UTC:
User impact / error budget:
Context, daemon, environment:
Current release ID + immutable digest:
Previous known-good release + immutable digest:
Last schema/migration revision:
Config/secret version compatibility:
Registry reachability, signature + scan eligibility:
Current tasks/container IDs + logs/events window:
DB/volume backup/restore point:
Change owner/approver:
Rollback/forward-fix trigger:
Success/stop thresholds:
```

Nếu cần containment khẩn cấp (hỏng dữ liệu, lộ credential, traffic tấn công), có thể ưu tiên ngăn hại **đồng thời thu evidence khả thi**. Không hy sinh an toàn dữ liệu để hoàn tất checklist trước.

### Sau can thiệp

Phải chứng minh:

- Image digest/platform/actual containers đúng với release được chọn.
- Service reachability, readiness/liveness và user-facing smoke tests đạt.
- Error rate, latency p95/p99 và throughput hồi phục trong observation window.
- Database schema, giao dịch và persistent data nhất quán.
- Không có unexpected changes ở volumes/secrets/config/network.
- Rollback record có người thực hiện, phê duyệt, timestamp, reason và links evidence.

Một lệnh `docker compose up -d` thành công hoặc `docker service ls` báo `3/3` **chưa chứng minh** người dùng đã hết lỗi.

## 28. Phân quyền và tính toàn vẹn của evidence

Bằng chứng có thể cần giữ nhiều năm, nhưng lưu rộng rãi không có kiểm soát tạo rủi ro bảo mật.

**Các nguy cơ:**

- Logs CI/BuildKit chứa token, registry URL, service endpoints, command arguments.
- `mode=max` provenance tiết lộ build args nếu quy trình đã nhét secrets vào args.
- `docker inspect` hoặc `docker compose config` chứa environment values.
- SBOM tiết lộ package inventory/phần mềm nội bộ.
- Backup/migration logs chứa metadata và PII.
- “Release manifest” bị sửa sau deploy khiến audit trail không còn đáng tin.
- Registry account bị chiếm quyền có thể xóa artifact và signature cùng lúc.

### Nguyên tắc bảo vệ

1. **Least privilege**: build job được push candidate, deploy job chỉ có quyền read approved digest, admin có quyền xóa theo phê duyệt.
2. **Separation of duties**: approval/security policy không được tự ý vô hiệu hóa bởi cùng tác nhân build không tin cậy.
3. **Immutable/versioned storage**: giữ release manifest/evidence với version history, checksum/signature và access audit.
4. **Short-lived credentials**: OIDC/workload identity khi phù hợp, hạn chế long-lived registry passwords.
5. **Redaction và secrets scanning**: không công bố full logs/build env; có quy trình xoay credential khi lộ.
6. **Retention/legal hold**: bản cần cho điều tra phải được bảo vệ khỏi auto-delete.
7. **Restore/verification drills**: thử đọc lại evidence, validate chữ ký và pull old image theo policy.
8. **Audit deletion**: ghi ai thay retention, xóa tag/referrer, hủy backup hay revoke signature.

Tính toàn vẹn của tệp evidence chỉ tốt nếu **subject digest, danh tính signer và hash** được đối chiếu từ nguồn đáng tin. Tự ghi một chuỗi hash vào cùng file có thể chỉnh sửa được không đủ chống giả mạo.

## 29. Khi registry không sẵn sàng: không chỉ có lỗi “image not found”

Một rollback cần nhiều thành phần đồng thời:

```text
deployment request
     |
     +--> registry endpoint/DNS/TLS
     +--> permission/token/robot account
     +--> manifest/index digest
     +--> per-platform manifest
     +--> layer blobs
     +--> signature/attestation/referrers
     +--> node filesystem capacity
     +--> runtime image platform support
```

Một chỉ mục digest có thể còn metadata nhưng một layer blob bị lỗi/storage backend mất dữ liệu, khiến pull vẫn thất bại. Registry mirror có thể lưu images nhưng **không đầy đủ attestations/referrers** nếu sync chưa phù hợp.

### Phục hồi registry cần được thử

- Kiểm tra alternate registry/mirror có **đúng digest/image** và platform.
- Đảm bảo credential/trust policy cho môi trường khẩn cấp.
- Kiểm tra signatures và attestations sau replication; không mặc định mirror tự thay danh tính trusted issuer.
- Nếu copy image giữa registries có thể có thay đổi manifest/format, phải thu **digest đích** và verify subject, không lấy lại digest nguồn một cách mù quáng.
- Ghi mọi thay đổi DNS/mirror/repository/registry endpoint trong deployment record.
- Không tắt TLS verification hoặc mở HTTP registry không an toàn chỉ để rollback nhanh.

### Tại sao backup registry cần khác CI cache?

Build cache thiếu cam kết giữ full release artifact; registry backup/mirror phải bảo toàn manifests, layers, index, metadata liên quan và quyền khôi phục. Một tar từ `docker save` có thể là **đường cứu trợ có điều kiện** cho một platform, nhưng không tự thay thế native OCI registry artifact/attestations cho toàn bộ multi-platform release.

## 30. Lab an toàn: tạo hai image local rồi chọn lại phiên bản cũ

Lab chỉ nhằm mô phỏng **định danh và lưu artifact**. Không dùng registry, không push, không dùng Docker socket mount, không publish port, không đụng database, không sửa Docker daemon.

### Điều kiện

- Một Docker Engine sandbox được phép tạo images và chạy containers ngắn hạn.
- Image `alpine:3.23` có thể pull nếu chưa có; daemon có thể cần network lần đầu.
- Hai tags `local/ci-artifact-lab:v1`, `local/ci-artifact-lab:v2` và `local/ci-artifact-lab:active` **chưa tồn tại**. Nếu trùng, **đổi namespace lab** thay vì ghi đè.
- Có quyền ghi **một file archive và một file checksum** trong thư mục thực hành được cấp phép; đây là thao tác giả lập của người học, không phải thay đổi repository module.
- Lệnh nhiều dòng dùng Bash/WSL/Linux/macOS. Trên PowerShell cần điều chỉnh heredoc/cú pháp hoặc dùng Dockerfile tạm trong sandbox.
- Không chạy lab trên production daemon không cho phép thử nghiệm.

### 30.1. Preflight chỉ đọc

```bash
docker context show
docker version

docker image inspect local/ci-artifact-lab:v1
docker image inspect local/ci-artifact-lab:v2
docker image inspect local/ci-artifact-lab:active
```

Các lệnh inspect có thể trả lỗi **No such image**: đó là kết quả mong muốn cho các tags chưa tồn tại. Nếu bất kỳ tag nào đã có, dừng và chọn tên khác. Không xóa image có sẵn để lấy tên.

### 30.2. Build v1 với Dockerfile nhận từ stdin

```bash
docker build -t local/ci-artifact-lab:v1 - <<'DOCKERFILE'
FROM alpine:3.23
LABEL training.scope="ci-artifact-lab"
LABEL org.opencontainers.image.revision="lab-v1"
CMD ["sh", "-c", "echo version=v1"]
DOCKERFILE
```

Không cần build context có file application, vì Dockerfile chỉ dùng `FROM`, `LABEL`, `CMD`. Base image tag `alpine:3.23` ở đây chỉ để lab; một release production thực cần kiểm tra/pin base digest.

```bash
docker image inspect local/ci-artifact-lab:v1 \
  --format 'id={{.Id}} revision={{index .Config.Labels "org.opencontainers.image.revision"}}'

docker run --rm --network none \
  local/ci-artifact-lab:v1
```

Kỳ vọng:

```text
version=v1
```

### 30.3. Build v2 với thay đổi nhỏ nhưng có định danh khác

```bash
docker build -t local/ci-artifact-lab:v2 - <<'DOCKERFILE'
FROM alpine:3.23
LABEL training.scope="ci-artifact-lab"
LABEL org.opencontainers.image.revision="lab-v2"
CMD ["sh", "-c", "echo version=v2"]
DOCKERFILE
```

```bash
docker image inspect local/ci-artifact-lab:v2 \
  --format 'id={{.Id}} revision={{index .Config.Labels "org.opencontainers.image.revision"}}'

docker run --rm --network none \
  local/ci-artifact-lab:v2
```

Kỳ vọng:

```text
version=v2
```

Ghi vào sổ lab hai image IDs. Việc thay command/label làm image config khác, nên local image IDs khác nhau. Điều này minh họa bất biến của nội dung image **sau khi build**, nhưng **không** cung cấp registry manifest digest hay cryptographic provenance.

### 30.4. Lưu bản v1 và hash archive

```bash
docker save -o ci-artifact-lab-v1.tar local/ci-artifact-lab:v1
sha256sum ci-artifact-lab-v1.tar > ci-artifact-lab-v1.tar.sha256
sha256sum -c ci-artifact-lab-v1.tar.sha256
```

Trên Windows PowerShell thay phép hash bằng:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\ci-artifact-lab-v1.tar
```

**Không dùng checksum của file `.tar` như registry digest**: đây là hash của archive bytes, không phải OCI image manifest/index digest. Với production multi-platform release, phải lưu trực tiếp registry artifact/digest/attestations theo policy.

Việc lưu `.tar` giúp minh họa nguyên tắc **tệp artifact + checksum + metadata** phải được giữ cùng nhau và được kiểm chứng trước khi dùng.

### 30.5. Mô phỏng tag alias và quay lại v1

```bash
# Chỉ với ba tags lab đã xác minh không thuộc ai khác.
docker tag local/ci-artifact-lab:v2 local/ci-artifact-lab:active

docker run --rm --network none \
  local/ci-artifact-lab:active
```

Kỳ vọng:

```text
version=v2
```

Giờ đổi alias về v1 để mô phỏng “rollback tag” trong local sandbox:

```bash
docker tag local/ci-artifact-lab:v1 local/ci-artifact-lab:active

docker run --rm --network none \
  local/ci-artifact-lab:active
```

Kỳ vọng:

```text
version=v1
```

**Điều lab này minh họa:** một tag như `active` có thể đổi đích. Nếu trước đó bạn chỉ ghi “đã chạy active” mà không giữ image ID/digest, bạn sẽ không biết chính xác bản nào từng chạy.

**Điều nó không chứng minh:** local retagging **không giống** rollback production bằng immutable registry digest, không rollback persistent data và không chứng minh source/provenance hoặc multi-platform trust.

### 30.6. Phục hồi từ archive trên sandbox khác (tùy chọn)

Nếu bạn muốn tập thực sự phục hồi, hãy thử trên **sandbox Docker Engine khác, không có các tags này**, sau khi copy file archive/checksum bằng kênh được kiểm soát:

```bash
sha256sum -c ci-artifact-lab-v1.tar.sha256
docker load -i ci-artifact-lab-v1.tar
docker image inspect local/ci-artifact-lab:v1
docker run --rm --network none local/ci-artifact-lab:v1
```

**Không load archive trên daemon đang có image tags cùng tên chưa được kiểm tra**, vì `docker load` có thể tạo/gán các tags từ archive. Không dùng một image tar không tin cậy trên host có dữ liệu quan trọng.

### 30.7. Dọn chỉ image lab nếu không cần giữ nữa

Trước khi xóa local tags, xác minh labels:

```bash
docker image inspect local/ci-artifact-lab:v1 \
  --format '{{index .Config.Labels "training.scope"}}'
docker image inspect local/ci-artifact-lab:v2 \
  --format '{{index .Config.Labels "training.scope"}}'
docker image inspect local/ci-artifact-lab:active \
  --format '{{index .Config.Labels "training.scope"}}'
```

Tất cả phải là `ci-artifact-lab`; chỉ xóa những tags chính bạn đã tạo và không còn consumer nào. Nếu có nghi ngờ, **giữ nguyên** và nhờ người quản trị sandbox kiểm tra.

```bash
# Chỉ khi cả ba tags đúng của lab và không được project khác dùng:
docker image rm \
  local/ci-artifact-lab:active \
  local/ci-artifact-lab:v2 \
  local/ci-artifact-lab:v1
```

Không dùng `docker image prune -a`, `docker system prune` hoặc xóa base image Alpine vì nó có thể được dùng nơi khác. File archive/checksum có thể được giữ để thực hành truy vết; nếu xóa sau lab, chỉ xóa đúng hai file người học vừa tạo trong thư mục lab đã xác minh.

## 31. Rút bài học từ lab: những thứ còn thiếu so với CI/CD production

| Điều lab đã chứng minh | Để đạt production traceability còn cần |
| --- | --- |
| V1 và v2 có local image ID khác | Registry manifest/index digest và platform |
| Có thể lưu image dưới dạng tar | OCI registry retention/replica và attestations |
| Có checksum file archive | Release manifest gắn source/CI/test results với artifact |
| Tag `active` đổi giữa hai images | Deploy bằng digest, tag immutability/approval |
| Có thể chạy lại v1 | Health/readiness, security gate, data/schema compatibility |
| Có thể kiểm tra label image | Verify signer/workflow identity và provenance |
| Có thể đổi image khi chạy container mới | Deployment record trước/sau và rollback window |

Lab là điểm khởi đầu: nó **không cần** fake registry digest hoặc giả mạo chữ ký. Một khóa học tốt phải phân biệt dữ liệu có thật từ thí nghiệm với bằng chứng còn phải thiết kế ở CI/CD.

## 32. Các tình huống xử lý sự cố khi truy vết và rollback

### Tình huống A — Tag `latest` trôi sau deploy

**Triệu chứng:** pipeline cũ báo đã deploy `api:latest` nhưng registry `latest` hiện trỏ về build khác. Người vận hành không biết chính xác digest đang chạy khi lỗi xuất hiện.

**Điều tra:** xem container IDs/image references/creation times, deployment records, registry logs/tag history nếu còn, CI build outputs và logs. Đối chiếu **đúng image/config IDs** với release manifest hoặc registry manifest. Nếu thiếu metadata, ghi rõ mức độ chưa chắc chắn.

**Phòng ngừa:** CI ghi digest lúc push; deployment luôn dùng immutable ref; registry tag immutability/retention và deployment audit. Không tự lấy digest `latest` **ở thời điểm điều tra** để khẳng định artifact từng chạy.

### Tình huống B — Digest đúng nhưng registry báo “manifest unknown”

**Triệu chứng:** rollback lấy `api@sha256:OLD` nhưng registry trả `manifest unknown` hoặc blob không thể kéo.

**Điều tra:** registry retention/GC, namespace/repository, mirror sync, manifest/index platform, quyền auth, TLS và network. Xác minh digest có từng được push vào **repository hiện tại** không; không chỉ dựa vào git tag.

**Hướng phục hồi:** thử mirror/backup đã kiểm chứng, hoặc forward-fix có kiểm soát; không build lại old source rồi **tự gán** digest cũ, vì digest phải phản ánh nội dung thực.

### Tình huống C — CI test xanh nhưng production image khác

**Triệu chứng:** tests chạy image xây từ commit X, release job tự build lại commit X; base image/tag hoặc dependencies đã đổi.

**Điều tra:** compare push digests, build metadata, base image material, Dockerfile/lockfile, Buildx platforms. Nếu digests khác, không thể khẳng định test đã kiểm chứng artifact production.

**Phòng ngừa:** build once; test, scan, sign và promote **same subject digest**, không rebuild theo environment.

### Tình huống D — Rollback application thành công nhưng DB vẫn lỗi

**Triệu chứng:** API process cũ lên nhưng query thất bại vì migration của release mới đã xóa/đổi schema.

**Điều tra:** current schema/migration ID, app compatibility matrix, DB logs/data consistency, backups và writes sau migration.

**Hướng xử lý:** dừng rollback image đơn thuần khi nó không compatible; dùng forward-fix, backward-compatible schema hoặc data restore plan đã được phê duyệt. Đừng chạy `down migration` mù.

### Tình huống E — SBOM và scan report có nhưng không biết thuộc image nào

**Triệu chứng:** thư mục evidence chứa `sbom.json` và `scan.txt`; file bị ghi đè mỗi pipeline, không chứa subject digest.

**Điều tra:** CI run IDs, artifact names, creation times, OCI subjects và hash file nếu còn. Không gán nhãn chứng cứ cho một digest dựa trên thời gian gần đúng nếu không có bằng chứng chắc.

**Phòng ngừa:** artifact names/paths chứa release ID; manifest gắn digest; attestation signer/subject được verify; storage versioning và retention.

### Tình huống F — Rollback bản cũ vi phạm security policy

**Triệu chứng:** previous known-good app có CVE critical mới bị phát hiện. Service hiện tại đang lỗi nghiêm trọng.

**Hướng xử lý:** security + SRE + business owner đánh giá mức ảnh hưởng, exploitability, mitigation và các phương án (hotfix/forward-fix/temporary restricted rollback). Nếu chấp nhận ngoại lệ, ghi actor, expiry, compensating controls và follow-up rõ ràng.

**Không** cho phép mọi rollback bỏ qua security gates chỉ vì previous release từng được approve.

## 33. Bảng triệu chứng → bằng chứng ưu tiên

| Triệu chứng | Bằng chứng cần xem | Động tác nên tránh |
| --- | --- | --- |
| Không biết bản prod đang chạy | Container/service inspect, release/deploy records, CI outputs | Đoán từ Git branch hoặc tag hiện tại |
| `docker pull @sha256` fail | Repository/digest, manifest, registry GC, auth, platform | Bỏ digest, chuyển bừa về `latest` |
| CI log đã hết hạn | Protected evidence store, release manifest, audit records | Tuyên bố không cần chứng cứ vì build xanh |
| SBOM không khớp | Subject digest, platform, generator/version | Dùng SBOM từ tag trôi |
| Signature verification fail | Identity/issuer/key, subject digest, trust policy | Tắt verification cho production |
| CVE scan sau release fail | Scanner DB/time, advisories, waiver policy | Xóa scan report để “clean” gate |
| Deploy `up -d` không đổi container | `Config.Image`, container ID/Created, Compose model | Chỉ chạy `restart` liên tục |
| Swarm rollback `Pending` | Node availability/constraints/capacity, image pull | Xóa mọi placement constraints |
| Rollback API phá DB | Migration version/compatibility, backup/restore | Tự chạy schema down migration |
| Docker image còn nhưng DB trống | Volume/path/daemon context, data lifecycle | `down -v` hoặc `prune` |
| Image ID khác registry digest | Image config hash vs manifest/index digest | So hai chuỗi rồi kết luận image giả |
| Một platform không chạy | OCI index/per-platform manifest, node architecture | Chỉ lưu manifest của amd64 |
| Registry mirror có image nhưng không có attestation | Referrers/signatures/replication policy | Mặc nhiên tin mirror tương đương |
| Evidence chứa credential | Log access audit, secret rotation, redaction | Gửi thêm bản full log vào chat công khai |
| Rollback “xong” nhưng 5xx chưa giảm | Health, user-facing tests, metrics, DB dependencies | Đóng incident chỉ vì CLI exit code 0 |

## 34. Checklist cho một pipeline có thể rollback

### 34.1. Trước khi release

- [ ] Source commit/Dockerfile/lockfiles/base digest có thể truy cứu.
- [ ] Buildx builder/platform và CI run identity được ghi.
- [ ] Test gates áp dụng lên **final image digest**, không chỉ tag.
- [ ] Image đã push có registry manifest/index digest chính xác.
- [ ] Multi-platform platforms và per-platform artifacts đã được kiểm tra.
- [ ] SBOM/provenance/scan/attestation gắn đúng subject.
- [ ] Signature và trust policy đã được verify bởi deployment gate.
- [ ] Release manifest bất biến đã có evidence links, không chứa secrets.
- [ ] Registry retention bảo vệ current và previous known-good digests.
- [ ] Quyền pull trên nodes/regions/backup registry đã được kiểm tra.
- [ ] Deployment config/secret refs/schema version được version hóa.
- [ ] Database migration có backwards-compatibility hoặc recovery plan.
- [ ] RPO/RTO, backup, restore test và rollback window đã được chốt.
- [ ] Release approval/owner và change window hợp lệ.

### 34.2. Khi triển khai

- [ ] Đúng Docker context/Compose project/Swarm manager.
- [ ] Deployment dùng **approved immutable image ref**.
- [ ] Actual container/service image đã được kiểm tra sau rollout.
- [ ] Volumes/mounts/network/limits/secrets đúng với release spec.
- [ ] User-facing smoke test, readiness, lỗi và latency đạt.
- [ ] Deployment record lưu previous/current release và runtime IDs.
- [ ] Monitoring có release ID trong metrics/logs/traces để so thời gian.
- [ ] Canary/rollback thresholds và owner phản hồi khi lỗi xuất hiện.

### 34.3. Sau release và định kỳ

- [ ] Evidence có retention dài ít nhất theo nhu cầu audit/rollback.
- [ ] CI artifact auto-expiry không xóa record duy nhất của production.
- [ ] OCI image digest cũ thực sự còn pull được.
- [ ] SBOM/provenance/signatures vẫn verify được sau GC/replication.
- [ ] Secret/key rotation không làm mất quyền verify/pull releases cũ.
- [ ] DB backup phục hồi thử được, đáp ứng RPO/RTO đã cam kết.
- [ ] Đã thử rollback trên staging/sandbox với schema/data tương thích.
- [ ] Không có dữ liệu nhạy cảm trong logs/release manifest công khai.
- [ ] Khi kết thúc rollback window, xóa có phê duyệt và lưu audit trail.

## 35. Câu hỏi và bài tập tự kiểm tra

**Bài 1 — Tag và digest.** CI xây image A với tag `api:latest`, sau đó pipeline khác ghi đè tag. Vì sao không thể dùng mỗi tên `latest` để biết artifact production từng chạy? Hai thông tin nào cần giữ từ lúc push?

**Bài 2 — Git SHA.** Hai lần `docker build` từ cùng commit tạo image digests khác nhau. Nêu ít nhất bốn nguyên nhân khả dĩ và cách giảm biến động.

**Bài 3 — Image ID.** `docker image inspect .Id` là một hash, trong khi `docker buildx imagetools inspect` trả index digest khác. Đây có nhất thiết là sai artifact không? Giải thích.

**Bài 4 — Multi-platform.** Service chạy trên nodes amd64 và arm64. Release manifest chỉ lưu per-platform digest amd64. Rủi ro khi rollback sang arm64 là gì?

**Bài 5 — Evidence.** Một pipeline lưu test report thành công nhưng không gắn report với image digest. Vì sao điều đó chưa chứng minh image production đã được kiểm thử?

**Bài 6 — Build once.** Staging build image từ commit X, prod build lại X. Việc dùng cùng commit có tương đương promotion cùng digest không?

**Bài 7 — SBOM.** Một vulnerability mới xuất hiện ba tuần sau phát hành. Vì sao cần SBOM/scan và có thể cần quét lại image cũ?

**Bài 8 — Provenance.** Vì sao `--provenance=mode=max` có thể làm lộ thông tin nếu pipeline dùng `--build-arg TOKEN=...`? Cách xử lý đúng?

**Bài 9 — Signature.** Nếu signature object tồn tại, đã đủ kết luận image đáng tin chưa? Nêu các điều kiện verification cần thiết.

**Bài 10 — Registry retention.** Digest release cũ vẫn được ghi trong manifest nhưng registry trả `manifest unknown`. Có thể làm gì để tránh điều này và phục hồi khi sự cố đã xảy ra?

**Bài 11 — CI retention.** CI artifacts có mặc định xóa sau một khoảng thời gian, trong khi app cần rollback sau sáu tháng. Thiết kế lưu trữ nào cần có?

**Bài 12 — Compose.** Thay `API_IMAGE` sang digest cũ rồi chạy `docker compose restart`. Vì sao image của container có thể không đổi?

**Bài 13 — Swarm.** Lệnh `docker service rollback` hoàn nguyên service về trạng thái nào? Vì sao trạng thái đó không nhất thiết là release production an toàn nhất?

**Bài 14 — Database.** Release mới xóa cột schema cũ. Quay image cũ có đủ không? Khi nào nên ưu tiên forward-fix?

**Bài 15 — Volumes.** Một operator đề nghị `docker compose down -v` trước rollback để “xóa trạng thái lỗi”. Vì sao nguy hiểm?

**Bài 16 — Secret rotation.** Image cũ đã được approve nhưng secret của release cũ bị thu hồi vì lộ lọt. Có thể phục hồi secret đó không? Hướng an toàn hơn là gì?

**Bài 17 — Evidence security.** Một file `docker inspect` đầy đủ được upload vào issue công khai. Những loại thông tin nào có thể bị lộ?

**Bài 18 — Lab archive.** Trong lab, `sha256sum ci-artifact-lab-v1.tar` khác local image ID. Điều này có chứng minh file image hỏng không? Giải thích.

**Bài 19 — Rollback decision.** Previous release pass functional tests nhưng hiện bị đánh dấu vulnerability critical. Ai cần tham gia quyết định và bằng chứng nào cần dùng?

**Bài 20 — Incident report.** Hãy thiết kế tối thiểu 12 trường cho deployment/rollback record để người trực sau có thể kiểm chứng chính xác artifact, môi trường, tác động và dữ liệu.

### Đáp án định hướng

1. Tag là alias có thể di chuyển. Giữ full registry repository + digest/index và liên kết CI run/release manifest (cùng platform nếu cần).
2. Base tag drift, dependencies không khóa, timestamp/locale, architecture/toolchain khác, network inputs, BuildKit options; pin inputs, kiểm soát toolchain và ghi digest cuối.
3. Không. Image ID thường là config hash; registry digest là manifest/index hash. Cần kiểm chứng manifest/platform/image config có quan hệ hợp lệ.
4. Không có bằng chứng per-platform arm64 đúng release; image có thể không chạy hoặc chạy qua emulation không mong muốn. Giữ index digest và platform manifests.
5. Test có thể chạy artifact khác, source trước build cuối hoặc tag đã trôi. Gắn test subject digest và verify trước promotion.
6. Không. Cùng commit chưa bảo đảm artifact byte-identical. Build một lần và promote same digest.
7. CVE knowledge thay đổi theo thời gian; SBOM gắn digest giúp xác định ảnh hưởng, scan lại với DB mới.
8. Max provenance có thể chứa build argument values. Dùng BuildKit secrets/SSH mount, không truyền credential bằng args, chọn chế độ evidence theo policy.
9. Chưa. Verify subject digest, signer identity, issuer/key, workflow/repository và trust policy/revocation state.
10. Bảo vệ registry retention/immutability và kiểm tra pull định kỳ; khi mất thử backup/mirror có verify hoặc forward-fix, không giả mạo digest.
11. Lưu release manifest/CI evidence dài hạn ở protected versioned store, giữ OCI digests trong registry/mirror độc lập CI ephemeral retention.
12. `restart` không recreate container với image/config mới; dùng `pull`/`up` theo change plan, xác minh runtime.
13. Previous service specification theo update history gần nhất, có thể không là known-good; dựa release manifest và kiểm chứng.
14. Không nếu schema không tương thích. Dùng expand/contract hoặc forward-fix/data restore plan tùy RPO, migration và writes mới.
15. `down -v` có thể xóa named/anonymous volumes; rollback image phải bảo vệ persistent data.
16. Không tự khôi phục revoked credential; dùng cơ chế auth/secret mới hoặc adapter/forward-fix theo security approval.
17. Environment secrets, command args, mounts/paths, network topology, image metadata, endpoint/hostname.
18. Không. Tar checksum, local image config ID và registry manifest digest là các đối tượng khác nhau; dùng checksum để xác minh cùng archive bytes.
19. Security/SRE/incident/business owner; exploitability, user impact, scan findings, compensating controls và phương án thay thế.
20. Release ID, image repository/index/platform digest, source SHA, CI run, tests/scan/attest verification, environment, actor/approval, timestamp, desired/actual config, previous release, DB schema/backup, user impact, smoke/SLO và rollback reason.

## Tài liệu tham khảo

- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): cơ chế provenance và SBOM gắn image.
- [Docker Docs – SLSA provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): thông tin build, `mode=min`/`max` và rủi ro build arguments.
- [Docker Docs – SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): tạo và kiểm chứng SBOM.
- [Docker CLI – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--metadata-file`, `--push`, `--provenance`, `--sbom`.
- [Docker CLI – docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): xem index/manifests và digests.
- [Docker Docs – Docker image digests](https://docs.docker.com/reference/cli/docker/image/ls/): image references và `--digests`.
- [Docker Docs – Build with GitHub Actions](https://docs.docker.com/build/ci/github-actions/): Buildx, Git context/Path context và Docker actions.
- [GitHub – docker/build-push-action](https://github.com/docker/build-push-action): inputs/outputs và workflow build/push.
- [GitHub – actions/upload-artifact](https://github.com/actions/upload-artifact): CI artifact retention và upload semantics.
- [GitHub Docs – Manage Actions retention](https://docs.github.com/en/organizations/managing-organization-settings/configuring-the-retention-period-for-github-actions-artifacts-and-logs-in-your-organization): organization-level retention policies.
- [GitHub Docs – Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations): provenance, identity và artifact verification.
- [Docker CLI – docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): reconcile/recreate service containers.
- [Docker CLI – docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/): khôi phục previous service spec trong Swarm.
- [Docker CLI – docker service update](https://docs.docker.com/reference/cli/docker/service/update/): đổi image, update/rollback policies.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): persistent data khác image artifact.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifest, index, image configuration.
- [SLSA](https://slsa.dev/): framework provenance và software supply-chain security.

## Kết luận

**Khả năng truy vết và rollback Docker được quyết định từ lúc CI tạo artifact, không phải từ lúc production lỗi.** Một pipeline đáng tin phải biết **source nào, builder nào, image digest nào, platform nào, tests/scan/SBOM/provenance/signature nào, ai phê duyệt và production thực sự đã chạy gì**. Tag là công cụ đặt tên tiện lợi, nhưng **registry digest** mới là định danh nội dung phù hợp cho promotion và rollback có thể kiểm chứng.

Giữ artifact chưa đủ: registry phải còn image/manifests/layers, CI evidence phải vượt qua thời hạn auto-delete nếu release còn được hỗ trợ, attestation phải còn verify được, deployment config và migration state phải được ghi lại. `docker save` hay CI cache không tự thay một hệ thống registry + evidence + backup hoàn chỉnh.

Đối với sự cố, hãy bảo toàn evidence, đánh giá **functional và security rollback eligibility**, xác nhận data/schema compatibility, triển khai lại **same approved digest**, rồi đo user-facing health, SLO và dữ liệu. Luôn có phương án forward-fix hoặc khôi phục backup khi rollback image không thể sửa một thay đổi stateful. Thiết kế như vậy biến rollback từ thao tác may rủi thành quy trình phát hành có trách nhiệm, đo được và có thể kiểm toán.

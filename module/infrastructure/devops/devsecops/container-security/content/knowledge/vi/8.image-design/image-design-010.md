# Ghi nhận nguồn gốc, chủ sở hữu và mục đích sử dụng image

> **Bối cảnh:** Bài thuộc chương **Thiết kế image** trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, nơi người học thực hành bảo mật container từ build image, quét CVE, SBOM, registry đến quyền Linux, secrets, Kubernetes, giám sát runtime và ứng phó sự cố. Trọng tâm là **mỗi image phải có danh tính rõ, nguồn gốc có thể truy vết, chủ sở hữu có thể liên hệ và mục đích sử dụng được phê duyệt**.

Image có thể được build từ source sạch, scan không có lỗ hổng nghiêm trọng và chạy non-root, nhưng tổ chức vẫn gặp rủi ro nếu không biết ai chịu trách nhiệm vá, CI nào đã build, ai được phép ký hoặc image đang chạy ở những cluster nào. Vì vậy, **thiết kế image** bao gồm cả thiết kế dữ liệu quản trị theo vòng đời của artifact.

**Điểm quan trọng:** Metadata có thể do bất cứ builder nào tự ghi. Nhãn `org.opencontainers.image.source` không tự chứng minh image thực sự được build từ repository được nêu; cần đối chiếu digest, provenance, chữ ký, identity của builder, catalog và dữ liệu runtime.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **origin**, **provenance**, **owner**, **intended use** và **artifact identity**.
2. Thiết kế record theo dõi source commit, base image, pipeline/build run, digest, SBOM, signer, owner và nơi sử dụng.
3. Gắn OCI labels/annotations đúng loại dữ liệu, không làm lộ secrets.
4. Giải thích tag, config digest, platform manifest digest và OCI index digest.
5. Phân vai product owner, technical maintainer, pipeline/registry team, security approver và runtime operator.
6. Chuyển mục đích sử dụng thành điều kiện có thể kiểm tra ở CI, registry, admission và runtime.
7. Phân tích sự cố tag bị thay hoặc image bị đưa lên production không rõ nguồn gốc.

## 2. Tình huống mở đầu: tag giống nhau nhưng image khác nhau

Registry giả định có:

~~~text
registry.example.invalid/team/orders-api:prod
registry.example.invalid/team/orders-api:release-2026-12
registry.example.invalid/team/orders-api@sha256:<digest-thuc-te>
~~~

Đội Security báo `:prod` đã được quét tuần trước, nhưng một Pod mới chạy hành vi lạ. Điều phải kiểm chứng: tag có bị trỏ sang digest mới không? Scan gắn digest nào? Label `source` có đúng với CI run không? Ai có quyền push hoặc retag? Artifact được phê duyệt làm **runtime production** hay chỉ là **builder/test image**?

Mục tiêu không phải “thêm một email vào LABEL”, mà là trả lời có bằng chứng: *Đây là artifact nào? Do ai và từ nguồn nào tạo? Có được phép triển khai tại đây không? Ai chịu trách nhiệm khi xảy ra sự cố?*

## 3. Những thuật ngữ không được đánh đồng

| Khái niệm | Câu hỏi | Ví dụ | Không đồng nghĩa |
|---|---|---|---|
| **Nguồn gốc** | Thành phần đến từ đâu? | VCS repo, commit, base publisher, language packages | Nhãn nguồn tự khai |
| **Build provenance** | Artifact được tạo như thế nào, bởi ai? | Builder identity, CI run, recipe, materials | Một SHA dán trong Dockerfile |
| **Artifact identity** | Đối tượng cụ thể nào? | Digest của OCI index/manifest | Tag mutable |
| **Ownership** | Ai có quyền và nghĩa vụ vá, duyệt, thu hồi? | Technical/product owner, on-call | Người push image cuối |
| **Intended use** | Image được phép dùng vào việc gì? | Runtime API trên production, non-root | Image có thể khởi chạy kỹ thuật |
| **Verification evidence** | Bằng chứng và kết quả chính sách gì? | Chữ ký hợp lệ, SBOM, provenance subject đúng | Chỉ có file signature |

### 3.1. Nguồn gốc là đồ thị

~~~mermaid
flowchart TD
    S["Source repo + revision"] --> B["Protected CI workflow"]
    I["Base image theo digest"] --> M["Build materials"]
    L["Dependencies + lockfile"] --> M
    T["Toolchain/builder"] --> B
    M --> B
    B --> D["OCI image index/manifest digest"]
    D --> R["Registry"]
    D --> P["Provenance attestation"]
    D --> Q["SBOM + scan"]
    D --> K["Signature"]
    R --> W["Deployment / workload"]
    W --> X["Observed runtime imageID"]
    P --> V["Trust/policy verification"]
    Q --> V
    K --> V
    X --> V
~~~

Một image có thể được tạo bởi CI service account, ký bởi identity của release workflow, sở hữu bởi đội sản phẩm, phê duyệt bởi Security và vận hành bởi SRE. **Năm danh tính này có thể khác nhau**. Phải kiểm chứng từng mối nối trong đồ thị bằng digest và dữ liệu từ hệ thống có thể tin cậy.

## 4. Danh tính theo digest, không theo tên

### 4.1. Tag có thể đổi

`orders-api:prod` và `orders-api:v2.4.0` là các tên tham chiếu. Tùy quyền registry, người dùng có thể cập nhật tag trỏ đến manifest/index khác. Tag immutability hữu ích để giảm retag ngoài ý muốn, nhưng **không xác nhận builder hoặc source code an toàn**.

### 4.2. Những digest cần phân biệt

| Đối tượng | Vai trò | Cảnh báo |
|---|---|---|
| **OCI index digest** | Index nhiều nền tảng | Không tự là config digest |
| **Manifest digest** | Manifest của platform như `linux/amd64` | Có thể khác manifest arm64 |
| **Config digest** | Metadata và cấu hình image | Thường được `docker image inspect .Id` hiển thị |
| **Layer digest** | Blob filesystem | Không là release identity |
| **Attestation/SBOM subject digest** | Image mà bằng chứng nhắc đến | Phải trùng loại subject thích hợp |

~~~text
OCI index:             sha256:<INDEX>
linux/amd64 manifest:  sha256:<AMD64>
linux/arm64 manifest:  sha256:<ARM64>
amd64 config digest:   sha256:<CONFIG>
~~~

Các digest trên là placeholder, không phải hash hợp lệ. Một node amd64 có thể báo imageID tham chiếu manifest amd64 trong khi release record lưu index digest. **Hai chuỗi khác nhau chưa đủ kết luận sai**; cần xác minh index chứa descriptor của manifest ấy.

### 4.3. Source commit không xác định duy nhất image

Cùng code commit vẫn có thể tạo digest khác do base tag, package versions, build timestamp, compile flags, toolchain, kiến trúc và metadata. Vì vậy cần lưu **source revision + build recipe/materials + output digest**.

### 4.4. Chuyển registry

Nếu mirror giữ nguyên bytes manifest/index, digest đối tượng đó có thể không đổi. Nếu đổi format, annotation, compression hoặc cách tổ chức manifests, digest có thể đổi. Cần ghi **source registry/digest → target registry/digest** và xác minh lại chứng cứ ký/provenance liên quan. Không mặc định ảnh mirror từ nguồn công cộng trở nên tin cậy chỉ vì được chuyển vào registry nội bộ.

## 5. Hồ sơ kiểm kê image: trường cần và nguồn bằng chứng

| Nhóm | Trường | Ví dụ | Nguồn ưu tiên |
|---|---|---|---|
| Identity | Registry/repository | `registry.example.invalid/team/orders-api` | Registry/catalog |
| Identity | Index/manifest digest, media type | `sha256:<digest>` | OCI descriptors |
| Identity | Platform(s) | `linux/amd64`, `linux/arm64` | Image index |
| Release | Version, tag, release ID | `2.4.0`, `rel-241` | CI/release |
| Source | Repo, commit, protected ref | URL + full SHA | VCS/provenance |
| Build | Workflow/run ID, builder identity | `ci/release.yml`, `run-10425` | CI audit |
| Materials | Base digest, package sources | Upstream artifacts | Build provenance/lockfile |
| Verification | Signature, signer, trust policy | PASS/FAIL/UNKNOWN | Independent verifier |
| SBOM | Reference, format, subject | SPDX/CycloneDX | Attestation/artifact |
| Risk | CVE results, VEX/exception, scan time | Report/ticket | Scanner and risk system |
| Ownership | Business/product owner | `orders-product` | Service catalog |
| Ownership | Technical maintainer/on-call | `orders-platform` | Team directory |
| Ownership | CI/security/registry owners | Responsibility matrix | RACI |
| Intended use | Image role | `runtime-api`, `builder-only` | Approval/policy |
| Intended use | Allowed environment/platform | Production amd64/arm64 | Release policy |
| Intended use | Required/forbidden runtime controls | Non-root, no privileged | Threat model |
| Lifecycle | Supported/EOL/patch SLA | Service policy | Vendor and owner |
| Deployment | Cluster/namespace/workload | Observed imageID | Runtime inventory |
| Retention | Approved/quarantine/retired | State + reason | Registry governance |

**Không bắt mọi trường nằm trong Dockerfile.** Những dữ liệu thay đổi theo thời gian như owner/on-call, nơi deploy, exception hoặc CVE status nên được quản lý ở catalog và báo cáo có audit; thông tin mô tả ổn định, không nhạy cảm có thể đưa vào OCI metadata.

### 5.1. Record minh họa (không phải manifest áp dụng trực tiếp)

~~~yaml
artifact:
  repository: registry.example.invalid/team/orders-api
  indexDigest: "sha256:<index-digest>"
  manifests:
    linux/amd64: "sha256:<amd64-digest>"
    linux/arm64: "sha256:<arm64-digest>"
  releaseVersion: "2.4.0"
source:
  repository: https://git.example.invalid/team/orders-api
  revision: "<source-commit>"
  approvedRef: refs/tags/v2.4.0
build:
  workflow: ci/release.yml
  runId: run-10425
  builderIdentity: trusted-ci-builder
  provenanceReference: "artifact://provenance/10425"
ownership:
  productTeam: orders-product
  technicalTeam: orders-platform
  securityApprover: appsec
  onCallRoute: "catalog://orders-api"
intendedUse:
  role: runtime-application
  environments: [staging, production]
  platforms: [linux/amd64, linux/arm64]
  forbidden: [privileged-pod, host-runtime-socket]
  requirements:
    nonRoot: true
    readonlyRootfs: true
evidence:
  sbomReference: "artifact://sbom/10425"
  trustPolicy: approved-builder-and-source
  verifiedAt: "<timestamp>"
lifecycle:
  state: approved
  patchSla: "<policy>"
  reviewedAt: "<date>"
~~~

Các hostname, URI và digest là placeholder. **Catalog đầy đủ không đủ bảo đảm đúng** nếu các trường đều do người push image tự khai và chưa đối chiếu hệ thống phát hành.

### 5.2. Những trường cần validation

Không được tự coi là “production approved” khi thiếu digest, owner hoạt động, intended use, source/build identity được kiểm chứng hoặc chứng cứ theo trust policy. Có thể dùng trạng thái `pending` hoặc `unknown` và theo dõi người chịu trách nhiệm xử lý thay vì tự điền giả.

## 6. Xác định chủ sở hữu và chuyển giao trách nhiệm

### 6.1. Người tạo khác người chịu trách nhiệm

`org.opencontainers.image.authors` ghi người/nhóm liên quan việc tạo image, **không nhất thiết** là product owner, technical maintainer hoặc đầu mối khẩn cấp hiện tại. Một CI bot có thể push image mà không được quyền quyết định vá hay rollback.

### 6.2. RACI mẫu

| Hoạt động | Product owner | Maintainer | CI/Platform | Security | SRE |
|---|---|---|---|---|---|
| Chọn mục đích image | **A** | R | C | C | C |
| Vá ứng dụng/dependency | C | **A/R** | C | C | I |
| Bảo vệ CI/registry/provenance | I | C | **A/R** | C | C |
| Trust/admission policy | C | C | R | **A** | C |
| Phát hành/promotion | C | **A** | R | C | R |
| Vận hành, rollback | I | C | C | C | **A/R** |
| Ngừng hỗ trợ/retire | **A** | R | C | C | R |

`R`: Responsible (thực hiện); `A`: Accountable (chịu trách nhiệm quyết định); `C`: Consulted; `I`: Informed. Bảng chỉ minh họa và phải được gán vào tổ chức thật, **mỗi quyết định quan trọng có một người/nhóm Accountable**.

### 6.3. Khi team đổi tên hoặc chuyển người

Cần cập nhật service catalog, on-call, quyền VCS/CI/registry, signer identities, exceptions, CVE tickets và danh sách digest đang chạy. **Không sửa lại image cũ để thay label owner**: thay nội dung có thể tạo digest mới và làm chữ ký cũ không còn áp dụng. Owner hiện tại thuộc catalog có lịch sử; image mới có thể ghi metadata mới.

## 7. Mục đích sử dụng phải cụ thể và có thể cưỡng chế

| Loại image | Mục đích chính | Không nên dùng như |
|---|---|---|
| **Builder/toolchain** | Compile, package, test trong CI | Runtime production nếu không được phê duyệt |
| **Runtime application** | Chạy service API/worker | Base build hoặc debug image tổng quát |
| **Runtime base** | Nền của Dockerfile | Ứng dụng triển khai độc lập |
| **Debug image** | Điều tra theo RBAC, staging/lab | Pod production đặc quyền thường trực |
| **Test fixture** | Mock/integration/load testing | Service xử lý dữ liệu thật |
| **Node/security agent** | Chạy trên node pool đặc thù | Ứng dụng public tùy ý |
| **Vendor image** | Chức năng có license/support | Mirror/deploy ngoài phạm vi cho phép |

### 7.1. Ví dụ intended-use statement

> `orders-api` là **runtime image** cho service đơn hàng trên staging/production, chỉ hỗ trợ `linux/amd64` và `linux/arm64` đã kiểm thử. Container phải non-root, không privileged, không mount host runtime socket, chỉ sử dụng secret/network được duyệt. Release phải có digest, chữ ký/provenance/SBOM hợp lệ theo chính sách. Không dùng làm builder hoặc debug tools.

Một label `purpose=production` là **mô tả**, không phải quyền truy cập. Muốn thực thi cần CI gate, registry permissions, Kubernetes admission và runtime inventory. Image debug có shell/network tools có thể *chạy* production về kỹ thuật nhưng không có nghĩa được *phép* chạy.

## 8. OCI labels/annotations cho thông tin không nhạy cảm

### 8.1. Các khóa phổ biến

| OCI key `org.opencontainers.image.*` | Mô tả | Lưu ý |
|---|---|---|
| `title` | Tên artifact | Không thay catalog |
| `description` | Mô tả | Tránh dữ liệu nhạy cảm |
| `version` | Phiên bản ứng dụng | Không phải digest |
| `created` | Thời điểm tạo | Claim, cần đối chiếu CI |
| `source` | Repository URL | Không chứng minh origin |
| `revision` | Source commit | Cần đối chiếu provenance |
| `authors` | Người/nhóm tạo | Không thay on-call |
| `vendor` | Nhà cung cấp | Cần xác minh publisher |
| `licenses` | License | Không thay license review |
| `documentation`, `url` | Tài liệu/website | Không chứa credential |
| `base.name`, `base.digest` | Base image tham khảo | Đối chiếu build materials |

OCI annotations có thể nằm ở manifest/index/descriptors, trong khi Dockerfile `LABEL` tạo **image configuration labels**. Dù dùng khóa giống nhau, `docker image inspect .Config.Labels` không tự hiển thị mọi annotation trên image index.

### 8.2. Dockerfile minh họa

~~~dockerfile
# syntax=docker/dockerfile:1
# Production thay base bằng phiên bản/digest được phê duyệt.
FROM gcr.io/distroless/static-debian12:nonroot

ARG BUILD_DATE
ARG SOURCE_REVISION
ARG APP_VERSION
LABEL org.opencontainers.image.title="orders-api" \
      org.opencontainers.image.description="Orders API runtime" \
      org.opencontainers.image.source="https://git.example.invalid/team/orders-api" \
      org.opencontainers.image.vendor="Example Engineering" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${SOURCE_REVISION}" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.documentation="https://docs.example.invalid/orders-api"

COPY --chown=0:0 ./dist/orders-api /orders-api
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/orders-api"]
~~~

Các biểu thức `${APP_VERSION}`, `${SOURCE_REVISION}`, `${BUILD_DATE}` tham chiếu giá trị ba `ARG` do pipeline cung cấp khi build; ví dụ ở mục 12.2 minh họa cách truyền chúng từ CI. Pipeline phải lấy commit/release/time từ nguồn đáng tin và kiểm tra đầu vào; không coi giá trị `ARG` là chứng cứ xác thực. Phải có build stage tạo `dist/orders-api`, đúng platform/runtime/CA/TLS và license thật. Không ghi token vào `ARG`, `ENV` hoặc label.

### 8.3. Vì sao label chưa đủ làm bằng chứng?

~~~dockerfile
LABEL org.opencontainers.image.source="https://git.example.invalid/team/trusted" \
      org.opencontainers.image.revision="deadbeef" \
      org.opencontainers.image.authors="Trusted Team"
~~~

Bất kỳ người nào có quyền build image đều có thể đặt claim đó. Chỉ khi **provenance có subject digest đúng, được ký bằng identity tin cậy và trỏ tới source/workflow được phê duyệt**, tổ chức mới có cơ sở xác minh thực sự.

**Không đưa vào image metadata:** API token, private key, registry password, URL có credential/query token, dữ liệu cá nhân hoặc hạ tầng nội bộ nhạy cảm. Metadata có thể đọc được bởi người có quyền pull image, thậm chí công khai nếu registry public.

## 9. Kiểm tra metadata bằng lệnh chỉ đọc

Với image đã tồn tại trong engine hoặc registry mà người học có quyền truy vấn:

~~~bash
# Thay <image-ref> bằng reference thật đã duyệt.
docker image inspect <image-ref> \
  --format 'ID={{.Id}} OS={{.Os}} Arch={{.Architecture}}'
docker image inspect <image-ref> \
  --format '{{json .Config.Labels}}'
docker image inspect <image-ref> \
  --format '{{json .RepoDigests}}'

# Có thể truy vấn registry; cần quyền và buildx hỗ trợ.
docker buildx imagetools inspect <image-ref>
~~~

- `.Id` thường là config digest, không đồng nhất OCI index digest.
- `RepoDigests` có thể trống hoặc không đầy đủ tùy cách image được build/import/pull.
- `Config.Labels` là metadata do builder tự khai.
- `imagetools inspect` giúp xem manifest/index/platform descriptors nhưng khả năng xuất dữ liệu phụ thuộc tool/version.
- Hãy phân loại/ẩn hostname nội bộ nếu phải chia sẻ output.

### 9.1. Metadata sống ở nhiều hệ thống

| Hệ thống | Giá trị | Hạn chế |
|---|---|---|
| Config labels/index annotations | Gắn nội dung artifact | Self-declared, phụ thuộc format |
| Registry tags/description | Dễ tìm, dễ phát hành | Mutable và cần IAM/audit |
| Build provenance | Builder, source, materials | Phải verify identity/subject |
| SBOM, scanner/VEX | Thành phần và rủi ro theo thời điểm | Coverage có giới hạn |
| Service catalog | Owner, intended use, approval | Cần cập nhật theo tổ chức |
| Runtime inventory | Workload đang dùng digest nào | Không thay chứng cứ nguồn |

## 10. Build provenance và trust policy

Provenance thường mô tả **subject digest**, builder identity, build definition/recipe, source materials (repo/commit/base), invocation không lộ secret và run metadata. Các mô hình như **SLSA provenance** và **in-toto attestations** có cấu trúc/độ đảm bảo theo phiên bản; không coi một file JSON tự đặt tên là “đạt SLSA”.

~~~mermaid
flowchart LR
    S["Protected source/ref"] --> B["Trusted CI builder"]
    B --> D["Image digest"]
    B --> P["Provenance attestation"]
    D --> V{"Verifier: signature + identity + subject + policy"}
    P --> V
    V -->|"PASS"| R["Release/admission"]
    V -->|"FAIL"| Q["Block/quarantine"]
~~~

### 10.1. Kiểm chứng gì?

1. Attestation subject khớp digest nào: index hay platform manifest?
2. Builder/signer identity được tổ chức chấp nhận không?
3. Source repository, protected branch/tag, commit và workflow có đúng không?
4. Base/dependency materials có được ghi và đối chiếu?
5. Ai có quyền sửa workflow, runner hoặc cấp phát signing credential?
6. Có cơ chế rotate/thu hồi khóa hoặc identity và quản lý timestamp/chứng cứ không?
7. Bằng chứng còn truy xuất được sau registry migration hoặc tag deletion không?

**Chữ ký hợp lệ không bảo đảm provenance đúng** nếu builder bị xâm phạm hoặc được phép build từ nguồn không đáng tin. Độ tin cậy cần xét cả chính sách nguồn, builder isolation và quyền CI.

## 11. Chữ ký, SBOM và scan bổ sung nhau

| Bằng chứng | Trả lời | Không tự khẳng định |
|---|---|---|
| Chữ ký | Danh tính/key đã ký digest | Code an toàn hoặc signer được phép |
| Provenance | Claim về builder, source, inputs | Builder trung thực nếu không đáng tin |
| SBOM | Thành phần được nhận diện | Không còn component bị bỏ sót |
| CVE scan/VEX | Lỗ hổng/ảnh hưởng theo lúc đánh giá | Vẫn đúng sau advisory mới |
| Runtime imageID | Image runtime báo đang chạy | Nguồn gốc image đáng tin |

Khi dùng Sigstore/cosign hoặc công cụ tương đương, verify phải xét **cryptographic validity, signer identity hoặc key/certificate issuer, subject digest và trust policy**, không chỉ kiểm tra “có chữ ký”. SBOM SPDX/CycloneDX phải gắn đúng digest và platform; một static binary hoặc thư viện được copy thủ công có thể bị công cụ bỏ sót.

**CVE scan là kết quả theo thời điểm**. Image không đổi nhưng advisory database mới có thể khiến trạng thái rủi ro thay đổi. Phải theo dõi digest, triage theo thực tế, giao owner và deadline; không xóa package metadata chỉ để báo cáo hiển thị ít CVE.

## 12. Workflow CI/CD: ghi nguồn gốc ở đúng thời điểm

### 12.1. Bằng chứng theo từng bước

| Bước | Hành động | Bằng chứng cần lưu |
|---|---|---|
| Source review | Phê duyệt commit/ref, dependencies và Dockerfile | Repository, revision, protected ref, reviewer |
| Build | Chọn base digest, toolchain và platform | Builder identity, CI run, recipe, materials |
| Package | Tạo OCI manifest/index | Registry và digest theo đúng loại object |
| Analyze | Tạo SBOM, scan CVE/secret/license | Tool/version, subject digest, report timestamp |
| Sign/attest | Ký artifact và công bố provenance | Signer identity, trust chain, subject |
| Publish | Push image vào repository được phép | Registry event, quyền push, release record |
| Promote | Chuyển staging → production | Approval, source/target digest nếu mirror |
| Deploy | Admission verify, tạo Pod | Pod spec, imageID thực tế, environment |
| Operate | Re-scan, theo dõi advisory và usage | Owner, CVE status, workload inventory |
| Retire | Xác minh không còn dùng, xử lý retention | State change, bằng chứng và approval |

~~~mermaid
flowchart TD
    A["Source commit đã review"] --> B["CI trusted builder"]
    B --> C["Image digest + SBOM + provenance"]
    C --> D["Sign/attest đúng subject"]
    D --> E{"Owner, source, builder đạt policy?"}
    E -->|"Không"| Q["Quarantine / review"]
    E -->|"Có"| F["Publish registry"]
    F --> G{"Scan/license/exception đạt?"}
    G -->|"Không"| H["Fix hoặc exception có hạn"]
    G -->|"Có"| I["Promote digest được duyệt"]
    I --> J{"Admission verify?"}
    J -->|"Không"| K["Block + báo owner"]
    J -->|"Có"| L["Deploy + ghi observed digest"]
    L --> M["Runtime monitoring / cập nhật"]
~~~

Đây là **sơ đồ tham khảo**, không buộc mọi CI phải chạy đúng một thứ tự công cụ. Có nơi ký image sau khi push, có nơi xuất SBOM/attestation như OCI referrer; quan trọng là **đúng subject digest, signer identity, nguồn materials và trust policy**.

### 12.2. Source revision phải đến từ workflow tin cậy

Ví dụ lệnh CI dùng Docker buildx (không chạy trực tiếp nếu chưa có quyền và registry phù hợp):

~~~bash
# Các biến CI ở đây phải do pipeline đã bảo vệ cung cấp;
# chỉ dùng giá trị không bí mật.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --build-arg SOURCE_REVISION="$CI_COMMIT_SHA" \
  --build-arg APP_VERSION="$RELEASE_VERSION" \
  --build-arg BUILD_DATE="$BUILD_TIMESTAMP_RFC3339" \
  --tag registry.example.invalid/team/orders-api:"$RELEASE_VERSION" \
  --push .
~~~

**Phải bổ sung trước production:**

1. Builder có quyền push phù hợp, chạy trong trust boundary đã duyệt.
2. Pin base image digest và quản lý dependencies bằng lockfiles.
3. Không đưa CI token vào `--build-arg`, `LABEL` hoặc build logs.
4. Ghi **digest thật** sau build, không chỉ tag.
5. Phát SBOM/provenance/signature theo cơ chế builder/registry hỗ trợ, verify đúng subject.
6. Kiểm tra multi-platform manifests, integration tests và vulnerability policy.
7. Không cho PR không tin cậy chạy release job với quyền ký/push production.

Các tham số `--provenance` và `--sbom` có cú pháp/khả năng theo Docker Buildx/BuildKit version; **không suy đoán** một pipeline mặc định xuất đủ chứng cứ mà không kiểm tra output.

### 12.3. Ví dụ release record

~~~text
Release ID:             rel-241
Source repository:      <repository-da-duyet>
Source revision:        <commit-da-review>
Workflow/build run:     <run-co-the-truy-xuat>
Builder identity:       <CI identity-duoc-tin>
OCI index digest:       sha256:<index-digest>
Platform manifests:     amd64=sha256:<a>; arm64=sha256:<b>
SBOM/provenance refs:   <artifact references>
Signature verification: PASS theo policy <policy-version>
Business/technical owner: <owners>
Purpose:                production runtime API
Approval:               <identity-va-thoi-diem>
~~~

Record phải có audit, không chứa secret và tham chiếu các bằng chứng còn truy xuất được sau khi tag đổi. Giá trị `PASS` chỉ có ý nghĩa nếu biết **policy version, identity, subject và thời gian kiểm tra**.

## 13. Xác định image thực sự đang chạy trên Kubernetes

### 13.1. Requested image và observed image là hai góc nhìn

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: demo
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
      containers:
        - name: app
          image: registry.example.invalid/team/orders-api@sha256:<digest-da-duyet>
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

Đây là YAML **minh họa**, phải thay placeholder digest bằng digest hợp lệ. Workload production còn cần readiness/probes, resources, seccomp, secrets/volumes, network, storage và admission policy tùy ứng dụng.

Ba lớp cần đối chiếu:

1. `spec.containers[].image` là **yêu cầu** do người triển khai khai báo.
2. `status.containerStatuses[].imageID` là **thông tin runtime** về image đã sử dụng, format phụ thuộc CRI/runtime.
3. Registry/OCI release record chứa **index/manifest/platform digests** và chứng cứ provenance/SBOM/chữ ký.

Không dùng phép so chuỗi đơn giản để tuyên bố mismatch khi OCI index digest khác platform manifest digest hoặc runtime trình bày imageID theo format riêng. Cần chuẩn hóa loại digest và đối chiếu descriptor phù hợp.

### 13.2. Lệnh kiểm tra chỉ đọc

Trên cluster/namespace được cấp quyền:

~~~bash
kubectl get deployment orders-api -n demo -o yaml
kubectl get pods -n demo -l app=orders-api -o wide

# Thay orders-api-example bằng tên Pod thật.
kubectl get pod orders-api-example -n demo \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.image}{"\n"}{end}'

kubectl get pod orders-api-example -n demo \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.imageID}{"\n"}{end}'
~~~

Nếu Pod chưa chạy/đang pull image, các status fields có thể thiếu. Không quên xem `initContainers`, sidecars, ephemeral containers được thêm khi debug và các workload khác như Jobs/CronJobs/DaemonSets. Những image ấy cũng cần ownership/provenance phù hợp, không chỉ main container.

### 13.3. Admission kiểm tra tại những thời điểm cụ thể

Admission policy có thể kiểm tra khi tạo/cập nhật Pod theo kiến trúc triển khai. Nó **không tự quét lại mọi image liên tục** khi CVE database thay đổi. Nếu dùng tag mutable, nội dung tag có thể thay giữa các lần tạo Pod; phải có digest pinning, registry controls và runtime inventory để phát hiện drift.

**Cần kết hợp:** trust/admission trước khi deploy, runtime imageID trong lúc chạy, re-scan/advisory sau deploy và cơ chế phản ứng khi digest bị quarantine/deprecated.

## 14. Image bên thứ ba và base image: ai chịu trách nhiệm?

### 14.1. Câu hỏi đánh giá upstream

- Publisher/registry/repository thật có thuộc vendor không?
- Signer identity và provenance có đáng tin theo chính sách không?
- OS/runtime/platform có được vendor hỗ trợ đúng phiên bản không?
- Có security advisory, SBOM hoặc cách inventory độc lập và lịch vá không?
- License và quyền mirror/redistribute có phù hợp?
- Image yêu cầu host privileges, hostPath/socket, secret hoặc egress gì?
- Nếu vendor ngừng hỗ trợ, ai trong nội bộ chịu trách nhiệm thay thế?

**Một image vendor đã ký vẫn cần internal owner** và đánh giá mục đích chạy, quyền runtime và CVE.

### 14.2. Theo dõi base image tới downstream

~~~text
Base image digest X
  |
  +-- orders-api digest A    [production]
  +-- payments-worker B     [staging]
  +-- reporting-api C       [deprecated]
~~~

Khi base X có advisory, catalog/provenance cần tìm image phụ thuộc và owner của từng downstream. SBOM runtime cũng hỗ trợ tìm gói bị ảnh hưởng; mối quan hệ **build dependency** và **package hiện có trong final image** có thể khác nhau khi dùng multi-stage hoặc static linking.

### 14.3. Mirror không làm nguồn mất dấu

Nếu image public được mirror vào registry nội bộ, ghi upstream digest, target digest, phương thức copy, đối chiếu chữ ký/provenance/SBOM và nguồn advisory. Không thay giá trị publisher từ bên thứ ba thành tên nội bộ chỉ vì host registry đổi.

## 15. Threat model cho metadata và provenance

| Đường tấn công/sai sót | Dấu hiệu | Vì sao label chưa đủ | Kiểm soát |
|---|---|---|---|
| Image giả mạo source/revision | Label có URL hợp lệ nhưng attestation không khớp | Builder tự đặt label | Verify source/build identity/subject |
| Tag `prod` bị trỏ sang digest lạ | Registry event ngoài release | Tag là tham chiếu mutable | Immutable tags, IAM, digest pinning |
| CI workflow bị sửa | Signed provenance từ workflow bất thường | Signer có thể được cấp quyền quá rộng | Protected branch, workflow policy |
| Chữ ký bởi account ngoài allowlist | Signature valid nhưng signer lạ | Valid ≠ trusted | Identity allowlist, key rotation |
| SBOM thiếu binary/native libs | Scan báo ít CVE bất thường | Coverage không toàn diện | Independent inventory, scan coverage |
| Owner đã rời nhóm | Ticket CVE không người nhận | Author label không cập nhật | Catalog/on-call governance |
| Builder image dùng production | Runtime có compiler/tools ngoài nhu cầu | Purpose label không cưỡng chế | CI/release/admission policy |
| Registry mirror đổi digest | Verification fail sau copy | Subject gắn digest cũ | Source-target mapping và reverify |
| Source commit giữ nguyên, digest khác | Chưa pin base/deps | SHA không đủ materials | Lockfiles, pin base, provenance |
| Credential xuất hiện trong metadata | Token trong history/labels | Metadata đọc được | Secret mount, scanning, rotation |
| Scan cũ PASS, advisory mới | CVE được công bố sau release | Kết quả theo thời điểm | Rescan, patch SLA, runtime inventory |

**Tình huống đe dọa cụ thể:** Nếu actor có thể push tag `prod` nhưng không có identity của release builder, họ có thể push image mới với label `source` giống image thật. Admission chỉ kiểm tra tên/tag/label dễ bỏ lọt; admission kiểm tra digest, signer identity, provenance subject, source/workflow và intended use có cơ hội chặn tốt hơn.

## 16. Lifecycle: build hôm nay, vá và nghỉ hưu về sau

### 16.1. Artifact vẫn cần quản trị sau ngày phát hành

Image không đổi digest nhưng advisory hoặc CVE database có thể đổi; owner chuyển nhóm; intended use mở rộng; một cluster cũ vẫn chạy digest đã deprecated; registry garbage collection có thể phá rollback. Do đó catalog cần trạng thái và lịch sử như:

~~~text
candidate -> approved -> deprecated -> retired
                |
                +-> quarantined (khi có sự cố)
~~~

Chuyển trạng thái phải có người phê duyệt, lý do, thời điểm, phạm vi môi trường và cách xử lý workload đang sử dụng.

### 16.2. Playbook thay base image khi có CVE

1. Xác nhận advisory/package/version và ảnh hưởng theo vendor.
2. Từ provenance/SBOM tìm mọi digest downstream có thể liên quan.
3. Liên kết digest đến owner/on-call và runtime deployment.
4. Đánh giá exploitability/severity, ticket, deadline, exception có hạn.
5. Rebuild từ base/dependency đã vá bằng CI tin cậy → **digest mới**.
6. Tạo SBOM, provenance, signature/scan đúng artifact mới.
7. Kiểm thử staging/canary và admission, rollout digest mới.
8. Phát hiện Pod còn chạy digest cũ, có kế hoạch thay.
9. Retire/quarantine bản cũ theo retention và yêu cầu khôi phục.

**Không “vá” bằng cách sửa container đang chạy hoặc đặt label `patched=true`**: mọi thay đổi code/layers tạo artifact identity mới cần chứng cứ phù hợp.

### 16.3. Retention tránh hai thái cực

| Artifact | Chiến lược |
|---|---|
| Production digest đang sử dụng | Không xóa khi vẫn có workload tham chiếu |
| Release gần đây để rollback | Giữ theo SLO/retention có phê duyệt |
| Image có dấu hiệu độc hại | Quarantine, giữ chứng cứ điều tra theo policy |
| Preview/PR images | TTL ngắn, không dùng production, không chứa secrets |
| Base ảnh hưởng nhiều downstream | Giữ inventory liên kết và bản phục vụ điều tra |
| SBOM/signature/provenance | Retention đủ cho kiểm toán kể cả khi tag bị xóa |

Không chạy garbage collection xóa image chỉ dựa vào tuổi tag mà không đối chiếu nơi đang chạy và thời gian lưu bằng chứng.

## 17. Biến metadata thành kiểm soát có thể thực thi

### 17.1. Ba gate

| Gate | Ví dụ kiểm soát | Vai trò |
|---|---|---|
| CI/build | Chỉ source đã review, owner/purpose rõ, SBOM/provenance | Chặn image không đủ điều kiện phát hành |
| Registry/release | Chỉ release identity được push/promote, kiểm soát retag/delete | Chặn artifact thay ngoài quy trình |
| Admission/runtime | Verify digest/signature/provenance/purpose theo namespace | Chặn deployment trái chính sách; phát hiện drift |

### 17.2. Pseudocode chính sách (không phải YAML áp dụng)

~~~yaml
# Chỉ là mô tả ý tưởng, KHÔNG kubectl apply.
policy:
  imageReference: "pinned-by-digest"
  trustedBuilder: "approved-ci"
  trustedSourceRepos: ["team/orders-api"]
  requireSignature: true
  requireProvenance: true
  requireSbom: true
  requireAccountableOwner: true
  requirePurpose: "production-runtime"
  denyIf:
    - "owner-unknown"
    - "signature-subject-mismatch"
    - "image-quarantined"
    - "builder-only-image"
~~~

Thực thi với công cụ admission/verification phù hợp phiên bản (Kyverno/Gatekeeper/ValidatingAdmissionPolicy và các plugin xác minh image khi được hỗ trợ), **không tự cho rằng mọi trường ở pseudocode là API thật**.

### 17.3. Xử lý lỗi verifier và ngoại lệ

Khi registry hoặc verification service lỗi, cần chính sách xác định **fail closed**, cache trong thời hạn giới hạn, hoặc break-glass có phê duyệt; không để lỗi mạng âm thầm biến thành “mọi image đều được phép”.

Ngoại lệ tối thiểu cần **digest cụ thể**, namespace/environment/role, chủ sở hữu, risk assessment, biện pháp giảm thiểu, expiry, lý do và kế hoạch thay thế. Không ngoại lệ vĩnh viễn theo wildcard toàn registry chỉ vì một vendor chưa cung cấp attestation.

## 18. Đo chất lượng quản trị image

Không nên chỉ đếm số image có label. Quan trọng là **những digest đang được sử dụng** có dữ liệu và bằng chứng phù hợp hay không.

| Chỉ số | Cách đo | Quyết định hỗ trợ |
|---|---|---|
| **Ownership coverage** | Tỷ lệ digest đang dùng có owner/on-call xác minh được | Giao CVE/incident đúng đội |
| **Provenance coverage** | Tỷ lệ digest có attestation verify đạt trust policy | Truy nguyên build |
| **Signature policy pass rate** | Tỷ lệ digest release có signer/source/subject hợp lệ | Kiểm soát phát hành |
| **SBOM coverage** | Tỷ lệ digest/platform có SBOM và coverage ghi nhận | Quản trị CVE/license |
| **Digest pinning rate** | Tỷ lệ workload production dùng digest thay tag mutable | Giảm tag drift |
| **Unknown-purpose count** | Workload có image không rõ intended use | Phát hiện dùng sai artifact |
| **Time to locate affected workloads** | Thời gian tìm toàn bộ nơi chạy digest bị sự cố | Đo hiệu quả truy vết |
| **Patch/rebuild lead time** | Từ advisory đến digest đã vá được deploy | Đo vòng đời cập nhật |
| **Stale digest count** | Workload còn chạy artifact deprecated/quarantined | Chặn rollout bỏ sót |
| **Expired exceptions** | Ngoại lệ đã hết hạn vẫn còn hiệu lực | Giảm nợ bảo mật |

**Tránh chỉ số gây hiểu lầm:** Một repository có label `owner` không bảo đảm **mọi digest** trong đó có owner còn hoạt động. Một image được ký nhưng không verify đúng trust policy không được tính vào tỷ lệ “verified”. Khi báo cáo, ghi rõ **đối tượng mẫu, ngày đo và phạm vi cluster/platform**.

### 18.1. Dashboard nên dẫn đến hành động

Ví dụ: danh sách digest đang chạy có owner unknown cần mở ticket cho platform + service catalog, không chỉ hiển thị màu đỏ. Nếu phát hiện digest đang quarantine, tạo cảnh báo theo cấp độ ảnh hưởng, biết rõ cluster/namespace/workload, owner và đường rollback. Nếu scanner có CVE mới, dẫn trực tiếp từ finding tới danh sách image, nơi dùng và patch SLA.

## 19. Playbook khi nghi image bị tráo hoặc không rõ nguồn gốc

### 19.1. Timeline giả lập

~~~text
09:10 CI tạo orders-api digest A từ protected source tag.
09:15 Scanner ghi SBOM và PASS policy cho digest A.
10:20 Registry audit báo tag :prod đổi A -> B.
10:25 Cluster tạo Pod mới theo tham chiếu :prod.
10:35 Image B có label source/revision giống A,
      nhưng provenance/signature không đạt trust policy.
~~~

Từ dữ kiện này **chưa thể kết luận Pod chắc chắn đang chạy B** mà không đối chiếu imageID, cache/pull policy và OCI manifests. Cũng không thể coi B an toàn vì label của B giống A.

### 19.2. Quy trình ứng phó

1. **Ghi nhận identity:** Registry, tag history, index/manifest digest A/B, platform, media type, thời điểm và actor retag.
2. **Xác minh nguồn:** Signature/signer identity, provenance subject, source/ref/workflow, CI run và những quyền build/push.
3. **Xác định phạm vi chạy:** Liệt kê namespace, workload, Pod, init/sidecar/ephemeral container, node và observed imageID; chuẩn hóa digest.
4. **Khoanh vùng:** Tạm dừng rollout theo playbook, quarantine digest nghi vấn hoặc chặn policy, nhưng không tự xóa chứng cứ.
5. **Đánh giá ảnh hưởng:** Secret/service account/cloud IAM được cấp, network egress, runtime events, dữ liệu và hành vi từ lúc image nghi vấn có thể đã chạy.
6. **Khôi phục:** Rollback/deploy digest đã duyệt, thử readiness và tính tương thích trạng thái; rotate credential nếu có nguy cơ lộ hợp lý.
7. **Sửa nguyên nhân:** Giới hạn push/retag, bảo vệ CI workflow, verify signer/source/digest tại admission và giám sát biến động registry.
8. **Hậu kiểm:** Lưu timeline, mức độ chắc chắn của từng kết luận, owner, report incident, thay đổi policy và bằng chứng kiểm tra lại.

### 19.3. Bảo toàn bằng chứng

| Lớp | Dữ liệu cần giữ |
|---|---|
| Registry | Tag events, manifests/index descriptors, IAM/push audit |
| Build/supply chain | CI logs được redacted, provenance, signature, SBOM, scan results |
| Source | Commit, protected branch/tag, workflow, PR/reviewer |
| Runtime | Pod UID, container ID, imageID, node/namespace, events/logs |
| Identity | CI credential scope, signer identity, cloud sessions, registry accounts |
| Quản trị | Owner roster, release approval, exceptions, patch history |

Không sao chép private key, token, kubeconfig hoặc dữ liệu cá nhân vào báo cáo công khai. Khi chưa có đủ log để khẳng định một hành động đã xảy ra, **ghi rõ điều chưa xác minh** thay vì giả định không có xâm nhập.

## 20. Các bài thực hành an toàn

Bài tập dùng image giả định hoặc artifact mà người học đã được phép kiểm tra. Không push image chưa được duyệt lên registry production, không thử retag production và không chạy mã độc chỉ để chứng minh chính sách.

### Lab A — Lập hồ sơ một image đang dùng

Dữ liệu:

~~~text
Repository: registry.example.invalid/analytics/report-worker
Tag: nightly
Digest: sha256:<digest>
Source: https://git.example.invalid/analytics/report-worker
Builder: ci/nightly.yml, run-752
Nơi chạy: namespace analytics-staging
SBOM: có
Signature: chưa rõ
Người push cuối: bot-ci
~~~

**Yêu cầu:** Lập bảng đầy đủ các trường identity, source revision, builder identity, owner, intended use, platform, evidence và review date. Trường nào chưa rõ phải ghi `unknown/pending`, kèm người chịu trách nhiệm xác minh.

**Gợi ý:** Không coi `bot-ci` là product owner; không đánh dấu production approved khi thiếu signer/owner/purpose/approval theo policy. Hỏi service catalog, CI owner và registry audit.

### Lab B — Đọc và đánh giá OCI labels

~~~dockerfile
FROM alpine:3.20
LABEL org.opencontainers.image.source="https://git.example.invalid/team/orders-api" \
      org.opencontainers.image.revision="abc123" \
      org.opencontainers.image.authors="orders-team" \
      team.example.purpose="production"
COPY app /app
ENTRYPOINT ["/app"]
~~~

**Câu hỏi:**

1. Có thể chứng minh image thực xây từ commit `abc123` không?
2. Label `purpose` có tự ngăn deploy sang môi trường khác không?
3. Cần bằng chứng và trường catalog nào để xét release?
4. Nếu signature hợp lệ nhưng signer không được duyệt, có cho deploy không?

**Đáp án:** Không; label là self-declared. Cần digest/platform, protected source/ref, builder provenance, signer identity, SBOM/scan, owner, approved role và release policy. Chữ ký từ signer lạ không đạt trust policy dù cryptographically valid.

### Lab C — Tag và scan không cùng thời điểm

~~~text
T0: :prod -> digest A, scan PASS cho A.
T1: actor đổi :prod -> digest B.
T2: Pod P1 chạy từ trước T1, Pod P2 được tạo sau T1.
T3: Security hỏi production đang chạy digest nào.
~~~

**Câu hỏi:** Scan PASS của A có áp dụng cho B không? Có chắc P1 chạy A và P2 chạy B? Cần nguồn dữ liệu nào?

**Gợi ý:** Không gán scan A sang B. Không tự kết luận imageID của Pod chỉ từ lịch tag vì runtime cache, pull policy, thời điểm resolve và platform có thể khác. Thu thập Pod `status.containerStatuses[].imageID`, registry descriptors, release records, signer và scanner theo digest.

### Lab D — Phân biệt index, manifest và config digest

~~~text
OCI index:                 sha256:<INDEX>
linux/amd64 manifest:      sha256:<AMD64>
linux/arm64 manifest:      sha256:<ARM64>
image config for amd64:    sha256:<CONFIG_AMD64>
~~~

1. Cluster amd64 báo `sha256:<AMD64>`, còn CI ghi `sha256:<INDEX>`; có tự là sai không?
2. SBOM chỉ ghi subject `<AMD64>` có tự áp dụng cho `<ARM64>` không?
3. `docker image inspect .Id` thường tương ứng loại digest nào?

**Đáp án:** Chưa sai nếu index chứa đúng manifest AMD64. SBOM một platform không tự bao trùm platform khác. `.Id` thường biểu diễn config digest. Khi đối chiếu, ghi loại đối tượng OCI.

### Lab E — Signature hợp lệ chưa chắc được phép

| Artifact | Cryptographic signature | Signer | Provenance/purpose |
|---|---|---|---|
| A | Hợp lệ | Release CI được duyệt | Protected source, production-runtime, subject đúng |
| B | Hợp lệ | Tài khoản ngoài allowlist | Source claim giống A |
| C | Không có | Không rõ | SBOM có, build-test-only |
| D | Hợp lệ | Vendor được cho phép | Node security agent, chỉ node pool riêng |

**Yêu cầu:** Chọn image nào **có thể được xét** vào namespace production của `orders-api` và các điều kiện cần thêm.

**Gợi ý:** A có thể xét tiếp sau scan/runtime policy. B sai signer trust, C không đáp ứng chữ ký/purpose, D chỉ hợp lệ cho **scope node agent được phê duyệt** chứ không tự hợp lệ làm orders-api.

### Lab F — Base image có CVE và downstream ownership

~~~text
Base digest X có security advisory.
  A: orders-api runtime production, owner orders-platform.
  B: builder-toolchain, dùng trong CI, owner dev-tools.
  C: reporting-worker deprecated nhưng còn chạy cluster cũ.
~~~

**Câu hỏi:** Ai nhận ticket? Làm sao chứng minh A/B/C thật liên quan đến package/lỗ hổng? Rebuild cần cập nhật chứng cứ gì? Vì sao không xóa ngay C trong registry?

**Gợi ý:** Tìm owner và threat model từng môi trường; đối chiếu SBOM/provenance/đường code thực, không chỉ tên base tag. Rebuild tạo digest mới và chứng cứ mới; C cần phương án rollback và kiểm tra workload vẫn chạy trước khi xóa.

### Lab G — Thiết kế admission policy có ngoại lệ

Yêu cầu production:

- Image theo digest với signer identity từ release CI đã duyệt.
- Provenance subject và source ref/workflow được bảo vệ.
- Catalog có owner, on-call, intended use `production-runtime`.
- SBOM đúng subject và kết quả vulnerability/license policy có thời điểm kiểm tra.
- Image đang quarantine bị từ chối.

Hãy viết pseudocode và định nghĩa hành vi khi verifier unavailable, ngoại lệ vendor theo **digest/namespace/thời hạn**, người chấp thuận và cách chấm dứt ngoại lệ. Không biến pseudocode thành manifest có thể `kubectl apply` khi chưa xác minh API của engine/policy.

### Lab H — Tabletop incident retag

Sử dụng timeline ở mục 19.1. Phân vai Product Owner, CI Platform, Security và SRE:

1. Ai tạm dừng rollout, ai quản trị tag/digest quarantine?
2. Làm sao xác định **mọi Pod** dùng B, kể cả init/sidecar?
3. Nguồn chứng cứ nào xác minh B có được build từ source/CI đã duyệt?
4. Nếu Pod B đã đọc secret, điều kiện nào kích hoạt rotation?
5. Rollback về A cần kiểm tra readiness, state compatibility và registry availability gì?

**Đầu ra:** Timeline, bảng bằng chứng, người chịu trách nhiệm từng hành động, rủi ro chưa chắc chắn và tiêu chí đóng incident.

## 21. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Tag `prod` nghĩa là đã phê duyệt.” | Tag chỉ là reference; cần digest, trust verification và approval. |
| “Label `source` chứng minh nguồn mã.” | Label do builder tự khai; cần provenance/CI identity. |
| “Người push cuối là product owner.” | Push identity, owner và người phê duyệt có thể khác. |
| “Ghi email author là đủ cho on-call.” | Cần đầu mối đang hoạt động trong catalog. |
| “Image có chữ ký thì luôn an toàn.” | Cần đúng signer, subject, nguồn, scan và policy. |
| “Provenance đã ký nghĩa là builder không thể bị xâm phạm.” | Cần bảo vệ workflow, runner, identity và input. |
| “SBOM liệt kê hết mọi binary/library.” | Coverage còn phụ thuộc scanner và cách đóng gói. |
| “SBOM amd64 tự dùng cho arm64.” | Platform manifests có thể khác, phải kiểm tra subject. |
| “Digest pinning đã tự vá CVE.” | Digest cố định bytes; cần rebuild digest mới. |
| “Cùng commit chắc chắn cùng digest.” | Base/deps/toolchain/metadata/platform có thể khác. |
| “Mirror nội bộ tự đáng tin.” | Phải verify upstream và quan hệ digest source-target. |
| “Label `purpose=prod` cưỡng chế deploy.” | Cần CI/admission/registry policy. |
| “Đổi owner bằng cách sửa image cũ đã ký.” | Thay bytes đổi digest; owner động ở catalog. |
| “Scan tuần trước áp dụng cho mọi digest cùng tag.” | Scan có subject và thời điểm riêng. |
| “Chỉ kiểm tra main container.” | Init, sidecar và ephemeral container cũng có image. |
| “`docker image inspect .Id` luôn là index digest.” | Thường là config digest. |
| “Admission duyệt một lần đủ mãi mãi.” | Cần re-evaluation và runtime inventory liên tục. |
| “Quarantine nên xóa image ngay.” | Có thể mất bằng chứng/rollback; tuân theo retention policy. |

## 22. Checklist nghiệm thu image có thể truy vết

- [ ] Mỗi image runtime có repository, digest, loại OCI object và platform rõ ràng.
- [ ] Có source repo, commit, protected ref, build run và builder identity từ nguồn có thể kiểm tra.
- [ ] Base image/materials có digest/quan hệ upstream để truy vết CVE.
- [ ] Có product/technical owner, CI/platform owner, security approver và tuyến on-call hoạt động.
- [ ] Intended use mô tả loại image, môi trường, platform, data class, privilege và network constraints.
- [ ] OCI labels/annotations dùng đúng convention, không chứa token/private key/dữ liệu nhạy cảm.
- [ ] Pipeline bảo vệ workflow/runner, quyền push/sign và credential release.
- [ ] Signature được verify bằng signer identity, subject digest và trust policy, không chỉ sự tồn tại.
- [ ] Provenance subject, builder, source và materials được đối chiếu, có ghi hạn chế evidence.
- [ ] SBOM gắn đúng digest/platform, bao phủ runtime image và có review coverage.
- [ ] CVE/license exceptions có owner, thời hạn và lý do; quét lại sau advisory mới.
- [ ] Release record ghi rõ tag→digest, platform, approval, timestamp và policy version.
- [ ] Registry có IAM tối thiểu, immutability/retention và audit theo khả năng.
- [ ] Workload production pin digest theo policy và đối chiếu spec.image với observed imageID.
- [ ] Inventory bao phủ main/init/sidecar/ephemeral, Jobs/DaemonSets và node agents liên quan.
- [ ] Admission policy kiểm tra signer/source/purpose/owner với quy trình break-glass được quản trị.
- [ ] Image vendor có upstream publisher, giấy phép, advisory/support và internal accountable owner.
- [ ] Registry mirror lưu mapping source-target digests và xác minh lại chứng cứ.
- [ ] Digest deprecated/quarantined có runtime detection và phương án thay thế.
- [ ] Owner transitions, incident response và artifact retention có audit, người quyết định.

## 23. Tổng kết

**Nguồn gốc** giúp biết image đến từ đâu và được tạo bằng quá trình nào. **Chủ sở hữu** quyết định ai chịu trách nhiệm vá, phê duyệt, hỗ trợ và thu hồi. **Mục đích sử dụng** cho biết artifact được phép chạy ở môi trường/vai trò nào và với điều kiện gì. **Digest và bằng chứng đã xác minh** nối các khẳng định đó với artifact thật và workload đang chạy.

Trong **DEVSECOPS_CONTAINER_SECURITY**, chuỗi truy vết nên đi từ **source revision → builder/workflow/materials → OCI digest → SBOM/provenance/chữ ký → registry promotion → Kubernetes observed imageID → owner và lifecycle**. Image labels thuận tiện cho mô tả, catalog quản lý trách nhiệm, còn CI/admission/trust verification và runtime inventory thực thi chính sách. Không một lớp nào đơn lẻ thay thế các lớp khác.

Khi có sự cố, thay vì chỉ hỏi “tag này là gì?”, hãy hỏi: **“Digest nào thật sự bị ảnh hưởng, được ai build/ký, từ nguồn gì, đang chạy ở đâu, ai chịu trách nhiệm và bằng chứng nào chứng minh từng câu trả lời?”**

## Tài liệu tham khảo để đối chiếu

1. [OCI Image Specification](https://github.com/opencontainers/image-spec): cấu hình image, manifest/index, labels/annotations, digests.
2. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry API, manifest/blob references và cơ chế artifact/referrers theo phiên bản.
3. [Docker — Manage labels](https://docs.docker.com/engine/manage-resources/labels/): image labels và metadata conventions.
4. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `LABEL`, `ARG`, `FROM` và nguồn biến build.
5. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): build provenance/SBOM với BuildKit.
6. [SLSA](https://slsa.dev/): threat model và build provenance framework.
7. [in-toto](https://in-toto.io/): supply-chain attestations.
8. [Sigstore — Cosign](https://docs.sigstore.dev/cosign/): ký và xác minh container artifacts.
9. [SPDX Specification](https://spdx.dev/): chuẩn SBOM/source metadata.
10. [CycloneDX](https://cyclonedx.org/): định dạng SBOM và thành phần liên quan.
11. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, tags, digests, pull policy.
12. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): các điểm kiểm tra policy trước khi chạy.
13. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): quản trị rủi ro image, registry và runtime.

> **Lưu ý thực hành:** Cú pháp ký/xuất attestation, OCI referrers, index annotations, runtime imageID và admission verification phụ thuộc phiên bản builder, registry, CRI và Kubernetes. Các hostname, digest và record trong bài chỉ là giả lập. Trước production phải kiểm tra trên artifact thật, dùng identity/trust policy rõ ràng, không đưa secret vào metadata và có quy trình rollback, cập nhật, bảo toàn bằng chứng.

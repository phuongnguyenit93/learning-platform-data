# Hoàn thiện hồ sơ bảo mật từ mô hình đe dọa đến bằng chứng kiểm chứng

Một nhóm DevSecOps có thể sở hữu Dockerfile đã harden, image có SBOM, chữ ký registry hợp lệ và Kubernetes Deployment với Pod Security Context chặt chẽ. Tuy vậy, khi auditor hoặc Incident Commander hỏi **“Vì sao workload này được phép chạy? Rủi ro nào đã được phân tích? Image thực tế là digest nào? Chính sách nào đã đánh giá request? Ai chấp thuận ngoại lệ? Bằng chứng runtime và quy trình xử lý sự cố ở đâu?”**, câu trả lời không thể là một tập screenshot rời rạc.

Bài **“Hoàn thiện hồ sơ bảo mật từ mô hình đe dọa đến bằng chứng kiểm chứng”** là bài thực hành tổng hợp của chương **Thực hành tổng hợp**, thuộc module **DEVSECOPS_CONTAINER_SECURITY**. Module xây dựng tư duy bảo mật container xuyên suốt build, phân phối và chạy workload: thiết kế image, vulnerability scanning, SBOM, bảo vệ registry, giới hạn đặc quyền Linux, secrets, Kubernetes policies, giám sát runtime và ứng phó sự cố. Bài này đưa các mảng đó vào một capstone có đầu vào, quyết định, đầu ra và bằng chứng truy nguyên.

**Đích đến của bài:** tạo một hồ sơ bảo mật có thể kiểm tra lại, nối liền **mô hình đe dọa → yêu cầu kiểm soát → thiết kế/build image → SBOM và scan → ký/phân phối → admission/runtime → giám sát/ứng phó → bằng chứng và chấp thuận rủi ro**. Hồ sơ phải cho biết điều gì đã kiểm chứng, bằng nguồn nào, vào thời điểm nào, trên image/workload/node nào và những khoảng nào vẫn UNKNOWN.

## 1. Bối cảnh capstone và kết quả cần bàn giao

### 1.1. Tình huống giả định

Bạn là nhóm DevSecOps hỗ trợ dịch vụ **Northstar Orders**, một API xử lý đơn hàng chạy trong Kubernetes. Dịch vụ có một workload Linux tên `orders-api`, build qua CI, đẩy image lên private registry và deploy vào namespace `orders-prod`. Ứng dụng đọc thông tin cấu hình và một credential database do secret manager cấp; nó nhận request từ API gateway và kết nối tới database nội bộ. Một nhóm vận hành trực ca, nhóm platform quản lý cluster, nhóm security quản lý controls và nhóm ứng dụng sở hữu mã nguồn.

Trong kỳ phát hành, tổ chức muốn chứng minh:

- Source và build process được review; không đưa credentials vào image/layers.
- Image được pin bằng immutable digest, có SBOM, vulnerability assessment và provenance.
- Chỉ artifact được ký bởi trusted identity mới được promote/deploy.
- Container chạy non-root, không privileged, drop capabilities không cần thiết, seccomp được cấu hình và root filesystem read-only.
- Writable paths, secrets, workload identity, RBAC và network access có phạm vi tối thiểu.
- Admission decisions và runtime state có thể đối chiếu với release đã duyệt.
- Alert có quy trình triage, preserve evidence, containment, recovery và post-incident review.
- Báo cáo nêu rõ PASS/FAIL/UNKNOWN, ngoại lệ, owner và thời hạn.

Đây là hệ thống và dữ liệu **hư cấu**. Không có production credentials, khách hàng thật, registry thật hoặc cluster thật trong bài. Các tên miền `.invalid`, image digest placeholder và audit IDs giả chỉ dùng để minh họa.

### 1.2. Vai trò trong bài

| Vai trò | Trách nhiệm |
| --- | --- |
| Product/application owner | Mục đích xử lý dữ liệu, yêu cầu nghiệp vụ, owner của workload |
| Developer/build owner | Source, dependency, Dockerfile, CI workflow, provenance |
| Platform/Kubernetes owner | Cluster, node, CRI, admission, RBAC, NetworkPolicy, runtime baseline |
| Security engineer | Threat model, control design, review findings, policy exceptions |
| Registry/supply-chain owner | Image digest, access, signing, retention, artifact verification |
| SRE/on-call | Availability, monitoring, alert routing, canary và recovery |
| Incident Commander (IC) | Điều phối incident, severity, quyết định containment và closure |
| Evidence custodian/auditor | Thu thập, kiểm integrity, quyền truy cập và chain of custody |

Trong lab, một học viên có thể đóng nhiều vai trò, nhưng cần ghi rõ ai là người đề xuất, ai review, ai phê duyệt và ai thu bằng chứng. Không tự phê duyệt ngoại lệ của chính mình trong tình huống cần independent approval.

### 1.3. Đầu ra cuối cùng

1. Threat model có tài sản, trust boundaries, data flows, abuse cases, risk ranking và assumptions.
2. Control traceability matrix: risk → control ID → implementation → test → evidence → owner.
3. Secure build specification và Dockerfile mẫu.
4. Image identity record: source commit, build run, base digest, final digest, provenance.
5. SBOM và vulnerability assessment có scanner/version/database timestamp.
6. Signature/attestation verification record và registry access policy.
7. Kubernetes workload manifest, RBAC/ServiceAccount, Secret handling, NetworkPolicy và admission checks.
8. Runtime validation report với seccomp/capabilities/non-root/rootfs/mounts và health checks.
9. Monitoring/incident response plan cùng tabletop report.
10. Evidence manifest, final security dossier, exceptions/residual risks và sign-off.

## 2. Phạm vi, giả định và quy tắc an toàn

### 2.1. Phạm vi kỹ thuật

| Thành phần | Phạm vi trong capstone |
| --- | --- |
| Source/build | Một service API, lockfiles, Dockerfile multi-stage, CI identity |
| Artifact | Một Linux container image, OCI digest, SBOM, scan report, signature |
| Registry | Private registry giả định, immutable digest, push/pull roles |
| Kubernetes | Namespace, Deployment, ServiceAccount, RBAC, Pod Security, NetworkPolicy, admission |
| Runtime | Linux kernel, container runtime, process identity, mounts, runtime telemetry |
| Data/secrets | Credential tham chiếu tới secret manager; không lưu giá trị thật |
| Governance | Policy version, approvals, exceptions, evidence retention |
| Incident | Một tình huống image/policy/runtime anomaly tổng hợp |

### 2.2. Giả định

- Kubernetes cluster mục tiêu hỗ trợ các API/fields được minh họa; platform owner xác minh version thực.
- Workload là Linux; Windows containers cần policy branch riêng.
- CNI của cluster hỗ trợ enforce NetworkPolicy; nếu không, network controls phải được xác minh qua cơ chế khác.
- Registry hỗ trợ digest references và cơ chế signature/attestation tương ứng.
- Build runner được cô lập, có identity riêng và không có quyền cluster-admin.
- SBOM/scanner tools được pin version; vulnerability DB timestamp được lưu.
- Audit/runtime collectors có quyền đọc giới hạn và evidence store được bảo vệ.

Nếu giả định không đúng trong môi trường học, ghi `NOT AVAILABLE`/`UNKNOWN` và nêu owner cần xác nhận. Không tự giả định công cụ/feature đã được bật.

### 2.3. Ranh giới an toàn

Chỉ chạy lệnh có ghi thay đổi trong **sandbox được cấp phép**. Không chạy trên production; không dùng `--privileged`, `seccomp=unconfined`, `CAP_SYS_ADMIN`, host PID/network namespaces, hostPath nhạy cảm hoặc mount Docker socket. Không đọc token/Secret payload, không tải hoặc chạy image không tin cậy, không khai thác CVE/container escape, không tạo egress tới đích bên ngoài. Không sửa audit retention, admission failure policy, registry permissions hoặc node settings thật khi chưa có change approval.

Mọi placeholder như `<APPROVED_IMAGE_DIGEST>`, `<REGISTRY>`, `<KMS_KEY_URI>` phải được thay bằng giá trị sandbox đã được cấp và xác minh trước khi chạy. Các lệnh mẫu có thể cần chỉnh theo phiên bản tool; nếu không đủ điều kiện thì thực hiện phần static/offline và ghi rõ runtime test chưa chạy.

## 3. Luồng tổng thể và các trust boundaries

~~~mermaid
flowchart LR
  DEV["Developer / source repository"] --> PR["Review + branch protection"]
  PR --> CI["Isolated CI builder"]
  CI --> IMG["OCI image + digest"]
  CI --> SBOM["SBOM + scan + provenance"]
  IMG --> SIGN["Sign / attest"]
  SBOM --> SIGN
  SIGN --> REG["Private registry"]
  REG --> ADM["Kubernetes admission"]
  POL["Policy bundle + trust roots"] --> ADM
  ADM --> POD["Pod / ServiceAccount / volumes"]
  POD --> RUN["Node kernel + CRI runtime"]
  RUN --> TEL["Runtime/network/audit telemetry"]
  ADM --> DEC["Admission decision logs"]
  TEL --> EV["Evidence collector + custody"]
  DEC --> EV
  CI --> EV
  REG --> EV
  EV --> DOS["Security dossier / audit / IR"]
~~~

Trust boundaries cần đánh dấu trong threat model:

1. Developer workstation → source repository.
2. Source repository → CI runner/build environment.
3. CI builder → artifact/registry/signing identity.
4. Registry → cluster/node image pull.
5. Kubernetes API/admission → kubelet/CRI/runtime.
6. Container process → node kernel, volumes, secrets, network và service identities.
7. Telemetry sources → evidence collector/SIEM.
8. Evidence store → auditor/incident responders.

Mỗi boundary cần chỉ rõ authentication, authorization, integrity, confidentiality, logging và owner. Không coi network nội bộ là trust boundary đã an toàn.

## 4. Xây dựng threat model có thể truy nguyên

### 4.1. Xác định tài sản

| Asset ID | Tài sản | Giá trị/rủi ro | Owner |
| --- | --- | --- | --- |
| A-01 | Source code và build workflow | Tính toàn vẹn ứng dụng và artifact | App/build owner |
| A-02 | CI identity và signing authority | Có thể tạo/phê duyệt artifact | Build/security owner |
| A-03 | Image/registry digest | Runtime code và supply-chain trust | Registry owner |
| A-04 | SBOM/scan/provenance | Bằng chứng thành phần và nguồn gốc | Supply-chain owner |
| A-05 | Kubernetes API/cluster | Điều khiển workload và policy | Platform owner |
| A-06 | Database credential | Quyền truy cập dữ liệu đơn hàng | Data/identity owner |
| A-07 | Pod/ServiceAccount identity | Quyền API/cloud workload | Platform/app owner |
| A-08 | Order/customer data | Confidentiality, integrity, availability | Product/data owner |
| A-09 | Node kernel/CRI | Cách ly container và host | Platform owner |
| A-10 | Audit/runtime evidence | Điều tra và chứng minh controls | Security/evidence owner |

### 4.2. Actors và threat assumptions

- Attacker bên ngoài gửi input độc hại tới API.
- Attacker đã chiếm một dependency hoặc source maintainer account.
- Attacker lấy được CI token/registry credential.
- Insider có quyền deploy hoặc thay đổi policy/namespace.
- Process trong container bị compromise và tìm cách mở rộng quyền.
- Compromised workload cố đọc secret, gọi Kubernetes API hoặc gửi dữ liệu ra ngoài.
- Attacker sửa/xóa evidence để che dấu hoạt động.

Không mặc định attacker có quyền kernel hoặc cluster-admin. Các kịch bản đó được xếp thành mức impact riêng và yêu cầu host/control-plane response.

### 4.3. Data flow và dữ liệu nhạy cảm

| Data flow | Dữ liệu | Kiểm soát cần đánh giá |
| --- | --- | --- |
| Source → CI | Code, lockfiles, build args | Branch review, dependency pinning, runner isolation |
| CI → Registry | Image layers, labels, attestations | Least privilege push, signing identity, digest immutability |
| Registry → kubelet | Image bytes, pull identity | Trusted registry, digest pin, pull secret/identity scope |
| Pod → Secret manager | Identity token/request | Workload identity, audience/scope, no static token in image |
| Pod → Database | Application data/credential | Egress allowlist, TLS, DB least privilege, rotation |
| Pod → Kubernetes API | API calls | ServiceAccount, RBAC, token automount |
| Runtime → SIEM | Process/network/file/audit metadata | Coverage, integrity, retention, redaction |

### 4.4. Abuse cases theo STRIDE

| ID | Abuse case | STRIDE | Tác động chính | Prevent/detect controls |
| --- | --- | --- | --- | --- |
| T-01 | Dependency/source bị thay đổi ngoài review | Tampering | Build artifact độc hại | Branch protection, lockfile, provenance |
| T-02 | CI secret bị lộ qua ARG/layer/log | Information disclosure | Registry/cloud access | Secret mount, short-lived identity, log redaction |
| T-03 | Image tag bị trỏ sang digest khác | Tampering | Runtime code substitution | Digest pinning, immutable tags, signature verification |
| T-04 | Image chứa CVE có thể khai thác | Elevation/availability | Code execution/service outage | SBOM, scan, exploitability/risk policy, rebuild |
| T-05 | Container chạy root/privileged/capability thừa | Elevation of privilege | Container/host impact | Non-root, drop ALL, seccomp, admission |
| T-06 | Rootfs/volume writable ngoài thiết kế | Tampering/persistence | Thay binary/config/data | Read-only rootfs, mount allowlist, file integrity |
| T-07 | Workload đọc Secret hoặc gọi API quá quyền | Information disclosure/elevation | Database/cluster compromise | Workload identity, RBAC, Secret scope, audit |
| T-08 | Pod egress tới endpoint không được duyệt | Exfiltration/C2 | Rò rỉ dữ liệu | NetworkPolicy/CNI, egress telemetry |
| T-09 | Node/CRI bị compromise | Elevation/availability | Nhiều workload bị ảnh hưởng | Node hardening, patching, EDR, reimage plan |
| T-10 | Audit/evidence bị xóa hoặc sửa | Repudiation/tampering | Mất khả năng điều tra | Append-only storage, signed manifests, access audit |

### 4.5. Risk register

Chấm likelihood và impact theo thang nội bộ 1–5; score = likelihood × impact chỉ là ưu tiên tương đối, không thay risk assessment của tổ chức.

| Risk ID | Threat | Likelihood | Impact | Score | Treatment/owner |
| --- | --- | ---: | ---: | ---: | --- |
| R-01 | CI credential compromise | 3 | 5 | 15 | Prevent + detect / build owner |
| R-02 | Untrusted image deployed | 3 | 5 | 15 | Signature/digest admission / registry owner |
| R-03 | Excessive Pod privilege | 3 | 5 | 15 | Restricted policy / platform owner |
| R-04 | Secret overexposure | 3 | 5 | 15 | Workload identity/RBAC / identity owner |
| R-05 | Uncontrolled egress | 3 | 4 | 12 | NetworkPolicy/CNI / network owner |
| R-06 | Evidence gaps/tampering | 2 | 4 | 8 | Integrity/retention / evidence owner |

### 4.6. Kết quả threat modeling bắt buộc

Mỗi threat cần có asset, attacker capability, entry point, trust boundary, preconditions, impact, preventive control, detective control, evidence source, owner và residual risk. Nếu không biết xác suất hoặc mức ảnh hưởng, ghi assumption và yêu cầu owner xác nhận; không tạo điểm risk để làm đẹp dashboard.

## 5. Chuyển threat model thành control traceability matrix

### 5.1. Nguyên tắc

Mỗi risk phải ánh xạ tới một hoặc nhiều controls có ID ổn định. Mỗi control phải nêu **điều kiện cần đạt**, nơi enforce, phép thử, nguồn evidence, owner và tiêu chí PASS/FAIL/UNKNOWN. Không để một câu như “container phải secure” làm control vì không thể kiểm chứng.

### 5.2. Ma trận mẫu cho Northstar Orders

| Risk | Control ID | Yêu cầu | Enforcement point | Validation/evidence | Owner |
| --- | --- | --- | --- | --- | --- |
| R-01 | SCM-001 | Protected branch, review độc lập, lockfiles | SCM/CI | PR approvals, commit, dependency lock | Build owner |
| R-01 | BUILD-002 | Isolated builder, secret không vào layer/log | CI/BuildKit | Build run, secret mount config, image history review | Build owner |
| R-02 | IMG-001 | Minimal image, non-root user, immutable digest | Dockerfile/registry | Dockerfile review, image config/digest | App owner |
| R-02 | SBOM-001 | SBOM đúng image digest/platform | CI | SBOM subject digest, tool/version/time | Supply-chain owner |
| R-02 | VULN-001 | Scan và risk threshold có exception | CI/promotion | Scanner report, DB time, ticket/waiver | Security owner |
| R-02 | SIGN-001 | Verify signature/provenance trước deploy | Registry/admission | Signature verification decision | Registry/platform |
| R-03 | POD-001 | Non-root, no privileged, drop ALL | Admission/runtime | Pod spec, admission decision, process status | Platform owner |
| R-03 | POD-002 | RuntimeDefault seccomp, no escalation | Admission/runtime | Effective profile/status, NNP evidence | Platform owner |
| R-03 | FS-001 | Read-only rootfs, writable paths allowlist | Admission/runtime | Mountinfo + positive/negative write tests | App/platform |
| R-04 | ID-001 | ServiceAccount least privilege, token không auto-mount nếu không cần | RBAC/admission | Role/RoleBinding review, API audit | Identity owner |
| R-04 | SEC-001 | Secret manager, rotation, no secret in image/Git | Secret manager/CI | Metadata/access logs/rotation record | Identity owner |
| R-05 | NET-001 | Ingress/egress allowlist, deny-by-default | CNI/gateway | NetworkPolicy, flow logs, connectivity tests | Network owner |
| R-06 | AUD-001 | Audit/decision/runtime logs retained and protected | API server/SIEM | Coverage report, integrity manifest | Evidence owner |
| R-06 | IR-001 | Incident roles, triage and recovery procedure | SOC/on-call | Tabletop report, incident record | Security/SRE |

### 5.3. Test oracle

Một test oracle phải được viết **trước khi chạy**:

| Test | Expected positive | Expected negative | Evidence |
| --- | --- | --- | --- |
| Build | Build từ approved commit thành công | Build từ unreviewed branch không promote | CI run/approval |
| Image | Final image chạy UID non-root | Image thiếu signature bị admission reject | Image config/signature/decision |
| SBOM | SBOM gắn đúng digest | SBOM subject không khớp digest bị reject | SBOM metadata |
| Vulnerability | Findings dưới threshold/đã xử lý | Finding vượt threshold không có waiver bị gate fail | Scanner report/DB time |
| Pod security | Pod hardened được admit | Privileged/Unconfined Pod bị reject | Admission request/decision |
| Filesystem | Writable temp volume hoạt động | Rootfs write ngoài allowlist bị deny | Mountinfo/errno |
| Network | API gateway/database paths được phép | Egress tới destination không được duyệt bị deny | CNI/flow logs |
| Evidence | Manifest hash/signature verify | Thay bytes làm integrity check fail | Hash/verification output |

### 5.4. Trạng thái kết quả

- **PASS:** test đã chạy trong đúng scope và actual result phù hợp expected; evidence có nguồn, thời gian, identity.
- **FAIL:** kiểm soát bắt buộc không hoạt động hoặc artifact/resource vi phạm policy.
- **UNKNOWN:** chưa chạy, thiếu quyền, unsupported platform, thiếu logs, input sai hoặc không xác minh được nguyên nhân.
- **NOT APPLICABLE:** có rationale được duyệt cho phạm vi đó; không dùng để che coverage gap.

Không gộp UNKNOWN thành PASS. Một test CI thành công không thay runtime evidence; một admission deny không chứng minh kernel đã enforce; một scan không chứng minh image được ký.

## 6. Thiết kế source và build pipeline an toàn

### 6.1. Source governance

- Bật protected branch, required reviews và CODEOWNERS cho Dockerfile, workflow, policy và dependency manifests.
- Khóa dependency bằng lockfiles/checksums; review update bot và package provenance.
- CI chỉ build commit đã được merge/approved, không dùng PR từ fork để tiếp cận signing credentials.
- Tách job test, build, sign và promote; mỗi job chỉ có quyền cần thiết.
- Dùng short-lived workload identity/OIDC nếu nền tảng hỗ trợ; tránh long-lived registry token trong runner.
- Ghi commit SHA, CI run ID, builder identity, tool versions và build parameters.
- Không lấy branch/tag mutable làm nguồn duy nhất của release.

### 6.2. Build context và `.dockerignore`

Ví dụ nội dung `.dockerignore`:

~~~text
.git
.github
.env
.env.*
*.pem
*.key
*.p12
*.pfx
id_rsa
id_ed25519
secrets/
credentials/
coverage/
tmp/
dist/
node_modules/
~~~

Danh sách cần điều chỉnh theo project; không loại nhầm file lock/build metadata. `.dockerignore` giảm khả năng gửi tệp nhạy cảm vào build context, nhưng không thay secrets manager, secret scanning hoặc review. Nếu credential đã commit, xóa khỏi context không thu hồi credential cũ; cần revoke/rotate.

### 6.3. Dockerfile multi-stage minh họa

~~~dockerfile
# syntax=docker/dockerfile:1.7
# Replace every digest placeholder with an approved immutable digest.
FROM --platform=$BUILDPLATFORM golang:1.23@sha256:<APPROVED_BUILDER_DIGEST> AS build

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download

COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" \
    -o /out/orders-api ./cmd/orders-api

FROM gcr.io/distroless/static-debian12:nonroot@sha256:<APPROVED_RUNTIME_DIGEST>
COPY --from=build --chown=nonroot:nonroot /out/orders-api /orders-api
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/orders-api"]
~~~

Đây là **mẫu cần điều chỉnh**, không phải Dockerfile chạy được khi chưa thay digest và xác nhận project/build target. Nếu dependency private cần auth, dùng BuildKit secret mount trong build stage, ví dụ `RUN --mount=type=secret,id=netrc,target=/root/.netrc,required=true go mod download`; secret mount không được copy vào image. Không dùng `ARG TOKEN`, `ENV PASSWORD=...` hoặc `COPY .netrc` để truyền credentials. `COPY --from` chỉ đưa binary cần thiết sang final stage; không đưa compiler, package manager hoặc build cache vào runtime image.

### 6.4. Review Dockerfile

- Base image được pin digest và lấy từ trusted source.
- Builder và runtime stage tách biệt; final image chỉ có runtime dependencies.
- Process chạy non-root; filesystem permissions phù hợp UID/GID.
- Không cài shell/package/tools nếu runtime không cần.
- Không chứa credentials, `.env`, SSH keys, kubeconfig hoặc build caches.
- Entrypoint dạng exec form để process nhận signals đúng.
- Port không đặc quyền như 8080 nếu app cho phép.
- Không khai báo volume writable rộng hoặc mount host.
- Build args không chứa secret; build secrets chỉ tồn tại trong build step được cấp quyền.
- Build metadata/provenance liên kết source commit, builder, dependencies và image digest.

### 6.5. CI pipeline stage

~~~mermaid
flowchart TD
  A["PR + protected branch"] --> B["Lint / unit / dependency tests"]
  B --> C["Secret scan + SAST + dependency review"]
  C --> D["Build isolated multi-stage image"]
  D --> E["Generate SBOM + provenance"]
  E --> F["Vulnerability scan + policy gate"]
  F --> G["Sign immutable image digest + attest"]
  G --> H["Push/promote trusted registry"]
  H --> I["Admission and deployment verification"]
  I --> J["Runtime smoke tests + evidence package"]
~~~

### 6.6. CI identity separation

Build job có thể push image vào staging repository; signer chỉ ký digest sau khi gate PASS; promotion identity chỉ copy/promote digest đã ký; deploy identity chỉ cập nhật workload. Không để một token duy nhất có quyền push, sign, delete, change policy và deploy toàn cluster. Audit từng identity/action và đặt expiry/rotation cho credentials còn cần.

## 7. SBOM, vulnerability assessment và quyết định rủi ro

### 7.1. SBOM là inventory, không phải verdict an toàn

SBOM liệt kê packages/components và quan hệ theo format như SPDX hoặc CycloneDX. Hồ sơ cần gắn SBOM với **subject image digest**, thời điểm tạo, builder/tool/version, target OS/architecture và output hash. SBOM không tự chứng minh image không có malware/CVE, build đáng tin hoặc runtime không bị compromise.

### 7.2. Lệnh tạo SBOM minh họa

Ví dụ với Syft đã được pin version trong CI:

~~~sh
syft registry.example.invalid/northstar/orders-api@sha256:<APPROVED_IMAGE_DIGEST> \
  -o cyclonedx-json=sbom.cdx.json
sha256sum sbom.cdx.json
~~~

Đây là lệnh mẫu; thay registry/digest bằng artifact sandbox đã được duyệt. Kiểm tra SBOM metadata để xác nhận subject đúng image digest và format version. Nếu tool chỉ scan local image ID, ghi rõ source identity; không tự gán registry digest chưa đối chiếu.

### 7.3. Vulnerability scan và policy gate

Ví dụ với Trivy:

~~~sh
trivy --version
trivy image --scanners vuln --severity HIGH,CRITICAL \
  --format json --output trivy-report.json \
  registry.example.invalid/northstar/orders-api@sha256:<APPROVED_IMAGE_DIGEST>
~~~

Gate có thể dùng `--exit-code 1` theo policy đã kiểm thử để fail khi có findings ở severity đã chọn. Lưu Trivy version, DB update time, config, ignored findings/VEX, target digest và report hash. Severity không phải risk duy nhất: exposure, reachable code, exploit availability, compensating controls, asset criticality và fix availability đều quan trọng.

### 7.4. Quyết định vulnerability

| Tình huống | Quyết định gợi ý | Bằng chứng cần |
| --- | --- | --- |
| Critical, known exploited, reachable | Block release hoặc emergency remediation | CVE/advisory, affected component, exploitability, owner |
| High, fixed version available | Upgrade/rebuild trước promotion theo SLA | Scanner report, dependency diff, retest |
| High nhưng not affected theo vendor advisory | Có thể exception/VEX nếu chứng minh | Vendor evidence, VEX, reviewer/expiry |
| No fix available | Risk acceptance có hạn và mitigation | Exposure analysis, compensating controls, approver |
| Scanner không hỗ trợ OS/arch | UNKNOWN, không phải zero vulnerabilities | Coverage report, platform owner |
| Finding ở base image | Update trusted base và rebuild | Base digest diff, new scan/SBOM |

Không bỏ qua finding bằng cách suppress theo tên package rộng. Suppression phải chỉ rõ CVE, component version, image digest, lý do, nguồn chứng minh, approver và expiry.

### 7.5. Tái tạo artifact sau remediation

Khi thay dependency/base image, tạo image digest mới, SBOM mới, scan report mới và provenance mới. Không gắn report cũ vào digest mới hoặc giữ lại signature của artifact cũ. Tag có thể trỏ tới digest mới; evidence phải ghi immutable digest trước và sau.

### 7.6. SBOM và evidence mapping

~~~text
Image repository: registry.example.invalid/northstar/orders-api
Image index digest: sha256:<INDEX_DIGEST>
Selected platform: linux/amd64
Child image digest: sha256:<CHILD_DIGEST>
SBOM format/version: CycloneDX <VERSION>
SBOM subject: sha256:<CHILD_DIGEST>
SBOM tool: Syft <VERSION>
Scanner: Trivy <VERSION>
Vulnerability DB updated at UTC: <TIMESTAMP>
Policy release: vuln-policy-v3.1.0
Decision: PASS / FAIL / UNKNOWN / APPROVED_EXCEPTION
Evidence refs: <SBOM_ID>, <SCAN_ID>, <BUILD_ID>
~~~

## 8. Ký image, provenance và bảo vệ registry

### 8.1. Artifact trust chain

1. CI tạo image từ source commit đã review.
2. Builder tạo provenance ghi source, builder identity, dependencies và build parameters.
3. SBOM/scan được gắn đúng image digest/platform.
4. Signer dùng identity/KMS-backed key theo trust policy để ký digest.
5. Registry lưu artifact/signature/attestation và audit push/pull/delete.
6. Admission verify signature/provenance và các policy claims trước khi allow.
7. Runtime evidence đối chiếu imageID với digest được duyệt.

### 8.2. Lệnh Cosign minh họa

Các ví dụ dưới đây chỉ dùng registry/image sandbox. Cú pháp và loại attestation cần kiểm theo phiên bản Cosign/Sigstore của tổ chức:

~~~sh
# Sign đúng immutable digest; KMS URI là reference, không phải key material.
cosign sign --key <KMS_KEY_URI> \
  registry.example.invalid/northstar/orders-api@sha256:<APPROVED_IMAGE_DIGEST>

# Verify chữ ký với public key/trust configuration được quản lý.
cosign verify --key cosign.pub \
  registry.example.invalid/northstar/orders-api@sha256:<APPROVED_IMAGE_DIGEST>

# Attest SBOM subject đúng image digest.
cosign attest --key <KMS_KEY_URI> --type cyclonedx \
  --predicate sbom.cdx.json \
  registry.example.invalid/northstar/orders-api@sha256:<APPROVED_IMAGE_DIGEST>
~~~

Không tạo/đưa private key vào repository hoặc image. `cosign.pub` là public verification material; trong keyless signing, trust policy xác định issuer/identity/fulcio/rekor claims theo môi trường. `cosign verify` chỉ có ý nghĩa khi trust root/identity constraints được kiểm và output gắn đúng subject digest.

### 8.3. Registry policy

- Push chỉ cho CI identity/release job cần thiết; pull chỉ cho workload/node identity.
- Tách quyền push, delete, retention administration và signing.
- Bật immutable tags nếu registry hỗ trợ; deploy theo digest ngay cả khi tag immutable.
- Audit push/pull/delete, auth failures, repository permission changes và token use.
- Không public anonymous pull cho private images.
- Quét image theo digest, kiểm OS/arch children và base image updates.
- Bảo vệ signing keys/KMS policies, rotate theo key lifecycle và kiểm verify path.
- Retention/garbage collection không xóa artifacts cần điều tra/legal hold.
- Có quarantine/deny promotion khi signature/provenance invalid hoặc scan coverage UNKNOWN.

### 8.4. Image identity: tag, index digest và child digest

Multi-platform image thường có OCI index trỏ tới các child manifests theo OS/architecture. Deployment pin index digest giúp reference bất biến, nhưng runtime chọn child manifest phù hợp node. SBOM/scan/attestation phải chỉ rõ subject/coverage; Pod `imageID` có thể hiển thị runtime-specific digest. Nếu không map được imageID với child digest đã duyệt, ghi UNKNOWN và yêu cầu registry/platform evidence.

### 8.5. Negative tests

- Image digest không có signature hợp lệ → admission deny.
- Signature có signer identity ngoài allowlist → deny.
- Provenance subject digest không khớp deployed digest → deny.
- SBOM/scan không gắn đúng subject hoặc platform không được scan → UNKNOWN/deny theo release policy.
- Registry push từ identity không được phép → audit alert và review.
- Mutable tag thay digest giữa approval và deployment → phát hiện mismatch.

## 9. Kubernetes workload: identity, privileges và filesystem

### 9.1. Pod Security baseline

Manifest dưới đây là **mẫu thiết kế**. Cần thay image digest bằng approved digest, điều chỉnh app port, health endpoints, resource sizing, namespace labels và volume permissions theo cluster. Không apply lên production từ bài học.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-prod
  labels:
    app.kubernetes.io/name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      os:
        name: linux
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        fsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/northstar/orders-api@sha256:<APPROVED_IMAGE_DIGEST>
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
      volumes:
        - name: tmp
          emptyDir:
            medium: Memory
            sizeLimit: 32Mi
~~~

Mẫu trên không tự cấu hình Secret manager integration, RBAC, NetworkPolicy hoặc admission. `runAsUser: 65532` cần tương thích với user/filesystem của image. `emptyDir` là writable mount có chủ đích; read-only rootfs không làm volume này read-only. Không thêm capabilities nếu chưa có requirement/owner.

### 9.2. Pod Security Standards và custom admission

Namespace có thể enforce PSS Restricted phù hợp Kubernetes version, nhưng upstream PSS không mặc định bắt `readOnlyRootFilesystem: true`. Nếu tổ chức yêu cầu rootfs RO, cần policy-as-code riêng. Kiểm Pod-level seccomp inheritance và container-level overrides; policy cần xét app/init/sidecar/ephemeral containers. Không kết luận chỉ từ main container.

### 9.3. ServiceAccount và RBAC least privilege

Nếu workload không cần gọi Kubernetes API, `automountServiceAccountToken: false` giảm token được mount mặc định. Nếu cần API access, chỉ cấp verbs/resources/namespaces thực sự cần, cân nhắc projected short-lived tokens với audience phù hợp. Không gán `cluster-admin` để khắc phục lỗi permission. Review cả RoleBinding/ClusterRoleBinding và identity của CI/deployer.

### 9.4. Secret management

- Không đưa Secret values vào Dockerfile, `ARG`, `ENV`, source, build log, SBOM hoặc evidence package.
- Lấy credential qua secret manager/workload identity hoặc cơ chế được platform phê duyệt.
- Scope secret theo workload/environment; rotate/revoke và audit access.
- Không mount toàn bộ secret store vào mọi container; chỉ expose key/path cần dùng.
- Nếu dùng Kubernetes Secret, bảo vệ etcd encryption/RBAC/audit theo platform policy; base64 không phải encryption.
- Không dùng Secret value thật trong lab; chỉ dùng placeholder metadata.

### 9.5. NetworkPolicy

Mặc định chỉ cho phép ingress từ gateway và egress tới DNS/database đã được duyệt. Ví dụ dưới đây là **mẫu cần chỉnh labels/ports/CNI**, không bảo đảm enforcement nếu CNI không hỗ trợ NetworkPolicy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-default-deny
  namespace: orders-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  policyTypes:
    - Ingress
    - Egress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-allow-required
  namespace: orders-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: api-gateway
      ports:
        - protocol: TCP
          port: 8080
  egress:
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
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data-services
          podSelector:
            matchLabels:
              app.kubernetes.io/name: orders-db
      ports:
        - protocol: TCP
          port: 5432
~~~

Kubernetes NetworkPolicy rules là additive giữa policies chọn cùng Pod; cần kiểm selector, DNS topology, service routing, egress gateway, node-local services và CNI. Nếu database không chạy trong cluster, dùng IPBlock/CIDR được network owner phê duyệt hoặc egress gateway policy; không đoán CIDR. Policy không thay TLS/authentication ở ứng dụng.

### 9.6. Admission policy checks

Admission cần xác minh tối thiểu:

- Image reference pin digest; registry/namespace được phép.
- Signature và provenance subject/trusted identity khớp digest.
- SBOM/scan attestation tồn tại và đáp ứng policy coverage/threshold.
- Linux Pod không privileged, non-root, seccomp không Unconfined, drop ALL, no-new-privileges.
- Root filesystem RO theo custom policy nếu tổ chức yêu cầu.
- ServiceAccount/automount/RBAC, host namespaces, hostPath và volume mounts hợp lệ.
- Exceptions có ID, scope, approver và expiry.

PSS Restricted hỗ trợ một số Linux security controls nhưng không kiểm mọi mục trên và không tự bắt rootfs RO. Admission deny/warn/audit cần ghi decision ID, rule ID, engine revision và reason; timeout/fail-open phải được phân biệt với allow.

## 10. Kiểm chứng end-to-end sau deploy

### 10.1. Ba tầng bằng chứng

1. **Declared:** manifest, image reference, policy labels, CI release record.
2. **Effective:** Pod UID/containerID/node/imageID, process UID, seccomp/capability state, mountinfo, NetworkPolicy/CNI and admission engine revision.
3. **Behavioral:** app health, allowed gateway/database paths, denied unauthorized egress, denied rootfs writes and approved writable temp path.

Một YAML đúng không chứng minh kernel đã enforce; một `Seccomp: 2` không chứng minh profile/rules cụ thể; một write failure không tự chứng minh rootfs RO nếu không có positive control cùng UID/path.

### 10.2. Lệnh read-only quan sát Pod

~~~sh
kubectl config current-context
kubectl -n orders-prod get pods -o wide
kubectl -n orders-prod get pod <POD_NAME> -o jsonpath='{.metadata.uid}{"\n"}{.spec.serviceAccountName}{"\n"}{range .spec.containers[*]}{.name}{"\t"}{.image}{"\n"}{end}{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\n"}{end}'
kubectl -n orders-prod describe pod <POD_NAME>
kubectl -n orders-prod logs <POD_NAME> --all-containers --since=15m
~~~

Chỉ chạy trong cluster lab được cấp. Không đọc env values, Secret objects, service-account token hoặc full annotations không cần thiết. Redact resource names/metadata nhạy cảm trước khi chia sẻ evidence.

### 10.3. Runtime status (chỉ sandbox)

Nếu giảng viên cung cấp test image có `sh`/`grep` và Pod lab được phép exec, chỉ đọc trường process status không nhạy cảm:

~~~sh
kubectl -n container-security-lab exec <LAB_POD> -c probe -- \
  sh -c 'grep -E "^(Uid|Gid|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):" /proc/self/status'
~~~

Không exec vào production hoặc Pod chứa credentials. Nếu image distroless không có shell, dùng approved runtime telemetry/CRI evidence; không cài debug tools vào production image.

### 10.4. Filesystem tests

Trong Pod sandbox disposable, thiết kế:

- Same-UID positive control với rootfs RW: ghi vào path được phép (ví dụ `/tmp`) thành công.
- Rootfs RO không có mount ở path đó: cùng UID/image ghi thất bại với mount evidence phù hợp.
- Rootfs RO + emptyDir/tmpfs được duyệt: ghi được tại `/work` hoặc `/tmp` mount.
- Paths khác ngoài allowlist không ghi được; không dùng hostPath.

Phân biệt `EROFS` với `EACCES`/`EPERM`; thu mountinfo và permissions. Không coi `touch /etc/x` thất bại dưới non-root là chứng minh read-only rootfs.

### 10.5. Network tests

Trong sandbox có test endpoints do giảng viên cấp:

- Gateway → app port được phép.
- App → database endpoint/port được phép.
- App → một test endpoint không nằm trong allowlist bị deny.
- DNS hoạt động theo kiến trúc cluster.

Không scan mạng, không thử địa chỉ bên ngoài và không dùng endpoint production. Nếu CNI không enforce NetworkPolicy, ghi UNKNOWN và nêu network enforcement point khác.

## 11. Workload identity, RBAC và secrets

### 11.1. Bắt đầu từ nhu cầu API thật

Nếu `orders-api` chỉ truy cập database và secret manager, nó có thể không cần gọi Kubernetes API. Trong trường hợp đó:

- Đặt `automountServiceAccountToken: false`.
- Không tạo Role/RoleBinding chỉ để “cho đủ hồ sơ”.
- Dùng workload identity được platform cấp với audience, subject và namespace scope cụ thể nếu secret manager cần xác thực workload.
- Không dùng một identity chung cho mọi namespace/service.

Nếu ứng dụng cần đọc một ConfigMap qua Kubernetes API, chỉ cấp quyền `get` cho đúng resource/name nếu authorization mechanism hỗ trợ `resourceNames`; không cấp `list`/`watch` hoặc quyền đọc Secrets nếu không cần.

### 11.2. Ví dụ RBAC hẹp (chỉ khi app thật sự cần ConfigMap API)

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: orders-prod
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-api-config-reader
  namespace: orders-prod
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-runtime-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-config-reader
  namespace: orders-prod
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: orders-prod
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-api-config-reader
~~~

Đây là ví dụ cho ứng dụng cần API access, không phải khuyến nghị bật token automount. Nếu dùng token, cần cấu hình projected short-lived token và cách mount/refresh cụ thể; trường `automountServiceAccountToken: false` không tự tạo token riêng cho ứng dụng. Review authorization bằng policy và audit, không đưa token vào report.

### 11.3. Secret lifecycle

| Giai đoạn | Câu hỏi | Evidence |
| --- | --- | --- |
| Provision | Ai tạo credential, từ source of truth nào? | Secret manager metadata, owner |
| Access | Workload identity nào được đọc? | IAM binding/access event |
| Delivery | Credential được mount/inject ở đâu? | Pod/CSI config, mount metadata |
| Use | App có thực sự cần credential nào? | App config inventory, DB audit metadata |
| Rotation | Khi nào đổi/revoke? | Rotation event, version ID, consumer rollout |
| Incident | Khi nghi lộ credential, ai revoke và kiểm downstream? | Incident timeline, revoke confirmation |
| Disposal | Credential cũ và evidence được xử lý thế nào? | Retention/disposition record |

Không ghi Secret payload, token hoặc private key vào hồ sơ. Lưu reference/version ID, scope, owner và access metadata. Nếu Secret đã xuất hiện trong Git/image/log, coi là exposed: revoke/rotate ở source of truth và kiểm downstream use; xóa commit/file không thu hồi credential.

### 11.4. Secret volume và filesystem

Nếu dùng CSI Secret Store hoặc projected volume, giới hạn container nào được mount, path nào, read-only semantics và file permissions. Rootfs RO không chặn process đọc secret đã mount nếu UID được quyền. Không mount toàn bộ secret store cho sidecar không cần; không chia sẻ writable volume với container không cùng trust.

### 11.5. Evidence tối thiểu

Lưu workload identity subject/audience, IAM policy revision, Secret reference/version (không value), access event ID, timestamp, rotation record và consumer scope. Đối chiếu với Pod UID/containerID và deployment revision. Thiếu access logs thì ghi UNKNOWN, không khẳng định “không ai đọc”.

## 12. Runtime monitoring và incident response

### 12.1. Tín hiệu cần theo dõi

| Lớp | Tín hiệu | Correlation keys |
| --- | --- | --- |
| Process | Shell/debug tool bất thường, child process ngoài baseline | Pod UID, containerID, parent PID, image digest |
| Filesystem | Write vào path không nằm allowlist, executable mới | Container ID, mount, file path/hash, UID |
| Network | DNS/egress tới destination mới, byte spike | Pod UID, node, destination, flow ID |
| Kubernetes API | ServiceAccount gọi verb/resource ngoài nhu cầu | Principal, auditID, namespace, response |
| Registry | Push/delete/manifest change bất thường | Actor, repository, digest, timestamp |
| Node/runtime | Runtime daemon/config change, node agent offline | Node UID, kernel/CRI version, alert ID |
| Evidence pipeline | Collector gap, hash mismatch, retention change | Source, time window, package ID |

### 12.2. Baseline và alert quality

Baseline cần lấy từ release đã duyệt và workload behavior thực tế; không chỉ allowlist mọi process hiện đang chạy vì có thể đã chứa hoạt động độc hại. Alert nên có rule ID, severity, source, timestamp, Pod UID/containerID, image digest, principal, evidence reference và playbook. Tuning false positives phải có owner/change record; không hạ severity để che telemetry gap.

### 12.3. Phân loại finding và incident

- **Configuration finding:** policy thiếu/sai nhưng chưa có bằng chứng exploit; mở remediation theo SLA.
- **Suspicious activity:** hành vi bất thường chưa xác minh; triage, preserve logs và tăng scope review.
- **Suspected compromise:** có bằng chứng kết hợp như process trái phép, API access thành công, egress bất thường hoặc digest thay đổi ngoài pipeline; kích hoạt IR theo ngưỡng.
- **Confirmed incident:** evidence xác nhận unauthorized access/execution/data impact hoặc persistence.

Một CVE, policy violation hoặc alert riêng lẻ không tự chứng minh compromise. Ngược lại, không chờ đủ toàn bộ attack chain mới escalate nếu có host/control-plane/data risk nghiêm trọng.

### 12.4. Quy trình phản ứng

1. **Detect/activate:** xác định alert, scope, severity, IC và response owners.
2. **Triage:** nối Pod UID/containerID/node/image digest, ServiceAccount, registry/CI identity, audit và flow logs.
3. **Preserve:** lưu logs/metadata/process/runtime evidence, source/time/hash/custody trước khi xóa/restart nếu an toàn.
4. **Contain:** giới hạn traffic/egress, pause promotion/rollout, isolate workload theo runbook và availability trade-off.
5. **Eradicate:** xử lý image/source/CI credential/RBAC/Secret/node persistence; không chỉ restart Pod.
6. **Recover:** redeploy từ clean approved digest, verify signature/provenance/SBOM, canary và functional/security checks.
7. **Review:** root cause, blast radius, evidence gaps, owner/deadline và detection improvements.

### 12.5. Quyết định containment

| Tình huống | Hành động có thể xem xét | Rủi ro cần cân bằng |
| --- | --- | --- |
| Image digest không khớp release | Pause promotion/pull theo registry plan, tìm mọi consumer | Availability, image cache và rollback target |
| ServiceAccount bị lạm dụng | Hạn chế RBAC/identity, revoke token/credential | App dependencies và token rotation |
| Egress đáng ngờ | Isolate egress/namespace theo CNI runbook | DNS/logging/IR access có thể bị cắt |
| Node compromise | Drain/replace/reimage theo platform incident plan | Nhiều workload bị ảnh hưởng, volatile evidence |
| Evidence collector gap | Preserve nguồn gốc, phục hồi collector và ghi gap | Không làm sai timeline, không tuyên bố coverage đầy đủ |

Các thao tác trên là quyết định của IC/platform owner trong incident thật; lab chỉ làm tabletop hoặc sandbox. Không xóa Pod/image/registry layers trước khi preserve evidence và phê duyệt.

## 13. Quản trị policy và evidence chain

### 13.1. Policy có phiên bản

Mỗi control cần ID, owner, scope, requirement, enforcement point, test oracle, policy source commit, release ID, bundle digest, approver, effective-from/effective-to và rollback target. Phân biệt:

- Git commit: snapshot source.
- Policy release/version: nhãn phát hành theo quy ước tổ chức.
- Bundle digest: định danh byte content.
- Engine revision: version mà admission/controller thực sự load.
- Kubernetes `resourceVersion`: token quản lý object concurrency, không phải policy release.
- Image digest: định danh image/index/child, không phải policy version.

Một PR merge không chứng minh cluster đã áp policy. Cần deployment/engine status và decision records cho request thực tế.

### 13.2. Admission decision và Kubernetes audit

Kubernetes audit policy chọn API events/stages/levels được ghi; admission policy đánh giá request và allow/deny/warn. Hai nguồn bổ sung nhau nhưng không thay thế:

- Admission record: request/decision/rule/engine revision nếu engine cung cấp.
- API audit event: principal, verb, resource, namespace, response status và auditID theo audit policy.
- Controller/deployment record: policy bundle/engine version đã rollout.
- Runtime telemetry: Pod UID/containerID/node/imageID, process, mounts và network.

Không kết luận request được allow bởi policy chỉ từ HTTP 200; có thể admission không match, webhook timeout/fail-open hoặc request được xử lý bởi engine version khác.

### 13.3. Exception có thời hạn

Mỗi exception cần ID, control ID, exact workload/container/image digest scope, reason, risk owner, approver, compensating controls, approved-at, expiry và review date. Exception hết hạn phải được loại khỏi matching hoặc gia hạn qua review; không mở whitelist namespace rộng. Decision log cần ghi exception ID khi áp.

### 13.4. Evidence package

Một evidence package nên gồm:

1. Control catalog và threat model revision.
2. PR/commit approvals, build provenance và release manifest.
3. Image digest, SBOM, scanner report/DB timestamp, signature/attestation verification.
4. Registry access events và image promotion history.
5. Kubernetes manifests, namespace PSA labels/version, admission config/revision/decision.
6. RBAC/ServiceAccount/Secret metadata/NetworkPolicy evidence (không có secret values).
7. Pod UID/containerID/node/imageID, runtime status, mountinfo và test results.
8. Runtime alerts, triage/incident record, containment/recovery validation.
9. Exception/risk acceptance records và residual risk.
10. Evidence manifest, hashes/signature, collector identity, UTC times, retention/access controls.

### 13.5. Integrity và chain of custody

Hash giúp kiểm bytes không đổi kể từ lúc hash, không chứng minh nguồn ban đầu trung thực. Lưu original, source query/method, collector identity, collection time, event time, SHA-256, storage reference và access/transfer history. Redacted copy có evidence ID/hash riêng và reference về original; không chỉnh sửa file gốc để che dữ liệu.

### 13.6. Evidence manifest mẫu

~~~yaml
packageId: NORTHSTAR-SECURITY-DOSSIER-001
scope:
  service: orders-api
  environment: sandbox
  periodUtc: "2026-12-01T00:00:00Z/2026-12-02T00:00:00Z"
controls:
  - SCM-001
  - IMG-001
  - SBOM-001
  - SIGN-001
  - POD-001
  - FS-001
  - NET-001
  - AUD-001
artifacts:
  - evidenceId: EV-BUILD-001
    type: build-provenance
    source: ci-run
    sha256: "<FULL_SHA256>"
    collectedAtUtc: "<TIMESTAMP>"
  - evidenceId: EV-SBOM-001
    type: cyclonedx-sbom
    subjectDigest: "sha256:<IMAGE_DIGEST>"
    sha256: "<FULL_SHA256>"
    collectedAtUtc: "<TIMESTAMP>"
  - evidenceId: EV-ADMISSION-001
    type: admission-decision
    policyRelease: "<POLICY_RELEASE>"
    requestId: "<REQUEST_ID>"
    sha256: "<FULL_SHA256>"
    collectedAtUtc: "<TIMESTAMP>"
gaps:
  - source: runtime-arm64
    status: UNKNOWN
    owner: platform-security
    due: "<DATE>"
retention:
  class: approved-security-evidence
  storeRef: "<RESTRICTED_STORE_REFERENCE>"
  accessGroup: security-auditors
~~~

Đây là schema học tập, không phải định dạng bắt buộc của vendor. Digest/timestamp/store placeholders không phải giá trị thật. Manifest thực phải được validate, ký nếu policy yêu cầu, bảo vệ access và giữ reference tới raw source.

### 13.7. Quy tắc kết luận

- **PASS:** test bắt buộc đã chạy trong scope, expected/actual khớp, evidence đáng tin và còn nguyên.
- **FAIL:** control bắt buộc vi phạm hoặc artifact/resource không đạt policy.
- **UNKNOWN:** chưa chạy, unsupported platform, log gap, thiếu identity/digest hoặc không xác minh được decision.
- **NOT APPLICABLE:** có rationale/approval và scope rõ; không thay cho việc ghi coverage gap.

Không biến UNKNOWN thành PASS. Không ghi “compliant” chung nếu chỉ kiểm một Pod/architecture; phải nêu workload, image digest, cluster/node pool, time window và phần chưa bao phủ.

## 14. Kế hoạch thực hành tích hợp

Capstone được chia thành các lab tuần tự. Học viên có thể làm bằng fixtures offline nếu không có sandbox; runtime labs chỉ chạy trên môi trường được cấp phép.

| Lab | Chủ đề | Đầu vào | Đầu ra/evidence |
| --- | --- | --- | --- |
| A | Threat model | Scenario Northstar Orders | Asset map, trust boundaries, STRIDE, risk register |
| B | Control mapping | Risk register | Control traceability matrix, test oracle |
| C | Secure build | Source/lockfiles/Dockerfile | Build record, image digest, review checklist |
| D | SBOM/scan/sign | Approved image fixture | SBOM, scan report, signature/provenance verification |
| E | Kubernetes policy | Hardened Pod/Deployment | Manifest, RBAC, NetworkPolicy, admission results |
| F | Runtime validation | Disposable Pod | UID/caps/seccomp/mount/network/health evidence |
| G | Incident tabletop | Synthetic alert/audit data | Timeline, severity, containment, recovery decisions |
| H | Audit dossier | Tất cả evidence IDs | Evidence manifest, final report, sign-off/UNKNOWN gaps |

### 14.1. Thời lượng gợi ý

Một nhóm có thể dành 1–2 giờ cho threat model/control mapping, 2–3 giờ cho build và supply chain, 2 giờ cho Kubernetes/runtime, 1 giờ cho incident tabletop và 1 giờ cho evidence dossier. Thời lượng phụ thuộc công cụ, không phải SLA hoặc yêu cầu hoàn thành production.

### 14.2. Quy tắc nhóm

Chia vai trò; mỗi lab có author, reviewer và evidence owner. Ghi lại tool/version/context, tránh dùng chung tài khoản admin. Chỉ dùng test data. Khi lab bị chặn bởi thiếu quyền/tool/feature, lưu lý do và chuyển sang offline/static path; không tự mở rộng quyền.

## 15. Lab A — Threat model cho Northstar Orders

### 15.1. Nhiệm vụ

Trong nhóm 2–4 người, lập:

1. Asset inventory tối thiểu A-01 đến A-10, bổ sung asset đặc thù nếu có.
2. Sơ đồ trust boundaries/source-to-runtime data flow.
3. Tối thiểu tám abuse cases; mỗi case có threat actor, precondition, entry point, impact.
4. Risk score theo thang likelihood/impact của lớp học; giải thích assumption.
5. Preventive/detective controls, evidence source, owner và residual risk.
6. Ba câu hỏi chưa biết cần product/platform/security owner trả lời trước release.

### 15.2. Dataset giả định

- CI workflow có quyền push staging image; signing identity tách riêng.
- App chỉ cần kết nối database và secret manager, không cần Kubernetes API.
- Registry có immutable digest và audit log nhưng child digest mapping chưa được kiểm tra.
- Cluster dùng Linux amd64; có một node pool arm64 chưa có runtime conformance evidence.
- Admission policy yêu cầu non-root/drop ALL/RuntimeDefault; custom rootfs rule đang ở audit mode.
- NetworkPolicy CNI support đã được platform owner xác nhận, nhưng DNS label cần kiểm trong cluster.
- Audit collector có một khoảng mất log 10 phút trong tuần trước.

### 15.3. Expected result

Threat model phải xác định CI credential, signing identity, registry digest, workload identity, Secret, node kernel và evidence store là tài sản/trust boundaries. Risk list phải bao gồm artifact substitution, excessive privilege, Secret overexposure, uncontrolled egress và audit gap. Không được kết luận arm64/10-minute log window là PASS; ghi UNKNOWN với owner.

### 15.4. Evidence

`EV-TM-001`: threat model revision, reviewer, assumptions, risk register, diagram source và timestamp. Nếu dùng điểm risk, lưu rubric nội bộ và rationale.

### 15.5. PASS criteria

Không có asset quan trọng không owner; mỗi threat có control/detection/evidence mapping; trust boundaries và UNKNOWN gaps được nêu; không dùng giả định để che thiếu dữ liệu.

## 16. Lab B — Control traceability và test oracle

### 16.1. Nhiệm vụ

Chọn ít nhất tám controls từ ma trận mục 5, ánh xạ với risk IDs và viết test cases trước khi chạy. Mỗi case phải có:

- Preconditions và scope.
- Input/resource identity.
- Expected allow/deny/result.
- Actual result field (để trống trước khi chạy).
- Evidence source/ID/collector/time.
- PASS/FAIL/UNKNOWN logic.
- Owner và remediation path.

### 16.2. Expected result

Một test image signature phải kiểm digest và signer identity; một test Pod privilege phải kiểm mọi container/init/sidecar; filesystem test phải có positive control cùng UID; network test phải có allowed và denied paths; audit test phải kiểm completeness/time window. Không được dùng scanner report làm bằng chứng signature hoặc admission record làm bằng chứng kernel runtime.

### 16.3. Evidence

`EV-CTRL-001`: control matrix, test oracle, reviewer và version. Mỗi test có ID liên kết tới control ID; không đặt tất cả kết quả vào một ô “Security passed”.

### 16.4. PASS criteria

Reviewer độc lập có thể đọc test oracle và biết trước kết quả mong đợi, phạm vi và bằng chứng nào đủ để kết luận.

## 17. Lab C — Secure build và provenance

### 17.1. Mục tiêu

Tạo một image sandbox từ source đã review, xác minh build context/Dockerfile và ghi provenance. Lab chỉ build/push vào registry sandbox nếu giảng viên đã cấp quyền. Không dùng production token, không build source không tin cậy và không đặt secret vào build args.

### 17.2. Nhiệm vụ

1. Ghi source repository/ref/commit SHA, PR approval và lockfile hashes.
2. Review `.dockerignore`, base image source/digest, build/runtime stage và `USER`.
3. Xác nhận build runner ephemeral/isolated và identity chỉ có quyền cần thiết.
4. Nếu dependency private cần auth, dùng BuildKit secret mount; kiểm build logs/layers không chứa secret value.
5. Build multi-platform chỉ cho architectures được yêu cầu và có toolchain tương thích.
6. Ghi final image digest, build tool versions, build parameters, builder identity và provenance reference.

### 17.3. Lệnh mẫu

~~~sh
# Chỉ trên sandbox; registry/namespace và builder được giảng viên cấp.
docker buildx version
docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=max \
  --sbom=true \
  --tag <SANDBOX_REGISTRY>/northstar/orders-api:<LAB_TAG> \
  --push .
~~~

Không chạy nếu placeholder chưa thay, context sai hoặc registry chưa được cấp. Nếu cần giữ attestation trong registry, xác minh behavior của Buildx/registry version; không giả định mọi `--load` path lưu attestations giống `--push`. Sau build, resolve digest bằng registry tooling đã duyệt và lưu output/provenance. Không dùng mutable tag làm identity duy nhất.

### 17.4. Kiểm tra image metadata

~~~sh
docker image inspect <APPROVED_LOCAL_IMAGE_ID> \
  --format '{{.Id}} {{.Os}} {{.Architecture}} {{json .Config.User}}'
~~~

Lệnh local inspect không chứng minh registry index/child digest hoặc signature. So sánh final image config user với expected non-root; nếu image distroless không có shell, không thêm shell chỉ để test.

### 17.5. Expected result

- Build đến từ reviewed commit và lockfiles.
- Final image nhỏ hơn builder stage, runtime user non-root.
- Không có `.env`, token, private key hoặc build credential trong image history/layers/logs.
- Provenance ghi source, builder, build parameters và subject digest.
- Build thất bại nếu secret scan/policy gate fail.

### 17.6. Evidence

`EV-BUILD-001`: PR/commit approvals, CI run ID, runner identity, Dockerfile review, Buildx version, build log redacted, final digest, provenance reference/hash và test status.

### 17.7. PASS criteria

Reviewer có thể nối source commit → builder → final digest → provenance. Nếu registry digest hoặc provenance chưa lấy được, phần artifact identity là UNKNOWN dù build command exit 0.

## 18. Lab D — SBOM, scan, sign và registry verification

### 18.1. Mục tiêu

Tạo và kiểm inventory/vulnerability evidence trên **đúng image digest** vừa build ở Lab C. Xác minh signature/attestation và registry permissions bằng công cụ được duyệt. Nếu không có registry sandbox hoặc signing identity, dùng fixtures offline và ghi NOT EXECUTED cho phần registry.

### 18.2. Nhiệm vụ

1. Generate CycloneDX hoặc SPDX SBOM.
2. Xác minh SBOM subject là final image digest/selected platform.
3. Scan vulnerability; lưu scanner version, database update time, config và raw report.
4. Áp threshold/risk policy; mỗi waiver có CVE/component/digest/owner/expiry.
5. Ký image digest bằng approved signing identity/KMS hoặc keyless trust identity.
6. Verify signature theo trusted issuer/subject/key; kiểm attestation subject và predicate.
7. Ghi registry push/pull audit events, role separation và immutable digest.

### 18.3. Lệnh mẫu

~~~sh
syft <SANDBOX_REGISTRY>/northstar/orders-api@sha256:<IMAGE_DIGEST> \
  -o cyclonedx-json=sbom.cdx.json

trivy image --scanners vuln --severity HIGH,CRITICAL \
  --format json --output trivy-report.json \
  <SANDBOX_REGISTRY>/northstar/orders-api@sha256:<IMAGE_DIGEST>

cosign sign --key <KMS_KEY_URI> \
  <SANDBOX_REGISTRY>/northstar/orders-api@sha256:<IMAGE_DIGEST>

cosign verify --key cosign.pub \
  <SANDBOX_REGISTRY>/northstar/orders-api@sha256:<IMAGE_DIGEST>
~~~

Các lệnh trên là minh họa; thay placeholder và kiểm tool version, trust policy, registry integration trước khi chạy. Không export private key. Lưu scanner DB timestamp độc lập với thời điểm scan. Nếu scanner không hỗ trợ selected architecture, verdict UNKNOWN thay vì “không có CVE”.

### 18.4. Decision exercise

Giả sử scanner report có:

| Finding | Component | Severity | Fix | Evidence |
| --- | --- | --- | --- | --- |
| CVE-A | base-library 1.2 | Critical | 1.4 | Reachable in app path |
| CVE-B | test-tool 0.9 | High | 1.0 | Tool không có trong final image |
| CVE-C | runtime-lib 2.1 | High | None | Vendor advisory cho thấy platform không affected |
| Coverage | arm64 child | UNKNOWN | N/A | Scanner chưa hỗ trợ |

Expected decisions:

- CVE-A: block release/rebuild trước promote, trừ emergency risk acceptance theo authority riêng.
- CVE-B: xác minh package có thực sự thuộc final image; không suppress nếu SBOM cho thấy package runtime.
- CVE-C: chỉ exception/VEX khi có vendor evidence, scope đúng digest/platform, approver và expiry.
- arm64: UNKNOWN, cần scanner/platform owner bổ sung; không gộp thành PASS.

### 18.5. Negative verification cases

- Thay digest trong verification command → chữ ký/attestation phải không match.
- Dùng public key/trust identity ngoài allowlist → verification fail.
- SBOM subject digest khác image → hồ sơ bị từ chối.
- Image tag trỏ digest khác sau approval → phát hiện mismatch.
- Registry push/delete từ identity không được phép → audit alert/review.

### 18.6. Evidence

`EV-SUPPLY-001`: image index/child digest mapping, SBOM hash/subject, scan report + scanner/DB version, VEX/waivers, signature verify output, provenance/attestation, registry event IDs và timestamps.

### 18.7. PASS criteria

Mọi kết quả gắn immutable digest và đúng platform; signer identity được trust policy xác minh; scanner coverage rõ; findings được xử lý/waive hợp lệ; unsupported platform được ghi UNKNOWN.

## 19. Lab E — Kubernetes policy và admission validation

### 19.1. Mục tiêu

Đối chiếu workload manifest với control matrix; kiểm các security fields, ServiceAccount, RBAC, NetworkPolicy và admission decisions trong sandbox. Không deploy Pod không an toàn. Sử dụng server-side dry-run hoặc fixtures offline nếu không có cluster test.

### 19.2. Nhiệm vụ

1. Kiểm Pod-level seccomp và mọi container-level override.
2. Kiểm non-root, privileged=false, `allowPrivilegeEscalation: false`, `capabilities.drop: ALL`.
3. Kiểm `readOnlyRootFilesystem: true` theo custom policy; liệt kê mọi writable volume mounts.
4. Kiểm ServiceAccount token automount, Role/RoleBinding và quyền cluster-level.
5. Kiểm Secret references, secret-manager identity và access scope; không đọc giá trị.
6. Kiểm NetworkPolicy selector, ingress/egress, DNS và database dependencies.
7. Kiểm image digest/signature/provenance admission rules.
8. Lưu PSA labels/version, admission engine revision, operation, request ID và result.

### 19.3. Static review

Tạo bảng cho từng container:

| Container | UID/GID | Seccomp | Capabilities | NNP | Rootfs | Writable mounts |
| --- | --- | --- | --- | --- | --- | --- |
| app | 65532 | RuntimeDefault | drop ALL | false escalation | RO | `/tmp` tmpfs/emptyDir |
| init | 65532 (verify) | inherited/explicit | drop ALL | false escalation | RO | none unless justified |
| sidecar | owner-defined non-root | explicit/inherited | drop ALL | false escalation | RO | only approved socket/tmp |

Giá trị trong bảng là target; cần actual manifest/Pod data để điền observed state. Nếu không có init/sidecar, ghi NOT PRESENT.

### 19.4. Admission dry-run (sandbox)

~~~sh
kubectl config current-context
kubectl apply --dry-run=server -f orders-api-hardened.yaml
kubectl apply --dry-run=server -f orders-api-negative-privileged.yaml
~~~

Chỉ dùng namespace lab và manifests không chứa secrets. Negative fixture cố ý có `privileged: true` hoặc thiếu required capability drop để kiểm policy; không apply thật. Nếu namespace chỉ warn/audit, request có thể accepted kèm warning. Nếu webhook không hỗ trợ dry-run hoặc timeout, ghi NOT EXECUTED/UNKNOWN, không suy policy đã PASS.

### 19.5. Expected result

- Hardened fixture được accepted theo policy đang enforce.
- Privileged/missing-control fixture bị deny bởi rule có thể xác định, hoặc ghi rõ nếu policy chỉ warn/audit.
- Không có custom rootfs rule thì không được tuyên bố PSS Restricted đã kiểm rootfs RO.
- RBAC không cấp quyền thừa; nếu workload không cần API, token automount tắt.
- Network allowlist có positive/negative paths và CNI enforcement evidence.

### 19.6. Evidence

`EV-K8S-001`: manifest hashes, namespace labels, Kubernetes version, admission request/response, auditID, engine/policy revision, RBAC/NetworkPolicy review và known limitations.

### 19.7. PASS criteria

Policy review bao gồm mọi containers và exceptions; positive/negative decisions được lưu đúng source; admission evidence không bị diễn giải thành runtime proof.

## 20. Lab F — Runtime validation trên Pod disposable

### 20.1. Mục tiêu

Xác minh process identity, seccomp/capability state, no-new-privileges, filesystem behavior, writable paths và app health sau khi Pod đã được admit. Chỉ chạy trên Linux sandbox với image test đã duyệt. Nếu không có node/runtime access, dùng platform-provided telemetry và ghi scope.

### 20.2. Preconditions

- Namespace sandbox, kube context và image digest đã được xác nhận.
- Pod disposable được platform/giảng viên cấp; không chứa Secret value hoặc dữ liệu thật.
- Test image có utilities cần thiết; image production distroless không bị thay đổi để thêm shell.
- Node OS/arch/kernel/CRI và policy revision được ghi.
- Cleanup được phép và evidence đã lưu.

### 20.3. Runtime checks

| Kiểm tra | Expected | Evidence |
| --- | --- | --- |
| UID/GID | UID khác 0, đúng service identity | `/proc/self/status`, `id`, Pod spec |
| Seccomp | Filter mode theo baseline | `Seccomp` field + runtime/profile identity |
| Capabilities | Drop ALL; masks phù hợp policy | CapInh/Prm/Eff/Bnd/Amb |
| No-new-privileges | `NoNewPrivs: 1` | Process status |
| Rootfs | Read-only mount | Mountinfo + same-UID write test |
| Writable temp | Approved tmpfs/emptyDir ghi được | Mountinfo, positive test |
| Network | Required path allow, unapproved path deny | CNI/flow logs, sandbox connectivity |
| App | Readiness/liveness/functional smoke test | Pod status, app logs, SLO |

### 20.4. Filesystem positive/negative controls

Thiết kế ba phép thử cùng image/UID:

1. Rootfs RW control: một path trên rootfs vốn writable cho UID phải ghi thành công.
2. Rootfs RO, không có mount tại path đó: cùng thao tác phải bị từ chối.
3. Rootfs RO với writable mount riêng: path được allow ghi thành công, rootfs còn lại vẫn RO.

Phân biệt `EROFS` với `EACCES`/`EPERM`. Không chọn `/etc` dưới non-root làm positive control vì DAC có thể chặn dù rootfs RW. Không mount host paths.

### 20.5. Seccomp/capability interpretation

`Seccomp: 2` cho biết process ở filter mode, không cho biết profile identity hoặc mọi syscall bị deny. `CapEff` khác `CapBnd`; non-root không đồng nghĩa capability sets bằng zero. Nếu không có syscall-specific test được duyệt, ghi seccomp rule-level assurance là UNKNOWN/PARTIAL theo control criteria.

### 20.6. Expected result

Pod chạy UID non-root, no-new-privileges được bật, capability sets không vượt allowlist, seccomp theo policy, rootfs write bị deny và writable path được duyệt vẫn hoạt động. Application health phải ổn sau hardening. Nếu process crash trước khi probe chạy, runtime assertions chưa thực hiện được; ghi UNKNOWN cho các assertions đó.

### 20.7. Evidence

`EV-RUNTIME-001`: cluster/node/runtime metadata, Pod UID/containerID, imageID/digest mapping, process status (redacted), mountinfo, write tests, network flow IDs, app health và test timestamp.

### 20.8. Cleanup

Chỉ xóa đúng Pod lab theo lệnh được cấp sau khi lưu evidence. Không dùng `kubectl delete --all`, không prune registry, không restart production Pod và không xóa resource có thể là evidence trong incident.

## 21. Lab G — Incident tabletop: image digest thay đổi và runtime anomaly

### 21.1. Bối cảnh

Một synthetic alert được tạo cho Northstar Orders:

~~~text
10:00:00Z CI build release R-204, approved commit C-204
10:02:00Z Registry push actor ci-orders, image index digest sha256:INDEX-A
10:03:00Z Signature verification PASS for INDEX-A
10:04:00Z Admission policy release ctr-policy-v4.2.0 loaded on cluster A
10:10:00Z Deployment revision 204 requests image by digest INDEX-A
10:11:00Z Pod UID POD-204A starts on Linux amd64 node node-17
10:14:10Z Runtime alert: unexpected shell child process in container orders-api
10:14:12Z DNS query to telemetry.example.invalid
10:14:18Z Egress bytes rise above application baseline
10:15:02Z Kubernetes audit: orders-api ServiceAccount GET secrets response=403
10:17:00Z Registry audit: actor unknown-ci pushes tag release-204 to digest INDEX-B
10:18:00Z New Pod UID POD-204B references tag release-204
10:19:00Z Signature verification for INDEX-B: FAILED
10:20:00Z Evidence collector reports 6-minute ingestion delay
~~~

Các domain/IP/IDs là synthetic; `.invalid` không phải IOC thật. Log mô tả dấu hiệu đáng nghi nhưng không chứng minh mọi dữ kiện là nguyên nhân cùng một actor. `GET secrets` với 403 cho biết request cụ thể bị từ chối theo record; không chứng minh Secret đã bị đọc.

### 21.2. Nhiệm vụ của nhóm

1. Phân loại event/alert/finding/suspected incident/confirmed incident.
2. Chọn severity ban đầu theo impact, privilege, image integrity, data sensitivity và uncertainty.
3. Xác định IC, IR lead, platform, app, registry, identity/data và evidence owners.
4. Correlate Pod UID/containerID/node/image digest/Deployment revision/registry actor.
5. Nêu evidence cần preserve trước restart/delete/rollout.
6. Đề xuất containment có kiểm soát, availability trade-offs và approver.
7. Xác định credential nào cần rotate/revoke dựa trên exposure evidence.
8. Xác minh scope ở clusters/nodes/workloads khác dùng chung image/builder/credentials.
9. Xây recovery plan từ clean immutable digest và retest controls.
10. Nêu evidence gaps do collector delay và không suy diễn rằng thiếu logs là không có hoạt động.

### 21.3. Hướng phân tích

Chuỗi shell + DNS/egress anomaly cùng image/tag/digest mismatch và signature failure tạo cơ sở kích hoạt **suspected supply-chain/runtime incident** theo policy. Chưa có bằng chứng dữ liệu đã bị exfiltrate hoặc Secret đã bị đọc thành công. Audit 403 không phải successful access. Cần xác minh `POD-204B` có thật sự được tạo/admit hay chỉ có request/desired state; nếu Pod đã chạy, tìm imageID/child digest thực tế.

### 21.4. Containment decision

- Pause promotion/deploy của tag/digest không được xác minh; preserve registry manifest/audit/signature evidence.
- Tìm mọi Pods/clusters đang dùng `INDEX-B` hoặc child digest liên quan.
- Đánh giá isolate egress hoặc remove Pod khỏi traffic qua approved runbook, giữ DNS/logging/IR access nếu có thể.
- Pause rollout để tránh controller tạo thêm replicas từ tag mutable.
- Nếu nghi credential CI/registry/signing bị lộ, revoke/rotate theo owner; kiểm downstream sessions và actor logs.
- Không xóa image/Pod/node trước preserve evidence và IC/platform approval.

### 21.5. Recovery

1. Chọn approved digest `INDEX-A` chỉ sau khi verify artifact/registry integrity.
2. Nếu `INDEX-A` cũng bị ảnh hưởng, rebuild từ trusted source/base/builder và ký digest mới.
3. Re-generate SBOM/scan/provenance cho exact child digest/OS/arch.
4. Verify signer identity, admission policy revision và RBAC/Secret state.
5. Canary trên node pool mục tiêu, kiểm health/SLO, process/network/mount telemetry.
6. Theo dõi IOC/alert và credential use trong observation window.
7. Đóng incident sau root cause, blast radius, persistence, evidence gaps và residual risks được review.

### 21.6. Rubric

| Tiêu chí | Điểm |
| --- | ---: |
| Phân loại incident/severity có căn cứ | 2 |
| Correlation và evidence preservation | 2 |
| Containment có owner/availability trade-off | 2 |
| Supply-chain/credential scope và recovery | 2 |
| Evidence gaps/closure/post-incident actions | 2 |
| **Tổng** | **10** |

### 21.7. Evidence

`EV-IR-001`: synthetic timeline, severity rationale, role assignments, decision log, preserve list, containment/recovery plan, missing telemetry window và tabletop reviewer.

## 22. Lab H — Hoàn thiện security dossier và audit walkthrough

### 22.1. Mục tiêu

Tập hợp evidence từ Labs A–G thành một hồ sơ duy nhất, có thể trả lời các câu hỏi của auditor hoặc Incident Commander mà không cần dựa vào ký ức của người thực hiện.

### 22.2. Cấu trúc dossier

~~~text
NORTHSTAR-ORDERS-SECURITY-DOSSIER/
  00-executive-summary.md
  01-scope-and-assumptions.md
  02-threat-model/
    assets-and-dataflows.md
    stride-risk-register.csv
  03-control-matrix/
    controls.csv
    test-oracles.md
  04-build-and-supply-chain/
    source-approval-reference.txt
    build-provenance.json
    image-digest-record.txt
    sbom.cdx.json
    vulnerability-report.json
    signature-verification.txt
  05-kubernetes-and-runtime/
    workload-manifest.yaml
    admission-decisions.jsonl
    network-policy-review.md
    runtime-validation.json
  06-monitoring-and-incident/
    alert-coverage.md
    tabletop-timeline.txt
    incident-decisions.md
  07-evidence/
    evidence-manifest.yaml
    checksums.txt
    custody-log.csv
  08-exceptions-and-signoff/
    exceptions.csv
    residual-risks.md
    approvals.md
~~~

Đây là layout minh họa cho sandbox/evidence store được phép; không tạo thư mục này trong repository module đang học. Không commit raw Secret, kubeconfig, token, customer payload hoặc private key. Dossier production cần access control/retention riêng.

### 22.3. Câu hỏi audit walkthrough

Auditor hỏi:

1. Threat model nào đã xác định risk R-02 (untrusted image)?
2. Control SIGN-001 được enforce ở đâu và policy version nào?
3. Image digest nào được build, scan, sign và deploy?
4. SBOM subject có khớp selected platform/child digest không?
5. Ai approve vulnerability exception và expiry là khi nào?
6. Admission decision nào cho phép Pod UID được chọn?
7. Runtime evidence chứng minh UID/capabilities/seccomp/rootfs thế nào?
8. Writable mounts nào được cho phép và ai sở hữu?
9. ServiceAccount/Secret/network access có least privilege ra sao?
10. Incident tabletop đã phát hiện gap gì và ai chịu trách nhiệm khắc phục?

Mỗi câu trả lời phải dẫn tới control ID, evidence ID, source, timestamp, scope và limitation. Nếu chưa có nguồn, trả lời UNKNOWN và nêu kế hoạch bổ sung; không tạo bằng chứng sau sự kiện rồi ghi như đã tồn tại lúc đó.

### 22.4. Expected result

Một reviewer độc lập có thể đi từ threat/risk tới control, test, artifact/workload identity, evidence và sign-off. Hashes verify, originals có source references, redacted copies tách biệt, exception có scope/expiry, coverage gaps được công khai.

### 22.5. PASS criteria

Dossier có thể tái dựng release và quyết định policy trong time window; không có secret payload; không gộp PASS/UNKNOWN; mỗi evidence ID duy nhất, có owner/source/time/hash và custody.

## 23. Integrated release gate: quyết định phát hành từ hồ sơ

### 23.1. Gate theo từng lớp

| Gate | Điều kiện tối thiểu | Khi không đạt |
| --- | --- | --- |
| Source/build | Approved commit, lockfiles, protected review, builder identity | Block build/promotion |
| Image | Minimal image, non-root, digest pinned, no embedded secret | Rebuild/remediate |
| SBOM/scan | SBOM subject đúng digest, scan coverage rõ, findings được xử lý | Block hoặc exception có hạn |
| Signature/provenance | Trusted signer, valid subject, provenance policy PASS | Deny promotion/deploy |
| Registry | Least-privilege roles, immutable digest, audit events | Restrict/rotate identity |
| Kubernetes | Admission/PSA/custom policy, RBAC, secrets, NetworkPolicy | Deny/correct manifest |
| Runtime | Effective identity/seccomp/caps/mounts và smoke tests | Hold canary/release |
| Monitoring/IR | Alert routes, logs, response owners và playbook | Không promote nếu critical coverage thiếu |
| Evidence | Manifest, hashes, custody, scope, approvals, UNKNOWN gaps | Chưa ký sign-off |

### 23.2. Go / No-Go rules

**GO** chỉ khi các controls bắt buộc PASS trong scope, artifact digest nhất quán, exception hợp lệ, workload health ổn và evidence được lưu. **NO-GO** khi signature/provenance invalid, image identity mismatch, critical/high vulnerability vượt threshold không có approved risk acceptance, workload privileged/identity/network controls vi phạm, runtime evidence có compromise indicators hoặc evidence integrity thất bại.

**CONDITIONAL GO** chỉ dùng nếu policy tổ chức cho phép, risk owner có thẩm quyền phê duyệt, deviation scope/time bound, compensating controls có thể kiểm và expiry rõ. UNKNOWN ở một control critical không tự biến thành conditional GO; cần quyết định explicit và documented risk acceptance theo governance.

### 23.3. Canary và rollout

1. Promote đúng digest đã scan/ký/attest; không resolve lại mutable tag ở bước deploy.
2. Deploy một canary vào node pool đại diện từng OS/architecture trong scope.
3. Verify admission decision, Pod UID, containerID, node và imageID/digest.
4. Chạy health/function tests và kiểm process/mount/network telemetry.
5. Theo dõi error rate, latency, restarts, policy denials và security alerts.
6. Mở rộng rollout theo batch; mỗi batch có release/decision evidence.
7. Rollback về approved digest/policy release theo runbook nếu threshold vượt.

### 23.4. Rollback plan

Rollback phải chỉ ra image digest, policy release, database/schema compatibility, Secret/identity rotation implications, traffic routing và approver. Không rollback sang tag mutable không xác định digest hoặc policy release có lỗ hổng đã biết mà không risk acceptance. Sau rollback phải chạy lại health/security validation và ghi evidence.

### 23.5. Release decision record

~~~text
RELEASE: Northstar Orders / R-204
SOURCE: commit <COMMIT_SHA>, PR <PR_ID>, approvals <APPROVAL_REFS>
BUILDER: <BUILDER_ID>, CI run <RUN_ID>
IMAGE: index sha256:<INDEX_DIGEST>
PLATFORM: linux/amd64 child sha256:<CHILD_DIGEST>
SBOM: <SBOM_ID>, subject digest verified
SCAN: <SCAN_ID>, scanner/version/DB time, findings decision
SIGNATURE/PROVENANCE: <VERIFY_ID>, trusted identity, PASS/FAIL
POLICY: <POLICY_RELEASE>, bundle sha256:<POLICY_DIGEST>
ADMISSION: <DECISION_ID>, Pod UID <POD_UID>, engine revision <REVISION>
RUNTIME: <RUNTIME_EVIDENCE_ID>, node/CRI, UID/caps/seccomp/mounts
NETWORK/IDENTITY: <EVIDENCE_IDS>
MONITORING/IR: <PLAYBOOK_ID>, alert routes, owner
EXCEPTIONS: <NONE or IDs/expiry>
EVIDENCE PACKAGE: <PACKAGE_ID>, manifest hash/signature
DECISION: GO / NO-GO / CONDITIONAL GO
RISK OWNER / APPROVER:
DECIDED AT UTC:
LIMITATIONS / UNKNOWN:
~~~

Không điền placeholder bằng suy đoán. Record chỉ hợp lệ khi evidence IDs trỏ tới nguồn có thể kiểm tra và người phê duyệt có thẩm quyền.

## 24. Rubric đánh giá capstone (100 điểm)

| Hạng mục | Điểm | Tiêu chí đạt tối đa |
| --- | ---: | --- |
| Threat model | 15 | Assets, actors, trust boundaries, data flow, STRIDE, risk ranking, assumptions và owners |
| Control traceability | 10 | Risk-to-control IDs, enforcement points, positive/negative test oracle, PASS/FAIL/UNKNOWN |
| Secure build | 10 | Multi-stage, pinned base digest, non-root, secret-safe build, source/runner provenance |
| SBOM/vulnerability | 10 | SBOM subject digest, scanner/version/DB time, findings/waiver/risk rationale |
| Signature/registry | 10 | Immutable digest, trusted signer, provenance verification, least privilege/audit |
| Kubernetes identity/policy | 15 | Pod security, RBAC/ServiceAccount, Secret handling, NetworkPolicy, admission |
| Runtime validation | 10 | UID/caps/seccomp/rootfs/mount/network/health evidence với positive/negative controls |
| Incident response | 5 | Severity, roles, preserve, containment, recovery, post-incident |
| Evidence dossier | 10 | Manifest, hashes/custody, timestamps, sources, scope/gaps, approvals |
| Communication/sign-off | 5 | Report rõ ràng, residual risks, owner/deadlines và GO/NO-GO rationale |
| **Tổng** | **100** | |

### 24.1. Điều kiện đạt

- Từ 80/100 trở lên **và** không có lỗi chí tử: Secret value trong artifact/evidence, deploy image digest không verify, privileged workload ngoài exception, false claim PASS khi thiếu evidence, hoặc evidence bị sửa/không xác minh nguồn.
- 65–79: cần remediation và retest các mục chưa đạt.
- Dưới 65: làm lại capstone sau khi bổ sung threat/control/evidence chain.

Điểm số là rubric học tập, không thay release authority hoặc risk acceptance thật của tổ chức.

## 25. Mẫu biểu để hoàn thiện hồ sơ

### 25.1. Threat record

~~~text
THREAT ID:
ASSET:
THREAT ACTOR / CAPABILITY:
ENTRY POINT / TRUST BOUNDARY:
PRECONDITIONS:
ABUSE CASE:
IMPACT (confidentiality / integrity / availability):
LIKELIHOOD / IMPACT RATIONALE:
PREVENTIVE CONTROLS:
DETECTIVE CONTROLS:
TEST / EXPECTED RESULT:
EVIDENCE SOURCES:
OWNER / REVIEWER:
RESIDUAL RISK / ACCEPTOR:
REVIEW TRIGGER:
~~~

### 25.2. Control record

~~~yaml
controlId: POD-001
title: Harden Linux application container
owner: platform-security
scope:
  service: orders-api
  environment: production
  os: linux
requirement:
  nonRoot: true
  privileged: false
  allowPrivilegeEscalation: false
  capabilitiesDrop: [ALL]
  seccomp: RuntimeDefault
enforcement:
  admissionPolicy: "<POLICY_ID>"
  policyRelease: "<RELEASE>"
tests:
  positive: hardened-pod-allowed
  negative: privileged-pod-denied
evidence:
  - EV-K8S-001
  - EV-RUNTIME-001
status: PASS / FAIL / UNKNOWN
exceptions: []
~~~

### 25.3. Vulnerability waiver

~~~text
WAIVER ID:
CVE / ADVISORY:
COMPONENT + VERSION:
IMAGE INDEX / CHILD DIGEST:
PLATFORM:
SCANNER / VERSION / DB TIME:
VENDOR/VEX EVIDENCE:
REACHABILITY / EXPOSURE ANALYSIS:
COMPENSATING CONTROLS:
RISK OWNER:
SECURITY APPROVER:
APPROVED AT UTC:
EXPIRES AT UTC:
RETEST / MIGRATION PLAN:
~~~

### 25.4. Runtime test record

~~~text
TEST ID:
CLUSTER / NAMESPACE / CONTEXT:
POD UID / CONTAINER ID / NODE:
IMAGE DIGEST / PLATFORM:
KERNEL / CRI / KUBERNETES VERSION:
DECLARED SECURITY CONTEXT:
OBSERVED UID/GID:
SECCOMP MODE / PROFILE EVIDENCE:
CAP INH/PRM/EFF/BND/AMB:
NO_NEW_PRIVS:
ROOTFS MOUNT:
WRITABLE MOUNTS:
POSITIVE CONTROL:
NEGATIVE CONTROL:
NETWORK TEST:
APPLICATION HEALTH:
EXPECTED / ACTUAL:
PASS / FAIL / UNKNOWN:
COLLECTOR / UTC / EVIDENCE ID:
~~~

### 25.5. Evidence custody entry

~~~text
EVIDENCE ID:
SOURCE SYSTEM / SOURCE EVENT ID:
COLLECTOR IDENTITY:
COLLECTED AT UTC:
EVENT TIME UTC / SOURCE OFFSET:
QUERY / METHOD / TOOL VERSION:
ORIGINAL FILENAME / FORMAT:
SHA-256:
STORE REFERENCE:
ACCESS / TRANSFER EVENTS:
REDACTED DERIVATIVE ID (if any):
RETENTION CLASS / LEGAL HOLD:
GAPS / LIMITATIONS:
~~~

Các mẫu là nội dung học tập; khi áp dụng thật cần schema validation, approval workflow, access controls và retention phù hợp. Không ghi actual Secret value, private key hoặc token.

## 26. Những lỗi thường gặp khi hoàn thiện hồ sơ

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ có screenshot dashboard xanh | Không xác định source, time, scope hoặc underlying decision | Lưu raw source reference, query, timestamp, collector và hash |
| Threat model không nối control | Rủi ro không có owner/verification | Risk → control ID → test → evidence → owner |
| Dùng tag mutable làm image identity | Tag có thể trỏ digest khác | Pin digest, ghi index/child platform |
| SBOM không gắn subject digest | Có thể là inventory của image khác | Verify subject/platform và artifact hash |
| Scan report không có DB timestamp | Không tái hiện vulnerability knowledge tại thời điểm scan | Lưu scanner version/config/database time |
| Signature PASS nhưng không kiểm identity | Chữ ký không nằm trong trust policy | Verify signer/issuer/subject và digest |
| CI token có quyền push/sign/deploy/admin | Một credential compromise có blast radius lớn | Tách identities/permissions và short-lived credentials |
| `runAsNonRoot` bị coi là đủ | Capabilities/privilege/volume access vẫn có thể rộng | Drop ALL, NNP, seccomp, RBAC và mounts |
| PSS Restricted bị hiểu là bắt rootfs RO | Upstream PSS không bắt field này | Thêm custom policy nếu yêu cầu |
| `Seccomp: 2` bị hiểu là profile hoàn hảo | Chỉ báo filter mode | Kiểm profile identity/rules và test theo scope |
| Rootfs RO bị hiểu mọi volume RO | PVC/emptyDir/tmpfs có thể RW | Mount allowlist và per-volume tests |
| EACCES bị coi là EROFS | DAC có thể chặn dù rootfs RW | Same-UID positive/negative controls, mountinfo |
| Một container PASS được gộp cả Pod PASS | Sidecar/init có thể policy khác | Validate tất cả containers |
| RBAC rộng để sửa lỗi app | Mở rộng API/cluster privileges | Quyền cụ thể, namespace/resource/verb hẹp |
| Secret base64 bị coi là mã hóa | Base64 chỉ là encoding | Secret manager, encryption at rest, RBAC, rotation |
| NetworkPolicy YAML được coi là enforce | CNI có thể không hỗ trợ hoặc selector sai | Kiểm CNI và flow behavior |
| Admission allow bị coi là runtime PASS | Request có thể không tới runtime hoặc node khác | Runtime evidence và health tests |
| Audit log thiếu bị coi là không có event | Có thể collector/policy/retention gap | Ghi UNKNOWN và điều tra source độc lập |
| Hash được coi là authenticity | Hash không chứng minh origin | Verify source identity, signature, custody |
| Exception không có expiry | Deviation trở thành permanent bypass | Scope, approver, expiry, compensating control |
| Rollback sang tag mutable | Không tái lập artifact | Rollback immutable digest/release |
| Runtime anomaly bị xử lý bằng restart | Có thể mất volatile evidence và persistence còn lại | Preserve, scope, contain, eradicate, recover |
| Evidence chứa token/Secret | Hồ sơ kiểm toán trở thành nguồn lộ credential | Redact derivative, restrict original, rotate if exposed |
| UNKNOWN bị gộp PASS | Tạo false assurance | Owner, due date và explicit residual risk |

## 27. Ba mươi câu hỏi ôn tập có giải đáp

**1. Hồ sơ bảo mật end-to-end phải bắt đầu từ đâu?**  
Từ assets, business context, trust boundaries, attacker assumptions và risk trong threat model.

**2. Vì sao phải có control ID?**  
Để nối risk, policy, test, evidence, owner và remediation xuyên qua nhiều công cụ.

**3. Threat model có thay scanner không?**  
Không; threat model xác định rủi ro/controls, scanner cung cấp một loại evidence về components/vulnerabilities.

**4. SBOM có chứng minh image an toàn không?**  
Không; SBOM là inventory gắn với subject digest, cần scan, provenance, signature và runtime controls.

**5. Vì sao pin image digest?**  
Để xác định immutable artifact bytes, tránh tag thay đổi giữa approval và deploy.

**6. Index digest và child digest khác gì?**  
Index chứa platform manifests; runtime chọn child phù hợp OS/architecture.

**7. Scan report cần những metadata nào?**  
Image/child digest, scanner version, database timestamp, config, findings và exceptions.

**8. Signature image chứng minh điều gì?**  
Artifact digest được ký bởi identity/key có thể verify theo trust policy; không chứng minh không có CVE.

**9. Provenance giúp trả lời câu hỏi nào?**  
Artifact được tạo từ source/builder/parameters nào và bằng quy trình nào.

**10. Vì sao tách CI build/sign/promote/deploy identities?**  
Giảm blast radius nếu một credential hoặc job bị compromise.

**11. `ARG`/`ENV` có phải nơi lưu build secret an toàn?**  
Không; secret có thể rò qua metadata/layers/logs. Dùng BuildKit secret/workload identity.

**12. `runAsNonRoot` có thay drop capabilities không?**  
Không; UID và Linux capability sets là controls khác nhau.

**13. `allowPrivilegeEscalation: false` làm gì?**  
Trên Linux thông thường bật no-new-privileges để hạn chế gain privilege qua exec; không xóa capability đã có.

**14. `Seccomp: 2` chứng minh điều gì?**  
Process ở filter mode, không chứng minh profile identity hoặc tất cả syscall rules.

**15. Read-only rootfs có chặn PVC RW không?**  
Không mặc định; volume mount riêng cần policy/permissions riêng.

**16. Vì sao cần positive control cho filesystem test?**  
Để chứng minh cùng UID/path vốn có thể ghi khi rootfs RW; nếu không negative test có thể chỉ phản ánh DAC.

**17. Khi nào tắt ServiceAccount token automount?**  
Khi workload không cần Kubernetes API token; nếu cần, dùng identity/token có scope và audience phù hợp.

**18. RBAC least privilege được đánh giá bằng gì?**  
Identity, API verbs/resources/namespaces, RoleBindings, cluster bindings và audit of actual requests.

**19. Base64 Kubernetes Secret có phải encryption không?**  
Không; cần encryption at rest/secret manager, RBAC và secure delivery.

**20. NetworkPolicy có tác dụng khi CNI không enforce không?**  
Không; phải xác minh CNI/implementation và behavior.

**21. PSS Restricted có tự bắt readOnlyRootFilesystem không?**  
Không; custom admission rule cần được quản lý nếu tổ chức yêu cầu.

**22. Admission deny chứng minh gì?**  
Một request bị reject theo engine/rule trong scope đó; không chứng minh runtime state.

**23. Kubernetes audit log có thay runtime telemetry không?**  
Không; audit ghi API activity theo policy, runtime telemetry ghi process/filesystem/network/node.

**24. Vì sao Pod UID quan trọng hơn Pod name?**  
Tên có thể được tái sử dụng sau recreate; UID định danh instance.

**25. Evidence hash có chứng minh nguồn gốc không?**  
Không; hash chỉ ràng buộc bytes sau khi tính, cần source/collector authentication và custody.

**26. Exception phải có những trường nào?**  
Control/scope/reason/owner/approver/compensating controls/expiry/review/evidence.

**27. UNKNOWN khác FAIL thế nào?**  
FAIL có evidence vi phạm; UNKNOWN thiếu khả năng xác minh hoặc chưa chạy. Cả hai đều không phải PASS.

**28. Khi runtime anomaly xuất hiện, vì sao không restart ngay?**  
Restart có thể làm mất evidence; cần triage/preserve và quyết định containment theo authority.

**29. Khi nào phải rotate credential?**  
Khi credential bị lộ hoặc có reasonable evidence/risk exposure; rotate ở source of truth và kiểm downstream sessions.

**30. Một dossier tốt có thể chứng minh điều gì?**  
Control/risk, artifact identity, policy decision, runtime scope, evidence source/time/integrity, exceptions, gaps và sign-off tại thời điểm cụ thể.

## 28. Checklist production trước khi ký sign-off

### 28.1. Threat model và governance

- [ ] Business/data owners xác nhận data classes, trust boundaries và dependencies.
- [ ] Assets, actors, abuse cases, likelihood/impact assumptions và residual risks được ghi.
- [ ] Mọi risk có control ID, owner, preventive/detective control và evidence source.
- [ ] Control requirements được phân biệt với implementation cụ thể và tool outputs.
- [ ] Policy releases, approvals, exception IDs, expiry và rollback target được quản lý.
- [ ] UNKNOWN/NOT APPLICABLE có rationale, owner và deadline.

### 28.2. Source/build/image

- [ ] Protected branches, PR review, CODEOWNERS và dependency lockfiles.
- [ ] CI runner isolated, identity least privilege, short-lived credentials.
- [ ] Dockerfile multi-stage, approved base digest, non-root runtime user.
- [ ] `.dockerignore` loại secret files/build noise; secret scan và credential rotation khi cần.
- [ ] Build secrets không đi qua ARG/ENV/layers/logs.
- [ ] Final image minimal, immutable digest, platform mapping rõ.
- [ ] Build provenance gắn source commit, builder identity và final digest.
- [ ] Image history/layers không có private keys, tokens, kubeconfig hoặc `.env`.

### 28.3. SBOM/vulnerability/signature/registry

- [ ] SBOM format/version/tool/time và subject digest được xác minh.
- [ ] Scanner version/database timestamp/config/coverage/threshold được ghi.
- [ ] Findings được remediate hoặc waiver có scope/owner/expiry.
- [ ] Signature verify theo trusted signer/issuer/subject và digest.
- [ ] Provenance/attestation được verify và subject khớp artifact.
- [ ] Registry push/pull/delete roles tách biệt; audit access/change.
- [ ] Promotion/deploy dùng immutable digest, không chỉ mutable tag.
- [ ] Multi-platform child digest và scanner coverage được ghi.

### 28.4. Kubernetes/runtime/identity/network

- [ ] PSA/admission policy version/mode và custom policy release được ghi.
- [ ] Non-root, no privileged, drop ALL, no-new-privileges, seccomp được xác minh.
- [ ] Rootfs RO được enforce bằng custom rule nếu bắt buộc; writable mounts allowlist rõ.
- [ ] Mọi main/init/sidecar/ephemeral containers đều được review.
- [ ] ServiceAccount/RBAC/workload identity có least privilege; token không auto-mount khi không cần.
- [ ] Secret delivery qua secret manager/approved mechanism, không lưu payload trong evidence.
- [ ] NetworkPolicy/CNI/gateway enforcement và required/denied paths được test.
- [ ] Pod UID/containerID/node/imageID/digest/runtime revision được correlate.
- [ ] Runtime telemetry có process/file/network/audit coverage theo scope.

### 28.5. Incident response và evidence

- [ ] Alert sources, severity criteria, on-call/IC/response roles và playbooks.
- [ ] Preserve/contain/eradicate/recover/closure steps có owner và approval authority.
- [ ] Evidence manifest có source, collector, UTC time, hash, store reference và custody.
- [ ] Raw originals được bảo vệ; redacted copies có hash/reference riêng.
- [ ] Audit/telemetry retention, access control, integrity monitoring và legal hold.
- [ ] Collector health, queue lag, missing sources và coverage denominator được đo.
- [ ] Incident tabletop có decisions, gaps, owners và remediation deadlines.

### 28.6. Release decision

- [ ] GO/NO-GO/CONDITIONAL GO dựa trên policy và risk authority.
- [ ] Canary/rollout plan và SLO/security thresholds.
- [ ] Rollback digest/policy release đã xác định và verify.
- [ ] Exceptions/risk acceptance còn hiệu lực, đúng scope.
- [ ] Security dossier đã được reviewer độc lập kiểm tra.
- [ ] Không có secret payload hoặc credential trong package.
- [ ] Limitations/UNKNOWN/residual risks được sign-off rõ ràng.

Không phát hành nếu signature/provenance invalid, image identity mismatch, credential lộ chưa rotate, privileged access trái policy, evidence integrity fail hoặc control critical UNKNOWN mà chưa có risk decision hợp lệ.

## 29. Tài liệu tham khảo chính thức

Các nguồn dưới đây là điểm bắt đầu để đối chiếu cơ chế và phiên bản. Khi dùng trong production dossier, ghi version cụ thể của Kubernetes, Docker/BuildKit, CRI, scanner, policy engine và standard; không coi URL chung là bằng chứng hệ thống đã bật feature.

| Nguồn | Nội dung |
| --- | --- |
| [NIST SP 800-218 — Secure Software Development Framework (SSDF)](https://csrc.nist.gov/pubs/sp/800/218/final) | Secure development practices, build/release integrity và supply-chain controls |
| [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) | Control families cho access control, configuration/change management, audit và incident response |
| [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) | Incident response trong cybersecurity risk management |
| [SLSA Specification](https://slsa.dev/spec/v1.1/) | Build provenance và software supply-chain assurance |
| [in-toto](https://in-toto.io/) | Attestations và integrity của software supply chain |
| [SPDX](https://spdx.dev/) | SBOM standard, formats và tooling ecosystem |
| [CycloneDX](https://cyclonedx.org/specification/overview/) | SBOM/VEX formats và specification |
| [OCI Image Specification](https://github.com/opencontainers/image-spec) | Image manifest, index, config, digest và platform metadata |
| [Docker Engine Security](https://docs.docker.com/engine/security/) | Docker daemon, namespaces, capabilities và host trust boundary |
| [Docker Build secrets](https://docs.docker.com/build/building/secrets/) | BuildKit secret mounts, truyền secret vào build mà không lưu trong image |
| [Docker Build attestations](https://docs.docker.com/build/metadata/attestations/) | SBOM/provenance attestations và build metadata |
| [Trivy Documentation](https://trivy.dev/latest/docs/) | Vulnerability scanning, configuration và report output |
| [Anchore Syft](https://github.com/anchore/syft) | Tạo SBOM từ image/filesystem |
| [Sigstore Cosign](https://docs.sigstore.dev/cosign/) | Ký và verify container artifacts/attestations |
| [Kubernetes Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) | Non-root, seccomp, capabilities, privilege escalation, read-only rootfs |
| [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) | Baseline/Restricted profiles và version/OS-specific requirements |
| [Kubernetes Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) | Enforce/warn/audit namespace labels và exemptions |
| [Kubernetes RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) | Least privilege, privilege escalation và workload permissions |
| [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) | Ingress/egress semantics và CNI enforcement |
| [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) | Audit event policy, stages, levels và backends |
| [Kubernetes Secrets Good Practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) | Secret encryption/access control và workload handling |
| [OPA Policy Language](https://www.openpolicyagent.org/docs/policy-language) | Policy-as-code, Rego và unit tests |
| [CISA Secure by Design](https://www.cisa.gov/securebydesign) | Security ownership, defaults và product risk reduction |

### 29.1. Những giới hạn cần đối chiếu

- Scanner output phụ thuộc tool version, vulnerability database, OS/architecture support và configuration.
- Kubernetes fields/admission semantics phụ thuộc cluster version, API server, feature gates, managed provider và CNI.
- Docker/CRI runtime defaults, seccomp profile và imageID representation có thể khác nhau.
- SBOM format/specification version và scanner coverage phải gắn với artifact subject.
- Sigstore trust roots, issuer/identity constraints, Rekor transparency và key management phụ thuộc signing mode.
- NIST/CISA documents hướng dẫn governance; không tự xác nhận một hệ thống đã compliant.
- Retention/legal hold và notification obligations cần legal/privacy owner xác định theo jurisdiction/contract.

## 30. Kết luận: một hồ sơ duy nhất, nhiều lớp bằng chứng

Capstone này kết nối toàn bộ vòng đời bảo mật container. Threat model xác định tài sản, actor, trust boundaries và abuse cases. Control matrix biến rủi ro thành yêu cầu có owner, nơi enforce, test oracle và evidence. Secure build tạo artifact từ source được review; SBOM và vulnerability assessment mô tả components/findings tại một thời điểm; signature/provenance giúp xác minh digest và nguồn gốc; registry controls giới hạn ai được push/pull/delete. Kubernetes admission, RBAC, workload identity, Secret management và NetworkPolicy giảm quyền của workload; seccomp, capabilities, non-root và read-only rootfs thu hẹp bề mặt runtime. Monitoring và incident response cung cấp khả năng phát hiện, điều tra, containment và recovery.

**Bằng chứng phải nối đúng đối tượng và đúng thời điểm.** Source commit không tự chứng minh artifact đã deploy; image tag không thay immutable digest; SBOM không thay vulnerability assessment; signature không chứng minh image không có CVE; admission allow không chứng minh kernel/runtime state; `Seccomp: 2` không chứng minh mọi syscall bị chặn; read-only rootfs không làm PVC/emptyDir tự động read-only; hash không chứng minh nguồn gốc nếu collector không được xác minh. Mỗi claim phải gắn control ID, policy/release version, resource identity, source, timestamp, scope, hash và limitation.

Trong thực tế, hồ sơ có giá trị khi reviewer độc lập có thể tái dựng vì sao image digest cụ thể được build, scan, ký, promote và chạy; Pod UID nào được admission đánh giá; node/runtime nào thực thi; secrets/identities/network có phạm vi gì; alerts nào được triage; exceptions nào còn hiệu lực; và evidence nào thiếu. Không có nguồn thì ghi UNKNOWN và giao owner/due date. Không dùng dashboard xanh, một screenshot hoặc một file YAML để khẳng định toàn hệ thống an toàn.

Các labs được thiết kế để chạy trên fixtures/offline và sandbox được cấp phép. Chúng kiểm cả positive lẫn negative paths, tách static declaration khỏi effective runtime behavior, bảo vệ secrets và evidence, đồng thời yêu cầu rollback/recovery có kiểm soát. Khi một test không chạy được, giữ nguyên gap và nêu lý do; không mở privilege, tắt policy hoặc sửa expected result để đạt PASS.

Trong **DEVSECOPS_CONTAINER_SECURITY**, mục tiêu cuối cùng là **một hồ sơ bảo mật có thể kiểm tra lại từ threat model đến bằng chứng kiểm chứng**, với trách nhiệm rõ ràng, artifact identity bất biến, controls được enforce đúng nơi, ngoại lệ có giới hạn, evidence có integrity/custody và residual risks được sign-off. Đây là nền tảng để release an toàn, audit có thể giải trình và incident response có thể hành động dựa trên dữ liệu đáng tin.

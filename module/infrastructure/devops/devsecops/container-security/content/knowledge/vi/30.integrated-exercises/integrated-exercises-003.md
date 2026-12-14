# Tạo SBOM, quét image và lập kế hoạch xử lý lỗ hổng

Một container image có thể build thành công, chạy ổn định và đã được ký, nhưng vẫn chứa thư viện có lỗ hổng nghiêm trọng hoặc base OS không còn nhận bản vá. Ngược lại, scanner có thể báo hàng trăm finding mà không cho biết finding nào thực sự ảnh hưởng workload, có đường khai thác hay đã được vendor backport. Đội DevSecOps cần một quy trình nối **định danh artifact → tạo SBOM → quét đúng digest → phân tích rủi ro → lập kế hoạch remediation → build/verify lại → phát hành có kiểm soát → xác minh runtime**.

Bài thực hành tổng hợp này thuộc chương **Thực hành tổng hợp** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Bài đưa người học đi qua một capstone giả lập gần với công việc của platform, application và security team. Người học tạo inventory thành phần phần mềm, sinh SBOM theo chuẩn mở, quét image, phân biệt CVE với EOL, ưu tiên xử lý theo tác động thực tế, xây remediation backlog, xác minh image sau sửa và chuẩn bị bằng chứng phát hành.

> **Nguyên tắc xuyên suốt:** kết quả scanner chỉ có ý nghĩa khi biết chính xác **image digest, platform, SBOM, phiên bản scanner, dữ liệu CVE, policy và thời điểm quét**. Không quét một tag rồi deploy một digest khác. Không coi “0 finding” là chứng minh an toàn tuyệt đối. Không sửa report để biến một finding thành PASS.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả luồng end-to-end từ source/build tới SBOM, vulnerability scan, risk triage, remediation và xác minh workload.
2. Phân biệt image tag, image ID, OCI manifest digest, multi-architecture index digest và platform-specific child digest.
3. Tạo SBOM bằng Syft hoặc công cụ tương đương theo **SPDX** hoặc **CycloneDX**, kiểm tra metadata, component coverage và liên kết với image cụ thể.
4. Quét image bằng Trivy hoặc scanner được tổ chức phê duyệt, ghi nhận scanner version, vulnerability DB age, configuration và raw report.
5. Đánh giá finding dựa trên CVSS, KEV, EPSS, reachability, exploitability, fix availability, exposure, quyền workload và business impact.
6. Phân biệt `NOT_AFFECTED`, `FIXED`, `MITIGATED`, `UNDER_INVESTIGATION` và false positive; hiểu VEX là thông tin bổ sung cần bằng chứng.
7. Viết kế hoạch remediation có owner, deadline, phương án nâng package/base image, kiểm thử tương thích, rollback và tiêu chí đóng.
8. Kết nối image scan với signature/provenance, registry promotion, Kubernetes admission và runtime inventory.
9. Thực hiện các lab an toàn với image được phép và dữ liệu finding giả; không kéo/chạy image cố ý chứa malware hoặc khai thác lỗ hổng.
10. Nộp gói evidence có hash, manifest, test results và kết luận `PASS / FAIL / INCONCLUSIVE / ACCEPTED_RISK` theo đúng phạm vi.

## 1. Bài toán capstone và phạm vi

### 1.1 Kịch bản giả lập

Bạn là thành viên nhóm DevSecOps chịu trách nhiệm cho dịch vụ **`invoice-api`**. Một release candidate chuẩn bị được đưa từ registry staging sang môi trường production. Pipeline báo image build thành công, nhưng security scan có nhiều findings. Một số finding nằm trong base OS, một số trong dependency của ứng dụng. Nhóm ứng dụng muốn phát hành sớm; nhóm bảo mật cần biết:

- Image thực tế nào đang được đánh giá?
- SBOM có liệt kê đủ các thành phần liên quan không?
- Finding nào ảnh hưởng image, finding nào ảnh hưởng workload đang chạy?
- Có CVE đã bị khai thác ngoài thực tế hoặc có bản vá khả dụng không?
- Có thể nâng package/base image riêng lẻ hay cần nâng runtime/framework?
- Làm thế nào chứng minh image sau remediation đã được scan và ký?
- Admission/runtime có ngăn việc deploy nhầm digest cũ không?

**Dữ liệu trong kịch bản là giả lập.** Tên dịch vụ, image, digest, CVE, thời gian và finding ID không đại diện cho một sản phẩm hoặc lỗ hổng thực tế. Không sử dụng các chuỗi minh họa để tạo ticket production.

### 1.2 Phạm vi công việc

```mermaid
flowchart TD
    A["Source + lockfiles + Dockerfile"] --> B["Build image"]
    B --> C["Định danh image/index/platform digest"]
    C --> D["Sinh SBOM SPDX/CycloneDX"]
    C --> E["Vulnerability scan"]
    D --> F["Đối chiếu components + findings"]
    E --> F
    F --> G["Risk triage + VEX/exception nếu có"]
    G --> H["Remediation backlog + owner/deadline"]
    H --> I["Fix source/base/dependency"]
    I --> J["Rebuild + SBOM + rescan"]
    J --> K["Sign + provenance + registry promotion"]
    K --> L["Kubernetes admission + rollout"]
    L --> M["Runtime imageID + monitoring + evidence"]
```

Đây là chu trình có thể lặp. Nếu remediation làm thay đổi dependency graph, **SBOM phải được tạo lại**; không dùng SBOM của image cũ gắn sang image mới. Nếu scanner database cập nhật, có thể phát hiện finding mới dù digest không đổi — cần ghi nhận cả hai phiên bản kết quả.

### 1.3 Đầu ra cần bàn giao

| Deliverable | Nội dung tối thiểu | Ai sử dụng |
| --- | --- | --- |
| Artifact identity record | Registry/repository, tag để tham khảo, digest, platform, build ID | CI, registry, release |
| SBOM | SPDX hoặc CycloneDX, component/version, supplier/license khi có | App, supply-chain security |
| Scan report | Scanner/version, DB timestamp, policy, findings, raw output | Security/SOC |
| Risk register | Finding, asset, severity, exploitability, reachability, owner | Product/security owner |
| Remediation plan | Hành động, owner, deadline, dependencies, rollback | Engineering/SRE |
| Verification package | New digest, SBOM/scan, signature/provenance, test result | Release approver |
| Runtime evidence | Deployment refs, Pod UID, imageID, node/platform, admission outcome | Platform/SOC/audit |

## 2. Chuẩn bị môi trường và quy tắc an toàn

### 2.1 Phạm vi lab

Các bài thực hành chỉ sử dụng:

- Máy local hoặc cluster lab/staging có owner cấp quyền.
- Image **đã được tổ chức cho phép** hoặc image do học viên build từ base image được phê duyệt.
- Synthetic finding dataset và manifest mẫu do bài học cung cấp.
- Scanner/SBOM tool đã cài từ nguồn tin cậy, phiên bản được pin/ghi nhận.
- Thư mục evidence riêng, quyền truy cập hạn chế; không chứa kubeconfig, token, private key hoặc Secret thật.

Không kéo image cố ý độc hại, không chạy exploit PoC, không quét registry/cluster production và không thử leo thang đặc quyền. Nếu không có base image đã được phê duyệt hoặc scanner DB không tải được, ghi `INCONCLUSIVE` thay vì đổi sang image/nguồn không rõ.

### 2.2 Kiểm tra công cụ

Ví dụ trên Bash (Linux/macOS/WSL):

```bash
set -euo pipefail

docker version
docker context show
syft version
trivy --version
kubectl version --client
```

Không phải lab nào cũng cần tất cả công cụ. Nếu cluster dùng containerd/CRI-O, Docker CLI trên máy người học không đại diện cho runtime node. Ghi đúng tool và phiên bản thực tế; không dùng kết quả từ một công cụ chưa được tổ chức phê duyệt.

### 2.3 Biến môi trường và dữ liệu nhạy cảm

- Không đặt token registry, cloud credentials hoặc private signing key trong `Dockerfile`, `ARG`, `ENV`, command history hay evidence report.
- Nếu build cần private package, dùng secret mount của BuildKit theo hướng dẫn nội bộ; xác minh secret không nằm trong image layer hoặc SBOM.
- Không lưu toàn bộ `docker inspect`, `kubectl get pod -o yaml` hoặc environment dump vào artifact công khai.
- Dùng synthetic credentials/marker trong lab. Nếu phát hiện credential thật bị ghi vào layer, coi đó là incident cần revoke/rotate và xử lý evidence.

## 3. Định danh image trước khi tạo SBOM và scan

### 3.1 Tag, image ID và digest không thay thế nhau

| Định danh | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| Tag (`:release`) | Tên tham chiếu có thể thay đổi | Không đảm bảo trỏ cùng artifact qua thời gian |
| Docker image ID | Identity của image config/content theo Docker | Không nhất thiết bằng registry manifest digest |
| OCI manifest digest | Digest của manifest image cụ thể | Có thể là platform-specific manifest |
| OCI image index digest | Digest của danh sách manifests đa kiến trúc | Node có thể chạy child manifest khác |
| Kubernetes `image` | Reference trong Pod spec | Thể hiện desired reference |
| Kubernetes `imageID` | Runtime-reported identity | Format phụ thuộc CRI; cần chuẩn hóa trước so sánh |

**Quy tắc:** tạo SBOM và scan từ đúng artifact cần phát hành; lưu digest và platform. Với multi-arch image, cần xác minh coverage của từng platform mà cluster có thể schedule.

### 3.2 Kiểm tra image local được phép

Ví dụ lệnh chỉ đọc:

```bash
docker context show
docker image ls --digests

# Thay bằng image local do bạn sở hữu trong lab.
IMAGE_REF="invoice-api:lab-candidate"
docker image inspect "$IMAGE_REF" \
  --format 'ID={{.Id}} CREATED={{.Created}} REPO_DIGESTS={{json .RepoDigests}}'
```

Nếu `RepoDigests` rỗng, image local chưa có registry digest được ghi nhận. Có thể thực hành sinh SBOM/scan local để học quy trình, nhưng **không được tuyên bố đã xác minh digest production**. Sau khi push lên registry staging được phép, lấy digest từ registry response và lặp lại SBOM/scan theo digest đó.

### 3.3 Xác minh đúng artifact xuyên suốt

Ghi tối thiểu:

- Git commit và build run ID/attempt.
- Dockerfile/build context revision và base image digest.
- Image repository và immutable digest.
- OS/architecture của manifest được kiểm tra.
- SBOM file hash, format, generator version.
- Scanner version, database timestamp, flags/policy.
- Registry promotion record và signature/provenance reference.
- Kubernetes desired image reference và runtime `imageID` sau deploy.

Nếu bất kỳ mắt xích nào không khớp, đánh dấu `GAP` và điều tra trước khi release.

## 4. SBOM: danh mục thành phần của phần mềm

### 4.1 SBOM là gì và giúp được gì?

**Software Bill of Materials (SBOM)** là bản kê khai các thành phần tạo nên artifact phần mềm. Tùy công cụ và nguồn metadata, SBOM có thể chứa:

- Tên package/component và phiên bản.
- Package URL (PURL), supplier/publisher và identifiers.
- Dependencies/relationships giữa components.
- License, checksum và external references khi có dữ liệu.
- Metadata về tool tạo SBOM, thời điểm, target artifact và định dạng.

SBOM hỗ trợ inventory, vulnerability matching, license review, incident response và phân tích ảnh hưởng khi một thư viện có advisory mới. **SBOM không phải chứng nhận an toàn**: component có thể bị bỏ sót, phiên bản không chính xác, dependency relationship không đầy đủ hoặc dữ liệu build đã thay đổi.

### 4.2 SPDX và CycloneDX

| Định dạng | Định hướng | Lưu ý |
| --- | --- | --- |
| **SPDX** | Chuẩn trao đổi thông tin component/license/supply-chain | Có nhiều phiên bản và serial/document namespace; validator phải khớp version |
| **CycloneDX** | BOM cho software/hardware/services và security use cases | Có metadata, components, dependencies, vulnerabilities tùy schema/version |

Không chọn định dạng chỉ vì scanner hỗ trợ. Kiểm tra schema version, required fields, encoding, generator, target digest và khả năng import của downstream tools.

### 4.3 Các tầng SBOM của container

Một image có thể chứa:

1. OS packages từ distribution repositories.
2. Language packages (npm, pip, Maven, NuGet, Go modules, gems...).
3. Shared libraries/runtime dependencies.
4. Binary hoặc application artifact được copy từ build stage.
5. Components được vendor/embedded vào executable hoặc bundle.
6. Metadata về base image, build provenance và platform.

Một scanner không nhìn thấy package manager database có thể bỏ sót OS packages; một SBOM generator có thể thấy package metadata nhưng không biết binary embedded là phiên bản nào. Kết hợp **SBOM generation, scanner, source lockfiles và build provenance** để đánh giá coverage.

### 4.4 Thời điểm tạo SBOM

- **Source/build-time SBOM:** hữu ích để biết dependencies được khai báo hoặc dùng trong build.
- **Image SBOM:** mô tả các thành phần được phát hiện trong artifact container cuối cùng.
- **Runtime context:** đối chiếu image thực sự chạy, không giả định image build là image deploy.

Đối với release, ưu tiên SBOM gắn với **digest của image cuối cùng**; có thể lưu thêm source SBOM để so sánh build/runtime và giải thích thành phần build-only đã không đi vào final stage.

## 5. Sinh SBOM bằng Syft

### 5.1 Chọn target đúng

Syft có thể catalog image local hoặc image reference mà người dùng được phép truy cập. Ví dụ sau dùng image đã có trên máy lab:

```bash
set -euo pipefail

IMAGE_REF="invoice-api:lab-candidate"
syft version
docker image inspect "$IMAGE_REF" --format '{{.Id}}'

syft packages "$IMAGE_REF" \
  -o cyclonedx-json=sbom.cdx.json

syft packages "$IMAGE_REF" \
  -o spdx-json=sbom.spdx.json
```

Hai lệnh cuối tạo hai biểu diễn SBOM từ cùng image local. Nếu công cụ/phiên bản Syft không hỗ trợ format được yêu cầu, xem `syft version` và help của bản đã cài; không đổi sang một generator không rõ nguồn. **Tên file không chứng minh nội dung hợp lệ** — phải parse/validate schema và xem metadata.

Với artifact trong registry, nên dùng **immutable digest**:

```bash
# Ví dụ dạng reference; thay bằng digest đã được registry cấp và xác minh.
IMAGE_REF="registry.example.invalid/team/invoice-api@sha256:<approved-manifest-digest>"

syft packages "$IMAGE_REF" \
  -o cyclonedx-json=sbom-release.cdx.json
```

Không lưu token registry vào biến rồi echo ra log. Authentication nên theo credential helper/identity được tổ chức phê duyệt.

### 5.2 Kiểm tra SBOM sau khi sinh

Kiểm tra tối thiểu:

- Có metadata document và tool/generator version.
- Có target image/repository/digest hoặc evidence đủ để liên kết SBOM với artifact.
- Component name/version/PURL có ý nghĩa; OS packages và language packages có coverage phù hợp.
- Relationships/dependency graph có dữ liệu nếu use case cần phân tích phụ thuộc.
- Format/schema version tương thích với consumer; file không rỗng hoặc bị truncate.
- Có record thời điểm sinh, platform, command/config và hash của SBOM.

Không đếm package rồi kết luận completeness. Distroless/static binaries, vendored libraries, stripped package database và package manager metadata bị thiếu đều có thể tạo coverage gap. Ghi **nguồn phát hiện package** và các loại component chưa được bao phủ.

### 5.3 Tạo manifest evidence cho SBOM

```bash
set -euo pipefail

syft version > syft-version.txt
date -u +'%Y-%m-%dT%H:%M:%SZ' > sbom-generated-at-utc.txt

if command -v sha256sum >/dev/null 2>&1; then
  sha256sum sbom.cdx.json sbom.spdx.json \
    syft-version.txt sbom-generated-at-utc.txt > sbom-SHA256SUMS
  sha256sum -c sbom-SHA256SUMS
elif command -v shasum >/dev/null 2>&1; then
  shasum -a 256 sbom.cdx.json sbom.spdx.json \
    syft-version.txt sbom-generated-at-utc.txt > sbom-SHA256SUMS
  shasum -a 256 -c sbom-SHA256SUMS
else
  echo "INCONCLUSIVE: no approved SHA-256 utility" >&2
  exit 1
fi
```

Lệnh hash chỉ bảo vệ byte từ lúc hash. Khi bàn giao cho registry/release, cần evidence vault, access controls, artifact provenance/attestation và mapping chính xác tới digest. Không đặt toàn bộ report có dữ liệu nội bộ vào kho public.

## 6. Quét image bằng Trivy

### 6.1 Quét đúng image và lưu kết quả

Ví dụ với image local đã được phép:

```bash
set -euo pipefail

IMAGE_REF="invoice-api:lab-candidate"
trivy --version > trivy-version.txt

trivy image \
  --scanners vuln \
  --severity HIGH,CRITICAL \
  --format json \
  --output trivy-results.json \
  "$IMAGE_REF"
```

Đây là ví dụ quét vulnerability scanner; không giới hạn các finding cần triage chỉ ở HIGH/CRITICAL nếu policy yêu cầu xem tất cả severity. Có thể chạy full report và lọc khi phân tích. Không bật `--ignore-unfixed` chỉ để làm số finding giảm: finding không có bản vá vẫn cần đánh giá và có thể cần mitigation.

Đối với release candidate trong registry, dùng immutable digest:

```bash
IMAGE_REF="registry.example.invalid/team/invoice-api@sha256:<approved-manifest-digest>"
trivy image --scanners vuln --format json \
  --output trivy-release-results.json "$IMAGE_REF"
```

**Không dùng tag mutable** trong evidence cuối. Nếu scanner không truy cập registry, DB hoặc artifact, kết quả phải là lỗi/unknown; không coi report rỗng là zero vulnerabilities.

### 6.2 Các đầu vào ảnh hưởng scan result

| Input | Vì sao cần lưu? |
| --- | --- |
| Image digest và platform | Xác định đúng bytes/manifest được phân tích |
| Scanner version | Engine matching/rules có thể thay đổi giữa releases |
| Vulnerability DB timestamp/version | Advisory mới có thể xuất hiện dù image không đổi |
| Scanner configuration | Scanner nào bật, severity threshold, ignored statuses, policy |
| OS/vendor detection | Distro package backport có thể được đánh giá khác upstream |
| SBOM/generator version | Component catalog có thể khác theo tool và source |
| Suppression/ignore file | Finding bị bỏ qua có thể thay đổi verdict; cần owner/expiry |
| Exit code semantics | Phân biệt tool error, findings và policy failure |

Không đưa kết quả scan ở hai ngày khác nhau vào so sánh mà bỏ qua DB version. Khi database update, **cùng một digest có thể có thêm finding**; đó là thay đổi tri thức bảo mật, không nhất thiết artifact đã bị thay đổi.

### 6.3 Scan không phải chỉ là CVE list

Trong một pipeline container hoàn chỉnh, các lớp kiểm tra có thể gồm:

- Vulnerability scanner cho OS và language packages.
- Secret scanner cho token/key bị commit hoặc copy vào image.
- Misconfiguration scanner cho Dockerfile, Helm/Kubernetes manifests và IaC.
- License/policy review theo yêu cầu tổ chức.
- Image signature/provenance verification.
- Runtime/behavioral detection và cluster admission.

Trivy có các chế độ scanner/target khác nhau; lựa chọn `trivy image` cho image, `trivy config` cho cấu hình và `trivy fs` cho source/filesystem cần được phân biệt. Một lệnh image vulnerability scan **không tự động chứng minh** Kubernetes manifest an toàn hay secret không bị lộ trong Git.

### 6.4 Diễn giải report

Một finding thường có các trường: vulnerability ID, package, installed version, fixed version (nếu có), severity, title/description, references, status và target. Cần đối chiếu:

1. Package thực sự có trong **đúng image digest** không?
2. Package version có được vendor backport hoặc có revision suffix không?
3. Vulnerable code path có nằm trong component/feature được sử dụng không?
4. Có exploit/KEV signal, EPSS cao hoặc advisory đáng tin không?
5. Có fix version hoặc cách thay component/base image không?
6. Workload có network exposure, identity privilege hoặc dữ liệu nhạy cảm nào?
7. Có mitigation đã được triển khai và kiểm thử thực tế không?

Không tự kết luận `NOT_AFFECTED` chỉ vì code path “có vẻ không được gọi”. Cần evidence từ source/config/runtime analysis và owner/reviewer.

## 7. Phân tích rủi ro và ưu tiên finding

### 7.1 Không xếp thứ tự chỉ theo CVSS

**CVSS** mô tả mức độ nghiêm trọng theo một bộ tiêu chí kỹ thuật; không phải xác suất khai thác hay tác động riêng của tổ chức. Kết hợp thêm:

- **CISA KEV:** có bằng chứng CVE đã bị khai thác ngoài thực tế; kiểm tra catalog cập nhật và applicability.
- **EPSS:** ước lượng xác suất khai thác CVE trong khoảng thời gian dự báo; là tín hiệu thống kê, không phải cam kết.
- **Reachability:** vulnerable package/code có mặt và đường code có thể được gọi từ workload không?
- **Exploitability:** exploit có công khai, điều kiện khai thác, authentication/network prerequisite?
- **Exposure:** service internet-facing, egress rộng, tenant boundary, node/host access.
- **Privilege/blast radius:** root, Linux capabilities, privileged Pod, ServiceAccount/cloud IAM.
- **Business impact:** dữ liệu, tính sẵn sàng, yêu cầu pháp lý, vai trò dịch vụ.
- **Fixability:** fixed version, vendor backport, rebuild compatibility, mitigation.

Không cộng CVSS + EPSS + KEV thành một số “risk score” tùy ý nếu tổ chức chưa định nghĩa phương pháp. Dùng risk matrix được phê duyệt và ghi lý do ưu tiên.

### 7.2 Ma trận ưu tiên tham khảo

| Ưu tiên | Điều kiện gợi ý | Hành động |
| --- | --- | --- |
| **P0 — Emergency** | Known exploited/active exploitation hoặc critical reachable flaw trong service exposure/blast radius cao | Incident/change escalation, containment, fix/disable affected path ngay theo quy trình |
| **P1 — Urgent** | Critical/high với exposure hoặc privilege cao, fix available, KEV/EPSS signal đáng kể | Ưu tiên release khẩn, owner và deadline ngắn theo SLA |
| **P2 — Planned** | High/medium có ảnh hưởng nhưng exposure/reachability thấp hơn, hoặc chưa có exploit signal | Đưa vào sprint/remediation window, theo dõi advisory |
| **P3 — Monitor** | Low risk, not reachable hoặc mitigation được chứng minh, không có active signal | Theo dõi, re-evaluate khi DB/code/config thay đổi |

Đây là **mẫu tham khảo**, không đặt deadline cố định cho mọi tổ chức. Security policy, regulator, customer contract và incident commander có thể yêu cầu mức ưu tiên cao hơn.

### 7.3 Finding triage record

```yaml
# Synthetic record — không đại diện CVE thật.
findingId: "FINDING-DEMO-001"
vulnerabilityId: "CVE-DEMO-001"
artifact:
  repository: "registry.example.invalid/team/invoice-api"
  digest: "sha256:<synthetic-image-digest>"
  platform: "linux/amd64"
component:
  name: "demo-parser"
  version: "1.2.0"
  purl: "pkg:generic/demo-parser@1.2.0"
scanner:
  name: "Trivy"
  version: "recorded-version"
  databaseTimestampUtc: "2026-12-14T00:00:00Z"
assessment:
  severity: "HIGH"
  cvss: "review-source-score"
  kev: "NOT_LISTED_AT_ASSESSMENT_TIME"
  epss: "record-source-value-and-date"
  reachable: "UNDER_INVESTIGATION"
  internetExposed: true
  workloadPrivilege: "non-root, no extra capabilities"
decision:
  priority: "P1"
  status: "OPEN"
  owner: "invoice-api-team"
  dueUtc: "set-by-approved-SLA"
  rationale: "Synthetic example; triage requires verified evidence"
```

Giá trị trên là fixture giả. Không dùng `CVE-DEMO-001` để tra cứu advisory thực tế hoặc điền điểm CVSS/EPSS tưởng tượng. Với finding thật, dẫn link nguồn, thời điểm tra cứu, CVSS vector/version, KEV snapshot, EPSS ngày đánh giá và người review.

### 7.4 Khi nào có thể đánh dấu VEX?

Vulnerability Exploitability eXchange (VEX) mô tả trạng thái ảnh hưởng của vulnerability đối với một product/component. Các trạng thái thường gặp trong VEX gồm:

- `affected`: component/product bị ảnh hưởng.
- `not_affected`: có lý do và justification tại sao không bị ảnh hưởng.
- `fixed`: đã có phiên bản/biện pháp khắc phục.
- `under_investigation`: chưa đủ dữ liệu kết luận.

VEX không phải cách xóa finding khỏi scanner report. Nếu đánh dấu `not_affected`, ghi lý do cụ thể (ví dụ vulnerable code không hiện diện/không nằm trong execution path hoặc mitigation đã chứng minh), artifact/digest, version, reviewer và bằng chứng. Nếu không đủ evidence, giữ `under_investigation`.

## 8. Lập kế hoạch xử lý lỗ hổng

### 8.1 Từ finding sang remediation action

Không tạo ticket chỉ có tiêu đề “Fix CVE”. Một remediation item cần trả lời:

1. Finding nào, trên artifact digest/platform nào?
2. Component/package nào và installed version nào?
3. Bằng chứng ảnh hưởng và độ tin cậy ra sao?
4. Fix version nào được vendor hỗ trợ? Có backport hay cần nâng major?
5. Hành động thuộc app team, base-image team, platform hay vendor?
6. Dependency/compatibility test nào cần chạy?
7. Deadline/SLA, người phê duyệt và điều kiện escalation?
8. Rollback/fallback nào còn đạt security policy?
9. Evidence nào chứng minh finding được xử lý?

### 8.2 Các loại remediation

| Hành động | Khi phù hợp | Bằng chứng đóng |
| --- | --- | --- |
| Nâng OS package/base image | Finding thuộc distro/base layer và vendor có bản vá | New digest, SBOM, scan, vendor advisory |
| Nâng application dependency | Package language có fixed version | Lockfile diff, tests, SBOM, scan |
| Nâng runtime/framework | Branch runtime EOL hoặc nhiều package cùng affected | Compatibility/security tests, new base digest |
| Thay dependency/feature | Không có fix hoặc package không còn được duy trì | Architecture review, tests, SBOM mới |
| Rebuild/redeploy | Image đã sửa source/dependencies | New image digest và live imageID |
| Mitigate tạm thời | Chưa có fix hoặc cần thời gian chuyển đổi | Control đã deploy, evidence test, expiry/review |
| False positive/Not affected | Có evidence cho thấy finding không áp dụng | VEX/justification, reviewer, source |

Không dùng suppression làm remediation. Một finding bị ẩn khỏi dashboard vẫn có thể tồn tại trong image.

### 8.3 Ma trận ưu tiên phải ghi lý do

Ví dụ **dữ liệu giả**:

| Finding | Signal | Exposure/impact | Fix | Ưu tiên giả lập |
| --- | --- | --- | --- | --- |
| FIND-DEMO-001 | High, EPSS cần kiểm tra, không có KEV evidence trong fixture | Package ở request path của API internet-facing | Fixed version có sẵn | P1 |
| FIND-DEMO-002 | Critical, KEV listed trong fixture | Base package trong workload có quyền đọc dữ liệu nhạy cảm | Vendor update có sẵn | P0 |
| FIND-DEMO-003 | Medium, không có exploit signal | Package chỉ nằm trong build stage và không có trong final image | Không cần runtime fix nếu SBOM final xác nhận | P3/Not in final artifact |
| FIND-DEMO-004 | High nhưng component applicability chưa rõ | Workload nội bộ, reachability chưa xác minh | Cần owner kiểm tra | P2/Under investigation |

Các mức trên chỉ minh họa cách suy nghĩ. Với dữ liệu thật, phải xác minh CVE, advisory, package, image digest, exploit signal, workload context và policy SLA; không sao chép priority mẫu.

## 9. Remediation backlog và SLA

### 9.1 Mẫu risk register

| Trường | Ý nghĩa |
| --- | --- |
| Finding ID / CVE | Định danh finding và advisory |
| Artifact digest / platform | Image cụ thể và kiến trúc |
| Component / installed version | Package bị ảnh hưởng |
| Fixed version / mitigation | Phương án kỹ thuật |
| CVSS / KEV / EPSS | Tín hiệu severity/exploitation, kèm source/date |
| Reachability / exposure | Đường code, ingress/egress, identity |
| Business criticality | Dữ liệu/SLO/impact |
| Priority / due date | SLA theo policy tổ chức |
| Owner / reviewer | Người thực hiện và người xác minh độc lập |
| Exception / VEX | Reference, justification, expiry |
| Verification evidence | New digest, SBOM, scan, test, signature |

### 9.2 Ví dụ remediation plan

```yaml
# Kế hoạch giả lập, không phải tài nguyên Kubernetes.
remediationId: "REM-DEMO-2026-021"
service: "invoice-api"
artifact:
  oldDigest: "sha256:<old-image-digest>"
  platform: "linux/amd64"
finding:
  id: "FINDING-DEMO-001"
  component: "demo-parser"
  installedVersion: "1.2.0"
  targetVersion: "1.2.4"
  priority: "P1"
actions:
  - owner: "invoice-api-team"
    action: "Update lockfile and application dependency"
    status: "PLANNED"
  - owner: "container-platform"
    action: "Rebuild image with approved maintained base"
    status: "PLANNED"
  - owner: "devsecops"
    action: "Regenerate SBOM and rescan exact digest"
    status: "PLANNED"
verification:
  expectedFindingStatus: "FIXED_OR_NOT_PRESENT"
  expectedNewDigest: "sha256:<new-image-digest>"
  tests:
    - "unit/integration"
    - "SBOM validation"
    - "vulnerability scan"
    - "signature and provenance"
    - "staging rollout and runtime inventory"
deadlineUtc: "set-according-to-approved-SLA"
rollbackDigest: "sha256:<approved-supported-fallback>"
exceptionId: null
```

Không dùng digest placeholder làm lệnh deploy. Fallback phải được xác minh còn được hỗ trợ, có signature/provenance và đã qua policy gate. Nếu không có fallback an toàn, ghi rõ phương án roll-forward/traffic shift hoặc emergency decision.

### 9.3 SLA không chỉ dựa vào severity

SLA có thể chia theo P0/P1/P2/P3, nhưng cần quy định thêm:

- Known exploited/active exploitation escalation.
- Internet-facing workload và high-privilege workload.
- Finding chưa có fix hoặc vendor support đã hết.
- Production vs staging/dev; staging có thể chứa credentials/data thật.
- Thời gian từ phát hiện tới **deploy verified fix**, không chỉ merge PR.
- Quy trình xin exception, người phê duyệt và thời gian tối đa.

Không đặt ngày hạn tùy ý trong bài học làm chuẩn tổ chức. Dùng policy đã phê duyệt, regulatory commitments và risk owner.

## 10. Thực hiện remediation và rebuild

### 10.1 Fix ở nguồn tạo artifact

Nếu finding thuộc application dependency:

1. Tìm direct/transitive dependency trong lockfile và SBOM.
2. Xác minh fixed version từ vendor/upstream advisory.
3. Cập nhật lockfile bằng package manager; review transitive changes.
4. Chạy unit, integration, contract và compatibility tests.
5. Kiểm tra license/security policy và secret handling.
6. Build image mới; không patch container đang chạy bằng shell.

Nếu finding thuộc OS/base image:

1. Chọn base image được duy trì và approved.
2. Pin base image digest; xác minh vendor repository/backport status.
3. Rebuild final image; không chỉ update tag trong tài liệu.
4. So SBOM cũ/mới và xác định package thay đổi.
5. Rescan đúng digest mới và các platform được phát hành.

### 10.2 Dockerfile mẫu để review

Đây là **mẫu cấu trúc**, không phải Dockerfile hoàn chỉnh để build trực tiếp:

```dockerfile
# syntax=docker/dockerfile:1
# CI injects only an approved immutable digest; no secret is passed as ARG.
ARG APPROVED_BASE="registry.example.invalid/runtime@sha256:<approved-base-digest>"
FROM ${APPROVED_BASE}

WORKDIR /app
COPY --chown=10001:10001 app/ /app/
USER 10001:10001

ENTRYPOINT ["/app/server"]
```

Trong production, không cho người dùng tự chọn base digest không qua allowlist. Dùng multi-stage build để không mang compiler/build tools vào runtime image nếu không cần; nhưng **kiểm tra final image** vì binary có thể embed thư viện hoặc build artifact có chứa dữ liệu nhạy cảm. Build secret dùng secret mount, không đưa vào image layer hoặc build args có thể bị lưu.

### 10.3 Build image trong local lab

Chỉ chạy sau khi có base digest được phê duyệt, source/app artifact phù hợp với Dockerfile và Docker context đã xác minh là local lab:

```bash
set -euo pipefail

APPROVED_BASE='registry.example.invalid/runtime@sha256:<approved-base-digest>'
docker build --pull=false \
  --build-arg APPROVED_BASE="$APPROVED_BASE" \
  --tag invoice-api:lab-candidate .

docker image inspect invoice-api:lab-candidate \
  --format 'ID={{.Id}} REPO_DIGESTS={{json .RepoDigests}}'
```

Thay placeholder bằng digest thực đã được duyệt; nếu base image chưa có trong cache, lệnh sẽ dừng vì `--pull=false`. Không tự đổi sang một tag bất kỳ hoặc kéo image không rõ nguồn. Kết quả local tag phục vụ lab; khi phát hành staging, push qua quy trình được duyệt, lấy registry digest rồi sinh SBOM/scan lại theo digest đó.

### 10.4 Kiểm tra thay đổi dependency

So sánh:

- Component mới/thay đổi/biến mất trong SBOM.
- Version và PURL của package bị ảnh hưởng.
- Base OS release, runtime version, CA bundle và shared libraries.
- Image size/layer changes có hợp lý không.
- CVE findings đã biến mất do fix hay do scanner/DB/config thay đổi?
- Có finding mới do transitive dependency hoặc base update không?

Không chỉ nhìn số lượng finding giảm. Nếu 20 findings biến mất vì scanner không tải database, đó là lỗi kiểm chứng, không phải remediation.

## 11. Xác minh image sau remediation

### 11.1 Một release candidate phải qua nhiều gate

```mermaid
flowchart TD
    A["New image digest"] --> B["SBOM generated for exact digest"]
    B --> C["Schema + component coverage checks"]
    C --> D["Vulnerability scan + DB freshness"]
    D --> E{"Findings within policy?"}
    E -- "No" --> F["Triage / fix / approved exception"]
    F --> B
    E -- "Yes" --> G["Secret + config + license checks"]
    G --> H["Signature + provenance verification"]
    H --> I["Promote exact digest to staging"]
    I --> J["Admission + rollout tests"]
    J --> K["Runtime imageID and monitoring checks"]
```

### 11.2 Điều kiện đóng finding

| Status | Điều kiện | Bằng chứng |
| --- | --- | --- |
| `FIXED` | Package đã nâng/patch và scanner không còn finding cho digest mới; lý do rõ | New SBOM, scan, fixed package version |
| `NOT_PRESENT` | Component không còn trong final image | SBOM + package/source inspection |
| `NOT_AFFECTED` | Có justification kỹ thuật đã review | VEX/analysis, affected code path evidence |
| `MITIGATED` | Control bù trừ đã triển khai, tested và có expiry/review | Config/policy + test evidence |
| `ACCEPTED_RISK` | Risk owner chấp nhận qua process và TTL | Signed exception/ticket |
| `UNDER_INVESTIGATION` | Chưa đủ evidence | Owner, due date, next action |

Không đánh dấu `FIXED` khi chỉ đổi version trong lockfile; cần chứng minh artifact mới được build và deployed đúng. Không đánh dấu `NOT_AFFECTED` khi chỉ không tái hiện được exploit.

### 11.3 SBOM diff và vulnerability diff

Hai phép so sánh khác nhau:

- **SBOM diff:** package/component graph thay đổi giữa digest cũ và mới.
- **Vulnerability diff:** findings thay đổi giữa hai lần scan.

Khi đọc diff, ghi scanner DB version và policy. Nếu SBOM giống hệt nhưng vulnerability diff khác, xem DB/advisory update. Nếu SBOM thay đổi nhưng vulnerability diff không đổi, có thể dependency mới không có finding theo DB hiện tại — không có nghĩa dependency không có rủi ro.

### 11.4 Không để suppression thành đường tắt

Nếu cần ignore/suppress:

- Gắn suppression vào finding ID + component + artifact/policy scope phù hợp.
- Có lý do, evidence, owner, reviewer và expiry.
- Tách false positive khỏi accepted risk và mitigation.
- Theo dõi suppression hết hạn; scanner upgrade có thể đổi finding ID/matching.
- Không ignore toàn package family hoặc severity toàn cục chỉ để giảm số lượng.

Suppression phải xuất hiện trong evidence report. Một dashboard không hiển thị finding do suppression không được báo là scanner không phát hiện.

## 12. Ký image, provenance và phát hành qua registry

### 12.1 Kết nối SBOM với image digest

SBOM cần gắn với đúng image digest thông qua artifact reference hoặc attestation/provenance được quản trị. Khi push image mới, registry cấp digest mới; phải bảo đảm:

1. SBOM target digest khớp artifact đã build.
2. Scan report dùng đúng digest/platform.
3. Signature/attestation tham chiếu cùng digest.
4. Registry promotion giữ nguyên digest hoặc ghi lại mapping nếu copy/re-sign theo chính sách.
5. Deployment manifest dùng đúng digest được duyệt.

### 12.2 Image signature và SBOM attestation

Signature giúp xác minh artifact được ký bởi signer/trust policy được chấp nhận. Provenance mô tả source/build process. SBOM attestation gắn BOM với artifact. Ba loại này hỗ trợ nhau nhưng không thay thế:

- Signed image có thể chứa CVE.
- SBOM hợp lệ có thể liệt kê package vulnerable.
- Provenance hợp lệ không chứng minh runtime config an toàn.
- Scan sạch không chứng minh image do builder tin cậy tạo.

Không dùng private key trực tiếp trên máy developer; dùng signing service/workload identity và trust policy theo quy trình tổ chức.

### 12.3 Promotion gate

Chỉ promote khi:

- Image digest đã xác định và không đổi sau scan.
- SBOM hợp lệ, đủ metadata và được lưu.
- Scanner DB đủ mới theo policy; lỗi DB/scan là HOLD.
- Finding vượt ngưỡng được fix, mitigate hoặc exception phê duyệt.
- Secret/config/license checks đạt yêu cầu.
- Signature/provenance và signer identity được xác minh.
- Release approval liên kết commit, build run và digest.

Không dùng tag mutable làm đối tượng ký/approve duy nhất. Không cho registry robot account push đè lên digest hoặc repo production ngoài pipeline được duyệt.
## 13. Đưa image đã xác minh vào Kubernetes

### 13.1 Desired state dùng digest đã duyệt

Ví dụ Deployment staging có hardening cơ bản:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: invoice-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/team/invoice-api@sha256:<approved-image-digest>
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

Manifest này chỉ minh họa. Cần điều chỉnh probes, writable paths, Service, secrets, storage, NetworkPolicy, HPA/PDB và resource sizing theo ứng dụng. Không apply khi digest còn placeholder hoặc chưa có approval. Nếu app cần ghi file, mount đúng volume/path được duyệt thay vì bật root filesystem write tùy tiện.

### 13.2 Kiểm tra admission trước deploy

Trước khi gửi request, xác minh context, namespace owner và quyền:

```bash
set -euo pipefail

kubectl config current-context
NS="invoice-staging" # Chỉ thay bằng namespace được cấp phép.
kubectl auth can-i create deployments.apps -n "$NS"

# Server-side dry-run: request được gửi tới API server nhưng không lưu object.
kubectl apply --dry-run=server -n "$NS" \
  -f deployment.yaml -o yaml
```

**Dry-run ALLOW** chỉ chứng minh request được admission chấp nhận trong cluster/namespace/version/identity đã thử. Nó không chứng minh image có thể pull, container start, probes pass, runtime imageID đúng hoặc scanner không có finding. **Dry-run DENY** cần xác định đúng source (PSA, webhook, RBAC, schema, quota) trước khi tính là test của một control cụ thể.

Nếu tổ chức yêu cầu promotion qua GitOps, không dùng `kubectl apply` trực tiếp vào production để bỏ qua review. Cập nhật manifest qua PR và xác minh controller reconcile đúng revision.

### 13.3 Xác minh runtime image identity

Sau khi release được duyệt vào staging, đọc thông tin theo quyền được cấp:

```bash
kubectl get pods -n "$NS" -l app=invoice-api -o wide

kubectl get pods -n "$NS" -l app=invoice-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" UID="}{.metadata.uid}{" NODE="}{.spec.nodeName}{"\n"}{range .status.containerStatuses[*]}{"CONTAINER="}{.name}{" IMAGEID="}{.imageID}{"\n"}{end}{end}'
```

So sánh desired `image` trong Deployment template với runtime `imageID` theo cách hiểu của CRI/registry. Không yêu cầu chuỗi imageID phải giống y hệt index digest nếu node chạy platform child manifest. Ghi Pod UID, node architecture, runtime, timestamp và digest mapping.

### 13.4 Đối chiếu mọi controller

Không dừng ở Deployment. Inventory cần xem:

- Deployment/ReplicaSet, StatefulSet, DaemonSet.
- Job/CronJob templates, Jobs đang chạy.
- Init containers, sidecars và ephemeral/debug containers.
- Mutating webhook có thể inject container/image.
- Namespace khác hoặc workload được GitOps quản lý ở repository riêng.

Admission policy áp dụng cho request mới; nó không tự sửa Pod đang chạy. Nếu remediation yêu cầu toàn cluster không còn digest cũ, phải reconcile **desired controller references** và **observed Pod imageIDs**.

## 14. Runtime validation và monitoring

### 14.1 Image scan không kết thúc ở CI

Sau khi deploy, tiếp tục kiểm chứng:

| Lớp | Kiểm tra | Evidence |
| --- | --- | --- |
| Image identity | Runtime imageID, Pod UID, node/platform | Kubernetes API/CRI inventory |
| Pod hardening | runAsNonRoot, capabilities, seccomp, read-only FS | Pod spec + admission result |
| Workload identity | ServiceAccount, automount token, cloud federation scope | RBAC/IAM config/audit |
| Network | Ingress/egress theo allowlist và CNI policy | Network flow/policy evidence |
| Runtime behavior | Process/network/file alerts theo rule được duyệt | Falco/EDR event, sensor health |
| Availability | Readiness, latency, errors, restart, saturation | Metrics/logs/SLO |
| Drift | Desired GitOps digest so với live Pods/controllers | Reconciliation report |

### 14.2 Runtime monitoring không thay remediation

Falco/EDR có thể phát hiện một số hành vi runtime, nhưng không vá package hoặc làm cho CVE biến mất. NetworkPolicy có thể giảm exposure nhưng không thay patch. Non-root/least privilege giảm blast radius nhưng không thay SBOM và scan. Mỗi biện pháp cần có **claim riêng** và test riêng.

### 14.3 Kiểm tra sau khi deploy

- Pod chạy đúng image digest đã promote, bao gồm platform mapping.
- Không có container cũ còn chạy ngoài rollout scope.
- Admission và runtime policy vẫn ở revision đã phê duyệt.
- Scanner/SBOM/provenance evidence truy xuất được.
- Falco/EDR sensor healthy trên các node thuộc scope; không có event drop bất thường.
- Service SLO/health không suy giảm ngoài ngưỡng change plan.
- Không phát hiện Secret mới trong image layers/logs/artifacts.
- Rollback/roll-forward plan vẫn khả thi và không quay về image không được duyệt.
## 15. Lab A — Sinh SBOM và scan image được phê duyệt

**Mục tiêu:** tạo SBOM SPDX/CycloneDX cho một image local hoặc staging được phép, scan vulnerability và liên kết output với đúng artifact. Lab không dùng image cố ý dễ bị khai thác.

### 15.1 Preconditions

- Docker Engine local đã xác minh context hoặc image registry staging được cấp quyền.
- Có image candidate đã được tổ chức cho phép, không phải image production tùy tiện.
- Syft và Trivy cài từ nguồn tin cậy; ghi version.
- Có thư mục làm việc riêng và quyền lưu evidence.
- Nếu dùng registry private, xác thực bằng credential helper/identity đã được duyệt; không copy password vào shell history.

Nếu chưa có image, yêu cầu platform cung cấp một image demo được phê duyệt hoặc dừng lab ở `NOT_RUN`. Không tự chọn một image vulnerable từ Internet để tạo finding.

### 15.2 Guard và identity

```bash
set -euo pipefail
umask 077

docker context show
syft version
trivy --version

IMAGE_REF="invoice-api:lab-candidate" # Thay bằng image do bạn sở hữu.
docker image inspect "$IMAGE_REF" --format '{{.Id}}'
```

Xác nhận `IMAGE_REF` thuộc đúng lab. Nếu `docker context` trỏ remote Engine chưa xác minh hoặc image không thuộc phạm vi, **STOP**. Không thay context sang production.

### 15.3 Tạo SBOM

```bash
set -euo pipefail

syft packages "$IMAGE_REF" \
  -o cyclonedx-json=sbom.cdx.json
syft packages "$IMAGE_REF" \
  -o spdx-json=sbom.spdx.json

test -s sbom.cdx.json
test -s sbom.spdx.json
```

Nếu Syft không thể catalog target hoặc không hỗ trợ output format, lưu lỗi đã redacted và ghi `INCONCLUSIVE`. Không tạo file rỗng thủ công để làm test xanh.

### 15.4 Scan image

```bash
set -euo pipefail

trivy image --scanners vuln --format json \
  --output trivy-full-report.json "$IMAGE_REF"

test -s trivy-full-report.json
```

Lệnh này yêu cầu scanner hoàn tất; nếu DB download/network lỗi hoặc tool trả nonzero, lưu stderr an toàn và phân loại nguyên nhân. Nếu cần CI fail theo ngưỡng, cấu hình exit code theo policy riêng; **không** đổi report hay tắt scanner để đạt PASS.

### 15.5 Kiểm tra và lưu bằng chứng

Ghi một file manifest trong thư mục lab:

```text
image_ref: invoice-api:lab-candidate
docker_image_id: <value-from-inspect>
repo_digest: <value-if-available>
platform: <os/architecture>
syft_version: <exact-version>
trivy_version: <exact-version>
sbom_format: cyclonedx-json + spdx-json
scanner_database: <timestamp/version-if-reported>
scan_configuration: vuln scanner, full report
generated_at_utc: <timestamp>
limitations: local tag is not proof of registry digest
```

Hash các file SBOM, scan report và manifest bằng SHA-256. Giữ raw reports trong nơi có quyền hạn; nếu chia sẻ, tạo bản sanitized riêng. Không đưa report chứa private registry paths hoặc thông tin nhạy cảm vào repo public.

### 15.6 Tiêu chí đánh giá

| Kiểm tra | PASS | FAIL/INCONCLUSIVE |
| --- | --- | --- |
| Image scope | Đúng local image/approved staging image | Remote context chưa xác minh → INCONCLUSIVE |
| SBOM | Hai file không rỗng, metadata/schema được validate | Tool error/empty/corrupt → FAIL hoặc INCONCLUSIVE theo nguyên nhân |
| Scanner | Report gắn đúng image và scanner version | DB/image access error → INCONCLUSIVE |
| Evidence | Hash verify PASS, manifest đầy đủ | Hash mismatch → FAIL integrity |
| Artifact identity | Digest/platform được xác minh hoặc nêu rõ local-only | Tag được trình bày như immutable digest → FAIL reporting |

**Lab A PASS** chỉ có nghĩa quy trình SBOM/scan/evidence đã chạy đúng cho image cụ thể trong lab; không có nghĩa image không còn lỗ hổng.

## 16. Lab B — Triage finding giả và lập remediation plan

**Mục tiêu:** thực hành phân tích severity/exploitability/reachability và viết kế hoạch xử lý bằng **synthetic dataset**. Không cần tải image dễ bị tổn thương, không tra cứu hoặc gán CVSS cho CVE giả.

### 16.1 Finding dataset giả

```yaml
dataset: "TRAINING_SYNTHETIC_ONLY"
artifact:
  name: "invoice-api"
  digest: "sha256:FAKE_IMAGE_DIGEST"
  platform: "linux/amd64"
findings:
  - id: "FIND-DEMO-01"
    vulnerability: "CVE-DEMO-001"
    component: "demo-parser"
    installed: "1.2.0"
    fixed: "1.2.4"
    severity: "HIGH"
    kev: "UNKNOWN"
    epss: "NOT_PROVIDED"
    reachability: "CONFIRMED_REQUEST_PATH"
    exposure: "INTERNET_FACING"
    privilege: "NON_ROOT"
  - id: "FIND-DEMO-02"
    vulnerability: "CVE-DEMO-002"
    component: "demo-base-package"
    installed: "4.0.0"
    fixed: "4.0.3"
    severity: "CRITICAL"
    kev: "LISTED_IN_TRAINING_FIXTURE"
    epss: "HIGH_IN_TRAINING_FIXTURE"
    reachability: "UNKNOWN"
    exposure: "INTERNAL_API"
    privilege: "READS_SENSITIVE_DATA"
  - id: "FIND-DEMO-03"
    vulnerability: "CVE-DEMO-003"
    component: "build-tool-only"
    installed: "2.0.0"
    fixed: null
    severity: "MEDIUM"
    kev: "NOT_LISTED_IN_TRAINING_FIXTURE"
    epss: "LOW_IN_TRAINING_FIXTURE"
    reachability: "NOT_IN_FINAL_IMAGE"
    exposure: "NONE_IN_RUNTIME"
    privilege: "NONE"
```

Các trường KEV, EPSS, severity và reachability đều giả. Trong thực tế, phải kiểm tra nguồn chính thức, ngày dữ liệu, component applicability và image digest.

### 16.2 Phân tích và xếp ưu tiên

Trả lời cho từng finding:

1. Có component trong SBOM của final image không?
2. Có fixed version? Nâng phiên bản có thay đổi API/ABI?
3. Finding có KEV/exploit evidence thực không? EPSS được lấy vào ngày nào?
4. Vulnerable code path có reachable? Evidence là gì?
5. Workload exposure, data sensitivity và privilege ra sao?
6. Hành động: fix, upgrade, replace, mitigate, investigate hay VEX?
7. Owner, deadline theo SLA và reviewer là ai?

Một kết luận mẫu:

| Finding | Đề xuất | Lý do |
| --- | --- | --- |
| FIND-DEMO-01 | P1, nâng dependency lên fixed version, test API/contract | Reachable trong request path và service internet-facing |
| FIND-DEMO-02 | P0, escalate để xác minh KEV/reachability ngay; ưu tiên patch base package | Critical/KEV signal trong fixture, workload đọc dữ liệu nhạy cảm |
| FIND-DEMO-03 | Xác minh không có trong final image; ghi source/build-only scope | Không được mặc định finding ảnh hưởng runtime nếu component không có trong final artifact |

### 16.3 Viết remediation record

Mỗi ticket phải có:

- Finding ID, artifact digest, component/PURL, installed/fixed version.
- CVSS vector, KEV/EPSS source/date, reachability/exposure evidence.
- Proposed fix và owner.
- Compatibility tests, rebuild, SBOM regeneration, rescan.
- Deadline theo SLA và escalation path.
- Rollback digest đã được security review.
- Verification criteria và evidence location.

**Lab B PASS** khi người học giải thích được vì sao chọn priority, không chỉ sort theo severity; các unknowns được giữ nguyên, không gán số liệu giả; remediation action có owner/deadline/test/evidence.
## 17. Lab C — Kiểm chứng Kubernetes admission và runtime identity

**Mục tiêu:** nối kết quả SBOM/scan với một manifest Kubernetes được harden và kiểm tra admission. Lab mặc định chỉ dùng **server-side dry-run**; không lưu Pod, không rollout production và không tạo Pod privileged.

### 17.1 Preconditions

- Cluster lab/staging có owner cấp quyền và context được xác minh.
- Namespace có Pod Security Admission `enforce=restricted` do platform xác nhận.
- Có quyền `create pods` trong namespace; không cần `pods/exec`, `secrets`, node access hoặc `cluster-admin`.
- Image reference là digest của candidate đã được phê duyệt; placeholder phải được thay bằng digest thật **chỉ trong môi trường lab**.
- Nếu chưa có cluster/permission, đánh dấu `NOT_RUN`, không mượn kubeconfig production.

### 17.2 Kiểm tra context và quyền

```bash
set -euo pipefail

kubectl config current-context
NS="security-capstone-lab" # Namespace được platform giao.
kubectl auth can-i create pods -n "$NS"
```

Nếu context sai hoặc quyền không phải `yes`, dừng và ghi `INCONCLUSIVE`. Không đổi namespace hoặc identity để vượt qua policy.

### 17.3 Positive fixture: Pod Restricted hợp lệ

Tạo file `pod-allow.yaml` trong thư mục lab riêng:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sbom-validation-positive
  labels:
    app: sbom-validation
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/invoice-api@sha256:<approved-image-digest>
      command: ["/app/server", "--self-test"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Đây là fixture minh họa; image cần hỗ trợ user/command và digest phải là candidate thực đã được duyệt. Nếu app không có `--self-test`, thay bằng lệnh kiểm tra vô hại do app owner cung cấp; không dùng shell để dò secrets hoặc đọc filesystem production.

### 17.4 Negative fixture: vi phạm Pod Security

Tạo bản sao `pod-deny.yaml` với cùng spec và chỉ thêm `hostPID: true` dưới `spec`, đồng thời đổi tên thành `sbom-validation-negative`. Đây là request giả lập, không được lưu hoặc chạy Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sbom-validation-negative
spec:
  hostPID: true
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/invoice-api@sha256:<approved-image-digest>
      command: ["/app/server", "--self-test"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Mục đích chỉ là xác minh PSA Restricted từ chối thuộc tính `hostPID`. Không thêm `privileged`, hostPath, hostNetwork hoặc mount runtime socket để thử nhiều thứ cùng lúc.

### 17.5 Chạy server-side dry-run và kiểm tra reason

```bash
set -euo pipefail

kubectl create -n "$NS" --dry-run=server \
  -f pod-allow.yaml -o name

set +e
DENY_OUTPUT="$(kubectl create -n "$NS" --dry-run=server \
  -f pod-deny.yaml -o name 2>&1)"
DENY_EXIT=$?
set -e

if [ "$DENY_EXIT" -eq 0 ]; then
  echo "FAIL: hostPID fixture was accepted"
  exit 1
elif [[ "$DENY_OUTPUT" == *"violates PodSecurity"* &&
        "$DENY_OUTPUT" == *"hostPID"* ]]; then
  echo "PASS: hostPID was denied by PodSecurity"
else
  echo "INCONCLUSIVE: denial was not attributed to PodSecurity hostPID"
  exit 1
fi
```

**Expected:** positive được API server chấp nhận ở dry-run; negative bị từ chối và response nêu rõ PodSecurity/hostPID. Nếu `Forbidden`, timeout, webhook error, quota hoặc schema error, đó không phải bằng chứng PSA PASS. Nếu negative được ALLOW trong namespace đúng, ghi FAIL enforcement và báo platform owner; không deploy Pod vi phạm thật.

### 17.6 Runtime identity chỉ đọc

Nếu một release staging đã được owner triển khai theo GitOps, có thể đọc Pods bằng quyền được cấp:

```bash
kubectl get pods -n "$NS" -l app=invoice-api -o wide

kubectl get pods -n "$NS" -l app=invoice-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" UID="}{.metadata.uid}{" NODE="}{.spec.nodeName}{"\n"}{range .status.containerStatuses[*]}{"IMAGEID="}{.imageID}{"\n"}{end}{end}'
```

Không có Pod vì lab chỉ dry-run là bình thường; ghi `NOT_APPLICABLE` cho runtime evidence. Nếu staging có Pod, đối chiếu imageID/architecture/digest mapping, không lấy tên Pod hoặc tag làm bằng chứng duy nhất.

### 17.7 Tiêu chí Lab C

| Test | Expected | PASS khi |
| --- | --- | --- |
| Context/RBAC | Đúng cluster/namespace, `create pods=yes` | Identity/permission evidence khớp |
| Positive dry-run | API chấp nhận manifest Restricted | Không bị policy khác chặn; request không lưu |
| Negative dry-run | DENY bởi PodSecurity do `hostPID` | Response có đúng nguồn/lý do |
| Runtime inventory | Đối chiếu đúng digest nếu đã có staging rollout | Pod UID/imageID/node được ghi |
| Evidence | Fixture hash, UTC, client/server version, response đã redacted | Có manifest và phạm vi rõ |

## 18. Capstone — Từ finding đến release candidate đã xác minh

### 18.1 Nhiệm vụ tổng hợp

Trong vai nhóm DevSecOps, hoàn thành chuỗi sau với image đã được phép:

1. Chọn artifact và ghi identity/digest/platform.
2. Sinh SBOM CycloneDX và/hoặc SPDX; xác minh schema/metadata.
3. Chạy vulnerability scan, lưu tool version, DB timestamp và raw report.
4. Phân loại finding theo CVSS, KEV, EPSS, reachability, exposure và business impact.
5. Lập remediation plan cho các finding vượt policy.
6. Rebuild hoặc tạo candidate mới sau remediation.
7. Sinh lại SBOM, rescan **new digest**, so sánh SBOM/vulnerability diffs.
8. Xác minh signature/provenance và promotion policy.
9. Kiểm tra admission/Pod hardening trong cluster lab.
10. Đối chiếu runtime imageID khi staging rollout đã được duyệt.
11. Gói evidence, test results, limitations và quyết định release.

### 18.2 Gate quyết định release

| Gate | PASS | HOLD/DENY |
| --- | --- | --- |
| Artifact identity | Digest/platform xác định | Tag mutable hoặc digest mismatch |
| SBOM | Được sinh/validate, gắn đúng digest | File rỗng, schema lỗi, thiếu mapping |
| Vulnerability scan | DB đủ mới, findings được xử lý theo policy | Scan error, DB stale, finding vượt ngưỡng chưa xử lý |
| Risk triage | Owner/priority/justification có evidence | Unknown bị đánh dấu clean |
| Remediation | Fix/mitigation được triển khai và verify | Chỉ có ticket/PR, chưa có artifact mới |
| Signature/provenance | Trust policy chấp nhận đúng digest | Untrusted signer/wrong digest/missing attestation |
| Admission | Restricted workload ALLOW, violation DENY đúng reason | PSA/webhook bypass hoặc checker error |
| Runtime | Live imageID khớp candidate đã duyệt | Old digest, unknown node/platform, sensor gap |
| Evidence | Manifest/hash/report/approvals truy xuất được | Thiếu evidence hoặc lộ Secret |

Kết quả cuối:

- `RELEASE_READY`: tất cả gate bắt buộc PASS trong scope.
- `HOLD`: thiếu bằng chứng, scanner/registry/admission unavailable hoặc trạng thái UNKNOWN.
- `BLOCKED`: có vi phạm policy chưa được remediation/exception hợp lệ.
- `ACCEPTED_RISK`: chỉ khi risk owner có thẩm quyền phê duyệt ngoại lệ cụ thể, TTL và bù trừ; không được ghi thành `RELEASE_READY` mặc định.

### 18.3 Gói bàn giao capstone

| File/record | Mục đích |
| --- | --- |
| `artifact-identity.yaml` | Repository, digest, platform, source commit, build ID |
| `sbom.cdx.json` / `sbom.spdx.json` | Inventory components |
| `scan-report.json` | Findings, scanner version, DB timestamp/config |
| `risk-register.csv` hoặc ticket set | Priority, owner, due date, action |
| `remediation-plan.yaml` | Fix, tests, rollback, approvals |
| `verification-report.md` | SBOM/scan/signature/admission/runtime results |
| `evidence-manifest.yaml` + `SHA256SUMS` | Hashes, timestamps, collector, storage references |
| `release-decision.yaml` | RELEASE_READY/HOLD/BLOCKED/ACCEPTED_RISK và lý do |

Không lưu raw credentials, kubeconfig, signing key hoặc Secret vào gói bàn giao. Evidence raw phải ở vault được kiểm soát; gói release chỉ tham chiếu đúng ID/hash và bản sanitized.
## 19. Evidence manifest và báo cáo cuối

### 19.1 Mẫu manifest

Mẫu dưới đây là **record giả lập**, không phải Kubernetes object:

```yaml
schemaVersion: "container-security-evidence/v1-demo"
assessmentId: "CAPSTONE-DEMO-003"
classification: "TRAINING_SYNTHETIC"
createdAtUtc: "2026-12-14T10:00:00Z"
subject:
  service: "invoice-api"
  sourceCommit: "<commit-sha>"
  buildRunId: "<ci-run-id-and-attempt>"
  repository: "registry.example.invalid/team/invoice-api"
  imageIndexDigest: "sha256:<index-digest>"
  platformManifestDigest: "sha256:<child-digest>"
  platform: "linux/amd64"
sbom:
  generator: "Syft"
  version: "<exact-version>"
  format: "CycloneDX JSON"
  file: "sbom.cdx.json"
  sha256: "<hash-of-exact-file-bytes>"
scanner:
  name: "Trivy"
  version: "<exact-version>"
  databaseTimestampUtc: "<reported-db-time>"
  configuration: "vulnerability scanner; policy reference"
  report: "trivy-full-report.json"
  reportSha256: "<hash-of-exact-file-bytes>"
triage:
  findingsOpen: 0
  findingsFixed: 0
  acceptedRisk: 0
  underInvestigation: 0
  riskRegister: "risk-register-reference"
verification:
  signature: "verified-by-approved-trust-policy"
  provenance: "attestation-reference"
  admission: "restricted-positive-and-negative-tests"
  runtime: "pod-uid-imageid-and-node-evidence"
decision:
  status: "NOT_RUN"
  reviewer: "assigned-security-reviewer"
  limitations: "synthetic template; replace with verified evidence"
```

Không điền số finding giả hoặc trạng thái PASS chỉ để hoàn thiện mẫu. Trong thực tế, các count phải được tính từ report đã được kiểm tra; phân biệt finding bị suppress, accepted risk, fixed và not affected. `databaseTimestampUtc` chỉ ghi nếu tool/DB cung cấp đáng tin cậy; nếu không, ghi unknown và mở gap thay vì tự đoán.

### 19.2 Chain of custody

| Bước | Record |
| --- | --- |
| Capture | Người/công cụ thu thập, nguồn, thời điểm UTC, scope |
| Hash | SHA-256 và byte size của từng artifact |
| Upload | Evidence vault ID, uploader, server receipt, access policy |
| Review | Reviewer, thời điểm, decision, ticket/approval |
| Transfer | Người giao/nhận, lý do, hash verify trước/sau |
| Retention | Retention class, legal hold nếu có, expiry |

Hash chứng minh bytes không thay đổi kể từ lúc tính hash; nó không tự chứng minh collector/source đáng tin. Với evidence quan trọng, dùng vault có access audit/immutability và signature/attestation theo chính sách.

### 19.3 Report phải phân biệt trạng thái

| Status | Cách dùng |
| --- | --- |
| `PASS` | Test thực sự chạy, assertion đúng và evidence xác minh được |
| `FAIL` | Assertion sai, policy bị bypass hoặc artifact không đạt gate |
| `INCONCLUSIVE` | Scanner/DB/backend/permission/source không đủ để kết luận |
| `NOT_RUN` | Lab chưa thực thi hoặc không có môi trường |
| `NOT_APPLICABLE` | Control không áp dụng trong scope, có lý do |
| `ACCEPTED_RISK` | Risk owner có thẩm quyền chấp nhận bằng record có TTL |
| `FIXED` | Finding đã được xử lý và xác minh trên artifact mới |
| `UNDER_INVESTIGATION` | Chưa đủ bằng chứng; có owner và bước tiếp theo |

Một report có `INCONCLUSIVE` không thể được tổng hợp thành `RELEASE_READY` nếu gate đó là bắt buộc. Không coi `NOT_RUN` là PASS.

## 20. Troubleshooting thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Syft không đọc image | Image chưa có local, registry auth hoặc daemon/runtime access lỗi | Xác minh context, image reference và quyền; ghi INCONCLUSIVE nếu chưa khắc phục |
| SBOM không có OS packages | Image distroless/stripped metadata hoặc cataloger không nhận diện | Đối chiếu base image, package DB, build/source SBOM và generator version |
| SBOM package count thay đổi | Generator/schema/platform/build context thay đổi | So digest, tool version, platform và source inputs |
| Trivy DB không tải được | Network/proxy/cache/registry mirror lỗi | Không báo zero findings; khôi phục DB theo quy trình hoặc HOLD |
| Trivy report không có finding | Image sạch theo DB/policy, scanner không nhận diện package hoặc scanner config không đúng | Kiểm tra scan completion, DB freshness, target digest, package coverage |
| Scanner báo CVE nhưng vendor nói đã backport | Version mapping/advisory khác upstream | Xác minh vendor advisory/OVAL và package revision; lưu justification có review |
| Finding biến mất sau khi thêm ignore file | Suppression che finding | Review scope/reason/expiry; không đánh dấu FIXED |
| CVE mới xuất hiện dù digest không đổi | DB/advisory/ruleset update | Lưu DB version/time cũ-mới và triage lại |
| Local image có RepoDigests rỗng | Chưa push/registry digest chưa có | Chỉ báo local artifact identity; staging push được duyệt rồi scan lại digest |
| Image index/Pod imageID khác nhau | Multi-arch child manifest hoặc CRI formatting | Map index → child digest theo node architecture |
| Admission dry-run bị Forbidden | RBAC không cho create request | INCONCLUSIVE cho PSA; xác minh identity/role |
| Admission dry-run timeout | API server/webhook/network unavailable | INCONCLUSIVE; không coi là DENY policy |
| Negative Pod bị policy khác chặn | Quota/webhook/schema/RBAC chặn trước PSA | Không tính PSA PASS nếu không có reason phù hợp |
| Runtime Pod vẫn dùng old image | Rollout chưa xong, controller chưa update, node/Pod chưa recreate | Kiểm tra Pod UID, controller templates, Jobs/CronJobs và rollout status |
| Rollback đưa lại image có CVE | Revision cũ chứa artifact chưa được duyệt | Dùng fallback digest supported/approved; không rollout undo mù |
| Hash mismatch | File bị đổi, encoding/newline conversion hoặc transfer lỗi | Giữ bản gốc, ghi mismatch, kiểm tra custody; không sửa hash để khớp |
| Release gate PASS dù scanner error | Pipeline nuốt exit code hoặc report rỗng được coi clean | Regression test error path, required checks và fail-closed policy |

### 20.1 Điều tra scanner “zero findings”

Trước khi báo sạch, kiểm tra:

1. Scanner có thực sự exit thành công và report có metadata target không?
2. DB có được tải/cập nhật theo policy không?
3. Đúng image digest/platform hay chỉ tag?
4. Scanner có bật vulnerability scanner cho image không?
5. SBOM/catalog có nhận diện OS và language packages không?
6. Ignore/suppression rules có che finding không?
7. Kết quả có gắn với final image hay chỉ source/build stage?

Nếu không xác minh được các câu trên, verdict là `INCONCLUSIVE`, không phải `CLEAN`.

## 21. Checklist capstone

### Artifact và SBOM

- [ ] Có source commit, build run ID/attempt, Dockerfile revision và base image digest.
- [ ] Có immutable image digest; multi-arch có index/child manifest và platform mapping.
- [ ] SBOM được tạo từ **final image**, không chỉ lockfile/source.
- [ ] SPDX/CycloneDX schema được validate, metadata và generator version được ghi.
- [ ] OS, language, vendored/static components và coverage gaps được xem xét.
- [ ] SBOM hash và link tới artifact digest có thể kiểm tra.

### Vulnerability scan và triage

- [ ] Scanner version, DB timestamp/version, flags/config và target digest được lưu.
- [ ] Scan hoàn tất; lỗi DB/network không bị coi là zero finding.
- [ ] Finding được deduplicate và map tới component/version/PURL.
- [ ] CVSS, KEV, EPSS, reachability, exploitability, exposure và business impact được xem xét.
- [ ] Vendor backport/applicability được kiểm tra; không dựa vào upstream version đơn lẻ.
- [ ] VEX/NOT_AFFECTED có justification và reviewer; unknown vẫn UNDER_INVESTIGATION.
- [ ] Suppression có scope, reason, owner, expiry và xuất hiện trong report.

### Remediation và release

- [ ] Mỗi finding có owner, priority, deadline/SLA, fix/mitigation và test plan.
- [ ] Rebuild tạo digest mới; SBOM và scan được tạo lại cho digest đó.
- [ ] Compatibility tests, security tests và rollback plan được xác minh.
- [ ] Signature/provenance/trust policy tham chiếu đúng digest.
- [ ] Registry promotion không thay artifact sau khi scan/sign.
- [ ] CI/admission fail closed khi scanner, DB hoặc verifier không xác minh được.

### Kubernetes/runtime

- [ ] Pod spec dùng digest đã duyệt và securityContext least privilege.
- [ ] Admission positive/negative tests kiểm tra đúng reason.
- [ ] Live Pod imageIDs/Pod UIDs/nodes được đối chiếu với desired controller references.
- [ ] Init/sidecar/Job/CronJob/DaemonSet/StatefulSet không bị bỏ sót.
- [ ] Runtime monitoring có sensor coverage/health và alert delivery evidence.
- [ ] SLO/health và rollout được kiểm tra; không rollback về digest chưa được duyệt.

### Evidence và kết luận

- [ ] Có raw report và sanitized report, hash/manifest và chain of custody.
- [ ] Không có token, kubeconfig, private key, Secret hoặc PII không cần thiết.
- [ ] Expected/observed, PASS/FAIL/INCONCLUSIVE/NOT_RUN được phân biệt.
- [ ] Scope, thời gian UTC, tool versions, policy revision và limitations được ghi.
- [ ] Release decision có reviewer/owner và evidence truy xuất được.

## 22. Câu hỏi tự kiểm tra

1. SBOM khác vulnerability scan report ở điểm nào?
2. Vì sao cần SBOM của final image thay vì chỉ dựa vào package lockfile?
3. Tag, Docker image ID, OCI manifest digest và image index digest khác nhau ra sao?
4. Một SBOM có đầy đủ OS packages nhưng thiếu vendored binary có thể tạo loại coverage gap nào?
5. Vì sao phải ghi Syft version, Trivy version và vulnerability DB timestamp?
6. Cùng một digest có thể xuất hiện finding mới sau hai tuần vì sao?
7. CVSS, KEV và EPSS cung cấp các loại tín hiệu khác nhau thế nào?
8. Vì sao finding HIGH có thể được ưu tiên cao hơn finding CRITICAL trong một bối cảnh cụ thể?
9. Khi nào có thể đánh dấu VEX `not_affected` và cần evidence gì?
10. Vì sao `--ignore-unfixed` không phải giải pháp remediation?
11. Một finding biến mất sau khi thêm ignore file có được xem là FIXED không?
12. Khi scanner DB unavailable, pipeline nên trả verdict nào?
13. Vì sao phải rebuild image thay vì chạy package upgrade bằng `kubectl exec`?
14. Những gì cần so trong SBOM diff và vulnerability diff?
15. Signature, provenance và SBOM attestation bảo vệ các claim khác nhau ra sao?
16. Vì sao scan theo tag nhưng deploy digest khác là lỗi chuỗi bằng chứng?
17. Admission server-side dry-run kiểm tra được những gì và không kiểm tra được những gì?
18. Vì sao một Pod bị DENY bởi RBAC không phải bằng chứng Pod Security đã hoạt động?
19. Khi node chạy ARM64, cách đối chiếu imageID với OCI index digest như thế nào?
20. Những controller/workload nào ngoài Deployment cần được inventory?
21. Điều kiện nào để một remediation finding được đóng là FIXED?
22. `ACCEPTED_RISK` khác `MITIGATED` và `UNDER_INVESTIGATION` như thế nào?
23. Vì sao rollback về image cũ có thể tái mở vulnerability?
24. Gói evidence tối thiểu cho release candidate cần những artifact nào?

## Tài liệu tham khảo chính thức

- [Syft — Documentation](https://github.com/anchore/syft): catalog image/filesystem và tạo SBOM.
- [Trivy — Documentation](https://trivy.dev/latest/): quét image, filesystem, configuration và vulnerability database.
- [SPDX — Specifications](https://spdx.dev/specifications/): schema và định dạng SBOM.
- [CycloneDX — Specification](https://cyclonedx.org/specification/overview/): BOM schema, components, dependencies và VEX.
- [CISA — Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog): nguồn ưu tiên các CVE có bằng chứng khai thác đã biết.
- [FIRST — EPSS](https://www.first.org/epss/): mô hình ước lượng xác suất khai thác CVE.
- [FIRST — CVSS](https://www.first.org/cvss/): phương pháp đánh giá mức độ nghiêm trọng kỹ thuật.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): manifests, digests, image index và platform descriptors.
- [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): xây image và giảm rủi ro build.
- [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance attestations.
- [Sigstore Cosign](https://docs.sigstore.dev/cosign/): ký và xác minh container images/attestations.
- [SLSA Framework](https://slsa.dev/): provenance và integrity của software supply chain.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, digest và pull behavior.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit và namespace labels.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted controls.
- [Kubernetes — Server-side dry-run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run): validation/admission không lưu object và giới hạn.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): authorization theo resource/verb/subresource.
- [NIST SP 800-218 — SSDF](https://csrc.nist.gov/pubs/sp/800/218/final): thực hành phát triển và kiểm chứng phần mềm an toàn.

**Lưu ý phiên bản:** CLI flags, SBOM schema, vulnerability database, vendor advisory, admission API và runtime behavior thay đổi theo phiên bản. Đối chiếu tài liệu đúng phiên bản toolchain/cluster trước khi vận hành. Dữ liệu CVE/digest trong bài là synthetic; không dùng làm bằng chứng tình trạng của một image thật. Các lab được viết để người học thực hiện trong local/staging được cấp phép, **chưa được chạy trên hệ thống thực tế**.

**Ghi nhớ:** Một quy trình DevSecOps container có thể kiểm toán phải nối được **source/build → immutable image digest → SBOM → scanner + database → risk triage → remediation → rebuild/rescan → signature/provenance → registry → Kubernetes admission/runtime**. Mỗi bước cần expected result, evidence và owner. Chỉ phát hành khi các gate bắt buộc PASS trong đúng phạm vi; khi thiếu nguồn, scanner lỗi hoặc không xác định được artifact, giữ **HOLD/INCONCLUSIVE**. Đừng biến “không thấy finding” thành “không có rủi ro”.

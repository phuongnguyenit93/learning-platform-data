# Quét phụ thuộc hoặc image và lưu bằng chứng kiểm tra

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Thiết kế pipeline quét dependency và container image cho service trong Backstage.
- Phân biệt SBOM, vulnerability report, scan result và build provenance.
- Quét source tree hoặc lockfile trước build, sau đó quét image theo digest.
- Xuất báo cáo JSON và SBOM CycloneDX hoặc SPDX.
- Thiết lập policy gate theo severity và exception có thời hạn.
- Lưu bằng chứng trong artifact store hoặc OCI registry với retention phù hợp.
- Ký attestation để liên kết kết quả kiểm tra với image digest.
- Công bố metadata và liên kết evidence qua Software Catalog.
- Hiển thị trạng thái scan trong Backstage bằng plugin hoặc dashboard.
- Bảo vệ webhook, credentials và dữ liệu kiểm tra trong CI/CD.

## 1. Vì sao phải quét và lưu bằng chứng?

Backstage cung cấp Software Catalog để quản lý Component, API, Resource và quan hệ giữa chúng. CI/CD chịu trách nhiệm build, test, scan và phát hành artifact. Khi kết hợp hai phần này, developer có thể xem service của mình đang chạy image nào, lần kiểm tra bảo mật gần nhất ra sao và bằng chứng kiểm tra được lưu ở đâu.

Trong **DEVOPS_BACKSTAGE**, một service như `orders-api` có thể được build thành container image, triển khai qua pipeline và hiển thị trong Catalog. Mỗi lần build cần tạo bằng chứng có thể truy xuất để trả lời:

- Source commit nào được quét?
- Các dependency trực tiếp và gián tiếp gồm những package nào?
- Image digest nào đã được kiểm tra?
- Công cụ và vulnerability database ở phiên bản nào?
- Có bao nhiêu lỗ hổng theo từng severity?
- Policy gate đã PASS hay FAIL?
- Có exception nào được phê duyệt, bởi ai và hết hạn khi nào?
- SBOM, scan report và build provenance được lưu ở đâu?
- Có thể xác minh bằng chứng thuộc đúng image đang triển khai hay không?

Nếu chỉ lưu dòng chữ “scan passed” trong pipeline log, tổ chức khó kiểm tra lại kết quả sau khi log hết hạn hoặc image được tag lại. Bằng chứng nên gắn với commit và image digest bất biến, có checksum, thời điểm, tool version và nguồn thực hiện.

## 2. Phân biệt các loại bằng chứng

Không xem SBOM, vulnerability report và attestation là một loại tài liệu.

| Bằng chứng | Nội dung | Câu hỏi được trả lời |
| --- | --- | --- |
| SBOM | Danh sách component, package, version và quan hệ dependency | Phần mềm được tạo từ những thành phần nào? |
| Vulnerability report | CVE, severity, trạng thái fix và package bị ảnh hưởng | Các thành phần có rủi ro bảo mật nào tại thời điểm scan? |
| License report | License của dependency và policy liên quan | Có thành phần nào vi phạm chính sách license? |
| Build provenance | Nguồn, workflow, builder và thông tin tạo artifact | Artifact được build từ đâu và bằng quy trình nào? |
| Scan attestation | Kết quả scan được ký và gắn với subject digest | Ai hoặc workflow nào xác nhận artifact đã được kiểm tra? |
| Exception record | Lý do chấp nhận rủi ro, người phê duyệt và thời hạn | Vì sao một finding chưa được xử lý vẫn được phép phát hành? |

SBOM mô tả thành phần; nó không chứng minh rằng phần mềm không có lỗ hổng. Vulnerability report mô tả kết quả của một lần scan theo database và policy tại thời điểm đó; nó không bảo đảm image sẽ không phát sinh lỗ hổng mới sau này. Attestation giúp xác minh nguồn gốc và tính toàn vẹn của tuyên bố, nhưng chữ ký không làm cho kết quả scan trở nên chính xác nếu scanner hoặc workflow bị cấu hình sai.

## 3. Kiến trúc pipeline và nơi lưu evidence

Một luồng kiểm tra tham khảo:

~~~mermaid
flowchart TD
    COMMIT[Source commit]
    DEP[Dependency and source scan]
    SBOM1[Source SBOM]
    BUILD[Build container image]
    PUSH[Push image to registry]
    DIGEST[Resolve immutable image digest]
    IMG[Image vulnerability scan]
    SBOM2[Image SBOM]
    GATE[Policy gate]
    STORE[Evidence store]
    SIGN[Signed scan attestation]
    CATALOG[Backstage Catalog metadata]
    UI[Security status plugin]
    DEPLOY[Deploy exact image digest]
    COMMIT --> DEP
    DEP --> SBOM1
    DEP --> BUILD
    BUILD --> PUSH
    PUSH --> DIGEST
    DIGEST --> IMG
    DIGEST --> SBOM2
    IMG --> GATE
    SBOM1 --> STORE
    IMG --> STORE
    SBOM2 --> STORE
    GATE --> STORE
    GATE --> SIGN
    STORE --> CATALOG
    SIGN --> CATALOG
    CATALOG --> UI
    GATE -->|PASS| DEPLOY
    GATE -->|FAIL| STOP[Stop release and retain evidence]
~~~

Các bước nên tách rõ:

1. Kiểm tra source và dependency trước khi build.
2. Tạo SBOM của source hoặc dependency graph.
3. Build image và push vào registry.
4. Lấy digest thực tế từ registry.
5. Scan image bằng digest, không chỉ dùng tag có thể bị ghi đè.
6. Tạo SBOM của image.
7. Đánh giá policy và exception.
8. Lưu toàn bộ report dù policy PASS hay FAIL.
9. Ký attestation liên kết report checksum với image digest.
10. Cập nhật evidence index để Backstage hiển thị trạng thái.
11. Chỉ deploy đúng digest đã qua policy gate.

Không để bước scan thất bại làm pipeline dừng trước khi lưu report. Hãy tách bước thu thập bằng chứng khỏi bước quyết định phát hành; dùng cơ chế always, finally hoặc cleanup stage của CI provider để upload report kể cả khi scanner trả exit code khác 0.

## 4. Chọn công cụ scan

Backstage không bắt buộc một scanner cụ thể. Tổ chức có thể dùng Trivy, Grype, OSV-Scanner, Dependency-Track hoặc scanner của registry/cloud platform. Điều quan trọng là pipeline xuất ra định dạng có thể lưu trữ và liên kết với artifact.

Ví dụ trong bài sử dụng Trivy:

| Phạm vi | Lệnh | Mục tiêu |
| --- | --- | --- |
| Source/dependency | `trivy fs` | Quét package, secret, misconfiguration và license theo cấu hình |
| Container image | `trivy image` | Quét OS package và library bên trong image |
| SBOM source | `trivy fs --format cyclonedx` | Tạo danh sách dependency từ source tree |
| SBOM image | `trivy image --format cyclonedx` | Tạo danh sách package trong image |
| Scan từ SBOM | `trivy sbom` | Quét lại SBOM đã được lưu |

Trivy hỗ trợ SBOM CycloneDX và SPDX. Với `--format cyclonedx`, Trivy tạo SBOM; chế độ này không tự động bao gồm vulnerability scan. Nếu muốn tạo Bill of Vulnerabilities trong CycloneDX, cần bật scanner tương ứng. Vì vậy, quy trình đơn giản và dễ kiểm tra thường lưu SBOM và vulnerability report thành hai artifact riêng. [Trivy SBOM](https://trivy.dev/docs/latest/supply-chain/sbom/)

### 4.1. Quét dependency từ source tree

Chạy scanner tại thư mục repository có lockfile:

~~~bash
mkdir -p evidence

trivy fs \
  --scanners vuln,misconfig,secret,license \
  --format json \
  --output evidence/dependency-scan.json \
  .
~~~

Tạo SBOM riêng:

~~~bash
trivy fs \
  --format cyclonedx \
  --output evidence/dependencies.cdx.json \
  .
~~~

Nếu cần SPDX JSON:

~~~bash
trivy fs \
  --format spdx-json \
  --output evidence/dependencies.spdx.json \
  .
~~~

Đặt scan ở source checkout có lockfile được commit để kết quả dependency có thể tái lập. Với JavaScript, cần cân nhắc lockfile của Yarn/npm/pnpm và việc cài dependency có làm thay đổi cây package hay không. Không quét một thư mục build đã loại bỏ manifest và lockfile rồi kết luận dependency scan đầy đủ.

### 4.2. Quét container image

Sau khi build và push image, lấy digest từ registry:

~~~bash
IMAGE=registry.example.internal/platform/orders-api
IMAGE_DIGEST=registry.example.internal/platform/orders-api@sha256:<image-digest>
~~~

Quét vulnerability theo digest:

~~~bash
trivy image \
  --scanners vuln \
  --severity HIGH,CRITICAL \
  --format json \
  --output evidence/image-scan.json \
  "$IMAGE_DIGEST"
~~~

Tạo SBOM của image:

~~~bash
trivy image \
  --format cyclonedx \
  --output evidence/image-sbom.cdx.json \
  "$IMAGE_DIGEST"
~~~

Có thể tạo SPDX JSON thay cho CycloneDX:

~~~bash
trivy image \
  --format spdx-json \
  --output evidence/image-sbom.spdx.json \
  "$IMAGE_DIGEST"
~~~

Luôn lưu IMAGE_DIGEST trong evidence. Tag như latest, main hoặc release có thể trỏ tới image khác sau lần build; digest xác định chính xác manifest đã được scan.

### 4.3. Dùng severity để tạo policy gate

Scanner có thể trả kết quả thành công về mặt kỹ thuật dù phát hiện lỗ hổng. Pipeline cần một policy gate riêng:

~~~bash
trivy image \
  --scanners vuln \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  "$IMAGE_DIGEST"
~~~

Ví dụ này trả exit code 1 khi tìm thấy finding thuộc severity được chọn. Hãy lưu JSON report trước hoặc trong một bước độc lập, để pipeline vẫn giữ được bằng chứng khi gate thất bại.

Không tùy tiện dùng `--ignore-unfixed` để làm sạch kết quả. Nếu policy không chặn lỗ hổng chưa có bản vá, cần lưu finding đó và quyết định rủi ro bằng exception có chủ sở hữu, ticket và ngày hết hạn.

## 5. Thiết kế policy gate

Một policy gate nên diễn đạt điều kiện phát hành rõ ràng. Ví dụ:

| Finding | Quyết định tham khảo |
| --- | --- |
| Critical có bản vá | Block release |
| High có bản vá | Block hoặc yêu cầu security approval theo risk tier |
| High chưa có bản vá | Tạo exception có thời hạn, mitigation và owner |
| Medium/Low | Ghi nhận, theo dõi SLA xử lý |
| Secret có khả năng hoạt động | Block release và xử lý secret exposure |
| License bị cấm | Block release theo license policy |
| Scan không hoàn tất | Không coi là PASS; dừng release hoặc yêu cầu quy trình break-glass |

Các ngưỡng trong bảng là ví dụ chính sách tổ chức, không phải mặc định của Trivy hay Backstage. Security team cần định nghĩa severity, exploitability, reachability, môi trường triển khai và SLA phù hợp.

### 5.1. Exception phải có thời hạn

Một exception hợp lệ nên lưu:

- Finding ID hoặc CVE.
- Package, version và image digest bị ảnh hưởng.
- Lý do chấp nhận rủi ro.
- Mitigation hoặc kế hoạch khắc phục.
- Người chịu trách nhiệm và người phê duyệt.
- Ticket tham chiếu.
- Ngày phê duyệt và ngày hết hạn.
- Phạm vi môi trường được áp dụng.

Không dùng file ignore không có owner hoặc ngày hết hạn như cơ chế miễn trừ vĩnh viễn. Pipeline cần kiểm tra exception hết hạn và tự động đưa finding trở lại trạng thái block.

### 5.2. Scan thất bại khác với scan không tìm thấy lỗ hổng

Phân biệt các kết quả:

| Kết quả | Diễn giải |
| --- | --- |
| PASS | Scanner chạy hoàn tất và policy không có finding bị chặn |
| FAIL | Scanner chạy hoàn tất nhưng có finding vi phạm policy |
| ERROR | Scanner không chạy hoàn tất, thiếu database hoặc gặp lỗi kỹ thuật |
| EXEMPTED | Finding cụ thể được exception hợp lệ bao phủ |
| STALE | Evidence quá cũ so với policy hoặc image đang triển khai |

Không đổi ERROR thành PASS. Khi scanner không thể tải vulnerability database hoặc không đọc được image, không có cơ sở để kết luận artifact an toàn.

## 6. Lưu evidence sau mỗi lần scan

Một lần scan nên tạo một thư mục evidence có định danh duy nhất:

~~~text
evidence/
├── dependency-scan.json
├── dependencies.cdx.json
├── image-scan.json
├── image-sbom.cdx.json
├── scan-summary.json
├── checksums.txt
└── scan-predicate.json
~~~

Không ghi đè report của lần chạy trước. Tạo path theo repository, commit SHA, workflow run ID và image digest. Ví dụ:

~~~text
security-evidence/
└── platform/
    └── orders-api/
        └── sha256-<commit-sha>/
            └── run-<workflow-run-id>/
                ├── dependency-scan.json
                ├── dependencies.cdx.json
                ├── image-scan.json
                ├── image-sbom.cdx.json
                └── scan-summary.json
~~~

Sau khi tạo report và SBOM, tính checksum để lưu cùng evidence:

~~~bash
sha256sum evidence/*.json > evidence/checksums.txt
~~~

### 6.1. Artifact của CI phù hợp để debug

GitHub Actions có thể upload report thành workflow artifact:

~~~yaml
- name: Upload scan evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: security-evidence
    path: evidence/
    if-no-files-found: warn
    retention-days: 30
~~~

Artifact của CI thuận tiện cho developer tải report từ run. Tuy nhiên, retention có thể hết hạn; khi workflow run bị xóa, artifact liên quan cũng bị xóa. Vì vậy, không nên xem workflow artifact là kho lưu trữ compliance dài hạn duy nhất. [GitHub Actions — Removing workflow artifacts](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/remove-workflow-artifacts)

### 6.2. Dùng object storage hoặc OCI registry cho evidence dài hạn

Với evidence cần truy xuất sau nhiều tháng hoặc nhiều năm, dùng kho lưu trữ do tổ chức quản lý:

- Object storage có versioning, retention policy và object lock nếu cần.
- OCI registry lưu image và các attestation gắn với image.
- Evidence service/database làm index cho metadata, checksum và URI.
- Backup và replication theo yêu cầu khôi phục của tổ chức.

Áp dụng các kiểm soát:

1. Bật encryption at rest và TLS khi truyền.
2. Giới hạn quyền ghi, đọc, xóa theo role.
3. Bật immutable retention hoặc object lock cho loại bằng chứng cần bảo toàn.
4. Ghi audit log cho upload, download, delete và policy override.
5. Không cho pipeline thông thường xóa evidence của pipeline khác.
6. Tạo checksum để phát hiện thay đổi nội dung.
7. Xác định thời hạn lưu theo quy định bảo mật và compliance.

Không lưu token, password, private key hoặc nội dung secret trong scan report. Nếu scanner vô tình phát hiện secret, cần hạn chế quyền truy cập report và xử lý secret bị lộ như một security incident.

## 7. Gắn attestation với image digest

Sau khi scan, pipeline có thể tạo predicate mô tả kết quả và dùng Sigstore Cosign để ký attestation cho image.

Ví dụ predicate:

~~~json
{
  "scanner": "trivy",
  "scannerVersion": "0.x",
  "scanStartedAt": "2026-11-30T10:00:00Z",
  "scanFinishedAt": "2026-11-30T10:02:00Z",
  "sourceCommit": "<git-commit-sha>",
  "image": "registry.example.internal/platform/orders-api@sha256:<digest>",
  "result": "PASS",
  "policy": "container-security-v3",
  "report": {
    "uri": "https://evidence.example.internal/platform/orders-api/run-123/image-scan.json",
    "sha256": "<report-sha256>"
  },
  "sbom": {
    "uri": "https://evidence.example.internal/platform/orders-api/run-123/image-sbom.cdx.json",
    "sha256": "<sbom-sha256>",
    "format": "CycloneDX"
  }
}
~~~

Tính checksum report và SBOM:

~~~bash
sha256sum evidence/image-scan.json
sha256sum evidence/image-sbom.cdx.json
~~~

Ký attestation bằng key được quản lý trong KMS hoặc signing identity của CI:

~~~bash
cosign attest \
  --key awskms://<kms-key-reference> \
  --type custom \
  --predicate evidence/scan-predicate.json \
  "$IMAGE_DIGEST"
~~~

Xác minh attestation:

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type custom \
  "$IMAGE_DIGEST"
~~~

Ví dụ dùng key trong KMS để minh họa. Trong môi trường thực tế, chọn keyless signing/OIDC hoặc KMS theo nền tảng CI và quy trình quản lý khóa. Xác minh phải kiểm tra đúng image digest, signer identity, issuer hoặc public key tin cậy và predicate type.

Attestation chỉ chứng minh tuyên bố được ký bởi identity tương ứng và gắn với subject. Consumer vẫn phải kiểm tra policy, thời điểm scan, scanner version, report checksum và trạng thái exception. [Cosign attest](https://github.com/sigstore/cosign/blob/main/doc/cosign_attest.md) · [Cosign verify-attestation](https://github.com/sigstore/cosign/blob/main/doc/cosign_verify-attestation.md)

### 7.1. Phân biệt provenance và scan attestation

- Build provenance mô tả nguồn và quy trình tạo artifact.
- Scan attestation mô tả kết quả một bước kiểm tra trên artifact.
- SBOM là danh sách component của subject.

Một image có build provenance hợp lệ vẫn có thể chứa lỗ hổng. Một scan attestation PASS cũng không chứng minh image được build từ source đáng tin cậy nếu provenance không được xác minh.

Nếu dùng GitHub Actions, có thể dùng artifact attestations để tạo build provenance cho binary hoặc container image. Khi verify image, dùng image reference có digest và xác nhận repository/identity phù hợp. [GitHub Artifact Attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)

## 8. Liên kết evidence với Software Catalog

Catalog entity là nơi developer tìm service và owner. metadata.annotations phù hợp để lưu tham chiếu đến hệ thống ngoài, chẳng hạn dashboard scan hoặc evidence endpoint.

Ví dụ catalog-info.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: Orders service
  annotations:
    github.com/project-slug: platform/orders-api
    security.example.com/evidence-url: https://security.example.internal/components/orders-api
    security.example.com/sbom-format: cyclonedx
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
~~~

Annotations là metadata dạng string và có thể được dùng để tham chiếu hệ thống bên ngoài. Prefix backstage.io/ dành riêng cho Backstage core; hãy dùng domain namespace do tổ chức sở hữu cho annotation tùy chỉnh. [Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)

### 8.1. Không lưu toàn bộ report trong annotation

Không nhúng JSON vulnerability report hoặc SBOM lớn vào catalog-info.yaml. Cách đó làm descriptor khó review, tạo thay đổi liên tục và biến metadata Catalog thành kho evidence.

Chỉ lưu liên kết ổn định hoặc định danh cần thiết:

- URL của security dashboard cho Component.
- Evidence API hoặc evidence service reference.
- Format SBOM mặc định.
- Tùy chọn policy profile nếu tổ chức cần hiển thị.

Report đầy đủ, checksum, attestation và lịch sử các lần scan nằm trong evidence store. Backstage đọc dữ liệu tổng hợp từ evidence service hoặc plugin backend.

### 8.2. Không tự động sửa catalog-info.yaml mỗi lần scan

Nếu CI commit cập nhật catalog-info.yaml sau mỗi lần scan, repository sẽ nhận nhiều thay đổi metadata không phục vụ source code. Điều này có thể tạo vòng lặp CI, conflict với thay đổi của developer và làm lịch sử Git khó đọc.

Ưu tiên:

1. Giữ annotation tham chiếu ổn định trong source control.
2. Gửi kết quả scan tới evidence service qua API đã xác thực.
3. Lưu lịch sử scan trong evidence store.
4. Frontend plugin tra cứu evidence theo entity reference hoặc image digest.
5. Chỉ cập nhật Catalog metadata khi có thay đổi thực sự về inventory hoặc ownership.

Nếu tổ chức dùng Entity Provider để đồng bộ metadata tự động, provider phải xác thực nguồn dữ liệu, giới hạn field được phép cập nhật và không ghi đè metadata do người sở hữu quản lý.

## 9. Hiển thị scan status trong Backstage

Backstage có thể tích hợp bằng dashboard hoặc plugin riêng:

~~~mermaid
sequenceDiagram
    participant CI as CI Pipeline
    participant ES as Evidence Service
    participant REG as OCI Registry
    participant CAT as Software Catalog
    participant UI as Security Plugin
    CI->>CI: Scan source and image
    CI->>ES: Upload reports, SBOM and summary
    CI->>REG: Attach signed attestation to image digest
    CI->>ES: Publish entityRef, commit and image digest
    UI->>CAT: Resolve Component metadata
    UI->>ES: Fetch latest evidence for entityRef
    ES-->>UI: Status, counts, report links and timestamps
    UI-->>CAT: Render scan status on entity page
~~~

Plugin có thể hiển thị:

| Field | Ý nghĩa |
| --- | --- |
| Last scan | Thời điểm scan hoàn tất gần nhất |
| Source commit | Commit đã được kiểm tra |
| Image digest | Image chính xác đã được kiểm tra |
| Scanner | Tên và phiên bản scanner |
| Vulnerabilities | Số lượng Critical, High, Medium, Low |
| Policy result | PASS, FAIL, ERROR hoặc STALE |
| SBOM | Link tới SBOM |
| Report | Link tới vulnerability report |
| Attestation | Link hoặc trạng thái verify |
| Exception | Ticket, owner và ngày hết hạn nếu có |

Không hiển thị PASS nếu dữ liệu quá cũ hoặc image digest đang deploy không khớp digest trong evidence. UI nên phân biệt:

- PASS: evidence hợp lệ và policy đạt.
- FAIL: policy có finding bị chặn.
- ERROR: scan hoặc upload evidence không hoàn tất.
- STALE: evidence không còn tương ứng với artifact hoặc policy hiện tại.
- UNKNOWN: chưa có bằng chứng.

## 10. Nhận kết quả CI/CD an toàn

Nếu pipeline gửi webhook tới Backstage hoặc evidence service, endpoint cần xác minh caller và nội dung.

### 10.1. Xác thực webhook

- Ưu tiên OIDC workload identity hoặc chữ ký webhook có secret được quản lý.
- Kiểm tra issuer, audience, repository, workflow identity và environment.
- Không tin các field status, imageDigest hoặc reportUrl chỉ vì chúng đến trong JSON body.
- Kiểm tra repository và entity reference có nằm trong mapping đã đăng ký.
- Dùng request ID hoặc workflow run ID để xử lý idempotency.
- Chống replay bằng timestamp, nonce hoặc run attempt.
- Giới hạn payload size và thời gian xử lý.

Không dùng endpoint công khai cho phép bất kỳ caller nào gửi status PASS để cập nhật Catalog. Kết quả phải được xác minh bằng identity của CI và đối chiếu với artifact thực tế.

### 10.2. Kiểm tra subject và digest

Khi nhận kết quả:

1. Xác minh image repository thuộc namespace được phép.
2. Xác minh digest có định dạng hợp lệ và tồn tại trong registry.
3. Đối chiếu source commit với workflow run.
4. Xác minh checksum của report và SBOM.
5. Xác minh attestation signer và subject digest.
6. Kiểm tra policy version và thời điểm scan.
7. Lưu evidence record theo định danh duy nhất.

Nếu report URI trỏ tới host do caller kiểm soát, backend không nên tự động fetch URL đó. Hãy dùng object key hoặc storage reference do server quản lý để tránh SSRF.

## 11. Mô hình evidence record

Một evidence service có thể lưu record chuẩn hóa như sau:

~~~json
{
  "entityRef": "component:default/orders-api",
  "repository": "platform/orders-api",
  "commitSha": "<git-commit-sha>",
  "workflow": {
    "provider": "github-actions",
    "runId": "123456",
    "runAttempt": 1,
    "url": "https://github.com/platform/orders-api/actions/runs/123456"
  },
  "image": {
    "reference": "registry.example.internal/platform/orders-api",
    "digest": "sha256:<image-digest>"
  },
  "scan": {
    "tool": "trivy",
    "toolVersion": "0.x",
    "databaseUpdatedAt": "2026-11-30T09:00:00Z",
    "startedAt": "2026-11-30T10:00:00Z",
    "finishedAt": "2026-11-30T10:02:00Z",
    "policy": "container-security-v3",
    "result": "PASS",
    "counts": {
      "critical": 0,
      "high": 0,
      "medium": 3,
      "low": 5
    }
  },
  "artifacts": {
    "reportUri": "https://evidence.example.internal/orders-api/run-123/image-scan.json",
    "reportSha256": "<report-sha256>",
    "sbomUri": "https://evidence.example.internal/orders-api/run-123/image-sbom.cdx.json",
    "sbomSha256": "<sbom-sha256>",
    "attestationUri": "oci://registry.example.internal/platform/orders-api@sha256:<image-digest>"
  }
}
~~~

Đây là schema minh họa, không phải API contract có sẵn của Backstage. Tổ chức cần version hóa schema, xác định field bắt buộc và quy tắc migration. Không đưa secret hoặc raw credential vào record.

## 12. Tích hợp với Software Templates

Software Templates giúp tạo Component mới với cấu hình CI/CD nhất quán. Template có thể tạo:

- catalog-info.yaml với owner và evidence dashboard annotation.
- Workflow CI có dependency scan và image scan.
- SBOM generation và evidence upload.
- Policy gate theo security profile của tổ chức.
- TechDocs hướng dẫn xử lý vulnerability và exception.

Ví dụ phần catalog descriptor được tạo trong skeleton:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: example-service
  annotations:
    security.example.com/evidence-url: https://security.example.internal/components/example-service
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: group:default/payments-platform
~~~

Template nên lấy owner, repository và security profile từ input có validation. Không cho người dùng truyền shell command tùy ý, secret value hoặc target registry không được duyệt.

Nếu cần custom Scaffolder action để đăng ký Component vào evidence service, hãy tạo action có input schema, output rõ ràng và quyền tối thiểu. Backstage khuyến nghị đặt action ID theo camelCase và có thể namespace theo tổ chức. [Software Templates](https://backstage.io/docs/features/software-templates/) · [Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)

## 13. Kết hợp TechDocs để lưu quy trình xử lý

TechDocs phù hợp để lưu tài liệu do team sở hữu:

- Security scanning policy.
- Hướng dẫn đọc SBOM.
- Quy trình xử lý CVE.
- Quy tắc exception và phê duyệt.
- Cách xác minh image signature và attestation.
- SLA xử lý Critical/High vulnerabilities.

Ví dụ catalog-info.yaml có annotation TechDocs:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

CI có thể build và publish TechDocs vào cloud storage. Với mô hình external builder, Backstage đọc nội dung đã được CI tạo và publish; điều này giúp quá trình build docs tách khỏi request runtime. [TechDocs CI/CD](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)

TechDocs lưu quy trình và hướng dẫn. Nó không thay thế evidence store chứa report và attestation của từng lần scan.

## 14. Ví dụ pipeline GitHub Actions

Ví dụ dưới đây minh họa luồng source scan, SBOM và upload artifact. Trong production, cần thêm bước push image, resolve digest, ký attestation và upload vào evidence store dài hạn.

~~~yaml
name: security-scan

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install Trivy
        uses: aquasecurity/setup-trivy@e07451d2e059ed86c2870430ea286b3a9e0bf241
        with:
          version: v0.68.2

      - name: Prepare evidence directory
        run: mkdir -p evidence

      - name: Scan dependencies and source
        shell: bash
        run: |
          set +e
          trivy fs \
            --scanners vuln,misconfig,secret,license \
            --severity HIGH,CRITICAL \
            --exit-code 1 \
            --format json \
            --output evidence/dependency-scan.json \
            .
          scan_status=$?
          printf '%s\n' "$scan_status" > evidence/dependency-scan.exit
          exit 0

      - name: Generate dependency SBOM
        if: always()
        run: |
          trivy fs \
            --format cyclonedx \
            --output evidence/dependencies.cdx.json \
            .

      - name: Generate evidence checksums
        if: always()
        shell: bash
        run: |
          if compgen -G 'evidence/*.json' > /dev/null; then
            sha256sum evidence/*.json > evidence/checksums.txt
          fi

      - name: Upload scan evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: security-evidence
          path: evidence/
          if-no-files-found: warn
          retention-days: 30

      - name: Enforce dependency policy
        if: always()
        run: |
          test -s evidence/dependency-scan.json
          test -s evidence/dependencies.cdx.json
          test -s evidence/checksums.txt
          test "$(cat evidence/dependency-scan.exit)" = "0"
~~~

Lưu ý:

- set +e cho phép bước scan ghi report và xuất exit code để các bước evidence vẫn chạy.
- Workflow ghi exit code vào file evidence trước khi kết thúc scan step; gate đọc file đó sau bước upload.
- Upload artifact dùng if: always() để giữ report khi scan gate thất bại.
- Workflow ví dụ chỉ minh họa source/dependency scan; image scan phải chạy sau build và push.
- Trong production, upload evidence vào object storage/OCI registry có retention phù hợp, không chỉ dựa vào workflow artifact.
- Ví dụ pin setup-trivy theo commit SHA và chỉ định Trivy version. Hãy review và pin các action còn lại theo commit SHA trong môi trường yêu cầu supply-chain hardening nghiêm ngặt.

Trivy hỗ trợ --format json, --format cyclonedx, --format spdx và --exit-code để tích hợp với policy gate. [Trivy filesystem CLI](https://trivy.dev/docs/latest/guide/references/configuration/cli/trivy_filesystem/) · [Trivy reporting](https://trivy.dev/docs/latest/guide/configuration/reporting/)

## 15. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Scan không tìm thấy dependency | Thiếu lockfile hoặc chạy sai thư mục | Kiểm tra source checkout và package manifests |
| Image scan dùng nhầm tag | Tag bị ghi đè sau build | Resolve digest từ registry và scan digest |
| Không có SBOM sau khi scan | Chỉ chạy vulnerability scan, chưa chạy SBOM command | Tạo SBOM riêng bằng --format cyclonedx hoặc spdx-json |
| CycloneDX không có vulnerability findings | Dùng chế độ SBOM mặc định | Lưu vulnerability report riêng hoặc bật scanner tương ứng |
| Pipeline fail và mất report | Upload artifact bị skip sau bước scan lỗi | Dùng if: always()/finally và tách gate ra cuối |
| Report bị ghi đè | Dùng cùng object key hoặc file name cho nhiều run | Partition theo commit, run ID và digest |
| Evidence không khớp image đang deploy | Lưu tag thay vì digest | Đối chiếu digest trong deployment manifest với evidence |
| Catalog luôn hiển thị kết quả cũ | Chỉ lưu annotation tĩnh hoặc pipeline không cập nhật evidence index | Dùng evidence service/plugin và đánh dấu stale |
| Pipeline gửi được trạng thái PASS giả | Webhook không xác thực hoặc không kiểm tra signer | Xác minh OIDC/signature, repository, workflow và digest |
| Evidence store bị xóa ngoài ý muốn | Thiếu retention lock hoặc quyền delete quá rộng | Bật versioning/object lock và tách quyền xóa |
| Attestation verify thất bại | Subject digest, signer identity hoặc key không khớp | Kiểm tra image digest, issuer, certificate và predicate type |
| Scan ERROR bị coi là PASS | Pipeline không phân biệt scanner failure với zero findings | Dùng trạng thái ERROR và fail closed theo release policy |
| Exception tồn tại vô thời hạn | Không có expiry hoặc owner | Bắt buộc ticket, approver, owner và ngày hết hạn |

## 16. Checklist evidence trước khi phát hành

Trước khi deploy image, xác nhận:

- [ ] Dependency scan chạy trên source commit đúng.
- [ ] Image scan chạy trên image digest bất biến.
- [ ] SBOM được tạo ở định dạng đã thống nhất.
- [ ] Vulnerability report được lưu riêng với SBOM.
- [ ] Scanner version và vulnerability database timestamp được ghi lại.
- [ ] Policy gate phân biệt PASS, FAIL và ERROR.
- [ ] Exception có owner, ticket và expiry.
- [ ] Report và SBOM có checksum.
- [ ] Evidence được upload dù scan thất bại.
- [ ] Evidence store có retention, encryption và access control.
- [ ] Attestation gắn đúng image digest và signer identity được xác minh.
- [ ] Backstage Catalog có liên kết tới evidence dashboard.
- [ ] Security plugin hiển thị đúng image digest đang triển khai.
- [ ] Pipeline chỉ deploy digest đã qua policy gate.

## 17. Quy trình triển khai tham khảo

1. **Chuẩn hóa Component:** xác định entity reference, owner, repository và annotation evidence URL.
2. **Chuẩn hóa scanner:** chọn Trivy hoặc scanner khác, thống nhất output format và policy profile.
3. **Quét source:** scan lockfile/source tree và tạo SBOM dependency.
4. **Build image:** tạo image từ commit đã kiểm tra và push vào registry.
5. **Resolve digest:** lấy image digest thực tế sau push.
6. **Quét image:** tạo vulnerability report và image SBOM theo digest.
7. **Đánh giá policy:** phân loại PASS, FAIL, ERROR hoặc EXEMPTED.
8. **Lưu evidence:** upload report, SBOM, summary và checksums vào storage có retention.
9. **Ký attestation:** liên kết kết quả scan với image digest và signer identity.
10. **Cập nhật Backstage:** gửi metadata đã xác minh tới evidence service để Catalog UI tra cứu.
11. **Deploy:** chỉ triển khai digest được policy chấp nhận và xác minh attestation.
12. **Theo dõi:** chạy rescan định kỳ khi vulnerability database cập nhật và đánh dấu evidence cũ là STALE.

## 18. Bài tập thực hành

### Bài tập A — Quét dependency và tạo SBOM

Một repository Node.js có lockfile được commit.

Yêu cầu:

1. Chạy `trivy fs` để tạo dependency vulnerability report JSON.
2. Tạo SBOM CycloneDX.
3. Ghi lại commit SHA, scanner version và thời điểm scan.
4. Giải thích vì sao SBOM không thay thế vulnerability report.

### Bài tập B — Quét image theo digest

Pipeline build image `orders-api` và push vào registry.

Yêu cầu:

1. Lấy digest từ registry sau khi push.
2. Scan image theo digest.
3. Tạo SBOM image.
4. Đặt policy gate cho Critical và High findings.
5. Giải thích vì sao tag `latest` không đủ để xác định artifact.

### Bài tập C — Lưu evidence dù policy thất bại

Scanner tìm thấy một Critical vulnerability và trả exit code khác 0.

Yêu cầu:

1. Tách scan step khỏi policy gate.
2. Bảo đảm upload report bằng always() hoặc finally.
3. Lưu SBOM, report, checksum và summary.
4. Chỉ fail release sau khi evidence đã được lưu.

### Bài tập D — Ký và xác minh scan attestation

Image đã được scan và evidence đã được upload.

Yêu cầu:

1. Tạo predicate chứa scanner, result, report URI và checksum.
2. Ký attestation cho image digest.
3. Verify attestation bằng key hoặc identity được tin cậy.
4. Giải thích sự khác nhau giữa scan attestation và build provenance.

### Bài tập E — Hiển thị evidence trong Backstage

Software Catalog có entity `component:default/orders-api`.

Yêu cầu:

1. Thêm annotation trỏ tới security dashboard.
2. Thiết kế evidence record với commit SHA, image digest và report URI.
3. Mô tả cách CI xác thực khi gửi kết quả tới evidence service.
4. Thiết kế UI hiển thị PASS, FAIL, ERROR và STALE.
5. Giải thích vì sao không lưu toàn bộ report trong `catalog-info.yaml`.

## 19. Ghi nhớ

Quét dependency và image cần chạy trên đúng source commit và image digest. SBOM, vulnerability report, build provenance và scan attestation có mục đích khác nhau; hãy lưu chúng riêng, có checksum và metadata đủ để truy xuất.

CI/CD chịu trách nhiệm thực hiện scan, policy gate và lưu evidence kể cả khi release bị chặn. Evidence store cần retention, encryption, access control và audit log. Backstage Catalog giữ metadata tham chiếu; plugin hoặc dashboard đọc kết quả từ evidence service để developer tra cứu. Chỉ deploy image digest đã qua policy và có bằng chứng xác minh được.

## Tài liệu chính thức để đối chiếu

- [Backstage Software Catalog — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage Software Catalog — External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/)
- [Backstage Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage TechDocs CI/CD](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Trivy SBOM](https://trivy.dev/docs/latest/supply-chain/sbom/)
- [Trivy Filesystem CLI](https://trivy.dev/docs/latest/guide/references/configuration/cli/trivy_filesystem/)
- [Trivy Reporting](https://trivy.dev/docs/latest/guide/configuration/reporting/)
- [Aqua Security setup-trivy](https://github.com/aquasecurity/setup-trivy)
- [Sigstore Cosign attest](https://github.com/sigstore/cosign/blob/main/doc/cosign_attest.md)
- [Sigstore Cosign verify-attestation](https://github.com/sigstore/cosign/blob/main/doc/cosign_verify-attestation.md)
- [GitHub Artifact Attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)
- [GitHub Actions workflow artifacts](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/remove-workflow-artifacts)

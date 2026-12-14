# Tạo SBOM từ image cùng giai đoạn build

## 1. Vì sao SBOM phải đi cùng artifact được build?

Một nhóm DevOps build image cho dịch vụ thanh toán vào thứ Hai, quét lỗ hổng image đó rồi đưa lên staging. Thứ Tư, một pipeline khác tạo lại image với cùng tag; base image và thư viện được cập nhật nhưng báo cáo SBOM vẫn là bản tạo vào thứ Hai. Đến thứ Sáu, Kubernetes pull tag mới. Nhóm có một SBOM hợp lệ về mặt định dạng, nhưng **không có bằng chứng SBOM đó mô tả đúng bytes mà workload đang chạy**.

Đây là lý do cần **tạo Software Bill of Materials (SBOM) từ image ngay trong chuỗi build**, gắn kết quả với **digest của artifact cụ thể** và lưu evidence cùng lần phát hành. Mục tiêu không chỉ là xuất một file JSON, mà là bảo đảm quan hệ có thể truy vết:

~~~text
Git commit + Dockerfile + base digest
    → build theo cấu hình được kiểm soát
    → image/index digest thực tế
    → SBOM được tạo cho đúng image/platform
    → kiểm tra chất lượng và lỗ hổng
    → lưu/attest/promote theo digest
    → Kubernetes chạy đúng digest đã duyệt
~~~

Trong chương **Kiểm kê thành phần** của module **DEVSECOPS_CONTAINER_SECURITY**, bài học hướng dẫn hai cách kết hợp SBOM với build: **BuildKit/Buildx tạo SBOM attestation khi build** và **quét chính image vừa build trong cùng pipeline** bằng công cụ như Syft. Nội dung kết nối với thiết kế image tối thiểu, quản trị base image, secrets, quét CVE, registry trust, Pod/Kubernetes policy, runtime monitoring và ứng phó sự cố.

> **Nguyên tắc trọng tâm:** SBOM phải trả lời chính xác *“những thành phần nào nằm trong artifact có digest D, dành cho platform P, được tạo bởi pipeline B tại thời điểm T?”* Một danh sách thư viện của source code hoặc một báo cáo quét tag động không tự chứng minh điều đó.

### Kết quả học tập

Sau khi hoàn thành, bạn có thể:

1. Giải thích SBOM, component, dependency relationship, document metadata và giới hạn nhận diện.
2. Phân biệt **SBOM từ source**, **SBOM từ final image**, **SBOM cho builder/toolchain** và SBOM của một image đang được triển khai.
3. Tạo SBOM ngay trong build flow bằng Buildx/BuildKit hoặc công cụ quét image đã build.
4. Xuất SPDX JSON/CycloneDX JSON, lưu đúng version của format và kiểm tra output.
5. Gắn SBOM với OCI manifest/index digest, xử lý multi-platform và tránh nhầm tag với artifact.
6. Giải thích SBOM attestation, provenance, signature và quyền truy cập registry mà không đánh đồng chúng.
7. Xây policy CI/CD: build, tạo SBOM, kiểm tra completeness, scan CVE, phê duyệt và triển khai theo digest.
8. Thực hành an toàn trên image lab không chứa dữ liệu nhạy cảm, lưu bằng chứng và đề xuất runbook khi SBOM sai/thiếu.

## 2. SBOM là gì, và nó không phải điều gì?

**Software Bill of Materials** là bản kê khai thành phần phần mềm và các quan hệ liên quan trong một sản phẩm phần mềm. Với container image, SBOM thường gồm các gói hệ điều hành, thư viện ngôn ngữ, một số binary và metadata được công cụ phát hiện từ artifact.

Ví dụ rút gọn về tư duy:

| Thành phần | Nguồn | Thông tin muốn có | Tại sao hữu ích? |
|---|---|---|---|
| Base OS package | Alpine/Debian/Ubuntu/UBI/... | Tên, version/revision, package type, distro release | Đối chiếu security advisories của distro |
| Runtime | Node/Python/Java/.NET/Go runtime... | Tên, version, provenance | Biết nhánh đã hết hỗ trợ hay chưa |
| Language dependency | npm/PyPI/Maven/NuGet... | Name/version/PURL, dependency relation | Tìm lỗ hổng thư viện ứng dụng |
| Native/shared library | libc, OpenSSL, zlib... | Binary/package identity, version | Điều tra ảnh hưởng CVE/ABI |
| Application artifact | Binary, JAR, wheel... | Identity/hash/version nếu nhận diện được | Liên kết build output với inventory |
| Quan hệ | “depends on”, “contains”, “describes” | References/IDs giữa components | Phân tích đường phụ thuộc |

Một SBOM **không phải**:

- **Bản quét lỗ hổng:** SBOM liệt kê thành phần; một bước riêng liên hệ thành phần với advisory/CVE.
- **Chữ ký image:** danh sách package không xác thực publisher hoặc builder.
- **Bằng chứng mọi file đều an toàn:** dữ liệu độc hại, secret hoặc backdoor vẫn có thể nằm trong image.
- **Bản cam kết đầy đủ tuyệt đối:** static binaries, vendored code, bundled/minified assets, native extensions hoặc custom-built packages có thể bị nhận diện thiếu.
- **Tài liệu thay thế source provenance:** nhiều package cùng version có thể đến từ nguồn hoặc build process khác nhau.

Với quản lý container, SBOM là **dữ liệu nền để đánh giá và truy vết**, không phải kết luận cuối về an toàn.

## 3. Có ít nhất bốn loại inventory quanh một container

### 3.1. Source SBOM

Source SBOM được tạo từ manifest/lockfile/repository, ví dụ `package-lock.json`, `poetry.lock`, `pom.xml` hoặc `go.mod`. Nó có thể mô tả các dependencies được khai báo, gồm thành phần phục vụ development/test mà final image không cài.

Ưu điểm: có thể tạo rất sớm trong pull request, hỗ trợ dependency policy.

Giới hạn: không chắc mô tả đúng **OS packages, binary, base layers và dependency thực sự có trong image đã build**.

### 3.2. Final image SBOM

SBOM từ **final OCI image** được tạo bằng phân tích output của build, trực tiếp trong build process hoặc ngay sau build trên cùng artifact. Nó phản ánh được nhiều package OS và ngôn ngữ có trong image cuối, tùy scanner.

Đây là đối tượng trọng tâm của bài: **SBOM đi cùng image trong giai đoạn build/release, liên kết với digest**.

### 3.3. Builder/toolchain SBOM

Multi-stage build có thể có các stage `builder` chứa compiler, package manager và tools không đi vào final image. Final image SBOM không nhất thiết chứa chúng.

Builder/toolchain SBOM có ý nghĩa với:

- Lỗ hổng trong CI/build dependencies.
- Xác minh toolchain, compiler, linker.
- Điều tra supply-chain compromise.
- Chứng minh build environment có thể tái tạo/kiểm soát.

**Không trộn builder packages vào final runtime SBOM rồi báo rằng chúng tồn tại ở production**, nhưng cũng không được bỏ qua builder supply-chain risk.

### 3.4. Runtime/deployment inventory

Một Pod Kubernetes có thể có nhiều containers (application, sidecar, init), mỗi container chạy image digest riêng. Một image SBOM của application **không đại diện cho toàn Pod**, các mounted volumes hay phần mềm trên host/kernel.

Runtime inventory trả lời: *môi trường production đang chạy những digests nào?* Cần join các digests đó với SBOM đã lưu và thông tin deployment.

### 3.5. Bảng đối chiếu

| Phạm vi | Đầu vào | Dùng khi nào? | Không thay thế được |
|---|---|---|---|
| Source SBOM | Code, manifests, lockfiles | PR/dependency review | Image OS package inventory |
| Builder/toolchain SBOM | Builder stage/image, build tools | CI security, reproducibility | Final runtime inventory |
| **Final image SBOM** | Output image đúng digest/platform | Build/publish/policy CVE | Runtime Pod inventory |
| Runtime inventory | PodSpec, imageID, runtime metadata | Audit deployment và incident | Tạo SBOM mới từ source |

## 4. Vì sao phải tạo SBOM “cùng giai đoạn build”?

### 4.1. Độ lệch thời điểm và đối tượng

Một tag như `example/app:stable` có thể được cập nhật để trỏ tới digest mới. Nếu pipeline:

~~~text
09:00  Build artifact A, push tag stable
09:05  Scan registry tag stable → SBOM A
10:00  Một pipeline khác push artifact B lên cùng tag
10:05  Deploy tag stable → B
~~~

thì SBOM A không mô tả B. Cả scanner và deployment có thể chạy thành công nhưng **mối liên kết evidence đã sai**.

Vì vậy cần tránh phụ thuộc vào tag mutable sau khi build. Ưu tiên:

1. Ghi **output digest** do builder/registry trả về.
2. Tạo hoặc xác nhận SBOM trỏ **đúng digest** ấy.
3. Lưu evidence và kết quả gate kèm digest/commit/CI run.
4. Promote/deploy **cùng digest**, không âm thầm rebuild sau approval.

### 4.2. Hai mô hình triển khai hợp lệ

~~~mermaid
flowchart TB
  S["Git commit + verified Dockerfile/base"] --> B["Build"]
  B --> X{"Cách tạo SBOM?"}
  X -->|"BuildKit attestation"| BA["Generate SBOM trong build"]
  X -->|"Quét image vừa build"| SC["Lấy output image/digest → scanner"]
  BA --> E["SBOM evidence gắn artifact"]
  SC --> E
  E --> Q["Validate + CVE policy + provenance"]
  Q --> P["Sign/promote đúng image digest"]
  P --> K["Kubernetes chạy digest được duyệt"]
~~~

**Mô hình A — build-time attestation:** builder tạo SBOM attestation khi build image. Cần xuất qua loại output hỗ trợ attestations và xác minh attestation thực sự được publish/lưu.

**Mô hình B — scan image trong cùng job:** builder tạo image, job scan **chính image output** trước khi deploy/push tiếp hoặc ngay sau khi push theo digest. Cần khóa tên object và lưu SBOM với cùng digest, không quét một tag có thể bị đổi.

Hai mô hình không loại trừ nhau. Một tổ chức có thể dùng BuildKit SBOM attestation làm inventory do builder tạo, rồi dùng scanner độc lập để kiểm tra độ phủ và lỗ hổng.

### 4.3. “Cùng giai đoạn” không có nghĩa một câu lệnh duy nhất

Với CD pipeline, yêu cầu thực chất là **tính nhất quán của artifact và evidence**, không phải mọi thao tác diễn ra trong đúng một process:

- SBOM generation phải thuộc **cùng release transaction** với build.
- Input phải xác định (commit, base digest, build args không nhạy cảm, target platform).
- Output digest phải bất biến và không bị tag race.
- Kết quả phải sẵn sàng trước policy gate/promotion.
- Nếu build fail hoặc SBOM fail, không phát hành như một artifact “đã được xác minh”.

## 5. Cấu trúc OCI và định danh đúng image

### 5.1. Manifest, config, layers và index

Một OCI image có manifest trỏ tới image configuration và filesystem layers. Một image đa kiến trúc thường có **image index** trỏ tới nhiều platform manifests:

~~~mermaid
flowchart LR
  R["registry.example/app:v1"] --> I["Image index digest I"]
  I --> A["linux/amd64 manifest digest A"]
  I --> B["linux/arm64 manifest digest B"]
  A --> AL["amd64 layers/packages"]
  B --> BL["arm64 layers/packages"]
  AL --> SA["SBOM A"]
  BL --> SB["SBOM B"]
  I -.-> E["Release evidence/index reference"]
~~~

**Không thể tự suy** SBOM cho `linux/amd64` mô tả đầy đủ cả `linux/arm64`. Các packages/binaries có thể khác do libc, architecture, compilation flags hoặc base image resolution.

### 5.2. Các loại digest thường bị nhầm

| Giá trị | Mô tả | Khi đối chiếu SBOM |
|---|---|---|
| Registry tag | Tên tham chiếu có thể thay đổi | Không dùng làm khóa duy nhất |
| OCI index digest | Hash của index nhiều platforms | Dùng làm release identifier nếu phát hành multi-platform |
| Platform manifest digest | Hash manifest của một platform | Gắn với SBOM platform cụ thể |
| Image config digest / Docker image ID | Hash của config object | Có thể khác repo digest và manifest digest |
| Layer blob digest | Hash dữ liệu blob layer đã phân phối | Hỗ trợ phân tích layer, không phải toàn image |
| `rootfs.diff_ids` | Hash filesystem diffs chưa nén | Không mặc định giống layer blob digest |

Một SBOM nên kèm metadata rõ: **reference gốc, digest type, platform, timestamp, generator/version, build identity, source commit**, và quan hệ với image index nếu có.

### 5.3. Digest không tự xác minh người phát hành

Digest giúp kiểm tra ta đang nói về đúng nội dung. Nó không chứng minh:

- Nguồn upstream không bị compromise.
- Pipeline build đáng tin.
- SBOM có đầy đủ tất cả component.
- Không có CVE hoặc secret trong image.

Kết hợp chữ ký/provenance được xác minh theo identity policy và kiểm tra SBOM riêng.

## 6. Dùng Docker Buildx/BuildKit để tạo SBOM attestation trong build

### 6.1. Ý tưởng và điều kiện

Docker Buildx/BuildKit có tính năng yêu cầu tạo **SBOM attestation** như một kết quả đi kèm image build. Khi dùng, builder/generator phân tích các thành phần theo phạm vi hỗ trợ và tạo metadata gắn với output artifact.

Các điều kiện cần kiểm tra:

- Docker/Buildx/BuildKit version có hỗ trợ cờ tạo SBOM.
- Build builder được cấu hình cho output type có thể lưu attestations.
- Registry đích hỗ trợ các OCI objects/attestations mà builder xuất.
- CI identity có quyền push đúng repository.
- Dữ liệu được lưu/truy xuất sau build, không chỉ log thông báo “requested”.

### 6.2. Lệnh build-time SBOM cơ bản

~~~bash
# TEMPLATE — KHÔNG chạy nguyên trạng nếu chưa có registry, image policy và quyền.
# Thay IMAGE_REF bằng repository thuộc tổ chức đã được phép push.
docker buildx build \
  --platform linux/amd64 \
  --sbom=true \
  --provenance=true \
  --tag IMAGE_REF \
  --push \
  .
~~~

`--sbom=true` yêu cầu tạo SBOM attestation theo khả năng builder; `--provenance=true` yêu cầu provenance attestation; `--push` xuất artifact tới registry. **SBOM và provenance là hai loại bằng chứng khác nhau**.

Phiên bản/cấu hình khác có thể biểu diễn yêu cầu bằng `--attest type=sbom` hoặc các tùy chọn tương đương. Không dựa vào cú pháp này nếu runner dùng builder quá cũ; đọc help/docs đúng phiên bản trong môi trường CI.

### 6.3. Tại sao --load không giống --push?

Một thao tác như:

~~~bash
docker buildx build --sbom=true --load -t local/demo:dev .
~~~

có thể xây được image ở local image store nhưng **không bảo đảm SBOM attestation được giữ hoặc hiển thị** trong kiểu image store/output hiện tại. Các driver và phiên bản image store hỗ trợ attestations khác nhau.

**Không kết luận attestation đã tồn tại chỉ vì build exit code bằng 0.** Phải truy xuất evidence từ output đích đã chọn và xác minh:

1. Có OCI artifact/attestation thực tế hay không?
2. Subject của attestation là digest nào?
3. Payload có package inventory và metadata đủ không?
4. Người xác minh có quyền đọc và policy phù hợp không?

Nếu muốn bài lab không có registry, có thể **build local → tạo SBOM file bằng Syft**. Nó không phải mô hình Buildx push-attestation, nhưng vẫn giúp kiểm thử cách SBOM gắn với image output.

### 6.4. Hình thức phát hành attestation có thể thay đổi

Các hệ thống BuildKit/registry có thể biểu diễn attestations bằng OCI indexes/manifests hoặc các cơ chế lưu trữ/referrers phù hợp với phiên bản. Không hardcode rằng attestation chắc chắn là một tag cụ thể hoặc rằng mọi registry tự hiển thị nó trong danh sách artifacts.

Điều cần kiểm tra là **quan hệ giữa attestation và subject image digest**, độ toàn vẹn, publisher/builder identity theo trust policy và khả năng tải lại từ registry.

### 6.5. Một cờ không bảo đảm nhận diện toàn bộ package

Chất lượng SBOM phụ thuộc scanner/generator, quyền truy cập filesystem/build stage, package ecosystem, scan scope và platform. Nếu image chứa static binary không có package database, kết quả có thể rất ít package dù binary dùng nhiều library vendored.

Buildx `--sbom=true` là **bước tạo bằng chứng**, không phải tuyên bố “100% complete”.

## 7. Tạo SBOM từ chính image vừa build bằng Syft

### 7.1. Vì sao cần mô hình này?

Không phải pipeline nào cũng có registry hoặc BuildKit attestation output đầy đủ. Một lựa chọn là:

1. Build image local trong cùng job.
2. Dùng scanner SBOM đọc **chính local image artifact ấy**, không resolve lại tag từ nguồn khác.
3. Xuất SPDX JSON hoặc CycloneDX JSON.
4. Ghi image ID/digest và metadata để nối SBOM với output.
5. Sau khi push, xác minh registry digest và cập nhật evidence/attestation cho **đúng artifact**, hoặc scan lại qua registry digest nếu cần bảo đảm.

Syft là ví dụ về một công cụ tạo SBOM; có thể thay bằng công cụ đã được tổ chức phê duyệt nếu nó hỗ trợ định dạng/nguồn ảnh tương đương.

### 7.2. Lệnh ví dụ

~~~bash
# Chỉ chạy trong lab/CI đã có Docker và Syft được cài từ nguồn tin cậy.
docker build --pull \
  --tag local/sbom-training:lab \
  .

# Đọc local image từ Docker daemon/image store theo khả năng của phiên bản Syft:
syft docker:local/sbom-training:lab \
  --output spdx-json=sbom.spdx.json

# Có thể tạo CycloneDX JSON từ cùng artifact:
syft docker:local/sbom-training:lab \
  --output cyclonedx-json=sbom.cdx.json
~~~

Hai định dạng có trường dữ liệu và cách biểu diễn khác nhau; việc xuất cả hai **không chứng minh nội dung và dependency relations hoàn toàn tương đương**. Pin phiên bản generator và kiểm tra schema/field quan trọng.

**Lưu ý:** cú pháp source `docker:...`, `-o/--output` và khả năng truy cập image store phụ thuộc phiên bản Syft. Nếu môi trường không dùng Docker daemon, chọn nguồn như local OCI archive/registry digest phù hợp tài liệu của phiên bản đã cài; không tự đoán các cờ.

### 7.3. Quét qua registry sau khi push: phải dùng digest

Trong một workflow publish có quyền hợp lệ:

~~~text
Build → push → nhận digest D
     → quét registry/repo@D (không dùng tag động)
     → kiểm tra SBOM.subject == D
     → policy gate
     → deploy repo@D
~~~

Việc scan qua registry có thể được thực hiện trong **cùng pipeline sau push** nếu registry có giai đoạn quarantine và deployment gate chặn image chưa pass. Không nhất thiết phải làm SBOM trước push bằng mọi giá; quan trọng là artifact không được promote/deploy trước khi kiểm soát hoàn tất.

### 7.4. Điểm cần phân biệt với BuildKit SBOM

| Tiêu chí | BuildKit/Buildx SBOM attestation | Scanner chạy trong cùng job sau build |
|---|---|---|
| Thời điểm | Tích hợp khi build | Ngay sau build, trước promotion |
| Input | Image/build state theo builder và generator | Local image/archive/registry image đã build |
| Kết quả | Attestation gắn output theo cơ chế build | File SPDX/CycloneDX hoặc artifact đính kèm bởi pipeline |
| Lưu trữ | Cần output/registry hỗ trợ attestations | Pipeline tự lưu/đính kèm/attest và version evidence |
| Bảo đảm bind digest | Kiểm tra subject thực tế | Tự bảo đảm scanner đọc đúng output digest |
| Rủi ro | Attestation không được lưu do output, scan thiếu coverage | Tag race, scan nhầm local cache/image, evidence không gắn digest |

## 8. Mô hình kết hợp tốt nhất cho pipeline

Một pipeline bảo mật có thể sử dụng BuildKit để tạo SBOM attestation, rồi dùng công cụ độc lập để **kiểm chứng artifact** và phát hiện chênh lệch inventory đáng chú ý.

~~~mermaid
flowchart TD
  C["Commit đã review + Dockerfile"] --> V["Kiểm tra base digest, .dockerignore, secret policy"]
  V --> B["Buildx tạo image + SBOM/provenance"]
  B --> D["Lấy digest của output"]
  D --> F["Kiểm tra attestation subject và schema"]
  D --> S["Scanner độc lập trên output digest"]
  F --> Q{"SBOM/scan/policy đạt?"}
  S --> Q
  Q -->|"Không"| X["Quarantine + issue"]
  Q -->|"Có"| P["Sign/promote theo digest"]
  P --> K["Deploy staging → production"]
  K --> R["Runtime imageID đối chiếu digest"]
~~~

**Không yêu cầu hai generator phải cho kết quả giống nhau từng byte.** Chúng có thể có rules và data sources khác nhau. Chênh lệch cần được phân tích: package bị bỏ sót, dependency scope, platform, distro metadata, bundled code hay khác format.

### 8.1. Pipeline phải tránh build hai lần không kiểm soát

Một lỗi tinh vi:

~~~text
Job A: docker build -t app:ci .  → SBOM của image A
Job B: docker build -t app:ci .  → push image B
~~~

Hai build có thể khác nhau do upstream tag, package repository, timestamps hoặc toolchain. Trừ khi có bằng chứng reproducibility và byte identity, **SBOM A không tự mô tả B**.

Ưu tiên **một build output**, sau đó đẩy/chuyển chính output ấy đi qua các gate.

### 8.2. Khi cần rebuild do phát hiện lỗi

Nếu pipeline rebuild sau khi scan fail, digest đã thay thì **phải tạo và xác minh SBOM lại**. Không copy SBOM cũ sang digest mới chỉ vì source commit giống nhau.

## 9. SPDX và CycloneDX: chọn định dạng có chủ đích

### 9.1. Hai hệ sinh thái phổ biến

- **SPDX**: chuẩn mô tả thông tin package, tài liệu, license và quan hệ, được dùng rộng rãi cho compliance và supply-chain metadata.
- **CycloneDX**: mô hình SBOM với components, dependencies và các thông tin security/supply-chain tùy phiên bản/feature.

Cả hai đều có các phiên bản và cách biểu diễn riêng. Trong module này, các ví dụ chọn **SPDX JSON** và **CycloneDX JSON** để thuận tiện cho máy đọc.

### 9.2. Các trường cần có theo yêu cầu tổ chức

| Nhu cầu | Dữ liệu nên kiểm tra |
|---|---|
| Danh tính SBOM | Document ID/serial number, format, schema version |
| Generator | Tool name/version, thời điểm tạo |
| Subject | Image repository + **verified digest**, platform |
| Component identity | Name, version/release, package type, PURL hoặc identifier phù hợp |
| Package origin | OS distro/repository hoặc package ecosystem nếu nhận diện được |
| Dependencies | Relationships phù hợp schema và phạm vi scanner |
| Integrity | Hashes/checksums khi có, artifact binding |
| Provenance liên quan | Commit, builder identity, attestation reference |
| Giới hạn | Thành phần không nhận diện, warnings, scan scope |

Không phải mọi trường đều xuất hiện giống nhau trong mỗi SBOM format hay scanner. Người sở hữu policy phải xác định **những trường bắt buộc** và kiểm tra chúng bằng parser phù hợp, không chỉ grep văn bản JSON.

### 9.3. Ví dụ JSON khái niệm

Ví dụ sau minh họa ý tưởng kết quả kiểm kê, **không phải SPDX/CycloneDX hợp lệ để nhập vào công cụ**:

~~~json
{
  "imageSubject": {
    "reference": "registry.example.org/team/app",
    "digest": "sha256:<VERIFIED_DIGEST>",
    "platform": "linux/amd64"
  },
  "generator": {
    "name": "approved-sbom-tool",
    "version": "<TOOL_VERSION>"
  },
  "components": [
    {"name": "example-os-package", "version": "1.2.3-r0"},
    {"name": "example-language-library", "version": "4.5.6"}
  ]
}
~~~

Khi tạo artifact thật, phải dùng output của tool theo spec và validate schema; không viết bằng tay một JSON tương tự rồi gọi là SBOM chuẩn.

### 9.4. Package URL (PURL) hỗ trợ nhưng không luôn đủ

PURL giúp định danh package theo type/namespace/name/version/qualifiers. Tuy nhiên:

- Một số binary không có PURL rõ ràng.
- Distro package revision khác upstream version.
- Một ứng dụng có thể bundle library không có package manager metadata.
- Hai package build từ cùng source với flags/patch khác nhau có thể có tính chất bảo mật khác.

Nên lưu **nguồn phát hiện**, package metadata và advisory của distro/vendor; không suy từ PURL rằng scanner đã nhận diện hoàn toàn.

## 10. SBOM completeness: phải kiểm tra độ phủ chứ không chỉ có file

### 10.1. Các blind spots thường gặp

| Tình huống | Vì sao scanner có thể thiếu? | Hành động |
|---|---|---|
| Image `scratch` chứa static Go binary | Không có OS package database; dependency được link vào binary | Dùng source SBOM, Go module info/binary analyzer và đối chiếu artifact |
| Java fat JAR | Nhiều dependency nằm trong archive | Bật/cấu hình archive catalogers, review nested JARs |
| Node bundle/minified JS | Source packages bị gộp/loại metadata | Kết hợp lockfile SBOM và artifact analysis |
| Python app từ wheel riêng | Package metadata hoặc vendored code thiếu | Kiểm tra installed dist-info và source inventory |
| C/C++ native binary | Không có manifest dependency đơn giản | Dùng binary/linker analysis và build provenance |
| Distroless/minimal image | Ít tool và metadata/package DB khác | Dùng scanner hỗ trợ distro/runtime family |
| Alpine musl vs Debian glibc | Package namespaces và advisories khác | Dùng đúng distro identifiers/fixed releases |
| Multi-platform index | Chỉ scan platform mặc định | Scan từng platform được publish |
| Builder stage | Không nằm trong final image | Tạo inventory builder riêng |
| Vendored source | Nằm trong binary/repository không có package entry | Review build inputs và nguồn upstream |

### 10.2. Tỷ lệ tìm thấy không phải bảo đảm “100%”

Nếu SBOM từ image chỉ báo 12 packages và source SBOM có 120 dependencies, nguyên nhân có thể do scope hoặc cách đóng gói (các dev dependencies không ở runtime; scanner thiếu nhận diện bundled code). Không tự cộng hai danh sách và coi là 132 packages thực sự tồn tại trong final image.

Phân tích:

1. Hai SBOM đang mô tả **đối tượng và thời điểm nào**?
2. Có packages chỉ dùng build/test không?
3. Tool có hiểu archive/binary hiện tại không?
4. Có package ID trùng, transitive relationships khác nhau không?
5. Có cảnh báo, scan failure hoặc thư mục bị bỏ qua không?

### 10.3. Chất lượng còn phụ thuộc dữ liệu đầu vào

Nếu image chứa package không được quản lý bởi package manager, SBOM vẫn có thể phát hiện filename nhưng thiếu version, origin hoặc hash. Report phải ghi **confidence/coverage gap**; tuyệt đối không “điền đại” version để pass policy.

## 11. Tích hợp quét CVE vào SBOM pipeline

### 11.1. Quan hệ đúng

~~~text
Image digest D
    ↓
SBOM(D)
    ↓ đối chiếu
Vulnerability intelligence / distro advisories
    ↓
Findings có triage, owner, deadline
    ↓
Policy gate → release decision
~~~

SBOM mô tả thành phần; CVE scanner lấy inventory và kết hợp dữ liệu lỗ hổng. Vì intelligence thay đổi, **có thể đánh giá lại SBOM đã lưu** sau khi một CVE mới được công bố mà không nhất thiết phải build lại image ngay lập tức. Tuy nhiên, khi áp bản vá và tạo image digest mới, SBOM cũng cần được tạo/kiểm chứng lại.

### 11.2. Không chỉ dựa vào severity

Ví dụ một package được scanner báo High:

- Package có thực sự ở final runtime image không?
- Đó là OS package đã được distro backport fix dù upstream version cũ?
- Package có được ứng dụng sử dụng hoặc reachable không?
- Có known exploited vulnerability và public exposure không?
- Có bản vá từ vendor và base image mới chưa?
- Có biện pháp tạm thời nếu không patch kịp không?

Triage cần liên kết **package ID/version/distro**, advisory phù hợp và runtime exposure. Không hạ mức rủi ro chỉ vì “không có exploit public” mà không có bằng chứng.

### 11.3. VEX bổ sung nhưng không thay SBOM

VEX (Vulnerability Exploitability eXchange) mô tả trạng thái ảnh hưởng/khả năng khai thác của một vulnerability với một product, theo format/producer phù hợp. Nếu dùng VEX để nhận finding `not_affected`, cần biết:

- Ai phát hành assertion và có đáng tin không?
- Assertion áp cho **digest/version** nào?
- Lý do/kỹ thuật có bằng chứng hay không?
- Khi image/digest/cấu hình đổi, assertion có cần đánh giá lại không?

Không dùng VEX như công cụ “ẩn hàng loạt CVE” thiếu owner/expiry/review.

## 12. Lưu, ký và xác minh SBOM: ba thao tác khác nhau

### 12.1. Lưu file SBOM

Pipeline có thể lưu `sbom.spdx.json` trong artifact store nội bộ, với metadata:

~~~text
SBOM artifact:
  format: SPDX JSON
  generator: tool name + version
  created: timestamp
  source commit: commit SHA
  build ID: CI run ID
  target: linux/amd64
  subject image: repo@sha256:...
  hash of SBOM file: sha256:...
  storage location: permission-controlled artifact store
~~~

Một file được lưu riêng **không tự có quan hệ mật mã** với image. Quan hệ phải được ghi nhận và kiểm tra, hoặc sử dụng attestation có subject digest được verify.

### 12.2. Gắn SBOM dưới dạng attestation

Một SBOM attestation cho phép bộ kiểm tra biết **một chủ thể (image digest)** được mô tả bởi một statement chứa inventory, nếu các điều kiện attestation/registry hỗ trợ. Cần xác minh:

- Subject digest là đúng image/index/platform.
- Predicate hoặc payload đúng loại SBOM đã công bố.
- Identity của builder/publisher hoặc signer theo trust root.
- Attestation chưa bị thay đổi sau khi xác nhận.
- Scope và expiration/revocation policy thích hợp.

**Sự tồn tại của một attestation không đồng nghĩa đã xác minh nó**.

### 12.3. Provenance khác SBOM

| Bằng chứng | Câu hỏi chính |
|---|---|
| **SBOM** | Artifact gồm những thành phần phần mềm nào? |
| **Provenance** | Artifact được tạo bởi source, builder, inputs và pipeline nào? |
| **Signature/verification** | Danh tính nào xác nhận artifact/evidence, có nằm trong trust policy không? |
| **Vulnerability result** | Thành phần trong SBOM/image có findings gì ở thời điểm đánh giá? |
| **Deployment inventory** | Workload thực tế đang chạy digest nào? |

Các bằng chứng bổ sung cho nhau. Một SBOM được ký vẫn có thể thiếu package, còn một image từ builder tin cậy vẫn có thể chứa dependency dễ bị tấn công.

### 12.4. Không giả định mọi registry hỗ trợ attestation giống nhau

Tương thích giữa Buildx output, OCI image store, registry và tool xác minh có thể khác nhau. Khi triển khai, cần có một kiểm thử đầy đủ:

~~~text
Build/push → readback image digest
           → readback SBOM attestation
           → verify subject + signer/builder policy
           → parse SBOM
           → verify selected packages
           → gate deployment
~~~

Nếu không đọc lại được attestation, pipeline phải báo **evidence missing**, không đánh dấu pass chỉ vì có cờ `--sbom=true`.

## 13. Bảo vệ thông tin trong SBOM

SBOM không nhất thiết chứa secret, nhưng có thể tiết lộ:

- Tên ứng dụng nội bộ, package private, phiên bản và cấu trúc dependencies.
- URL repository/private package indexes, workspace paths hoặc hostname nếu generator đưa vào.
- Build tool versions và công nghệ tổ chức sử dụng.
- Thông tin về thành phần cũ hoặc dễ bị khai thác.

Vì vậy:

1. Phân loại SBOM theo sensitivity của sản phẩm và nội dung.
2. Chỉ công bố ra ngoài phần được chính sách cho phép; full SBOM có thể cần lưu trong artifact store nội bộ.
3. Quét secret trên output SBOM và provenance trước khi publish public.
4. Không đưa CI token, environment dump, private URL có password vào metadata.
5. Áp quyền đọc ghi, retention và audit cho SBOM artifacts như evidence supply chain.
6. Cân nhắc nguy cơ làm SBOM “đẹp” bằng cách xóa package nhạy cảm khỏi bản nội bộ — hành động đó phá khả năng quản trị rủi ro; nếu cần bản public redacted, **giữ bản đầy đủ và mô tả phạm vi/redaction**.

SBOM phải hữu ích cho phòng thủ nhưng không vô tình trở thành một kênh rò rỉ bí mật mới.

## 14. Lab A — Build một image giả và tạo SBOM ngay trong cùng pipeline

### 14.1. Mục tiêu và an toàn

Lab kiểm tra mô hình **build một lần → scan chính output ấy → lưu bằng chứng**. Chỉ sử dụng image/training marker không chứa credential hay dữ liệu sản xuất; không push lên registry public.

Điều kiện:

- Docker Engine/Buildx và Syft được cài từ nguồn đã được tổ chức phê duyệt.
- Người học được phép dùng Docker ở môi trường lab; không tự nâng lên daemon rootful/`sudo` nếu chưa có quyền.
- Máy có quyền pull image demo `alpine:3.20`; trong production phải dùng base digest được phê duyệt thay vì tag minh họa.
- Có shell tương thích Bash và thư mục tạm riêng.

Nếu không có Docker/Syft, có thể thực hiện phần phân tích tĩnh và mô phỏng kết quả; **không giả vờ đã chạy được lệnh**.

### 14.2. Tạo build context nhỏ

~~~bash
SBOM_LAB="$(mktemp -d)"
chmod 700 "$SBOM_LAB"

cat > "$SBOM_LAB/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
WORKDIR /app
RUN printf 'SBOM_LAB_ONLY\n' > /app/marker.txt
USER 10001:10001
CMD ["sh", "-c", "cat /app/marker.txt"]
DOCKERFILE

cat > "$SBOM_LAB/.dockerignore" <<'IGNORE'
.git
*.pem
*.key
.env
**/.env
**/.env.*
sbom*.json
IGNORE
~~~

Dockerfile trên tạo đúng một file marker và không cần gửi source/secret. Image `alpine:3.20` là **bản minh họa**, không tuyên bố vẫn được hỗ trợ tại mọi thời điểm. Trong pipeline thật, phải pin base digest và đánh giá vòng đời distro.

### 14.3. Build đúng một image

~~~bash
docker build --pull --progress=plain \
  --tag local/sbom-lab-004:dev \
  "$SBOM_LAB"

# Xác minh output local; giá trị .Id thường là image config ID,
# KHÔNG được coi đương nhiên là registry manifest digest.
docker image inspect local/sbom-lab-004:dev \
  --format 'Image ID={{.Id}}'
~~~

Lưu thông tin build timestamp, Docker version, Git commit giả định (nếu có), file Dockerfile và image ID. Không ghi credential.

### 14.4. Sinh SPDX JSON ngay từ image vừa build

~~~bash
syft docker:local/sbom-lab-004:dev \
  --output "spdx-json=$SBOM_LAB/sbom.spdx.json"
~~~

Trong workflow này, Syft đọc **local image do lệnh trước vừa tạo**, thay vì kéo tag từ một registry có thể thay đổi. Nếu tool/source syntax không được hỗ trợ bởi Syft đang cài, kiểm tra help/tài liệu phiên bản thực tế; không coi command thành công trên máy khác là bằng chứng lab đã pass.

### 14.5. Kiểm tra nội dung, không chỉ kiểm tra file tồn tại

~~~bash
# Kiểm tra schema cơ bản với jq nếu đã được cài.
jq -e '.spdxVersion and .creationInfo and (.packages | type == "array")' \
  "$SBOM_LAB/sbom.spdx.json"

# Chỉ xem tên package, tránh in toàn bộ metadata nếu môi trường có dữ liệu thật.
jq -r '.packages[]? | [.name, .versionInfo] | @tsv' \
  "$SBOM_LAB/sbom.spdx.json" | head -n 25

sha256sum "$SBOM_LAB/sbom.spdx.json"
~~~

Đây chỉ là **kiểm tra sự hiện diện trường cơ bản**, không phải validator đầy đủ cho mọi phiên bản SPDX. Một báo cáo chuẩn cần parser/schema validation được tổ chức chấp nhận, kiểm tra identifier/relationships và subject binding.

### 14.6. Xuất CycloneDX để đối chiếu

~~~bash
syft docker:local/sbom-lab-004:dev \
  --output "cyclonedx-json=$SBOM_LAB/sbom.cdx.json"

jq -e '.bomFormat == "CycloneDX" and (.components | type == "array")' \
  "$SBOM_LAB/sbom.cdx.json"

jq -r '.components[]? | [.name, .version] | @tsv' \
  "$SBOM_LAB/sbom.cdx.json" | head -n 25
~~~

Kết quả hai định dạng có thể không có số phần tử giống nhau do model và cataloger. Học viên phải phân biệt chênh lệch **format/model** với chênh lệch **nguồn image**.

### 14.7. Bản ghi kết quả

| Trường | Ghi nhận |
|---|---|
| Docker/BuildKit version | Giá trị từ môi trường lab |
| Syft version | Giá trị từ công cụ |
| Image reference | `local/sbom-lab-004:dev` |
| Local image ID | Kết quả `docker inspect` |
| Registry manifest digest | **N/A** vì lab không push |
| SBOM formats | SPDX JSON và CycloneDX JSON |
| Số packages | Kết quả thật theo từng định dạng |
| SBOM file hashes | SHA-256 thực tế |
| Kết quả kiểm chứng | PASS/FAIL và lý do |

**Không điền một digest giả vào trường registry manifest digest.** Lab local chưa đủ chứng minh index/manifest digest sau khi push.

### 14.8. Dọn lab có kiểm soát

~~~bash
docker image rm local/sbom-lab-004:dev

printf 'SBOM_LAB=%s\n' "$SBOM_LAB"
ls -la "$SBOM_LAB"
# Chỉ khi xác minh đây là thư mục tạm riêng, không chứa dữ liệu khác:
rm -f -- "$SBOM_LAB/Dockerfile" "$SBOM_LAB/.dockerignore"
rm -f -- "$SBOM_LAB/sbom.spdx.json" "$SBOM_LAB/sbom.cdx.json"
rmdir -- "$SBOM_LAB"
~~~

Không dùng `docker image prune -a`, `docker system prune` hoặc xóa directory dựa trên biến chưa kiểm tra. Lệnh dọn chỉ xóa image/tag lab và file giả được tạo. Các cache khác có vòng đời riêng, không cần xóa toàn hệ thống.

## 15. Lab B — Tạo SBOM attestation bằng Buildx khi có registry lab

### 15.1. Mục tiêu

Khác Lab A lưu SBOM thành file local, Lab B quan sát việc builder **phát hành evidence cùng image**. Đây là bài thực hành **tùy chọn**: chỉ chạy nếu có quyền push vào repository lab riêng, registry hỗ trợ attestation và có quy trình xóa artifact sau học tập.

Không push lên Docker Hub/public registry hoặc repository production chỉ để thử cờ.

### 15.2. Dockerfile và lệnh build

Tái sử dụng Dockerfile demo `alpine` như Lab A hoặc tạo một thư mục tạm riêng với cùng nội dung, không có secrets.

~~~bash
# Chỉ là TEMPLATE; thay các placeholder bằng giá trị đã được phê duyệt.
IMAGE_REF="registry.example.org/training/sbom-lab-004:trial"

docker buildx build \
  --platform linux/amd64 \
  --sbom=true \
  --provenance=true \
  --metadata-file "$SBOM_LAB/build-metadata.json" \
  --tag "$IMAGE_REF" \
  --push \
  "$SBOM_LAB"
~~~

`registry.example.org` và repository trong ví dụ **không phải endpoint được cung cấp để push**. Không chạy nguyên trạng. Thư mục `SBOM_LAB` phải là thư mục lab còn tồn tại và có Dockerfile. Output `build-metadata.json` chỉ lưu thông tin build; nếu chứa URL hoặc metadata nội bộ, bảo vệ quyền đọc.

### 15.3. Lấy output digest

Với các phiên bản Buildx hỗ trợ `--metadata-file`, trường `containerimage.digest` thường chứa digest của output:

~~~bash
jq -r '."containerimage.digest"' "$SBOM_LAB/build-metadata.json"
~~~

Khi phát hành multi-platform, digest có thể là **image index**. Đừng tự coi nó là digest của một child manifest; dùng inspection và đúng metadata của builder. Kết quả phải được ghi theo loại digest.

### 15.4. Đọc lại artifact và attestation

~~~bash
docker buildx imagetools inspect "$IMAGE_REF"
~~~

Lệnh trên cho thông tin manifest/index/platforms theo chức năng của phiên bản. Nó **không được xem là bằng chứng đủ** rằng SBOM attestation có tồn tại và hợp lệ. Cần công cụ/luồng đọc attestation được hỗ trợ bởi builder, registry và verifier của tổ chức, rồi xác minh các tiêu chí:

1. Attestation có tải lại được từ registry không?
2. Subject image digest đúng object vừa build không?
3. Payload/predicate có nội dung SBOM theo định dạng được chính sách chấp nhận không?
4. Generator, builder identity và signature/provenance được verify không?
5. Scan coverage có đúng platform không?
6. Nếu dùng cache/mirror, có đang đọc nhầm artifact khác không?

Vì CLI attestation/referrer có sự khác biệt theo phiên bản và registry, không đưa ra một lệnh verifier “dùng được mọi nơi”; người học ghi lại lệnh **đúng với toolchain lab đã được phê duyệt**.

### 15.5. Thất bại cũng là bài học

| Tình huống | Cần kết luận |
|---|---|
| Build thành công, không tìm thấy attestation | Không đạt tiêu chí evidence; kiểm tra output/store/registry |
| Attestation có nhưng subject trỏ sai digest | Không được promote; tìm tag race/CI mismatch |
| Payload có package list rỗng | Điều tra scope/generator, không mặc định image không có package |
| Attestation tải được nhưng không xác minh được signer | Chưa đạt trust gate, không tự chấp nhận |
| Registry không hỗ trợ artifact cần thiết | Chuyển sang artifact store có binding hoặc nâng cấp hạ tầng |

### 15.6. Dọn theo quyền quản trị registry

Xóa image/tag hoặc attestation trên registry **có thể tác động những object được tham chiếu chung** và phụ thuộc retention/GC policy. Chỉ làm theo thủ tục lab của registry owner; không chạy lệnh xóa digest hàng loạt. Không xóa bằng chứng cần giữ cho audit.

## 16. Lab C — Phân biệt SBOM builder và final image

### 16.1. Vì sao lab này quan trọng?

Một ứng dụng có thể được build bởi compiler chứa nhiều packages, nhưng final image chỉ chứa binary và runtime assets. Nếu không phân biệt, đội bảo mật sẽ:

- Báo nhầm builder-only package là đang chạy trong production.
- Hoặc ngược lại, chỉ kiểm tra final image và không nhìn thấy nguy cơ build toolchain.

### 16.2. Mẫu multi-stage

~~~dockerfile
FROM alpine:3.20 AS builder
WORKDIR /src
RUN mkdir -p /out \
 && printf 'BUILDER_ARTIFACT_ONLY\n' > /out/app.txt \
 && printf 'TEMP_BUILD_MARKER_ONLY\n' > /src/intermediate.txt

FROM alpine:3.20 AS runtime
WORKDIR /app
COPY --from=builder /out/app.txt /app/app.txt
USER 10001:10001
CMD ["sh", "-c", "cat /app/app.txt"]
~~~

Hai stages dùng cùng Alpine base để giữ lab đơn giản; phần khác biệt ở đây là **file output và phạm vi stage**, không nhằm minh họa một thay đổi package count. Vì SBOM chuẩn chủ yếu là danh mục **components**, chênh lệch một file marker không được đảm bảo phản ánh trong package list. Đây chính là giới hạn cần hiểu: SBOM không phải full filesystem file inventory.

### 16.3. Build và quan sát hai targets

~~~bash
# Chỉ thực hiện trong thư mục lab có Dockerfile minh họa.
docker build --target builder \
  -t local/sbom-builder-004:lab .

docker build --target runtime \
  -t local/sbom-runtime-004:lab .

syft docker:local/sbom-builder-004:lab \
  --output spdx-json=builder-sbom.json

syft docker:local/sbom-runtime-004:lab \
  --output spdx-json=runtime-sbom.json
~~~

Đối chiếu:

- Docker `run`/inspection của runtime chỉ thấy file được copy vào `/app/app.txt`, không tự thấy `/src/intermediate.txt` từ builder stage.
- Hai SBOM package inventories **có thể rất giống nhau**, vì dùng chung base và file marker không phải package; không cố tạo ra chênh lệch giả.
- Nếu muốn minh họa khác biệt packages, builder stage có thể cài một package development được phê duyệt trong lab; thao tác đó cần mạng, cập nhật repository và làm tăng biến số, nên chỉ thực hiện tùy điều kiện.

**Kết luận:** với production cần chính sách **final image SBOM** và **builder/toolchain evidence** riêng, không trộn chúng nhưng cũng không bỏ qua một trong hai.

### 16.4. BuildKit stage SBOM

Một số Dockerfile/BuildKit frontend hỗ trợ cơ chế yêu cầu quét thêm build stages hoặc build contexts theo cấu hình tương ứng. Tính năng và cú pháp tùy phiên bản, nên khi muốn kiểm kê builder trong build-time attestation, cần đọc tài liệu frontend đang dùng và xác minh các stages thực sự được scan.

Không suy từ `--sbom=true` mặc định rằng mọi intermediate stage, remote context và package cache đều đã được bao phủ.

## 17. Lab D — Đối chiếu SBOM với image thực sự chạy trong Kubernetes

### 17.1. Mục tiêu

Kiểm tra **lineage từ image artifact tới workload**, không tạo tài nguyên mới và không xem secrets. Chỉ thực hiện trong namespace/cluster được cấp quyền đọc.

Một Deployment có thể gồm:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: example-api
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: example-api
  template:
    metadata:
      labels:
        app: example-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.org/team/app@sha256:REPLACE_WITH_REAL_DIGEST
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
~~~

Đoạn YAML mang tính **mô hình**, thiếu trường tùy ứng dụng như ports, probes, resources và có placeholder digest; không apply trực tiếp. Điểm quan trọng: pin deployment bằng digest đã được xây và có SBOM được xác minh.

### 17.2. Lệnh kiểm tra read-only

~~~bash
# Thay namespace/deployment/selector bằng tên được phép quan sát.
kubectl -n training get deployment example-api -o yaml
kubectl -n training get pods -l app=example-api -o wide
kubectl -n training get pods -l app=example-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
~~~

`imageID` do runtime báo có thể khác format của digest được nhập trong PodSpec, ví dụ trỏ manifest digest hoặc có prefix do runtime quy định. Phải chuẩn hóa và đối chiếu **đúng loại object**. Nếu Pod có init/sidecar containers, lấy thêm metadata tương ứng; lệnh ví dụ trên chỉ đọc `containerStatuses`.

### 17.3. Bảng đối chiếu

| Đối tượng | Thuộc tính cần khớp |
|---|---|
| CI build record | Commit, build ID, output digest |
| SBOM/attestation | Subject digest, format, generator, platform |
| Registry artifact | Digest đang được tag/promote, manifest/index |
| Deployment PodSpec | Image reference/digest đã yêu cầu |
| Running Pod | `imageID` thực tế theo platform/runtime |
| Scanner findings | Scan target digest và thời điểm intelligence |

Nếu một replica còn chạy digest cũ, deployment chưa hoàn tất theo yêu cầu inventory. Nếu imageID khác kiểu digest (index so với child manifest), phải giải thích sự khác biệt thay vì kết luận ngay là drift.

### 17.4. Vì sao runtime securityContext vẫn cần?

SBOM có thể giúp phát hiện phần mềm yếu hoặc EOL, nhưng không ngăn một process chạy root, mount Docker socket hay có `CAP_SYS_ADMIN`. Bảo mật container cần cả **inventory** và **runtime hardening**.

## 18. Thiết kế CI/CD gate cho SBOM có thể audit

### 18.1. Kiến trúc tổng thể

~~~mermaid
flowchart TD
  G["Git commit đã review"] --> P["Pin base digest + kiểm tra Dockerfile/secrets"]
  P --> B["Build một lần + generate SBOM/provenance"]
  B --> D["Capture output digest"]
  D --> V1["Readback SBOM: schema + subject + coverage"]
  D --> V2["Scan vulnerabilities + policy"]
  V1 --> DEC{"Các gate đạt?"}
  V2 --> DEC
  DEC -->|"FAIL"| STOP["Không promote, tạo issue"]
  DEC -->|"PASS"| SIGN["Verify/sign + promote digest"]
  SIGN --> ST["Staging + canary"]
  ST --> PROD["Production by digest"]
  PROD --> MON["Inventory/monitoring và re-evaluate CVEs"]
~~~

CI pipeline phải tách **lệnh tạo SBOM** khỏi **quy tắc chấp nhận SBOM**. Chỉ có file `sbom.json` không đủ. Các gates cần xác định thành công theo policy và có bằng chứng.

### 18.2. Pseudo-policy YAML

~~~yaml
# MÔ HÌNH QUẢN TRỊ, không phải GitHub Actions/Kubernetes schema có thể apply.
image_sbom_policy:
  inputs:
    require_approved_base_digest: true
    scan_dockerfile_and_context_for_secrets: true
    require_source_commit: true
  build:
    one_release_artifact: true
    record_builder_identity: true
    record_image_manifest_digest: true
    record_target_platforms: true
    require_sbom_generation: true
    require_provenance: true
  sbom:
    allowed_formats:
      - spdx-json
      - cyclonedx-json
    validate_schema: true
    validate_image_subject_digest: true
    validate_generator_identity_and_version: true
    scan_every_published_platform: true
    record_known_coverage_gaps: true
    fail_if_missing_or_unreadable: true
  security:
    vulnerability_gate: policy_driven
    check_secret_leakage: true
    verify_attestations: true
  release:
    deploy_same_approved_digest: true
    block_tag_only_drift: true
    retain_evidence_with_access_controls: true
    exception_requires_owner_and_expiry: true
~~~

Các rule cần được chuyển sang cơ chế có thể thực thi của CI/registry/admission controller đang dùng. Không giả định một platform chấp nhận YAML trên như cấu hình thật.

### 18.3. Điều kiện pass/fail nên rõ

| Gate | PASS khi | FAIL khi |
|---|---|---|
| Image identity | Output digest đã ghi, platform rõ | Chỉ có tag mutable hoặc thiếu digest |
| SBOM existence | Có tài liệu/attestation tải đọc được | File rỗng, missing hoặc 404 |
| SBOM validity | Parser/schema và required fields đạt | JSON lỗi, spec version không hỗ trợ |
| Subject binding | Trỏ đúng digest đã build | Trỏ image cũ/digest khác |
| Coverage | Có evidence cho các platform cần publish | Chỉ scan một platform khi phát hành nhiều platform |
| Generator trust | Tool/build identity được duyệt | Producer không xác minh được khi policy bắt buộc |
| Vulnerability | Không có finding chặn theo policy | Có risk vượt ngưỡng/ngoại lệ hết hạn |
| Security data | Không đưa secrets/PII vào SBOM logs/artifact | Evidence làm lộ giá trị nhạy cảm |
| Promotion | Dùng cùng verified digest | Rebuild/tag race tạo bytes mới chưa kiểm tra |

### 18.4. Tách build, promote và deploy

Một cách tổ chức:

~~~text
CI build job:
  build + capture digest + produce SBOM/provenance

CI verify job:
  parse SBOM + validate subject + CVE/secret policy

Release job:
  approve/sign/promote exactly verified digest

CD job:
  deploy digest + verify runtime imageIDs
~~~

Không để CD tự rebuild image khi triển khai sau khi CI đã duyệt một digest khác. Với môi trường air-gapped, cần xác minh artifact được chuyển/mirror có **cùng nội dung và evidence liên kết**, kể cả khi registry reference thay đổi.

## 19. Tích hợp SBOM với registry, admission và Kubernetes

### 19.1. Registry là nơi phân phối cả artifact lẫn bằng chứng

Một thiết kế tốt thường có:

- Image digest/manifest/index được version và retention theo policy.
- SBOM artifact hoặc attestation được lưu cùng hệ thống có quan hệ rõ ràng với subject.
- Provenance/signature được xác minh và có authority đáng tin cậy.
- Audit logs cho pull/push, approvals và deletion.
- Quarantine namespace cho artifact chưa pass gate.

**Đừng lưu SBOM chỉ trong workspace ephemeral của runner**, bởi sau khi CI job bị xóa, đội bảo mật sẽ không thể dùng lại inventory để tra CVE.

### 19.2. Admission policy sử dụng SBOM gián tiếp hoặc trực tiếp

Tùy hệ sinh thái, admission controller có thể:

- Kiểm tra image digest nằm trong danh sách đã phê duyệt.
- Xác minh signature/provenance.
- Kiểm tra SBOM attestation tồn tại và subject đúng.
- Dựa vào kết quả đánh giá lỗ hổng được ký/lưu, thay vì quét live trên mọi Pod admission.

Không tự tuyên bố Kubernetes mặc định kiểm tra SBOM trước khi tạo Pod. Cơ chế đó phải được **cấu hình thêm**, với trust policies, fail-open/fail-closed và HA design.

### 19.3. Workload có nhiều images

Ví dụ một Pod có:

~~~text
initContainer: db-migrate@digest-A
container app: api@digest-B
container sidecar: proxy@digest-C
~~~

Inventory của Pod cần ba digests và **ba SBOM tương ứng** (hoặc bằng chứng xác định phạm vi coverage). Nếu chỉ SBOM B đạt policy mà A/C chưa được kiểm tra, chưa đủ để kết luận Pod đã có toàn bộ component inventory.

### 19.4. Kết nối runtime CVE monitoring

Khi có CVE mới:

~~~text
CVE advisory
  → tìm component/package IDs từ kho SBOM
  → xác định image digests có package liên quan
  → join với cluster/runtime inventory
  → ưu tiên workload đang chạy, phơi lộ và quyền thực tế
  → rebuild/patch/rollout
  → lưu SBOM mới theo digest mới
~~~

Đây là giá trị lớn của SBOM được tạo **ngay lúc build và giữ lại lâu dài**: điều tra sau này không cần luôn phụ thuộc khả năng truy xuất một tag cũ.

## 20. Các lỗi thường gặp và cách phân biệt nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `--sbom=true` build pass nhưng registry không thấy attestation | Output/store không hỗ trợ hoặc metadata không được push | Buildx version, builder driver, registry compatibility, readback |
| SBOM của tag không khớp image đang chạy | Tag race, deployment đã resolve digest khác | CI output digest, Pod imageID, registry manifests |
| SBOM rỗng hoặc rất ít packages | Scratch/distroless, tool không hỗ trợ cataloger, package DB vắng | Scanner warnings, binary/source SBOM, package ecosystem |
| Image có Node dependencies nhưng SBOM chỉ hiện OS | Scanner không mở node_modules/bundles, image bị tối ưu | Scope của catalogers, lockfile/source và final image |
| CVE scanner báo version cũ đã được distro vá | Backport với distro package revision | Vendor security advisory, package version đầy đủ |
| Builder package bị báo đang chạy production | Đã trộn builder SBOM vào runtime inventory | Phân tách image stages và artifact subjects |
| SBOM có hai bản khác số packages | Tools/model khác, platform khác, thời điểm khác | So subjects, generator versions, scope warnings |
| SBOM scan local nhưng output registry khác | Rebuild/tag mutable hoặc manifest conversion | So config/manifest/index digests và thời điểm |
| Build multi-platform nhưng SBOM chỉ có amd64 | Generator chỉ scan default architecture | Inspect index, scan từng platform |
| Không thể đọc SBOM sau push | Registry/referrer/attestation support và IAM | Readback test, registry/version, access rights |
| SBOM bị lộ private URLs | Metadata/generator được publish quá rộng | Review/redact output, permissions, secrets policy |
| Deployment bị chặn dù đã có file sbom.json | Không có binding/attestation hoặc policy không tin producer | Verify subject, signer/builder identity, schema |
| SBOM cũ còn trong registry sau image rebuild | Evidence lifecycle tách artifact | Retention/subject links, archive policy |

### 20.1. Diagnostic checklist

1. Chốt **digest/platform** cần kiểm tra.
2. Xác định SBOM generator/tool version và scan inputs.
3. Kiểm tra output format/schema, số packages và warnings.
4. So với final image thực tế; không dùng source package count làm tiêu chí duy nhất.
5. Đọc attestation/bằng chứng sau khi publish; kiểm tra subject digest và publisher/builder.
6. Kiểm tra quyền truy cập registry, cache và artifact store.
7. Chạy lại gate với đúng artifact nếu evidence lỗi; không tự sửa payload để hợp thức hóa.
8. Chỉ promote sau khi có evidence hợp lệ hoặc ngoại lệ có phê duyệt và thời hạn.

## 21. Threat model: SBOM pipeline có thể bị tấn công thế nào?

### 21.1. Tài sản và trust boundaries

Các tài sản cần bảo vệ:

- Source/commit và Dockerfile đã được review.
- Approved base image và dependencies.
- CI builder identity, secrets và network.
- OCI image digest, SBOM/provenance/signatures.
- Vulnerability decisions và release approvals.
- Registry, artifact store, Kubernetes admission policies.

Đối thủ có thể cố gắng **đổi artifact sau khi scan**, **giả SBOM**, **đầu độc cache**, **xóa findings**, **tấn công CI identity** hoặc **làm lộ private package names**.

### 21.2. Kịch bản cụ thể

| Kịch bản | Điều kiện | Hậu quả | Kiểm soát |
|---|---|---|---|
| Tag race | Scan theo tag mutable, push khác xảy ra sau scan | SBOM mô tả sai image | Pin/capture output digest, deploy by digest |
| Attestation spoof | Registry lưu payload không xác minh producer | SBOM giả làm “đã được duyệt” | Signature/identity/trust policy |
| Build cache poisoning | CI import cache từ principal không tin cậy | Artifact khác source dự kiến | Cache IAM, provenance, isolated builders |
| SBOM omission | Generator không phát hiện static/vendored library | Bỏ sót package dễ bị khai thác | Multiple sources, coverage audit |
| Pipeline bypass | Release job không phụ thuộc gate status | Deploy image thiếu evidence | Policy-as-code, protected promotion |
| Stale SBOM | Digest mới nhưng dùng SBOM cũ | Sai CVE prioritization | Subject digest verification |
| Multi-platform gap | Chỉ scan một platform | Platform khác có rủi ro chưa đánh giá | Scan từng child manifest |
| Sensitive SBOM leak | Public artifact chứa private names/paths | Lộ metadata nội bộ hoặc URL | SBOM access controls, content review |
| CVE false negative | Scanner DB/cataloger cũ hoặc lỗi | Rủi ro bỏ sót | Update intelligence, scan re-evaluation |
| Rollback không kiểm soát | Quay về digest có CVE/EOL | Tái đưa rủi ro cũ vào production | Release inventory + rollback risk review |

### 21.3. Không biến SBOM thành giấy chứng nhận tuyệt đối

SBOM có thể được tạo đúng chuẩn, ký bởi CI đáng tin và gắn đúng digest, **nhưng image vẫn có thể chứa backdoor hoặc package có zero-day**. Do đó vẫn phải có code review, dependency update, image scanning, secrets protection, runtime least privilege, monitoring và incident response.

## 22. Vận hành: cập nhật SBOM khi dependency hoặc intelligence thay đổi

### 22.1. Khi image digest thay đổi

Nếu thay base image, thêm package, thay runtime, đổi build flags hoặc rebuild tạo bytes khác:

- Tạo SBOM mới gắn digest mới.
- So sánh package diff giữa image cũ/mới.
- Xem packages mới, packages bị gỡ, bản vá đã nhận.
- Làm lại vulnerability/policy gate.
- Promote và deploy image digest mới.

Không copy SBOM cũ rồi thay mỗi trường digest; đây là **giả mạo quan hệ artifact** nếu contents chưa được kiểm chứng.

### 22.2. Khi CVE database thay đổi nhưng image giữ nguyên

Một image digest D được build tháng trước có thể vẫn chạy. Một lỗ hổng mới được công bố hôm nay.

SBOM(D) có thể được dùng lại để **đánh giá CVE mới**, nếu SBOM vẫn đầy đủ cho mục đích đó, không cần rebuild chỉ để “tạo lại danh sách package”. Tuy nhiên nếu scanner mới tìm thấy component trước đây bị bỏ sót, nên tạo **bản inventory bổ sung hoặc SBOM mới cho đúng digest** và bảo toàn audit trail.

### 22.3. SBOM của image EOL

Một package không có CVE hiện tại vẫn có thể thuộc hệ điều hành/runtime hết hỗ trợ. SBOM inventory giúp xác định package family/version; nhưng **support status** cần nguồn chính thức từ distro/vendor. Policy cần kết hợp cả **CVE** và **support lifecycle**.

### 22.4. Data retention

Tổ chức cần quyết định:

| Loại evidence | Chu kỳ lưu nên gắn với |
|---|---|
| SBOM của image production | Thời gian image còn dùng + yêu cầu audit/pháp lý |
| SBOM build thất bại/PR | CI retention và nhu cầu debug có kiểm soát |
| Provenance/signature | Artifact lifecycle và trust policy |
| Vulnerability reports | Lịch sử quyết định tại thời điểm deploy và reevaluation |
| Runtime digest inventory | Sự kiện release, audit và incident response |

Không tự đưa ra thời hạn lưu mặc định áp dụng cho mọi tổ chức. Cần xét quy định ngành, yêu cầu khách hàng, dữ liệu nhạy cảm và khả năng truy vết.

## 23. Ứng phó khi SBOM thiếu, sai hoặc bị nghi giả mạo

### 23.1. Ba loại sự cố cần phân biệt

**A. Thiếu evidence:** build/push image thành công nhưng SBOM không được lưu hoặc không đọc lại được. Đây là vấn đề compliance/visibility; không tự kết luận image có mã độc.

**B. Sai subject hoặc thành phần:** SBOM trỏ digest cũ hoặc bị nhận diện thiếu nhiều package. Đây là lỗi data integrity/coverage cần chặn promotion cho đến khi có evidence đáng tin.

**C. Có dấu hiệu tấn công pipeline:** attestation bị thay, signer không hợp lệ, digest drift không giải thích được hoặc cache bị đầu độc. Cần kích hoạt quy trình supply-chain incident.

### 23.2. Runbook

1. **Giữ bằng chứng:** build ID, commit, image digest, manifest/index, CI logs đã redacted, SBOM, provenance, signature verification result.
2. **Khoanh vùng:** digests, platforms, registry namespaces và workloads có thể bị ảnh hưởng.
3. **Chặn promote:** không để artifact không có evidence hợp lệ trở thành production release, theo mức độ rủi ro và policy.
4. **Xác minh nguồn:** producer identity, base image, build toolchain và cache permissions.
5. **Tạo lại evidence trên đúng digest:** chỉ khi artifact vẫn đáng tin và có thể quét xác thực; không lấy một image khác “cùng tag”.
6. **So sánh:** package lists, generator warnings và vulnerability results trước/sau.
7. **Nếu nghi compromise:** cô lập builder/cache, xem xét registry/release credentials và rotate khi cần, rebuild từ clean inputs.
8. **Khắc phục:** cập nhật CI gates, storage/referrer integration và integration tests.
9. **Đối chiếu runtime:** xác minh Kubernetes imageIDs và trạng thái deployment.
10. **Tổng kết:** owner, timeline, rủi ro còn lại và tiêu chí ngăn tái diễn.

### 23.3. Không giả mạo bằng chứng để qua gate

Không sửa SBOM bằng tay để thêm version theo phỏng đoán, không xóa package có CVE mà chưa có căn cứ, không copy subject digest mới vào SBOM cũ, không tạo signature bằng một principal không có quyền phê duyệt. Nếu scanner bị lỗi, báo **coverage gap** và mở issue; chỉ ngoại lệ có thẩm quyền, phạm vi và expiry mới có thể cho phép một luồng đặc biệt tiếp tục.

## 24. Câu hỏi và tình huống luyện tập

### Tình huống 1 — SBOM tạo từ source, deploy từ image

Một pipeline xuất `package-lock.json` thành SBOM rồi báo rằng image đã được kiểm kê đầy đủ.

**Đáp án gợi ý:** chưa đủ. Source SBOM có thể chứa dev dependencies và không mô tả OS packages/base layers hoặc binary đã đóng gói. Cần final image SBOM cho đúng digest, cộng source SBOM nếu muốn coverage rộng.

### Tình huống 2 — Hai lệnh build với cùng tag

Job A build và quét image; Job B build lại cùng source nhưng ở thời điểm khác rồi push.

**Đáp án:** không tự đảm bảo cùng bytes. Capture output digest A và B; nếu khác phải scan B hoặc chuyển một artifact qua các giai đoạn không rebuild.

### Tình huống 3 — Buildx --sbom=true thành công

Team đã thêm cờ `--sbom=true` và thấy exit code 0 nhưng không tải được attestation từ registry.

**Đáp án:** chưa đạt. Kiểm tra output type/store, registry support, quyền và cơ chế readback/verify. Không coi cờ là bằng chứng.

### Tình huống 4 — Multi-platform image

Build phát hành cả amd64 và arm64. SBOM chỉ được tạo trên laptop amd64.

**Đáp án:** thiếu evidence cho arm64. Xác định index digest, child manifests và tạo/kiểm tra SBOM cho mỗi platform được publish.

### Tình huống 5 — Final image rất nhỏ

Image `scratch` chứa một static Go binary; SBOM chỉ có ít package.

**Đáp án:** không kết luận image vô hại. Phân tích source modules, build provenance và binary/bundled dependencies; ghi coverage gap của scanner.

### Tình huống 6 — Builder dependency có CVE

Final SBOM không có compiler library X, nhưng builder stage dùng X.

**Đáp án:** tách runtime exposure và build supply-chain risk; builder SBOM/toolchain audit cần đánh giá riêng.

### Tình huống 7 — CVE mới trên image cũ

Digest D vẫn chạy và có SBOM lưu, hôm nay xuất hiện CVE mới.

**Đáp án:** dùng SBOM(D) để tìm affected packages và join với workloads, đánh giá risk; nếu patch tạo digest mới thì tạo SBOM mới.

### Tình huống 8 — SBOM hợp lệ nhưng image bị tráo

Một SBOM có signature tốt, nhưng CD dùng digest không bằng subject trong attestation.

**Đáp án:** chặn. Chữ ký SBOM cho một image khác không chứng minh image được deploy. Xác minh end-to-end binding.

### Tình huống 9 — Package version đã backport

Scanner báo CVE vì upstream version cũ, nhưng distro có advisory fixed revision.

**Đáp án:** dùng package metadata đầy đủ, vendor advisory và VEX nếu đáng tin; không xóa finding vô cớ.

### Tình huống 10 — Registry private không công bố SBOM

Một nhóm chỉ lưu SBOM trong file trên runner ephemeral và xóa runner sau pipeline.

**Đáp án:** mất khả năng truy vết sau release. Lưu bản evidence theo digest ở artifact store/registry phù hợp, có IAM và retention.

### Tình huống 11 — Pod có sidecar

Application digest B có SBOM đạt gate, nhưng sidecar digest C chưa có inventory.

**Đáp án:** Pod còn thiếu coverage. Inventory/policy cần xét tất cả image tham gia workload.

### Tình huống 12 — SBOM làm lộ đường dẫn nội bộ

Một SBOM được công bố public và chứa private package URL.

**Đáp án:** đánh giá độ nhạy cảm, hạn quyền/điều chỉnh publication, giữ bản nội bộ đầy đủ và kiểm tra secret in evidence; không lặng lẽ làm sai lệch bản gốc.

### Câu hỏi nhanh

1. SBOM khác CVE scan thế nào? **SBOM là inventory, CVE scan là đánh giá lỗ hổng dựa trên inventory và intelligence.**
2. Vì sao cần digest? **Để nhận diện artifact theo nội dung thay vì tag có thể đổi.**
3. `--load` bảo đảm giữ attestation không? **Không ở mọi image store/output mode.**
4. Có cần SBOM riêng cho builder không? **Có nếu tổ chức đánh giá rủi ro toolchain; không trộn với final runtime SBOM.**
5. Image có nhiều platform, scan một platform đủ chưa? **Chưa.**
6. SBOM có packages nhưng không có signature có phải giả mạo? **Chưa thể kết luận; phải đánh giá trust policy và nguồn evidence.**
7. SBOM từ tháng trước có dùng lại khi CVE mới xuất hiện không? **Có thể, nếu gắn đúng digest và coverage phù hợp.**
8. Có nên copy SBOM cũ rồi sửa digest để dùng cho rebuild mới? **Không.**

## 25. Checklist áp dụng trong pipeline phát hành container

### Thiết kế image và build inputs

- [ ] Base image được pin digest, có nguồn tin cậy và support lifecycle được xác minh.
- [ ] Dockerfile/build context không chứa secrets; `.dockerignore` và selective `COPY` được review.
- [ ] Build scripts không dùng `ARG`/`ENV` để chứa credential; dùng BuildKit secret mounts/short-lived identities.
- [ ] Multi-stage phân tách builder/final và kiểm soát dữ liệu được copy.
- [ ] Build cache/network/CI identity có quyền tối thiểu.

### Tạo SBOM

- [ ] Một artifact build được dùng xuyên suốt scan/promotion/deploy, không rebuild ngầm.
- [ ] SBOM được tạo **trong** build (attestation) hoặc quét **chính output image** trong cùng release job.
- [ ] Ghi generator và version, thời điểm tạo, source commit, build ID và target platform.
- [ ] Output đúng SPDX/CycloneDX version theo policy; parser/schema validation pass.
- [ ] SBOM chứa thành phần hợp lệ, warnings/coverage gaps được rà soát.
- [ ] Không nhầm source SBOM, builder SBOM và final image SBOM.
- [ ] Nếu multi-arch, đã xử lý tất cả published platforms.

### Artifact binding

- [ ] Ghi rõ registry repo, manifest/index digest, platform manifest digests.
- [ ] Attestation subject hoặc evidence binding khớp đúng output digest.
- [ ] Đã đọc lại attestation từ output store/registry, không chỉ dựa build logs.
- [ ] Provenance/signature được verify theo trust identity policy.
- [ ] Không sử dụng mutable tag như khóa duy nhất khi deploy.

### Security policy

- [ ] Scan CVE và triage theo distro/OS/runtime package advisories.
- [ ] Secret scan final image, layers/history và builder evidence trong phạm vi thích hợp.
- [ ] Findings có severity, owner, remediation deadline hoặc ngoại lệ có thời hạn.
- [ ] Builder/toolchain được đánh giá riêng, không bị bỏ quên.
- [ ] SBOM/provenance không làm lộ secrets hoặc dữ liệu nội bộ vượt policy.

### Registry, Kubernetes và vận hành

- [ ] SBOM/attestation được lưu dài đủ theo artifact retention và audit policy.
- [ ] Registry IAM, push/pull rights, provenance access và garbage collection được quản lý.
- [ ] CD chỉ deploy digest đã đạt gate.
- [ ] Kubernetes audit kiểm tra app, sidecar, init image digests và platform.
- [ ] Runtime hardening vẫn được áp: non-root, capabilities, seccomp/LSM, secrets, network policy.
- [ ] Khi CVE intelligence thay đổi, có thể truy vấn các SBOM cũ và xác định workload bị ảnh hưởng.
- [ ] Có runbook khi attestation mất, subject sai hoặc build supply chain nghi compromise.

## 26. Rubric thực hành và bằng chứng đạt

| Tiêu chí | Đạt khi | Chưa đạt khi |
|---|---|---|
| Build identity | Ghi image ID/digest đúng loại | Gọi tag mutable là digest |
| SBOM creation | Generator tạo file/attestation từ chính output | Lấy SBOM của image khác hoặc file tự viết |
| Format | SPDX/CycloneDX JSON parse được và hợp spec cần dùng | Chỉ có text output tự đặt tên JSON |
| Packages | Có inventory và phân tích coverage | File tồn tại nhưng không kiểm tra nội dung |
| Platform | Ghi kiến trúc, scan đúng platforms phát hành | Dùng amd64 thay cho multiarch |
| Subject | SBOM liên kết đúng image digest | Chỉ trỏ tag đã đổi |
| Builder/final | Phân biệt đúng phạm vi | Báo builder package là runtime component |
| Security | Không dùng token thật, scan và log an toàn | Đưa secret vào Dockerfile/CI report |
| Evidence | Có generator version, timestamps, artifact hash và warnings | Không thể tái kiểm chứng |
| Deployment | Đối chiếu digest với workload thực chạy | Chỉ kiểm tra image name trong YAML |

Một báo cáo lab tốt cần giải thích **những gì đã quan sát được** và **những gì chưa chứng minh được**. Ví dụ local image ID không chứng minh registry manifest digest, file SPDX hợp schema không chứng minh mọi dependency được nhận diện, và Buildx build success không chứng minh attestation đã được registry lưu.

## 27. Tài liệu tham khảo để đối chiếu phiên bản

Các cú pháp và mức hỗ trợ có thể khác theo phiên bản; khi triển khai chính thức cần đối chiếu tài liệu hiện hành của môi trường:

1. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/) — SBOM/provenance attestations, output và các lưu ý về storage.
2. [Docker — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/) — tạo SBOM cùng Buildx build và phạm vi quét.
3. [Docker — Buildx build CLI](https://docs.docker.com/reference/cli/docker/buildx/build/) — `--sbom`, `--attest`, `--metadata-file`, `--push` và `--load`.
4. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — builder/runtime targets.
5. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests, indexes, configs, layers và digests.
6. [Anchore Syft](https://github.com/anchore/syft) — generate SBOM từ image và nhiều nguồn, output SPDX/CycloneDX.
7. [Syft documentation](https://oss.anchore.com/docs/guides/sbom/) — syntax, sources, supported formats và catalogers (đối chiếu tài liệu đúng phiên bản).
8. [SPDX Specification](https://spdx.dev/specifications/) — data model/schema, packages và relationships.
9. [CycloneDX Specification](https://cyclonedx.org/specification/) — components, dependencies và BOM metadata.
10. [OpenSSF SLSA](https://slsa.dev/) — provenance và integrity requirements trong supply chain.
11. [Sigstore Cosign](https://docs.sigstore.dev/cosign/) — signing và verifying artifacts/attestations theo identity policy.
12. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image names, digest, image pull và policy.
13. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollout, replicas và image updates.
14. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — các kiểm soát runtime bổ sung cho inventory.
15. [CISA — SBOM resources](https://www.cisa.gov/sbom) — nguyên tắc dùng SBOM và quản trị supply-chain.

## 28. Tổng kết: SBOM phải theo đúng image, không chỉ theo tên image

Tạo SBOM trong giai đoạn build là một bước then chốt để liên kết **dữ liệu kiểm kê** với **artifact được phát hành thực tế**. Nếu SBOM được tạo từ source hoặc một tag động không trùng digest đang chạy, những kết luận về CVE, vòng đời hỗ trợ và audit deployment có thể sai dù tất cả công cụ đều báo “success”.

Năm nguyên tắc cần giữ:

1. **Build một lần, theo dõi một artifact.** Ghi output digest và dùng chính artifact đó cho SBOM, scan, approval, promotion và deploy.
2. **Chọn phương án tạo phù hợp.** Buildx `--sbom=true` tạo build-time attestation khi output hỗ trợ; công cụ như Syft có thể quét image vừa build trong cùng pipeline. Cả hai phải có readback và validation.
3. **Phân tách phạm vi.** Source inventory, builder/toolchain inventory, final image SBOM và Kubernetes runtime image inventory có vai trò khác nhau; multi-platform cần kiểm tra từng manifest.
4. **SBOM không thay thế bảo mật.** Kết hợp vulnerability intelligence, VEX có chứng cứ, provenance/signature verification, secrets protection, non-root/LSM và runtime monitoring.
5. **Giữ bằng chứng có thể tra cứu.** Lưu SBOM theo digest, kiểm tra subject/trust, retention, privacy và khả năng tái đánh giá khi CVE mới hoặc sự cố supply-chain xuất hiện.

Đối với **DEVSECOPS_CONTAINER_SECURITY**, kết quả mong muốn không đơn thuần là có file `sbom.json`. Đó là khả năng **chứng minh SBOM được tạo từ image digest nào, bởi build nào, trên platform nào, có những giới hạn nhận diện nào, được lưu và xác minh ra sao, và khớp thế nào với các container thực sự đang chạy trong Kubernetes**.

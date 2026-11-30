# Lưu hoặc liên kết SBOM cùng artifact theo yêu cầu

## 1. Mục tiêu và bối cảnh

Software Bill of Materials (SBOM) là danh mục có cấu trúc mô tả các thành phần được đưa vào một phần mềm hoặc artifact. SBOM có thể liệt kê package trực tiếp và bắc cầu, phiên bản, nhà cung cấp, license, quan hệ phụ thuộc, định danh package và thông tin nguồn gốc tùy định dạng/công cụ tạo.

Trong chuỗi build và phát hành, SBOM giúp đội phát triển, security, vận hành và kiểm toán trả lời:
- Artifact được tạo từ những dependency nào?
- Dependency nào có phiên bản hoặc license cần xem xét?
- Binary/image đang triển khai tương ứng với commit và build nào?
- Khi xuất hiện một CVE mới, những release nào có thể bị ảnh hưởng?
- SBOM nào là bản chính xác đi cùng artifact đang được sử dụng?

Nexus Repository quản lý và phân phối artifact. Với SBOM, Nexus có thể lưu tệp SBOM như một artifact riêng, thường theo Raw hosted repository hoặc theo convention phù hợp với repository format. Khi có cơ chế liên kết được phiên bản và format hỗ trợ, tổ chức cũng có thể lưu SBOM dưới dạng artifact liên quan. Không nên giả định mọi repository format đều có chức năng attach SBOM hoặc tự động suy ra quan hệ giữa file binary và SBOM chỉ vì hai file nằm cùng thư mục.

Bài này hướng dẫn **lưu hoặc liên kết SBOM cùng artifact theo yêu cầu**, thiết kế path/metadata, kiểm chứng quan hệ, tích hợp CI/CD, phân quyền, retention và xử lý sự cố.

**Phạm vi:** Ví dụ áp dụng cho Nexus Repository 3 và các artifact như Maven, npm, NuGet, Raw hoặc Docker/OCI. Khả năng lưu artifact phụ trợ, metadata và liên kết OCI thay đổi theo Nexus version/edition và format. Các đường dẫn, tên repository, commit và digest bên dưới là giả định; kiểm tra tài liệu đúng phiên bản trước khi triển khai.

## 2. SBOM chứa gì và không bảo đảm điều gì?

SBOM mô tả thành phần của một artifact tại một thời điểm/đầu vào build nhất định. Hai định dạng phổ biến:
- **CycloneDX:** hỗ trợ BOM cho phần mềm và nhiều hệ sinh thái, với JSON/XML cùng các phiên bản schema.
- **SPDX:** định dạng trao đổi thông tin thành phần và license, có các phiên bản và dạng serialization được tiêu chuẩn hóa.

Một SBOM thực tế thường cần có tên tài liệu, phiên bản spec, tool creator, thời điểm tạo, định danh sản phẩm, danh sách component, version, supplier, package URL (purl) hoặc định danh tương đương, hash nếu có, dependency relationship và thông tin license.

SBOM không tự chứng minh:
- Artifact an toàn hoặc không có lỗ hổng.
- Mọi dependency đều được phát hiện đầy đủ.
- SBOM thực sự sinh từ đúng byte artifact đang tải.
- Nhà phát hành hoặc build pipeline là đáng tin.
- License đã được pháp lý phê duyệt.
- Dependency không thay đổi sau khi SBOM được tạo.

Vì thế, cần lưu SBOM cùng bằng chứng liên kết như artifact digest/hash, source commit, build ID, công cụ tạo và thời điểm build. Quy trình có thể bổ sung chữ ký/attestation để chứng minh nguồn gốc theo policy.

## 3. Quan hệ giữa artifact và SBOM

Một artifact phát hành có thể có một hoặc nhiều SBOM tùy mục đích: SBOM đầy đủ của binary, SBOM của container image, SBOM runtime hoặc SBOM sau bước đóng gói. Cần định nghĩa rõ SBOM nào là authoritative cho từng loại artifact.

Mô hình tham chiếu:

```mermaid
flowchart TD
    SRC["Source commit / lockfiles"] --> BUILD["Build pipeline"]
    BUILD --> ART["Release artifact"]
    BUILD --> SBOM["Generate SBOM"]
    ART --> HASH["Artifact digest / checksum"]
    SBOM --> META["SBOM metadata"]
    HASH --> META
    META --> LINK["Release manifest / provenance"]
    ART --> NEXUS["Nexus Repository"]
    SBOM --> NEXUS
    LINK --> NEXUS
    NEXUS --> CONSUMER["Consumer / security / auditor"]
    CONSUMER --> VERIFY["Verify identity, hash and relationship"]
```

Quan hệ cần đủ thông tin để consumer xác định chính xác SBOM nào mô tả artifact nào. Ít nhất nên ghi:
- Artifact name và version/coordinates.
- Repository và path/URL hoặc image reference.
- SHA-256 của artifact hoặc manifest digest với container image.
- SBOM filename, format và spec version.
- SHA-256 của chính file SBOM.
- Source repository/commit, build ID và builder identity.
- Thời điểm tạo và công cụ/version tạo SBOM.
- Chữ ký/attestation reference nếu có.

Không chỉ ghép hai file theo cùng tên hoặc thư mục rồi coi quan hệ đã được chứng minh. Nếu artifact bị thay byte trong khi SBOM giữ nguyên, hash liên kết phải làm lộ sai khác.

## 4. Chọn cách lưu hoặc liên kết SBOM trong Nexus

Có nhiều cách tổ chức. Chọn cách phù hợp với format, khả năng Nexus và consumer.

| Phương án | Cách thực hiện | Khi phù hợp | Điểm cần xác minh |
| --- | --- | --- | --- |
| Raw sidecar | Lưu SBOM và manifest cạnh artifact trong Raw hosted | Nhiều loại binary/file, muốn quy ước đơn giản | Path, quyền, retention và quan hệ manifest |
| Cùng package convention | Publish SBOM như file phụ hoặc classifier/companion artifact theo convention của format | Maven/package workflow có convention rõ | Client/repository có hỗ trợ đúng cách lấy artifact phụ không |
| Repository riêng cho SBOM | Lưu SBOM trong Raw hosted/repository chuyên dụng | Cần ACL/retention riêng hoặc tập trung tra cứu | Mapping từ SBOM tới artifact gốc |
| OCI artifact/referrer | Lưu SBOM liên quan image theo cơ chế OCI nếu registry hỗ trợ | Container workflow cần liên kết theo digest | Nexus version/edition/client hỗ trợ OCI artifact/referrers cụ thể |
| Release manifest | Lưu JSON manifest chứa URL/path và hash của artifact + SBOM | Muốn consumer/automation xác minh quan hệ | Manifest phải được kiểm tra và bảo vệ tính toàn vẹn |

### 4.1. Raw sidecar là lựa chọn dễ áp dụng

Ví dụ layout cho release:

```text
raw-releases/
  payments-api/
    2.7.1/
      payments-api-2.7.1.tar.gz
      payments-api-2.7.1.cdx.json
      payments-api-2.7.1.spdx.json
      release-manifest.json
```

Cách này độc lập với package manager. CI tải artifact và SBOM bằng URL/path versioned, sau đó đối chiếu checksum trong manifest. Consumer cần biết convention path hoặc đọc manifest.

### 4.2. Companion artifact theo format

Với Maven, tổ chức có thể quy định SBOM được publish như artifact phụ, ví dụ classifier hoặc artifact coordinate riêng. Với npm/NuGet, có thể đóng gói file SBOM trong release bundle hoặc publish thành companion artifact theo convention riêng. Tuy nhiên, các package manager không tự động hiểu mọi file SBOM là metadata liên kết; việc tìm/tải vẫn phụ thuộc convention hoặc pipeline.

Không sửa package archive đã phát hành chỉ để thêm SBOM nếu điều đó làm thay đổi byte artifact. Có thể phát hành companion artifact riêng, giữ quan hệ bằng coordinates/hash trong manifest.

### 4.3. OCI artifact và referrers

OCI ecosystem có cơ chế biểu diễn artifact liên quan tới image, nhưng mức hỗ trợ registry/client và behavior cụ thể phải được kiểm tra. Không giả định Nexus version đang chạy hỗ trợ mọi OCI artifact/referrers workflow hoặc mọi công cụ SBOM đều có thể push/resolve qua Nexus.

Nếu định dùng OCI referrers:
- Xác minh feature support cho version/edition.
- Kiểm tra client/tool version và API behavior.
- Xác nhận subject digest là image manifest/index cần liên kết.
- Test push, list/resolve và pull SBOM.
- Kiểm tra replication/proxy/group và backup có bảo toàn artifact liên quan không.
- Có fallback convention Raw nếu chưa được hỗ trợ.

## 5. Thiết kế path, tên file và release manifest

Path nên chứa product, version và thông tin platform khi cần:

```text
releases/
  payments-api/
    2.7.1/
      linux-amd64/
        payments-api.tar.gz
        payments-api.cdx.json
        release-manifest.json
      linux-arm64/
        payments-api.tar.gz
        payments-api.cdx.json
        release-manifest.json
```

Nếu một SBOM mô tả toàn bộ image multi-platform, ghi rõ subject digest là image index hay platform manifest. Nếu mỗi platform image có dependency khác nhau, tạo SBOM riêng hoặc ghi quan hệ theo từng platform digest.

### 5.1. Ví dụ release manifest

```json
{
  "schemaVersion": "1.0",
  "subject": {
    "name": "payments-api",
    "version": "2.7.1",
    "repository": "raw-releases",
    "path": "releases/payments-api/2.7.1/linux-amd64/payments-api.tar.gz",
    "sha256": "REPLACE_WITH_ARTIFACT_SHA256"
  },
  "sbom": {
    "path": "releases/payments-api/2.7.1/linux-amd64/payments-api.cdx.json",
    "format": "CycloneDX",
    "specVersion": "1.6",
    "sha256": "REPLACE_WITH_SBOM_SHA256"
  },
  "build": {
    "sourceCommit": "0123456789abcdef",
    "buildId": "release-2026-11-30.42",
    "builder": "trusted-ci"
  }
}
```

Đây là schema minh họa do tổ chức tự định nghĩa, không phải metadata mà Nexus tự diễn giải. Thay placeholder bằng hash thực. Consumer phải kiểm tra manifest, tải file và đối chiếu hash; không chỉ tin tên file.

### 5.2. Một manifest hay nhiều manifest?

Nếu bundle có nhiều artifact/platform, có thể:
- Một manifest release ở thư mục version liệt kê toàn bộ artifact và SBOM.
- Một manifest riêng cho mỗi platform artifact.
- Một provenance/attestation được ký tham chiếu digest của từng subject.

Chọn cấu trúc giúp consumer tìm được quan hệ mà không phải đoán. Tránh có hai file manifest mâu thuẫn hoặc cập nhật một file mà quên file còn lại.

## 6. Tạo SBOM trong build pipeline

Nexus Repository không tự trở thành SBOM generator chỉ vì lưu file SBOM. SBOM thường được tạo bởi build plugin, package ecosystem tool, image scanner hoặc công cụ chuyên dụng (ví dụ Syft, CycloneDX tooling, SPDX tooling) trong pipeline.

Một pipeline cần xác định:
1. SBOM được tạo từ source/lockfile hay từ binary/image sau build?
2. Công cụ có phát hiện dependency bắc cầu và package hệ điều hành không?
3. Có ghi hash artifact/subject digest vào SBOM hoặc provenance không?
4. Tool version và schema version nào được dùng?
5. Có xác thực schema và policy trước publish không?
6. SBOM có được tạo sau bước cuối cùng làm thay đổi artifact không?

Với container image, tạo SBOM sau khi image build xong để phản ánh image thực tế. Nếu image bị thay layer/tag sau đó, tạo hoặc kiểm lại SBOM theo digest mới. Với source package, lockfile cần được commit và pipeline dùng đúng lockfile khi build.

### 6.1. SBOM source-based và binary/image-based

| Loại SBOM | Nguồn tạo | Giá trị | Giới hạn |
| --- | --- | --- | --- |
| Source/dependency SBOM | Manifest/lockfile/repo | Biết dependency được khai báo/resolved | Có thể thiếu package hệ điều hành hoặc file thực sự đóng gói |
| Binary/container SBOM | Binary, filesystem hoặc image | Phản ánh thành phần tìm thấy trong artifact | Scanner có thể không suy ra mọi dependency/source metadata |
| Combined SBOM | Kết hợp nhiều nguồn có provenance | Bao quát hơn khi được hợp nhất đúng | Cần tránh duplicate và quan hệ không chính xác |

Ghi rõ phương pháp tạo trong manifest/metadata. Không gọi mọi SBOM là “complete” nếu chỉ quét lockfile hoặc một phần image.

## 7. Kiểm tra SBOM trước khi publish

Trước khi đưa SBOM vào repository, pipeline nên kiểm tra:
- File không rỗng và parse được.
- Format/schema version được công bố.
- Required fields có mặt theo schema.
- Có subject/product identity rõ.
- Component name/version và identifier hợp lý.
- Quan hệ dependency không bị mất khi chuyển định dạng.
- License/hash có giá trị theo nguồn dữ liệu, không bịa.
- SBOM liên hệ đúng với artifact/build/digest.
- Không chứa secret, token, credential hoặc dữ liệu nội bộ không được phép công bố.

Dùng validator tương ứng với CycloneDX/SPDX version. Validation schema chỉ chứng minh tài liệu đúng cấu trúc theo schema; không chứng minh danh sách component đầy đủ hoặc chính xác. Cần kiểm tra thêm completeness/policy theo công cụ và use case.

### 7.1. Kiểm tra subject và hash

Tính hash artifact và SBOM riêng:

```bash
sha256sum payments-api-2.7.1.tar.gz
sha256sum payments-api-2.7.1.cdx.json
```

Ghi hai hash vào manifest release. Với OCI image, dùng immutable digest của manifest/index làm subject identity, không chỉ tag như stable/latest.

## 8. Upload artifact và SBOM vào Nexus

Ví dụ upload bundle vào Raw hosted bằng HTTP PUT qua curl:

```bash
BASE="https://nexus.example.org/repository/raw-releases"
VERSION="2.7.1"
DIR="./dist"

curl --fail --show-error \
  --upload-file "$DIR/payments-api-2.7.1.tar.gz" \
  "$BASE/payments-api/$VERSION/payments-api-2.7.1.tar.gz"

curl --fail --show-error \
  --upload-file "$DIR/payments-api-2.7.1.cdx.json" \
  "$BASE/payments-api/$VERSION/payments-api-2.7.1.cdx.json"

curl --fail --show-error \
  --upload-file "$DIR/release-manifest.json" \
  "$BASE/payments-api/$VERSION/release-manifest.json"
```

Ví dụ đã lược phần auth. Trong CI, dùng publisher credential từ secret manager; không hardcode token vào URL, script hoặc log. Chỉ cấp quyền ghi vào Raw hosted/path cần thiết.

Upload bundle từng file không mặc nhiên nguyên tử. Có thể upload vào path staging trước, xác minh đủ artifact/SBOM/manifest rồi công bố release status theo quy trình. Consumer chỉ dùng release đã được đánh dấu complete.

### 8.1. Tải lại và verify sau upload

```bash
mkdir -p ./verify
curl --fail --show-error --location \
  --output ./verify/payments-api.tar.gz \
  "$BASE/payments-api/$VERSION/payments-api-2.7.1.tar.gz"

curl --fail --show-error --location \
  --output ./verify/payments-api.cdx.json \
  "$BASE/payments-api/$VERSION/payments-api-2.7.1.cdx.json"

sha256sum ./verify/payments-api.tar.gz
sha256sum ./verify/payments-api.cdx.json
```

Pipeline phải so sánh kết quả với expected hash và fail khi mismatch. Không chỉ in hash rồi xem như pass. Tải lại từ endpoint mà consumer thực sự dùng, không chỉ kiểm tra file local trước upload.

## 9. Đọc SBOM và liên kết từ consumer

Consumer nên bắt đầu từ artifact identity đã biết:
1. Xác định package coordinates, Raw path hoặc OCI digest.
2. Lấy release manifest/provenance theo convention.
3. Xác minh chữ ký/nguồn nếu policy yêu cầu.
4. Tải artifact và SBOM theo path/URI trong manifest.
5. Tính hash của cả hai.
6. So sánh hash với manifest đã được xác thực.
7. Xác minh subject/version/commit/build ID khớp.
8. Đưa SBOM vào công cụ inventory/vulnerability/license phù hợp.

Một URL tải được không tự chứng minh quan hệ. Nếu consumer nhận artifact version 2.7.1 nhưng manifest mô tả digest/version khác, phải dừng dùng bundle và điều tra.

### 9.1. Cấp quyền đọc riêng cho SBOM

Tổ chức có thể muốn SBOM chỉ truy cập bởi security/auditor, trong khi binary được phép tải rộng hơn. Khi đó cân nhắc:
- Repository/path riêng cho SBOM.
- Role read riêng.
- Giữ manifest ở vị trí có thể truy cập để consumer biết nơi lấy SBOM.
- Đánh giá xem SBOM có chứa thông tin nội bộ nhạy cảm như tên package private, đường dẫn build hoặc hostname không.

Nếu SBOM cần truy cập cùng mức với artifact, dùng cùng ACL hoặc convention path phù hợp. Không vô tình publish SBOM nội bộ lên repository public.

## 10. SBOM cho các format phổ biến

### 10.1. Maven

Maven artifact được định danh bằng groupId, artifactId, version, classifier và packaging. Có thể lưu SBOM như companion artifact theo convention (classifier hoặc coordinate riêng) hoặc Raw sidecar. Đảm bảo manifest liên hệ SBOM với:
- GAV của artifact.
- Classifier/extension nếu có.
- SHA-256 artifact.
- Source commit/build ID.

Không giả định mọi Maven client tự tải classifier SBOM khi dependency được resolve. Consumer phải yêu cầu artifact phụ hoặc dùng release manifest.

### 10.2. npm và NuGet

Với npm/NuGet, có thể lưu SBOM như Raw sidecar hoặc package phụ theo convention. Package lockfile xác định dependency graph; SBOM nên được tạo từ đúng lockfile/restore result và gắn với package version cùng hash. Nếu tarball/package bytes đã publish, không sửa nội dung cùng version để nhúng thêm SBOM.

### 10.3. Docker/OCI image

Với image, subject nên là digest manifest hoặc image index. Tag có thể thay đổi; SBOM liên kết chỉ với tag có nguy cơ trỏ sang image khác sau retag.

Nếu dùng OCI artifact/referrers, xác minh Nexus version, registry behavior và client support. Nếu chưa xác nhận, lưu SBOM theo Raw sidecar hoặc repository convention và ghi image digest rõ trong manifest.

### 10.4. Raw

Raw path tiện lưu artifact và SBOM cạnh nhau, nhưng quan hệ là do path/manifest convention định nghĩa. Consumer cần kiểm manifest/hash. Raw repository không tự validate CycloneDX/SPDX.

## 11. Chữ ký, provenance và xác thực SBOM

Khi yêu cầu bảo đảm nguồn gốc, có thể ký SBOM hoặc release manifest, hoặc tạo provenance/attestation tham chiếu subject digest. Cần phân biệt:
- Hash phát hiện byte khác giá trị kỳ vọng.
- Chữ ký xác minh nội dung được ký bởi identity có public key/certificate phù hợp.
- Provenance mô tả nguồn, builder, quy trình và subject.
- SBOM mô tả component/dependency.

Các cơ chế này bổ sung cho nhau. Không coi việc file SBOM nằm trong Nexus là chữ ký hoặc chứng thực. Nexus Repository chủ yếu lưu/phân phối; việc xác minh chữ ký/provenance do client, admission/security tooling hoặc policy workflow đảm nhiệm nếu không có tính năng tích hợp được xác nhận.

Không lưu private signing key trong Nexus Raw repository. Quản lý key/identity trong hệ thống ký và secret manager riêng.

## 12. Retention, cleanup và tính bất biến

SBOM cần được giữ cùng vòng đời artifact mà nó mô tả. Nếu artifact vẫn được sử dụng nhưng SBOM bị cleanup, khả năng điều tra CVE/audit sẽ suy giảm. Nếu SBOM còn nhưng artifact đã bị thay/xóa, cần biết subject đó có còn được triển khai hay không.

Retention policy nên xét:
- Release version còn được deploy hoặc khách hàng dùng.
- Yêu cầu audit/legal/compliance.
- Thời hạn giữ SBOM, provenance, signature và release manifest.
- Quy định xóa package tạm/dev.
- Quan hệ giữa nhiều platform artifact và SBOM tương ứng.
- Backup/restore của repository chứa cả artifact và SBOM.

Dùng versioned path và deployment policy phù hợp để tránh ghi đè. Không sửa SBOM của một release cũ tại cùng path mà không phát hành revision/record mới và audit thay đổi. Nếu phát hiện SBOM sai, giữ lại bằng chứng, tạo SBOM thay thế có quan hệ và lý do rõ, không âm thầm thay file.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Artifact có trong Nexus nhưng thiếu SBOM | Pipeline upload thiếu bước hoặc SBOM generation fail | Kiểm build logs, required artifacts và release gate |
| SBOM upload thành công nhưng manifest không tìm thấy | Path/name sai hoặc manifest chưa upload | Kiểm path, URL và bundle completion |
| SBOM không khớp binary | SBOM tạo từ commit/image khác | So source commit, build ID, artifact hash/digest |
| Hash SBOM mismatch sau download | File bị thay hoặc upload/download lỗi | Dừng consume, lưu bằng chứng, kiểm publisher/URL |
| SBOM parse/schema fail | Tool/schema version không tương thích hoặc output lỗi | Validate bằng validator đúng spec version |
| Package manager không tự tải SBOM | SBOM là companion file ngoài package metadata | Dùng manifest/path convention hoặc client step riêng |
| OCI referrer không resolve | Nexus/client/version không hỗ trợ workflow | Xác minh version/support; dùng sidecar fallback |
| Consumer không đọc được SBOM | ACL khác artifact hoặc sai repository | Kiểm role, read privilege và path |
| SBOM lộ package nội bộ | Publish sai visibility hoặc SBOM có metadata nhạy cảm | Thu hồi quyền/public exposure theo quy trình, đánh giá dữ liệu |
| Cleanup xóa SBOM sớm | Retention chỉ áp dụng theo path/tag chưa liên kết | Đồng bộ retention, archive theo release và kiểm tham chiếu |
| SBOM tồn tại nhưng không rõ artifact | Thiếu subject digest/coordinates | Bổ sung release manifest/provenance có thể xác minh |
| Nhiều SBOM cho một version | Một artifact có nhiều build/platform/source | Phân biệt subject, digest, build ID và SBOM type |

Runbook:
1. Ghi artifact coordinate/path/digest và SBOM URL.
2. Thu thập source commit, build ID, builder và tool version.
3. Kiểm tra Nexus repository, path, timestamp và upload status.
4. Tải artifact, SBOM và release manifest vào thư mục tạm.
5. Tính lại hash của từng file.
6. Kiểm subject/version/digest trong SBOM/manifest.
7. Validate schema bằng tool đúng format/version.
8. Kiểm ACL, retention, role và log.
9. Nếu sai liên kết hoặc hash, dừng promote/deploy và giữ bằng chứng.
10. Phát hành SBOM/manifest sửa theo revision có audit và chạy lại consumer test.

## 14. Tình huống thực hành

**Tình huống A.** Binary đã publish nhưng SBOM generator bị lỗi.

**Đáp án:** Release gate cần đánh giá SBOM có bắt buộc không. Nếu policy yêu cầu, không công bố release complete hoặc deploy; sửa bước generation, tạo SBOM từ đúng build và upload cùng manifest.

**Tình huống B.** SBOM cùng path/version nhưng hash không khớp binary đang tải.

**Đáp án:** Không tiếp tục dùng SBOM. So artifact hash, commit/build ID và manifest; kiểm tag/path mutable, publisher và upload history. Tạo SBOM gắn đúng subject digest.

**Tình huống C.** Một image tag stable được trỏ sang digest mới, nhưng SBOM cũ vẫn ở cạnh tag.

**Đáp án:** Quan hệ dựa trên tag là không đủ. Dùng manifest digest/image index làm subject identity; tạo hoặc resolve SBOM đúng digest mới và lưu record mới.

**Tình huống D.** Maven package manager restore được JAR nhưng không lấy SBOM classifier.

**Đáp án:** Kiểm classifier/coordinate và convention publish. Maven client không tự hiểu mọi SBOM; tạo bước lấy companion artifact hoặc dùng manifest sidecar.

**Tình huống E.** SBOM private được lưu ở Raw nhưng developer không đọc được.

**Đáp án:** Kiểm read privilege cho repository/path và chính sách visibility. Quyết định liệu SBOM có cùng ACL với binary hay chỉ security/auditor được đọc; cập nhật role có kiểm soát.

**Tình huống F.** SBOM hợp lệ schema nhưng thiếu package hệ điều hành trong image.

**Đáp án:** Schema validation không chứng minh completeness. Xem nguồn tạo SBOM, scanner mode, image filesystem/platform và tool version; chọn công cụ/phương pháp phù hợp với policy.

**Tình huống G.** Cleanup xóa SBOM trước khi artifact hết retention.

**Đáp án:** Đồng bộ retention giữa artifact, SBOM, manifest và provenance; kiểm selector/cleanup criteria và thử trên sandbox. Archive release evidence theo yêu cầu audit.

## 15. Checklist nghiệm thu SBOM cùng artifact

- [ ] Xác định SBOM là CycloneDX/SPDX, spec version và công cụ tạo.
- [ ] SBOM được sinh từ đúng source/lockfile hoặc binary/image cần mô tả.
- [ ] Ghi artifact coordinates/path hoặc OCI digest làm subject.
- [ ] Ghi source commit, build ID, builder identity và timestamp.
- [ ] Tính hash riêng cho artifact và SBOM.
- [ ] Manifest liên kết path/coordinates với expected hash.
- [ ] SBOM parse/validate theo schema đúng version.
- [ ] Có kiểm tra completeness/policy phù hợp, không chỉ schema.
- [ ] Chọn Raw sidecar, companion artifact, repository riêng hoặc OCI reference sau khi xác minh support.
- [ ] Không giả định Nexus tự generate/validate/verify SBOM.
- [ ] Upload vào repository có quyền/visibility phù hợp.
- [ ] Tải lại từ endpoint consumer và verify hash/subject.
- [ ] SBOM và artifact có retention/backup tương thích.
- [ ] Chữ ký/provenance được quản lý và xác minh bởi workflow phù hợp nếu policy yêu cầu.
- [ ] CI chặn publish/promote khi SBOM bắt buộc bị thiếu hoặc không khớp.
- [ ] Có runbook cho missing SBOM, digest mismatch, schema error và cleanup.

## 16. Kết luận

SBOM chỉ hữu ích khi có thể xác định nó mô tả chính xác artifact nào. Hãy gắn SBOM với package coordinates hoặc image digest, source commit, build ID và checksum; lưu file cạnh artifact bằng Raw sidecar hoặc convention phù hợp, hoặc dùng cơ chế liên kết OCI chỉ sau khi xác minh Nexus/client hỗ trợ.

Nexus Repository lưu trữ và phân phối artifact/SBOM theo repository, path và quyền truy cập. Công cụ build tạo SBOM; validator kiểm tra schema; pipeline xác minh subject/hash; signer/provenance cung cấp bằng chứng nguồn gốc nếu cần. Khi release manifest, ACL, retention và CI gate được quản lý cùng nhau, đội vận hành có thể truy xuất SBOM đáng tin cậy khi phát hành, điều tra lỗ hổng và kiểm toán chuỗi cung ứng.


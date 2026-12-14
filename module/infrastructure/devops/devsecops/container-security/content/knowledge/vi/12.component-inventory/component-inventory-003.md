# Định dạng SPDX, CycloneDX và khả năng trao đổi dữ liệu

## Mục tiêu học tập và bối cảnh

Trong chương **Kiểm kê thành phần** thuộc module `DEVSECOPS_CONTAINER_SECURITY`, bài học này giới thiệu hai hệ định dạng được dùng rộng rãi để tạo và trao đổi **Software Bill of Materials (SBOM)**: **SPDX** (*Software Package Data Exchange*) và **CycloneDX**. Một SBOM giúp mô tả các thành phần phần mềm tạo nên một artefact cụ thể, chẳng hạn container image, cùng các định danh, phiên bản, quan hệ phụ thuộc, giấy phép và thông tin tạo lập. Vấn đề thực tế không dừng ở việc xuất được một file JSON: bên nhận cần **đọc đúng phiên bản định dạng, đối chiếu đúng image digest, hiểu phạm vi kiểm kê, tái dựng quan hệ phụ thuộc và nhận biết thông tin bị mất khi chuyển đổi**.

Đây là một mắt xích trong toàn bộ hành trình **thiết kế và build image → kiểm kê thành phần → quét lỗ hổng, SBOM và provenance → bảo vệ registry → giới hạn đặc quyền Linux và secrets → chính sách Pod/Kubernetes → giám sát runtime, ứng phó sự cố**. SBOM tốt hỗ trợ trả lời *“Phiên bản nào của thư viện hoặc gói hệ điều hành xuất hiện trong image digest đang chạy?”* và *“Khi có advisory, image/Pod nào cần rà soát?”*. Nhưng nó không tự chứng minh image an toàn, dependency được sử dụng tại runtime hoặc một CVE có thể khai thác được.

Sau khi học, người học có thể:

1. Phân biệt **SBOM, inventory, vulnerability report, VEX, provenance và chữ ký artefact**; xác định artefact/đối tượng đang được mô tả.
2. Đọc cấu trúc **SPDX 2.3 JSON** và **CycloneDX 1.6 JSON** từ ví dụ có thành phần phần mềm và dependency graph; nhận diện các phiên bản mới như **SPDX 3.x** và **CycloneDX 1.7** mà không trộn schema.
3. Dùng **SPDXID, `bom-ref`, PURL, CPE, version, checksum và OCI digest** đúng vai trò; hiểu định danh nội bộ SBOM khác định danh gói/phần mềm ngoài thực tế.
4. So sánh metadata, quan hệ `DESCRIBES`/`DEPENDS_ON`, licensing, provenance, services/vulnerabilities/compositions và mức độ bao phủ giữa hai hệ.
5. Đánh giá **độ mất thông tin khi đổi định dạng**, giải quyết khác biệt về ngữ nghĩa, bản phát hành schema và các trường mở rộng.
6. Thiết kế luồng **tạo → kiểm tra → đối chiếu → phát hành → ký/gắn với image digest → nhập vào scanner/SBOM platform** cho Docker/Kubernetes/CI.
7. Làm bài thực hành kiểm kê image ở các kiến trúc khác nhau, so khớp bản ghi, kiểm tra dependency, license và xử lý việc scanner bỏ sót thành phần.

> **Điểm cần nhớ:** **Có file `sbom.json` chưa đủ để trao đổi dữ liệu tin cậy.** Cần xác định *định dạng và phiên bản*, *image digest/kiến trúc được mô tả*, *ai/điều gì sinh dữ liệu*, *bộ thành phần và quan hệ nào đã được quan sát*, *trường nào còn không biết*, và *bằng chứng nào chứng minh file đi đúng cùng artefact*. SBOM là **bản kê khai tại một thời điểm và phạm vi cụ thể**, không phải chứng chỉ “không có lỗ hổng”.

## 1. Bài toán trao đổi dữ liệu thành phần trong container supply chain

### 1.1. Một image, nhiều bên cần sử dụng thông tin

Giả sử CI build `registry.example.com/finance/invoice-api` từ base image Linux, thêm Python runtime và các packages từ `requirements.lock`. Những người sau cần cùng một dữ liệu nhưng có mục tiêu khác nhau:

| Bên sử dụng | Câu hỏi chính | Những trường hữu ích trong SBOM |
| --- | --- | --- |
| **Developer/AppSec** | Thư viện trực tiếp/gián tiếp nào đang đóng gói? | Tên, version, ecosystem, PURL, dependency graph, nguồn scan |
| **SRE/Platform** | Workload/namespace nào dùng artefact bị ảnh hưởng? | OCI image digest, architecture, workload deployment reference |
| **Vulnerability management** | Advisory mới có liên quan component/version nào? | PURL/CPE, package origin, qualifiers, checksum và trạng thái phân tích bổ sung |
| **License/compliance** | Giấy phép nào cần rà soát? | Declared/concluded license, SPDX license expression, copyright notice |
| **Registry/release** | BOM có đi cùng chính image được phát hành? | Image subject digest, generator, timestamp, signature/attestation link |
| **Incident response** | Cần tìm mọi workload có package bị ảnh hưởng? | Component identity, asset mapping, SBOM snapshot/version, change history |
| **Đối tác/SBOM consumer** | Có đọc/import đúng dữ liệu mà supplier gửi không? | Format/schema version, mapping contract, identifier quality, completeness |

Mỗi bên có thể dùng công cụ khác nhau. Một công cụ xuất SPDX, công cụ khác chỉ nhập CycloneDX, hệ thống thứ ba cần PURL và graph. Vì thế **interoperability** nghĩa là trao đổi thông tin **không làm sai hoặc âm thầm mất các thuộc tính thiết yếu**, chứ không chỉ đổi tên file từ `.spdx.json` sang `.cdx.json`.

### 1.2. Đối tượng mà SBOM thực sự mô tả (*subject*)

Một SBOM có thể mô tả **source repository**, **build artefact**, **container image**, **image index đa kiến trúc**, **runtime filesystem snapshot** hoặc **dịch vụ đang triển khai**. Chúng không đồng nhất:

- SBOM từ `requirements.lock` có thể thấy dependency **dự định** nhưng thiếu packages OS/base image, file đã được vendored hoặc binary cài thủ công.
- SBOM từ **final image** có thể thấy package/files trong các lớp image, nhưng không nhất thiết biết lý do một package có mặt hoặc bản nào được tải động khi chạy.
- SBOM lấy từ **running Pod** có thể phản ánh volume/binary được thêm tại runtime, nhưng phụ thuộc quyền/chức năng scanner và **không đồng nghĩa** với metadata image từ registry.
- **Multi-architecture image index** trỏ đến nhiều platform-specific manifests; một image `linux/amd64` có thể khác `linux/arm64` về packages, version, binary và native libraries. Cần xác định SBOM cấp index, cấp platform image, hoặc cả hai.

Phải ghi **subject + digest + platform + build context/scope + thời điểm** để kết quả không được áp vào nhầm image. **Tag chỉ là nhãn có thể thay đổi**; `image:latest` không là bằng chứng đủ để gắn một SBOM với các Pod đang chạy.

### 1.3. Phân biệt các artefacts liên quan

| Artefact | Nội dung | Không tự chứng minh |
| --- | --- | --- |
| **SBOM** | Thành phần, định danh, dependency, metadata và một số thuộc tính bổ sung | Không có CVE, đã ký chính hãng, ứng dụng không khai thác được |
| **Vulnerability scan report** | Findings/threat intelligence tại thời điểm scan, mapping CVE/GHSA tới component | Full inventory hoặc tính khai thác được trong runtime |
| **VEX** (*Vulnerability Exploitability eXchange*) | Khẳng định trạng thái ảnh hưởng/khả năng khai thác với lý do và phạm vi | Chỉ vì không thấy CVE trong SBOM thì không bị ảnh hưởng |
| **SLSA/in-toto provenance/attestation** | Thông tin build, builder, nguồn vào, subject và bằng chứng chuỗi cung ứng tùy loại | Thành phần nào bên trong nếu không có SBOM tương ứng |
| **Chữ ký image/SBOM** | Bằng chứng tính toàn vẹn/danh tính người ký theo trust policy | Nội dung đã đầy đủ/chính xác hoặc không có package độc hại |
| **Registry/cluster inventory** | Artefact và deployment đang được lưu/chạy | Full transitive dependency graph trong image |

SBOM có thể chứa một số metadata vulnerability/VEX theo đặc tả và profile, nhưng **không tự chuyển mọi SBOM thành kết luận lỗ hổng**. Khi trao đổi thông tin, phải biết bên nhận kỳ vọng **SBOM thuần inventory** hay **SBOM kèm báo cáo bảo mật mở rộng**.

```mermaid
flowchart LR
    CODE[Source + lockfiles] --> BUILD[CI builder]
    BASE[Base image digest] --> BUILD
    BUILD --> IMG[Final OCI image digest]
    IMG --> SCAN[Scanner/generator SBOM]
    SCAN --> SPDX[SPDX JSON]
    SCAN --> CDX[CycloneDX JSON]
    SPDX --> VALID[Schema + semantic + subject validation]
    CDX --> VALID
    VALID --> SIGN[Attestation/signature + OCI subject binding]
    SIGN --> REG[Registry / artifact repository]
    REG --> VM[Vulnerability + license + dependency consumers]
    REG --> K8S[Pod deployment mapping by digest]
    K8S --> IR[Monitoring / advisory / incident response]
```

Một generator có thể sinh trực tiếp hai định dạng hoặc qua bước convert. **Hai đầu ra không mặc định tương đương**, vì generator, schema version và mapping logic có thể khác nhau. Dữ liệu đối chiếu phải dựa trên **cùng image digest và cùng bộ tiêu chí coverage**, không chỉ so số dòng JSON.

## 2. Tổng quan SPDX và CycloneDX: hai chuẩn, nhiều phiên bản

### 2.1. SPDX tập trung gì?

**SPDX** là tiêu chuẩn mở biểu diễn thông tin package/software, license, bản quyền, quan hệ, nguồn gốc và dữ liệu chuỗi cung ứng. Trong các hệ thống đã triển khai lâu năm, **SPDX 2.3** thường xuất dưới **JSON, YAML, Tag/Value và các serialization được hỗ trợ theo phiên bản**. SPDX phiên bản **3.x** mở rộng thành mô hình có các **profiles và đối tượng/relationships** mới; mô hình/serialization của SPDX 3.x không thể coi là cùng schema với SPDX 2.3 JSON chỉ vì file đều có đuôi `.json`.

Với container SBOM cơ bản, người học cần nhận diện trong SPDX 2.3: `spdxVersion`, `dataLicense`, `SPDXID`, `name`, `documentNamespace`, `creationInfo`, `packages`, `files`, `relationships`, `externalRefs`, `licenseDeclared` và `licenseConcluded`.

### 2.2. CycloneDX tập trung gì?

**CycloneDX** là hệ định dạng Bill of Materials có khả năng biểu diễn **software components, dependency graph, services, vulnerability/VEX-related data, compositions, metadata** và nhiều kiểu thông tin supply chain khác tùy phiên bản. File CycloneDX JSON có `bomFormat: "CycloneDX"` và `specVersion` rõ ràng. Trong tài liệu này, ví dụ cấu trúc được ghim ở **CycloneDX 1.6 JSON** để dễ áp dụng với toolchain đã triển khai; cần xác minh khi xuất/nhập phiên bản mới như **CycloneDX 1.7**.

Theo trang đặc tả CycloneDX tại thời điểm biên soạn bài, **1.7** là phiên bản hiện hành (phát hành 21/10/2025). Tránh suy đoán rằng tool đã hỗ trợ mọi trường 1.7 chỉ vì có thể parse CycloneDX 1.6. Version compatibility phải được kiểm chứng trên chính generator, validator, importer và downstream system.

### 2.3. Bảng so sánh nhanh

| Trục so sánh | SPDX 2.3 / hệ SPDX 3.x | CycloneDX 1.6 / 1.7 | Ý nghĩa khi trao đổi |
| --- | --- | --- | --- |
| **Định dạng và version** | SPDX 2.3 JSON dùng `spdxVersion`; SPDX 3.x có data model/serializations khác | `bomFormat`, `specVersion` trong JSON; schema theo từng version | Không rename file để chuyển version/format |
| **Định danh phần tử nội bộ** | `SPDXID` duy nhất trong document, kèm document namespace | `bom-ref` duy nhất trong BOM, có `serialNumber` cho BOM khi khai | Map IDs phải bảo toàn mọi tham chiếu |
| **Package/component** | `packages`, `files`, snippets, relationships | `metadata.component`, `components`, `services`, `dependencies` | Xác định đối tượng root, gói nào thuộc image |
| **Graph** | `relationships` như `DESCRIBES`, `DEPENDS_ON`, `CONTAINS` | `dependencies` dùng `ref`/`dependsOn` và mô hình compositions khác | Không làm mất direct/transitive edges |
| **Giấy phép** | `licenseDeclared`, `licenseConcluded`, SPDX license expressions | `licenses` với SPDX IDs/expressions và dữ liệu chi tiết tùy version | Phân biệt declared, concluded và unknown |
| **Định danh bên ngoài** | `externalRefs` như PURL/CPE | `purl`, `cpe`, các references/properties tùy component | Đối chiếu ecosystem/namespace/version/qualifiers |
| **Vulnerabilities/VEX** | Phụ thuộc phiên bản/profiles/artefact kèm theo | Có objects/capabilities phục vụ vulnerabilities/VEX theo version | Không tự map 1:1 mọi thuộc tính an ninh |
| **Điểm mạnh thường dùng** | Trao đổi metadata, licensing, relationships và provenance trong hệ SPDX | Tập trung BOM, components/dependencies, security/SaaSBOM và related data | Chọn theo yêu cầu consumer, không chọn theo tên công cụ |

**Không nên xem bảng là khả năng tuyệt đối:** Hệ SPDX 3.x hoặc CycloneDX 1.7 có trường/phân hệ không tồn tại hoặc biểu diễn khác ở ví dụ phiên bản cũ. Một connector chỉ nhận subset fields có thể làm mất dữ liệu ngay cả khi cặp định dạng về lý thuyết đều biểu diễn được thông tin.

### 2.4. Version support cần đóng thành hợp đồng

Một producer gửi `CycloneDX 1.7 JSON` nhưng importer chỉ nhận 1.5 có thể bị từ chối, hoặc nguy hiểm hơn: importer đọc được component list nhưng **im lặng bỏ field mở rộng**. Tương tự, parser SPDX 2.3 không thể đọc mô hình JSON-LD SPDX 3.x bằng cách đổi tên root keys.

Với mỗi bên trao đổi cần thống nhất: **format + schema version + serialization + supported fields/profiles + policy khi gặp unknown fields + phương thức validation + mức mất dữ liệu chấp nhận được + cách báo lỗi**. Nếu một consumer cần license expressions, component PURLs, graph và image digest thì không được chấp nhận bản convert làm mất graph chỉ vì JSON hợp lệ.

## 3. Định danh: component nào, từ đâu, phiên bản nào?

### 3.1. Tên package không phải định danh đủ

Một cái tên như `requests`, `openssl`, `libssl`, `node`, `python` hoặc `log4j` **không đủ** để kết luận package nào đang tồn tại. Cần xác định **ecosystem, package namespace, version, distribution/repository, architecture và source** tùy loại. Các công cụ ghép CVE chỉ theo chuỗi tên có thể tạo false positive hoặc bỏ sót bản vá backport của distribution.

| Trường/khái niệm | Ví dụ minh họa | Cách dùng | Hạn chế |
| --- | --- | --- | --- |
| **Name** | `example-core` | Tên để con người đọc | Trùng giữa nhiều registry/ecosystem |
| **Version** | `1.2.3` | Khoanh vùng phiên bản | Có thể thiếu distro revision/epoch/build metadata |
| **PURL** (*Package URL*) | `pkg:pypi/example-core@1.2.3` | Định danh ecosystem/package/version có cấu trúc | Không phải bằng chứng package đã thực sự được cài; qualifiers có thể quan trọng |
| **CPE** | CPE 2.3 URI do nguồn đáng tin cung cấp | Hỗ trợ tra cứu sản phẩm/vulnerability theo CPE | Matching sai nếu ánh xạ gói distro với sản phẩm upstream một cách máy móc |
| **Checksum** | SHA-256 của blob cụ thể | Đối chiếu bytes của artefact/file đã hash | Hash của package archive khác hash image manifest hoặc layer |
| **OCI image digest** | `sha256:<64-hex-digits>` của OCI manifest | Pin một image artefact bất biến theo content-addressing | Không suy ra packages trong image nếu chưa scan; index digest khác manifest digest |
| **SBOM element ID** | `SPDXRef-Package-A` hoặc `pkg:pypi/example-core@1.2.3` dùng làm `bom-ref` | Link các quan hệ **trong một document** | ID nội bộ không tự là định danh toàn cục cho mọi SBOM |

**Không được đánh tráo các checksum:** checksum package archive, checksum file `/usr/bin/app`, digest OCI layer, digest image manifest và digest của chính SBOM là **những byte streams khác nhau**. Một ứng dụng có thể cài cùng package version bằng nhiều cách khác nhau; checksum khác không đồng nghĩa tự động là mã độc, nhưng cần hiểu artefact nào được hash.

### 3.2. PURL có ngữ nghĩa ecosystem

PURL tổng quát có dạng:

```text
pkg:<type>/<namespace>/<name>@<version>?<qualifiers>#<subpath>
```

Các phần namespace, version, qualifiers và subpath có thể **tùy chọn hoặc cần thiết theo type**. Dưới đây là các **định danh giả định**, không khẳng định gói có thật hoặc đã được scan:

```text
pkg:pypi/example-core@1.2.3
pkg:npm/%40example/utils@4.5.6
pkg:maven/org.example/demo-core@2.0.0
pkg:deb/debian/example-package@1.2.3-1?arch=amd64&distro=debian-12
```

`%40` là percent-encoding của `@` trong namespace npm. Loại Debian/Alpine/RPM package có thể cần **qualifiers** như distro, arch hoặc epoch để tránh ghép nhầm advisories; **đừng tự suy mẫu PURL OS cụ thể luôn đúng**, hãy dùng thư viện PURL/spec và generator hiểu package ecosystem. Version/qualifier/namespace normalization phải được đánh giá theo type; không so hai PURLs chỉ bằng cách lower-case toàn chuỗi hoặc bỏ qualifiers.

### 3.3. CPE hữu ích nhưng cần xác nhận mapping

**CPE** thường nhận diện **tên sản phẩm/nền tảng** cho vulnerability intelligence, còn PURL thường nhận diện **package trong ecosystem**. Một CPE upstream OpenSSL hoặc Nginx có thể không thể thay thế trực tiếp cho package `openssl` đã được distro backport. Khi scanner dùng CPE để tra CVE, hãy xem **source, version normalization và distro advisory**; không tự gán `affected=true` chỉ vì upstream version thấp hơn phiên bản vá công khai.

Nếu generator **không biết CPE**, để trống/unknown theo schema thay vì bịa một CPE. Một CPE tự dựng sai có thể nguy hiểm hơn thiếu CPE vì làm consumer ghép sai lỗ hổng. Với custom app nội bộ, PURL `pkg:generic/...` nếu phù hợp có thể giúp định danh, nhưng vẫn cần **subject digest/provenance và release identity**.

### 3.4. `SPDXID` và `bom-ref` là khóa quan hệ

- **SPDX 2.3:** mỗi phần tử có `SPDXID` theo phạm vi document. Ví dụ `SPDXRef-DOCUMENT`, `SPDXRef-Package-App`, `SPDXRef-Package-ExampleCore`. `documentNamespace` giúp phân biệt tài liệu; relationship dùng `spdxElementId` và `relatedSpdxElement` để tham chiếu.
- **CycloneDX:** mỗi component/service có thể có `bom-ref` duy nhất trong BOM. `dependencies[].ref` và `dependsOn[]` dùng các ID này. Có thể **chọn PURL làm `bom-ref`**, nhưng không bắt buộc, và không phải lúc nào một PURL đã đủ phân biệt hai instances cùng package; dùng ref riêng khi cần.

Khi chuyển đổi, **phải duy trì bảng ánh xạ ID một-một theo occurrence trong graph**. Hai thành phần có cùng `name/version` nhưng khác distro/qualifiers hoặc thuộc hai subprojects **không nên bị gộp** nếu làm mất thông tin. Nếu refs trùng, dangling hoặc dẫn sai edge, một file hợp schema vẫn **sai nghĩa**.

### 3.5. Root component và dependency closure

Một SBOM phục vụ container phải giúp xác định **artefact gốc được mô tả**:

- SPDX 2.3 có thể dùng relationship `DESCRIBES` từ document tới package/application subject và `DEPENDS_ON`/`CONTAINS` cho quan hệ.
- CycloneDX thường khai `metadata.component` làm root component (khi phù hợp) và `dependencies` theo `bom-ref` của root và các thành phần.

Nhưng **presence không bằng reachable dependency**: một gói có trong image có thể là công cụ quản trị không được app gọi, hoặc một thư viện được dùng động bởi plugin. Dependency graph còn phụ thuộc mức bằng chứng của generator. Chọn `CONTAINS` khi biểu diễn thuộc/thành phần, `DEPENDS_ON` khi có bằng chứng quan hệ phụ thuộc; không biến quan hệ **được cài cùng một image** thành quan hệ *ứng dụng gọi trực tiếp thư viện* nếu chưa xác minh.

## 4. Đọc một SBOM SPDX 2.3 JSON tối giản

### 4.1. Bối cảnh ví dụ và điều không nên suy ra

Giả sử nhóm `invoice-api` xuất một inventory cho application package `invoice-api 1.4.2` và dependency giả định `example-core 1.2.3`. Dữ liệu dưới đây **không lấy từ image thật** và **không chứa digest/giấy phép đã được xác minh**. Mục tiêu là hiểu **hình dạng SPDX 2.3** và edges, không dùng file ví dụ này làm release SBOM.

```json
{
  "spdxVersion": "SPDX-2.3",
  "dataLicense": "CC0-1.0",
  "SPDXID": "SPDXRef-DOCUMENT",
  "name": "invoice-api-demo-sbom",
  "documentNamespace": "https://example.com/spdxdocs/invoice-api-demo-1-4-2-0001",
  "creationInfo": {
    "creators": ["Tool: demo-sbom-generator-1.0"],
    "created": "2026-12-14T04:00:00Z"
  },
  "packages": [
    {
      "SPDXID": "SPDXRef-Package-InvoiceAPI",
      "name": "invoice-api",
      "versionInfo": "1.4.2",
      "downloadLocation": "NOASSERTION",
      "filesAnalyzed": false,
      "licenseDeclared": "NOASSERTION",
      "licenseConcluded": "NOASSERTION",
      "copyrightText": "NOASSERTION"
    },
    {
      "SPDXID": "SPDXRef-Package-ExampleCore",
      "name": "example-core",
      "versionInfo": "1.2.3",
      "downloadLocation": "NOASSERTION",
      "filesAnalyzed": false,
      "licenseDeclared": "NOASSERTION",
      "licenseConcluded": "NOASSERTION",
      "copyrightText": "NOASSERTION",
      "externalRefs": [
        {
          "referenceCategory": "PACKAGE-MANAGER",
          "referenceType": "purl",
          "referenceLocator": "pkg:pypi/example-core@1.2.3"
        }
      ]
    }
  ],
  "relationships": [
    {
      "spdxElementId": "SPDXRef-DOCUMENT",
      "relatedSpdxElement": "SPDXRef-Package-InvoiceAPI",
      "relationshipType": "DESCRIBES"
    },
    {
      "spdxElementId": "SPDXRef-Package-InvoiceAPI",
      "relatedSpdxElement": "SPDXRef-Package-ExampleCore",
      "relationshipType": "DEPENDS_ON"
    }
  ]
}
```

**Giải thích các trường chính:**

| Trường | Ý nghĩa trong ví dụ | Điểm phải làm rõ khi build thật |
| --- | --- | --- |
| `spdxVersion` | Khóa phân biệt schema SPDX 2.3 | Không nhập bằng parser SPDX 3.x như cùng cấu trúc |
| `dataLicense` | Giấy phép của **dữ liệu SPDX document**, ví dụ `CC0-1.0` | **Không phải** giấy phép của app hoặc tất cả packages |
| `SPDXID` document | ID nội bộ của document | Duy nhất theo tài liệu và phục vụ relationships |
| `documentNamespace` | Namespace URI để định danh document | Duy nhất, ổn định theo chính sách phát hành; không đặt URL placeholder ở release |
| `creationInfo` | Tool/timestamp tạo document | Tool version, nguồn scan, thời điểm gắn với build |
| `packages[]` | Thành phần được inventory | Đầy đủ tên/version, origin, supplier, checksums, licenses nếu đã biết |
| `filesAnalyzed: false` | Không khai kiểm kê nội dung file bên trong package | Không được suy rằng mọi file/layer đều được quét |
| `externalRefs[].purl` | PURL định danh package | Phải khớp ecosystem/package thực tế và version |
| `relationships` | Document **mô tả** app; app **phụ thuộc** package | Kiểm chứng type/direction, refs không dangling |

### 4.2. `NOASSERTION`, `NONE` và thiếu dữ liệu

SPDX định nghĩa các trường hợp như **`NOASSERTION`** khi người tạo không đưa ra khẳng định, và **`NONE`** khi xác nhận không có giá trị/đối tượng theo ngữ nghĩa trường tương ứng. Không được đánh đồng:

- `licenseDeclared: "NOASSERTION"` **không có nghĩa** package là mã nguồn đóng, không có license hay “được phép dùng”.
- `licenseDeclared: "NONE"` cần được dùng theo đúng định nghĩa của trường và evidence; không tự ghi NONE khi generator không tìm thấy file `LICENSE`.
- Thiếu `versionInfo` vì không nhận diện được version **khác** với bản ghi version `0` hoặc `latest`.

**Khả năng trao đổi dữ liệu đáng tin phụ thuộc biểu diễn đúng sự không chắc chắn**, không điền thông tin giả để thỏa dashboard. Nếu generator không xác định được license, cần lưu provenance/evidence và triage, không mặc định chọn `MIT` cho mọi dependency.

### 4.3. File inventory và checksum có những điều kiện riêng

Ví dụ dùng `filesAnalyzed: false` nên **không chứa file entries/verification code** của package. Nếu package thực sự được phân tích ở mức file và `filesAnalyzed: true`, quy tắc SPDX về thông tin file, package verification code/checksums và quan hệ có thể áp dụng. Tự thêm `packageVerificationCode` cho package khi không có file analysis phù hợp là **sai nghĩa** dù JSON parser có thể chỉ kiểm tra kiểu dữ liệu.

Đối với OCI image, khi đặt checksum cho image/package, xác định rõ **hash của object nào**: OCI manifest bytes, tar archive, file image export hay một package blob. Đừng chép digest của registry manifest vào `PackageChecksum` mà không xác định package được biểu diễn có chính là blob tương ứng không. Một checksum có 64 ký tự hex đúng định dạng **không chứng minh** nó hash đúng đối tượng.

### 4.4. SPDX 2.3 không đồng nghĩa SPDX 3.0

Trong SPDX 3.x, data model gồm **các đối tượng/relationships và profiles** theo cấu trúc phiên bản mới, với serialization như JSON-LD. Không lấy `packages[]` từ SPDX 2.3 rồi chỉ đổi `spdxVersion` thành `SPDX-3.0` để tạo SBOM 3.0. Khi chuyển đổi thật, cần **converter hiểu hai data models** và validator cho **đúng output version**, có báo cáo các trường/quan hệ bị loại hoặc không ánh xạ được.

## 5. Đọc một SBOM CycloneDX 1.6 JSON cùng ví dụ

### 5.1. Biểu diễn ứng dụng, component và graph

Ví dụ dưới đây biểu diễn cùng giả định **`invoice-api 1.4.2` phụ thuộc `example-core 1.2.3`**, nhưng theo CycloneDX **1.6 JSON**. Đây là **dữ liệu giả để học cú pháp**, không phải kết quả scan image thật, và không mang checksum/license đã được xác minh.

```json
{
  "bomFormat": "CycloneDX",
  "specVersion": "1.6",
  "serialNumber": "urn:uuid:3e671687-395b-41f5-a30f-a58921a69b79",
  "version": 1,
  "metadata": {
    "timestamp": "2026-12-14T04:00:00Z",
    "component": {
      "type": "application",
      "bom-ref": "app:invoice-api@1.4.2",
      "name": "invoice-api",
      "version": "1.4.2"
    }
  },
  "components": [
    {
      "type": "library",
      "bom-ref": "pkg:pypi/example-core@1.2.3",
      "name": "example-core",
      "version": "1.2.3",
      "purl": "pkg:pypi/example-core@1.2.3"
    }
  ],
  "dependencies": [
    {
      "ref": "app:invoice-api@1.4.2",
      "dependsOn": ["pkg:pypi/example-core@1.2.3"]
    }
  ]
}
```

| Trường | Mục đích | Điều cần xác minh khi dùng thật |
| --- | --- | --- |
| `bomFormat` | Nhận diện CycloneDX | Giá trị đúng `CycloneDX`; file JSON không đủ tự nhận diện |
| `specVersion` | Gắn model/schema 1.6 | Generator/importer dùng schema version tương thích |
| `serialNumber` | BOM identity theo URN UUID khi có | Mỗi BOM phát sinh nên có ID theo chính sách; khác với component digest |
| `version` cấp BOM | Phiên bản **revision của BOM** | **Không phải** phiên bản phần mềm `invoice-api` |
| `metadata.timestamp` | Thời điểm tạo | So sánh với build, scan và publish timestamps |
| `metadata.component` | Root product/application được mô tả | Phải map đúng subject/container artefact, không nhầm image tag |
| `components[]` | Danh sách thành phần | Type/name/version, PURL/CPE/hashes/license có evidence |
| `bom-ref` | Khóa nội bộ tham chiếu component | Duy nhất trong BOM, không dangling, không bị đổi khi convert |
| `dependencies[].ref` | Chủ thể của một quan hệ phụ thuộc | Ref trỏ tới root/component/service hợp lệ |
| `dependencies[].dependsOn` | Danh sách các thành phần phụ thuộc trực tiếp được ghi | Có bảo đảm chính xác hay chỉ là subset generator tìm thấy? |

**Lưu ý:** `app:invoice-api@1.4.2` chỉ là một **`bom-ref` nội bộ**, không phải PURL vì không bắt đầu bằng `pkg:`. Dùng một PURL làm `bom-ref` là có thể, nhưng cần kiểm tra **độ duy nhất theo occurrence**. Nếu hai package instance có cùng PURL nhưng thuộc hai variant khác nhau và graph phải phân biệt, chọn hai `bom-ref` khác nhau và giữ cùng PURL bên ngoài khi chính xác.

### 5.2. Một số trường CycloneDX mở rộng thường thấy

| Thành phần hoặc cấu trúc | Ý nghĩa thường gặp | Điều kiện sử dụng |
| --- | --- | --- |
| `component.type` | Loại `application`, `library`, `framework`, `container`, `operating-system`, `file`... theo schema version | Không tự coi mọi package OS là `library` |
| `licenses` | License identifiers, expressions và chi tiết theo schema | Phân biệt evidence và scanner inference, không bịa license |
| `hashes` | Checksum của một artefact cụ thể | Khai đúng thuật toán, đúng bytes/subject |
| `purl` và `cpe` | Định danh package/product bên ngoài | Chuẩn hóa để đối chiếu vulnerability intel đúng ecosystem |
| `externalReferences` | URL/metadata liên quan | Không gắn URL chứa token, query key hoặc private endpoint vô kiểm soát |
| `services` | Mô tả services và related BOM capabilities | Không đồng nhất mọi service với package trong image |
| `compositions` | Ghi nhận tính đầy đủ/khả năng tổng hợp của inventory và quan hệ tùy model | Không suy completeness chỉ vì field này có mặt |
| `vulnerabilities` | Bản ghi vulnerability/VEX-style assertions theo version và schema | Không coi mọi component trong BOM có lỗ hổng khi có một `vulnerabilities[]` |
| `properties` | Trường mở rộng dạng name/value | Consumer có thể bỏ qua nếu không biết taxonomy/schema |
| `metadata.tools` | Generator(s), version và metadata tạo BOM | Tool chain/version và năng lực scanner tạo coverage |

Trong bản xuất thực tế, **trường nào có thể được hỗ trợ phụ thuộc chính xác `specVersion`**. Đặc biệt CycloneDX 1.7 bổ sung/đổi khả năng metadata so với 1.6; muốn đưa trường mới vào BOM phải chọn **schema 1.7**, không thêm key tùy ý vào file 1.6 rồi mong parser bỏ qua.

### 5.3. Dependency graph trong CycloneDX không phải chỉ là mảng components

Giả sử image có hai package `A` và `B`. Chúng cùng nằm trong `components[]` **không đồng nghĩa** `A` phụ thuộc `B`; muốn nói `A DEPENDS_ON B` cần edge thích hợp trong `dependencies[]`. Nếu generator chỉ biết installed packages mà không dựng được graph, **không tự thêm edge** dựa vào thứ tự package, Docker layer hay sự có mặt cạnh nhau.

```mermaid
flowchart LR
    APP[invoice-api root] --> A[example-core]
    APP --> DB[database-client]
    A --> U[utility-lib]
    DB --> TLS[tls-library]
```

Ở graph trên `APP → A` là direct dependency; `APP → U` là **transitive path** qua A. Nếu file CycloneDX thiếu edge `A → U` nhưng vẫn có component `U` trong danh sách, consumer **không thể suy chắc** U được A dùng. Nếu thiếu cả U, scanner có thể bỏ sót một thành phần hoặc package chưa được đóng gói; phải xem phạm vi source/container scan.

### 5.4. `serialNumber` và `version` không thay thế OCI digest

Khi một BOM được cập nhật, CycloneDX có khả năng quản lý identity/revision của BOM qua `serialNumber` và `version`, nhưng chúng **không tự chứng minh** BOM mô tả đúng image được pull/deploy. Cần lưu **subject OCI digest và platform** qua metadata/attestation/release record hoặc cơ chế liên kết được chuẩn/tool hỗ trợ. Một SBOM đổi thời gian scan nhưng giữ nguyên image digest có thể là bản **tái phân tích cùng artefact**, không phải image mới; một image khác digest nhưng ứng dụng vẫn version `1.4.2` là artefact khác cần theo dõi riêng.

### 5.5. CycloneDX vulnerability data không làm mất vai trò VEX

CycloneDX có thể biểu diễn vulnerability-related findings và trạng thái ảnh hưởng theo schema/version, nhưng các nhận định như **affected, not affected, fixed, under investigation** cần producer/evidence, thời điểm advisory và phạm vi sản phẩm cụ thể. Một file CycloneDX chỉ có `components`/`dependencies` **không kết luận không có CVE**; một plugin không hỗ trợ `vulnerabilities` có thể bỏ hoàn toàn phần này khi chuyển đổi. Hãy lưu **SBOM gốc và VEX/vulnerability report** khi downstream cần các dữ liệu đó.

## 6. SPDX 2.3, SPDX 3.x và CycloneDX 1.7: đừng trộn schema

### 6.1. Phiên bản không chỉ là số metadata

| Tình huống | Sai lầm phổ biến | Kết quả đúng |
| --- | --- | --- |
| Đổi `"spdxVersion":"SPDX-2.3"` thành `SPDX-3.0` | Giữ nguyên `packages[]` và `relationships[]` của 2.3 | Không hợp mô hình 3.x; cần converter và validator SPDX 3.x |
| Đổi CycloneDX `specVersion` từ `1.6` sang `1.7` | Giữ key/shape mới/cũ mà không kiểm schema | Cần validate JSON theo schema mục tiêu và contract importer |
| Chỉ đổi file `.spdx.json` thành `.cdx.json` | Bỏ qua `SPDXID` vs `bom-ref`, root and graph semantics | Parse source → map objects/relationships → serialize target đúng schema |
| Importer báo “success” sau convert | Nghĩa là mất 0% thông tin | Compare important fields/edges; warning/loss manifest |
| Đưa CycloneDX vulnerabilities vào SPDX 2.3 | Gắn key lạ không thuộc model để giữ thông tin | Chọn khả năng/profile/sidecar artefact thích hợp, không phá schema |

### 6.2. SPDX 3.x dùng model/profiles khác

SPDX 3.x có data model RDF-based với các **profiles** và serialization như JSON-LD; các đối tượng phần mềm, licensing, security và mối quan hệ được mô hình hóa theo quy tắc phiên bản mới. Khi trao đổi SPDX 3.x, producer và consumer phải thống nhất **version, serialization và profiles** mà cả hai hỗ trợ, thay vì suy một parser SPDX 2.3 là đủ.

**Phạm vi bài học:** code examples được cố ý pin **SPDX 2.3 JSON** và **CycloneDX 1.6 JSON**. Cần tra spec/version chính thức trước khi triển khai 3.x/1.7; không tái sử dụng code sample khác schema mà không validate. Việc chọn 2.3/1.6 cho ví dụ **không phải khuyến nghị bỏ qua bản mới**; đó là cách dạy một baseline có thể đọc hiểu, đối chiếu rõ và test được.

### 6.3. Kiểm tra compatibility matrix trước khi nâng format

Lập bảng theo thực tế toolchain của tổ chức:

| Giai đoạn | Tool và version | Input format/version | Output format/version | Các trường cần bảo toàn | Kết quả test |
| --- | --- | --- | --- | --- | --- |
| Container scanner | `SBOM_GENERATOR@PINNED` | OCI image digest | SPDX 2.3 JSON | OS + application packages, PURL, license, refs | `NOT_TESTED` |
| Converter | `CONVERTER@PINNED` | SPDX 2.3 JSON | CycloneDX 1.6 JSON | package identity, relationships, metadata | `NOT_TESTED` |
| Schema validator | `VALIDATOR@PINNED` | CycloneDX 1.6 JSON | Validation report | syntax, schema, refs | `NOT_TESTED` |
| Vulnerability platform | `CONSUMER@PINNED` | CycloneDX 1.6 | Findings | PURL/CPE version, packages, relationship | `NOT_TESTED` |
| Registry/attestation | `PUBLISHER@PINNED` | BOM + OCI digest | Attached artefact | subject binding, signature, traceability | `NOT_TESTED` |

Không chọn `PASS` nếu tool chỉ nhận file rồi trả HTTP 200. Test bằng **known fixture** có ít nhất một package OS, một thư viện application, một dependency edge, một license expression và một unknown field; đối chiếu kết quả có cấu trúc.

## 7. Bảng ánh xạ SPDX ↔ CycloneDX khi chuyển đổi SBOM

### 7.1. Mapping cơ bản và nguy cơ mất ngữ nghĩa

| Thông tin mong muốn | SPDX 2.3 JSON | CycloneDX 1.6 JSON | Vấn đề ánh xạ cần kiểm tra |
| --- | --- | --- | --- |
| Format/schema | `spdxVersion` | `bomFormat` + `specVersion` | Không cùng model; phải parse theo source schema |
| Document/BOM identity | `documentNamespace`, document `SPDXID` | `serialNumber`, BOM `version` | Không có phép đổi số/URI 1:1 mặc định |
| Generator/timestamp | `creationInfo.creators/created` | `metadata.tools/timestamp` | Tool form/version khác; giữ provenance của converter lẫn original |
| Root component | Document relationship `DESCRIBES` | `metadata.component` hoặc root refs theo profile | Không nhầm root với một dependency bất kỳ |
| Package | `packages[]` | `components[]` | Type/application/library/OS không suy chắc chỉ từ name |
| Name/version | `name` / `versionInfo` | `name` / `version` | Normalize theo ecosystem, không bỏ distro revision |
| PURL | `externalRefs[].referenceType = purl` | `purl` | PURL không luôn có; mỗi package có thể có nhiều refs |
| CPE | External reference CPE theo category/type | `cpe` | Không tự bịa một CPE từ name/version |
| Element ID | `SPDXID` | `bom-ref` | Preserve mapping và uniqueness theo từng BOM |
| Dependency | `relationshipType: DEPENDS_ON` | `dependencies[].dependsOn` | **Chiều edge**, direct/transitive và refs hợp lệ |
| Contains | `relationshipType: CONTAINS` | Component/assembly/relationship model phù hợp | Không coi `CONTAINS` luôn bằng `DEPENDS_ON` |
| License | `licenseDeclared`, `licenseConcluded`, SPDX expression | `licenses` và các metadata tùy version | Có thể mất **declared vs concluded**; cần báo loss |
| File-level evidence | `files`, file checksums, relationships | Component/file refs, hashes, extensions khi thích hợp | Không bảo đảm file tree mapping 1:1 |
| Package checksum | `checksums[].algorithm/checksumValue` | `hashes[].alg/content` | Phải xác định **cùng blob**, map algorithm names chính xác |
| Unknown/none | `NOASSERTION`, `NONE` theo field | Field absence/unknown/properties theo model | Không biến unknown thành false, empty hoặc permission granted |
| VEX/vulnerability extension | Phụ thuộc SPDX version/profiles và artefacts kèm | `vulnerabilities`/related fields theo schema | Không chắc convert giữ status/justification |
| Completeness | Các nhận định/metadata và quy tắc producer theo use case | `compositions` và related fields khi khai | Thiếu field **không tương đương complete** |

Mapping này là **khái niệm** để thiết kế converter, không phải danh sách mọi trường hợp lệ. Khi một tính chất của nguồn **không có vị trí tương đương** ở đích, lựa chọn an toàn là giữ **original BOM**, lưu mapping/loss report và sidecar metadata/attestation được quản trị, không âm thầm bỏ rồi quảng bá hai file tương đương.

### 7.2. Ánh xạ ID và graph cần giữ nguyên cấu trúc

Trong ví dụ hai chuẩn:

```text
SPDX 2.3:
  SPDXRef-DOCUMENT DESCRIBES SPDXRef-Package-InvoiceAPI
  SPDXRef-Package-InvoiceAPI DEPENDS_ON SPDXRef-Package-ExampleCore

CycloneDX 1.6:
  metadata.component.bom-ref = app:invoice-api@1.4.2
  dependencies[ref=app:invoice-api@1.4.2].dependsOn
       = [pkg:pypi/example-core@1.2.3]

Local ID mapping:
  SPDXRef-Package-InvoiceAPI  <-> app:invoice-api@1.4.2
  SPDXRef-Package-ExampleCore <-> pkg:pypi/example-core@1.2.3
```

Khi chuyển từ SPDX 2.3 sang CycloneDX, một converter phải tạo **mapping table có thể kiểm tra**. `SPDXRef-DOCUMENT` thường không chuyển thành một component library; nó mô tả document. Root `DESCRIBES` và graph phải được bảo toàn theo **ý nghĩa**. Khi chuyển ngược lại, `metadata.component` cần được biến thành package/root object phù hợp cùng relationship `DESCRIBES`; không chỉ đưa nó vào mảng `packages[]` mà bỏ root relationship.

### 7.3. `DEPENDS_ON`, `CONTAINS` và `GENERATED_FROM` không đồng nghĩa

| Quan hệ | Ví dụ | Phân biệt |
| --- | --- | --- |
| **DEPENDS_ON** | `invoice-api` cần `example-core` để build/chạy theo bằng chứng | Mô tả dependency, trực tiếp hay gián tiếp tùy edge |
| **CONTAINS** | Image package chứa một số files/packages | Mô tả thuộc/chứa, không đủ chứng minh code thực thi chúng |
| **GENERATED_FROM** | Binary được sinh từ source/build input | Provenance/build-related relationship, không phải runtime dependency |
| **DESCRIBES** | Document mô tả artefact gốc | Xác định subject, không phải chỉ là edge phụ thuộc |

Nếu converter đổi mọi relationship SPDX thành `dependencies` CycloneDX, consumer có thể kết luận một runtime app “phụ thuộc” vào compiler chỉ vì compiler xuất hiện trong build context hoặc source build chain. **Đây là lỗi ngữ nghĩa có thể gây sai vulnerability impact assessment và license obligations**.

### 7.4. Không gộp package theo `(name, version)` một cách mù quáng

Hai OS packages có thể cùng tên/version upstream nhưng khác **distro revision, architecture hoặc origin repository**. Khi chuyển đổi:

1. So khớp bằng **ecosystem + đầy đủ package coordinate** (PURL/qualifiers/CPE khi có), không chỉ `(name,version)`.
2. Giữ **occurrence identity** của từng phần tử khi graph cần phân biệt.
3. Nếu thiếu version/origin, giữ `UNKNOWN/NOASSERTION` đúng model và làm confidence thấp; **không** áp version của package trùng tên trong lockfile khác.
4. Không dùng hash không rõ blob để gộp hai components.
5. Kiểm tra **direct dependency graph** và số nodes/edges, không chỉ tổng số unique names.

Ví dụ một package `libcrypto` từ Debian có thể chứa bản vá backport mà version upstream không phản ánh. Cách gộp nhầm với package generic upstream không chỉ gây false positive; có thể che advisory đặc thù của distribution. Vì vậy **origin/cpe/purl metadata là dữ liệu security-sensitive cho quyết định match**.

### 7.5. License mapping dễ mất nhất khi đổi format

SPDX 2.3 có thể ghi cả `licenseDeclared` do upstream khai và `licenseConcluded` do người phân tích đánh giá, cộng `licenseInfoFromFiles` khi phân tích file; CycloneDX `licenses` có cách biểu diễn khác. Một converter không thể tự giữ **từng mức bằng chứng và nguồn kết luận** nếu output chỉ có một trường license chung. Phải chọn:

- Ghi **license expression đã được xác nhận** theo field phù hợp của target, nếu semantics giống và evidence còn nguyên.
- Lưu **declared/concluded/evidence source** riêng qua mechanism được tiêu chuẩn/consumer hỗ trợ hoặc sidecar attestation.
- Báo **`LOSS: licenseDeclared_vs_licenseConcluded`** nếu không có mapping chính xác.
- Khi không rõ, giữ unknown và yêu cầu review, **không tự suy một license hợp lệ** để làm output đẹp.

Không chuyển `NOASSERTION` thành `NONE`, cũng không điền `Apache-2.0` chỉ vì một thư viện upstream có README mô tả giấy phép mà artefact đã build chưa được xác minh. License metadata có thể ảnh hưởng compliance và phát hành, cần phân biệt dữ liệu đã khai với suy luận scanner.

### 7.6. Chuyển đổi nên xuất “báo cáo mất dữ liệu”

```yaml
# Báo cáo minh họa, KHÔNG phải SPDX/CycloneDX schema.
conversion_id: DEMO-CONVERT-001
source:
  format: SPDX
  version: '2.3'
  subject_image_digest: REPLACE_WITH_REAL_OCI_DIGEST
target:
  format: CycloneDX
  version: '1.6'
  subject_image_digest: REPLACE_WITH_SAME_OCI_DIGEST
metrics:
  source_package_count: NOT_MEASURED
  target_component_count: NOT_MEASURED
  mapped_node_count: NOT_MEASURED
  source_dependency_edges: NOT_MEASURED
  target_dependency_edges: NOT_MEASURED
loss_or_uncertainty:
  - field: declared_vs_concluded_license
    outcome: REQUIRES_REVIEW
  - field: document_namespace_vs_serial_number
    outcome: NOT_ONE_TO_ONE
  - field: file_relationships
    outcome: REQUIRES_REVIEW
validation: NOT_RUN
decision: INCONCLUSIVE
```

Khi tool không thể biểu diễn một trường trong format đích, **không coi việc nó đã bỏ field là lỗi schema**: đó có thể là **mất ngữ nghĩa**, cần được phát hiện và quản lý. Một round trip `SPDX → CycloneDX → SPDX` có thể tạo JSON hợp lệ hai lần nhưng vẫn không phục hồi original `documentNamespace`, relationships hoặc license evidence.

## 8. Độ đầy đủ (*completeness*) và nguồn dữ liệu trong container SBOM

### 8.1. Vì sao cùng một image có hai BOM khác nhau?

Các generator khác nhau có thể dùng **package manager databases, language lockfiles, filesystem heuristics, binary inspection, build metadata hoặc layer analysis**. Hai SBOM cho cùng digest có thể lệch vì:

- Một tool thấy OS package DB nhưng không thấy **vendored libraries**.
- Một tool xem source lockfile nên ghi dependency ở **dev/test scope** dù final image không đóng gói chúng.
- Một tool nhận diện package từ file hash hoặc embedded manifest, tool khác chỉ thấy **gói được đăng ký với dpkg/apk/rpm**.
- Multi-stage image loại bỏ build dependencies, nên SBOM của build stage khác final stage.
- Một app tải plugin/model/dynamic assets **sau khi container bắt đầu** nên final image SBOM không chứa chúng.
- Output PURL/CPE hoặc package version normalization khác nhau do detector version.

Không kết luận tool có số package nhiều hơn luôn tốt hơn. Có thể có duplicate, false positives hoặc packages không tồn tại trong artefact target. Cần **coverage contract** cụ thể theo công nghệ của image.

### 8.2. Định nghĩa coverage mà người nhận có thể hiểu

| Phạm vi | Những thành phần dự kiến | Giới hạn cần công bố |
| --- | --- | --- |
| **Application dependencies** | Libraries theo lockfiles và code packaged | Có thể không biết native/dynamic deps, optional plugins |
| **OS packages** | Packages từ distro DB và filesystem | Distroless/scratch không có package DB; detection khác |
| **Vendored code** | Code/binary được copy trực tiếp | Scanner có thể không xác định name/version/license |
| **Build-only dependencies** | Compiler/tooling được dùng tại build | Không nên gắn là runtime content của final image nếu không nằm trong image |
| **Runtime downloaded components** | Plugin, model, binary lấy qua mạng/volume | Cần runtime inventory/egress policy và SBOM bổ sung |
| **Platform variants** | amd64/arm64 và distro/base variants | Một tag/index digest có nhiều platform manifests |
| **Files/relationship-level** | File-level hashes và dependency graph | Một số generator chỉ tạo flat inventory |

**Ví dụ:** `filesAnalyzed:false` ở một SPDX package phản ánh package-level metadata không có file inventory, nhưng **không có nghĩa toàn bộ SBOM không thể liệt kê component khác**. Tương tự CycloneDX có graph thiếu một số edges không nên được gọi “fully complete” chỉ vì `dependencies[]` không rỗng.

### 8.3. Chất lượng và độ tin cậy theo từng field

Một component có thể được nhận diện name/version từ **package manager database** với confidence cao, trong khi CPE được tool suy luận từ string tên với confidence thấp. Khi tổng hợp SBOM của nhiều nguồn, không được cấp **cùng độ tin cậy** cho cả hai field. Có thể ghi evidence/source theo custom metadata hoặc records bên cạnh phù hợp khả năng chuẩn/consumer, nhưng không giả mạo field chuẩn bằng text tùy ý.

Đề xuất bảng đánh giá:

| Trường | Evidence tốt | Evidence yếu hoặc cần kiểm tra |
| --- | --- | --- |
| `name/version` | OS package manager, lockfile có xác minh final artefact | Regex scan binary strings |
| `purl` | Detector hiểu ecosystem và distro qualifiers | Tự ghép package name không có type/namespace |
| `cpe` | Mapping nguồn đáng tin với product/version/advisory | Chọn CPE giống tên nhất |
| `hash/digest` | Hash tính từ bytes đối tượng xác định | Giá trị copy từ tài liệu/tag không cùng blob |
| `license` | Package metadata + license files + review | Default license theo repo/GitHub label |
| `dependency edge` | Lockfile/build metadata/manifest hiểu quan hệ | Hai package cùng tồn tại trong image |
| `subject` | OCI manifest digest + platform từ registry/CI | Tag không pin, user-entered name không có proof |

### 8.4. Gộp SBOM không phải chỉ nối mảng packages

Một ứng dụng multi-stage có thể cần **SBOM của final image** và **build provenance** riêng. Gộp SBOM build stage vào SBOM runtime một cách máy móc làm scanner hiểu compiler/test utilities là packages hiện diện trong production. Nếu người dùng cần mô tả **build dependencies**, nên giữ artefact/profiles khác hoặc quan hệ có type rõ và không làm mất subject boundaries.

Với microservices, `invoice-api`, `payment-worker` và `gateway` có thể chia sẻ một base image nhưng là **ba image digest**, ba SBOM riêng, dù package trùng nhiều. Nền tảng có thể tạo inventory cấp ứng dụng/hệ thống bằng cách liên kết các SBOM qua deployment records; không nên xóa dấu vết mỗi package thuộc **Pod/image digest** nào.

## 9. Sinh SPDX và CycloneDX từ final container image

### 9.1. Chọn thời điểm và artefact kiểm kê

Đối với image được phát hành, workflow dễ kiểm chứng là:

1. Build image bằng pipeline có **build provenance**, base image/digests và dependencies đã pin khi có thể.
2. Push hoặc lưu final image; lấy **digest bất biến** tương ứng với đúng manifest/platform.
3. Scan **final image digest**, không scan tag có thể đổi trong lúc chạy, trừ khi đã resolve và kiểm tra digest thật.
4. Sinh BOM với **tool/version/policy được pin** và ghi rõ scope OS packages, application libraries, file/binary inspection.
5. Kiểm tra **SPDX/CycloneDX schema và semantic invariants**; đối chiếu packages/IDs/graph, known fixtures.
6. Gắn SBOM với **subject OCI digest và platform**, tạo signature/attestation theo trust policy.
7. Publish SBOM theo cơ chế registry/artifact store hỗ trợ; giữ provenance, scan timestamp và validator report.
8. Khi deploy, nối **Pod imageID và image resolution evidence** về digest/SBOM đã phê duyệt.

```mermaid
sequenceDiagram
    participant CI as Trusted CI
    participant R as OCI Registry
    participant G as SBOM Generator
    participant V as Validator/Policy Gate
    participant A as Attestation/Signer
    participant C as Consumer/Kubernetes Inventory
    CI->>R: Push final image
    R-->>CI: Immutable digest + platform manifests
    CI->>G: Scan image@sha256... (pinned tool)
    G-->>CI: SPDX/CycloneDX + tool metadata
    CI->>V: Validate schema, references, coverage
    V-->>CI: PASS / FAIL / WARN + loss report
    CI->>A: Bind accepted BOM to OCI subject
    A->>R: Publish SBOM/attestation
    C->>R: Fetch by digest; verify trust and version
    C->>C: Map components to advisories/workloads
```

Hãy phân biệt **registry chứa image** và **registry hỗ trợ referrers/attestations**: không phải mọi registry/client tự hiển thị hoặc giữ SBOM attachment theo cùng cách. Cần kiểm tra implementation, retention và permission riêng cho artifact attach/pull.

### 9.2. Ví dụ Syft: xuất hai định dạng từ cùng image

Trong một **sandbox/lab có quyền truy cập image** và cài Syft phiên bản đã duyệt, có thể dùng CLI như sau (tên image, digest và đường dẫn là **placeholder**, không được thực thi trên production khi chưa được phép):

```bash
# DIGEST phải là SHA-256 OCI manifest thực, không phải literal <...>.
# Ví dụ shell: biến đã được cấp bởi trusted pipeline, không tự điền 0.
IMAGE_REF="registry.example.com/security-lab/invoice-api@sha256:${IMAGE_DIGEST}"

# Ghim phiên bản Syft trong image CI/toolchain; kiểm tra flag bằng `syft --help`.
# Tạo SPDX JSON và CycloneDX JSON từ CÙNG một image ref.
syft scan "$IMAGE_REF" -o spdx-json=invoice-api.spdx.json
syft scan "$IMAGE_REF" -o cyclonedx-json=invoice-api.cdx.json
```

**Điều kiện để diễn giải output:**

- `${IMAGE_DIGEST}` phải lấy từ **CI/registry digest được kiểm chứng**, không lấy từ tag tùy ý. Nếu registry trả image index digest, công cụ có thể resolve platform theo môi trường chạy; cần pin/ghi `linux/amd64` hoặc `linux/arm64` theo cách tool hỗ trợ.
- `syft scan` và tên output format phụ thuộc CLI version; tài liệu Syft hỗ trợ `spdx-json` và `cyclonedx-json`, nhưng hãy pin version và kiểm `--help` tại pipeline thực tế.
- **Hai lần scan** có thể dùng cùng detector và image nhưng vẫn có output khác vì serialization mapping. Dùng **một bản inventory trung gian** hoặc xuất đồng thời định dạng từ cùng một lần scan nếu tool hỗ trợ sẽ giảm một số nguồn drift; vẫn cần compare.
- Không gắn chứng nhận “đầy đủ” chỉ vì command exit code 0; cần test package coverage, graph, PURL và file-level capabilities của tool.
- Nếu image là private, CLI cần credentials registry. Bảo vệ credential helper/CI identity; **không đặt password trong URL hoặc lệnh gọi scanner** để tiện đăng nhập.

### 9.3. Ví dụ Trivy: SBOM generation khác vulnerability scanning

Trivy cũng hỗ trợ xuất SBOM ở các định dạng như SPDX JSON và CycloneDX JSON tùy phiên bản:

```bash
# Chỉ chạy trong CI/LAB có quyền, sử dụng image digest được duyệt.
trivy image --format spdx-json \
  --output invoice-api.trivy.spdx.json "$IMAGE_REF"

trivy image --format cyclonedx \
  --output invoice-api.trivy.cdx.json "$IMAGE_REF"

# Lệnh RIÊNG để quét vulnerabilities từ SBOM theo khả năng Trivy.
trivy sbom invoice-api.trivy.cdx.json
```

**Không đồng nhất output SBOM với report quét lỗ hổng:** Trong tài liệu Trivy, xuất CycloneDX theo mặc định có thể không kèm vulnerability findings nếu không bật scanner tương ứng; hành vi cụ thể phụ thuộc version/flags. `trivy sbom` lại là thao tác **nhập BOM để đối chiếu advisory**, có thể dựa vào custom metadata do chính Trivy sản xuất. Khi nhập BOM từ tool khác, **độ chính xác vulnerability matching có thể thay đổi**, kể cả file schema-valid.

### 9.4. Source SBOM, image SBOM và runtime SBOM: test đối chứng

Giả sử image Python có `requests` trong `requirements.lock`, nhưng ở final stage chỉ copy một executable được đóng gói cùng một subset libs; source scanner có thể báo tất cả dependencies trong lockfile, final image scanner có thể chỉ báo những gì thực sự hiện diện. Cả hai không nhất thiết sai: chúng trả lời **hai câu hỏi khác nhau**. Hãy báo nhãn `source`, `build`, `post-build` hoặc `runtime` theo metadata/workflow được schema/organization hỗ trợ, và dùng **một subject identity riêng** khi cần.

Các bước lab hữu ích:

1. Tạo SBOM từ source/lockfile trong repo lab với đúng công cụ và scope.
2. Tạo SBOM từ final image digest cùng commit, cùng tool version.
3. Phân loại chênh lệch: **build-only**, `devDependencies`, OS packages từ base, generated binaries, optional runtime components.
4. Không sửa BOM cho bằng nhau chỉ để pass CI; ghi **lý do khác biệt và phạm vi mong đợi**.
5. Đánh giá liệu consumer cần **SBOM của artefact đã phát hành** hay **SBOM của nguồn**, tránh trộn hai nhóm trong một inventory không phân biệt.

### 9.5. `Buildx --sbom` và provenance trong hệ build

Một số phiên bản Docker Buildx/BuildKit hỗ trợ **SBOM attestation** qua tùy chọn build và liên kết với image subject. Chức năng và exporter behavior phụ thuộc builder, driver, registry và version; ví dụ tài liệu thường dùng `--sbom` và `--provenance`. Không giả định BuildKit SBOM tự chứa graph, PURL/license completeness **giống** một lần filesystem scan đầy đủ; phải **lấy artifact attestation ra kiểm tra** và đảm bảo registry thực sự giữ/cho truy cập được nó.

Một pipeline có thể dùng **Buildx-generated SBOM** và một **independent scanner SBOM** để phát hiện chênh lệch coverage, nhưng cần lập quy tắc reconciliation; không lấy union tùy tiện rồi khẳng định tất cả gói đều có trong final image.

## 10. Kiểm chứng SBOM: JSON hợp lệ chưa đủ

### 10.1. Bốn tầng validation

| Tầng | Câu hỏi | Ví dụ loại lỗi bị bắt | Không thay thế |
| --- | --- | --- | --- |
| **1. Serialization** | File có parse được JSON/XML/JSON-LD theo type không? | Sai dấu ngoặc, string escape, UTF-8 lỗi | Schema, subject binding, completeness |
| **2. Schema/version** | Có đúng fields, enums, types cho SPDX/CycloneDX version không? | Thiếu required fields, key không thuộc schema, sai `specVersion` | Mapping ngữ nghĩa, lỗ hổng, license evidence |
| **3. Semantic/internal references** | Root, IDs, relationships, PURLs, hashes có nhất quán? | Duplicate `bom-ref`, dangling refs, graph đảo chiều, hash không rõ đối tượng | Scan accuracy và runtime coverage |
| **4. Artifact/trust/coverage** | BOM có thuộc đúng digest/platform, có đủ thành phần và signer đáng tin? | BOM của tag cũ, thiếu base layer, ký sai subject, unsupported fields bị bỏ | Runtime exploitation assessment |

**Không nên chỉ chạy `jq . file.json` rồi ghi `SBOM_VALIDATED=PASS`.** Nó kiểm tra serialization, không xác minh `licenseDeclared` có đúng, PURL có tồn tại trong image hay registry signature có đúng subject. Tương tự, schema validator không tự chứng minh một converter bảo toàn `DEPENDS_ON` edges.

### 10.2. Kiểm tra nhanh JSON format/version với `jq`

Các lệnh sau dành cho **file SBOM không chứa thông tin nhạy cảm và được phép đọc trong lab**, **chỉ kiểm tra cấu trúc bề mặt**:

```bash
# SPDX 2.3 JSON: kiểm tra một vài trường nhận diện.
jq -e '
  .spdxVersion == "SPDX-2.3" and
  .SPDXID == "SPDXRef-DOCUMENT" and
  (.packages | type == "array")
' invoice-api.spdx.json

# CycloneDX 1.6 JSON: kiểm tra format và version.
jq -e '
  .bomFormat == "CycloneDX" and
  .specVersion == "1.6" and
  (.components | type == "array")
' invoice-api.cdx.json
```

Một CycloneDX BOM hợp schema **không bắt buộc** phải có `components` ở mọi use case; test `components` là **hợp đồng riêng của bài lab** yêu cầu inventory các thư viện. Tương tự, một SPDX BOM có thể mô tả nhiều loại dữ liệu; `packages[]` là yêu cầu của use case cụ thể ở đây, không phải thay mặt toàn bộ schema.

### 10.3. Validator đúng phiên bản CycloneDX

Tùy phiên bản `cyclonedx-cli`, có thể chạy:

```bash
# `v1_6` là tên option của cyclonedx-cli ví dụ, KHÁC chuỗi JSON "1.6".
cyclonedx validate \
  --input-file invoice-api.cdx.json \
  --input-format json \
  --input-version v1_6 \
  --fail-on-errors
```

Kiểm `cyclonedx --help` và `cyclonedx validate --help` trước khi áp dụng trên tool/version thật. Không dùng validator `v1_7` để kết luận file tự nhận `specVersion=1.6` đã tuân toàn bộ 1.6 semantics nếu công cụ có xử lý conversion/coercion. Với SPDX, dùng một **validator SPDX được hỗ trợ đúng 2.3**, thay vì dùng schema/validator 3.x; lệnh thay đổi theo thư viện/CLI nên không mặc định một câu lệnh không xác minh.

### 10.4. Kiểm tra refs và dependency graph

Một test semantic tối thiểu cần:

1. Tập `SPDXID`/`bom-ref` không có duplicate trong phạm vi document.
2. Mọi relationship/dependency ref trỏ tới **đối tượng có tồn tại** hoặc external ref được model cho phép.
3. Root subject tồn tại, document/metadata root không trùng với dependency package khác một cách vô lý.
4. Edge type và hướng đúng: `A DEPENDS_ON B`, không đảo thành B phụ thuộc A.
5. Tổng số nodes/edges và tập PURLs đã normalize đối chiếu với fixture; các chênh lệch có báo cáo.
6. Không tạo cycle giả nếu generator không có evidence; nếu cycle có thật do dependency semantics, phải giải thích thay vì tự xóa.

**Dùng count chỉ là bước đầu:** `source nodes=150`, `target nodes=150` vẫn có thể sai nếu một thư viện bị thay bằng bản khác. Nên so **set of stable identities, duplicate classifications, edges và critical metadata**, rồi phân tích các trường không có mapping 1:1.

### 10.5. License, hash và timestamps cũng phải kiểm tra semantic

- **License:** kiểm SPDX expressions hợp lệ theo version, không biến `NOASSERTION` thành một license cụ thể; giữ declared vs concluded khi cần.
- **Hash:** kiểm algorithm, lowercase/uppercase normalization và bytes được hash; một hash syntactically valid nhưng lấy từ blob khác là sai.
- **Timestamp:** `creationInfo.created`/`metadata.timestamp` hợp lệ và tương ứng thời điểm generator chạy; đừng biến timestamp thành “thời điểm phát hành image” nếu không đúng.
- **Tool identity:** biết generator, converter, validation version và configuration flags; không chấp nhận `Tool: scanner` thiếu version như evidence đủ để reproduce.
- **Scope/completeness:** làm rõ OS vs language vs source vs image scan và kiến trúc; không tự coi mảng empty là “không có dependency”.

### 10.6. Round-trip test

Trong môi trường toolchain thực sự hỗ trợ, dùng **fixture có đủ fields** để thực hiện:

```text
SPDX 2.3 fixture
  -> converter A -> CycloneDX 1.6
  -> converter B -> SPDX 2.3
  -> semantic diff với original SPDX fixture

Expected:
  * Root identity: retained or explicitly re-mapped
  * Stable package coordinates: retained
  * Dependency edge directions: retained
  * License declared vs concluded: retained or reported as LOSS
  * File and provenance metadata: retained or reported as LOSS
  * Unknown fields: retained by supported extension or reported
```

**Không cần byte-for-byte JSON equality:** thứ tự mảng, generated IDs, document namespace và timestamps có thể thay đổi hợp lệ. Điều cần kiểm là **semantics theo hợp đồng**. Nếu converter A/B không hỗ trợ một profile, CI phải fail hoặc cảnh báo có điều kiện theo policy; không cho phép “success” với graph trống và không log cảnh báo.

## 11. Gắn SBOM với OCI image digest và Pod đang chạy

### 11.1. Image tag, image index, manifest và layer digest

Trong OCI, cùng tên image/tag có thể trỏ tới **image index/manifest list đa kiến trúc**, mỗi platform lại có manifest riêng cùng config/layers. Các digest khác nhau vì **đối tượng bytes khác nhau**:

```text
registry.example.com/finance/invoice-api:1.4.2
    |
    v
OCI image index digest: sha256:INDEX_DIGEST_EXAMPLE
    |
    +---- linux/amd64 manifest digest: sha256:AMD64_DIGEST_EXAMPLE
    |        +--- config digest
    |        +--- layers digests
    |
    +---- linux/arm64 manifest digest: sha256:ARM64_DIGEST_EXAMPLE
             +--- config digest
             +--- layers digests
```

**Các chuỗi `*_DIGEST_EXAMPLE` không phải digest hợp lệ**, chỉ là nhãn minh họa. Trong release pipeline, dùng digest có 64 hex digits được registry trả sau push/inspect. Nếu SBOM scan `linux/amd64` rồi gắn như BOM cho toàn index gồm `linux/arm64`, consumer có thể áp sai package/native library findings. Hãy ghi **digest cấp platform và cách liên hệ tới index** hoặc dùng mô hình BOM đa platform mà consumer thực sự hiểu.

### 11.2. Một SBOM nên có “subject contract”

| Trường hợp | Subject cần mô tả | Không nên làm |
| --- | --- | --- |
| Build một image đơn platform | `repo@sha256:<manifest>` + `os/arch` | Chỉ ghi tag thay đổi được |
| Build multi-platform index | `index digest` và các `platform manifest digests` liên quan | Lấy SBOM amd64 áp cho arm64 |
| Source SBOM | Commit/source artifact có định danh | Gắn như runtime final image BOM mà không có correlation |
| Build provenance | Builder+source+input+output digest | Đưa vào list package runtime giả |
| Running Pod inventory | Actual resolved imageID, node/platform và deployment | Chỉ tin `spec.containers[].image` nếu tag không pin |
| Registry referrer/attestation | Subject digest và artifact type/predicate theo chuẩn | Link SBOM vào tên tag mà không verify subject khi fetch |

Khi ký hoặc attach, **xác minh chủ thể được ký** (image manifest, index hay SBOM blob), danh tính người ký, thời điểm hiệu lực và chính sách verification. Một chữ ký hợp lệ cho **một digest khác** không bảo vệ image đang chạy.

### 11.3. Xem thông tin image ở Kubernetes mà không đọc secrets

Trên **namespace lab được cấp quyền**, người học có thể đọc image references Pod đã dùng:

```bash
# Pod name phải thay bằng tên hợp lệ trong namespace lab.
# Lệnh chỉ đọc metadata container status, không dump env/Secrets.
kubectl -n security-lab get pod <pod-name> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" imageID="}{.imageID}{"\n"}{end}'

# Đọc image trong PodSpec để đối chiếu ý định deploy.
kubectl -n security-lab get pod <pod-name> \
  -o jsonpath='{range .spec.containers[*]}{.name}{" ref="}{.image}{"\n"}{end}'
```

`status.containerStatuses[].imageID` do CRI/runtime báo và **có thể mang prefix/kiểu định danh khác nhau**; không mặc định chuỗi đó luôn bằng OCI manifest digest theo cùng format. Cần normalize/đối chiếu từ registry/node runtime và version. Khi Pod image được khai bằng tag, tag có thể đã bị thay đổi từ lúc deploy; muốn lập mapping **chính xác**, liên kết resolved image digest với registry evidence.

### 11.4. Cần kiểm kê đủ containers trong một Pod

Một Pod có thể có main container, init containers, native sidecars và ephemeral debug containers. Nếu chỉ quét `spec.containers[0].image`, ứng dụng có thể bỏ sót **proxy/log agent/sidecar** chứa package bị ảnh hưởng. **Phạm vi SBOM mapping phải phù hợp thực tế Pod**: theo dõi các image container chính, init containers, sidecars và những image được inject bởi platform nếu rủi ro yêu cầu. Một số ephemeral containers được tạo chỉ khi debug; cũng cần audit nếu có.

**Kubernetes ServiceAccount, ConfigMap, CSI volume và host kernel** không mặc định nằm trong image SBOM. SBOM không thay thế **Kubernetes configuration inventory, IAM policy, runtime package inventory hoặc kernel CVE assessment**.

### 11.5. Tránh lẫn tên release version với content identity

`invoice-api:1.4.2` có thể được rebuild với base image được vá mà **app version vẫn `1.4.2`**, tạo một digest mới và một bộ OS packages khác. Nếu SBOM chỉ ghi app version, hệ thống vulnerability management có thể coi artefact mới/cũ là một. Cần ghi **digest mỗi lần build**, build ID/commit, platform và scan timestamp. Có thể so **SBOM diff theo digest** để biết package nào đổi sau rebuild.

## 12. SBOM là dữ liệu đầu vào cho vulnerability, license và VEX

### 12.1. Đường đi từ component tới advisory

```mermaid
flowchart LR
    BOM[SBOM: PURL, CPE, distro, version] --> MATCH[Match advisories theo ecosystem]
    MATCH --> FIND[Vulnerability candidate]
    FIND --> CONTEXT[Reachability, configuration, affected status]
    CONTEXT --> PRIOR[Risk severity, exploitability, exposure]
    PRIOR --> DECISION[Fix, mitigate, accept, investigate]
    DECISION --> VEX[VEX/exploitability analysis nếu có]
```

Scanner cần **threat intelligence cập nhật theo thời điểm** và đủ metadata. Một BOM hai tháng trước vẫn có thể hữu ích khi advisory mới được công bố hôm nay; lúc đó có thể **re-scan BOM không rebuild image**, nhưng phải giữ rõ advisory DB version/timestamp và xem BOM cũ còn đại diện image đang chạy hay không. Nếu image đã đổi mà registry tag vẫn tên cũ, findings trên BOM cũ không bảo đảm áp vào bản mới.

### 12.2. Chỉ match theo version là không đủ

Một package OS được distro **backport security fix** có thể giữ version upstream cũ nhưng thêm distro release suffix hoặc advisory metadata. Cần dùng **package origin và distro context**. Ngược lại, package nhúng dưới dạng binary mà scanner không biết package manager vẫn có thể chứa code bị ảnh hưởng. Điều đúng là ghi **confidence và bằng chứng**, không tự loại khỏi phạm vi vì “scanner không thấy CVE”.

Một PURL `pkg:pypi/example-core@1.2.3` giúp khớp package ecosystem, nhưng không phải lời khẳng định CVE đã tác động tới runtime. Nếu component chỉ là build-time package, nó có thể không nằm trong final image; nếu là dependency được cài nhưng không reachable, VEX/reachability analysis có thể thay đổi đánh giá. **Không coi `not affected` là mặc định khi không có bằng chứng**.

### 12.3. SBOM và VEX là hai loại bằng chứng khác nhau

| Câu hỏi | SBOM | VEX/vulnerability analysis |
| --- | --- | --- |
| Gói `A` có trong artefact scope? | Có thể trả lời nếu coverage đủ | Không phải mục tiêu gốc |
| Có advisory nào liên quan `A`? | Thường cần nguồn advisory/scan ngoài BOM inventory | Có thể khai CVE và trạng thái/đánh giá |
| `invoice-api` có thể khai thác CVE đó? | **Không tự kết luận** | Có thể đưa affected/not affected/justification theo scope và evidence |
| Image nào chứa `A`? | Dùng subject digest + component identity | Dùng cùng subject mapping để áp quyết định |
| Fix đã triển khai trên Pod nào? | Cần registry/K8s deployment mapping | Cần runtime/rollout evidence và advisory status |

**Không áp một VEX theo tên package chung cho mọi phiên bản/kiến trúc.** VEX assertion phải có subject/product version/digest và phạm vi xác định. Khi chuyển BOM giữa SPDX/CycloneDX, nếu VEX fields hoặc references bị mất, không được giữ nhãn `not affected` mà làm rơi justification/evidence.

### 12.4. License/compliance cần giữ bằng chứng và trách nhiệm

Một SBOM có thể đưa danh sách licenses và expressions như `MIT`, `Apache-2.0`, `GPL-2.0-only`, `MIT OR Apache-2.0`; **cách xử lý nghĩa vụ** phụ thuộc license, cách phân phối, linking/build context và pháp lý. SBOM hỗ trợ phát hiện điều cần review chứ không phải máy quyết định “compliant=true”. Trong SPDX, trường **declared** không phải **concluded**; trong CycloneDX, trường license expression cần được đọc theo schema. Chuyển đổi mất declared/concluded có thể làm sai quyết định release.

Ví dụ:

```text
Producer evidence:
  upstream package metadata: Apache-2.0
  scanner file analysis: license NOT_VERIFIED

Recommended inventory statement:
  licenseDeclared = Apache-2.0 (nếu producer xác minh)
  licenseConcluded = NOASSERTION (chưa kết luận)

Wrong conversion:
  CycloneDX licenses = Apache-2.0
  and silently claim licenseConcluded = Apache-2.0 on round-trip.
```

Nếu chưa xác minh upstream metadata, **cả hai trường có thể vẫn là NOASSERTION**; ví dụ trên chỉ minh họa cách phân biệt. Một SBOM có license field không bảo đảm bằng chứng đủ cho quyết định compliance.

### 12.5. Triage khi scanner báo một package bất ngờ

Giả sử scanner phát hiện `openssl` trong một image distroless nhưng team không nghĩ binary chứa OpenSSL. Quy trình hợp lý:

1. Xác định **image digest/platform** thật và SBOM generator, detection method.
2. Đọc package entry: name, distro source, PURL/CPE, version, location/file evidence khi có.
3. So final image filesystem/binary metadata với package DB hoặc artefact đáng tin, không `exec` vào production nếu không có quyền.
4. Xác nhận package thuộc **runtime image hay build stage/source scan**.
5. So advisory theo distro/architecture/version patch information.
6. Nếu vẫn chưa xác nhận, ghi `INCONCLUSIVE`/low confidence và yêu cầu owner điều tra, không xóa entry SBOM hoặc ép license/CPE để dashboard xanh.

## 13. Phát hành và trao đổi SBOM đáng tin giữa hệ thống

### 13.1. Một SBOM có thể hợp schema nhưng bị tráo hoặc cũ

Threat model của kênh trao đổi gồm:

- **Tampering:** actor có quyền sửa artefact SBOM sau scan, xóa package có CVE khỏi document.
- **Mis-binding:** SBOM tốt nhưng được attach vào image digest khác hoặc chỉ gắn vào mutable tag.
- **Replay/stale:** producer gửi một BOM từ build cũ, consumer không nhận ra image đã rebuild.
- **Truncation:** API hoặc converter cắt file quá lớn/một số fields mà chỉ ghi warning ở log bị bỏ qua.
- **Parser confusion:** importer đọc nhầm SPDX 2.3 như CycloneDX hoặc tự chấp nhận unknown fields thiếu kiểm tra.
- **Metadata leakage:** SBOM vô tình lộ package private names, private repository URLs hoặc internal service topology.

Giải pháp cần kết hợp **content integrity, provenance, subject binding, schema/version validation, policy on loss, access control và retention**.

### 13.2. Chữ ký và attestation giải quyết đúng phần nào?

Một signature hoặc attestation có thể giúp xác minh **tài liệu chưa bị sửa** từ khi ký và **danh tính/trust policy của bên phát hành**, nếu verifier kiểm tra đúng chain, key/identity và subject. Nó **không** chứng minh generator đã tìm thấy mọi dependency hoặc license đã chính xác. Nếu người ký gắn một BOM thiếu packages với image đúng digest, signature vẫn có thể hợp lệ về mặt cryptographic nhưng inventory thiếu.

Một release gate nên kiểm:

| Kiểm soát | Cần evidence | Không tự được giải quyết |
| --- | --- | --- |
| **Pin image digest** | Registry trả immutable subject, xác định platform | SBOM accuracy |
| **SBOM schema validation** | Validator hợp version và kết quả | Subject integrity hoặc package detection completeness |
| **Signature/attestation verification** | Trusted identity, valid signature, matching digest | Quality của nội dung tự tạo |
| **Source/build provenance** | Builder, source revision, materials, output digest | Không có malicious logic hoặc runtime-safe behavior |
| **Content policy** | Required PURLs/graph/license/completeness | Kernel/runtime vulnerabilities ngoài scope |
| **Runtime deployment mapping** | Pod imageID/registry correlation | Code có lỗ hổng reachable hay không |

### 13.3. OCI registry và referrers

Một số registry hỗ trợ lưu SBOM như **OCI artifact/referrer** hoặc dạng attestation gắn với subject digest. Một hệ thống khác có thể lưu BOM trong **artifact repository** riêng và giữ metadata liên kết tới image. Các cách này đều có thể hợp lệ nếu có **đường truy xuất/verify/retention** rõ:

```text
Image subject: repo@sha256:<OCI-MANIFEST-DIGEST>
  |
  +--> SBOM SPDX 2.3 JSON (digest + producer + time)
  +--> SBOM CycloneDX 1.6 JSON (digest + producer + time)
  +--> Build provenance attestation (source/build/materials)
  +--> Vulnerability/VEX analysis (subject + advisory time)

Consumer verifies:
  A. Intended OCI subject and architecture
  B. Trusted signature/attestation identity where policy requires
  C. Format/version and schema/semantic validation
  D. Required coverage and conversion loss contract
```

Trong release thật, placeholder phải được thay bằng manifest digest thực. Không giả định lệnh `docker pull image` tự tải tất cả SBOM referrers, hoặc xóa image tag sẽ xóa mọi SBOM attachments. Registry/client có khác biệt trong support API, garbage collection và artifact retention; cần thực nghiệm trong môi trường được cấp phép.

### 13.4. SBOM cũng có độ nhạy cảm thông tin

Một BOM chứa danh sách private internal packages, version cũ, file paths, build hostnames, private registry URLs hoặc service names có thể giúp actor lập danh sách mục tiêu tấn công. Không vì SBOM “không chứa password” mà publish tất cả cho Internet. Thiết kế **access tier** (public/customer/internal/restricted) theo hợp đồng và mức nhạy cảm; không đưa bearer token, password, private signing key hay internal URL có embedded credentials vào `externalReferences`, comments hoặc properties.

Đồng thời, **không bóp méo BOM** bằng cách xóa mọi component nhạy cảm rồi nói tài liệu “complete”. Nếu phải cung cấp BOM đã lược bớt theo hợp đồng, ghi **scope/completeness/omissions được phê duyệt**, giữ bản nội bộ đầy đủ có kiểm soát và công bố những giới hạn có thể ảnh hưởng việc matching.

### 13.5. SBOM freshness trong quy trình vá

Khi phát hiện CVE mới, có thể **re-evaluate một SBOM cũ** với vulnerability DB mới mà không rebuild ngay. Nhưng khi **image digest đổi** do rebuild/base patch, cần có **SBOM mới cho digest mới**; nếu BOM vẫn gắn tag cũ hoặc một scan cache không cập nhật, hệ thống có thể đánh giá sai số Pod còn bị ảnh hưởng. Các hoạt động quan trọng: inventory registry digests, refresh advisory DB, SBOM retention, time-based policy và đối chiếu Pod rollout thật.

## 14. Threat model: SBOM bị sai, thiếu, lộ hoặc gắn nhầm

### 14.1. Không chỉ bảo vệ file JSON: cần bảo vệ dữ liệu và quyết định dựa trên nó

SBOM thường đi qua nhiều trust boundaries: **CI generator**, **build runner**, **registry**, **converter**, **vulnerability/asset platform**, **Kubernetes controller** và **dashboard**. Actor có thể không cần sửa image để làm một dashboard báo an toàn sai; chỉ cần tác động tới **BOM metadata, mapping, scanner policy hoặc subject link**. Ngược lại, một BOM trung thực nhưng không có access control có thể lộ **danh sách package nhạy cảm**.

| ID | Actor và T0 giả định | Đường tác động | Tác động có điều kiện | Kiểm soát/evidence |
| --- | --- | --- | --- | --- |
| `T-SBOM-01` | Contributor có quyền sửa CI config | Bỏ bước scan hoặc thay output bằng BOM tự chế | Release thiếu packages/vulnerability intelligence | Protected CI, immutable build logs, signed attestation |
| `T-SBOM-02` | Actor có quyền ghi artifact store | Tráo SBOM đính với image A bằng BOM sạch của image B | Consumer đánh giá sai digest và CVEs | Signature/subject digest verification, policy gate |
| `T-SBOM-03` | Converter có bug | Bỏ `DEPENDS_ON` hoặc đảo edge, mất PURL qualifiers | Vulnerability/path analysis sai | Semantic diff, fixture, loss report, pinned converter |
| `T-SBOM-04` | Malicious package metadata | PURL/name/licensing tự khai gây parser/alert injection | False match, thông tin sai, hoặc log injection tùy consumer | Schema validation, bounds, escaping, upstream verification |
| `T-SBOM-05` | Data analyst/dashboard owner | Gộp packages theo name/version bỏ distro/arch | False positive/false negative matching | Provenance/qualifier preservation, review normalization |
| `T-SBOM-06` | Registry tag publisher | Repoint mutable tag tới digest khác sau SBOM scan | SBOM stale, Pod mapping sai | Pin digest, release locks, registry audit |
| `T-SBOM-07` | External requester có quyền fetch public BOM | Thu private package names, CVE-relevant versions | Tăng thông tin trinh sát supply chain | Access policy, disclosure scope, metadata sanitization có công bố |
| `T-SBOM-08` | Compromised scanner/plugin | Lấy registry credential hoặc đưa secret vào `externalReferences` | Credential leak và artefact giả | Short-lived registry read identity, runner isolation, output scans |
| `T-SBOM-09` | Pipeline owner vô tình dùng source SBOM | Đưa build-only deps vào production runtime inventory | Báo cáo CVE/coverage sai, thiếu packages OS | Artefact phase labels, final-image digest scan và reconciliation |
| `T-SBOM-10` | Incident responder đọc BOM bị convert | Tin VEX `not affected` dù justification mất | Bỏ qua package có đường khai thác | Preserve VEX source, required fields, audit trail |

Không mặc định tất cả tình huống là một cuộc tấn công cố ý; **lỗi tool, config drift và thiếu metadata** cũng làm tăng rủi ro. Threat model phải tách **confirmed evidence** khỏi **possible path** và không ghi host compromise chỉ vì BOM có lỗ hổng.

### 14.2. Rủi ro inherent, residual và độ tin cậy

Với mỗi tình huống, đánh giá:

1. **Tài sản:** OCI image digest, SBOM, signing identity, registry credential, package inventory, vulnerability decision.
2. **Actor/T0:** Source PR, CI operator, artifact reader/writer, plugin maintainer, Kubernetes user, log observer.
3. **Preconditions:** Có quyền sửa CI? có quyền viết OCI referrers? parser có bỏ unknown fields? BOM có thiếu source metadata?
4. **Threat event:** Sửa, xóa, không phát hành, gắn nhầm, làm lộ hoặc diễn giải sai dữ liệu.
5. **Tác động:** C/I/A và compliance, phạm vi image/namespace/tenant/registry bị ảnh hưởng.
6. **Controls:** Generator pinned, schema validation, semantic comparison, subject binding, signature, IAM/RBAC và monitoring.
7. **Evidence:** CI run, image digest, scanned package sample, signed artifact và importer tests.
8. **Residual/confidence:** `HIGH/MEDIUM/LOW` tùy risk appetite và **confidence** của evidence; không tự hạ risk khi mới đề xuất control.

Một signature làm giảm rủi ro **tampering sau khi ký**, không tự làm giảm rủi ro **malicious generator đã tạo BOM thiếu trước lúc ký**. Một schema validator làm giảm rủi ro **parser confusion**, không tự giải quyết **bằng chứng package origin**. Rủi ro còn lại cần gắn từng control với đúng đường tác động.

### 14.3. Phân biệt tính đầy đủ và độ đúng

Hai chỉ số chất lượng thường bị nhập làm một:

- **Completeness/coverage:** Trong phạm vi đã định, có liệt kê hết các packages/components/files/relations cần biết không?
- **Correctness/accuracy:** Mỗi bản ghi có đúng name, version, origin, PURL/CPE, license, checksum, dependency và subject không?

Một SBOM có 100% package entries từ dpkg DB có thể vẫn thiếu vendored libs hoặc binary tải lúc runtime. Một BOM có đầy đủ **số lượng** thành phần nhưng PURL mapping sai có thể đánh giá CVE sai. Cần tách **coverage tests** và **identity/semantic tests**.

### 14.4. Vùng thông tin riêng tư của SBOM

Trường `externalReferences` hoặc properties không nên chứa **private URL có token**, username/password, host nội bộ không cần cho consumer hoặc path lộ dữ liệu người dùng. Nếu trao BOM cho đối tác, có thể cần bản **scoped BOM** theo hợp đồng; cần ghi rõ omissions và kiểm soát việc dùng kết quả. **Không được gửi raw secret qua SBOM để “giải thích dependency private”**; dùng package alias/identity được phê duyệt hoặc cơ chế lookup nội bộ.

## 15. Hợp đồng giao nhận SBOM giữa CI, registry và vulnerability platform

### 15.1. Required fields theo nhu cầu, không giả định toàn schema là bắt buộc

Một tổ chức có thể quy định contract tối thiểu cho **runtime container SBOM** như sau:

| Nhóm bắt buộc theo policy | Nội dung | Lỗi chặn release |
| --- | --- | --- |
| **Format** | SPDX 2.3 JSON hoặc CycloneDX 1.6/1.7 JSON được consumer hỗ trợ | Unknown/version sai, schema invalid |
| **Subject** | Resolved OCI digest, platform, repository và build ID theo cách lưu được duyệt | Chỉ có mutable tag hoặc digest không khớp |
| **Generator** | Tool/version, timestamp, scan mode/source | Không biết tool, không tái tạo được output theo policy |
| **Inventory** | Ít nhất package OS + application ecosystems kỳ vọng cho image type | Package coverage thiếu bất thường, rỗng khi có fixture |
| **Identifiers** | PURL cho gói hỗ trợ, name/version/origin, refs duy nhất | PURL không hợp lệ, duplicate refs, loss do converter |
| **Relationships** | Root và graph hoặc documented limitations | Dangling, edge đảo chiều, graph bị xóa mà không báo |
| **License** | Biểu diễn declared/unknown hợp nghĩa và triage | Tự suy license hoặc converter làm mất evidence mà không báo |
| **Trust** | SBOM artifact integrity, subject signature/attestation nếu bắt buộc | Signature/subject mismatch, artifact provenance không hợp lệ |
| **Delivery** | Link/routing đúng registry, retention, access policy, import ACK có test | Consumer chỉ import một phần cần thiết nhưng báo PASS |

Đây là **chính sách minh họa**, không phải yêu cầu bắt buộc của mọi SPDX/CycloneDX file. Một SBOM mô tả source repository hoặc thiết bị IoT có contract khác. Một consumer có thể không yêu cầu PURL cho mọi file, nhưng thiếu PURL ở gói Python quan trọng cần được phân loại thay vì bị bỏ qua.

### 15.2. Go/no-go và cách báo lỗi

| Trạng thái | Ví dụ | Hành động |
| --- | --- | --- |
| **GO** | Schema đúng, subject digest match, coverage fixtures pass, converter loss bằng 0 với critical fields, consumer import pass | Ký và phát hành theo policy |
| **CONDITIONAL_GO** | Có một lớp metadata bổ sung không quan trọng bị mất, ngoại lệ có owner/expiry/consumer acknowledgement | Phát hành giới hạn, theo dõi remediation |
| **NO_GO** | BOM của image A gắn sang digest B; missing all OS packages; graph critical bị mất; không verify trusted producer khi policy yêu cầu | Chặn publication/deployment theo rule tương ứng |
| **INCONCLUSIVE** | Scanner không truy registry, file-level coverage chưa biết, importer chưa được test hoặc source SBOM nhầm với image SBOM | Thu thêm evidence, không claim valid/full |

Một pipeline an toàn nên **fail closed** khi **subject/identity/trust fields cốt lõi** sai. Với các trường thiếu nhưng chưa nghiêm trọng, có thể báo warning có ngưỡng chấp nhận và tài liệu ngoại lệ. **Không sửa BOM JSON thủ công để pass gate** nếu không hiểu vì sao scanner bỏ field; nếu cần bổ sung metadata, để producer/metadata enrichment có provenance và test, tránh phá chữ ký trước đó.

### 15.3. Báo cáo giao nhận dạng máy đọc được

```yaml
# HỒ SƠ KIỂM TRA nội bộ, không phải cấu trúc SPDX/CycloneDX.
delivery_id: SBOM-DELIVERY-DEMO-001
service: invoice-api
source_repository: registry.example.com/security-lab/invoice-api
subject_digest: REPLACE_WITH_VERIFIED_MANIFEST_DIGEST
platform: linux/amd64
source_commit: REPLACE_WITH_APPROVED_COMMIT
generated_with: REPLACE_WITH_PINNED_GENERATOR_VERSION
input_scope: final-oci-image
produced:
  - format: SPDX
    version: '2.3'
    artifact: invoice-api.spdx.json
  - format: CycloneDX
    version: '1.6'
    artifact: invoice-api.cdx.json
checks:
  json_parse: NOT_RUN
  schema_validation: NOT_RUN
  unique_element_refs: NOT_RUN
  dependency_graph_parity: NOT_RUN
  purl_and_license_consistency: NOT_RUN
  subject_digest_and_platform: NOT_RUN
  attestation_verification: NOT_RUN
  consumer_import: NOT_RUN
loss_report: NOT_GENERATED
decision: INCONCLUSIVE
owner: platform-supply-chain
evidence_reference: REPLACE_WITH_RESTRICTED_REPORT
```

Các giá trị `NOT_RUN` là chủ đích, không được đổi thành `PASS` trước khi thực hiện. Mỗi check cần **expected/observed/timestamp, exact image digest, tool/schema versions, runner identity, evidence reference và owner**. Không để API token của private registry lọt vào `source_repository` hoặc `evidence_reference`.

### 15.4. Kết nối SBOM với deploy policy

Một admission policy Kubernetes có thể yêu cầu image được ký/provenance đủ và SBOM attestation gắn **đúng digest**, tùy ecosystem của tổ chức. **Không coi admission là công cụ tự đọc/hiểu mọi SPDX/CycloneDX field**; có hệ thống chỉ verify attestation, hệ khác đưa risk score từ backend. Nếu policy chỉ check “SBOM exists”, một BOM rỗng/sai schema vẫn có thể lách qua trừ khi CI/consumer gate đã validate.

Khi xác định deploy risk, phải tính cả **kernel/runtime capabilities, privileged/hostPath, secrets, workload identity, network and runtime monitoring**; SBOM không tự kiểm tra các quyền Linux/Kubernetes đó. Một image có BOM hoàn chỉnh nhưng Pod chạy privileged và mount rootful Docker socket vẫn có rủi ro cần xử lý.

### 15.5. Cập nhật và giám sát theo advisory mới

Khi một advisory mới được công bố, backend có thể tái đánh giá SBOM đã publish. Hệ thống cần giữ **lịch sử image digest và deployment interval** để biết ngày nào và Pod nào có component bị ảnh hưởng. Các biến động như **new image digest, new source commit, new scanner version, new CycloneDX schema, changes in converter, new CVE advisory/OS vendor patch** nên là trigger review/re-scan phù hợp.

Theo dõi chỉ số:

- Tỷ lệ active image digests có SBOM được verify đúng subject.
- Tỷ lệ BOM schema valid **và** semantic reference valid.
- Tỷ lệ package entries có PURL/CPE chính xác theo ecosystem; phân biệt coverage không hỗ trợ.
- Số critical conversion losses chưa được phê duyệt.
- Độ trễ từ build đến publish BOM và từ advisory mới đến ảnh hưởng được phân loại.
- Tỷ lệ Pods có resolved digest map được tới BOM đã ký.
- Tỷ lệ release/registry import jobs trả `SUCCESS` nhưng downstream thiếu graph/license fields.

Không tối ưu KPI bằng cách **lọc bỏ gói không nhận diện** để đạt PURL 100%; đó là làm giảm coverage thực tế. Giữ `unknown` và nhắc owner khắc phục là minh bạch hơn.

## 16. Bài thực hành tổng hợp: tạo và giao nhận SBOM cho `invoice-api`

### 16.1. Bối cảnh giả định

Một đội SaaS đang phát hành `invoice-api` 1.4.2 trên Kubernetes qua CI/CD. Image chứa:

- Ứng dụng Python `invoice-api` được đóng gói từ source/lockfile.
- Một **base Linux image** có một số OS packages.
- Hai thư viện ứng dụng giả định `example-core` và `example-utils` cùng dependency transitively liên quan.
- Một binary converter được copy thủ công vào final stage, không đăng ký với package manager.
- Phát hành multi-platform **`linux/amd64` và `linux/arm64`**, có thể khác native libraries.

Đội build hai định dạng: **SPDX 2.3 JSON** cho đối tác compliance và **CycloneDX 1.6 JSON** cho hệ thống vulnerability management. Một phiên bản mới của converter vừa được triển khai. Các thông tin ban đầu đều **giả định**, cần thu evidence trước khi đánh dấu PASS:

| Mã | Quan sát | Điều chưa xác nhận |
| --- | --- | --- |
| `F1` | CI image tag là `invoice-api:1.4.2` | Có digest riêng cho amd64/arm64 và mapping index không? |
| `F2` | SPDX liệt kê `example-core` và `example-utils` | Đó là packages có trong final image hay chỉ lockfile/build stage? |
| `F3` | CycloneDX có component list nhưng graph ít cạnh hơn SPDX | Converter bỏ `DEPENDS_ON`, scanner thiếu graph hay graph source vốn sai? |
| `F4` | Một PURL của package OS thiếu distro qualifier | Có thể gắn nhầm advisory upstream/OS package không? |
| `F5` | License SPDX có declared và concluded khác nhau | CycloneDX có giữ hai mức evidence không? Nếu không, có loss report không? |
| `F6` | Một package dùng `NOASSERTION` ở SPDX | Importer có chuyển thành “license none” một cách sai nghĩa không? |
| `F7` | Scanner không tìm thấy converter binary | Cần file/binary analysis hoặc bổ sung evidence theo cơ chế được duyệt? |
| `F8` | Kubernetes Pod chỉ ghi `spec.containers[].image: tag` | Pod đã resolve digest nào? Khớp SBOM platform không? |
| `F9` | Registry có SBOM attachment nhưng signature chưa được verify | Bản BOM có thật sự gắn với image đang chạy và signer đáng tin không? |
| `F10` | Security dashboard báo “No vulnerabilities found” | Advisory DB/version/coverage/VEX có đủ để đưa ra kết luận không? |

**Giới hạn an toàn:** Lab chỉ dùng **image thử nghiệm hoặc image public được phép scan**, không tạo/khai thác CVE, không dump Kubernetes Secrets hay mượn quyền Docker/cluster admin ngoài phạm vi. Nếu chưa có access registry riêng, có thể phân tích **hai JSON fixtures minh họa** ở phần 4–5 và các bảng dữ liệu giả, nhưng không đánh dấu scan runtime `PASS`.

### 16.2. Nhiệm vụ 1 — xác định đối tượng được kiểm kê

Người học phải lập bảng:

| Đối tượng | Expected identity | Evidence/source | Lỗi có thể gặp |
| --- | --- | --- | --- |
| Image index | Digest index + tag được resolve | Registry/CI build record | Tag bị repoint |
| `linux/amd64` image | Manifest digest + platform | Registry inspect, image pull logs | Scan nhầm platform |
| `linux/arm64` image | Manifest digest + platform | Registry inspect, image pull logs | Thiếu native package khác |
| Application package | Name/version/commit/source path | Build provenance, package metadata | App version không đổi sau rebuild |
| OS package | Distro/origin/version/revision/arch | OS package DB và final-image scan | Gắn generic CPE sai |
| Python package | PURL/version/lockfile/installed evidence | Language package DB/lock | Dev dependency bị đưa vào runtime inventory |
| Copied binary | File path/checksum/source/build evidence | Artifact manifest/file scan | Không có package manager entry |

**Yêu cầu:** trình bày tại sao `tag` là **locator có thể thay đổi**, `image digest` là **content identity cho object cụ thể**, `SPDXID`/`bom-ref` là **local graph IDs**, còn PURL/CPE là **external package/product coordinates**. Không dùng các giá trị này thay thế lẫn nhau.

### 16.3. Nhiệm vụ 2 — tạo hai BOM từ cùng digest

Trong một **CI lab** có Syft/Trivy được cài, pin version của scanner, base image và image digest. Chọn một platform trước; nếu image đa platform, lặp cho platform còn lại theo tool support. Lệnh mẫu:

```bash
# IMAGE_REF phải được CI thay bằng manifest digest có thật.
# Không chạy nếu chưa có quyền registry hoặc chưa biết image/platform scope.
syft scan "$IMAGE_REF" \
  -o spdx-json=invoice-api.spdx.json

syft scan "$IMAGE_REF" \
  -o cyclonedx-json=invoice-api.cdx.json

# Đối chiếu bằng một tool khác trong lab nếu muốn điều tra coverage drift.
trivy image --format spdx-json \
  --output invoice-api.trivy.spdx.json "$IMAGE_REF"
```

Đầu ra thực tế được tạo trong **bài lab của người học**, không phải output đã chạy trong quá trình soạn bài này. Người học phải ghi **tool/version, image digest, platform, timestamp, scan mode và lỗi/timeout**. Không push registry image hoặc sửa deployment production chỉ để lấy BOM.

### 16.4. Nhiệm vụ 3 — kiểm tra cú pháp và nội dung

Thực hiện trên file lab:

```bash
# Kiểm JSON và nhận diện định dạng sơ bộ.
jq -e '.spdxVersion == "SPDX-2.3"' invoice-api.spdx.json
jq -e '.bomFormat == "CycloneDX" and .specVersion == "1.6"' invoice-api.cdx.json

# Validator CycloneDX 1.6 theo CLI version hỗ trợ.
cyclonedx validate --input-file invoice-api.cdx.json \
  --input-format json --input-version v1_6 --fail-on-errors
```

Nếu `syft` phát hành file CycloneDX version **khác 1.6** trong tool/version đang dùng, **đừng sửa `specVersion` bằng tay**. Chọn generator output version được hỗ trợ hoặc cập nhật validation/consumer contract sau khi xem compatibility. Với SPDX, dùng validator đúng version và graph checks. Khi validator chỉ pass JSON/schema, **không đánh dấu semantic parity pass**.

### 16.5. Nhiệm vụ 4 — so sánh graph/metadata có kiểm soát

Giả sử source SPDX khai:

```text
Document DESCRIBES InvoiceAPI
InvoiceAPI DEPENDS_ON ExampleCore
ExampleCore DEPENDS_ON ExampleUtils
```

Target CycloneDX hợp lệ về schema nhưng chứa:

```text
metadata.component = InvoiceAPI
components = [ExampleCore, ExampleUtils]
dependencies:
  InvoiceAPI -> ExampleCore
```

**Câu hỏi:** Có thể gọi hai BOM tương đương không? **Không**, vì edge `ExampleCore → ExampleUtils` đã mất, khiến transitive dependency graph không đầy đủ theo chứng cứ nguồn. Cần kiểm tra xem graph nguồn đúng hay sai, rồi yêu cầu converter giữ edge hoặc báo **`LOSS: dependency_edge`**. Nếu consumer yêu cầu đầy đủ graph, phải **NO_GO** cho bản convert đó ngay cả khi JSON schema pass.

Ghi các phép so sau trong báo cáo:

| Check | Điều cần so | Ví dụ expected | Observed ban đầu |
| --- | --- | --- | --- |
| `LAB-FMT-01` | Format/schema | SPDX 2.3 và CycloneDX version được chấp nhận | `NOT_RUN` |
| `LAB-ID-01` | PURL/name/version/origin | `example-core` và `example-utils` có identity ổn định | `NOT_RUN` |
| `LAB-REL-01` | Root và `DESCRIBES` mapping | InvoiceAPI root đúng | `NOT_RUN` |
| `LAB-REL-02` | Direct dependency edges | `InvoiceAPI→Core`, `Core→Utils` được giữ | `NOT_RUN` |
| `LAB-LIC-01` | License declared/concluded | Không tự mất mức evidence | `NOT_RUN` |
| `LAB-UNK-01` | NOASSERTION/unknown | Không chuyển thành NONE/verified | `NOT_RUN` |
| `LAB-OCI-01` | Subject digest và architecture | Khớp actual image được scan | `NOT_RUN` |
| `LAB-TOOL-01` | Generator/version/scan source | Có metadata để reproduce | `NOT_RUN` |
| `LAB-SEC-01` | Secrets/internal metadata | Không có token, private URL hoặc signing key | `NOT_RUN` |
| `LAB-IMP-01` | Consumer import | Các components và edges critical được đọc đủ | `NOT_RUN` |

### 16.6. Nhiệm vụ 5 — phân tích discrepancy package OS và copied binary

Nếu một package OS có PURL `pkg:deb/...` nhưng thiếu distro qualifier, xác nhận package manager/distro/revision và generator tool support; **không bịa qualifier**. Nếu copied converter binary thiếu package entry, xem liệu scan ở mức file/hash/binary có xác minh được tên/version/vendor không. Khi chưa biết, có thể giữ một inventory entry với **origin/evidence và confidence thấp** nếu model hỗ trợ; **không tự tạo PURL hợp lệ giả** để làm dashboard nhận package.

Đối với multi-platform, lặp kiểm tra OS/native libraries trên amd64 và arm64; không gán SPDX/CycloneDX output của một platform lên cả index trừ khi có data model + evidence được consumer hiểu. Một thành phần khác **bản kiến trúc** có thể cùng version nhưng hash khác; đừng dùng checksum so bytewise như phép kiểm tra package version duy nhất.

### 16.7. Nhiệm vụ 6 — gắn với Kubernetes và vận hành

Trong cluster lab, kiểm tra Pod status `imageID` và đối chiếu release records; đừng đọc toàn bộ env/Secret vào report. Lập bảng:

| Workload | Container role | Resolved digest | Platform | SBOM artefact | Trust/validation status |
| --- | --- | --- | --- | --- | --- |
| `invoice-api` | main app | `NOT_VERIFIED` | `NOT_VERIFIED` | `NOT_VERIFIED` | `INCONCLUSIVE` |
| `invoice-api` | log sidecar nếu có | `NOT_VERIFIED` | `NOT_VERIFIED` | `NOT_VERIFIED` | `INCONCLUSIVE` |
| `invoice-api` | init container nếu có | `NOT_VERIFIED` | `NOT_VERIFIED` | `NOT_VERIFIED` | `INCONCLUSIVE` |

Kiểm tra scan/attestation pass trước khi cung cấp cho downstream vulnerability platform. Nếu không có Pod/registry access, không được suy `imageID` từ Dockerfile hay Helm chart một cách chắc chắn; ghi gap và người có thể cung cấp evidence hợp lệ.

### 16.8. Nhiệm vụ 7 — phân tích rủi ro và quyết định

Học viên viết **risk register** cho ít nhất năm kịch bản: scan nhầm platform, mất graph edge khi convert, PURL OS thiếu qualifier, license inference sai, SBOM sai digest, copied binary bị bỏ sót, hoặc registry referrer không được verify. Với từng kịch bản, ghi **actor/T0 hoặc nguyên nhân, preconditions, tác động C/I/A, kiểm soát, test/evidence, residual risk, owner và quyết định**.

Một ví dụ quyết định có điều kiện:

| Phát hiện | Quyết định minh họa | Lý do |
| --- | --- | --- |
| SPDX schema pass, CycloneDX mất critical edge | **NO_GO cho việc dùng CycloneDX để đánh giá transitive dependencies** | Consumer thiếu graph cần thiết, phải fix/report loss |
| Hai BOM khác package counts do scope source vs final image rõ ràng | **INCONCLUSIVE** cho parity; giải thích và đối chiếu scope | Không nhất thiết generator nào sai |
| BOM signed nhưng subject digest khác image chạy | **NO_GO** cho attestation trust | Không chứng minh inventory thuộc đúng artefact |
| Package origin chưa biết nhưng là copied binary có evidence khác | **CONDITIONAL_GO** chỉ khi scope/risk owner cho phép và có remediation | Phải ghi độ không chắc chắn, không tạo PURL giả |
| Schema/graph/subject/consumer import đều pass và coverage được đo | Có thể xét **GO** theo policy | Evidence đủ trong phạm vi được duyệt, không chứng minh zero CVEs |

### 16.9. Mẫu rubric chấm bài

| Tiêu chí | Đạt khi |
| --- | --- |
| **SPDX và CycloneDX** | Phân biệt version, cấu trúc, root, IDs và dependency semantics |
| **Identity** | Phân biệt SPDXID/bom-ref/PURL/CPE/OCI digest, có platform awareness |
| **Coverage** | Nhận diện OS vs app vs vendored/build/runtime packages, biết nguồn evidence |
| **Mapping** | Giữ root, graph direction, version qualifiers và declared/concluded license hoặc báo loss |
| **Validation** | Parse, schema, internal refs, subject, integrity và consumer import được test riêng |
| **Security** | Không in secrets, verify signer/subject, không nhầm signed với correct/completed |
| **Vulnerability** | Không coi SBOM là VEX, không kết luận zero CVEs từ inventory trống |
| **Operations** | Mapping Pods/registry digests, có owner, incident/rebuild/advisory trigger |

### 16.10. Gherkin mô tả acceptance tests

```gherkin
Feature: Interoperable and trustworthy container SBOM exchange

Scenario: Producer creates two BOM formats from the same OCI image
  Given a trusted CI build with an immutable image manifest digest
  And the build platform and generator versions are recorded
  When the final image is scanned into SPDX and CycloneDX outputs
  Then both outputs declare supported format/schema versions
  And the subject metadata binds both BOMs to the same approved image
  And the expected application and OS package classes are represented

Scenario: Conversion preserves graph meaning
  Given an SPDX fixture where InvoiceAPI depends on ExampleCore
  And ExampleCore depends on ExampleUtils
  When the converter produces a CycloneDX BOM
  Then both dependency edges are represented with valid refs
  And critical license and identity information is retained or reported lost
  And the consumer does not claim complete graph if edges are missing

Scenario: A signed but mismatched BOM cannot justify deployment
  Given an approved image with digest A
  And an authentic SBOM attestation whose subject is digest B
  When the deployment policy evaluates the SBOM for digest A
  Then subject verification fails
  And the release is blocked for that association

Scenario: Runtime inventory covers all required Pod container roles
  Given a Kubernetes Pod with main and sidecar images
  When the inventory service resolves their actual image IDs
  Then each image is correlated to its own SBOM by digest and platform
  And a missing sidecar SBOM is reported as incomplete coverage
```

Các scenarios chỉ là **đặc tả kỳ vọng**. Không điền kết quả `PASS` nếu test harness chưa chạy, nguồn image không có quyền hoặc tool version chưa tương thích.

## 17. Những nhầm lẫn thường gặp khi trao đổi SPDX/CycloneDX

| Nhận định chưa đúng | Vì sao sai/thiếu điều kiện | Cách xử lý đúng |
| --- | --- | --- |
| “SPDX và CycloneDX là hai đuôi file JSON.” | Chúng có **mô hình dữ liệu/schema** khác nhau | Parse theo format/version rồi map cấu trúc/relationships |
| “Đổi `spdxVersion` là nâng từ SPDX 2.3 lên 3.x.” | SPDX 3.x có model/profiles/serialization khác | Dùng converter và validator đúng phiên bản |
| “CycloneDX mới là 1.6 nên mọi consumer hiểu 1.7.” | Tool có thể chỉ hỗ trợ một version hoặc subset fields | Pin compatibility matrix; validate output/consumer import |
| “CycloneDX 1.7 có thể đọc bằng validator 1.6 nếu bỏ fields lạ.” | Bỏ fields có thể làm mất ý nghĩa hoặc phạm schema | Chọn schema thật, convert có loss report nếu cần |
| “SPDXID và PURL là cùng một loại định danh.” | SPDXID là **local element reference**; PURL mô tả package ecosystem | Giữ cả element ID và package external coordinates |
| “CycloneDX `bom-ref` bắt buộc là PURL.” | `bom-ref` là khóa nội bộ, có thể đặt khác PURL | Bảo đảm unique refs và `purl` đúng field khi có |
| “Tag `app:1.0` đủ để gắn BOM với image.” | Tag có thể bị repoint hoặc rebuild cùng version | Dùng resolved OCI digest/platform và trust binding |
| “Digest của image index bằng digest image amd64.” | Index và platform manifests là **khác objects** | Lưu parent index và leaf manifest digests khi multiarch |
| “Một SBOM cho AMD64 cũng mô tả ARM64.” | Native libraries/OS packages có thể khác | Scan từng platform hoặc mô hình aggregate có scope rõ |
| “Có component trong BOM nghĩa app thực sự gọi nó.” | Inventory presence không chứng minh reachability | Dependency graph, runtime analysis/VEX nếu cần |
| “Hai packages cùng image nghĩa A phụ thuộc B.” | `CONTAINS`/co-location khác `DEPENDS_ON` | Chỉ thêm edge có evidence và đúng direction |
| “Graph có 150 nodes ở hai BOM nghĩa tương đương.” | Có thể đổi package/edges/IDs mà count vẫn như nhau | So identities, direct edges, root, licenses và scope |
| “Converter trả exit 0 thì không mất metadata.” | Converter có thể bỏ fields unsupported không fail | Loss report, fixture semantic comparison và import tests |
| “License `NOASSERTION` nghĩa mã nguồn không có license.” | Nó thể hiện **không đưa ra khẳng định** | Giữ uncertainty, triage evidence và review legal |
| “License declared chính là concluded.” | Upstream declaration khác kết quả phân tích | Bảo toàn mức bằng chứng hoặc báo loss khi convert |
| “PURL đủ để quét mọi distro package CVE chính xác.” | Distro release/arch/qualifiers/advisory source có ý nghĩa | Verify origin/qualifiers và tool intelligence |
| “CPE có thể tạo tự động từ tên package bất kỳ.” | Có thể gán nhầm product/upstream/distro | Dùng mapping đáng tin; để unknown khi không xác minh |
| “Có checksum thì chắc chắn đúng image.” | Hash của package/file khác OCI manifest; có thể là placeholder | Xác minh **bytes của object** được hash và digest binding |
| “SPDX `filesAnalyzed: false` có nghĩa không scan gì cả.” | Trường chỉ nói về file analysis của package đó | Kiểm định phạm vi packages/files và scan methodology |
| “SBOM không có CVE nghĩa không có vulnerability.” | SBOM là inventory, scan DB/time/reachability nằm ngoài | Re-evaluate advisories, vulnerability scan và VEX đúng scope |
| “Trivy nhập BOM từ công cụ khác có kết quả y hệt.” | Custom metadata/detection context có thể ảnh hưởng matching | Kiểm tool compatibility và so findings với original scan |
| “Signed SBOM chắc chắn đủ và đúng.” | Signature chứng minh integrity/identity theo trust policy, không bảo đảm coverage | Schema/semantic/coverage/subject checks riêng |
| “OCI referrer luôn đi cùng `docker pull`.” | Registry/client support và fetch behavior khác nhau | Kiểm riêng discover/fetch/verify/retention của SBOM |
| “Dockerfile `COPY` là nguồn đủ cho tất cả runtime dependency.” | Base OS, package manager, dynamically loaded components và volumes có thể thiếu | Scan final artefact và bổ sung runtime inventory nếu cần |
| “Tool thấy nhiều package hơn luôn tốt hơn.” | Có thể gồm false positives hoặc build-only packages | So evidence, duplicates, subject/scope |
| “Không scan được image thì tạo BOM rỗng để CI xanh.” | Empty inventory có thể che gaps nguy hiểm | Fail/`INCONCLUSIVE`, lưu scanner error và retry hợp lệ |
| “File schema-valid là hoàn tất validation.” | Graph IDs, subject, hashes, license accuracy còn sai | Thêm semantic tests, trust and coverage gates |
| “SBOM được phép publish public vì không có password.” | Có thể lộ private packages, versions và topology | Phân quyền disclosure và công bố mức completeness đúng |

## 18. Ứng phó khi phát hiện SBOM sai, thiếu hoặc gắn nhầm

### 18.1. Phân biệt lỗi dữ liệu và dấu hiệu bị can thiệp

**Tình huống:** Vulnerability platform vừa báo “no affected images” với một advisory mới; SRE xác nhận Pod dùng package nghi ngờ qua evidence từ runtime/image. Có thể là:

- SBOM scan sai **image digest/platform**, hoặc tag đã đổi.
- Package PURL/CPE thiếu distro version hoặc nằm trong binary không được scanner nhận diện.
- Converter bỏ component/dependency edge mà không báo loss.
- Backend không hỗ trợ format/version mới và **im lặng bỏ fields**.
- Advisory DB chưa cập nhật/không gồm distro advisory.
- Một actor đã sửa artefact/đổi subject referrer/CI config hoặc scanner bị can thiệp.

**Không tự kết luận attacker đã xâm nhập** trước khi có bằng chứng, nhưng cũng không đóng sự cố chỉ vì scanner báo 0 findings. Triager cần lưu **digest, scanner/validator versions, artifacts, logs và registry/cluster audit** trong môi trường có quyền phù hợp.

### 18.2. Playbook theo giai đoạn

| Giai đoạn | Hành động | Đầu ra cần có |
| --- | --- | --- |
| **1. Xác nhận** | Xác định image digest/index+platform, package nghi vấn, generator/tool version, BOM nguồn và phiên bản convert | Timeline và actor/artefact chính xác, không chỉ tag |
| **2. Giữ bằng chứng** | Lưu có kiểm soát source BOM, converted BOM, signatures, validator/loss reports, CI run và registry audit | Snapshot đủ để reproduce và kiểm tra tampering |
| **3. Giảm ảnh hưởng** | Nếu policy yêu cầu, tạm dừng promotion/rollout dựa trên BOM sai; không tự force-delete production Pods | Quyết định containment theo risk/availability |
| **4. Tìm nguyên nhân** | So PURLs, qualifiers, package source, graph, license, hash và subject binding | Phân loại parser/metadata/coverage/trust issue |
| **5. Khắc phục** | Re-scan đúng digest; sửa/pin converter; bổ sung detection policy/metadata theo evidence | BOM mới hoặc loss report được kiểm chứng |
| **6. Kiểm integrity** | Verify signer/subject, audit CI/registry mutations và quyền actor | Xác định bug vs suspicious tampering; IR nếu cần |
| **7. Đồng bộ consumer** | Gửi lại BOM đúng version, invalidate stale inventory, làm lại advisory matching | Backend import pass, findings cập nhật, no silent loss |
| **8. Rà soát workload** | Đối chiếu image digests đang chạy và remediation/rollout thực tế | Biết Pods nào còn affected hoặc inconclusive |
| **9. Hậu kiểm** | Sửa CI gates, regression fixtures, access controls, alerting và owner | Prevention plan, review trigger và deadline |

### 18.3. Nếu có dấu hiệu artefact bị tráo

Khi checksum/signature/attestation subject không khớp hoặc registry audit có push/attach từ identity bất thường, xử lý như **possible supply chain integrity incident**: giới hạn quyền publish, bảo toàn logs, xác định phạm vi image/SBOM digests, điều tra signer/CI/service credentials, rotate/revoke nếu có evidence lộ và rebuild/phát hành từ pipeline tin cậy khi cần. Không chỉ chỉnh một trường JSON để “đúng digest” nếu nguyên nhân có thể là tampering.

Một image vẫn có thể chạy bình thường khi SBOM bị thay; vì vậy việc service health check xanh **không loại trừ** lỗi supply chain metadata. Ngược lại, một lỗi mapping package không chứng minh ngay có malware trong image: cần evidence riêng về artefact integrity.

### 18.4. Nếu BOM bị lộ thông tin nội bộ

SBOM có thể tiết lộ private package versions, internal registry URL hoặc topology. Nếu file được xuất public trái policy, cần đánh giá **bản nào đã được tải/xem**, hạn access, xét secret/credential trong references/comments/properties, rotate nếu có secret thật, chuẩn hóa cách tạo scoped BOM và cập nhật disclosure controls. **Không lưu raw credentials trong incident report**; dùng artefact IDs/digests và case management restricted.

### 18.5. Báo cáo incident minh họa

```yaml
# Báo cáo nội bộ minh họa, không thuộc SPDX/CycloneDX format.
incident_id: SBOM-MISMATCH-DEMO-01
subject_image_digest: REPLACE_WITH_VERIFIED_DIGEST
platform: linux/amd64
producer_format: SPDX-2.3-JSON
consumer_format: CycloneDX-1.6-JSON
detected_symptom: missing_dependency_edge_in_consumer
confirmed_exposure: NONE_CONFIRMED_YET
inherent_risk: NOT_SCORED
evidence:
  original_bom_digest: REPLACE_WITH_BOM_DIGEST
  converted_bom_digest: REPLACE_WITH_BOM_DIGEST
  converter_version: REPLACE_WITH_VERSION
  registry_audit_reference: REPLACE_WITH_RESTRICTED_REFERENCE
checks:
  source_subject_match: NOT_RUN
  target_subject_match: NOT_RUN
  graph_parity: NOT_RUN
  signer_verification: NOT_RUN
  consumer_reimport: NOT_RUN
decision: INCONCLUSIVE
owner: supply-chain-security
remediation_due: REPLACE_WITH_APPROVED_DATE
```

Không đổi trạng thái `NOT_RUN` thành PASS vì có một screenshot dashboard đẹp. Mọi finding/incident phải liên kết **đúng image digest, version tool, thời điểm và evidence**; không đính kèm SBOM chứa thông tin riêng tư vào kênh công cộng.

## 19. Checklist triển khai và audit trao đổi SBOM

### 19.1. Subject, phạm vi và nguồn dữ liệu

- [ ] Biết BOM mô tả **source, build, post-build final image, image index/platform, runtime workload** hay nhóm artefact khác.
- [ ] Có **OCI image digest bất biến**, repository và platform được xác minh; không chỉ ghi mutable tag hoặc app version.
- [ ] Với image multi-platform, biết BOM áp vào index digest hay từng platform manifest; không dùng một bản amd64 cho arm64 khi chưa có evidence.
- [ ] Đã định nghĩa mức coverage: **OS packages, application libraries, vendored code, copied binaries, dynamic/runtime components, build-only**.
- [ ] Generator và scan flags/version được pin và lưu; có source of truth/commit/build ID khi phù hợp.
- [ ] Những phạm vi chưa kiểm kê được ghi **unknown/incomplete** với owner, không âm thầm xóa khỏi report.
- [ ] Không đưa build-only packages của multi-stage vào runtime BOM như thể chúng đang có trong final image.

### 19.2. Chọn schema và định danh

- [ ] Bản SPDX có `spdxVersion` đúng; SPDX 2.3 JSON không bị đọc như SPDX 3.x JSON-LD.
- [ ] Bản CycloneDX có `bomFormat`/`specVersion` đúng và validator tương ứng 1.6/1.7 (theo consumer contract).
- [ ] `documentNamespace`/`SPDXID` hoặc `serialNumber`/`bom-ref` có ngữ nghĩa đúng, refs duy nhất và không dangling.
- [ ] Root component/subject được mô tả đúng; document/metadata không bị nhầm là một thư viện runtime.
- [ ] PURL được tạo theo ecosystem/namespace/version/qualifiers đúng; không tự bỏ distro revision hoặc architecture.
- [ ] CPE chỉ khai khi có evidence mapping hợp lệ; không giả CPE từ chuỗi package name.
- [ ] Checksums sử dụng algorithm và **bytes của đúng object**; phân biệt image manifest, index, layer, package và SBOM digest.
- [ ] Unknown license/version/origin không bị điền giá trị bịa để vượt dashboard validation.

### 19.3. Graph, license và chuyển đổi format

- [ ] Relationships `DESCRIBES`, `DEPENDS_ON`, `CONTAINS` và các kiểu khác được giữ **đúng chiều và đúng nghĩa**.
- [ ] CycloneDX `dependencies` có ref hợp lệ; root và direct/transitive graph được test với known fixture.
- [ ] Mapping SPDXID↔bom-ref ghi rõ; việc deduplicate component không làm mất occurrence/distro/arch context.
- [ ] SPDX declared/concluded license và các evidence liên quan được bảo toàn hoặc báo loss; không biến `NOASSERTION` thành `NONE`.
- [ ] Các trường services, vulnerabilities/VEX, files, hashes, external references, annotations/properties có **loss policy** khi tool không hỗ trợ.
- [ ] Converter được pin version, có loss report và regression tests; không tin mỗi exit code 0.
- [ ] Round-trip check so semantic graph/identities/critical metadata, không bắt byte-for-byte equality của JSON.
- [ ] Importer đã được test: đọc đủ PURLs, edges, licenses và subject mapping, không chỉ HTTP 200/“import successful”.

### 19.4. CI/registry trust và Kubernetes

- [ ] Final image được kiểm kê bằng digest trong **trusted CI**; untrusted PR không có signing/push credentials production.
- [ ] Scan input, generator output và artefacts được giữ trong pipeline có access controls, không lộ Docker registry credential vào log/URL.
- [ ] Schema validation, semantic ref validation, subject verification và coverage gate chạy trước publish.
- [ ] SBOM/attestation được ký/verify theo release policy, đảm bảo đúng **subject digest và danh tính phát hành**.
- [ ] Registry/artefact store có fetch/retention/access policy, hỗ trợ referrers/attachments theo toolchain thật.
- [ ] Kubernetes inventory nối imageIDs/manifest digests từ **main/init/sidecar containers** với BOM tương ứng, không chỉ lấy `spec.image` tag.
- [ ] VEX/vulnerability advisory được cập nhật độc lập SBOM; không tuyên bố SBOM không có CVE là không có lỗ hổng.
- [ ] Runtime hardening, seccomp/LSM, non-root/rootless, secrets, IAM/RBAC, network và monitoring được đánh giá **ngoài SBOM**.

### 19.5. Validation, chất lượng và xử lý sự cố

- [ ] Positive tests chứng minh **generate/validate/convert/import** hoạt động với một fixture đủ OS/app/graph/license.
- [ ] Negative tests chứng minh sai schema, duplicate/dangling refs, mất edge critical, sai OCI subject và unsupported version bị chặn hoặc báo rõ.
- [ ] Đã so package identity sets/edges, không chỉ tổng số components hoặc kích thước file.
- [ ] Có thử mismatch amd64/arm64 và mutable tag rebuild cùng app version.
- [ ] Có test container registry scan permissions và không in token, private URL hoặc secret qua generated metadata.
- [ ] Có report `expected`, `observed`, tool version, image digest/platform, scope, timestamp và owner; `NOT_RUN` không trở thành PASS.
- [ ] Incident playbook xử lý missing/false package, graph loss, SBOM tampering, mis-binding, credential/metadata disclosure.
- [ ] Có trigger re-evaluate khi **new image digest, scanner/converter/schema change, new advisory, new runtime deployment, base image patch**.
- [ ] Có người duyệt residual risk/exception, scope/expiry/remediation và cách thông báo tới consumer/đối tác nếu SBOM sai.

## Tài liệu kỹ thuật tham khảo

Những tài liệu dưới đây được sử dụng để định hướng cấu trúc và kiểm tra **tính tương thích theo phiên bản thực tế**. Khi triển khai, đối chiếu đúng toolchain và schema thay vì sao chép output khác version:

1. [SPDX Specification 2.3.1 — tài liệu mô hình SPDX 2.3](https://spdx.github.io/spdx-spec/v2.3/).
2. [SPDX 2.3.1 — Package Information, Files Analyzed, checksums](https://spdx.github.io/spdx-spec/v2.3.1/package-information/).
3. [SPDX 3.0.1 — Model and serializations](https://spdx.github.io/spdx-spec/v3.0.1/serializations/).
4. [CycloneDX — Specification Overview, versions và media types](https://cyclonedx.org/specification/overview/).
5. [CycloneDX v1.6 JSON Schema (official repository)](https://github.com/CycloneDX/specification/blob/master/schema/bom-1.6.schema.json).
6. [CycloneDX v1.7 JSON Reference](https://cyclonedx.org/docs/1.7/json/).
7. [CycloneDX CLI — validation và conversion operations](https://github.com/CycloneDX/cyclonedx-cli).
8. [Syft — output formats và SBOM generation](https://oss.anchore.com/docs/guides/sbom/formats/).
9. [Syft — command line reference, conversion cautions](https://oss.anchore.com/docs/reference/syft/cli/).
10. [Trivy — SBOM generation](https://trivy.dev/docs/latest/supply-chain/sbom/).
11. [Trivy — SBOM scanning và lưu ý về custom metadata](https://trivy.dev/docs/dev/docs/target/sbom/).
12. [Package URL specification (PURL)](https://github.com/package-url/purl-spec).
13. [OCI Image Specification](https://github.com/opencontainers/image-spec).
14. [Kubernetes — Image concept và image references](https://kubernetes.io/docs/concepts/containers/images/).

## Kết luận

**SPDX và CycloneDX cùng phục vụ mục tiêu trao đổi dữ liệu thành phần phần mềm, nhưng chúng không phải hai cách đặt tên cho cùng một JSON.** SPDX 2.3 tổ chức document, packages/files và relationships; CycloneDX 1.6 tổ chức BOM metadata, components, services và dependency graph. Các phiên bản mới như SPDX 3.x hoặc CycloneDX 1.7 có mô hình/tính năng và cách serialization cần được **thống nhất, version-pin và validate**. Những thứ quan trọng nhất khi chuyển đổi là **subject digest, package identity, root, quan hệ phụ thuộc, license/evidence, coverage và dữ liệu không ánh xạ được**.

Trong `DEVSECOPS_CONTAINER_SECURITY`, một pipeline SBOM đáng tin không chỉ xuất file `sbom.json` mà phải **quét đúng final image/platform → gắn đúng OCI subject digest → tạo SPDX/CycloneDX hợp version → kiểm tra schema và ngữ nghĩa → báo mất dữ liệu khi convert → bảo vệ tính toàn vẹn/nguồn gốc → phát hành và nhập thành công → liên kết với Pod thực tế và cập nhật theo advisories mới**. Khi thiếu bằng chứng, phải công khai phạm vi và trạng thái `INCONCLUSIVE`, không tạo giả một dependency, PURL, CPE hay license để làm dashboard xanh. Chính **khả năng trao đổi dữ liệu mà không đánh mất ngữ nghĩa và không gắn sai artefact** mới làm SBOM hữu ích cho quét lỗ hổng, compliance, bảo vệ registry, vận hành Kubernetes và ứng phó sự cố.

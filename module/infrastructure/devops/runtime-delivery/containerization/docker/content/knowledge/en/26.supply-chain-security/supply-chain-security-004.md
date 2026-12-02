# Danh mục thành phần phần mềm (SBOM) phục vụ kiểm kê phụ thuộc

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **Software Bill of Materials (SBOM)** là gì, đối tượng nào được kiểm kê và tại sao bản kê phải gắn với **một phần mềm/image cụ thể tại một thời điểm**.
- Phân biệt SBOM với **lockfile**, **vulnerability scan**, **VEX**, **image signature**, **provenance attestation** và **runtime inventory**.
- Đọc các trường quan trọng: tác giả SBOM, nhà sản xuất/supplier, tên package, version, loại hệ sinh thái, identifier (`purl`/CPE), checksum, license, quan hệ phụ thuộc và thời điểm tạo.
- Hiểu cách SPDX và CycloneDX biểu diễn package/component/relationship, cũng như vì sao **có tệp JSON** chưa đồng nghĩa bản kê đầy đủ hoặc chính xác.
- Xác định phạm vi **OS packages**, **application dependencies**, direct/transitive dependencies, binary thủ công, multi-stage build và image đa kiến trúc.
- Biết cách tạo SBOM của Docker image bằng **Docker Scout**, **Syft** hoặc **BuildKit SBOM attestation**, cùng điều kiện của từng công cụ và image store.
- Xây lab Dockerfile nhỏ có một dependency Python rõ ràng, tạo bản kê SPDX/CycloneDX, kiểm tra metadata và đối chiếu với package thực có trong image.
- Thiết kế quy trình lưu trữ, định danh, cập nhật, so sánh và tra cứu SBOM khi có CVE hoặc thay đổi bản phát hành.
- Đánh giá chất lượng SBOM theo **coverage, completeness, accuracy, freshness và khả năng liên kết với image digest**, không đánh giá chỉ theo số lượng package.
- Áp dụng các bước CI/CD và chính sách release nhằm phục vụ kiểm kê phụ thuộc mà không làm lộ bí mật hoặc đánh đồng SBOM với chứng cứ phần mềm an toàn tuyệt đối.

## 1. SBOM giải quyết câu hỏi nào?

Một Docker image thường được đóng gói từ nhiều nguồn:

- Base image chứa thư viện hệ điều hành và công cụ runtime.
- Dependencies được cài bằng `apk`, `apt`, `pip`, `npm`, Maven, Gradle hoặc công cụ khác.
- Mã ứng dụng, binary do đội phát triển biên dịch.
- Thư viện đi kèm trong JAR, wheel, node_modules hoặc binary liên kết tĩnh.
- File copy từ build stage, artifact do CI tạo ra hoặc thành phần nhà cung cấp khác cung cấp.

Khi xuất hiện thông báo “thư viện X có lỗ hổng mới”, câu hỏi đầu tiên thường là: **Bản phát hành và môi trường nào đang chứa X?**

Nếu tổ chức chỉ ghi:

~~~text
service = payment-api
image = registry.example.org/team/payment-api:prod
~~~

thì thông tin chưa đủ: tag `prod` có thể được trỏ lại sang image khác, và người vận hành không biết package nào đã đi vào image.

SBOM là **danh mục có cấu trúc, máy đọc được** để mô tả các thành phần phần mềm và quan hệ của chúng trong một artifact/sản phẩm. Nó giúp trả lời:

1. **Chúng ta đang có gì?** Package, version, identifier, thành phần do ai cung cấp.
2. **Nó nằm ở đâu?** Image digest, ứng dụng, service/release, nền tảng CPU/OS.
3. **Quan hệ với thành phần khác thế nào?** Direct/transitive, contains, depends on.
4. **Khi có cảnh báo mới, tìm ai cần xử lý?** Owner, deployment, bản có phụ thuộc liên quan.
5. **Cần kiểm tra tiếp điều gì?** CVE, giấy phép, nguồn gốc, khả năng khai thác, bản vá.

**SBOM là dữ liệu kiểm kê, không phải kết luận rằng software đang an toàn.**

## 2. Hình dung vị trí SBOM trong chuỗi cung ứng Docker

~~~mermaid
flowchart LR
    SRC["Source + lockfiles"] --> BUILD["Dockerfile / BuildKit"]
    BASE["Base image"] --> BUILD
    DEP["OS và app packages"] --> BUILD
    BUILD --> IMG["OCI image + digest"]
    BUILD --> SBOM["SBOM theo artifact/platform"]
    IMG --> REG["Registry"]
    SBOM --> REG
    REG --> DEPLOY["Deploy / runtime inventory"]
    SBOM --> INDEX["Inventory / policy / CVE matching"]
    DEPLOY --> INDEX
    ADV["Security advisories / VEX"] --> INDEX
    INDEX --> OWNER["Owner triage + remediation"]
~~~

SBOM có thể được tạo khi **build** hoặc bằng cách **quét artifact có sẵn**. Các phương thức có thế mạnh khác nhau:

- **Build-time:** có thêm ngữ cảnh build stage và dependency dùng để tạo artifact, nếu scanner/cấu hình thu thập.
- **Artifact-time:** kiểm tra nội dung image đã đóng gói, hữu ích khi nhận image từ nhà cung cấp.
- **Runtime inventory:** nối image digest và deployment/service hiện có; không phải lúc nào cũng tương đương SBOM của image.

Một sơ đồ kiểm kê tốt nối được ba khóa: **component identity → image digest/platform → deployment/owner**.

## 3. SBOM không phải danh sách package từ một lệnh duy nhất

Bạn có thể chạy:

~~~bash
docker run --rm alpine:3.21 apk info
~~~

Lệnh liệt kê các package mà Alpine package manager nhận diện **trong container đó**. Nó hữu ích, nhưng chưa chắc bao gồm:

- Python packages được cài bằng pip.
- Binary được `COPY` trực tiếp từ một stage khác.
- Library bên trong executable/JAR có metadata riêng.
- Dependency đã được statically linked.
- Package được đưa vào từ đường dẫn thủ công không đăng ký với package manager.
- Dependency cần để **build** image nhưng không tồn tại ở final stage.

Một công cụ tạo SBOM chuyên dụng cố gắng kết hợp nhiều cataloger để phát hiện các loại package khác nhau. Tuy vậy, **không scanner nào tự động bảo đảm tìm được mọi thành phần**, đặc biệt nếu binary bị strip metadata hoặc được copy không có thông tin nhận diện.

### Một inventory thường có nhiều lớp

| Lớp | Ví dụ | Nguồn phát hiện |
| --- | --- | --- |
| OS packages | `musl`, `busybox`, `openssl`. | `apk/dpkg/rpm` metadata, file patterns. |
| Language packages | `requests`, `idna`, `log4j`, `lodash`. | pip metadata, lockfile, JAR/POM, npm metadata. |
| Native binaries | Executable nội bộ, thư viện *.so. | File analyzer, build metadata, binary/source mapping. |
| Build tools | Compiler, linker, test/build plugins. | Build-stage scan, CI/source manifest. |
| Application source | First-party code và modules. | Source manifest/build provenance, đôi khi phải khai báo riêng. |
| External services | SaaS API, managed DB. | Inventory/service graph khác; có chuẩn hỗ trợ mô tả services nhưng scanner image không tự biết hết. |

**Đừng nhầm “không xuất hiện trong SBOM” với “chắc chắn không có trong sản phẩm”.**

## 4. Phải xác định đối tượng (scope) trước khi kiểm kê

Ví dụ cùng một repository `order-api` có thể có:

~~~text
Repository source
├── web image (python runtime)
├── worker image (ffmpeg + app)
├── builder image (compiler, test tools)
└── deployment (web + worker + database)
~~~

Nếu yêu cầu “SBOM của order-api”, phải hỏi rõ:

- **Image nào?** Web, worker, build stage hay cả bộ sản phẩm?
- **Version nào?** Image tag, manifest digest, commit, release?
- **Platform nào?** `linux/amd64`, `linux/arm64` hay image index nhiều platform?
- **Thành phần nào?** Final runtime, build-time dependencies, source/transitive dependencies?
- **Thời điểm nào?** Scan khi build, sau push, sau cập nhật image?

### Một SBOM cho runtime image chưa thay thế SBOM cho toàn hệ thống

API image không chứa server PostgreSQL nếu DB được chạy bằng **một container khác**. Nếu bạn chỉ quét API image, PostgreSQL **không phải package bên trong API image**, dù hệ thống ứng dụng phụ thuộc vào DB để hoạt động.

Một inventory hệ thống có thể **tổng hợp nhiều SBOM theo artifact** và quan hệ service/deployment; không được sửa SBOM API thành “API chứa PostgreSQL” chỉ vì hai service trao đổi dữ liệu.

## 5. SBOM, lockfile, vulnerability scan, VEX, provenance, signature

| Đối tượng | Câu hỏi chủ yếu | Không thay thế được |
| --- | --- | --- |
| **SBOM** | Những thành phần/phụ thuộc nào được ghi nhận trong artifact? | Scan CVE, tính xác thực, bằng chứng đúng build. |
| **Lockfile** | Dependency graph/phiên bản được resolver chọn khi cài/build. | Bản kê chính xác nội dung final image, OS packages, file copy thủ công. |
| **Vulnerability scan** | Thành phần cụ thể có trùng advisory/CVE nào không? | Chứng minh mọi lỗi được phát hiện hoặc đang exploitable. |
| **VEX** | Nhà cung cấp/đơn vị phân tích tuyên bố trạng thái ảnh hưởng/khả năng khai thác của một CVE đối với sản phẩm. | SBOM đầy đủ hoặc bằng chứng vô hại tự động. |
| **Build provenance** | Ai/cái gì, từ nguồn và quy trình nào đã tạo artifact? | Danh sách toàn bộ phụ thuộc nếu không có SBOM. |
| **Digital signature** | Chữ ký có khớp content/identity và khóa tin cậy không? | Chứng minh nội dung an toàn hoặc kê khai đầy đủ. |
| **Runtime inventory** | Artifact nào thực sự đang chạy ở môi trường nào? | Danh sách package nếu không liên kết SBOM. |

**Ba câu cần tách riêng:**

1. `SBOM cho biết có package X`.
2. `Scanner báo X có thể liên quan CVE-Y`.
3. `Đơn vị vận hành xác minh bản phát hành có chịu ảnh hưởng và phải khắc phục không`.

Chúng nằm trong **một chuỗi phân tích**, không phải ba cách diễn đạt cùng một kết quả.

## 6. Các trường tối thiểu phục vụ kiểm kê phụ thuộc

Một bản kê có ích thường cần:

| Nhóm thông tin | Câu hỏi/giá trị | Điều cần chú ý |
| --- | --- | --- |
| **SBOM author/creator/tool** | Ai/tổ chức hay công cụ nào tạo file này? | Tool và nhà sản xuất phần mềm có thể khác nhau. |
| **Created timestamp** | Được tạo khi nào? | Không phải ngày phát hành của mọi package. |
| **Primary artifact** | SBOM mô tả image/application nào? | Gắn với image digest và platform. |
| **Supplier/producer** | Ai cung cấp/đóng gói package? | Không luôn trùng tác giả ứng dụng hoặc người tạo SBOM. |
| **Component name + version** | Package tên gì, version nào? | Cần namespace/ecosystem để tránh trùng tên. |
| **Unique identifier** | PURL, CPE, SPDX ID, BOM ref, SWID... | Mỗi loại giải bài toán identity khác nhau. |
| **Relationship** | Parent chứa gì, package nào phụ thuộc cái gì? | Có thể thiếu cạnh đồ thị khi scanner không xác định được. |
| **Checksum/hash** | File/package/artifact nào có cùng nội dung? | Không phải mọi package đều có checksum; không nhầm với manifest digest. |
| **License info** | License được công bố, phát hiện hay kết luận là gì? | Không suy ra tuân thủ pháp lý chỉ từ một mã license. |
| **Scope/completeness** | Dữ liệu từ đâu, biết thiếu gì? | “Unknown” nên được ghi nhận thay vì điền giả. |

Các khuyến nghị SBOM của CISA/NTIA nhấn mạnh định danh thành phần, tác giả, thời điểm và quan hệ; chuẩn SBOM thực tế có thể chứa **nhiều trường hơn** tùy mục đích. Xem tài liệu nguồn cuối bài.

## 7. SPDX và CycloneDX: hai định dạng phổ biến

**SPDX** và **CycloneDX** đều là chuẩn có thể biểu diễn danh mục thành phần và quan hệ, nhưng có mô hình, profile và cách diễn đạt dữ liệu khác nhau.

| Tiêu chí | SPDX | CycloneDX |
| --- | --- | --- |
| Tổ chức/hệ sinh thái | Linux Foundation SPDX project; tiêu chuẩn ISO/IEC 5962. | OWASP + Ecma International (ECMA-424). |
| Đối tượng | Package, file, snippet, relationship, license; các profile mở rộng ở SPDX 3.x. | Components, services, dependency graph, vulnerabilities, compositions, metadata và các BOM loại khác. |
| Dạng thường gặp trong công cụ Docker | SPDX **2.3 JSON** từ nhiều scanner/BuildKit hiện hành. | CycloneDX **JSON** với version schema được tool hỗ trợ. |
| Định danh nội bộ | `SPDXID`, relationships. | `bom-ref` và `dependencies[].ref`. |
| Khi nhận file | Kiểm tra `spdxVersion` và schema tương ứng. | Kiểm tra `bomFormat` + `specVersion` và schema. |

Tại thời điểm soạn bài, **SPDX 3.0** đã được phát hành, **CycloneDX 1.7** đã có specification. Tuy vậy công cụ cụ thể có thể vẫn **xuất/nhập SPDX 2.3 hoặc CycloneDX 1.5/1.6**. Không ép một file scanner xuất ra “phiên bản mới nhất” bằng cách sửa chuỗi version trong JSON.

### Chọn định dạng theo consumer

Nếu hệ thống quản trị nội bộ đọc SPDX 2.3, tạo SPDX 2.3 hợp lệ và lưu tool version. Nếu hệ thống khác dùng CycloneDX JSON, xuất CycloneDX được parser đó hỗ trợ. **Định dạng nào tốt hơn** phụ thuộc vào interoperability, dữ liệu cần trao đổi, hệ thống nhận và chính sách tổ chức; không phải chỉ tên chuẩn.

Nguồn chính thức: [SPDX Specifications](https://spdx.dev/use/specifications/), [CycloneDX Specification Overview](https://cyclonedx.org/specification/overview/).

## 8. Hiểu một đoạn SPDX 2.3 JSON

Đoạn sau **được giản lược để giải thích ý nghĩa trường**, không phải SBOM hoàn chỉnh có thể tự đưa vào release:

~~~json
{
  "spdxVersion": "SPDX-2.3",
  "SPDXID": "SPDXRef-DOCUMENT",
  "name": "example-app-image",
  "creationInfo": {
    "creators": ["Tool: example-scanner"],
    "created": "2026-11-30T00:00:00Z"
  },
  "packages": [
    {
      "name": "idna",
      "SPDXID": "SPDXRef-Package-idna",
      "versionInfo": "3.10",
      "downloadLocation": "NOASSERTION",
      "filesAnalyzed": false,
      "licenseConcluded": "NOASSERTION"
    }
  ],
  "relationships": [
    {
      "spdxElementId": "SPDXRef-DOCUMENT",
      "relationshipType": "DESCRIBES",
      "relatedSpdxElement": "SPDXRef-Package-idna"
    }
  ]
}
~~~

Ý nghĩa:

- `spdxVersion` cho consumer biết cấu trúc cần parse.
- `SPDXID` định danh đối tượng **bên trong tài liệu SPDX**; nó không thay thế image digest hoặc PURL.
- `name` + `versionInfo` mô tả một package cụ thể.
- `relationships` có các loại như `DESCRIBES`, `CONTAINS` và `DEPENDS_ON` để nối các đối tượng.
- `NOASSERTION` có nghĩa không đưa ra khẳng định theo semantics của chuẩn; không tự suy là “không có license” hay “không có dependency”.

**Không copy đoạn minh họa này làm SBOM thật:** Để hợp lệ cần các trường bắt buộc khác (chẳng hạn `dataLicense`, `documentNamespace` và metadata chuẩn) cùng ID/relationships nhất quán. Hãy dùng công cụ xuất SBOM và validator/schema phù hợp.

## 9. Hiểu một đoạn CycloneDX JSON

Một đoạn **sơ đồ ví dụ rút gọn**:

~~~json
{
  "bomFormat": "CycloneDX",
  "specVersion": "1.6",
  "version": 1,
  "metadata": {
    "component": {
      "type": "application",
      "name": "sbom004-demo",
      "version": "1.0",
      "bom-ref": "app"
    }
  },
  "components": [
    {
      "type": "library",
      "name": "idna",
      "version": "3.10",
      "purl": "pkg:pypi/idna@3.10",
      "bom-ref": "pkg:pypi/idna@3.10"
    }
  ],
  "dependencies": [
    {
      "ref": "app",
      "dependsOn": ["pkg:pypi/idna@3.10"]
    }
  ]
}
~~~

Điều cần phân biệt:

- `metadata.component` mô tả **primary component** của BOM.
- `components[]` là các thành phần được ghi nhận.
- `bom-ref` là định danh nội bộ để các relationship trỏ tới.
- `purl` định danh package theo hệ sinh thái của nó.
- `dependencies[]` biểu diễn đồ thị phụ thuộc nếu người tạo BOM có dữ liệu.

Với BOM ngoài đời, việc **thiếu `dependencies`** không tự có nghĩa application không phụ thuộc package nào. Có thể scanner chỉ biết thành phần mà không biết đầy đủ quan hệ.

## 10. Định danh PURL: tên package thôi chưa đủ

Package URL (PURL) có dạng:

~~~text
pkg:<type>/<namespace>/<name>@<version>?<qualifiers>#<subpath>
~~~

Các thành phần `namespace`, `version`, `qualifiers`, `subpath` có quy tắc tùy package type và không phải lúc nào cũng xuất hiện.

Ví dụ:

~~~text
pkg:pypi/idna@3.10
pkg:npm/lodash@4.17.21
pkg:maven/org.apache.commons/commons-lang3@3.14.0
pkg:deb/debian/curl@7.50.3-1?arch=i386&distro=jessie
~~~

Các chuỗi PURL ở đây chỉ để minh họa cấu trúc, **không khẳng định các phiên bản cụ thể đã được kiểm chứng an toàn**. Mỗi hệ sinh thái có quy tắc chuẩn hóa tên/version riêng.

**Vì sao identifier quan trọng?**

- `log4j` trong Maven, `log4js` trong npm và một package cùng tên ở distro khác không được coi là cùng artifact.
- Package OS có bản vá backport dù upstream version nhìn “cũ”; phải xét distro namespace/release và advisory của nhà phân phối.
- PURL giúp kết nối dữ liệu giữa SBOM, package registry và một số vulnerability databases; không phải mọi advisory đều định danh tốt bằng PURL.

Nguồn: [Package URL specification](https://github.com/package-url/purl-spec).

## 11. PURL, CPE, checksum và image digest khác nhau

| Loại định danh | Phạm vi chính | Rủi ro nếu dùng nhầm |
| --- | --- | --- |
| `pkg:pypi/idna@3.10` | Package cụ thể trong hệ sinh thái PyPI. | Không phải hash của file wheel hoặc image. |
| **CPE** | Cách định danh tên sản phẩm/hệ sinh thái trong một số nguồn advisory/NVD. | Mapping CPE quá rộng có thể tạo false positive. |
| **SPDXID/BOM ref** | Liên kết đối tượng bên trong một SBOM document. | Có thể trùng tên giữa nhiều document nếu không xét namespace/context. |
| **Package checksum** | Hash của một file/archive/package artifact được đo. | Không chứng minh toàn bộ image có cùng nội dung. |
| **Image config digest/Image ID** | Nội dung image config object trong local store. | Không đồng nghĩa registry manifest digest. |
| **Image manifest digest** | Manifest của một platform/version image ở registry. | Không nhất thiết đại diện cho toàn multi-platform index. |
| **Image index digest** | Tập manifests/platforms được OCI index mô tả. | Không xác định một platform duy nhất nếu không kèm platform. |

**Không dùng tag mutable làm khóa chính duy nhất cho kiểm kê.**

Ví dụ:

~~~text
registry.example.org/team/api:release-42
registry.example.org/team/api@sha256:<64-hex-digest>
~~~

Chuỗi `<64-hex-digest>` chỉ là placeholder. Digest phải lấy từ **registry/manifests thực**, không tự bịa hoặc dùng image ID thay vào.

## 12. Quan hệ trực tiếp và bắc cầu (transitive)

Một ứng dụng:

~~~text
my-app
 ├─ requests
 │   ├─ urllib3
 │   ├─ idna
 │   └─ charset-normalizer
 └─ my-internal-library
     └─ package-X
~~~

Tên/version cụ thể tùy bản resolver, platform và môi trường. Đây là đồ thị **minh họa**, không phải output lockfile cho một phiên bản cố định của `requests`.

Phân biệt:

- **Direct dependency:** được ứng dụng chủ động khai báo.
- **Transitive dependency:** được thư viện khác yêu cầu.
- **Bundled/vendored dependency:** thư viện được đóng vào package/binary, đôi khi không có metadata nguyên vẹn.
- **Optional/conditional dependency:** chỉ cài hoặc dùng trong một platform/extra/runtime condition.
- **Build-time dependency:** chỉ dùng để tạo artifact, không nhất thiết nằm trong final runtime.

Một SBOM có thể **biết đủ các nodes nhưng thiếu edges**. Khi đó nó vẫn hữu ích cho kiểm kê package, nhưng cần ghi rõ **độ tin cậy của dependency graph**. Không tự thêm cạnh “X phụ thuộc Y” chỉ vì X và Y cùng có trong image.

## 13. License và supplier: kiểm kê để biết, không tự kết án

SBOM có thể chứa:

- License được **declared** bởi package.
- License được **detected** qua file/text.
- License được **concluded** sau khi đánh giá.
- Nhà sản xuất, supplier, repository URL và thông tin phân phối.

**Các trường này có thể không hoàn chỉnh hoặc mâu thuẫn.** Một package có thể có nhiều license hoặc biểu thức `AND`/`OR`; các file con có thể có license khác nhau.

Khi cần tuân thủ:

1. Lấy dữ liệu từ SBOM và manifest/NOTICE/license files gốc.
2. Xác định sản phẩm có phân phối lại mã nhị phân/source không, điều khoản nào áp dụng.
3. Đối chiếu các nghĩa vụ theo cách sử dụng, hình thức phân phối và chính sách pháp lý.
4. Ghi nhận kết quả review và owner.

**Không đồng nhất:** “SBOM ghi GPL” → “sản phẩm đang vi phạm license”. Đó là tín hiệu cần review, không phải kết luận pháp lý tự động.

## 14. Phạm vi OS packages và application packages trong image

Một Docker image Python trên Alpine có thể chứa:

~~~text
Layer từ base image:
  alpine/apk-managed packages
  Python runtime và native libraries

Layer của ứng dụng:
  pip package idna
  /app/app.py (first-party source)
~~~

**Scanner có thể liệt kê khác nhau** tùy công cụ và cách build:

- Package `apk` thường có record trong APK database.
- `pip` package thường có dist-info/metadata.
- First-party `app.py` không phải package pip nên có thể **không xuất hiện như component độc lập**.
- Binary tự copy hoặc tự biên dịch có thể cần build metadata bổ sung để định danh.

Vì thế, inventory quality review nên đối chiếu những nguồn **biết chắc**: package manager database, lockfile, artifacts được copy, build graph và runtime container. Không lấy số package bằng nhau giữa hai scanner làm điều kiện tuyệt đối.

## 15. Multi-stage build: nhìn final image hay cả build toolchain?

Ví dụ:

~~~dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/app ./cmd/app

FROM alpine:3.21
COPY --from=build /out/app /app
CMD ["/app"]
~~~

Đây chỉ là minh họa; cần source Go thật để build. Trong final image:

- Compiler/linker/build dependencies của stage `build` có thể **không còn**.
- Một phần dependency có thể được liên kết vào binary `/app`.
- Scanner của final image có thể phát hiện một số Go modules thông qua build metadata, **nếu còn metadata và tool hỗ trợ**.
- Compiler/build tools vẫn là thành phần **ảnh hưởng nguồn gốc và rủi ro build**, dù không chạy trong production.

**Hai câu hỏi cần hai inventory scope:**

1. Runtime SBOM: *bản cuối cùng chứa gì?*
2. Build/materials inventory: *quá trình build đã dùng công cụ/phụ thuộc gì?*

Theo Docker BuildKit, **SBOM scan mặc định tập trung vào final stage**; có thể bật thu thập thêm stage/context khi cấu hình. Đừng nói “bật SBOM mặc định nghĩa là đã kiểm kê mọi build dependency”.

## 16. Docker image có layers; SBOM phải mô tả “thực sự còn gì”

Xét Dockerfile:

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache curl
RUN apk del curl
~~~

Package manager database trong **filesystem cuối cùng** có thể không còn ghi `curl` là package cài đặt. Nhưng dữ liệu của các layers trước vẫn có thể tồn tại trong image layer blobs, tùy cách build/squash và thao tác file.

Vấn đề:

- Scanner của **final filesystem** thường tập trung các file hiện hữu sau khi áp layers.
- Scanner **theo layer/history** có thể thấy file từng xuất hiện nhưng đã bị whiteout xóa.
- Build-time scanner có thể ghi nhận những công cụ từng được dùng.
- Không nên hợp nhất tất cả thành một tập “runtime dependency” không có provenance/scope.

Đồng thời, đừng tưởng xóa package/secret ở layer sau chắc chắn xóa được dữ liệu khỏi image history. Nếu build làm lộ secret, cần xử lý artifact/credential, không chỉ sửa SBOM.

## 17. Multi-platform images: một tag có nhiều phần mềm khác nhau

Một image index có thể trỏ tới:

~~~text
registry.example.org/team/api:1.0
  -> linux/amd64 manifest -> amd64-specific packages/binaries
  -> linux/arm64 manifest -> arm64-specific packages/binaries
~~~

Hai variant có thể có:

- Native libraries khác nhau.
- Package build/release suffix khác nhau.
- Các optional dependencies chỉ xuất hiện ở một architecture.
- Vulnerability applicability khác nhau theo OS/distro/architecture.

**Thực hành tốt:** Ghi rõ SBOM thuộc image index hay platform manifest; nếu kiểm kê từng platform, giữ mapping `index digest → platform manifest digest → SBOM`.

Các công cụ có lựa chọn `--platform` hoặc quét theo manifest/reference. Không kết luận “SBOM của amd64 = SBOM của arm64” chỉ vì cùng tag.

~~~bash
# Image phải tồn tại ở registry và bạn có quyền xem.
docker buildx imagetools inspect registry.example.org/team/api:1.0
~~~

Lệnh này là ví dụ đọc metadata; hostname `registry.example.org` là placeholder, không phải registry thật để chạy nguyên xi.

## 18. Ba cách tạo SBOM và ý nghĩa bằng chứng

| Cách | Điểm mạnh | Giới hạn thường gặp |
| --- | --- | --- |
| Quét image hiện hữu (`docker scout sbom`, `syft`) | Nhanh chóng kiểm kê bên thứ ba/legacy image; ít yêu cầu sửa Dockerfile. | Có thể thiếu build-stage dependencies và context nguồn. |
| Generate tại build (`docker buildx build --attest type=sbom`) | SBOM gắn vào quá trình build và có thể lưu cùng artifact ở registry. | Cần BuildKit/driver/store/exporter hỗ trợ; default scope không phải mọi stage. |
| Tổng hợp SBOM từ package managers/CI/source | Có thể biết direct/transitive, build deps, first-party components. | Có thể không khớp actual final image nếu lock/build/runtime drift. |

**Chiến lược thực tế tốt hơn:** Kết hợp dữ liệu nguồn/lockfile, SBOM final image và build provenance để phát hiện chênh lệch. Không bắt buộc mọi dự án dùng tất cả công cụ ngay từ ngày đầu; ưu tiên **artifact deploy thực tế** và khả năng truy xuất.

## 19. Docker Scout: quét image để xem package inventory

Trong Docker CLI có cài **Docker Scout CLI plugin** và đủ điều kiện hoạt động:

~~~bash
docker scout version

# Liệt kê package để con người đọc.
docker scout sbom --format list alpine:3.21

# Xuất bản kê SPDX từ image.
docker scout sbom --format spdx \
  --output alpine-3.21.spdx.json alpine:3.21

# Xuất CycloneDX khi công cụ/version hỗ trợ.
docker scout sbom --format cyclonedx \
  --output alpine-3.21.cdx.json alpine:3.21
~~~

Theo Docker CLI reference, `docker scout sbom` hỗ trợ `--format list/json/spdx/cyclonedx`, `--output` và `--platform`. Trong đó **default `json` của Scout không có nghĩa là SPDX JSON**; muốn SPDX, cần `--format spdx`.

### Chọn nguồn image bằng prefix

Docker Scout phân biệt:

~~~text
local://IMAGE       dùng local image store, không fallback sang registry
registry://IMAGE    lấy từ registry, không dùng local image store
image://IMAGE       tìm local trước, có thể fallback registry
fs://PATH           phân tích một thư mục/file
archive://PATH      đọc image tar archive phù hợp
~~~

**Cẩn thận với artifact drift:** Nếu bạn muốn SBOM của image vừa build local, dùng `local://` hoặc image ID cụ thể theo cách công cụ hỗ trợ. Nếu muốn inventory image đã publish, dùng `registry://` và ưu tiên digest để tránh tag bị trỏ lại.

Nguồn: [Docker CLI — docker scout sbom](https://docs.docker.com/reference/cli/docker/scout/sbom/), [Docker Scout SBOMs](https://docs.docker.com/scout/how-tos/view-create-sboms/).

## 20. Syft: lựa chọn nguồn mở để quét image/filesystem

Nếu môi trường đã cài một phiên bản **Anchore Syft** được tổ chức cho phép:

~~~bash
syft version

# Liệt kê package.
syft alpine:3.21

# Xuất SPDX JSON hoặc CycloneDX JSON.
syft alpine:3.21 -o spdx-json=./alpine.syft.spdx.json
syft alpine:3.21 -o cyclonedx-json=./alpine.syft.cdx.json
~~~

Syft hỗ trợ nhiều package ecosystems, sources và output formats; lựa chọn cụ thể phụ thuộc phiên bản công cụ. Nó **không tự động thực hiện vulnerability scan** chỉ vì đã xuất SBOM. Có thể đưa SBOM vào một scanner/advisory service phù hợp để phân tích CVE.

Không bắt người học thực thi `curl | sh` từ Internet chỉ để hoàn thành lab. Nếu Syft chưa được cài, dùng Docker Scout khi có, hoặc cài qua kênh quản lý package/asset được tổ chức kiểm chứng.

**Ghi lại tool version:** Hai bản Syft khác version hoặc hai cataloger có cấu hình khác nhau có thể tìm ra số thành phần khác nhau trên cùng image. Không kết luận một bản đã bị sửa image chỉ vì package count khác khi scanner đã nâng cấp.

Nguồn: [Anchore Syft](https://github.com/anchore/syft), [Syft CLI reference](https://oss.anchore.com/docs/reference/syft/cli/).

## 21. BuildKit SBOM attestation: gắn inventory với build

Docker Buildx/BuildKit có thể tạo **SBOM attestation**:

~~~bash
# CHỈ MINH HỌA trong CI có quyền push tới registry thích hợp.
docker buildx build \
  --platform linux/amd64 \
  --attest type=sbom \
  --tag registry.example.org/team/app:1.0 \
  --push .
~~~

Lựa chọn `--sbom=true` là dạng ngắn tương ứng theo Docker docs.

### BuildKit thực sự tạo và lưu cái gì?

- BuildKit dùng một **SBOM scanner generator**; mặc định tài liệu Docker mô tả plugin dựa trên Syft.
- Nội dung SBOM được thể hiện dưới dạng SPDX/in-toto attestation theo cách exporter/registry hỗ trợ.
- Attestation được liên kết với image/manifest/index thay vì chỉ là một file JSON vô danh trên laptop.
- **Không phải chữ ký số**; cần cơ chế verify identity/signatures/provenance riêng nếu supply-chain policy yêu cầu.

### Lưu ý quan trọng về image store

Docker docs nêu: **classic Docker Engine image store** không lưu giữ image attestations giống một OCI index có hỗ trợ. Với builder hoặc engine store không phù hợp, dùng `--load` có thể làm attestation không được giữ như mong muốn. Để giữ attestation trong workflow có hỗ trợ, **push trực tiếp vào registry** hoặc dùng containerd image store/builder tương ứng.

Vì vậy:

~~~text
docker buildx build --sbom=true --load .
~~~

**không phải bằng chứng phổ quát rằng SBOM attestation đã được lưu trong registry**. Chưa có push thì cũng chưa có artifact ở registry đích. Cần kiểm tra thật sau publish.

Nguồn: [Docker Build — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/), [Build attestations](https://docs.docker.com/build/metadata/attestations/).

## 22. Tùy chọn quét build stages: mặc định chỉ final stage

Docker BuildKit cho phép thay đổi phạm vi scanner bằng build arguments đặc thù, ví dụ:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.24-alpine AS builder
ARG BUILDKIT_SBOM_SCAN_STAGE=true
WORKDIR /src
COPY . .
RUN go build -o /out/app ./cmd/app

FROM alpine:3.21
COPY --from=builder /out/app /app
ENTRYPOINT ["/app"]
~~~

**Đây là ví dụ về chỉ thị SBOM, không phải project Go chạy ngay nếu chưa có source.** Khi generator hỗ trợ, `BUILDKIT_SBOM_SCAN_STAGE=true` ở stage `builder` cho phép BuildKit thu thập thêm thành phần của stage ấy ngoài final stage.

Các điểm dễ nhầm:

1. Chỉ những stage thực sự được **build** cho target mới có thể được scanner thu thập.
2. Build arguments phải được **khai báo trong Dockerfile** ở scope thích hợp; chỉ truyền qua CLI mà không khai báo có thể không có hiệu lực.
3. `BUILDKIT_SBOM_SCAN_CONTEXT` có thể mở rộng scan build context, nhưng cần tránh đưa secrets/những file không cần vào context.
4. Dữ liệu build-stage nên được gắn nhãn **build-time**, không mặc nhiên coi là runtime package đang có trong final image.
5. Phải xác minh phiên bản Dockerfile frontend/BuildKit/scanner, cấu hình generator và output thực.

**Tuyệt đối không mở rộng scan context rồi công bố SBOM mà chưa review dữ liệu nhạy cảm**; inventory có thể tiết lộ tên package nội bộ, cấu trúc repo và metadata không nên công khai.

## 23. Attestation, artifact và chữ ký là ba câu chuyện

Một hệ thống hoàn chỉnh có thể giữ:

~~~text
OCI image by digest
  ├─ SBOM attestation: components/packages
  ├─ Provenance attestation: source/build inputs/builder
  ├─ Signature: identity/integrity verification
  └─ VEX/scan reports: security assessment/claims
~~~

**Khi release**, cần trả lời riêng:

- SBOM có gắn với **đúng digest** đang deploy không?
- Tệp SBOM hoặc attestation có còn nguyên vẹn và đến từ một **nhà phát hành được tin cậy** không?
- Có thể kiểm tra chữ ký/identity bằng chính sách hoặc trust roots được quản lý không?
- Package trong SBOM có khớp artifact thực không?
- VEX “not affected” có lý do và phạm vi áp dụng đúng không?

**Một tệp SBOM do ai đó tự ghi có thể hoàn toàn sai.** Việc nó ở định dạng SPDX/CycloneDX chỉ chứng minh **một khung dữ liệu**, không chứng minh nội dung đầy đủ và chính xác.

## 24. Lab: yêu cầu và thư mục thực hành độc lập

Lab tạo **một image nhỏ** từ Python Alpine, với:

- Python runtime của base image `python:3.12-alpine`.
- Một package third-party **`idna==3.10`** được cài bằng pip.
- Script Python xác nhận package đó dùng được khi chạy.
- SBOM của image final bằng Docker Scout **hoặc** Syft, tùy công cụ sẵn có.

**Không có database, secret hay push image lên registry** trong lab chính.

Điều kiện trước khi chạy:

1. Docker Engine/CLI local hoặc lab được cấp phép, **Linux containers**.
2. Có kết nối tới registry/image/package index được tổ chức cho phép, trừ khi image/wheel đã cache.
3. Docker Scout CLI plugin hoặc Syft được cài từ nguồn đáng tin cậy; **Docker CLI cơ bản không bảo đảm có `docker scout`**.
4. Text editor và, nếu cần đọc JSON thuận tiện, có `jq` hoặc Python/PowerShell trên host.
5. Không dùng Docker context production; không tải hoặc thực thi scripts cài đặt công cụ tùy tiện từ mạng.

### Cấu trúc thư mục do người học tạo

~~~text
sbom004-lab/
├── Dockerfile
├── requirements.txt
├── app.py
├── .dockerignore
└── output/             (tạo nếu muốn lưu SBOM ở đây)
~~~

Các file này là **file người học tự tạo trong thư mục lab**. Trong workflow worker hiện tại, chỉ Markdown/YAML bài học được sửa; không tạo các file demo trong module.

### Phân biệt hai phạm vi

- **SBOM image:** thành phần scanner nhận diện trong image final, bao gồm base image.
- **Requirements:** `idna==3.10` được ứng dụng khai báo và installer xử lý.

Bạn sẽ **đối chiếu**, không tự đồng nhất hai phạm vi.

## 25. File `requirements.txt` và `app.py`

Nội dung `requirements.txt`:

~~~text
idna==3.10
~~~

Nội dung `app.py`:

~~~python
import json
import platform

import idna


result = {
    "application": "sbom004-demo",
    "python_version": platform.python_version(),
    "idna_version": idna.__version__,
    "sample_ascii_domain": idna.encode("example.com").decode("ascii"),
}

print(json.dumps(result, ensure_ascii=False, sort_keys=True))
~~~

**Ý nghĩa của ví dụ:**

- `idna` là **direct dependency** được khóa về một version trong requirements.
- Python interpreter, shared libraries và OS packages đến từ base image.
- Source `app.py` là **first-party code**, không phải pip distribution; scanner có thể không tạo component riêng cho nó.

### Lưu ý về tái lập bản dựng

`idna==3.10` là **version pin**, nhưng chưa khóa hoàn toàn binary artifacts:

- Installer có thể lấy wheel khác theo platform/index.
- Không có hash kiểm tra wheel trong requirements này.
- Base image tag `python:3.12-alpine` có thể thay đổi theo thời gian.

Trong production, cân nhắc base image digest, lockfile/file hashes (`pip --require-hashes` khi phù hợp), trusted index, build provenance. Lab cố ý đơn giản để tập trung kiểm kê SBOM, **không phải mẫu reproducible build hoàn chỉnh**.

## 26. File `Dockerfile` và `.dockerignore`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY requirements.txt ./

RUN python -m pip install \
    --no-cache-dir \
    --disable-pip-version-check \
    -r requirements.txt

COPY app.py ./

ENV PYTHONDONTWRITEBYTECODE=1
USER 10001:10001

CMD ["python", "-B", "-u", "/app/app.py"]
~~~

File `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
output/
*.spdx.json
*.cdx.json
secrets/
~~~

**Vì sao không `COPY . .`?** Dockerfile chỉ copy đúng hai file cần thiết để hạn chế build context/source code không liên quan và tránh vô tình đưa dữ liệu SBOM output/secrets vào image.

**Vì sao cài package trước khi chuyển sang non-root?** Pip ghi vào Python environment trong build step; runtime process chạy UID 10001, không cần quyền cài package. `--no-cache-dir` giảm cache cài đặt nhưng không xóa nghĩa vụ quản lý dependency.

Không có `HEALTHCHECK` vì ứng dụng lab chỉ chạy một lần để in metadata rồi exit 0; đây không phải server dài hạn.

## 27. Lab bước 1 — xác nhận Engine, công cụ và image name

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker version
docker buildx version
docker image ls sbom004-demo
~~~

Chỉ tiếp tục nếu đang ở Docker Engine **lab**. Nếu tag `sbom004-demo:1.0` đã được dùng cho công việc khác, chọn tên khác và thay nhất quán trong toàn bộ bước.

Kiểm tra công cụ SBOM:

~~~bash
docker scout version
syft version
~~~

Nếu một lệnh trả **command not found/unknown command**, không nên báo “Docker không hỗ trợ SBOM”; chỉ là **tool đó hiện chưa sẵn**. Có thể thực hiện phần build/inventory OS/pip và chọn một công cụ SBOM khác được tổ chức chấp thuận.

### Không cần gửi image của bạn lên registry công khai

Lab chỉ làm việc với **local image**. Một số công cụ/tính năng có thể dùng network cho package metadata, advisories hoặc cloud analysis tùy phiên bản/setting; đọc privacy/config trước khi quét image nội bộ nhạy cảm. Không bật upload/telemetry ngoài chính sách tổ chức.

## 28. Lab bước 2 — build và chạy image

Trong thư mục `sbom004-lab`:

~~~bash
docker build -t sbom004-demo:1.0 .
docker image inspect --format '{{.Id}}' sbom004-demo:1.0
docker run --rm sbom004-demo:1.0
~~~

Ứng dụng in một dòng JSON tương tự:

~~~json
{
  "application": "sbom004-demo",
  "idna_version": "3.10",
  "python_version": "3.12.x",
  "sample_ascii_domain": "example.com"
}
~~~

**Đây là output minh họa:** script thực in JSON trên **một dòng**, và patch version Python phụ thuộc base image tại thời điểm build.

### Hai kiểm tra độc lập

1. `docker run` chạy được → runtime Python và package `idna` hoạt động.
2. `docker image inspect` cho thấy local **image ID/config digest** → object đã build; **chưa phải registry manifest digest** vì image chưa push.

Không đưa `.Id` vào trường “registry manifest digest” nếu chưa xác minh manifest từ registry.

## 29. Lab bước 3 — inventory thô từ package managers

~~~bash
docker run --rm --entrypoint sh sbom004-demo:1.0 -c 'apk info -v'

docker run --rm --entrypoint python sbom004-demo:1.0 \
  -m pip list --format=json

docker run --rm --entrypoint python sbom004-demo:1.0 \
  -m pip show idna
~~~

**Kỳ vọng:**

- `apk info -v` trả danh sách OS packages Alpine.
- `pip list` trả Python distributions, bao gồm `idna`.
- `pip show idna` cho biết version/location/metadata của distribution cụ thể.

Package manager inventory **không phải SBOM chuẩn hóa**; không tự nối mọi quan hệ, checksum, supplier và phạm vi. Nó là **nguồn đối chiếu** khi đánh giá scanner.

Trong Windows PowerShell, viết lệnh Bash nhiều dòng thành một dòng hoặc dùng nối dòng đúng PowerShell. `--entrypoint` override executable mặc định mà không sửa image.

## 30. Lab bước 4 — tạo SPDX SBOM bằng Docker Scout

Nếu `docker scout version` thành công:

~~~bash
docker scout sbom --format list local://sbom004-demo:1.0

docker scout sbom \
  --format spdx \
  --output sbom004.spdx.json \
  local://sbom004-demo:1.0
~~~

`local://` được dùng có chủ đích: Scout không fallback sang image cùng tag ở registry khi không thấy bản local. Điều này giảm rủi ro **quét nhầm artifact**.

Nếu có `jq`:

~~~bash
jq -r '.spdxVersion, .name, (.packages | length)' sbom004.spdx.json

jq -r '.packages[]? | select(.name == "idna") |
  [.name, (.versionInfo // "unknown"), .SPDXID] | @tsv' \
  sbom004.spdx.json
~~~

Nếu dùng Windows PowerShell:

~~~powershell
$sbom = Get-Content -LiteralPath .\sbom004.spdx.json -Raw | ConvertFrom-Json
$sbom.spdxVersion
$sbom.name
$sbom.packages.Count
$sbom.packages | Where-Object { $_.name -eq "idna" } |
  Select-Object name, versionInfo, SPDXID
~~~

**Không đưa sẵn số lượng package vào đáp án.** Count phụ thuộc image release, scanner và detection rules. Kiểm tra xem `idna` xuất hiện không, version có đúng không, những OS packages nào xuất hiện.

**Nếu không có `idna`:** Không kết luận image không cài package. Đối chiếu `pip show idna`/`pip list`, scanner version, scan scope và warnings. Đây là bài kiểm tra **completeness**.

## 31. Lab bước 5 — CycloneDX và so sánh format

Nếu Docker Scout hỗ trợ format này:

~~~bash
docker scout sbom \
  --format cyclonedx \
  --output sbom004.cdx.json \
  local://sbom004-demo:1.0
~~~

Đọc metadata:

~~~bash
jq -r '.bomFormat, .specVersion, (.components | length)' \
  sbom004.cdx.json

jq -r '.components[]? | select(.name == "idna") |
  [.name, (.version // "unknown"), (.purl // "no-purl")] | @tsv' \
  sbom004.cdx.json
~~~

Trong PowerShell:

~~~powershell
$cdx = Get-Content -LiteralPath .\sbom004.cdx.json -Raw | ConvertFrom-Json
$cdx.bomFormat
$cdx.specVersion
$cdx.components.Count
$cdx.components | Where-Object { $_.name -eq "idna" } |
  Select-Object name, version, purl
~~~

Không bắt buộc CycloneDX `components.Count` bằng SPDX `packages.Count` dù cùng image. Định dạng, mapping/deduplication và các sections có thể khác nhau.

### Các câu hỏi ghi trong báo cáo lab

- File nào ghi đúng schema version?
- Có nhận diện package `idna==3.10` không?
- Có PURL/external reference đáng tin không?
- Có mô tả primary application/image không?
- Dependency graph có đủ để nói app phụ thuộc idna không?
- Có component thiếu version hoặc khác runtime thực không?

**Thiếu thông tin phải ghi nhận**, không tự điền dữ liệu đoán từ package name.

## 32. Lab tùy chọn — Syft để đối chiếu scanner

Nếu Syft đã cài và có quyền truy cập local image:

~~~bash
syft sbom004-demo:1.0 \
  -o spdx-json=./sbom004.syft.spdx.json \
  -o cyclonedx-json=./sbom004.syft.cdx.json
~~~

Ghi rõ:

~~~text
Tool A: Docker Scout version X, artifact local image ID Y
Tool B: Syft version Z, artifact local image ID Y
~~~

Nếu hai tool khác danh sách package:

1. Kiểm tra có scan đúng **cùng image ID** không.
2. So package type/namespace/version, không chỉ display name.
3. Phân biệt OS package, language package và binary heuristic.
4. Kiểm tra warnings khi scanner không đọc được metadata.
5. Ghi nhận sai khác **cần điều tra**, không coi scanner có count lớn hơn luôn tốt hơn.

Một tool có thể tìm binary nhưng không biết version, tool khác đọc package manager metadata chính xác hơn. **Coverage và accuracy phải được đánh giá cùng nhau**.

## 33. Lab tùy chọn — SBOM sau khi đổi dependency

Trong một **bản sao thư mục lab** hoặc sau khi lưu bản `sbom004.spdx.json` hiện tại:

1. Đổi một dependency **có chủ đích** sang version đã được tổ chức cho phép.
2. Build ra **tag mới**, ví dụ `sbom004-demo:1.1`.
3. Chạy smoke test.
4. Tạo SBOM từ **local image mới**.
5. So sánh bằng identity (`purl`/type/name/version/platform), không chỉ diff text JSON.

Ví dụ lệnh sau giả định file requirements đã được cập nhật:

~~~bash
docker build -t sbom004-demo:1.1 .
docker scout sbom --format spdx \
  --output sbom004-v1.1.spdx.json \
  local://sbom004-demo:1.1
~~~

Nếu không đổi `requirements.txt` mà chỉ build lại, image vẫn có thể khác do base tag cập nhật hoặc build metadata. Hãy ghi base image digest và tool versions để phân tích nguyên nhân.

~~~text
Old SBOM: pkg:pypi/idna@VERSION_A
New SBOM: pkg:pypi/idna@VERSION_B
~~~

Đây là ví dụ ký hiệu, không phải hai PURL hợp lệ có version thật. Một thay đổi version có thể kéo theo transitive dependencies, nên diff toàn bộ normalized inventory.

## 34. BuildKit nâng cao — attestation trên registry được cấp phép

Phần này **không thuộc lab chính**, vì giữ attestation đáng tin cậy thường cần registry và builder/image store thích hợp.

### 34.1. Quan sát builder

~~~bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

Chọn builder được tổ chức xác nhận hỗ trợ BuildKit attestation. Không tự bật entitlement quyền cao hoặc remote builder không tin cậy.

### 34.2. Registry thử nghiệm được phép push

~~~bash
# CHỈ MINH HỌA, phải thay placeholder bằng registry thuộc quyền quản lý.
docker buildx build \
  --platform linux/amd64 \
  --sbom=true \
  --tag REGISTRY_HOST/team/sbom004-demo:1.0 \
  --push .
~~~

**Không chạy nguyên xi:** `REGISTRY_HOST` là placeholder. Trước khi push phải xác nhận hostname, credential scope, policy tag/digest, lưu attestation và quyền đưa danh mục package tới registry đó.

### 34.3. Kiểm tra sau push

~~~bash
docker buildx imagetools inspect REGISTRY_HOST/team/sbom004-demo:1.0
~~~

Đối chiếu digest/index/platform và khả năng truy xuất SBOM theo tool. Docker docs có ví dụ sử dụng field `.SBOM` trong `imagetools inspect` với image ở registry:

~~~bash
docker buildx imagetools inspect \
  REGISTRY_HOST/team/sbom004-demo:1.0 \
  --format '{{json .SBOM}}'
~~~

Output phụ thuộc Buildx version, exporter, registry và cách publisher lưu attestation. **`null` hoặc không thấy SBOM** không tự nghĩa image không chứa package: có thể attestation chưa được tạo/giữ/truy xuất đúng.

### 34.4. Điều không được nhầm

**Push image thành công ≠ SBOM attestation publish thành công ≠ SBOM được ký/kiểm chứng ≠ không có CVE.** Đây là bốn bước xác minh khác nhau.

## 35. Gắn SBOM với image digest và release metadata

Một inventory system có thể lưu record:

~~~yaml
# Minh họa inventory nội bộ, KHÔNG phải schema SPDX/CycloneDX.
service: order-api
owner: team-orders
environment: staging
image_ref: registry.example.org/team/order-api:1.4.2
index_digest: sha256:ACTUAL_INDEX_DIGEST
platform: linux/amd64
manifest_digest: sha256:ACTUAL_PLATFORM_MANIFEST_DIGEST
sbom_format: spdx-json
sbom_schema_version: "2.3"
sbom_created_at: "2026-11-30T00:00:00Z"
sbom_tool: "scanner-name-and-version"
sbom_location: "artifact-store/path/to/sbom.spdx.json"
verification_state: pending-review
~~~

`ACTUAL_*` là **placeholders**, không phải hash hợp lệ; không dùng nguyên record này trong production.

**Vì sao cần metadata bên cạnh SBOM?**

- SBOM có thể không chứa đủ thông tin deploy/business owner.
- Release inventory cần biết image **đang chạy** ở đâu.
- Registry tag có thể bị trỏ lại.
- Một index có nhiều platform manifests.
- Tool version/scan scope giúp giải thích diff khi quét lại.

### Quy tắc nhất quán

1. Digest lấy từ artifact đã **push/triển khai**, không tự viết.
2. Nếu chỉ có local image, ghi `image ID` chứ không gọi registry digest.
3. Nếu quét sau push, kiểm tra **đúng digest** trong registry.
4. Nếu artifact đổi digest, phải kiểm kê lại hoặc có bằng chứng equivalence đã review.
5. Nếu SBOM thiếu, đánh dấu `UNKNOWN`/fail theo policy, không tự khai “không có dependencies”.

## 36. SBOM trong CI/CD: workflow nhiều bước

~~~mermaid
flowchart TD
    CODE["Commit + lockfiles"] --> BUILD["Build image bằng BuildKit"]
    BUILD --> UNIT["Unit/smoke tests"]
    UNIT --> SBOM["Generate SBOM / attestation"]
    SBOM --> QA["Schema + metadata + coverage checks"]
    QA --> VULN["Advisory/CVE/license review"]
    VULN --> SIGN["Sign/verify theo trust policy"]
    SIGN --> PUSH["Publish image + attestations"]
    PUSH --> RECORD["Index digest + SBOM + owner"]
    RECORD --> DEPLOY["Deploy artifact đã phê duyệt"]
    DEPLOY --> MON["Continuous inventory / advisories"]
~~~

Đây là **workflow tham khảo**, không khẳng định một lệnh Docker tự làm toàn bộ bước.

### Build

- Chốt source commit và dependency inputs.
- Build, test, tạo artifact.
- Sinh SBOM image final; bổ sung build materials nếu yêu cầu.
- Ghi tool version/schema/scope/timestamp.

### Trước release

- Validate file theo schema được hỗ trợ.
- Đối chiếu dependencies quan trọng đã biết.
- Kiểm tra missing versions/first-party metadata.
- Chạy matching với advisories và review theo risk policy.
- Gắn SBOM/provenance/signature với đúng artifact.

### Sau deploy

- Liên kết digest thực chạy với service/environment/owner.
- Khi có CVE mới, **truy vấn inventory lưu trữ** mà không nhất thiết rebuild mọi image ngay.
- Khi patch/release, sinh và đối chiếu SBOM mới.

| Mức trưởng thành | Yêu cầu | Lợi ích |
| --- | --- | --- |
| **Khởi đầu** | Mỗi image production có SBOM lưu theo release. | Có inventory hồi tố. |
| **Cơ bản** | Schema, primary artifact, tool version, bất thường package count. | Phát hiện file rỗng/lỗi. |
| **Có kiểm chứng** | Digest matching, known deps và owner. | Giảm sai lệch inventory/deploy. |
| **Nâng cao** | Signed attestations, multi-platform, build-stage, continuous CVE mapping. | Tăng tin cậy và truy xuất. |

**Không đặt package count tối thiểu giống nhau cho mọi image.** Image `scratch` có một static binary có thể cho ít record được scanner nhận diện; cần đánh giá source/build metadata, không kết luận theo số lượng.

## 37. Chất lượng SBOM: completeness, accuracy và freshness

Một tiêu chuẩn đánh giá hữu ích:

| Thuộc tính chất lượng | Câu hỏi kiểm tra | Bằng chứng |
| --- | --- | --- |
| **Identity** | SBOM nói về artifact/platform nào? | Digest, platform, image name và nguồn scan. |
| **Coverage** | OS, application, native/bundled/build dependencies nào được quét? | Scan scope, package managers, build graph. |
| **Completeness** | Có thiếu thành phần biết chắc hoặc quan hệ quan trọng không? | Đối chiếu lockfile/pip/apk/CI manifest. |
| **Accuracy** | Name/version/identifier có khớp thực tế không? | Package metadata, checksums, artifact inspect. |
| **Freshness** | SBOM được tạo sau build nào, artifact đã đổi chưa? | Timestamp, commit, digest, retention. |
| **Authenticity/integrity** | Có bằng chứng tin cậy về nguồn SBOM không? | Signature/attestation verification và trust roots. |
| **Usability** | Consumer có parse và tra cứu được không? | Schema validation, indexing và search test. |
| **Confidentiality** | SBOM có lộ private packages hoặc topology? | Access control và phân loại metadata. |

### Ví dụ tín hiệu cảnh báo

~~~text
Image Python có pip distributions đã được kiểm chứng
SBOM packages = 0
~~~

Đây là **nghi vấn chất lượng SBOM** cần kiểm tra. Nhưng không nên đặt quy tắc cứng “mọi SBOM phải có ít nhất 10 package”: điều đó khiến minimal images bị false alarm hoặc khuyến khích điền dữ liệu giả.

### Một pipeline kiểm tra tốt

1. File **parse được** và schema version được consumer hỗ trợ.
2. **Gắn đúng artifact**: digest/platform có bằng chứng.
3. **Không rỗng bất thường** so với loại artifact.
4. **Nhận diện direct dependencies đã biết**, như `idna==3.10` của lab.
5. Các unknowns/missing versions được **nêu rõ**.
6. Có owner/triage process để xử lý coverage gap.

## 38. Vì sao hai SBOM có thể khác nhau?

Bạn quét cùng một image bằng Docker Scout và Syft; kết quả có thể khác:

| Dạng sai khác | Giả thuyết cần kiểm tra |
| --- | --- |
| Package có trong `pip list` nhưng thiếu SBOM A | Cataloger không đọc Python metadata hoặc scope/source sai. |
| Một scanner tìm thấy executable không có version | Binary heuristic nhận diện file, thiếu package metadata. |
| Một scanner ghi distro namespace, tool khác chỉ tên | PURL/CPE normalization khác nhau. |
| CycloneDX có ít component hơn SPDX package count | Mapping/deduplication/schema semantics khác nhau. |
| SBOM mới thêm packages dù source không đổi | Base image tag drift, package index hoặc scanner version thay đổi. |
| SBOM có package từng bị xóa | Có thể scan layer history/build stage thay vì final filesystem. |
| Build compiler không xuất hiện | Generator mặc định chỉ scan final stage. |
| ARM64 khác AMD64 | Platform-specific packages/binaries/index selection. |
| Digest khác dù app version không đổi | Build inputs, base image, timestamps hoặc reproducibility issue. |
| Scanner báo package nhưng runtime không load | Installed khác với loaded/exploitable; phải triage. |

**Tư duy chuẩn:** So sánh **artifact identity trước**, rồi schema/scope/tool, sau đó mới đối chiếu package identities và evidence. Diff số dòng JSON hoặc tổng count thường không đủ.

## 39. Khi có CVE mới: dùng SBOM tìm phạm vi ảnh hưởng

~~~text
Advisory / CVE mới
    |
    v
Xác định package identity + affected versions/ecosystems
    |
    v
Truy vấn SBOM inventory theo PURL/CPE/supplier
    |
    v
Nối image digest -> deployment -> owner
    |
    v
Đánh giá applicability / exploitability / VEX
    |
    v
Fix, test, rebuild, publish SBOM mới
    |
    v
Xác minh image đã triển khai không còn affected artifact
~~~

### Ví dụ giả định

Một advisory nói package `idna` của PyPI ở **một khoảng version giả định** bị ảnh hưởng:

1. Truy vấn `pkg:pypi/idna@...` trong inventory.
2. Xác định image có version thuộc khoảng affected **theo advisory chính thức**.
3. Nối image digest tới service đang chạy trong môi trường.
4. Đánh giá input/exposure, bản vá và khả năng exploit trên đường nghiệp vụ.
5. Nâng version khi có bản được phê duyệt, rebuild, test và tạo SBOM mới.

**Không hiểu ví dụ này là thông báo CVE thật.** Bài không khẳng định `idna==3.10` có lỗ hổng. Để đánh giá CVE hiện hành phải tra advisory có nguồn, ngày và package identity đúng.

### CVE matching không thể chỉ dùng version string

- Package cùng tên ở ecosystem khác không nhất thiết chịu cùng CVE.
- OS distro có thể **backport security patch** mà upstream version vẫn trông “cũ”.
- Một số advisory phụ thuộc compile flag, feature hoặc code path.
- VEX bổ sung nhận định `not_affected` nhưng cần xem issuer/trust và justification.
- Scan âm tính không chứng minh không có unknown vulnerabilities.

SBOM giúp **định vị nơi cần xem xét**; security triage mới kết luận tác động và cách xử lý.

## 40. Chính sách lưu giữ và chia sẻ SBOM

SBOM có thể không trực tiếp chứa source code/secret, nhưng vẫn tiết lộ:

- Tên các private packages nội bộ.
- Phiên bản package có thể trở thành mục tiêu tấn công.
- Tên repository, supplier, build toolchain.
- Product architecture/quan hệ thành phần nếu metadata quá chi tiết.

Do đó nên:

1. Lưu ở artifact store/registry có retention và access control.
2. Gắn SBOM với image digest và release metadata khi phù hợp.
3. Phân quyền **đọc, ghi, sửa, xóa** theo trách nhiệm.
4. Đặt thời hạn lưu trữ để phục vụ incident response/hợp đồng.
5. Đánh giá chính sách chia sẻ cho khách hàng, đối tác, audit.
6. Không đưa token, credentials hoặc private registry passwords vào SBOM.
7. Giữ bản SBOM của image cũ khi production/staging/khách hàng vẫn có thể chạy bản đó.

**SBOM chỉ hữu ích cho điều tra hồi tố nếu giữ được inventory của đúng release đã triển khai vào thời điểm sự cố.**

## 41. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Có SBOM thì image không có lỗ hổng.” | SBOM là inventory, không phải vulnerability-free certificate. |
| “Chỉ cần requirements.txt là SBOM Docker image.” | Thiếu base image packages, binary copy và build/runtime drift. |
| “Package không xuất hiện trong output nghĩa là không tồn tại.” | Có thể scanner thiếu coverage/metadata. |
| “SPDX và CycloneDX là cùng JSON schema.” | Hai chuẩn khác nhau; parse đúng version. |
| “SPDXID là registry digest.” | SPDXID là identifier nội bộ document. |
| “Cùng tag nghĩa là cùng SBOM.” | Tag mutable; dùng digest/platform. |
| “Chỉ quét AMD64 đủ cho ARM64.” | Platform-specific packages và manifests có thể khác. |
| “BuildKit tự scan mọi build stage.” | Mặc định thường final stage; cần cấu hình bổ sung. |
| “`--sbom=true --load` luôn giữ attestation.” | Phụ thuộc image store/exporter/builder. |
| “SBOM attestation tự được ký và tin cậy.” | Attestation và signature/verification là các việc riêng. |
| “Tool có package count cao hơn chắc chắn tốt hơn.” | Cần xét false positives, identity và coverage. |
| “SBOM created = deployment succeeded.” | Build/scan và deploy lifecycle khác nhau. |
| “Image scan đã kiểm kê managed database.” | Scan image không tự bao phủ external services. |
| “CVE match là chắc chắn exploitable.” | Cần advisory scope, backport, exposure/VEX và triage. |
| “Không cần SBOM cũ khi đã có bản mới.” | Bản cũ có thể vẫn chạy hoặc cần điều tra hồi tố. |

## 42. Bảng xử lý sự cố thực hành

| Triệu chứng | Nguyên nhân có thể | Bước xử lý |
| --- | --- | --- |
| `docker scout` unknown command | Plugin thiếu hoặc CLI/version không phù hợp. | Kiểm tra plugin; chọn công cụ SBOM đã phê duyệt. |
| `docker scout sbom` quét nhầm image | Local tag trùng registry tag và fallback source. | Dùng `local://` hoặc `registry://`, digest đúng. |
| JSON Scout không có `spdxVersion` | Default `--format json` không phải SPDX JSON. | Chỉ định `--format spdx`. |
| `syft` không thấy image | Docker context/source/image store khác. | Kiểm tra source selector và tool version. |
| SBOM không thấy `idna` | Scanner thiếu cataloger/metadata hoặc quét sai image. | `pip show idna`, source/warnings. |
| SBOM chỉ ghi OS packages | Không nhận application packages hoặc app không là distribution. | Dùng lockfile/build metadata để bổ sung coverage. |
| SBOM không thấy build compiler | Chỉ scan final stage. | Cấu hình `BUILDKIT_SBOM_SCAN_STAGE` và xác minh. |
| Không thấy attestation sau `--load` | Image store không hỗ trợ lưu index attestations. | Kiểm tra containerd store hoặc push phù hợp. |
| `imagetools inspect` không có SBOM | Registry/exporter/attestation/tool không tương thích. | Xem build logs/pushed digest/attestation store. |
| Schema version consumer không đọc | Output tool khác version supported. | Chọn format/schema phù hợp, validate. |
| File hợp lệ nhưng không có primary artifact | Missing metadata/mapping. | Bổ sung nguồn đáng tin, không tự bịa. |
| CVE sai do package trùng tên | Thiếu ecosystem/PURL/distro/arch. | Chuẩn hóa package identity. |
| OS version “cũ” dù distro đã vá | Backport không khớp upstream version. | Xem distro advisory và package release. |
| SBOM mới khác dù source giữ nguyên | Base tag/index/tool hoặc dependency index đổi. | So digests/lockfile/tool version/build inputs. |
| Không biết service nào dùng package | Thiếu digest → deployment/owner mapping. | Xây runtime inventory. |
| SBOM chứa private package bị công bố | Access controls/artifact sharing sai. | Thu hẹp quyền, đánh giá sự cố. |
| CI tạo SBOM nhưng không fail khi thiếu file | Chỉ test build exit code, không test output. | Thêm existence/schema/identity/coverage gates. |
| File SBOM rất lớn | Image nhiều packages/layer metadata hoặc duplicate. | Kiểm tra scope, compression, retention, không xóa chứng cứ cần thiết. |

### Quy trình debug theo thứ tự

1. **Artifact nào?** Local image ID, registry manifest/index digest, platform?
2. **Nguồn ở đâu?** Local store, registry, archive, filesystem?
3. **Tool nào?** Docker Scout/Syft/BuildKit version/config/generator?
4. **Schema nào?** SPDX/CycloneDX version và parser?
5. **Metadata package thật?** `pip list`/`apk info`/lockfile/build graph.
6. **Scan scope nào?** Final stage, build stages, context, multi-platform?
7. **Có mapping release/deployment/owner không?**
8. **Lỗi là inventory, advisory matching hay remediation?** Sửa đúng tầng và kiểm tra lại.

## 43. Case study: thư viện ở base image, không có trong lockfile

Ứng dụng Python chỉ ghi dependencies ứng dụng trong `requirements.txt`. Khi thư viện C trong base image có CVE, nhóm tìm toàn bộ Python lockfiles nhưng **không phát hiện** package này.

**Nguyên nhân:** Lockfile Python thường không kiểm kê OS packages từ base image.

**Khắc phục:**

- Sinh SBOM từ **final image** để ghi OS packages và Python distributions.
- Nối image digest/base image provenance để xác định service bị ảnh hưởng.
- Xác nhận distro advisory/backport trước khi kết luận.
- Cập nhật base image, rebuild, test và tạo SBOM mới.
- Xác minh image **thực triển khai**, không chỉ repository tag.

**Bài học:** Image SBOM bổ sung cho lockfile, không thay thế lockfile và không nên dùng một trong hai như nguồn duy nhất.

## 44. Case study: compiler dùng khi build nhưng không nằm trong runtime SBOM

Ứng dụng Go dùng multi-stage Dockerfile; final stage chỉ chứa binary tĩnh. Quét final image có rất ít thành phần, nên nhóm cho rằng toolchain/build dependencies không liên quan supply-chain risk.

**Vấn đề:** Compiler/build tool vẫn có thể ảnh hưởng artifact dù không có trong runtime image.

**Cách xử lý:**

1. Phân biệt runtime SBOM và **build-time materials inventory**.
2. Dùng BuildKit stage scan khi cần, kèm provenance/CI records.
3. Nếu binary chứa linked dependencies, đối chiếu compile inputs và giới hạn scanner.
4. Ghi scope rõ để không gọi compiler “installed runtime package”.

**Bài học:** “Không còn trong final filesystem” không đồng nghĩa “không ảnh hưởng chuỗi cung ứng”.

## 45. Case study: cùng tag nhưng digest khác, điều tra CVE sai đối tượng

Team deploy `api:prod` lên production. Sau đó họ push lại `api:prod` sang image mới; production vẫn chạy container từ **digest cũ**. Dashboard chỉ lưu tag nên tra SBOM hiện tại của `api:prod` và kết luận không có dependency bị ảnh hưởng.

**Khắc phục:**

- Lưu image digest thực resolve/pull tại deploy.
- SBOM gắn với digest/platform, không chỉ tag.
- Runtime inventory ghi service/environment/owner/digest.
- Với advisory mới, truy vấn image **đang chạy** chứ không chỉ “latest”.
- Giữ SBOM các releases cũ.

**Bài học:** SBOM đúng cho image mới vẫn **sai đối tượng** nếu dùng để đánh giá image cũ.

## 46. Case study: SBOM chính xác nhưng finding vẫn cần security triage

Scanner báo package native trong Alpine image có CVE dựa vào upstream version. SBOM ghi đúng package release. Nhóm lập tức đánh dấu tất cả workloads có package đó là “exploitable”.

**Điểm cần tách:**

- SBOM có thể **đúng** về installed component/version.
- Vulnerability matcher có thể quá rộng hoặc thiếu distro backport mapping.
- Lỗ hổng có thể chỉ ảnh hưởng code path không được dùng.
- VEX `not_affected` cần issuer/trust/justification.

**Quy trình:**

1. Đọc advisory chính thức và affected range.
2. Đối chiếu distro package release, patches và binary thật.
3. Kiểm tra runtime exposure/criticality.
4. Chọn fix, mitigation hoặc VEX theo bằng chứng.
5. Ghi kết luận gắn với **artifact digest, CVE và ngày đánh giá**.

**Bài học:** SBOM hỗ trợ **định vị và truy vết**, không thay thế vulnerability assessment.

## 47. Câu hỏi tự kiểm tra

**Câu 1.** SBOM có phải chứng nhận image không có CVE?

*Gợi ý:* Không. Nó là bản kê thành phần/quan hệ, cần advisory và triage riêng.

**Câu 2.** Vì sao `requirements.txt` không đủ mô tả toàn Docker image?

*Gợi ý:* Base image chứa OS packages/native libraries và còn binary/manual COPY.

**Câu 3.** Trường nào giúp tìm package trong inventory?

*Gợi ý:* Name, version, ecosystem/type, PURL/CPE, supplier và artifact linkage.

**Câu 4.** `pkg:pypi/idna@3.10` có phải Docker image digest?

*Gợi ý:* Không. Đó là package identity.

**Câu 5.** Vì sao tag `prod` không nên là khóa duy nhất gắn SBOM?

*Gợi ý:* Tag mutable; dùng digest/platform.

**Câu 6.** SPDX `NOASSERTION` trong license có nghĩa package chắc chắn không có license?

*Gợi ý:* Không. SBOM author không đưa ra khẳng định.

**Câu 7.** Hai scanners cho package count khác nhau nghĩa image bị thay?

*Gợi ý:* Chưa chắc; so digest/platform, tool version/cataloger.

**Câu 8.** Docker Scout mặc định JSON có luôn là SPDX JSON?

*Gợi ý:* Không; dùng `--format spdx`.

**Câu 9.** BuildKit mặc định scan mọi build stage không?

*Gợi ý:* Không. Thường scan final stage, có cờ/ARG để mở rộng phạm vi.

**Câu 10.** `--sbom=true --load` bảo đảm có attestation ở registry?

*Gợi ý:* Không. Phụ thuộc exporter/store và có push hay chưa.

**Câu 11.** Cùng tag có thể khác binary giữa AMD64 và ARM64 không?

*Gợi ý:* Có. Multi-platform index trỏ manifests khác nhau.

**Câu 12.** Một package không xuất hiện trong SBOM chứng minh không nằm trong binary?

*Gợi ý:* Không. Scanner giới hạn, đặc biệt vendored/static-linked code.

**Câu 13.** VEX có thay SBOM package list không?

*Gợi ý:* Không. VEX truyền đạt tình trạng ảnh hưởng của vulnerability.

**Câu 14.** Lab có `pip show idna` nhưng SBOM không có idna. Làm gì?

*Gợi ý:* Kiểm tra scanner/source/metadata/version/scope và ghi nhận coverage gap.

**Câu 15.** Làm sao xác định service production chứa affected package?

*Gợi ý:* Package identity → image digest/platform → runtime deployment/owner.

**Câu 16.** Rủi ro khi công khai SBOM?

*Gợi ý:* Tên private packages, version, topology/metadata nội bộ.

**Câu 17.** File SBOM do tool xuất thành công có tự đáng tin về nguồn không?

*Gợi ý:* Không. Cần integrity/signature/trust và artifact matching.

**Câu 18.** Vì sao giữ SBOM image cũ?

*Gợi ý:* Bản cũ có thể vẫn chạy hoặc cần điều tra incident/hậu kiểm.

## 48. Checklist quản trị SBOM trong dự án Docker

- [ ] Đã xác định phạm vi SBOM: source, build stage, final image, multi-platform hay hệ thống.
- [ ] Mỗi SBOM gắn với **artifact identity** đáng tin, không chỉ mutable tag.
- [ ] Index digest và platform manifests được phân biệt khi cần.
- [ ] Tool/version, schema version, creation timestamp và scan scope được lưu.
- [ ] Chọn SPDX/CycloneDX theo consumer và validate schema.
- [ ] Có package name/version/ecosystem/supplier/identifier phù hợp.
- [ ] Các unknowns và quan hệ thiếu được ghi nhận, không tự bịa.
- [ ] OS packages, app dependencies, binary COPY và vendored deps được đánh giá.
- [ ] Không mặc định BuildKit scan mọi build stages; khai báo thêm khi cần.
- [ ] Đối chiếu SBOM với lockfile/package manager và dependencies đã biết.
- [ ] Có quality gate cho file rỗng bất thường, metadata thiếu, artifact mismatch.
- [ ] Không nhầm local image ID với registry manifest digest.
- [ ] Nếu dùng attestation, xác minh builder/exporter/store/registry có giữ metadata.
- [ ] Phân biệt SBOM, provenance, signature, scan và VEX.
- [ ] Khi có CVE mới, truy vấn package identity và nối tới deployment/owner.
- [ ] Có triage CVE/backport/not-affected, không kết luận chỉ từ version.
- [ ] Sinh SBOM mới sau khi nâng deps/base image hoặc đổi artifact.
- [ ] Có retention/backup/access control cho inventory phục vụ điều tra.
- [ ] SBOM/CI logs không tiết lộ token/credentials/metadata nhạy cảm.
- [ ] CI kiểm tra SBOM output tồn tại/parse được trước khi release.
- [ ] Multi-stage build được đánh giá cả runtime deps và build materials.
- [ ] Scanner/generator được quản lý và nâng cấp có test hồi quy.
- [ ] Không chạy script cài đặt không tin cậy hoặc push artifact vào registry lạ.
- [ ] Lab dùng Docker context được phép, cleanup đúng resources, không xóa volumes dữ liệu.
- [ ] Có owner chịu trách nhiệm inventory drift và SBOM chất lượng thấp.

## 49. Tổng kết

**SBOM là nền tảng kiểm kê phụ thuộc của một phần mềm hay Docker image được định danh rõ.** Nó mô tả các component và khi đủ dữ liệu, quan hệ giữa chúng: OS packages, language dependencies, bundled files và supplier/license. SPDX và CycloneDX là hai chuẩn phổ biến, nhưng **độ chính xác/độ phủ phụ thuộc scanner, phạm vi build và metadata**.

Một SBOM có ích không dừng ở file JSON. Cần biết **thuộc digest/platform nào**, tạo bởi tool/version nào, đã kiểm kê được gì, còn thiếu gì và liên kết với service/owner ra sao. Khi có CVE, SBOM hỗ trợ truy vấn phạm vi ảnh hưởng; vulnerability assessment, VEX và remediation là các bước riêng.

Trong Docker, có thể dùng **Docker Scout hoặc Syft** để quét image, hoặc **BuildKit SBOM attestation** ở build time. Multi-stage, image đa platform, image store, registry và khả năng truy xuất attestations đều cần kiểm tra. **SBOM không tự là chữ ký, provenance hay bảo đảm image an toàn.**

Quy trình nên ghi nhớ: **định nghĩa scope → build artifact → tạo SBOM → validate/đối chiếu → gắn digest/platform → lưu cùng release → nối deployment/owner → cập nhật theo advisory và artifact mới**. Nhờ vậy SBOM trở thành dữ liệu vận hành có giá trị trong quản trị chuỗi cung ứng Docker.

## Tài liệu tham khảo chính thức

- [Docker Docs — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): BuildKit, `--attest type=sbom`, phạm vi final/build stage, scan context.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): in-toto attestations, image index và builder/image store.
- [Docker Docs — docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--sbom`, `--attest`, `--push` và `--load`.
- [Docker Docs — Docker Scout SBOMs](https://docs.docker.com/scout/how-tos/view-create-sboms/): tạo/đọc SBOM, attestation có sẵn và image indexing.
- [Docker Docs — docker scout sbom CLI](https://docs.docker.com/reference/cli/docker/scout/sbom/): formats, source prefixes, `--platform`, `--output`.
- [Anchore Syft — project](https://github.com/anchore/syft): image/filesystem cataloging và SPDX/CycloneDX.
- [Anchore Syft — CLI Reference](https://oss.anchore.com/docs/reference/syft/cli/): output, scan sources và version caveats.
- [SPDX — Specifications](https://spdx.dev/use/specifications/): SPDX 2.x/3.x.
- [SPDX 2.3 — Relationships](https://spdx.github.io/spdx-spec/v2.3/relationships-between-SPDX-elements/): `DESCRIBES`, `CONTAINS`, `DEPENDS_ON`.
- [CycloneDX — Specification Overview](https://cyclonedx.org/specification/overview/): components, services, dependencies, vulnerabilities.
- [Ecma International — ECMA-424](https://ecma-international.org/publications-and-standards/standards/ecma-424/): tiêu chuẩn CycloneDX.
- [Package URL specification](https://github.com/package-url/purl-spec): cú pháp `pkg:` và identity theo ecosystem.
- [CISA — 2025 SBOM Minimum Elements](https://www.cisa.gov/sites/default/files/2025-08/2025_CISA_SBOM_Minimum_Elements.pdf): các trường tối thiểu SBOM.
- [CISA — Framing Software Component Transparency 2024](https://www.cisa.gov/sites/default/files/2024-10/SBOM%20Framing%20Software%20Component%20Transparency%202024.pdf): maturity, metadata, identity và relationships.
- [Docker Docs — Image digests](https://docs.docker.com/dhi/core-concepts/digests/): digest identity vs tag.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): manifest, index, layers và OCI image.

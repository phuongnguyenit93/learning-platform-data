# SBOM là gì và hỗ trợ bảo mật image ra sao

> **Bối cảnh mô-đun:** Bài học thuộc chương **Kiểm kê thành phần** của **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container từ thiết kế và build image, quét lỗ hổng, SBOM, bảo vệ registry đến giới hạn đặc quyền Linux, quản lý secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Trong chuỗi này, SBOM là cơ sở dữ liệu có cấu trúc để biết **một image chứa những thành phần phần mềm nào, phiên bản nào, phụ thuộc ra sao và cần điều tra ở đâu khi xuất hiện rủi ro**.

Một image container có thể bao gồm hệ điều hành tối giản, runtime, thư viện native, package ngôn ngữ, mã ứng dụng, binary được copy từ stage khác và các thành phần do nhà cung cấp đưa vào. Nếu chỉ nhìn Dockerfile hoặc tên tag, đội bảo mật khó biết những package nào thực sự được phân phối và image nào chịu ảnh hưởng khi có CVE. **Software Bill of Materials (SBOM)** giải quyết một phần bài toán đó bằng cách mô tả thành phần và quan hệ của chúng trong một artifact hoặc phạm vi phần mềm đã xác định.

**Điểm cần nhớ:** SBOM là **bản kiểm kê có cấu trúc**, không phải chứng nhận image an toàn, không phải kết quả quét lỗ hổng và cũng không tự chứng minh nguồn gốc. Giá trị của nó phụ thuộc vào phạm vi, độ bao phủ, độ chính xác, cách gắn với digest, nguồn tạo và quy trình cập nhật.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích SBOM là gì, giải quyết bài toán nào trong quản trị image và supply chain.
2. Phân biệt SBOM với Dockerfile, danh sách layer, vulnerability scan, provenance, chữ ký và VEX.
3. Nhận diện các nhóm thành phần trong container image: OS packages, thư viện ngôn ngữ, native libraries, binary, ứng dụng và dependency bắc cầu.
4. Đọc các trường quan trọng của SPDX và CycloneDX: supplier, name, version, PURL/CPE, hash, license, dependency graph, metadata và timestamp.
5. Phân biệt SBOM ở cấp source, build, final image, platform manifest và runtime.
6. Tạo SBOM từ image bằng công cụ phù hợp, gắn SBOM với digest/attestation và kiểm tra tính toàn vẹn.
7. Kết hợp SBOM với dữ liệu CVE, VEX, exploitability, dependency reachability và inventory workload để ưu tiên xử lý.
8. Thiết kế quy trình CI/CD và registry để phát hành, lưu trữ, xác minh, cập nhật và truy vấn SBOM.
9. Dùng SBOM trong tình huống zero-day, image bị ảnh hưởng, license review và ứng phó sự cố.

## 2. SBOM là gì?

**SBOM (Software Bill of Materials)** là bản kê khai máy có thể xử lý được về các thành phần phần mềm thuộc một sản phẩm hoặc một phạm vi xác định. Một SBOM tốt thường mô tả:

- **Thành phần:** tên, nhà cung cấp, phiên bản, loại package hoặc file.
- **Định danh:** Package URL (PURL), CPE nếu phù hợp, checksum/hash và định danh khác.
- **Quan hệ:** ứng dụng chứa package nào, package phụ thuộc package nào, dependency trực tiếp hay bắc cầu.
- **Thông tin nguồn:** supplier, author, tool tạo, thời điểm và phạm vi kiểm kê.
- **Thông tin pháp lý/bảo trì:** license, external references, ghi chú hoặc thuộc tính mở rộng theo format.

Có thể hình dung:

~~~text
orders-api image
  ├── Application: orders-api 2.4.0
  ├── OS packages
  │    ├── libc
  │    ├── openssl
  │    └── ca-certificates
  ├── Runtime: Node.js
  ├── Direct dependencies
  │    ├── express
  │    └── pg
  └── Transitive dependencies
       ├── body-parser
       ├── accepts
       └── pg-protocol
~~~

Đây là sơ đồ minh họa, không phải kết quả quét thật. Một dependency graph chính xác có thể sâu và phức tạp hơn; cùng tên package nhưng khác ecosystem, phiên bản, distro hoặc nguồn phát hành có thể là các thành phần khác nhau.

### 2.1. SBOM trả lời những câu hỏi nào?

| Câu hỏi | SBOM hỗ trợ như thế nào |
|---|---|
| Image có package OpenSSL không? | Tìm component, package identifier và version trong inventory |
| Image nào dùng thư viện bị CVE ảnh hưởng? | Truy vấn component/version rồi liên kết tới digest và workload |
| Một package đến từ dependency nào? | Dựa vào dependency graph và quan hệ khai báo |
| Image có package license cần review không? | Xem thông tin license và supplier theo phạm vi SBOM |
| Khi thay base image, thành phần nào thay đổi? | So sánh SBOM giữa hai digest/release |
| Image có chứa package không còn được hỗ trợ? | Đối chiếu version/lifecycle với nguồn advisory |
| Một incident có thể ảnh hưởng những workload nào? | Liên kết digest → SBOM → deployment/runtime inventory |

### 2.2. SBOM không tự trả lời mọi câu hỏi bảo mật

SBOM có thể cho biết package xuất hiện trong inventory, nhưng thường **không tự chứng minh**:

- Package có thực sự được gọi ở runtime hay không.
- Đường mã bị lỗi có thể truy cập từ bên ngoài hay không.
- Cấu hình container có làm lỗ hổng khai thác được không.
- Binary đã được vá bằng backport nhưng version string không đổi hay chưa.
- Builder có dùng đúng source/revision đã khai báo hay không.
- Image có secret, malware hoặc cấu hình sai hay không.

Muốn trả lời các câu hỏi này phải kết hợp vulnerability scanning, VEX, provenance, chữ ký, configuration analysis, runtime telemetry và threat model.

## 3. SBOM hỗ trợ bảo mật image như thế nào?

~~~mermaid
flowchart TD
    A["Source + lockfiles + base image"] --> B["Build image"]
    B --> C["Final OCI digest / platform manifests"]
    C --> D["Generate SBOM"]
    D --> E["Validate scope, IDs, dependency graph"]
    E --> F["Match CVE / license / advisory data"]
    F --> G["Triage: exploitability, VEX, owner"]
    G --> H["Policy gate / release decision"]
    H --> I["Registry + deployment inventory"]
    I --> J["Find affected digests and workloads"]
    J --> K["Patch, rebuild, rescan, attest"]
~~~

SBOM giúp tổ chức chuyển từ **đoán theo tên image** sang truy vấn theo thành phần và định danh. Khi có advisory mới, đội bảo mật có thể:

1. Xác định package và phiên bản bị ảnh hưởng.
2. Tìm các SBOM chứa package đó.
3. Liên kết SBOM với image digest cụ thể.
4. Tìm workload đang chạy digest tương ứng.
5. Xác định owner, mức phơi lộ, khả năng khai thác và biện pháp vá/giảm thiểu.
6. Xác minh image mới sau khi rebuild đã không còn thành phần bị ảnh hưởng hoặc đã có VEX hợp lệ.

### 3.1. Ví dụ: CVE trong thư viện được phát hiện sau phát hành

Giả sử một advisory mới ảnh hưởng package `lib-example` trong một dải phiên bản. Tổ chức có hàng trăm image với các tag khác nhau. Nếu chỉ lưu tên/tag, việc tìm thủ công rất chậm. Nếu SBOM đã được liên kết với digest:

~~~text
Advisory
  -> package identifier + affected version range
  -> SBOM component matches
  -> image digest(s)
  -> registry/release record
  -> Kubernetes Deployment/Pod imageID
  -> product owner / technical owner
  -> patch, rebuild, rollout, verify
~~~

Đây là khả năng **truy vấn tác động**. SBOM không tự quyết định có khai thác được hay không; đội kỹ thuật phải xem package có nằm trong final artifact, code path có dùng nó, runtime exposure và hướng dẫn của vendor.

### 3.2. Lợi ích chính trong container security

- **Vulnerability response:** Tìm image bị ảnh hưởng khi CVE mới xuất hiện.
- **Base image governance:** Tìm downstream images sử dụng base/package có vấn đề.
- **Supply-chain transparency:** Mô tả thành phần và dependency graph.
- **License/compliance:** Phát hiện license cần review và theo dõi nghĩa vụ.
- **Release assurance:** Gắn inventory với digest, provenance và approval.
- **Incident response:** Xác định phạm vi image/workload liên quan.
- **Change analysis:** So sánh component trước/sau rebuild để phát hiện thay đổi ngoài dự kiến.

## 4. Phân biệt SBOM với những khái niệm gần nhau

| Khái niệm | Mục đích | Quan hệ với SBOM |
|---|---|---|
| **Dockerfile** | Mô tả cách build image | Là đầu vào tham khảo; không phản ánh đầy đủ package cuối cùng |
| **Image layers/manifest** | Lưu trữ nội dung và cấu trúc OCI | Là artifact được kiểm kê; SBOM mô tả thành phần bên trong |
| **Vulnerability scan** | Tìm package có thể khớp advisory/CVE | Thường sử dụng SBOM hoặc tự phân tích image |
| **Provenance** | Mô tả builder, source, materials và quá trình build | Bổ sung nguồn gốc; không thay danh sách component |
| **Chữ ký** | Xác minh identity đã ký artifact/attestation | Bảo vệ tính toàn vẹn và nguồn phát hành của SBOM nếu ký đúng |
| **VEX** | Trình bày trạng thái ảnh hưởng/khả năng bị tác động của sản phẩm trước một vulnerability | Bổ sung triage cho finding; không thay inventory |
| **Runtime inventory** | Ghi image nào đang chạy ở đâu | Liên kết digest với môi trường triển khai |
| **CIS/container configuration scan** | Phân tích cấu hình runtime/image | Bổ sung các rủi ro không thể hiện bằng package inventory |

**Ví dụ:** SBOM ghi image chứa `openssl 3.x`. Scanner tìm advisory phù hợp. VEX có thể giải thích một vulnerability cụ thể không ảnh hưởng vì code path bị lỗi không có mặt trong build, hoặc trạng thái vẫn đang điều tra. Provenance xác minh image được tạo từ builder/source nào. Runtime inventory cho biết digest đó đang chạy ở cluster nào.

## 5. Phạm vi SBOM: phải nói rõ “kiểm kê cái gì”

Không tồn tại một SBOM duy nhất tự động mô tả mọi thứ trong vòng đời phần mềm. Trước khi tạo, cần xác định **subject, boundary và thời điểm**.

| Phạm vi | Nội dung | Dùng để |
|---|---|---|
| **Source SBOM** | Dependency được khai báo trong source/lockfiles | Review trước build, phân tích direct/transitive dependencies |
| **Build environment SBOM** | Compiler, builder tools, plugins, package trong build stage | Bảo vệ môi trường build và điều tra build compromise |
| **Final image SBOM** | Thành phần được phát hiện trong runtime image cuối | Quét image trước khi phát hành và theo dõi CVE |
| **Base image SBOM** | Thành phần của base image cụ thể | Theo dõi upstream và tác động tới downstream |
| **Platform-specific SBOM** | Thành phần của manifest theo kiến trúc | So sánh amd64/arm64 hoặc platform khác |
| **Runtime/deployment inventory** | Image digest và thành phần liên kết với workload | Tìm nơi thực sự sử dụng artifact |

### 5.1. Source SBOM và final image SBOM khác nhau

Một file lock có thể liệt kê dependency dev/test không được đóng gói vào final image. Ngược lại, final image có thể chứa OS packages, runtime libraries hoặc binary không được khai báo trong lockfile ứng dụng.

**Không dùng source SBOM thay cho final image SBOM** nếu mục tiêu là biết image được phân phối chứa gì. Nên dùng source/build information để tăng coverage và đối chiếu với inventory từ image.

### 5.2. Multi-stage build cần phân biệt builder và runtime

Ví dụ Dockerfile nhiều stage:

~~~dockerfile
FROM golang:1.24 AS build
WORKDIR /src
COPY . .
RUN go build -o /out/orders-api ./cmd/orders-api

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=build /out/orders-api /orders-api
USER 65532:65532
ENTRYPOINT ["/orders-api"]
~~~

Final runtime image có thể chỉ chứa binary và runtime/base files; compiler, Go build tools và source tree không nhất thiết xuất hiện trong final filesystem. Vì vậy:

- **Final image SBOM** trả lời những gì được phân phối trong runtime artifact theo khả năng nhận diện.
- **Builder/build SBOM** giúp kiểm kê compiler, plugins và môi trường đã tạo artifact.
- **Provenance** liên kết build materials/recipe với output digest.
- Binary analysis hoặc build metadata có thể cần thiết để nhận diện thư viện đã được static link vào binary.

Không yêu cầu final image phải chứa mọi toolchain của builder; cũng không bỏ qua builder chỉ vì nó không được deploy.

### 5.3. Image layer và filesystem cuối cùng không hoàn toàn giống nhau

Image OCI là tập các layer được xếp chồng. Một package/file được tạo ở layer trước và xóa ở layer sau có thể **không xuất hiện trong filesystem hợp nhất cuối cùng**, nhưng bytes vẫn có thể tồn tại trong layer blob cũ. Tùy cách công cụ tạo SBOM, inventory có thể tập trung vào merged root filesystem, package database hoặc phân tích layer.

Vì vậy:

- SBOM final-rootfs không tự chứng minh layer history không chứa dữ liệu nhạy cảm.
- Nếu image từng thêm rồi xóa package/secret, cần kiểm tra layer/history và artifact bytes theo mục tiêu.
- Scanner và SBOM generator có thể có cách diễn giải layer khác nhau; ghi rõ tool/version và scan scope.
- Cách tốt nhất là **không đưa secret/file không cần thiết vào layer ngay từ đầu**, không trông chờ xóa ở layer sau.

### 5.4. Host kernel không nằm trong container image

Container thường chia sẻ kernel của host. Một SBOM image không phải danh sách đầy đủ kernel, kernel modules, container runtime, CNI, CSI hoặc node agents của cluster. Muốn đánh giá các thành phần đó cần **host/node inventory** và runtime/platform SBOM riêng.

## 6. Thành phần nào cần được kiểm kê?

| Nhóm | Ví dụ | Cách nhận diện thường gặp | Khoảng trống cần chú ý |
|---|---|---|---|
| OS packages | Debian packages, Alpine packages, RPM | Package database, distro metadata | Backport, package database bị lược bỏ |
| Language dependencies | npm, PyPI, Maven, NuGet, Go modules, Ruby gems | Lockfile, metadata package | Vendored code, dependency tải động |
| Native libraries | OpenSSL, libc, libxml2 | OS DB, binary/file analysis | Static linking, file bị đổi tên |
| Runtime | Node.js, Python, JVM, .NET runtime | Binary/package metadata | Runtime build custom hoặc bundle riêng |
| Application | API binary, jar, frontend bundle | Build metadata, file/package analysis | Tên/version không có trong binary |
| Vendor components | Agent, SDK, proprietary library | Vendor SBOM, package metadata | Thiếu supplier/version hoặc license |
| Scripts/tools | Shell, CLI, helper binaries | File inventory, package metadata | Script không khai báo package manager |
| Firmware/model/data | Trong các artifact có liên quan | Format chuyên biệt | Không phải mọi tool image đều nhận diện |

### 6.1. Direct và transitive dependencies

- **Direct dependency:** Ứng dụng khai báo trực tiếp, ví dụ `orders-api` dùng `express`.
- **Transitive dependency:** Package được dependency khác kéo vào, ví dụ `express` phụ thuộc package khác.

Một CVE có thể nằm ở dependency bắc cầu mà developer không gọi trực tiếp. Dependency graph giúp tìm **đường phụ thuộc**, nhưng độ đầy đủ phụ thuộc package manager, lockfile, tool và cách bundle.

### 6.2. Vendored và static-linked code

Một ứng dụng có thể copy thư viện source vào repo, nhúng mã vào binary hoặc link tĩnh mà không còn package metadata thông thường. Một SBOM generator dựa vào OS package DB/lockfiles có thể bỏ sót hoặc chỉ nhận diện một phần.

Đối với thành phần như vậy:

- Bổ sung thông tin từ build system, vendor manifests hoặc source inventory.
- Dùng binary analysis khi phù hợp.
- Ghi rõ coverage/unknowns; không tạo version giả để làm report trông đầy đủ.
- Có quy trình owner xác nhận và cập nhật khi vendor phát hành advisory.

### 6.3. Thành phần tải ở runtime

Nếu container tải plugin, model, rule bundle hoặc package từ mạng sau khi khởi động, SBOM tạo lúc build có thể **không bao gồm nội dung được tải về sau đó**. Cần inventory/runtime monitoring riêng, kiểm soát nguồn và hash/signature của artifact tải động, hoặc thiết kế không cho runtime tải mã tùy tiện.

## 7. Cấu trúc dữ liệu của SBOM

Một SBOM không chỉ là danh sách tên và version. Nó cần đủ thông tin để **định danh đúng package, thể hiện quan hệ và liên kết với subject**.

### 7.1. Các trường nên có

| Trường | Ý nghĩa | Vì sao hữu ích |
|---|---|---|
| Format/spec version | SPDX hoặc CycloneDX và version | Parser biết cách đọc đúng schema |
| BOM ID/serial number | Định danh của bản SBOM | Tránh nhầm các bản sinh ra ở thời điểm khác |
| Subject/root component | Image/application được mô tả | Biết inventory thuộc artifact nào |
| Supplier/originator | Bên cung cấp/thành phần tạo | Phân biệt upstream |
| Component name/version | Tên và phiên bản | Tìm package |
| PURL | Định danh package theo ecosystem | Tránh trùng tên giữa các hệ sinh thái |
| CPE (khi phù hợp) | Định danh sản phẩm theo CPE | Hỗ trợ khớp vulnerability feeds |
| Hash/checksum | Fingerprint nội dung thành phần | Hỗ trợ đối chiếu integrity |
| Dependency relationships | Quan hệ phụ thuộc | Truy tìm package bắc cầu |
| License | Khai báo license/expressions | Hỗ trợ review tuân thủ |
| External references | Source, homepage, advisory, download URL | Truy vết thông tin upstream |
| Author/tool/timestamp | Ai/công cụ nào tạo, khi nào | Audit và đánh giá độ mới |
| Scope/completeness | Đối tượng/phần nào được phân tích | Hiểu giới hạn coverage |

### 7.2. PURL và CPE khác nhau

**Package URL (PURL)** là cách định danh package theo ecosystem/type, namespace, name, version và qualifiers. Ví dụ:

~~~text
pkg:npm/express@4.19.2
pkg:pypi/requests@2.32.3
pkg:maven/org.example/library@1.5.0
pkg:deb/debian/openssl@3.0.13-1~deb12u1?distro=debian-12
~~~

Các ví dụ minh họa cách viết, không khẳng định đây là phiên bản hiện hành hoặc package trong một image thật. PURL giúp phân biệt package cùng tên ở các ecosystem khác nhau.

**CPE (Common Platform Enumeration)** dùng để định danh sản phẩm/phần mềm theo mô hình CPE. Một package có thể có PURL rõ nhưng không có CPE phù hợp, hoặc scanner cần ánh xạ tên/version sang CPE. **Không nên ép tạo CPE khi không có mapping đáng tin.**

### 7.3. Hash và version không thay thế nhau

Version có thể thiếu, không chuẩn hóa hoặc do vendor backport. Hash có thể giúp nhận diện đúng bytes, nhưng hash chỉ hữu ích khi:

- Thuật toán/giá trị được ghi chính xác.
- Biết hash áp vào package/archive/binary nào.
- Có nguồn tin cậy để so sánh.
- Không nhầm hash của file với digest OCI manifest/index.

SBOM image nên liên kết với **image digest** và có component hashes khi tool/nguồn cung cấp được.

## 8. Hai định dạng phổ biến: SPDX và CycloneDX

### 8.1. SPDX

**SPDX (Software Package Data Exchange)** là chuẩn mở được dùng rộng rãi cho mô tả package, file, license và quan hệ giữa các thành phần. SPDX có các dạng tuần tự hóa như JSON, tag-value và RDF/XML; khả năng cụ thể phụ thuộc phiên bản/spec và toolchain.

Điểm thường quan tâm:

- Package/file/snippet information.
- Supplier, originator, version và external references.
- Checksums và package identifiers.
- License declared/concluded và license expressions.
- Relationships giữa các thành phần và document.
- Creation info, creator và thời điểm tạo.

SPDX hữu ích khi cần kết hợp **component inventory với license/compliance metadata**.

### 8.2. CycloneDX

**CycloneDX** là chuẩn BOM do OWASP khởi xướng, hỗ trợ component inventory, dependency graph, services và các dữ liệu liên quan supply-chain/security theo phiên bản. Các biểu diễn phổ biến gồm JSON và XML; một số hệ sinh thái hỗ trợ Protobuf.

Các phần thường gặp:

- `bomFormat` và `specVersion`.
- `metadata` cho công cụ, timestamp và root component.
- `components` mô tả các package/library.
- `dependencies` mô tả quan hệ phụ thuộc.
- `externalReferences`, license và hashes.
- Các cấu trúc liên quan vulnerability/VEX hoặc service tùy schema.

### 8.3. Chọn format theo hệ sinh thái và mục tiêu

| Tiêu chí | SPDX | CycloneDX |
|---|---|---|
| Package inventory | Có | Có |
| Dependency graph | Có | Có |
| License/compliance | Rất mạnh | Có |
| Security/VEX ecosystem | Có khả năng mở rộng/tích hợp | Có cấu trúc security/VEX được sử dụng rộng |
| Tool support | Rộng trong compliance/build systems | Rộng trong AppSec/container tooling |
| Lựa chọn | Theo yêu cầu đối tác, compliance, toolchain | Theo yêu cầu AppSec, scanner và platform |

**Không có quy tắc mọi tổ chức phải chọn đúng một format.** Có thể xuất cả hai khi có lý do, nhưng cần xác định nguồn authoritative, phiên bản schema và cách giữ quan hệ với cùng subject digest. Chuyển đổi qua lại có thể mất một số trường hoặc quan hệ; kiểm tra tính tương đương thay vì chỉ đổi extension.

## 9. Ví dụ đọc một CycloneDX SBOM rút gọn

~~~json
{
  "bomFormat": "CycloneDX",
  "specVersion": "1.6",
  "serialNumber": "urn:uuid:00000000-0000-4000-8000-000000000010",
  "version": 1,
  "metadata": {
    "timestamp": "2026-12-14T00:00:00Z",
    "tools": [
      {
        "vendor": "Example",
        "name": "sbom-generator",
        "version": "1.0.0"
      }
    ],
    "component": {
      "type": "container",
      "name": "orders-api",
      "version": "2.4.0",
      "bom-ref": "orders-api-2.4.0"
    }
  },
  "components": [
    {
      "type": "library",
      "name": "express",
      "version": "4.19.2",
      "bom-ref": "pkg:npm/express@4.19.2",
      "purl": "pkg:npm/express@4.19.2",
      "licenses": [
        { "license": { "id": "MIT" } }
      ]
    },
    {
      "type": "library",
      "name": "requests",
      "version": "2.32.3",
      "bom-ref": "pkg:pypi/requests@2.32.3",
      "purl": "pkg:pypi/requests@2.32.3"
    }
  ],
  "dependencies": [
    {
      "ref": "orders-api-2.4.0",
      "dependsOn": [
        "pkg:npm/express@4.19.2",
        "pkg:pypi/requests@2.32.3"
      ]
    }
  ]
}
~~~

**Cách đọc:**

1. `bomFormat`/`specVersion` xác định format và schema.
2. `serialNumber`/`version` định danh một bản BOM.
3. `metadata.component` là component gốc được mô tả.
4. `components` liệt kê package và identifier.
5. `dependencies` thể hiện quan hệ của root component với các dependency trong ví dụ.
6. `timestamp`/`tools` giúp đánh giá thời điểm và công cụ tạo.

Đây là **ví dụ rút gọn phục vụ đọc hiểu**, không phải SBOM đầy đủ của một image thực: thiếu digest subject, supplier, hash, đầy đủ quan hệ, OS packages và coverage statement. Trước khi dùng làm gate, phải validate bằng schema/version của CycloneDX được tổ chức chấp nhận và gắn SBOM với digest bằng attestation hoặc inventory record có integrity.

## 10. SBOM gắn với image digest: điều kiện quan trọng nhất

Một SBOM chỉ hữu ích khi người đọc biết **nó mô tả artifact cụ thể nào**. Tên `orders-api:prod` không đủ vì tag có thể thay đổi. Cần liên kết:

~~~text
Registry:       registry.example.invalid/team/orders-api
Release tag:    2.4.0
OCI index:      sha256:<index-digest>
amd64 manifest: sha256:<amd64-manifest-digest>
arm64 manifest: sha256:<arm64-manifest-digest>
SBOM subject:   digest tương ứng đã được xác minh
SBOM format:    CycloneDX hoặc SPDX + spec version
Generated by:   tool + version + source
Created at:     timestamp
~~~

### 10.1. Index digest và platform manifest

Với multi-platform image:

- OCI index có thể trỏ đến nhiều platform manifests.
- Mỗi manifest có thể chứa package/version khác nhau.
- Scanner có thể chọn platform dựa trên host mặc định nếu không chỉ định.
- SBOM gắn index digest cần mô tả rõ là **tổng hợp các platform** hay có SBOM riêng cho từng manifest.

**Khuyến nghị:** Kiểm kê và scan từng platform manifest được phát hành, hoặc dùng tool có thể phân tích index và xuất kết quả theo platform rõ ràng. Không gộp package list của amd64/arm64 rồi quên ghi nguồn, vì một CVE có thể chỉ ảnh hưởng một platform.

### 10.2. Tag đổi nhưng SBOM không đổi

Nếu `:prod` ban đầu trỏ digest A rồi chuyển sang B, SBOM của A vẫn mô tả A. Không sửa tag trong catalog rồi coi SBOM cũ là inventory của B. Mọi build/rebuild tạo digest mới cần **SBOM mới hoặc bằng chứng rõ ràng về nội dung không đổi** theo chính sách.

### 10.3. Registry referrers và artifact association

SBOM có thể được lưu:

- Dưới dạng file trong hệ thống artifact/release.
- Như một OCI artifact/referrer liên kết với image subject.
- Trong một attestation/predicate được ký.
- Trong inventory service, với digest và URI có integrity.

OCI referrers và khả năng truy vấn artifact phụ thuộc registry, version và tool. Không giả định mọi registry hỗ trợ cùng semantics. Nếu SBOM được lưu riêng, phải giữ **binding bất biến tới subject digest** và kiểm soát quyền thay thế/xóa.

### 10.4. Chữ ký/attestation bảo vệ tính toàn vẹn

Một SBOM có thể bị sửa sau khi sinh. Gắn nó trong attestation được ký bởi builder hoặc identity phát hành giúp người nhận xác minh:

- SBOM subject có đúng digest không?
- Signer/builder identity có được tin không?
- Attestation có bị sửa/thu hồi hoặc vi phạm policy không?
- SBOM được sinh ở build stage nào, từ input nào, tool/version nào?

**Chữ ký SBOM không chứng minh SBOM đầy đủ hoặc chính xác tuyệt đối.** Nó chứng minh một identity đã ký nội dung cụ thể; chất lượng vẫn phụ thuộc tool và quy trình.

## 11. Tạo SBOM từ container image

### 11.1. Tạo ở thời điểm build hay scan sau build?

| Cách tạo | Ưu điểm | Giới hạn |
|---|---|---|
| Build-time SBOM/attestation | Gần với build process, có thể gắn provenance và digest | Tool có thể bỏ sót package hoặc chưa nhìn được artifact ngoài phạm vi |
| Post-build image scan | Phân tích image thực tế được phân phối | Phụ thuộc khả năng giải nén/nhận diện của scanner; cần gắn đúng digest |
| Source/lockfile SBOM | Có dependency graph tốt trong hệ sinh thái package | Có thể chứa dev deps không vào image và thiếu OS/native packages |
| Vendor-provided SBOM | Có thể cung cấp thông tin binary/vendor không dễ phân tích | Cần xác minh subject, nguồn và độ cập nhật |
| Runtime inventory | Thấy image thực sự đang chạy | Không tự thay SBOM; cần liên kết digest |

**Mô hình mạnh:** Sinh SBOM trong build, phân tích final image sau build, so sánh hai kết quả, validate và gắn attestation tới digest được phát hành.

### 11.2. Ví dụ Syft tạo CycloneDX

Trong môi trường lab hoặc CI đã được cấp quyền:

~~~bash
# Thay image reference bằng digest thực được phép kiểm tra.
syft registry.example.invalid/team/orders-api@sha256:<digest-thuc-te> \
  -o cyclonedx-json=orders-api.cdx.json

# Hoặc tạo SPDX JSON:
syft registry.example.invalid/team/orders-api@sha256:<digest-thuc-te> \
  -o spdx-json=orders-api.spdx.json
~~~

Lệnh cần Syft được cài và registry credential có quyền **pull/read-only**. Cú pháp output format có thể thay đổi theo phiên bản; kiểm tra `syft version`/`syft help` trước khi dùng trong pipeline. Không chạy trên image không rõ nguồn bằng credential có quyền rộng.

### 11.3. Ví dụ Docker Buildx tạo SBOM/provenance

Buildx/BuildKit có thể tạo attestations trong quá trình build. Ví dụ tham khảo:

~~~bash
docker buildx build \
  --sbom=true \
  --provenance=true \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.invalid/team/orders-api:2.4.0 \
  --push .
~~~

**Điều kiện và giới hạn:**

- Builder, Docker Buildx, BuildKit, registry và exporter phải hỗ trợ các tùy chọn tương ứng.
- Cần xác nhận output attestation thực tế, subject digest, platform và cách registry lưu/truy xuất.
- Build-time SBOM không mặc nhiên bao phủ mọi file hoặc dependency runtime tải động.
- Không truyền secrets qua `--build-arg`; BuildKit secret mount là cơ chế riêng cho thao tác cần xác thực.
- Release pipeline vẫn cần scan/validate/verify/sign theo policy; việc lệnh build thành công không đồng nghĩa image đã được duyệt.

### 11.4. Post-build scanner và SBOM

Ví dụ sử dụng Trivy để xuất CycloneDX từ image (kiểm tra phiên bản CLI và output support trước khi áp dụng):

~~~bash
trivy image \
  --format cyclonedx \
  --output orders-api.trivy.cdx.json \
  registry.example.invalid/team/orders-api@sha256:<digest-thuc-te>
~~~

Không chỉ lưu output. Ghi tool/version, image digest, platform, timestamp, scanner database version và flags/scope. Khi công cụ chọn platform mặc định, chạy/ghi rõ từng platform cần đánh giá.

## 12. Kết hợp SBOM với vulnerability scanner

### 12.1. SBOM là inventory, scanner là bước đánh giá

Quy trình tổng quát:

1. Đọc component identifier và version từ SBOM.
2. Chuẩn hóa ecosystem/package identity (PURL/CPE hoặc vendor identifiers).
3. So sánh với advisory database, vendor security tracker và CVE records.
4. Đánh giá affected version range, patched version, distro backport và điều kiện cấu hình.
5. Triage severity, exploitability, reachability, exposure và runtime presence.
6. Ghi finding, owner, remediation deadline hoặc VEX/exception có cơ sở.

~~~mermaid
flowchart TD
    S["SBOM: components + versions + IDs"] --> N["Normalize PURL/CPE/vendor package"]
    N --> V["Vulnerability/advisory data"]
    V --> M["Match affected package/version"]
    M --> T["Triage: fix, exploitability, reachability"]
    T --> X{"Ảnh hưởng và rủi ro?"}
    X -->|"Có / cần vá"| R["Patch, rebuild, rescan"]
    X -->|"Không ảnh hưởng có bằng chứng"| Q["VEX/justification + review"]
    X -->|"Chưa rõ"| I["Under investigation + owner/deadline"]
~~~

### 12.2. Vì sao matching có false positives?

- **Tên package trùng:** cùng tên ở nhiều ecosystem hoặc vendor.
- **Version normalization:** suffix, epoch, revision hoặc distro-specific format.
- **Backported patches:** vendor có thể sửa CVE mà không tăng version upstream theo cách scanner dự đoán.
- **CPE mapping:** sản phẩm/edition không khớp chính xác.
- **Binary/static linking:** component tồn tại nhưng package database không mô tả đầy đủ.
- **Layer vs merged rootfs:** scanner có thể phát hiện dữ liệu từ layer theo cách khác với package manager DB.
- **Vendor fork:** mã nguồn tương tự nhưng patch/release cycle riêng.

Không bỏ qua finding chỉ vì “scanner sai”. Cần kiểm tra advisory/vendor tracker, package release notes, source commit hoặc VEX evidence.

### 12.3. Severity không phải toàn bộ quyết định

Khi ưu tiên, cân nhắc:

| Yếu tố | Câu hỏi |
|---|---|
| CVSS/severity | Mức độ nghiêm trọng theo mô tả kỹ thuật? |
| Exploitability | Có exploit đã biết hoặc điều kiện khai thác khả thi? |
| Reachability | Code path dễ bị ảnh hưởng có thực sự dùng được? |
| Exposure | Image chạy public-facing hay network nội bộ? |
| Privilege/data | Workload có secret, quyền cloud, dữ liệu nhạy cảm? |
| Runtime presence | Digest có đang chạy hay chỉ nằm trong registry/CI? |
| Fix availability | Có bản vá/vendor mitigation/upgrade tương thích? |
| Blast radius | Có bao nhiêu image, platform, cluster và tenant liên quan? |

SBOM làm tăng tốc tìm phạm vi; quyết định khắc phục vẫn cần threat model và owner.

## 13. VEX: bổ sung trạng thái ảnh hưởng cho vulnerability

**Vulnerability Exploitability eXchange (VEX)** là cách trao đổi thông tin về việc một sản phẩm có bị ảnh hưởng bởi một vulnerability hay không và vì sao. Nó bổ sung ngữ cảnh mà SBOM đơn thuần không có.

Một số trạng thái thường gặp trong hệ sinh thái VEX:

- **affected:** sản phẩm bị ảnh hưởng.
- **not_affected:** có căn cứ rằng sản phẩm không bị ảnh hưởng.
- **fixed:** đã có bản sửa/phiên bản khắc phục.
- **under_investigation:** đang đánh giá, chưa kết luận.

Tên trạng thái và reason codes phụ thuộc format/schema (ví dụ CSAF VEX, OpenVEX hoặc VEX trong CycloneDX). Không tự đặt status rồi coi là chuẩn tương thích.

### 13.1. Ví dụ quyết định not_affected

Giả sử scanner báo CVE cho package `lib-example`. Đội phát triển điều tra:

- Package có mặt trong SBOM.
- Vulnerability nằm ở tính năng parser tùy chọn.
- Build production không bật feature đó và binary không chứa module liên quan theo bằng chứng đã xác minh.
- Vendor advisory cho phép xác định cấu hình này không bị ảnh hưởng.

Đội có thể phát hành VEX `not_affected` với **justification, evidence, author và timestamp** theo format được hỗ trợ. Nếu chỉ “chúng tôi không gọi package đó” nhưng không chứng minh đường code/feature, không nên đóng finding.

### 13.2. VEX không phải cách che finding

VEX cần:

1. Subject/product hoặc artifact cụ thể, liên kết digest/version.
2. Vulnerability identifier rõ.
3. Trạng thái và lý do.
4. Evidence hoặc source reference.
5. Người/đơn vị chịu trách nhiệm và thời điểm review.
6. Điều kiện hết hiệu lực khi image/revision/cấu hình thay đổi.

Một VEX của digest A không tự áp dụng cho digest B nếu thành phần hoặc cấu hình khác. VEX stale phải được rà soát khi rebuild, đổi feature hoặc vendor cập nhật advisory.

## 14. SBOM trong CI/CD: tạo, xác minh và làm gate

### 14.1. Pipeline tham khảo

~~~mermaid
flowchart TD
    A["Source review + lockfiles"] --> B["Build bằng builder tin cậy"]
    B --> C["Image index/manifest digest"]
    C --> D["Generate SBOM cho final image"]
    D --> E["Validate schema + coverage + subject"]
    E --> F["Vulnerability/license scan"]
    F --> G["Triage findings / VEX"]
    G --> H{"Release policy đạt?"}
    H -->|"Không"| Q["Block / fix / exception có hạn"]
    H -->|"Có"| I["Sign image + SBOM/provenance attestation"]
    I --> J["Publish/promote registry"]
    J --> K["Admission verify + deploy digest"]
    K --> L["Runtime inventory + continuous re-evaluation"]
~~~

### 14.2. Các gate nên có

| Gate | Kiểm tra | Kết quả nếu không đạt |
|---|---|---|
| SBOM presence | Có SBOM cho digest/platform theo yêu cầu | Không publish/promote |
| Schema validation | JSON/XML và schema version hợp lệ | Reject hoặc sửa generator |
| Subject binding | SBOM gắn đúng image digest | Reject attestation |
| Completeness/coverage | OS + app packages + binary scope phù hợp | Review coverage gap |
| Freshness | Timestamp/tool/database version trong giới hạn policy | Regenerate/rescan |
| Vulnerability | Findings vượt ngưỡng policy | Fix, mitigate hoặc exception |
| License | License không tương thích policy | Legal/security review |
| Signature/provenance | Signer/builder/source/subject được tin | Block/quarantine |
| Runtime linkage | Digest trong deployment có record SBOM | Alert/deny theo scope |

### 14.3. Không đặt một ngưỡng CVE cứng cho mọi image

Ví dụ policy có thể chặn CVE critical có exploitability cao trong public-facing runtime image; một builder nội bộ không deploy có thể có profile khác nhưng vẫn cần kiểm soát vì builder có thể ảnh hưởng supply chain. Các ngoại lệ cần **owner, justification, phạm vi digest, hạn xử lý và expiry**.

Không dùng một rule như “mọi image có bất kỳ CVE nào đều bị chặn” nếu tổ chức chưa có khả năng vá dependency phù hợp; rule quá rộng dễ tạo bypass/exception tràn lan. Policy phải gắn rủi ro, môi trường và khả năng khắc phục.

### 14.4. Bằng chứng cần lưu

- SBOM file và digest/hash của chính SBOM.
- Image index/manifest digest làm subject.
- Generator/scanner/tool versions, cấu hình và timestamp.
- Platform/scope được phân tích.
- Provenance/build run và builder identity.
- Vulnerability report/database version.
- VEX/exception/approval nếu có.
- Policy version và kết quả gate.

## 15. Bảo vệ SBOM như một artifact của supply chain

SBOM thường không chứa password nhưng có thể tiết lộ:

- Tên package nội bộ, sản phẩm chưa phát hành hoặc repository private.
- Version và cấu trúc dependency của ứng dụng.
- Runtime/OS versions có thể giúp attacker lựa chọn mục tiêu.
- Tên file, đường dẫn hoặc thông tin build nếu tool ghi vào output.
- License/supplier information và các thành phần bên thứ ba.

Do đó:

1. Không tự động publish SBOM đầy đủ ra public registry chỉ vì image public.
2. Phân loại SBOM theo độ nhạy, audience và nghĩa vụ công bố.
3. Bảo vệ quyền đọc/thay/xóa, retention và audit.
4. Ký/attest để phát hiện thay đổi trái phép.
5. Không để secret lọt vào metadata của SBOM hoặc tool arguments.
6. Chia sẻ phiên bản phù hợp đối tác/khách hàng theo yêu cầu và phạm vi.

### 15.1. Không nhầm SBOM với provenance

SBOM cho biết **thành phần được kê khai/nhận diện**. Provenance cho biết **artifact được tạo bởi builder nào, từ đầu vào nào và qua quy trình nào**. Chúng bổ sung nhau:

~~~text
SBOM:        "Image này có express 4.19.2 và openssl ..."
Provenance:  "Digest này được build từ commit X bởi workflow Y,
              builder Z với base image digest ..."
Signature:   "Identity S đã ký artifact/attestation này."
VEX:         "Vulnerability V có trạng thái ảnh hưởng ... với lý do ..."
~~~

## 16. Truy vấn SBOM để tìm image và workload bị ảnh hưởng

### 16.1. Mô hình dữ liệu

Một inventory service hoặc registry catalog nên liên kết:

| Thực thể | Khóa liên kết |
|---|---|
| Source repository/revision | Repo + commit |
| Build run | CI workflow + run ID |
| Image release | Registry + index/manifest digest |
| SBOM | SBOM ID/hash + subject digest + platform |
| Vulnerability finding | Advisory/CVE + package PURL/version + subject |
| VEX/exception | Vulnerability + product/digest + justification |
| Deployment | Cluster + namespace + workload + observed digest |
| Owner | Service catalog/team + on-call |

### 16.2. Ví dụ truy vấn impact

Khi CVE ảnh hưởng package PURL:

~~~text
1. Query SBOM index: component.purl = pkg:npm/example-lib@<affected-version>
2. Collect subject image digests and platform manifests.
3. Query registry/release catalog for owners and lifecycle state.
4. Query Kubernetes/runtime inventory for those digests.
5. Group by cluster, namespace, workload, environment and owner.
6. Attach fix availability, VEX status, severity and due date.
~~~

Đây là pseudocode, không phải câu lệnh của một sản phẩm cụ thể. Cần chuẩn hóa PURL/version range và kiểm tra alias/duplicate package trước khi tổng hợp kết quả.

### 16.3. Base image change analysis

Nếu một base image digest bị CVE:

1. Dùng build provenance/materials để tìm downstream image đã dùng base digest đó.
2. Dùng SBOM để xác định package/version có trong final runtime image.
3. Tìm workload theo digest, bao gồm init containers và sidecars.
4. Xác định owner, môi trường, mức phơi lộ và deadline.
5. Rebuild từ base đã vá, tạo SBOM/provenance/signature mới.
6. Xác minh rollout thực tế không còn digest cũ.

**SBOM một mình không luôn chứng minh lineage của base image** nếu quá trình build không giữ metadata; cần provenance và dependency/material records.

## 17. SBOM cho Kubernetes và runtime image inventory

### 17.1. Manifest image không phải SBOM

Trong Pod spec:

~~~yaml
containers:
  - name: app
    image: registry.example.invalid/team/orders-api@sha256:<digest-da-duyet>
initContainers:
  - name: migrate
    image: registry.example.invalid/team/orders-migrate@sha256:<digest-da-duyet>
~~~

Đoạn YAML chỉ minh họa **digest pinning**. Kubernetes không tự bảo đảm một SBOM đầy đủ được gắn với image chỉ vì trường `image` tồn tại. Cần inventory/registry integration hoặc admission/verification controller để liên kết digest với SBOM và policy.

### 17.2. Quét tất cả container image của workload

Inventory cần xét:

- Container chính.
- `initContainers`.
- Sidecar và service mesh proxies.
- Ephemeral containers được thêm khi debug.
- Jobs, CronJobs, DaemonSets và workload cũ chưa được xóa.
- Node agents, CSI/CNI hoặc system workloads trong phạm vi quản trị.

Không chỉ scan tên image từ Deployment mà bỏ qua Pod đã được tạo trước đó hoặc digest thực runtime đang chạy.

### 17.3. Runtime imageID có thể khác dạng tham chiếu trong spec

`spec.containers[].image` có thể dùng tag hoặc digest; `status.containerStatuses[].imageID` do runtime báo có format phụ thuộc CRI. Với multi-platform, index digest và manifest digest khác nhau. Khi nối với SBOM, phải chuẩn hóa **loại digest và platform** chứ không so chuỗi đơn giản.

### 17.4. Admission policy có thể yêu cầu SBOM

Một policy có thể yêu cầu:

- Image pin theo digest.
- Có SBOM attestation đúng subject.
- SBOM được phát hành bởi builder/tool identity được duyệt.
- CVE/license policy đạt hoặc có VEX/exception hợp lệ.
- Release owner và intended use được xác nhận.

**Admission chỉ là gate tại thời điểm tạo/cập nhật workload** theo cấu hình; nó không tự rescan mọi image đang chạy khi advisory mới được công bố. Cần continuous monitoring và runtime inventory.

## 18. So sánh SBOM qua release

### 18.1. Vì sao cần diff?

Một image mới có thể:

- Thêm package ngoài dự kiến.
- Nâng cấp dependency vá CVE.
- Thay base image hoặc OS release.
- Đổi phiên bản runtime/native library.
- Loại package không cần khỏi final image.
- Đưa vào một package lạ do dependency confusion hoặc build script bị sửa.

### 18.2. Diff cần so sánh điều gì?

| Loại thay đổi | Ví dụ | Cách đánh giá |
|---|---|---|
| Added component | Package mới xuất hiện | Có trong lockfile/release notes không? |
| Removed component | Package biến mất | Có làm thiếu runtime dependency? |
| Version changed | OpenSSL nâng phiên bản | Có patch/advisory phù hợp? |
| Supplier changed | Package cùng tên nhưng nguồn khác | Publisher/source có được tin? |
| Identifier changed | PURL/CPE thay đổi | Thay đổi thực hay normalize khác? |
| Dependency relationship changed | Package mới kéo nhiều transitive deps | Phạm vi attack surface thay đổi? |
| License changed | License expression khác | Cần review compliance? |
| Platform-specific difference | arm64 có package khác amd64 | Đánh giá riêng theo platform |

Không coi mọi thay đổi là độc hại; cần liên kết tới commit, lockfile diff, provenance và release ticket. Ngược lại, **diff rỗng không chứng minh binary giống nhau** nếu SBOM tool không nhận diện được thay đổi.

## 19. Chất lượng SBOM: đo coverage và độ tin cậy

### 19.1. Các chiều chất lượng

| Chiều | Câu hỏi kiểm tra |
|---|---|
| Completeness | Có nhận diện OS packages, language deps, native libs và binary quan trọng? |
| Accuracy | Version/identity có khớp package thực tế? |
| Specificity | Có PURL/hash/supplier thay vì chỉ tên mơ hồ? |
| Dependency relationships | Direct/transitive graph có đủ và hợp lý? |
| Freshness | SBOM được tạo cho đúng digest/release và thời điểm? |
| Provenance | Ai/công cụ nào tạo, từ source/material nào? |
| Reproducibility | Có thể tạo lại/đối chiếu output theo cùng quy trình? |
| Platform scope | SBOM áp dụng index, amd64, arm64 hay một platform khác? |
| Transparency | Những gì không thể nhận diện đã được ghi rõ? |

### 19.2. Tối thiểu thông tin component

Các hướng dẫn ngành như NTIA Minimum Elements và các chuẩn SBOM thường nhấn mạnh nhóm dữ liệu:

- Supplier (khi biết).
- Component name.
- Version.
- Other unique identifiers (PURL/CPE hoặc identifier phù hợp).
- Dependency relationships.
- Author/creator của SBOM.
- Timestamp tạo.

Trong container image nên bổ sung **hash, package ecosystem, distro release, platform, subject digest, tool/version và scope** khi có thể.

### 19.3. Coverage không phải một con số tuyệt đối

Ví dụ dashboard báo “99% package được nhận diện” cần trả lời:

- 99% theo số package manager records, số file, bytes hay dependency graph?
- Static libraries/binary vendored có nằm trong mẫu số?
- Build stage và final stage có được phân biệt?
- Mỗi platform đã được phân tích chưa?
- Tool có hỗ trợ package format/vendor không?

Không tự đưa ra phần trăm completeness nếu không có phương pháp đo. Ghi rõ **known unknowns** và ai chịu trách nhiệm xác nhận.

## 20. Xử lý các trường hợp SBOM không đầy đủ hoặc không đáng tin

### 20.1. Package database bị lược bỏ

Một số minimal/distroless/scratch images không giữ package manager database. Điều đó có thể làm scanner dựa trên package DB nhận diện ít package hơn. Cần kiểm tra file/binary, vendor manifest, build records và cách tạo SBOM hỗ trợ loại image ấy.

### 20.2. Static binary và vendored dependencies

Nếu binary được build static, final image có thể không có package manager record cho thư viện được nhúng. Cần source/build SBOM, compiler/linker metadata hoặc binary analysis phù hợp; không mặc định không có package record tức không có dependency.

### 20.3. Dependency tải động

Runtime download có thể làm inventory tại build trở nên cũ ngay khi container bắt đầu. Kiểm soát:

- Chỉ tải từ nguồn được allowlist.
- Verify signature/checksum/digest.
- Ghi artifact identity và version.
- Inventory những component được tải vào runtime.
- Hạn chế code/plugin tải và thực thi không kiểm soát.

### 20.4. SBOM do vendor cung cấp

Vendor SBOM hữu ích, đặc biệt cho binary/proprietary components, nhưng cần xác minh:

1. Subject có đúng image digest/version đang dùng?
2. Có platform và component scope rõ không?
3. Có ngày tạo, format/tool/version, supplier và contact?
4. Có chữ ký/attestation hoặc kênh phân phối đáng tin?
5. Có chính sách cập nhật khi vendor rebuild hoặc phát hành CVE?

Nếu vendor chỉ gửi SBOM cho sản phẩm chung mà không ràng buộc với digest cụ thể, ghi nhận hạn chế và đánh giá thêm.

## 21. License và tuân thủ qua SBOM

SBOM có thể ghi declared/concluded license, license identifiers/expressions, supplier và external references. Điều này hỗ trợ:

- Tìm dependency có license không tương thích chính sách phân phối.
- Xác định package thiếu license declaration cần review.
- So sánh license khi dependency nâng phiên bản.
- Liên kết supplier và thông tin upstream.

**Không tự kết luận pháp lý** chỉ từ chuỗi license trong SBOM. License detection có thể thiếu/nhầm; cần policy và người có thẩm quyền đánh giá điều khoản, ngoại lệ, attribution và obligations.

### 21.1. License không được nhận diện

Nếu SBOM báo `NOASSERTION`, `NOASSERTION` không có nghĩa package không có license. Nó thường biểu thị công cụ/tài liệu chưa đưa ra kết luận. Ghi nhận cần review, tìm upstream license file và owner; không tự đổi thành `MIT` hoặc license phổ biến chỉ để vượt gate.

## 22. Quản trị SBOM trong registry và tổ chức

### 22.1. Nên lưu ở đâu?

| Nơi lưu | Ưu điểm | Rủi ro/quản trị |
|---|---|---|
| OCI artifact/referrer | Gắn gần image digest, dễ truy vấn theo registry | Cần registry/tool hỗ trợ và policy retention |
| Release artifact store | Có version/audit, dễ tích hợp CI | Phải giữ binding tới digest |
| SBOM inventory service | Query package→image→owner/workload nhanh | Cần đồng bộ dữ liệu và phân quyền |
| Source repository | Dễ review cùng code | Có thể không đại diện final image; SBOM có thể cũ |
| Public download | Hỗ trợ khách hàng/đối tác | Có thể lộ cấu trúc package nội bộ |

### 22.2. Chính sách lưu trữ

- Lưu SBOM gắn với từng release digest, không ghi đè file chung `latest.json` mà mất lịch sử.
- Giữ format/spec version, generator version, timestamp và platform.
- Giữ SBOM/provenance/signature đủ lâu cho điều tra và compliance.
- Kiểm soát ai được đọc, thay, xóa và publish.
- Khi retire image, quyết định riêng việc giữ SBOM/evidence.
- Nếu registry garbage collection xóa referrer, bảo đảm inventory archive vẫn truy xuất được và xác minh integrity.

### 22.3. Owner của SBOM

| Vai trò | Trách nhiệm |
|---|---|
| Developer/team ứng dụng | Khai báo dependencies, lockfiles, xử lý package findings |
| CI/platform | Tạo SBOM, bảo vệ builder và phát hành artifact |
| Product/service owner | Chịu trách nhiệm ưu tiên remediation theo nghiệp vụ |
| AppSec/DevSecOps | Xây policy, triage, kiểm tra chất lượng/coverage |
| Registry/platform security | Bảo vệ lưu trữ, quyền và tính toàn vẹn |
| SRE/runtime operator | Duy trì inventory digest đang chạy, rollout/rollback |

Không coi SBOM là “việc của scanner team”. Khi có CVE, người sửa package thường là owner của ứng dụng hoặc base image; security giúp triage và điều phối.

## 23. Ứng phó sự cố với SBOM

### 23.1. Kịch bản: advisory zero-day

Giả sử advisory mới công bố ảnh hưởng một package được dùng trong một số phiên bản distro. Tổ chức cần:

1. Xác định package identity chính xác: PURL/CPE/vendor package và affected range.
2. Truy vấn SBOM theo component/version và lấy danh sách subject digests.
3. Xác minh SBOM thuộc đúng digest/platform và còn tin cậy.
4. Dùng provenance/base lineage để tìm image downstream có thể liên quan.
5. Dùng runtime inventory tìm Pod, Job, DaemonSet, namespace và cluster.
6. Liên hệ owner, xác định exposure/reachability/exploitability và mitigation.
7. Ghi VEX nếu có căn cứ không ảnh hưởng; nếu không, đánh dấu under investigation và deadline.
8. Rebuild/patch image mới, tạo SBOM/provenance/signature mới.
9. Rollout digest mới, xác nhận observed imageID và thu hồi digest cũ theo policy.

### 23.2. Bằng chứng cần giữ

| Bằng chứng | Mục đích |
|---|---|
| Advisory/CVE snapshot và thời điểm nhận | Xác định thông tin rủi ro lúc xử lý |
| SBOM files + hash + subject digest | Chứng minh inventory được dùng để truy vấn |
| Tool/database versions | Giải thích vì sao kết quả match khác nhau |
| Provenance/signature | Xác minh nguồn và integrity artifact |
| Runtime inventory | Tìm nơi đang chạy digest bị ảnh hưởng |
| VEX/exception/approval | Ghi lại căn cứ quyết định |
| Patch/rebuild/rollout logs | Chứng minh remediation |

Không sửa SBOM cũ tại chỗ để đánh dấu “fixed”. Giữ bản cũ như bằng chứng lịch sử; tạo SBOM mới cho digest mới và liên kết release/rollout.

## 24. Bài thực hành an toàn

Các lab dùng image giả lập hoặc artifact đã được cấp quyền pull/read. Không push image chưa duyệt vào registry production, không dùng credential thật trong lệnh và không phát tán SBOM nội bộ ra public.

### Lab A — Phân biệt SBOM và vulnerability scan

Một báo cáo có:

~~~text
SBOM:
  pkg:npm/express@4.19.2
  pkg:deb/debian/openssl@3.0.13-1~deb12u1
  pkg:pypi/requests@2.32.3

Scanner:
  CVE-X -> openssl package, severity HIGH
  CVE-Y -> requests package, severity MEDIUM
~~~

**Câu hỏi:**

1. Dòng nào là inventory và dòng nào là vulnerability finding?
2. SBOM có tự nói CVE-X khai thác được không?
3. Cần thông tin nào trước khi tạo ticket?

**Đáp án:** Ba PURL là component inventory; CVE-X/CVE-Y là kết quả scanner/advisory matching. Cần affected range, distro/vendor backport, fixed version, exposure, reachability, runtime presence, image digest/platform, owner và deadline. SBOM không tự kết luận exploitability.

### Lab B — Đọc một PURL

Phân tích:

~~~text
pkg:npm/express@4.19.2
pkg:pypi/requests@2.32.3
pkg:deb/debian/openssl@3.0.13-1~deb12u1?distro=debian-12
~~~

**Yêu cầu:** Xác định package ecosystem, tên, version và qualifier; giải thích vì sao chỉ tìm chuỗi `openssl` trong SBOM có thể tạo nhầm lẫn.

**Gợi ý:** PURL phân biệt package theo type/ecosystem, namespace/name/version và qualifiers. Một package có tên tương tự ở distro khác hoặc ecosystem khác không mặc định cùng mã/patch status.

### Lab C — Source SBOM khác final image SBOM

Project có:

~~~text
package.json:
  express (runtime)
  jest (test)

Final image:
  Node.js runtime
  express
  native OpenSSL library
  CA certificates
~~~

**Câu hỏi:** Tại sao source lockfile SBOM có thể chứa jest mà final image không có? Vì sao final image vẫn có thể có package native mà lockfile không mô tả?

**Đáp án:** Test dependency có thể chỉ dùng ở build/test stage; OS/runtime/native package đến từ base image hoặc binary libraries. Cần SBOM theo phạm vi source và final image, không dùng một loại thay thế loại kia.

### Lab D — Multi-stage và platform coverage

Một release có OCI index với manifest amd64 và arm64. Build stage chứa compiler, final stage chỉ copy binary.

**Nhiệm vụ:**

1. Nêu SBOM nào cần có cho final runtime.
2. Khi nào cần SBOM riêng cho builder?
3. Vì sao một SBOM được tạo trên amd64 không tự đại diện cho arm64?
4. Cần lưu digest/index/manifest/platform thế nào?

**Đáp án:** Final image SBOM cho từng platform được phát hành; builder SBOM hữu ích cho build environment risk. Package/ABI/OS files có thể khác theo architecture. Gắn từng SBOM với subject digest/platform; nếu tổng hợp theo index phải mô tả rõ coverage.

### Lab E — Tạo SBOM từ image trong lab

Với Syft đã cài và image lab có quyền đọc:

~~~bash
syft registry.example.invalid/team/orders-api@sha256:<digest-lab> \
  -o cyclonedx-json=orders-api.cdx.json
syft registry.example.invalid/team/orders-api@sha256:<digest-lab> \
  -o spdx-json=orders-api.spdx.json
~~~

**Nhiệm vụ:**

1. Ghi phiên bản Syft, thời gian, image digest và platform.
2. Kiểm tra root component và ít nhất 5 component nếu có.
3. Tìm các component thiếu version/PURL/hash.
4. Xác định tool có phát hiện OS packages, language dependencies và native libraries không.
5. Ghi coverage gaps và không tự tạo version cho component không nhận diện.

Không dùng image không rõ nguồn với credential registry có quyền rộng.

### Lab F — Scan SBOM và xử lý false positive

Với Grype hoặc scanner tương thích:

~~~bash
grype sbom:./orders-api.cdx.json
~~~

Kiểm tra cú pháp theo phiên bản scanner/format hỗ trợ; một số phiên bản hoặc tool có yêu cầu input naming/format khác.

Một finding báo package version bị ảnh hưởng nhưng vendor distro nói đã backport fix. **Yêu cầu:** Tìm vendor advisory, xác minh package release revision và hash/materials, ghi kết luận có evidence. Nếu chưa đủ chứng cứ, để trạng thái điều tra thay vì đóng finding.

### Lab G — Thiết kế release gate

Viết policy giả định:

~~~yaml
# Pseudocode, không phải API admission có thể apply.
sbomPolicy:
  required: true
  formats:
    - SPDX
    - CycloneDX
  subjectMustMatchImageDigest: true
  platformCoverageRequired: true
  provenanceRequired: true
  signatureIdentity: approved-release-builder
  blockIf:
    - sbom-missing
    - invalid-schema
    - subject-mismatch
    - unreviewed-critical-finding
    - image-quarantined
~~~

**Câu hỏi:** Những điều kiện nào phải có exception? Ai phê duyệt? Khi nào exception hết hạn? Vì sao không nên chỉ kiểm tra `sbomPolicy.required: true`?

**Đáp án:** Cần xác minh format/version/schema, subject digest/platform, signer, coverage, vulnerability data freshness, owner và runtime scope. Exception phải gắn digest, lý do, evidence, owner, deadline và review.

### Lab H — Incident: tìm tất cả image bị ảnh hưởng

Một CVE ảnh hưởng package PURL `pkg:npm/example-lib@1.2.3`. Hãy lập các bước truy vấn:

1. Tìm SBOM component match package và version range.
2. Thu image index/manifest digest, platform và release.
3. Kiểm tra signature/provenance của SBOM/image.
4. Tìm base materials và image downstream.
5. Tìm Pod/Job/DaemonSet/sidecar đang chạy digest.
6. Liên hệ owner và xác định exposure.
7. Rebuild, tạo SBOM mới, scan và verify rollout.

**Đầu ra:** Bảng image/digest/platform/workload/owner/status, có thời điểm dữ liệu và known gaps.

### Lab I — SBOM diff giữa hai release

Release A:

~~~text
express 4.18.x
openssl 3.0.x
ca-certificates package version A
~~~

Release B:

~~~text
express 4.19.x
openssl 3.0.y
ca-certificates package version B
new-library 1.0.0
~~~

**Yêu cầu:** Phân loại added/removed/version-changed components; xác định dependency graph và commit/lockfile giải thích từng thay đổi. Đánh giá package mới có cần thiết không, license và CVE thế nào, new SBOM có gắn đúng digest mới không.

### Lab J — Đánh giá SBOM của vendor

Vendor cung cấp một file SBOM có product name nhưng không có image digest, timestamp, tool version hoặc platform.

**Câu hỏi:** Có thể dùng ngay làm bằng chứng SBOM của image production không? Cần yêu cầu bổ sung những gì?

**Gợi ý:** Không thể tự khẳng định nó mô tả đúng artifact cụ thể. Cần version/digest/subject/platform, component scope, supplier, format/spec version, timestamp, provenance/signature hoặc kênh xác thực, coverage và quy trình cập nhật advisory.

## 25. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Có SBOM là image an toàn.” | SBOM là inventory, không phải chứng nhận an toàn. |
| “SBOM chính là CVE scan.” | Scanner match inventory với advisory và đánh giá rủi ro. |
| “Dockerfile là đủ để tạo SBOM.” | Final image có thể chứa OS/native/runtime components không thể suy ra từ Dockerfile. |
| “Lockfile mô tả toàn bộ image.” | Lockfile thường chỉ mô tả một ecosystem/phạm vi dependency. |
| “SBOM source có thể thay SBOM final image.” | Hai phạm vi khác nhau; final image cần inventory riêng. |
| “Final image SBOM bao gồm compiler ở builder stage.” | Multi-stage có thể loại compiler khỏi final; builder inventory là phạm vi riêng. |
| “Không thấy package trong SBOM nghĩa là không có.” | Tool có thể bỏ sót static/vendored/dynamic components. |
| “Một SBOM cho amd64 bao phủ arm64.” | Platform manifests có thể khác thành phần. |
| “Tag giống nhau nghĩa SBOM còn đúng.” | SBOM cần subject digest bất biến. |
| “Digest của SBOM là digest của image.” | Hai artifact có digest riêng; SBOM cần subject reference tới image digest. |
| “Chữ ký bảo đảm SBOM đầy đủ.” | Chữ ký bảo vệ integrity/identity, không chứng minh coverage. |
| “PURL và CPE là một.” | Chúng là hai hệ định danh với mục đích/cấu trúc khác nhau. |
| “Mọi CVE match đều khai thác được.” | Cần affected range, backport, reachability, exposure và VEX evidence. |
| “Không dùng package nghĩa là not_affected.” | Cần chứng cứ code path/feature/build scope phù hợp. |
| “SBOM có thể sửa để đánh dấu package đã vá.” | Giữ SBOM cũ; rebuild và tạo SBOM mới cho digest mới. |
| “Base image SBOM tự mô tả downstream image.” | Final image có thể thêm/xóa/thay package; cần SBOM riêng và provenance. |
| “Image không có package manager database là không có package.” | Có thể còn binary/native/static dependencies. |
| “SBOM public không nhạy cảm.” | Có thể tiết lộ package nội bộ, version và attack surface. |
| “Admission đã kiểm tra SBOM thì không cần rescan.” | CVE/advisory thay đổi sau deploy; cần continuous monitoring. |
| “Một SBOM tool duy nhất đủ cho mọi loại image.” | Tool coverage khác nhau; cần đo và ghi known gaps. |

## 26. Checklist nghiệm thu SBOM cho container image

- [ ] SBOM có format và spec version rõ ràng (SPDX/CycloneDX theo policy).
- [ ] Subject được xác định bằng image index/manifest digest, không chỉ tag.
- [ ] Platform/architecture scope được ghi; multi-platform có coverage tương ứng.
- [ ] Final runtime image được phân tích riêng với source/build/builder scope.
- [ ] OS packages, language dependencies, native libraries và binary quan trọng được kiểm kê theo khả năng công cụ.
- [ ] Component có name/version, supplier khi biết, PURL/CPE phù hợp, hash khi có.
- [ ] Dependency graph mô tả direct/transitive relationships trong phạm vi hỗ trợ.
- [ ] SBOM có timestamp, author/tool/version, serial/unique ID và source references.
- [ ] Schema được validate; parser downstream đọc được và không có field sai định dạng.
- [ ] Known gaps như static linking, vendored/dynamic downloads và package DB omission được ghi rõ.
- [ ] SBOM gắn đúng digest bằng attestation/OCI referrer/release catalog có integrity.
- [ ] Chữ ký/signer identity được verify theo trust policy; SBOM không bị thay ngoài quy trình.
- [ ] Vulnerability scanner dùng advisory database phù hợp và kết quả có timestamp/tool version.
- [ ] Finding được triage theo affected range, vendor backport, exploitability, reachability, exposure và runtime presence.
- [ ] VEX/exception có subject, vulnerability, status, justification, evidence, owner và expiry.
- [ ] License findings có quy trình review và owner chịu trách nhiệm.
- [ ] CI gate kiểm tra SBOM presence, schema, subject digest, platform, coverage và risk policy.
- [ ] Registry/release store bảo vệ quyền đọc/thay/xóa và retention.
- [ ] Runtime inventory liên kết image digest với Pod/Job/DaemonSet/init/sidecar/cluster.
- [ ] SBOM được tạo lại và ký/attest cho mỗi digest/release mới.
- [ ] Incident runbook có truy vấn package→image→workload→owner và bằng chứng remediation.
- [ ] SBOM được phân loại độ nhạy; không phát hành public nếu có thông tin nội bộ chưa được phép.
- [ ] Có phương pháp đo coverage, không dùng phần trăm không định nghĩa mẫu số.

## 27. Tổng kết

**SBOM là bản kiểm kê thành phần phần mềm có cấu trúc, gắn với một phạm vi và một artifact cụ thể.** Trong container security, nó giúp đội kỹ thuật biết final image chứa package, library và dependency nào; hỗ trợ tìm image bị ảnh hưởng bởi CVE mới, quản lý license, theo dõi base image, so sánh release và xác định phạm vi ứng phó sự cố.

Để SBOM thực sự có giá trị:

- **Định nghĩa scope:** source, build environment, final image, platform manifest hay runtime inventory.
- **Nhận diện đúng component:** name/version, PURL/CPE, hash và dependency graph.
- **Gắn đúng digest:** index/manifest, platform, release và thời điểm.
- **Kết hợp bằng chứng:** vulnerability scan, VEX, provenance, chữ ký và deployment inventory.
- **Kiểm tra chất lượng:** coverage, accuracy, freshness, schema và known gaps.
- **Vận hành theo vòng đời:** tạo lại cho digest mới, cập nhật advisory, quản trị exception và giữ bằng chứng.

Trong **DEVSECOPS_CONTAINER_SECURITY**, SBOM giúp biến việc quét image từ một lần kiểm tra tại thời điểm build thành năng lực **truy vấn và quản trị rủi ro theo thành phần xuyên suốt vòng đời container**. Tuy nhiên, một SBOM chỉ tốt khi nó mô tả đúng artifact, được tạo bằng quy trình đáng tin và được kết nối với quyết định bảo mật cùng workload đang chạy.

## Tài liệu tham khảo chính thức

1. [SPDX Specification](https://spdx.github.io/spdx-spec/): cấu trúc SPDX documents, packages, files, relationships và license data.
2. [SPDX Project](https://spdx.dev/): chuẩn SBOM và hệ sinh thái công cụ.
3. [CycloneDX Specification](https://cyclonedx.org/specification/overview/): cấu trúc BOM, components, dependencies, vulnerabilities và schema versions.
4. [OWASP CycloneDX](https://cyclonedx.org/): công cụ và hướng dẫn về BOM.
5. [NTIA — The Minimum Elements for a Software Bill of Materials](https://www.ntia.gov/report/2021/minimum-elements-software-bill-materials-sbom): nhóm trường tối thiểu được khuyến nghị cho SBOM.
6. [Package URL (PURL) Specification](https://github.com/package-url/purl-spec): cách định danh package theo ecosystem.
7. [CPE Specification](https://csrc.nist.gov/projects/security-content-automation-protocol/specifications/cpe): định danh sản phẩm/phần mềm.
8. [Syft](https://github.com/anchore/syft): tạo SBOM từ container image và filesystem.
9. [Grype](https://github.com/anchore/grype): vulnerability scanner cho image và SBOM.
10. [Trivy](https://trivy.dev/): scanner cho container images, filesystems và SBOM.
11. [Docker Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance attestations trong BuildKit.
12. [OCI Image Specification](https://github.com/opencontainers/image-spec): manifest, index, image configuration và digest.
13. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry distribution và artifact association.
14. [CISA — Vulnerability Exploitability eXchange (VEX)](https://www.cisa.gov/resources-tools/resources/minimum-requirements-vulnerability-exploitability-exchange-vex): hướng dẫn VEX và thông tin trạng thái ảnh hưởng.
15. [SLSA](https://slsa.dev/): build provenance và supply-chain integrity.
16. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): bảo vệ container images, registries, runtime và host.

> **Lưu ý áp dụng:** Schema/version của SPDX, CycloneDX, PURL/CPE, SBOM generators, scanner/advisory feeds, BuildKit attestations và OCI referrers thay đổi theo công cụ/phiên bản. Ví dụ package/version/digest trong bài là dữ liệu minh họa. Trước khi dùng làm release gate, hãy validate schema, kiểm tra output trên từng platform, verify subject/signature, ghi coverage gaps và thử truy vấn từ SBOM đến workload thực tế.

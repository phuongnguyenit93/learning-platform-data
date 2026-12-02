# Hiểu giới hạn của Raw đối với phân giải phụ thuộc và metadata

> **Chương:** Kho Raw  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý và phân phối artifact trong chuỗi build/phát hành; gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích Raw là kho lưu và phân phối file tổng quát, không phải package manager có mô hình dependency riêng.
2. Phân biệt lưu file/HTTP delivery với phân giải version, dependency graph và metadata theo giao thức Maven, npm, NuGet, PyPI, Go hoặc Docker.
3. Chọn Raw cho artifact tĩnh, bundle, binary, file cấu hình và nội dung riêng.
4. Thiết kế layout/path, manifest, checksum và provenance để consumer tải đúng artifact.
5. Xác định phần CI hoặc tooling riêng phải đảm nhiệm khi Raw được dùng làm nơi phân phối.
6. Chẩn đoán tình huống “file có trên Nexus nhưng package manager không tìm thấy”, metadata thiếu, version không được liệt kê hoặc checksum sai.

## 1. Raw repository là gì?

**Raw** là định dạng repository tổng quát trong Sonatype Nexus Repository, dùng để lưu và phân phối nội dung dạng file qua HTTP. Nó phù hợp với dữ liệu không cần package manager chuyên biệt hiểu cấu trúc bên trong, ví dụ:

- Bundle cài đặt, ZIP/TAR, binary đã build hoặc firmware.
- Tài liệu phát hành, file cấu hình, dữ liệu tĩnh và file kiểm thử.
- Bộ công cụ nội bộ, script, bản phân phối offline hoặc artifact từ quy trình riêng.
- Manifest, checksum, chữ ký, SBOM và provenance do tổ chức tạo.

Một Raw hosted repository có thể chứa layout logic như:

~~~text
agents/1.7.2/agent-linux-amd64.tar.gz
agents/1.7.2/manifest.json
agents/1.7.2/SHA256SUMS
agents/1.7.2/SHA256SUMS.sig
~~~

Client tải một file bằng URL chứa path tương ứng trong repository. Nexus lưu trữ và phục vụ file, nhưng không tự suy luận rằng file đó là package có dependency tới thư viện nào, không tự chọn version tương thích với nền tảng và không tự tạo dependency graph từ JSON tùy ý.

## 2. Raw khác package repository như thế nào?

Repository theo format chuyên biệt hiểu protocol và một phần metadata của hệ sinh thái.

| Nhu cầu | Repository phù hợp | Điều client mong đợi |
| --- | --- | --- |
| Java/Maven library | Maven2 | GAV, POM, version metadata, dependency declarations |
| JavaScript package | npm | Package metadata, versions, dist-tags, tarball URLs |
| .NET package | NuGet | Service index/feed, package ID/version, dependency groups |
| Python package | PyPI | Simple API, wheel/sdist links và metadata |
| Go module | Go | Module proxy protocol, .info, .mod, .zip, version list |
| Container image | Docker | Registry API, manifests, layers, tag/digest |
| File/bundle tùy ý | Raw | HTTP path và nội dung file |

Package manager không chỉ cần file cuối cùng. Trước khi tải, nó thường khám phá package nào tồn tại, version nào hợp lệ, dependency nào cần lấy và nội dung nào tương thích. Những thao tác đó phụ thuộc protocol và metadata format.

### 2.1. Lưu trữ file không đồng nghĩa phân giải dependency

Giả sử Raw repository có:

~~~text
/repository/tools-raw/compiler/5.2.0/compiler.zip
/repository/tools-raw/compiler/5.3.0/compiler.zip
~~~

Nexus có thể phục vụ hai file ở các URL đó. Nhưng chỉ từ hai đường dẫn, Raw không biết:

- Version mới nhất là 5.3.0 hay có bản 5.4.0 ở một path khác.
- Bản 5.3.0 yêu cầu runtime hoặc thư viện nào.
- Linux ARM64 cần file khác Linux AMD64 như thế nào.
- Version 5.2.0 đã bị thu hồi hay thay thế chưa.
- Client cần kiểm tra checksum, chữ ký hoặc license nào.
- Dependency graph của ứng dụng chứa những artifact con nào.

Ý nghĩa trên phải đến từ quy ước path, manifest, metadata do hệ thống định nghĩa hoặc package manager chuyên biệt.

## 3. Phân biệt các loại metadata

Từ “metadata” có nhiều nghĩa. Cần xác định đúng lớp:

| Loại metadata | Ví dụ | Ai hiểu và sử dụng? |
| --- | --- | --- |
| HTTP metadata | Content-Type, Content-Length, ETag, Last-Modified, Content-Disposition | HTTP client, cache, browser |
| Nexus metadata | Asset name, size, checksum theo khả năng UI/API, component information | Nexus quản trị/vận hành |
| Package metadata | POM, npm package document, NuGet registration, PyPI project page, Go module information | Package manager tương ứng |
| Dependency metadata | Requires/depends, version range, framework/OS constraints | Resolver của package manager hoặc tool riêng |
| Release metadata | manifest JSON/YAML, SHA256SUMS, chữ ký, SBOM, provenance | Script/agent/release tooling do tổ chức quản lý |

Raw vẫn có thể **lưu file metadata** như manifest, checksum, SBOM hoặc index. Nhưng việc file tồn tại không làm Nexus tự hiểu schema và thực thi semantics của nó.

Ví dụ, manifest có trường dependencies chỉ có ý nghĩa nếu consumer biết schema, cách so sánh version, quy tắc chọn platform và cách xử lý dependency vòng lặp.

### 3.1. HTTP metadata có ích nhưng không thay package metadata

HTTP response có thể cho client biết kích thước, loại nội dung hoặc validator của file. ETag/Last-Modified có thể hỗ trợ cache/revalidation tùy request và server. Những header này không biểu diễn dependency graph, version constraints hay compatibility rules.

Đừng coi Content-Type là bằng chứng file ZIP là Maven/NuGet/PyPI package. MIME type chỉ mô tả kiểu nội dung ở lớp HTTP.

## 4. Vì sao package manager không tự phân giải từ Raw?

Một resolver cần hợp đồng dữ liệu cụ thể. Maven phải đọc POM, xử lý parent/BOM, scope, exclusions và version mediation. npm cần package document, versions, dist-tags và tarball metadata. NuGet cần service index/feed cùng package metadata. PyPI client cần Simple API và distribution links. Go cần module proxy protocol cùng quy tắc module path/version.

Raw cung cấp đường dẫn file tổng quát. Nó không tự biến layout sau thành package index:

~~~text
/repository/raw/
  group-a/lib-one/1.0.0/lib-one.zip
  group-a/lib-one/1.1.0/lib-one.zip
  group-a/lib-two/2.0.0/lib-two.zip
~~~

Một script có thể liệt kê file nếu có API hoặc index do bạn tạo, nhưng script ấy đang đóng vai **resolver riêng**. Nó phải định nghĩa:

1. Cách nhận diện package name và version.
2. Cách lấy danh sách version và sắp thứ tự.
3. Dependency syntax và version constraints.
4. Cách phát hiện conflict/cycle.
5. Cách chọn artifact theo OS, CPU architecture, runtime hoặc ABI.
6. Chính sách yanked/revoked version.
7. Cách xác minh checksum, signature và provenance.
8. Cách tương thích ngược khi metadata schema thay đổi.

Nếu không muốn sở hữu và duy trì resolver, hãy dùng repository format-aware phù hợp công cụ tiêu thụ.

## 5. Nên dùng Raw cho trường hợp nào?

Raw phù hợp khi mỗi artifact được định danh bằng path ổn định và consumer biết chính xác file cần lấy, hoặc khi tổ chức có tooling riêng hiểu manifest.

| Trường hợp | Raw có phù hợp? | Lý do |
| --- | --- | --- |
| Tải file cài đặt theo version đã biết | Có | Client cần URL và file |
| Phân phối bundle ZIP/TAR nội bộ | Có | Không nhất thiết cần package resolver |
| Lưu checksum, chữ ký, SBOM đi kèm release | Có | Đây là file phát hành phụ trợ |
| Phục vụ file cấu hình/bản đồ dữ liệu tĩnh | Có | Consumer biết schema |
| Binary cho nhiều OS/architecture | Có, nếu layout/manifest được định nghĩa | Tool riêng chọn biến thể |
| Maven/npm/NuGet/PyPI dependency thông thường | Thường không | Cần metadata/protocol riêng |
| Tự động giải quyết dependency bắc cầu | Không tự có | Raw không cung cấp resolver |
| Chọn latest theo semantic version | Không tự có | Cần index/version policy riêng |
| Container image pull/push | Không | Cần Docker Registry API |

### 5.1. Dấu hiệu đang dùng Raw quá phạm vi

- CI phải quét hàng nghìn path để tìm version mới nhất.
- Mỗi consumer tự viết code riêng để tìm dependency.
- Nhiều file index không tương thích nhau.
- Không có xử lý conflict, version range hoặc dependency cycle.
- Consumer tải ZIP nhưng không biết ZIP có hỗ trợ platform của nó không.
- Release bị thu hồi nhưng không biết consumer nào phải ngừng dùng.
- Tên file/folder bị dùng thay cho metadata có version semantics.

Đây thường là dấu hiệu cần chuyển phần đó sang package repository phù hợp hoặc xây dựng metadata service/resolver rõ ràng, có owner và test.

## 6. Thiết kế layout/path cho Raw

Raw không áp đặt package coordinate chuẩn chung như Maven GAV. Vì vậy, tổ chức cần quy ước path nhất quán, tránh tên mơ hồ và ghi đè.

Layout tham khảo:

~~~text
/releases-raw/
  <product>/
    <component>/
      <version>/
        <platform>/
          artifact.tar.gz
          manifest.json
          SHA256SUMS
          SHA256SUMS.sig
~~~

Ví dụ:

~~~text
/releases-raw/edge-agent/collector/1.7.2/linux-amd64/collector.tar.gz
/releases-raw/edge-agent/collector/1.7.2/linux-amd64/manifest.json
/releases-raw/edge-agent/collector/1.7.2/linux-amd64/SHA256SUMS
~~~

Quy tắc nên thống nhất:

- Tên product/component có namespace owner rõ ràng.
- Version theo một quy tắc được công bố; prerelease và stable phải phân biệt.
- Platform/architecture/runtime nằm ở vị trí xác định.
- Release path không bị tái sử dụng cho nội dung khác.
- Tên file có ý nghĩa, không chỉ là file.zip hoặc latest.zip.
- Metadata schema có schemaVersion để tiến hóa có kiểm soát.
- Có policy cho artifact bị thu hồi, deprecated hoặc hết hỗ trợ.

Không để người dùng đoán version từ thứ tự thư mục hoặc thời gian sửa file. Alias như stable/current là con trỏ có thể thay đổi; release manifest vẫn cần trỏ tới version bất biến.

## 7. Thiết kế manifest do tổ chức quản lý

Manifest có thể chứa trường mà Raw không tự suy luận:

~~~json
{
  "schemaVersion": 1,
  "product": "edge-agent",
  "component": "collector",
  "version": "1.7.2",
  "platform": {
    "os": "linux",
    "architecture": "amd64"
  },
  "artifact": {
    "path": "linux-amd64/collector.tar.gz",
    "sha256": "<sha256-of-archive>"
  },
  "requires": [
    {
      "name": "runtime",
      "version": ">=2.1.0 <3.0.0"
    }
  ],
  "source": {
    "gitCommit": "<commit-sha>",
    "pipeline": "release-4812"
  }
}
~~~

Đây là schema riêng, không phải schema Raw bắt buộc. Nếu dùng trường requires, consumer phải parse/validate schema, kiểm tra constraints, tìm version thỏa mãn, chọn platform, phát hiện dependency thiếu/xung đột, tải dependency và xác minh checksum.

Không nên tạo manifest rồi giả định curl, browser hay Nexus tự giải quyết dependency. Hãy version hóa schema, viết validator và kiểm thử tương thích.

## 8. Version, immutability và release index

Để giữ tính tái lập:

1. Mỗi stable release có version riêng.
2. Cùng một release path không được upload nội dung khác sau khi công bố.
3. CI kiểm tra collision trước publish.
4. Lưu SHA-256 và signature nếu quy trình yêu cầu.
5. Có manifest chỉ ra commit, pipeline, approval và platform.
6. Giữ artifact cũ theo retention và rollback policy.

Một index tĩnh có thể liệt kê release:

~~~json
{
  "schemaVersion": 1,
  "component": "collector",
  "releases": [
    {
      "version": "1.7.1",
      "manifest": "1.7.1/linux-amd64/manifest.json"
    },
    {
      "version": "1.7.2",
      "manifest": "1.7.2/linux-amd64/manifest.json"
    }
  ]
}
~~~

Index do pipeline/tooling cập nhật. Raw không tự bảo đảm danh sách đầy đủ, sắp xếp đúng SemVer, đồng bộ với artifact hay tránh mất cập nhật khi nhiều publisher chạy song song. Cần publisher có kiểm soát, schema validation và quy trình update phù hợp.

Không dùng file latest.json mutable làm bằng chứng duy nhất cho production. Release pipeline phải ghi lại manifest/version cụ thể đã phê duyệt.

## 9. Checksum, signature và provenance

Nexus có thể hiển thị checksum asset theo khả năng repository/API, nhưng checksum chỉ giúp phát hiện nội dung khác giá trị tham chiếu. Nếu attacker thay được cả artifact lẫn file checksum, hai file vẫn có thể khớp.

Chuỗi xác minh tốt hơn:

1. CI tạo artifact.
2. CI tính SHA-256.
3. CI tạo manifest chứa path, version, checksum, commit và pipeline.
4. Manifest/checksum được ký bằng khóa quản lý riêng nếu policy yêu cầu.
5. Consumer tải artifact, kiểm tra chữ ký bằng public key tin cậy, sau đó kiểm tra hash.
6. Lưu provenance/SBOM và approval evidence để truy vết.

Ví dụ trên Linux:

~~~bash
BASE=https://nexus.example.com/repository/releases-raw/edge-agent/collector/1.7.2/linux-amd64

curl --fail --location --output collector.tar.gz "$BASE/collector.tar.gz"
curl --fail --location --output SHA256SUMS "$BASE/SHA256SUMS"

sha256sum --check SHA256SUMS
~~~

Tên file trong SHA256SUMS phải khớp working directory và nội dung đã tải. Nếu checksum file cũng tải từ cùng nguồn mà không có chữ ký/bằng chứng tin cậy độc lập, nó không tạo trust anchor. Lấy public key qua kênh tin cậy và xác minh signature bằng công cụ đã chuẩn hóa.

Raw là nơi phân phối file; nó không tự tạo chữ ký, provenance hoặc quyết định artifact được phê duyệt hay không.

## 10. Raw hosted, proxy và group: vai trò và giới hạn

Nexus có thể cung cấp Raw repository theo các loại phù hợp với mục tiêu lưu trữ/phân phối:

| Loại | Vai trò | Giới hạn liên quan dependency |
| --- | --- | --- |
| Raw hosted | Lưu file do tổ chức upload | Không tự parse package manifest hay resolve dependency |
| Raw proxy | Proxy/cache file từ remote HTTP repository theo khả năng cấu hình | Không tự biến nguồn remote thành Maven/npm/PyPI index |
| Raw group | Hợp nhất Raw member cho truy cập | Không tự tạo metadata hoặc resolver giữa các file |

Tên, tùy chọn và hành vi chi tiết phụ thuộc Nexus version/edition và repository recipe. Kiểm tra UI/tài liệu phiên bản thực tế.

Raw proxy có thể cache một ZIP từ upstream; client vẫn cần biết URL hoặc metadata riêng để chọn file. Nếu upstream công bố catalog JSON, consumer có thể đọc catalog, nhưng semantics do upstream và client định nghĩa, không phải package protocol của Raw.

Không trộn Maven repository vào Raw group hoặc kỳ vọng một group trộn nhiều format. Group được tạo cho repository tương thích cùng format theo cách Nexus hỗ trợ.

## 11. Khi nào nên dùng repository format-aware?

Dùng định dạng chuyên biệt khi consumer cần:

- Tìm kiếm package theo tên/version.
- Đọc version/registration/feed/index metadata.
- Resolve dependency bắc cầu và constraints.
- Chọn artifact theo runtime/framework/platform.
- Hỗ trợ publish/restore theo CLI tiêu chuẩn.
- Dùng authentication/publish workflows của hệ sinh thái.

Ví dụ Maven cho JAR/POM; npm cho package document/dist-tag/tarball; NuGet cho package ID/version/dependency groups; PyPI cho wheel/sdist và Simple API; Go cho module path/version; Docker cho manifest/blob/layers/tag/digest.

Raw vẫn hữu ích để lưu artifact phụ trợ như SBOM, signature, deployment bundle, release notes hoặc file cấu hình. Điều đó không có nghĩa nên thay package repository bằng Raw cho mọi dependency.

## 12. Tích hợp CI/CD với Raw

Một pipeline có thể được tổ chức như sau:

~~~mermaid
flowchart TD
    A["Git tag / release request"] --> B["Build artifact"]
    B --> C["Test và scan"]
    C --> D["Tạo manifest + checksum"]
    D --> E["Ký metadata nếu policy yêu cầu"]
    E --> F["Validate path/version/collision"]
    F --> G["Upload vào Raw hosted"]
    G --> H["Download readback"]
    H --> I["Verify hash/signature"]
    I --> J["Ghi release record"]
    J --> K["Consumer tải path/version đã pin"]
~~~

CI chịu trách nhiệm metadata semantics mà Raw không cung cấp:

- Tạo path/version từ Git release metadata.
- Validate manifest/schema và dependency declarations nếu có.
- Chặn ghi đè path stable.
- Tính hash, ký và lưu provenance.
- Kiểm tra upload bằng cách tải lại asset.
- Ghi URL chính xác vào release manifest/consumer config.
- Áp dụng quyền publish riêng, consumer chỉ đọc.

Nexus lưu và phục vụ file; pipeline kiểm soát ý nghĩa phát hành. Không để developer upload file tùy ý vào path stable nếu quy trình yêu cầu phê duyệt.

## 13. Bài thực hành: phân phối một bundle qua Raw

**Bối cảnh:** Đội Platform phát hành edge-agent gồm binary, file cấu hình mặc định, manifest và checksum. Consumer tải đúng version theo OS/architecture. Bundle không yêu cầu dependency resolver Maven/npm/PyPI.

### Nhiệm vụ A — thiết kế layout

Đề xuất path cho:

- edge-agent version 1.7.2, Linux AMD64.
- edge-agent version 1.7.2, Linux ARM64.
- Manifest cho từng platform.
- SHA-256 và signature.
- Release notes và SBOM chung.

Đảm bảo version/platform rõ ràng và release stable không tái sử dụng.

### Nhiệm vụ B — tạo và publish

1. Tạo Raw hosted repository releases-raw.
2. Xác định path layout và quyền read/write.
3. Tạo bundle từ CI, manifest có schema version, commit và platform.
4. Tính checksum/signature theo policy.
5. Upload vào path versioned bằng API/UI/client phù hợp.
6. Không đưa secret hoặc file tạm vào bundle.

### Nhiệm vụ C — kiểm thử consumer

1. Tạo consumer script nhận version và platform.
2. Script đọc manifest đúng path, validate schema và chọn artifact.
3. Tải artifact, verify chữ ký/hash rồi mới giải nén/cài đặt.
4. Thử sai version, artifact thiếu, checksum sai và platform không hỗ trợ.
5. Ghi log URL/version/digest đã sử dụng để truy vết.

### Nhiệm vụ D — so sánh với package repository

Giải thích vì sao nếu artifact chuyển thành thư viện Java cần dependency graph Maven, đội nên publish JAR/POM vào Maven hosted thay vì tiếp tục tự xây resolver trên Raw.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản thực tế |
| Raw repository | Name, hosted/proxy/group |
| Path convention | Product/component/version/platform |
| Metadata schema | Phiên bản schema và owner |
| Artifact | Filename, size, platform |
| Integrity | SHA-256, signature và trust key |
| Provenance | Git commit, CI run, approval |
| Access | Publisher identity và consumer read role |
| Verification | Upload/readback, hash/signature result |
| Consumer | Script/tool version và URL được pin |
| Retention | Thời gian giữ, rollback và backup |

### Câu hỏi tự đánh giá

1. Vì sao Raw có thể chứa ZIP nhưng không tự trở thành Maven/NuGet/PyPI package?
2. HTTP metadata khác package metadata và dependency metadata như thế nào?
3. Khi chỉ có folder versioned, vì sao client chưa biết version nào phù hợp?
4. Nếu Raw chứa manifest JSON, thành phần nào phải hiểu schema và resolve dependency?
5. Trường nào nên có trong release manifest để chọn platform và truy vết?
6. Vì sao latest không phù hợp làm định danh duy nhất của production release?
7. SHA-256 tải từ cùng nguồn có đủ xác thực nguồn gốc artifact không?
8. Khi nào Raw proxy hữu ích và điều gì vẫn do client quyết định?
9. Vì sao Raw group không thể thay group Maven hoặc npm?
10. Dấu hiệu nào cho thấy đội đang tự xây package manager trên Raw?
11. CI cần bước nào để bảo vệ release path khỏi ghi đè?
12. Khi nào nên chuyển sang repository format-aware thay vì tiếp tục mở rộng manifest riêng?

## 14. Ghi nhớ

- **Raw là kho file tổng quát.** Nó phục vụ file qua HTTP và có thể lưu manifest/checksum/SBOM, nhưng không tự hiểu schema tùy ý.
- **Lưu trữ không phải phân giải dependency.** Raw không tự tìm version phù hợp, giải quyết dependency graph, version constraints hoặc platform selection theo chuẩn Maven/npm/NuGet/PyPI/Go/Docker.
- Muốn dùng Raw cho bundle riêng, tổ chức phải định nghĩa path, version, manifest schema, resolver/consumer, checksum/signature và lifecycle.
- **Hosted/proxy/group Raw** hỗ trợ mô hình lưu/truy cập file; chúng không bổ sung package semantics của format chuyên biệt.
- Dùng Raw khi consumer biết path hoặc có tool riêng hiểu manifest. Dùng repository format-aware khi cần package manager restore/search/publish và dependency resolution.
- CI cần kiểm tra collision, validate metadata, tạo hash/provenance, publish, readback và xác minh; consumer phải pin version/path cụ thể.
- Không coi ETag, Content-Type, filename hoặc checksum chưa được xác thực là bằng chứng đầy đủ về version, compatibility hay nguồn gốc artifact.

## Tài liệu tham khảo

- [Sonatype — Raw repositories](https://help.sonatype.com/en/raw-repositories.html)
- [Sonatype — Repository formats and types](https://help.sonatype.com/en/repository-management.html)
- [Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [npm — package.json](https://docs.npmjs.com/cli/v10/configuring-npm/package-json)
- [NuGet — Package restore](https://learn.microsoft.com/nuget/consume-packages/package-restore)

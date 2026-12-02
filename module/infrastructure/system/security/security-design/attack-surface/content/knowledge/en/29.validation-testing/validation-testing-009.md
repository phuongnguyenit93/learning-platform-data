# Dependency scan: phát hiện và quản lý rủi ro từ thành phần phụ thuộc

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích dependency scanning và vai trò của nó trong bảo vệ chuỗi cung ứng phần mềm.
- Phân biệt quét lỗ hổng thành phần, phân tích thành phần phần mềm, SBOM và kiểm tra giấy phép.
- Kiểm kê dependency trực tiếp, dependency bắc cầu, package hệ điều hành, base image và thành phần được đóng gói.
- Đánh giá phát hiện theo mức độ nghiêm trọng, khả năng khai thác, khả năng tiếp cận từ ứng dụng và tác động nghiệp vụ.
- Tích hợp quét dependency vào quy trình phát triển, CI/CD, phát hành và vận hành.
- Xử lý phát hiện, nâng cấp hoặc thay thế thành phần, ghi nhận ngoại lệ và theo dõi rủi ro liên tục.

## 2. Dependency scan là gì?

**Dependency scan (quét thành phần phụ thuộc)** là hoạt động kiểm tra các thư viện, package, framework, module, base image và thành phần phần mềm mà ứng dụng sử dụng để phát hiện rủi ro đã biết hoặc vấn đề về nguồn gốc, giấy phép và tính toàn vẹn.

Một ứng dụng hiếm khi chỉ gồm mã do đội phát triển tự viết. Nó thường sử dụng thư viện trực tiếp, package được kéo theo, runtime, thành phần hệ điều hành, container image, plugin build và công cụ triển khai. Một lỗ hổng trong dependency có thể ảnh hưởng tới ứng dụng ngay cả khi mã nghiệp vụ không chứa lỗi tương ứng.

Dependency scan giúp trả lời:

- Ứng dụng đang sử dụng thành phần nào và phiên bản nào?
- Thành phần nào có lỗ hổng đã công bố hoặc dấu hiệu bị xâm phạm?
- Thành phần được sử dụng trực tiếp hay chỉ được kéo theo bởi dependency khác?
- Thành phần có thực sự nằm trong artifact được triển khai không?
- Chức năng dễ bị ảnh hưởng có được ứng dụng gọi hoặc phơi bày không?
- Có bản sửa lỗi hoặc phiên bản thay thế an toàn không?
- Thành phần có nguồn gốc, giấy phép và nhà cung cấp đáng tin cậy không?

Quét dependency là một hoạt động của quản lý rủi ro chuỗi cung ứng. Nó cần kết hợp với kiểm kê tài sản, quản lý phiên bản, kiểm tra artifact, quy trình phát hành và giám sát sau triển khai.

### 2.1. Phân biệt các hoạt động liên quan

| Hoạt động | Mục tiêu | Đầu ra tiêu biểu |
|---|---|---|
| Dependency vulnerability scan | Tìm package có phiên bản bị ảnh hưởng bởi lỗ hổng | Danh sách package, advisory, CVE và mức rủi ro |
| SCA (Software Composition Analysis) | Phân tích thành phần, phiên bản, quan hệ và giấy phép | Component inventory, dependency graph, license findings |
| SBOM (Software Bill of Materials) | Liệt kê thành phần có trong một sản phẩm hoặc artifact | Danh mục thành phần có định danh và phiên bản |
| Container image scan | Kiểm tra package và lớp trong image | Lỗ hổng package hệ điều hành, runtime và thư viện |
| License compliance | Xác định nghĩa vụ giấy phép và rủi ro sử dụng | License inventory, nghĩa vụ và trường hợp cần review |
| Malware / package integrity check | Tìm package độc hại hoặc dấu hiệu giả mạo | Cảnh báo package, hash, nguồn và bằng chứng toàn vẹn |

Các hoạt động có thể dùng chung dữ liệu đầu vào nhưng không thay thế nhau. SBOM cho biết thành phần nào có mặt; nó không tự chứng minh rằng thành phần không có lỗ hổng. Một scanner tìm CVE cũng không tự xác nhận nguồn gốc package đáng tin cậy.

### 2.2. Dependency trực tiếp và bắc cầu

- **Dependency trực tiếp:** package được khai báo trực tiếp trong manifest hoặc cấu hình dự án.
- **Dependency bắc cầu (transitive):** package được một dependency khác kéo vào.
- **Optional hoặc development dependency:** package chỉ dùng ở một tính năng, môi trường hoặc giai đoạn build.
- **Vendored dependency:** mã thư viện được sao chép vào repository hoặc source tree thay vì cài từ package registry.
- **Runtime / OS dependency:** runtime, package hệ điều hành hoặc thành phần nền có trong môi trường triển khai.
- **Build-time dependency:** plugin, compiler, action hoặc công cụ được dùng trong pipeline và có thể ảnh hưởng tới artifact.

Một package bắc cầu có thể tạo rủi ro lớn nếu nằm trên đường thực thi quan trọng. Không nên chỉ quét danh sách dependency trực tiếp.

## 3. Nguồn thành phần cần kiểm kê

### 3.1. Manifest và lockfile

Manifest mô tả các package mà dự án khai báo. Lockfile thường ghi lại phiên bản đã giải quyết và quan hệ dependency cụ thể hơn. Tùy hệ sinh thái, cần tìm các loại tệp như:

| Hệ sinh thái | Manifest hoặc cấu hình | Lockfile hoặc dữ liệu khóa |
|---|---|---|
| JavaScript / TypeScript | package.json | package-lock.json, yarn.lock, pnpm-lock.yaml |
| Python | pyproject.toml, requirements*.txt | poetry.lock, uv.lock, pip-tools output |
| Java / Kotlin | pom.xml, build.gradle | Gradle lockfile hoặc dependency lock |
| .NET | *.csproj, Directory.Packages.props | packages.lock.json |
| Go | go.mod | go.sum |
| Rust | Cargo.toml | Cargo.lock |
| Ruby | Gemfile | Gemfile.lock |
| PHP | composer.json | composer.lock |

Tên tệp chỉ là gợi ý. Một repository có thể dùng nhiều package manager hoặc lưu dependency trong thư mục con, workspace và module riêng. Cần xác định cấu hình build thực tế để tránh quét thiếu.

### 3.2. Thành phần trong artifact và môi trường triển khai

Quét source repository có thể bỏ sót package được thêm trong quá trình build hoặc tồn tại trong runtime. Cần kiểm tra:

- Container image và các lớp base image.
- Package hệ điều hành được cài trong image hoặc máy ảo.
- Runtime, JDK, .NET runtime, Python runtime, Node.js và thư viện hệ thống.
- Binary được tải từ nguồn ngoài hoặc đóng gói thủ công.
- Plugin, action, build extension và công cụ release.
- Artifact được sao chép từ pipeline hoặc registry khác.
- Thành phần được tải động khi ứng dụng khởi chạy.

Quét artifact đã build giúp xác nhận những thành phần thực sự được đóng gói. Quét source và lockfile vẫn cần thiết vì chúng giúp phát hiện sớm trong quá trình phát triển và giải thích nguồn dependency.

### 3.3. Vendored và dependency không có định danh rõ

Một thư viện được sao chép vào repository có thể không xuất hiện trong manifest. Cần dùng file inventory, hash, metadata, tên module, thông tin bản quyền và đối chiếu với nguồn phát hành để nhận diện.

Nếu không xác định được tên hoặc phiên bản, ghi nhận là thành phần chưa định danh. Không tự gán phiên bản chỉ từ tên thư mục. Với thành phần quan trọng, cần xác minh nguồn, commit, checksum hoặc provenance.

### 3.4. Mẫu kiểm kê dependency

| Trường | Nội dung cần ghi |
|---|---|
| Component ID | Định danh package, module hoặc image |
| Tên và phiên bản | Tên package, version và hệ sinh thái |
| Nguồn | Registry, repository, vendor hoặc nguồn nội bộ |
| Quan hệ | Direct, transitive, vendored, runtime hoặc build-time |
| Parent dependency | Package trực tiếp kéo thành phần vào |
| Vị trí | Repository, manifest, image hoặc artifact |
| Mục đích | Chức năng nghiệp vụ hoặc vận hành |
| Chủ sở hữu | Nhóm ứng dụng hoặc nền tảng chịu trách nhiệm |
| Phát hành | Artifact, môi trường và phiên bản sản phẩm có thành phần |
| Giấy phép | License identifier và trạng thái review |
| Bằng chứng | Lockfile, SBOM, scanner result, hash hoặc provenance |

## 4. Phát hiện và đối chiếu lỗ hổng

### 4.1. Nguồn dữ liệu lỗ hổng

Scanner thường đối chiếu component inventory với các nguồn advisory và cơ sở dữ liệu lỗ hổng. Một phát hiện có thể đến từ:

- CVE và mô tả lỗ hổng đã công bố.
- Advisory của nhà cung cấp hoặc dự án mã nguồn mở.
- Cơ sở dữ liệu package registry.
- Security bulletin của hệ điều hành hoặc nhà phân phối.
- Cảnh báo về package bị thu hồi, package độc hại hoặc phiên bản bị thay thế.
- Thông tin về bản vá, phiên bản bị ảnh hưởng và phiên bản đã sửa.

Dữ liệu có thể cập nhật theo thời gian và đôi khi có khác biệt về tên package, hệ sinh thái, phiên bản hoặc điều kiện bị ảnh hưởng. Cần giữ lại nguồn advisory, ngày đối chiếu và phiên bản scanner/database để kết quả có thể tái lập.

### 4.2. Định danh thành phần

Tên package đơn thuần có thể không đủ để xác định chính xác thành phần. Cần đối chiếu hệ sinh thái, namespace, publisher, version, package URL hoặc định danh tương đương.

Ví dụ, cùng một tên có thể xuất hiện ở nhiều registry hoặc tổ chức khác nhau. Một package nội bộ có thể trùng tên với package công khai. Cấu hình registry và namespace cần được kiểm tra để tránh nhầm lẫn.

### 4.3. Phạm vi phiên bản và điều kiện bị ảnh hưởng

Không phải mọi phiên bản của package đều bị ảnh hưởng bởi một CVE. Advisory có thể chỉ ra:

- Dải phiên bản bị ảnh hưởng.
- Phiên bản bắt đầu được sửa.
- Phiên bản bị ảnh hưởng khi bật một tính năng cụ thể.
- Điều kiện cấu hình hoặc nền tảng cần có.
- Trạng thái disputed, withdrawn hoặc chưa có bản sửa.
- Workaround hoặc biện pháp giảm thiểu tạm thời.

Không kết luận chỉ dựa trên so sánh chuỗi phiên bản. Một số hệ sinh thái dùng quy tắc version đặc biệt, backport bản vá hoặc phát hành nhánh bảo trì riêng. Dùng cơ chế so sánh phiên bản phù hợp với package manager và xác minh với advisory của nhà cung cấp.

### 4.4. SBOM và định dạng thành phần

SBOM là bản kê thành phần trong một sản phẩm hoặc artifact. Nó có thể chứa:

- Tên, phiên bản và supplier.
- Package URL hoặc định danh component.
- Quan hệ giữa các thành phần.
- Checksum hoặc hash.
- License.
- Metadata về công cụ và thời điểm tạo.
- Thông tin provenance hoặc nguồn gốc khi được hỗ trợ.

SBOM cần gắn với artifact cụ thể, chẳng hạn image digest hoặc release version. Nếu chỉ gắn với tên repository, có thể không biết SBOM tương ứng với build nào.

Ví dụ cấu trúc SBOM ở mức khái niệm:

~~~yaml
artifact:
  name: orders-service
  version: 2.4.1
  digest: sha256:example-digest
components:
  - name: web-framework
    version: 4.8.2
    ecosystem: package-registry
    relationship: direct
  - name: parser-library
    version: 1.6.0
    ecosystem: package-registry
    relationship: transitive
generated:
  timestamp: 2026-11-28T00:00:00Z
  tool: sbom-generator
~~~

Đây là ví dụ minh họa, không phải SBOM theo chuẩn định dạng hoàn chỉnh. Trong triển khai, chọn định dạng SBOM phù hợp như SPDX hoặc CycloneDX và bảo đảm metadata liên kết tới artifact thực tế.

## 5. Đánh giá mức độ rủi ro

Không nên ưu tiên chỉ theo điểm CVSS. Một dependency có điểm cao nhưng không nằm trong đường thực thi hoặc không được triển khai có thể cần cách xử lý khác với một package có điểm thấp hơn nhưng phơi bày trực tiếp trên endpoint quan trọng.

### 5.1. Các yếu tố cần xem xét

- **Severity:** mức độ nghiêm trọng theo advisory và CVSS.
- **Exploitability:** có mã khai thác, khai thác thực tế hoặc khả năng khai thác cao không?
- **Exposure:** thành phần có nằm trong ứng dụng Internet-facing, dịch vụ nội bộ hay chỉ ở build environment?
- **Reachability:** code dễ bị ảnh hưởng có thể được gọi trong cấu hình thực tế không?
- **Privilege and impact:** lỗ hổng có thể ảnh hưởng tới dữ liệu, quyền thực thi, tenant hoặc hệ thống quan trọng nào?
- **Compensating controls:** có sandbox, network restriction, feature disable hoặc biện pháp giảm thiểu nào?
- **Fix availability:** có bản sửa, workaround hoặc phiên bản thay thế không?
- **Operational impact:** nâng cấp có thể phá vỡ tương thích hoặc gây gián đoạn không?

Reachability analysis có thể giảm nhiễu nhưng không phải lúc nào cũng chính xác. Một công cụ có thể không phát hiện đường gọi động, reflection, plugin hoặc cấu hình runtime. Không coi kết quả “không reachable” là bằng chứng tuyệt đối rằng không có rủi ro.

### 5.2. Kết hợp CVSS, EPSS và thông tin khai thác

- CVSS mô tả mức độ nghiêm trọng theo đặc tính lỗ hổng.
- EPSS ước lượng xác suất khai thác trong thực tế trong một khoảng thời gian dự báo.
- Cảnh báo khai thác thực tế hoặc danh sách lỗ hổng đang bị khai thác có thể làm thay đổi ưu tiên.
- Bối cảnh tài sản, khả năng tiếp cận và dữ liệu bị ảnh hưởng quyết định tác động đối với tổ chức.

Các chỉ số có ý nghĩa khác nhau và có thể thay đổi. Lưu ngày lấy dữ liệu và nguồn tham chiếu. Không cộng hoặc nhân các điểm một cách tùy tiện nếu tổ chức chưa định nghĩa phương pháp xếp hạng.

### 5.3. Ma trận ưu tiên xử lý

| Ưu tiên | Dấu hiệu | Hành động |
|---|---|---|
| Khẩn cấp | Đang bị khai thác hoặc có khả năng ảnh hưởng trực tiếp tới tài sản trọng yếu, có đường tiếp cận rõ | Cô lập hoặc giảm thiểu ngay, lập kế hoạch vá khẩn cấp |
| Cao | Severity cao, ứng dụng phơi bày, có đường thực thi phù hợp hoặc dữ liệu nhạy cảm | Ưu tiên nâng cấp trong SLA ngắn |
| Trung bình | Có lỗ hổng nhưng mức phơi bày hoặc khả năng khai thác hạn chế | Lên lịch cập nhật, xác minh workaround và theo dõi |
| Thấp | Tác động thấp, thành phần không được triển khai hoặc có kiểm soát giảm thiểu đã xác minh | Ghi nhận lý do, giám sát và xem xét lại khi thay đổi |

Ma trận chỉ là cách phân loại vận hành ban đầu. Tổ chức cần định nghĩa SLA, người phê duyệt và cách xử lý theo chính sách rủi ro của mình.

## 6. Tích hợp dependency scan vào quy trình phát triển

### 6.1. Khi tạo pull request

- Quét manifest và lockfile khi có thay đổi dependency.
- So sánh kết quả mới với baseline của nhánh chính.
- Hiển thị package, advisory, phiên bản bị ảnh hưởng và đề xuất phiên bản sửa.
- Chặn merge theo policy đã công bố, ví dụ lỗ hổng khẩn cấp hoặc package độc hại.
- Cho phép developer yêu cầu review ngoại lệ có căn cứ.

Quét ở pull request giúp xử lý sớm khi phạm vi thay đổi còn nhỏ. Không nên chặn mọi phát hiện mới mà không có quy tắc rõ, vì cảnh báo trùng lặp hoặc không liên quan có thể làm giảm hiệu quả của quy trình.

### 6.2. Khi build và đóng gói

- Quét toàn bộ dependency đã resolve.
- Tạo SBOM cho artifact hoặc image.
- Quét package hệ điều hành và base image.
- Ghi nhận digest, version, commit và build identity.
- Kiểm tra nguồn package và artifact.
- Lưu kết quả scan cùng metadata của release.

### 6.3. Trước khi phát hành

- Quét lại artifact cuối cùng.
- Xác minh kết quả tương ứng với đúng digest được triển khai.
- Kiểm tra lỗ hổng mới được công bố kể từ lần build trước.
- Đánh giá ngoại lệ còn hiệu lực.
- Xác nhận thành phần có nguồn gốc và giấy phép phù hợp.
- Yêu cầu phê duyệt cho rủi ro vượt ngưỡng.

### 6.4. Sau khi triển khai

- Duy trì inventory của các artifact đang chạy.
- Đối chiếu advisory mới với SBOM hiện có.
- Xác định release, service và môi trường có component bị ảnh hưởng.
- Tạo ticket remediation gắn với owner và SLA.
- Theo dõi trạng thái vá và xác minh lại sau cập nhật.

Một dependency có thể trở thành lỗ hổng mới sau khi ứng dụng đã phát hành. Vì vậy, quét tại build time cần kết hợp với theo dõi liên tục dựa trên SBOM và inventory runtime.

### 6.5. Ví dụ pipeline ở mức khái niệm

~~~yaml
stages:
  - dependency_inventory
  - dependency_scan
  - build
  - sbom
  - artifact_scan
  - policy_check
  - publish

dependency_inventory:
  run:
    - detect_manifests_and_lockfiles
    - resolve_component_inventory

dependency_scan:
  run:
    - scan_components_against_advisories
    - store_findings_with_source_and_timestamp

sbom:
  run:
    - generate_sbom_for_build_artifact
    - bind_sbom_to_artifact_digest

artifact_scan:
  run:
    - scan_container_and_os_packages
    - scan_final_artifact

policy_check:
  run:
    - evaluate_severity_and_exploitability
    - evaluate_exception_expiry
    - require_approval_if_policy_demands
~~~

Đây là sơ đồ pipeline minh họa, không phải cú pháp trực tiếp của một nền tảng CI cụ thể. Khi triển khai, cần dùng runner, scanner và lệnh tương ứng với hệ sinh thái của tổ chức.

## 7. Xử lý phát hiện và nâng cấp dependency

### 7.1. Xác nhận phát hiện

Trước khi sửa, xác minh:

- Package và phiên bản có thực sự tồn tại trong artifact hoặc runtime không?
- Advisory có đúng hệ sinh thái và namespace không?
- Phiên bản có nằm trong dải bị ảnh hưởng không?
- Package có được gọi hoặc kích hoạt trong cấu hình hiện tại không?
- Nhà cung cấp có backport hoặc bản vá riêng không?
- Có bản sửa hoặc workaround chính thức không?

Nếu scanner báo package nhưng artifact không chứa thành phần đó, kiểm tra SBOM, build log và image digest trước khi đóng phát hiện.

### 7.2. Chọn phương án khắc phục

Các phương án thường gồm:

- Nâng cấp lên phiên bản đã sửa.
- Nâng cấp package cha để kéo phiên bản bắc cầu an toàn.
- Dùng phiên bản bảo trì hoặc bản vá do nhà cung cấp cung cấp.
- Thay thế dependency bằng thành phần được duy trì.
- Gỡ dependency không còn sử dụng.
- Tắt tính năng bị ảnh hưởng hoặc áp dụng workaround tạm thời.
- Cô lập chức năng hoặc giới hạn đường truy cập trong khi chờ bản sửa.

Không nên ép một phiên bản trực tiếp vào lockfile nếu package cha yêu cầu API hoặc phiên bản không tương thích. Cần kiểm tra dependency graph và khả năng cập nhật theo đúng hệ sinh thái.

### 7.3. Kiểm thử sau nâng cấp

- Chạy unit test và integration test liên quan.
- Kiểm tra API hoặc hành vi có thay đổi.
- Kiểm tra hiệu năng, memory và lỗi runtime.
- Kiểm tra migration hoặc schema nếu dependency ảnh hưởng dữ liệu.
- Quét lại lockfile và artifact.
- Xác minh phát hiện đã biến mất ở đúng release.
- Kiểm tra package không bị thêm lại bởi dependency khác.

Một phát hiện chỉ được đóng khi có bằng chứng từ artifact hoặc môi trường đích sau khi sửa. Việc tạo pull request hoặc thay đổi manifest chưa đủ để chứng minh bản vá đã được triển khai.

## 8. Quản lý package độc hại và nguồn cung ứng

Dependency scan không chỉ tìm CVE. Package có thể nguy hiểm do nguồn gốc, hành vi hoặc cách phân phối.

### 8.1. Dấu hiệu cần chú ý

- Package có tên gần giống package phổ biến nhưng publisher khác.
- Package mới được phát hành với thay đổi bất thường hoặc quyền truy cập rộng.
- Package bị thu hồi, đánh dấu malware hoặc có advisory từ registry.
- Maintainer hoặc repository thay đổi bất thường.
- Artifact không khớp checksum hoặc provenance đã công bố.
- Dependency tải mã hoặc binary từ nguồn không được kiểm soát.
- Build script hoặc post-install hook thực hiện hành động ngoài mục đích.
- Package nội bộ bị nhầm với package công khai do cấu hình registry.

### 8.2. Kiểm soát nguồn package

- Dùng registry nội bộ hoặc proxy cache có kiểm soát khi phù hợp.
- Xác minh publisher, namespace và nguồn tải.
- Pin phiên bản và giữ lockfile trong source control.
- Xác minh checksum, chữ ký hoặc provenance khi nhà cung cấp hỗ trợ.
- Giới hạn quyền ghi vào package registry nội bộ.
- Rà soát dependency mới và package có script cài đặt.
- Có quy trình thu hồi package và làm sạch cache khi phát hiện thành phần độc hại.

Pin phiên bản giúp build tái lập nhưng không tự bảo đảm package an toàn. Nếu phiên bản đã pin bị phát hiện độc hại, cần có quy trình thay thế và tái tạo artifact.

### 8.3. Bảo vệ chuỗi build

Build runner và plugin cũng là dependency của sản phẩm. Cần:

- Kiểm kê action, plugin, image và tool được pipeline sử dụng.
- Pin theo version hoặc immutable reference khi phù hợp.
- Giới hạn quyền token của runner.
- Tách build, test, ký artifact và deploy theo vai trò.
- Bảo vệ cache và artifact store.
- Ghi nhận build identity, commit và nguồn đầu vào.
- Theo dõi thay đổi pipeline và nguồn plugin.

## 9. Giấy phép và nghĩa vụ sử dụng

Một package có thể không có CVE nhưng vẫn tạo rủi ro nếu giấy phép không phù hợp với cách phân phối sản phẩm.

Cần:

- Xác định license identifier của thành phần.
- Kiểm tra file LICENSE, NOTICE và yêu cầu attribution.
- Xem xét nghĩa vụ phân phối source hoặc thông báo khi áp dụng.
- Kiểm tra tương thích giữa các giấy phép trong cùng sản phẩm.
- Ghi nhận thành phần không rõ giấy phép.
- Đưa trường hợp cần diễn giải pháp lý tới bộ phận có trách nhiệm.

Scanner có thể nhận diện license từ metadata hoặc file trong package nhưng kết quả có thể sai hoặc thiếu. Không coi nhãn tự động là kết luận pháp lý. Giữ bằng chứng nguồn và quy trình review.

## 10. Quản lý ngoại lệ và chất lượng dữ liệu scan

### 10.1. Phân loại false positive và trạng thái chưa xác định

Một phát hiện có thể cần review nếu:

- Package không nằm trong artifact được triển khai.
- Advisory nhận diện sai package hoặc version.
- Phiên bản nhà phân phối có backport bản vá.
- Điều kiện khai thác không tồn tại trong cấu hình thực tế.
- Scanner không hiểu đầy đủ version scheme hoặc package metadata.

Ghi lý do, bằng chứng, người review và ngày xem xét. Không dùng trạng thái false positive chung chung mà không có dữ liệu hỗ trợ.

### 10.2. Ngoại lệ có thời hạn

Mỗi ngoại lệ nên ghi:

- Component và advisory liên quan.
- Release, artifact và môi trường bị ảnh hưởng.
- Lý do chưa thể nâng cấp.
- Tác động và khả năng khai thác đã đánh giá.
- Biện pháp giảm thiểu tạm thời.
- Chủ sở hữu và người phê duyệt.
- Ngày hết hạn và điều kiện đóng ngoại lệ.

Ngoại lệ cần được xem xét lại khi có exploit mới, bản vá mới, thay đổi cấu hình hoặc khi thành phần được triển khai ở phạm vi rộng hơn.

### 10.3. Chất lượng và độ bao phủ scan

Theo dõi các vấn đề:

- Repository hoặc module không được scanner nhận diện.
- Lockfile không đồng bộ với manifest.
- Image được triển khai nhưng không có SBOM.
- Dependency vendored hoặc binary chưa được định danh.
- Scanner database quá cũ hoặc pipeline không chạy.
- Kết quả không gắn với artifact digest.
- Job scan thất bại nhưng pipeline vẫn phát hành mà không có quyết định rõ ràng.

Một báo cáo không có phát hiện không đồng nghĩa với không có rủi ro nếu scan không bao phủ đủ source, artifact và runtime.

## 11. Giám sát liên tục và chỉ số quản trị

### 11.1. Theo dõi sau phát hành

- Đối chiếu advisory mới với SBOM và inventory runtime.
- Theo dõi phiên bản package đang chạy trong production.
- Liên kết component với service owner và business criticality.
- Phát hiện artifact cũ còn được triển khai sau khi bản mới đã sửa.
- Theo dõi thời gian từ khi advisory công bố tới khi đánh giá và khắc phục.
- Xác minh kết quả sau mỗi lần nâng cấp.

### 11.2. Chỉ số theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ repository được quét | Đo độ bao phủ source |
| Tỷ lệ artifact có SBOM | Đo độ bao phủ inventory phát hành |
| Tỷ lệ dependency có owner | Đo khả năng chịu trách nhiệm |
| Số lỗ hổng theo mức ưu tiên | Theo dõi tồn đọng theo rủi ro |
| Thời gian xác nhận phát hiện | Đo tốc độ triage |
| Thời gian khắc phục theo SLA | Đo hiệu quả remediation |
| Số ngoại lệ quá hạn | Phát hiện rủi ro tạm thời chưa xử lý |
| Tỷ lệ phát hiện tái xuất hiện | Tìm nguyên nhân dependency bị kéo lại |
| Tỷ lệ artifact gắn được với SBOM | Đánh giá khả năng truy xuất nguồn gốc |

Đo lường theo artifact đang triển khai và mức độ quan trọng của service. Tổng số CVE trong repository không phản ánh đầy đủ mức rủi ro nếu package chưa được đóng gói hoặc không có đường thực thi.

### 11.3. Checklist dependency scan

- [ ] Đã kiểm kê manifest, lockfile, dependency trực tiếp và bắc cầu.
- [ ] Đã xem xét vendored code, binary, runtime, OS package và base image.
- [ ] Đã quét source, artifact cuối và image được triển khai.
- [ ] Kết quả gắn với package identity, version, nguồn và thời điểm scan.
- [ ] Có SBOM cho artifact quan trọng và SBOM gắn với digest.
- [ ] Advisory được xác minh theo hệ sinh thái, dải phiên bản và nhà cung cấp.
- [ ] Rủi ro được ưu tiên theo severity, exploitability, reachability và tác động.
- [ ] Quét được tích hợp vào pull request, build, release và vận hành.
- [ ] Có quy trình nâng cấp, kiểm thử hồi quy và xác minh sau triển khai.
- [ ] Package độc hại, nguồn registry và provenance được xem xét.
- [ ] License được nhận diện và trường hợp cần review được chuyển đúng nơi.
- [ ] Ngoại lệ có bằng chứng, chủ sở hữu, biện pháp giảm thiểu và ngày hết hạn.
- [ ] Có giám sát advisory mới và inventory runtime.
- [ ] Kết quả scan thất bại hoặc thiếu bao phủ được xử lý theo policy rõ ràng.

## 12. Bài tập tự kiểm tra

**Bài tập 1 — Dependency bắc cầu**

Một ứng dụng khai báo framework trực tiếp. Scanner phát hiện một thư viện bắc cầu có CVE nghiêm trọng. Hãy xác định thông tin cần thu thập trước khi quyết định nâng cấp.

**Gợi ý:** xác định package cha, phiên bản đã resolve, dải bị ảnh hưởng, đường thực thi, artifact chứa package, advisory, bản sửa và khả năng tương thích khi nâng cấp.

**Bài tập 2 — SBOM và artifact**

Một repository có SBOM nhưng image production được build từ một pipeline khác. Hãy phân tích vì sao SBOM hiện tại chưa đủ để chứng minh image đang chạy có cùng thành phần và đề xuất cách liên kết bằng chứng.

**Gợi ý:** gắn SBOM với image digest, build identity, commit, thời gian tạo và registry artifact. Quét lại image cuối và đối chiếu inventory runtime.

**Bài tập 3 — Ưu tiên remediation**

Một package có CVSS cao nhưng không được đóng gói vào production. Một package khác có CVSS trung bình nhưng nằm trong endpoint Internet-facing và đang có khai thác thực tế. Hãy đề xuất cách xếp thứ tự xử lý và bằng chứng cần ghi lại.

**Gợi ý:** kết hợp exploitability, exposure, reachability, tác động tài sản, bản vá và biện pháp giảm thiểu. Lưu ngày và nguồn dữ liệu đánh giá.

## 13. Kết luận

Dependency scan giúp tổ chức biết thành phần nào đang được sử dụng, lỗ hổng nào có thể ảnh hưởng và artifact nào cần được cập nhật. Để giảm rủi ro chuỗi cung ứng, cần kiểm kê cả dependency trực tiếp, bắc cầu, vendored, runtime và package trong container; đối chiếu với advisory đáng tin cậy; ưu tiên theo khả năng khai thác và bối cảnh triển khai; tích hợp scan vào pipeline; tạo SBOM gắn với artifact; đồng thời duy trì remediation và giám sát sau phát hành.

# SBOM và khả năng truy vết thành phần đã đóng gói

Trong chương **An toàn image và nền tảng chuỗi cung ứng phần mềm**, module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Để bảo vệ image trong suốt vòng đời triển khai, nhóm vận hành cần biết chính xác những thành phần nào đã được đóng gói: hệ điều hành nền, package hệ thống, thư viện ngôn ngữ, binary, dependency trực tiếp và dependency bắc cầu.

**Software Bill of Materials (SBOM)** là bản kê có cấu trúc về các thành phần trong một phần mềm hoặc artifact. Với container, SBOM mô tả thành phần được phát hiện trong image hoặc trong một phạm vi build cụ thể. Nó hỗ trợ kiểm kê, phát hiện lỗ hổng, rà soát giấy phép, đánh giá ảnh hưởng khi có sự cố và truy vết từ một package tới các image đang được triển khai.

SBOM chỉ hữu ích khi được gắn chính xác với artifact mà nó mô tả. Một file SBOM có tên giống image nhưng không có digest, platform, thời điểm tạo và thông tin công cụ có thể bị dùng nhầm cho một phiên bản khác. Tag image có thể thay đổi; vì vậy, cần liên kết SBOM với digest bất biến của image manifest hoặc image index và lưu metadata đủ để tái lập nguồn gốc.

## 1. SBOM giải quyết vấn đề gì?

Một image container có thể chứa nhiều thành phần được đóng gói qua nhiều bước:

- Base image và các package hệ điều hành như libc, openssl, curl hoặc ca-certificates.
- Package được cài bằng apt, apk, dnf hoặc package manager khác.
- Thư viện ứng dụng như Maven/Gradle dependencies, npm packages, Python wheels hoặc NuGet packages.
- Binary được biên dịch hoặc tải vào image.
- Runtime, agent, plugin, công cụ giám sát và tiện ích hỗ trợ.
- Thành phần được copy từ build stage sang final stage.
- Các thành phần do nhà cung cấp image hoặc đội phát triển thêm vào.

Nếu chỉ nhìn Dockerfile, ta không thể luôn xác định chính xác những gì có trong image cuối. Base image có thể thay đổi, dependency có thể được resolve theo thời điểm build, package manager có thể cài dependency bắc cầu, và binary có thể được copy từ một build stage khác. SBOM cung cấp inventory để trả lời câu hỏi “artifact này chứa những thành phần nào?”.

Các tình huống SBOM hỗ trợ:

| Tình huống | Câu hỏi cần trả lời |
| --- | --- |
| Lỗ hổng mới được công bố | Image nào chứa package và version bị ảnh hưởng? |
| Điều tra image production | Artifact đang chạy được build từ thành phần nào? |
| Nâng cấp base image | Package hệ điều hành nào thay đổi giữa hai bản? |
| Kiểm tra license | Thành phần nào có license hoặc nghĩa vụ phân phối cần rà soát? |
| Đánh giá dependency | Package nào là dependency trực tiếp, package nào là dependency bắc cầu? |
| Incident response | Các deployment nào đang dùng digest có thành phần bị xâm phạm? |
| Audit chuỗi cung ứng | Có thể chứng minh SBOM gắn với đúng image và pipeline build không? |

SBOM làm cho inventory có thể đọc và xử lý tự động. Nó không tự chứng minh image an toàn, không thay thế kiểm thử bảo mật và không bảo đảm mọi thành phần đều được phát hiện.

## 2. SBOM mô tả những thông tin nào?

Một SBOM tốt thường có hai nhóm dữ liệu: metadata của tài liệu và thông tin từng thành phần.

### Metadata của tài liệu

Metadata giúp nhận diện bản SBOM và phạm vi mà nó mô tả:

- Tên và phiên bản tài liệu SBOM.
- Chuẩn và phiên bản định dạng.
- Thời điểm tạo.
- Công cụ hoặc tổ chức tạo.
- Thành phần gốc (root component) hoặc artifact được mô tả.
- Image repository, tag tham khảo và digest.
- Platform/architecture nếu image đa kiến trúc.
- Build/source revision hoặc provenance reference nếu có.
- Phạm vi kiểm kê: final image, build environment, source project hay một tập file.

### Thông tin của component

Một component có thể chứa:

| Trường | Mục đích |
| --- | --- |
| Name | Tên package hoặc thành phần |
| Version | Phiên bản được phát hiện |
| Supplier/Publisher | Nhà cung cấp hoặc đơn vị phát hành nếu biết |
| Package URL (PURL) | Định danh package theo hệ sinh thái |
| CPE | Định danh sản phẩm theo Common Platform Enumeration nếu ánh xạ được |
| Hash/checksum | Dấu vân tay nội dung của package hoặc file |
| License | License khai báo hoặc được phát hiện |
| External references | Liên kết tới trang dự án, advisory, VCS hoặc tài liệu |
| Dependency relationships | Quan hệ phụ thuộc giữa các thành phần |
| Scope/type | Loại component như application, library, framework, OS package hoặc file |

Không phải mọi scanner đều tìm được đầy đủ mọi trường. Ví dụ, một binary tĩnh có thể được phát hiện theo file và hash nhưng không có package manager metadata, supplier hoặc license đáng tin cậy. SBOM cần thể hiện rõ phần dữ liệu không biết hoặc chưa xác định, thay vì tự suy diễn thành thông tin chắc chắn.

## 3. Định danh package: tên và version đôi khi chưa đủ

Tên package có thể trùng giữa các hệ sinh thái. Ví dụ commons-io trong Maven và package có tên tương tự trong một registry khác không nhất thiết là cùng component. Version cũng có thể dùng quy ước khác nhau giữa distro package và upstream project.

**Package URL (PURL)** cung cấp định danh có cấu trúc gồm loại hệ sinh thái, namespace, tên, version và có thể có qualifier/subpath.

Ví dụ minh họa:

~~~text
pkg:maven/org.apache.commons/commons-io@2.16.1
pkg:npm/%40example/parser@4.2.0
pkg:pypi/requests@2.32.3
pkg:deb/debian/openssl@3.0.14-1~deb12u1
pkg:apk/alpine/openssl@3.3.2-r0
~~~

PURL giúp công cụ quản lý package phân biệt component theo ecosystem. Khi truy vết, cần dùng cả loại package và version, không chỉ tìm một chuỗi tên.

CPE thường được dùng trong cơ sở dữ liệu lỗ hổng và công cụ quản lý tài sản. Việc ánh xạ package sang CPE đôi khi không chính xác hoặc không tồn tại, đặc biệt với package distro đã backport bản vá. Nên lưu PURL và các định danh khác khi có, đồng thời xem xét advisory chính thức của nhà phân phối.

### Version của distro có thể khác version upstream

Linux distribution có thể backport bản vá bảo mật vào package mà không đổi version upstream theo cách người dùng mong đợi. Ví dụ version package Debian có thể thêm revision hoặc suffix riêng. Một scanner chỉ so sánh chuỗi version upstream có thể báo sai trạng thái ảnh hưởng.

Khi đánh giá CVE, cần xem:

- Package ecosystem và distro.
- Version đầy đủ bao gồm release/revision.
- Advisory của nhà phân phối.
- Patch status và changelog.
- Cấu hình hoặc module bị ảnh hưởng.
- VEX statement nếu tổ chức có phát hành.

SBOM cung cấp danh tính và version để bắt đầu điều tra; nó không tự quyết định package có bị khai thác trong workload cụ thể hay không.

## 4. Hai định dạng phổ biến: SPDX và CycloneDX

SPDX và CycloneDX là hai chuẩn SBOM phổ biến. Cả hai đều hỗ trợ biểu diễn thành phần, metadata và quan hệ, nhưng có cấu trúc, thuật ngữ và hệ sinh thái công cụ khác nhau.

| Tiêu chí | SPDX | CycloneDX |
| --- | --- | --- |
| Định hướng | Chuẩn mô tả component, package, file và license; được dùng rộng trong compliance và supply chain | Chuẩn BOM cho software/hardware/service và use case bảo mật chuỗi cung ứng |
| Metadata | Document creation info, namespace, creators | BOM metadata, timestamp, tools, authors, component gốc |
| Thành phần | Packages, files, snippets và external references | Components, services, hashes, licenses, properties |
| Quan hệ | SPDX relationships giữa package/file/document | Dependency graph và bom-ref |
| License | License identifiers và expressions có cấu trúc | License objects và expression |
| Định dạng trao đổi | Tag-value, JSON, YAML, RDF/XML tùy phiên bản/tool | JSON và XML tùy phiên bản/tool |
| Use case | Inventory, license compliance, provenance và package/file traceability | Inventory, dependency graph, security analysis, VEX và supply-chain workflows |

Không có định dạng nào tự động bảo đảm SBOM đầy đủ. Chất lượng phụ thuộc dữ liệu nguồn, cách scanner phát hiện package, cấu hình build, phạm vi scan và cách pipeline liên kết tài liệu với artifact.

### Chọn định dạng theo hệ thống sử dụng

- Chọn SPDX khi tổ chức đã có quy trình license compliance hoặc hệ thống yêu cầu SPDX.
- Chọn CycloneDX khi pipeline và công cụ security đã hỗ trợ component/dependency graph, vulnerability analysis hoặc VEX theo CycloneDX.
- Nếu cần nhiều định dạng, tạo từ cùng một inventory có kiểm soát và lưu metadata để đối chiếu.
- Không chỉnh sửa thủ công một bản SBOM rồi tiếp tục coi nó là output nguyên bản của scanner; mọi biến đổi nên được ghi nhận.

## 5. SBOM cho source project, build và final image

Cần phân biệt SBOM của source project với SBOM của image cuối cùng.

| Phạm vi | Thành phần có thể bao gồm | Mục đích |
| --- | --- | --- |
| Source SBOM | Dependency khai báo trong manifest, lockfile, source package | Review dependency và license ở cấp mã nguồn |
| Build SBOM | Build tool, compiler, plugin, dependency build-time và toolchain | Truy vết môi trường tạo artifact |
| Final image SBOM | Package và file thực sự có trong image được phân phối | Kiểm kê artifact triển khai |
| Runtime inventory | Thành phần đang được nạp hoặc cài thêm trong lúc chạy | Bổ sung góc nhìn runtime khi ứng dụng tải plugin/dynamic module |

Ví dụ Dockerfile multi-stage:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
COPY pom.xml .
COPY src ./src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /src/target/orders.jar /app/orders.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/orders.jar"]
~~~

Final image không nhất thiết chứa Maven, compiler hoặc toàn bộ build dependencies. SBOM tạo từ source project có thể liệt kê nhiều dependency không được đóng gói vào final image; ngược lại, final image có thể chứa package hệ điều hành hoặc binary không xuất hiện trong lockfile của ứng dụng.

Đối với mục tiêu kiểm soát image production, cần tạo SBOM từ **final image artifact**. Có thể bổ sung source/build SBOM để truy vết toàn bộ chuỗi tạo artifact, nhưng phải ghi rõ phạm vi của từng tài liệu.

## 6. Layer và filesystem ảnh hưởng thế nào tới SBOM?

OCI image được tạo từ manifest/config và các filesystem layer. Khi container chạy, runtime trình bày filesystem đã hợp nhất. SBOM scanner thường kiểm tra filesystem cuối cùng và các metadata/package database có thể đọc được.

Một số điểm cần lưu ý:

- Package được cài trong layer trước và bị gỡ ở layer sau có thể không còn xuất hiện trong filesystem hợp nhất, nhưng bytes của layer cũ vẫn có thể nằm trong image blob.
- Package manager database có thể không phản ánh binary được copy thủ công hoặc thư viện được nhúng tĩnh.
- Một file có thể được thay thế bằng file khác mà tên package không đổi.
- Multi-stage build có thể chỉ copy binary cuối cùng; scanner cần phân tích binary đó để nhận diện thư viện nhúng.
- Layer cache và build context không đồng nghĩa với nội dung image cuối cùng.
- Image distroless hoặc scratch có thể không chứa package database, nên cần scanner hỗ trợ phân tích file/binary và nguồn build.

Do đó, cần biết scanner đang báo cáo inventory của merged filesystem, package database, file-level components hay một tổ hợp các nguồn. Không nên giả định SBOM liệt kê mọi byte trong mọi layer hoặc mọi thư viện đã được link tĩnh.

Với image nhạy cảm, nên lưu cả digest của manifest/index và thông tin platform. Nếu cần truy vết layer cụ thể, lưu thêm layer digests từ image manifest/config và kết quả phân tích tương ứng.

## 7. Liên kết SBOM với image bằng digest

Tag như orders-api:1.4 là tên tham chiếu có thể được cập nhật để trỏ tới nội dung khác. Digest là định danh nội dung dựa trên hash của manifest hoặc image index.

Ví dụ tham chiếu bất biến:

~~~text
registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

Khi tạo SBOM, nên ghi nhận tối thiểu:

- Registry/repository.
- Image manifest digest hoặc image index digest.
- Platform/architecture tương ứng.
- Tag tại thời điểm build như metadata tham khảo.
- Image config/layer digests nếu pipeline cần truy vết sâu.
- Source revision và build identifier.
- Thời điểm scan và phiên bản scanner.

Không chỉ đặt tên file orders-api-1.4.sbom.json. Nếu tag 1.4 được push lại, file đó có thể không còn mô tả artifact hiện tại. Nên đặt tên hoặc metadata theo digest để giảm nguy cơ gắn nhầm.

### Image đa kiến trúc

Một tag có thể trỏ tới OCI image index chứa nhiều manifest con, ví dụ linux/amd64 và linux/arm64. Các platform có thể khác package, binary, dependency hoặc version do build riêng.

Vì vậy:

1. Ghi nhận digest của index.
2. Ghi nhận digest manifest của từng platform.
3. Tạo hoặc lưu SBOM tương ứng cho từng platform.
4. Liên kết các SBOM platform với index/attestation cấp cao hơn.
5. Khi triển khai, xác định platform thực tế đang chạy.

Một SBOM của linux/amd64 không tự đại diện đầy đủ cho linux/arm64.

## 8. Tạo SBOM từ image bằng Syft

Syft là công cụ có thể phát hiện package và component từ image, filesystem hoặc source directory, sau đó xuất ra nhiều định dạng SBOM.

Ví dụ tạo SBOM CycloneDX từ image local:

~~~bash
syft registry.example.com/team/orders-api:1.4 \
  -o cyclonedx-json \
  > orders-api-1.4.cdx.json
~~~

Ví dụ xuất SPDX JSON:

~~~bash
syft registry.example.com/team/orders-api:1.4 \
  -o spdx-json \
  > orders-api-1.4.spdx.json
~~~

Với image đã được push, nên scan theo digest:

~~~bash
syft registry.example.com/team/orders-api@sha256:IMAGE_DIGEST \
  -o cyclonedx-json \
  > orders-api-IMAGE_DIGEST.cdx.json
~~~

Các chuỗi IMAGE_DIGEST là placeholder, cần thay bằng digest thực tế. Syft có thể đọc image từ registry hoặc Docker daemon tùy nguồn được chỉ định và cấu hình xác thực.

Có thể kiểm tra nhanh file đầu ra:

~~~bash
test -s orders-api-IMAGE_DIGEST.cdx.json
head -n 20 orders-api-IMAGE_DIGEST.cdx.json
~~~

Khi triển khai pipeline, cần pin phiên bản Syft, lưu log và kiểm tra exit code. Không nên dùng scanner mới nhất một cách không kiểm soát trong mỗi lần build nếu cần khả năng tái lập kết quả.

## 9. Tạo SBOM ngay trong quy trình build

BuildKit và Docker Buildx có thể tạo SBOM attestation trong quá trình build. Ví dụ:

~~~bash
docker buildx build \
  --sbom=true \
  --provenance=true \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/orders-api:1.4 \
  --push \
  .
~~~

Tùy phiên bản Buildx/BuildKit, registry và cấu hình builder, cách tạo, lưu và truy xuất attestation có thể khác nhau. Hãy xác nhận registry giữ lại attestation manifests/referrers và công cụ triển khai có thể đọc chúng.

Build-time SBOM có ưu điểm gắn với quá trình tạo image và có thể được phát hành cùng provenance. Tuy nhiên, vẫn cần kiểm tra phạm vi scanner và từng platform, nhất là với binary được copy, package cài qua script hoặc dependency nhúng tĩnh.

Một pipeline có thể kết hợp:

1. Build image từ source revision đã xác định.
2. Tạo SBOM cho final image.
3. Tạo provenance/attestation ghi nhận builder và build inputs.
4. Scan image và SBOM.
5. Áp dụng policy cho vulnerability/license.
6. Ký image và/hoặc ký attestation.
7. Push artifact cùng metadata.
8. Triển khai theo digest đã được phê duyệt.

SBOM, provenance và chữ ký có vai trò khác nhau: SBOM mô tả thành phần; provenance mô tả cách artifact được tạo; chữ ký giúp xác minh nguồn phát hành và tính toàn vẹn của đối tượng được ký.

## 10. Ví dụ pipeline CI tạo và lưu SBOM

Một pipeline đơn giản có thể thực hiện build, scan và lưu artifact:

~~~bash
set -euo pipefail

IMAGE="registry.example.com/team/orders-api:$GIT_COMMIT"
docker buildx build \
  --tag "$IMAGE" \
  --push \
  .

DIGEST_REF="registry.example.com/team/orders-api@$IMAGE_DIGEST"

syft "$DIGEST_REF" \
  -o cyclonedx-json \
  > sbom.cdx.json

test -s sbom.cdx.json

grype "$DIGEST_REF" \
  --fail-on high

sha256sum sbom.cdx.json > sbom.cdx.json.sha256
~~~

Đây là skeleton minh họa. Pipeline thực tế phải lấy IMAGE_DIGEST từ output/push metadata của Buildx hoặc registry, không tự ghép một giá trị chưa xác minh. Nếu scan theo tag trước khi lấy digest, cần xác nhận tag vẫn trỏ tới đúng artifact vừa build.

Nên lưu cùng build record:

~~~text
image=registry.example.com/team/orders-api
tag=commit-abc123
image_digest=sha256:<digest>
platform=linux/amd64
source_revision=abc123
builder=buildkit
sbom_format=CycloneDX JSON
sbom_tool=Syft <version>
sbom_sha256=<checksum>
scan_time=<timestamp>
~~~

Các trường trong ví dụ là metadata minh họa. Hệ thống phát hành cần lấy giá trị thực từ pipeline, registry và scanner.

## 11. SBOM attestation và chữ ký

Một SBOM lưu dưới dạng file rời có thể bị tách khỏi image hoặc bị thay thế. Để tăng độ tin cậy, có thể phát hành SBOM như một attestation liên kết với digest của image và ký attestation.

Một attestation nên cho phép người nhận kiểm tra:

- Subject digest: artifact nào được mô tả.
- Predicate type: nội dung attestation là SBOM theo chuẩn nào.
- Generator/tool identity.
- Thời điểm và build context.
- Chữ ký và danh tính issuer/workload identity.
- Quan hệ tới source revision và provenance nếu có.

Với hệ sinh thái Sigstore/cosign, tổ chức có thể ký artifact hoặc phát hành attestation theo policy. Cú pháp và loại predicate phụ thuộc công cụ, phiên bản và chuẩn mà hệ thống tiêu thụ hỗ trợ. Điều quan trọng là verifier phải kiểm tra subject digest và identity được phép phát hành.

Không nên coi chữ ký hợp lệ là bằng chứng SBOM chính xác tuyệt đối. Chữ ký chứng minh dữ liệu attestation không bị thay đổi kể từ khi ký và gắn với signer được xác minh; chất lượng inventory vẫn phụ thuộc quá trình tạo SBOM.

## 12. Đọc và sử dụng SBOM trong điều tra lỗ hổng

Khi một CVE mới được công bố, quy trình truy vết có thể bắt đầu từ package bị ảnh hưởng:

1. Xác định package name, ecosystem, version và advisory.
2. Tìm PURL/CPE hoặc định danh package phù hợp.
3. Tra cứu SBOM trong kho artifact.
4. Xác định image digest và platform chứa component.
5. Tra cứu deployment inventory để biết host/cluster nào đang chạy digest đó.
6. Đối chiếu version với advisory của vendor và VEX.
7. Quyết định rebuild, upgrade, mitigate hoặc chấp nhận rủi ro có thời hạn.
8. Xác minh digest mới đã được triển khai và digest cũ đã được thay thế.

Ví dụ truy vấn logic:

~~~sql
SELECT image_digest, repository, platform, environment
FROM deployed_images
JOIN sbom_components USING (image_digest)
WHERE purl = 'pkg:deb/debian/openssl@3.0.14-1~deb12u1';
~~~

Đây là SQL minh họa cho một kho dữ liệu inventory do tổ chức xây dựng. Cấu trúc thực tế có thể khác nhau; cần lưu mapping từ digest tới component và deployment.

SBOM không tự cho biết image đang chạy ở đâu. Cần kết hợp với inventory từ registry, orchestrator, deployment controller hoặc hệ thống asset management.

## 13. SBOM và vulnerability scanning là hai việc liên quan nhưng khác nhau

SBOM là inventory. Vulnerability scanner đối chiếu component/version với advisory và cơ sở dữ liệu lỗ hổng để phát hiện khả năng bị ảnh hưởng.

| Công việc | Đầu vào | Kết quả |
| --- | --- | --- |
| SBOM generation | Image/source/filesystem | Danh sách component và quan hệ |
| Vulnerability scan | SBOM hoặc image + vulnerability database | Các finding có thể bị ảnh hưởng |
| VEX assessment | Finding, configuration và trạng thái sản phẩm | Kết luận affected/not affected/fixed/under investigation |
| Policy evaluation | Findings, severity, exploitability, exception | Quyết định pass/fail hoặc yêu cầu xử lý |
| Deployment inventory | Image digest và runtime/orchestrator data | Nơi artifact đang được sử dụng |

Một component có CVE không đồng nghĩa ứng dụng chắc chắn khai thác được lỗ hổng đó. Có thể package không được gọi, feature bị tắt, bản distro đã backport patch hoặc cấu hình không thuộc điều kiện bị ảnh hưởng. Ngược lại, scanner có thể bỏ sót binary không có metadata package.

Cần xem advisory của nhà cung cấp, phiên bản thực tế, cách sử dụng component, khả năng khai thác và VEX trước khi đưa ra quyết định.

## 14. VEX bổ sung ngữ cảnh cho SBOM

Vulnerability Exploitability eXchange (VEX) cung cấp thông tin về trạng thái ảnh hưởng của một sản phẩm đối với một vulnerability cụ thể. VEX có thể giúp giải thích vì sao một CVE được phát hiện nhưng không ảnh hưởng tới artifact trong điều kiện đã đánh giá.

Các trạng thái thường gặp trong mô hình VEX gồm:

- **affected:** sản phẩm bị ảnh hưởng.
- **not_affected:** sản phẩm không bị ảnh hưởng theo lý do được nêu.
- **fixed:** đã có bản sửa trong phiên bản hoặc artifact được xác định.
- **under_investigation:** chưa đủ thông tin để kết luận.

Một VEX statement cần gắn với sản phẩm/component và vulnerability rõ ràng, có lý do, nguồn bằng chứng và thời điểm. Không dùng not_affected chỉ để làm sạch dashboard; phải có căn cứ kỹ thuật và người chịu trách nhiệm phê duyệt.

SBOM trả lời “có component nào?”, VEX bổ sung “component/sản phẩm có bị vulnerability này ảnh hưởng trong phạm vi đã đánh giá không?”. Cả hai cần được quản lý phiên bản và liên kết với đúng digest.

## 15. License compliance và quyền phân phối

SBOM cũng hỗ trợ rà soát license. Component có thể mang license khai báo, license expression hoặc thông tin license chưa xác định. Tổ chức cần đánh giá nghĩa vụ phân phối, notice, source offer hoặc điều kiện tương thích theo chính sách pháp lý của mình.

Không nên suy luận license chỉ từ tên package. Có thể có:

- Nhiều license áp dụng cho cùng component.
- License của source khác license của binary phân phối.
- File vendored có license riêng.
- Dependency bắc cầu có nghĩa vụ khác dependency trực tiếp.
- Metadata thiếu hoặc license expression không đầy đủ.

SBOM hỗ trợ tìm thành phần cần review; kết luận pháp lý cần quy trình compliance và chuyên gia phù hợp.

## 16. Đánh giá độ đầy đủ và giới hạn của SBOM

Không có scanner nào phát hiện hoàn hảo mọi component trong mọi loại image. Cần đánh giá SBOM theo phạm vi và phương pháp tạo.

### Những gì có thể bị bỏ sót

- Binary được biên dịch tĩnh và không chứa metadata dễ nhận diện.
- Thư viện được copy thủ công không có package database.
- Dependency được tải ở runtime sau khi image khởi chạy.
- Plugin hoặc module được người dùng cài thêm vào volume.
- Package manager database đã bị xóa trong quá trình tối giản image.
- Thành phần bị đổi tên hoặc vendor source.
- File được tạo bởi build script mà scanner không nhận dạng.
- Thành phần nằm trong init container, sidecar hoặc image phụ khác.

### Những gì có thể bị nhận diện sai

- Package distro có version khác upstream.
- File metadata còn sót lại sau khi package bị thay thế.
- Component được phát hiện từ file nhưng không còn được ứng dụng sử dụng.
- CPE mapping quá rộng hoặc sai sản phẩm.
- Dependency tree được suy ra từ lockfile nhưng không phản ánh binary cuối.
- Một thư viện được copy nhiều lần hoặc có nhiều version trong filesystem.

### Cách cải thiện độ tin cậy

1. Scan final image theo digest.
2. Dùng scanner phù hợp với hệ sinh thái package.
3. Kết hợp package database, manifest/lockfile và file/binary analysis.
4. Tạo SBOM riêng cho từng platform.
5. Ghi nhận tool/version, timestamp và scan scope.
6. So sánh với SBOM từ build pipeline hoặc source.
7. Kiểm tra các thành phần không định danh được.
8. Định kỳ đánh giá coverage trên một tập image mẫu.
9. Ghi nhận ngoại lệ và giới hạn trong metadata hoặc tài liệu đi kèm.
10. Rebuild SBOM khi artifact thay đổi; không tái sử dụng SBOM của digest cũ.

SBOM “đầy đủ” luôn phải được hiểu trong phạm vi và phương pháp đã công bố. Một báo cáo không có component không đồng nghĩa image không chứa phần mềm.

## 17. Quản lý SBOM theo vòng đời image

SBOM nên được lưu cùng hồ sơ phát hành, không chỉ tạo một lần rồi bỏ quên.

| Giai đoạn | Hoạt động |
| --- | --- |
| Build | Tạo SBOM từ final image và ghi source/build metadata |
| Verify | Kiểm tra format, digest, platform và tính đầy đủ |
| Scan | Đối chiếu vulnerability và license policy |
| Sign/attest | Liên kết SBOM với subject digest và xác minh signer |
| Publish | Lưu SBOM/attestation ở registry hoặc artifact store |
| Deploy | Triển khai theo digest đã phê duyệt và ghi deployment inventory |
| Monitor | Theo dõi CVE mới và truy vấn các digest có component bị ảnh hưởng |
| Rebuild | Tạo image mới, SBOM mới và đánh giá chênh lệch |
| Retire | Ghi nhận image cũ không còn triển khai, giữ artifact theo retention policy |

Nếu image được rebuild từ cùng source revision nhưng base image hoặc package repository đã thay đổi, digest có thể khác và SBOM cũng có thể khác. Mỗi artifact mới cần SBOM riêng.

## 18. So sánh SBOM giữa hai phiên bản image

So sánh SBOM giúp nhận diện package được thêm, xóa hoặc nâng cấp. Có thể dùng công cụ hỗ trợ diff hoặc chuẩn hóa component theo PURL/version.

Một bảng thay đổi có thể có dạng:

| Component | Image cũ | Image mới | Thay đổi |
| --- | --- | --- | --- |
| openssl | 3.0.13 | 3.0.14 | Nâng cấp |
| libcurl | 8.5.0 | 8.6.0 | Nâng cấp |
| zlib | 1.2.13 | 1.2.13 | Không đổi |
| package-debug | 1.0 | — | Đã loại bỏ |
| ca-certificates | — | 2024.x | Được thêm |

Bảng chỉ minh họa. Cần chuẩn hóa package identity, distro release và PURL trước khi kết luận hai component là cùng một package. Không chỉ so sánh tên hoặc version dạng chuỗi.

Khi review thay đổi:

- Xác định package nào mới được thêm và lý do.
- Kiểm tra version có nằm trong policy cho phép không.
- Rà soát license của component mới.
- Kiểm tra package bị xóa có làm mất runtime dependency không.
- Xác minh digest của image mới và SBOM mới khớp nhau.
- Lưu kết quả review trong release record.

## 19. Lưu trữ và truy vấn SBOM tập trung

Ở quy mô nhiều service, lưu SBOM rời rạc trên máy developer sẽ khó truy vấn. Nên có kho inventory tập trung với khóa tra cứu rõ ràng.

Các trường hữu ích:

| Nhóm | Trường gợi ý |
| --- | --- |
| Artifact | Repository, tag, manifest digest, index digest |
| Platform | OS, architecture, variant |
| Build | Source revision, builder, pipeline run, build timestamp |
| SBOM | Format, spec version, scanner/version, SBOM checksum |
| Component | PURL, CPE, name, version, supplier, license |
| Deployment | Cluster, namespace, workload, environment, deployed digest |
| Security | CVE/advisory, severity, VEX status, exception owner |
| Lifecycle | Created, scanned, deployed, retired timestamps |

Khi có advisory mới, hệ thống có thể truy vấn component rồi join với deployment inventory để xác định nơi cần xử lý. Cần cập nhật deployment inventory thường xuyên vì registry có thể chứa image đã cũ hoặc không còn chạy.

SBOM có thể tiết lộ tên package nội bộ, version, cấu trúc sản phẩm và dependency. Bảo vệ kho SBOM theo chính sách dữ liệu của tổ chức; giới hạn truy cập và tránh công khai metadata nhạy cảm ngoài nhu cầu.

## 20. Ví dụ quy trình truy vết từ CVE tới container đang chạy

Giả sử một advisory thông báo package lib-example ở một dải version có lỗ hổng.

Quy trình:

1. Lấy định danh package chính xác, ví dụ PURL và distro package name.
2. Truy vấn SBOM repository để tìm các image digest có component tương ứng.
3. Lọc theo version và platform.
4. Đối chiếu advisory của upstream/distro và VEX.
5. Tra deployment inventory để tìm container/pod đang dùng các digest đó.
6. Phân loại mức độ ưu tiên theo severity, exploitability, exposure và business criticality.
7. Tạo bản image mới đã vá hoặc áp dụng mitigation được vendor hỗ trợ.
8. Tạo SBOM mới, scan và ký/attest lại.
9. Triển khai theo digest mới.
10. Xác nhận deployment cũ không còn chạy và lưu bằng chứng xử lý.

~~~mermaid
flowchart TD
    A[Security advisory / CVE] --> B[Định danh package: PURL, version, ecosystem]
    B --> C[Truy vấn SBOM inventory]
    C --> D[Danh sách image digest bị ảnh hưởng]
    D --> E[Đối chiếu VEX và advisory vendor]
    E --> F[Tra deployment inventory]
    F --> G[Ưu tiên remediation]
    G --> H[Rebuild image đã vá]
    H --> I[Tạo SBOM và scan lại]
    I --> J[Verify digest, signature và deploy]
    J --> K[Xác nhận image cũ đã được thay thế]
~~~

Nếu package được phát hiện trong image nhưng advisory xác nhận bản distro đã backport patch, cần lưu căn cứ đánh giá thay vì chỉ bỏ qua finding. Nếu chưa rõ trạng thái, giữ under_investigation và tiếp tục xác minh.

## 21. Checklist đánh giá SBOM trước khi phát hành

| Hạng mục | Câu hỏi cần xác nhận |
| --- | --- |
| Scope | SBOM mô tả source, build hay final image? |
| Artifact identity | Có manifest/index digest chính xác không? |
| Platform | Có SBOM cho từng platform của image đa kiến trúc không? |
| Format | Dùng SPDX hoặc CycloneDX version nào? |
| Components | Có OS packages, language packages và binary được phát hiện không? |
| Identity | Có PURL, version, supplier và hash khi có thể không? |
| Relationships | Có dependency relationships hoặc file/package relationships không? |
| Licenses | License có được phát hiện và đánh dấu unknown khi thiếu không? |
| Tooling | Có ghi scanner, version và thời điểm tạo không? |
| Completeness | Có nêu giới hạn scanner và thành phần không định danh được không? |
| Provenance | Có source revision, builder và build record để đối chiếu không? |
| Integrity | SBOM có checksum/chữ ký/attestation gắn với đúng digest không? |
| Vulnerabilities | Có scan và đối chiếu advisory/VEX theo policy không? |
| Storage | SBOM có được lưu trong artifact repository/inventory không? |
| Deployment | Có biết digest đó đang chạy ở môi trường nào không? |
| Lifecycle | Khi rebuild image, SBOM cũ có được giữ lịch sử và SBOM mới được tạo không? |

## Những ngộ nhận thường gặp

**“Có SBOM nghĩa là image an toàn.”** SBOM là inventory, không phải chứng nhận an toàn. Image vẫn có thể chứa lỗ hổng, mã độc, cấu hình yếu hoặc thành phần chưa được phát hiện.

**“Dockerfile là đủ để biết image chứa gì.”** Base image, dependency bắc cầu, package hệ điều hành và binary copy từ build stage có thể không được thể hiện đầy đủ trong Dockerfile.

**“SBOM của source project chính là SBOM của final image.”** Source/build dependency và thành phần được đóng gói có thể khác nhau. Cần scan final image nếu mục tiêu là kiểm kê artifact triển khai.

**“Tên tag đủ để liên kết SBOM.”** Tag có thể được cập nhật. Dùng digest và platform để liên kết chính xác.

**“Một SBOM dùng được cho mọi kiến trúc.”** Image đa kiến trúc có thể có manifest và package khác nhau. Cần nhận diện từng platform.

**“Không tìm thấy package trong SBOM nghĩa là image không chứa nó.”** Scanner có thể bỏ sót binary tĩnh, package không có metadata hoặc thành phần được tải lúc runtime.

**“Version lớn hơn luôn có nghĩa đã vá.”** Distro có thể backport patch và version scheme khác upstream. Kiểm tra advisory và release metadata của vendor.

**“Chữ ký hợp lệ chứng minh SBOM đầy đủ.”** Chữ ký xác minh nguồn phát hành và tính toàn vẹn của tài liệu; độ đầy đủ phụ thuộc cách tạo và phạm vi scan.

**“SBOM thay thế vulnerability scan và provenance.”** SBOM mô tả thành phần; scanner đánh giá lỗ hổng; provenance mô tả cách artifact được tạo. Chúng bổ sung cho nhau.

## Kết luận

SBOM tạo inventory có cấu trúc để biết image container chứa những package, thư viện, binary và quan hệ phụ thuộc nào. SPDX và CycloneDX cung cấp định dạng trao đổi phổ biến; PURL, CPE, version và hash giúp định danh component; digest và platform giúp gắn SBOM với đúng artifact được phân phối.

Để truy vết đáng tin cậy, hãy tạo SBOM từ final image, ghi nhận phạm vi scan và công cụ, tạo riêng theo platform, liên kết với image digest, lưu cùng provenance/attestation và đưa vào kho inventory tập trung. Khi có CVE hoặc yêu cầu license, truy vấn từ component tới image digest rồi tới deployment đang chạy, đối chiếu advisory/VEX và xác minh remediation. SBOM là một phần của chuỗi bằng chứng phát hành; giá trị của nó phụ thuộc vào độ chính xác, khả năng liên kết artifact và việc cập nhật xuyên suốt vòng đời image.

# Quét dependency, image và kiểm soát nguồn gốc artifact trong CI/CD và GitOps

## 1. Bối cảnh: artifact an toàn không chỉ là một image chạy được

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ phân quyền, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và giám sát. Khi ứng dụng chuyển sang triển khai tự động trên **Container Service for Kubernetes (ACK)**, pipeline không chỉ cần chạy test và tạo image. Nhóm còn cần trả lời:

- Ứng dụng đang dùng **thư viện trực tiếp và bắc cầu** nào? Những phiên bản nào có lỗ hổng đã biết?
- Image đưa lên registry chứa **OS package**, runtime hoặc binary có lỗ hổng không?
- Artifact được tạo từ **commit, workflow, builder** nào và có bị thay thế sau khi kiểm thử không?
- Image mà GitOps chuẩn bị triển khai có đúng image đã qua kiểm tra và phê duyệt không?
- Ai có quyền thay đổi workflow, ký artifact, cập nhật image trong môi trường production?

**Software supply chain security** là bảo vệ chuỗi từ mã nguồn, dependency, bước build, artifact, container registry đến triển khai. Ba trụ cột của bài học:

1. **Software Composition Analysis (SCA):** quét dependency, đối chiếu lỗ hổng và xác định bản cập nhật phù hợp.
2. **Image scanning và hardening:** quét image đã đóng gói, giảm bề mặt tấn công, đưa artifact vào registry theo định danh bất biến.
3. **Provenance và integrity:** lưu bằng chứng artifact được tạo từ nguồn nào, ký/kiểm tra image và chỉ cho phép triển khai đúng artifact đã được chấp nhận.

Nội dung thuộc chương **CI/CD và GitOps**, sử dụng bối cảnh: ứng dụng Java Spring Boot đóng gói thành OCI image, đẩy lên **Alibaba Cloud Container Registry (ACR)**, triển khai trên ACK qua Argo CD hoặc bộ điều khiển GitOps tương đương. Các tính năng quét image, ký artifact, provenance, admission và log của sản phẩm Alibaba Cloud phụ thuộc phiên bản/gói/region; không mặc định được bật chỉ vì đã tạo registry hoặc cluster.

## 2. Sơ đồ chuỗi cung ứng phần mềm cần kiểm soát

~~~mermaid
flowchart LR
    A["Git repository\nsource + lockfile"] --> B["CI trusted runner\nlint + test + SCA"]
    B --> C["Build OCI image"]
    C --> D["Quét image + tạo SBOM"]
    D --> E{"Quality/security gate"}
    E -->|Pass| F["Push image vào ACR"]
    E -->|Fail| X["Dừng / xử lý ngoại lệ"]
    F --> G["Image digest + chữ ký\n+ provenance/attestation"]
    G --> H["PR cập nhật GitOps\nimage@sha256:..."]
    H --> I["Review và chính sách"]
    I --> J["GitOps controller"]
    J --> K{"Admission\nverify policy"}
    K -->|Pass| L["ACK workload"]
    K -->|Fail| Z["Từ chối triển khai"]
    L -.-> O["Audit, metric, log và cảnh báo"]
~~~

Sơ đồ mô tả **luồng chính sách mục tiêu**. Trong thực tế, vị trí tạo SBOM/ký artifact có thể khác: ví dụ scanner được tích hợp trong ACR hoặc dịch vụ chuyên biệt của tổ chức. Điều không được thay đổi là mối liên hệ có thể kiểm chứng giữa **source revision → kết quả build/scan → image digest → quyết định deploy**.

### 2.1. Nhận diện các rủi ro theo giai đoạn

| Giai đoạn | Rủi ro | Biện pháp |
| --- | --- | --- |
| Source | Commit không được review, workflow CI bị sửa độc hại | Branch protection, review, CODEOWNERS, phân quyền |
| Dependencies | Gói bị chiếm quyền, typosquatting, lỗ hổng transitives | Lockfile, SCA, pin version, nguồn package tin cậy |
| Build | Runner bị chiếm quyền, secret bị lộ, tải script không kiểm soát | Runner isolation, danh tính tạm thời, hạn chế network/secret |
| Artifact | Image có lỗ hổng hoặc bị thay nội dung sau scan | Quét image cuối, digest bất biến, ký/chứng thực |
| Registry | Tag bị ghi đè, quyền push/delete quá rộng | ACL/RAM tối thiểu, retention, audit, digest |
| GitOps | Manifest tham chiếu tag mới trôi theo thời gian | Deploy theo digest, review PR, kiểm tra provenance |
| Cluster | Người khác deploy thẳng image chưa được duyệt | Admission policy, RBAC, audit và kiểm soát ngoại lệ |

**Không một scanner nào phát hiện hết**: SCA thường so khớp các lỗ hổng đã được ghi nhận; quét image cũng không bảo đảm ứng dụng an toàn về authentication, authorization, xử lý dữ liệu hoặc logic nghiệp vụ. Cần phối hợp review mã, kiểm thử bảo mật và runtime controls.

## 3. Chuẩn hóa đầu vào để kết quả quét có ý nghĩa

Một pipeline không thể tái lập nếu hai lần build cùng commit nhưng lấy dependency khác nhau. Trước khi cấu hình scanner:

1. **Xác định phiên bản nguồn:** commit SHA và branch/tag đã review.
2. **Cố định dependency hợp lý:** dùng lockfile hoặc cơ chế dependency management có thể truy xuất phiên bản. Với Maven/Gradle, kiểm soát BOM, plugin, repository và lock khi phù hợp; với npm dùng package-lock.json cùng npm ci; với Python dùng tệp lock do công cụ quản lý sinh ra.
3. **Cố định builder:** version JDK, Maven/Gradle, Node, scanner, Dockerfile, runner image và các action/plugin CI.
4. **Cố định base image:** ưu tiên digest thay vì chỉ dựa vào tag; thực hiện vòng cập nhật digest có kiểm thử.
5. **Tách môi trường build khỏi production:** runner dùng danh tính riêng; deployment có quyền giới hạn, có cổng phê duyệt.
6. **Lưu metadata:** repository, commit, build ID, builder identity, thời điểm, artifact digest, nguồn SBOM, phiên bản scanner và kết quả gate.

### 3.1. Direct và transitive dependencies

Ví dụ ứng dụng khai báo dependency A, nhưng A kéo B và B kéo C. Nếu C có CVE, chỉ xem các package khai báo trực tiếp sẽ bỏ sót nguy cơ. SCA cần phân tích **dependency graph** và độ sâu có thể nhận diện, đồng thời xem khác biệt giữa dependency dùng lúc **build/test** và dependency nằm trong runtime artifact.

Trong Java, plugin build, annotation processor và package manager cũng là thành phần của chuỗi cung ứng. SCA có thể kiểm tra dependency ứng dụng tốt nhưng không hiểu mọi binary được tải ngoài hệ quản lý gói hoặc mọi script custom; cần inventory các bước tải bổ sung.

### 3.2. Kiểm soát nguồn package và checksum

- Chỉ dùng repository/mirror được phê duyệt, tránh cấu hình proxy nhầm dẫn tới **dependency confusion** giữa package nội bộ và công khai.
- Không chạy script tải qua mạng rồi thực thi ngay nếu chưa kiểm soát nguồn và integrity.
- Kiểm tra checksum/signature của toolchain theo quy trình tổ chức; ký release không thay thế việc tin cậy người ký.
- Dùng cache CI có phạm vi và khóa phù hợp. Cache bị nhiễm độc có thể làm kết quả build khác giữa các runner.
- Khóa phiên bản các action CI bên thứ ba bằng commit SHA hoặc cơ chế pin được nền tảng hỗ trợ; review quyền và nguồn gốc trước khi nâng cấp.

## 4. Quét dependency bằng SCA

### 4.1. SCA cung cấp thông tin gì?

SCA thường đối chiếu tên/version package với cơ sở dữ liệu lỗ hổng. Một phát hiện hữu ích cần ít nhất:

| Trường | Vai trò |
| --- | --- |
| Package và version | Xác định thành phần |
| Nguồn dependency | Direct hay transitive, nằm trong runtime hay chỉ build |
| CVE/GHSA/OSV identifier | Liên kết bản ghi lỗ hổng |
| Severity/CVSS và nguồn đánh giá | Sàng lọc ưu tiên, không tự thay thế phân tích rủi ro |
| Version đã được sửa nếu có | Lập kế hoạch nâng cấp |
| Nơi sử dụng và khả năng khai thác | Đánh giá ảnh hưởng thực tế |
| Bằng chứng ngoại lệ | Ai phê duyệt, hạn dùng và biện pháp giảm thiểu |

**CVSS cao không đồng nghĩa mọi ứng dụng đều có thể bị khai thác.** Cần xét package có nằm trong runtime, đường gọi tới chức năng lỗi, bối cảnh cấu hình, phơi nhiễm Internet, dữ liệu xử lý và các tín hiệu ưu tiên khác như thông tin khai thác thực tế. Ngược lại, không được tự đánh dấu “không ảnh hưởng” chỉ vì scanner không chứng minh được reachability.

### 4.2. Ví dụ quy trình quét source repository

Ví dụ giả định với dự án Spring Boot Maven:

~~~bash
# Chạy trong repository, ở môi trường CI đã pin toolchain.
mvn -B -DskipTests package

# Trivy có thể rà lỗ hổng từ các manifest/lockfile mà nó hỗ trợ.
trivy fs --scanners vuln --severity HIGH,CRITICAL --exit-code 1 .
~~~

Đây là **lớp kiểm tra ban đầu**. Quét từ file hệ thống phụ thuộc khả năng nhận diện format và phiên bản Trivy; không bảo đảm phát hiện toàn bộ dependency trong JAR bị làm mờ hoặc được đóng gói đặc thù. Để nâng độ tin cậy, kết hợp SCA của hệ sinh thái Java, chẳng hạn OWASP Dependency-Check hoặc các công cụ khác được tổ chức chuẩn hóa.

Ví dụ lệnh Maven plugin khi đã thiết lập plugin/version tương thích trong dự án:

~~~bash
mvn -B org.owasp:dependency-check-maven:check
~~~

Plugin và cơ sở dữ liệu CVE có thể cần cấu hình API key/cache và ngưỡng fail riêng; trong CI nên pin version plugin, kiểm soát việc cập nhật feed và giữ báo cáo. Không xem bản ghi advisory mới xuất hiện là bằng chứng bản build đã thay đổi: **dữ liệu lỗ hổng có thể thay đổi theo thời gian**.

### 4.3. Chính sách gate cho SCA

Một mẫu chính sách minh họa:

| Phát hiện | Hành động |
| --- | --- |
| Critical trên dependency runtime, có fix và có khả năng ảnh hưởng | Block release; nâng version hoặc dùng ngoại lệ được phê duyệt đặc biệt |
| High trên dependency runtime | Yêu cầu đánh giá, fix theo SLA; block khi chính sách áp dụng |
| CVE trên dependency chỉ dùng trong test | Ghi nhận, xét đường rủi ro của runner, ưu tiên khác runtime |
| Advisory không khớp version/package thực tế | Đối chiếu package URL, CPE, upstream; ghi rõ false positive |
| Không có version sửa | Xem khả năng giảm thiểu, thay package, cô lập chức năng; exception có hạn |
| Database scanner lỗi/thất bại tải dữ liệu | Báo trạng thái scan không đáng tin, không xuất bản như đã pass |

Ngưỡng này là **ví dụ vận hành**, cần định nghĩa riêng theo rủi ro của sản phẩm. Đừng tự động bỏ qua toàn bộ High/Critical để pipeline màu xanh.

### 4.4. Quy trình xử lý CVE

1. Xác định package thực tế và chuỗi phụ thuộc đưa nó vào.
2. Kiểm tra có fix và cách nâng tương thích với code.
3. Đánh giá khả năng ảnh hưởng môi trường runtime và dữ liệu.
4. Chạy unit/integration/regression tests với phiên bản cập nhật.
5. Tạo artifact mới, quét lại SCA và image, không tái sử dụng chữ ký của image cũ.
6. Nếu cần ngoại lệ, lưu ticket, owner, lý do, biện pháp bù trừ, ngày hết hạn.

## 5. SBOM: bảng thành phần phần mềm cho artifact

**Software Bill of Materials (SBOM)** mô tả các thành phần cấu thành phần mềm và quan hệ của chúng. Hai định dạng phổ biến là **CycloneDX** và **SPDX**. SBOM hỗ trợ trả lời “có dùng package X phiên bản Y không?” sau khi một CVE mới được công bố, kể cả khi bản build đã phát hành nhiều tháng.

SBOM hữu ích khi chứa:

- Tên package, version, package URL/purl hoặc định danh tương đương.
- Quan hệ direct/transitive, package của OS, ứng dụng và runtime nếu được công cụ phát hiện.
- Định danh artifact (đặc biệt **OCI digest**) và phiên bản công cụ tạo.
- Metadata của tổ chức/hệ thống tạo SBOM và thời điểm.
- Chữ ký hoặc cơ chế integrity khi SBOM được lưu và truyền qua các hệ thống.

### 5.1. Tạo SBOM từ image

Ví dụ dùng **Syft**:

~~~bash
IMAGE="registry.example.invalid/team/shop-api:dev-test"
syft "$IMAGE" -o cyclonedx-json=sbom.cdx.json
~~~

Ví dụ **registry.example.invalid** chỉ là placeholder; thay bằng đường dẫn registry ACR thật và image đã build. File **sbom.cdx.json** là artifact CI cần lưu đúng phạm vi quyền, có retention và gắn với digest image tương ứng.

Quét **source SBOM** và **image SBOM** có thể cho kết quả khác: image cuối có thể bỏ dependency build nhưng thêm OS packages và JRE; cả hai cách nhìn đều có giá trị. SBOM là **danh sách thành phần**, không phải bằng chứng code không có lỗ hổng hoặc bằng chứng image được tạo từ commit hợp lệ.

### 5.2. Gắn SBOM vào digest, không chỉ tag

Một tag như **shop-api:latest** có thể trỏ đến image khác ở thời điểm sau. Khi xuất SBOM, cần ghi:

~~~text
repository: registry.example.invalid/team/shop-api
source_commit: <git-commit-sha>
image_digest: sha256:<64-hex-characters>
sbom_format: CycloneDX JSON
scanner_version: <pinned-version>
build_id: <trusted-ci-run-id>
~~~

Metadata này là **mẫu**; placeholder phải được thay trước khi sử dụng. Để bảo đảm tính toàn vẹn, lưu SBOM vào artifact store có kiểm soát và/hoặc tạo attestation gắn với image digest, rồi xác minh chữ ký của attestation. Không coi JSON tự khai báo là provenance đáng tin nếu builder hoặc kênh ghi file có thể bị chỉnh sửa.

### 5.3. SBOM khác báo cáo lỗ hổng

| SBOM | Báo cáo scanner |
| --- | --- |
| Thành phần và phiên bản hiện diện | Thành phần bị khớp với advisory đã biết |
| Có thể lưu để đối chiếu CVE sau này | Kết quả phụ thuộc database tại thời điểm quét |
| Phục vụ inventory, truy vết release | Phục vụ xử lý CVE và release gate |
| Không tự đánh giá khai thác | Có severity nhưng cần thêm phân tích reachability |

Nên lưu cả SBOM và báo cáo scan cùng **artifact digest**, commit và build ID để tránh việc báo cáo của phiên bản này bị dùng cho phiên bản khác.

## 6. Build và quét container image

### 6.1. Hai tầng rủi ro trong image

Một image Java thường gồm:

1. **Base image:** Linux packages, TLS libraries, JRE/JDK và cấu hình runtime.
2. **Application layer:** JAR, dependency, cấu hình, thư viện native và các file do Dockerfile thêm vào.

Quét dependency trước build giúp phát hiện vấn đề trong source graph; **quét image cuối** mới phản ánh nhiều thành phần thực sự được đóng gói. Trivy, Grype hoặc scanner tương đương có thể phát hiện OS packages và dependencies được hỗ trợ, nhưng mỗi công cụ có giới hạn nhận diện và nguồn advisory riêng.

### 6.2. Dockerfile tối giản cho Spring Boot

Ví dụ một build Java đã tạo file **target/shop-api.jar**:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY --chown=10001:10001 target/shop-api.jar /app/app.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Những ý cần kiểm tra:

- Dùng **JRE** thay JDK khi ứng dụng runtime không cần công cụ build.
- Chạy với **UID không phải root**. Ứng dụng cần ghi file vào thư mục nào thì cấp quyền đúng thư mục đó; tránh cấp quyền ghi toàn filesystem.
- Chọn base image từ nguồn đáng tin và **pin theo digest thật** trong pipeline production, ví dụ cú pháp **FROM repository:tag@sha256:...** sau khi xác minh digest.
- Tạo **.dockerignore** để tránh copy file bí mật hoặc output thừa vào build context.
- Không đưa AccessKey, token hoặc password vào Dockerfile **ARG/ENV** hay layer; nếu build cần secret, dùng cơ chế secret mount của builder theo hướng dẫn được phê duyệt.
- Có thể bật read-only root filesystem, drop capabilities, seccomp và liveness/readiness probes ở Kubernetes sau khi xác minh ứng dụng hỗ trợ.

Image tối giản và non-root làm giảm bề mặt tấn công, nhưng không chứng minh không có CVE. Mỗi lần cập nhật base image phải chạy lại test và scan.

### 6.3. Quét image trước khi đẩy lên ACR

Ví dụ pipeline shell, giả sử Docker và Trivy đã được cài với phiên bản được pin:

~~~bash
IMAGE="registry.example.invalid/team/shop-api:commit-abcdef"

docker build --pull -t "$IMAGE" .

# Lưu báo cáo để review; lệnh này chỉ sinh JSON.
trivy image --format json --output image-scan.json "$IMAGE"

# Gate minh họa theo mức độ nghiêm trọng.
trivy image --severity HIGH,CRITICAL --exit-code 1 "$IMAGE"
~~~

Trivy có thể lấy dữ liệu CVE từ database được cập nhật; cần cấu hình cache và nguồn dữ liệu đáng tin. Exit code **1** ở lệnh gate nghĩa là công cụ tìm thấy phát hiện phù hợp chính sách (hoặc xử lý lỗi tùy công cụ và tình huống); pipeline cần phân biệt **quét thành công nhưng phát hiện CVE** với **quét không chạy được**.

Không đưa chính sách như **--ignore-unfixed** vào mặc định chỉ để pass: thiếu bản sửa không đồng nghĩa không có rủi ro. Nếu tổ chức chọn bỏ qua một nhóm phát hiện theo điều kiện, cần có danh mục ngoại lệ và ngày xem xét lại.

### 6.4. Kiểm tra image sai cấu hình và secret

Ngoài CVE, nên kiểm tra:

- Container chạy root, filesystem writable không cần thiết.
- Expose cổng hoặc package/tool phát sinh rủi ro không cần thiết.
- Secret, khóa truy cập, file cấu hình production bị copy vào image.
- Dockerfile tải binary không rõ checksum, dùng tag trôi hoặc chạy script từ URL không kiểm chứng.
- Package và runtime đã EOL.

Scanner có chức năng misconfiguration và secret scanning tùy công cụ. Phải phân biệt kết quả quét với kiểm thử runtime và phân quyền cluster; image sạch CVE vẫn có thể bị khai thác nếu ứng dụng có lỗi logic.

## 7. Alibaba Cloud Container Registry (ACR) trong chuỗi bảo vệ

**ACR** là nơi lưu và phân phối container images/artifacts phù hợp cho workload Alibaba Cloud. Với các edition/tính năng được hỗ trợ, hệ sinh thái Alibaba Cloud còn cung cấp khả năng quét lỗ hổng, quản lý image và tích hợp bảo mật thông qua các sản phẩm như **Security Center**. Kiểm tra chính xác edition, region, quyền RAM, quota, chính sách image scanning và cách hiển thị kết quả trước khi dựa vào tính năng này.

### 7.1. Thiết lập registry theo nguyên tắc tối thiểu

- Tạo namespace/repository rõ ràng cho từng nhóm ứng dụng và môi trường.
- Phân quyền **push** cho danh tính CI đã tin cậy; workload ACK thường chỉ cần **pull**.
- Dùng kết nối nội bộ/VPC endpoint khi được hỗ trợ và phù hợp mạng, giảm phụ thuộc traffic Internet.
- Bảo vệ các phiên bản release, kiểm soát overwrite/delete tag và retention theo khả năng registry.
- Bật audit, cảnh báo hành vi bất thường và đối chiếu ai đã push/delete artifact.
- Cấu hình image scanning theo khả năng gói; nếu service scanner không bao phủ artifact, dùng scanner trong CI như bước bắt buộc.

Một registry có thể chứa tag và digest của cùng một image. **Tag là nhãn dễ đổi**, còn **digest SHA-256** định danh nội dung của manifest/artifact trong OCI registry theo ngữ nghĩa phân phối. Để triển khai tái lập, GitOps manifest nên dùng digest đã qua gate.

### 7.2. Quy trình push và lấy digest

Trong CI, sau khi scanner đạt và đã xác thực ACR qua cơ chế được phê duyệt:

~~~bash
IMAGE="registry.example.invalid/team/shop-api:commit-abcdef"
REPOSITORY="registry.example.invalid/team/shop-api"

docker push "$IMAGE"

# Ví dụ dùng crane để lấy digest từ registry sau khi push.
DIGEST=$(crane digest "$IMAGE")
IMAGE_REF="$REPOSITORY@$DIGEST"
printf 'Image release: %s\n' "$IMAGE_REF"
~~~

Tag **commit-abcdef** trong ví dụ chỉ minh họa; thực tế dùng commit đầy đủ hoặc build ID đảm bảo không xung đột, kiểm soát quyền overwrite tag. **crane** là tiện ích bên ngoài, cần cài/pin version trong runner. Sau khi lấy digest, mọi thao tác ký, attest và cập nhật GitOps cần dùng đúng **IMAGE_REF** này để tránh tình trạng tag bị dịch chuyển giữa các bước.

Nếu image là **multi-architecture manifest list/index**, digest của manifest index khác digest của image theo từng platform. Quy trình scan/sign/verify phải ghi rõ đối tượng cần kiểm tra và chính sách cho các kiến trúc chạy trong ACK.

## 8. Artifact provenance: chứng minh nguồn gốc bản build

**Provenance** là thông tin về **artifact nào đã được build, bởi builder nào, từ nguồn nào, với tham số và quy trình nào**. Một attestation tiêu chuẩn có thể dùng mô hình **in-toto** và schema provenance **SLSA**; mục đích là cung cấp bằng chứng máy có thể kiểm tra để hỗ trợ chính sách.

### 8.1. Những trường nguồn gốc quan trọng

| Thành phần | Ý nghĩa |
| --- | --- |
| Subject artifact digest | Artifact được chứng thực chính xác |
| Source repository + commit | Code nguồn của build |
| Build definition | Workflow và bước build được dùng |
| Builder identity | Hệ thống/danh tính đã tạo build |
| Build invocation | Build ID, thời điểm, tham số được phép công khai |
| Materials/dependencies | Đầu vào hoặc bản tham chiếu của build khi schema hỗ trợ |
| Signature / trust root | Khả năng kiểm tra ai phát hành attestation và dữ liệu có bị sửa |

Ví dụ một dòng metadata **không phải attestation có chữ ký**:

~~~json
{
  "subject": "registry.example.invalid/team/shop-api@sha256:<digest>",
  "source_revision": "<full-git-commit>",
  "builder": "<trusted-builder-identity>",
  "build_run": "<ci-run-id>",
  "scanner": "<tool-and-version>"
}
~~~

Một JSON do bất cứ ai viết ra không đủ chứng minh nguồn gốc. Để sử dụng làm release gate, metadata phải được tạo bằng quy trình build **được tin cậy**, có subject digest đúng, được ký/chứng thực theo trust model của tổ chức và được verifier kiểm tra **danh tính người/builder phát hành**, không chỉ kiểm tra chữ ký về mặt toán học.

### 8.2. Khác nhau giữa chữ ký, SBOM và provenance

| Bằng chứng | Trả lời câu hỏi | Điều không chứng minh |
| --- | --- | --- |
| Image digest | Có đúng byte/manifest artifact được tham chiếu? | Ai đã build hoặc có an toàn không |
| Chữ ký image | Danh tính/khóa được tin có ký digest này không? | Image không có CVE |
| SBOM | Image gồm những package nào theo công cụ phát hiện? | Mỗi package an toàn hoặc build đáng tin |
| Scan result | Công cụ phát hiện gì với database và chính sách tại thời điểm scan? | Toàn bộ rủi ro đã được loại bỏ |
| Build provenance | Artifact được build từ nguồn/workflow/builder nào theo attestation | Builder có an toàn nếu trust model sai |
| Admission decision | Image đáp ứng rule hiện hành trước khi vào cluster? | Runtime không bao giờ bị khai thác |

Chữ ký và provenance có giá trị khi gắn chặt với **artifact digest**. Nếu image được build lại dù cùng source commit, digest có thể đổi; cần tạo chứng cứ mới cho artifact mới.

### 8.3. SLSA và mức độ tin cậy

**SLSA (Supply-chain Levels for Software Artifacts)** là một khung nâng độ tin cậy của chuỗi build. Các yêu cầu và cấp độ phụ thuộc phiên bản đặc tả; khi áp dụng cần đọc đúng phiên bản. Trong thực hành:

1. Giảm khả năng thay đổi workflow trái phép.
2. Tách quyền build khỏi quyền deploy và quyền phát hành chứng cứ.
3. Thu provenance **tự động từ builder có danh tính xác minh được**.
4. Chứng thực subject digest và source revision.
5. Verifier chỉ chấp nhận builder/source/workflow được allowlist.
6. Tránh dựa trên trường dữ liệu tự khai từ runner bị chiếm quyền.

Provenance có thể chứng minh quy trình tạo artifact đạt những điều kiện nhất định, nhưng **không thay thế SCA, image scan và kiểm thử ứng dụng**.

## 9. Ký image và xác minh với Sigstore Cosign

**Cosign** là một công cụ của hệ sinh thái Sigstore hỗ trợ ký và xác minh OCI images, cũng như một số dạng attestation. Hai hướng phổ biến:

- **Key-managed signing:** dùng khóa được quản lý an toàn, có thể tích hợp giải pháp KMS nếu tool và môi trường hỗ trợ. Cần quy định quyền ký, vòng đời/rotation và xử lý khóa bị lộ.
- **Keyless signing:** dùng danh tính từ OIDC của CI và chứng thư ngắn hạn theo quy trình Sigstore; verifier phải kiểm tra **OIDC issuer và certificate identity** mong đợi, không chỉ việc chữ ký hợp lệ.

### 9.1. Ví dụ ký theo digest

Giả sử image đã được push lên ACR và biến **IMAGE_REF** chứa đúng repository@sha256:digest:

~~~bash
# Chỉ chạy trên CI có quyền phát hành và danh tính OIDC hợp lệ.
cosign sign --yes "$IMAGE_REF"
~~~

Đây là ví dụ **keyless** trong môi trường có cấu hình danh tính hỗ trợ. Nếu runner không có OIDC hoặc môi trường không cho truy cập hệ thống xác minh/nhật ký cần thiết, lệnh có thể thất bại; tổ chức có thể dùng khóa trong KMS hoặc phương án chữ ký khác đã phê duyệt. Không đưa private key vào repository hoặc biến CI không được bảo vệ.

### 9.2. Ví dụ xác minh keyless có ràng buộc danh tính

Ví dụ giả định pipeline phát hành nằm ở GitHub Actions, repository và workflow được phép xác định rõ:

~~~bash
cosign verify \
  --certificate-identity \
    "https://github.com/example-org/shop/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer \
    "https://token.actions.githubusercontent.com" \
  "$IMAGE_REF"
~~~

**example-org/shop** là giá trị giả; phải thay bằng danh tính CI thực tế. Nếu tổ chức dùng CI khác, OIDC issuer/certificate identity cũng khác. Không sao chép lệnh này nguyên xi rồi kỳ vọng xác minh chữ ký từ Codeup, Jenkins hoặc các runner không dùng cùng identity. Với key-based signing, dùng cách xác minh tương ứng và tin cậy public key đúng nguồn.

**Quan trọng:** cosign verify chữ ký image chưa xác nhận provenance có source commit/workflow được phép, và chưa xác nhận scan gate pass. Khi dùng attestation, cần **verify attestation + predicate + signer identity + subject digest + nội dung chính sách**.

### 9.3. Tránh các lỗi phổ biến

- Ký **tag trôi** thay vì digest, rồi deploy tag đã đổi nội dung.
- Chấp nhận “chữ ký hợp lệ từ bất kỳ ai” thay vì giới hạn danh tính release.
- Gắn chữ ký cho image chưa đạt scan hoặc không cùng digest đã kiểm tra.
- Tạo provenance bằng file tự khai trong chính job không được bảo vệ.
- Cho phép cùng một tài khoản có thể sửa main, sửa workflow, ký image và tự deploy production mà không có review.
- Lưu private key trong secret dùng chung rộng hoặc in dữ liệu khóa ra log.
- Không có quy trình thu hồi lòng tin khi signer hoặc runner bị lộ.

## 10. GitOps: chuyển artifact đã kiểm tra thành triển khai được phép

Trong GitOps, cluster được đồng bộ từ trạng thái mong muốn trong Git. Bộ điều khiển như **Argo CD** có thể theo dõi repository manifest/Kustomize/Helm và áp dụng thay đổi vào ACK. Để chống việc tag đổi nội dung sau review, manifest cần tham chiếu **image theo digest**.

### 10.1. Ví dụ manifest Kubernetes

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
    spec:
      containers:
        - name: shop-api
          image: "registry.example.invalid/team/shop-api@sha256:<digest-64-hex>"
          ports:
            - containerPort: 8080
~~~

Giá trị **<digest-64-hex>** phải thay bằng digest thật trước khi apply. Kể cả khi dùng tag trong workflow build, **GitOps manifest production** nên được cập nhật bằng digest đã được scan và ký.

### 10.2. Quy trình promotion an toàn

1. CI chạy test và SCA trên commit đã review.
2. CI build image, quét image cuối và tạo SBOM.
3. Nếu gate đạt, CI push lên ACR, lấy digest và sinh/sign bằng chứng với identity được phép.
4. Bot hoặc người vận hành tạo **PR tới repository GitOps** để đổi image digest của một môi trường cụ thể.
5. PR hiển thị digest cũ/mới, source commit, link kết quả scan, SBOM/provenance và danh tính release.
6. Reviewer xác minh chính sách, phê duyệt PR; controller GitOps đồng bộ theo quyền của môi trường.
7. **Admission policy** ở ACK kiểm tra image trước khi Pod được nhận, theo khả năng giải pháp triển khai.
8. Sau rollout, theo dõi health, error rate, latency, số replica và khả năng rollback về digest đã biết tốt.

Argo CD là **bộ điều khiển trạng thái**, không tự động là bộ kiểm tra chữ ký hay CVE. Nếu cần enforce, tích hợp thêm admission policy (ví dụ Kyverno, OPA Gatekeeper kết hợp image verification, hoặc giải pháp hỗ trợ khác) và quản lý policy như code. Các CRD/field/cấu hình cụ thể thay đổi theo phiên bản admission controller nên cần đối chiếu trước khi áp dụng.

### 10.3. Những điều kiện một admission policy nên kiểm tra

| Điều kiện | Mục tiêu |
| --- | --- |
| Image đến từ registry/repository được phép | Hạn chế nguồn tải artifact không được quản lý |
| Image được pin bằng digest | Tránh tag trôi |
| Signature hợp lệ với signer được tin | Kiểm tra integrity và danh tính phát hành |
| Provenance subject khớp image digest | Ngăn dùng bằng chứng của artifact khác |
| Source repo/branch/workflow/builder nằm trong allowlist | Ngăn nguồn build không được phê duyệt |
| SBOM/scan attestation đáp ứng policy nếu được sử dụng | Gắn kiểm tra bảo mật với release |
| Ngoại lệ giới hạn namespace/image/thời gian | Có xử lý tình huống khẩn cấp nhưng giảm phạm vi rủi ro |

Policy engine phải được cấu hình để **từ chối hoặc kiểm soát đúng** các trường hợp thiếu chứng cứ. Đồng thời cần thiết kế tính sẵn sàng của webhook/policy engine và đường khôi phục có quyền để tránh chặn toàn bộ cluster khi dịch vụ xác minh sự cố.

## 11. Ví dụ pipeline CI theo từng cổng kiểm tra

Đoạn shell sau minh họa **logic pipeline** trên runner đã được cấp quyền, có các công cụ Maven, Docker, Trivy, Syft, crane và cosign. Các lệnh không phải workflow hoàn chỉnh: việc đăng nhập ACR, cài/pin tool, quyền OIDC/KMS, chuẩn bị source và tạo PR GitOps do hệ thống CI triển khai riêng.

~~~bash
set -euo pipefail

# A. Kiểm tra mã nguồn, dependency và tests
mvn -B clean verify
trivy fs --scanners vuln --severity HIGH,CRITICAL --exit-code 1 .

# B. Build image và quét artifact cuối
IMAGE="registry.example.invalid/team/shop-api:commit-abcdef"
REPOSITORY="registry.example.invalid/team/shop-api"
docker build --pull -t "$IMAGE" .
trivy image --format json --output image-scan.json "$IMAGE"
trivy image --severity HIGH,CRITICAL --exit-code 1 "$IMAGE"
syft "$IMAGE" -o cyclonedx-json=sbom.cdx.json

# C. Publish chỉ sau khi gate ở trên đạt
docker push "$IMAGE"
DIGEST=$(crane digest "$IMAGE")
IMAGE_REF="$REPOSITORY@$DIGEST"

# D. Ký digest trong CI có OIDC/key policy phù hợp
cosign sign --yes "$IMAGE_REF"

# E. Phần tiếp theo của pipeline:
# - Tạo/lưu provenance từ trusted builder gắn với IMAGE_REF
# - Xác minh scan, SBOM, attestation và identity theo policy
# - Tạo PR GitOps để cập nhật IMAGE_REF
printf 'Approved candidate image: %s\n' "$IMAGE_REF"
~~~

**Điều kiện quan trọng trước khi copy:** phần image name, build input, certificate identity, registry authentication và các lệnh tạo provenance phải do đội dự án điền. Lệnh **mvn clean verify** có thể tạo JAR với tên khác **target/shop-api.jar** trong Dockerfile của bài học; build script cần thống nhất tên artifact. Đoạn shell cố ý dừng ở **release candidate** và không tự tạo PR/áp dụng production nếu chưa có cơ chế review.

### 11.1. Định nghĩa trạng thái từng gate

| Gate | PASS | FAIL |
| --- | --- | --- |
| Unit/integration tests | Đạt ngưỡng test | Lỗi hoặc không chạy được |
| Dependency SCA | Không có phát hiện vượt policy hoặc có exception hợp lệ | CVE vượt policy, scanner thiếu dữ liệu cần thiết |
| Image scan | Final image đạt policy | CVE/secret/misconfig vượt policy |
| SBOM | Sinh được SBOM đúng image/version | Thiếu SBOM hoặc metadata không khớp digest |
| Provenance | Trusted builder, source, workflow và subject digest xác minh được | Không có bằng chứng hoặc signer/builder không được phép |
| Image signature | Xác minh đúng digest và identity | Chữ ký thiếu/sai/không nằm trong allowlist |
| GitOps review | PR có phê duyệt, manifest pin digest | Thay tag trôi, thiếu review hoặc chứng cứ |
| Admission | Image thỏa chính sách namespace/cluster | Image từ nguồn lạ, digest hoặc chứng thực sai |

Nên phân biệt rõ **scanner failed** với **scanner passed, no findings**. Nếu CVE database không tải được nhưng pipeline vẫn coi là pass, chất lượng gate suy giảm âm thầm.

### 11.2. Tránh quyền CI quá rộng

Pipeline nên tách quyền:

- **Job kiểm thử/scan:** không cần quyền push registry hoặc deploy cluster.
- **Job publish:** chỉ được push repository ACR cần thiết, trong nhánh/tag release được phê duyệt.
- **Job ký/attest:** chỉ có quyền ký từ môi trường và workflow đáng tin; chứng thực đúng image digest.
- **Job cập nhật GitOps:** quyền tạo PR vào repo cấu hình, không được tự bypass branch protection.
- **GitOps controller:** quyền deploy giới hạn theo namespace/resource; không cấp cluster-admin cho mọi workload.

Ứng dụng đang chạy trên ACK chỉ cần quyền **pull image** phù hợp. Không truyền tài khoản push ACR vào Pod ở production.

## 12. Vận hành rủi ro lỗ hổng, ngoại lệ và sự cố chuỗi cung ứng

### 12.1. Từ phát hiện CVE đến bản vá

Mỗi finding cần có **owner, mức ưu tiên, deadline, trạng thái khắc phục và bằng chứng scan lại**. Không dựa duy nhất vào số lượng CVE; ví dụ một High đang bị khai thác trên service public có thể quan trọng hơn nhiều Medium không thể truy cập từ runtime.

Một backlog có thể phân loại:

| Mức độ | Quyết định mẫu |
| --- | --- |
| Khai thác thực tế trên endpoint public | Ưu tiên khẩn cấp, cân nhắc cách cô lập/chặn tạm thời |
| Critical/High có fix, runtime bị ảnh hưởng | Nâng dependency/base image, test và build lại |
| Không có fix nhưng có cách giảm thiểu | Ghi compensating controls, owner, review sớm |
| False positive đã xác minh | Lưu nguồn đối chiếu và ngoại lệ có thời hạn |
| Chỉ ảnh hưởng công cụ build | Xem rủi ro CI runner, nguồn quyền và secret; vẫn cần xử lý |

**VEX (Vulnerability Exploitability eXchange)** là cách trao đổi đánh giá khả năng ảnh hưởng của lỗ hổng đến sản phẩm, không phải nhãn “bỏ qua CVE” tùy ý. Cần căn cứ kỹ thuật và người chịu trách nhiệm.

### 12.2. Quy trình exception có kiểm soát

Chỉ chấp nhận ngoại lệ khi có:

1. **Artifact/package/CVE hoặc policy cụ thể**, không bỏ qua cả nhóm severity.
2. **Lý do kỹ thuật và mức rủi ro** có bằng chứng.
3. **Owner và người phê duyệt độc lập** khi rủi ro cao.
4. **Biện pháp bù trừ** như giảm quyền, hạn chế mạng, tắt chức năng rủi ro.
5. **Hạn hết hiệu lực**, cảnh báo trước hạn và yêu cầu quét lại.
6. **Phạm vi môi trường**: dev không có quyền tự mở exception cho prod.

Không nhúng ngoại lệ vĩnh viễn vào scanner CLI như một tùy chọn bỏ qua tất cả findings. Nếu một chính sách quá nhiều ngoại lệ, cần xem lại cách định nghĩa ngưỡng và chiến lược nâng dependency.

### 12.3. Khi phát hiện image bị giả mạo hoặc signer bị lộ

1. Tạm dừng phát hành từ workflow/danh tính nghi vấn; tránh xóa bằng chứng.
2. Xác định image digest, registry repository, các cluster/namespace đang chạy digest đó.
3. Thu hồi quyền push/sign bị lộ, sửa workflow/runner/secret theo phạm vi thực tế.
4. Xác minh lại chain of custody cho các image đang triển khai.
5. Rollback có kiểm soát sang digest đã biết tốt **và đã được xác minh**.
6. Tạo artifact mới từ builder sạch, quét, ký lại, cập nhật GitOps và admission policy khi cần.
7. Lưu timeline từ Git audit, CI logs, ACR audit, ACK events và các hệ thống quan sát đã bật.

Rollback về image có chữ ký nhưng chứa lỗ hổng đã biết không phải quyết định tự động an toàn. Phải cân nhắc song song rủi ro khai thác và độ sẵn sàng của hệ thống.

## 13. Quan sát pipeline, tuân thủ và kiểm soát chi phí

Trên Alibaba Cloud, có thể sử dụng thông tin từ **ACR**, các tính năng bảo mật/scan được kích hoạt, log CI, Kubernetes audit log, và dịch vụ quan sát như **Simple Log Service (SLS)**, **CloudMonitor** hoặc sản phẩm phù hợp khác. Khả năng tích hợp cụ thể cần xác nhận trên tài khoản.

### 13.1. Chỉ số vận hành nên theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| Tỷ lệ artifact có SBOM | Độ bao phủ inventory |
| Tỷ lệ image được scan và ký | Mức thực thi release gate |
| Thời gian từ CVE công bố đến vá | Tốc độ giảm rủi ro |
| Số Critical/High còn mở theo SLA | Backlog thực tế |
| Tỷ lệ scan thất bại vì tool/DB | Độ tin cậy pipeline |
| Số exception quá hạn | Nợ rủi ro không được review |
| Tỷ lệ workload chạy image pin digest | Tính tái lập triển khai |
| Admission denials theo lý do | Phát hiện image/manifest không hợp lệ |
| Thời gian build + scan + verify | Tác động lên tốc độ delivery |

Không tối ưu pipeline bằng cách tắt scanner khi build chậm. Thay vào đó, phân lớp kiểm tra: quét nhanh cho PR, quét image cuối cho release, và **re-scan định kỳ** các digest đã triển khai khi database CVE có bản cập nhật mới.

### 13.2. Lập ngân sách

Các thành phần có thể phát sinh chi phí:

- Runner CI, CPU/memory/disk cho build và quét.
- Kết nối tới advisory DB và registry, lưu cache.
- Dung lượng và request lưu image/SBOM/attestation tại ACR/OSS hoặc artifact store.
- Tính năng image security scanning, vulnerability management tùy edition/gói.
- Lưu log CI, registry audit, ACK audit và retention.
- Chi phí xây dựng vận hành policy, xử lý false positive và nâng dependency.

Khi đưa vào vận hành, tham khảo bảng giá **tại region, edition và ngày áp dụng** của Alibaba Cloud. Một lần scan image 2 GB và một image 200 MB có overhead khác nhau; không thể suy giá chỉ từ số pipeline.

### 13.3. Tách trách nhiệm để tránh lỗ hổng quản trị

- Developer chịu trách nhiệm dependency/source fixes.
- Platform team chịu trách nhiệm template CI, runner, registry IAM, image policy và GitOps controller.
- Security team xác định ngưỡng rủi ro, policy, ngoại lệ và giám sát.
- Release owner phê duyệt promotion và chịu trách nhiệm rollback.

Mỗi nhóm cần có dữ liệu đủ để kiểm chứng quyết định, nhưng không cần chia sẻ credential hay cấp quyền ghi cho mọi người.

## 14. Bài thực hành: triển khai chuỗi kiểm chứng artifact

**Đề bài:** Dùng ứng dụng Spring Boot mẫu triển khai trên ACK, tạo pipeline sinh image OCI lưu ở ACR, có SCA, image scan, SBOM, signature và bước promotion GitOps theo digest. Không cần triển khai sản phẩm live; có thể chạy trong tài khoản và namespace lab được phê duyệt.

### Bước 1 — Chuẩn bị

Tạo repository source và repository GitOps; tạo namespace/repository ACR phù hợp, cấu hình danh tính CI chỉ có quyền cần thiết. Chọn runner có Maven/Docker/Trivy/Syft/Cosign/Crane đã pin version; kiểm tra quy định image tag/retention.

### Bước 2 — Chạy SCA

Dùng dự án Maven với BOM/dependency được khóa hoặc quản lý version rõ. Chạy SCA, lưu báo cáo JSON/HTML được tổ chức chấp nhận. Đưa một dependency test có advisory đã biết vào nhánh lab để kiểm tra gate **mà không đưa bản lỗi lên môi trường dùng thật**. Đối chiếu report và xem lý do phát hiện.

### Bước 3 — Build, scan và tạo SBOM

Build image trên runner kiểm soát, quét image cuối, xuất CycloneDX SBOM. Ghi **commit SHA**, **build ID**, tên image, image digest và phiên bản scanner. Nếu gate thất bại, pipeline không được push image vào repository release.

### Bước 4 — Push và ký

Push vào ACR, lấy digest từ registry, ký theo đúng digest qua OIDC hoặc KMS policy phù hợp. Xác minh chữ ký với issuer/certificate identity hoặc public key đúng. Nếu tổ chức có trusted builder sinh SLSA provenance/attestation, xác minh subject digest cùng builder/source/workflow allowlist.

### Bước 5 — Cập nhật GitOps

Tạo PR thay digest trong manifest của môi trường lab. Reviewer xem link scan/SBOM/commit/provenance. Sau merge, bộ điều khiển GitOps đồng bộ vào ACK; admission policy từ chối image có chữ ký/nguồn không hợp lệ nếu đã bật.

### Bước 6 — Mô phỏng trường hợp bị từ chối

Thử **trong môi trường lab có quyền**:

1. Image được tham chiếu bằng tag trôi thay vì digest.
2. Image digest khác với digest đã được ký.
3. Image từ registry không nằm trong allowlist.
4. Image có CVE vượt ngưỡng chính sách hoặc scanner không chạy được.
5. Attestation có signer/source không được phép.

Ghi nguyên nhân từ chối, không sửa rule để “thử cho qua” production. Khôi phục lại manifest và xác nhận workload ổn định.

### Bước 7 — Bàn giao

| Hạng mục | Bằng chứng cần có |
| --- | --- |
| SCA | Báo cáo dependency direct/transitive, findings và cách xử lý |
| Image scan | Báo cáo image cuối theo digest, kết quả gate |
| SBOM | CycloneDX hoặc SPDX, gắn với release digest |
| Registry | Image lưu tại ACR, quyền push/pull đúng |
| Integrity | Signature verification theo signer identity được phép |
| Provenance | Trusted builder, source revision và subject digest đã xác minh |
| GitOps | PR thay image digest, review, sync status |
| Admission | Bằng chứng cho phép và từ chối với các trường hợp thử |
| Vận hành | Alert, log, owner, ngoại lệ có hạn và kế hoạch rollback |

## 15. Những sai lầm thường gặp

1. **Chỉ quét manifest dependency:** bỏ sót base image, JRE/OS package và binary phát sinh khi build.
2. **Chỉ quét image theo tag:** tag bị ghi đè, khiến kết quả quét không còn gắn với bản được triển khai.
3. **Tin vào CVSS tuyệt đối:** không xem runtime exposure, reachability, exploit thực tế và bản sửa.
4. **Không lưu SBOM:** không biết những bản release cũ có dùng thư viện bị công bố CVE mới.
5. **Đánh dấu scan pass khi scanner lỗi:** khiến pipeline tiếp tục mà thiếu bằng chứng bảo mật.
6. **Ký artifact trước khi kiểm tra:** chữ ký chứng minh người ký, không chứng minh artifact sạch.
7. **Verify signature không ràng buộc danh tính:** chấp nhận artifact được ký từ signer không thuộc tổ chức.
8. **Tự tạo JSON provenance rồi gọi là trusted:** không đảm bảo metadata xuất phát từ builder đáng tin.
9. **Dùng quyền CI có thể tự deploy production:** rủi ro khi workflow hoặc secret bị chiếm quyền.
10. **Không enforce tại cluster:** người có quyền Kubernetes có thể deploy thẳng image ngoài GitOps nếu admission/RBAC cho phép.
11. **Dùng exception không hạn dùng:** điểm yếu bị giữ vĩnh viễn.
12. **Không re-scan image đang chạy:** CVE mới có thể được công bố sau release.

## 16. Checklist trước khi đưa pipeline vào production

- [ ] Có branch protection, review và kiểm soát quyền sửa workflow/source.
- [ ] Dependency được quản lý phiên bản và kiểm tra nguồn gốc, direct/transitive đều được xem xét.
- [ ] SCA có policy rõ ràng, giữ báo cáo, phân biệt scanner error và finding.
- [ ] Final OCI image được build từ toolchain đáng tin, giảm đặc quyền và quét theo chính sách.
- [ ] SBOM được tạo từ artifact cuối, lưu theo digest và có cách truy xuất lại.
- [ ] Release image trên ACR có digest rõ ràng, quyền push/pull tối thiểu và audit.
- [ ] Chữ ký/attestation được tạo bởi danh tính release đáng tin, verifier kiểm tra identity và issuer/khóa.
- [ ] Provenance bao gồm source, workflow, builder và subject digest; được xác minh theo policy.
- [ ] GitOps PR dùng image@sha256:digest, có review và liên kết đến kết quả gate.
- [ ] ACK có RBAC/admission policy phù hợp để giảm khả năng deploy vòng qua quy trình.
- [ ] Có quy trình exception có hạn, SLA sửa CVE, thu hồi signer và rollback có kiểm chứng.
- [ ] Theo dõi scan coverage, image đã deploy, CVE mới, admission denials và chi phí.

**Kết luận:** Bảo vệ chuỗi cung ứng CI/CD trên Alibaba Cloud đòi hỏi kết nối **dependency scan → image scan → SBOM → digest → chữ ký/provenance → GitOps review → admission** thành một chuỗi bằng chứng liên tục. Một artifact chỉ nên được đưa tới ACK khi nhóm có thể chứng minh **nó là bản nào, đến từ nguồn nào, đã vượt qua kiểm soát gì và được ai phê duyệt**.

## Tài liệu đối chiếu

- [Alibaba Cloud Container Registry](https://www.alibabacloud.com/help/en/acr/)
- [Alibaba Cloud Security Center](https://www.alibabacloud.com/help/en/security-center/)
- [Terraform / Infrastructure as Code không thay thế kiểm soát supply chain](https://developer.hashicorp.com/terraform)
- [SLSA: Supply-chain Levels for Software Artifacts](https://slsa.dev/)
- [Sigstore Cosign](https://docs.sigstore.dev/)
- [CycloneDX](https://cyclonedx.org/)
- [SPDX](https://spdx.dev/)
- [OWASP Dependency-Check](https://owasp.org/www-project-dependency-check/)
- [Trivy documentation](https://trivy.dev/latest/docs/)
- [Syft](https://github.com/anchore/syft)

Các hướng dẫn trên cần được kiểm tra với phiên bản tool và khả năng Alibaba Cloud đang được sử dụng trước khi đưa vào hệ thống thật.

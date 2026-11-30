# Tiêu chí tự đánh giá độ đúng của metadata, khả năng tiêu thụ và khả năng truy vết

Một release Maven Central có thể build thành công nhưng vẫn chưa sẵn sàng cho người dùng. POM có thể khai báo sai tọa độ hoặc thiếu metadata; dependency graph có thể khiến consumer thiếu class lúc compile hoặc runtime; chữ ký có thể khớp file nhưng không thuộc khóa phát hành được ủy quyền; và nhóm phát hành có thể không xác định được JAR được tạo từ commit, workflow hay deployment nào.

Bài thực hành này xây dựng một bộ tiêu chí tự đánh giá release theo ba chiều:

1. **Độ đúng của metadata:** tọa độ GAV, POM, license, developer, SCM và các file trong bundle phản ánh đúng component.
2. **Khả năng tiêu thụ:** consumer có thể resolve dependency, compile và chạy bằng Maven hoặc Gradle mà không cần cấu hình riêng không được công bố.
3. **Khả năng truy vết:** mỗi file phát hành có thể nối ngược về source commit, cấu hình build, CI run, checksum, chữ ký và deployment trên Central Publisher Portal.

Bạn sẽ tạo một bộ hồ sơ bằng chứng, chấm điểm release candidate và quyết định GO/NO-GO. Điểm số là rubric nội bộ dùng trong bài tập, không phải thang điểm do Sonatype công bố. Các yêu cầu bắt buộc của Central luôn là cổng chặn độc lập: thiếu một yêu cầu bắt buộc thì không được phát hành, dù tổng điểm cao.

## 1. Mục tiêu và sản phẩm cần nộp

Sau bài tập, bạn có thể:

- Kiểm tra POM cuối cùng thay vì chỉ đọc file build source.
- Đối chiếu GAV với namespace và tag release.
- Đánh giá dependency contract qua Maven/Gradle consumer độc lập.
- Xác minh sources, Javadoc, checksum và chữ ký theo yêu cầu Central.
- Gắn artifact digest với source commit và CI run.
- Kiểm tra deployment ID và trạng thái publish.
- Chấm điểm có bằng chứng và đưa ra quyết định GO/NO-GO có thể giải thích.

**Bộ sản phẩm cần nộp:**

1. POM cuối cùng của release candidate.
2. Danh sách file trong deployment bundle.
3. Kết quả kiểm tra metadata và dependency graph.
4. Kết quả consumer verification.
5. Kết quả xác minh checksum/chữ ký.
6. Release evidence manifest ghi lại GAV, commit, CI run, digest và deployment ID.
7. Scorecard có điểm, bằng chứng, lỗi còn mở và quyết định GO/NO-GO.

Không chấm điểm chỉ dựa trên lời xác nhận như “đã kiểm tra”, “build xanh” hoặc “Portal báo thành công”. Mỗi điểm cần trỏ tới một file, command output, log, digest, URL hoặc trạng thái có thể kiểm tra lại.

## 2. Phân biệt yêu cầu bắt buộc và khuyến nghị tăng cường

Maven Central có các yêu cầu publication cụ thể. Ngoài ra, tổ chức có thể đặt thêm yêu cầu về consumer test, SBOM, provenance hoặc release approval.

| Hạng mục | Trạng thái | Bằng chứng cần có |
|---|---|---|
| POM có GAV hợp lệ, version không kết thúc bằng `-SNAPSHOT` | Bắt buộc của Central | POM cuối cùng và namespace được cấp quyền |
| POM có `name`, `description`, `url`, `licenses`, `developers`, `scm` | Bắt buộc của Central | POM trong bundle |
| Sources JAR và Javadoc JAR cho component có packaging khác `pom` | Bắt buộc của Central | File tương ứng trong bundle |
| Checksum `.md5` và `.sha1` cho file được deploy | Bắt buộc của Central | File checksum và kết quả đối chiếu |
| GPG/PGP `.asc` cho từng file được deploy | Bắt buộc của Central | Signature file và kết quả verify |
| Dependency được khai báo chính xác trong POM | Sonatype khuyến nghị mạnh; cần thiết cho consumer contract | POM và dependency tree |
| Consumer test trong môi trường sạch | Khuyến nghị vận hành | Maven/Gradle consumer log |
| Source commit, CI run, toolchain và artifact digest | Khuyến nghị truy vết | Release manifest và CI record |
| SBOM và SLSA/build provenance attestation | Bằng chứng tăng cường; không thay thế yêu cầu Central | SBOM/attestation có thể xác minh |
| Deployment ID và trạng thái `PUBLISHED` | Bằng chứng hoàn tất publication | Portal/API record |

Sonatype nêu rõ Central Publishing Maven Plugin không tự tạo mọi điều kiện cần cho bundle hợp lệ: plugin tạo checksum, nhưng publisher vẫn phải cấu hình sources, Javadoc, chữ ký và các trường POM bắt buộc. Vì vậy, `BUILD SUCCESS` hoặc việc plugin upload xong không thể thay thế kiểm tra bundle. Xem [Sonatype Publishing Requirements](https://central.sonatype.org/publish/requirements/) và [Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

Lưu ý chính xác về file xác minh theo tài liệu Central:

- `.md5` và `.sha1` là checksum bắt buộc; `.sha256` và `.sha512` được hỗ trợ nhưng không bắt buộc theo trang requirements hiện hành.
- Mỗi file được deploy cần có chữ ký GPG/PGP `.asc`.
- File `.asc` không cần checksum; file checksum không cần chữ ký `.asc`.
- Với component có packaging khác `pom`, cần main artifact, sources JAR và Javadoc JAR tương ứng.

## 3. Thiết lập release candidate để đánh giá

Dùng một release candidate giả định trong bài:

| Thuộc tính | Giá trị minh họa |
|---|---|
| `groupId` | `org.example.orders` |
| `artifactId` | `order-client` |
| `version` | `1.4.0` |
| GAV | `org.example.orders:order-client:1.4.0` |
| Git tag | `order-client-1.4.0` |
| Source repository | `https://github.com/example/order-client` |
| CI workflow | `release.yml` |
| Java toolchain | 17 |
| Build tool | Maven Wrapper |
| Central deployment | Ghi lại ID thực tế khi upload |

Các giá trị trên chỉ dùng cho bài tập. Khi đánh giá project thật, thay bằng dữ liệu đã được tổ chức xác nhận. Không dùng `example.org`, email giả hoặc repository minh họa làm metadata của một release thật.

### 3.1. Chuẩn bị workspace bằng chứng

Tạo một thư mục kiểm tra bên ngoài source build, ví dụ:

~~~text
release-review/
├── pom-final.xml
├── bundle-file-list.txt
├── dependency-tree.txt
├── consumer-maven.log
├── consumer-gradle.log
├── signature-verification.txt
├── checksums.txt
├── release-evidence.yml
└── scorecard.md
~~~

Không đưa token, password, private signing key hoặc Maven `settings.xml` có credential vào thư mục này. Có thể lưu URL đến log được kiểm soát quyền truy cập, nhưng không copy secret vào báo cáo.

## 4. Cổng A — Đánh giá độ đúng của tọa độ và metadata

Bắt đầu từ POM cuối cùng được đóng gói. Nếu dùng Maven, tạo effective POM để hiểu inheritance và property resolution:

~~~bash
./mvnw help:effective-pom -Doutput=target/effective-pom.xml
~~~

Nếu dùng Gradle, tạo POM của publication:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

Gradle Maven Publish Plugin tạo POM tại `build/publications/<publication-name>/pom-default.xml` theo tên publication. Không giả định POM source hoặc `build.gradle.kts` là nội dung cuối cùng được phát hành; hãy kiểm tra file được sinh ra và POM trong bundle.

### 4.1. Đối chiếu GAV và namespace

Kiểm tra:

- `groupId` nằm trong namespace mà publisher đã xác minh và được cấp quyền.
- `artifactId` nhận diện đúng component, không nhầm với tên project hoặc tên module khác.
- `version` đúng với tag/release plan và không kết thúc bằng `-SNAPSHOT`.
- `packaging` được khai báo khi không dùng mặc định `jar`.
- GAV trong POM, tên file và release manifest khớp nhau.
- Parent POM và BOM được tham chiếu có thể resolve từ repository công khai.

Ví dụ phần tọa độ:

~~~xml
<groupId>org.example.orders</groupId>
<artifactId>order-client</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
~~~

Đối chiếu bằng ba nguồn độc lập: POM cuối cùng, Git tag/commit và deployment manifest. Nếu một trong ba nguồn dùng version khác, dừng đánh giá để sửa trước khi upload.

### 4.2. Đánh giá sáu trường POM bắt buộc

| Trường | Câu hỏi tự đánh giá | Dấu hiệu không đạt |
|---|---|---|
| `name` | Tên có giúp người dùng nhận ra component không? | Rỗng, chung chung hoặc copy nhầm từ module khác |
| `description` | Mô tả có đúng chức năng public của artifact không? | Placeholder, nội dung sai hoặc quảng cáo không có căn cứ |
| `url` | URL có trỏ tới trang thông tin project phù hợp không? | URL giả, sai repository hoặc chứa credential |
| `licenses` | License có đúng với component được phân phối không? | Tự chọn license phổ biến nhưng chưa được phê duyệt |
| `developers` | Thông tin maintainer có thật và được phép công khai không? | Tên/email giả hoặc người không chịu trách nhiệm |
| `scm` | SCM connection và URL có trỏ tới source repository đúng không? | Repository sai, tag không tồn tại hoặc lộ token |

SCM cần cho phép người đọc hiểu source đến từ đâu. Giá trị `tag` nên trỏ tới tag/commit tương ứng với release nếu quy trình của dự án dùng tag. SCM URL không nhất thiết phải public, nhưng không được chứa thông tin xác thực.

### 4.3. Kiểm tra tính nhất quán của metadata

So sánh POM với các nguồn thông tin khác:

- License trong POM khớp license được tổ chức phê duyệt và file license trong source.
- Project URL và SCM URL cùng chỉ tới đúng project.
- Developer/organization phản ánh nhóm chịu trách nhiệm hiện tại.
- Tên và description khớp chức năng của artifact, không phải mô tả chung của toàn repository.
- `scm.tag` khớp tag dùng để build.
- Mọi property Maven đã được nội suy thành giá trị cuối, không còn biến chưa được resolve.

**Bằng chứng đạt:** lưu POM cuối cùng, ghi lại GAV, namespace và commit/tag được đối chiếu. Nếu có bất kỳ trường nào không xác minh được, ghi `FAIL` hoặc `NEEDS_REVIEW`, không tự điền dữ liệu để đạt điểm.

## 5. Cổng B — Đánh giá độ đầy đủ của deployment bundle

Liệt kê nội dung bundle trước khi upload. Ví dụ với một thư viện JAR:

~~~text
order-client-1.4.0.pom
order-client-1.4.0.jar
order-client-1.4.0-sources.jar
order-client-1.4.0-javadoc.jar

order-client-1.4.0.pom.asc
order-client-1.4.0.jar.asc
order-client-1.4.0-sources.jar.asc
order-client-1.4.0-javadoc.jar.asc

order-client-1.4.0.pom.md5
order-client-1.4.0.pom.sha1
order-client-1.4.0.jar.md5
order-client-1.4.0.jar.sha1
order-client-1.4.0-sources.jar.md5
order-client-1.4.0-sources.jar.sha1
order-client-1.4.0-javadoc.jar.md5
order-client-1.4.0-javadoc.jar.sha1
~~~

Đây là danh sách rút gọn cho bốn file chính. Bundle thực tế có thể có classifier hoặc artifact khác; mỗi file được deploy phải được xem xét theo yêu cầu checksum và chữ ký tương ứng. Không tạo chữ ký cho file checksum hoặc file `.asc`.

### 5.1. Kiểm tra sources và Javadoc

- Sources JAR chứa source tương ứng với binary version.
- Javadoc JAR được tạo từ cùng source revision.
- Không đóng gói nhầm output của version trước.
- Không dùng placeholder JAR như một cách thay thế tài liệu thật nếu có thể cung cấp source/Javadoc chính xác.
- Các file có classifier và extension đúng với publication.

Mục tiêu không chỉ là có file cùng tên. File cần đúng nội dung và đúng version.

### 5.2. Kiểm tra checksum

Checksum phải tương ứng chính xác với từng file. Có thể tự tính SHA-256 để lưu trong release evidence, ngay cả khi checksum đó là bằng chứng bổ sung ngoài `.md5`/`.sha1` bắt buộc.

Linux/macOS:

~~~bash
sha256sum target/central-staging/org/example/orders/order-client/1.4.0/*
~~~

PowerShell:

~~~powershell
Get-ChildItem -File target/central-staging/org/example/orders/order-client/1.4.0 |
  Get-FileHash -Algorithm SHA256
~~~

Nếu plugin Central Publishing Maven được cấu hình mặc định, plugin tạo checksum cho các file trong bundle. Dù vậy, hãy kiểm tra bundle thực tế để xác nhận không thiếu file và checksum không thuộc một lần build trước.

### 5.3. Kiểm tra chữ ký và fingerprint

Với từng file đã ký, xác minh `.asc` đi cùng đúng file:

~~~bash
gpg --verify order-client-1.4.0.jar.asc order-client-1.4.0.jar
gpg --verify order-client-1.4.0.pom.asc order-client-1.4.0.pom
~~~

Lặp lại cho sources JAR, Javadoc JAR và mọi file được deploy.

Một thông báo `Good signature` mới chỉ chứng minh chữ ký khớp với public key đang được GPG sử dụng. Người đánh giá còn phải đối chiếu fingerprint của public key với fingerprint đã được dự án công bố hoặc xác nhận qua kênh tin cậy. Nếu khóa đúng về mặt kỹ thuật nhưng không phải khóa phát hành được ủy quyền, kết quả vẫn là NO-GO.

## 6. Cổng C — Đánh giá khả năng tiêu thụ bằng Maven

Một POM đúng cú pháp chưa chứng minh consumer có thể compile và chạy. Hãy kiểm tra dependency contract.

### 6.1. Đọc dependency tree của publisher

~~~bash
./mvnw dependency:tree -Dverbose
~~~

Đánh giá:

- Dependency mà public API expose có trên compile classpath.
- Dependency chỉ cần khi chạy được khai báo với scope phù hợp.
- Dependency được dùng trực tiếp không bị dựa ngầm vào một dependency bắc cầu.
- Không có dependency chỉ resolve được từ repository nội bộ.
- Version mediation không chọn version không tương thích.
- `optional` và `exclusions` có lý do và tài liệu rõ ràng.

Có thể bổ sung:

~~~bash
./mvnw dependency:analyze
~~~

Đọc kết quả như tín hiệu review, không phải phán quyết tự động. Reflection, service loader, generated code và framework có thể làm analyzer không nhận diện hết dependency được sử dụng.

### 6.2. Tạo consumer project bên ngoài reactor

Consumer verification phải nằm ngoài multi-module reactor của publisher và chỉ khai báo GAV public:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example.orders</groupId>
        <artifactId>order-client</artifactId>
        <version>1.4.0</version>
    </dependency>
</dependencies>
~~~

Không thêm thủ công dependency bắc cầu để làm consumer test pass. Nếu consumer phải khai báo thêm một thư viện mà publication cần cho API thông thường, hãy xem lại POM của release candidate.

Nếu version chưa được publish public, kiểm thử trước bằng repository staging/local repository có chứa đúng publication bundle. Sau khi Portal đạt trạng thái `PUBLISHED`, chạy lại consumer test từ Maven Central bằng local repository mới.

### 6.3. Dùng local repository sạch

Ví dụ chạy consumer bằng Maven local repository tạm:

~~~bash
./mvnw -f consumer-check/pom.xml \
  -Dmaven.repo.local=consumer-check/target/m2-repository \
  clean verify
~~~

Local repository mới giúp phát hiện trường hợp build chỉ thành công vì artifact đã được cài thủ công trong `~/.m2/repository` hoặc cache cũ. Không chạy `install:install-file` để chép riêng JAR vào repository sạch trước bài kiểm tra.

Consumer test cần có:

- Compile một đoạn code sử dụng public API.
- Chạy smoke test gọi ít nhất một luồng cần runtime dependency.
- Kiểm tra version được resolve trong dependency tree.
- Không phụ thuộc vào `mavenLocal()` hoặc repository private không được tài liệu hóa.

## 7. Cổng D — Đánh giá khả năng tiêu thụ bằng Gradle

Nếu project tuyên bố hỗ trợ consumer Gradle, hãy kiểm tra cả publication và cách Gradle resolve artifact.

### 7.1. Kiểm tra POM và Gradle Module Metadata

Gradle Maven Publish Plugin tạo POM cho từng publication. Chạy:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

Kiểm tra file `build/publications/mavenJava/pom-default.xml` và xác nhận GAV, dependency, scope, license, developers và SCM.

Nếu publication có Gradle Module Metadata, kiểm tra thêm file `.module`. Metadata Gradle có thể mô tả variant phong phú hơn POM, nhưng không thay thế POM đối với Maven consumer.

### 7.2. Kiểm tra dependency mapping

Với Gradle Java Library Plugin:

| Configuration | Ý nghĩa với consumer |
|---|---|
| `api` | Dependency xuất hiện trong public API; cần trên compile contract |
| `implementation` | Dependency nội bộ, vẫn cần cho runtime consumer |
| `compileOnly` | Cần để compile thư viện nhưng không tự truyền thành runtime dependency |
| `runtimeOnly` | Cần khi chạy |
| `testImplementation` | Chỉ phục vụ test của chính project |

Kiểm tra dependency insight:

~~~bash
./gradlew dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
~~~

Chạy thêm `dependencies` trên configuration phù hợp để xem graph tổng thể. Nếu public API dùng type từ dependency nhưng dependency không được export đúng, consumer Maven hoặc Gradle có thể compile thất bại.

### 7.3. Kiểm tra consumer Gradle độc lập

Tạo một project Gradle mới, chỉ khai báo dependency public của release candidate. Không thêm thủ công implementation dependency trừ khi tài liệu thư viện yêu cầu consumer làm vậy.

Chạy:

~~~bash
./gradlew clean build
~~~

Nếu release đã published, dùng repository Central public và Gradle cache mới. Nếu chưa publish, dùng staging/local Maven repository chứa đúng bundle. Ghi lại Gradle version, JDK và kết quả dependency resolution trong evidence manifest.

## 8. Cổng E — Đánh giá khả năng truy vết source và build

Khả năng truy vết trả lời câu hỏi: **file JAR này được tạo từ source nào, bởi build nào, với input nào và được publish trong deployment nào?**

POM SCM chỉ là một phần của bằng chứng. SCM URL và tag không chứng minh CI đã build đúng commit; cần nối source revision với workflow run và artifact digest.

### 8.1. Xác định source revision bất biến

Ghi lại:

- URL repository source.
- Release tag.
- Commit SHA đầy đủ mà tag trỏ tới.
- Trạng thái review/merge của commit.
- Người hoặc quy trình được phép tạo tag.
- Thời điểm tag được tạo.

Ví dụ kiểm tra bằng Git:

~~~bash
git rev-parse HEAD
git rev-parse "refs/tags/order-client-1.4.0^{commit}"
git show --no-patch --format=fuller order-client-1.4.0
~~~

Nếu tag trỏ tới commit khác với commit CI đã build, dừng release. Không dùng tên tag làm bằng chứng duy nhất vì tag có thể bị di chuyển nếu repository không bảo vệ.

### 8.2. Ghi nhận build environment và CI run

Release evidence cần cho biết:

- CI provider và workflow/job.
- Run ID hoặc URL đến run.
- Source repository và commit SHA.
- JDK vendor/version.
- Maven/Gradle version và wrapper distribution.
- Build plugin version.
- Các profile/flag ảnh hưởng đến artifact.
- Dependency lockfile hoặc version catalog nếu dự án sử dụng.
- Kết quả test và package.
- Runner hoặc builder identity ở mức có thể xác minh.

Không cần đưa toàn bộ log vào một file duy nhất. Có thể lưu link tới log đã được bảo vệ quyền truy cập và ghi run ID trong manifest.

### 8.3. Gắn artifact với digest

Tính SHA-256 cho từng file chính:

- Main JAR.
- POM.
- Sources JAR.
- Javadoc JAR.
- SBOM nếu có.
- Bundle ZIP nếu cần đối chiếu toàn bundle.

Digest là dấu nhận diện nội dung. Nếu hai file có cùng tên nhưng digest khác nhau, chúng không phải cùng một nội dung. Không chỉ ghi version hoặc tên file vào release record.

Ví dụ trên Linux/macOS:

~~~bash
sha256sum order-client-1.4.0.jar order-client-1.4.0.pom
~~~

Trên PowerShell:

~~~powershell
Get-FileHash order-client-1.4.0.jar -Algorithm SHA256
Get-FileHash order-client-1.4.0.pom -Algorithm SHA256
~~~

Sau khi upload, nếu tải artifact từ repository public, tính digest lần nữa và so sánh với digest của file đã review. Điều này xác nhận file public khớp với file release record.

## 9. Bổ sung SBOM và build provenance

SBOM và provenance tăng khả năng điều tra supply chain, nhưng không phải là sự thay thế cho POM, checksum hoặc GPG/PGP signature mà Central yêu cầu.

### 9.1. SBOM trả lời câu hỏi “có những thành phần nào?”

SBOM mô tả các component và dependency trong artifact hoặc sản phẩm. Tùy công cụ, SBOM có thể dùng định dạng CycloneDX hoặc SPDX.

Khi tự đánh giá SBOM:

- SBOM gắn với đúng version/GAV.
- Dependency list khớp với dependency graph được resolve.
- Có thể xác định direct/transitive dependency.
- Không chứa thông tin bí mật hoặc đường dẫn nội bộ không nên công khai.
- Có digest hoặc liên kết đủ rõ để xác định artifact mà SBOM mô tả.

SBOM không tự chứng minh ai đã build artifact hoặc source commit nào đã tạo ra nó.

### 9.2. Provenance trả lời câu hỏi “artifact được tạo ra như thế nào?”

SLSA provenance là thông tin có thể xác minh để nối artifact về nguồn, builder và quá trình tạo ra nó. Một provenance hữu ích nên gắn subject digest với source repository/revision, build definition, builder identity và các dependency/material quan trọng.

Kiểm tra:

- Subject trong attestation có digest trùng với JAR được phát hành.
- Source URI và commit SHA khớp release tag.
- Builder identity là CI platform được tổ chức tin cậy.
- Build invocation ID khớp CI run.
- Build definition phản ánh workflow/build config thực tế.
- Attestation có thể được xác minh bằng công cụ phù hợp.

Tham khảo [SLSA Provenance v1.2](https://slsa.dev/spec/v1.2/provenance). Nếu dùng GitHub Actions, [Artifact Attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) có thể tạo bằng chứng về nơi và cách binary được build. Attestation là lớp bằng chứng bổ sung; nó không thay thế GPG/PGP `.asc` của publication.

## 10. Nối release thành một chuỗi bằng chứng

Một release có khả năng truy vết nên tạo được chuỗi:

~~~mermaid
flowchart LR
    A["Git tag + commit SHA"] --> B["CI workflow + run ID"]
    B --> C["Build inputs + toolchain"]
    C --> D["JAR / POM / sources / Javadoc"]
    D --> E["SHA-256 + GPG signature"]
    D --> F["SBOM / provenance attestation"]
    E --> G["Central deployment ID"]
    F --> G
    G --> H["PUBLISHED GAV"]
    H --> I["Consumer verification"]
~~~

Mỗi mũi tên phải có bằng chứng. Ví dụ, một file manifest chỉ ghi commit SHA và GAV nhưng không có digest thì chưa chứng minh được JAR nào được build từ commit đó. Một chữ ký hợp lệ nhưng không có fingerprint được xác nhận cũng chưa chứng minh đúng publisher key.

### 10.1. Mẫu release evidence manifest

Tạo file `release-evidence.yml` và điền giá trị thực:

~~~yaml
release:
  groupId: org.example.orders
  artifactId: order-client
  version: 1.4.0
  namespace: org.example

source:
  repository: https://github.com/example/order-client
  tag: order-client-1.4.0
  commit: FULL_GIT_COMMIT_SHA

build:
  ciProvider: GitHub Actions
  workflow: release.yml
  runId: CI_RUN_ID
  jdk: "17"
  maven: "MAVEN_WRAPPER_VERSION"
  startedAt: "2026-11-30T08:00:00Z"

signing:
  publicKeyFingerprint: "AUTHORIZED_KEY_FINGERPRINT"
  verification: PASS

artifacts:
  - file: order-client-1.4.0.jar
    sha256: "SHA256_DIGEST"
  - file: order-client-1.4.0.pom
    sha256: "SHA256_DIGEST"
  - file: order-client-1.4.0-sources.jar
    sha256: "SHA256_DIGEST"
  - file: order-client-1.4.0-javadoc.jar
    sha256: "SHA256_DIGEST"

deployment:
  portalDeploymentId: "CENTRAL_DEPLOYMENT_ID"
  state: PUBLISHED
  publishedAt: "2026-11-30T08:20:00Z"

supplyChain:
  sbom: "PATH_OR_URI_TO_SBOM"
  provenance: "PATH_OR_URI_TO_ATTESTATION"
~~~

Đây là cấu trúc minh họa, không phải schema chính thức của Central. Thay mọi placeholder bằng dữ liệu có thể xác minh. Không đưa token, password, private key hoặc nội dung bí mật vào manifest.

## 11. Kiểm tra trạng thái deployment trên Central

Lưu deployment ID khi upload. Theo dõi đúng deployment thay vì chỉ dựa vào log của build.

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa | Kết quả tự đánh giá |
|---|---|---|
| `VALIDATING` | Portal đang kiểm tra bundle | Chưa có kết quả cuối |
| `VALIDATED` | Bundle đã qua validation và chờ publish nếu dùng user-managed | Chưa phải release public |
| `PUBLISHING` | Portal đang chuyển artifact lên Central | Chờ hoàn tất |
| `PUBLISHED` | Deployment đã được publish thành công | Có thể thực hiện public consumer verification |
| `FAILED` | Deployment gặp lỗi | Đọc lỗi, sửa và tạo deployment mới phù hợp |

`BUILD SUCCESS` và `VALIDATED` không đồng nghĩa với `PUBLISHED`. Central Publisher Maven Plugin mặc định có thể dừng sau khi deployment đã được validate; nếu quy trình dùng manual publishing thì cần người có quyền thực hiện publish trên Portal.

Sau khi trạng thái là `PUBLISHED`:

1. Kiểm tra GAV trên repository public.
2. Tải POM/JAR và so sánh digest với release evidence.
3. Xác minh signature và public key fingerprint.
4. Chạy consumer verification bằng local repository/cache sạch.
5. Ghi thời điểm public verification và kết quả vào release record.

Tham khảo [Central Publisher API](https://central.sonatype.org/publish/publish-portal-api/) để hiểu deployment ID và trạng thái deployment.

## 12. Scorecard tự đánh giá 100 điểm

Dùng scorecard sau để đánh giá release candidate. Mỗi tiêu chí có thể nhận toàn bộ điểm, một phần điểm hoặc 0 điểm. Chỉ chấm khi có bằng chứng.

### 12.1. Độ đúng metadata và bundle — 30 điểm

| Tiêu chí | Điểm tối đa | Bằng chứng |
|---|---:|---|
| GAV khớp namespace, release tag và version không phải SNAPSHOT | 6 | POM, namespace, Git tag |
| Sáu trường metadata bắt buộc đúng và có giá trị thật | 8 | POM cuối cùng |
| Dependency metadata và packaging chính xác | 4 | POM, dependency graph |
| Main JAR, POM, sources và Javadoc đúng version | 4 | Danh sách bundle và file inspection |
| Checksum bắt buộc hợp lệ | 4 | `.md5`, `.sha1`, checksum verification |
| GPG/PGP signature hợp lệ và fingerprint được xác nhận | 4 | `.asc`, GPG output, fingerprint |

### 12.2. Khả năng tiêu thụ — 35 điểm

| Tiêu chí | Điểm tối đa | Bằng chứng |
|---|---:|---|
| Dependency trực tiếp, bắc cầu và scope được khai báo đúng | 8 | POM, `dependency:tree` |
| Maven consumer độc lập compile thành công | 8 | Consumer project và log |
| Maven consumer chạy runtime smoke test thành công | 6 | Test output |
| Gradle consumer resolve/compile được nếu dự án hỗ trợ Gradle | 5 | Gradle consumer log |
| Không phụ thuộc repository private hoặc local install ngoài tài liệu | 4 | Consumer settings và clean cache test |
| Sources/Javadoc và public API tương ứng với binary | 4 | Sources/Javadoc inspection |

Nếu project không tuyên bố hỗ trợ Gradle consumer, ghi `N/A` và phân bổ lại 5 điểm theo chính sách đánh giá nội bộ đã thống nhất trước khi chấm. Không tự loại tiêu chí sau khi đã thấy kết quả thất bại.

### 12.3. Khả năng truy vết — 35 điểm

| Tiêu chí | Điểm tối đa | Bằng chứng |
|---|---:|---|
| Source repository, protected tag và commit SHA đầy đủ | 8 | Git record |
| CI workflow/run ID, JDK, build tool và plugin versions | 6 | CI log, wrapper, manifest |
| SHA-256 của artifact khớp release evidence | 6 | Digest report |
| Signing key fingerprint được xác minh độc lập | 5 | Public key fingerprint và GPG output |
| Central deployment ID và trạng thái cuối `PUBLISHED` | 5 | Portal/API record |
| SBOM hoặc provenance attestation có thể xác minh | 5 | SBOM/attestation |

Nếu chưa có SBOM/provenance, ghi `NOT PROVIDED` và không nhận điểm mục này. Đây là bằng chứng tăng cường, không phải yêu cầu thay thế các cổng bắt buộc của Central.

### 12.4. Ngưỡng quyết định nội bộ

| Điểm | Đánh giá | Quyết định |
|---|---|---|
| 90–100 | Hồ sơ tốt, ít khoảng trống | Có thể GO nếu tất cả hard gate PASS |
| 80–89 | Còn thiếu bằng chứng hoặc kiểm tra phụ | NO-GO cho đến khi khắc phục |
| Dưới 80 | Release chưa đủ tin cậy | NO-GO |
| Bất kỳ điểm nào nhưng hard gate FAIL | Vi phạm yêu cầu bắt buộc hoặc lỗi nghiêm trọng | NO-GO |

Không dùng điểm tổng để bù cho hard gate. Ví dụ, release được 96/100 nhưng thiếu chữ ký `.asc` cho JAR vẫn là NO-GO.

## 13. Hard gate — điều kiện bắt buộc trước khi GO

Đánh dấu từng mục `PASS`, `FAIL` hoặc `NOT VERIFIED`:

**Metadata và bundle**

- [ ] GAV thuộc namespace được phép publish.
- [ ] Version là release version, không kết thúc bằng `-SNAPSHOT`.
- [ ] POM có đủ `name`, `description`, `url`, `licenses`, `developers`, `scm`.
- [ ] POM trong bundle đúng với POM đã review.
- [ ] Sources JAR và Javadoc JAR có mặt với component packaging khác `pom`.
- [ ] `.md5` và `.sha1` hợp lệ cho file được deploy.
- [ ] Mỗi file được deploy có `.asc` hợp lệ.
- [ ] Fingerprint khóa ký khớp khóa được dự án ủy quyền.

**Khả năng tiêu thụ**

- [ ] Dependency contract phản ánh đúng nhu cầu compile/runtime.
- [ ] Dependency quan trọng resolve từ repository public.
- [ ] Maven consumer độc lập compile và chạy được.
- [ ] Không có dependency private/local bị bỏ sót.
- [ ] Gradle consumer pass nếu project tuyên bố hỗ trợ Gradle.

**Truy vết và publication**

- [ ] Tag release trỏ đúng commit đã được review.
- [ ] CI run build đúng commit đó.
- [ ] Artifact digest được ghi lại và khớp file đã review.
- [ ] Deployment ID được lưu.
- [ ] Trạng thái Portal là `PUBLISHED` trước khi đánh dấu release hoàn tất.
- [ ] Không có secret hoặc private key trong bundle, log công khai hay evidence manifest.

Nếu bất kỳ yêu cầu bắt buộc nào `FAIL` hoặc `NOT VERIFIED`, quyết định là NO-GO. Với tiêu chí consumer hoặc traceability do tổ chức quy định, cũng áp dụng hard gate tương ứng.

## 14. Bài tập đánh giá một release candidate

Một nhóm chuẩn bị phát hành `org.example.orders:order-client:1.4.0`. Họ cung cấp các bằng chứng:

- POM có GAV đúng, `name`, `description`, `url`, `licenses`, `scm`, nhưng thiếu `developers`.
- Main JAR và POM có trong bundle; sources JAR và Javadoc JAR được tạo từ build.
- Có `.md5`, `.sha1` cho các file.
- Có `.asc` cho POM và main JAR, nhưng không có `.asc` cho sources JAR và Javadoc JAR.
- `mvn verify` chạy thành công trên runner.
- Consumer Maven độc lập compile được nhưng runtime test thất bại vì thiếu HTTP transport dependency.
- Git tag `order-client-1.4.0` trỏ tới commit `abc...123`; CI log ghi commit `def...789`.
- Release manifest có SHA-256 của JAR nhưng không có digest POM.
- GPG báo `Good signature`, nhưng fingerprint không được đối chiếu với khóa đã công bố.
- Central deployment đang ở trạng thái `VALIDATED`.

Hãy thực hiện:

1. Đánh dấu từng hard gate `PASS`, `FAIL` hoặc `NOT VERIFIED`.
2. Chấm điểm ba nhóm metadata, consumability và traceability.
3. Xác định các lỗi nào có thể sửa bằng cách build lại.
4. Xác định bằng chứng nào cần lấy từ Git, CI hoặc key owner.
5. Đưa ra quyết định GO/NO-GO và giải thích.
6. Viết danh sách việc cần hoàn thành trước khi tạo deployment mới.
7. Sau khi release đạt `PUBLISHED`, mô tả phép kiểm tra public consumer cần chạy.

**Kết luận mong đợi:** release candidate này phải là NO-GO. Thiếu developer metadata và chữ ký của hai file là lỗi hard gate; runtime consumer test thất bại; tag và CI commit không khớp; fingerprint chưa được xác minh; deployment mới chỉ `VALIDATED`, chưa phải `PUBLISHED`. Điểm tổng không thể bù các lỗi này.

## 15. Mẫu báo cáo tự đánh giá

Có thể dùng mẫu ngắn sau cho mỗi release:

~~~markdown
# Release Readiness Review

- GAV:
- Namespace:
- Git tag:
- Commit SHA:
- CI run:
- Central deployment ID:
- Portal state:

## Scores

- Metadata and bundle: /30
- Consumer compatibility: /35
- Traceability: /35
- Total: /100

## Hard gates

- Metadata: PASS / FAIL / NOT VERIFIED
- Bundle files: PASS / FAIL / NOT VERIFIED
- Checksums: PASS / FAIL / NOT VERIFIED
- Signatures and fingerprint: PASS / FAIL / NOT VERIFIED
- Maven consumer: PASS / FAIL / NOT VERIFIED
- Gradle consumer: PASS / FAIL / NOT VERIFIED / N/A
- Source-to-build link: PASS / FAIL / NOT VERIFIED
- Deployment published: PASS / FAIL / NOT VERIFIED

## Evidence

- POM:
- Bundle listing:
- Dependency tree:
- Consumer logs:
- Digest report:
- Signature verification:
- Provenance / SBOM:
- Portal deployment record:

## Open issues

- ...

## Decision

GO / NO-GO

Reviewer:
Reviewed at:
~~~

Báo cáo phải giữ được bằng chứng hoặc đường dẫn tới bằng chứng. Không ghi `PASS` nếu chỉ có một người xác nhận bằng lời.

## 16. Câu hỏi tự kiểm tra

1. Vì sao `BUILD SUCCESS` chưa chứng minh deployment đã publish?
2. Sáu trường metadata nào bắt buộc phải có trong POM?
3. File nào cần checksum và file nào cần chữ ký `.asc`?
4. Vì sao một POM đúng cú pháp vẫn có thể khiến consumer runtime thất bại?
5. Consumer test sạch giúp phát hiện vấn đề nào mà publisher build không phát hiện?
6. Vì sao SCM tag chưa đủ để chứng minh JAR được tạo từ commit tương ứng?
7. Digest SHA-256 nối artifact với release record như thế nào?
8. `Good signature` khác gì với việc xác minh fingerprint khóa phát hành?
9. SBOM khác provenance ở câu hỏi mà chúng trả lời như thế nào?
10. Vì sao `VALIDATED` không đồng nghĩa với `PUBLISHED`?
11. Một release đạt 95 điểm nhưng thiếu một `.asc` bắt buộc có được GO không?
12. Bằng chứng tối thiểu nào cần lưu để điều tra một artifact sau sáu tháng?

**Yêu cầu trả lời:** mỗi câu cần gắn với một bằng chứng hoặc bước kiểm tra cụ thể. Không trả lời bằng cách chỉ nhắc lại định nghĩa.

## Tài liệu tham khảo chính thức

- [Sonatype — Requirements for Publishing](https://central.sonatype.org/publish/requirements/) — POM metadata, sources/Javadoc, checksums và GPG/PGP signatures.
- [Sonatype — Publishing with the Central Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — tạo bundle, validation, auto publish và trạng thái chờ publish.
- [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — deployment ID và trạng thái deployment.
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — dependency graph, scope và mediation.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — POM được tạo và publication.
- [SLSA — Provenance v1.2](https://slsa.dev/spec/v1.2/provenance) — dữ liệu xác minh source, builder và cách artifact được tạo.
- [GitHub Actions — Artifact Attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) — tạo build provenance và SBOM attestation.

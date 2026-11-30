# Kiểm tra tọa độ, tên tệp và phiên bản nhất quán trong toàn bộ gói

Một deployment bundle có thể chứa nhiều tệp nhưng tất cả phải mô tả **cùng một bản phát hành**. Nếu POM ghi `org.acme.libs:vector-core:1.2.0` nhưng thư mục lại là `1.2.1`, hoặc JAR mang tên `vector-core-1.2.0.jar` trong khi tệp chữ ký được tạo cho một nội dung khác, người tiêu thụ có thể tải nhầm hoặc không thể xác minh artifact. Central Publisher Portal kiểm tra cấu trúc bundle và các thành phần bắt buộc trước khi cho phép publish.

Trong chương **Gói triển khai** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này hướng dẫn kiểm tra nhất quán từ tọa độ GAV đến đường dẫn Maven Repository Layout, tên tệp, classifier, extension, POM, phiên bản, checksum và chữ ký. Các ví dụ dùng một thư viện JVM minh họa; khi phát hành thật, thay bằng GAV và danh sách artifact đã được xác minh của dự án.

## 1. Bundle là gì và vì sao cần kiểm tra toàn bộ?

**Deployment bundle** là một archive chứa các component và tệp đi kèm cần thiết cho một lần phát hành. Central Publisher Portal chấp nhận archive theo các định dạng phổ biến như ZIP hoặc TAR.GZ; cấu trúc bên trong phải tuân theo Maven Repository Layout. Một archive có thể chứa nhiều component, nhưng mỗi component phải nằm đúng nhánh groupId/artifactId/version.

Bundle không phải một ZIP tùy ý chứa source code và file build. Khi giải nén, Portal phải tìm thấy các tệp theo đường dẫn mà Maven/Gradle có thể phân giải từ tọa độ. Nếu archive bọc thêm một thư mục ngoài không nằm trong layout, tên tệp sai hoặc thiếu metadata, validation có thể thất bại.

Các kiểm tra cần trả lời đồng thời:

- POM, đường dẫn và tên file có cùng GAV không?
- Tên file có đúng extension và classifier không?
- Mọi tệp thuộc cùng release có cùng version không?
- Artifact chính, sources, Javadoc và các file phụ có đúng nội dung không?
- Checksum và chữ ký có khớp với từng tệp gốc không?
- Bundle có đủ metadata và không chứa file ngoài dự kiến không?

**Không kiểm tra riêng từng file rồi kết luận bundle hợp lệ.** Tính nhất quán chỉ được xác nhận khi toàn bộ cây thư mục, tên tệp, nội dung và các file xác minh khớp với nhau.

## 2. Từ GAV đến đường dẫn Maven Repository Layout

Tọa độ thông dụng của một component là:

~~~text
groupId:artifactId:version
~~~

Giả sử thư viện ví dụ có GAV:

~~~text
org.acme.libs:vector-core:1.2.0
~~~

Maven chuyển groupId thành đường dẫn bằng cách thay dấu chấm `.` bằng dấu gạch chéo `/`:

~~~text
org.acme.libs  ->  org/acme/libs
~~~

Sau đó ghép artifactId và version:

~~~text
<repository-root>/
  org/acme/libs/
    vector-core/
      1.2.0/
        vector-core-1.2.0.pom
        vector-core-1.2.0.jar
~~~

Quy tắc tổng quát:

~~~text
<groupId đổi dấu chấm thành slash>/<artifactId>/<version>/
    <artifactId>-<version>.<extension>
~~~

Nếu artifact có classifier:

~~~text
<groupId path>/<artifactId>/<version>/
    <artifactId>-<version>-<classifier>.<extension>
~~~

Ví dụ:

| GAV / thuộc tính | Giá trị |
| --- | --- |
| groupId | `org.acme.libs` |
| groupId path | `org/acme/libs` |
| artifactId | `vector-core` |
| version | `1.2.0` |
| extension chính | `jar` |
| classifier | Không có với JAR chính; `sources` hoặc `javadoc` với artifact phụ |

Với GAV này, thư mục version phải là `1.2.0`, không phải `v1.2.0`, `1.2`, `1.2.0-release` hay một giá trị khác với POM. Tên file dùng dấu gạch nối giữa artifactId và version; không chèn groupId vào tên file theo quy tắc Maven Repository Layout.

Maven Repository Layout cũng quy định vị trí POM, artifact classifier, chữ ký `.asc` và checksum. Xem [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html).

## 3. Kiểm tra tên file: extension và classifier

Một file artifact được nhận diện bằng nhiều thuộc tính: groupId, artifactId, version, classifier (nếu có) và extension. Trong tên file Maven, classifier nằm sau version và trước extension.

Với `vector-core:1.2.0`, các tên hợp lệ trong ví dụ:

| Tên file | Classifier | Extension | Vai trò |
| --- | --- | --- | --- |
| `vector-core-1.2.0.jar` | Không có | `jar` | Binary chính |
| `vector-core-1.2.0.pom` | Không có | `pom` | Metadata Maven |
| `vector-core-1.2.0-sources.jar` | `sources` | `jar` | Mã nguồn |
| `vector-core-1.2.0-javadoc.jar` | `javadoc` | `jar` | Tài liệu API |
| `vector-core-1.2.0-tests.jar` | `tests` | `jar` | Artifact test nếu dự án chủ động phát hành |
| `vector-core-1.2.0-linux-x86_64.jar` | `linux-x86_64` | `jar` | Biến thể theo nền tảng nếu dự án công bố |

Một số tên sai thường gặp:

| Tên sai | Lý do |
| --- | --- |
| `vector-core.jar` | Thiếu version |
| `vector-core-1.2.jar` | Version không khớp release |
| `vector-core-sources-1.2.0.jar` | Classifier nằm sai vị trí |
| `vector-core-1.2.0.jar.sources` | Extension/classifier không theo layout Maven |
| `org.acme.libs-vector-core-1.2.0.jar` | Đưa groupId vào tên file không theo layout chuẩn |
| `vector-core-1.2.0-v2.jar` | `v2` bị hiểu là classifier; nếu đó là version thì tên và thư mục đang sai |

Không suy classifier từ tên thư mục hoặc nội dung JAR. Nó phải được khai báo/đính kèm có chủ đích trong publication. Một classifier mới cũng không tạo một version mới: `vector-core-1.2.0-sources.jar` vẫn thuộc cùng GAV `org.acme.libs:vector-core:1.2.0`.

## 4. Đối chiếu POM với đường dẫn và tên artifact

POM là metadata có tọa độ của chính nó. Với artifact chính `vector-core-1.2.0.jar`, POM tương ứng là `vector-core-1.2.0.pom` trong cùng thư mục version. Bên trong POM phải có các giá trị GAV khớp với đường dẫn:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.acme.libs</groupId>
    <artifactId>vector-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>
    <name>Vector Core</name>
    <description>Core vector operations for JVM applications.</description>
    <url>https://example.org/vector-core</url>
</project>
~~~

Ví dụ trên chỉ minh họa các trường liên quan tọa độ; POM thực tế cần bổ sung metadata bắt buộc khác như license, developers và SCM theo yêu cầu của Central.

Kiểm tra bốn lớp sau:

1. **Đường dẫn:** `org/acme/libs/vector-core/1.2.0/`.
2. **Tên POM:** `vector-core-1.2.0.pom`.
3. **Nội dung POM:** `groupId=org.acme.libs`, `artifactId=vector-core`, `version=1.2.0`.
4. **Tên artifact:** mọi file cùng component phải mang `vector-core-1.2.0` và classifier/extension hợp lý.

Nếu một trong bốn lớp lệch nhau, người tiêu thụ có thể tìm đúng đường dẫn nhưng nhận POM mô tả tọa độ khác, hoặc công cụ không tìm được artifact theo dependency khai báo. Đừng chỉ đổi tên file để khớp thư mục nếu POM hoặc binary thực chất được build từ version khác; hãy sửa nguồn cấu hình version rồi tạo lại toàn bộ publication.

## 5. Phiên bản release phải nhất quán

Một release version cần đồng nhất trong:

- `version` của POM.
- Tên thư mục version trong bundle.
- Tên file POM và artifact chính.
- Tên sources/Javadoc và artifact classifier.
- Tên chữ ký `.asc` và checksum sidecar của từng file.
- Tag release, release notes và phiên bản được cấu hình trong Maven/Gradle.
- Thông tin build/provenance được lưu cho lần phát hành.

Ví dụ, nếu release là `1.2.0`, không được trộn `1.2.0`, `1.2.0-SNAPSHOT` và `1.2.1` trong cùng một bộ file chỉ vì các file được tạo ở những bước build khác nhau.

**Maven Central không nhận release version kết thúc bằng `-SNAPSHOT`.** SNAPSHOT dành cho phiên bản đang phát triển và dùng quy tắc lưu trữ riêng trong repository hỗ trợ snapshot. Khi chuẩn bị release, cần đặt version cố định, không phải version động hoặc snapshot.

Ví dụ nhất quán:

~~~text
POM version:                 1.2.0
Version directory:           1.2.0/
Main JAR:                    vector-core-1.2.0.jar
Sources JAR:                 vector-core-1.2.0-sources.jar
Javadoc JAR:                 vector-core-1.2.0-javadoc.jar
Git release tag:             vector-core-1.2.0
~~~

Một dấu hiệu lỗi là POM đã được tạo trước khi version thay đổi nhưng JAR được build lại sau đó. Khi đổi version, phải tạo lại POM, artifacts, chữ ký và checksum từ cùng một trạng thái source/build. Không tái sử dụng `.asc` hoặc checksum cũ cho file mới dù tên file không đổi.

## 6. Cấu trúc bundle hoàn chỉnh cho một component

Với thư viện JAR thông thường, Central yêu cầu POM, JAR chính, sources JAR và Javadoc JAR. Mỗi artifact được phát hành phải có chữ ký PGP/GPG và checksum theo yêu cầu. Ví dụ dưới đây là một bộ tối thiểu minh họa cho component `org.acme.libs:vector-core:1.2.0`:

~~~text
bundle.zip
└── org/
    └── acme/
        └── libs/
            └── vector-core/
                └── 1.2.0/
                    ├── vector-core-1.2.0.pom
                    ├── vector-core-1.2.0.pom.asc
                    ├── vector-core-1.2.0.pom.md5
                    ├── vector-core-1.2.0.pom.sha1
                    ├── vector-core-1.2.0.jar
                    ├── vector-core-1.2.0.jar.asc
                    ├── vector-core-1.2.0.jar.md5
                    ├── vector-core-1.2.0.jar.sha1
                    ├── vector-core-1.2.0-sources.jar
                    ├── vector-core-1.2.0-sources.jar.asc
                    ├── vector-core-1.2.0-sources.jar.md5
                    ├── vector-core-1.2.0-sources.jar.sha1
                    ├── vector-core-1.2.0-javadoc.jar
                    ├── vector-core-1.2.0-javadoc.jar.asc
                    ├── vector-core-1.2.0-javadoc.jar.md5
                    └── vector-core-1.2.0-javadoc.jar.sha1
~~~

Đối với component có `packaging=pom` như BOM hoặc parent POM, không có JAR chính; yêu cầu sources/Javadoc áp dụng cho dự án có packaging khác `pom`. Nếu publication chứa nhiều module, mỗi component phải có thư mục groupId/artifactId/version và bộ file riêng theo tọa độ của nó.

Central yêu cầu `.md5` và `.sha1`; `.sha256` và `.sha512` được hỗ trợ nhưng không bắt buộc theo tài liệu yêu cầu hiện hành. Mỗi file gốc được phát hành cần file chữ ký `.asc` tương ứng. Các file `.asc` không cần checksum sidecar; file checksum cũng không cần file chữ ký `.asc`. Xem [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/).

## 7. Kiểm tra chữ ký và checksum theo đúng file

Mỗi chữ ký và checksum phải gắn với **đúng nội dung byte** của file tương ứng. Tên file có thể đúng nhưng chữ ký vẫn sai nếu JAR được build lại sau khi ký.

Ví dụ các cặp:

~~~text
vector-core-1.2.0.jar       <-> vector-core-1.2.0.jar.asc
vector-core-1.2.0.jar       <-> vector-core-1.2.0.jar.md5
vector-core-1.2.0.jar       <-> vector-core-1.2.0.jar.sha1

vector-core-1.2.0.pom      <-> vector-core-1.2.0.pom.asc
vector-core-1.2.0.pom      <-> vector-core-1.2.0.pom.md5
vector-core-1.2.0.pom      <-> vector-core-1.2.0.pom.sha1
~~~

Lặp lại tương tự cho sources, Javadoc và các artifact phụ khác.

### 7.1. Kiểm tra checksum

Checksum sidecar chứa giá trị hex của checksum file. Tính lại từ file gốc và so sánh với nội dung `.md5`/`.sha1`. Ví dụ Linux:

~~~bash
md5sum vector-core-1.2.0.jar
sha1sum vector-core-1.2.0.jar
sha256sum vector-core-1.2.0.jar
~~~

Giá trị tính lại phải khớp với giá trị trong sidecar tương ứng. SHA-256 có thể được dùng thêm để kiểm tra nội bộ ngay cả khi sidecar SHA-256 không phải yêu cầu bắt buộc. Không dùng checksum của một file khác có tên gần giống hoặc copy sidecar từ lần build trước.

### 7.2. Kiểm tra chữ ký PGP

Ví dụ:

~~~bash
gpg --verify vector-core-1.2.0.jar.asc vector-core-1.2.0.jar
gpg --verify vector-core-1.2.0.pom.asc vector-core-1.2.0.pom
~~~

Chữ ký hợp lệ chỉ có ý nghĩa khi public key/fingerprint được xác minh thuộc đúng publisher. Kiểm tra thêm nguồn công bố fingerprint theo chính sách dự án. Không chỉ nhìn thông báo `Good signature` rồi kết luận artifact an toàn hoặc chắc chắn được build từ source dự kiến; chữ ký chứng minh tệp khớp với khóa ký, không thay thế provenance và review.

Nếu sửa bất kỳ file gốc nào sau khi tạo chữ ký/checksum, phải tạo lại chữ ký và checksum cho file mới. Không sửa POM, JAR hoặc sources/Javadoc sau bước ký.

## 8. Nhiều component trong cùng một bundle

Một lần upload có thể chứa nhiều component. Ví dụ một dự án phát hành hai module:

~~~text
org.acme.libs:vector-core:1.2.0
org.acme.libs:vector-adapter:1.2.0
~~~

Cấu trúc:

~~~text
org/
└── acme/
    └── libs/
        ├── vector-core/
        │   └── 1.2.0/
        │       ├── vector-core-1.2.0.pom
        │       ├── vector-core-1.2.0.jar
        │       └── ...
        └── vector-adapter/
            └── 1.2.0/
                ├── vector-adapter-1.2.0.pom
                ├── vector-adapter-1.2.0.jar
                └── ...
~~~

Mỗi component có artifactId và bộ POM/artifact/signature/checksum riêng. Không đặt cả hai JAR trong cùng thư mục version với tên chung, và không dùng một POM làm metadata cho nhiều artifactId khác nhau.

Với multi-module build, kiểm tra các module có version đồng nhất theo thiết kế hay có version độc lập. Nếu `vector-core` là `1.2.0` còn `vector-adapter` là `2.0.0`, cấu trúc phải phản ánh đúng từng version. Không lấy một biến version toàn cục rồi áp dụng lên tất cả nếu publication thực tế dùng version khác nhau.

Archive có thể chứa nhiều component nhưng không có nghĩa mọi component phải có cùng artifactId hoặc cùng version. Điều kiện là mỗi nhánh riêng phải hợp lệ và tất cả metadata/tệp của chính nhánh đó phải nhất quán.

## 9. Kiểm tra archive trước khi upload

Central Publisher Portal hỗ trợ archive như ZIP và TAR.GZ. Theo tài liệu upload hiện hành, giới hạn archive là **1 GB**; mỗi publishing request upload một archive, và archive có thể chứa nhiều component. Archive phải giải nén được và tuân thủ Maven Repository Layout. Xem [Sonatype — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/).

### 9.1. Kiểm tra định dạng và khả năng giải nén

Với ZIP:

~~~bash
unzip -t bundle.zip
unzip -Z1 bundle.zip
~~~

Với TAR.GZ:

~~~bash
tar -tzf bundle.tar.gz
~~~

Kiểm tra:

- Archive mở được và không bị hỏng.
- Kích thước nhỏ hơn giới hạn được Portal công bố.
- Đường dẫn đầu tiên bên trong là groupId đã đổi dấu chấm thành slash; không có thư mục wrapper không cần thiết.
- Không có path traversal, đường dẫn tuyệt đối hoặc file ngoài release.
- Mọi component nằm trong đúng nhánh artifact/version.

### 9.2. Kiểm tra danh sách file đã giải nén

Giải nén vào thư mục staging sạch, sau đó liệt kê:

~~~bash
find staging -type f -print | sort
~~~

Đối chiếu danh sách với manifest release dự kiến. Không dùng thư mục `target/` hoặc `build/` làm bundle root một cách mù quáng; chúng thường chứa báo cáo test, file tạm, log, file debug hoặc output của các plugin khác. Chỉ copy đúng các file cần publish theo danh sách cho phép.

Nếu archive có thêm thư mục như `release/`, `dist/`, `bundle/` ở ngoài groupId path, cần kiểm tra xem khi giải nén Portal có nhìn thấy groupId path ngay dưới root không. Một archive có thể giải nén thành công nhưng vẫn sai cấu trúc.

## 10. Kiểm tra POM và nội dung artifact

Ngoài tên file, cần xem metadata bên trong:

- POM có đúng GAV và packaging không?
- POM có `name`, `description`, `url`, license, developers và SCM theo yêu cầu Central không?
- Dependencies trong POM có đủ để người dùng resolve dependency bắc cầu không?
- Sources JAR có source tương ứng với binary?
- Javadoc JAR có tài liệu của API đã phát hành?
- JAR chính có class/package dự kiến và không chứa file secret hoặc output build nhầm?
- Artifact classifier có mô tả đúng biến thể và tương thích với tài liệu tiêu thụ?

Các lệnh kiểm tra gợi ý:

~~~bash
jar tf staging/org/acme/libs/vector-core/1.2.0/vector-core-1.2.0.jar
jar tf staging/org/acme/libs/vector-core/1.2.0/vector-core-1.2.0-sources.jar
jar tf staging/org/acme/libs/vector-core/1.2.0/vector-core-1.2.0-javadoc.jar
~~~

Để đọc POM đã giải nén, dùng:

~~~bash
sed -n '1,220p' staging/org/acme/libs/vector-core/1.2.0/vector-core-1.2.0.pom
~~~

Nếu có JAR/ZIP được tạo từ dữ liệu người dùng hoặc build script phức tạp, cần kiểm tra thêm nội dung nested archive và resource. Tên file đúng không bảo đảm nội dung đúng.

## 11. Quy trình kiểm tra trước khi gửi Central Publisher Portal

Có thể chia preflight thành các cổng:

~~~mermaid
flowchart TD
    A["Chốt GAV và release version"] --> B["Tạo POM và artifact"]
    B --> C["Tạo sources/Javadoc và artifact phụ"]
    C --> D["Ký từng file gốc và tạo checksum"]
    D --> E["Xếp file theo Maven Repository Layout"]
    E --> F["Kiểm tra POM, path, filename và version"]
    F --> G{"Tất cả nhất quán?"}
    G -- "Không" --> X["Dừng, sửa cấu hình và tạo lại bundle"]
    G -- "Có" --> H["Kiểm tra archive và danh sách file"]
    H --> I["Upload archive lên Central Portal"]
    I --> J["Theo dõi Validation Results"]
    J --> K{"Validation đạt?"}
    K -- "Không" --> X
    K -- "Có" --> L["Publish Component"]
    L --> M["Kiểm tra artifact đã công bố"]
~~~

Checklist preflight thực tế:

1. Chốt `groupId`, `artifactId`, `version` và xác nhận namespace cho phép groupId đó.
2. Tạo POM từ đúng release configuration.
3. Tạo JAR chính, sources JAR, Javadoc JAR và các artifact phụ đã định nghĩa.
4. Kiểm tra nội dung POM, đặc biệt GAV và metadata bắt buộc.
5. Tạo chữ ký `.asc` và checksum `.md5`, `.sha1` cho các file cần thiết.
6. Đối chiếu từng file gốc với sidecar tương ứng.
7. Đặt tất cả vào đúng groupId/artifactId/version path.
8. Kiểm tra archive có thể giải nén và danh sách file khớp manifest.
9. Chỉ upload archive đã qua preflight.
10. Xem Validation Results trong Portal; xử lý từng lỗi trước khi gửi deployment mới.

Portal validation không thay thế bước kiểm tra nội bộ. Nếu validation thất bại, đọc lỗi, sửa source/build/publication rồi tạo bundle mới. Không sửa trực tiếp một vài file trong archive cũ mà không tạo lại checksum/chữ ký liên quan.

## 12. Những khác biệt giữa Maven plugin và bundle tự tạo

Nếu dùng `central-publishing-maven-plugin`, plugin có thể tạo checksum cho các file thuộc bundle; tài liệu plugin cho biết mặc định tạo các checksum được hỗ trợ. Tuy nhiên, plugin **không tạo mọi prerequisite** cho một bundle hợp lệ: dự án vẫn phải cấu hình tạo sources/Javadoc, ký GPG/PGP và cung cấp POM metadata bắt buộc. Xem [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

Nếu dùng Gradle hoặc tự đóng gói archive, trách nhiệm kiểm tra file nằm trong build pipeline của dự án. Không giả định plugin publish sẽ tự sửa tên artifact, tự đồng bộ version hoặc tự tạo nội dung POM đúng. Cần xem chính xác file nào được task publish tạo ra và file nào thực sự được đưa vào archive.

Một số build plugin có thể sinh checksum cho chính file chữ ký `.asc`; các file checksum bổ sung này thường không cần cho Maven Central và làm tăng số lượng file. Rà soát output để tránh file thừa, nhưng không bỏ các checksum bắt buộc của artifact gốc. Xem [Sonatype — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/).

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Portal không tìm thấy component trong archive | Sai thư mục groupId/artifactId/version hoặc có thư mục wrapper dư | Kiểm tra cây sau giải nén và đối chiếu Maven Repository Layout |
| POM coordinates không khớp đường dẫn | Build dùng version/group khác với tên thư mục | Sửa nguồn cấu hình GAV và tạo lại POM/bundle |
| Thiếu sources hoặc Javadoc | Plugin tạo source/docs chưa chạy hoặc artifact chưa attach | Cấu hình build tạo đúng classifier rồi tạo lại chữ ký/checksum |
| Thiếu `.md5` hoặc `.sha1` | Chưa tạo sidecar bắt buộc cho file gốc | Tạo checksum đúng nội dung cho từng file được phát hành |
| Chữ ký không hợp lệ | File bị sửa sau ký, ký nhầm file hoặc khóa không đúng | Build lại, ký lại và xác minh fingerprint |
| Tên classifier sai | Đặt classifier sau extension hoặc không khớp publication | Dùng mẫu `artifactId-version-classifier.extension` |
| Có `-SNAPSHOT` trong release | Version chưa chuyển sang release | Chốt version release và build lại toàn bộ |
| Một component trong multi-module bundle bị lỗi | Module có GAV hoặc sidecar riêng chưa đầy đủ | Kiểm tra từng component theo manifest độc lập |
| Bundle quá lớn hoặc không mở được | Archive vượt giới hạn hoặc file ZIP/TAR.GZ hỏng | Kiểm tra dung lượng, tạo archive lại và chạy lệnh test |
| Có file không mong muốn trong bundle | Đóng gói toàn bộ `target/`/`build/` hoặc workspace | Dùng staging directory sạch, copy theo danh sách allowlist |
| POM trong bundle cũ hơn JAR | POM không được tạo lại sau khi đổi version | Tạo POM và artifact từ cùng release state |
| Sidecar vẫn tồn tại nhưng hash không khớp | File gốc được build lại sau khi checksum | Tính lại checksum và ký lại sau khi nội dung đã ổn định |

## 14. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập.** Một nhóm chuẩn bị phát hành `com.acme.platform:vector-client:2.3.0`. Bundle hiện tại có các file:

~~~text
com/acme/platform/vector-client/2.3.0/
  vector-client-2.3.0.pom
  vector-client-2.3.0.jar
  vector-client-2.3.0-sources.jar
  vector-client-2.3.1-javadoc.jar
  vector-client-2.3.0.jar.asc
  vector-client-2.3.0.pom.asc
  vector-client-2.3.0.jar.sha1
  vector-client-2.3.0.pom.sha1
~~~

Hãy thực hiện:

1. Tìm các điểm không nhất quán giữa POM, thư mục và tên file.
2. Liệt kê các file bắt buộc còn thiếu theo yêu cầu Central.
3. Kiểm tra version trong POM và nội dung JAR có cùng release không.
4. Tạo lại sources/Javadoc nếu cần, sau đó tạo chữ ký và checksum cho từng file gốc.
5. Tạo manifest bundle và xác minh từng đường dẫn, tên file, sidecar.
6. Kiểm tra archive giải nén được và không có thư mục wrapper thừa.
7. Viết báo cáo preflight `PASS/FAIL` cùng bằng chứng cụ thể.

**Câu 1.** Với GAV `org.acme.libs:vector-core:1.2.0`, đường dẫn repository bắt đầu bằng `org.acme/libs` hay `org/acme/libs`?

**Đáp án:** `org/acme/libs`. Maven chuyển từng dấu chấm trong groupId thành dấu gạch chéo.

**Câu 2.** `vector-core-1.2.0-sources.jar` thuộc version nào và classifier nào?

**Đáp án:** Version `1.2.0`, classifier `sources`, extension `jar`. Đây vẫn là artifact phụ thuộc cùng GAV với JAR chính.

**Câu 3.** Có cần tạo file `vector-core-1.2.0.jar.asc.sha1` không?

**Đáp án:** Không theo yêu cầu Central hiện hành. File `.asc` không cần checksum sidecar; file checksum cũng không cần chữ ký `.asc`. File gốc như JAR/POM/sources/Javadoc cần chữ ký và checksum tương ứng.

**Câu 4.** POM ghi version `2.3.0`, nhưng thư mục và JAR đều là `2.3.1`. Có thể chỉ sửa POM cho khớp không?

**Đáp án:** Không nên. Cần xác định release thực sự định phát hành, sau đó tạo lại POM, JAR, sources/Javadoc, chữ ký và checksum từ cùng version/source. Sửa một tệp riêng lẻ không chứng minh binary được build từ release đó.

**Câu 5.** Một bundle chứa hai module có version khác nhau có hợp lệ không?

**Đáp án:** Có thể. Mỗi component có nhánh groupId/artifactId/version riêng và các tệp của chính nó phải nhất quán. Không bắt buộc mọi component trong archive dùng cùng version nếu dự án thiết kế version độc lập.

**Câu 6.** `central-publishing-maven-plugin` có đảm bảo mọi file cần thiết như sources, Javadoc và chữ ký đều tự sinh không?

**Đáp án:** Không. Plugin có thể tạo checksum cho các file thuộc bundle, nhưng cần cấu hình build tạo sources/Javadoc, chữ ký và POM metadata bắt buộc.

---

## Tài liệu tham khảo chính thức

- [Sonatype — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/)
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Sonatype — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/)
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)
- [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html)
- [Apache Maven — Maven Artifacts](https://maven.apache.org/repositories/artifacts.html)

Quy định Central có thể thay đổi; trước mỗi release, hãy đối chiếu trang Requirements và Upload chính thức. Các ví dụ GAV trong bài chỉ để minh họa, không đại diện artifact đã tồn tại.

**Nguyên tắc áp dụng:** Chốt một GAV và một release state, tạo tất cả file từ cùng nguồn, đặt đúng Maven Repository Layout, rồi kiểm tra POM/path/filename/version cùng chữ ký/checksum trước khi upload. Bundle chỉ sẵn sàng khi mọi component và sidecar của nó đều nhất quán.


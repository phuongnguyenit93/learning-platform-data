# Xử lý xung đột khi phiên bản đã tồn tại và không thể ghi đè

Khi publish lên Maven Central gặp lỗi `403 Forbidden`, `Artifact updating` hoặc `RepositoryWritePolicy`, pipeline thường đang cố đưa nội dung khác vào một tọa độ release đã được công bố. Maven Central giữ release bất biến: một khi component đã được publish, publisher không thể thay JAR, POM, sources, Javadoc, chữ ký, checksum hoặc xóa component để upload lại cùng version.

Cách xử lý phụ thuộc vào trạng thái thực tế:

- Nếu GAV đã ở trạng thái **PUBLISHED**, phát hành version mới và hướng dẫn consumer nâng cấp.
- Nếu deployment mới chỉ **VALIDATED** hoặc **FAILED**, có thể drop deployment chưa publish, sửa bundle rồi tạo deployment mới; trước tiên phải xác nhận GAV chưa tồn tại từ một lần publish trước.
- Nếu deployment đang **PENDING**, **VALIDATING** hoặc **PUBLISHING**, chờ trạng thái rõ ràng trước khi retry.
- Nếu Central Search chưa hiện version nhưng file đã có ở repository, kiểm tra trực tiếp Maven repository và trạng thái deployment trước khi publish lại.

Bài học hướng dẫn nhận diện GAV bị xung đột, đọc trạng thái Portal, xử lý lỗi 403, phân biệt deployment chưa publish với release đã công bố, phát hành version thay thế và phòng ngừa pipeline tái sử dụng version.

## 1. Vì sao release đã publish không thể ghi đè?

Maven Central là release repository. Khi publisher công bố một component, nội dung của version đó trở thành mốc ổn định để các dự án khác có thể build lại với cùng dependency. Nếu cùng GAV có thể thay đổi sau khi publish, hai consumer cùng khai báo một version có thể tải được byte khác nhau ở hai thời điểm.

Vì vậy, Sonatype không cho phép sửa, thay thế hoặc xóa component đã publish. Quy tắc này áp dụng cả khi publisher phát hiện lỗi chỉ vài phút sau release. Cách khắc phục là phát hành version mới có nội dung đã sửa. [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/) và [FAQ — Can I change or delete a published component?](https://central.sonatype.org/faq/can-i-change-a-component/).

Một component Maven được nhận diện bằng tọa độ:

```text
groupId:artifactId:version
com.example.payment:payment-client:1.4.2
```

Trong Maven Repository Layout, tọa độ này ánh xạ tới thư mục:

```text
com/example/payment/payment-client/1.4.2/
```

Thư mục version có thể chứa POM, JAR chính, sources JAR, Javadoc JAR, chữ ký và checksum. Các file này là một phần của release đã công bố. Nếu sources JAR sai hoặc bị thiếu, không thể upload file sources mới vào cùng GAV sau đó; phải phát hành version mới với đầy đủ bộ file đúng.

### Ví dụ xung đột

Một release đã publish:

```text
com.example.payment:payment-client:1.4.2
```

Pipeline sau đó được chạy lại với JAR đã sửa nhưng vẫn dùng version `1.4.2`. Central từ chối vì pipeline đang cố thay nội dung của release cũ. Đổi tên deployment, xóa local cache, tạo Portal token mới hoặc chạy lại lệnh deploy không làm version đó có thể ghi đè.

Nếu bản sửa tương thích ngược theo chính sách versioning của dự án, có thể phát hành `1.4.3`. Nếu thay đổi phá vỡ tương thích, chọn minor/major version phù hợp với quy tắc SemVer của thư viện.

## 2. Xác định chính xác component đang bị trùng

Trước khi sửa version, cần tìm đúng tọa độ mà Central báo lỗi. Không chỉ nhìn tên file JAR hoặc tên deployment.

Ghi lại các trường sau:

| Trường | Cần kiểm tra |
| --- | --- |
| groupId | Namespace và group path có đúng không? |
| artifactId | Có module nào trong multi-module build dùng lại artifactId không? |
| version | POM, Gradle publication, release tag và CI variable có cùng version không? |
| classifier | File bị trùng là main JAR, sources, javadoc hay classifier riêng? |
| extension | File là JAR, POM, ZIP hay định dạng khác? |
| Deployment ID | Đây là deployment hiện tại hay lần upload cũ? |
| Deployment state | PUBLISHED, VALIDATED, FAILED hay vẫn đang xử lý? |

Một số nguyên nhân phổ biến:

- CI release tag đã được dùng trước đó nhưng pipeline bị chạy lại.
- Version được đặt cố định trong parent POM hoặc Gradle convention plugin.
- Nhiều module vô tình dùng chung GAV.
- Sources/Javadoc được tạo ở một job khác rồi cố upload bổ sung sau khi release chính đã publish.
- Job retry sau timeout nhưng lần upload trước thực tế đã publish thành công.
- Release tag trỏ tới commit khác với commit đã phát hành nhưng vẫn tạo cùng version.
- Parent POM hoặc BOM đã publish rồi nhưng pipeline cố cập nhật dependency management dưới cùng version.

Classifier khác nhau không tạo một release version mới. Thêm `sources`, `javadoc` hoặc một classifier khác sau khi GAV đã publish vẫn là cố gắng bổ sung nội dung cho release đã được công bố.

## 3. Phân biệt deployment chưa publish với component đã tồn tại

Central Publisher Portal quản lý quá trình upload, validation và publish bằng trạng thái deployment. Trạng thái deployment không giống với trạng thái của một component đã có trên Maven Central.

| Deployment state | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| PENDING | Bundle đã upload và chờ validation xử lý | Chờ, truy vấn lại cùng Deployment ID |
| VALIDATING | Portal đang kiểm tra bundle | Chờ kết quả; không upload lại chỉ vì job đang đợi |
| VALIDATED | Bundle qua validation, chờ publish thủ công nếu dùng user-managed | Publish deployment đó hoặc drop nếu không muốn phát hành |
| PUBLISHING | Portal đang đồng bộ component lên Central | Chờ đến PUBLISHED hoặc FAILED |
| PUBLISHED | Deployment đã được đưa lên Maven Central | GAV bất biến; sửa lỗi bằng version mới |
| FAILED | Upload, validation hoặc publishing gặp lỗi; có thông tin trong errors | Đọc lỗi, sửa nguyên nhân và tạo deployment mới; giữ deployment nếu cần gửi Support |

Portal Publisher API cung cấp trạng thái qua endpoint `/api/v1/publisher/status?id={deploymentId}`. Nếu dùng API, hãy lưu Deployment ID từ response upload và tiếp tục truy vấn đúng ID đó. [Sonatype — Publisher API: Verify Status](https://central.sonatype.org/publish/publish-portal-api/).

### Có thể drop deployment khi nào?

Deployment ở trạng thái `VALIDATED` hoặc `FAILED` có thể được drop bằng Portal UI hoặc Publisher API. Đây là thao tác dọn một deployment chưa được publish, không phải xóa một release đã có trên Maven Central.

Nếu deployment `FAILED` và cần mở ticket hỗ trợ, Sonatype khuyến nghị giữ deployment để họ có thể kiểm tra file và dữ liệu đi kèm. Không drop chỉ để làm sạch màn hình trước khi lưu lại lỗi và evidence. [Sonatype — Publish or Drop a Deployment](https://central.sonatype.org/publish/publish-portal-api/).

Nếu deployment đang `PENDING`, `VALIDATING` hoặc `PUBLISHING`, đừng tạo upload thứ hai ngay lập tức. Trước tiên chờ hoặc truy vấn trạng thái. Retry không kiểm soát có thể tạo nhiều deployment cho cùng một release và làm khó việc xác định deployment nào được publish.

## 4. Chẩn đoán lỗi 403 và RepositoryWritePolicy

Một dấu hiệu thường gặp khi cố publish lại release là:

```text
403 - Forbidden
RepositoryWritePolicy
Artifact updating: Repository='releases:Releases'
does not allow updating artifact='/com/example/payment/payment-client/1.4.2/payment-client-1.4.2-sources.jar'
```

Thông báo `Artifact updating` hoặc `RepositoryWritePolicy` cho biết publisher đang cố cập nhật một artifact đã có trong release repository. Sonatype hướng dẫn kiểm tra version và tên artifact trong publishing job, xác nhận component đã được upload trước đó hay chưa. Nếu đúng là trùng release, dùng version mới. Nếu đã kiểm tra và không cố publish lại component cũ mà vẫn nhận 403, liên hệ Central Support. [Sonatype — 403 Forbidden or does not allow updating artifact](https://central.sonatype.org/faq/403-error/).

### Checklist chẩn đoán 403

1. Lấy GAV và đường dẫn artifact chính xác trong error message.
2. Kiểm tra release tag và version thực tế được Maven/Gradle tạo ra.
3. Tìm GAV trong Central Portal hoặc truy cập trực tiếp Maven repository.
4. Kiểm tra lịch sử pipeline xem cùng version đã được publish ở lần chạy trước chưa.
5. Kiểm tra parent POM, BOM và các module con để tìm artifact bị publish lặp.
6. Nếu GAV đã tồn tại, tạo version mới; không đổi quyền repository hoặc tìm cách bật redeploy.
7. Nếu GAV chưa tồn tại và lỗi vẫn xuất hiện, lưu log và gửi Central Support để xác minh quyền namespace hoặc trạng thái repository.

HTTP 403 không phải lúc nào cũng đồng nghĩa trùng GAV. Cần đọc body và thông báo rule cụ thể. Với lỗi `RepositoryWritePolicy` có `Artifact updating`, hãy ưu tiên kiểm tra việc tái sử dụng GAV trước khi thay credential hoặc thay plugin.

## 5. Kiểm tra trực tiếp Maven Central

Central Search và Maven repository phục vụ hai mục đích khác nhau. Search giúp tìm component; repository URL cho biết file artifact có thể tải trực tiếp hay chưa. Sau khi Portal báo `PUBLISHED`, Search có thể cần thời gian để cập nhật chỉ mục.

### Kiểm tra đường dẫn POM

Đổi dấu chấm của groupId thành dấu gạch chéo và ghép artifactId/version:

```text
groupId:    com.example.payment
artifactId: payment-client
version:    1.4.2

Repository path:
com/example/payment/payment-client/1.4.2/payment-client-1.4.2.pom

URL:
https://repo.maven.apache.org/maven2/com/example/payment/payment-client/1.4.2/payment-client-1.4.2.pom
```

Trên Linux/macOS, có thể kiểm tra response header:

```bash
curl -fI \
  https://repo.maven.apache.org/maven2/com/example/payment/payment-client/1.4.2/payment-client-1.4.2.pom
```

Nếu trả `200`, file POM đang được phục vụ tại đường dẫn đó. Kiểm tra thêm JAR, sources, Javadoc và checksum theo nhu cầu. Nếu trả `404`, xác nhận lại GAV, đường dẫn, thời điểm publish và trạng thái deployment; đừng kết luận ngay rằng version chưa tồn tại chỉ dựa trên Central Search.

### Dùng Maven với local repository sạch

Maven có thể trả kết quả từ local cache. Để kiểm tra resolve từ remote trong một local repository mới:

```bash
mvn -Dmaven.repo.local=./target/m2-check \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:get \
  -Dartifact=com.example.payment:payment-client:1.4.2
```

Lệnh này giúp xác nhận tọa độ resolve được trong một local repository sạch. Nếu tổ chức dùng Nexus/Artifactory mirror, request vẫn có thể đi qua proxy nội bộ; khi cần xác định nội dung từ Central, kiểm tra URL repository manager và checksum upstream tương ứng.

Không xóa toàn bộ `~/.m2/repository` hoặc Gradle cache như cách xử lý xung đột publish. Local cache không quyết định quyền ghi của Maven Central và không thể làm release đã publish trở nên có thể ghi đè.

## 6. Chọn version thay thế đúng cách

Khi GAV đã được publish, tạo version mới theo chính sách versioning của project. Ví dụ:

| Tình huống | Version đã publish | Version tiếp theo gợi ý |
| --- | --- | --- |
| Sửa lỗi tương thích ngược | 1.4.2 | 1.4.3 |
| Thêm API tương thích ngược | 1.4.2 | 1.5.0 |
| Thay đổi API không tương thích | 1.4.2 | 2.0.0 |
| Sửa POM metadata hoặc dependency declaration | 1.4.2 | 1.4.3 hoặc version phù hợp theo chính sách dự án |
| Sources/Javadoc bị thiếu hoặc sai | 1.4.2 | 1.4.3 với đủ toàn bộ file |

Bảng trên là ví dụ theo Semantic Versioning; dự án có thể có chính sách khác. Điều quan trọng là version mới phải biểu thị một release mới và không trùng version đã publish.

Không nên:

- Thử upload lại cùng version với JAR đã sửa.
- Chỉ thay classifier để lách xung đột.
- Tạo groupId hoặc artifactId khác chỉ để né kiểm tra version trùng khi component vẫn là cùng thư viện.
- Dùng version timestamp hoặc build number không theo chính sách công bố của project.
- Dùng `-SNAPSHOT` làm cách sửa release ổn định đã publish.

Một version mới cần được cập nhật đồng bộ trong POM, Gradle publication, release tag, changelog, BOM/platform và tài liệu cài đặt.

### Ví dụ Maven

POM cũ:

```xml
<groupId>com.example.payment</groupId>
<artifactId>payment-client</artifactId>
<version>1.4.2</version>
```

POM mới cho bản sửa tương thích ngược:

```xml
<groupId>com.example.payment</groupId>
<artifactId>payment-client</artifactId>
<version>1.4.3</version>
```

Nếu version được quản lý từ parent POM hoặc property, cập nhật đúng nguồn version trung tâm và xác minh effective POM để tránh một module vẫn publish với version cũ.

### Ví dụ Gradle

```kotlin
group = "com.example.payment"
version = "1.4.3"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            groupId = project.group.toString()
            artifactId = "payment-client"
            version = project.version.toString()
        }
    }
}
```

Kiểm tra task publication và file POM sinh ra trước khi chạy publish. Đừng chỉ đổi Git tag trong khi version của publication vẫn lấy từ property cũ.

## 7. Multi-module build: bỏ qua module đã publish

Trong dự án Maven nhiều module, parent và một số child module có thể đã được publish từ lần release trước. Khi chỉ một child module có version mới, đưa toàn bộ component cũ vào bundle có thể làm lần publish thất bại do trùng GAV.

Central Publishing Maven Plugin có tùy chọn `ignorePublishedComponents`. Khi bật, plugin bỏ qua các component đã publish trước đó trong bundle hiện tại. Tùy chọn này hữu ích khi chỉ publish module mới hoặc version mới của một số module. Mặc định là `false`. [Sonatype — Maven plugin configuration: ignorePublishedComponents](https://central.sonatype.org/publish/publish-portal-maven/).

Ví dụ:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <ignorePublishedComponents>true</ignorePublishedComponents>
  </configuration>
</plugin>
```

Cần hiểu đúng hành vi:

- Plugin bỏ qua component đã publish trước đó; nó không cập nhật component cũ.
- Module có version mới vẫn được đưa vào bundle.
- Nếu parent POM thay đổi dependency management nhưng parent vẫn giữ GAV cũ, parent đó cũng không thể được cập nhật. Cần phát hành version mới của parent nếu nội dung parent thay đổi.
- Không bật tùy chọn này để che giấu một version đã publish nhưng binary vừa bị thay đổi. Trường hợp đó cần version mới cho module bị thay đổi.

Với Gradle multi-project, hãy cấu hình publication để chỉ publish module có version mới và không chạy lại publication cho module đã phát hành dưới cùng GAV.

## 8. Phân biệt xung đột release với lỗi validation

Không phải mọi lỗi publish đều là version conflict. Portal validation có thể từ chối bundle vì thiếu POM metadata, source/Javadoc JAR, chữ ký, checksum, namespace hoặc cấu trúc Maven Repository Layout.

| Triệu chứng | Khả năng nguyên nhân | Hành động |
| --- | --- | --- |
| 403 / Artifact updating | Cố publish lại file thuộc GAV đã tồn tại | Kiểm tra GAV; nếu đã published, tăng version |
| Deployment FAILED / missing POM | Bundle thiếu POM hoặc sai Maven layout | Sửa bundle và tạo deployment mới |
| Deployment FAILED / missing sources | Chưa tạo sources JAR | Bổ sung sources JAR vào bundle mới |
| Deployment FAILED / invalid signature | Chữ ký không khớp file hoặc sai khóa | Ký lại bundle trước khi publish |
| Deployment VALIDATED nhưng chưa xuất hiện trên Central | Đang chờ thao tác Publish hoặc trạng thái sync | Publish deployment hoặc chờ PUBLISHING hoàn tất |
| Search chưa thấy nhưng repository URL trả 200 | Search index chưa cập nhật | Dùng repository URL và chờ index cập nhật |
| PUBLISHED nhưng dependency consumer vẫn lấy bản cũ | Local cache hoặc proxy cache | Kiểm tra checksum và cache của consumer/proxy |
| POM mới không đổi dependency | Consumer vẫn dùng BOM/version cũ | Cập nhật dependency declaration hoặc dependency management |

Nếu validation thất bại trước publish và GAV chưa tồn tại, có thể sửa lỗi rồi upload một deployment mới. Central Publisher Portal mô tả quy trình: xem Validation Results, sửa build cục bộ và gửi deployment đã cập nhật. Không cần tăng version chỉ vì một lần validation thất bại, miễn là chưa có component release cùng GAV được publish. [Sonatype — Component Validation](https://central.sonatype.org/publish/publish-portal-guide/).

## 9. Hướng dẫn consumer chuyển sang version mới

Publish version mới chỉ hoàn thành phía producer. Consumer vẫn phải thay dependency để sử dụng bản sửa.

### Maven dependency

```xml
<dependency>
  <groupId>com.example.payment</groupId>
  <artifactId>payment-client</artifactId>
  <version>1.4.3</version>
</dependency>
```

Nếu project dùng Maven BOM, cập nhật BOM version hoặc dependencyManagement để các module consumer resolve đúng bản mới. Kiểm tra dependency tree:

```bash
mvn dependency:tree \
  -Dincludes=com.example.payment:payment-client
```

### Gradle dependency

```kotlin
dependencies {
    implementation("com.example.payment:payment-client:1.4.3")
}
```

Kiểm tra version được chọn:

```bash
./gradlew dependencyInsight \
  --dependency payment-client \
  --configuration runtimeClasspath
```

Nếu dùng version catalog, platform/BOM hoặc dependency constraints, cập nhật nguồn quản lý version tương ứng. Không dựa vào dynamic version để tự động né lỗi; version cụ thể giúp build có thể lặp lại và review được.

### Thông báo cho người dùng

Release notes nên ghi:

- Version cũ có vấn đề gì và phạm vi ảnh hưởng.
- Version mới sửa vấn đề nào.
- Có thay đổi API hoặc hành vi không tương thích hay không.
- Consumer cần đổi dependency, BOM hoặc plugin như thế nào.
- Nếu lỗi liên quan bảo mật, cung cấp advisory/CVE và mức độ khuyến nghị nâng cấp.

Không thể trông chờ Central tự chuyển consumer từ version cũ sang version mới. Consumer vẫn có thể tiếp tục dùng version cũ cho tới khi dependency declaration được cập nhật.

## 10. Phòng ngừa publish trùng version trong CI/CD

Xung đột version thường bắt đầu từ quy trình release thiếu kiểm soát. Nên đặt các bước kiểm tra trước khi cấp quyền publish:

1. **Version preflight**: xác nhận version chưa được release và tag chưa được dùng cho một nội dung khác.
2. **Protected release tag**: giới hạn quyền tạo tag và không cho sửa tag sau khi pipeline phát hành.
3. **Single publisher lock**: tránh hai pipeline cùng publish một GAV đồng thời.
4. **Build once**: tạo bundle từ một commit cố định, lưu checksum và không rebuild một nội dung khác dưới cùng version.
5. **Persist Deployment ID**: ghi deployment ID vào log/artifact pipeline để có thể kiểm tra trạng thái sau timeout.
6. **State-aware retry**: nếu job timeout sau upload, truy vấn deployment cũ trước khi tạo deployment mới.
7. **Multi-module filtering**: dùng `ignorePublishedComponents` hoặc cấu hình publication theo module khi phù hợp.
8. **Release manifest**: lưu GAV, Git commit, build number, file list, SHA-256, signing fingerprint và thời điểm publish.
9. **Post-publish verification**: xác nhận deployment là PUBLISHED và tải thử POM/JAR từ repository.
10. **Consumer update**: cập nhật BOM, dependency, version catalog, lockfile và release notes cùng đợt phát hành.

Ví dụ preflight trong pipeline không nên chỉ kiểm tra version bằng cách tìm chuỗi trong log. Cần kiểm tra GAV đầy đủ, Portal deployment history và repository path. Nếu kiểm tra cho thấy GAV đã published, dừng job và yêu cầu phát hành version mới.

### Không dùng Allow redeploy cho Central

Một số repository manager tự host như Nexus có deployment policy `Allow redeploy`. Đây là cấu hình của repository hosted nội bộ. Nó không thay đổi chính sách bất biến của Maven Central. Không nhầm việc một Nexus nội bộ cho phép ghi đè với quyền ghi đè artifact đã publish lên Central.

## 11. SNAPSHOT có giải quyết được xung đột không?

Maven `-SNAPSHOT` được thiết kế cho phiên bản tiền phát hành có thể thay đổi. Central có snapshot repository riêng và snapshot có thể được cập nhật trong thời gian phát triển. Tuy nhiên, SNAPSHOT không phải cách sửa một release ổn định đã publish:

- Consumer production thường cần release version cố định.
- SNAPSHOT không có cùng quy trình validation như release.
- Snapshot trên Central được cleanup sau một khoảng thời gian, hiện là 90 ngày.
- Release POM không nên phụ thuộc vào SNAPSHOT nếu muốn dependency graph ổn định.

Nếu cần chia sẻ bản sửa để kiểm thử trước release, có thể dùng SNAPSHOT ở repository phù hợp. Khi phát hành chính thức, tạo version release mới với dependency release đã được kiểm tra. [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/).

## 12. Quy trình xử lý sự cố theo từng bước

Khi pipeline báo version đã tồn tại, thực hiện theo thứ tự:

1. **Dừng retry publish** để tránh tạo thêm deployment.
2. **Thu thập error message**: HTTP status, rule name, GAV, classifier, extension, URL và job ID.
3. **Tìm deployment**: kiểm tra Portal Deployments bằng tên, thời điểm và Deployment ID.
4. **Đọc trạng thái**: PENDING/VALIDATING thì chờ; VALIDATED/FAILED thì xem lỗi và quyết định drop; PUBLISHING thì chờ; PUBLISHED thì coi release là bất biến.
5. **Kiểm tra repository**: tải POM/JAR theo GAV từ Maven Central và đối chiếu checksum.
6. **Xác định loại lỗi**: GAV đã publish, deployment validation thất bại, bundle có module trùng hay Search index chậm.
7. **Chọn cách sửa**: nếu GAV đã published, tăng version; nếu chỉ validation thất bại và GAV chưa published, sửa bundle và gửi deployment mới; nếu chỉ có module cũ trong bundle, lọc module đã publish.
8. **Cập nhật consumer**: BOM, dependency, version catalog, lockfile và release notes.
9. **Xác minh release mới**: trạng thái PUBLISHED, POM/JAR có thể tải, checksum và chữ ký hợp lệ.
10. **Lưu evidence**: Deployment ID, log, file list, SHA-256, Git commit và quyết định version.

Nếu lỗi vẫn xảy ra dù GAV chưa được publish và không có deployment đang xử lý, giữ nguyên log cùng Deployment ID và liên hệ Central Support. Đừng gửi private signing key, passphrase hoặc Portal token.

## 13. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| 403 / Artifact updating | Version đã được publish | Tạo version mới, cập nhật consumer |
| RepositoryWritePolicy | Có file cùng đường dẫn release đã tồn tại | Kiểm tra GAV/classifier; không bật redeploy |
| 403 nhưng không có Artifact updating | Có thể là vấn đề quyền hoặc chính sách khác | Kiểm tra namespace, token và gửi Support nếu chưa rõ |
| Portal báo deployment trùng component | Bundle chứa GAV đã publish trước đó | Bỏ module cũ khỏi bundle hoặc phát hành version mới |
| CI timeout rồi chạy lại và bị trùng | Lần upload trước có thể đã hoàn tất | Truy vấn Deployment ID trước khi retry |
| Chỉ sources/Javadoc bị từ chối | File phụ đã được publish hoặc bundle không nhất quán | Phát hành version mới kèm đầy đủ JAR/POM/sources/Javadoc |
| Parent POM bị trùng | Parent cùng version đã publish | Nếu parent thay đổi, phát hành version mới của parent |
| Central Search chưa thấy version | Chỉ mục tìm kiếm chưa đồng bộ | Kiểm tra trực tiếp Maven repository |
| Consumer tiếp tục dùng version cũ | BOM, lockfile hoặc cache chưa cập nhật | Cập nhật version và xác minh dependency tree |
| Nexus nội bộ trả file khác Central | Proxy cache hoặc hosted repository che cùng GAV | So checksum và xác định nguồn repository |
| Retry tạo nhiều deployment | Pipeline không theo dõi trạng thái lần upload trước | Lưu Deployment ID và retry theo trạng thái |
| Release chứa dependency sai | POM đã publish không thể sửa | Phát hành version mới với dependency metadata đúng |

## 14. Bài tập tình huống có đáp án

**Tình huống A.** Một thư viện đã publish `1.4.2`. Developer phát hiện JAR lỗi và chạy lại pipeline với cùng version. Central trả 403 và Artifact updating. Cần làm gì?

**Đáp án:** Xác nhận GAV `groupId:artifactId:1.4.2` đã có trên Central. Phát hành version mới, ví dụ `1.4.3` nếu là bản sửa tương thích ngược, sau đó cập nhật dependency consumer.

**Tình huống B.** Deployment `1.4.3` ở trạng thái FAILED vì thiếu Javadoc JAR. Version `1.4.3` chưa từng được publish. Có cần tăng version lên `1.4.4` không?

**Đáp án:** Không nhất thiết. Sửa build để tạo Javadoc JAR, giữ nguyên version nếu chưa có GAV đó được publish, rồi tạo deployment mới. Có thể drop deployment FAILED sau khi đã lưu evidence; nếu cần gửi Support, giữ deployment lại.

**Tình huống C.** Portal báo VALIDATED nhưng Maven Central chưa có file ngay lập tức. Có nên upload lại cùng version không?

**Đáp án:** Không. VALIDATED có nghĩa bundle đã qua validation và chờ publish thủ công nếu dùng user-managed. Publish deployment đó trong Portal hoặc theo dõi trạng thái; không tạo deployment mới.

**Tình huống D.** Một multi-module Maven build có parent và hai child. Parent và child1 đã publish, child2 có version mới. Làm sao tránh gửi lại component cũ?

**Đáp án:** Dùng `ignorePublishedComponents=true` trong Central Publishing Maven Plugin hoặc cấu hình build chỉ publish child2. Xác minh parent không có thay đổi cần phát hành dưới version mới.

**Tình huống E.** Central Search không tìm thấy `payment-client:1.4.3`, nhưng URL POM trên `repo.maven.apache.org` trả 200. Điều này nói lên điều gì?

**Đáp án:** Artifact đã có thể được phục vụ từ repository; vấn đề có thể nằm ở độ trễ chỉ mục Search. Không publish lại cùng version. Kiểm tra JAR/checksum và chờ Search cập nhật.

**Tình huống F.** Một publisher chỉ upload sources JAR sau khi binary đã publish. Vì sao Central từ chối?

**Đáp án:** Sources JAR là một phần của release cùng GAV. Sau khi release được publish, không thể bổ sung hoặc thay file cho version đó. Tạo version mới với binary, POM, sources, Javadoc, chữ ký và checksum đầy đủ.

**Tình huống G.** Một job publish bị timeout sau khi Portal nhận bundle. Retry tạo thêm deployment. Cần thay đổi gì trong CI?

**Đáp án:** Lưu Deployment ID ngay sau upload. Khi timeout, truy vấn status theo ID trước khi retry. Chỉ tạo deployment mới khi đã xác định lần trước thất bại hoặc cần một bundle mới.

## 15. Tài liệu tham khảo chính thức

- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): chính sách bất biến và hướng phát hành version mới.
- [Sonatype — Can I change, modify, delete, remove, or update a component?](https://central.sonatype.org/faq/can-i-change-a-component/): giải thích vì sao release không thể sửa hoặc xóa.
- [Sonatype — 403 Forbidden or does not allow updating artifact](https://central.sonatype.org/faq/403-error/): lỗi Artifact updating và RepositoryWritePolicy.
- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, publish, drop và deployment lifecycle.
- [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): trạng thái deployment, publish và drop.
- [Sonatype — Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/): ignorePublishedComponents, excludeArtifacts, autoPublish và waitUntil.
- [Sonatype — Requirements](https://central.sonatype.org/publish/requirements/): GAV, POM metadata, sources/Javadoc và chữ ký.
- [Sonatype — Publish SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): phạm vi sử dụng và thời hạn cleanup SNAPSHOT.
- [Sonatype — Support](https://central.sonatype.org/pages/support/): cách liên hệ khi lỗi 403 không phải do publish trùng hoặc deployment bất thường.

Release đã publish là một mốc bất biến. Khi có lỗi, hãy xác định deployment đã đến trạng thái nào và GAV đã xuất hiện trên Central chưa. Nếu đã publish, tạo version mới, cập nhật consumer và giữ bằng chứng của release cũ để người dùng hiểu cần nâng cấp ra sao.


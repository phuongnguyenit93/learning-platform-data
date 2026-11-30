# Phân biệt kiểm chứng release với quy trình SNAPSHOT không có cùng mức validation

## 1. Hai loại version phục vụ hai mục tiêu khác nhau

Trong quá trình phát triển thư viện JVM, nhóm thường cần phân phối build chưa hoàn thiện để tích hợp sớm với ứng dụng hoặc để nhóm khác thử nghiệm. Maven và Gradle hỗ trợ version có hậu tố `-SNAPSHOT` cho mục đích này. Khi thư viện đã sẵn sàng phát hành, publisher tạo version release ổn định, ví dụ `1.4.0`.

Hai loại version có cách phân phối và mức đảm bảo khác nhau:

- **SNAPSHOT** là bản build đang phát triển. Cùng một tọa độ như `com.example:report-core:1.5.0-SNAPSHOT` có thể được publish lại nhiều lần với nội dung mới.
- **Release** là phiên bản đã được chốt. Tọa độ như `com.example:report-core:1.4.0` đại diện cho một bộ artifact cụ thể và không được ghi đè sau khi công bố trên Maven Central.

SNAPSHOT giúp phản hồi nhanh trong giai đoạn tích hợp; release cần bằng chứng đầy đủ về mã nguồn, artifact, metadata, chữ ký, dependency và khả năng sử dụng từ phía consumer.

Một điểm cần hiểu đúng với Central Publisher Portal hiện nay: Sonatype có repository riêng cho `-SNAPSHOT`, nhưng các deployment SNAPSHOT **không chạy validation** như release deployment và được dọn sau một khoảng thời gian (tài liệu hiện hành nêu 90 ngày). Release thông thường đi qua validation trước khi publish lên Maven Central. Hai luồng không có cùng mức đảm bảo. [Sonatype mô tả khác biệt này trong hướng dẫn Portal Snapshots.](https://central.sonatype.org/publish/publish-portal-snapshots/)

Sau bài học, người học có thể:

1. Phân biệt SNAPSHOT version và release version.
2. Giải thích timestamp/build number trong Maven snapshot metadata.
3. Cấu hình repository publish và consume SNAPSHOT bằng Maven/Gradle.
4. Hiểu cache và update policy ảnh hưởng thế nào đến việc nhận build mới.
5. Thiết kế CI có quality gate phù hợp cho snapshot và release.
6. Phân biệt Portal Snapshots với deployment release đã qua validation.
7. Xác định bằng chứng cần có trước khi đánh dấu release đã kiểm chứng.

## 2. So sánh SNAPSHOT và release

| Tiêu chí | SNAPSHOT | Release |
| --- | --- | --- |
| Ví dụ version | `1.5.0-SNAPSHOT` | `1.4.0` |
| Mục tiêu | Tích hợp sớm, thử nghiệm và phản hồi liên tục | Phân phối phiên bản ổn định cho consumer |
| Nội dung theo cùng tọa độ | Có thể thay đổi sau mỗi lần deploy | Bất biến sau khi publish lên Maven Central |
| Metadata repository | Dùng `maven-metadata.xml` để trỏ tới snapshot build hiện hành | Version path trỏ tới bộ artifact release cụ thể |
| Tên file vật lý | Thường có timestamp và build number | Dùng version release trong tên file |
| Cache | Cần refresh thường xuyên hơn vì artifact có thể đổi | Có thể cache lâu hơn vì nội dung không đổi |
| Validation tại Central Portal | Luồng Portal Snapshots không chạy validation component | Release deployment đi qua validation trước khi publish |
| Thời gian lưu trữ trên Portal Snapshots | Hiện được dọn sau 90 ngày | Release được giữ theo chính sách repository |
| Sử dụng phù hợp | CI integration, kiểm thử downstream, review trước release | Production dependency và phân phối công khai ổn định |

SNAPSHOT không có nghĩa là build không cần test. Nhóm vẫn nên chạy compile, unit test, static analysis và smoke test trước khi publish snapshot. Khác biệt nằm ở mục tiêu và mức kiểm chứng: snapshot ưu tiên tốc độ phản hồi; release phải hoàn tất các kiểm tra chất lượng, bảo mật, metadata và phân phối mà dự án cam kết.

## 3. Maven SNAPSHOT hoạt động như thế nào?

### 3.1. Version logic và version vật lý

Trong POM, developer khai báo version logic có hậu tố SNAPSHOT:

```xml
<groupId>com.example</groupId>
<artifactId>report-core</artifactId>
<version>1.5.0-SNAPSHOT</version>
<packaging>jar</packaging>
```

Khi deploy tới Maven repository hỗ trợ unique snapshots, repository manager lưu build với timestamp và build number. Ví dụ:

```text
Version logic:
1.5.0-SNAPSHOT

Version timestamped:
1.5.0-20261130.133500-7

Artifact:
report-core-1.5.0-20261130.133500-7.jar
```

Các giá trị ngày giờ và build number trên chỉ là ví dụ. Timestamp snapshot được biểu diễn theo UTC; build number tăng theo lần deploy do repository quản lý.

Consumer vẫn khai báo dependency bằng `1.5.0-SNAPSHOT`. Maven đọc metadata của repository để tìm timestamped build hiện hành. Developer không cần tự sửa dependency thành timestamp cụ thể mỗi lần có build mới.

### 3.2. Vai trò của maven-metadata.xml

Trong thư mục version SNAPSHOT, repository lưu `maven-metadata.xml`. Metadata có thể chứa timestamp, build number và danh sách snapshot version theo extension/classifier.

Ví dụ rút gọn:

```xml
<metadata>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.5.0-SNAPSHOT</version>
  <versioning>
    <snapshot>
      <timestamp>20261130.133500</timestamp>
      <buildNumber>7</buildNumber>
    </snapshot>
    <snapshotVersions>
      <snapshotVersion>
        <extension>jar</extension>
        <value>1.5.0-20261130.133500-7</value>
        <updated>20261130133500</updated>
      </snapshotVersion>
      <snapshotVersion>
        <classifier>sources</classifier>
        <extension>jar</extension>
        <value>1.5.0-20261130.133500-7</value>
        <updated>20261130133500</updated>
      </snapshotVersion>
    </snapshotVersions>
  </versioning>
</metadata>
```

Đây là ví dụ minh họa cấu trúc metadata, không phải nội dung đầy đủ của một repository cụ thể. Maven Repository Metadata Model định nghĩa các trường timestamp, buildNumber, classifier, extension và snapshotVersion value. [Tham khảo mô hình metadata chính thức của Apache Maven.](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/repository-metadata.html)

Khi build mới được deploy, repository cập nhật metadata để consumer resolve được snapshot timestamp mới nhất. Vì vậy, cùng một dependency GAV có thể trả về nội dung khác ở hai lần resolve khác nhau.

### 3.3. Vì sao không dùng SNAPSHOT để pin dependency production?

Giả sử service A khai báo:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.5.0-SNAPSHOT</version>
</dependency>
```

Hôm nay dependency có thể resolve ra build số 7; ngày mai cùng tọa độ có thể resolve ra build số 8 với code khác. Kết quả build của service A vì thế phụ thuộc vào thời điểm resolve và trạng thái repository.

Điều này gây khó khăn khi tái tạo bản build, điều tra regression, kiểm soát thay đổi dependency và đảm bảo kết quả CI/local nhất quán. Với production, hãy pin release version đã được kiểm chứng. Nếu cần thử một thay đổi chưa phát hành, dùng SNAPSHOT trong môi trường integration/test có kiểm soát và ghi lại build provenance.

## 4. Cấu hình publish SNAPSHOT bằng Maven

### 4.1. Tách snapshotRepository và repository

Maven hỗ trợ khai báo hai đích deploy trong `distributionManagement`:

```xml
<distributionManagement>
  <repository>
    <id>internal-releases</id>
    <name>Internal Releases</name>
    <url>https://repo.example.com/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>internal-snapshots</id>
    <name>Internal Snapshots</name>
    <url>https://repo.example.com/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Đây là ví dụ cho repository nội bộ. Maven chọn `snapshotRepository` khi project version kết thúc bằng `-SNAPSHOT`; version release dùng `repository`.

Credential tương ứng được đặt trong `settings.xml` với `id` trùng ID repository:

```xml
<settings>
  <servers>
    <server>
      <id>internal-snapshots</id>
      <username>SNAPSHOT_REPOSITORY_USER</username>
      <password>SNAPSHOT_REPOSITORY_PASSWORD</password>
    </server>
    <server>
      <id>internal-releases</id>
      <username>RELEASE_REPOSITORY_USER</username>
      <password>RELEASE_REPOSITORY_PASSWORD</password>
    </server>
  </servers>
</settings>
```

Các chuỗi trên là chỗ giữ chỗ. Trong CI, hãy inject credential từ secret manager hoặc tạo settings file tạm thời. Không commit password/token vào POM hoặc repository.

### 4.2. Deploy SNAPSHOT

Khi POM đang có version `1.5.0-SNAPSHOT`, chạy:

```bash
mvn clean deploy
```

Maven build project, chạy các phase cần thiết và deploy artifact tới snapshot repository. Repository manager cập nhật snapshot metadata để consumer có thể resolve build mới.

Nếu chỉ muốn buộc Maven kiểm tra lại snapshot dependency từ remote, dùng:

```bash
mvn -U clean verify
```

Tùy cấu hình repository, Maven update policy có thể là `always`, `daily` (mặc định), `interval:X` hoặc `never`. Có thể khai báo policy riêng cho snapshots:

```xml
<repositories>
  <repository>
    <id>internal-snapshots</id>
    <url>https://repo.example.com/maven-snapshots/</url>
    <releases>
      <enabled>false</enabled>
    </releases>
    <snapshots>
      <enabled>true</enabled>
      <updatePolicy>always</updatePolicy>
    </snapshots>
  </repository>
</repositories>
```

`-U` yêu cầu Maven kiểm tra lại remote repository cho snapshot và metadata phù hợp; nó không thay thế việc kiểm tra đúng repository URL, credentials và version. [Các tùy chọn updatePolicy được mô tả trong Maven Settings Reference.](https://maven.apache.org/settings.html)

### 4.3. SNAPSHOT trên Central Publisher Portal

Central Publisher Portal có repository riêng cho SNAPSHOT tại:

```text
https://central.sonatype.com/repository/maven-snapshots/
```

Publisher cần bật quyền SNAPSHOT cho namespace trên trang Namespaces của Central Portal. Sau đó có thể dùng một trong các cách được Sonatype hỗ trợ:

- Dùng `central-publishing-maven-plugin` phiên bản `0.7.0` trở lên; plugin nhận version SNAPSHOT và tự upload tới vị trí phù hợp.
- Dùng Maven Deploy Plugin với `distributionManagement/snapshotRepository` trỏ tới Portal Snapshots URL.
- Nếu dùng hosting repository riêng, cấu hình `snapshotRepository` hoặc repository có snapshots enabled theo chính sách repository đó.

Ví dụ cấu hình Portal Snapshots với Maven Deploy Plugin:

```xml
<distributionManagement>
  <snapshotRepository>
    <id>central-portal-snapshots</id>
    <name>Central Portal Snapshots</name>
    <url>https://central.sonatype.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Credential phải được cấu hình theo hướng dẫn xác thực hiện hành của Portal và lưu an toàn trong settings/secret manager. Không gửi version SNAPSHOT qua luồng release bundle validation tiêu chuẩn rồi kỳ vọng nó được chấp nhận như release; validation của luồng release có thể báo version cannot be a SNAPSHOT.

### 4.4. Consume SNAPSHOT bằng Maven

Trong POM consumer, khai báo Portal Snapshots repository và bật snapshots:

```xml
<repositories>
  <repository>
    <id>central-portal-snapshots</id>
    <name>Central Portal Snapshots</name>
    <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    <releases>
      <enabled>false</enabled>
    </releases>
    <snapshots>
      <enabled>true</enabled>
      <updatePolicy>always</updatePolicy>
    </snapshots>
  </repository>
</repositories>

<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>report-core</artifactId>
    <version>1.5.0-SNAPSHOT</version>
  </dependency>
</dependencies>
```

Đặt repository này trong consumer chỉ khi cần lấy snapshot của module tương ứng. Trong môi trường dùng chung, cân nhắc mirror hoặc repository manager nội bộ để quản lý nguồn dependency và cache tập trung.

## 5. Cấu hình publish SNAPSHOT bằng Gradle

### 5.1. Khai báo version và repository

Ví dụ với Kotlin DSL:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example"
version = "1.5.0-SNAPSHOT"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "report-core"
        }
    }

    repositories {
        maven {
            name = "snapshots"
            url = uri("https://repo.example.com/maven-snapshots/")
            credentials {
                username = providers.gradleProperty("snapshotRepoUser").orNull
                password = providers.gradleProperty("snapshotRepoPassword").orNull
            }
        }
    }
}
```

Đây là ví dụ repository nội bộ. Khai báo URL và credentials theo hệ thống repository của tổ chức. Lưu giá trị credential trong Gradle user properties hoặc secret injection của CI; không commit chúng trong build script.

Gradle tạo task publish theo publication và repository name. Liệt kê task:

```bash
./gradlew tasks --all
```

Publish:

```bash
./gradlew publishMavenJavaPublicationToSnapshotsRepository
```

Hoặc chạy task publish tổng hợp khi project có nhiều publication/repository:

```bash
./gradlew publish
```

Tên task phụ thuộc tên publication và repository. Trên Windows, dùng `.\gradlew.bat`.

### 5.2. Publish tới Central Portal Snapshots

Với Gradle Maven Publish Plugin, khai báo Maven repository có URL:

```kotlin
publishing {
    repositories {
        maven {
            name = "centralPortalSnapshots"
            url = uri("https://central.sonatype.com/repository/maven-snapshots/")
            credentials {
                username = providers.gradleProperty("centralUsername").orNull
                password = providers.gradleProperty("centralPassword").orNull
            }
        }
    }
}
```

Dùng user token theo hướng dẫn xác thực hiện hành của Sonatype; cấu hình credential phải được giữ trong secret store. Đảm bảo namespace đã bật SNAPSHOT publishing trước khi deploy.

Central Portal Snapshots là repository thử nghiệm/pre-release. Nó không thay thế Maven Central release repository và không chạy cùng validation của release deployment.

### 5.3. Consume SNAPSHOT bằng Gradle

Trong project consumer, thêm repository snapshot và giới hạn nội dung để repository chỉ phục vụ module dự kiến:

```kotlin
repositories {
    maven {
        name = "centralPortalSnapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")
        content {
            includeModule("com.example", "report-core")
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.example:report-core:1.5.0-SNAPSHOT")
}
```

Giới hạn content giúp tránh hỏi snapshot repository cho mọi dependency khác. Thứ tự repository và dependency source cần nhất quán giữa local và CI.

## 6. Cache và cách nhận build SNAPSHOT mới

### 6.1. Maven update policy

Maven lưu metadata cục bộ và kiểm tra remote theo update policy của repository. Mặc định là daily; vì vậy developer có thể chưa nhận build snapshot mới ngay sau khi publisher deploy.

Các cách xử lý:

- Dùng `mvn -U ...` để buộc kiểm tra remote snapshot.
- Cấu hình `<updatePolicy>always</updatePolicy>` cho repository snapshot trong môi trường cần cập nhật thường xuyên.
- Không đặt policy always cho mọi repository nếu không cần, vì tăng request mạng và tải repository.
- Kiểm tra `maven-metadata.xml` trên repository nếu nghi ngờ metadata chưa được cập nhật.

### 6.2. Gradle changing module cache

Gradle xem SNAPSHOT là changing dependency. Theo tài liệu Gradle hiện hành, changing modules được cache mặc định 24 giờ; sau thời hạn đó Gradle mới resolve lại nếu không có cấu hình khác. Có thể giảm TTL cho môi trường tích hợp:

```kotlin
configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor(5, "minutes")
}
```

Hoặc buộc Gradle refresh dependency khi chạy:

```bash
./gradlew --refresh-dependencies test
```

Không nhất thiết đặt TTL bằng 0 cho mọi build. TTL ngắn giúp nhận snapshot mới nhanh hơn nhưng làm tăng remote lookup và thời gian resolve. Chọn TTL phù hợp với tốc độ cập nhật, tải repository và mục tiêu của pipeline.

Gradle cũng hỗ trợ offline mode; nếu chạy với `--offline`, build dùng cache hiện có và không tải snapshot mới. Khi kiểm tra một snapshot vừa publish, xác nhận build không ở offline mode và dùng cache policy phù hợp. [Gradle giải thích changing dependency cache và thời hạn mặc định 24 giờ trong tài liệu Dependency Caching.](https://docs.gradle.org/current/userguide/dependency_caching.html)

### 6.3. Vì sao hai máy có thể thấy hai nội dung khác nhau?

Giả sử build 7 được deploy lúc 10:00 và build 8 được deploy lúc 11:00:

| Consumer | Trạng thái cache | Kết quả có thể nhận |
| --- | --- | --- |
| Máy A vừa resolve lúc 10:05 | Cache đang còn hiệu lực | Build 7 |
| Máy B resolve lần đầu lúc 11:05 | Chưa có cache | Build 8 |
| Máy A resolve lại lúc 11:10 | Cache changing module chưa hết TTL | Vẫn có thể dùng build 7 |
| Máy A chạy refresh dependency | Bỏ qua cache cũ và kiểm tra remote | Có thể nhận build 8 |

Điều này không nhất thiết là lỗi repository. Nó là hệ quả của version SNAPSHOT có thể thay đổi và cache policy của consumer. Khi báo lỗi tích hợp, cần ghi nhận thời điểm resolve, repository URL, timestamped snapshot được chọn và trạng thái cache.

## 7. Mức kiểm chứng phù hợp cho SNAPSHOT

SNAPSHOT được dùng để kiểm tra tiến triển của dự án. Dù không cần toàn bộ quy trình release, không nên publish một build hoàn toàn không được kiểm tra.

Một quality gate snapshot thực tế có thể gồm:

1. Compile thành công với JDK/toolchain mục tiêu.
2. Unit test và test quan trọng pass.
3. Static analysis hoặc lint cơ bản pass.
4. JAR có class/resource cần thiết và không chứa secret/test output ngoài ý muốn.
5. POM/Gradle metadata có đúng GAV và dependency cơ bản.
6. Sources/Javadoc artifact được tạo nếu nhóm muốn consumer thử API/tài liệu.
7. Một consumer downstream thử resolve, compile hoặc chạy smoke test.
8. Ghi commit SHA, CI build ID và thời điểm publish.

Mức gate cụ thể phụ thuộc rủi ro và tốc độ phản hồi mong muốn. Ví dụ, mỗi commit trên nhánh feature có thể chạy unit test trước khi publish snapshot cho nhóm nội bộ; build trên nhánh main có thể chạy thêm integration test và smoke test downstream.

Điều không được suy luận: **SNAPSHOT publish thành công không có nghĩa component đã qua validation metadata, chữ ký, checksum hoặc requirements của release.** Với Central Portal Snapshots, Sonatype nói rõ không chạy validation trên các component SNAPSHOT.

## 8. Mức kiểm chứng bắt buộc cho release

Release có mục tiêu phân phối ổn định cho consumer. Trước khi publish lên Maven Central, pipeline nên hoàn tất các bước sau:

1. Chốt source commit/tag và version release không có hậu tố SNAPSHOT.
2. Build từ source đã review, dùng JDK/toolchain và dependency đã kiểm soát.
3. Chạy unit test, integration test, compatibility test và static analysis theo chính sách dự án.
4. Kiểm tra GAV, namespace, POM, license, SCM, developer metadata và dependency scopes.
5. Tạo JAR chính, Sources JAR và Javadoc JAR theo requirements áp dụng.
6. Ký các tệp nội dung cần thiết bằng private signing key; kiểm tra fingerprint và chữ ký.
7. Tạo/kiểm tra checksum và inventory bundle.
8. Upload qua Central Publisher Portal release flow và chờ validation.
9. Xử lý validation error; chỉ publish khi deployment đúng và đã được duyệt.
10. Sau publish, xác minh artifact từ Maven Central và chạy consumer test độc lập.

Khác biệt cốt lõi nằm ở bằng chứng. Với release, nhóm cần biết chính xác commit nào tạo ra artifact nào, tọa độ nào được publish, fingerprint nào ký các tệp và consumer có resolve được bộ tệp công khai hay không.

## 9. Dùng validated deployment để thử trước khi publish release

Không phải lúc nào cũng cần publish một SNAPSHOT chỉ để thử release candidate. Central Publisher Portal có cơ chế cho phép tham chiếu các tệp từ deployment đã qua validation trong build tool để kiểm tra thủ công trước khi publish.

Luồng này khác với Portal Snapshots:

| Portal Snapshots | Validated deployment manual testing |
| --- | --- |
| Version kết thúc bằng -SNAPSHOT | Dùng release candidate đã upload theo release flow |
| Không chạy validation component | Chỉ dùng sau khi bundle đã đạt trạng thái VALIDATED |
| Dành cho pre-release integration | Dành cho kiểm tra đúng bộ tệp đã được Portal validate trước khi publish |
| Có thể được cập nhật cùng tọa độ | Trỏ tới deployment cụ thể hoặc deployment đã VALIDATED |

Publisher có thể cấu hình repository download endpoint của Portal trong Maven/Gradle, sau đó resolve dependency từ deployment đã validate. Sau khi kiểm tra xong, publish chính deployment đó nếu mọi điều kiện đạt. Cách này giúp thử đúng bộ artifact release đã được validation, thay vì dựa vào một SNAPSHOT build khác.

Tham khảo mục [Manually Testing a Deployment Bundle trong Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/#manually-testing-a-deployment-bundle).

## 10. Quy trình CI đề xuất

### 10.1. Nhánh feature và pull request

```mermaid
flowchart TD
    A["Feature / Pull Request"] --> B["Compile + unit test"]
    B --> C{"Pass?"}
    C -- "No" --> D["Sửa lỗi"]
    C -- "Yes" --> E["Review / merge"]
```

Không cấp signing key hoặc publishing token cho pull request không tin cậy. Nếu cần tạo artifact để kiểm thử, dùng pipeline tạm hoặc repository test có quyền hạn giới hạn.

### 10.2. Nhánh tích hợp phát hành SNAPSHOT

```mermaid
flowchart TD
    A["Merge vào main"] --> B["Build + test + static analysis"]
    B --> C{"Quality gate pass?"}
    C -- "No" --> D["Dừng pipeline"]
    C -- "Yes" --> E["Publish version -SNAPSHOT"]
    E --> F["Consumer integration / smoke test"]
    F --> G["Ghi commit + build ID + snapshot metadata"]
```

Snapshot repository có thể là repository nội bộ hoặc Central Portal Snapshots sau khi namespace được bật quyền. Không coi kết quả publish là bằng chứng release đã qua Portal validation.

### 10.3. Tag release

```mermaid
flowchart TD
    A["Release tag / version cố định"] --> B["Clean build + full test"]
    B --> C["POM + JAR + Sources + Javadoc"]
    C --> D["Sign + checksum + inventory"]
    D --> E["Central Portal release upload"]
    E --> F["Portal validation"]
    F --> G{"VALIDATED?"}
    G -- "No" --> H["Sửa lỗi / tạo candidate mới"]
    G -- "Yes" --> I["Manual consumer verification"]
    I --> J["Publish deployment"]
    J --> K["Verify Maven Central"]
```

Luồng release sử dụng version cố định và deployment đã qua validation. Sau publish, không ghi đè cùng GAV; nếu phát hiện lỗi, tạo version mới theo chính sách versioning và thông báo cho consumer.

## 11. Quy tắc chuyển từ SNAPSHOT sang release

Khi dự án sẵn sàng phát hành, không đổi tên file SNAPSHOT thủ công để giả làm release. Hãy thực hiện quy trình versioning và build release rõ ràng:

1. Xác định commit đã được review và chọn version release, ví dụ từ `1.5.0-SNAPSHOT` sang `1.5.0`.
2. Cập nhật version trong POM hoặc Gradle project configuration.
3. Kiểm tra dependency không còn tham chiếu SNAPSHOT ngoài dự kiến.
4. Chạy clean build và full validation trên release source.
5. Tạo artifact và metadata release, ký và kiểm tra checksum.
6. Upload vào release flow, xử lý validation và publish.
7. Ghi provenance liên kết release version với commit, build ID và fingerprint.
8. Cập nhật version development tiếp theo, ví dụ `1.6.0-SNAPSHOT`.

Nếu quy trình cần bảo đảm binary đã thử chính là binary được publish, hãy giữ lại release candidate bundle và dùng cơ chế validated deployment manual testing. Không build lại bằng source hoặc dependency khác sau khi đã kiểm tra candidate mà không chạy lại validation.

## 12. Sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Consumer không nhận SNAPSHOT mới | Maven update policy hoặc Gradle changing cache chưa hết TTL | Dùng Maven -U hoặc Gradle --refresh-dependencies; kiểm tra metadata |
| Maven tải nhầm timestamped build | Metadata snapshot chưa cập nhật hoặc cache cũ | Kiểm tra maven-metadata.xml và repository manager |
| Gradle vẫn dùng binary cũ | Changing module cache còn hiệu lực hoặc build offline | Kiểm tra TTL, bỏ offline và refresh dependency |
| Publish SNAPSHOT bị từ chối | Namespace chưa bật SNAPSHOT hoặc sai endpoint/credentials | Bật SNAPSHOT trên Portal và kiểm tra repository URL/token |
| Gửi SNAPSHOT vào release validation | Dùng nhầm luồng release bundle | Dùng Portal Snapshots route hoặc repository snapshot phù hợp |
| Portal validation báo version cannot be a SNAPSHOT | Đã gửi SNAPSHOT qua luồng release validation tiêu chuẩn | Dùng snapshot publishing endpoint/plugin được hỗ trợ |
| Release có dependency SNAPSHOT | POM hoặc Gradle metadata kéo theo build chưa ổn định | Thay bằng release dependency đã được kiểm chứng trước publish |
| Release candidate khác binary đã test | Build lại sau khi kiểm chứng hoặc dependency/toolchain thay đổi | Giữ artifact candidate, kiểm tra provenance và chạy lại validation nếu binary đổi |
| SNAPSHOT biến mất | Snapshot repository dọn dữ liệu cũ theo retention policy | Publish build mới hoặc dùng release version nếu đã ổn định |
| Consumer production phụ thuộc SNAPSHOT | Dependency mutable và cache khiến kết quả không tái lập | Chuyển sang release version đã kiểm chứng |

## 13. Checklist trước khi publish SNAPSHOT

- [ ] Version có hậu tố SNAPSHOT đúng mục đích.
- [ ] Đã chọn repository snapshot phù hợp và bật quyền nếu dùng Central Portal.
- [ ] Compile, unit test và quality gate cơ bản đạt yêu cầu.
- [ ] POM/Gradle metadata có đúng GAV và dependency.
- [ ] Artifact có class/resource cần thiết và không chứa secret.
- [ ] Consumer thử nghiệm resolve đúng repository.
- [ ] Maven/Gradle cache policy phù hợp với tốc độ cập nhật.
- [ ] Đã lưu commit SHA, build ID, timestamp và repository URL.
- [ ] Consumer biết đây là build thử nghiệm có thể thay đổi và có thời hạn lưu trữ.

## 14. Checklist trước khi publish release

- [ ] Version release cố định, không có hậu tố SNAPSHOT.
- [ ] Source commit/tag đã được review và chốt.
- [ ] Không còn dependency SNAPSHOT ngoài dự kiến.
- [ ] Full test, static analysis và compatibility checks đã đạt.
- [ ] POM và metadata có GAV, license, SCM, developer và dependency đúng.
- [ ] JAR chính, Sources JAR và Javadoc JAR đúng nội dung.
- [ ] Chữ ký và checksum hợp lệ; fingerprint đã được xác minh.
- [ ] Bundle đã được Portal validation chấp nhận.
- [ ] Đã kiểm tra release candidate bằng consumer nếu quy trình yêu cầu.
- [ ] Deployment đúng đã được publish.
- [ ] Consumer Maven/Gradle resolve được từ repository công khai.
- [ ] Provenance, deployment ID và release notes đã được lưu.

## 15. Bài thực hành và câu hỏi tự đánh giá

### Bài 1 — phân tích Maven snapshot metadata

Cho dependency `com.example:report-core:1.5.0-SNAPSHOT` và hai lần deploy. Đọc `maven-metadata.xml` giả định có timestamp/build number mới. Xác định tên file vật lý mà Maven sẽ resolve và giải thích vì sao consumer vẫn khai báo base version SNAPSHOT.

### Bài 2 — cấu hình Maven và Gradle

Tạo project library thử nghiệm. Cấu hình Maven `snapshotRepository` và Gradle Maven Publish repository tới một repository snapshot. Publish hai lần cùng base version. Kiểm tra timestamp metadata và xác nhận consumer nhận build mới sau khi refresh.

### Bài 3 — điều tra cache

Một máy developer thấy build 7 trong khi máy khác thấy build 8 cho cùng GAV SNAPSHOT. Xác định Maven updatePolicy, Gradle changing module TTL, offline mode và metadata repository cần kiểm tra. Đề xuất cách làm cho CI nhận snapshot mới mà không buộc mọi developer tải lại dependency ở mỗi build.

### Bài 4 — thiết kế release gate

Vẽ CI pipeline có hai đường: publish SNAPSHOT cho nhánh tích hợp và publish release cho tag. Ghi rõ test, metadata, signing, checksum, Portal validation, consumer verification và bằng chứng provenance cần lưu ở từng đường.

### Bài 5 — dùng validated deployment để thử release

Một release bundle đã đạt trạng thái VALIDATED nhưng chưa publish. Mô tả cách cấu hình Maven hoặc Gradle consumer để tải artifact từ Portal manual testing endpoint, chạy smoke test và sau đó publish đúng deployment đã kiểm tra.

### Câu hỏi tự đánh giá

1. Vì sao cùng một GAV SNAPSHOT có thể trỏ tới nội dung khác nhau?
2. Timestamp và build number trong Maven snapshot metadata có vai trò gì?
3. Maven updatePolicy và Gradle changing module cache ảnh hưởng thế nào đến consumer?
4. Vì sao SNAPSHOT publish thành công không đồng nghĩa đã qua validation release?
5. Central Portal Snapshots cần điều kiện namespace nào trước khi publish?
6. Release version khác SNAPSHOT ở tính bất biến và khả năng tái lập ra sao?
7. Vì sao không nên dùng SNAPSHOT làm dependency production?
8. Validated deployment manual testing khác Portal Snapshots như thế nào?
9. Cần kiểm tra gì trước khi chuyển từ SNAPSHOT sang release?
10. Nếu binary thay đổi sau khi đã kiểm chứng release candidate, cần làm gì trước khi publish?

SNAPSHOT giúp nhóm phát triển tích hợp nhanh và nhận phản hồi liên tục. Release cần version cố định, artifact có nguồn gốc rõ ràng, metadata chính xác, chữ ký được xác minh và validation đầy đủ. Thiết kế hai luồng riêng với quality gate phù hợp giúp tăng tốc phát triển mà vẫn giữ độ tin cậy của thư viện được phân phối qua Maven Central.

## 16. Tài liệu tham khảo chính thức

- [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): bật namespace SNAPSHOT, publish bằng Maven/Gradle, endpoint snapshot và cách consume.
- [Sonatype — Does the Portal support SNAPSHOT releases?](https://central.sonatype.org/faq/snapshot-releases/): phân biệt Portal Snapshots với release validation và manual testing.
- [Sonatype — Manually Testing a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-api/#manually-testing-a-deployment-bundle): dùng bundle đã VALIDATED trong Maven/Gradle trước khi publish.
- [Apache Maven — Repository Metadata Model](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/repository-metadata.html): timestamp, build number và snapshotVersions metadata.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): updatePolicy và checksumPolicy cho repository.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): changing dependencies, cache TTL và refresh dependencies.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): cấu hình publication và Maven repository.

Các chính sách Portal, thời gian lưu trữ và phiên bản plugin có thể thay đổi. Trước release thực tế, hãy đối chiếu tài liệu Sonatype và Gradle hiện hành; không xem kết quả SNAPSHOT là thay thế cho release validation.

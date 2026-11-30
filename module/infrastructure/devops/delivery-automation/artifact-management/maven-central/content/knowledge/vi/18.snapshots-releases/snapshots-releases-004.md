# Cấu hình nơi xuất bản và nơi tải SNAPSHOT trong Maven hoặc Gradle

Trong quá trình phát triển thư viện JVM, nhóm thường cần phát hành các bản build chưa phải release cuối để ứng dụng khác tích hợp và kiểm thử. Maven gọi các phiên bản này là **SNAPSHOT**, thường có hậu tố `-SNAPSHOT`. Một SNAPSHOT có thể được cập nhật nhiều lần dưới cùng version, vì vậy nơi publish và nơi consumer tải về cần được cấu hình riêng, có chính sách làm mới metadata/cache phù hợp.

Với Maven Central, cần lưu ý một điểm đặc thù: Central Portal hỗ trợ SNAPSHOT qua một snapshot repository riêng, nhưng cách publish khác với release chính thức. Namespace phải bật tính năng SNAPSHOT; snapshot không trải qua validation như release và được dọn sau một khoảng thời gian. Với release cố định, dự án tiếp tục dùng quy trình Central Publishing Portal tương ứng.

Bài học thuộc chương **SNAPSHOT và release** trong module quản lý artifact Maven Central. Module hướng dẫn quy trình sử dụng và xuất bản thư viện JVM từ GAV, namespace, POM, ký artifact đến tích hợp Maven, Gradle và CI/CD để phân phối thư viện có nguồn gốc rõ ràng.

Sau bài học, bạn có thể:

- Phân biệt version SNAPSHOT với release cố định và hiểu vì sao SNAPSHOT có thể thay đổi.
- Phân biệt nơi publish artifact với repository mà consumer dùng để tải dependency.
- Cấu hình publish SNAPSHOT lên Central Portal hoặc repository nội bộ bằng Maven.
- Cấu hình publish và consume SNAPSHOT bằng Gradle.
- Thiết lập update policy và cache refresh để nhận bản SNAPSHOT mới.
- Nhận biết giới hạn validation, thời gian lưu giữ và các rủi ro khi dùng SNAPSHOT trong pipeline.

## 1. SNAPSHOT là gì và khi nào nên dùng?

Một version kết thúc bằng `-SNAPSHOT` biểu thị bản phát triển đang thay đổi. Ví dụ:

```text
com.acme.platform:date-utils:1.4.0-SNAPSHOT
```

Nhóm có thể publish lại version này nhiều lần khi sửa code. Consumer vẫn khai báo cùng tọa độ `1.4.0-SNAPSHOT`, nhưng repository có thể trả về nội dung mới sau khi metadata được cập nhật và cache được làm mới.

Khi deploy lên Maven repository hỗ trợ unique snapshots, server thường lưu artifact vật lý với timestamp và build number, ví dụ:

```text
1.4.0-20261130.071530-4
```

Tệp `maven-metadata.xml` liên kết version cơ sở `1.4.0-SNAPSHOT` với bản timestamp mới nhất. Consumer khai báo version cơ sở; Maven/Gradle đọc metadata để tìm artifact tương ứng. Không tự ghi timestamped version vào dependency declaration.

| Loại version | Có thể ghi đè cùng version? | Mục đích |
|---|---|---|
`1.4.0-SNAPSHOT` | Có, theo chính sách snapshot repository | Tích hợp và kiểm thử trong quá trình phát triển |
`1.4.0-rc.1` hoặc `1.4.0-beta.1` | Theo chính sách repository; không tự đồng nghĩa SNAPSHOT | Bản tiền phát hành có version phân biệt |
`1.4.0` | Không nên thay đổi nội dung sau khi phát hành | Release ổn định cho consumer |

Không dùng SNAPSHOT làm dependency cố định của ứng dụng production nếu cần build có thể tái lập. Cùng một GAV SNAPSHOT có thể trỏ tới bytecode khác nhau ở các thời điểm khác nhau.

## 2. Phân biệt nơi publish và nơi consume

Publisher và consumer có cấu hình khác nhau, dù có thể cùng trỏ tới một snapshot repository:

| Công cụ | Nơi cấu hình publish | Nơi cấu hình consume |
|---|---|---|
Maven | `<distributionManagement><snapshotRepository>` trong POM; credential ở `settings.xml` | `<repositories><repository>` trong POM hoặc profile |
Gradle | `publishing.repositories` trong build script; credential từ Gradle properties/secret store | `repositories` ở cấp project hoặc settings |

Hai lỗi cấu hình thường gặp:

- Chỉ thêm repository trong phần consume rồi chạy deploy, khiến Maven/Gradle vẫn không biết phải upload SNAPSHOT tới đâu.
- Chỉ cấu hình snapshot repository ở phía publish, khiến consumer không tìm thấy dependency vì chưa khai báo nơi tải.

Với Central Portal, snapshot repository công khai hiện dùng URL:

```text
https://central.sonatype.com/repository/maven-snapshots/
```

URL này dành cho SNAPSHOT. Nó không phải endpoint phát hành release cố định của Central Portal. Release cần đi theo Central Publishing Portal và công cụ phát hành tương ứng.

## 3. Bật quyền SNAPSHOT cho namespace trên Central Portal

Trước khi publish SNAPSHOT lên Central Portal, namespace phải được đăng ký và bật tính năng SNAPSHOT:

1. Đăng nhập Central Portal bằng tài khoản có quyền quản lý namespace.
2. Mở trang **Namespaces**.
3. Tìm namespace cần dùng, mở menu hành động của namespace.
4. Chọn **Enable SNAPSHOTs**.
5. Xác nhận thao tác và kiểm tra namespace hiển thị trạng thái SNAPSHOT đã bật.

Việc bật SNAPSHOT áp dụng cho namespace được chọn. Không suy ra rằng một namespace khác trong cùng tài khoản cũng đã được bật.

### Đặc điểm của Central Portal SNAPSHOT

- SNAPSHOT được phục vụ ở snapshot repository riêng, không phải release repository thông thường của Maven Central.
- Không có bước validation component giống quy trình release cố định.
- SNAPSHOT có thể bị ghi đè và không có các bảo đảm bất biến như release chính thức.
- SNAPSHOT hiện được dọn sau **90 ngày**.
- Nếu cần thử một release đã qua validation trước khi công khai, hãy dùng cơ chế kiểm thử deployment đã validation của Portal; đừng nhầm cơ chế đó với SNAPSHOT repository.

Vì không có validation, nhóm phải tự kiểm tra POM, artifact, chữ ký và khả năng tiêu thụ trước khi cho các nhóm khác dùng SNAPSHOT.

## 4. Publish SNAPSHOT bằng Maven

Có hai cách thường gặp khi publish lên Central Portal:

1. Dùng Central Publishing Maven Plugin phiên bản **0.7.0 trở lên**. Plugin hỗ trợ SNAPSHOT trực tiếp và tự định tuyến version có hậu tố `-SNAPSHOT` tới vị trí phù hợp.
2. Dùng Maven Deploy Plugin tương thích giao thức deploy để gửi trực tiếp tới Central Portal snapshot repository.

Không nhầm hai luồng này với publish release cố định. Central Publishing Maven Plugin xử lý release theo luồng Portal; snapshot endpoint riêng vẫn hỗ trợ giao thức deploy tương thích Maven để tối đa khả năng tương thích công cụ.

### Cách A: Central Publishing Maven Plugin

Trong `pom.xml`, cấu hình plugin:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>0.12.0</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Version `0.12.0` là ví dụ; hãy pin version đã được dự án kiểm tra và bảo đảm không thấp hơn `0.7.0` để hỗ trợ SNAPSHOT. Khi project version kết thúc bằng `-SNAPSHOT`, plugin tự upload tới Central Portal snapshot repository.

Credential Portal nằm trong user settings, ID phải khớp với `publishingServerId`:

```xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
```

Các giá trị trên là placeholder. Dùng user token được tạo trong Central Portal, lưu trong secret store hoặc user settings không commit vào Git. Không dùng mật khẩu đăng nhập Portal thay cho token nếu quy trình yêu cầu user token.

Chạy:

```sh
mvn clean deploy
```

Plugin nhận biết version SNAPSHOT và tự định tuyến. Nếu dự án muốn lưu SNAPSHOT ở repository do tổ chức tự host, plugin cũng tôn trọng cấu hình Maven `distributionManagement`; cần khai báo `snapshotRepository` hoặc repository có snapshot policy bật.

### Cách B: Maven Deploy Plugin trực tiếp tới Central snapshots

Nếu dùng Maven Deploy Plugin mặc định, khai báo đích snapshot trong `distributionManagement`:

```xml
<distributionManagement>
    <snapshotRepository>
        <id>central-snapshots</id>
        <name>Central Portal Snapshots</name>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

Trong `settings.xml`, tạo server có ID khớp:

```xml
<settings>
    <servers>
        <server>
            <id>central-snapshots</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
```

Chạy từ project có version SNAPSHOT:

```sh
mvn clean deploy
```

Maven chọn `snapshotRepository` vì version kết thúc bằng `-SNAPSHOT`. Credential được lấy từ `settings.xml` theo ID `central-snapshots`. Nếu ID không khớp, Maven có thể không tìm thấy credential hoặc nhận lỗi xác thực.

Không dùng cấu hình trên để publish release cố định tới Central. URL snapshot chỉ dành cho SNAPSHOT; release cần quy trình Central Publishing Portal.

## 5. Consume SNAPSHOT bằng Maven

Consumer cần khai báo snapshot repository trong phần `<repositories>`. Ví dụ:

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
```

`<releases><enabled>false</enabled></releases>` ngăn Maven tìm release ở snapshot repository. `<snapshots><enabled>true</enabled></snapshots>` bật tìm SNAPSHOT. `updatePolicy` quyết định tần suất Maven kiểm tra metadata mới.

Các chính sách phổ biến:

| Giá trị | Hành vi |
|---|---|
`always` | Kiểm tra metadata ở mỗi lần resolve |
`daily` | Kiểm tra tối đa một lần mỗi ngày; đây là mặc định phổ biến |
`interval:10` | Kiểm tra lại sau mỗi 10 phút |
`never` | Không tự kiểm tra metadata mới |

Với dự án đang phát triển, `always` hoặc một interval ngắn giúp nhận bản mới nhanh hơn nhưng làm tăng request mạng. Với build ổn định, chọn chính sách phù hợp và ưu tiên version release cố định.

Dependency khai báo version cơ sở:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>date-utils</artifactId>
        <version>1.4.0-SNAPSHOT</version>
    </dependency>
</dependencies>
```

Không cần khai báo timestamped version. Maven đọc `maven-metadata.xml` để xác định snapshot build mới nhất.

### Buộc Maven kiểm tra SNAPSHOT mới

Maven thường cache thông tin repository theo update policy. Khi cần kiểm tra bản mới ngay, có thể dùng:

```sh
mvn -U clean verify
```

`-U` yêu cầu Maven kiểm tra các snapshot đã cập nhật và các release còn thiếu. Đây là cách làm mới cho một lần chạy; không thay thế chính sách update dài hạn trong POM/settings.

## 6. Publish SNAPSHOT bằng Gradle

Gradle có plugin `maven-publish` để tạo Maven publication và gửi tới repository tương thích Maven. Central Portal snapshot repository hỗ trợ luồng này. Điều đó không có nghĩa generic `maven-publish` có thể phát hành release cố định lên Central Portal; release vẫn cần công cụ hỗ trợ Central Publisher API.

Ví dụ Kotlin DSL cho thư viện Java:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.platform"
version = "1.4.0-SNAPSHOT"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "centralSnapshots"
            url = uri("https://central.sonatype.com/repository/maven-snapshots/")
            credentials {
                username = providers.gradleProperty("centralSnapshotsUsername").get()
                password = providers.gradleProperty("centralSnapshotsPassword").get()
            }
        }
    }
}
```

`group`, `version` và publication quyết định tọa độ artifact. Khi version kết thúc bằng `-SNAPSHOT`, Gradle upload tới snapshot endpoint đã khai báo.

Đặt credential ngoài build script, ví dụ trong file `gradle.properties` ở Gradle User Home:

```properties
centralSnapshotsUsername=PORTAL_TOKEN_USERNAME
centralSnapshotsPassword=PORTAL_TOKEN_PASSWORD
```

Trong CI, truyền hai property qua secret manager bằng biến môi trường:

```text
ORG_GRADLE_PROJECT_centralSnapshotsUsername
ORG_GRADLE_PROJECT_centralSnapshotsPassword
```

Các tên trên là tên biến; giá trị phải được cấu hình trong secret manager của CI. Chỉ cấp token cho job publish được bảo vệ. Không commit file chứa token, không in biến môi trường hoặc credential ra log.

Chạy:

```sh
./gradlew publish
```

Task cụ thể có thể là `publishMavenJavaPublicationToCentralSnapshotsRepository` tùy tên publication và repository. Có thể liệt kê task bằng:

```sh
./gradlew tasks --all
```

Nếu build có cả release và snapshot, cấu hình URL dựa trên version hoặc tách repository/task có chủ đích. Không để một lệnh release vô tình upload version cố định vào snapshot repository.

## 7. Consume SNAPSHOT bằng Gradle

Trong build script của consumer, thêm snapshot repository bên cạnh Maven Central:

```kotlin
repositories {
    maven {
        name = "centralPortalSnapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")

        content {
            includeModule("com.acme.platform", "date-utils")
        }
    }

    mavenCentral()
}

dependencies {
    implementation("com.acme.platform:date-utils:1.4.0-SNAPSHOT")
}
```

Filter `includeModule` giới hạn repository snapshot cho đúng module cần thiết. Điều này tránh truy vấn snapshot repository cho mọi dependency khác. `mavenCentral()` tiếp tục phục vụ các dependency release thông thường.

Snapshot repository của Central Portal là công khai để tải; consumer không cần publishing token. Token chỉ cần cho publisher có quyền upload.

### Gradle cache và làm mới SNAPSHOT

Gradle tự xem dependency có hậu tố `-SNAPSHOT` là changing dependency. Theo mặc định, metadata và artifact của changing dependency được cache 24 giờ. Vì vậy, publisher có thể đã upload build mới nhưng consumer vẫn dùng bản cache cũ trong thời gian TTL.

Để kiểm tra bản mới ngay:

```sh
./gradlew --refresh-dependencies build
```

Nếu muốn giảm TTL trong môi trường phát triển:

```kotlin
configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor(10, "minutes")
}
```

TTL ngắn làm Gradle hỏi repository thường xuyên hơn và có thể tăng thời gian build. Không nên đặt TTL bằng 0 cho mọi build production nếu không có nhu cầu rõ ràng. Với release ổn định, dùng version cố định và tránh phụ thuộc vào SNAPSHOT.

## 8. Publish và consume SNAPSHOT trên repository nội bộ

Không phải mọi nhóm đều muốn đưa bản SNAPSHOT lên Central Portal. Repository manager nội bộ như Nexus Repository hoặc Artifactory có thể lưu snapshot riêng để giới hạn người truy cập và kiểm soát thời gian lưu.

### Maven với repository nội bộ

POM publisher:

```xml
<distributionManagement>
    <snapshotRepository>
        <id>company-snapshots</id>
        <name>Company Maven Snapshots</name>
        <url>https://repo.example.org/maven-snapshots/</url>
    </snapshotRepository>
    <repository>
        <id>company-releases</id>
        <name>Company Maven Releases</name>
        <url>https://repo.example.org/maven-releases/</url>
    </repository>
</distributionManagement>
```

Trong `settings.xml`, cấu hình credential theo từng ID:

```xml
<settings>
    <servers>
        <server>
            <id>company-snapshots</id>
            <username>SNAPSHOT_USER</username>
            <password>SNAPSHOT_PASSWORD</password>
        </server>
        <server>
            <id>company-releases</id>
            <username>RELEASE_USER</username>
            <password>RELEASE_PASSWORD</password>
        </server>
    </servers>
</settings>
```

Consumer khai báo URL nội bộ trong `<repositories>` và bật snapshot policy tương tự ví dụ Central Portal. Với repository manager, nhóm có thể dùng một virtual/group repository để hợp nhất release và snapshot endpoint cho consumer, nhưng cần bảo đảm snapshot/release policy được cấu hình đúng ở server.

### Gradle với repository nội bộ

Publisher có thể chọn URL theo version:

```kotlin
publishing {
    repositories {
        maven {
            name = "companySnapshots"
            url = uri("https://repo.example.org/maven-snapshots/")
            credentials {
                username = providers.gradleProperty("companySnapshotsUsername").get()
                password = providers.gradleProperty("companySnapshotsPassword").get()
            }
        }
    }
}
```

Consumer thêm repository nội bộ trong `repositories` và giới hạn content theo group/module nếu cần. Credential publish và credential consume có thể khác nhau; không cấp quyền upload cho ứng dụng chỉ cần đọc dependency.

## 9. Phân biệt SNAPSHOT với bản release và deployment đã validation

| Tiêu chí | SNAPSHOT repository | Release cố định trên Maven Central | Deployment đã validation nhưng chưa publish |
|---|---|---|---|
Version | Kết thúc bằng `-SNAPSHOT` | Version cố định như `1.4.0` | Version release dự kiến |
Có thể thay nội dung cùng version | Có | Không | Deployment chưa public; kiểm tra theo Portal |
Validation Central | Không thực hiện validation SNAPSHOT | Có validation theo quy trình release | Đã qua validation |
Mục đích | Tích hợp phát triển | Phân phối ổn định | Thử nghiệm release trước khi công khai |
Thời gian lưu | SNAPSHOT Central hiện dọn sau 90 ngày | Theo chính sách lưu trữ component release | Phụ thuộc deployment/Portal |
Consumer endpoint | Snapshot repository riêng | Maven Central release repository | Cơ chế tham chiếu deployment đã validation |

Không dùng snapshot repository để kiểm thử quy trình validation của release. Nếu cần xác minh một bản release đã qua validation trước khi publish, dùng cơ chế Portal hỗ trợ tham chiếu deployment đã validation.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
Central Portal từ chối publish SNAPSHOT | Namespace chưa bật SNAPSHOT | Bật SNAPSHOT cho đúng namespace trong Portal |
Maven không deploy vào snapshot endpoint | Thiếu `snapshotRepository`, sai URL hoặc version không có hậu tố `-SNAPSHOT` | Kiểm tra GAV, distributionManagement và repository ID |
Maven báo lỗi xác thực | Server ID không khớp hoặc token sai/hết hạn | So khớp ID trong settings, kiểm tra user token và quyền namespace |
Gradle task publish không tìm thấy repository | Sai tên repository/task hoặc chưa áp dụng `maven-publish` | Kiểm tra plugins DSL, tên publication/repository và `tasks --all` |
Consumer không tìm thấy SNAPSHOT | Chưa khai báo snapshot repository hoặc snapshot policy đang tắt | Thêm repository đúng URL và bật snapshots |
Consumer vẫn tải bản cũ | Maven/Gradle cache chưa refresh hoặc metadata chưa cập nhật | Dùng Maven `-U`, Gradle `--refresh-dependencies`, kiểm tra TTL |
Maven Central release không có SNAPSHOT | Chỉ khai báo `mavenCentral()` | Thêm Central Portal snapshots URL riêng |
Release version bị upload vào snapshot repository | Cấu hình URL/task không phân biệt version | Tách endpoint và chặn publish khi version không kết thúc bằng `-SNAPSHOT` |
SNAPSHOT biến mất sau một thời gian | Portal dọn snapshot sau 90 ngày | Publish lại khi còn phát triển hoặc dùng repository nội bộ có retention phù hợp |
Build production không tái lập | Dependency trỏ tới SNAPSHOT thay đổi | Chuyển sang release version cố định và khóa dependency phù hợp |

## 11. Checklist trước khi publish và consume

### Publisher

- [ ] Version kết thúc bằng `-SNAPSHOT`.
- [ ] Namespace Central Portal đã bật SNAPSHOT nếu publish lên Central.
- [ ] Đã chọn đúng Central Publishing Maven Plugin hoặc snapshot endpoint deploy tương thích.
- [ ] Maven `snapshotRepository` hoặc Gradle `publishing.repositories` trỏ đúng URL.
- [ ] Server ID/Gradle property khớp credential lấy từ secret store.
- [ ] Credential thuộc tài khoản có quyền publish namespace.
- [ ] POM, JAR, sources/Javadoc và chữ ký/checksum cần thiết đã được kiểm tra.
- [ ] Pipeline không dùng snapshot repository cho version release cố định.

### Consumer

- [ ] Đã khai báo đúng snapshot repository trong Maven `repositories` hoặc Gradle `repositories`.
- [ ] Maven bật `snapshots` và tắt `releases` cho snapshot endpoint.
- [ ] Gradle content filter giới hạn module cần lấy nếu có thể.
- [ ] Update policy/TTL phù hợp với tốc độ cập nhật mong muốn.
- [ ] Đã biết cách refresh cache khi cần kiểm tra build mới.
- [ ] Không dùng SNAPSHOT cho dependency production cần tính tái lập.

## 12. Bài tập tự kiểm tra

**Bài 1.** Publisher đã chạy `mvn deploy` thành công với version `1.4.0-SNAPSHOT`, nhưng consumer không tìm thấy dependency. Nên kiểm tra gì trước?

**Đáp án:** Kiểm tra consumer đã khai báo Central Portal snapshots URL trong `<repositories>` và bật `<snapshots><enabled>true</enabled></snapshots>` chưa. Cấu hình publish không tự thêm snapshot repository vào build của consumer.

**Bài 2.** Namespace chưa bật SNAPSHOT nhưng token publish hợp lệ. Upload có thành công không?

**Đáp án:** Không thể chỉ dựa vào token. Namespace cần được bật tính năng SNAPSHOT trong Central Portal trước khi publish loại version này.

**Bài 3.** Gradle vẫn dùng SNAPSHOT cũ dù publisher vừa upload bản mới. Cách làm mới một lần là gì?

**Đáp án:** Chạy `./gradlew --refresh-dependencies build` để Gradle kiểm tra lại metadata và artifact của changing dependency.

**Bài 4.** Có thể dùng `mavenCentral()` để tải SNAPSHOT từ Central Portal không?

**Đáp án:** Không. Cần khai báo riêng `https://central.sonatype.com/repository/maven-snapshots/`. `mavenCentral()` phục vụ các release thông thường.

**Bài 5.** Vì sao không nên đưa `1.4.0-SNAPSHOT` vào ứng dụng production?

**Đáp án:** Cùng GAV có thể được publish lại với nội dung khác, cache có thể trả các bản khác nhau và Central Portal dọn SNAPSHOT sau 90 ngày. Dùng release cố định giúp dependency ổn định và build có thể tái lập.

## 13. Quy trình vận hành đề xuất

1. **Chọn mục đích.** Dùng SNAPSHOT cho tích hợp thử nghiệm; dùng release cố định cho consumer cần ổn định.
2. **Bật namespace.** Xác minh namespace và bật SNAPSHOT trong Central Portal nếu dùng snapshot repository của Central.
3. **Cấu hình publisher.** Maven dùng Central Publishing Maven Plugin hỗ trợ SNAPSHOT hoặc Deploy Plugin với `snapshotRepository`; Gradle dùng `maven-publish` tới snapshot endpoint.
4. **Bảo vệ credential.** Dùng user token/credential của repository trong Maven settings hoặc Gradle properties/CI secrets.
5. **Publish.** Build, kiểm tra artifact và upload version `-SNAPSHOT`.
6. **Cấu hình consumer.** Thêm snapshot repository riêng, bật snapshot policy và giới hạn module cần thiết.
7. **Làm mới cache.** Dùng Maven `-U` hoặc Gradle `--refresh-dependencies` khi cần nhận build mới.
8. **Chuyển sang release.** Khi ổn định, phát hành version cố định qua quy trình Central Publishing Portal và kiểm chứng như một release chính thức.

## Tài liệu tham khảo

- [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/)
- [Sonatype — Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Apache Maven — POM Reference: Distribution Management](https://maven.apache.org/pom.html#distribution-management)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html)

Hãy cấu hình riêng nơi publish và nơi consume, bật đúng snapshot policy và hiểu rằng SNAPSHOT có thể thay đổi. Với Central Portal, bật tính năng cho namespace trước, dùng snapshot endpoint riêng và chuyển sang release cố định khi phiên bản đã sẵn sàng công khai.

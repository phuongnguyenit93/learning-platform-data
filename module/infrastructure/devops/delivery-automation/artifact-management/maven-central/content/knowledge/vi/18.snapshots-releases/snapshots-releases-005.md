# Hiểu metadata và các bản SNAPSHOT có dấu thời gian

## 1. Vì sao SNAPSHOT cần metadata?

Trong quá trình phát triển thư viện JVM, nhóm thường cần chia sẻ một bản build mới cho ứng dụng kiểm thử trước khi phát hành phiên bản ổn định. Nếu mỗi lần build đều phải đổi version, người tiêu thụ sẽ phải sửa dependency liên tục. Maven giải quyết nhu cầu này bằng version có hậu tố `-SNAPSHOT`, ví dụ `1.4-SNAPSHOT`.

Một SNAPSHOT là một phiên bản phát triển có thể được cập nhật nhiều lần. Khi publisher deploy lại cùng base version, repository thường lưu file với version thực có timestamp và build number, chẳng hạn `1.4-20261130.093015-4`. Consumer vẫn khai báo dependency bằng `1.4-SNAPSHOT`; Maven đọc metadata trong repository để tìm file thực tương ứng.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, hiểu metadata và các bản SNAPSHOT có dấu thời gian giúp publisher và consumer phân biệt version mà con người khai báo với tên file cụ thể trong repository. Bài học này tập trung vào `maven-metadata.xml`, timestamp, build number, classifier, quy tắc cache và cách phát hành/tiêu thụ SNAPSHOT qua Central Portal.

Sau bài học, bạn có thể:

- Phân biệt base version `-SNAPSHOT` với resolved timestamped version.
- Đọc metadata ở cấp group, artifact và version.
- Giải thích vai trò của `snapshot`, `snapshotVersions`, `timestamp`, `buildNumber`, `updated` và `lastUpdated`.
- Tự đối chiếu tên file POM/JAR với metadata cho đúng classifier và extension.
- Cấu hình repository publish riêng cho snapshot và release.
- Điều chỉnh chính sách cập nhật metadata/cache khi consume SNAPSHOT.
- Hiểu cách Central Portal hỗ trợ SNAPSHOT và sự khác nhau với release công khai trên Maven Central.

## 2. SNAPSHOT và release khác nhau thế nào?

### 2.1. Base version là tên dependency mà developer khai báo

Một dependency SNAPSHOT thường có hậu tố `-SNAPSHOT`:

```xml
<dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>report-core</artifactId>
    <version>1.4-SNAPSHOT</version>
</dependency>
```

`1.4-SNAPSHOT` là **base version**. Nó đại diện cho nhánh phát triển đang tiếp tục thay đổi. Cùng tọa độ GAV có thể được deploy nhiều lần với nội dung khác nhau; vì vậy, chỉ nhìn vào base version chưa đủ để xác định chính xác byte của một lần build.

Ngược lại, release như `1.4.0` là phiên bản đã phát hành. Theo mô hình repository Maven Central, nội dung của một release không được thay thế sau khi công bố. Consumer có thể dựa vào GAV release để nhận cùng một artifact qua các lần build.

| Thuộc tính | SNAPSHOT | Release |
| --- | --- | --- |
| Ví dụ version | `1.4-SNAPSHOT` | `1.4.0` |
| Mục đích | Tích hợp và kiểm thử trong quá trình phát triển | Phân phối phiên bản ổn định |
| Nội dung tại cùng base GAV | Có thể thay đổi qua các lần deploy | Bất biến sau khi publish |
| Metadata timestamp | Dùng để tìm lần deploy cụ thể | Không dùng cơ chế snapshot timestamp |
| Repository | Snapshot repository | Release repository/Maven Central |
| Cache | Cần chính sách cập nhật phù hợp | Có thể cache lâu dài |

Không nên dùng SNAPSHOT làm dependency cho một build release cần tái lập. Một build hôm nay có thể nhận byte khác với build ngày mai dù POM consumer không đổi. Khi cần phát hành, hãy chốt một release version và dùng chính tọa độ đó trong các ứng dụng phụ thuộc.

### 2.2. Timestamped version là định danh của một lần deploy

Giả sử publisher deploy `com.example.platform:report-core:1.4-SNAPSHOT` ba lần. Repository có thể tạo ra các phiên bản thực:

```text
1.4-20261130.084500-1
1.4-20261130.091210-2
1.4-20261130.093015-3
```

Trong ví dụ này:

- `20261130` là ngày theo UTC: năm, tháng, ngày.
- `093015` là thời gian theo UTC: giờ, phút, giây.
- `3` là build number của lần deploy tương ứng.

Tên file có thể là:

```text
report-core-1.4-20261130.093015-3.pom
report-core-1.4-20261130.093015-3.jar
report-core-1.4-20261130.093015-3-sources.jar
```

Thư mục version trong Maven Repository Layout vẫn dùng base version:

```text
com/example/platform/report-core/1.4-SNAPSHOT/
```

Điều này rất quan trọng: **thư mục là `1.4-SNAPSHOT`, còn tên file có thể mang timestamp và build number**. Maven dùng metadata để nối hai cách biểu diễn này. Không tự tạo thư mục `1.4-20261130.093015-3/` thay cho thư mục base version.

## 3. `maven-metadata.xml` là gì?

Repository Maven chứa file metadata tên `maven-metadata.xml`. Đây là file XML phục vụ việc khám phá version và phân giải SNAPSHOT. Metadata không phải artifact mà người dùng khai báo trực tiếp như một dependency; Maven tự đọc và xử lý trong quá trình resolution. Repository thường quản lý metadata cùng checksum của nó.

Apache Maven phân biệt ba loại metadata theo vị trí thư mục:

| Loại | Vị trí | Mục đích chính |
| --- | --- | --- |
| **G-level** | Thư mục tương ứng `groupId` | Ánh xạ plugin prefix tới `artifactId` cho Maven plugin |
| **A-level** | Thư mục tương ứng `groupId/artifactId` | Khám phá danh sách version của artifact |
| **V-level** | Thư mục tương ứng `groupId/artifactId/baseVersion` | Ánh xạ SNAPSHOT base version tới timestamped artifact |

Với bài học này, V-level metadata là phần quan trọng nhất. Nó nằm trong thư mục `1.4-SNAPSHOT` và giúp Maven tìm đúng POM/JAR theo extension và classifier. A-level metadata ở thư mục artifact phục vụ việc khám phá version nói chung; G-level metadata chủ yếu phục vụ tra cứu prefix của Maven plugin.

## 4. Đọc metadata của một SNAPSHOT

Một file `maven-metadata.xml` ở cấp version có thể có dạng:

```xml
<metadata>
    <groupId>com.example.platform</groupId>
    <artifactId>report-core</artifactId>
    <version>1.4-SNAPSHOT</version>
    <versioning>
        <snapshot>
            <timestamp>20261130.093015</timestamp>
            <buildNumber>3</buildNumber>
        </snapshot>
        <lastUpdated>20261130093015</lastUpdated>
        <snapshotVersions>
            <snapshotVersion>
                <extension>pom</extension>
                <value>1.4-20261130.093015-3</value>
                <updated>20261130093015</updated>
            </snapshotVersion>
            <snapshotVersion>
                <extension>jar</extension>
                <value>1.4-20261130.093015-3</value>
                <updated>20261130093015</updated>
            </snapshotVersion>
            <snapshotVersion>
                <classifier>sources</classifier>
                <extension>jar</extension>
                <value>1.4-20261130.093015-3</value>
                <updated>20261130093015</updated>
            </snapshotVersion>
            <snapshotVersion>
                <classifier>javadoc</classifier>
                <extension>jar</extension>
                <value>1.4-20261130.093015-3</value>
                <updated>20261130093015</updated>
            </snapshotVersion>
        </snapshotVersions>
    </versioning>
</metadata>
```

Các giá trị ngày giờ và build number trong ví dụ là minh họa. Khi đọc metadata thật, hãy dùng chính giá trị repository trả về, không tự suy ra từ đồng hồ máy build.

### 4.1. `snapshot`

Phần tử `snapshot` mô tả thông tin timestamp/build number của snapshot hiện tại:

- `timestamp`: thời điểm deploy, định dạng UTC `yyyyMMdd.HHmmss`.
- `buildNumber`: số thứ tự tăng dần của lần deploy.
- `localCopy`: cờ cho biết có dùng bản local không mang tên timestamp hay không; mặc định là `false`.

Ví dụ:

```xml
<snapshot>
    <timestamp>20261130.093015</timestamp>
    <buildNumber>3</buildNumber>
    <localCopy>false</localCopy>
</snapshot>
```

Tên resolved version được ghép bằng cách thay hậu tố `-SNAPSHOT` trong base version bằng `-<timestamp>-<buildNumber>`. Với `1.4-SNAPSHOT`, kết quả là `1.4-20261130.093015-3`.

Trong Maven model, `uniqueVersion` của snapshot deployment repository mặc định là `true`: repository gán timestamp và build number để tạo version duy nhất cho mỗi lần deploy. Một số repository cũ có thể hỗ trợ chế độ không duy nhất, nhưng khi cần phân biệt các lần deploy và giữ lịch sử file, hãy dùng cơ chế timestamped snapshot mặc định thay vì tắt unique version.

### 4.2. `snapshotVersions`

`snapshotVersions` ánh xạ từng cặp extension/classifier tới resolved version của artifact tương ứng. Các trường thường gặp:

| Trường | Ý nghĩa |
| --- | --- |
| `classifier` | Classifier như `sources`, `javadoc`, `tests`; có thể vắng mặt với artifact chính |
| `extension` | Phần mở rộng như `jar`, `pom`, `zip` |
| `value` | Timestamped version để tạo tên file thực |
| `updated` | Thời điểm metadata của cặp extension/classifier được cập nhật, UTC `yyyyMMddHHmmss` |

Một snapshot có thể gồm nhiều artifact:

| Extension | Classifier | File được tìm |
| --- | --- | --- |
| `pom` | Không có | `report-core-1.4-20261130.093015-3.pom` |
| `jar` | Không có | `report-core-1.4-20261130.093015-3.jar` |
| `jar` | `sources` | `report-core-1.4-20261130.093015-3-sources.jar` |
| `jar` | `javadoc` | `report-core-1.4-20261130.093015-3-javadoc.jar` |

Maven metadata ghi nhận mapping theo từng extension/classifier. Không nên giả định mọi artifact phụ luôn có cùng thời điểm cập nhật với JAR chính. Khi kiểm tra một sources JAR hoặc Javadoc JAR, hãy tìm đúng `snapshotVersion` có classifier và extension tương ứng.

Danh sách `snapshotVersions` thể hiện mapping mới nhất cho mỗi cặp extension/classifier của base version đó. Nó không phải nhật ký đầy đủ của mọi lần deploy trước đây; các file timestamped cũ có thể còn trong repository nhưng metadata hiện tại trỏ tới bản mới nhất cho từng loại artifact.

### 4.3. `lastUpdated` và `updated` không có cùng định dạng

Metadata dùng hai trường thời gian:

- `timestamp` trong `snapshot`: `yyyyMMdd.HHmmss`, có dấu chấm giữa ngày và giờ.
- `lastUpdated` và `snapshotVersion/updated`: `yyyyMMddHHmmss`, không có dấu chấm.

Các trường này dùng UTC. Không chuyển chúng sang giờ địa phương rồi ghép vào tên file; tên timestamped version phải khớp chính xác metadata repository.

## 5. Đường dẫn và tên file trong repository

Với GAV `com.example.platform:report-core:1.4-SNAPSHOT`, V-level metadata nằm tại:

```text
com/example/platform/report-core/1.4-SNAPSHOT/maven-metadata.xml
```

Sau khi đọc metadata, Maven có thể phân giải file:

```text
com/example/platform/report-core/1.4-SNAPSHOT/
├── maven-metadata.xml
├── maven-metadata.xml.sha1
├── report-core-1.4-20261130.093015-3.pom
├── report-core-1.4-20261130.093015-3.jar
├── report-core-1.4-20261130.093015-3-sources.jar
└── report-core-1.4-20261130.093015-3-javadoc.jar
```

Repository có thể lưu thêm checksum và chữ ký cho từng file theo chính sách của nó. Cây thư mục trên chỉ tập trung vào metadata và payload chính.

Khi consumer khai báo:

```xml
<version>1.4-SNAPSHOT</version>
```

Maven tìm metadata trong thư mục base version, đọc mapping phù hợp rồi tải file timestamped. Consumer thông thường không phải tự viết timestamp vào POM.

## 6. A-level metadata và V-level metadata khác nhau ra sao?

Một `maven-metadata.xml` ở thư mục artifact có thể chứa thông tin khám phá version:

```xml
<metadata>
    <groupId>com.example.platform</groupId>
    <artifactId>report-core</artifactId>
    <versioning>
        <latest>1.5-SNAPSHOT</latest>
        <release>1.4.0</release>
        <versions>
            <version>1.3.0</version>
            <version>1.4.0</version>
            <version>1.5-SNAPSHOT</version>
        </versions>
        <lastUpdated>20261130094500</lastUpdated>
    </versioning>
</metadata>
```

Đây là ví dụ A-level metadata. Nó trả lời câu hỏi “artifact này có những version nào?”. Nó không phải nơi ánh xạ classifier `sources` của `1.5-SNAPSHOT` sang timestamped filename.

V-level metadata nằm trong thư mục `1.5-SNAPSHOT` và trả lời câu hỏi “file cụ thể nào tương ứng với base version này?”. Cả hai loại metadata có thể tồn tại trong cùng một repository, nhưng chúng phục vụ các bước resolution khác nhau.

G-level metadata chủ yếu được Maven dùng để tra cứu plugin prefix. Ví dụ, khi người dùng gọi plugin bằng prefix, Maven có thể tra metadata ở group tương ứng để tìm `artifactId` của plugin.

## 7. Cấu hình repository SNAPSHOT trong Maven

### 7.1. Tách repository publish và repository consume

Maven có hai nhóm cấu hình khác nhau:

- `distributionManagement`: nơi project **deploy** artifact của chính nó.
- `repositories`: nơi project **download** dependency.

Không dùng nhầm URL upload làm URL consume nếu repository server cung cấp endpoint khác nhau. Với một repository nội bộ giả định:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.org/maven/releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.org/maven/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

Khi version kết thúc bằng `-SNAPSHOT`, Maven deploy tới `snapshotRepository`; release version được deploy tới `repository`. ID trong cấu hình phải khớp ID server trong `settings.xml` để Maven lấy đúng credentials.

### 7.2. Khai báo snapshot repository cho consumer

Trong POM của ứng dụng tiêu thụ:

```xml
<repositories>
    <repository>
        <id>company-snapshots</id>
        <name>Company Snapshot Repository</name>
        <url>https://repo.example.org/maven/snapshots/</url>
        <releases>
            <enabled>false</enabled>
        </releases>
        <snapshots>
            <enabled>true</enabled>
            <updatePolicy>interval:5</updatePolicy>
            <checksumPolicy>fail</checksumPolicy>
        </snapshots>
    </repository>
</repositories>

<dependencies>
    <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>report-core</artifactId>
        <version>1.4-SNAPSHOT</version>
    </dependency>
</dependencies>
```

Trong ví dụ:

- `snapshots.enabled=true` cho phép repository được dùng để resolve SNAPSHOT.
- `releases.enabled=false` ngăn Maven tìm release trong repository này.
- `updatePolicy=interval:5` yêu cầu kiểm tra metadata snapshot theo chu kỳ 5 phút.
- `checksumPolicy=fail` làm build thất bại nếu checksum xác minh không thành công.

### 7.3. Chính sách cập nhật metadata

Maven hỗ trợ các giá trị `updatePolicy`:

| Giá trị | Ý nghĩa |
| --- | --- |
| `always` | Kiểm tra cập nhật ở mỗi lần resolve |
| `daily` | Kiểm tra mỗi ngày; đây là mặc định |
| `interval:XXX` | Kiểm tra theo số phút được chỉ định |
| `never` | Chỉ tải nếu chưa có trong local repository |

Nếu developer vừa deploy một SNAPSHOT mới nhưng Maven vẫn dùng bản cũ, nguyên nhân có thể là metadata đang được cache theo `updatePolicy`. Trong trường hợp cần kiểm tra ngay, chạy:

```bash
mvn -U clean verify
```

`-U` buộc Maven kiểm tra các SNAPSHOT được cập nhật và metadata remote. Không nên đặt `always` một cách tùy tiện cho mọi repository trong build lớn; điều này làm tăng request mạng và có thể khiến build chậm hơn. Chọn chu kỳ phù hợp với tốc độ cập nhật và nhu cầu của nhóm.

### 7.4. Cấu hình credentials

Nếu snapshot repository yêu cầu xác thực, đặt thông tin đăng nhập trong `settings.xml`, không ghi password vào POM:

```xml
<settings>
    <servers>
        <server>
            <id>company-snapshots</id>
            <username>REPLACE_WITH_REPOSITORY_USERNAME</username>
            <password>REPLACE_WITH_REPOSITORY_PASSWORD</password>
        </server>
    </servers>
</settings>
```

`server.id` phải khớp với `snapshotRepository.id` khi deploy hoặc `repository.id` khi consume qua cấu hình tương ứng. Trong CI, cấp biến môi trường từ secret store và không in giá trị ra log.

## 8. Cấu hình SNAPSHOT trong Gradle

### 8.1. Publish tới repository khác nhau theo version

Gradle Maven Publish Plugin cho phép chọn URL dựa trên version:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example.platform"
version = "1.5-SNAPSHOT"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "report-core"
        }
    }

    repositories {
        maven {
            name = "projectRepository"
            val releasesRepoUrl = uri("https://repo.example.org/maven/releases/")
            val snapshotsRepoUrl = uri("https://repo.example.org/maven/snapshots/")
            url = if (version.toString().endsWith("-SNAPSHOT")) {
                snapshotsRepoUrl
            } else {
                releasesRepoUrl
            }
        }
    }
}
```

Đây là ví dụ cho repository Maven của tổ chức. Gradle publish dùng version base `1.5-SNAPSHOT`; repository chịu trách nhiệm quản lý metadata và tên file timestamped theo Maven Repository Layout. Không tự nối timestamp vào `version` của project để giả lập snapshot resolution.

### 8.2. Consume SNAPSHOT trong Gradle

Trong `build.gradle.kts` của consumer:

```kotlin
repositories {
    maven {
        name = "companySnapshots"
        url = uri("https://repo.example.org/maven/snapshots/")
        mavenContent {
            snapshotsOnly()
        }
        content {
            includeModule("com.example.platform", "report-core")
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.example.platform:report-core:1.5-SNAPSHOT")
}
```

Giới hạn nội dung repository bằng `includeModule` giúp Gradle chỉ tìm module cụ thể trong snapshot repository. `snapshotsOnly()` giới hạn repository này cho version snapshot. Repository release như Maven Central vẫn được cấu hình riêng.

Gradle tự xem version có hậu tố `-SNAPSHOT` là changing dependency. Mặc định, Gradle cache metadata và artifact của changing dependency trong 24 giờ. Có thể điều chỉnh thời gian cache:

```kotlin
configurations.configureEach {
    resolutionStrategy.cacheChangingModulesFor(10, "minutes")
}
```

Hoặc yêu cầu Gradle làm mới dependency trong một lần chạy:

```bash
./gradlew --refresh-dependencies test
```

`--refresh-dependencies` yêu cầu Gradle kiểm tra lại metadata và artifact; Gradle vẫn so checksum để tránh tải lại dữ liệu không thay đổi. Đối với build cần tái lập, không nên dựa vào SNAPSHOT mutable; hãy phát hành và tiêu thụ release version.

## 9. SNAPSHOT trên Central Publisher Portal

### 9.1. SNAPSHOT không được lưu trong kho release công khai

Maven Central Repository phục vụ artifact release ổn định. Central Publisher Portal có một dịch vụ SNAPSHOT riêng tại:

```text
https://central.sonatype.com/repository/maven-snapshots/
```

Đây là repository riêng để phân phối bản tiền phát hành. SNAPSHOT có thể bị ghi đè và không có các bảo đảm bất biến như release trên Maven Central. Theo tài liệu Sonatype hiện hành, snapshot được dọn sau khoảng 90 ngày và không chạy quy trình validation như release. Nếu cần kiểm thử một bundle đã qua validation trước khi công khai, hãy dùng cơ chế manual testing của deployment `VALIDATED`; đừng nhầm cơ chế đó với kho SNAPSHOT.

### 9.2. Bật quyền SNAPSHOT cho namespace

Trước khi publish, namespace phải được bật quyền SNAPSHOT trong Central Publisher Portal:

1. Đăng nhập Portal và mở danh sách namespace.
2. Chọn menu của namespace muốn dùng.
3. Chọn **Enable SNAPSHOTs**.
4. Xác nhận thao tác và kiểm tra trạng thái đã bật.

Quyền này được bật theo namespace. Có namespace đã đăng ký nhưng chưa được cho phép publish SNAPSHOT; khi đó upload tới endpoint snapshot có thể thất bại dù release publishing đã hoạt động.

### 9.3. Publish bằng Maven

`central-publishing-maven-plugin` hỗ trợ SNAPSHOT trực tiếp từ phiên bản `0.7.0` trở lên. Khi project có version kết thúc bằng `-SNAPSHOT`, plugin sẽ gửi component tới vị trí snapshot phù hợp. Nếu publish tới repository riêng, có thể cấu hình `snapshotRepository` trong `distributionManagement`.

Nếu dùng Maven Deploy Plugin trực tiếp, Sonatype hướng dẫn dùng snapshot endpoint:

```xml
<distributionManagement>
    <snapshotRepository>
        <id>central-portal-snapshots</id>
        <name>Central Portal Snapshots</name>
        <url>https://central.sonatype.com/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

Đặt User Token hoặc credentials theo hướng dẫn Portal trong `settings.xml`, với server ID là `central-portal-snapshots`. Không dùng mật khẩu đăng nhập Portal thay cho User Token nếu quy trình yêu cầu token.

### 9.4. Publish bằng Gradle

Gradle Maven Publish Plugin có thể publish tới endpoint snapshot:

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

Đây là cấu hình repository minh họa. Cấp thông tin xác thực qua Gradle User Home hoặc secret store của CI, không commit vào build script. Sonatype cũng lưu ý các plugin bên thứ ba có thể cần thời gian để hỗ trợ luồng SNAPSHOT mới; nếu plugin không hỗ trợ, có thể dùng khả năng deploy SNAPSHOT chuẩn của Maven hoặc Gradle tới endpoint nêu trên.

### 9.5. Consume SNAPSHOT từ Central Portal

Với Maven consumer, khai báo repository:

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
        </snapshots>
    </repository>
</repositories>
```

Sau đó khai báo dependency bằng base version, ví dụ `1.4-SNAPSHOT`. Với Gradle:

```kotlin
repositories {
    maven {
        name = "centralPortalSnapshots"
        url = uri("https://central.sonatype.com/repository/maven-snapshots/")
        content {
            includeModule("com.example.platform", "report-core")
        }
    }
    mavenCentral()
}
```

Chỉ thêm module thực sự cần snapshot vào repository này. Cấu hình `mavenCentral()` riêng để resolve release dependency.

## 10. SNAPSHOT không đồng nghĩa manual testing deployment

Central Publisher Portal có hai cơ chế có mục đích khác nhau:

| Cơ chế | Mục đích | Validation | Khả năng thay đổi |
| --- | --- | --- | --- |
| Portal SNAPSHOT repository | Chia sẻ bản phát triển để consumer thử nghiệm thường xuyên | Không chạy validation như release | Có thể ghi đè; được dọn theo chính sách lưu giữ |
| Manual testing deployment | Kiểm thử bundle đã upload và vượt validation trước khi publish | Có trạng thái `VALIDATED` | Deployment được kiểm thử trước thao tác Publish; release sau publish theo chính sách bất biến |
| Maven Central release | Phân phối bản chính thức | Qua validation của Portal | Không sửa hoặc thay thế nội dung cùng GAV sau publish |

Nếu cần chia sẻ nhanh một build đang thay đổi, dùng SNAPSHOT repository. Nếu cần xác nhận chính bundle chuẩn bị phát hành đã vượt validation và chạy được trong consumer, dùng manual testing deployment. Nếu cần phân phối chính thức, publish release version sau khi review và kiểm thử.

## 11. Quy trình chuyển từ SNAPSHOT sang release

Ví dụ nhóm phát triển đang làm việc trên `1.5-SNAPSHOT`. Khi tính năng hoàn tất:

1. Chốt commit/tag nguồn và chạy kiểm thử.
2. Cập nhật version thành release theo quy tắc versioning của dự án, ví dụ `1.5.0`.
3. Build artifact, POM, sources, Javadoc, checksum và chữ ký.
4. Upload release qua Central Publisher Portal và chờ validation.
5. Kiểm thử deployment đã validation nếu quy trình yêu cầu.
6. Publish release và xác minh artifact trên Maven Central.
7. Tăng version phát triển tiếp theo, ví dụ `1.6-SNAPSHOT`.

Sơ đồ:

```mermaid
flowchart TD
    A["1.5-SNAPSHOT"] --> B["Deploy snapshot nhiều lần"]
    B --> C["Consumer tích hợp và test"]
    C --> D{"Tính năng đạt release?"}
    D -->|"Chưa"| B
    D -->|"Đạt"| E["Chốt version 1.5.0"]
    E --> F["Build + ký + validation"]
    F --> G["Manual test nếu cần"]
    G --> H["Publish release"]
    H --> I["Tăng version phát triển 1.6-SNAPSHOT"]
```

Không deploy lại nội dung khác vào cùng release GAV sau khi publish. Nếu phát hiện lỗi trong `1.5.0`, phát hành version mới như `1.5.1` theo chính sách dự án. SNAPSHOT cho phép cập nhật liên tục trong giai đoạn phát triển; release cần được giữ ổn định để consumer có thể tái lập build.

## 12. Lỗi thường gặp và cách khắc phục

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Consumer khai báo `1.4-SNAPSHOT` nhưng không resolve được | Repository không bật snapshot hoặc chưa có metadata | Kiểm tra `<snapshots><enabled>true</enabled>` và `maven-metadata.xml` |
| Maven tiếp tục dùng bản cũ | Metadata đang được cache theo `updatePolicy` | Dùng `-U`, kiểm tra `updatePolicy` và local repository |
| Gradle vẫn dùng SNAPSHOT cũ | Changing dependency còn trong cache TTL | Dùng `--refresh-dependencies` hoặc điều chỉnh `cacheChangingModulesFor` |
| File JAR tồn tại nhưng không resolve | `snapshotVersions` thiếu mapping đúng extension/classifier | Kiểm tra metadata ở thư mục base version |
| Sources/Javadoc tải nhầm build | Mapping classifier cũ hoặc artifact phụ chưa được deploy đồng bộ | Kiểm tra `snapshotVersion` theo classifier/extension |
| Timestamp trong tên file không khớp metadata | File bị đổi tên hoặc metadata không đồng bộ | Không tự sửa tên; deploy lại bằng công cụ repository hỗ trợ |
| `maven-metadata.xml` bị xung đột | Nhiều publisher deploy đồng thời hoặc repository không xử lý metadata an toàn | Dùng repository manager hỗ trợ snapshot deployment và điều phối publisher |
| Portal báo không cho phép SNAPSHOT | Namespace chưa bật quyền SNAPSHOT | Bật Enable SNAPSHOTs trong Portal |
| Snapshot deploy tới release repository | Cấu hình `distributionManagement` hoặc Gradle URL chọn sai | Tách `repository` và `snapshotRepository`, kiểm tra version suffix |
| Tưởng SNAPSHOT đã qua validation | Nhầm snapshot publishing với manual testing deployment | Dùng deployment `USER_MANAGED`/`VALIDATED` để kiểm thử bundle đã validation |
| Snapshot không còn tải được sau một thời gian | Repository đã dọn bản cũ theo retention | Deploy lại snapshot cần dùng hoặc chuyển sang release version |

## 13. Bài tập tự kiểm tra

1. Vì sao consumer khai báo `1.4-SNAPSHOT` thay vì `1.4-20261130.093015-3`?
2. Thư mục version của SNAPSHOT dùng base version hay timestamped version?
3. `timestamp` và `buildNumber` trong `snapshot` có vai trò gì?
4. Vì sao `snapshotVersions` cần mapping riêng cho POM, JAR, sources và Javadoc?
5. A-level metadata khác V-level metadata ở mục đích nào?
6. `lastUpdated` và `snapshotVersion/updated` dùng định dạng timestamp nào?
7. Khi Maven dùng SNAPSHOT cũ, bạn kiểm tra `updatePolicy` và dùng tùy chọn dòng lệnh nào?
8. Gradle cache changing dependency trong bao lâu theo mặc định và có thể refresh bằng cách nào?
9. Central Portal SNAPSHOT có chạy validation và có cùng chính sách bất biến như release không?
10. Khi cần kiểm thử bundle đã vượt validation trước khi công khai, nên dùng SNAPSHOT repository hay manual testing deployment?

**Gợi ý trả lời:** (1) Base version cho phép Maven đọc metadata để tìm lần deploy hiện tại; timestamped version là tên file thực. (2) Thư mục dùng base version kết thúc `-SNAPSHOT`. (3) Chúng tạo resolved version duy nhất cho lần deploy. (4) Mỗi extension/classifier có thể được cập nhật ở thời điểm khác nhau. (5) A-level giúp khám phá danh sách version; V-level ánh xạ base SNAPSHOT sang file timestamped. (6) Cả hai dùng UTC `yyyyMMddHHmmss`; trường `snapshot/timestamp` dùng `yyyyMMdd.HHmmss`. (7) Kiểm tra `updatePolicy`, dùng `mvn -U`. (8) Mặc định 24 giờ; dùng `--refresh-dependencies` hoặc `cacheChangingModulesFor`. (9) SNAPSHOT Portal không chạy validation và có thể bị ghi đè/dọn sau thời hạn; release trên Central bất biến. (10) Manual testing deployment ở trạng thái `VALIDATED`.

## 14. Tài liệu tham khảo chính thức

- [Apache Maven — Maven Metadata](https://maven.apache.org/repositories/metadata.html): G-level, A-level và V-level metadata.
- [Apache Maven — Repository Metadata Model](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/repository-metadata.html): cấu trúc `snapshot`, `snapshotVersions`, `timestamp`, `buildNumber`, `updated` và `lastUpdated`.
- [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html): base version, timestamped SNAPSHOT và cách tạo đường dẫn artifact.
- [Apache Maven — Maven Model](https://maven.apache.org/ref/3-LATEST/maven-model/maven.html): `distributionManagement`, `snapshotRepository`, `uniqueVersion`, `updatePolicy` và `checksumPolicy`.
- [Apache Maven — Getting Started Guide](https://maven.apache.org/guides/getting-started/): mục đích và hành vi của SNAPSHOT so với release.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): tách repository snapshot/release trong cấu hình publish.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): changing dependencies, cache TTL và `--refresh-dependencies`.
- [Sonatype Central — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): bật quyền namespace, publish và consume SNAPSHOT qua Central Portal.
- [Sonatype Central — SNAPSHOT Releases FAQ](https://central.sonatype.org/faq/snapshot-releases/): phân biệt snapshot publishing với release và manual testing deployment.

Khi làm việc với SNAPSHOT, hãy nhớ ba lớp thông tin: base version là tọa độ consumer khai báo; V-level metadata ánh xạ extension/classifier sang timestamped version; repository policy quyết định khi nào metadata được làm mới. Tách snapshot repository khỏi release repository và chuyển sang release version khi nội dung đã được chốt để consumer có thể xây dựng phần mềm ổn định, tái lập.

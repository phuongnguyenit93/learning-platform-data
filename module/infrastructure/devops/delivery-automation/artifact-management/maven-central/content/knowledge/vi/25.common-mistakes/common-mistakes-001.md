# Coi mvn install hoặc publishToMavenLocal là đã xuất bản lên Maven Central

Một lệnh build kết thúc với `BUILD SUCCESS` chỉ chứng minh các bước mà lệnh đó thực sự chạy đã thành công. Nó không tự chứng minh artifact đã được tải lên Maven Central, được Central Publisher Portal kiểm tra và được phát hành cho mọi consumer.

Hai lệnh thường gây nhầm lẫn là:

- `mvn install` cài artifact vào Maven local repository trên máy đang build.
- `./gradlew publishToMavenLocal` sao chép publication vào Maven local repository.

Cả hai hữu ích khi phát triển và kiểm thử thư viện giữa các project trên cùng máy. Chúng không gửi artifact lên một kho công khai. Để phát hành thật, cần một luồng publication có đích remote, credentials phù hợp, bundle đạt yêu cầu, validation và trạng thái Published trên Central Publisher Portal.

Bài học thuộc chương **Sai lầm thường gặp** trong module quản lý artifact Maven Central. Module hướng dẫn sử dụng và xuất bản thư viện JVM với GAV, xác minh namespace, chuẩn bị POM, ký artifact và kiểm chứng bản phát hành. Bài này giúp phân biệt thao tác cài đặt local, publish tới một Maven repository bất kỳ và phát hành công khai qua Central Publisher Portal.

Sau bài học, bạn có thể:

- Giải thích chính xác `mvn install`, `mvn deploy`, `publishToMavenLocal` và `publish` làm gì.
- Xác định artifact được ghi vào local repository hay gửi tới remote repository.
- Hiểu vì sao một consumer trên cùng máy có thể resolve được artifact chưa hề được phát hành.
- Phân biệt upload, validation và publish trong Central Publisher Portal.
- Chọn luồng phát hành hiện hành cho Maven và Gradle.
- Kiểm tra một version từ môi trường consumer độc lập sau khi phát hành.

## 1. Phân biệt build, package, install và publish

Các thao tác thường xuất hiện liên tiếp trong quy trình phát hành nhưng có mục đích khác nhau:

| Thao tác | Mục đích | Nơi nhận artifact |
| --- | --- | --- |
| Build/test | Biên dịch và kiểm tra source | Workspace và thư mục build |
| Package | Tạo JAR, POM hoặc output phân phối | `target/` hoặc `build/` |
| Install local | Làm artifact có thể được project khác trên cùng máy sử dụng | Maven local repository |
| Publish remote | Gửi artifact tới một Maven-compatible repository | Remote repository được cấu hình |
| Publish lên Central | Đưa deployment qua Portal validation và công bố trên Maven Central | Central Publisher Portal và Central Repository |

Luồng khái quát:

~~~mermaid
flowchart TD
    A["Source code"] --> B["Build và test"]
    B --> C["Package JAR/POM"]
    C --> D{"Chọn đích"}
    D -->|"Install local"| E["~/.m2/repository"]
    D -->|"Publish remote"| F["Maven repository đã cấu hình"]
    D -->|"Central Portal"| G["Upload deployment bundle"]
    G --> H["Validation"]
    H --> I{"Validation đạt?"}
    I -->|"Không"| J["Sửa lỗi và tạo deployment mới"]
    I -->|"Có"| K["Publish thủ công hoặc autoPublish"]
    K --> L["Maven Central"]
~~~

Local repository là một thư mục trên máy. Remote repository là dịch vụ hoặc kho được truy cập qua mạng. Maven Central là kho công khai, nhưng quy trình publish hiện hành của Central sử dụng Central Publisher Portal để tiếp nhận deployment, validate và phát hành.

Không suy luận đích đến chỉ từ tên lệnh có chữ `install` hoặc `publish`. Hãy kiểm tra cấu hình plugin, repository URL và log của task thực tế.

## 2. Maven: `mvn install` chỉ cài vào local repository

Maven default lifecycle có các phase quan trọng theo thứ tự:

~~~text
validate
  -> compile
  -> test
  -> package
  -> verify
  -> install
  -> deploy
~~~

`mvn install` chạy lifecycle đến phase `install`. Maven tạo artifact và cài artifact cùng POM, metadata liên quan vào local repository để những project khác trên cùng máy có thể khai báo dependency tới nó.

Với cấu hình mặc định, local repository thường ở:

~~~text
~/.m2/repository/
~~~

Trên Windows, đường dẫn thường tương ứng:

~~~text
C:/Users/<user>/.m2/repository
~~~

Ví dụ project có tọa độ:

~~~text
com.acme.codec:codec-core:1.4.0
~~~

Maven thường đặt file local tại:

~~~text
~/.m2/repository/com/acme/codec/codec-core/1.4.0/
├── codec-core-1.4.0.jar
├── codec-core-1.4.0.pom
└── ...
~~~

Có thể chạy:

~~~bash
mvn clean install
~~~

Sau khi lệnh thành công, project khác trên cùng máy có thể resolve `com.acme.codec:codec-core:1.4.0` từ local repository mà không cần tải version đó từ Central.

Điều này không tạo deployment trên Central Publisher Portal. Không có bước upload bundle, Central validation hay trạng thái Published chỉ vì phase `install` đã hoàn tất.

Apache Maven Install Plugin mô tả goal `install:install` là thao tác cài main artifact và các artifact đính kèm vào local repository. Xem [Maven Install Plugin](https://maven.apache.org/plugins/maven-install-plugin/install-mojo.html).

## 3. Maven: `mvn deploy` có nghĩa là deploy tới repository được cấu hình

Trong Maven lifecycle, phase `deploy` đứng sau `install`. Theo cơ chế Maven truyền thống, Maven Deploy Plugin gửi artifact tới remote repository được cấu hình trong POM hoặc qua tham số/plugin configuration.

Ví dụ cấu hình một remote repository:

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.net/repository/releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.net/repository/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

Credentials tương ứng thường được đặt trong `settings.xml` với server ID khớp `company-releases` hoặc `company-snapshots`.

Khi gọi:

~~~bash
mvn clean deploy
~~~

Maven có thể deploy tới Nexus, Artifactory hoặc một remote Maven repository khác. Điều đó vẫn chưa đồng nghĩa artifact đã lên Maven Central. Đích đến phụ thuộc vào cấu hình thực tế của build.

### Lưu ý quan trọng về Central sau ngày 30-06-2025

Maven Central đã ngừng hỗ trợ legacy deployment protocol được Maven Deploy Plugin sử dụng từ ngày **30-06-2025**. Vì vậy, không nên dùng một cấu hình OSSRH/legacy cũ rồi cho rằng `mvn deploy` mặc định sẽ đưa artifact lên Central.

Luồng Maven hiện hành dùng `central-publishing-maven-plugin` để tạo deployment bundle và upload lên Central Publisher Portal. Plugin được cấu hình như Maven build extension; trong luồng đó, lệnh `mvn deploy` kích hoạt chức năng Portal publishing được plugin tích hợp.

Đây là khác biệt quan trọng:

| Cách gọi | Đích thực tế |
| --- | --- |
| `mvn install` | Local Maven repository |
| `mvn deploy` với cấu hình remote repository thông thường | Remote repository được khai báo |
| `mvn deploy` với Central Publishing Maven Plugin được cấu hình | Tạo bundle và gửi tới Central Publisher Portal |
| `mvn deploy` với cấu hình legacy OSSRH cũ | Không còn là luồng deploy trực tiếp được Central hỗ trợ |

Nguồn: [Apache Maven Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle) và [Gradle documentation — Publishing to Maven Central](https://docs.gradle.org/current/userguide/publishing_maven.html#publishing_to_maven_central).

## 4. Maven Central: upload, validation và publish là các trạng thái khác nhau

Khi dùng Central Publisher Portal, gửi bundle lên Portal chưa đồng nghĩa component đã được công bố cho consumer.

Luồng thông thường:

1. Build JAR, POM, sources/Javadoc và chữ ký theo yêu cầu.
2. Plugin gom các file thành deployment bundle.
3. Bundle được upload lên Central Publisher Portal.
4. Portal chạy validation và trả kết quả.
5. Deployment hợp lệ được publish thủ công hoặc tự động theo cấu hình.
6. Artifact được đồng bộ và cung cấp trên Maven Central.

Một log có thể cho thấy:

~~~text
Uploaded bundle successfully
Deployment will require manual publishing
Deployment has been validated
To finish publishing visit Central Publisher Portal
BUILD SUCCESS
~~~

Đây là một build thành công và deployment đã được validate, nhưng nếu đang dùng chế độ manual publishing thì vẫn cần thao tác Publish trong Portal. `BUILD SUCCESS` không thay thế trạng thái Published.

### Cấu hình Maven Central Publishing Plugin

Ví dụ phần plugin trong `pom.xml` theo tài liệu Sonatype hiện hành:

~~~xml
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
~~~

Tạo user token trong Central Publisher Portal và đặt credentials trong user `settings.xml`:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
~~~

Giữ token trong user settings hoặc secret manager của CI. Không commit token vào source repository.

Với cấu hình tối thiểu, `autoPublish` mặc định là `false`. Portal validation hoàn tất nhưng người phát hành cần vào Portal để publish. Nếu quy trình CI đã có release gate và phê duyệt phù hợp, có thể cấu hình `<autoPublish>true</autoPublish>`; muốn plugin đợi tới khi phát hành hoàn tất, cấu hình thêm `<waitUntil>published</waitUntil>`.

Không bật autoPublish chỉ để làm pipeline “xanh” nhanh hơn. Hãy quyết định dựa trên chính sách phê duyệt release và kiểm soát credentials của tổ chức.

Plugin tạo checksum cho các file trong bundle, nhưng không tự tạo mọi prerequisite. Sources/Javadoc JAR, chữ ký GPG/PGP và metadata bắt buộc trong POM vẫn cần được chuẩn bị đúng. Xem [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

## 5. Gradle: `publishToMavenLocal` chỉ ghi vào Maven local repository

Với Gradle Maven Publish Plugin, task:

~~~bash
./gradlew publishToMavenLocal
~~~

sao chép các publication đã khai báo vào Maven local repository, thường là `~/.m2/repository`. Task có thể tạo POM, JAR và metadata rồi đặt chúng tại đường dẫn tương ứng với GAV.

Ví dụ cấu hình publication:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.codec"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "codec-core"
        }
    }
}
~~~

Chạy:

~~~bash
./gradlew publishToMavenLocal
~~~

Sau đó, publication có thể xuất hiện tại:

~~~text
~/.m2/repository/com/acme/codec/codec-core/1.4.0/
~~~

Task này giúp một project Maven khác trên máy developer thử nghiệm phiên bản thư viện vừa build. Nó không gọi Central Publisher Portal và không làm artifact trở nên công khai.

Tài liệu Gradle xác định rõ `publishToMavenLocal` sao chép publication vào local Maven cache, trong khi `publish` là aggregate task gửi publication tới các repository đã khai báo. Xem [Gradle Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html).

## 6. Gradle: `publish` không tự động có nghĩa là publish lên Central

Gradle Maven Publish Plugin cho phép khai báo nhiều publication và nhiều repository. Gradle tạo task theo từng cặp publication/repository.

Ví dụ:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "internalReleases"
            url = uri("https://repo.example.net/repository/releases/")
        }
    }
}
~~~

Task tương ứng có thể là:

~~~bash
./gradlew publish
~~~

Với cấu hình trên, Gradle gửi publication tới repository `internalReleases`. Nếu cấu hình trỏ tới thư mục local, artifact được ghi vào thư mục đó. Nếu cấu hình trỏ tới Nexus/Artifactory, artifact được gửi tới repository manager.

Vì vậy, hãy đọc `publishing.repositories` để biết đích đến. Chỉ nhìn tên task `publish` không đủ để kết luận artifact được công bố trên Central.

### Điểm cần biết về Gradle và Central Publisher Portal

Theo tài liệu Sonatype hiện hành tại thời điểm biên soạn, **Central Publisher Portal chưa có Gradle plugin chính thức do Sonatype phát hành**. Sonatype liệt kê một số giải pháp cộng đồng, trong đó có tích hợp Gradle của JReleaser và các plugin khác. Những plugin cộng đồng này không được Sonatype hỗ trợ trực tiếp; người dùng cần đánh giá mức độ bảo trì, cách dùng Portal API, quản lý token và khả năng đáp ứng yêu cầu publication.

Một dự án Gradle muốn publish lên Central cần chọn một luồng tích hợp Portal phù hợp, ví dụ:

- Dùng một community plugin được đánh giá và cấu hình cho Central Publisher Portal.
- Dùng JReleaser với tích hợp Gradle để tạo và gửi deployment.
- Tự tích hợp Publisher API hoặc tạo/upload bundle theo tài liệu Sonatype.

Gradle `maven-publish` vẫn hữu ích để tạo MavenPublication và metadata. Nhưng chỉ áp dụng `maven-publish` không tự biến `publishToMavenLocal` hoặc `publish` thành Central Portal publication.

Nguồn: [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/).

## 7. Vì sao kiểm thử local có thể tạo cảm giác đã phát hành

Giả sử bạn có thư viện:

~~~text
com.acme.codec:codec-core:1.4.0
~~~

Bạn chạy:

~~~bash
mvn clean install
~~~

Sau đó, một ứng dụng khác trên cùng máy khai báo:

~~~xml
<dependency>
    <groupId>com.acme.codec</groupId>
    <artifactId>codec-core</artifactId>
    <version>1.4.0</version>
</dependency>
~~~

Ứng dụng có thể build thành công vì Maven tìm thấy JAR trong `~/.m2/repository`. Kết quả này chỉ xác nhận artifact có thể được resolve từ local repository.

Có hai cơ chế thường che giấu lỗi:

1. **Local Maven repository:** `mvn install` hoặc `publishToMavenLocal` đã đặt artifact vào local.
2. **Dependency cache:** build tool có thể đã tải cùng GAV từ một repository trước đó và giữ trong cache.

Với Gradle, nếu build khai báo `mavenLocal()` trong dependency repositories, Gradle có thể lấy artifact local thay vì tải từ Central. Gradle khuyến nghị hạn chế sử dụng `mavenLocal()` trong build production vì local repository không phải nguồn dependency ổn định và làm giảm khả năng tái lập build.

Một kiểm thử chỉ chạy trên máy vừa publish local không thể chứng minh consumer bên ngoài tải được artifact từ Central.

## 8. Phân biệt `mavenLocal()` với `publishToMavenLocal`

Hai tên này dễ bị nhầm vì đều liên quan đến local Maven repository, nhưng chúng làm hai việc khác nhau:

| Thành phần | Vai trò |
| --- | --- |
| Gradle `publishToMavenLocal` | Ghi publication của project hiện tại vào local Maven repository |
| Gradle `mavenLocal()` trong `repositories {}` | Cho phép build tiêu thụ dependency từ local Maven repository |
| Maven `install` | Ghi artifact Maven hiện tại vào local Maven repository |
| Maven local repository | Nơi lưu artifact local; không phải Maven Central |

Ví dụ Gradle tiêu thụ local:

~~~kotlin
repositories {
    mavenLocal()
    mavenCentral()
}

dependencies {
    implementation("com.acme.codec:codec-core:1.4.0")
}
~~~

Nếu local repository có GAV trên, build có thể resolve từ local. Việc khai báo `mavenLocal()` không upload artifact; nó chỉ thêm một nguồn dependency cho consumer.

Trong production build, ưu tiên repository được quản lý và có thể tái lập. Chỉ thêm `mavenLocal()` khi thực sự cần kiểm thử tích hợp local, và nhớ loại bỏ hoặc kiểm soát cấu hình đó trước release.

## 9. Cách xác minh artifact đã thực sự có trên Maven Central

Sau khi Portal báo Published, hãy kiểm tra artifact từ góc nhìn consumer.

### Bước 1: xác nhận trạng thái trên Central Publisher Portal

Mở trang Deployments của Central Publisher Portal và kiểm tra deployment tương ứng:

- Deployment đã upload đúng bundle.
- Validation thành công.
- Deployment đã được publish, không còn ở trạng thái chờ publish thủ công.
- GAV và version trong deployment đúng với release cần phát hành.

Trạng thái `Validated` và `Published` là hai trạng thái khác nhau. Nếu deployment vẫn chờ publish, consumer public chưa thể xem đó là release hoàn tất.

### Bước 2: kiểm tra URL Maven Central theo GAV

Với GAV:

~~~text
com.acme.codec:codec-core:1.4.0
~~~

Maven repository path chuyển groupId thành đường dẫn thư mục:

~~~text
com/acme/codec/codec-core/1.4.0/
~~~

Kiểm tra POM và JAR tại endpoint Central:

~~~bash
curl -fI https://repo.maven.apache.org/maven2/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0.pom
curl -fI https://repo.maven.apache.org/maven2/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0.jar
~~~

`-f` làm cURL trả mã lỗi nếu server trả HTTP error; `-I` chỉ lấy header. Có thể dùng `curl.exe` trong PowerShell.

Kiểm tra thêm sources/Javadoc và checksum nếu release yêu cầu:

~~~bash
curl -fI https://repo.maven.apache.org/maven2/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0-sources.jar
curl -fI https://repo.maven.apache.org/maven2/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0-javadoc.jar
~~~

Nếu vừa publish xong mà URL chưa phản hồi, chờ quá trình đồng bộ hoàn tất rồi thử lại theo khoảng thời gian hợp lý. Không kết luận release thất bại chỉ dựa vào việc search index chưa hiện ngay; hãy phân biệt trạng thái Portal, khả năng truy cập file trên repository endpoint và kết quả tìm kiếm/index.

### Bước 3: thử bằng consumer sạch

Tạo một môi trường test mới hoặc container không có artifact local đã cài. Với Maven, có thể chỉ định local repository riêng:

~~~bash
mvn -Dmaven.repo.local=/tmp/maven-central-verification dependency:get -Dartifact=com.acme.codec:codec-core:1.4.0
~~~

Trên Windows PowerShell, dùng một thư mục tạm mới cho `maven.repo.local`. Đảm bảo Maven settings không redirect Central tới một local mirror chứa artifact thử nghiệm nếu mục tiêu là xác minh Central public.

Với Gradle, dùng một project kiểm chứng độc lập khai báo:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.acme.codec:codec-core:1.4.0")
}
~~~

Không thêm `mavenLocal()` trong bài kiểm chứng này. Dùng Gradle User Home sạch nếu cần loại bỏ cache cũ. Khi project độc lập resolve được đúng version từ Central, bằng chứng mạnh hơn việc chỉ build được trên máy phát hành.

## 10. Các sai lầm thường gặp và cách sửa

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chạy `mvn install` rồi thông báo đã phát hành | Artifact chỉ ở local repository | Hoàn tất Central Portal publishing flow |
| Chạy `publishToMavenLocal` rồi kiểm tra bằng project khác cùng máy | Consumer có thể resolve từ local | Kiểm tra từ máy/container sạch |
| Chạy Gradle `publish` nhưng chưa xem repository URL | Task publish tới repository được cấu hình, có thể là repo nội bộ | Kiểm tra `publishing.repositories` và task cụ thể |
| Cho rằng `mvn deploy` luôn có nghĩa Central | Deploy có thể nhắm tới Nexus/Artifactory hoặc endpoint legacy | Xác nhận plugin và Central Portal integration |
| Dùng cấu hình OSSRH legacy sau 30-06-2025 | Central không còn hỗ trợ legacy deployment protocol | Chuyển sang Central Publisher Portal |
| Cho rằng upload bundle là publish xong | Deployment có thể mới upload hoặc validated | Xác nhận trạng thái Published hoặc autoPublish hoàn tất |
| Bật `mavenLocal()` trong consumer production | Local artifact có thể che giấu lỗi thiếu artifact trên remote | Dùng repository quản lý và bỏ local repo khỏi release verification |
| Chỉ kiểm tra Central Search | Search index có thể chưa cập nhật ngay sau publish | Kiểm tra Portal status và URL POM/JAR trực tiếp |
| Dùng lại cùng version để sửa nội dung đã public | Component trên Central có tính bất biến | Phát hành version mới và cập nhật consumer |
| Cho rằng Gradle `maven-publish` tự hỗ trợ Central Portal | Plugin này tạo publication cho Maven-compatible repositories; Portal cần tích hợp riêng | Chọn Portal API hoặc giải pháp Gradle community đã đánh giá |

## 11. Checklist cho release pipeline

### Trước khi publish

- [ ] GAV và version đã được xác nhận.
- [ ] Artifact được build từ source revision đã review.
- [ ] POM có metadata cần thiết.
- [ ] Sources/Javadoc JAR và chữ ký đã được tạo theo yêu cầu.
- [ ] Bundle đã được kiểm tra danh sách file.
- [ ] Credentials lấy từ secret manager hoặc user settings.
- [ ] Đích publish đã được xác nhận là Central Publisher Portal.

### Trong khi publish

- [ ] Maven dùng Central Publishing Maven Plugin hoặc Gradle dùng tích hợp Portal phù hợp.
- [ ] Không dùng legacy OSSRH deployment protocol.
- [ ] Upload bundle thành công.
- [ ] Validation kết thúc thành công.
- [ ] Nếu manual publish, người phát hành đã xác nhận thao tác Publish.
- [ ] Nếu autoPublish, pipeline đã đợi tới trạng thái Published khi cần.

### Sau khi publish

- [ ] Portal hiển thị deployment Published.
- [ ] POM và JAR truy cập được từ Maven Central endpoint.
- [ ] Sources/Javadoc và các classifier cần thiết truy cập được.
- [ ] Consumer test từ local repository/cache sạch resolve đúng GAV.
- [ ] Release record lưu deployment ID, GAV, version, commit và kết quả xác minh.

## 12. Bài thực hành: chứng minh local install khác Central publication

Dùng một thư viện thử nghiệm với GAV:

~~~text
com.acme.training:demo-codec:1.0.0
~~~

Thực hiện theo thứ tự:

1. Build và chạy `mvn clean install`.
2. Xác nhận file xuất hiện dưới `~/.m2/repository/com/acme/training/demo-codec/1.0.0/`.
3. Tạo một project Maven consumer khác trên cùng máy và khai báo dependency `com.acme.training:demo-codec:1.0.0`.
4. Xác nhận consumer build được; giải thích vì sao kết quả này không chứng minh artifact đã có trên Central.
5. Thử truy cập URL Central tương ứng bằng cURL; ghi lại status HTTP.
6. Xóa local artifact hoặc tạo local repository sạch rồi thử resolve lại.
7. Nếu dùng Gradle, chạy `publishToMavenLocal` và quan sát vị trí file.
8. Thêm `mavenLocal()` vào consumer Gradle để thấy local repository có thể cung cấp dependency.
9. Xem task `publish` và cấu hình `publishing.repositories` để xác định đích remote.
10. Đọc Central Portal Maven/Gradle guide và mô tả luồng upload, validation, publish.
11. Không cần publish thư viện thử nghiệm thật lên Central để hoàn thành bài tập.
12. Viết một release checklist có bước xác minh từ môi trường consumer sạch.

### Câu hỏi tự kiểm tra

1. `mvn install` ghi artifact vào đâu?
2. Maven phase `install` khác `deploy` như thế nào?
3. `publishToMavenLocal` làm gì với MavenPublication?
4. `mavenLocal()` là task publish hay repository consumer?
5. Vì sao `publish` của Gradle phụ thuộc vào `publishing.repositories`?
6. Vì sao `mvn deploy` không tự động chứng minh artifact lên Central?
7. Từ ngày nào Central ngừng hỗ trợ legacy deployment protocol?
8. Central Publisher Portal phân biệt upload, validation và Published như thế nào?
9. Vì sao `BUILD SUCCESS` sau validation chưa chắc là release đã public?
10. Cần kiểm tra những URL/file nào để xác minh GAV đã được phát hành?
11. Vì sao consumer verification cần local repository/cache sạch?
12. Theo tài liệu Sonatype hiện hành, tình trạng plugin Gradle chính thức cho Central Publisher Portal ra sao?

## Tài liệu tham khảo chính thức

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle): phân biệt phase `install` và `deploy`.
- [Apache Maven — Install Plugin](https://maven.apache.org/plugins/maven-install-plugin/install-mojo.html): cài artifact vào local repository.
- [Apache Maven — Deploy Plugin Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html): deploy tới remote repository được cấu hình.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): Central Publishing Maven Plugin, user token, bundle, validation và autoPublish.
- [Sonatype Central — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): tình trạng hỗ trợ Gradle và các community plugin.
- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publication, `publish`, `publishToMavenLocal` và repository destinations.
- [Gradle — Supported Repository Types](https://docs.gradle.org/current/userguide/supported_repository_types.html): local Maven repository và lý do cần hạn chế `mavenLocal()`.
- [Sonatype Central — Getting Started](https://central.sonatype.org/publish/publish-ea/publish-ea-guide/): đăng ký, upload, validation và publish component.


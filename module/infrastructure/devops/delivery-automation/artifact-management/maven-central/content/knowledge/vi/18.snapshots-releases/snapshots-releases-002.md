# Phân biệt Maven Central release repository với dịch vụ Central Portal Snapshots

Khi phát hành thư viện JVM, nhóm phát triển thường cần hai loại phiên bản: bản ổn định để ứng dụng phụ thuộc lâu dài và bản đang phát triển để nhóm khác thử tính năng hoặc xác minh bản sửa lỗi. Maven gọi loại thứ hai là **SNAPSHOT**. Tuy nhiên, một phiên bản `-SNAPSHOT` không được phát hành qua luồng release thông thường của Maven Central. Central Publisher Portal cung cấp một dịch vụ repository riêng dành cho snapshot tại `https://central.sonatype.com/repository/maven-snapshots/`.

Maven Central release repository và Central Portal Snapshots có cùng hệ sinh thái Maven nhưng phục vụ hai mục đích và có cam kết khác nhau. Release được kiểm tra qua quy trình publish của Portal, sau khi công khai thì bất biến. Snapshot phục vụ kiểm thử trước phát hành, có thể được cập nhật dưới cùng version, không qua validation của Portal và được dọn sau một khoảng thời gian (hiện tại là 90 ngày).

Bài học thuộc chương **SNAPSHOT và release** của dịch vụ quản lý và xuất bản thư viện JVM lên Maven Central. Trọng tâm là phân biệt repository release với dịch vụ Central Portal Snapshots, bật quyền snapshot cho namespace, cấu hình publish và consume bằng Maven/Gradle, và chọn đúng loại phiên bản cho từng giai đoạn phát triển.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mục đích của release version và snapshot version trong Maven.
2. Phân biệt Maven Central release repository với Central Portal Snapshots repository.
3. Giải thích vì sao version kết thúc bằng `-SNAPSHOT` không thể gửi qua release validation flow.
4. Bật quyền publish SNAPSHOT cho namespace trong Central Publisher Portal.
5. Cấu hình Maven để deploy snapshot tới endpoint riêng và release qua Portal.
6. Cấu hình Gradle Maven Publish để publish và resolve snapshot.
7. Giải thích snapshot timestamped version, metadata và hành vi cập nhật.
8. Đánh giá rủi ro do snapshot có thể thay đổi và bị dọn sau 90 ngày.
9. Chọn snapshot, release candidate hoặc release version phù hợp với mục đích kiểm thử.

## 2. Release và SNAPSHOT khác nhau ở cam kết

Maven sử dụng hậu tố `-SNAPSHOT` để biểu thị phiên bản đang phát triển. Ví dụ `1.4.0-SNAPSHOT` là phiên bản phát triển trước khi phát hành `1.4.0`.

| Thuộc tính | Release trên Maven Central | Central Portal Snapshots |
| --- | --- | --- |
| Ví dụ version | `1.4.0`, `2.1.3` | `1.4.0-SNAPSHOT` |
| Mục đích | Phân phối bản ổn định đã phát hành | Chia sẻ bản phát triển để thử nghiệm |
| Repository | Maven Central release repository | Repository riêng của Central Portal Snapshots |
| URL tiêu thụ | `https://repo.maven.apache.org/maven2/` (thường dùng qua `mavenCentral()`) | `https://central.sonatype.com/repository/maven-snapshots/` |
| Publish flow | Bundle, validation, rồi publish qua Central Publisher Portal | Deploy tương thích Maven tới snapshot endpoint |
| Validation Portal | Có | Không |
| Có thể cập nhật cùng version | Không; release đã công khai là bất biến | Có; snapshot được thiết kế để có thể ghi đè |
| Thời hạn lưu | Theo chính sách Maven Central | Hiện được dọn sau 90 ngày |
| Mức độ phù hợp | Dependency production và release chính thức | Kiểm thử tích hợp, thử bản sửa lỗi hoặc tính năng đang phát triển |

Release repository chỉ chứa các version phát hành. Maven Central bảo đảm component release đã công khai không bị thay nội dung dưới cùng tọa độ. Snapshot repository là một dịch vụ riêng, không mang cùng cam kết ổn định đó. [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) và [Apache Maven — Central Repository Upload Guide](https://maven.apache.org/repository/guide-central-repository-upload.html).

### 2.1. Ví dụ cùng một thư viện qua hai giai đoạn

Giả sử thư viện telemetry có tọa độ:

```text
groupId:    com.acme.platform
artifactId: telemetry-core
```

Trong lúc phát triển, nhóm publish:

```text
com.acme.platform:telemetry-core:1.4.0-SNAPSHOT
```

Consumer thử tính năng mới mà không phải đổi version sau mỗi lần build. Khi code ổn định và nhóm đã review, phát hành:

```text
com.acme.platform:telemetry-core:1.4.0
```

Hai version là hai tọa độ khác nhau. Release `1.4.0` không tự động biến thành snapshot hoặc ngược lại. Snapshot chỉ là đầu vào thử nghiệm; muốn phát hành chính thức phải tạo release version, build lại, chạy validation và publish qua Central Publisher Portal.

### 2.2. Không gửi SNAPSHOT vào release validation flow

Nếu POM chứa version `1.4.0-SNAPSHOT` nhưng được gửi như một Central release bundle, Portal sẽ từ chối với lỗi tương tự `version cannot be a SNAPSHOT`. Đây là dấu hiệu chọn sai đường publish. Đổi tên file JAR hoặc sửa tên deployment không giải quyết được; cần gửi snapshot đến snapshot repository riêng hoặc đổi sang release version nếu đã sẵn sàng phát hành. [Sonatype — SNAPSHOT Releases FAQ](https://central.sonatype.org/faq/snapshot-releases/).

## 3. Central Portal Snapshots là repository riêng

Endpoint dành cho publish và consume snapshot:

```text
https://central.sonatype.com/repository/maven-snapshots/
```

Đây là Maven-compatible repository được Central Publisher Portal cung cấp cho các version `-SNAPSHOT`. Endpoint không phải địa chỉ release repository `https://repo.maven.apache.org/maven2/` và không phải trang tìm kiếm artifact. Consumer cần khai báo snapshot repository trong cấu hình Maven hoặc Gradle nếu muốn resolve các version này.

Central Portal Snapshots có các đặc tính quan trọng:

- Chỉ dành cho version snapshot theo quy tắc Maven.
- Snapshot có thể được publish lại dưới cùng tọa độ version.
- Không thực hiện validation component như release deployment.
- Snapshot được dọn sau một khoảng thời gian, hiện tại là 90 ngày.
- Không có bảo đảm bất biến như release đã công khai trên Maven Central.

Do không qua validation, snapshot không thay thế bước kiểm tra release. Người publish phải tự chịu trách nhiệm về chất lượng build, tọa độ, chữ ký và quy trình kiểm thử trước khi chia sẻ.

## 4. Bật quyền SNAPSHOT cho namespace

Trước khi publish, namespace cần được đăng ký và xác minh trên Central Publisher Portal. Sau đó:

1. Đăng nhập Central Publisher Portal.
2. Mở trang **Namespaces**.
3. Tìm namespace mà dự án sẽ dùng, ví dụ `com.acme.platform`.
4. Mở menu dấu ba chấm của namespace.
5. Chọn **Enable SNAPSHOTs**.
6. Xác nhận thao tác.
7. Kiểm tra badge cho biết SNAPSHOT publishing đã được bật.

Quyền này được bật theo namespace. Nếu namespace chưa được xác minh hoặc chưa bật snapshot publishing, request deploy có thể bị từ chối. Không nên mặc định mọi namespace đều đã cho phép snapshot; kiểm tra trạng thái trong Portal trước khi cấu hình pipeline. [Sonatype — Enable SNAPSHOT Releases For Your Namespace](https://central.sonatype.org/publish/publish-portal-snapshots/).

### 4.1. Namespace và GAV vẫn phải nhất quán

Snapshot vẫn sử dụng GAV như component release. Nếu publisher có quyền namespace `com.acme.platform`, groupId của snapshot phải nằm trong phạm vi được phép. Version có hậu tố `-SNAPSHOT` không mở rộng quyền publish và không thay thế xác minh namespace.

Ví dụ:

```text
com.acme.platform:telemetry-core:1.4.0-SNAPSHOT
com.acme.platform:telemetry-json:1.4.0-SNAPSHOT
```

Nếu pipeline dùng groupId khác namespace được cấp, việc bật SNAPSHOTs không sửa được lỗi authorization. Hãy kiểm tra tài khoản, quyền namespace và tọa độ trước khi gửi.

## 5. Cách Maven lưu snapshot version

Trong POM, consumer khai báo version dễ đọc:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0-SNAPSHOT</version>
</dependency>
```

Repository Maven thường lưu các lần deploy snapshot bằng tên file timestamped để phân biệt từng lần build. Ví dụ minh họa:

```text
telemetry-core-1.4.0-20261130.083015-4.jar
telemetry-core-1.4.0-20261130.141230-5.jar
maven-metadata.xml
```

`maven-metadata.xml` ánh xạ version `1.4.0-SNAPSHOT` tới snapshot timestamp/build number mới nhất. Consumer vẫn khai báo `1.4.0-SNAPSHOT`; Maven đọc metadata để chọn artifact timestamped phù hợp.

Điều này giải thích vì sao cùng dependency version có thể trả về byte khác nhau sau một lần publish mới. Build hôm nay có thể resolve timestamp mới hơn build hôm qua. Snapshot không phù hợp nếu hệ thống yêu cầu dependency bất biến và build tái lập tuyệt đối.

## 6. Publish snapshot bằng Maven

Có hai cách chính được Sonatype mô tả:

- Dùng `central-publishing-maven-plugin` phiên bản `0.7.0` trở lên; plugin nhận diện version `-SNAPSHOT` và tự gửi đến đúng snapshot endpoint.
- Dùng Maven Deploy Plugin tương thích với `distributionManagement` và chỉ định `snapshotRepository` là Central Portal Snapshots endpoint.

### 6.1. Cấu hình distributionManagement

Trong `pom.xml`:

```xml
<distributionManagement>
  <snapshotRepository>
    <id>central-portal-snapshots</id>
    <name>Central Portal Snapshots</name>
    <url>https://central.sonatype.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Cấu hình credential trong `settings.xml` với server ID khớp `central-portal-snapshots`:

```xml
<settings>
  <servers>
    <server>
      <id>central-portal-snapshots</id>
      <username>PORTAL_TOKEN_USERNAME</username>
      <password>PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

Dùng Portal user token được tạo từ Central Publisher Portal, không dùng mật khẩu đăng nhập tài khoản. Giữ token trong secret manager hoặc file settings được bảo vệ; không commit vào repository. [Sonatype — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/).

Khi version của project kết thúc bằng `-SNAPSHOT`, chạy:

```bash
mvn -B clean deploy
```

Maven Deploy Plugin sẽ deploy tới `snapshotRepository` thay vì release repository. Đối với version release, Maven dùng `repository` nếu có cấu hình tương ứng; Central release publishing hiện được thực hiện qua Central Publisher Portal flow.

### 6.2. Dùng Central Publishing Maven Plugin

Central Publishing Maven Plugin hỗ trợ snapshot trực tiếp từ phiên bản `0.7.0` trở lên. Với snapshot version, plugin tự upload component đến vị trí snapshot phù hợp. Plugin cũng hỗ trợ `centralSnapshotsUrl` để chỉ định URL riêng; nếu không khai báo, plugin fallback về cấu hình `distributionManagement` của Maven.

Ví dụ cấu hình plugin hiện hành:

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
        <centralSnapshotsUrl>https://central.sonatype.com/repository/maven-snapshots/</centralSnapshotsUrl>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Trong `settings.xml`, khai báo server có ID trùng với `publishingServerId`:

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

Khi `centralSnapshotsUrl` và `publishingServerId` cùng được cấu hình, plugin dùng URL này cho snapshot và lấy credential từ server ID đã chỉ định. Nếu bỏ `centralSnapshotsUrl`, plugin dùng snapshot repository trong `distributionManagement` của POM. Vì vậy, hãy bảo đảm server ID trong `settings.xml` khớp cấu hình đang dùng. Version `0.12.0` là phiên bản được tài liệu Sonatype công bố tại thời điểm biên soạn; ghim phiên bản đã được dự án kiểm thử. Không để token trực tiếp trong POM.

Plugin hỗ trợ cả snapshot và release, nhưng hai loại version đi theo hai đích khác nhau. Không cấu hình snapshot endpoint thành `centralBaseUrl` để thay release Portal endpoint; dùng `centralSnapshotsUrl` cho snapshot. [Sonatype — Maven Plugin Configuration](https://central.sonatype.org/publish/publish-portal-maven/).

### 6.3. Snapshot không chạy release validation

Khi deploy `-SNAPSHOT`, Central Portal không tạo một release deployment chờ `VALIDATED` rồi `PUBLISHED`. Snapshot đi qua API tương thích `mvn deploy` và không thực hiện validation component. Vì vậy, không dùng `autoPublish` hay `waitUntil=published` như tiêu chí xác nhận snapshot đã được kiểm tra release.

Nếu muốn thử một bundle release đã qua validation trước khi công khai, dùng chức năng manual testing của deployment đã VALIDATED. Đây là một luồng khác với snapshot repository. [Sonatype — SNAPSHOT Releases FAQ](https://central.sonatype.org/faq/snapshot-releases/).

## 7. Publish snapshot bằng Gradle

Sonatype hiện cung cấp snapshot endpoint tương thích Maven repository. Có thể dùng Gradle Maven Publish Plugin để deploy snapshot tới endpoint đó. Ví dụ Groovy DSL:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.acme.platform'
version = '1.4.0-SNAPSHOT'

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }

    repositories {
        maven {
            name = 'centralPortalSnapshots'
            url = uri('https://central.sonatype.com/repository/maven-snapshots/')

            credentials {
                username = System.getenv('CENTRAL_SNAPSHOT_USERNAME')
                password = System.getenv('CENTRAL_SNAPSHOT_PASSWORD')
            }
        }
    }
}
```

`CENTRAL_SNAPSHOT_USERNAME` và `CENTRAL_SNAPSHOT_PASSWORD` là Portal user token credentials được nạp từ secret manager của CI. Không lưu credential thật trong `build.gradle` hoặc commit `gradle.properties` có chứa secret.

Publish:

```bash
./gradlew publish
```

Nếu project có nhiều publication hoặc repository, cấu hình task/repository cụ thể để tránh gửi nhầm artifact. Với Gradle Kotlin DSL, cấu trúc tương đương:

```kotlin
publishing {
    repositories {
        maven {
            name = "centralPortalSnapshots"
            url = uri("https://central.sonatype.com/repository/maven-snapshots/")
            credentials {
                username = providers.environmentVariable("CENTRAL_SNAPSHOT_USERNAME").orNull
                password = providers.environmentVariable("CENTRAL_SNAPSHOT_PASSWORD").orNull
            }
        }
    }
}
```

Sonatype chưa cung cấp Gradle plugin chính thức để publish release trực tiếp qua Central Publisher Portal; tài liệu snapshot hướng dẫn dùng Maven Publish Plugin cho endpoint snapshot. Với release, chọn Central Portal Maven plugin/API hoặc một community plugin phù hợp và tự đánh giá hỗ trợ. [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) và [Sonatype — Gradle Publishing](https://central.sonatype.org/publish/publish-portal-gradle/).


## 8. Consume snapshot bằng Maven

Trong project tiêu thụ, khai báo repository riêng:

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

`updatePolicy` giúp Maven kiểm tra metadata snapshot thường xuyên hơn. Với project tiêu thụ thông thường, có thể chọn `daily` hoặc giá trị phù hợp với tần suất publish để cân bằng giữa độ mới và tải repository. `always` hữu ích khi liên tục thử build mới trong giai đoạn phát triển.

Khai báo dependency:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-core</artifactId>
  <version>1.4.0-SNAPSHOT</version>
</dependency>
```

Có thể buộc Maven kiểm tra snapshot mới bằng:

```bash
mvn -U test
```

Không khai báo repository snapshot cho release dependency nếu không cần thiết. Tắt releases trong repository snapshot giúp Maven không tìm release version ở một nguồn chỉ dành cho snapshot.

## 9. Consume snapshot bằng Gradle

Khai báo Central Portal Snapshots trong `repositories` và giới hạn module cần tìm ở repository này:

```groovy
repositories {
    maven {
        name = 'CentralPortalSnapshots'
        url = uri('https://central.sonatype.com/repository/maven-snapshots/')

        content {
            includeModule('com.acme.platform', 'telemetry-core')
        }
    }

    mavenCentral()
}
```

Dependency:

```groovy
dependencies {
    implementation 'com.acme.platform:telemetry-core:1.4.0-SNAPSHOT'
}
```

`includeModule` hạn chế repository snapshot được hỏi cho đúng module; các dependency khác tiếp tục resolve từ Maven Central hoặc repository đã cấu hình. Khi cần làm mới cache dependency để lấy snapshot mới, chạy:

```bash
./gradlew --refresh-dependencies test
```

Snapshot có thể thay đổi theo thời gian nên kết quả resolve có thể khác giữa hai lần build. Với build cần tái lập, ghi nhận commit/tag và checksum artifact đã dùng, hoặc chuyển sang release version cố định khi đã hoàn tất kiểm thử.

## 10. Kiểm soát cache và khả năng tái lập

Snapshot được thiết kế để cập nhật. Vì thế consumer cần hiểu ba lớp cache:

- **Repository metadata:** `maven-metadata.xml` chỉ tới timestamped snapshot mới nhất.
- **Local build tool cache:** Maven/Gradle có thể giữ metadata hoặc artifact đã tải.
- **Repository proxy/cache:** Nexus, Artifactory hoặc proxy khác có thể lưu bản snapshot cũ theo chính sách riêng.

Nếu publisher đã deploy snapshot mới nhưng consumer vẫn nhận bản cũ, kiểm tra lần lượt:

1. Xác nhận snapshot mới có mặt ở endpoint Central Portal Snapshots.
2. Kiểm tra `maven-metadata.xml` có timestamp/build number mới.
3. Chạy `mvn -U` hoặc `gradle --refresh-dependencies`.
4. Kiểm tra repository manager có cache snapshot và update policy riêng hay không.
5. Xác nhận dependency khai báo đúng groupId, artifactId và version `-SNAPSHOT`.

Không xóa cache ngay khi chưa biết nguồn nào đang trả metadata cũ; trước hết kiểm tra endpoint và metadata để phân biệt publish chưa thành công với cache chưa cập nhật.

### 10.1. Snapshot không phù hợp cho production

Không nên dùng `-SNAPSHOT` làm dependency production vì:

- Cùng GAV có thể trả về nội dung khác nhau theo thời gian.
- Một lần build lại có thể resolve artifact mới mà không đổi POM.
- Snapshot có thể bị dọn sau 90 ngày.
- Snapshot không qua validation của release flow.
- Audit, rollback và truy vết phiên bản khó hơn release bất biến.

Nếu production cần dùng một bản sửa lỗi, phát hành release version mới sau khi hoàn thành kiểm thử và quy trình publish.

## 11. Release candidate, snapshot và release

Không phải mọi bản chưa công khai đều phải dùng `-SNAPSHOT`. Cần phân biệt:

| Loại version | Ví dụ | Mục đích | Đường phân phối |
| --- | --- | --- | --- |
| Snapshot | `1.4.0-SNAPSHOT` | Build đang thay đổi, thử nghiệm liên tục | Central Portal Snapshots hoặc repository snapshot riêng |
| Release candidate | `1.4.0-rc1` | Đóng băng một ứng viên release để kiểm thử | Có thể xử lý như version không kết thúc bằng `-SNAPSHOT` theo quy trình release; hoặc dùng validated deployment manual testing |
| Release | `1.4.0` | Bản phát hành chính thức | Central Publisher Portal release flow |

Hậu tố `-SNAPSHOT` có ý nghĩa đặc biệt trong Maven. Một version `1.4.0-rc1` không kết thúc bằng hậu tố này, vì vậy không tự động được xem là snapshot. Tuy nhiên, nhóm vẫn phải tuân thủ chính sách version, validation và yêu cầu publish của Central.

Nếu cần chia sẻ một build đã được Portal validation nhưng chưa muốn công khai, chức năng manual testing của validated deployment có thể phù hợp hơn snapshot repository. Chức năng này cho phép build consumer tham chiếu các file của deployment cụ thể hoặc một deployment VALIDATED. Nó giữ được nội dung của bundle đã được kiểm tra trong lúc nhóm xác minh trước khi publish. [Sonatype — SNAPSHOT Releases FAQ](https://central.sonatype.org/faq/snapshot-releases/).

## 12. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Release validation báo `version cannot be a SNAPSHOT` | Đã gửi `-SNAPSHOT` vào release bundle flow | Publish tới snapshot endpoint hoặc đổi version thành release khi sẵn sàng |
| Publish snapshot bị 401/403 | Portal token sai/hết hạn hoặc namespace chưa bật SNAPSHOTs/quyền không đúng | Kiểm tra user token, namespace status và quyền publisher |
| Snapshot không được consumer tìm thấy | Chưa publish, sai endpoint, sai GAV hoặc repository chưa khai báo | Kiểm tra URL, metadata và dependency coordinates |
| Maven vẫn dùng snapshot cũ | Metadata/local cache/repository proxy chưa cập nhật | Chạy `mvn -U`, xem updatePolicy và cache proxy |
| Gradle vẫn dùng snapshot cũ | Dependency cache chưa refresh | Chạy `gradle --refresh-dependencies` và kiểm tra repository order |
| Snapshot bị mất sau một thời gian | Chính sách dọn snapshot hiện tại là 90 ngày | Publish lại nếu vẫn cần, hoặc phát hành release cố định |
| Consumer không tìm thấy release qua snapshot endpoint | Repository snapshot tắt releases | Dùng Maven Central release repository cho release version |
| Snapshot gửi qua release API thất bại | Endpoint và publishing flow không phù hợp | Dùng snapshot repository endpoint riêng |

### 12.1. Phân biệt snapshot publish với manual testing deployment

Hai cách này phục vụ mục tiêu thử nghiệm nhưng khác nhau:

- **Central Portal Snapshots:** publisher deploy version `-SNAPSHOT` vào repository riêng; không có validation component và snapshot có thể bị ghi đè.
- **Manual testing deployment:** publisher build bundle release, Portal validation thành công, sau đó consumer tạm resolve artifact từ deployment VALIDATED trước khi công khai.

Nếu cần thử một bản build thay đổi liên tục, dùng snapshot. Nếu cần kiểm thử chính xác artifact release đã qua validation trước khi bấm Publish, dùng manual testing deployment.

## 13. Bài thực hành: publish và consume cùng một thư viện

**Bối cảnh:** Nhóm Acme phát triển `com.acme.platform:telemetry-core`. Namespace đã được xác minh. Nhóm muốn chia sẻ bản phát triển cho nhóm tích hợp, sau đó phát hành release chính thức.

### Phần A — Bật và publish snapshot

1. Mở namespace `com.acme.platform` trong Central Publisher Portal.
2. Bật **Enable SNAPSHOTs** và xác nhận badge đã xuất hiện.
3. Đặt project version là `1.4.0-SNAPSHOT`.
4. Cấu hình Maven `snapshotRepository` tới `https://central.sonatype.com/repository/maven-snapshots/`.
5. Nạp Portal user token từ secret manager.
6. Chạy `mvn clean deploy`.
7. Kiểm tra `maven-metadata.xml` và timestamped snapshot trên endpoint.

### Phần B — Consume snapshot

1. Thêm repository Central Portal Snapshots vào `pom.xml` consumer.
2. Khai báo dependency `1.4.0-SNAPSHOT`.
3. Chạy `mvn -U test`.
4. Publish một snapshot mới dưới cùng version.
5. Chạy lại consumer và xác minh metadata/artifact đã được làm mới.

### Phần C — Chuyển sang release

1. Chốt mã nguồn và tạo release tag.
2. Đổi version từ `1.4.0-SNAPSHOT` thành `1.4.0`.
3. Build sources/Javadoc, ký artifact và tạo checksum.
4. Dùng Central Publishing Maven Plugin/Portal release flow.
5. Chờ validation, review và publish.
6. Tạo consumer test dùng release version `1.4.0` từ Maven Central release repository.
7. Ghi nhận release GAV và commit SHA để truy vết.

### Câu hỏi đánh giá

1. Vì sao `1.4.0-SNAPSHOT` không thể được publish bằng release validation flow?
2. Vì sao namespace cần bật Enable SNAPSHOTs?
3. Snapshot repository và release repository có cùng URL không?
4. Vì sao cùng version snapshot có thể trả về artifact khác nhau ở hai thời điểm?
5. Metadata nào giúp Maven chọn timestamped snapshot mới nhất?
6. Vì sao Central Portal Snapshots không thay thế release validation?
7. Khi consumer nhận snapshot cũ, cần kiểm tra những lớp cache nào?
8. Nếu muốn thử chính xác một bundle đã VALIDATED nhưng chưa công khai, nên dùng snapshot repository hay manual testing deployment?
9. Vì sao không nên dùng snapshot làm dependency production?
10. Sau khi phát hành `1.4.0`, có thể thay nội dung cùng GAV bằng snapshot mới không?

**Đáp án gợi ý:**

| Câu | Đáp án |
| --- | --- |
| 1 | Central release flow chỉ chấp nhận release version; version kết thúc bằng `-SNAPSHOT` được dành cho snapshot repository. |
| 2 | Namespace phải được cho phép publish snapshot riêng trong Portal trước khi deploy. |
| 3 | Không. Release dùng Maven Central; snapshot dùng endpoint `https://central.sonatype.com/repository/maven-snapshots/`. |
| 4 | Snapshot được thiết kế có thể ghi đè; metadata có thể trỏ sang timestamped build mới. |
| 5 | `maven-metadata.xml`. |
| 6 | Snapshot không thực hiện component validation và không có bảo đảm bất biến của release. |
| 7 | Repository metadata, local Maven/Gradle cache và cache của repository proxy. |
| 8 | Manual testing deployment cho bundle đã VALIDATED. |
| 9 | Vì nội dung có thể thay đổi và snapshot bị dọn theo retention policy. |
| 10 | Không. Release đã công khai là bất biến; sửa lỗi cần version release mới. |

## 14. Checklist trước khi chọn repository

**Nếu publish SNAPSHOT:**

- [ ] Namespace đã xác minh và đã bật Enable SNAPSHOTs.
- [ ] Version kết thúc bằng `-SNAPSHOT`.
- [ ] Publish URL là `https://central.sonatype.com/repository/maven-snapshots/`.
- [ ] Maven/Gradle dùng đúng credentials và secret manager.
- [ ] Consumer đã khai báo snapshot repository riêng.
- [ ] Nhóm hiểu snapshot có thể bị ghi đè, không qua validation và bị dọn sau 90 ngày.
- [ ] Không dùng snapshot làm version production ổn định.

**Nếu publish release:**

- [ ] Version không kết thúc bằng `-SNAPSHOT`.
- [ ] GAV nằm trong namespace đã xác minh và publisher có quyền.
- [ ] POM, sources/Javadoc, chữ ký và checksum đáp ứng yêu cầu.
- [ ] Dùng Central Publisher Portal release flow.
- [ ] Đã review validation và theo dõi đến PUBLISHED.
- [ ] Consumer dùng Maven Central release repository và version cố định.

## 15. Tài liệu tham khảo chính thức

- [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/): bật snapshot theo namespace, publish qua Maven plugin hoặc deploy plugin, consume qua Maven/Gradle, retention và validation.
- [Sonatype — SNAPSHOT Releases FAQ](https://central.sonatype.org/faq/snapshot-releases/): khác biệt giữa snapshot publishing và release deployment; manual testing của validated deployment.
- [Sonatype — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/): Central Publishing Maven Plugin, centralSnapshotsUrl và hỗ trợ snapshot từ version 0.7.0.
- [Sonatype — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/): tạo user token cho publishing.
- [Sonatype — Publishing with Gradle](https://central.sonatype.org/publish/publish-portal-gradle/): trạng thái hỗ trợ Gradle publishing cho release.
- [Apache Maven — Central Repository Upload Guide](https://maven.apache.org/repository/guide-central-repository-upload.html): yêu cầu và tính bất biến của release.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): cấu hình repository và publish Maven-compatible artifacts.

Các GAV, token, timestamp và tên namespace trong bài là ví dụ. Khi triển khai thật, kiểm tra namespace đã bật SNAPSHOTs, dùng Portal user token được bảo vệ, và đối chiếu tài liệu Sonatype cùng phiên bản plugin đang ghim trong pipeline.

# Chọn xuất bản trực tiếp qua Portal hoặc cơ chế tương thích được hỗ trợ

OSSRH (OSS Repository Hosting) từng là dịch vụ Sonatype dùng để nhận artifact, tạo staging repository, đóng staging và release lên Maven Central. Dịch vụ này đã kết thúc vòng đời và bị shutdown từ **30/06/2025**. Các địa chỉ cũ như `https://oss.sonatype.org` và `https://s01.oss.sonatype.org` không còn là đích publish. Namespace OSSRH đã được chuyển sang Central Publisher Portal, vì vậy mọi pipeline cũ cần chọn một đường publish mới.

Có hai hướng chuyển đổi chính:

- **Chuyển trực tiếp sang Central Publisher Portal:** dùng Central Publishing Maven Plugin, đóng gói bundle rồi upload qua Portal UI, hoặc gọi Publisher API. Đây là hướng phù hợp cho pipeline mới và tích hợp lâu dài.
- **Dùng OSSRH Staging API compatibility service:** thay endpoint OSSRH cũ bằng dịch vụ tương thích một phần Nexus Repository Manager 2 Staging API. Cách này giúp plugin cũ tiếp tục hoạt động với ít thay đổi hơn, nhưng có giới hạn về plugin, user và IP; không phải OSSRH cũ được khởi động lại.

Bài học thuộc chương **Chuyển đổi OSSRH** của dịch vụ quản lý và xuất bản thư viện JVM lên Maven Central. Mục tiêu là chọn đúng phương thức theo build tool và nhu cầu migration, thay credential/endpoint, hoàn tất bước chuyển deployment vào Portal và kiểm chứng release.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích trạng thái EOL của OSSRH và phân biệt endpoint cũ với Central Publisher Portal.
2. Chọn giữa Portal publishing trực tiếp và OSSRH Staging API compatibility service.
3. Nhận diện các plugin Sonatype đã kiểm thử tương thích với Staging API.
4. Cấu hình Central Publishing Maven Plugin và Portal user token.
5. Chuyển plugin Nexus 2 Staging API sang compatibility endpoint.
6. Hoàn tất manual upload step khi dùng Maven hoặc Gradle kiểu Maven deploy API.
7. Giải thích khác biệt giữa staging repository key và Portal deployment ID.
8. Xử lý giới hạn theo user/IP, lỗi staging repository và trạng thái deployment.
9. Cập nhật đường publish SNAPSHOT riêng với đường release.
10. Lập kế hoạch migration có kiểm chứng và có thể rollback cấu hình build khi gặp lỗi.

## 2. OSSRH đã shutdown: điều gì thay đổi?

Sonatype công bố ngày EOL của OSSRH là 30/06/2025. Sau thời điểm này, OSSRH service không còn hoạt động; các namespace OSSRH đã được chuyển sang Central Publisher Portal. Người publish có thể đăng nhập Portal bằng cùng tài khoản username/password đã dùng cho OSSRH. Nếu không thấy namespace sau khi đăng nhập, cần liên hệ Central Support để kiểm tra quyền publish. [Sonatype — OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/) và [Announcement of the End-of-Life Sunset Date for OSSRH](https://central.sonatype.org/news/20250326_ossrh_sunset/).

| Thành phần cũ | Trạng thái sau EOL | Hành động migration |
| --- | --- | --- |
| `https://oss.sonatype.org` | Đã shutdown | Thay bằng Portal hoặc compatibility service |
| `https://s01.oss.sonatype.org` | Đã shutdown | Thay bằng Portal hoặc compatibility service |
| OSSRH Staging Repository Manager 2 | Dịch vụ cũ đã EOL | Dùng Portal deployment hoặc lớp tương thích |
| OSSRH user token | Không dùng để xác thực Portal | Tạo Portal user token mới |
| OSSRH namespace | Đã được migrate | Kiểm tra namespace và quyền trong Portal |
| Central Publisher Portal | Dịch vụ publish hiện hành | Dùng cho release mới |
| OSSRH Staging API compatibility service | Dịch vụ chuyển tiếp còn được tài liệu hóa | Dùng khi cần duy trì plugin Nexus 2 đã được kiểm thử |

**Không nhầm hai loại token.** Compatibility service là dịch vụ của Central Publisher Portal và yêu cầu Portal user token. Nếu tiếp tục dùng OSSRH token cũ, request có thể nhận HTTP 401. Hãy tạo token từ Portal và cập nhật CI secrets trước khi chạy publish. [Sonatype — Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 3. Hai hướng migration

### 3.1. Publish trực tiếp qua Central Publisher Portal

Portal cung cấp ba cách tích hợp chính:

- **Central Publishing Maven Plugin:** Maven gọi lifecycle deploy, plugin gom artifact thành bundle, upload và theo dõi validation.
- **Bundle upload:** build tool tự tạo ZIP theo Maven Repository Layout; publisher upload qua Portal UI hoặc API.
- **Publisher API:** CI gọi HTTP API để upload bundle, lấy deployment ID, theo dõi trạng thái và publish.

Ưu điểm:
- **Publisher API:** CI gọi HTTP API để upload bundle, lấy deployment ID, theo dõi trạng thái và publish.

Với API trực tiếp, CI gửi một ZIP theo Maven Repository Layout dưới multipart field `bundle` tới endpoint:

```text
POST https://central.sonatype.com/api/v1/publisher/upload
```

Upload thành công trả HTTP 201 và body `text/plain` chứa deployment UUID. Dùng UUID đó với endpoint status để theo dõi validation/publish. Đây là mô hình bundle/deployment của Portal, khác với cách compatibility service nhận nhiều request PUT cho từng file.

Ưu điểm:

- Dùng giao thức và deployment model hiện hành của Portal.
- Không phụ thuộc vào mô hình staging repository Nexus 2.
- Có thể lưu deployment ID trực tiếp trong release record.
- Tách rõ upload, validation và publish.
- Phù hợp để chuẩn hóa pipeline mới và giảm phụ thuộc vào compatibility layer.

Đây là lựa chọn nên ưu tiên khi có thể cập nhật build. [Sonatype — Maven Publishing](https://central.sonatype.org/publish/publish-portal-maven/) và [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

### 3.2. Giữ plugin cũ qua OSSRH Staging API compatibility service

Compatibility service là một **partial reimplementation** của OSSRH/Nexus Repository Manager 2 Staging APIs. Nó chuyển một tập con thao tác Nexus 2 sang Central Publisher Portal để plugin cũ có thể tiếp tục dùng phần lớn workflow.

Endpoint thay thế:

```text
https://ossrh-staging-api.central.sonatype.com
```

Dùng hướng này khi:

- Dự án đang dùng plugin Nexus staging đã được Sonatype kiểm thử.
- Chưa thể chuyển ngay sang bundle upload hoặc Portal API.
- Cần giảm thay đổi trong nhiều repository hoặc release pipeline.
- Pipeline có thể đáp ứng giới hạn về user và IP của compatibility service.

Compatibility service không bảo đảm mọi plugin OSSRH đều hoạt động. Đây là một tập con API được tái triển khai; hãy kiểm tra plugin trong danh sách tương thích và thử nghiệm trên pipeline không phát hành production trước khi chuyển toàn bộ dự án.

### 3.3. Bảng chọn nhanh

| Tình huống | Hướng phù hợp | Lý do |
| --- | --- | --- |
| Dự án Maven có thể cập nhật cấu hình | Central Publishing Maven Plugin | Đường Portal trực tiếp, được Sonatype tài liệu hóa |
| Build tạo được ZIP độc lập hoặc dùng build tool khác | Bundle upload hoặc Publisher API | Không cần plugin Nexus 2 |
| Đang dùng `nexus-staging-maven-plugin` | Compatibility service để chuyển tiếp, sau đó cân nhắc Maven plugin Portal | Sonatype đã kiểm thử plugin này với compatibility service |
| Đang dùng `gradle-nexus/publish-plugin` | Compatibility service | Plugin dùng Nexus 2 Staging API |
| Đang dùng Gradle `maven-publish` thuần | Compatibility API kèm manual endpoint, hoặc JReleaser/community plugin | Maven-like PUT API không tự kết thúc deployment |
| Cần Gradle publish trực tiếp Portal API | JReleaser hoặc community plugin phù hợp | Sonatype hiện chưa có Gradle plugin chính thức |
| Plugin tự viết hoặc không nằm trong danh sách đã kiểm thử | Portal API hoặc bundle upload; nếu dùng compatibility phải test riêng | Tránh giả định API subset hỗ trợ toàn bộ hành vi |

## 4. Plugin nào đã được kiểm thử với compatibility service?

Tài liệu Sonatype liệt kê các plugin đã kiểm thử:

| Plugin/tool | Trạng thái trong tài liệu Sonatype | Lưu ý |
| --- | --- | --- |
| `gradle-nexus/publish-plugin` | Đã kiểm thử | Dùng Nexus 2 Staging API; đổi endpoint và Portal token |
| `nexus-staging-maven-plugin` | Đã kiểm thử | Dùng Nexus 2 Staging API; đổi endpoint và Portal token |
| Gradle built-in `maven-publish` | Đã kiểm thử | Phải gọi manual endpoint để chuyển repository vào Portal |
| Maven built-in `maven-deploy` | Đã kiểm thử | Phải gọi manual endpoint để chuyển repository vào Portal |
| `rife2/bld` | Chưa được Sonatype kiểm thử; dự án khai báo tương thích | Tự kiểm tra workflow và liên hệ tác giả khi có lỗi |

Danh sách có thể thay đổi. Trước khi migration, đối chiếu trang tài liệu Staging API hiện hành và báo Sonatype nếu plugin chưa được liệt kê nhưng có ví dụ hoạt động. Khi gửi bug report, đính kèm tên plugin, cấu hình `pom.xml`/`build.gradle`, lỗi và log build đã loại bỏ secret. [Sonatype — Plugins Tested For Compatibility](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 5. Cách xác thực sau migration

Cả Portal trực tiếp và compatibility service đều yêu cầu Portal user token. Tạo token trong Central Publisher Portal và lưu username/password của token trong secret manager.

Với Maven, server ID trong `pom.xml` phải khớp server ID trong `settings.xml`:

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

Với compatibility plugin, giữ đúng server ID mà plugin tham chiếu, nhưng thay giá trị credential bằng Portal user token. Không dùng OSSRH token cũ.

Với manual endpoint, header xác thực là:

```http
Authorization: Bearer <BASE64_PORTAL_TOKEN_USERNAME_COLON_PASSWORD>
```

Chuỗi Base64 được tạo từ Portal token username, dấu hai chấm và token password. Không in header vào log, không commit token vào POM/build script và không dùng chung publish token với job chỉ đọc dependency.

## 6. Chuyển Maven sang Central Publisher Maven Plugin

Đối với dự án Maven, cách trực tiếp thường đơn giản nhất là thay cấu hình Nexus staging cũ bằng Central Publishing Maven Plugin.

### 6.1. Cấu hình plugin

Trong root POM hoặc module phù hợp:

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
        <autoPublish>false</autoPublish>
        <waitUntil>validated</waitUntil>
        <deploymentName>telemetry-core-1.4.0</deploymentName>
      </configuration>
    </plugin>
  </plugins>
</build>
```

`0.12.0` là phiên bản được tài liệu Sonatype công bố tại thời điểm biên soạn. Hãy ghim phiên bản đã kiểm thử với Maven/JDK của dự án. Plugin dùng server ID `central` để lấy Portal token từ `settings.xml`.

Chạy:

```bash
mvn -B clean deploy
```

Plugin tạo bundle từ các component được staging, upload lên Portal và chờ validation theo `waitUntil`. Với `autoPublish=false`, deployment đạt validation sẽ chờ người có quyền publish trên Portal. Khi muốn CI tự publish, có thể đặt `autoPublish=true` và `waitUntil=published`.

### 6.2. Những gì plugin không tự làm

Central Publishing Maven Plugin tạo checksum cho file trong bundle theo cấu hình mặc định, nhưng không tạo mọi prerequisite của một release hợp lệ. Pipeline vẫn phải chuẩn bị:

- POM có metadata bắt buộc.
- Sources JAR và Javadoc JAR.
- Chữ ký GPG hoặc chữ ký được yêu cầu.
- Artifact đúng GAV và Maven Repository Layout.
- Kiểm tra namespace và quyền publish.

Thay plugin không đồng nghĩa bundle tự động đáp ứng mọi yêu cầu. Chạy release validation trên Portal và xử lý Validation Results trước khi công khai. [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

### 6.3. Không giữ lại URL OSSRH trong distributionManagement

Tìm và loại các URL cũ khỏi cấu hình publish. Nếu POM còn khai báo `distributionManagement` cho OSSRH, cập nhật theo cách plugin Portal yêu cầu hoặc loại cấu hình không còn dùng. Không để một pipeline gọi đồng thời plugin Portal và plugin Nexus staging cũ cho cùng release; điều đó có thể tạo hai luồng upload khó đối chiếu.
## 7. Dùng compatibility service với plugin Nexus 2

Nếu chưa thể thay plugin, giữ workflow hiện có và thay endpoint.

### 7.1. gradle-nexus/publish-plugin

Trong `build.gradle.kts`, đổi Nexus URL:

```kotlin
nexusPublishing {
    repositories {
        sonatype {
            nexusUrl.set(
                uri("https://ossrh-staging-api.central.sonatype.com/service/local/")
            )
            snapshotRepositoryUrl.set(
                uri("https://central.sonatype.com/repository/maven-snapshots/")
            )
        }
    }
}
```

Thay credential OSSRH bằng Portal token trong cấu hình credentials của plugin hoặc Gradle properties/secret store. Sau đó chạy workflow như trước. Repository sẽ được gửi vào Central Publisher Portal khi thao tác close staging repository được thực hiện.

### 7.2. nexus-staging-maven-plugin

Plugin này cũng đã được Sonatype kiểm thử. Cập nhật URL Nexus Staging API từ `https://oss.sonatype.org` hoặc `https://s01.oss.sonatype.org` sang compatibility service:

```xml
<plugin>
  <groupId>org.sonatype.plugins</groupId>
  <artifactId>nexus-staging-maven-plugin</artifactId>
  <version>...</version>
  <extensions>true</extensions>
  <configuration>
    <nexusUrl>https://ossrh-staging-api.central.sonatype.com/service/local/</nexusUrl>
    <serverId>central</serverId>
  </configuration>
</plugin>
```

Dấu `...` là phiên bản plugin đã được dự án ghim; dùng cấu hình phiên bản hiện có sau khi xác minh nó tương thích. `serverId` phải khớp server chứa Portal token trong Maven settings.

Khi plugin đóng staging repository, compatibility service chuyển nội dung sang Central Publisher Portal. Theo dõi deployment mới trong Portal và hoàn tất manual/automatic publish theo cấu hình.

### 7.3. Luồng của plugin Nexus staging

```mermaid
sequenceDiagram
    participant CI as Maven/Gradle CI
    participant API as OSSRH Staging API
    participant Portal as Central Publisher Portal
    participant Central as Maven Central
    CI->>API: Upload artifacts
    CI->>API: Close staging repository
    API->>Portal: Transfer deployment
    Portal->>Portal: Validate bundle
    Portal-->>CI: Deployment visible
    Portal->>Central: Publish after approval/automatic
```

Compatibility service chỉ chuyển deployment vào Portal; nó không biến host OSSRH cũ thành một service hoạt động lại. Sau khi deployment xuất hiện trong Portal, trạng thái và thao tác publish/drop thuộc Portal.

## 8. Maven deploy và Gradle maven-publish cần manual endpoint

Maven built-in `maven-deploy` và Gradle built-in `maven-publish` gửi từng file bằng nhiều HTTP PUT request theo Maven repository layout. Các request này không tự báo cho service biết một deployment bắt đầu hoặc kết thúc lúc nào. Vì vậy, chỉ thay URL là chưa đủ để deployment xuất hiện trong Central Publisher Portal.

### 8.1. Thay repository URL

Endpoint cho Maven-like API:

```text
https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/
```

Ví dụ Gradle:

```kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.gradleProperty("centralTokenUsername").orNull
                password = providers.gradleProperty("centralTokenPassword").orNull
            }
        }
    }
}
```

Ví dụ Maven:

```xml
<distributionManagement>
  <repository>
    <id>central</id>
    <name>Central OSSRH Staging API</name>
    <url>https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/</url>
  </repository>
</distributionManagement>
```

Credential phải là Portal token. Sau khi tất cả artifact đã upload xong, CI phải gọi manual endpoint để chuyển repository sang Portal.

### 8.2. Cách 1: thêm bước manual upload vào CI

Sau khi publish tất cả file, gọi:

```http
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/<namespace>
Authorization: Bearer <BASE64_PORTAL_TOKEN>
```

`namespace` là namespace hiển thị trong Central Publisher Portal, ví dụ `com.acme.platform`. Request phải được gửi từ **cùng IP** đã dùng để upload các file. Vì vậy, đặt bước này ở cuối cùng của cùng job/runner hoặc bảo đảm egress IP cố định.

Endpoint có tham số tùy chọn `publishing_type`:

| Giá trị | Hành vi |
| --- | --- |
| `user_managed` (mặc định) | Chuyển deployment vào Portal để người dùng publish hoặc drop |
| `automatic` | Chuyển vào Portal và tự động thử publish nếu validation đạt |
| `portal_api` | Chỉ upload vào Portal; CI tiếp tục gọi Publisher API để kiểm tra status |

Ví dụ dùng curl:

```bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/com.acme.platform?publishing_type=portal_api"
```

`CENTRAL_AUTH` là Bearer token đã tạo từ Portal user token và được nạp từ secret store. Nếu chọn `portal_api`, lưu deployment ID trả về/tra cứu được rồi dùng Portal Publisher API để polling trạng thái.

### 8.3. Cách 2: tìm repository key rồi upload riêng

Nếu không thể sửa CI để gọi manual upload ngay sau deploy, có thể tìm repository đã tạo:

```http
GET https://ossrh-staging-api.central.sonatype.com/manual/search/repositories?ip=any&profile_id=<namespace>
Authorization: Bearer <BASE64_PORTAL_TOKEN>
```

Response trả danh sách repository cùng các trường như `key`, `state`, `portal_deployment_id` và cảnh báo usage nếu có. Dùng repository key để:

- `POST /manual/upload/repository/<repository key>`: chuyển repository vào Portal.
- `DELETE /manual/drop/repository/<repository key>`: dọn repository compatibility chưa muốn chuyển.

Khi upload xong, Portal deployment ID có thể dùng với Publisher API Status endpoint để theo dõi validation/publish. Đừng nhầm repository key của compatibility service với deployment ID của Portal; hai ID thuộc hai dịch vụ khác nhau. [Sonatype — Manual API Endpoints](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 9. Giới hạn cần biết trước khi chọn compatibility service

Compatibility service giúp giảm công sức migration nhưng có những giới hạn cụ thể:

1. **Staging repository theo user:** nhiều user không thể cùng publish vào một staging repository. Dùng một Portal publisher identity nhất quán cho một pipeline release.
2. **Maven-like API phân tách theo IP:** các request từ IP khác nhau có thể thuộc các staging repository khác nhau. Manual upload cần cùng IP với lần upload; CI runner phân tán hoặc NAT thay đổi có thể làm deployment không được tìm thấy.
3. **Cần close hoặc manual upload:** repository chưa close hoặc chưa được chuyển thủ công sẽ chưa hiển thị trong Portal Deployments.
4. **Không chỉnh sửa sau khi chuyển:** khi deployment đã chuyển vào Portal, không thể sửa nội dung deployment đó. Nếu bundle sai, sửa build và tạo deployment mới.
5. **Hai dịch vụ độc lập:** drop Portal deployment không tự drop repository trong compatibility service; drop repository trong compatibility service cũng không drop Portal deployment.
6. **Chỉ hỗ trợ một phần Nexus 2 API:** plugin hoặc workflow dùng API không nằm trong subset có thể không hoạt động.

Nếu build thất bại giữa chừng, repository compatibility có thể ở trạng thái không tốt. Tìm repository key và drop repository lỗi trước khi thử lại, đặc biệt khi các lần upload tiếp theo cùng IP có thể bị gắn vào trạng thái đó. Sau đó kiểm tra riêng Portal Deployments để biết có deployment nào đã được tạo hay chưa.

Đối với pipeline có nhiều publisher user, runner thay đổi IP, hoặc yêu cầu automation phức tạp, nên chuyển sang Portal plugin/API trực tiếp để tránh phụ thuộc vào các quy tắc tương thích này. [Sonatype — Known Limitations](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 10. Gradle: Portal trực tiếp, compatibility hay community plugin?

Sonatype hiện **chưa cung cấp Gradle plugin chính thức** để publish trực tiếp qua Central Publisher Portal. Có ba lựa chọn:

| Lựa chọn | Đặc điểm | Mức hỗ trợ |
| --- | --- | --- |
| OSSRH Staging API với plugin Nexus | Giữ workflow Nexus cũ, đổi endpoint/token | Sonatype đã kiểm thử một số plugin |
| JReleaser | Có tích hợp publish Central Publisher Portal và Gradle plugin | Community tool; không phải Gradle plugin chính thức của Sonatype |
| Plugin Gradle community khác | Tích hợp Portal API/bundle theo cách riêng | Sonatype không hỗ trợ; liên hệ tác giả plugin |

Tài liệu Sonatype nêu rõ các plugin community không được Sonatype hỗ trợ. Trước khi dùng, kiểm tra hoạt động với version Gradle, Portal API, token, signing, multi-module, snapshots và CI runner của dự án. Đừng xem một plugin được liệt kê trong trang alternatives là plugin chính thức hoặc được Sonatype bảo đảm. [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/).

Nếu cần một phương án Gradle có đường kiểm soát rõ ràng, có thể để Gradle tạo artifact và bundle, sau đó dùng script gọi Portal Publisher API. Cách này cần tự quản lý cấu trúc ZIP, token, upload, deployment ID và polling status nhưng không phụ thuộc vào Nexus 2 staging model.

## 11. SNAPSHOT cần chuyển riêng

Snapshot publishing không dùng release flow. Khi chuyển pipeline:

- Release version gửi qua Central Publisher Portal hoặc compatibility service.
- Version kết thúc bằng `-SNAPSHOT` gửi tới Central Portal Snapshots endpoint.
- Không giữ snapshot URL OSSRH cũ.
- Với `gradle-nexus/publish-plugin`, cấu hình `snapshotRepositoryUrl` tới `https://central.sonatype.com/repository/maven-snapshots/`.
- Kiểm tra namespace đã bật SNAPSHOT publishing trong Portal.

Không gửi `-SNAPSHOT` vào release bundle validation flow; Portal sẽ từ chối version đó. Snapshot repository là dịch vụ riêng, không qua cùng validation như release. [Sonatype — Publishing SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/).

## 12. Quy trình migration theo từng bước

### Bước 1 — Kiểm kê pipeline cũ

Với từng repository/project, ghi lại:

- Build tool và version Maven/Gradle/JDK.
- Plugin publish và version plugin.
- Endpoint OSSRH đang dùng.
- Server ID và nơi lưu OSSRH token.
- Namespace, GAV và loại version release/SNAPSHOT.
- CI runner, egress IP và publisher user.
- Cách staging repository được close, release hoặc drop.

Tìm trong source và CI config các chuỗi `oss.sonatype.org`, `s01.oss.sonatype.org`, `ossrh`, `nexus-staging-maven-plugin` và `gradle-nexus/publish-plugin`.

### Bước 2 — Xác minh namespace và tài khoản

1. Đăng nhập Central Publisher Portal bằng tài khoản OSSRH cũ.
2. Kiểm tra tất cả namespace đã được migrate và user có quyền publish.
3. Nếu thiếu namespace, liên hệ Central Support.
4. Tạo Portal user token mới.
5. Lưu token trong secret manager; không tái sử dụng OSSRH token.

### Bước 3 — Chọn đường publish

- Maven project có thể cập nhật: ưu tiên Central Publishing Maven Plugin.
- Gradle/Nexus staging plugin cũ: có thể chuyển tiếp qua OSSRH Staging API.
- Maven/Gradle Maven-like deploy: thêm manual upload endpoint hoặc chuyển sang bundle/API.
- Gradle cần Portal API trực tiếp: đánh giá JReleaser/community plugin hoặc tự tích hợp API.
- Build tool tùy chỉnh: tạo bundle Maven layout và dùng Portal upload API.

### Bước 4 — Cập nhật endpoint và credential

Thay host OSSRH cũ bằng:

```text
Direct Portal API:
https://central.sonatype.com/api/v1/publisher/upload

Compatibility service:
https://ossrh-staging-api.central.sonatype.com

Compatibility Maven-like repository:
https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/

Central Portal Snapshots:
https://central.sonatype.com/repository/maven-snapshots/
```

Chọn endpoint đúng với plugin. Không dùng URL compatibility service như URL direct Publisher API; chúng có giao thức và endpoint khác nhau.

### Bước 5 — Kiểm thử deployment không tự động publish

Với lần migration đầu:

- Dùng `user_managed` hoặc cấu hình Portal plugin `autoPublish=false`.
- Upload một bundle thử nghiệm phù hợp với version release chưa từng publish.
- Xác nhận deployment xuất hiện trong Portal.
- Đọc validation result, sửa mọi lỗi.
- Kiểm tra manual Publish và consumer resolve sau khi công khai.
- Lưu deployment ID, GAV, Git tag và bundle checksum.

Không thử ghi đè GAV đã công khai. Release component trên Central là bất biến.

### Bước 6 — Chuyển CI và loại bỏ endpoint cũ

Sau khi kiểm thử thành công:

- Đưa Portal token vào secret manager của release job.
- Cập nhật URL trong POM/build script/CI variables.
- Thêm manual endpoint nếu dùng Maven-like compatibility API.
- Cố định publisher identity và egress IP nếu compatibility service yêu cầu.
- Xóa OSSRH token và URL cũ khỏi secret store/configuration sau khi pipeline mới đã được xác nhận.
- Theo dõi release đầu tiên và lưu log đã loại bỏ secret.

## 13. Xử lý lỗi migration thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| HTTP 401 khi dùng Staging API | Đang dùng OSSRH token cũ | Tạo và dùng Portal user token |
| HTTP 404 hoặc connection failure ở host cũ | Vẫn gọi `oss.sonatype.org`/`s01.oss.sonatype.org` | Đổi sang Portal hoặc compatibility endpoint |
| Upload thành công nhưng không thấy deployment trong Portal | Maven-like API chưa gọi manual upload endpoint | Gọi `POST /manual/upload/defaultRepository/<namespace>` từ cùng IP hoặc tìm repository key |
| Manual upload không tìm thấy repository | Request chạy từ IP khác hoặc sai namespace/user | Dùng cùng egress IP, xác nhận namespace và token; thử search với `ip=any` |
| Một deployment chứa file từ nhiều release | Các lần upload Maven-like bị gộp theo IP/user | Tách job/IP hoặc dùng Portal bundle/API để xác định ranh giới deployment |
| Build fail, lần publish sau cũng lỗi | Compatibility repository ở trạng thái không tốt | Tìm repository key, drop repository lỗi rồi kiểm tra Portal deployment riêng |
| Portal deployment đã tạo nhưng validation fail | POM, signature, checksum hoặc bundle không đạt | Sửa build, tạo bundle/deployment mới |
| Plugin cũ không hoạt động dù đã đổi URL | Plugin gọi API ngoài subset được tái triển khai | Đối chiếu plugin tested list, gửi bug report hoặc chuyển direct Portal |
| Gradle maven-publish upload file nhưng không release | Chưa gọi manual upload step | Thêm manual endpoint hoặc đổi cách tích hợp |
| SNAPSHOT publish thất bại | Vẫn dùng release endpoint hoặc URL snapshot cũ | Dùng Central Portal Snapshots endpoint riêng |

### 13.1. Phân biệt repository key và Portal deployment ID

Trong compatibility flow có thể có hai định danh:

- **Repository key:** do OSSRH Staging API compatibility service quản lý; dùng với manual upload/drop repository endpoint.
- **Portal deployment ID:** được trả về khi nội dung đã chuyển vào Central Publisher Portal; dùng với Publisher API status/publish/drop endpoint.

Ghi lại cả hai trong log migration. Không gọi Portal status API bằng repository key hoặc gọi manual drop endpoint bằng Portal deployment ID.

### 13.2. Khi nào nên dừng compatibility và chuyển direct?

Chuyển direct nếu:

- CI có nhiều publisher user cần làm việc đồng thời.
- Runner không giữ được egress IP ổn định.
- Plugin cần tính năng Nexus 2 không có trong subset API.
- Deployment không được tách rõ theo lần release.
- Muốn theo dõi deployment ID/status thống nhất trong pipeline.
- Dự án đã có khả năng tạo bundle và gọi Portal API.

## 14. Bài thực hành: migration một dự án Gradle từ OSSRH

**Bối cảnh:** Dự án Acme dùng `gradle-nexus/publish-plugin` để publish:

```text
com.acme.platform:telemetry-core:1.4.0
com.acme.platform:telemetry-json:1.4.0
```

Pipeline hiện dùng `s01.oss.sonatype.org` và OSSRH token trong CI secret. Namespace `com.acme.platform` đã được migrate sang Central Publisher Portal.

### Phần A — Chọn compatibility service

1. Xác nhận plugin hiện tại nằm trong danh sách tested compatibility.
2. Đổi `nexusUrl` sang `https://ossrh-staging-api.central.sonatype.com/service/local/`.
3. Đổi snapshot URL sang Central Portal Snapshots endpoint.
4. Tạo Portal user token và cập nhật CI secrets.
5. Cố định publisher user và runner egress IP.
6. Chạy build và close staging repository.
7. Kiểm tra deployment xuất hiện trong Portal.
8. Validation, publish và kiểm tra consumer.

### Phần B — Đánh giá đường Portal trực tiếp

1. Tạo bundle ZIP theo Maven Repository Layout.
2. Upload bằng Publisher API.
3. Lưu deployment ID từ response.
4. Gọi status endpoint đến khi VALIDATED.
5. Publish thủ công hoặc bật automatic theo chính sách.
6. Kiểm tra GAV trên Maven Central và ghi release record.

### Câu hỏi đánh giá

1. Vì sao endpoint OSSRH cũ không thể tiếp tục dùng sau 30/06/2025?
2. Vì sao OSSRH token cũ trả HTTP 401 khi gọi compatibility service?
3. Compatibility service có phải bản OSSRH hoạt động trở lại không?
4. Vì sao Sonatype gọi nó là partial reimplementation?
5. Plugin nào đã được Sonatype kiểm thử với Staging API?
6. Vì sao Gradle maven-publish cần manual upload endpoint?
7. Vì sao manual upload phải chạy từ cùng IP đã upload artifact?
8. Repository key khác Portal deployment ID thế nào?
9. Nếu một staging repository lỗi, thao tác drop ở compatibility service có tự drop Portal deployment không?
10. Khi nào nên chuyển từ compatibility sang direct Portal API?

**Đáp án gợi ý:**

| Câu | Đáp án |
| --- | --- |
| 1 | OSSRH đã EOL và shutdown; host cũ không còn phục vụ publish. |
| 2 | Compatibility service xác thực bằng Portal user token, không chấp nhận OSSRH token cũ. |
| 3 | Không. Đây là dịch vụ mới chuyển một phần Nexus 2 Staging API sang Portal API. |
| 4 | Chỉ một subset hành vi/API được triển khai; không bảo đảm mọi plugin và workflow cũ đều tương thích. |
| 5 | gradle-nexus/publish-plugin, nexus-staging-maven-plugin, built-in maven-publish và maven-deploy (hai plugin built-in cần manual endpoints). |
| 6 | Plugin chỉ gửi từng file PUT và không báo ranh giới deployment; manual endpoint hoàn tất bước chuyển vào Portal. |
| 7 | Maven-like repositories được cô lập theo IP; manual upload cần cùng IP để tìm đúng repository. |
| 8 | Repository key thuộc compatibility service; deployment ID thuộc Portal và dùng để theo dõi publish. |
| 9 | Không. Hai dịch vụ độc lập, drop ở một nơi không tự drop nơi còn lại. |
| 10 | Khi cần nhiều publisher, IP động, workflow tùy chỉnh hoặc muốn dùng giao thức Portal trực tiếp. |

## 15. Checklist migration

**Tài khoản và namespace**

- [ ] Đã đăng nhập Central Publisher Portal bằng tài khoản OSSRH cũ.
- [ ] Namespace đã migrate và publisher có quyền.
- [ ] Đã tạo Portal user token mới.
- [ ] OSSRH token cũ đã được loại khỏi pipeline.

**Build và plugin**

- [ ] Đã kiểm kê plugin và endpoint OSSRH cũ.
- [ ] Đã chọn Portal trực tiếp hoặc compatibility service.
- [ ] Nếu dùng compatibility, plugin nằm trong danh sách đã kiểm thử hoặc đã được thử riêng.
- [ ] Maven/Gradle credentials dùng Portal token.
- [ ] Maven-like API có manual upload step.
- [ ] Nếu dùng compatibility, user/IP của pipeline đáp ứng giới hạn.

**Deployment và publish**

- [ ] Deployment xuất hiện trong Central Publisher Portal.
- [ ] Đã lưu repository key và deployment ID nếu cả hai tồn tại.
- [ ] Validation đạt trước khi publish.
- [ ] GAV, POM, sources/Javadoc, signature và checksum hợp lệ.
- [ ] Release/SNAPSHOT dùng đúng endpoint riêng.
- [ ] Consumer resolve được artifact sau publish.
- [ ] Đã loại URL OSSRH khỏi cấu hình và secret store.

## 16. Tài liệu tham khảo chính thức

- [Sonatype — OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/): ngày shutdown, migration namespace và tài khoản Portal.
- [Sonatype — OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): compatibility service, plugin tested list, endpoint, manual API và giới hạn user/IP.
- [Sonatype — Maven Publishing](https://central.sonatype.org/publish/publish-portal-maven/): Central Publishing Maven Plugin, credentials, bundle, validation và automatic publishing.
- [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): upload, status, publish và drop deployment.
- [Sonatype — Gradle Publishing](https://central.sonatype.org/publish/publish-portal-gradle/): trạng thái hỗ trợ Gradle và community plugins.
- [Sonatype — Portal User Token](https://central.sonatype.org/publish/generate-portal-token/): tạo token dùng cho Portal và compatibility service.
- [Sonatype — SNAPSHOT Publishing](https://central.sonatype.org/publish/publish-portal-snapshots/): endpoint và quy trình publish snapshot sau migration.

Các endpoint, GAV, namespace và token trong bài là ví dụ. Khi triển khai thật, xác minh namespace trong Portal, dùng Portal user token, đối chiếu plugin tested list và chạy thử deployment có kiểm soát trước khi chuyển pipeline release production.

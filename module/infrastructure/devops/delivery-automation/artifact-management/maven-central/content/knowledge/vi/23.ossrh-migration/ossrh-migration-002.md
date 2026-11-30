# Phân biệt OSSRH đã ngừng hoạt động với OSSRH Staging API tương thích của Portal

OSSRH legacy và Portal OSSRH Staging API là hai dịch vụ khác nhau dù tên gọi gần giống nhau. **OSSRH legacy đã ngừng hoạt động ngày 30/06/2025**; các endpoint **oss.sonatype.org** và **s01.oss.sonatype.org** không còn là đích publish hợp lệ. **Portal OSSRH Staging API** là dịch vụ tương thích một phần do Central Publisher Portal cung cấp để hỗ trợ các plugin cũ dùng Nexus Repository Manager 2 Staging API trong thời gian chuyển đổi.

Compatibility API không phải máy chủ OSSRH cũ tiếp tục hoạt động. Đây là cầu nối nhận một tập con request theo giao thức cũ, rồi chuyển deployment sang Central Publisher Portal. Tùy plugin, publisher còn phải gọi endpoint thủ công để deployment xuất hiện trong Portal.

Bài học phân biệt hai dịch vụ, xác định plugin thuộc loại API nào, thay credential và endpoint, chuyển quy trình Maven/Gradle, xử lý manual upload và kiểm chứng deployment sau migration.

## 1. OSSRH legacy đã kết thúc

OSSRH (OSS Repository Hosting) trước đây cung cấp dịch vụ publish Maven Central qua các máy chủ Nexus Repository Manager 2 của Sonatype. Hai endpoint phổ biến là:

```text
https://oss.sonatype.org
https://s01.oss.sonatype.org
```

Publisher dùng plugin **nexus-staging-maven-plugin**, **gradle-nexus/publish-plugin**, Maven **deploy** hoặc Gradle **maven-publish** để upload vào staging repository. Quy trình quen thuộc là upload, close staging repository, chạy staging rules rồi release/promote để artifact xuất hiện trên Maven Central.

Sonatype đã thông báo OSSRH đạt end-of-life và **đóng vào ngày 30/06/2025**. Các namespace OSSRH đã được chuyển sang Central Publisher Portal. Từ thời điểm này, build còn gửi request tới hai endpoint legacy sẽ thất bại; đổi tên server ID hoặc chạy lại job không thể khôi phục máy chủ đã đóng.

Tài khoản cũ vẫn được dùng để đăng nhập Central Publisher Portal bằng username/password của tài khoản OSSRH. Nếu namespace không hiển thị, hãy xác nhận đang đăng nhập đúng tài khoản đã có quyền publish; nếu vẫn thiếu, liên hệ Central Support để kiểm tra quyền namespace. [Sonatype — OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/).

## 2. Portal OSSRH Staging API là gì?

Portal OSSRH Staging API là **một triển khai lại một phần** của OSSRH/Nexus Repository Manager 2 Staging API. Mục tiêu là giúp các publisher có plugin cũ chuyển sang Central Publisher Portal với ít thay đổi hơn trong giai đoạn migration.

Endpoint compatibility service:

```text
https://ossrh-staging-api.central.sonatype.com
```

Đây là hostname mới thuộc hệ thống Central Publisher Portal. Nó không phải **oss.sonatype.org** đổi DNS, cũng không phải Nexus Repository Manager 2 cũ được duy trì thêm.

| Thuộc tính | OSSRH legacy | Portal OSSRH Staging API |
| --- | --- | --- |
| Trạng thái | Đã đóng ngày 30/06/2025 | Dịch vụ tương thích của Central Publisher Portal |
| Máy chủ | oss.sonatype.org, s01.oss.sonatype.org | ossrh-staging-api.central.sonatype.com |
| Nền tảng phía sau | Nexus Repository Manager 2 Staging | Adapter tương thích một phần, chuyển dữ liệu sang Portal |
| Credential publish | OSSRH token cũ | Central Portal User Token |
| Staging repository | Staging repository trên OSSRH | Repository tương thích, sau đó phải chuyển deployment vào Portal |
| Validation/publish cuối | Close/release trên OSSRH | Central Publisher Portal validation và publish |
| Phạm vi tương thích | API OSSRH/Nexus 2 gốc | Chỉ hỗ trợ một tập con API và plugin |

Sonatype khuyến nghị các plugin dần chuyển sang Portal Publisher API thay vì phụ thuộc lâu dài vào compatibility service. Vì vậy, hãy xem compatibility service như lựa chọn chuyển tiếp khi chưa thể đổi plugin ngay. [Sonatype — Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 3. Những gì phải đổi khi migration

Có ba thay đổi tối thiểu:

1. **Credential**: thay OSSRH token bằng Central Portal User Token. OSSRH token cũ gửi tới compatibility service sẽ nhận HTTP **401**.
2. **Endpoint**: thay **oss.sonatype.org** hoặc **s01.oss.sonatype.org** bằng hostname compatibility service hoặc chuyển thẳng sang Portal API/plugin.
3. **Bước chuyển deployment**: xác định plugin đang dùng Nexus Staging API hay chỉ gửi các request Maven **PUT**. Với kiểu Maven PUT, cần gọi manual endpoint để chuyển repository vào Portal.

Central Portal User Token được tạo trong Portal. Token gồm username và password riêng; lưu hai giá trị trong secret manager hoặc CI secrets. Không dùng password đăng nhập Portal làm password publish và không giữ token cũ chỉ vì nó từng hoạt động trên OSSRH.

Trong Maven **settings.xml**, giữ hai thành phần token ở đúng trường username/password:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>${env.CENTRAL_TOKEN_USERNAME}</username>
      <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

Ví dụ này dùng ID **central**; tên ID có thể thay đổi, nhưng phải trùng với **serverId** hoặc **publishingServerId** mà plugin cấu hình. Không commit file chứa credential thật. [Sonatype — Generate a Portal Token](https://central.sonatype.org/publish/generate-portal-token/).

## 4. Xác định plugin đang dùng loại API nào

Không phải mọi plugin cũ đều cần cùng một bước migration. Hãy xem log và cấu hình hiện tại để phân loại:

| Kiểu tích hợp | Cách hoạt động | Điều cần làm trên compatibility service |
| --- | --- | --- |
| Nexus Repository Manager 2 Staging API | Tạo staging repository, upload, close và có thể release/drop | Thường thay endpoint và credential; đóng repository để chuyển deployment sang Portal |
| Maven-like API | Gửi nhiều request PUT tới Maven 2 repository layout, không có lệnh báo deployment đã kết thúc | Sau upload, gọi manual upload theo namespace hoặc tìm repository rồi upload theo key |
| Portal Publisher API | Upload bundle, nhận deployment ID, truy vấn trạng thái, publish/drop | Gọi trực tiếp Portal API; không cần compatibility service |
| Central Publishing Maven Plugin | Tạo bundle, upload và theo dõi validation/publish | Dùng plugin Portal trực tiếp cho Maven |
| Gradle maven-publish | Gửi các request PUT tới repository | Có thể dùng compatibility service nhưng phải thêm manual endpoint |

Sonatype đã thử nghiệm compatibility service với **gradle-nexus/publish-plugin** và **nexus-staging-maven-plugin**. Gradle **maven-publish** và Maven **maven-deploy** cũng được thử nghiệm nhưng **cần sử dụng manual endpoints** để deployment xuất hiện trong Portal. **rife2/bld** được công bố là đã khai báo tương thích nhưng chưa nằm trong nhóm plugin Sonatype đã thử nghiệm. Plugin khác cần được kiểm thử riêng. [Sonatype — Tested plugins and compatibility behavior](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 5. Lộ trình A: chuyển thẳng sang Central Publisher Portal

Đây là lộ trình nên ưu tiên khi plugin hiện tại có lựa chọn thay thế phù hợp.

### Maven: Central Publishing Maven Plugin

Sonatype cung cấp **central-publishing-maven-plugin** để Maven tạo bundle, upload lên Portal và chờ validation. Cấu hình tối thiểu:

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

**publishingServerId** phải trùng **server/id** trong settings.xml. Khi chạy **mvn deploy**, plugin tạo bundle và upload lên Portal để validation. Cấu hình mặc định giữ chế độ user-managed, tức người phát hành hoàn tất bước publish trên Portal sau validation.

Nếu muốn CI tự publish sau validation, cấu hình **autoPublish=true**. Để build đợi tới khi component thực sự published, đặt thêm **waitUntil=published**; nếu chỉ chờ validation, build có thể kết thúc trước khi publication hoàn tất.

```xml
<configuration>
  <publishingServerId>central</publishingServerId>
  <autoPublish>true</autoPublish>
  <waitUntil>published</waitUntil>
</configuration>
```

Plugin không tự tạo mọi điều kiện để bundle hợp lệ. Project vẫn cần POM metadata, source JAR, Javadoc JAR và chữ ký GPG. Plugin tạo checksum cho file trong bundle theo cấu hình mặc định. Đối chiếu requirements của Central trước lần release đầu tiên. [Sonatype — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/).

Kiểm tra mục Known Issues và release notes của plugin trước khi nâng Maven. Tài liệu plugin phiên bản 0.12.0 hiện liệt kê vấn đề publish với Maven 4.x; không giả định nâng plugin lên bản mới nhất đồng nghĩa mọi tổ hợp Maven đã tương thích. Nếu build đang dùng Maven 4, xác nhận tình trạng hỗ trợ trước khi đổi pipeline production; có thể tạo bundle rồi upload qua Portal như phương án chuyển tiếp.

### Gradle: chọn publisher tương thích với Portal

Theo tài liệu Sonatype hiện hành, chưa có Gradle publishing plugin chính thức do Sonatype cung cấp cho Central Publisher Portal. Sonatype nêu JReleaser và một số community plugins như lựa chọn có thể cân nhắc; các plugin cộng đồng không được Sonatype hỗ trợ trực tiếp.

Nếu muốn dùng plugin Gradle đang có mà nó dùng Nexus Repository Manager 2 Staging API, có thể giữ plugin và chuyển sang compatibility service theo Lộ trình B. Nếu chọn plugin cộng đồng hoặc tự gọi Portal API, kiểm tra khả năng tạo bundle, chữ ký, checksum, metadata, trạng thái validation và xử lý retry trước khi thay pipeline production. [Sonatype — Gradle publishing options](https://central.sonatype.org/publish/publish-portal-gradle/).

### Upload bundle hoặc gọi Publisher API

Nếu build tool không có plugin phù hợp, có thể tạo Maven Repository Layout bundle rồi upload qua Portal UI hoặc Publisher API. API trực tiếp phù hợp khi muốn tự kiểm soát deployment ID, validation, publish và drop. Luồng này không cần giả lập các endpoint Nexus 2 cũ.

## 6. Lộ trình B: dùng compatibility service với plugin Nexus Staging API

Với plugin dùng Nexus Repository Manager 2 Staging API, Sonatype cho biết thường chỉ cần đổi endpoint và credential.

### Gradle gradle-nexus/publish-plugin

Thay URL OSSRH cũ bằng URL compatibility service và dùng snapshot repository riêng của Portal:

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

Cấp Central Portal User Token qua Gradle project properties, ví dụ biến môi trường **ORG_GRADLE_PROJECT_sonatypeUsername** và **ORG_GRADLE_PROJECT_sonatypePassword**. Không đặt token trực tiếp trong build.gradle.kts.

Plugin quản lý quy trình staging; khi staging repository được đóng, compatibility service upload repository đó sang Central Publisher Portal. Sau đó kiểm tra deployment trong Portal, theo dõi validation và hoàn tất publish theo chế độ đã chọn.

### Maven nexus-staging-maven-plugin

Ví dụ cấu hình tối thiểu:

```xml
<plugin>
  <groupId>org.sonatype.plugins</groupId>
  <artifactId>nexus-staging-maven-plugin</artifactId>
  <version>1.7.0</version>
  <extensions>true</extensions>
  <configuration>
    <serverId>central</serverId>
    <nexusUrl>https://ossrh-staging-api.central.sonatype.com/</nexusUrl>
  </configuration>
</plugin>
```

**serverId** phải trùng ID server trong Maven settings chứa Portal token. **nexusUrl** trỏ tới hostname compatibility service. Sau khi build upload và đóng staging repository, kiểm tra Central Publisher Portal để xác nhận deployment đã được chuyển sang Portal.

Compatibility service chỉ triển khai một phần Nexus Staging API. Nếu plugin sử dụng thao tác hoặc extension riêng ngoài phạm vi đã thử nghiệm, build có thể cần điều chỉnh hoặc phải chuyển sang Publisher API/plugin Portal trực tiếp.

## 7. Lộ trình C: Maven deploy hoặc Gradle maven-publish kiểu Maven-like

Đây là nhánh dễ bị bỏ sót nhất khi migration. Maven **maven-deploy** và Gradle **maven-publish** chỉ gửi các request PUT cho từng POM, JAR, checksum và chữ ký. Chúng không thông báo rõ cho compatibility service rằng một deployment đã upload xong.

Trong OSSRH legacy, Nexus 2 dựa vào staging profile và cơ chế staging repository để nhóm các file. Compatibility service hiện phân tách các repository kiểu Maven-like theo **IP của client**. Sau khi upload tất cả file, pipeline phải gọi manual endpoint để chuyển repository vào Central Publisher Portal.

### Thay release repository URL

Ví dụ cấu hình Maven distributionManagement:

```xml
<distributionManagement>
  <repository>
    <id>central</id>
    <url>https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/</url>
  </repository>
  <snapshotRepository>
    <id>central-snapshots</id>
    <url>https://central.sonatype.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Release đi qua compatibility endpoint; SNAPSHOT dùng snapshot repository riêng của Portal. Namespace cần được bật SNAPSHOT trong Portal nếu dự án sử dụng snapshot repository.

Với Gradle maven-publish, URL Maven repository cho release có dạng:

```kotlin
publishing {
    repositories {
        maven {
            name = "ossrhStagingApi"
            url = uri(
                "https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/"
            )
            credentials {
                username = providers.environmentVariable("CENTRAL_TOKEN_USERNAME").orNull
                password = providers.environmentVariable("CENTRAL_TOKEN_PASSWORD").orNull
            }
        }
    }
}
```

Cấu hình này chỉ gửi file tới compatibility service. Chỉ thấy **mvn deploy** hoặc Gradle **publish** thành công chưa chứng minh deployment đã xuất hiện trong Portal.

### Gọi manual upload sau khi hoàn tất tất cả file

Sau khi upload POM, JAR, sources, Javadoc, chữ ký và checksum, gọi:

```bash
TOKEN="$(printf '%s:%s' \
  "$CENTRAL_TOKEN_USERNAME" \
  "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n')"

curl --fail-with-body --request POST \
  --header "Authorization: Bearer $TOKEN" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/com.example?publishing_type=user_managed"
```

Thay **com.example** bằng namespace thực tế đang hiển thị trong Central Publisher Portal. Manual API dùng Bearer token có giá trị Base64 của **username:password**, giống cơ chế xác thực Publisher API. Gọi bước này từ **cùng IP egress** đã upload các file; đặt lệnh ngay cuối cùng job upload là cách đáng tin cậy hơn khi CI runner dùng IP động.

Tham số **publishing_type** có ba lựa chọn:

| Giá trị | Hành vi |
| --- | --- |
| user_managed | Mặc định; chuyển deployment vào Portal để người phát hành kiểm tra, publish hoặc drop |
| automatic | Chuyển deployment vào Portal và yêu cầu tự động publish nếu validation thành công |
| portal_api | Chỉ upload deployment; pipeline cần gọi Portal Publisher API tiếp theo để truy vấn trạng thái hoặc điều khiển publish |

Giá trị trong compatibility manual API dùng chữ thường và dấu gạch dưới. Đừng nhầm với tham số **publishingType** của Portal Publisher API trực tiếp.

### Khi manual upload được thực hiện ở job hoặc IP khác

Nếu không thể gọi manual upload ngay trong job upload, tìm staging repository trước:

```bash
curl --fail-with-body --request GET \
  --header "Authorization: Bearer $TOKEN" \
  "https://ossrh-staging-api.central.sonatype.com/manual/search/repositories?ip=any&profile_id=com.example"
```

Response JSON chứa danh sách repository, trạng thái và có thể có **portal_deployment_id**. Dùng repository key để chuyển một repository cụ thể vào Portal:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $TOKEN" \
  "https://ossrh-staging-api.central.sonatype.com/manual/upload/repository/$REPOSITORY_KEY?publishing_type=user_managed"
```

Nếu repository cũ bị lỗi và không còn ý định chuyển vào Portal, có thể dọn repository tương thích bằng:

```bash
curl --fail-with-body --request DELETE \
  --header "Authorization: Bearer $TOKEN" \
  "https://ossrh-staging-api.central.sonatype.com/manual/drop/repository/$REPOSITORY_KEY"
```

Endpoint search hỗ trợ lọc **state** theo **open**, **closed**, **released** và **ip** theo **any**, **client** hoặc một địa chỉ cụ thể. Nếu response có **portal_deployment_id**, dùng ID đó với Portal Publisher API Status endpoint để theo dõi deployment sau khi chuyển.

## 8. Hiểu đúng ranh giới giữa compatibility repository và Portal deployment

Compatibility service và Central Publisher Portal là hai dịch vụ riêng. Một repository ở compatibility service chưa tự động là deployment hiển thị trong Portal. Việc drop ở một bên cũng không tự động drop dữ liệu ở bên còn lại.

```mermaid
flowchart TD
  A["Maven / Gradle build"] --> B["OSSRH Staging API compatibility service"]
  B --> C{"Plugin/API style"}
  C -->|"Nexus Staging API"| D["Close staging repository"]
  C -->|"Maven-like PUT"| E["POST manual upload"]
  D --> F["Portal deployment"]
  E --> F
  F --> G["Validation"]
  G --> H{"Result"}
  H -->|"FAILED"| I["Inspect errors / drop"]
  H -->|"VALIDATED"| J["Publish manually or automatic"]
  J --> K["PUBLISHED on Maven Central"]
```

Với Maven-like API, compatibility repository cần được chuyển bằng manual endpoint trước khi deployment có thể được kiểm tra trong Portal. Với plugin Nexus Staging API, hành động close staging repository là điểm chuyển dữ liệu. Sau khi Portal đã nhận deployment, không thể chỉnh sửa các file trong deployment đó; cần sửa build và upload deployment mới.

## 9. Những giới hạn phải tính đến

Compatibility service không phải bản sao đầy đủ của Nexus Repository Manager 2. Tài liệu Sonatype hiện nêu các giới hạn sau:

- **Staging repository được phân tách theo user**: cùng một repository không hỗ trợ nhiều user cùng publish.
- **Maven-like staging repository được phân tách theo IP**: các request upload từ IP khác có thể bị coi là repository khác.
- **Deployment không tự hiển thị trong Portal ngay khi upload file**: cần close hoặc manual upload.
- **Sau khi chuyển vào Portal, deployment không thể chỉnh sửa**: phải drop và tạo deployment mới nếu bundle sai.
- **Plugin ngoài danh sách thử nghiệm có thể không tương thích**: API chỉ hỗ trợ một tập con thao tác Nexus 2.
- **Close/release không còn cùng nghĩa như OSSRH cũ**: close chuyển repository vào Portal; validation và publish cuối được thực hiện theo cơ chế Portal.

Với pipeline dùng runner ephemeral, NAT hoặc nhiều cloud region, cần giữ egress IP ổn định cho bước Maven-like upload và manual upload. Không chia việc upload file và manual transfer sang các runner có IP khác nhau nếu chưa dùng API search để xác định đúng repository key.

Nếu build lỗi giữa chừng, repository compatibility có thể ở trạng thái không hoàn chỉnh. Sonatype khuyến nghị drop repository lỗi trước khi tiếp tục deployment khác từ cùng IP. Nếu deployment đã chuyển sang Portal, kiểm tra và drop deployment ở Portal riêng; drop repository tương thích không xóa deployment Portal.

## 10. Quy trình migration theo từng bước

1. **Lập danh sách publisher**: ghi endpoint legacy, plugin, version, server ID, staging profile, snapshot URL, credential và CI egress IP.
2. **Kiểm tra namespace**: đăng nhập Central Publisher Portal bằng tài khoản OSSRH cũ và xác nhận namespace hiển thị.
3. **Xử lý quyền**: nếu namespace thiếu, xác nhận đúng account và liên hệ Central Support trước khi đổi pipeline production.
4. **Tạo Portal User Token**: lưu username/password riêng trong secret manager; thay OSSRH token cũ.
5. **Phân loại plugin**: xác định plugin dùng Nexus Staging API, Maven-like PUT, Portal API hay plugin Maven Central mới.
6. **Chọn lộ trình**: Maven ưu tiên Central Publishing Maven Plugin; Gradle cân nhắc publisher hỗ trợ Portal; compatibility service dùng khi cần giữ plugin cũ.
7. **Đổi endpoint**: thay host legacy bằng Portal hoặc compatibility URL; tách snapshot endpoint nếu dự án có SNAPSHOT.
8. **Cập nhật credential**: sửa settings.xml, Gradle project properties hoặc CI secrets; giữ ID server nhất quán.
9. **Sửa luồng transfer**: nếu dùng Maven-like PUT, thêm manual upload từ cùng egress IP hoặc cơ chế search/upload theo repository key.
10. **Kiểm thử bằng version thử nghiệm phù hợp**: xác minh bundle, POM, sources/Javadoc, chữ ký, checksum và namespace trước release thật.
11. **Kiểm tra Portal**: xác nhận deployment xuất hiện, theo dõi validation và hoàn tất publish.
12. **Thu hồi cấu hình cũ**: xóa OSSRH token khỏi CI secrets sau khi migration ổn định; loại bỏ URL legacy khỏi workflow và tài liệu nội bộ.

## 11. Lỗi thường gặp khi chuyển đổi

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| HTTP 401 từ compatibility service | Vẫn dùng OSSRH token cũ hoặc sai Portal token | Tạo Central Portal User Token và cập nhật username/password |
| HTTP 404 khi upload | Vẫn dùng endpoint legacy hoặc ghép sai service/local path | Dùng đúng hostname compatibility và path theo loại plugin |
| Upload thành công nhưng Portal không có deployment | Maven-like plugin chỉ gửi PUT, chưa gọi manual upload | Gọi POST manual upload theo namespace sau khi upload |
| Manual upload không tìm thấy repository | Upload và manual request đi từ hai egress IP khác nhau | Chạy manual request trên cùng runner/IP hoặc search bằng ip=any rồi dùng repository key |
| Các file của một release bị tách thành nhiều repository | Maven-like PUT upload từ nhiều IP | Giữ egress IP ổn định hoặc chuyển sang API có deployment ID |
| Plugin Nexus Staging API đóng repository nhưng chưa thấy publish | Deployment đã chuyển sang Portal và đang chờ validation/publish | Mở Deployments trong Portal, kiểm tra validation và publish theo chế độ |
| Nhiều user cùng upload vào một staging repository | Compatibility service phân tách staging theo user | Dùng một publisher identity cho deployment hoặc tách từng deployment |
| Drop repository nhưng Portal vẫn còn deployment | Hai dịch vụ có lifecycle độc lập | Drop repository compatibility và deployment Portal riêng nếu cần |
| Snapshot upload vào release endpoint | Nhầm release staging với snapshot repository | Dùng snapshot endpoint của Portal và bật namespace SNAPSHOT |
| Plugin cũ dùng endpoint chưa được hỗ trợ | Compatibility service chỉ là partial reimplementation | Cập nhật plugin, dùng Central Publishing Maven Plugin/Publisher API hoặc liên hệ Support |

Khi gửi báo lỗi cho Central Support, đính kèm tên plugin và version, cấu hình liên quan (pom.xml/build.gradle), log request bị lỗi, endpoint, trạng thái repository và thông tin egress IP. Không gửi Portal token, private key hoặc passphrase.

## 12. Bài tập tình huống có đáp án

**Tình huống A.** Một project vẫn gửi release tới **https://s01.oss.sonatype.org**. Có thể chỉ thay OSSRH token mới rồi tiếp tục không?

**Đáp án:** Không. OSSRH legacy đã đóng ngày 30/06/2025. Cần đổi endpoint sang Central Publisher Portal hoặc compatibility service và sử dụng Portal User Token.

**Tình huống B.** Gradle maven-publish upload toàn bộ POM/JAR tới compatibility endpoint, build báo thành công nhưng Portal không hiển thị deployment. Thiếu bước nào?

**Đáp án:** Đây là Maven-like PUT flow. Sau khi upload xong, gọi manual upload theo namespace từ cùng IP đã upload file, hoặc tìm repository bằng manual search rồi upload theo repository key.

**Tình huống C.** Một team dùng gradle-nexus/publish-plugin, đổi nexusUrl sang compatibility service và Portal token mới. Khi nào deployment được chuyển vào Portal?

**Đáp án:** Khi staging repository được đóng. Sau đó phải kiểm tra deployment trên Portal, chờ validation và publish theo chế độ đã chọn.

**Tình huống D.** Job upload chạy trên runner A, manual upload chạy trên runner B ở cloud region khác. Vì sao repository có thể không được tìm thấy?

**Đáp án:** Maven-like repositories được phân tách theo IP. Chạy manual upload từ cùng egress IP với upload là cách đáng tin cậy; nếu tách job, dùng manual search với ip=any để tìm repository key.

**Tình huống E.** Một request manual upload dùng publishing_type=automatic. Nó có bỏ qua validation không?

**Đáp án:** Không. automatic yêu cầu Portal tự publish nếu validation thành công. Nếu validation thất bại, deployment vẫn không được publish. user_managed giữ bước publish thủ công; portal_api chỉ chuyển deployment rồi chờ các request Publisher API tiếp theo.

**Tình huống F.** Team drop repository trong compatibility service nhưng deployment vẫn còn trong Central Portal. Đây có phải lỗi đồng bộ?

**Đáp án:** Không nhất thiết. Compatibility repository và Portal deployment là hai dịch vụ riêng. Cần kiểm tra deployment Portal và drop riêng nếu không còn ý định phát hành.

**Tình huống G.** Project Maven đã chuyển sang Central Publishing Maven Plugin nhưng vẫn khai báo nexus-staging-maven-plugin ở parent POM. Cần kiểm tra gì?

**Đáp án:** Kiểm tra plugin cũ còn được kích hoạt trong effective POM hay không. Loại bỏ hoặc tắt execution cũ để không có hai publisher cùng tham gia một lifecycle deploy. Sau đó xác minh publishingServerId và Portal token trong settings.

## 13. Tài liệu tham khảo chính thức

- [Sonatype — OSSRH Sunset](https://central.sonatype.org/pages/ossrh-eol/): ngày đóng OSSRH, tài khoản và namespace đã chuyển sang Portal.
- [Sonatype — Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): endpoint compatibility, token, plugin được thử nghiệm, manual upload/search/drop và known limitations.
- [Sonatype — Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/): Central Publishing Maven Plugin, publishingServerId, autoPublish và waitUntil.
- [Sonatype — Gradle Publishing](https://central.sonatype.org/publish/publish-portal-gradle/): tình trạng plugin Gradle chính thức và lựa chọn community.
- [Sonatype — Generate Portal Token](https://central.sonatype.org/publish/generate-portal-token/): tạo Central Portal User Token thay OSSRH token.
- [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): truy vấn trạng thái và điều khiển deployment sau khi chuyển vào Portal.
- [Gradle Nexus Publish Plugin — README](https://github.com/gradle-nexus/publish-plugin): cấu hình nexusUrl, snapshot repository và Portal token cho plugin Gradle.
- [Sonatype Nexus Staging Maven Plugin — README](https://github.com/sonatype/nexus-maven-plugins/blob/main/staging/maven-plugin/README.md): nexusUrl, serverId và quy trình staging Maven.

OSSRH legacy đã đóng; compatibility service chỉ giữ lại một phần giao thức staging cũ để hỗ trợ chuyển đổi. Hãy xác định đúng loại plugin trước khi đổi URL: Nexus Staging API chuyển deployment khi close, còn Maven-like PUT cần manual upload. Sau khi deployment vào Portal, validation và publish tuân theo quy trình Central Publisher Portal.


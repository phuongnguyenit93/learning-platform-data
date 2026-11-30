# Kiểm thử bản triển khai chưa công khai bằng cơ chế được Portal hỗ trợ

## 1. Vì sao cần kiểm thử release trước khi công khai?

Một thư viện JVM có thể build thành công, đủ POM, JAR, sources, Javadoc, checksum và chữ ký nhưng vẫn chưa chắc dùng được trong ứng dụng tiêu thụ. Có thể POM khai báo sai dependency, thiếu resource, sai classifier, API không tương thích với cách tích hợp thực tế hoặc cấu hình module khiến consumer không phân giải được artifact. Nếu publish ngay lên Maven Central rồi mới phát hiện lỗi, publisher không thể sửa hoặc xóa phiên bản đã phát hành theo chính sách bất biến của Central.

Central Publisher Portal cung cấp cơ chế **manual testing cho deployment đã validation**. Publisher upload bundle, để Portal kiểm tra yêu cầu phát hành và giữ deployment ở trạng thái `VALIDATED`. Khi đó, Maven hoặc Gradle có thể tải dependency trực tiếp từ endpoint kiểm thử được xác thực của Portal. Nhóm phát triển dùng dependency đó trong một ứng dụng consumer để chạy compile, test và integration test trước khi quyết định publish.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này trình bày cách dùng cơ chế Portal hỗ trợ để kiểm thử bản phát hành chưa công khai. Sau bài học, bạn có thể:

- Phân biệt trạng thái `VALIDATED` với `PUBLISHED`.
- Upload bundle ở chế độ `USER_MANAGED` để giữ quyền quyết định publish.
- Lấy `deploymentId`, theo dõi trạng thái và đọc validation errors.
- Cấu hình Maven và Gradle dùng deployment repository có xác thực.
- Kiểm thử đúng deployment bằng endpoint gắn với `deploymentId`.
- Kiểm tra dependency resolution, POM, transitive dependencies và hành vi runtime.
- Chỉ publish sau khi consumer test đạt yêu cầu.

## 2. Cơ chế manual testing của Central Publisher Portal

Sau khi nhận bundle, Portal thực hiện validation theo yêu cầu Maven Central. Nếu validation thành công và deployment ở chế độ `USER_MANAGED`, Portal giữ artifact ở trạng thái đã xác thực và chờ publisher chủ động publish. Publisher API cung cấp endpoint tải file từ deployment này để đưa vào Maven hoặc Gradle như một repository Maven có xác thực.

Hai endpoint tải được hỗ trợ:

| Endpoint | Phạm vi |
| --- | --- |
| `/api/v1/publisher/deployment/DEPLOYMENT_ID/download/RELATIVE_PATH` | Lấy file từ một deployment cụ thể |
| `/api/v1/publisher/deployments/download/RELATIVE_PATH` | Lấy file từ một deployment đã validation có chứa đường dẫn đó |

Khi kiểm thử một release cụ thể, nên dùng endpoint gắn với `deploymentId`. Điều này giúp test đúng bundle vừa được Portal validation, tránh nhầm với một deployment đã validation khác có cùng GAV hoặc đường dẫn. Endpoint chung hữu ích khi chủ ý muốn lấy một file từ bất kỳ deployment hợp lệ nào có chứa file đó.

Ví dụ tọa độ:

```text
groupId:    com.example.platform
artifactId: report-core
version:    1.4.0
```

Đường dẫn tương đối trong Maven repository:

```text
com/example/platform/report-core/1.4.0/report-core-1.4.0.pom
com/example/platform/report-core/1.4.0/report-core-1.4.0.jar
```

Với deployment ID minh họa `11111111-2222-3333-4444-555555555555`, URL tải JAR cụ thể là:

```text
https://central.sonatype.com/api/v1/publisher/deployment/11111111-2222-3333-4444-555555555555/download/com/example/platform/report-core/1.4.0/report-core-1.4.0.jar
```

Các tọa độ và deployment ID trên chỉ là ví dụ. Deployment repository này yêu cầu xác thực bằng Portal user token; nó không phải URL Maven Central công khai để consumer bất kỳ tải xuống ẩn danh.

## 3. Vòng đời deployment và điểm dừng để kiểm thử

Publisher API trả về `deploymentId` sau khi nhận bundle. Dùng ID này để theo dõi trạng thái:

| Trạng thái | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| `PENDING` | Bundle đã upload và chờ validation service xử lý | Tiếp tục kiểm tra trạng thái |
| `VALIDATING` | Portal đang chạy validation | Chờ kết quả |
| `VALIDATED` | Bundle vượt qua validation và đang chờ publisher chủ động publish | Dùng endpoint manual testing để chạy consumer test |
| `PUBLISHING` | Deployment đã được yêu cầu publish và đang đồng bộ lên Central | Theo dõi tới khi hoàn tất |
| `PUBLISHED` | Artifact đã được phát hành lên Maven Central | Kiểm tra qua repository công khai |
| `FAILED` | Upload/validation/publishing gặp lỗi; API có thể trả thêm thông tin trong `errors` | Đọc lỗi, sửa bundle và tạo deployment mới |

Luồng manual testing nên dừng ở `VALIDATED`. Khi dùng `AUTOMATIC`, Portal sẽ tự publish ngay sau khi validation thành công; chế độ này không phù hợp khi cần kiểm thử consumer trước khi công khai. `USER_MANAGED` là chế độ mặc định của Publisher API và yêu cầu thao tác publish thủ công.

```mermaid
flowchart TD
    A["Build release bundle"] --> B["Upload USER_MANAGED"]
    B --> C["PENDING"]
    C --> D["VALIDATING"]
    D --> E{"Validation"}
    E -->|"FAILED"| F["Đọc errors, sửa bundle"]
    F --> B
    E -->|"Thành công"| G["VALIDATED"]
    G --> H["Maven/Gradle tải deployment riêng"]
    H --> I["Consumer tests"]
    I --> J{"Test đạt?"}
    J -->|"Không"| K["Không publish; sửa và tạo deployment mới"]
    J -->|"Có"| L["Publisher chủ động Publish"]
    L --> M["PUBLISHING"]
    M --> N["PUBLISHED"]
```

`VALIDATED` chỉ xác nhận bundle đáp ứng các kiểm tra của Portal. Nó không thay thế kiểm thử tương thích, kiểm thử runtime, đánh giá bảo mật hoặc review API của dự án.

## 4. Tạo Portal user token và chuẩn bị xác thực

### 4.1. Tạo token

Trong Central Publisher Portal, mở trang tài khoản và tạo **User Token**. Token có cặp username/password riêng cho API. Không dùng mật khẩu đăng nhập Portal thay cho User Token.

Publisher API yêu cầu header:

```text
Authorization: Bearer BASE64(USER_TOKEN_USERNAME:USER_TOKEN_PASSWORD)
```

Giá trị sau `Bearer` là Base64 của hai giá trị User Token nối bằng dấu hai chấm. Base64 chỉ là encoding, không phải mã hóa; vẫn phải giữ token như một secret.

Trên Linux/macOS, nếu hai giá trị token được cấp qua biến môi trường:

```bash
printf '%s:%s' "$CENTRAL_TOKEN_USERNAME" "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n'
```

Đưa kết quả vào secret store của CI hoặc biến môi trường cục bộ. Không commit token vào `pom.xml`, `settings.xml`, `build.gradle`, `gradle.properties` trong repository hoặc tài liệu release. Không in token vào log và không bật HTTP debug khi kiểm thử.

### 4.2. Quyền và phạm vi sử dụng

User Token được dùng để gọi Publisher API và truy cập file deployment đã validation. Chỉ cấp token cho maintainer hoặc job cần kiểm thử release; thu hồi và tạo lại token nếu nghi ngờ bị lộ. Có thể dùng cùng token cho API upload/status và endpoint tải dependency, nhưng nên giữ token trong secret store và chỉ truyền vào đúng job cần thiết.

## 5. Upload bundle ở chế độ USER_MANAGED

Giả sử bundle đã được build, ký và kiểm tra theo Maven Repository Layout. Gửi một POST multipart tới endpoint upload:

```bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=report-core-1.4.0-manual-test&publishingType=USER_MANAGED"
```

Trong ví dụ:

- `CENTRAL_TOKEN` là Base64 User Token, không bao gồm tiền tố `Bearer`.
- `bundle` là tên multipart field bắt buộc chứa archive.
- `name` là nhãn giúp nhận diện deployment trong Portal.
- `publishingType=USER_MANAGED` giữ deployment ở trạng thái chờ publish thủ công sau khi validation thành công.

Response thành công trả về một UUID `deploymentId`, ví dụ:

```text
11111111-2222-3333-4444-555555555555
```

Lưu ID này trong log release hoặc CI output để dùng cho bước theo dõi và cấu hình repository kiểm thử. Không đưa token vào artifact/log. Nếu response không trả deployment ID, kiểm tra mã HTTP, kích thước archive, định dạng file và thông báo lỗi upload.

## 6. Theo dõi validation tới trạng thái VALIDATED

Dùng deployment ID để truy vấn trạng thái:

```bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

Response có cấu trúc tương tự:

```json
{
  "deploymentId": "11111111-2222-3333-4444-555555555555",
  "deploymentName": "report-core-1.4.0-manual-test",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example.platform/report-core@1.4.0"
  ]
}
```

Đây là dữ liệu minh họa. Hãy đọc `deploymentState` từ response thực tế thay vì suy đoán dựa trên thời gian upload. Có thể truy vấn định kỳ với khoảng chờ hợp lý; không gửi request liên tục khi Portal đang xử lý.

Nếu trạng thái là `FAILED`, đọc trường `errors` và phần Validation Results trong Portal. Sửa lỗi ở source/build/bundle, tạo deployment mới và theo dõi deployment ID mới. Không tiếp tục consumer test nếu Portal chưa xác nhận `VALIDATED`.

## 7. Kiểm thử một deployment cụ thể bằng Maven

Maven dùng repository trong `settings.xml` để tải POM và artifact từ endpoint của deployment. Ví dụ dưới đây cấu hình server có header Authorization và profile repository.

### 7.1. Cấu hình settings.xml

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.0.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.0.0 https://maven.apache.org/xsd/settings-1.0.0.xsd">
    <servers>
        <server>
            <id>central.manual.testing</id>
            <configuration>
                <httpHeaders>
                    <property>
                        <name>Authorization</name>
                        <value>Bearer REPLACE_WITH_BASE64_USER_TOKEN</value>
                    </property>
                </httpHeaders>
            </configuration>
        </server>
    </servers>

    <profiles>
        <profile>
            <id>central.manual.testing</id>
            <repositories>
                <repository>
                    <id>central.manual.testing</id>
                    <name>Central validated deployment</name>
                    <url>https://central.sonatype.com/api/v1/publisher/deployment/DEPLOYMENT_ID/download/</url>
                </repository>
            </repositories>
        </profile>
    </profiles>
</settings>
```

Thay `REPLACE_WITH_BASE64_USER_TOKEN` bằng giá trị User Token Base64 và `DEPLOYMENT_ID` bằng UUID thực tế. `server.id` phải trùng `repository.id` để Maven áp dụng đúng HTTP header khi truy cập repository. Lưu cấu hình ở settings file cục bộ/CI được bảo vệ; không commit token thật.

Endpoint trên gắn với một deployment ID. Nếu muốn dùng endpoint chung cho bất kỳ deployment đã validation có chứa file, URL có thể là:

```text
https://central.sonatype.com/api/v1/publisher/deployments/download/
```

Với release đang kiểm thử, endpoint theo ID giúp kết quả tái lập và xác định rõ bundle nguồn.

### 7.2. Khai báo dependency trong ứng dụng consumer

Tạo một project Maven thử nghiệm riêng và khai báo đúng GAV của release chưa công khai:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>report-core</artifactId>
        <version>1.4.0</version>
    </dependency>
</dependencies>
```

Chạy build với profile repository kiểm thử:

```bash
TEST_M2_REPO="$(mktemp -d)"
mvn -s settings-central-test.xml \
  -Pcentral.manual.testing \
  -U \
  -Dmaven.repo.local="$TEST_M2_REPO" \
  clean verify
```

`-s` chỉ định settings file có server/profile kiểm thử; `-P` bật profile; `-U` yêu cầu Maven kiểm tra lại metadata dependency; `maven.repo.local` dùng local cache riêng để giảm nguy cơ vô tình dùng artifact cũ đã cache trên máy. Đảm bảo `settings-central-test.xml` nằm đúng đường dẫn đã truyền.

Nếu dependency resolve thành công, Maven đã tải POM và artifact từ repository được cấu hình. Tiếp tục chạy test thực tế trong ứng dụng consumer; chỉ `dependency:tree` hoặc resolve thành công chưa chứng minh API và runtime hoạt động đúng.

## 8. Kiểm thử một deployment cụ thể bằng Gradle

Gradle khai báo repository Maven với HTTP header authentication. Trong `build.gradle.kts` của ứng dụng consumer:

```kotlin
val centralDeploymentId = providers.gradleProperty("centralDeploymentId").get()

repositories {
    maven {
        name = "centralManualTesting"
        url = uri(
            "https://central.sonatype.com/api/v1/publisher/deployment/" +
                centralDeploymentId + "/download/"
        )
        credentials(HttpHeaderCredentials::class)
        authentication {
            create<HttpHeaderAuthentication>("header")
        }
        content {
            includeGroup("com.example.platform")
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.example.platform:report-core:1.4.0")
}
```

Tên repository `centralManualTesting` quyết định tên Gradle property dùng để lấy HTTP header credentials:

```text
centralDeploymentId=DEPLOYMENT_ID
centralManualTestingAuthHeaderName=Authorization
centralManualTestingAuthHeaderValue=Bearer BASE64_USER_TOKEN
```

Đặt các giá trị này trong Gradle User Home hoặc cung cấp qua secret store/biến môi trường của CI. Gradle ánh xạ project property từ các biến có tiền tố `ORG_GRADLE_PROJECT_`, ví dụ:

```text
ORG_GRADLE_PROJECT_centralDeploymentId
ORG_GRADLE_PROJECT_centralManualTestingAuthHeaderName
ORG_GRADLE_PROJECT_centralManualTestingAuthHeaderValue
```

Không commit giá trị thật vào `gradle.properties`. Dùng đúng deployment ID và token của Portal; không để token trong source hoặc log build.

Chạy consumer test:

```bash
./gradlew --refresh-dependencies clean test
```

`--refresh-dependencies` yêu cầu Gradle làm mới quá trình phân giải dependency. Có thể dùng `dependencyInsight` hoặc task `dependencies` để kiểm tra module/version được chọn:

```bash
./gradlew dependencyInsight \
  --dependency report-core \
  --configuration runtimeClasspath
```

Nếu cần kiểm thử nhiều phiên bản hoặc tránh hoàn toàn cache từ lần chạy trước, dùng một CI runner/Gradle User Home riêng cho job kiểm thử release.

## 9. Kiểm tra trực tiếp file từ deployment

Trước khi cấu hình cả Maven/Gradle, có thể tải trực tiếp POM hoặc JAR để xác nhận endpoint, token và relative path:

```bash
curl --fail --location \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  --output report-core-1.4.0.pom \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID/download/com/example/platform/report-core/1.4.0/report-core-1.4.0.pom"
```

Sau đó đọc POM và kiểm tra:

- GAV trong POM khớp dependency consumer khai báo.
- Version và classifier đúng release đang kiểm thử.
- Metadata, dependency, scope và packaging đúng dự kiến.
- Artifact tải được và mở được bằng công cụ phù hợp.
- Sources/Javadoc hoặc file classifier cần thiết có mặt nếu release yêu cầu.

Endpoint nhận `relativePath` theo Maven Repository Layout. Nếu path thiếu thư mục groupId, artifactId hoặc version, Portal không thể tìm đúng file.

## 10. Thiết kế consumer test có giá trị

Mục tiêu là kiểm tra artifact từ góc nhìn ứng dụng sử dụng, không chỉ kiểm tra quá trình upload.

| Nhóm kiểm thử | Nội dung nên xác nhận |
| --- | --- |
| Dependency resolution | Maven/Gradle tải được POM và JAR từ đúng deployment |
| POM metadata | GAV, packaging, dependencies, scope, exclusions và optional flags đúng |
| Compile/API compatibility | Consumer compile được khi gọi public API dự kiến |
| Runtime | Class loading, resource, reflection và service loading hoạt động |
| Transitive dependencies | Dependency bắc cầu được resolve đúng version và không gây conflict |
| Java compatibility | Bytecode/API tương thích với phiên bản JDK mục tiêu |
| Packaging | Sources/Javadoc, classifier và resource được đóng gói đúng |
| Integration | Thư viện tương tác được với framework, plugin hoặc hệ thống mà consumer thực sự dùng |
| Multi-module/BOM | BOM import được và version alignment hoạt động nếu release có BOM |

Nên dùng một consumer fixture nhỏ, độc lập với project phát hành. Fixture phải khai báo dependency như người dùng thực tế, gọi API công khai, nạp resource và chạy ít nhất một test runtime. Với thư viện có plugin hoặc extension, hãy kiểm thử cách consumer khám phá và kích hoạt extension đó.

### Tránh kết quả dương tính giả do cache

Một build thành công có thể đã lấy artifact từ Maven local, Gradle cache hoặc repository công khai nếu version đã tồn tại. Để chắc chắn test đúng deployment:

- Dùng một version release candidate duy nhất, chưa publish lên Central.
- Cấu hình repository kiểm thử gắn với deployment ID cụ thể.
- Dùng Maven local repository riêng và `-U`.
- Dùng Gradle `--refresh-dependencies`; khi cần, chạy trên Gradle User Home sạch.
- Kiểm tra POM/JAR được tải từ endpoint manual testing, không chỉ dựa vào trạng thái task `BUILD SUCCESSFUL`.

Không dùng `mavenLocal()` làm nguồn kiểm thử cho bước này; mục tiêu là xác nhận đúng bundle Portal đã validation.

## 11. Sau khi test: publish, sửa hoặc bỏ deployment

Khi consumer test đạt yêu cầu và người có thẩm quyền chấp thuận release, deployment `USER_MANAGED` ở trạng thái `VALIDATED` có thể được publish bằng giao diện Portal hoặc Publisher API:

```bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

API trả thành công khi yêu cầu publish được chấp nhận; tiếp tục gọi status endpoint để theo dõi `PUBLISHING` tới `PUBLISHED`. Chỉ khi trạng thái là `PUBLISHED` mới kết luận artifact đã được đồng bộ lên Maven Central.

Nếu consumer test thất bại:

1. Không gọi endpoint publish và không nhấn nút Publish trong Portal.
2. Ghi lại lỗi consumer, deployment ID và file/metadata liên quan.
3. Sửa source, POM hoặc quy trình build.
4. Tạo bundle mới, upload thành deployment mới và lặp lại validation/manual testing.

Nếu deployment đã `VALIDATED` nhưng không còn ý định phát hành, API cho phép xóa deployment bằng DELETE. Deployment ở trạng thái `FAILED` cũng có thể được drop; tuy nhiên, nếu cần yêu cầu hỗ trợ Sonatype, nên giữ deployment FAILED vì file có thể hữu ích cho việc điều tra.

Sau khi `PUBLISHED`, component trên Central không thể sửa hoặc xóa như một file thông thường. Nếu phát hiện lỗi sau phát hành, cần xử lý theo chính sách version mới và thông báo cho consumer.

## 12. Lỗi thường gặp khi manual testing

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Upload trả lỗi xác thực | Token sai, dùng mật khẩu Portal thay User Token hoặc header sai định dạng | Tạo User Token, Base64 đúng cặp token username/password và gửi `Bearer` |
| Không có deployment ID | Bundle không được nhận hoặc request multipart sai | Kiểm tra field `bundle`, archive, mã HTTP và response body |
| Trạng thái vẫn `VALIDATING` | Portal chưa hoàn tất kiểm tra | Chờ và truy vấn lại status; không test trước `VALIDATED` |
| Deployment `FAILED` | Bundle vi phạm requirement hoặc lỗi xử lý | Đọc `errors` và Validation Results, sửa bundle, tạo deployment mới |
| Maven trả 401/403 | Server ID không khớp repository ID hoặc token không được gửi | Kiểm tra `settings.xml`, header Authorization và quyền token |
| Maven trả 404 | Deployment ID sai, chưa `VALIDATED` hoặc relative path sai | Kiểm tra status và Maven layout trong URL |
| Gradle trả 401/403 | Header credentials/authentication chưa cấu hình hoặc property không được nạp | Kiểm tra tên repository và các property `centralManualTestingAuthHeader...` |
| Gradle/Maven tải version đã cache | Local cache hoặc version trùng với artifact cũ | Dùng version chưa publish, Maven local repo riêng và `--refresh-dependencies` |
| POM resolve nhưng JAR không tải được | Bundle thiếu artifact hoặc path/classifier sai | Kiểm tra nội dung deployment và file list đã upload |
| Test lấy nhầm deployment | Dùng endpoint chung cho nhiều deployment đã validation | Dùng endpoint có deployment ID cụ thể |
| Consumer test pass nhưng Portal vẫn chưa publish | `VALIDATED` không đồng nghĩa `PUBLISHED` | Sau khi được duyệt, chủ động publish và xác nhận trạng thái deployment |

## 13. Bài tập tự kiểm tra

1. Vì sao cần upload với `publishingType=USER_MANAGED` khi mục tiêu là kiểm thử trước khi công khai?
2. Trạng thái nào cho biết bundle đã vượt qua validation và có thể được tải qua manual testing endpoint?
3. Hai endpoint download của Portal khác nhau thế nào? Vì sao nên dùng endpoint theo deployment ID khi kiểm thử release cụ thể?
4. Maven cần cấu hình những phần nào trong `settings.xml` để truy cập deployment repository?
5. Gradle dùng loại credential và authentication nào để gửi header `Authorization`?
6. Vì sao một consumer test có thể pass dù không tải artifact từ deployment vừa upload?
7. Nếu deployment `VALIDATED` nhưng integration test thất bại, hành động nào cần tránh?
8. Khi nào có thể kết luận artifact đã được phát hành công khai trên Maven Central?

**Gợi ý trả lời:** (1) Vì `USER_MANAGED` chờ người dùng publish sau validation; `AUTOMATIC` sẽ tự publish khi validation đạt. (2) `VALIDATED`. (3) Endpoint đầu chỉ rõ deployment; endpoint thứ hai lấy từ bất kỳ deployment đã validation có file đó. Dùng ID cụ thể để kiểm thử tái lập. (4) Một server có HTTP header `Authorization` và repository trong profile; ID của chúng phải khớp. (5) `HttpHeaderCredentials` cùng `HttpHeaderAuthentication`. (6) Vì local cache, `mavenLocal()` hoặc Central có thể đã chứa cùng GAV/version. (7) Không gọi publish; sửa build và tạo deployment mới. (8) Khi trạng thái deployment là `PUBLISHED`.

## 14. Tài liệu tham khảo chính thức

- [Sonatype Central — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): upload bundle, `publishingType`, status, publish/drop và manual testing endpoint cho Maven/Gradle.
- [Sonatype Central — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, Validation Results, publish thủ công và webhook.
- [Sonatype Central — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/): tạo User Token dùng cho Publisher API.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): `HttpHeaderCredentials`, `HttpHeaderAuthentication` và cách cung cấp credential bằng Gradle properties.
- [Maven — Settings Reference](https://maven.apache.org/settings.html): cấu hình server, profile và repository trong `settings.xml`.

Quy trình manual testing cần giữ deployment ở `VALIDATED`, cấu hình Maven hoặc Gradle truy cập endpoint có xác thực và kiểm thử dependency trong một consumer độc lập. Chỉ sau khi test đạt và release được duyệt mới chuyển deployment sang `PUBLISHING`; trạng thái `PUBLISHED` mới xác nhận artifact đã có trên Maven Central.

# Phân biệt API upload bundle với xuất bản bằng giao thức kho Maven

Gradle có thể tạo JAR, POM, Sources JAR, Javadoc JAR và metadata để phân phối thư viện JVM. Tuy nhiên, việc tạo được publication không có nghĩa Gradle đã gửi nó đúng cách lên Central Publisher Portal. Có hai kiểu giao tiếp cần phân biệt:

- **Publisher API của Central Portal** nhận một archive chứa component và các tệp đi kèm theo Maven Repository Layout.
- **Giao thức Maven repository** gửi từng tệp bằng các yêu cầu HTTP tới đường dẫn tương ứng trong một Maven repository. Gradle **maven-publish** hoạt động theo mô hình này.

Hai cơ chế có thể phục vụ cùng mục tiêu phát hành thư viện, nhưng hợp đồng giao tiếp, dữ liệu đầu vào và vòng đời deployment khác nhau. Bài học thuộc chương **Xuất bản với Gradle** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, giúp chọn đúng cách tích hợp Gradle với Central Publisher Portal và tránh gửi nhầm từng tệp tới một endpoint không hỗ trợ giao thức đó.

## 1. Hai giao thức giải quyết hai bài toán khác nhau

Giả sử cần phát hành thư viện:

~~~text
groupId:    com.acme.platform
artifactId: retry-client
version:    1.6.0
~~~

Cả hai cách đều cần các tệp như POM, JAR, chữ ký và checksum. Khác biệt nằm ở **cách client chuyển những tệp đó tới dịch vụ nhận**.

| Tiêu chí | Central Publisher API – upload bundle | Maven repository protocol – publish từng tệp |
| --- | --- | --- |
| Đơn vị gửi | Một archive (ví dụ ZIP hoặc TAR.GZ) chứa một hay nhiều component. | Từng tệp riêng: POM, JAR, signature, checksum và metadata liên quan. |
| Cách gửi | HTTP POST multipart/form-data tới endpoint upload của Portal. | Các HTTP PUT tới đường dẫn theo Maven Repository Layout. |
| Cấu trúc đầu vào | Archive phải giải nén ra đúng cây thư mục Maven Repository Layout. | Client tính đường dẫn đích từ GAV, classifier và extension của từng tệp. |
| Ranh giới deployment | Một lần upload tạo deployment ID rõ ràng. | Giao thức PUT đơn thuần không mang thông tin rõ ràng về lúc một deployment bắt đầu/kết thúc. |
| Kết quả ban đầu | Portal trả deployment ID để truy vấn trạng thái. | Repository nhận từng tệp; với dịch vụ tương thích có thể cần thêm thao tác đóng/chuyển staging. |
| Trạng thái publish | Portal quản lý validation, manual/automatic publish và deployment state. | Phụ thuộc repository manager hoặc lớp tương thích đứng sau endpoint. |
| Tích hợp Gradle | Gradle build bundle rồi gọi API, hoặc dùng công cụ/plugin cộng đồng hỗ trợ Portal API. | Gradle **maven-publish** có thể gửi publication đến một Maven repository tương thích. |
| Điểm cần chú ý | Phải tự chuẩn bị bundle đúng cấu trúc và đủ chữ ký/checksum/POM. | Không thể lấy URL Maven Central download làm endpoint PUT để phát hành. |

**Publisher API không phải một Maven repository URL.** Nó không yêu cầu client PUT JAR vào đường dẫn group/artifact/version; nó nhận một file archive qua một request upload. Ngược lại, **maven-publish** không tự biến chuỗi PUT thành một bundle ZIP và không tự tạo Portal deployment ID.

## 2. Maven repository protocol hoạt động như thế nào?

Maven Repository Layout quy định vị trí tệp theo tọa độ. Với GAV ví dụ trên, đường dẫn của POM và JAR chính là:

~~~text
com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom
com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar
~~~

Nếu có classifier:

~~~text
com/acme/platform/retry-client/1.6.0/retry-client-1.6.0-sources.jar
com/acme/platform/retry-client/1.6.0/retry-client-1.6.0-javadoc.jar
~~~

Một client theo Maven repository protocol sẽ gửi từng tệp tới URL gốc cộng với đường dẫn tương ứng. Ví dụ, nếu repository gốc là **https://repo.example.org/releases/**, client có thể gửi:

~~~http
PUT /releases/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.pom
PUT /releases/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar
PUT /releases/com/acme/platform/retry-client/1.6.0/retry-client-1.6.0.jar.asc
~~~

Đây là ví dụ giao thức với một Maven repository tương thích, không phải URL phát hành trực tiếp lên Maven Central.

Maven repository protocol phù hợp với:

- Repository nội bộ dạng file system hoặc HTTP.
- Repository manager như Sonatype Nexus Repository hoặc JFrog Artifactory.
- GitHub Packages và các dịch vụ Maven-compatible khác.
- Compatibility endpoint được thiết kế riêng để nhận các request kiểu Maven/OSSRH.

Mỗi repository có thể áp dụng cơ chế xác thực, staging, release và chính sách ghi đè khác nhau. Giao thức Maven mô tả cách đặt và gửi tệp; nó không tự quy định toàn bộ quy trình phê duyệt/phát hành của máy chủ.

## 3. Gradle maven-publish tạo publication và gửi từng tệp

Gradle cung cấp plugin lõi **maven-publish**. Plugin này định nghĩa **MavenPublication**, tạo POM và tạo các task gửi publication tới Maven repository đã cấu hình.

Ví dụ Kotlin DSL:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.platform"
version = "1.6.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            pom {
                name.set("Retry Client")
                description.set("Client library for retry-aware operations")
                url.set("https://example.org/retry-client")

                licenses {
                    license {
                        name.set("Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                        distribution.set("repo")
                    }
                }

                scm {
                    url.set("https://example.org/acme/retry-client")
                    connection.set("scm:git:https://example.org/acme/retry-client.git")
                }
            }
        }
    }
}
~~~

Trong ví dụ:

- **group**, **name** và **version** hình thành tọa độ GAV.
- **from(components["java"])** xuất bản component Java và dependency metadata tương ứng.
- **withSourcesJar()** và **withJavadocJar()** tạo artifact bổ trợ.
- **pom { ... }** bổ sung metadata dự án vào POM được sinh.

Khi cấu hình một Maven repository, Gradle tạo các task có tên theo publication và repository. Ví dụ repository tên **staging** có thể tạo task:

~~~text
publishMavenJavaPublicationToStagingRepository
~~~

Lệnh **publish** là task tổng hợp để publish các publication tới các repository được cấu hình. **publishToMavenLocal** chỉ cài publication vào local Maven repository của máy, không gửi nó lên Central Portal.

**maven-publish tạo publication theo Maven model và truyền các tệp qua Maven repository protocol.** Nó không phải Central Publisher API client. Tài liệu Gradle mô tả plugin hỗ trợ local repository, remote Maven repository và repository manager; tài liệu cũng lưu ý Maven Central không còn hỗ trợ legacy deployment protocol từ ngày 30-06-2025. Xem [Gradle – Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html).

## 4. Central Publisher API nhận một bundle archive

Central Publisher Portal có một endpoint upload riêng:

~~~text
POST https://central.sonatype.com/api/v1/publisher/upload
Content-Type: multipart/form-data
Authorization: Bearer <encoded-user-token>
~~~

Request gửi một multipart part có tên **bundle**, nội dung là archive, content type **application/octet-stream**. Các query parameter tùy chọn gồm:

- **name**: tên deployment dễ nhận biết trong Portal.
- **publishingType**: **AUTOMATIC** hoặc **USER_MANAGED**.

**AUTOMATIC** yêu cầu Portal tự publish sau khi validation đạt. **USER_MANAGED** là mặc định; sau validation, người có quyền cần xác nhận Publish trong Portal.

Archive phải giải nén trực tiếp ra Maven Repository Layout. Ví dụ:

~~~text
central-bundle.zip
└── com/
    └── acme/
        └── platform/
            └── retry-client/
                └── 1.6.0/
                    ├── retry-client-1.6.0.pom
                    ├── retry-client-1.6.0.pom.asc
                    ├── retry-client-1.6.0.jar
                    ├── retry-client-1.6.0.jar.asc
                    ├── retry-client-1.6.0-sources.jar
                    ├── retry-client-1.6.0-sources.jar.asc
                    ├── retry-client-1.6.0-javadoc.jar
                    └── retry-client-1.6.0-javadoc.jar.asc
~~~

Tên thư mục **com/acme/platform** được suy ra bằng cách đổi dấu chấm trong **groupId** thành dấu gạch chéo. Không đặt thêm một thư mục bao ngoài như **central-bundle/com/acme/...** bên trong ZIP nếu điều đó khiến root archive không còn là Maven Repository Layout.

Portal hỗ trợ archive phổ biến như ZIP và TAR.GZ; tài liệu upload hiện nêu giới hạn 1 GB cho archive và một ZIP cho mỗi publishing request. Một archive có thể chứa nhiều component. Luôn kiểm tra kích thước và thử giải nén trước khi upload.

## 5. Xác thực và vòng đời của API upload bundle

Publisher API sử dụng Central Portal user token. Token gồm username và password. Nối hai giá trị bằng dấu hai chấm, Base64-encode chuỗi đó rồi dùng header **Authorization: Bearer**. Base64 chỉ là encoding, không phải mã hóa; không lưu chuỗi này trong source hoặc log.

Ví dụ Bash:

~~~bash
set +x

AUTH_B64="$(printf '%s:%s' "$CENTRAL_TOKEN_USERNAME" "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n')"

curl --silent --show-error --fail \
  --request POST \
  --header "Authorization: Bearer $AUTH_B64" \
  --form "bundle=@build/central-bundle.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=retry-client-1.6.0&publishingType=USER_MANAGED"

unset AUTH_B64
~~~

Request thành công trả về deployment ID. Client cần lưu ID này để kiểm tra trạng thái:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Các trạng thái gồm **PENDING**, **VALIDATING**, **VALIDATED**, **PUBLISHING**, **PUBLISHED** và **FAILED**. Với **USER_MANAGED**, deployment ở **VALIDATED** cần được publish thủ công. Với **AUTOMATIC**, Portal tự chuyển sang publish sau validation.

Không nhầm phản hồi upload thành bằng chứng đã phát hành. Upload chỉ tạo deployment; phải theo dõi tới **PUBLISHED** và kiểm tra artifact công khai sau đó. Nếu client timeout, tra cứu deployment đã tạo trước khi upload lại để tránh gửi trùng.

## 6. Tạo bundle từ Gradle trước khi gọi API

Một cách tiếp cận rõ ràng là dùng Gradle để build publication vào một Maven repository cục bộ riêng, kiểm tra nội dung repository đó, rồi đóng gói thành ZIP để upload qua Publisher API.

Ví dụ mở rộng Kotlin DSL:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("signing")
}

group = "com.acme.platform"
version = "1.6.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("Retry Client")
                description.set("Client library for retry-aware operations")
                url.set("https://example.org/retry-client")
                // Khai báo license, developers và SCM thực tế tại đây.
            }
        }
    }

    repositories {
        maven {
            name = "bundleStaging"
            url = uri(layout.buildDirectory.dir("bundle-staging"))
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
~~~

Cấu hình trên minh họa publication và signing. Khóa ký phải được cung cấp an toàn cho Gradle theo hướng dẫn của Signing Plugin; không đặt private key/passphrase trong build script hoặc source repository. Tùy chọn JDK và Javadoc của dự án cũng cần được cấu hình phù hợp.

Tạo publication vào staging repository:

~~~bash
./gradlew clean publishMavenJavaPublicationToBundleStagingRepository
~~~

Sau khi task hoàn tất, kiểm tra cây thư mục dưới **build/bundle-staging/**. Nó cần có cấu trúc tương tự:

~~~text
build/bundle-staging/
└── com/acme/platform/retry-client/1.6.0/
    ├── retry-client-1.6.0.pom
    ├── retry-client-1.6.0.jar
    ├── retry-client-1.6.0-sources.jar
    ├── retry-client-1.6.0-javadoc.jar
    └── các tệp chữ ký và metadata được tạo theo cấu hình
~~~

Signing Plugin tạo chữ ký cho các publication được cấu hình, nhưng không thay thế việc kiểm tra bundle và không tự bảo đảm mọi checksum mà Central yêu cầu đều có. Cần tạo checksum cho từng tệp triển khai theo [Central Requirements](https://central.sonatype.org/publish/requirements/), kiểm tra POM, JAR, sources/Javadoc và chữ ký trước khi nén. Không tạo checksum cho chính các tệp checksum hoặc chữ ký nếu quy tắc Central quy định ngoại lệ.

Sau khi review, đóng gói **nội dung bên trong** staging repository để root ZIP là các thư mục groupId:

~~~bash
cd build/bundle-staging
zip -r ../central-bundle.zip .
~~~

Trên Windows có thể dùng công cụ ZIP tương đương; kiểm tra lại archive để bảo đảm không có thư mục bao ngoài sai cấp. ZIP tạo ra ở bước này là input cho Publisher API. Việc Gradle publish thành công vào local staging repository chưa gửi bất kỳ deployment nào tới Central Portal.

## 7. Vì sao không PUT trực tiếp vào Maven Central?

Maven Central là dịch vụ repository công khai chủ yếu dành cho việc tiêu thụ artifact. Client tải dependency bằng GET theo Maven Repository Layout. Sau khi Central chuyển sang Central Publisher Portal, quy trình phát hành chuẩn dùng Portal API hoặc client/plugin tương thích với Portal; không dùng URL tải công khai như một repository đích cho các request PUT.

Gradle **maven-publish** gửi các request PUT riêng lẻ và không tự cung cấp ranh giới deployment. Vì vậy, cấu hình kiểu sau **không phải** cấu hình publish hợp lệ lên Central Portal:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "central"
            url = uri("https://repo.maven.apache.org/maven2/")
        }
    }
}
~~~

URL **https://repo.maven.apache.org/maven2/** là URL repository công khai để tải artifact. Nó không phải endpoint upload của Central Publisher Portal.

Nếu dùng giao thức PUT, phải gửi tới một Maven repository thực sự cho phép publish, hoặc tới compatibility service được thiết kế riêng cho workflow Portal. Không thể đổi URL tùy ý từ một Maven repository manager sang Central Portal và kỳ vọng giao thức tự tương thích.

## 8. OSSRH Staging API là lớp tương thích, không phải Portal Publisher API

Sonatype cung cấp **Portal OSSRH Staging API** như một phần triển khai tương thích với các API staging của OSSRH/Nexus Repository Manager 2. Mục đích là giúp các plugin cũ hoặc plugin chỉ biết gửi PUT từng tệp chuyển tiếp sang Central Publisher Portal.

Đối với Gradle **maven-publish**, Sonatype hướng dẫn thay endpoint OSSRH cũ bằng:

~~~text
https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/
~~~

Ví dụ cấu hình repository trong Kotlin DSL:

~~~kotlin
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
~~~

Cặp credential phải là Central Portal user token, không phải OSSRH token cũ. Đưa giá trị vào Gradle user properties hoặc secret store của CI; không commit token vào **gradle.properties** trong repository.

Với các plugin “Maven-API-like”, việc PUT từng tệp không cho dịch vụ biết khi nào deployment đã kết thúc. Sau khi upload toàn bộ artifact, pipeline phải gọi endpoint manual để chuyển repository staging vào Portal:

~~~text
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/<namespace>
~~~

Yêu cầu này phải được gửi từ **cùng địa chỉ IP** đã dùng để upload các tệp. Nếu cần, có thể tìm staging repository bằng endpoint search rồi gửi yêu cầu upload theo repository key. Khi được chuyển sang Portal, tiếp tục theo dõi deployment ID bằng Publisher API.

Đây là compatibility service với một số giới hạn: staging repository được quản lý theo user và IP; deployment không xuất hiện trong Portal cho đến khi được đóng hoặc gửi qua manual upload endpoint. Nó là cầu nối cho workflow Maven-like, không phải giao thức Portal API upload bundle. Xem [Sonatype – Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/).

## 9. Lựa chọn Gradle integration nào?

Tài liệu Sonatype hiện ghi rõ **chưa có Gradle plugin chính thức** để publish trực tiếp qua Central Publisher Portal. Sonatype liệt kê JReleaser và nhiều plugin cộng đồng như các lựa chọn; các plugin này không phải plugin do Sonatype phát triển hoặc bảo đảm hỗ trợ.

| Lựa chọn | Cách hoạt động | Khi phù hợp | Điều cần lưu ý |
| --- | --- | --- | --- |
| Gradle build + bundle + Publisher API | Gradle tạo artifacts; pipeline kiểm tra và ZIP theo Maven layout; client gọi Portal API. | Muốn kiểm soát rõ bundle, deployment ID và vòng đời Portal. | Tự quản lý archive, token, upload, polling và publish mode. |
| Gradle **maven-publish** + local staging | Gradle tạo publication vào file repository; pipeline ký, tạo checksum, ZIP rồi upload API. | Muốn tận dụng publication/POM generation có sẵn của Gradle nhưng dùng Portal API cho release. | Local repository chỉ là staging; cần bước đóng bundle và upload riêng. |
| JReleaser hoặc plugin cộng đồng hỗ trợ Portal | Công cụ/plugin tích hợp build Gradle với Portal API hoặc quy trình bundle. | Muốn giảm lượng code tích hợp thủ công. | Kiểm tra trạng thái bảo trì, phiên bản, tài liệu, hỗ trợ multi-module, signing và cách xử lý deployment. |
| Gradle **maven-publish** + OSSRH Staging API | Gradle PUT từng tệp vào compatibility endpoint; pipeline gọi manual upload endpoint để chuyển sang Portal. | Đang chuyển workflow OSSRH cũ hoặc cần giữ plugin Maven-like. | Có ràng buộc cùng IP, staging theo user và các bước manual/API bổ sung. |
| Gradle **maven-publish** tới Nexus/Artifactory | Gửi publication bằng Maven repository protocol đến repository manager. | Tổ chức có repository manager riêng hoặc muốn staging nội bộ. | Đây là bước publish vào repository manager; vẫn cần workflow riêng để chuyển artifact lên Central Portal. |

Trang Sonatype hiện liệt kê JReleaser và các plugin cộng đồng khác, đồng thời hướng người dùng muốn xây dựng client riêng tới tài liệu Publisher API. Danh sách có thể thay đổi; kiểm tra [Publish Portal Gradle](https://central.sonatype.org/publish/publish-portal-gradle/) trước khi chọn plugin. Nếu chọn plugin cộng đồng, xem kỹ quyền truy cập secret, cách ký, checksum, trạng thái deployment, hỗ trợ multi-module và chính sách release bất biến.

## 10. So sánh luồng trực tiếp với luồng tương thích

~~~mermaid
flowchart TD
    A[Gradle source và publication] --> B[Build, test, POM và artifacts]
    B --> C[Sign và checksum]
    C --> D{Chọn cách truyền}
    D --> E[Đóng Maven layout thành ZIP]
    E --> F[POST Publisher API /upload]
    F --> G[Deployment ID và Portal states]
    G --> H[Manual hoặc automatic publish]
    D --> I[maven-publish PUT từng file]
    I --> J[OSSRH Staging API compatibility endpoint]
    J --> K[POST manual/upload/defaultRepository]
    K --> G
    D --> L[Nexus/Artifactory riêng]
    L --> M[Quy trình chuyển tiếp riêng tới Portal]
~~~

Trong luồng API trực tiếp, một request upload tương ứng với một deployment rõ ràng. Trong luồng compatibility, nhiều PUT được tập hợp thành staging repository và cần thao tác chuyển tiếp. Nếu bỏ qua bước manual upload/close theo hướng dẫn, các tệp có thể đã được nhận ở compatibility service nhưng không xuất hiện như deployment trong Central Publisher Portal.

## 11. Những nhầm lẫn thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| **publish** chạy thành công nhưng Portal không có deployment | Gradle chỉ publish vào local repo hoặc repository khác; hoặc PUT vào compatibility service nhưng thiếu manual upload/close. | Xác nhận URL thực tế, staging repository và bước chuyển tiếp Portal. |
| Dùng **repo.maven.apache.org/maven2** làm publish URL | Nhầm repository download với endpoint nhận upload. | Dùng Publisher API bundle upload, compatibility service hoặc repository manager có quyền ghi. |
| Gửi từng file vào **/api/v1/publisher/upload** | Endpoint này nhận một archive bundle, không phải PUT Maven path. | Tạo ZIP/TAR.GZ theo Maven Repository Layout và gửi multipart part tên **bundle**. |
| Upload bundle bị validation fail | Archive sai root, thiếu POM, chữ ký/checksum hoặc metadata bắt buộc. | Giải nén kiểm tra cây thư mục và từng file trước upload. |
| Có POM/JAR nhưng thiếu chữ ký | Signing chưa được cấu hình cho publication hoặc chưa được đưa vào archive. | Cấu hình signing và xác minh từng file cần ký. |
| Compatibility upload không hiện trong Portal | Chưa gọi manual upload endpoint hoặc staging repository chưa được đóng. | Gọi đúng endpoint từ cùng IP hoặc kiểm tra repository key và upload thủ công. |
| **401 Unauthorized** | Dùng OSSRH token cũ hoặc Central token sai. | Tạo Portal user token và inject đúng credential. |
| **403 Forbidden** | Account không có quyền publish namespace/GAV. | Kiểm tra namespace Verified và publisher permission. |
| Nhiều deployment bị trộn | Maven-like API phân tách staging theo IP; CI dùng chung IP cho nhiều luồng không được điều phối. | Tổ chức job tuần tự hoặc dùng API bundle với deployment ID riêng. |
| Bundle upload thành công nhưng release chưa công khai | Deployment mới ở **PENDING**, **VALIDATING** hoặc **VALIDATED**. | Theo dõi state tới **PUBLISHED**, thực hiện manual publish nếu cần. |

## 12. Bài thực hành: chọn đúng cách gửi publication

Một nhóm Acme dùng Gradle Kotlin DSL để build **com.acme.platform:retry-client:1.6.0**. POM, JAR và Sources JAR đã tạo thành công. Nhóm có hai yêu cầu:

- Muốn xem toàn bộ bundle trước khi gửi và lưu deployment ID để theo dõi.
- Một pipeline legacy đang dùng Gradle **maven-publish** để PUT từng tệp lên staging endpoint.

**Câu hỏi:**

1. Vì sao **maven-publish** không thể gửi trực tiếp từng tệp vào Publisher API upload endpoint?
2. Với yêu cầu kiểm tra bundle và lưu deployment ID, luồng nào phù hợp?
3. Với pipeline legacy, endpoint nào cần thay cho OSSRH cũ và bước nào phải thêm sau PUT?
4. Vì sao bước manual upload của compatibility service cần chạy từ cùng IP?
5. Nếu Portal báo **VALIDATED**, nhóm đã có thể đánh dấu release là Published chưa?

**Hướng giải:**

1. Publisher API upload nhận multipart archive với một part **bundle**; **maven-publish** gửi các PUT riêng lẻ theo Maven repository layout.
2. Dùng Gradle **maven-publish** tạo local staging repository, kiểm tra POM/artifact/signature/checksum, đóng ZIP theo Maven Repository Layout, sau đó POST ZIP lên **/api/v1/publisher/upload**. Lưu deployment ID trả về và poll trạng thái.
3. Thay endpoint bằng **https://ossrh-staging-api.central.sonatype.com/service/local/staging/deploy/maven2/**, dùng Central Portal user token, rồi gọi **POST /manual/upload/defaultRepository/<namespace>** sau khi upload xong.
4. Compatibility service hiện phân tách staging repository Maven-like theo IP của client. Nếu request manual upload đến từ IP khác, nó có thể không tìm đúng staging repository vừa tạo.
5. Chưa. **VALIDATED** chỉ có nghĩa bundle đã qua validation. Với **USER_MANAGED**, người có quyền phải Publish; tiếp tục theo dõi tới **PUBLISHED**.

## 13. Checklist phát hành thư viện Gradle

| Hạng mục | Điều kiện đạt |
| --- | --- |
| GAV và namespace | GroupId thuộc namespace Verified và version release cố định. |
| Gradle publication | **MavenPublication** tạo đúng POM, artifact và dependency metadata. |
| Sources/Javadoc | Có mặt nếu dự án/chính sách phát hành yêu cầu; kiểm tra nội dung riêng. |
| Chữ ký | Các tệp cần ký có chữ ký tương ứng; public key/fingerprint đã được xác minh. |
| Checksum | Có checksum theo yêu cầu Central; kiểm tra digest sau khi đóng gói. |
| Bundle root | Archive giải nén trực tiếp ra Maven Repository Layout, không có thư mục bao ngoài sai cấp. |
| Phương thức gửi | Publisher API nhận bundle; Maven protocol gửi từng file tới repository tương thích hoặc compatibility endpoint. |
| Credential | Portal user token nằm trong secret store, không commit hoặc log. |
| Deployment tracking | Lưu deployment ID và theo dõi tới **PUBLISHED** hoặc **FAILED**. |
| Compatibility service | Nếu dùng Maven-like PUT, đã cấu hình manual upload/close và cùng IP theo yêu cầu. |
| Consumer verification | Sau khi publish, POM/JAR tải được và dự án độc lập resolve/test thành công. |
| Release evidence | Lưu version, checksum, deployment ID, log và kết quả consumer test. |

Phân biệt Publisher API upload bundle với Maven repository protocol giúp nhóm chọn đúng cơ chế cho Gradle. **maven-publish** là công cụ tạo publication và gửi từng tệp theo Maven repository layout; Publisher API nhận một archive hoàn chỉnh và quản lý deployment trong Central Portal. Compatibility service giúp workflow PUT kiểu OSSRH tiếp tục hoạt động nhưng có thêm bước chuyển staging và giới hạn riêng. Dù chọn cách nào, nhóm vẫn phải kiểm tra POM, artifact, chữ ký, checksum, quyền namespace và trạng thái cuối trước khi coi release đã hoàn tất.

## Tài liệu chính thức

- [Sonatype – Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/) — trạng thái hỗ trợ Gradle, JReleaser và các plugin cộng đồng.
- [Sonatype – Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/) — archive, Maven Repository Layout và giới hạn upload.
- [Sonatype – Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — user token, endpoint upload bundle, deployment ID, status và publish.
- [Sonatype – Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/) — compatibility service, Maven-like PUT, manual upload và giới hạn IP.
- [Gradle – Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — MavenPublication, repository protocol và các task publish.
- [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) — POM, checksum, chữ ký và prerequisite của bundle.

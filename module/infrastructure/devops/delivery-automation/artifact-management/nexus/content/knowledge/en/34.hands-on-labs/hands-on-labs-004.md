# Xuất bản thư viện bằng Gradle cùng POM, sources và Javadoc

Trong bài thực hành này, bạn sẽ đóng gói một thư viện Java bằng Gradle và xuất bản lên Maven hosted repository của Sonatype Nexus Repository. Một lần publish sẽ đưa lên repository file JAR chính, POM mô tả tọa độ và metadata của thư viện, JAR chứa mã nguồn và JAR chứa tài liệu Javadoc. Sau đó, bạn kiểm tra các file đã xuất hiện trong Nexus và dùng một dự án Gradle khác để tải thư viện về.

Bài tập mô phỏng một bước trong chuỗi build và phát hành artifact: nhóm phát triển tạo một phiên bản thư viện có thể tái sử dụng, còn Nexus quản lý nơi lưu trữ và phân phối phiên bản đó cho các ứng dụng.

## Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- Tạo Maven hosted repository phù hợp với phiên bản release.
- Cấu hình Gradle `maven-publish` để tạo một Maven publication từ Java component.
- Đưa POM, JAR chính, sources JAR và Javadoc JAR vào cùng publication.
- Cấp thông tin xác thực cho Gradle qua biến môi trường hoặc secret store.
- Publish đúng endpoint của Nexus, kiểm tra tọa độ Maven và xác minh khả năng tiêu thụ artifact.
- Nhận biết các lỗi thường gặp về URL, quyền, chính sách release/snapshot và nội dung publication.

## Chuẩn bị

Bạn cần có:

- Một máy phát triển có JDK 17 và Gradle Wrapper được sử dụng bởi dự án. Có thể dùng phiên bản Gradle được nhóm dự án phê duyệt và tương thích với JDK.
- Một Nexus Repository 3 có thể truy cập qua HTTPS.
- Quyền quản trị Nexus để tạo repository, hoặc nhờ quản trị viên chuẩn bị repository trước.
- Một tài khoản publish được cấp quyền trên đúng Maven hosted repository.
- Một tài khoản hoặc quyền đọc để kiểm tra artifact sau khi publish.

Trong ví dụ, thay `nexus.example.com` bằng hostname Nexus thực tế. Không sử dụng mật khẩu thật trong file build, `gradle.properties` được commit, câu lệnh có secret trên command line hoặc log CI.

## Phần 1. Chuẩn bị Maven hosted repository trong Nexus

Đăng nhập giao diện quản trị Nexus và mở **Administration → Repository → Repositories**, sau đó tạo một repository mới với các thuộc tính sau:

| Thuộc tính | Giá trị thực hành |
|---|---|
| Recipe/Format | Maven2 |
| Type | Hosted |
| Name | `maven-releases` |
| Version policy | Release |
| Layout policy | Strict |
| Deployment policy | Disable redeploy |
| Blob store | Blob store được quản trị viên chỉ định, ví dụ `default` |

Lưu repository. Endpoint dùng để publish có dạng:

```text
https://nexus.example.com/repository/maven-releases/
```

Repository hosted là đích nhận artifact do nhóm của bạn phát hành. Maven group repository thường được cấu hình cho client tải dependency; proxy repository dùng để cache artifact từ remote repository. Trong bài này, Gradle publish trực tiếp vào hosted repository.

### Kiểm tra quyền publish

Tài khoản thực hành cần được cấp quyền phù hợp trên repository `maven-releases`. Trong Nexus Repository 3, quyền thường được cấu hình bằng repository view privileges theo format và tên repository. Với thao tác deploy, quản trị viên thường xem xét các quyền `add` và `edit` trên đúng repository; quyền đọc hoặc browse có thể cần cho bước kiểm tra. Tên privilege cụ thể có dạng `nx-repository-view-maven2-maven-releases-...`.

Chỉ cấp quyền trên repository cần dùng và theo chính sách phân quyền của tổ chức. Không dùng tài khoản admin để chạy pipeline. Nếu người học không có quyền tạo repository hoặc role, hãy nhờ quản trị viên chuẩn bị repository và tài khoản publish trước khi tiếp tục.

## Phần 2. Tạo dự án thư viện Java

Tạo một thư mục dự án có tên `sample-library`. Bên trong, tạo cấu trúc sau:

```text
sample-library/
  settings.gradle
  build.gradle
  src/
    main/
      java/
        com/
          example/
            Greeter.java
```

Trong `settings.gradle`, đặt tên dự án:

```groovy
rootProject.name = 'sample-library'
```

Tạo `src/main/java/com/example/Greeter.java`:

```java
package com.example;

/**
 * A small greeting library used by the publishing lab.
 */
public final class Greeter {

    /**
     * Builds a greeting for the supplied name.
     *
     * @param name recipient name
     * @return greeting message
     */
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

Javadoc ở lớp và phương thức giúp phần Javadoc JAR có nội dung có ý nghĩa. Trong dự án thật, hãy viết tài liệu cho API công khai, tham số, giá trị trả về và ngoại lệ theo quy ước của nhóm.

## Phần 3. Cấu hình Gradle publication

Tạo `build.gradle` với nội dung sau:

```groovy
import org.gradle.api.credentials.PasswordCredentials

plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'sample-library'

            pom {
                name = 'Sample Library'
                description = 'A small Java library for the Nexus publishing lab.'
                url = 'https://example.com/sample-library'

                licenses {
                    license {
                        name = 'Apache License, Version 2.0'
                        url = 'https://www.apache.org/licenses/LICENSE-2.0.txt'
                        distribution = 'repo'
                    }
                }

                developers {
                    developer {
                        id = 'example-team'
                        name = 'Example Team'
                    }
                }

                scm {
                    connection = 'scm:git:https://example.com/team/sample-library.git'
                    developerConnection = 'scm:git:ssh://example.com/team/sample-library.git'
                    url = 'https://example.com/team/sample-library'
                }
            }
        }
    }

    repositories {
        maven {
            name = 'nexus'
            url = uri(providers.gradleProperty('nexusUrl').getOrElse(
                'https://nexus.example.com/repository/maven-releases/'
            ))
            credentials(PasswordCredentials)
        }
    }
}
```

Các phần quan trọng trong cấu hình:

- `java-library` tạo Java component có thể được publish.
- `maven-publish` cung cấp publication và task publish tới Maven repository.
- `group`, `artifactId` và `version` xác định tọa độ Maven của thư viện.
- `from components.java` đưa Java component vào publication.
- `withSourcesJar()` và `withJavadocJar()` tạo các artifact mã nguồn và tài liệu, đồng thời gắn chúng vào Java component để publication có thể xuất bản cùng JAR chính.
- `pom { ... }` khai báo metadata bổ sung cho POM. Hãy thay URL, license, developer và SCM bằng thông tin thực của thư viện trước khi phát hành chính thức.
- Repository tên `nexus` dùng `PasswordCredentials`. Gradle có thể nhận `nexusUsername` và `nexusPassword` từ project properties; bài thực hành truyền chúng qua các biến môi trường `ORG_GRADLE_PROJECT_...`.

Tọa độ Maven của publication là:

| Thành phần | Giá trị |
|---|---|
| Group | `com.example` |
| Artifact | `sample-library` |
| Version | `1.0.0` |
| Coordinates | `com.example:sample-library:1.0.0` |

Khi xuất bản Maven, đường dẫn lưu trữ được tạo từ groupId, artifactId và version. Vì vậy artifact này sẽ nằm dưới `com/example/sample-library/1.0.0/` trong Maven repository.

## Phần 4. Build và kiểm tra artifact tại máy

Chạy Gradle Wrapper từ thư mục `sample-library`.

Trên Linux hoặc macOS:

```bash
./gradlew clean build generatePomFileForMavenJavaPublication
```

Trên Windows PowerShell:

```powershell
.\gradlew.bat clean build generatePomFileForMavenJavaPublication
```

Build phải hoàn tất thành công. Kiểm tra các file được tạo trong `build/libs/`:

```text
sample-library-1.0.0.jar
sample-library-1.0.0-sources.jar
sample-library-1.0.0-javadoc.jar
```

Kiểm tra nội dung JAR bằng công cụ `jar` của JDK:

```bash
jar tf build/libs/sample-library-1.0.0.jar
jar tf build/libs/sample-library-1.0.0-sources.jar
jar tf build/libs/sample-library-1.0.0-javadoc.jar
```

Kết quả cần quan sát:

- JAR chính có `com/example/Greeter.class`.
- Sources JAR có `com/example/Greeter.java`.
- Javadoc JAR có nội dung tài liệu được sinh từ Javadoc, thường gồm `index.html` và các trang API.

Gradle cũng sinh POM tại:

```text
build/publications/mavenJava/pom-default.xml
```

Mở file này và kiểm tra `groupId`, `artifactId`, `version`, `packaging` cùng các trường metadata đã khai báo. POM là mô tả publication mà client Maven và Gradle sử dụng khi resolve dependency.

Nếu không thấy sources hoặc Javadoc JAR, kiểm tra hai lời gọi `withSourcesJar()` và `withJavadocJar()` trong khối `java`, đồng thời xác nhận publication được tạo từ `components.java`.

## Phần 5. Cấp thông tin xác thực an toàn và publish

Gradle lấy thông tin xác thực theo tên repository `nexus`. Tạo các biến môi trường sau trong phiên terminal hoặc cấu hình chúng từ secret store của CI:

| Biến môi trường | Giá trị |
|---|---|
| `ORG_GRADLE_PROJECT_nexusUrl` | `https://nexus.example.com/repository/maven-releases/` |
| `ORG_GRADLE_PROJECT_nexusUsername` | Tên tài khoản publish |
| `ORG_GRADLE_PROJECT_nexusPassword` | Mật khẩu hoặc token được Nexus chấp nhận |

Trên Bash (Linux/macOS nếu dùng Bash), có thể nhập thông tin đăng nhập tương tác để tránh ghi mật khẩu trực tiếp vào câu lệnh:

```bash
export ORG_GRADLE_PROJECT_nexusUrl='https://nexus.example.com/repository/maven-releases/'
read -r -p 'Nexus username: ' ORG_GRADLE_PROJECT_nexusUsername
read -r -s -p 'Nexus password/token: ' ORG_GRADLE_PROJECT_nexusPassword
printf '\n'
export ORG_GRADLE_PROJECT_nexusUsername ORG_GRADLE_PROJECT_nexusPassword

./gradlew --no-daemon publishMavenJavaPublicationToNexusRepository

unset ORG_GRADLE_PROJECT_nexusUsername ORG_GRADLE_PROJECT_nexusPassword ORG_GRADLE_PROJECT_nexusUrl
```

Trên Windows PowerShell, có thể nhập mật khẩu dưới dạng SecureString rồi đưa vào biến môi trường của tiến trình Gradle:

```powershell
$env:ORG_GRADLE_PROJECT_nexusUrl = 'https://nexus.example.com/repository/maven-releases/'
$env:ORG_GRADLE_PROJECT_nexusUsername = Read-Host 'Nexus username'
$securePassword = Read-Host 'Nexus password/token' -AsSecureString
$passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
try {
    $env:ORG_GRADLE_PROJECT_nexusPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
    .\gradlew.bat --no-daemon publishMavenJavaPublicationToNexusRepository
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
    Remove-Item Env:ORG_GRADLE_PROJECT_nexusUsername -ErrorAction SilentlyContinue
    Remove-Item Env:ORG_GRADLE_PROJECT_nexusPassword -ErrorAction SilentlyContinue
    Remove-Item Env:ORG_GRADLE_PROJECT_nexusUrl -ErrorAction SilentlyContinue
}
```

Trong pipeline, cấu hình ba biến này bằng cơ chế secret/environment variable được CI cung cấp. Không bật chế độ debug có thể in thông tin xác thực, không lưu chúng trong repository và không đưa token vào URL.

Task `publishMavenJavaPublicationToNexusRepository` được tạo từ tên publication `mavenJava` và repository `nexus`. Nếu task không tồn tại, kiểm tra plugin `maven-publish`, tên publication, tên repository và danh sách task bằng `./gradlew tasks --all` hoặc `.\gradlew.bat tasks --all`.

Khi publish thành công, Gradle kết thúc task mà không báo lỗi upload. Điều này mới xác nhận client đã hoàn tất request publish; tiếp tục kiểm tra nội dung trên Nexus ở phần sau.

Ngoài POM và các JAR, các phiên bản Gradle hiện đại có thể publish thêm file Gradle Module Metadata với phần mở rộng `.module`. Đây là metadata bổ sung để Gradle mô tả các variant của component; sự xuất hiện của file này không thay thế POM hoặc ba JAR cần kiểm tra trong bài.

## Phần 6. Xác minh publication trong Nexus

Đăng nhập Nexus với tài khoản có quyền đọc, mở repository `maven-releases` và duyệt theo đường dẫn Maven:

```text
com/
  example/
    sample-library/
      1.0.0/
        sample-library-1.0.0.pom
        sample-library-1.0.0.jar
        sample-library-1.0.0-sources.jar
        sample-library-1.0.0-javadoc.jar
```

Kiểm tra component và xác nhận đủ bốn file. Mở hoặc tải POM để đối chiếu tọa độ và metadata với `pom-default.xml` đã kiểm tra tại máy. Có thể tải từng JAR và dùng `jar tf` để xác nhận nội dung.

Nếu giao diện Search chưa hiển thị kết quả ngay, hãy kiểm tra trực tiếp đường dẫn trong Browse hoặc đợi tác vụ lập chỉ mục theo cấu hình Nexus. Không publish lặp lại cùng một release version chỉ để làm kết quả Search xuất hiện. Repository release thường tắt redeploy để bảo vệ tính bất biến của phiên bản đã phát hành.

## Phần 7. Kiểm tra khả năng sử dụng từ dự án khác

Tạo một dự án Gradle riêng tên `sample-consumer`. Cấu hình repository và dependency trong `build.gradle` của dự án tiêu thụ:

Khởi tạo Gradle Wrapper cho dự án tiêu thụ bằng lệnh `gradle wrapper` nếu máy đã cài Gradle, hoặc sao chép các file wrapper (`gradlew`, `gradlew.bat` và `gradle/wrapper/`) từ dự án `sample-library`.

Trong `settings.gradle` của dự án này, đặt tên:

```groovy
rootProject.name = 'sample-consumer'
```

```groovy
import org.gradle.api.credentials.PasswordCredentials

plugins {
    id 'application'
}

repositories {
    maven {
        name = 'nexus'
        url = uri(providers.gradleProperty('nexusUrl').getOrElse(
            'https://nexus.example.com/repository/maven-releases/'
        ))
        credentials(PasswordCredentials)
    }
}

dependencies {
    implementation 'com.example:sample-library:1.0.0'
}

application {
    mainClass = 'com.example.app.App'
}
```

Tạo `src/main/java/com/example/app/App.java`:

```java
package com.example.app;

import com.example.Greeter;

public class App {
    public static void main(String[] args) {
        System.out.println(new Greeter().greet("Nexus"));
    }
}
```

Cấp biến môi trường `ORG_GRADLE_PROJECT_nexusUrl`, `ORG_GRADLE_PROJECT_nexusUsername` và `ORG_GRADLE_PROJECT_nexusPassword` như phần publish, sau đó chạy:

```bash
./gradlew run
```

Hoặc trên Windows:

```powershell
.\gradlew.bat run
```

Kết quả mong đợi:

```text
Hello, Nexus!
```

Lần chạy đầu tiên có thể tải artifact từ Nexus và lưu vào cache dependency của Gradle. Để xác minh lại khả năng tải từ repository, có thể dùng một Gradle user home/cache riêng cho lần chạy kiểm thử hoặc xóa đúng cache của dependency trong môi trường thực hành. Không xóa cache dùng chung trên máy phát triển hoặc runner production chỉ để làm bài kiểm tra.

## Phần 8. Thử nghiệm với snapshot

Release `1.0.0` được publish vào repository có version policy `Release`. Khi phát triển phiên bản tiếp theo, có thể dùng version `1.1.0-SNAPSHOT` và một Maven hosted repository riêng có version policy `Snapshot`, ví dụ `maven-snapshots`.

Để thử nghiệm, đổi:

```groovy
version = '1.1.0-SNAPSHOT'
```

và cấp URL repository snapshot:

```text
https://nexus.example.com/repository/maven-snapshots/
```

Có thể truyền URL này qua `ORG_GRADLE_PROJECT_nexusUrl` khi chạy publish. Đảm bảo repository đích được cấu hình version policy `Snapshot` và tài khoản có quyền deploy vào repository đó. Không publish snapshot vào repository release hoặc release vào repository snapshot. Giữ release version bất biến; khi cần phát hành sửa đổi, tăng version mới thay vì bật redeploy cho release đã phát hành.

## Phần 9. Xử lý lỗi trong bài thực hành

| Hiện tượng | Hướng kiểm tra |
|---|---|
| HTTP 401 Unauthorized | Xác nhận username/token, thời hạn token, realm xác thực và biến môi trường `ORG_GRADLE_PROJECT_nexusUsername`/`nexusPassword`. Kiểm tra Gradle có nhận đúng project properties hay không. |
| HTTP 403 Forbidden | Kiểm tra role và privilege trên đúng repository, đặc biệt quyền thêm/cập nhật component; kiểm tra content selector hoặc chính sách truy cập có giới hạn đường dẫn không. |
| HTTP 404 Not Found | Kiểm tra hostname, context path và URL `/repository/<repository-name>/`; xác nhận repository tồn tại và tên trong URL khớp với Nexus. |
| Không publish được do version policy | Đối chiếu hậu tố `-SNAPSHOT` với version policy của repository đích. Release và snapshot cần đúng repository tương ứng. |
| Không thể ghi đè artifact đã tồn tại | Kiểm tra deployment policy. Với release, tăng version mới để phát hành lại; chỉ thay đổi chính sách redeploy khi có phê duyệt vận hành rõ ràng. |
| Thiếu `-sources.jar` hoặc `-javadoc.jar` | Xác nhận `withSourcesJar()`, `withJavadocJar()` và `from components.java`; kiểm tra các file trong `build/libs/` trước khi publish. |
| Javadoc task thất bại | Đọc lỗi Javadoc, kiểm tra JDK/toolchain và tài liệu của API công khai; chạy riêng `./gradlew javadoc` để xác định lỗi sinh tài liệu. |
| Publish báo thành công nhưng không tìm thấy component | Kiểm tra đúng hosted repository và tọa độ Maven; duyệt đường dẫn trong Browse, kiểm tra request log và thời điểm lập chỉ mục. |
| HTTP 5xx hoặc timeout | Đối chiếu `request.log`, `nexus.log` và log reverse proxy; kiểm tra dung lượng blob store, trạng thái Nexus, kết nối mạng và giới hạn timeout của proxy. |

Khi cần điều tra, ghi lại thời điểm, node Nexus, task Gradle, tọa độ Maven và status code. Đối chiếu request với `request.log` và `nexus.log` trong cùng khoảng thời gian. Không bật log debug hoặc chia sẻ output chứa token, header Authorization hay dữ liệu nội bộ chưa được làm sạch.

## Bài nộp và tiêu chí hoàn thành

Lưu lại các bằng chứng sau để bàn giao kết quả thực hành:

1. Cấu hình repository `maven-releases` trong Nexus: Maven2, Hosted, Release và deployment policy phù hợp.
2. File `build.gradle`, `settings.gradle` và mã nguồn `Greeter.java` của dự án thư viện.
3. Kết quả `clean build` cùng danh sách ba JAR đã tạo.
4. POM được sinh tại `build/publications/mavenJava/pom-default.xml` với tọa độ và metadata chính xác.
5. Kết quả task publish thành công và ảnh chụp hoặc đường dẫn component trong Nexus có đủ POM, JAR chính, sources JAR và Javadoc JAR.
6. Kết quả chạy dự án `sample-consumer` và thông báo `Hello, Nexus!`.

Đánh dấu hoàn thành khi tất cả tiêu chí sau đạt:

- [ ] Publication dùng đúng tọa độ `com.example:sample-library:1.0.0`.
- [ ] POM có groupId, artifactId, version và metadata mong muốn.
- [ ] Có đủ JAR chính, `-sources.jar` và `-javadoc.jar` tại máy.
- [ ] Bốn file publication đã xuất hiện trong đúng Maven hosted repository trên Nexus.
- [ ] Dự án tiêu thụ tải được dependency từ Nexus và chạy thành công.
- [ ] Thông tin xác thực không nằm trong mã nguồn, file build được commit hoặc log bàn giao.

Qua bài thực hành, bạn đã cấu hình Gradle để đóng gói và phát hành một thư viện Java có đủ metadata, mã nguồn và tài liệu API. Quy trình này giúp nhóm phát triển tạo artifact nhất quán để Nexus lưu trữ và phân phối cho các dự án downstream trong chuỗi build và phát hành.

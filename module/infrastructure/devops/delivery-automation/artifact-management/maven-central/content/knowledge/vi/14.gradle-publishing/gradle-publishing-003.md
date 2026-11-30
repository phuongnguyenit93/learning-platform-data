# Cấu hình thông tin POM, sourcesJar và javadocJar

Khi phát hành một thư viện JVM bằng Gradle, publication cần mô tả đầy đủ **artifact là gì, ai duy trì, lấy mã nguồn ở đâu, dùng license nào**, đồng thời cung cấp các gói source và tài liệu để người dùng có thể đọc, gỡ lỗi và tích hợp thư viện. Gradle Maven Publish Plugin tạo Maven POM từ publication; Java plugin có thể tự tạo `sourcesJar` và `javadocJar`, rồi đưa chúng vào publication cùng JAR chính.

Ba phần này có quan hệ nhưng phục vụ các mục đích khác nhau:

- **POM metadata** giúp Maven Central và công cụ tiêu thụ nhận diện dự án, tọa độ GAV, license, developer và SCM.
- **Sources JAR** chứa mã nguồn tương ứng với binary đã phát hành, thường dùng để IDE mở source, debug và xem cách triển khai.
- **Javadoc JAR** chứa tài liệu API đã sinh, giúp IDE và người dùng tra cứu class, method, tham số và hành vi.

Maven Central yêu cầu POM metadata cần thiết và yêu cầu source/Javadoc JAR đối với project có packaging khác `pom`. Vì vậy, chỉ tạo JAR chính và cấu hình `pom { }` là chưa đủ cho một thư viện thông thường.

## 1. Publication của Gradle gồm những gì?

Gradle dùng plugin `maven-publish` để mô tả cách một component được xuất bản sang định dạng Maven repository. Một `MavenPublication` thường kết hợp:

1. **Component**: mô tả phần mềm cần publish, ví dụ Java component từ `java` hoặc `java-library`.
2. **Artifacts**: JAR chính, sources JAR, Javadoc JAR và các artifact/classifier bổ sung.
3. **Identity**: `groupId`, `artifactId`, `version`.
4. **POM metadata**: tên, mô tả, URL, license, developer, SCM và các thông tin khác.

Ví dụ tối giản:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "io.example"
version = "1.0.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "payment-client"
        }
    }
}
```

Trong ví dụ, tên publication là `mavenJava`; tên này dùng để sinh task Gradle. Tọa độ Maven mặc định được lấy từ project:

| Thuộc tính POM | Nguồn mặc định |
| --- | --- |
| `groupId` | `project.group` |
| `artifactId` | `project.name` |
| `version` | `project.version` |

Có thể ghi đè các giá trị đó trực tiếp trong `MavenPublication`, như ví dụ đặt `artifactId = "payment-client"`. Hãy bảo đảm GAV trong POM khớp namespace đã xác minh và version phát hành. Không dùng version `-SNAPSHOT` cho release Maven Central.

`from(components["java"])` là phần quan trọng: Gradle lấy artifacts và dependency metadata từ Java component để tạo publication. Khi sources/Javadoc variants được bật trên Java component, chúng có thể được đưa vào publication cùng component này.

## 2. Khai báo POM metadata bằng `pom { }`

POM là mô tả chuẩn Maven của component. Sonatype yêu cầu POM có tọa độ hợp lệ và thông tin để người dùng nhận diện dự án. Với thư viện phát hành công khai, hãy khai báo tối thiểu các trường sau:

| Trường POM | Ý nghĩa | Cách chọn giá trị |
| --- | --- | --- |
| `groupId` | Namespace/nhóm phát hành | Group đã được quyền phát hành, ví dụ `io.example` |
| `artifactId` | Tên component | Tên ổn định, dễ nhận biết, ví dụ `payment-client` |
| `version` | Phiên bản release | Version cụ thể, không kết thúc bằng `-SNAPSHOT` |
| `name` | Tên hiển thị của dự án | Tên thư viện dễ hiểu |
| `description` | Mô tả ngắn | Nêu thư viện giải quyết việc gì, không chỉ lặp lại tên |
| `url` | Trang dự án | Trang chủ hoặc trang tài liệu công khai |
| `licenses` | License áp dụng cho component | Tên và URL văn bản license thực tế |
| `developers` | Thông tin maintainer | ID/tên/email công khai phù hợp |
| `scm` | Thông tin quản lý mã nguồn | URL repository và connection string đúng |

Có thể cấu hình các trường này trong block `pom`:

```kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "payment-client"

            pom {
                name = "Payment Client"
                description = "JVM client for the Example payment API."
                url = "https://github.com/example/payment-client"

                licenses {
                    license {
                        name = "The Apache License, Version 2.0"
                        url = "https://www.apache.org/licenses/LICENSE-2.0.txt"
                        distribution = "repo"
                    }
                }

                developers {
                    developer {
                        id = "payment-maintainers"
                        name = "Example Payment Maintainers"
                        email = "maintainers@example.com"
                    }
                }

                scm {
                    connection = "scm:git:https://github.com/example/payment-client.git"
                    developerConnection = "scm:git:ssh://git@github.com/example/payment-client.git"
                    url = "https://github.com/example/payment-client"
                }
            }
        }
    }
}
```

Đây là ví dụ minh họa. Thay `io.example`, tên, email, URL, SCM và license bằng dữ liệu thật của dự án. Chỉ khai báo Apache License 2.0 nếu chủ sở hữu có quyền cấp phép theo license đó.

### Tên và mô tả dự án

`name` nên là tên mà người dùng nhìn thấy trong Central Search hoặc trong POM. `description` nên giải thích chức năng và phạm vi thư viện trong một hoặc hai câu. Tránh mô tả chung như “A Java library” vì không giúp người dùng phân biệt component.

`url` nên trỏ tới trang dự án ổn định, thường là trang repository hoặc website chính thức. Nếu trang tài liệu riêng có ích hơn cho consumer, có thể dùng URL đó.

### License

Mỗi license cần có tên và URL dẫn tới văn bản tương ứng. Có thể liệt kê nhiều license nếu dự án thực sự được phân phối theo nhiều lựa chọn hoặc có nhiều điều kiện áp dụng. Không sao chép license của dependency vào POM như thể đó là license của chính component.

### Developer

Chỉ đưa thông tin liên hệ mà dự án có thể công khai. Với dự án do tổ chức duy trì, có thể dùng ID nhóm hoặc email maintainer chung thay vì thông tin cá nhân không cần thiết. Các giá trị phải giúp người dùng tìm đúng nơi liên hệ.

### SCM

`connection` mô tả cách truy cập repository mã nguồn ở dạng SCM URL. `developerConnection` thường là URL dùng cho người có quyền ghi, còn `url` là địa chỉ web để xem repository. Ví dụ trên dùng Git HTTPS để đọc và SSH để truy cập dành cho maintainer.

Không ghi credential, token hoặc mật khẩu trong SCM URL. Không dùng URL nội bộ chỉ truy cập được trong mạng công ty nếu người tiêu dùng cần xem source công khai.

## 3. POM hoàn chỉnh trong Gradle Kotlin DSL

Ví dụ dưới đây ghép identity, component, metadata và các trường POM vào một cấu hình có thể dùng làm điểm khởi đầu:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "io.example"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "payment-client"

            pom {
                name = "Payment Client"
                description = "JVM client for the Example payment API."
                url = "https://github.com/example/payment-client"

                licenses {
                    license {
                        name = "The Apache License, Version 2.0"
                        url = "https://www.apache.org/licenses/LICENSE-2.0.txt"
                        distribution = "repo"
                    }
                }

                developers {
                    developer {
                        id = "payment-maintainers"
                        name = "Example Payment Maintainers"
                        email = "maintainers@example.com"
                        organization = "Example"
                        organizationUrl = "https://example.com"
                    }
                }

                scm {
                    connection = "scm:git:https://github.com/example/payment-client.git"
                    developerConnection = "scm:git:ssh://git@github.com/example/payment-client.git"
                    url = "https://github.com/example/payment-client"
                }
            }
        }
    }
}
```

Các block `pom` chỉ bổ sung metadata cho POM được tạo. Chúng không tự tạo file LICENSE trong JAR, không sinh source/Javadoc archive và không xác minh quyền sở hữu namespace. Các công việc đó thuộc những bước riêng trong quy trình phát hành.

Nếu dùng nhiều publication trong một project, mỗi publication có thể có `artifactId` và POM metadata riêng. Hãy cấu hình thông tin tương ứng với component đang phát hành, không sao chép nguyên metadata của publication khác.

## 4. Tạo `sourcesJar` bằng `withSourcesJar()`

Với Java plugin hoặc Java Library plugin, cấu hình:

```kotlin
java {
    withSourcesJar()
}
```

Gradle tự tạo task `sourcesJar`, đóng gói source của main source set thành JAR có classifier `sources`. Artifact được đăng ký thành documentation variant trên Java component và được thêm vào luồng `assemble`. Khi publication dùng `from(components["java"])`, sources JAR được đưa vào publication.

Với tọa độ ví dụ `io.example:payment-client:1.0.0`, tên file thường là:

```text
payment-client-1.0.0-sources.jar
```

Source archive nên chứa mã nguồn tương ứng với binary release:

- Mã production trong `src/main/java` (và source tương ứng của các plugin ngôn ngữ được tích hợp).
- Các file `package-info.java` hoặc `module-info.java` nếu dự án dùng chúng.
- Resource/source cần thiết để người dùng hiểu component, theo cấu hình source set.

Không đưa source kiểm thử, file build chứa bí mật, file `.env`, khóa ký, credential hoặc nội dung chỉ dùng nội bộ vào sources JAR. Nếu dự án có nhiều source set, cần xác định rõ source nào thuộc API và release đang publish.

### Kiểm tra nội dung sources JAR

Sau khi chạy task, kiểm tra archive:

```bash
./gradlew :library:sourcesJar
jar tf library/build/libs/payment-client-1.0.0-sources.jar
```

Đường dẫn `:library` là ví dụ cho subproject tên `library`; nếu project nằm ở root, bỏ prefix đó. Kiểm tra các package/class chính có trong archive và không có source test hoặc file nhạy cảm.

## 5. Tạo `javadocJar` bằng `withJavadocJar()`

Cấu hình:

```kotlin
java {
    withJavadocJar()
}
```

Gradle tạo task `javadocJar`, đóng gói output của task `javadoc` thành JAR có classifier `javadoc`. Artifact này được đăng ký thành documentation variant trên Java component và được publish khi Maven Publish Plugin xuất bản component Java.

Tên file thường có dạng:

```text
payment-client-1.0.0-javadoc.jar
```

`javadocJar` không tự viết nội dung tài liệu. Nó đóng gói output do task `javadoc` tạo. Vì vậy, chất lượng tài liệu phụ thuộc vào source code, comment API, package documentation và cấu hình Javadoc của dự án.

Tài liệu nên mô tả:

- Mục đích của public class/interface.
- Ý nghĩa tham số và giá trị trả về.
- Exception có thể phát sinh và điều kiện phát sinh.
- Điều kiện thread-safety, nullability hoặc lifecycle nếu có ý nghĩa.
- Ví dụ sử dụng cho API quan trọng.
- Các giới hạn và hành vi cần biết khi tích hợp.

Không nên xem Javadoc JAR chỉ là file bắt buộc để validation vượt qua. Đây là tài liệu consumer thực sự tải xuống và dùng trong IDE.

### Kiểm tra Javadoc

Chạy task tạo Javadoc và archive:

```bash
./gradlew :library:javadoc :library:javadocJar
jar tf library/build/libs/payment-client-1.0.0-javadoc.jar
```

Kiểm tra có trang `index.html`, trang package/class và tài nguyên tài liệu cần thiết. Nếu task `javadoc` thất bại, xử lý lỗi source/doclet/classpath trước khi release. Không tắt toàn bộ kiểm tra chỉ để tạo một JAR rỗng.

### Dự án Kotlin/JVM

`withJavadocJar()` sử dụng task Javadoc của Java component. Nếu thư viện có API Kotlin và cần tài liệu Kotlin, cấu hình công cụ tài liệu tương ứng (ví dụ Dokka) để tạo output tương thích và attach output đó vào publication với classifier `javadoc`. Không giả định Javadoc task mặc định sẽ mô tả đầy đủ declaration Kotlin.

## 6. Vì sao `from(components["java"])` quan trọng?

Hai lời gọi `withSourcesJar()` và `withJavadocJar()` đăng ký artifact thành variant trên Java component. Publication cần lấy component đó:

```kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

Nếu publication chỉ khai báo JAR bằng tay mà không lấy Java component, các variants sources/Javadoc có thể không được đưa vào như mong đợi. Ngược lại, nếu đã bật hai phương thức trên và publish `components["java"]`, thường không cần tự thêm lại cùng source/Javadoc JAR bằng `artifact(...)`.

Tránh khai báo trùng classifier. Nếu cùng một publication có hai file `sources` hoặc hai file `javadoc`, consumer có thể nhận artifact không rõ nguồn hoặc Central từ chối bundle do nội dung/tên file xung đột.

### Khi cần custom artifact

Có thể cần tự tạo source JAR khi muốn chọn lọc source set hoặc cấu trúc archive khác mặc định. Nếu vẫn publish Java component, giữ `from(components["java"])` để publication có JAR chính và dependency metadata, rồi attach custom source artifact đúng một lần:

```kotlin
val customSourcesJar by tasks.registering(Jar::class) {
    archiveClassifier.set("sources")
    from(sourceSets["main"].allSource)
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifact(customSourcesJar)
        }
    }
}
```

Đây là minh họa cho custom publication; cần tự bảo đảm task lấy đúng source, đúng classifier và không bỏ sót các dependency/artifact mà component chuẩn cung cấp. Với dự án Java thông thường, ưu tiên `withSourcesJar()` và `withJavadocJar()`.

## 7. Maven Central yêu cầu những gì?

Theo yêu cầu hiện hành của Sonatype, project có packaging khác `pom` phải cung cấp source JAR và Javadoc JAR tương ứng với JAR chính. Với mỗi artifact JAR được phát hành, tên classifier phải theo Maven convention:

| Tệp | Vai trò |
| --- | --- |
| `payment-client-1.0.0.jar` | Binary chính |
| `payment-client-1.0.0-sources.jar` | Source tương ứng |
| `payment-client-1.0.0-javadoc.jar` | Javadoc tương ứng |
| `payment-client-1.0.0.pom` | Metadata Maven |

Nếu project không thể cung cấp source hoặc tài liệu, Sonatype cho phép upload placeholder JAR để đáp ứng validation; tài liệu khuyến nghị đặt `README.md` trong JAR và chỉ người dùng tới nơi có thông tin bổ sung. Đây là phương án dự phòng, không phải cách phát hành nên chọn khi source và docs có thể cung cấp.

POM cần có thông tin tọa độ, tên, mô tả, URL, license, developer và SCM. Gradle cho phép cấu hình các trường này bằng DSL trong `pom { }`; hãy kiểm tra file POM được sinh ra thay vì chỉ tin vào build script.

## 8. POM và Gradle Module Metadata

Khi publish lên Maven repository, Gradle có thể tạo hai loại metadata:

- **Maven POM (`.pom`)**: định dạng mà Maven và nhiều công cụ khác hiểu.
- **Gradle Module Metadata (`.module`)**: mô tả variant và dependency model phong phú hơn của Gradle.

Hai file được publish song song theo cấu hình mặc định của Maven Publish Plugin; Gradle consumer có thể dùng module metadata khi nhận diện marker trong POM. POM vẫn cần thiết cho tương thích Maven và cho yêu cầu Central.

Ví dụ thư mục publication sau khi generate:

```text
build/
└── publications/
    └── mavenJava/
        ├── pom-default.xml
        └── module.json
```

POM và `.module` không có cùng mục đích và không thay thế nhau. `pom { }` cấu hình Maven POM; component và các variant Gradle cung cấp thông tin cho Gradle Module Metadata. Nếu có dependency constraints, capabilities hoặc variant đặc thù, hãy kiểm tra cả hai đầu ra để tránh mất ngữ nghĩa khi consumer dùng Maven.

## 9. Tạo và kiểm tra đầu ra trước khi publish

Với publication tên `mavenJava`, các task quan trọng thường gồm:

| Task | Tác dụng |
| --- | --- |
| `sourcesJar` | Tạo source JAR |
| `javadoc` | Sinh tài liệu API |
| `javadocJar` | Đóng gói Javadoc |
| `generatePomFileForMavenJavaPublication` | Sinh POM |
| `generateMetadataFileForMavenJavaPublication` | Sinh Gradle Module Metadata |
| `publishMavenJavaPublicationToMavenLocal` | Publish publication vào Maven local |
| `publishToMavenLocal` | Task tổng hợp publish các publication vào Maven local |

Có thể chạy các task theo thứ tự:

```bash
./gradlew clean
./gradlew :library:sourcesJar :library:javadocJar
./gradlew :library:generatePomFileForMavenJavaPublication
./gradlew :library:generateMetadataFileForMavenJavaPublication
./gradlew :library:publishToMavenLocal
```

Nếu là root project, bỏ `:library:`. Task name có hậu tố theo tên publication; nếu đổi `mavenJava` thành `release`, task sẽ có tên tương ứng.

Sau khi chạy, kiểm tra các file:

```text
library/build/libs/payment-client-1.0.0.jar
library/build/libs/payment-client-1.0.0-sources.jar
library/build/libs/payment-client-1.0.0-javadoc.jar
library/build/publications/mavenJava/pom-default.xml
library/build/publications/mavenJava/module.json
```

Đường dẫn trên là ví dụ. Tên project, archive base name, publication và build directory có thể khác.

### Checklist kiểm tra POM

Mở `pom-default.xml` và kiểm tra:

- `groupId`, `artifactId`, `version` đúng GAV dự kiến.
- Có `name`, `description`, `url`.
- Có `licenses` đúng license áp dụng cho component.
- Có `developers` và `scm` với thông tin liên hệ/repository hợp lệ.
- Dependencies được sinh từ component có đúng scope và version.
- Không có repository URL nội bộ, credential hoặc thông tin riêng tư không dành cho consumer.
- Không có POM metadata trỏ tới website/repository không còn tồn tại.

Sonatype khuyến nghị không khai báo `<repositories>` và `<pluginRepositories>` trong POM phát hành công khai; dependency cần dùng nên có thể lấy từ Maven Central hoặc repository công khai phù hợp. Không yêu cầu consumer cấu hình kho nội bộ của nhà phát hành để tải dependency thông thường.

### Checklist kiểm tra sources/Javadoc

- Source JAR có source của đúng version đang phát hành.
- Javadoc JAR có tài liệu của đúng version đó.
- Hai JAR có classifier `sources` và `javadoc` đúng convention.
- Không chứa test source, secret, file build nội bộ hoặc binary không cần thiết.
- Javadoc có thể mở và điều hướng được; không chỉ là archive rỗng.
- Các file đã được gắn vào đúng `MavenPublication`.

Có thể kiểm tra nội dung archive bằng:

```bash
jar tf library/build/libs/payment-client-1.0.0-sources.jar
jar tf library/build/libs/payment-client-1.0.0-javadoc.jar
```

## 10. Publish local không phải publish Maven Central

`publishToMavenLocal` là bước kiểm thử hữu ích: Gradle cài publication vào Maven local, thường là `~/.m2/repository`. Một dự án consumer khác có thể đọc artifact này để xác nhận GAV, POM và classifier.

Tuy nhiên, publish local **không** chứng minh Central Portal đã nhận bundle, đã validation hoặc đã công khai artifact. Đây là hai đích khác nhau:

| Hoạt động | Mục đích | Kết quả |
| --- | --- | --- |
| `generatePomFileFor...` | Kiểm tra metadata | POM được tạo trong build directory |
| `publishToMavenLocal` | Kiểm tra publication cục bộ | Artifact xuất hiện trong Maven local |
| Central Portal publishing workflow | Upload và phát hành công khai | Deployment được validation/publish trên Central |

Tài liệu Sonatype hiện nêu chưa có Gradle plugin chính thức do Sonatype phát hành cho Central Publisher Portal. Sonatype liệt kê các community plugin và JReleaser như những lựa chọn tích hợp. Nếu dùng plugin cộng đồng, kiểm tra tài liệu, phiên bản, quyền bảo trì và cách plugin tạo bundle/signature trước khi đưa vào CI. Việc cấu hình POM và source/Javadoc JAR vẫn thuộc Gradle publication; uploader Portal là một phần riêng của quy trình release.

## 11. Multi-module project và nhiều publication

Trong multi-module build, mỗi module được publish có thể tạo POM và archive riêng. Đừng chỉ cấu hình root project rồi giả định tất cả subproject đều có metadata đúng.

Ví dụ một module thư viện:

```kotlin
// library/build.gradle.kts
plugins {
    id("java-library")
    id("maven-publish")
}

group = "io.example"
version = "1.0.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "payment-client"
            pom {
                name = "Payment Client"
                description = "JVM client for the Example payment API."
                url = "https://github.com/example/payment-client"
                // Thêm licenses, developers và scm theo thông tin thật.
            }
        }
    }
}
```

Nếu root project có convention plugin dùng chung, có thể chuẩn hóa block metadata, nhưng cần cho phép module ghi đè tên, mô tả, SCM hoặc license khi khác nhau. Kiểm tra POM của từng publication trước khi upload.

## 12. Lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| POM thiếu `name`, `description` hoặc `url` | Chưa cấu hình `pom { }` | Bổ sung metadata vào đúng publication |
| POM có GAV sai | `project.group`, `project.name`, `project.version` hoặc override publication sai | Kiểm tra identity trong `MavenPublication` và file POM được sinh |
| Không có `sourcesJar` | Chưa bật `withSourcesJar()` hoặc chưa dùng Java component phù hợp | Bật source variant và publish `components["java"]` |
| Không có `javadocJar` | Chưa bật `withJavadocJar()` hoặc Javadoc task lỗi | Bật Javadoc variant, sửa lỗi `javadoc`, kiểm tra output |
| JAR có trong build/libs nhưng không có trong publication | Publication không lấy đúng component hoặc không attach custom artifact | Dùng `from(components["java"])` hoặc attach artifact đúng cách |
| Hai file `-sources.jar` được publish | Vừa bật `withSourcesJar()` vừa tự attach source JAR trùng | Chỉ dùng một cách tạo/đính kèm |
| Javadoc JAR rỗng hoặc thiếu class | Javadoc task không tạo nội dung hoặc source set cấu hình sai | Kiểm tra `javadoc` output và source set |
| Source JAR chứa test code hoặc file nhạy cảm | Source set hoặc include pattern quá rộng | Giới hạn source archive vào source được phân phối |
| Consumer Maven đọc được POM nhưng Gradle variant sai | Chưa kiểm tra `.module` hoặc component metadata | Generate và rà soát cả POM lẫn Gradle Module Metadata |
| `publishToMavenLocal` thành công nhưng Central chưa có artifact | Nhầm local install với Portal publishing | Thực hiện Central Portal upload/publish qua công cụ được cấu hình riêng |
| Kotlin API không có tài liệu trong Javadoc JAR | Dùng Javadoc mặc định cho source Kotlin | Tạo tài liệu bằng công cụ Kotlin phù hợp rồi attach với classifier `javadoc` |

## 13. Bài tập tình huống có đáp án

**Tình huống A.** Một project có JAR chính và POM, nhưng Central validation báo thiếu `-sources.jar` và `-javadoc.jar`. Cần cấu hình Gradle như thế nào?

**Đáp án:** Áp dụng `java` hoặc `java-library`, bật `java { withSourcesJar(); withJavadocJar() }`, và tạo publication từ `components["java"]`. Sau đó kiểm tra hai task `sourcesJar`, `javadocJar` và các file archive có classifier đúng.

**Tình huống B.** Nhóm đã khai báo `pom { name = ...; description = ... }` nhưng vẫn thiếu source/Javadoc archive. Vì sao?

**Đáp án:** POM metadata chỉ mô tả component. Nó không tạo archive. Cần bật hai documentation variants trên Java component hoặc tạo/attach custom artifacts.

**Tình huống C.** Nhóm gọi `withSourcesJar()` và `withJavadocJar()` nhưng publication vẫn thiếu chúng. Điểm đầu tiên cần kiểm tra là gì?

**Đáp án:** Kiểm tra publication có `from(components["java"])` hay không. Hai phương thức đăng ký artifact trên Java component; nếu publication không lấy component đó, các variants có thể không được publish.

**Tình huống D.** Một reviewer thấy `publishToMavenLocal` thành công và kết luận thư viện đã sẵn sàng trên Maven Central. Kết luận này có đúng không?

**Đáp án:** Không. Task đó chỉ cài publication vào Maven local. Cần chạy quy trình upload/publish riêng qua Central Portal, kiểm tra bundle, chữ ký, checksum và trạng thái deployment.

**Tình huống E.** Dự án Kotlin/JVM có source Kotlin nhưng `javadocJar` không mô tả được API Kotlin. Nên làm gì?

**Đáp án:** Cấu hình công cụ sinh tài liệu phù hợp với Kotlin (ví dụ Dokka), tạo output Javadoc-compatible và attach vào publication với classifier `javadoc`. Không giả định task Javadoc mặc định hiểu đầy đủ declaration Kotlin.

## 14. Tài liệu tham khảo

- [Gradle User Manual — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): tạo MavenPublication, identity và tùy chỉnh POM.
- [Gradle User Manual — The Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `withSourcesJar()`, `withJavadocJar()` và các task archive.
- [Gradle DSL — MavenPublication](https://docs.gradle.org/current/dsl/org.gradle.api.publish.maven.MavenPublication.html): component, artifact và POM customization.
- [Gradle User Manual — Publishing Customization](https://docs.gradle.org/current/userguide/publishing_customization.html): điều chỉnh variants và artifacts.
- [Gradle User Manual — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): metadata variants được publish cùng POM.
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM metadata, source JAR và Javadoc JAR bắt buộc.
- [Sonatype — Publishing with Gradle](https://central.sonatype.org/publish/publish-portal-gradle/): trạng thái hỗ trợ Gradle và lựa chọn công cụ upload Portal.
- [Sonatype — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): rà soát artifact trước khi phát hành.

Một publication Gradle đạt yêu cầu khi POM mô tả đúng component, sources/Javadoc JAR chứa nội dung tương ứng với binary, và các file được gắn vào đúng `MavenPublication`. Hãy kiểm tra POM và archive đã sinh trước khi chuyển sang bước ký, tạo checksum và upload Central Portal.


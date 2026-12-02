# Xuất bản sources, Javadoc và siêu dữ liệu cần thiết

## 1. Mục tiêu và bối cảnh

Khi một thư viện Java được phân phối qua **Sonatype Nexus Repository**, tệp JAR chứa bytecode chỉ là một phần của gói mà người dùng cần. Developer thường muốn mở mã nguồn để gỡ lỗi, đọc Javadoc trong IDE, xem phiên bản cùng dependency và biết ai bảo trì thư viện. Với dự án dùng **Gradle**, các khả năng này được triển khai chủ yếu qua plugin <code>maven-publish</code>, thành phần <code>java</code>/<code>java-library</code> và cấu hình metadata trong <code>build.gradle.kts</code> hoặc <code>build.gradle</code>.

Bài học thuộc chương **Gradle** hướng dẫn xuất bản một Maven publication đầy đủ lên Nexus, gồm:

- **Binary JAR:** artifact chính chứa mã đã biên dịch.
- **Sources JAR:** mã nguồn tương ứng với binary để IDE hỗ trợ đọc và debug.
- **Javadoc JAR:** tài liệu API được sinh từ Javadoc của dự án.
- **Maven POM:** tọa độ artifact, dependency và các trường mô tả, giấy phép, người phát triển, SCM.
- **Gradle Module Metadata:** metadata bổ sung mô tả biến thể và dependency theo mô hình của Gradle khi tính năng này được bật.

Ví dụ xuyên suốt sử dụng thư viện nội bộ <code>com.example:catalog-client:1.3.0-SNAPSHOT</code>, được build bằng Gradle và xuất bản vào **Maven 2 hosted repository** của Nexus. Các địa chỉ, tọa độ và tên đội trong bài chỉ là ví dụ; cần thay bằng dữ liệu và quyền truy cập thật.

Sau bài này, người học có thể tạo cấu hình xuất bản, chạy các task, kiểm tra đúng classifier/metadata trên Nexus, xử lý lỗi thường gặp và đưa quy trình vào CI/CD mà không đưa mật khẩu vào Git.

## 2. Phân biệt các thành phần của một Maven publication

Maven coordinate thường được viết là <code>groupId:artifactId:version</code>. Với ví dụ:

~~~text
groupId:    com.example
artifactId: catalog-client
version:    1.3.0-SNAPSHOT
~~~

Một publication có thể cung cấp nhiều asset cùng thuộc một phiên bản logic:

| Asset | Vai trò | Ví dụ tên file khi xuất bản bản release <code>1.3.0</code> |
|---|---|---|
| Binary JAR | Chứa class/resource để ứng dụng sử dụng | <code>catalog-client-1.3.0.jar</code> |
| Sources JAR | Chứa mã nguồn liên quan binary | <code>catalog-client-1.3.0-sources.jar</code> |
| Javadoc JAR | Chứa HTML tài liệu API | <code>catalog-client-1.3.0-javadoc.jar</code> |
| POM | Mô tả GAV, packaging, dependency và thông tin dự án | <code>catalog-client-1.3.0.pom</code> |
| Gradle Module Metadata | Diễn giải variant/dependency cho consumer Gradle hỗ trợ | <code>catalog-client-1.3.0.module</code> |

**Classifier** phân biệt các artifact có cùng tọa độ chính, ví dụ <code>sources</code> và <code>javadoc</code>. Nó không phải tên phiên bản phụ. Nếu project là <code>1.3.0-SNAPSHOT</code>, bản được lưu trên Nexus có thể dùng tên timestamped snapshot thay cho chuỗi <code>-SNAPSHOT</code> trong một số file; cần đọc metadata thực thay vì tự ghép tên.

Mỗi thành phần giúp một nhóm consumer khác nhau:

1. **Máy chạy ứng dụng** thường chỉ cần binary JAR và các dependency runtime.
2. **IDE của developer** có thể tự tải sources/Javadoc để mở định nghĩa, xem bình luận API và debug vào code thư viện.
3. **Maven consumer** sử dụng POM để phân giải dependency và thông tin cơ bản; Maven không dựa vào file <code>.module</code> để chọn variant.
4. **Gradle consumer** có thể tận dụng Gradle Module Metadata khi được xuất bản và được client chấp nhận, giúp giữ thêm thông tin variant, dependency constraint hoặc capability mà Maven POM không mô tả trọn vẹn.

Xuất bản đủ các asset giúp một thư viện dễ tiêu thụ hơn, nhưng **không tự động bảo đảm source code, license hay dependency đều được phép công bố**. Trước khi đẩy sources/Javadoc lên Nexus, phải phân loại nội dung công khai/nội bộ theo chính sách tổ chức.

## 3. Maven publication đi qua Nexus như thế nào?

~~~mermaid
flowchart LR
    S["Mã nguồn + Gradle build script"] --> G["Gradle java-library, maven-publish"]
    G --> B["jar / sourcesJar / javadocJar"]
    G --> M["POM / Gradle Module Metadata"]
    B --> P["Gradle publication mavenJava"]
    M --> P
    P --> H["Nexus maven2 hosted"]
    H --> C["Maven / Gradle consumer"]
    H --> DB[("Database metadata")]
    H --> BS[("Blob store payload")]
~~~

**Nexus hosted** nhận artifact do tổ chức xuất bản; **proxy** dùng để lấy/cache thư viện từ Maven Central hoặc nguồn upstream; **group** cung cấp endpoint đọc hợp nhất. Một publication cần được đẩy đến **hosted**, trong khi consumer có thể đọc qua hosted hoặc group phù hợp. Không trỏ Gradle publish đến một repository group chỉ dành cho resolve dependency.

Nexus lưu metadata cùng các binary trong database và blob store của nó, nhưng Gradle là nơi tạo ra POM, sources/Javadoc archive và các thông tin bổ sung. Nexus không tự sinh Javadoc hay tự suy ra license chính xác cho thư viện.

## 4. Chuẩn bị dự án và Nexus

Trước khi cấu hình Gradle, xác nhận:

1. **Project là thư viện Java** có source code đúng cấu trúc Gradle, ví dụ <code>src/main/java</code> và có Gradle Wrapper đáng tin cậy.
2. **Gradle/JDK tương thích** với Java toolchain, plugins và môi trường CI hiện tại. Dùng wrapper của dự án thay vì phụ thuộc Gradle cài ngẫu nhiên trên runner.
3. **Nexus có hosted repository Maven 2**, ví dụ <code>maven-snapshots</code> (Version policy Snapshot) và <code>maven-releases</code> (Version policy Release).
4. **Tài khoản CI** được cấp quyền upload phù hợp trên đúng repository, chẳng hạn quyền add/edit khi cập nhật snapshot metadata; tài khoản tiêu thụ chỉ cần read.
5. **HTTPS/TLS và lưu trữ bền vững** đã được cấu hình; database, blob store và backup hoạt động theo chính sách vận hành.
6. **Giấy phép, SCM, thông tin nhóm bảo trì** đã được kiểm tra; không tự điền một license công khai chỉ để qua bước kiểm tra.

Trong thực tế, Nexus cho phép lưu nhiều package với cùng định dạng Maven. Việc xuất bản Javadoc/sources không nhất thiết là điều kiện kỹ thuật bắt buộc của mọi Nexus hosted. Tuy nhiên, chính sách phát hành của tổ chức hoặc một repository đích như Maven Central có thể đặt yêu cầu metadata/ký số riêng. Bài này tập trung vào **Nexus hosted**, đồng thời chỉ ra những thông tin cần chuẩn bị nếu sau này phân phối ra bên ngoài.

## 5. Cấu hình Kotlin DSL đầy đủ với maven-publish

Giả sử project dùng <code>build.gradle.kts</code>, nội dung dưới đây là một cấu hình tham khảo cho Gradle hiện đại có hỗ trợ Java plugin, <code>maven-publish</code> và API <code>withSourcesJar</code>/<code>withJavadocJar</code>.

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example"
version = "1.3.0-SNAPSHOT"

base {
    archivesName.set("catalog-client")
}

java {
    // Đăng ký task sourcesJar và gắn sources JAR vào Java component.
    withSourcesJar()

    // Đăng ký task javadocJar và gắn Javadoc JAR vào Java component.
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            // Lấy binary, sources, Javadoc và dependency metadata
            // từ Java component; tránh khai báo lại 2 artifact phụ.
            from(components["java"])

            artifactId = "catalog-client"

            pom {
                name.set("Catalog Client")
                description.set("Thư viện client giao tiếp với dịch vụ catalog.")
                url.set("https://git.example.internal/platform/catalog-client")

                licenses {
                    license {
                        // Ví dụ: chỉ dùng nếu đây thực sự là license của dự án.
                        name.set("The Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                    }
                }
                developers {
                    developer {
                        id.set("platform-team")
                        name.set("Platform Team")
                    }
                }
                scm {
                    url.set("https://git.example.internal/platform/catalog-client")
                    connection.set(
                        "scm:git:https://git.example.internal/platform/catalog-client.git"
                    )
                }
            }
        }
    }

    repositories {
        maven {
            name = "nexus"

            // Chọn hosted đúng loại version, dùng endpoint HTTPS thật.
            url = uri(
                if (project.version.toString().endsWith("-SNAPSHOT"))
                    "https://nexus.example.internal/repository/maven-snapshots/"
                else
                    "https://nexus.example.internal/repository/maven-releases/"
            )

            credentials {
                // CI cung cấp giá trị từ secret store.
                username = providers.environmentVariable("NEXUS_USERNAME").orNull
                password = providers.environmentVariable("NEXUS_PASSWORD").orNull
            }
        }
    }
}
~~~

**Các điểm trọng tâm:**

- Plugin <code>java-library</code> tạo Java component (thường là <code>components["java"]</code>) để Gradle công bố API/runtime dependency theo mô hình component.
- <code>maven-publish</code> cung cấp <code>publishing.publications</code>, <code>MavenPublication</code> và các task xuất bản.
- <code>withSourcesJar()</code> tạo/gắn artifact mang classifier <code>sources</code>; <code>withJavadocJar()</code> tạo/gắn artifact classifier <code>javadoc</code>.
- <code>from(components["java"])</code> là bước gắn **Java software component** vào publication. Nhờ đó, Gradle xuất bản binary cùng các artifact phụ đã đăng ký và metadata dependency tương ứng.
- <code>pom { ... }</code> bổ sung thông tin mô tả. Dòng license và SCM trong ví dụ phải được thay bằng thông tin thật đã được phê duyệt.
- URL được quyết định từ version: snapshot đến hosted snapshot, release đến hosted release.
- Credential đọc từ environment của CI. Không lưu password vào script Gradle đã commit.

**Không đồng thời dùng <code>withSourcesJar()</code> rồi thêm lại <code>artifact(tasks.sourcesJar)</code> vào cùng publication** khi Java component đã mang sources variant; làm vậy có thể tạo artifact trùng classifier hoặc lỗi publication. Nếu project không phải Java component tiêu chuẩn, cách gắn artifact sẽ khác và phải phân tích plugin đang dùng.

### Vì sao không chỉ publish một tệp JAR thủ công?

Ví dụ viết <code>artifact(tasks.jar)</code> mà bỏ <code>from(components["java"])</code> có thể đưa binary lên Nexus nhưng không chuyển đầy đủ metadata dependency/variant theo cấu hình Java component. Consumer có thể không biết thư viện cần dependency nào, hoặc metadata trở nên sai lệch so với build. Cần dùng mô hình component khi package được tạo bởi Java/Java Library plugin.

## 6. Phiên bản Groovy DSL tương đương

Nếu dự án dùng <code>build.gradle</code>, cú pháp tương ứng như sau:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example'
version = '1.3.0-SNAPSHOT'

base {
    archivesName = 'catalog-client'
}

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'catalog-client'

            pom {
                name = 'Catalog Client'
                description = 'Thư viện client giao tiếp với dịch vụ catalog.'
                url = 'https://git.example.internal/platform/catalog-client'
                licenses {
                    license {
                        name = 'The Apache License, Version 2.0'
                        url = 'https://www.apache.org/licenses/LICENSE-2.0.txt'
                    }
                }
                developers {
                    developer {
                        id = 'platform-team'
                        name = 'Platform Team'
                    }
                }
                scm {
                    url = 'https://git.example.internal/platform/catalog-client'
                    connection = 'scm:git:https://git.example.internal/platform/catalog-client.git'
                }
            }
        }
    }
    repositories {
        maven {
            name = 'nexus'
            url = uri(project.version.toString().endsWith('-SNAPSHOT')
                ? 'https://nexus.example.internal/repository/maven-snapshots/'
                : 'https://nexus.example.internal/repository/maven-releases/')

            credentials {
                username = System.getenv('NEXUS_USERNAME')
                password = System.getenv('NEXUS_PASSWORD')
            }
        }
    }
}
~~~

Hai mẫu là **hai lựa chọn riêng**; chỉ dùng mẫu tương ứng với DSL của project. Khi dự án có cấu hình <code>publishing</code> sẵn, hãy hợp nhất cấu hình vào publication hiện tại để tránh vô tình tạo hai publication cùng coordinates.

## 7. Sources JAR và Javadoc JAR được tạo ra như thế nào?

Với Java plugin, Gradle cung cấp các task:

| Task | Tạo ra | Khi nào dùng |
|---|---|---|
| <code>jar</code> | Binary JAR chứa class/resource | Artifact chính mà consumer chạy hoặc biên dịch phụ thuộc |
| <code>sourcesJar</code> | JAR chứa mã nguồn từ source set chính | Cho IDE duyệt/đặt breakpoint, tra cứu API |
| <code>javadoc</code> | HTML Javadoc từ mã nguồn | Sinh nội dung tài liệu API |
| <code>javadocJar</code> | Archive đóng gói output của task <code>javadoc</code> | Cho IDE hoặc hệ thống tài liệu tải một gói |

Thực hiện trên máy phát triển hoặc CI:

~~~bash
./gradlew --no-daemon clean jar sourcesJar javadocJar
~~~

Với dự án mẫu có tên archive là <code>catalog-client</code>, sản phẩm release có dạng:

~~~text
build/libs/
  catalog-client-1.3.0.jar
  catalog-client-1.3.0-sources.jar
  catalog-client-1.3.0-javadoc.jar
~~~

Với phiên bản <code>1.3.0-SNAPSHOT</code>, tên file build cục bộ thường giữ hậu tố <code>-SNAPSHOT</code>. Khi upload lên Maven hosted, snapshot metadata/unique version có thể được xử lý thành tên timestamped khác. Không dựa vào tên file trên local để đoán chính xác tên server sẽ dùng.

### Xác minh nội dung archive

Có thể dùng công cụ đi kèm JDK:

~~~bash
jar tf build/libs/catalog-client-1.3.0-SNAPSHOT-sources.jar
jar tf build/libs/catalog-client-1.3.0-SNAPSHOT-javadoc.jar
~~~

Sources JAR nên chứa file nguồn phù hợp, chẳng hạn <code>com/example/catalog/Client.java</code>. Javadoc JAR thường chứa HTML, file chỉ mục và tài nguyên của Javadoc. Nếu archive trống, cần xem lại source set, task đầu vào và kết quả tạo Javadoc.

**Javadoc không tự viết tài liệu có chất lượng.** Nó tạo nội dung từ chữ ký API và comment được cung cấp. Nên kiểm tra mô tả public API, liên kết đến lớp khác, vấn đề encoding và lỗi khi resolve type.

### Khi task Javadoc thất bại

Các nguyên nhân thường gặp gồm JDK toolchain không tương thích, reference Javadoc sai, classpath thiếu hoặc lỗi cú pháp trong comment. Không bật bỏ qua lỗi toàn bộ một cách mặc định vì điều đó có thể khiến gói tài liệu thiếu hoặc sai. Trước tiên kiểm tra stderr, chạy lại riêng task <code>javadoc</code>, sửa code/comment hoặc công cụ tương ứng.

## 8. POM chứa những siêu dữ liệu gì?

Gradle sinh Maven POM khi publish. Ngoài <code>groupId</code>, <code>artifactId</code>, <code>version</code>, <code>packaging</code> và dependency lấy từ component, POM có thể mô tả:

| Trường POM | Tác dụng | Nguồn nên dùng |
|---|---|---|
| <code>name</code> | Tên hiển thị của thư viện | Tên dự án/phần mềm được duyệt |
| <code>description</code> | Chức năng và phạm vi | Mô tả ngắn, không chứa thông tin nhạy cảm |
| <code>url</code> | Trang dự án hoặc hướng dẫn sử dụng | URL có thật, truy cập được với đối tượng dự kiến |
| <code>licenses</code> | Điều khoản sử dụng bản phát hành | License thật được bộ phận phụ trách xác nhận |
| <code>developers</code> | Chủ sở hữu/bên bảo trì | Đội phụ trách hoặc liên hệ phù hợp |
| <code>scm</code> | Nguồn code và thông tin repository | Đúng URL/connection, phù hợp phân loại dữ liệu |
| <code>dependencies</code> | Những thư viện consumer cần resolve | Suy từ Java component/API/implementation và mapping Gradle |

**Không nhập URL Git nội bộ vào POM của gói public nếu đó là thông tin không được phép công bố.** Tương tự, việc gán license Apache-2.0 trong ví dụ không cho phép tự xác nhận một gói nội bộ có license đó.

### API dependency và implementation dependency

Plugin <code>java-library</code> phân biệt các dependency được công bố qua API với dependency chỉ dùng bên trong:

~~~kotlin
dependencies {
    api("org.example:public-api:1.2.0")
    implementation("org.example:internal-helper:3.0.0")
}
~~~

Đây là tọa độ **giả định**, chỉ để minh họa scope. Với Java component chuẩn, Gradle thường ánh xạ dependency <code>api</code> vào Maven compile scope và <code>implementation</code> vào runtime scope trong POM. Consumer Maven có thể phân giải dependency theo scope này; consumer Gradle có khả năng đọc thêm variant từ Gradle Module Metadata.

Một vấn đề hay gặp là viết thư viện có public method trả về kiểu từ một dependency nhưng lại khai báo dependency đó là <code>implementation</code>. Consumer sau khi tải POM có thể không có API type ở compile classpath. Cần xem thiết kế API và dùng <code>api</code> cho dependency xuất hiện trong public API, đồng thời kiểm tra POM sau khi được sinh.

## 9. Gradle Module Metadata khác Maven POM ở đâu?

Gradle Module Metadata thường được xuất bản với phần mở rộng <code>.module</code>, mô tả thông tin phong phú hơn POM về các **variant**, thuộc tính, dependency constraint hoặc capability của publication. Khi khai báo <code>from(components["java"])</code>, Gradle hiện đại có thể sinh metadata này và liên kết nó với POM.

| Tiêu chí | Maven POM | Gradle Module Metadata |
|---|---|---|
| Consumer chính | Maven và nhiều công cụ tương thích Maven repository | Gradle hỗ trợ metadata theo mô hình Gradle |
| Dependency | Tọa độ, scope và thông tin chuẩn Maven | Có thể biểu đạt variant và dependency constraint chi tiết hơn |
| Classifier sources/Javadoc | Asset bên cạnh POM trong Maven repository | Có thể mô tả những variant tài liệu gắn với Java component |
| Format | XML (<code>.pom</code>) | JSON (<code>.module</code>) |
| Dùng riêng để thay POM? | Không | Không nên giả định mọi consumer hiểu <code>.module</code> |

Vì muốn hỗ trợ cả Maven lẫn Gradle client, nhiều dự án **giữ cả POM và Gradle Module Metadata**. Trường hợp Nexus hoặc consumer có chính sách riêng đối với <code>.module</code>, cần kiểm tra khả năng phục vụ asset và cấu hình publication; không tùy tiện tắt metadata vì thấy một file lạ.

Khi có dependency constraint, variant đặc biệt hoặc plugin tạo nhiều feature variants, một POM Maven thông thường có thể không biểu đạt đủ thông tin mà Gradle sử dụng. Nếu tổ chức bắt buộc chỉ dùng POM, cần kiểm thử consumer Maven/Gradle và chấp nhận giới hạn của mô hình metadata đã chọn.

## 10. Kiểm tra metadata trước khi tải lên Nexus

Gradle tạo các task cho publication tên <code>mavenJava</code>:

~~~bash
./gradlew --no-daemon \
  generatePomFileForMavenJavaPublication \
  generateMetadataFileForMavenJavaPublication
~~~

Ở Gradle hiện đại, các file sinh có thể nằm tại:

~~~text
build/publications/mavenJava/
  pom-default.xml
  module.json
~~~

Vị trí đầu ra là đặc điểm của task/phiên bản Gradle; xác nhận bằng log hoặc mô tả task nếu cấu hình project thay đổi. <code>module.json</code> là file đầu ra **cục bộ** của task metadata, còn file được upload lên Maven repository thường có phần mở rộng <code>.module</code>.

Những điểm cần đọc trong <code>pom-default.xml</code>:

1. **GAV đúng:** groupId, artifactId, version trùng artifact intended.
2. **Dependency scopes hợp lý:** không thiếu dependency API hoặc vô tình công bố dependency không mong muốn.
3. **Metadata hợp lệ:** name, description, license, developers, SCM đúng chính sách.
4. **Không có secret:** token, mật khẩu, URL có credential hoặc thông tin nội bộ sai phạm vi.
5. **Thông tin phiên bản đủ truy vết:** kết quả sinh POM gắn với commit và CI run cụ thể.

Ở <code>module.json</code>, kiểm tra variant và dependency/constraint tương ứng. Việc generate thành công chứng minh Gradle tạo được metadata, **chưa chứng minh Nexus đã nhận hoặc consumer tải được**; vẫn phải kiểm tra qua endpoint thực tế.

## 11. Xuất bản local trước, rồi publish lên Nexus

### Bước 1 — Kiểm thử publication trong Maven local repository

Trước khi ghi lên Nexus thật, có thể chạy:

~~~bash
./gradlew --no-daemon clean test publishToMavenLocal
~~~

Tác vụ <code>publishToMavenLocal</code> xuất bản đến **Maven local repository**, thường ở <code>~/.m2/repository</code>. Đây là nơi khác với **Gradle dependency cache**. Local publish giúp xem artifact, sources, Javadoc, POM và metadata mà chưa cần cấp quyền ghi lên Nexus.

Ví dụ vị trí kết quả:

~~~text
~/.m2/repository/com/example/catalog-client/1.3.0-SNAPSHOT/
  catalog-client-1.3.0-SNAPSHOT.jar
  catalog-client-1.3.0-SNAPSHOT-sources.jar
  catalog-client-1.3.0-SNAPSHOT-javadoc.jar
  catalog-client-1.3.0-SNAPSHOT.pom
  catalog-client-1.3.0-SNAPSHOT.module   (nếu có)
~~~

Không dùng kết quả local để kết luận đã publish thành công lên server. Nó chỉ là một vòng kiểm tra artifact/metadata nhanh.

### Bước 2 — Xuất bản lên Nexus hosted

Đối với publication <code>mavenJava</code> và repository Gradle có <code>name = "nexus"</code>, task thường được tạo với tên:

~~~bash
# Chạy trên runner được cấp NEXUS_USERNAME/NEXUS_PASSWORD.
./gradlew --no-daemon clean test \
  publishMavenJavaPublicationToNexusRepository
~~~

Có thể chạy <code>./gradlew publish</code> nếu muốn xuất bản **tất cả publications đến tất cả repositories** đã khai báo. Trên CI, gọi **task cụ thể** giúp giảm rủi ro đẩy artifact đến đích không mong muốn nếu dự án cấu hình nhiều repository.

Lệnh <code>publish</code> hoặc task publish phụ thuộc vào các task cần để tạo artifact đã gắn vào publication; ví dụ sources/Javadoc JAR sẽ được tạo khi cần. Nhưng **Gradle không mặc nhiên buộc chạy toàn bộ kiểm thử chỉ vì gọi publish**. Do đó, pipeline nên chạy các task chất lượng bắt buộc trước publish, như <code>test</code>, phân tích tĩnh hoặc kiểm tra license.

### Bước 3 — Xem log và xác nhận remote artifact

Kiểm tra kết quả task, URL repository và log upload theo cấu hình hiện hành. Sau đó vào Nexus **Browse** hoặc **Search** của hosted repository, tìm tọa độ <code>com.example:catalog-client:1.3.0-SNAPSHOT</code>.

Với release <code>1.3.0</code>, kết quả điển hình trên Nexus:

~~~text
repository: maven-releases
path: com/example/catalog-client/1.3.0/

catalog-client-1.3.0.jar
catalog-client-1.3.0-sources.jar
catalog-client-1.3.0-javadoc.jar
catalog-client-1.3.0.pom
catalog-client-1.3.0.module  (nếu publication sinh metadata)
~~~

Đối với snapshot, <code>maven-metadata.xml</code> và unique timestamp/build number có thể khiến tên file thực tế khác đoạn ví dụ. Hãy dùng metadata server để xác định đúng asset. Không tuyên bố upload thành công chỉ vì Gradle log báo <code>BUILD SUCCESSFUL</code>; kiểm tra download bằng tài khoản có quyền đọc.

## 12. Xác minh nội dung JAR và metadata sau khi publish

Sau khi Nexus nhận một publication, quy trình nghiệm thu nên xác minh ít nhất:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| **Binary JAR** | Có thể tải và byte nội dung trùng artifact đã build |
| **Sources JAR** | Có classifier <code>sources</code>, tải được, chứa file nguồn mong đợi |
| **Javadoc JAR** | Có classifier <code>javadoc</code>, tải được, chứa HTML/tài liệu tương ứng |
| **POM** | GAV, dependency, description/license/SCM và scope đúng |
| **Module metadata** | Nếu được sinh, có thể tải file <code>.module</code>, variant/dependency hợp lệ |
| **Quyền truy cập** | Publisher được ghi đúng hosted; consumer được đọc; anonymous không có quyền vượt policy |
| **Truy vết** | Commit/CI run, version, repository và checksum/digest được lưu |

### Kiểm tra checksum tải xuống

Ví dụ khi đang có quyền đọc một **release** và sử dụng URL hợp lệ:

~~~bash
sha256sum build/libs/catalog-client-1.3.0.jar

curl --fail --location --show-error --silent \
  -o /tmp/catalog-client-1.3.0-from-nexus.jar \
  "https://nexus.example.internal/repository/maven-releases/com/example/catalog-client/1.3.0/catalog-client-1.3.0.jar"

sha256sum /tmp/catalog-client-1.3.0-from-nexus.jar
~~~

Lệnh <code>curl</code> trên dùng ví dụ endpoint có thể đọc được; nếu repository private, yêu cầu xác thực qua cơ chế được tổ chức hỗ trợ. Tránh thêm password trực tiếp vào URL hoặc log. Chỉ so checksum của **cùng loại artifact**; không so checksum của sources JAR với binary JAR.

Nếu cần so hai tệp trực tiếp:

~~~bash
cmp -s build/libs/catalog-client-1.3.0.jar \
  /tmp/catalog-client-1.3.0-from-nexus.jar
~~~

Exit code 0 thể hiện hai tệp giống byte. Nếu khác, kiểm tra build version, pipeline, asset thực đã tải và việc có ghi đè artifact cùng version hay không. **Metadata và checksum phải là bằng chứng được lấy từ cùng lần build**, đặc biệt đối với snapshot cập nhật liên tục.

### Kiểm tra bằng consumer Maven hoặc Gradle

Một Maven consumer đọc dependency theo POM; một Gradle consumer có thể tận dụng module metadata. Kiểm thử cả hai khi thư viện phục vụ nhiều nhóm:

~~~kotlin
// settings.gradle.kts hoặc build.gradle.kts của consumer (theo cấu trúc dự án)
repositories {
    maven {
        url = uri("https://nexus.example.internal/repository/maven-public/")
    }
}

dependencies {
    implementation("com.example:catalog-client:1.3.0")
}
~~~

Ví dụ trên là đoạn cấu hình consumer minh họa, cần đặt trong block hợp lệ của project. Nếu repository cần quyền đọc, cấu hình credentials an toàn tương ứng. Đừng để kết quả kiểm thử bị đánh lừa bởi Gradle cache cũ; có thể dùng runner/cache riêng hoặc làm sạch một cách có kiểm soát trong môi trường thử nghiệm.

## 13. Các trường hợp bổ sung: Kotlin, đa module, artifact tùy biến

### Dự án dùng Kotlin/JVM

Với plugin <code>org.jetbrains.kotlin.jvm</code>, hành vi tạo Java component và sources/Javadoc archive còn tùy plugin và phiên bản. **Không giả định Javadoc tự được sinh từ Kotlin source như JavaDoc từ Java code.** Dự án Kotlin thường cần Dokka hoặc công cụ tạo tài liệu phù hợp để sinh Javadoc-like HTML/JAR; phải kiểm tra plugin tương ứng và gắn artifact vào đúng publication.

Nếu dùng Gradle Kotlin/JVM kết hợp Java component, hãy xác nhận task <code>sourcesJar</code> có đưa đúng nguồn Kotlin và Java vào archive hay không. Trường hợp cần custom <code>Jar</code> task cho tài liệu, chỉ gắn một artifact có classifier <code>javadoc</code> vào publication.

### Dự án đa module

Một build gồm các module <code>:catalog-api</code>, <code>:catalog-client</code>, <code>:catalog-model</code> cần quyết định **module nào là thư viện publish**. Không vô tình publish root aggregator không có artifact mong muốn. Mỗi module được publish phải có GAV duy nhất và publication gắn đúng component.

Các cấu hình <code>group</code>, <code>version</code>, license, repository credentials có thể chia sẻ qua convention plugin hoặc cấu hình build logic của tổ chức. Tuy nhiên, kiểm tra output **từng module** trước khi đưa vào hosted; một số module có plugin hoặc biến thể khác nhau.

### Artifact phụ ngoài sources/Javadoc

Có thể bổ sung ký số, SBOM, checksum attestation hoặc các tài liệu phát hành theo chính sách tổ chức. Các file này không tự xuất hiện chỉ vì bật <code>maven-publish</code>. Chúng cần task/plugin phát sinh dữ liệu, cách gắn vào publication và quy định lưu/truy xuất rõ ràng.

Nếu dùng Gradle Signing Plugin, xác định khóa ký thật, chính sách quản lý secret và yêu cầu của repository đích. **Checksum chỉ chứng minh nội dung có giống giá trị tham chiếu; chữ ký/provenance giúp xác thực nguồn gốc theo chuỗi tin cậy.** Nexus nội bộ không mặc nhiên bắt buộc mọi artifact có chữ ký; điều kiện có thể khác với kho công khai.

## 14. Thực hành tích hợp CI/CD có kiểm soát

Một pipeline có thể thực hiện:

~~~mermaid
flowchart TD
    A["Checkout commit / Gradle Wrapper"] --> B["Build + test + quality checks"]
    B --> C["jar, sourcesJar, javadocJar"]
    C --> D["Generate POM + module metadata"]
    D --> E["Kiểm tra nội dung và policy"]
    E --> F["Publish đến Nexus maven2 hosted"]
    F --> G["Tải lại artifact + kiểm checksum"]
    G --> H["Ghi release record / kết quả CI"]
~~~

Ví dụ các stage ở mức lệnh (dùng Bash):

~~~bash
# Ghi commit để liên kết lần build với nguồn.
git rev-parse HEAD

# Chạy kiểm thử bắt buộc trước khi publish.
./gradlew --no-daemon clean test jar sourcesJar javadocJar

# Kiểm tra metadata đã sinh cho Maven publication.
./gradlew --no-daemon \
  generatePomFileForMavenJavaPublication \
  generateMetadataFileForMavenJavaPublication

# Chạy từ job đã được cấp credential bởi CI secret store.
./gradlew --no-daemon \
  publishMavenJavaPublicationToNexusRepository
~~~

Khi chạy thực tế, pipeline còn cần kiểm tra static analysis, vulnerability/license policy hoặc review tùy chính sách. Các lệnh trên minh họa đường publish, **không tự thể hiện kết quả quality gate**.

### Vì sao cần tách snapshot với release?

| Thuộc tính | Snapshot | Release |
|---|---|---|
| Version | <code>1.3.0-SNAPSHOT</code> | <code>1.3.0</code> |
| Hosted đích | <code>maven-snapshots</code> | <code>maven-releases</code> |
| Lưu giữ | Thường ngắn hạn, cleanup có điều kiện | Bảo vệ các bản đang phân phối/rollback |
| Tính bất biến | Metadata/version có thể thay đổi | Nên không cho ghi đè |
| Truy vết | Cần ghi timestamped artifact/CI run | Ghi GAV cùng checksum và phê duyệt |

Chính sách repository trên Nexus phải phản ánh khác biệt này. Với release, không cho redeploy tùy tiện; với snapshot, cho phép các bản build và metadata hợp lệ được cập nhật nhưng dùng cleanup để giới hạn tăng trưởng dung lượng. Mọi CI publisher dùng token riêng, với quyền nhỏ nhất cần thiết.

## 15. Xử lý sự cố khi publish sources, Javadoc và metadata

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra/khắc phục |
|---|---|---|
| Chỉ có binary JAR trên Nexus | Chưa gọi <code>withSourcesJar</code>/<code>withJavadocJar</code>, hoặc publication không dùng Java component | Xem <code>publishing.publications</code>, task output và artifact của publication |
| Sources JAR bị trống hoặc thiếu file | Source set được tùy chỉnh, dự án Kotlin/Java hỗn hợp, task lấy sai thư mục | Dùng <code>jar tf</code>, kiểm tra source set và plugin |
| Javadoc JAR không được tạo | Task <code>javadoc</code> lỗi, JDK không phù hợp, thiếu classpath | Chạy riêng Javadoc, xem log; sửa nguyên nhân trước khi publish |
| POM không có dependency đúng | Chỉ attach JAR thủ công, không dùng <code>from(components["java"])</code>; khai báo sai <code>api</code>/<code>implementation</code> | Mở <code>pom-default.xml</code>, so scopes và effective dependencies |
| POM có license/SCM sai | Metadata mẫu chưa được thay hoặc cấu hình convention plugin ghi đè | Xác nhận chủ sở hữu, thông tin thật và POM đã sinh |
| Gradle consumer báo variant không tương thích | Module metadata/variant hoặc Gradle attributes không tương thích | Xem <code>module.json</code>, variant và log resolution; kiểm tra plugin |
| Publication có lỗi trùng classifier | Sources/Javadoc được attach hai lần | Bỏ artifact gắn thủ công khi Java component đã mang chúng |
| Publish bị HTTP 401/403 | Thiếu credential/role add/edit hoặc sai endpoint | Xác nhận URL hosted, account CI, role Nexus và CI secrets |
| Publish bị HTTP 400/405/409 | Version/deployment policy, URL proxy/group, asset đã tồn tại | Kiểm tra release/snapshot version và cấu hình hosted |
| Tải JAR được nhưng thiếu <code>.module</code> | Metadata không được sinh, bị tắt hoặc endpoint không phục vụ asset | Xem task generate, kết quả upload và policy repository |
| Gradle hoặc Maven consumer vẫn dùng bản cũ | Cache và snapshot metadata cũ, group thiếu hosted | Kiểm tra group membership, snapshot update policy và request thật |
| Có component trên UI nhưng tải archive lỗi | Blob store/quyền đọc/metadata không nhất quán | Download thực, xem log Nexus, đối chiếu checksum và storage |

### Quy trình điều tra nên theo thứ tự

1. Xác nhận project đang chạy Gradle Wrapper, Java/JDK và plugin tương thích.
2. Xác định publication có tên đúng và dùng Java component.
3. Kiểm tra output **binary, sources, Javadoc** cùng POM/module metadata trên build agent.
4. Đọc chính xác repository URL, version policy và role CI trên Nexus.
5. Đối chiếu log Gradle với log repository theo timestamp/HTTP status.
6. Tải lại từng asset thật, so checksum, sau đó kiểm thử consumer Maven/Gradle.

Không khắc phục lỗi bằng cách cấp quyền admin cho CI, tắt xác thực, sửa trực tiếp file trong blob store hoặc xóa database. Những thao tác đó có thể phá hỏng khả năng kiểm toán, backup và việc triển khai lại artifact.

## 16. Tình huống thực hành: thư viện dùng chung cho nhiều đội

**Bối cảnh:** đội Platform cung cấp thư viện <code>com.example:catalog-client</code> cho ba nhóm Java/Gradle. IDE cần tải source khi debug; nhóm vận hành muốn tài liệu Javadoc; nhóm build cần resolve dependency tương thích qua Maven; đội DevOps muốn có bằng chứng phát hành.

**Bài tập:**

1. Chuẩn bị một project Java Library Gradle với cấu trúc <code>src/main/java</code> và <code>src/test/java</code>.
2. Cấu hình <code>java-library</code>, <code>maven-publish</code>, <code>withSourcesJar()</code>, <code>withJavadocJar()</code>.
3. Tạo publication <code>mavenJava</code> từ <code>components["java"]</code>; điền GAV và POM metadata được duyệt.
4. Build thử bản <code>1.3.0-SNAPSHOT</code> và kiểm tra nội dung cả ba JAR bằng <code>jar tf</code>.
5. Sinh POM và Gradle Module Metadata; đối chiếu dependency scope và thông tin license/SCM.
6. Publish vào Maven local repository, xác minh toàn bộ file như mong đợi.
7. Cấp credential Nexus qua môi trường CI; publish lên hosted snapshot đúng URL.
8. Dùng một Maven consumer và một Gradle consumer ở môi trường sạch để tải dependency, sources và Javadoc (nếu client hỗ trợ).
9. Thử bằng account chỉ đọc: download được nhưng publish bị từ chối; account anonymous không được đọc snapshot nội bộ nếu chính sách yêu cầu.
10. Ghi commit, CI run, GAV, tên file thực trên Nexus, checksum và kết quả kiểm tra.

**Tiêu chí hoàn thành:** Nexus có binary + sources + Javadoc + POM, module metadata nếu được sinh; byte tải lại giống bản build; consumer giải được dependency, sources/Javadoc thực sự có nội dung, và các quyền truy cập tuân thủ chính sách.

### Câu hỏi tự kiểm tra

1. Vì sao upload binary JAR mà không có POM/metadata có thể khiến consumer không phân giải dependency đúng?
2. <code>withSourcesJar()</code> và <code>withJavadocJar()</code> tạo hai artifact có classifier nào?
3. Vì sao nên dùng <code>from(components["java"])</code> thay cho việc chỉ gắn một JAR bằng <code>artifact(...)</code>?
4. POM và Gradle Module Metadata giống và khác nhau ở điểm nào?
5. Trong Gradle Java Library, <code>api</code> và <code>implementation</code> ảnh hưởng POM như thế nào?
6. Vì sao thông tin license/SCM phải được kiểm tra trước khi publish nguồn?
7. Vì sao task <code>publish</code> không thay thế toàn bộ quality gate của CI/CD?
8. Những tình huống nào khiến sources/Javadoc xuất hiện trong Maven local nhưng không tải được từ Nexus?

## 17. Checklist trước khi công bố publication

- [ ] Dự án dùng Gradle Wrapper, plugin và JDK tương thích.
- [ ] Có binary, sources và Javadoc JAR; kiểm tra nội dung thực của từng archive.
- [ ] Publication dùng Java component, tránh attach classifier trùng lặp.
- [ ] POM có GAV, dependency scope và metadata name/description/license/SCM đúng.
- [ ] Gradle Module Metadata được kiểm tra khi consumer cần variant/constraint.
- [ ] Đã thử <code>publishToMavenLocal</code> và kiểm tra các asset.
- [ ] Nexus đích là Maven 2 hosted với version/deployment policy đúng.
- [ ] CI credential được cấp qua secret store, quyền tối thiểu, HTTPS hợp lệ.
- [ ] Đã publish thành công và tải lại binary, sources, Javadoc, POM, module metadata tương ứng.
- [ ] Checksum khớp cùng lần build; commit, CI run và tọa độ artifact được ghi nhận.
- [ ] Snapshot có retention phù hợp; release được bảo vệ khỏi ghi đè ngoài quy trình.
- [ ] Đã kiểm thử với Maven hoặc Gradle consumer trong môi trường không dùng cache cũ.

Một publication đầy đủ giúp Nexus không chỉ lưu một tệp JAR mà còn cung cấp **mã nguồn, tài liệu API và metadata cần thiết** cho quá trình tiêu thụ thư viện. Khi kết hợp cấu hình Gradle đúng, hosted repository, kiểm tra artifact và quyền CI/CD tối thiểu, nhóm có thể phân phối thư viện nhất quán và truy vết mỗi bản build về đúng nguồn gốc.

## 18. Tài liệu chính thức nên tra cứu

1. [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): MavenPublication, cách sinh POM và task publish.
2. [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): Java component, api/implementation dependencies.
3. [Gradle — The Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): cấu trúc source set, JAR, Javadoc và các task Java.
4. [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): variant, thông tin bổ sung so với Maven POM.
5. [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): ký publication khi chính sách yêu cầu.
6. [Sonatype Nexus Repository — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): quản lý hosted/proxy/group Maven repository và các chính sách liên quan.

Khi triển khai dự án thật, đối chiếu Gradle version, plugin version, Java/Kotlin toolchain và Nexus version/edition đang chạy. Các ví dụ được viết để làm rõ nguyên tắc, không thay cho hướng dẫn phiên bản và chính sách phát hành của tổ chức.

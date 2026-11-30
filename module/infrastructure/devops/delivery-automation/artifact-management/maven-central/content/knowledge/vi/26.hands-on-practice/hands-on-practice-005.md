# Bài tập kiểm chứng: phát hiện metadata hoặc phụ thuộc xuất bản sai

Bài thực hành mô phỏng một thư viện JVM chuẩn bị phát hành lên Maven Central. Nhóm nhận được POM và cấu hình Gradle từ một dự án mẫu; cả hai đều có lỗi khiến producer build sai hoặc tạo metadata không đúng với hợp đồng mà consumer nhận. Nhiệm vụ là phát hiện lỗi, sửa metadata và dependency declaration, tạo lại publication, rồi chứng minh POM được sinh ra mô tả đúng thư viện.

Bài học thuộc chương **Thực hành** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**. Module giúp người học nắm quy trình sử dụng và xuất bản thư viện JVM lên Maven Central: định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact và kiểm chứng bản phát hành; đồng thời thực hành tích hợp Maven, Gradle và CI/CD để phân phối thư viện có nguồn gốc rõ ràng.

Bài tập dùng namespace giả định **com.acme.libs**, được coi là đã xác minh trong Central Publisher Portal. Đây là tình huống học tập; thay bằng namespace thực tế của tổ chức khi áp dụng. Không upload bản lỗi cố ý lên Maven Central. Hãy kiểm tra ở local repository hoặc thư mục staging trước, chỉ tạo deployment thật khi mọi cổng kiểm tra đã đạt và có phê duyệt phát hành.

## 1. Mục tiêu và tiêu chí hoàn thành

Sau bài thực hành, người học có thể:

- Đối chiếu GAV trong POM với namespace và Maven Repository Layout.
- Phát hiện POM thiếu metadata hoặc trỏ tới source tag không đúng.
- Phân biệt dependency dùng trong public API, implementation và test.
- Giải thích vì sao dependency scope sai làm consumer thiếu class hoặc nhận dependency không cần thiết.
- Kiểm tra POM Maven được sinh ra và POM do Gradle Maven Publish tạo ra.
- Tạo sources JAR, Javadoc JAR, chữ ký GPG/PGP và checksum.
- Dùng consumer project để kiểm tra compile classpath, runtime classpath và dependency graph.
- Chuẩn bị publication cho Central Publisher Portal và xác minh deployment sau khi publish.

Bài được xem là hoàn thành khi người học chỉ ra từng lỗi, đưa ra bằng chứng trước/sau, giải thích tác động đối với consumer và chứng minh bản publication đã sửa có GAV, metadata, dependency scopes và bộ file đúng.

## 2. Bối cảnh dự án

Một nhóm phát triển thư viện **Acme JSON Client**. Thư viện cung cấp API đọc JSON từ dịch vụ HTTP:

- Tọa độ dự kiến: **com.acme.libs:acme-json-client:1.4.0**.
- Namespace **com.acme.libs** đã được tổ chức xác minh.
- Git release tag dự kiến: **v1.4.0**.
- JDK tối thiểu: 17.
- Jackson **JsonNode** xuất hiện trong public API.
- Apache HttpClient 5 được dùng bên trong implementation để gửi HTTP request.
- JUnit 5 chỉ dùng trong test.

Cấu trúc source rút gọn:

~~~text
acme-json-client/
├── pom.xml
├── build.gradle.kts
├── settings.gradle.kts
└── src/
    ├── main/
    │   └── java/com/acme/client/
    │       ├── JsonClient.java
    │       └── DefaultJsonClient.java
    └── test/
        └── java/com/acme/client/
            └── JsonClientTest.java
~~~

Một phần API:

~~~java
package com.acme.client;

import com.fasterxml.jackson.databind.JsonNode;
import java.net.URI;
import java.io.IOException;

public interface JsonClient {
    JsonNode get(URI uri) throws IOException;
}
~~~

Implementation sử dụng Apache HttpClient bên trong:

~~~java
package com.acme.client;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.classic.methods.HttpGet;

import java.io.IOException;
import java.net.URI;

public final class DefaultJsonClient implements JsonClient {
    private final CloseableHttpClient httpClient = HttpClients.createDefault();
    private final ObjectMapper objectMapper = new ObjectMapper();

    @Override
    public JsonNode get(URI uri) throws IOException {
        HttpGet request = new HttpGet(uri);
        return httpClient.execute(request, response ->
            objectMapper.readTree(response.getEntity().getContent())
        );
    }
}
~~~

Điều cần suy ra từ source:

- **JsonNode** là kiểu xuất hiện trong chữ ký public method. Consumer cần Jackson trên compile classpath để biên dịch mã gọi API và xử lý kiểu trả về.
- **CloseableHttpClient** và **HttpGet** được dùng bên trong implementation. Consumer không cần các kiểu này để biên dịch với interface, nhưng thư viện cần HttpClient khi chạy.
- JUnit không được dùng trong source production; nó chỉ phục vụ test.

## 3. Hồ sơ lỗi được giao

Nhóm nhận được POM dưới đây từ một nhánh chuẩn bị release. Hãy đọc và đánh dấu lỗi trước khi xem phần đáp án.

### 3.1. POM có chủ ý sai

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.lib</groupId>
    <artifactId>acme-json-client</artifactId>
    <version>1.4.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.2</version>
            <scope>runtime</scope>
        </dependency>

        <dependency>
            <groupId>org.apache.httpcomponents.client5</groupId>
            <artifactId>httpclient5</artifactId>
            <version>5.4.1</version>
            <scope>test</scope>
        </dependency>

        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
        </dependency>
    </dependencies>
</project>
~~~

POM cũng không có các phần tử **name**, **description**, **url**, **licenses**, **developers** và **scm**. Tọa độ và dependency scopes không phản ánh đúng source code.

### 3.2. Cấu hình Gradle có chủ ý sai

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.libs"
version = "1.4.0"

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.2")
    testImplementation("org.apache.httpcomponents.client5:httpclient5:5.4.1")
    implementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "acme-json-client"
        }
    }
}
~~~

Gradle script này dùng đúng group và version, nhưng dependency configurations và POM metadata vẫn có vấn đề. Generated POM mới là dữ liệu consumer nhận được; không kết luận publication đúng chỉ vì build script nhìn có vẻ hợp lý.

### 3.3. Dấu hiệu từ consumer

Một ứng dụng thử nghiệm báo các hiện tượng:

| Dấu hiệu | Quan sát |
| --- | --- |
| Compile API | Consumer không resolve được kiểu **JsonNode** khi chỉ khai báo Acme JSON Client |
| Runtime | Khi chạy HTTP request, có thể gặp **NoClassDefFoundError** cho class của Apache HttpClient |
| Dependency graph | JUnit xuất hiện như dependency compile/runtime của thư viện |
| Portal validation | Có thể từ chối release vì tọa độ, POM metadata, sources/Javadoc hoặc chữ ký chưa đúng |
| SCM | POM không cho biết release tag bất biến tương ứng với source đã build |

Các dấu hiệu này là dữ liệu của bài tập. Hãy kiểm tra bằng lệnh và file generated thay vì chỉ dựa vào mô tả.

## 4. Nhiệm vụ 1 — Lập bảng lỗi và tác động

Trước khi sửa, lập bảng với bốn cột: vị trí, giá trị hiện tại, giá trị đúng và ảnh hưởng đến consumer hoặc quá trình publish.

Tối thiểu hãy tìm:

1. Sai **groupId** so với namespace đã xác minh.
2. Version release vẫn có hậu tố **-SNAPSHOT**.
3. POM thiếu các trường metadata bắt buộc.
4. SCM không có thông tin repository/tag release.
5. Jackson bị khai báo **runtime** dù kiểu **JsonNode** nằm trong public API.
6. HttpClient bị khai báo **test** dù source production import và sử dụng nó.
7. JUnit bị khai báo mặc định là **compile**.
8. Gradle dùng **implementation** cho Jackson public API.
9. Gradle dùng **testImplementation** cho HttpClient production.
10. Gradle dùng **implementation** cho JUnit.
11. Chưa chứng minh sources JAR, Javadoc JAR, signatures và checksums được tạo.
12. Chưa kiểm tra POM thực tế được đóng gói trong publication.

Không sửa file ngay. Trước tiên lưu lại kết quả chẩn đoán để có thể so sánh trước và sau.

## 5. Nhiệm vụ 2 — Chẩn đoán bằng Maven

Chạy trong thư mục dự án Maven:

~~~bash
./mvnw -B -ntp help:effective-pom -Dverbose
./mvnw -B -ntp dependency:tree -Dverbose
./mvnw -B -ntp dependency:analyze
./mvnw -B -ntp clean verify
~~~

Nếu **clean verify** thất bại do source không tìm thấy class Jackson hoặc HttpClient, ghi lại lỗi compile và đối chiếu scope trong POM. Các lệnh còn lại giúp quan sát model đã interpolate, dependency graph và dependency khai báo nhưng không dùng/được dùng nhưng chưa khai báo.

Có thể lọc riêng từng dependency:

~~~bash
./mvnw dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-databind
./mvnw dependency:tree -Dincludes=org.apache.httpcomponents.client5:httpclient5
./mvnw dependency:tree -Dincludes=org.junit.jupiter:junit-jupiter
~~~

Đọc kết quả theo các câu hỏi:

- Jackson có nằm trong compile classpath của project producer không?
- HttpClient có nằm trong compile classpath để biên dịch **DefaultJsonClient** không?
- JUnit có nằm trong dependency graph production không?
- **effective-pom** cho thấy groupId và version nào?
- POM có các metadata bắt buộc chưa?
- Build có tạo đúng release version hay vẫn dùng **-SNAPSHOT**?

**dependency:tree** cho biết graph mà Maven resolve. **dependency:analyze** có thể bỏ sót dependency dùng qua reflection, service loader hoặc annotation processing; không dùng riêng kết quả của goal này để tự động xóa dependency.

Tài liệu lệnh: [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html).

## 6. Nhiệm vụ 3 — Sửa POM Maven

Bản POM đúng cần phản ánh namespace, release version, source repository và dependencies thực tế. Ví dụ rút gọn:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.libs</groupId>
    <artifactId>acme-json-client</artifactId>
    <version>1.4.0</version>
    <packaging>jar</packaging>

    <name>Acme JSON Client</name>
    <description>HTTP client library for reading JSON services</description>
    <url>https://github.com/acme/acme-json-client</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>acme-maintainers</id>
            <name>Acme Maintainers</name>
            <organization>Acme</organization>
            <organizationUrl>https://github.com/acme</organizationUrl>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/acme/acme-json-client.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/acme/acme-json-client.git</developerConnection>
        <url>https://github.com/acme/acme-json-client/tree/v1.4.0</url>
        <tag>v1.4.0</tag>
    </scm>

    <properties>
        <jackson.version>2.18.2</jackson.version>
        <httpclient5.version>5.4.1</httpclient5.version>
        <junit.version>5.11.4</junit.version>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>${jackson.version}</version>
        </dependency>

        <dependency>
            <groupId>org.apache.httpcomponents.client5</groupId>
            <artifactId>httpclient5</artifactId>
            <version>${httpclient5.version}</version>
        </dependency>

        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

Trong ví dụ này:

- **groupId** được sửa thành namespace đã xác minh.
- Version **1.4.0** là release version, không còn **-SNAPSHOT**.
- License ví dụ là Apache-2.0; chỉ sử dụng nếu license thực tế của dự án đúng như vậy.
- SCM trỏ tới repository và tag **v1.4.0**; tag phải tồn tại và trỏ tới commit source được phát hành.
- Jackson và HttpClient ở scope mặc định **compile**, vì source production cần chúng để biên dịch.
- JUnit ở scope **test**, không bị công bố như dependency production.

Maven scope có ý nghĩa trực tiếp với consumer:

| Scope | Có trong compile classpath của producer? | Được truyền cho consumer? | Dùng trong tình huống |
| --- | --- | --- | --- |
| compile (mặc định) | Có | Có, trên compile và runtime graph theo quy tắc Maven | Dependency production cần để biên dịch |
| runtime | Không có trong main compile classpath; có trong runtime/test | Có trên runtime graph | Dependency chỉ cần lúc chạy, source producer không cần import để biên dịch |
| test | Có trong test compile/runtime | Không truyền như dependency production | JUnit, test framework và test utility |
| provided | Có trong compile/test | Không được truyền như dependency runtime thông thường | API do môi trường chạy cung cấp |

`optional=true` là cờ riêng của dependency, không phải một scope. Nó ngăn dependency được truyền tự động tới consumer; không bật cờ này cho HttpClient trong ví dụ vì thư viện cần dependency đó khi chạy.

Maven POM không có phân tách **api/implementation** giống Gradle Java Library. Với HttpClient, ví dụ này cần compile scope để producer biên dịch source; nếu dự án muốn dependency chỉ xuất hiện trong runtime graph của consumer, cần thiết kế publication/metadata phù hợp và kiểm thử kỹ POM cuối cùng. Không đổi sang **runtime** chỉ vì dependency không xuất hiện trong public method signature.

## 7. Nhiệm vụ 4 — Sửa cấu hình Gradle

Với Gradle **java-library**, phân loại dependency dựa trên API công khai và implementation:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

group = "com.acme.libs"
version = "1.4.0"

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.18.2")
    implementation("org.apache.httpcomponents.client5:httpclient5:5.4.1")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            groupId = "com.acme.libs"
            artifactId = "acme-json-client"
            version = "1.4.0"

            pom {
                name.set("Acme JSON Client")
                description.set("HTTP client library for reading JSON services")
                url.set("https://github.com/acme/acme-json-client")

                licenses {
                    license {
                        name.set("Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                    }
                }

                developers {
                    developer {
                        id.set("acme-maintainers")
                        name.set("Acme Maintainers")
                        organization.set("Acme")
                    }
                }

                scm {
                    connection.set("scm:git:https://github.com/acme/acme-json-client.git")
                    developerConnection.set("scm:git:ssh://git@github.com/acme/acme-json-client.git")
                    url.set("https://github.com/acme/acme-json-client/tree/v1.4.0")
                    tag.set("v1.4.0")
                }
            }
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
~~~

Giải thích:

- **api** đưa Jackson vào public API và POM compile scope.
- **implementation** giữ HttpClient trong implementation configuration; Gradle Maven Publish biểu diễn nó như runtime dependency trong POM.
- **testImplementation** giữ JUnit trong test graph; dependency này không xuất hiện trong POM production.
- **withSourcesJar()** và **withJavadocJar()** tạo hai classifier cần thiết.
- **signing** ký publication; khóa ký cần được cấu hình qua secret management của CI, không ghi private key vào repository.
- POM metadata mô tả đúng dự án. Thông tin license/SCM trong ví dụ phải khớp thực tế.

Gradle có thể publish Maven POM và Gradle Module Metadata. Kiểm tra cả hai khi consumer dùng Gradle; không chỉ kiểm tra file **pom-default.xml**.

Tài liệu: [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) và [Gradle — Managing Dependencies of JVM Projects](https://docs.gradle.org/current/userguide/dependency_management_for_java_projects.html).

## 8. Nhiệm vụ 5 — Kiểm tra publication Gradle đã sinh

Chạy:

~~~bash
./gradlew clean build
./gradlew generatePomFileForMavenJavaPublication
./gradlew publishToMavenLocal
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency junit-jupiter --configuration runtimeClasspath
~~~

Mở file:

~~~text
build/publications/mavenJava/pom-default.xml
~~~

POM mong đợi có dạng:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.18.2</version>
        <scope>compile</scope>
    </dependency>
    <dependency>
        <groupId>org.apache.httpcomponents.client5</groupId>
        <artifactId>httpclient5</artifactId>
        <version>5.4.1</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

JUnit không được xuất hiện trong dependencies của POM production. Nếu POM vẫn có JUnit, hãy xem cấu hình publication và component được publish. Nếu Jackson được sinh ở runtime scope, hãy xem lại plugin **java-library** và cấu hình **api**.

Kiểm tra thêm các file Gradle Module Metadata trong publication nếu có. Kết quả mong đợi là consumer Gradle thấy Jackson như API dependency, HttpClient như implementation/runtime dependency và JUnit không nằm trong runtime graph.

## 9. Nhiệm vụ 6 — Tạo sources, Javadoc, chữ ký và checksum

Với Maven, cần cấu hình plugin để attach sources và Javadoc JAR, đồng thời ký các file sẽ publish. Ví dụ cấu hình plugin (hãy pin phiên bản đã được dự án phê duyệt):

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-source-plugin</artifactId>
            <version>3.3.1</version>
            <executions>
                <execution>
                    <id>attach-sources</id>
                    <goals>
                        <goal>jar-no-fork</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.11.2</version>
            <executions>
                <execution>
                    <id>attach-javadocs</id>
                    <goals>
                        <goal>jar</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-gpg-plugin</artifactId>
            <version>3.2.7</version>
            <executions>
                <execution>
                    <id>sign-artifacts</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>sign</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

Các plugin trên là ví dụ cấu hình; kiểm tra compatibility của phiên bản Maven/JDK và cấu hình signing key trong môi trường của dự án.

Central yêu cầu cho mỗi artifact JAR chính có sources JAR và Javadoc JAR tương ứng; các file được publish phải có GPG/PGP signature **.asc** và checksum **.md5**, **.sha1**. **.sha256** và **.sha512** được hỗ trợ thêm. File **.asc** không cần checksum; file checksum không cần **.asc**.

Ví dụ inventory mong đợi cho một publication:

~~~text
acme-json-client-1.4.0.pom
acme-json-client-1.4.0.pom.asc
acme-json-client-1.4.0.pom.md5
acme-json-client-1.4.0.pom.sha1

acme-json-client-1.4.0.jar
acme-json-client-1.4.0.jar.asc
acme-json-client-1.4.0.jar.md5
acme-json-client-1.4.0.jar.sha1

acme-json-client-1.4.0-sources.jar
acme-json-client-1.4.0-sources.jar.asc
acme-json-client-1.4.0-sources.jar.md5
acme-json-client-1.4.0-sources.jar.sha1

acme-json-client-1.4.0-javadoc.jar
acme-json-client-1.4.0-javadoc.jar.asc
acme-json-client-1.4.0-javadoc.jar.md5
acme-json-client-1.4.0-javadoc.jar.sha1
~~~

Đừng tự tạo checksum hoặc signature giả để đủ tên file. Chúng phải được tạo từ đúng byte của artifact cuối cùng. Sau khi ký, không chỉnh sửa JAR/POM nữa; nếu nội dung thay đổi, phải tạo lại checksum và chữ ký.

Tài liệu yêu cầu: [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/).

## 10. Nhiệm vụ 7 — Kiểm tra bằng consumer project

Tạo một consumer Maven độc lập, không dùng source của producer. Dependency cần khai báo:

~~~xml
<dependency>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-json-client</artifactId>
    <version>1.4.0</version>
</dependency>
~~~

Nếu đã dùng **mvn install** hoặc Gradle **publishToMavenLocal**, consumer có thể resolve từ local Maven repository. Trong consumer, tạo một test hoặc class nhỏ sử dụng public API:

~~~java
import com.acme.client.JsonClient;
import com.fasterxml.jackson.databind.JsonNode;

public final class ConsumerCompileCheck {
    JsonNode read(JsonClient client, java.net.URI uri) throws java.io.IOException {
        return client.get(uri);
    }
}
~~~

Sau đó chạy:

~~~bash
./mvnw -B -ntp dependency:tree -Dverbose
./mvnw -B -ntp test
~~~

Kết quả cần đạt:

- Consumer compile được với **JsonClient** và **JsonNode**.
- Khi khởi tạo implementation và gọi HTTP, Apache HttpClient có mặt trên runtime classpath.
- JUnit không xuất hiện như dependency production của thư viện.
- POM được cài local có GAV **com.acme.libs:acme-json-client:1.4.0**.
- Dependency graph không chứa version khác với version đã dự kiến.

Nếu runtime báo **NoClassDefFoundError**, xem dependency tree và POM đã publish để tìm dependency bị đặt sai scope hoặc bị loại khỏi graph. Nếu compile không thấy **JsonNode**, kiểm tra Jackson có được công bố trong compile/API scope không.

Với consumer Gradle, dùng:

~~~kotlin
repositories {
    mavenLocal()
    mavenCentral()
}

dependencies {
    implementation("com.acme.libs:acme-json-client:1.4.0")
}
~~~

Kiểm tra:

~~~bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-databind --configuration compileClasspath
./gradlew dependencyInsight --dependency httpclient5 --configuration runtimeClasspath
~~~

Thử nghiệm consumer độc lập là bằng chứng quan trọng: producer build thành công chưa đủ chứng minh metadata được công bố đúng.

## 11. Nhiệm vụ 8 — Tạo bundle và kiểm tra trước Central Publisher Portal

Sau khi Maven hoặc Gradle publication local đúng, chạy preflight cho release:

1. Kiểm tra GAV và namespace đã xác minh.
2. Xác nhận release version không có **-SNAPSHOT**.
3. Xác nhận POM có name, description, URL, license, developers và SCM.
4. Xác nhận SCM tag trỏ tới commit đã review.
5. Xác nhận dependency scopes phản ánh public API và runtime implementation.
6. Xác nhận sources/Javadoc JAR tồn tại.
7. Xác minh từng **.asc** bằng public key fingerprint đã tin cậy.
8. Xác nhận checksum được tạo từ đúng file.
9. Kiểm tra danh sách file trong bundle và Maven Repository Layout.
10. Chạy consumer project với đúng GAV.

Có thể dùng GPG để xác minh chữ ký local:

~~~bash
gpg --verify acme-json-client-1.4.0.jar.asc acme-json-client-1.4.0.jar
gpg --verify acme-json-client-1.4.0.pom.asc acme-json-client-1.4.0.pom
~~~

Lệnh này cần public key tương ứng trong keyring. Kết quả signature hợp lệ chưa đủ nếu fingerprint chưa được đối chiếu với publisher qua nguồn tin cậy.

Với Maven, có thể dùng Central Publishing Maven Plugin để tạo bundle và upload sau khi preflight đạt. Cấu hình ví dụ:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <deploymentName>acme-json-client-1.4.0</deploymentName>
        <autoPublish>false</autoPublish>
        <waitUntil>validated</waitUntil>
    </configuration>
</plugin>
~~~

**central-publishing-maven-plugin** tạo checksum cho các file trong bundle nhưng không tự tạo tất cả prerequisite: dự án vẫn phải cung cấp POM metadata, sources/Javadoc và chữ ký GPG. Dùng **autoPublish=false** để deployment dừng ở trạng thái đã validation và chờ người phát hành review. Chỉ publish khi POM, GAV, file inventory và dependency metadata đã được xác nhận.

Token Portal phải nằm trong **settings.xml** được cấp qua secret store của CI, không commit vào repository. Không đưa token hoặc private key vào log.

## 12. Nhiệm vụ 9 — Thêm cổng kiểm tra vào CI/CD

Pipeline release nên có các bước có thể kiểm tra độc lập:

~~~mermaid
flowchart TD
    A["Checkout tag v1.4.0"] --> B["Kiểm tra GAV, version và SCM tag"]
    B --> C["Build và test"]
    C --> D["Kiểm tra dependency graph"]
    D --> E["Sinh POM, sources và Javadoc"]
    E --> F["Ký artifact và tạo checksum"]
    F --> G["Kiểm tra inventory và consumer test"]
    G --> H["Tạo bundle và upload Portal"]
    H --> I["Chờ VALIDATED"]
    I --> J["Review và phê duyệt"]
    J --> K["Publish"]
    K --> L["Xác nhận PUBLISHED và kiểm tra consumer"]
~~~

Ví dụ các lệnh kiểm tra trước upload:

~~~bash
./mvnw -B -ntp clean verify
./mvnw -B -ntp help:effective-pom -Dverbose
./mvnw -B -ntp dependency:tree -Dverbose
./mvnw -B -ntp dependency:analyze
~~~

Trong CI cần lưu lại:

- Commit SHA và Git tag.
- Java/Maven hoặc Java/Gradle version.
- POM đã sinh.
- Dependency tree.
- Danh sách file và checksum.
- Kết quả xác minh chữ ký.
- Consumer test report.
- Deployment ID và trạng thái Portal sau upload.

Không cho job upload chạy nếu compile, test, metadata check, dependency check hoặc signature verification thất bại. Tách quyền publish/token khỏi job pull request; chỉ job release từ tag được bảo vệ mới nhận credential.

## 13. Bảng đáp án tham khảo

| Lỗi | Bằng chứng | Cách sửa |
| --- | --- | --- |
| **groupId=com.acme.lib** | Namespace đã xác minh là **com.acme.libs** | Dùng groupId đúng namespace |
| **version=1.4.0-SNAPSHOT** | Đây là version phát triển | Dùng release version **1.4.0** |
| Thiếu name/description/url | POM không đủ thông tin nhận diện dự án | Bổ sung metadata chính xác |
| Thiếu licenses | Consumer không biết license được công bố | Khai báo license thật của dự án |
| Thiếu developers | POM thiếu thông tin maintainer | Khai báo developer/organization hoặc profile phù hợp |
| Thiếu SCM/tag | Không truy ngược được source release | Khai báo SCM và tag **v1.4.0** đúng commit |
| Jackson **runtime** trong Maven | Public method dùng JsonNode; producer compile cần Jackson | Chuyển sang compile mặc định |
| HttpClient **test** trong Maven | Source production import HttpClient | Chuyển sang compile mặc định cho cấu hình Maven này |
| JUnit không có scope | JUnit bị xem là compile dependency | Đặt scope **test** |
| Jackson **implementation** trong Gradle | Public API lộ JsonNode | Dùng **api** |
| HttpClient **testImplementation** trong Gradle | Implementation production cần HttpClient | Dùng **implementation** |
| JUnit **implementation** trong Gradle | Test framework bị publish như runtime dependency | Dùng **testImplementation** |
| Thiếu sources/Javadoc/signatures | File inventory không đáp ứng publishing requirements | Tạo hai JAR và ký từng file cần publish |
| Chưa kiểm tra generated POM | Build script không đảm bảo metadata cuối cùng đúng | Kiểm tra POM generated và thử consumer độc lập |

### Dependency scope sau khi sửa

| Dependency | Maven POM trong bài tập | Gradle configuration | Ý nghĩa với consumer |
| --- | --- | --- | --- |
| Jackson Databind | **compile** | **api** | Consumer compile được với JsonNode |
| Apache HttpClient 5 | **compile** trong ví dụ Maven | **implementation** | Consumer nhận dependency để runtime hoạt động; Gradle publication biểu diễn ở runtime scope |
| JUnit Jupiter | **test** | **testImplementation** | Chỉ phục vụ test, không được công bố như dependency production |

Khác biệt giữa Maven và Gradle ở ví dụ HttpClient là có chủ ý. Maven POM dùng compile scope vì source producer cần dependency để biên dịch và Maven không có scope **implementation** riêng. Gradle **java-library** có thể tách API và implementation; POM generated sẽ đưa implementation dependency sang runtime scope. Luôn kiểm tra POM generated mà consumer sẽ nhận.

## 14. Các lỗi thường gặp khi kiểm chứng

| Triệu chứng | Nguyên nhân có thể | Bước tiếp theo |
| --- | --- | --- |
| Producer compile lỗi không tìm thấy Jackson | Jackson bị khai báo runtime | Đưa vào compile/API phù hợp |
| Producer compile lỗi không tìm thấy HttpClient | HttpClient bị khai báo test | Đưa vào dependency production |
| Consumer compile lỗi không tìm thấy JsonNode | Jackson không được publish trong compile/API metadata | Kiểm tra POM và Gradle Module Metadata |
| Consumer runtime lỗi NoClassDefFoundError | Dependency implementation không được truyền tới runtime | Kiểm tra runtime scope và exclusions |
| JUnit xuất hiện trong consumer graph | Dependency test bị khai báo compile/implementation | Chuyển sang test scope/configuration |
| Central validation báo thiếu metadata | POM generated không có trường bắt buộc | Kiểm tra POM trong bundle, không chỉ source POM |
| Central validation báo thiếu sources/Javadoc | Chưa attach classifier JAR | Cấu hình source/Javadoc plugin hoặc Gradle Java tasks |
| Signature không hợp lệ | File bị thay sau khi ký hoặc sai key | Tạo lại artifact, ký lại và xác minh fingerprint |
| Consumer không resolve đúng version | GAV hoặc version trong POM/đường dẫn sai | So sánh POM, Maven layout và dependency declaration |
| Portal đã nhận bundle nhưng chưa publish | Deployment mới ở trạng thái VALIDATED | Review rồi publish theo quy trình release |

Nếu một version đã PUBLISHED nhưng phát hiện POM hoặc dependency metadata sai, không upload đè cùng GAV. Maven Central giữ component đã công khai ở trạng thái bất biến; phát hành version mới, cập nhật release notes và hướng dẫn consumer nâng cấp.

## 15. Kết quả cần nộp

Người học nộp một bộ bằng chứng gồm:

1. Bảng liệt kê các lỗi ban đầu và tác động.
2. POM đã sửa hoặc Gradle **build.gradle.kts** đã sửa.
3. Generated POM từ Maven/Gradle.
4. Kết quả **dependency:tree** hoặc Gradle dependency reports trước và sau.
5. Danh sách artifact gồm JAR, sources, Javadoc, POM, **.asc** và checksum.
6. Kết quả xác minh chữ ký.
7. Consumer test report chứng minh compile và runtime dependency đúng.
8. Release preflight checklist.
9. Deployment ID và state nếu đã được phê duyệt để thử publish; nếu chưa upload, ghi rõ đây là local validation.

Không nộp Portal token, private key, passphrase hoặc file secret.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao groupId phải khớp namespace đã xác minh?

**Đáp án:** groupId định danh namespace trong GAV. Nếu dùng group ngoài phạm vi quyền publish, publisher không có quyền công bố component dưới tọa độ đó và consumer cũng có thể nhận nhầm nguồn artifact.

**Câu 2.** Vì sao 1.4.0-SNAPSHOT không phù hợp cho release Maven Central?

**Đáp án:** -SNAPSHOT dành cho version đang phát triển. Release cần version cố định để consumer nhận cùng một nội dung artifact.

**Câu 3.** Nếu public API trả về JsonNode, Jackson nên nằm ở configuration nào của Gradle?

**Đáp án:** api, vì kiểu Jackson xuất hiện trong public API và consumer cần dependency trên compile classpath.

**Câu 4.** Vì sao HttpClient trong ví dụ Gradle là implementation, không phải testImplementation?

**Đáp án:** Production implementation sử dụng HttpClient khi chạy. testImplementation chỉ đưa dependency vào test, khiến consumer có thể thiếu class lúc runtime.

**Câu 5.** JUnit nên được khai báo thế nào để không xuất hiện trong POM production?

**Đáp án:** Dùng Maven scope test hoặc Gradle configuration testImplementation.

**Câu 6.** Vì sao phải kiểm tra generated POM sau khi sửa build script?

**Đáp án:** POM generated là metadata Maven consumer thực sự nhận. Cấu hình trong build script có thể được ánh xạ sang scope hoặc metadata khác với điều người viết dự đoán.

**Câu 7.** BUILD SUCCESS và publishToMavenLocal có chứng minh artifact đã sẵn sàng trên Maven Central không?

**Đáp án:** Không. Chúng chỉ xác nhận build/local publication. Cần kiểm tra POM, file inventory, chữ ký, checksum, namespace và consumer test; sau khi upload phải chờ Portal validation và trạng thái PUBLISHED.

**Câu 8.** Nếu đã publish version 1.4.0 nhưng dependency scope sai, có thể upload lại POM đúng với cùng GAV không?

**Đáp án:** Không. Component đã công khai là bất biến. Phát hành version mới đã sửa và cập nhật hướng dẫn nâng cấp.

---

## Tài liệu tham khảo chính thức

- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Publishing with the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Dependency Plugin Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html)
- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Gradle — Managing Dependencies of JVM Projects](https://docs.gradle.org/current/userguide/dependency_management_for_java_projects.html)
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — MavenPomScm API](https://docs.gradle.org/current/dsl/org.gradle.api.publish.maven.MavenPomScm.html)

Các tọa độ, repository, tag, domain, license và version dependency trong bài là dữ liệu minh họa. Trước khi áp dụng, thay bằng thông tin đã xác minh của dự án và kiểm tra tài liệu theo phiên bản Maven/Gradle đang dùng.

**Nguyên tắc áp dụng:** POM và dependency metadata là hợp đồng mà consumer sử dụng để biên dịch, chạy và nâng cấp thư viện. Hãy kiểm tra tọa độ, metadata, dependency scopes và generated publication bằng một consumer độc lập trước khi upload; chỉ phát hành khi toàn bộ bằng chứng khớp với binary dự kiến.


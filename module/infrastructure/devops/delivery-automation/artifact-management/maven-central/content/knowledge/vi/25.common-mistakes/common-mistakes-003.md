# Đăng JAR thực thi thay cho artifact thư viện có cấu trúc phù hợp

Một lỗi thiết kế thường gặp khi phát hành thư viện JVM là lấy JAR chạy được bằng `java -jar` làm artifact chính để consumer khai báo trong Maven hoặc Gradle. JAR thực thi thường được đóng gói để tự khởi chạy một ứng dụng: có điểm vào `Main-Class`, có thể nhúng toàn bộ dependency vào một uber JAR và có thể relocate package. Trong khi đó, artifact thư viện cần cung cấp API ổn định, metadata dependency chính xác và cấu trúc mà build tool của consumer có thể phân giải.

Hai loại JAR đều là file ZIP chứa class và resource, nhưng phục vụ hai hợp đồng sử dụng khác nhau. Nếu publish nhầm executable/fat JAR dưới tọa độ của thư viện, consumer có thể gặp class trùng, dependency bắc cầu không chính xác, xung đột phiên bản, khó kiểm tra license/CVE hoặc không thể dùng API theo cách dự kiến.

Bài học thuộc chương **Sai lầm thường gặp** của module quản lý artifact Maven Central. Module hướng dẫn quy trình sử dụng và xuất bản thư viện JVM lên Maven Central: định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact và kiểm chứng bản phát hành; đồng thời thực hành tích hợp Maven, Gradle và CI/CD để phân phối thư viện có nguồn gốc rõ ràng.

Sau bài học, bạn có thể:

- Phân biệt library JAR, executable JAR và uber/fat JAR.
- Thiết kế tọa độ GAV và module riêng cho API thư viện và ứng dụng CLI.
- Cấu hình Maven và Gradle để publish đúng component thư viện.
- Giữ dependency metadata trong POM/Gradle Module Metadata thay vì nhúng dependency vào JAR thư viện.
- Đóng gói executable distribution riêng mà không thay thế library artifact.
- Kiểm tra nội dung JAR, POM, sources/Javadoc và cách consumer resolve dependency.

## 1. Hiểu đúng ba loại artifact

| Loại | Mục đích | Đặc điểm thường gặp | Consumer sử dụng |
|---|---|---|---|
Library JAR | Cung cấp class/API để ứng dụng khác gọi | Chứa class và resource của thư viện; dependency được mô tả bằng POM hoặc Gradle metadata | Thêm dependency theo GAV vào Maven/Gradle |
Executable JAR | Chạy một ứng dụng JVM | Có thể có manifest `Main-Class`; có entry point và cấu hình chạy | Khởi chạy bằng `java -jar` hoặc script |
Uber/fat JAR | Đóng gói ứng dụng cùng dependency trong một file | Chứa class/resource của nhiều dependency, có thể relocate package và hợp nhất service descriptors | Chạy ứng dụng như một bundle; không mặc nhiên phù hợp làm library dependency |

JAR thực thi không bị Maven Central cấm. Một ứng dụng CLI hoặc công cụ dòng lệnh vẫn có thể được publish dưới tọa độ riêng. Sai lầm nằm ở việc dùng artifact đã được tối ưu cho chạy độc lập làm API thư viện chính mà consumer được hướng dẫn khai báo.

### Manifest không phải dependency metadata

Manifest của executable JAR có thể chứa:

```text
Manifest-Version: 1.0
Main-Class: com.acme.cli.Main
```

`Main-Class` cho JVM biết class nào là điểm bắt đầu khi chạy `java -jar`. Nó không khai báo dependency version, không thay thế POM và không giúp Maven/Gradle tải dependency bắc cầu.

Manifest `Class-Path` cũng không thay thế dependency metadata. Trường này tham chiếu các file theo đường dẫn tương đối hoặc URL theo quy tắc manifest; nó dễ phụ thuộc layout triển khai và không cung cấp version conflict resolution của Maven/Gradle.

Một JAR có thể đồng thời chứa API và main class, nhưng nếu artifact cần được dùng như thư viện, hãy thiết kế nội dung, dependency metadata và tài liệu consumer theo hợp đồng library. Khi có nhu cầu phân phối CLI riêng, tách module hoặc artifact để tránh làm consumer nhầm lẫn.

## 2. Vì sao publish nhầm executable/fat JAR gây lỗi?

### Nhúng dependency làm mất ranh giới quản lý phiên bản

Giả sử thư viện `date-utils` dùng `jackson-databind`. Một library JAR đúng cách chứa class của `date-utils`; POM khai báo Jackson là dependency. Khi consumer thêm GAV, Maven/Gradle tự resolve dependency theo graph.

Nếu publish uber JAR đã nhúng Jackson:

- Consumer có thể nhận Jackson nằm bên trong JAR mà dependency graph không thể quản lý như một dependency riêng.
- Nếu POM vẫn khai báo Jackson, consumer có thể đồng thời có class Jackson nhúng và class Jackson từ dependency graph.
- Nếu POM bỏ Jackson, consumer khó biết và kiểm tra thành phần bên trong JAR.
- Khi consumer cần nâng Jackson vì CVE hoặc tương thích, bản Jackson nhúng không thể được override bằng dependency constraint thông thường.

### Class trùng và xung đột runtime

Một ứng dụng có thể đã có phiên bản logging, JSON, HTTP hoặc Guava riêng. Khi thêm fat JAR chứa các class tương tự, classpath có thể gặp duplicate classes, thứ tự class loading khó dự đoán hoặc lỗi `NoSuchMethodError`/`LinkageError`.

Relocation của Shade Plugin giảm một số xung đột bằng cách đổi package trong bytecode. Nhưng nếu kiểu dữ liệu đã relocate xuất hiện trong public API, consumer sẽ phụ thuộc vào tên package riêng của bundle. API đó khó tương thích với thư viện gốc và làm lộ chi tiết triển khai ra hợp đồng công khai.

### Service loader và resource bị ghi đè

Các dependency có thể cung cấp file như:

```text
META-INF/services/*
META-INF/spring/*
META-INF/native-image/*
META-INF/LICENSE*
META-INF/NOTICE*
```

Khi gộp nhiều JAR, file trùng đường dẫn có thể ghi đè lẫn nhau nếu không dùng transformer/merge strategy phù hợp. Service provider có thể biến mất; framework không tìm thấy implementation; license hoặc notice có thể bị bỏ sót.

### Khó truy xuất nguồn gốc và đánh giá bảo mật

Khi dependency bị nhúng vào một file lớn, scanner và người vận hành khó biết chính xác thành phần nào được dùng, phiên bản nào có lỗ hổng và ai sở hữu cập nhật. Việc phát hành một fat JAR không tự động làm mất khả năng kiểm tra, nhưng làm dependency inventory và quy trình nâng cấp kém minh bạch hơn.

## 3. Thiết kế GAV và ranh giới module

Hãy tách thư viện dùng lại và chương trình thực thi thành các artifact có tọa độ rõ ràng:

```text
com.acme.platform:date-utils-core:1.2.0
com.acme.platform:date-utils-cli:1.2.0
```

| Artifact | Nội dung | Người dùng |
|---|---|---|
`date-utils-core` | API ngày giờ, logic và resource dùng lại | Ứng dụng JVM khác |
`date-utils-cli` | Entry point, command parser và tích hợp chạy chương trình; phụ thuộc core | Người dùng chạy công cụ |

Ví dụ cấu trúc Maven multi-module:

```text
date-utils/
├── pom.xml
├── date-utils-core/
│   ├── pom.xml
│   └── src/main/java/com/acme/date/
└── date-utils-cli/
    ├── pom.xml
    └── src/main/java/com/acme/cli/Main.java
```

Root POM có thể làm parent/aggregator cho build nội bộ. Module core tạo library JAR; module CLI tạo ứng dụng. Tách module giúp release, dependency graph, versioning và tài liệu sử dụng rõ ràng.

Nếu CLI chỉ là một cách gọi chức năng của thư viện, giữ business logic trong core và để CLI gọi API core. Không sao chép logic vào hai module.

### Khi nào cần một artifact duy nhất?

Nếu thư viện nhỏ có một API và một tiện ích main class dùng cho demo, có thể giữ một JAR nếu:

- Consumer vẫn dùng được API mà không phụ thuộc vào cấu hình chạy ứng dụng.
- Dependency metadata đầy đủ và không nhúng dependency ngoài ý muốn.
- Main class không buộc consumer phải mang theo CLI framework hoặc runtime resource không cần thiết.
- Tài liệu chỉ rõ mục đích và cách sử dụng artifact.

Khi executable distribution có dependency hoặc runtime setup riêng, tách artifact thường dễ bảo trì hơn.

## 4. Cấu hình Maven cho library JAR

Maven project có `packaging=jar` sẽ tạo JAR từ output của compile/package. Library module không cần `Main-Class` để consumer gọi API.

Ví dụ POM tối thiểu cho core library:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>date-utils-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Acme Date Utils Core</name>
    <description>Reusable date and time utilities for JVM applications.</description>
    <url>https://example.org/date-utils</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
            <distribution>repo</distribution>
        </license>
    </licenses>
    <developers>
        <developer>
            <id>acme-maintainers</id>
            <name>Acme Maintainers</name>
        </developer>
    </developers>
    <scm>
        <connection>scm:git:https://github.com/acme/date-utils.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/acme/date-utils.git</developerConnection>
        <url>https://github.com/acme/date-utils</url>
        <tag>v1.2.0</tag>
    </scm>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.2</version>
        </dependency>
    </dependencies>
</project>
```

Tọa độ và URL trong ví dụ chỉ để minh họa. Khi phát hành thật, dùng namespace đã xác minh và metadata đúng với dự án. POM là một phần của hợp đồng consumer: dependency phải khai báo rõ ràng, có version được quản lý và scope phù hợp.

### Sources và Javadoc

Library artifact nên cung cấp sources/Javadoc để consumer và công cụ IDE có thể đọc API. Với Maven, dùng các plugin tương ứng để attach hai JAR:

```xml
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
    </plugins>
</build>
```

Các version plugin cần được kiểm tra và pin theo toolchain của dự án. Trước publish, chạy Javadoc goal và xử lý lỗi doclint hoặc reference sai thay vì tắt kiểm tra hàng loạt mà không có lý do.

## 5. Đặt executable JAR vào module riêng

Module CLI phụ thuộc core:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>date-utils-core</artifactId>
        <version>1.2.0</version>
    </dependency>
    <dependency>
        <groupId>info.picocli</groupId>
        <artifactId>picocli</artifactId>
        <version>4.7.6</version>
    </dependency>
</dependencies>
```

Chỉ module CLI khai báo main class trong manifest:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <configuration>
        <archive>
            <manifest>
                <mainClass>com.acme.cli.Main</mainClass>
            </manifest>
        </archive>
    </configuration>
</plugin>
```

Kết quả có thể chạy bằng `java -jar date-utils-cli-1.2.0.jar` nếu dependency runtime được cung cấp theo cách chạy đã thiết kế. Manifest `Main-Class` một mình không đóng gói dependency vào JAR.

Nếu cần một file độc lập để người dùng tải và chạy, tạo distribution riêng (ví dụ ZIP chứa app JAR, dependency JAR và script launcher) hoặc một shaded classifier. Không thay file library JAR của `date-utils-core` bằng fat JAR.

### Nếu cần shaded executable

Maven Shade Plugin có thể tạo một artifact classifier riêng. Cấu hình `shadedArtifactAttached=true` và `shadedClassifierName=all` để giữ artifact chính và attach bản shaded:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>3.6.0</version>
    <executions>
        <execution>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
            <configuration>
                <shadedArtifactAttached>true</shadedArtifactAttached>
                <shadedClassifierName>all</shadedClassifierName>
                <transformers>
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                        <mainClass>com.acme.cli.Main</mainClass>
                    </transformer>
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                </transformers>
            </configuration>
        </execution>
    </executions>
</plugin>
```

Cấu hình này chỉ nên nằm trong module executable/distribution. Kiểm tra transformer cho service descriptor và các resource trùng đường dẫn; xử lý license/notice và package relocation theo yêu cầu pháp lý, runtime. Nếu shaded JAR chỉ dành để chạy, ghi rõ classifier và không hướng consumer khai báo nó như dependency library mặc định.

## 6. Cấu hình Gradle cho library

Với Gradle, dùng `java-library` để khai báo rõ dependency nào thuộc public API và dependency nào chỉ là chi tiết triển khai. Plugin này áp dụng Java plugin và cung cấp component `java` để publish.

Ví dụ `build.gradle.kts`:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.platform"
version = "1.2.0"

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    // Dùng api khi kiểu của dependency xuất hiện trong public API.
    api("com.google.guava:guava:33.3.1-jre")

    // Dùng implementation khi dependency chỉ phục vụ nội bộ.
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.2")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            pom {
                name.set("Acme Date Utils Core")
                description.set("Reusable date and time utilities for JVM applications.")
                url.set("https://example.org/date-utils")
                licenses {
                    license {
                        name.set("Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                        distribution.set("repo")
                    }
                }
                scm {
                    url.set("https://github.com/acme/date-utils")
                    connection.set("scm:git:https://github.com/acme/date-utils.git")
                    developerConnection.set("scm:git:ssh://git@github.com/acme/date-utils.git")
                }
            }
        }
    }
}
```

`from(components["java"])` publish Java library component cùng dependency metadata phù hợp. `withSourcesJar()` và `withJavadocJar()` tạo artifact classifier sources/javadoc. Khi publish Maven Central, tích hợp publication với Central publishing plugin/flow đã được dự án chọn và đáp ứng metadata, chữ ký cùng các yêu cầu artifact hiện hành.

### Chọn api hay implementation

| Configuration | Khi dùng |
|---|---|
`api` | Kiểu của dependency xuất hiện trong public method signature, superclass, interface hoặc API công khai mà consumer cần để compile |
`implementation` | Dependency chỉ được dùng bên trong implementation của thư viện |
`runtimeOnly` | Dependency chỉ cần ở runtime, không cần compile |
`compileOnly` | Dependency cần lúc compile nhưng không được đưa vào runtime dependency graph theo cách thông thường |

Khai báo quá nhiều dependency bằng `api` làm public dependency graph phình to. Dùng `implementation` cho dependency nội bộ giúp giảm coupling và cho phép thay implementation mà ít ảnh hưởng consumer.

## 7. Gradle Application plugin dành cho ứng dụng CLI

Module CLI có thể dùng `application`:

```kotlin
plugins {
    id("application")
}

dependencies {
    implementation(project(":date-utils-core"))
    implementation("info.picocli:picocli:4.7.6")
}

application {
    mainClass.set("com.acme.cli.Main")
}
```

Plugin Application cung cấp task `run`, `installDist`, `distZip` và `distTar` để tạo distribution có runtime dependency cùng script launcher. Đây là mô hình phù hợp cho ứng dụng CLI; module core vẫn publish Java library component riêng.

Nếu cần publish chính JAR CLI, đặt artifactId riêng như `date-utils-cli` và mô tả rõ nó là executable. Nếu cần distribution ZIP, phát hành qua kênh phân phối phù hợp và cung cấp checksum/provenance. Không dùng artifact CLI thay cho `date-utils-core` trong hướng dẫn dependency của consumer.

## 8. Consumer khai báo dependency đúng cách

### Maven consumer

Consumer chỉ khai báo library GAV:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>date-utils-core</artifactId>
        <version>1.2.0</version>
    </dependency>
</dependencies>
```

Maven đọc POM để resolve dependency của core library. Consumer không cần tải uber JAR hoặc thêm riêng các dependency đã được khai báo trong POM, trừ khi họ cần override version hoặc cấu hình khác theo chính sách dự án.

### Gradle consumer

```kotlin
dependencies {
    implementation("com.acme.platform:date-utils-core:1.2.0")
}
```

Gradle đọc metadata được publish (Gradle Module Metadata nếu có, hoặc POM) để resolve dependency graph. Nếu public API của thư viện dùng type từ dependency khác, hãy đảm bảo dependency đó được export đúng qua metadata.

### Chạy ứng dụng CLI

Người dùng CLI không nên được hướng dẫn thêm `date-utils-cli` vào `implementation` của ứng dụng như thể đó là API thư viện. Hướng dẫn cài đặt CLI có thể chỉ cách tải distribution, giải nén, cấu hình PATH hoặc chạy script launcher. Nếu CLI được cung cấp dưới dạng executable JAR kèm dependency, tài liệu phải nêu cách lấy dependency và cách chạy chính xác.

## 9. Kiểm tra artifact trước khi publish

Không chỉ kiểm tra build thành công. Hãy kiểm tra chính file được tạo và metadata consumer sẽ nhận.

### Kiểm tra nội dung JAR

```sh
jar tf date-utils-core/target/date-utils-core-1.2.0.jar
jar tf date-utils-cli/target/date-utils-cli-1.2.0.jar
unzip -p date-utils-cli/target/date-utils-cli-1.2.0.jar META-INF/MANIFEST.MF
```

Với core library, xác nhận:

- Có package/class API mong muốn.
- Không chứa class của dependency ngoài nếu không chủ đích.
- Không có CLI main class hoặc resource runtime không liên quan.
- Có license/notice cần thiết và resource mà API yêu cầu.

Với CLI, xác nhận manifest có đúng main class và dependency/distribution có thể chạy trên môi trường sạch.

### Kiểm tra POM và dependency graph

```sh
mvn -pl date-utils-core help:effective-pom
mvn -pl date-utils-core dependency:tree
```

Đối với Gradle:

```sh
./gradlew :date-utils-core:dependencies --configuration runtimeClasspath
./gradlew :date-utils-core:outgoingVariants
```

Kiểm tra version, scope, classifier và dependency không bị mất do nhầm giữa library và shaded artifact. Nếu publish Gradle Module Metadata cùng POM, thử consumer Maven và Gradle để phát hiện khác biệt metadata.

### Kiểm tra bundle Central

Một library JAR release thông thường cần có tối thiểu:

```text
date-utils-core-1.2.0.jar
date-utils-core-1.2.0.pom
date-utils-core-1.2.0-sources.jar
date-utils-core-1.2.0-javadoc.jar
```

Các file cần ký theo yêu cầu Maven Central và được đưa vào publishing bundle đúng cách. Executable artifact được publish riêng cũng cần metadata và các file bắt buộc tương ứng với loại component đó. Không lấy việc có thể chạy `java -jar` làm tiêu chí duy nhất để quyết định artifact đã sẵn sàng publish.

## 10. Kiểm thử bằng consumer sạch

Tạo một project consumer nhỏ, chỉ khai báo GAV của thư viện và repository phát hành. Không thêm trực tiếp JAR vào classpath, không dùng `mavenLocal()` làm nguồn duy nhất và không chép dependency thủ công vào thư mục dự án.

Kiểm tra:

1. Consumer resolve đúng GAV từ repository.
2. Consumer compile được khi gọi public API.
3. Runtime nhận được dependency bắc cầu theo POM/Gradle metadata.
4. Dependency graph không chứa hai bản class trùng do uber JAR và dependency riêng.
5. Sources/Javadoc được IDE tải đúng.
6. Ứng dụng không cần manifest `Main-Class` của library để gọi API.
7. CLI distribution, nếu có, chạy được theo tài liệu trên một môi trường sạch.

Một smoke test Maven:

```sh
mvn --batch-mode clean verify
mvn dependency:tree
```

Một smoke test Gradle:

```sh
./gradlew clean test
./gradlew dependencyInsight --dependency date-utils-core --configuration runtimeClasspath
```

Đối với release Central, tải lại POM/JAR sau khi publish, xác minh checksum/chữ ký và chạy lại consumer smoke test từ repository công khai.

## 11. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
Publish fat JAR dưới GAV của library | Nhúng dependency, class trùng, dependency graph sai | Publish thin library JAR; giữ fat JAR ở module/classifier riêng |
Chỉ có `Main-Class` mà không có POM dependency | `java -jar` có thể chạy trong môi trường build nhưng consumer Maven không resolve dependency | Khai báo dependencies trong POM/Gradle metadata |
Nhúng toàn bộ dependency vào core JAR | Consumer khó override version và audit thành phần | Dùng transitive dependency metadata; chỉ bundle cho application distribution |
Shade Plugin thay thế main artifact | Artifact chính không còn là library JAR mong muốn | Dùng classifier riêng hoặc tách module executable |
Publish CLI và library cùng artifactId/version nhưng classifier không rõ | Consumer chọn nhầm artifact | Dùng artifactId riêng hoặc ghi rõ classifier và usage contract |
Dùng manifest `Class-Path` thay POM | Đường dẫn phụ thuộc môi trường, Maven/Gradle không quản lý dependency | Khai báo dependency trong metadata |
Gradle dùng `implementation` cho type lộ trong API | Consumer có thể không compile được khi dùng API đó | Chuyển dependency công khai sang `api` |
Gradle dùng `api` cho mọi dependency | Public dependency graph lớn và coupling cao | Chỉ dùng `api` cho type thực sự lộ trong public API |
Không publish sources/Javadoc | Consumer khó debug và đọc API | Attach sources/Javadoc theo yêu cầu Central |
Không kiểm tra resource khi shading | Service loader, license hoặc framework metadata bị mất | Dùng transformer/merge strategy và kiểm tra nội dung archive |
Không thử consumer bên ngoài | Build nội bộ thành công nhưng GAV/POM không dùng được | Tạo consumer sạch chỉ resolve từ repository |

## 12. Checklist thiết kế và phát hành

### Thiết kế artifact

- [ ] Xác định rõ artifact là library, CLI application hay distribution.
- [ ] Library có GAV riêng, packaging/type phù hợp và API ổn định.
- [ ] CLI/application có artifactId/module riêng khi cần.
- [ ] Không nhúng dependency vào library JAR nếu không có lý do kỹ thuật rõ ràng.
- [ ] Manifest chỉ chứa thông tin cần thiết; `Main-Class` nằm ở executable module.

### Build và metadata

- [ ] POM/Gradle metadata khai báo đúng dependency và version.
- [ ] Scope Maven hoặc configuration Gradle phản ánh public API/runtime.
- [ ] Có sources/Javadoc artifact theo yêu cầu.
- [ ] Metadata name, description, URL, license, developers và SCM đầy đủ.
- [ ] Shaded artifact dùng classifier riêng hoặc GAV riêng.
- [ ] Service descriptors, license và notice được xử lý khi đóng gói.

### Publish và consumer verification

- [ ] Bundle chỉ chứa artifact dự kiến.
- [ ] Artifact và POM được ký, checksum theo quy trình Central.
- [ ] Kiểm tra JAR bằng `jar tf` và manifest.
- [ ] Kiểm tra dependency graph bằng Maven/Gradle.
- [ ] Consumer sạch resolve đúng GAV và compile/runtime thành công.
- [ ] Tải lại artifact sau publish, xác minh chữ ký/checksum và lưu release evidence.

## 13. Bài tập tự kiểm tra

**Bài 1.** Một JAR có `Main-Class` trong manifest có tự động trở thành artifact không phù hợp để publish lên Maven Central không?

**Đáp án:** Không. Maven Central có thể lưu executable artifact. Vấn đề là dùng executable/fat JAR làm library dependency mà không có hợp đồng API và dependency metadata phù hợp. Nếu có cả nhu cầu CLI và library, nên tách artifact hoặc mô tả rõ cách sử dụng.

**Bài 2.** Thư viện nhúng Jackson vào fat JAR nhưng POM vẫn khai báo Jackson. Consumer có thể gặp vấn đề gì?

**Đáp án:** Có thể có hai bộ class Jackson: một bộ nhúng trong fat JAR và một bộ được Maven/Gradle resolve riêng. Điều này có thể gây class shadowing, xung đột phiên bản hoặc hành vi khó dự đoán.

**Bài 3.** Vì sao `Main-Class` không thay thế được POM?

**Đáp án:** Main-Class chỉ xác định entry point cho `java -jar`. POM/Gradle metadata mô tả tọa độ, dependency và cách build tool resolve graph cho consumer.

**Bài 4.** Trong Gradle, dependency xuất hiện trong public method signature nên dùng `api` hay `implementation`?

**Đáp án:** Dùng `api` để dependency được biểu diễn trong public compile contract của library. Nếu dependency chỉ dùng bên trong implementation, dùng `implementation`.

**Bài 5.** Shade Plugin đang thay thế JAR chính của module core. Cách sửa phù hợp là gì?

**Đáp án:** Không shade trong module core. Tách module executable hoặc attach shaded JAR bằng classifier riêng như `all`, giữ thin library JAR làm artifact chính.

**Bài 6.** Build library thành công trong reactor có chứng minh consumer bên ngoài dùng được không?

**Đáp án:** Chưa. Cần thử project consumer sạch chỉ khai báo GAV, resolve từ repository, compile/runtime, kiểm tra dependency tree và sources/Javadoc.

## 14. Quy trình vận hành đề xuất

1. **Xác định người dùng.** Artifact được gọi như API trong ứng dụng khác hay được tải về để chạy như CLI?
2. **Chia module.** Tách core library khỏi executable/application nếu có dependency và runtime setup riêng.
3. **Chốt GAV.** Đặt artifactId phản ánh đúng vai trò, dùng namespace đã xác minh.
4. **Build library mỏng.** Đóng gói class/resource của module; khai báo dependency trong POM/Gradle metadata.
5. **Build executable riêng.** Thêm main class, launcher hoặc shaded classifier cho nhu cầu chạy độc lập.
6. **Kiểm tra nội dung.** Đọc JAR, manifest, POM, sources/Javadoc và dependency graph.
7. **Kiểm thử consumer.** Resolve từ repository sạch, compile API và chạy smoke test.
8. **Chuẩn bị Central bundle.** Đảm bảo metadata, chữ ký, checksum và artifact inventory đúng.
9. **Publish và hậu kiểm.** Tải lại GAV từ Central, xác minh file và thử consumer công khai.
10. **Tài liệu hóa cách dùng.** Hướng dẫn dependency cho library và cách cài/chạy cho CLI thành hai luồng rõ ràng.

## Tài liệu tham khảo

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Maven JAR Plugin](https://maven.apache.org/plugins/maven-jar-plugin/)
- [Apache Maven — Maven Shade Plugin](https://maven.apache.org/plugins/maven-shade-plugin/)
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — The Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Sonatype — Maven Central Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Publishing with the Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)

Artifact library cần tối ưu cho việc được resolve và tích hợp vào dependency graph; executable cần tối ưu cho việc chạy và phân phối. Tách rõ hai hợp đồng, giữ dependency metadata trong POM/Gradle publication và kiểm thử bằng một consumer sạch trước khi publish sẽ giúp thư viện dễ dùng, dễ nâng cấp và có nguồn gốc rõ ràng.

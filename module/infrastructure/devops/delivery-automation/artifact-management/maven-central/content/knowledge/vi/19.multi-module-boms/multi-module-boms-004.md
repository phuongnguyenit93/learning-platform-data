# Xuất bản BOM để phối hợp phiên bản của một nhóm thư viện

Khi một tổ chức phát hành nhiều thư viện JVM có liên quan, consumer thường phải tự chọn phiên bản cho từng thư viện. Nếu các module được phát triển và kiểm thử cùng nhau nhưng consumer lại ghép các version không tương thích, lỗi có thể xuất hiện ở runtime hoặc trong quá trình biên dịch. **Bill of Materials (BOM)** giải quyết vấn đề này bằng cách công bố một danh sách phiên bản được khuyến nghị cho cả nhóm artifact.

BOM Maven là một artifact có `packaging=pom`. Nội dung chính nằm trong `dependencyManagement`: BOM quản lý version và một số thuộc tính dependency để consumer có thể khai báo thư viện mà không phải lặp lại version. BOM không chứa bytecode và không tự thêm các thư viện vào classpath. Consumer phải khai báo dependency thực tế và import BOM để nhận các version đã quản lý.

Bài học thuộc chương **Đa mô-đun và BOM** trong module quản lý artifact Maven Central. Module giúp người học nắm quy trình sử dụng và xuất bản thư viện JVM: định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact, kiểm chứng release và tích hợp Maven, Gradle cùng CI/CD.

Sau bài học, bạn có thể:

- Giải thích BOM quản lý phiên bản của một nhóm thư viện như thế nào.
- Thiết kế BOM POM-only cho một dự án multi-module.
- Phân biệt BOM, parent POM và aggregator POM.
- Import BOM bằng Maven và tiêu thụ platform bằng Gradle.
- Xuất bản BOM lên Maven Central cùng các module thư viện.
- Kiểm tra POM, dependency management, chữ ký và tính tương thích của release.

## 1. Vấn đề BOM giải quyết

Giả sử một nhóm phát hành ba thư viện:

| Artifact | Chức năng | Version tương thích đã kiểm thử |
|---|---|---|
`acme-core` | API và kiểu dữ liệu nền tảng | `2.4.0` |
`acme-json` | Chuyển đổi JSON, phụ thuộc core | `2.4.0` |
`acme-http` | HTTP client tích hợp với core và JSON | `2.4.0` |

Nếu consumer tự chọn version, cấu hình có thể trở thành:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-core</artifactId>
        <version>2.4.0</version>
    </dependency>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-json</artifactId>
        <version>2.3.1</version>
    </dependency>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-http</artifactId>
        <version>2.2.0</version>
    </dependency>
</dependencies>
```

Tổ hợp này có thể chưa từng được nhóm thư viện kiểm thử. Consumer phải biết version nào tương thích và tự cập nhật ở nhiều nơi.

BOM gom thông tin version vào một artifact:

```text
com.acme.platform:acme-platform-bom:2.4.0
  ├── acme-core:2.4.0
  ├── acme-json:2.4.0
  └── acme-http:2.4.0
```

Consumer chỉ chọn version BOM một lần. Khi nhóm phát hành BOM mới, consumer có thể nâng version BOM để nhận bộ version đã được dự án phối hợp và kiểm thử.

## 2. BOM quản lý dependency, không tự thêm dependency

Maven có hai vùng cấu hình thường bị nhầm:

| Vùng | Ý nghĩa |
|---|---|
`<dependencies>` | Khai báo dependency mà chính project cần; dependency có thể được truyền tới consumer theo scope |
`<dependencyManagement>` | Quản lý version và thuộc tính dependency khi dependency đó được khai báo ở project hiện tại hoặc consumer |

Một BOM đặt các dependency vào `dependencyManagement`. Ví dụ:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>acme-core</artifactId>
            <version>2.4.0</version>
        </dependency>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>acme-json</artifactId>
            <version>2.4.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Đoạn trên chỉ định nghĩa cách quản lý version. Nó không đưa `acme-core` hoặc `acme-json` vào classpath. Consumer vẫn phải khai báo:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-core</artifactId>
    </dependency>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-json</artifactId>
    </dependency>
</dependencies>
```

Vì version đã được BOM quản lý, consumer không cần lặp lại `<version>`. Nếu consumer không khai báo một dependency nào đó, BOM không tự thêm dependency đó vào project.

## 3. Thiết kế tọa độ và cấu trúc multi-module

BOM là artifact độc lập, có GAV riêng. Ví dụ:

```text
groupId:    com.acme.platform
artifactId: acme-platform-bom
version:    2.4.0
packaging:  pom
```

Một dự án multi-module có thể tổ chức như sau:

```text
acme-platform/
├── pom.xml                 # Parent/aggregator cho build nội bộ
├── acme-platform-bom/
│   └── pom.xml             # BOM được publish
├── acme-core/
│   └── pom.xml             # Thư viện JAR
├── acme-json/
│   └── pom.xml             # Thư viện JAR
└── acme-http/
    └── pom.xml             # Thư viện JAR
```

Root POM có thể vừa làm parent để các module kế thừa cấu hình build, vừa làm aggregator để Maven Reactor điều phối các module:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.platform</groupId>
    <artifactId>acme-platform-parent</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>acme-platform-bom</module>
        <module>acme-core</module>
        <module>acme-json</module>
        <module>acme-http</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
</project>
```

Các module con có thể kế thừa root parent. BOM vẫn là một POM riêng với GAV công khai riêng. Không nên đồng nhất root parent/aggregator với BOM: parent phục vụ kế thừa và build; aggregator phục vụ điều phối reactor; BOM phục vụ consumer quản lý dependency version.

### Lưu ý khi import BOM trong cùng reactor

Không để một module trong reactor import BOM được định nghĩa ở một submodule khác của chính reactor đó như thể BOM đã được publish. Maven cần resolve POM import khi xây dựng effective model, trước khi có thể cài đặt artifact submodule; điều này có thể tạo vòng phụ thuộc hoặc khiến build không resolve được BOM.

Trong nội bộ multi-module, có thể quản lý version qua parent POM hoặc khai báo constraints trực tiếp trong build logic. BOM là giao diện dependency management được phát hành cho consumer bên ngoài. Khi cần kiểm thử BOM, build/install BOM riêng trước hoặc dùng quy trình test consumer sau khi artifact đã có trong repository phù hợp.

### Parent POM của BOM phải resolve được từ bên ngoài

Nếu file BOM kế thừa root parent bằng phần tử `<parent>`, POM consumer tải từ Maven Central vẫn giữ tham chiếu tới parent đó. Consumer phải có khả năng tải parent theo GAV được khai báo. Vì vậy, hãy publish parent POM vào repository mà consumer truy cập được, hoặc tạo POM phát hành độc lập/đã flatten theo quy trình build của dự án. Một parent chỉ tồn tại trong workspace hoặc repository nội bộ sẽ khiến consumer bên ngoài không dựng được effective model của BOM.

## 4. Tạo BOM POM để xuất bản

Một BOM cần có `packaging=pom` và khai báo các tọa độ/version mà nó quản lý. Ví dụ:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>acme-platform-bom</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <name>Acme Platform BOM</name>
    <description>Coordinated dependency versions for Acme Platform libraries.</description>
    <url>https://example.org/acme-platform</url>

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
            <name>Acme Platform Maintainers</name>
            <url>https://example.org/engineering</url>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/acme/acme-platform.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/acme/acme-platform.git</developerConnection>
        <url>https://github.com/acme/acme-platform</url>
        <tag>v2.4.0</tag>
    </scm>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>acme-core</artifactId>
                <version>2.4.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>acme-json</artifactId>
                <version>2.4.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>acme-http</artifactId>
                <version>2.4.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

Domain, repository, organization và tọa độ trong ví dụ là dữ liệu minh họa. Khi phát hành thật, thay bằng namespace đã xác minh và thông tin dự án do tổ chức kiểm soát.

### BOM có thể quản lý nhiều loại thuộc tính dependency

Ngoài version, mục dependency trong `dependencyManagement` có thể quản lý scope, type, classifier, exclusions và các thuộc tính dependency phù hợp khác. Tuy nhiên, BOM chủ yếu được dùng để phối hợp version; không nên đưa cấu hình quá đặc thù khiến consumer khó hiểu hoặc khó override.

Không đưa `pluginManagement` vào BOM với kỳ vọng Maven consumer sẽ nhận được cấu hình plugin. Dependency management không quản lý dependency của Maven plugins. Nếu cần chia sẻ version plugin, compiler settings hoặc build lifecycle, hãy dùng parent POM hoặc một cơ chế quản lý build riêng.

## 5. Import BOM khác với kế thừa parent POM

Maven chỉ cho một project kế thừa trực tiếp từ một parent POM, nhưng có thể import nhiều BOM trong `dependencyManagement`. Hai cơ chế có mục đích khác nhau:

| Đặc điểm | Parent POM | BOM |
|---|---|---|
Cách tham chiếu | Phần tử `<parent>` ở cấp project | Dependency có `type=pom` và `scope=import` trong `dependencyManagement` |
Số lượng | Một parent trực tiếp | Có thể import nhiều BOM |
Chia sẻ | Properties, build/plugin configuration, dependency management và metadata kế thừa | Dependency management |
Mục đích chính | Chuẩn hóa cấu hình project/build | Phối hợp version của thư viện |
Consumer | Kế thừa mô hình project | Import các version được quản lý mà không kế thừa build |

Consumer import BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>acme-platform-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Sau đó khai báo các thư viện:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-core</artifactId>
    </dependency>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-json</artifactId>
    </dependency>
</dependencies>
```

Không đặt dependency import BOM trong `<dependencies>` thông thường. Scope `import` chỉ hợp lệ với dependency kiểu POM trong vùng `dependencyManagement`.

### Quy tắc khi nhiều BOM cùng quản lý một dependency

Một consumer có thể import BOM của nền tảng và BOM của framework bên thứ ba. Nếu hai BOM quản lý cùng một tọa độ dependency, thứ tự import có ý nghĩa: trong các BOM được import, khai báo từ BOM xuất hiện trước được chọn khi không có khai báo quản lý trực tiếp ở POM consumer. Dependency management được khai báo trực tiếp trong POM consumer có thể ghi đè version được import.

Ví dụ:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>acme-platform-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.4.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Nếu cả hai BOM đều quản lý cùng một thư viện, hãy xác định rõ bên nào sở hữu version. Tốt nhất tránh overlap ngoài ý muốn, ghi rõ chính sách tương thích và kiểm tra effective POM. Đừng dựa vào thứ tự ngầm nếu nhóm không kiểm thử nó.

## 6. Import BOM bên thứ ba vào BOM của mình

Một BOM có thể mở rộng bộ version từ BOM khác. Ví dụ, nền tảng Acme có thể import Jackson BOM rồi bổ sung các module của chính mình:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.18.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>acme-core</artifactId>
            <version>2.4.0</version>
        </dependency>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>acme-json</artifactId>
            <version>2.4.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Consumer import Acme BOM sẽ nhận cả các version được quản lý từ Jackson BOM và các version của thư viện Acme. Điều này giúp consumer có một điểm nhập chung.

Chỉ import BOM bên thứ ba khi nhóm đã kiểm tra tính tương thích và chấp nhận chính sách version của nó. Theo dõi release của BOM upstream; khi cập nhật version, chạy kiểm thử tích hợp cho toàn bộ nhóm thư viện. Không dùng version range hoặc version động trong BOM phát hành vì kết quả có thể thay đổi mà không có release mới.

## 7. Phiên bản BOM và chiến lược tương thích

BOM có version riêng, thường được phát hành cùng nhịp với các module nhưng không bắt buộc phải có version trùng từng module. Ví dụ:

| BOM version | acme-core | acme-json | acme-http |
|---|---|---|---|
`2.4.0` | `2.4.0` | `2.4.0` | `2.4.0` |
`2.4.1` | `2.4.1` | `2.4.1` | `2.4.1` |
`2.5.0` | `2.5.0` | `2.5.0` | `2.5.0` |

Một dự án khác có thể có version độc lập cho từng module, ví dụ BOM `2026.2` quản lý core `3.1.0`, JSON `2.8.4` và HTTP `4.0.2`. Khi đó cần ghi rõ mapping trong release notes.

Một chính sách versioning tham khảo:

- **Patch:** sửa lỗi hoặc cập nhật patch dependency mà không làm thay đổi hợp đồng tương thích của nhóm.
- **Minor:** thêm module được quản lý hoặc nâng dependency theo cách tương thích đã kiểm thử.
- **Major:** thay đổi có thể phá vỡ tương thích, loại bỏ module hoặc thay đổi baseline của cả nhóm.

Đây là chính sách dự án, không phải quy tắc bắt buộc của Maven. Điều quan trọng là mỗi BOM version phải trỏ tới một tập version cụ thể, đã kiểm thử và có thể tái lập.

Không sửa nội dung BOM sau khi version đã publish. Maven Central coi release đã công khai là bất biến. Khi cần điều chỉnh version được quản lý, phát hành BOM version mới và cập nhật release notes.

## 8. Xuất bản BOM lên Maven Central

BOM là POM-only artifact:

- Artifact chính là file `acme-platform-bom-2.4.0.pom`.
- Không tạo JAR bytecode cho BOM.
- Sonatype yêu cầu sources/Javadoc JAR cho component có packaging khác `pom`; BOM packaging `pom` không cần các JAR đó.
- POM vẫn phải có metadata bắt buộc như name, description, URL, license và các thông tin dự án cần thiết.
- POM artifact phải được ký theo yêu cầu ký của Maven Central; kiểm tra chữ ký và checksum của file cuối cùng.

### Maven Central Publishing Plugin

Với Maven build, BOM có thể được deploy qua Central Publishing Maven Plugin cùng các module thư viện:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>PLUGIN_VERSION_APPROVED_BY_PROJECT</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
                <autoPublish>false</autoPublish>
            </configuration>
        </plugin>
    </plugins>
</build>
```

`PLUGIN_VERSION_APPROVED_BY_PROJECT` là placeholder; thay bằng version plugin đã được dự án pin và kiểm tra. Credential Central Portal đặt trong Maven `settings.xml` với server ID `central`; dùng user token của Portal qua secret store, không commit token vào source.

Với BOM-only module, cấu hình ký GPG phải ký POM phát hành. Nếu cùng reactor có các module JAR, từng module JAR vẫn phải đáp ứng yêu cầu sources/Javadoc và ký các artifact cần thiết. Central Publishing Plugin có thể gom nhiều component của reactor thành một bundle; sau upload cần kiểm tra toàn bộ component trong deployment và hoàn tất validation/publish trên Portal.

Đảm bảo mọi module mà BOM quản lý đều có mặt trong cùng release set hoặc đã được publish ở version tương ứng trước khi công bố BOM. Một BOM có thể hợp lệ về XML nhưng consumer vẫn không resolve được thư viện nếu artifact được liệt kê chưa tồn tại trên repository. Khi phát hành nhiều module cùng lúc, kiểm tra deployment có đủ BOM và tất cả component được BOM quản lý trước khi publish.

Không nhầm việc build BOM thành công với việc BOM đã công khai. Sau khi Portal báo publication thành công, tải POM từ Central và xác minh GAV, dependencyManagement, chữ ký và checksum.

## 9. Xuất bản BOM bằng Gradle Java Platform

Gradle có plugin lõi `java-platform` để biểu diễn một tập dependency constraints. Platform không chứa source hoặc bytecode; khi publish bằng `maven-publish`, Gradle tạo Maven BOM với `dependencyManagement` tương ứng.

Không áp dụng `java` hoặc `java-library` cùng project với `java-platform`. Một project là platform quản lý dependency hoặc là component tạo binary; hãy tách module BOM khỏi module thư viện.

### Tạo platform cho các module nội bộ

Trong `platform-bom/build.gradle.kts`:

```kotlin
plugins {
    id("java-platform")
    id("maven-publish")
}

group = "com.acme.platform"
version = "2.4.0"

dependencies {
    constraints {
        api(project(":acme-core"))
        api(project(":acme-json"))
        api(project(":acme-http"))
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenBom") {
            from(components["javaPlatform"])

            pom {
                name.set("Acme Platform BOM")
                description.set("Coordinated dependency versions for Acme Platform libraries.")
                url.set("https://example.org/acme-platform")
            }
        }
    }
}
```

Project notation trong constraints được chuyển thành tọa độ group:name:version trong metadata được publish. Các module phải có group/version nhất quán hoặc được cấu hình đúng tại từng project.

### Import BOM bên thứ ba trong Gradle platform

Nếu platform cần kế thừa constraints từ BOM khác, bật `allowDependencies()` rồi thêm platform dependency:

```kotlin
javaPlatform {
    allowDependencies()
}

dependencies {
    api(platform("com.fasterxml.jackson:jackson-bom:2.18.2"))

    constraints {
        api("com.acme.platform:acme-core:2.4.0")
        api("com.acme.platform:acme-json:2.4.0")
    }
}
```

Mặc định Java Platform khuyến khích dùng constraints thay vì dependencies. Constraint chỉ có tác dụng nếu dependency được thêm vào dependency graph; nó không tự thêm module vào graph. Chỉ bật `allowDependencies()` khi thực sự cần import platform/BOM khác hoặc thêm dependency vào platform.

### Publish platform thành Maven BOM

Publication dùng component `javaPlatform`:

```kotlin
publishing {
    publications {
        create<MavenPublication>("mavenBom") {
            from(components["javaPlatform"])
        }
    }
}
```

Để publish lên Maven Central, tích hợp publication này với một công cụ Central Portal hỗ trợ Gradle đã được dự án lựa chọn. Generic `maven-publish` tạo publication Maven và có thể publish tới repository Maven tương thích; nó không tự thay thế Central Publisher API cho release cố định. Sau khi tạo bundle, kiểm tra POM được sinh có đầy đủ `dependencyManagement`, metadata và version trước khi upload.

## 10. Consumer sử dụng BOM bằng Gradle

Gradle consumer khai báo platform dependency:

```kotlin
dependencies {
    implementation(platform("com.acme.platform:acme-platform-bom:2.4.0"))

    implementation("com.acme.platform:acme-core")
    implementation("com.acme.platform:acme-json")
}
```

`platform(...)` nhập các constraints và cho phép Gradle phối hợp version theo quy tắc resolution thông thường. Nếu muốn ép mọi consumer dùng chính xác các version trong platform, Gradle có `enforcedPlatform(...)`, nhưng cơ chế này mạnh hơn và có thể áp đặt version lên dependency bắc cầu; chỉ dùng khi chính sách nền tảng yêu cầu rõ.

Gradle platform và Maven BOM có semantics gần nhau nhưng không hoàn toàn đồng nhất. Gradle Module Metadata có thể biểu diễn constraints, variant và cấu hình phong phú hơn POM. Nếu publish cả `.module` và POM, kiểm tra cả hai định dạng và thử consumer Maven lẫn Gradle.

## 11. Kiểm tra BOM trước khi phát hành

### Kiểm tra effective POM với Maven

Với consumer thử nghiệm đã import BOM:

```sh
mvn help:effective-pom
mvn dependency:tree -Dverbose
```

Kiểm tra:

- Import BOM đúng GAV và version.
- Dependency được quản lý có version như dự kiến.
- Dependency khai báo không có version vẫn được resolve.
- Dependency ngoài BOM không bị quản lý ngoài ý muốn.
- Xung đột giữa BOM được import đã được xử lý có chủ đích.

### Kiểm tra Gradle platform

Trong build Gradle:

```sh
./gradlew :platform-bom:generatePomFileForMavenBomPublication
./gradlew :platform-bom:publishToMavenLocal
./gradlew dependencyInsight --dependency acme-core --configuration runtimeClasspath
```

Tên task phụ thuộc tên publication và project path. Mở POM sinh ra để kiểm tra `dependencyManagement`; sau đó dùng một consumer thử nghiệm để xác nhận Gradle chọn version dự kiến.

### Kiểm tra bundle phát hành

Với BOM trên Maven Central, inventory tối thiểu cần có:

```text
acme-platform-bom-2.4.0.pom
acme-platform-bom-2.4.0.pom.asc
```

Checksum có thể được plugin hoặc repository tạo theo quy trình. BOM packaging `pom` không cần JAR, sources JAR hoặc Javadoc JAR. Nếu bundle gồm cả thư viện JAR, các module đó vẫn cần artifact và file đi kèm theo yêu cầu của Central.

Sau khi upload, kiểm tra validation, publish và tải lại POM từ Central. Xác minh chữ ký bằng public key đã được xác thực và so checksum với file staging. Thử một consumer sạch chỉ dùng Maven Central, không dựa vào `mavenLocal()` hoặc repository nội bộ.

## 12. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
Import BOM nhưng không có thư viện trên classpath | Nhầm dependencyManagement với dependencies | Consumer phải khai báo dependency thực tế |
Consumer không resolve được BOM | BOM chưa publish, sai GAV hoặc parent của BOM không truy cập được | Kiểm tra URL, GAV và parent POM được tham chiếu |
POM BOM bị yêu cầu JAR sources/Javadoc | Áp checklist JAR cho POM-only artifact | Xác nhận packaging là `pom`; POM-only không cần sources/Javadoc JAR |
Version consumer không như mong muốn | Nhiều BOM quản lý cùng dependency hoặc consumer ghi version riêng | Kiểm tra thứ tự import và effective POM |
BOM quản lý version Maven plugin nhưng không có tác dụng | Nhầm dependencyManagement với pluginManagement | Quản lý plugin qua parent POM/pluginManagement hoặc build logic |
Maven reactor không tìm thấy BOM submodule | Import BOM trong cùng reactor trước khi POM được cài đặt | Dùng parent dependencyManagement cho nội bộ hoặc build/install BOM riêng trước |
Gradle platform không chứa module | Chỉ khai báo constraint, tưởng constraint tự thêm dependency | Consumer vẫn khai báo dependency; constraint chỉ quản lý version |
Gradle không tạo Maven BOM | Chưa publish component `javaPlatform` | Dùng `maven-publish` và `from(components["javaPlatform"])` |
Gradle báo không cho phép dependency trong platform | Import BOM khác mà chưa bật allowDependencies | Bật `javaPlatform { allowDependencies() }` nếu thực sự cần |
BOM release tham chiếu SNAPSHOT | Version trong dependencyManagement chưa được chốt | Thay bằng version release đã có và kiểm thử trước publish |
BOM đã public nhưng cần sửa version | Muốn ghi đè release bất biến | Phát hành BOM version mới, cập nhật release notes |

## 13. Checklist phát hành BOM

### Thiết kế và nội dung

- [ ] BOM có GAV riêng, namespace đã xác minh và `packaging=pom`.
- [ ] Danh sách module và version được quản lý đầy đủ.
- [ ] Không dùng SNAPSHOT hoặc version động trong BOM release.
- [ ] Không đưa dependency vào `<dependencies>` nếu mục đích chỉ là quản lý version.
- [ ] Quy tắc xung đột khi import nhiều BOM đã được xác định.
- [ ] Parent POM được tham chiếu có thể resolve từ repository consumer truy cập.
- [ ] Metadata POM có name, description, URL, license, SCM và thông tin dự án phù hợp.

### Build và kiểm thử

- [ ] Root aggregator/parent và BOM có vai trò rõ ràng.
- [ ] Không import BOM submodule theo cách tạo vòng resolve trong cùng reactor.
- [ ] Effective POM hiển thị đúng version được quản lý.
- [ ] Consumer Maven thử nghiệm resolve dependency không cần khai báo version.
- [ ] Consumer Gradle thử nghiệm dùng platform và chọn đúng version.
- [ ] Tổ hợp version trong BOM đã qua kiểm thử tích hợp.

### Publish và hậu kiểm

- [ ] BOM POM được ký và checksum theo yêu cầu phát hành.
- [ ] Không tạo JAR/sources/Javadoc giả cho POM-only artifact.
- [ ] Central Portal validation đạt và deployment được publish.
- [ ] POM tải từ Central có đúng GAV và dependencyManagement.
- [ ] Chữ ký và checksum của POM tải về hợp lệ.
- [ ] Release notes ghi rõ module/version được phối hợp và thay đổi tương thích.

## 14. Bài tập tự kiểm tra

**Bài 1.** Consumer import BOM nhưng không khai báo `acme-core` trong `dependencies`. BOM có tự đưa `acme-core` vào classpath không?

**Đáp án:** Không. BOM chỉ quản lý dependency metadata/version. Consumer phải khai báo dependency cần sử dụng.

**Bài 2.** Vì sao BOM có `packaging=pom` không cần sources JAR và Javadoc JAR trên Maven Central?

**Đáp án:** BOM là POM-only artifact, không chứa bytecode hoặc API Java. Yêu cầu sources/Javadoc áp dụng cho component có packaging khác `pom`. POM vẫn phải có metadata và chữ ký theo yêu cầu phát hành.

**Bài 3.** Một consumer import Acme BOM rồi import thêm BOM framework. Cả hai quản lý cùng một dependency. Cần kiểm tra điều gì?

**Đáp án:** Kiểm tra thứ tự import và khai báo dependencyManagement trực tiếp trong consumer. BOM import trước được ưu tiên nếu không có khai báo trực tiếp ghi đè; cần xác nhận bằng effective POM.

**Bài 4.** Dự án Gradle muốn xuất bản BOM Maven. Plugin nào tạo component platform và cần publication từ component nào?

**Đáp án:** Dùng plugin `java-platform`, áp dụng `maven-publish` và tạo MavenPublication từ `components["javaPlatform"]`. Gradle sinh POM có dependencyManagement từ constraints.

**Bài 5.** Có thể cập nhật BOM `2.4.0` trên Maven Central để đổi `acme-json` từ `2.4.0` sang `2.4.1` không?

**Đáp án:** Không. Release đã công khai là bất biến. Cần phát hành BOM version mới, chẳng hạn `2.4.1`, và ghi rõ mapping version module.

## 15. Quy trình vận hành đề xuất

1. **Xác định nhóm thư viện.** Chọn các module thuộc cùng nền tảng và tổ hợp version cần phối hợp.
2. **Chốt GAV BOM.** Tạo artifact riêng với packaging `pom` và namespace đã xác minh.
3. **Khai báo dependencyManagement.** Liệt kê version từng module, import BOM bên thứ ba nếu cần và xử lý overlap rõ ràng.
4. **Tách vai trò build.** Dùng parent POM cho cấu hình kế thừa, aggregator cho reactor và BOM cho consumer.
5. **Kiểm thử consumer.** Xác minh Maven effective POM và Gradle platform resolution.
6. **Chuẩn bị publication.** Kiểm tra metadata, chữ ký POM và checksum; bảo đảm các JAR module có sources/Javadoc tương ứng.
7. **Publish bundle.** Upload BOM cùng các module thuộc release qua Central Publishing Portal.
8. **Review và công khai.** Đọc validation, xác nhận deployment và publish theo chính sách release.
9. **Hậu kiểm.** Tải POM từ Central, xác minh chữ ký và thử consumer từ repository công khai.
10. **Duy trì version BOM.** Phát hành version mới khi thay đổi mapping; không sửa nội dung version đã công khai.

## Tài liệu tham khảo

- [Apache Maven — Introduction to the Dependency Mechanism and BOM POMs](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Gradle — The Java Platform Plugin](https://docs.gradle.org/current/userguide/java_platform_plugin.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Sonatype — Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Publishing with the Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Apache Maven — Guide to Uploading Artifacts to the Central Repository](https://maven.apache.org/repository/guide-central-repository-upload.html)

BOM là hợp đồng dependency management công khai của một nhóm thư viện. Hãy quản lý version cụ thể trong POM, kiểm thử tổ hợp module bằng consumer thật, publish POM đã ký cùng các artifact tương ứng và phát hành BOM version mới mỗi khi mapping thay đổi.

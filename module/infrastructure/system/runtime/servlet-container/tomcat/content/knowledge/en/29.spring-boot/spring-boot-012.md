# Quản lý phiên bản Tomcat theo cơ chế dependency management

Trong một ứng dụng **Spring Boot** chạy với **Apache Tomcat nhúng**, lập trình viên thường chỉ khai báo một starter như Spring MVC rồi chạy ứng dụng. Tomcat xuất hiện trong runtime dependency graph, mặc dù source không ghi rõ từng JAR của Tomcat. Điều này tiện lợi nhưng cũng dẫn đến những câu hỏi thực tế:

- Phiên bản Tomcat thực sự đến từ đâu?
- Vì sao thay một dòng version trong Maven/Gradle đôi khi **không** thay phiên bản JAR được đóng gói?
- Làm sao cập nhật bản vá bảo mật Tomcat mà không làm lệch những module nhúng liên quan?
- Khi nào nên nâng **Spring Boot** thay vì override riêng **Tomcat**?
- Làm thế nào để chứng minh bản release đang chạy đúng bộ Tomcat đã được kiểm thử?

Bài học thuộc chương **Spring Boot** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, tập trung vào kiến trúc và vận hành Tomcat như servlet container cho ứng dụng Java: Connector, lifecycle Servlet, classloader, WAR, session, JNDI, TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Trọng tâm duy nhất ở đây là **quản lý phiên bản Tomcat thông qua dependency management của Spring Boot** và hệ quả khi triển khai.

> Các phiên bản được nhắc theo *nhánh sản phẩm* để giải thích cơ chế. Phiên bản patch được phép triển khai phải lấy từ release train, security advisory và dependency graph của project tại thời điểm build. Không dùng bất kỳ số version ví dụ nào làm bản vá production mặc định.

## 1. Tomcat xuất hiện trong ứng dụng Spring Boot như thế nào?

Trong kiến trúc Spring Boot với Servlet web application, một starter web có thể kéo theo embedded Tomcat starter và các module Tomcat ở runtime.

~~~mermaid
flowchart TD
    App["Ứng dụng Spring Boot"]
    Starter["Spring web starter"]
    TomcatStarter["Tomcat embedded starter"]
    Core["tomcat-embed-core"]
    Websocket["tomcat-embed-websocket"]
    Other["Những Tomcat modules khác khi cần"]
    BootBOM["Spring Boot dependency management / BOM"]
    Runtime["Executable JAR / runtime classpath"]

    App --> Starter
    Starter --> TomcatStarter
    TomcatStarter --> Core
    TomcatStarter --> Websocket
    App --> Other
    BootBOM -. "Chọn versions tương thích" .-> Core
    BootBOM -. "Quản lý versions" .-> Websocket
    Core --> Runtime
    Websocket --> Runtime
    Other --> Runtime
~~~

Sơ đồ mô tả mối quan hệ điển hình, không cam kết mọi phiên bản Spring Boot có chính xác cùng tập starter/artefact. Spring Boot có thể thay đổi cấu trúc starter và dependency set giữa các nhánh lớn.

### 1.1. Starter, dependency và BOM có vai trò khác nhau

| Thành phần | Vai trò | Điều không nên nhầm |
|---|---|---|
| Spring Boot starter | Gom các thư viện phục vụ tính năng | Không nhất thiết là JAR chứa mọi implementation |
| Embedded Tomcat modules | Mã container thực chạy: Connector, Servlet, WebSocket... | Không tự giải quyết mọi version conflict |
| Spring Boot dependency management | Chọn versions đã được Spring Boot phối hợp/kiểm thử | Không làm dependency chưa khai báo tự được thêm |
| Spring Boot plugin | Hỗ trợ build/run/package | Không thay thế toàn bộ dependency management trong mọi setup |
| Maven/Gradle resolver | Chọn graph cuối theo luật công cụ | Có thể bị override/constraint/plugin khác chi phối |

**Starter chọn tập dependencies; dependency management chọn versions; build resolver quyết định graph cuối; packaging quyết định JAR nào thực sự được triển khai.**

### 1.2. Vì sao ứng dụng không nên tự chọn từng Tomcat JAR ngay từ đầu?

Tomcat embedded thường gồm nhiều modules dùng các internal APIs có version coupling. Nếu core khác version với websocket hoặc Jasper/EL modules, một số chức năng có thể khởi động nhưng lỗi muộn khi gọi endpoint JSP/WebSocket.

Dependency management của Spring Boot giúp giữ một tổ hợp versions đã được framework định hướng sử dụng. Đây là **baseline đáng tin hơn** so với tự pin những patch version độc lập theo cảm tính.

## 2. Bốn tầng phiên bản cần phân biệt

Một bản release có thể có **bốn con số version** liên quan nhưng không đồng nghĩa:

1. **Spring Boot release version**: version của parent/BOM/plugin/starter tùy cấu hình.
2. **Managed Tomcat version**: version mà Spring Boot dependency management đề xuất.
3. **Resolved Tomcat version**: version Maven hoặc Gradle thực sự chọn khi giải quyết dependencies.
4. **Packaged/running Tomcat version**: version những Tomcat classes và JAR đang được JVM sử dụng.

~~~text
Spring Boot release
     |
     v
Spring Boot BOM / dependency management
     |
     v
Maven / Gradle resolution  <--- overrides, exclusions, constraints
     |
     v
Executable archive / WAR / container image
     |
     v
JVM runtime classpath / loaded Tomcat classes
~~~

Khi báo cáo một security fix, phải xác minh ít nhất **resolved**, **packaged** và, khi phù hợp, **running** versions. Không chỉ nhìn một property trong pom.xml.

### 2.1. Version declaration không phải bằng chứng version đang chạy

Ví dụ project ghi:

~~~xml
<properties>
    <tomcat.version>TOMCAT_PATCH_VERSION_REQUESTED</tomcat.version>
</properties>
~~~

Nhưng một profile, BOM khác, direct dependency có version riêng hoặc cache artifact có thể khiến kết quả khác kỳ vọng. Một project không dùng Spring Boot parent đúng cách cũng có thể không áp dụng property này như mong muốn.

Vì vậy cần xem effective configuration và dependency graph thay vì chỉ grep source POM.

### 2.2. Version của Tomcat không bằng version Servlet API

Một Spring Boot major version có thể chọn một nhánh Tomcat hỗ trợ một Servlet specification nhất định. Việc pin Tomcat khác nhánh không tự nâng Spring Framework và thư viện ứng dụng sang namespace/API mới.

Ví dụ tổng quan:

| Nhánh ứng dụng | Container phổ biến | Namespace Servlet |
|---|---|---|
| Spring Boot 2.x | Tomcat 9.x trong cấu hình thông dụng | javax.servlet |
| Spring Boot 3.x | Tomcat 10.1.x trong cấu hình thông dụng | jakarta.servlet |
| Spring Boot 4.x | Tomcat 11.x trong cấu hình thông dụng | jakarta.servlet |

Đây là bảng **định hướng tương thích theo nhánh**, không phải BOM chính xác cho mọi bản minor/patch hoặc một lời khuyên nâng thẳng container. Phải đối chiếu support matrix và dependency graph của Spring Boot release đang dùng.

## 3. BOM là gì và giúp được gì?

**BOM** (*Bill of Materials*) trong Maven là một POM chứa **dependencyManagement**, dùng để quản lý version, scope và đôi khi exclusions của nhiều dependencies theo một tập nhất quán.

Spring Boot phát hành BOM thường được gọi là **spring-boot-dependencies**.

Ví dụ mô hình:

~~~text
spring-boot-dependencies (version B)
   |- Tomcat embedded core: version T
   |- Tomcat embedded websocket: version T
   |- Spring Framework modules: versions S
   |- Logging libraries: versions L
   |- JSON/database/validation libraries: versions phù hợp
~~~

Các version **B, T, S, L** là biến khái niệm. Điểm quan trọng: BOM định nghĩa *phối hợp*, không yêu cầu tất cả dependencies có cùng con số.

### 3.1. BOM không tự kéo mọi library vào project

Nếu chỉ import BOM mà không khai báo bất kỳ embedded Tomcat dependency nào, Tomcat không tự xuất hiện bởi riêng BOM.

Ngược lại, khi khai báo một dependency mà BOM quản lý, Maven/Gradle integration có thể cung cấp version từ BOM nếu không có nguồn quyết định khác có độ ưu tiên cao hơn.

### 3.2. Managed không đồng nghĩa locked vĩnh viễn

Dependency management tạo **mặc định có kiểm soát**, nhưng dự án vẫn có thể dùng:

- Direct dependency versions.
- Explicit dependencyManagement entries.
- Imported BOMs khác.
- Maven profiles.
- Gradle constraints, resolutionStrategy hoặc platforms.
- Plugin/framework overrides.

Do vậy khi audit bảo mật cần xem **resolved graph**, không chỉ BOM version.

## 4. Spring Boot Maven parent

Một cách phổ biến để nhận dependency management của Spring Boot trong Maven là kế thừa **spring-boot-starter-parent**.

Ví dụ **Maven Spring Boot 3.x** với project dùng Servlet MVC:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>APPROVED_SPRING_BOOT_3_PATCH</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>orders-api</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**APPROVED_SPRING_BOOT_3_PATCH** là placeholder: thay bằng patch version cụ thể được tổ chức chấp thuận. Ví dụ cố ý không giả định một patch version là mới nhất tại ngày đọc.

### 4.1. Điều parent cung cấp

Spring Boot parent thường bao gồm:

- Dependency management (thông qua BOM Spring Boot).
- Plugin management và một số cấu hình plugin hợp lý.
- Các properties cho versions/thông số build.
- Những quy ước build tương thích với release train.

Không nên nhầm parent với Spring Boot Maven plugin: **cả hai đều có vai trò**, nhưng plugin không thay thế chức năng Maven parent trong mọi cấu hình.

### 4.2. Vì sao dependency không cần version riêng?

Trong ví dụ trên, dependency spring-boot-starter-web không ghi version; Maven lấy version do parent quản lý.

Starter có thể kéo tomcat-embed-core cùng các modules nhúng khác. Versions của chúng do dependency management điều phối trừ khi bị nguồn có ưu tiên khác ghi đè.

### 4.3. Dùng parent của công ty?

Nhiều doanh nghiệp có parent POM riêng nên không thể kế thừa Spring Boot parent trực tiếp. Khi đó dùng **import Spring Boot BOM** vào dependencyManagement, và quản lý build plugins riêng.

## 5. Maven import BOM khi không kế thừa Boot parent

Một project có corporate parent có thể import spring-boot-dependencies:

~~~xml
<properties>
    <spring-boot.version>APPROVED_SPRING_BOOT_RELEASE</spring-boot.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

Đây là fragment Maven; nếu cần executable JAR, hãy cấu hình Spring Boot Maven plugin và plugin version/goal phù hợp vì **BOM import không tự quản lý toàn bộ plugin configuration như Boot parent**.

### 5.1. Cảnh báo quan trọng về property override

Trong dự án **kế thừa spring-boot-starter-parent**, Spring Boot hỗ trợ cơ chế property override đối với nhiều managed dependency versions (ví dụ property tomcat.version theo tài liệu release tương ứng).

Nhưng với **imported BOM** trong Maven, việc đặt property cùng tên **ở consumer POM** không nhất thiết thay đổi values đã được nội suy trong imported BOM. Đây là khác biệt rất hay gây hiểu lầm.

Muốn thay Tomcat version trong dự án chỉ import BOM, cần dùng **dependencyManagement explicit** cho những Tomcat artifacts liên quan hoặc cách cấu hình override được Maven hỗ trợ và kiểm chứng bằng effective graph.

### 5.2. Nhiều BOM import: hiểu thứ tự quản lý

Nếu project import nhiều BOM, các quy tắc ưu tiên trong Maven dependencyManagement có thể ảnh hưởng version cuối cùng. Direct managed declaration trong project có thể có ưu tiên so với imported definitions; thứ tự BOM import cũng quan trọng khi chúng cùng quản lý một coordinate.

Không viết hai BOM trùng nhau và đoán bản sau luôn thắng. Hãy kiểm tra **effective POM** và resolved dependency tree.

## 6. Vì sao không hardcode Tomcat version ở từng dependency?

Một cấu hình có nguy cơ lệch version:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.tomcat.embed</groupId>
        <artifactId>tomcat-embed-core</artifactId>
        <version>PATCH_A</version>
    </dependency>
    <dependency>
        <groupId>org.apache.tomcat.embed</groupId>
        <artifactId>tomcat-embed-websocket</artifactId>
        <version>PATCH_B</version>
    </dependency>
</dependencies>
~~~

Đây là ví dụ **không khuyến nghị**, không phải POM hợp lệ để build nguyên trạng vì PATCH_A/PATCH_B là placeholder.

Các module Tomcat embedded thường dùng APIs nội bộ theo cùng release. Chạy các versions khác nhau có thể gây:

- NoSuchMethodError hoặc NoSuchFieldError.
- LinkageError.
- ClassNotFoundException.
- Unexpected initialization failure.
- Lỗi WebSocket/JSP chỉ xuất hiện khi sử dụng tính năng đó.
- Hành vi khó hỗ trợ và xác minh trong incident.

### 6.1. Những embedded modules cần lưu ý

Tùy ứng dụng và nhánh Spring Boot/Tomcat:

| Module/artefact | Tính năng |
|---|---|
| tomcat-embed-core | Core Servlet container, Connector, Servlet APIs theo nhánh |
| tomcat-embed-websocket | WebSocket support |
| tomcat-embed-jasper | JSP compilation/runtime khi dùng JSP |
| tomcat-embed-el | Expression Language implementation, tùy dependency set |
| Libraries khác từ Tomcat | Chỉ thêm khi tính năng hoặc packaging thật sự cần |

Không áp dụng một danh sách artifacts cứng cho mọi project. Hãy xem **resolved runtimeClasspath**; một module có thể do starter hoặc phụ thuộc tính năng kéo vào, một số module không hiện diện nếu không dùng.

### 6.2. "Tất cả cùng một patch" là nguyên tắc cần kiểm chứng

Khi override Tomcat, giữ các module **org.apache.tomcat.embed** được sử dụng ở versions tương thích, thông thường cùng Tomcat release, trừ khi tài liệu hỗ trợ của framework/Tomcat nói khác.

Không chỉ update core để scan bảo mật pass rồi để websocket/Jasper ở patch cũ mà không kiểm tra.

## 7. Sự khác nhau giữa compileClasspath, runtimeClasspath và packaged artifact

Một dependency có thể có ở lúc biên dịch nhưng không nằm trong bản triển khai.

| Giai đoạn | Câu hỏi |
|---|---|
| Source/IDE | IDE chọn những library nào? |
| Compile | javac nhìn thấy class nào và API version nào? |
| Test | Tests có thêm dependency hoặc mock nào? |
| Runtime | Spring Boot JVM thực có những dependencies nào? |
| Packaging | Executable JAR/WAR chứa những JAR nào? |
| Deployment | Container image/server đang dùng artifact nào? |

Một CI unit test PASS không chứng minh bản executable WAR đang chạy bộ Tomcat tương thích, đặc biệt khi tests dùng classpath khác hoặc local IDE/run profile.

### 7.1. Thí dụ tình huống lệch classpath

- IDE test dùng Tomcat 10.1 ở classpath.
- WAR được triển khai lên external Tomcat 9.
- Ứng dụng compile với **jakarta.servlet**.
- Runtime Tomcat 9 mong **javax.servlet**.

Đây là **không tương thích nhánh API**, không thể sửa bằng cách cập nhật patch version ngẫu nhiên hoặc thêm bản jakarta servlet-api vào WEB-INF/lib.

### 7.2. Tại sao phải kiểm chứng runtime?

Phần mềm đóng gói trong Docker image có thể được build bằng một job khác phiên bản local, hoặc deployment sử dụng image tag không immutable.

Do đó security audit cần ghi **artifact digest/checksum**, BOM resolution và kết quả runtime thay vì dựa vào cấu hình người phát triển đang mở.

## 8. Spring Boot plugin và dependency management không phải một thứ

Trong Maven, **spring-boot-maven-plugin** thực hiện các nhiệm vụ như packaging/repackage hoặc chạy ứng dụng; Maven dependencyManagement do POM/parent/BOM quyết định.

Trong Gradle, **org.springframework.boot** plugin cung cấp task/chức năng build, nhưng phiên bản dependencies được quản lý qua **Spring dependency-management plugin** hoặc **Gradle platform/BOM** theo cách dự án cấu hình.

### 8.1. Các tổ hợp hợp lệ

~~~text
Maven:
    spring-boot-starter-parent
        -> dependency management + plugin defaults
    spring-boot-maven-plugin
        -> packaging/run goals

Maven:
    corporate-parent + import spring-boot-dependencies
        -> dependency management
    configure spring-boot-maven-plugin explicitly
        -> packaging/run goals

Gradle:
    org.springframework.boot plugin
        -> Boot build tasks
    io.spring.dependency-management + Boot BOM
        -> managed dependency versions

Gradle:
    org.springframework.boot plugin
    implementation(platform("org.springframework.boot:spring-boot-dependencies:..."))
        -> Gradle-native BOM version alignment
~~~

Không dùng Spring Boot plugin version làm bằng chứng duy nhất cho version đang chạy; có thể project import BOM khác version hoặc có resolution override.

### 8.2. Thống nhất plugin, BOM và starter release train

Nên tránh chủ động trộn Boot plugin version X, Boot BOM version Y và starter version Z khác nhánh nếu không có thiết kế/test đặc biệt.

Cách đơn giản nhất thường là chọn **một Spring Boot release train được hỗ trợ**, để dependency management quản lý Tomcat, và nâng cả train theo kế hoạch.

## 9. Gradle: Spring Boot plugin và dependency-management plugin

Với Gradle, một lựa chọn phổ biến là áp dụng **Spring Boot plugin** kết hợp **io.spring.dependency-management**. Khi cả hai plugin được áp dụng theo cơ chế Spring Boot hỗ trợ, dependency management có thể tự import BOM của Spring Boot plugin version tương ứng.

Ví dụ Groovy DSL cho một Servlet MVC application thuộc nhánh Boot 3.x:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version 'APPROVED_SPRING_BOOT_3_PATCH'
    id 'io.spring.dependency-management' version 'APPROVED_DEPENDENCY_MANAGEMENT_PLUGIN'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

Các chuỗi **APPROVED_...** là placeholders và phải đổi thành bản được duyệt. Đừng dùng file này trực tiếp nếu team đã có convention plugins, catalogs hay nền tảng dependency khác.

### 9.1. Phần nào chịu trách nhiệm quản lý version?

- **org.springframework.boot**: cung cấp tasks/chức năng đặc thù Spring Boot.
- **io.spring.dependency-management**: hỗ trợ quản lý dependency versions kiểu Maven BOM và property customization.
- **Spring Boot BOM**: định nghĩa versions cho các dependencies được quản lý.
- **Gradle dependency resolution**: chọn versions thực tế theo constraints, dependencies và plugins đã áp dụng.

Không cần viết explicit version cho starter-web trong ví dụ vì cơ chế management cung cấp nó.

### 9.2. Giả định cần xác minh

Không phải bất kỳ project có Spring Boot plugin đều tự áp dụng một phương pháp BOM duy nhất. Hãy xem build.gradle/settings.gradle cùng các convention plugins để biết team đang dùng:

- io.spring.dependency-management.
- Gradle-native platform.
- Version catalog.
- Một corporate platform.
- Explicit constraints và resolution strategy.

Mỗi lựa chọn có quy tắc override khác nhau.

## 10. Gradle-native BOM bằng platform

Gradle có thể import một Maven BOM qua **platform** mà không cần sử dụng plugin io.spring.dependency-management.

Ví dụ Groovy DSL:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version 'APPROVED_SPRING_BOOT_RELEASE'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform(
        'org.springframework.boot:spring-boot-dependencies:APPROVED_SPRING_BOOT_RELEASE'
    )

    implementation 'org.springframework.boot:spring-boot-starter-web'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

**Platform import** đưa dependency constraints từ BOM vào Gradle resolution. Nhưng cách xử lý version constraints, conflict resolution và BOM properties không giống hoàn toàn io.spring.dependency-management.

### 10.1. Version catalog không thay thế BOM

Version catalog (ví dụ alias do team quản lý) giúp tập trung khai báo coordinates/versions. Nó không tự đảm bảo tất cả transitive Tomcat JARs đồng bộ nếu có override và conflict.

Có thể dùng version catalog cùng platform; cần quy định **nguồn sự thật** cho Spring Boot/Tomcat versions tránh nhiều nơi cùng điều khiển.

### 10.2. Dependency constraints có thể tham gia cạnh tranh version

Trong Gradle, version được chọn có thể chịu ảnh hưởng từ:

- Version requested ở direct dependency.
- BOM/platform constraints.
- Transitive dependency versions.
- Strict/prefer/reject constraints.
- ResolutionStrategy force.
- Dependency substitutions.
- Component metadata rules.

Không cho rằng Gradle luôn lấy version mới nhất hoặc BOM luôn thắng mọi constraint. Phải chạy **dependencyInsight** trên runtimeClasspath để biết quyết định cụ thể.

### 10.3. Cảnh báo với enforcedPlatform hoặc force

Một **enforcedPlatform** hoặc force có thể đẩy một version tới nhiều phụ thuộc, đôi khi làm mất tính tương thích mong đợi và lan truyền strong constraints. Chỉ dùng nếu hiểu rõ tradeoff, có chủ đích và kiểm thử tất cả modules chịu ảnh hưởng.

## 11. Cơ chế override phiên bản Tomcat trong Maven parent

Khi dùng **spring-boot-starter-parent**, trong nhiều nhánh Boot, property **tomcat.version** điều khiển các Tomcat artifacts được BOM quản lý.

Ví dụ:

~~~xml
<properties>
    <java.version>17</java.version>
    <tomcat.version>APPROVED_COMPATIBLE_TOMCAT_PATCH</tomcat.version>
</properties>
~~~

Dùng trong một project đã kế thừa Spring Boot parent tương ứng. Không có nghĩa bản patch bất kỳ đều được hỗ trợ: phải **giữ đúng nhánh Tomcat tương thích** với Spring Boot release và Servlet API.

### 11.1. Nguyên tắc ưu tiên

**Ưu tiên 1:** nâng Spring Boot lên bản patch được hỗ trợ có tích hợp bản Tomcat security fix mong muốn.

**Ưu tiên 2:** chỉ khi phải xử lý khẩn cấp trước khi Spring Boot patch phù hợp được sử dụng, đánh giá property override đúng nhánh và xác minh resolved modules.

**Không khuyến khích:** thay Tomcat major/minor vượt support matrix chỉ bằng một property.

### 11.2. Property đúng tên vẫn cần xác minh

Việc property **tomcat.version** tồn tại không đảm bảo:

- Nó đang được inherited từ đúng parent.
- Tất cả module dependencies vẫn nằm trong managed set.
- Một project profile không ghi đè property.
- Build plugin hoặc BOM khác không thay version.
- Runtime image đúng artifact mới.

Hãy dùng Maven effective POM và dependency tree.

### 11.3. Không trộn hai versions theo artifact

Nếu override property thành một patch mới nhưng project có explicit version cho tomcat-embed-websocket cũ, Maven có thể vẫn resolve lệch.

Khi audit, lập bảng **mọi Tomcat artifacts**, không chỉ tomcat-embed-core.

## 12. Override khi Maven chỉ import Spring Boot BOM

Với project không dùng Boot parent, cách có thể kiểm soát là khai báo **explicit dependencyManagement entries** cho các Tomcat artifacts liên quan.

Ví dụ fragment Maven (giả sử parent/BOM khác đã được thiết lập ở cấp project):

~~~xml
<properties>
    <tomcat.override.version>APPROVED_COMPATIBLE_TOMCAT_PATCH</tomcat.override.version>
</properties>

<dependencyManagement>
    <dependencies>
        <!-- Local managed entries, higher precedence than imported BOM entries -->
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-core</artifactId>
            <version>${tomcat.override.version}</version>
        </dependency>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-websocket</artifactId>
            <version>${tomcat.override.version}</version>
        </dependency>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-jasper</artifactId>
            <version>${tomcat.override.version}</version>
        </dependency>

        <!-- Boot BOM import có thể được quản lý trong cùng block -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>APPROVED_SPRING_BOOT_RELEASE</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Đây là **minh họa**, không phải danh sách đầy đủ mọi artifact phải override cho mọi dự án. Có thể project cần thêm **tomcat-embed-el** hoặc các modules khác, và một số transitive dependencies nằm ngoài groupId này.

### 12.1. Vì sao không chỉ khai báo version trên core?

Nếu Spring Boot starter kéo websocket và ứng dụng dùng Jasper, cả hai có thể tiếp tục ở managed version cũ. Đồng bộ core nhưng để các modules liên quan ở patch khác có thể làm phát sinh lỗi nội bộ.

### 12.2. Đảm bảo import BOM và local management không bị nhập nhằng

Nếu corporate parent đã import BOM, cần biết nơi khai báo dependencyManagement có thể mở rộng/override và kiểm tra **effective POM**. Không nhân đôi những declarations không cần thiết nếu có cách override được platform nội bộ hỗ trợ.

### 12.3. Không "fix" dependency resolution bằng duplicate direct dependencies

Một giải pháp tạm như thêm một danh sách explicit Tomcat JARs vào dependencies (thay vì management) có thể thay đổi classpath, kéo thêm module không cần và làm khó upgrade.

DependencyManagement nên là điểm điều khiển version; direct dependencies chỉ nên khai báo **những artifact thật sự cần**.

## 13. Override trong Gradle với io.spring.dependency-management

Khi dùng plugin **io.spring.dependency-management** cùng Spring Boot dependency management, một cách điều chỉnh property của managed versions theo cơ chế plugin là dùng extra property trong Groovy DSL:

~~~groovy
ext['tomcat.version'] = 'APPROVED_COMPATIBLE_TOMCAT_PATCH'
~~~

Đặt trong project có cấu hình management phù hợp, trước khi dependency resolution xảy ra. Tên property và sự hỗ trợ phải được kiểm tra với Spring Boot BOM version đang dùng.

### 13.1. Không áp dụng máy móc cho Gradle platform

Cách override BOM property của Spring dependency-management plugin **không tương đương** native Gradle platform. Khi dùng native platform, việc đặt extra property có tên tomcat.version có thể không đổi managed versions.

Khi đó nên dùng dependency constraints/version alignment phù hợp với Gradle và xác minh qua dependencyInsight. Ví dụ khái niệm:

~~~groovy
dependencies {
    constraints {
        implementation(
            'org.apache.tomcat.embed:tomcat-embed-core:APPROVED_TOMCAT_PATCH'
        )
        implementation(
            'org.apache.tomcat.embed:tomcat-embed-websocket:APPROVED_TOMCAT_PATCH'
        )
    }
}
~~~

Constraints trên là minh họa cú pháp; nếu app dùng Jasper/EL hoặc version conflict constraints khác, cần đưa chúng vào kế hoạch đồng bộ và kiểm tra resolved versions.

### 13.2. Version constraint không phải luôn là hard pin

Một constraint không có **strictly** có thể tham gia resolution nhưng một yêu cầu version mạnh khác vẫn ảnh hưởng lựa chọn cuối. Nếu project đòi "exact Tomcat patch", phải xác minh graph hoặc dùng cơ chế strict/locked phù hợp, kèm kiểm thử và chính sách upgrade.

Đừng dùng force trên toàn bộ group một cách mù quáng chỉ để che một xung đột không hiểu rõ.

## 14. Lệnh Maven để xác minh phiên bản Tomcat

Trên một dự án Maven hợp lệ, có thể kiểm tra dependency tree:

~~~bash
mvn dependency:tree -Dincludes=org.apache.tomcat.embed
~~~

Để đọc effective POM:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

Với project kế thừa Spring Boot parent và có property tomcat.version:

~~~bash
mvn help:evaluate -Dexpression=tomcat.version -q -DforceStdout
~~~

Các lệnh minh họa dùng Maven theo cách runtime phù hợp; syntax shell quoting có thể cần chỉnh khi tham số chứa ký tự đặc biệt. Không đưa password hoặc secret vào arguments/logs.

### 14.1. Đọc dependency:tree

Một output lý tưởng theo kiểu minh họa:

~~~text
com.example:orders-api
 \- org.springframework.boot:spring-boot-starter-web
    \- org.springframework.boot:spring-boot-starter-tomcat
       +- org.apache.tomcat.embed:tomcat-embed-core:T
       \- org.apache.tomcat.embed:tomcat-embed-websocket:T
~~~

T ở đây là **một version Tomcat đã được duyệt**. Tree thật có thể nhiều dependency và các starter names/edges khác nhau tùy Spring Boot release.

### 14.2. Cần kiểm tra sâu hơn nếu có xung đột

- Direct dependency version được khai báo ở đâu?
- BOM/parent/profile nào cấp version?
- Có excluded artifact cần thiết không?
- Có transitive dependency kéo Tomcat API khác version không?
- Có plugin tạo executable artifact và nhét JAR ở layout khác không?
- Maven effective POM đã phản ánh profile CI được bật không?

### 14.3. Effective POM không đồng nghĩa runtime jar inventory

Effective POM cho biết mô hình Maven sau inheritance/interpolation; dependency:tree cho biết graph đã giải quyết. Sau đó vẫn cần kiểm tra artifact cuối để chắc chắn các modules được đóng gói đúng.

## 15. Lệnh Gradle để kiểm tra version thực sự được chọn

Với Gradle, theo dõi **runtimeClasspath**:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Để xem vì sao một module cụ thể được chọn:

~~~bash
./gradlew dependencyInsight \
  --dependency tomcat-embed-core \
  --configuration runtimeClasspath
~~~

Trên Windows, sử dụng Gradle wrapper phù hợp, thường là **gradlew.bat**, thay vì ./gradlew theo shell Unix.

### 15.1. DependencyInsight giúp điều gì?

Nó giúp nhìn thấy:

- Version được requested và selected.
- Constraint/platform nào tham gia.
- Nguồn nâng/hạ version do conflict resolution.
- Một số nguyên nhân dependency substitution/force.
- Đường dẫn từ module cha tới Tomcat.

Không kết luận "BOM không hoạt động" trước khi xem selector/constraint graph.

### 15.2. Quan sát các configurations cần thiết

- **compileClasspath**: mã nguồn đang compile với API nào.
- **runtimeClasspath**: JVM ứng dụng có những libraries nào.
- **testRuntimeClasspath**: test có khác runtime thật không.
- **developmentOnly** hoặc các configurations khác do build tạo: không đồng nhất với production artifact.

Nếu có code generation, annotation processors hay Gradle plugins, classpath của build tool **khác** classpath ứng dụng.

## 16. Kiểm tra artifact cuối sau packaging

Một Spring Boot executable JAR thông thường có thể chứa:

~~~text
orders-api.jar
  BOOT-INF/classes/
  BOOT-INF/lib/
    tomcat-embed-core-T.jar
    tomcat-embed-websocket-T.jar
    ...
  META-INF/
  org/springframework/boot/loader/...
~~~

Đây là layout phổ biến ở nhiều phiên bản Spring Boot, nhưng chi tiết launcher/layout có thể thay đổi. Không dùng tên file minh họa để suy artifact thật.

Kiểm tra các entries bằng JDK jar tool:

~~~bash
jar --list --file target/orders-api.jar
~~~

Với Gradle, đường dẫn artifact thường ở một thư mục build outputs tùy plugin/task, cần kiểm tra file mà pipeline thực tế tạo.

### 16.1. Nếu deployment là WAR

Một Spring Boot WAR có thể được đóng gói để chạy trong external Tomcat hoặc ở chế độ executable WAR tùy project. Đối với WAR truyền thống:

~~~text
orders.war
  WEB-INF/classes/
  WEB-INF/lib/
  WEB-INF/lib-provided/    (có thể tồn tại trong executable WAR)
~~~

Không coi mọi JAR trong WEB-INF/lib-provided là thư viện mà **external Tomcat** sẽ nạp. Cần hiểu runtime target và cách container cung cấp dependencies.

### 16.2. File JAR hiện diện nhưng chưa chắc được nạp

Khi có nhiều classloaders, một class có thể đến từ parent/container thay vì JAR trong artifact. Điều này quan trọng nhất khi triển khai external WAR vào một Tomcat cài đặt riêng.

Vì vậy, bằng chứng release nên kết hợp:

1. Dependency graph.
2. Archive content.
3. Runtime class origin / Tomcat server version.
4. Artifact checksum và image digest.

## 17. Kiểm tra Tomcat và Boot version khi ứng dụng chạy

Trong runtime, có thể log một metadata tối thiểu lúc startup:

~~~java
package com.example.orders.diagnostics;

import org.apache.catalina.util.ServerInfo;
import org.springframework.boot.SpringBootVersion;

public final class RuntimeVersions {
    private RuntimeVersions() { }

    public static void logSummary() {
        System.out.println(
            "Spring Boot version: " + SpringBootVersion.getVersion()
        );
        System.out.println(
            "Tomcat server info: " + ServerInfo.getServerInfo()
        );
    }
}
~~~

Gọi từ một điểm startup thích hợp của ứng dụng; ví dụ dùng System.out cho dễ hiểu, còn production nên dùng structured logging và release metadata.

### 17.1. ServerInfo trả lời câu gì?

Nó có thể cho biết nhận dạng version của Tomcat core classes đã được nạp. Nhưng **không chứng minh mọi Tomcat module cùng version**, cũng không bảo đảm deploy artifact không bị chỉnh khác.

Kiểm tra thông tin trong dependency tree/packaged archive để audit toàn bộ modules.

### 17.2. Class origin khi nghi một JAR khác được dùng

~~~java
import java.security.CodeSource;
import org.apache.catalina.util.ServerInfo;

Class<?> type = ServerInfo.class;
CodeSource source = type.getProtectionDomain().getCodeSource();

System.out.println("Loader: " + type.getClassLoader());
System.out.println("CodeSource: " +
        (source == null ? "<none>" : source.getLocation()));
~~~

Thông tin CodeSource có thể null hoặc là nested-JAR URL. Đừng ép mọi URL thành java.io.File, đặc biệt dưới Spring Boot launcher.

### 17.3. Không mở version diagnostics không bảo vệ ra public

Thông tin framework/container version có thể giúp attacker fingerprint môi trường. Dùng startup log nội bộ, release inventory hoặc endpoint quản trị có authentication/network restrictions; không nhất thiết trả exact Tomcat patch trong mọi public HTTP response.

## 18. Quy trình xử lý CVE Tomcat trong ứng dụng Spring Boot

Khi nhận cảnh báo bảo mật về Tomcat, không nên đổi ngẫu nhiên một version trong POM. Cần làm rõ:

1. Lỗ hổng ảnh hưởng module/tính năng nào: HTTP parsing, WebSocket, JSP, TLS, request handling...?
2. Dải version bị ảnh hưởng và patch sửa lỗi theo advisory chính thức?
3. Hệ thống hiện có sử dụng hoặc mở đường khai thác liên quan không?
4. Spring Boot release mới hơn trong nhánh đang hỗ trợ đã quản lý bản Tomcat sửa lỗi chưa?
5. Nếu chưa, có một patch **cùng nhánh Tomcat tương thích** để override tạm thời không?
6. Resolved, packaged và running Tomcat versions có đúng sau chỉnh sửa không?
7. Có regression tests, rollback và người chịu trách nhiệm không?

**Một scanner báo vulnerable dependency chưa tự chứng minh hệ thống có thể khai thác**, nhưng cũng không đủ lý do để bỏ qua. Cần đánh giá cả reachability, cấu hình và advisory.

### 18.1. Thứ tự ưu tiên

~~~mermaid
flowchart TD
    Alert["Tomcat CVE/advisory"]
    Impact{"Hệ thống có bị ảnh hưởng?"}
    BootPatch{"Có Spring Boot patch hỗ trợ fix?"}
    Upgrade["Nâng Spring Boot patch"]
    TomcatPatch{"Có Tomcat patch tương thích?"}
    Override["Override có kiểm soát"]
    Mitigate["Mitigation theo advisory"]
    Validate["Dependency graph + artifact + regression"]
    Release["Deploy và giám sát"]

    Alert --> Impact
    Impact -->|"Không, có bằng chứng"| Release
    Impact -->|"Có hoặc chưa rõ"| BootPatch
    BootPatch -->|"Có"| Upgrade
    BootPatch -->|"Chưa"| TomcatPatch
    TomcatPatch -->|"Có"| Override
    TomcatPatch -->|"Chưa"| Mitigate
    Upgrade --> Validate
    Override --> Validate
    Mitigate --> Validate
    Validate --> Release
~~~

Ưu tiên nâng **Spring Boot patch được hỗ trợ** thay vì tự thay từng Tomcat JAR, vì Spring Boot BOM thể hiện một tập library đã được ecosystem định hướng kiểm thử.

### 18.2. Override chỉ nên có giới hạn

Nếu buộc phải override, ghi:

- Nguyên nhân, advisory và patch đích.
- Spring Boot release hiện tại và lý do chưa nâng toàn bộ.
- Danh sách Tomcat modules bị ảnh hưởng.
- Ranh giới tương thích và tests đã chạy.
- Owner, ngày rà soát lại và cách bỏ override.
- Rollback target và điều kiện rollback.

Một override tạm thời không nên trở thành một version pin bị bỏ quên nhiều năm.

### 18.3. Mitigation không thay thế patch

Nếu advisory cung cấp cách giảm thiểu như tắt một tính năng hoặc chặn request pattern, có thể áp dụng khẩn cấp khi phù hợp. Tuy nhiên, ghi rõ đó là mitigation và tiếp tục theo dõi việc nâng bản đã sửa, không tuyên bố binary đã được vá.

## 19. Vì sao không chỉ nâng tomcat-embed-core?

Một security scanner có thể chỉ báo module **tomcat-embed-core**, nhưng application có các module Tomcat embedded khác:

~~~text
tomcat-embed-core       -> PATCH_FIXED
tomcat-embed-websocket  -> PATCH_OLD
tomcat-embed-jasper     -> PATCH_OLD
tomcat-embed-el         -> PATCH_OLD
~~~

Các nhãn là ví dụ. Nếu nâng core mà để modules liên quan cũ, có thể phát sinh **NoSuchMethodError**, startup error, WebSocket/JSP failure hoặc xung đột internal API khi feature được sử dụng.

### 19.1. Đồng bộ phiên bản

1. Liệt kê toàn bộ resolved Tomcat artifacts.
2. Đối chiếu modules được đóng gói trong runtime archive.
3. Xem dependency version management nguồn nào cấp version.
4. Đưa modules cần thiết về patch tương thích theo policy.
5. Test HTTP, WebSocket, JSP/EL nếu ứng dụng có sử dụng.
6. Test session, TLS, JNDI, startup/shutdown, logging và monitoring.
7. Đánh giá CVE lại trên đúng runtime artifact.

Khi Tomcat sử dụng thư viện nội bộ cùng release, việc lấy một patch mới cho riêng core **không tự chứng minh** cả stack tương thích.

### 19.2. Không kéo thêm modules không cần thiết chỉ để đồng bộ

Nếu ứng dụng không sử dụng JSP thì không cần thêm Jasper chỉ để toàn bộ danh sách có cùng version. Đồng bộ nghĩa là **các modules hiện diện và cần dùng** phải tương thích, không có nghĩa phải tải mọi artifact của Tomcat.

## 20. Tương thích giữa Spring Boot, Tomcat và Servlet API

| Tổ hợp theo nhánh thông dụng | Ranh giới cần hiểu |
|---|---|
| Spring Boot 2.x + Tomcat 9.x | Servlet types dùng javax.servlet |
| Spring Boot 3.x + Tomcat 10.1.x | Jakarta Servlet types dùng jakarta.servlet |
| Spring Boot 4.x + Tomcat 11.x | Jakarta Servlet tiếp tục được dùng, có Servlet spec/API mới hơn |
| Spring MVC/Security | DispatcherServlet, filters và API version phải tương thích |
| JSP/WebSocket | Jasper, EL, WebSocket modules phải cùng release strategy |

Đây là **khái quát theo major release**, không phải support matrix chi tiết cho mọi minor. Chọn patch đích theo tài liệu của Spring Boot release hiện tại.

### 20.1. Đổi một mình Tomcat major không migrate ứng dụng

Ví dụ code Boot 2.x:

~~~java
import javax.servlet.http.HttpServletRequest;
~~~

Không thể chỉ đổi Tomcat sang 10.1 rồi kỳ vọng framework, Servlet filters, web fragments và third-party libraries sẽ tự dùng jakarta.servlet.

Cần kế hoạch nâng Spring Boot/Spring Framework và migrate mã, JSP/EL, metadata và libraries liên quan.

### 20.2. Java SE javax không tự đổi

javax.sql.DataSource, javax.naming.InitialContext và javax.net.ssl là Java SE APIs; không đổi thành jakarta một cách cơ học khi migrate Servlet stack.

## 21. Embedded JAR và external Tomcat WAR: version do ai quản lý?

Đây là trường hợp cần tách bạch nhất.

**Executable JAR với embedded Tomcat:** Tomcat modules nằm trong application runtime dependency graph và executable archive; Spring Boot dependency management của ứng dụng thường quyết định phiên bản.

**WAR được triển khai trên external Tomcat:** Tomcat server đã được cài ở môi trường đích. Tomcat version mà request chạy trên đó đến từ **cài đặt external Tomcat/base image**, không nhất thiết từ dependency TOMCAT_VERSION của WAR.

### 21.1. Maven WAR thường đánh dấu Tomcat là provided

~~~xml
<packaging>war</packaging>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-tomcat</artifactId>
        <scope>provided</scope>
    </dependency>
</dependencies>
~~~

Fragment minh họa cho một Servlet app chạy external container. Scope và starter arrangement cần điều chỉnh theo Spring Boot release và packaging thực tế.

### 21.2. Entry point kiểu SpringBootServletInitializer

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

Đây là cấu trúc thông dụng để WAR bootstrap ứng dụng Spring Boot trong Servlet container tương thích. Không đảm bảo một external Tomcat bất kỳ đều chạy được WAR; **Servlet/JDK/Boot version** vẫn phải phù hợp.

### 21.3. Override BOM không vá external server

Nếu Tomcat chạy từ /opt/tomcat hoặc image Tomcat riêng, thay property tomcat.version trong pom.xml của WAR **không cài lại binary external Tomcat**.

Muốn vá external Tomcat, phải nâng bản cài đặt/image của container ngoài và xác minh ServerInfo/runtime thật.

### 21.4. Executable WAR còn có sắc thái khác

Một Spring Boot executable WAR có thể chứa thư viện provided trong vùng đóng gói riêng, để chạy như executable khi cần. Nhưng khi deploy cùng WAR lên external Tomcat, container ngoài thường chịu trách nhiệm cung cấp Tomcat APIs.

Vì vậy audit phải ghi **WAR được chạy theo mode nào** trước khi kết luận nguồn version.

## 22. Docker image và version drift

~~~mermaid
flowchart LR
    Git["Git commit"] --> Build["CI build + dependency resolution"]
    Build --> JAR["Executable JAR/WAR"]
    JAR --> Image["Container image + digest"]
    Image --> Registry["Registry"]
    Registry --> Runtime["Deployed process"]
    Build --> SBOM["SBOM/dependency inventory"]
    Runtime --> Evidence["Running version evidence"]
    SBOM --> Evidence
~~~

Nếu Dockerfile chạy **java -jar app.jar**, embedded Tomcat đến từ executable artifact. Base image chủ yếu cung cấp JDK/OS; không nhất thiết có external Tomcat.

Nếu Dockerfile dùng một **Tomcat server image** rồi COPY WAR vào webapps, Tomcat version do external image cung cấp.

### 22.1. Các nguồn drift

- CI vẫn triển khai artifact cũ sau khi source đã đổi.
- Image tag không immutable.
- Deploy job dùng digest trước đó.
- Một node chưa rollout.
- Build profile CI khác local.
- WAR được deploy lên Tomcat server khác với environment đã test.
- Artifact trong registry không cùng checksum với file vừa xây dựng.

### 22.2. Ghi release metadata để audit

~~~text
service: orders
git_commit: <git-sha>
spring_boot_version: <resolved-version>
tomcat_modules: <resolved-manifest>
artifact_sha256: <checksum>
container_image_digest: <digest>
runtime_mode: embedded-jar | executable-war | external-tomcat-war
deployed_at: <timestamp-with-timezone>
~~~

Đây là mẫu inventory, không phải endpoint Spring Boot/Tomcat có sẵn. Kiểm soát quyền truy cập metadata và không công khai thông tin nhạy cảm nếu không cần.

## 23. Reproducible builds và dependency locking

Quản lý versions cần đạt hai mục tiêu: **đúng** dependency graph theo policy và **tái hiện được** artifact đã được kiểm thử.

### 23.1. Tránh dynamic versions không kiểm soát

Ví dụ kiểu selector không phù hợp với release audit nghiêm ngặt:

~~~text
LATEST
RELEASE
10.1.+
arbitrary version ranges không có lock/policy
~~~

Cùng source nhưng build ở hai thời điểm có thể resolve versions khác nhau.

### 23.2. Các nguồn nên pin

- Spring Boot parent/BOM/plugin versions.
- Tomcat override version khi có.
- Gradle plugins/version catalog/lockfiles khi phù hợp.
- Maven/Gradle build tool/JDK versions.
- Container image digests.
- Artifact checksums và dependency inventory.

### 23.3. SBOM và runtime verification bổ sung cho nhau

SBOM giúp biết những components đã đóng gói; runtime verification giúp biết **process thật** nạp gì. Với external Tomcat, security inventory phải bao gồm container/server installation, không chỉ WAR dependencies.

## 24. Tính năng cần regression test sau khi đổi Tomcat patch

Một phiên bản Tomcat mới hơn có thể thay đổi xử lý input, default bảo mật hoặc cách tương tác với framework. Chọn tests theo tính năng ứng dụng thật dùng:

| Thành phần | Các kiểm tra quan trọng |
|---|---|
| HTTP Connector | URL/header/cookie parsing, keep-alive, timeouts |
| HTTP/2 | TLS/ALPN, request streams, proxy interoperability |
| TLS | Certificate chain, security configuration |
| Servlet | Mapping, filters, async, multipart upload |
| Spring Security | Authentication/session/cookie flow, roles |
| HttpSession | Timeout, expiration, serialization khi cần |
| JSP/EL | JSP compilation, taglib, expression evaluation |
| WebSocket | Handshake, close/reconnect, idle timeout |
| JNDI/JDBC | DataSource lookup, pool borrow/return, transactions |
| Reverse proxy | Forwarded scheme/host, redirect URLs |
| Logging/JMX | Access logs, MBeans, startup errors |
| Lifecycle | Startup, readiness, graceful shutdown |

Không cần chạy JSP tests nếu ứng dụng không sử dụng JSP, nhưng phải biết những đường nào **thật sự thuộc phạm vi**.

### 24.1. Health UP không bảo đảm mọi chức năng tốt

Một endpoint health có thể trả 200 khi:

- WebSocket upgrade hỏng.
- JSP taglib không được tìm thấy.
- Spring Security Filter bị đăng ký sai.
- Session failover lỗi khi node chết.
- Customizer gọi internal Tomcat API không tương thích.

Cần smoke/integration tests theo workflow thật.

### 24.2. Cấu hình embedded khác server.xml external

Spring Boot thường cấu hình embedded Tomcat qua properties/customizers. Copy trực tiếp server.xml của external Tomcat vào project Boot không tự làm những thiết lập đó có hiệu lực. Khi đổi version, kiểm tra các API nội bộ được customizer gọi.

### 24.3. Đo tác động hiệu năng

So bản mới và cũ dưới cùng workload: HTTP RPS, p95/p99, 4xx/5xx, JVM CPU/GC, Connector threads và JDBC pool metrics. Một patch sửa CVE vẫn cần chứng minh không gây regression đáng kể.

## 25. Quy trình nâng Spring Boot patch an toàn

1. Ghi Spring Boot release, Tomcat core và các modules resolved hiện tại.
2. Đọc release notes và advisory của Boot patch đích.
3. Xác nhận JDK/Maven/Gradle/plugin compatibility.
4. Cập nhật parent/BOM/plugin theo project conventions.
5. Đánh giá gỡ override Tomcat cũ nếu BOM mới đã có fix.
6. Resolve lại graph và đối chiếu baseline.
7. Build executable artifact/WAR bằng pipeline chuẩn.
8. Kiểm tra Tomcat JARs trong artifact và runtime metadata.
9. Test HTTP, authentication, session, JNDI/JDBC.
10. Test JSP/WebSocket/TLS/HTTP2 nếu hệ thống sử dụng.
11. Deploy staging trong topology tương đương production.
12. So latency, error rate, resource usage và startup.
13. Rollout từng nhóm nodes cùng health gates.
14. Ghi image digest/sha256, version inventory và quyết định.

### 25.1. Giảm thay đổi đồng thời

Khi chỉ muốn vá Tomcat, tránh cùng lúc thay JDK major, database schema, session store và authentication mechanism nếu không bị bắt buộc. Nếu các thay đổi phải đi chung, mở rộng regression tests và ghi rõ phạm vi.

### 25.2. Tương thích session trong rolling deployment

Hai Spring Boot releases chạy song song có thể trao đổi HttpSession nếu dùng replication/shared store. BOM chỉ quản lý library versions, **không tự đảm bảo object ứng dụng có thể deserialize giữa hai phiên bản WAR/JAR**. Cần versioned DTO, migration hoặc drain plan.

## 26. Override Tomcat patch khẩn cấp

Khi team quyết định override trước khi nâng Boot:

### 26.1. Ghi quyết định và thời hạn

~~~text
Boot release hiện tại:
Tomcat modules/versions hiện tại:
Affected CVE/advisory:
Fixed Tomcat version trong nhánh tương thích:
Lý do chưa thể nâng Boot:
Kế hoạch thử nghiệm:
Owner và ngày rà soát override:
Rollback artifact:
~~~

### 26.2. Chọn một cơ chế đúng build tool

- Maven Boot parent: managed property tomcat.version khi release hỗ trợ.
- Maven BOM import: local explicit dependencyManagement entries.
- Gradle với dependency-management plugin: property override được hỗ trợ.
- Gradle-native BOM: constraints/platform alignment theo Gradle.

Không kỳ vọng Maven-style override sẽ hoạt động với mọi Gradle platform.

### 26.3. Các bước kiểm chứng

~~~text
1. Effective POM / Gradle dependencyInsight
2. Resolved core/websocket/jasper/el versions
3. Packaged artifact entries
4. Running ServerInfo / class origins
5. Servlet/auth/session functional tests
6. JSP/WebSocket nếu sử dụng
7. Load and operational tests
8. Security scanner xác nhận đúng artifact
~~~

### 26.4. Gỡ override đúng lúc

Sau khi Boot patch mới cung cấp fix tương ứng, cân nhắc quay về managed BOM defaults để giảm divergence. Không để override tạm quên trong nhiều release trains.

## 27. Rollback có giới hạn

Rollback một bản nâng Tomcat thường là deploy artifact/image trước đó, nhưng vẫn phải xét:

- Database schema và data migration có tương thích ngược?
- Session serialization giữa bản mới/cũ có tương thích?
- LB/proxy có drain và chuyển request đúng?
- JDK runtime có đổi cùng release không?
- Artifact/image cũ còn được giữ immutable?
- Readiness và nghiệp vụ có được test lại sau rollback?

### 27.1. Điều kiện dừng rollout

~~~text
IF readiness FAIL:
    halt

IF p95 / 5xx vượt quality gates được duyệt:
    halt, investigate, rollback nếu cần

IF session continuity hoặc critical WebSocket/JSP workflow FAIL:
    halt dù basic health trả 200

IF các gates PASS trong đủ thời gian quan sát:
    tiếp tục rollout
~~~

Ngưỡng phải dựa trên SLO của sản phẩm, không có một ngưỡng chung cho mọi dịch vụ.

### 27.2. Không phải state nào cũng đảo ngược được

Một phiên bản mới có thể tạo session object hoặc ghi database records theo schema không còn được bản cũ hiểu. Quay lại binary cũ không tự phục hồi dữ liệu đó; cần migration/compatibility plan.

## 28. Multi-module Maven và nơi đặt dependency management

Một repo có thể có:

~~~text
company-parent/
  pom.xml
  orders-api/
    pom.xml
  orders-domain/
    pom.xml
  orders-integration/
    pom.xml
~~~

**Aggregator POM** liệt kê modules không nhất thiết là **parent POM** mà modules kế thừa. Property đặt tại aggregator không tự hiện trong effective model của module không có parent relationship.

### 28.1. Tập trung chính sách

- Một nơi khai báo Spring Boot parent/BOM version.
- Một policy explicit về Tomcat override.
- Hạn chế child modules tự pin embedded Tomcat khác nhau.
- Runtime graph của module xuất executable artifact là bằng chứng chính.

### 28.2. Domain module không cần mang Tomcat

Một library thuần business như orders-domain không cần phụ thuộc tomcat-embed-core. Embedded server thường nằm trong module web/application. Điều này giảm transitive dependency conflict.

### 28.3. Corporate parent cần quản lý build plugins riêng

Import BOM không tự cấp mọi Maven plugin defaults như Boot parent. Hãy pin/plugin manage Spring Boot Maven plugin và compiler/build plugins theo convention dự án.

## 29. Case study: scanner vẫn báo Tomcat cũ

Giả sử project đã khai báo property tomcat.version mong muốn nhưng scanner tiếp tục tìm thấy vulnerable Tomcat.

### 29.1. Nguyên nhân thường gặp

1. Maven consumer **chỉ import BOM**, property ở consumer không ghi đè imported managed version như dự đoán.
2. Một module khai báo explicit Tomcat version.
3. Corporate parent hoặc Gradle constraint ưu tiên khác.
4. CI tái sử dụng artifact cũ.
5. Image tag/digest vẫn trỏ tới release trước.
6. WAR đang chạy trong external Tomcat chưa được vá.
7. Scanner quét test artifacts không nằm trong deployed runtime.
8. Một dependency JAR còn nằm ở một vị trí packaging khác.

### 29.2. Trình tự chẩn đoán

~~~text
Source declarations
    -> Effective dependency management
    -> Resolved runtime tree
    -> Packaged artifact entries
    -> Container image digest
    -> Running Tomcat ServerInfo / CodeSource
~~~

Không bỏ finding chỉ vì source POM đã đổi; cần chỉ rõ component/version mà **runtime thật** sử dụng.

### 29.3. Bằng chứng hoàn tất

Resolved versions, archive checksum, runtime confirmation, security scan đúng artifact và regression tests là đủ cơ sở kỹ thuật hơn một screenshot property.

## 30. Case study: WebSocket lỗi sau khi nâng core

Một app có Spring WebSocket dùng Tomcat embedded. Team nâng tomcat-embed-core tới patch mới nhưng tomcat-embed-websocket vẫn ở version cũ.

### 30.1. Triệu chứng

- Spring Boot start bình thường.
- HTTP REST tests pass.
- WebSocket handshake/upgrade fail hoặc lỗi khi gửi message.
- Stack trace có method/class/linkage errors.

### 30.2. Điều tra

1. Kiểm tra tất cả Tomcat embedded modules trong runtimeClasspath.
2. So core, websocket, Jasper/EL versions nếu có.
3. Kiểm tra archive chứa JARs nào.
4. Xem stack trace, CodeSource và Tomcat ServerInfo.
5. Align modules theo version được hỗ trợ.
6. Test WebSocket handshake, message, timeout, reconnect.
7. Test HTTP auth/session và startup.
8. Theo dõi bản Spring Boot patch mới để bỏ override.

### 30.3. Rút ra

Dependency management chỉ có ích khi các overrides không phá tổ hợp tương thích. Không lấy việc REST endpoint vẫn chạy làm bằng chứng mọi thư viện Tomcat đã đúng version.

## 31. Thực hành A — tìm phiên bản Tomcat do Spring Boot parent quản lý

**Mục tiêu:** phân biệt managed version và resolved version trong một ứng dụng Spring Boot Maven dùng Tomcat embedded.

### 31.1. Chuẩn bị

Một project Maven Spring Boot Servlet web được phép kiểm thử, dùng parent Spring Boot thuộc nhánh đang hỗ trợ, có dependency starter web và build được bằng JDK phù hợp.

### 31.2. Các bước

1. Ghi Spring Boot parent version từ pom.xml.
2. Xem effective POM để nhận biết dependencyManagement và properties.
3. Dùng Maven dependency:tree để tìm mọi artifact thuộc nhóm org.apache.tomcat.embed.
4. Ghi resolved version của core/websocket và các modules thực sự xuất hiện.
5. Build executable artifact của ứng dụng.
6. Dùng JDK jar tool xem Tomcat JAR entries trong archive.
7. Chạy ứng dụng staging và đọc ServerInfo.
8. So ba nguồn thông tin: **managed**, **resolved**, **packaged/running**.
9. Ghi kết quả và phân tích nếu không trùng nhau.

Các lệnh tham khảo:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
mvn dependency:tree -Dincludes=org.apache.tomcat.embed
mvn package
jar --list --file target/orders-api.jar
~~~

Tên artifact orders-api.jar là ví dụ. File thật có thể mang version/classifier hoặc được tạo theo cấu hình plugin.

### 31.3. Bảng ghi kết quả

| Nguồn | Version Tomcat core | WebSocket | Jasper/EL nếu có | Ghi chú |
|---|---|---|---|---|
| Boot BOM/parent | Điền thực tế | Điền thực tế | Điền thực tế | Managed |
| Maven resolved graph | Điền thực tế | Điền thực tế | Điền thực tế | Selected |
| Executable artifact | Điền thực tế | Điền thực tế | Điền thực tế | Packaged |
| Running JVM | Điền thực tế | Theo code origin | Theo code origin | Actual |

### 31.4. Bài tập phụ: property override

Ở staging, chọn một patch **cùng nhánh, tương thích và đã được duyệt**. Với Boot parent phù hợp, đặt managed Tomcat version property và resolve lại.

Kiểm chứng:

- Property có thực sự đổi effective graph?
- Các module Tomcat cùng được đổi?
- Archive có JAR versions mới?
- App có khởi động và HTTP test thành công?
- WebSocket/JSP nếu dùng có tiếp tục chạy?

**Không deploy thay đổi thử nghiệm này lên production nếu chưa qua quy trình security/support review.**

## 32. Thực hành B — so Maven parent và imported BOM

**Mục tiêu:** nhận ra khác biệt của việc override property trong hai cơ chế Maven.

### 32.1. Project A: kế thừa Boot parent

~~~text
pom.xml
  parent = spring-boot-starter-parent
  dependencies = spring-boot-starter-web
  optional tomcat.version override
~~~

Thực hiện dependency:tree trước và sau thay đổi property trong project đã được xác minh hỗ trợ property override.

### 32.2. Project B: corporate parent + import Boot BOM

~~~text
pom.xml
  parent = company-parent
  dependencyManagement import = spring-boot-dependencies
  dependencies = spring-boot-starter-web
  local property tomcat.version
~~~

Ở project B, chỉ đặt một property trong consumer POM không nhất thiết override version được imported BOM quản lý. Kiểm tra effective POM và dependency:tree.

Sau đó thêm **local explicit dependencyManagement** cho Tomcat artifacts cần đồng bộ và xem graph thay đổi như thế nào.

### 32.3. Những câu hỏi cần giải thích

- Vì sao kết quả hai project có thể khác nhau dù tên property giống nhau?
- DependencyManagement và direct dependency version cái nào có phạm vi khác nhau?
- Khi import hai BOM, làm sao biết version thắng?
- Có cần build plugin configuration riêng khi dùng imported BOM?
- Khi nào nên nâng Boot thay vì override Tomcat?

### 32.4. Tiêu chí PASS

Giải thích được **nguồn version**, chỉ ra artifact được chọn và không còn dùng một property chưa được chứng minh có hiệu lực làm bằng chứng remediation.

## 33. Thực hành C — Gradle dependencyInsight và constraints

**Mục tiêu:** kiểm tra Gradle dependency resolution trong hai kiểu dùng BOM.

### 33.1. Dự án dùng dependency-management plugin

1. Ghi Boot plugin version.
2. Xác nhận io.spring.dependency-management đang áp dụng.
3. Ghi BOM version được import.
4. Dùng dependencyInsight xem tomcat-embed-core.
5. Trong staging, thử managed property override theo cơ chế plugin.
6. Chạy lại dependencyInsight và so resolved versions.

### 33.2. Dự án dùng native platform

1. Xác nhận dependencies block có platform Spring Boot BOM.
2. Dùng dependencyInsight xem nguồn selected version.
3. Thử một **constraint có kiểm soát** cho Tomcat patch tương thích.
4. Xác minh nó có thắng hay bị version constraint khác ảnh hưởng.
5. Không mặc định extra property kiểu Spring dependency-management có hiệu lực ở native platform.

~~~bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency tomcat-embed-core \
  --configuration runtimeClasspath
~~~

Đây là shell Unix; trên Windows dùng Gradle wrapper batch và cú pháp tương ứng.

### 33.3. Cần ghi trong báo cáo

- Requested version.
- Selected version.
- Selection reason/constraint.
- Bản core/websocket/Jasper/EL cuối cùng.
- Artifact contents sau build.
- Integration tests cho chức năng container sử dụng.

## 34. Thực hành D — chứng minh vá được CVE trên đúng runtime

Bối cảnh giả định: team nhận cảnh báo một bản Tomcat embedded nằm trong Spring Boot app bị ảnh hưởng.

### 34.1. Quy trình

1. Xác minh advisory gốc và patch sửa lỗi.
2. Đọc dependency graph hiện tại và xác định app dùng embedded hay external Tomcat.
3. Kiểm tra Boot patch mới có bản Tomcat đã sửa hay không.
4. Chọn nâng Boot hoặc override patch tương thích theo policy.
5. Build lại và kiểm tra artifact checksum.
6. Tạo SBOM/dependency inventory nếu pipeline hỗ trợ.
7. Đọc ServerInfo/runtime class origin.
8. Chạy tests: startup, HTTP, auth/session, JSP/WebSocket khi có.
9. Đo baseline vs post-change errors, latency và tài nguyên.
10. Deploy staging/canary, ghi bằng chứng và close ticket theo quy trình.

### 34.2. Tình huống đối chứng: external WAR

Nếu ứng dụng build WAR với Tomcat provided và chạy trong một external Tomcat server chưa vá, thì nâng Spring Boot BOM của WAR không thay Tomcat server binary.

**Bài thực hành chỉ đạt** khi chỉ ra đúng runtime owner và thực hiện update cho thành phần thực sự chạy.

### 34.3. Không dùng mỗi scanner như oracle

Một scanner có thể có false positive hoặc báo dependency không thuộc runtime path. Cũng có thể scanner không thấy Tomcat external installation vì chỉ được trỏ vào WAR.

Kết luận phải dùng advisory + software inventory + actual runtime evidence + regression test, không chỉ trạng thái một scanner job.

## 35. Bảng chẩn đoán sự cố quản lý version

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| pom.xml có tomcat.version mới nhưng resolved vẫn cũ | Chỉ import BOM hoặc source management khác | Effective POM, dependency:tree |
| Gradle extra property không đổi Tomcat | Dùng native platform thay dependency-management plugin | dependencyInsight, platform/constraints |
| Core mới, WebSocket lỗi | Các Tomcat modules lệch version | Resolved graph, archive, stack trace |
| JSP compile lỗi sau update | Jasper/EL/JSP version không tương thích | Runtime modules, taglib, JSP test |
| Lỗi javax.servlet/jakarta.servlet | Mismatch Boot/Tomcat major hoặc library cũ | Servlet namespace, support matrix |
| Scanner vẫn báo CVE | Artifact/image cũ, wrong runtime, transitive JAR | Image digest, SBOM, ServerInfo |
| WAR deploy lên external Tomcat vẫn bị ảnh hưởng | Container ngoài chưa update | External Tomcat installation version |
| CI và IDE chọn versions khác | Profiles/convention plugins/lockfiles | CI effective graph |
| Health pass nhưng login fail | Session/Auth behavior regression | Cookie, filters, session metrics |
| Chỉ production bị lỗi | JDK/OS/image/proxy/tính năng khác staging | Environment inventory |
| NoSuchMethodError sau override | Library binary mismatch | CodeSource, all Tomcat modules |
| Thay đổi Boot major làm app không khởi động | Java/Servlet/Jakarta migration thiếu | Boot migration guide, imports, filters |
| Một node chạy Tomcat patch cũ | Rollout chưa hoàn tất/image pin sai | Per-node version inventory |
| Rollback không phục hồi session | Session schema/data không tương thích | Serialization/persistence plan |

### 35.1. Quy trình điều tra ngắn

1. Xác định lỗi thuộc **dependency resolution**, **packaging** hay **runtime compatibility**.
2. Xác định mode embedded/external.
3. In all Tomcat module versions và version source.
4. So archive/image với runtime.
5. Chạy integration test cho tính năng lỗi.
6. Sửa tại điểm điều khiển version thích hợp.
7. Chạy lại pipeline và ghi bằng chứng.

Không thêm trực tiếp các Tomcat JAR vào nhiều nơi như một cách "đảm bảo luôn có" vì có thể tạo classloader conflicts.

## 36. Checklist production cho Spring Boot/Tomcat dependency management

- [ ] Biết rõ runtime là embedded executable JAR, executable WAR hay external Tomcat WAR.
- [ ] Có một Spring Boot release train được hỗ trợ làm baseline.
- [ ] Spring Boot parent/BOM/plugin versions được pin phù hợp.
- [ ] Các embedded Tomcat modules không bị version lệch ngoài ý muốn.
- [ ] Không pin core riêng rồi bỏ quên WebSocket/Jasper/EL đang dùng.
- [ ] Maven parent property override và Maven imported BOM override được phân biệt.
- [ ] Gradle dependency-management property và Gradle-native platform được phân biệt.
- [ ] Không dùng dynamic versions không có chính sách locking.
- [ ] Maven effective POM hoặc Gradle dependencyInsight được lưu làm bằng chứng.
- [ ] Runtime dependency graph được kiểm tra trong CI chính thức.
- [ ] Archive JAR/WAR chứa đúng modules và versions.
- [ ] Runtime ServerInfo và class origin đã được xác minh nếu cần.
- [ ] Có artifact checksum và container image digest immutable.
- [ ] External Tomcat/base image được audit riêng nếu ứng dụng deploy WAR.
- [ ] Security advisory được đánh giá theo component và affected version thật.
- [ ] Ưu tiên Spring Boot patch trước khi override riêng Tomcat nếu khả thi.
- [ ] Overrides có owner, lý do, expiry/review và kế hoạch bỏ override.
- [ ] Support matrix Boot/Tomcat/JDK/Servlet được tôn trọng.
- [ ] Không trộn javax.servlet và jakarta.servlet không tương thích.
- [ ] Spring Security, JSP/EL, WebSocket, Connector được test khi sử dụng.
- [ ] Session/JNDI/TLS/proxy/logging/monitoring được test theo impact.
- [ ] Staging phản ánh topology/cấu hình production.
- [ ] Có baseline p95/p99/5xx/resource trước nâng cấp.
- [ ] Canary/rolling rollout có readiness và functional gates.
- [ ] Có test session continuity khi mixed-version rollout.
- [ ] Có rollback artifact/image và kế hoạch dữ liệu tương thích.
- [ ] Không đóng security ticket chỉ vì property đã đổi.
- [ ] Có SBOM/dependency inventory và evidence cho runtime cuối.
- [ ] Không chạy build/QA/publish ngoài phạm vi workflow được giao.

## 37. Tổng kết

Quản lý **phiên bản Tomcat theo cơ chế dependency management của Spring Boot** không chỉ là chọn một chuỗi số trong POM hoặc build.gradle. Cần hiểu bốn tầng liên tiếp:

~~~text
Spring Boot release / BOM
          |
          v
Maven/Gradle resolved dependency graph
          |
          v
Executable JAR/WAR hoặc external Tomcat installation
          |
          v
JVM runtime nạp Tomcat modules thực tế
~~~

Những nguyên tắc cần nhớ:

1. **Ưu tiên Spring Boot-managed Tomcat** vì BOM/parent chọn một tập dependencies có quan hệ tương thích; tránh tự pin core, websocket, Jasper và EL ở những patches khác nhau.
2. **Maven parent và imported BOM không có cùng cơ chế property override.** Đặc biệt, property trong consumer POM không tự ghi đè mọi version của một BOM đã import.
3. **Gradle dependency-management plugin và native platform có cách resolution khác nhau.** Kiểm tra runtimeClasspath/dependencyInsight thay vì đoán.
4. **Nâng Spring Boot patch thường là đường cập nhật an toàn hơn** nếu đã có Tomcat security fix tương ứng. Override tạm cần theo đúng nhánh, kiểm thử và có thời hạn.
5. **Embedded Tomcat và external Tomcat có runtime owner khác nhau.** Thay BOM của WAR không thể tự vá một Tomcat server ngoài.
6. **Version source khác version đang chạy.** Phải đối chiếu effective graph, artifact contents, image digest và runtime ServerInfo.
7. **Regression tests quyết định độ an toàn** của version change, đặc biệt với Servlet, security/session, WebSocket, JSP/EL, JNDI, TLS, logging và HTTP Connector.

Một release Spring Boot/Tomcat chỉ nên được coi là quản lý phiên bản tốt khi đội vận hành **giải thích được nguồn Tomcat version, chứng minh đúng các module được đóng gói và chạy, và có bằng chứng kiểm thử rằng phiên bản mới vừa khắc phục rủi ro vừa duy trì chất lượng dịch vụ production**.






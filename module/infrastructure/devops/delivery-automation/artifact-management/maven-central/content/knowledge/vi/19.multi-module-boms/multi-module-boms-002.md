# Giữ tọa độ và quan hệ phụ thuộc đúng giữa các mô-đun

Một thư viện JVM nhiều mô-đun thường phát hành nhiều artifact có liên hệ với nhau: API, core, adapter, integration và một BOM gom các phiên bản tương thích. Nếu mỗi mô-đun tự khai báo groupId, artifactId, version và dependency theo cách riêng, người dùng có thể tải nhầm phiên bản, thiếu module cần thiết hoặc gặp lỗi khi Maven resolve parent POM. Một cấu trúc đa mô-đun tốt phải giữ tọa độ nhất quán, thể hiện đúng quan hệ phụ thuộc và công bố đủ các POM mà consumer cần.

Trong chương **Đa mô-đun và BOM** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này giải thích cách tổ chức Maven reactor, phân biệt aggregator, parent POM và BOM, quản lý version giữa các artifact, phát hành chúng thành một bộ nhất quán và xác minh từ dự án tiêu thụ độc lập.

## 1. Mô hình một thư viện nhiều mô-đun

Giả sử Acme phát triển bộ thư viện Retry Client gồm:

- **retry-api**: giao diện công khai và các kiểu dữ liệu.
- **retry-core**: phần triển khai cốt lõi, phụ thuộc vào retry-api.
- **retry-http**: tích hợp HTTP, phụ thuộc vào retry-core.
- **retry-bom**: BOM quản lý phiên bản tương thích của các artifact.
- **acme-parent**: POM cha dùng chung cấu hình build và version cho các module.

Một bộ tọa độ release có thể là:

| Vai trò | groupId | artifactId | version | packaging |
| --- | --- | --- | --- | --- |
| Parent POM | com.acme.platform | acme-parent | 1.6.0 | pom |
| API | com.acme.platform | retry-api | 1.6.0 | jar |
| Core | com.acme.platform | retry-core | 1.6.0 | jar |
| HTTP adapter | com.acme.platform | retry-http | 1.6.0 | jar |
| BOM | com.acme.platform | retry-bom | 1.6.0 | pom |

Sơ đồ quan hệ:

~~~mermaid
flowchart TD
    P[acme-parent:1.6.0] --> A[retry-api:1.6.0]
    P --> C[retry-core:1.6.0]
    P --> H[retry-http:1.6.0]
    P --> B[retry-bom:1.6.0]
    C --> A
    H --> C
    H --> A
    B -. quản lý version .-> A
    B -. quản lý version .-> C
    B -. quản lý version .-> H
    U[Consumer application] --> B
    U --> H
~~~

Parent POM cung cấp cấu hình và giá trị được kế thừa. BOM cung cấp version dependency cho consumer. Các module JAR chứa mã thực thi và dependency thực sự. Ba vai trò này có thể được đặt trong cùng một repository Git, nhưng không nên xem chúng là cùng một khái niệm.

## 2. Phân biệt aggregation, inheritance và dependency

Maven hỗ trợ nhiều quan hệ giữa các project. Cần hiểu chính xác từng quan hệ để không nhầm thứ tự build với quan hệ kế thừa hay dependency runtime.

| Quan hệ | Cách khai báo | Tác dụng | Có tự thêm dependency vào consumer không? |
| --- | --- | --- | --- |
| **Aggregation** | Phần tử modules trong POM aggregator | Gom nhiều project vào một Maven reactor để build theo một lần gọi Maven. | Không. |
| **Inheritance** | Phần tử parent trong POM con | Kế thừa properties, dependencyManagement, pluginManagement và cấu hình POM được kế thừa. | Không tự thêm mọi module anh em. |
| **Project dependency** | Phần tử dependencies | Tạo quan hệ phụ thuộc giữa các artifact và tham gia dependency graph. | Có, theo scope và quy tắc dependency bắc cầu. |
| **Dependency management** | Phần tử dependencyManagement | Quản lý version/scope/exclusions cho dependency khi được khai báo ở nơi khác. | Không. |
| **BOM import** | Dependency có type pom và scope import trong dependencyManagement | Nhập các mục dependency management từ BOM khác. | Không tự thêm các artifact được liệt kê trong BOM. |

Một POM có thể vừa là aggregator vừa là parent. Nhưng hai vai trò này độc lập:

- Aggregator liệt kê module bằng đường dẫn tương đối trong phần modules.
- Parent được module con tham chiếu qua tọa độ parent.
- Một POM chỉ dùng để gom reactor không nhất thiết phải được công bố lên Maven Central.
- Nếu POM con công khai tham chiếu một parent POM, consumer bên ngoài phải có thể resolve parent đó từ repository hoặc từ một nguồn parent hợp lệ khác.

Maven reactor thu thập các project, sắp xếp build order và build theo thứ tự phụ thuộc. Reactor nhận diện quan hệ dependency giữa module, parent module và một số quan hệ plugin/build extension; chỉ khai báo một dependency trong dependencyManagement không tự tạo quan hệ build order. Vì vậy, nếu module B thực sự cần module A để compile, hãy khai báo dependency thực tế giữa B và A.

## 3. Parent POM: nơi chia sẻ cấu hình và version

Parent POM thường có packaging pom. Nó giúp nhiều module dùng chung:

- groupId và version.
- properties như Java release, encoding và version plugin.
- dependencyManagement cho dependency nội bộ và bên thứ ba.
- pluginManagement và cấu hình plugin dùng chung.
- thông tin license, SCM và developer nếu phù hợp.

Ví dụ parent POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>acme-parent</artifactId>
    <version>1.6.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>retry-api</module>
        <module>retry-core</module>
        <module>retry-http</module>
        <module>retry-bom</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>retry-api</artifactId>
                <version>1.6.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>retry-core</artifactId>
                <version>1.6.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>retry-http</artifactId>
                <version>1.6.0</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.4</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

Ví dụ dùng version 1.6.0 để đồng bộ các module trong cùng release. Khi module con kế thừa parent, nó có thể dùng groupId/version đã kế thừa và chỉ cần khai báo artifactId cùng dependency thực tế.

POM con retry-core:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-parent</artifactId>
        <version>1.6.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>retry-core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-api</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

Dependency retry-api không cần khai báo version vì parent quản lý version trong dependencyManagement. Nó vẫn phải nằm trong dependencies để tạo quan hệ compile/runtime thực tế. Nếu chỉ có dependencyManagement mà không có dependencies, retry-core sẽ không tự phụ thuộc retry-api.

### Parent POM phải được phát hành khi nào?

Nếu POM xuất bản của retry-core chứa phần parent tham chiếu acme-parent:1.6.0, Maven consumer bên ngoài cần tải được POM cha đó. Đặt parent trong cùng Git repository hoặc dùng relativePath chỉ giúp build trong workspace có cấu trúc tương ứng; nó không cung cấp parent POM cho người dùng đã tải dependency từ Maven Central.

Vì vậy, khi child POM kế thừa parent công khai, phải phát hành parent POM với đúng tọa độ và version mà child tham chiếu. Nếu không muốn consumer phụ thuộc parent build nội bộ, có thể cấu hình quá trình xuất bản để tạo POM độc lập/flatten phù hợp, nhưng phải kiểm tra POM cuối cùng được phân phối và bảo toàn dependency metadata cần thiết.

## 4. BOM: quản lý phiên bản dependency cho consumer

BOM (Bill of Materials) là một POM có packaging pom, thường tập trung vào dependencyManagement. Nó cung cấp bộ version được khuyến nghị cho các artifact thuộc cùng một nền tảng hoặc thư viện.

Ví dụ BOM cho Acme:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>retry-bom</artifactId>
    <version>1.6.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>retry-api</artifactId>
                <version>1.6.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>retry-core</artifactId>
                <version>1.6.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>retry-http</artifactId>
                <version>1.6.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

BOM không chứa JAR và không tự kéo retry-api, retry-core hoặc retry-http vào classpath. Nó chỉ cho Maven biết version nào sẽ được dùng khi consumer khai báo các dependency đó.

Consumer import BOM trong dependencyManagement:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-bom</artifactId>
            <version>1.6.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>retry-http</artifactId>
    </dependency>
</dependencies>
~~~

Consumer chỉ khai báo version của BOM một lần. Các dependency nằm trong BOM có thể bỏ version nếu không bị ghi đè bởi dependencyManagement khác hoặc khai báo version trực tiếp.

### BOM import không phải parent inheritance

Khi import BOM:

- Maven nhập các mục dependencyManagement được BOM công bố.
- Maven không kế thừa properties, build plugins, pluginManagement, profiles hay repositories từ BOM như khi dùng parent.
- BOM không tự thêm các artifact được liệt kê vào dependencies.
- Consumer vẫn phải khai báo các dependency mà ứng dụng thực sự sử dụng.

Một project có thể vừa dùng parent POM để kế thừa cấu hình build, vừa import một hoặc nhiều BOM để quản lý dependency version. Đây là hai cơ chế bổ trợ nhau.

## 5. Quan hệ giữa module dependency và BOM entry

Có ba lớp thông tin phải đồng bộ:

1. **Build graph:** module nào cần module nào để compile/test/package.
2. **Published POM:** dependency nào consumer cần resolve khi sử dụng artifact.
3. **BOM:** version nào được khuyến nghị khi consumer chọn các module của bộ thư viện.

Ví dụ:

| Artifact | Build dependency | Dependency được ghi trong POM | BOM quản lý |
| --- | --- | --- | --- |
| retry-api | Không phụ thuộc module Acme khác | Có thể không có dependency nội bộ | Version 1.6.0 |
| retry-core | retry-api | retry-api:1.6.0 | Version 1.6.0 |
| retry-http | retry-core và retry-api | retry-core:1.6.0; các dependency runtime khác | Version 1.6.0 |
| retry-bom | Không cần JAR module để tạo BOM | dependencyManagement entries | Quản lý retry-api/core/http |

Không phải mọi module phải phụ thuộc trực tiếp vào mọi module khác. Ví dụ retry-http có thể chỉ khai báo retry-core; nếu retry-core công khai dependency compile tới retry-api thì Maven có thể resolve retry-api theo dependency bắc cầu. Tuy nhiên, BOM vẫn có thể liệt kê retry-api để consumer nào cần dùng API trực tiếp cũng có version đồng bộ.

### Dependency management không thay thế dependency thật

Ví dụ sai thường gặp:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-api</artifactId>
            <version>1.6.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Đoạn trên chỉ quản lý version. Nó không làm module hiện tại phụ thuộc retry-api. Nếu source code import lớp từ retry-api, module cần khai báo dependency trong dependencies.

Tương tự, BOM chỉ quản lý version. Consumer phải khai báo dependency thực tế trong dependencies hoặc cấu hình tương ứng của Gradle.

## 6. Giữ GAV nhất quán qua các mô-đun

GAV gồm groupId, artifactId và version. Trong một bộ thư viện đa mô-đun, cần đặt quy tắc rõ ràng:

- **groupId:** dùng cùng namespace đã xác minh cho các artifact thuộc cùng sản phẩm, trừ khi có lý do tổ chức rõ ràng để tách group.
- **artifactId:** duy nhất, mô tả vai trò module và ổn định giữa các release.
- **version:** theo chính sách tương thích; các module được thiết kế phát hành cùng nhau thường dùng cùng version.
- **packaging:** JAR cho module chứa mã; POM cho parent/BOM.
- **classifier:** chỉ dùng cho biến thể bổ trợ như sources, javadoc hoặc artifact chuyên biệt; không dùng classifier thay thế module độc lập.

Ví dụ tọa độ:

~~~text
com.acme.platform:retry-api:1.6.0
com.acme.platform:retry-core:1.6.0
com.acme.platform:retry-http:1.6.0
com.acme.platform:retry-bom:1.6.0
~~~

Cần tránh các trường hợp:

- Một module dùng groupId khác do khai báo nhầm hoặc thiếu parent.
- POM retry-http tham chiếu retry-core:1.5.0 trong khi release đang phát hành là 1.6.0.
- BOM quản lý retry-core:1.6.0 nhưng dependency bắc cầu hoặc metadata lại kéo version không tương thích.
- Parent POM ở version 1.6.0 nhưng child tham chiếu 1.5.0.
- Module bị đổi artifactId mà BOM hoặc tài liệu consumer vẫn dùng tọa độ cũ.
- Một release POM còn chứa dependency SNAPSHOT.

### Chọn chiến lược version

**Một version chung cho cả bộ** phù hợp khi các module có cùng nhịp phát hành và cần phối hợp chặt. Cập nhật một module có thể dẫn tới phát hành lại BOM và các module liên quan theo release train.

**Version riêng cho từng module** phù hợp khi module có vòng đời độc lập. Tuy nhiên, BOM phải chỉ rõ tổ hợp version đã được kiểm thử, và release notes cần nói rõ phiên bản module nào tương thích với nhau.

Không bắt buộc mọi artifact trong một hệ sinh thái phải có cùng version. Điều quan trọng là các quan hệ dependency và BOM phản ánh chính xác bộ version đã được kiểm tra. Nếu module có version riêng, không dùng cùng một property version cho mọi dependency nội bộ; quản lý từng version bằng property hoặc BOM rõ ràng.

## 7. Tổ chức Maven reactor và build đúng thứ tự

Một repository đa mô-đun có thể có cấu trúc:

~~~text
retry-client/
├── pom.xml
├── retry-api/
│   └── pom.xml
├── retry-core/
│   └── pom.xml
├── retry-http/
│   └── pom.xml
└── retry-bom/
    └── pom.xml
~~~

Root POM liệt kê module:

~~~xml
<modules>
    <module>retry-api</module>
    <module>retry-core</module>
    <module>retry-http</module>
    <module>retry-bom</module>
</modules>
~~~

Khi chạy từ root:

~~~bash
mvn clean verify
~~~

Maven reactor thu thập các module và sắp xếp theo quan hệ thực tế. Nếu retry-core phụ thuộc retry-api, reactor build retry-api trước retry-core ngay cả khi thứ tự liệt kê trong modules khác.

Các lệnh hữu ích:

| Lệnh | Tác dụng |
| --- | --- |
| mvn -pl retry-core -am verify | Build retry-core cùng các module mà nó cần trong reactor. |
| mvn -pl retry-http -am verify | Build retry-http và các dependency module liên quan. |
| mvn -pl retry-core -amd verify | Build retry-core cùng các module phụ thuộc vào nó. |
| mvn -pl retry-api,retry-core -am verify | Chọn nhiều module và build các dependency cần thiết. |
| mvn --resume-from retry-core verify | Tiếp tục reactor từ module được chỉ định sau khi xử lý lỗi. |

Không dùng dependencyManagement để mong reactor tự biết thứ tự module. Reactor sorting dựa trên các quan hệ project thực tế, không phải mục quản lý version đơn thuần.

## 8. Phát hành parent, BOM và module thành một bộ

Central Publisher Portal nhận bundle theo Maven Repository Layout. Một release đa mô-đun có thể chứa nhiều component trong cùng bundle: parent POM, BOM POM, JAR của từng module, sources/Javadoc và các file chữ ký/checksum tương ứng.

Ví dụ cây file sau khi staging:

~~~text
com/acme/platform/
├── acme-parent/1.6.0/
│   ├── acme-parent-1.6.0.pom
│   └── acme-parent-1.6.0.pom.asc
├── retry-api/1.6.0/
│   ├── retry-api-1.6.0.pom
│   ├── retry-api-1.6.0.pom.asc
│   ├── retry-api-1.6.0.jar
│   └── retry-api-1.6.0.jar.asc
├── retry-core/1.6.0/
│   ├── retry-core-1.6.0.pom
│   ├── retry-core-1.6.0.pom.asc
│   ├── retry-core-1.6.0.jar
│   └── retry-core-1.6.0.jar.asc
├── retry-http/1.6.0/
│   ├── retry-http-1.6.0.pom
│   ├── retry-http-1.6.0.pom.asc
│   ├── retry-http-1.6.0.jar
│   └── retry-http-1.6.0.jar.asc
└── retry-bom/1.6.0/
    ├── retry-bom-1.6.0.pom
    └── retry-bom-1.6.0.pom.asc
~~~

Đây là ví dụ rút gọn; bundle thực tế cần các file bổ trợ, checksum và metadata theo requirements hiện hành. BOM và parent là POM artifact, không có JAR runtime.

### Cấu hình Central Publishing Maven Plugin

Plugin có thể được đặt trong parent POM để các module kế thừa cấu hình publish:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>0.12.0</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
                <autoPublish>false</autoPublish>
                <waitUntil>validated</waitUntil>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Maven settings chứa Portal user token trong server ID central. Khi chạy từ root:

~~~bash
mvn clean deploy
~~~

Plugin stage các artifact của reactor, tạo bundle và upload lên Portal. Sau đó nhóm review deployment và publish theo chính sách. Plugin không tự tạo mọi prerequisite: sources/Javadoc, chữ ký GPG và metadata POM vẫn phải được chuẩn bị; checksum có thể được plugin tạo theo cấu hình.

### Chỉ phát hành module thay đổi

Nếu parent, retry-api và retry-core đã được phát hành ở version 1.6.0, sau đó chỉ retry-http có thay đổi và phát hành version 1.6.1, không nên gửi lại component version 1.6.0 như thể có thể ghi đè.

Central Publishing Maven Plugin có tùy chọn **ignorePublishedComponents** để bỏ qua component đã được publish trước đó khi tạo bundle multi-module. Tùy chọn **skipPublishing** có thể loại module cụ thể khỏi bundle. Cần kiểm tra bundle đầu ra để bảo đảm các module mới/đã thay đổi có mặt và mọi dependency/parent/BOM cần thiết đã tồn tại trên repository.

Không dùng skipPublishing để bỏ một parent POM mà child POM công khai vẫn tham chiếu tới một version chưa từng được phát hành. Nếu parent version đã có sẵn trên Central, có thể không cần gửi lại; nếu chưa có, phải phát hành nó hoặc điều chỉnh POM con để không tham chiếu một tọa độ không thể resolve.

## 9. BOM versioning và thứ tự phát hành

BOM là một component độc lập có GAV riêng. Nó phải được publish để consumer có thể import. Việc BOM nằm trong cùng repository hoặc cùng reactor với các JAR không làm nó tự xuất hiện trên Maven Central nếu module BOM bị bỏ khỏi bundle.

Một quy trình release đồng bộ có thể là:

1. Chốt version của parent, modules và BOM.
2. Kiểm tra các dependency nội bộ trong POM đều trỏ tới version dự kiến.
3. Tạo BOM với các version đã được kiểm thử.
4. Build tất cả module và test dependency graph.
5. Tạo POM, JAR, sources/Javadoc và chữ ký.
6. Stage parent, BOM và các module cần phát hành.
7. Kiểm tra bundle có đủ tọa độ và không có version trùng đã publish.
8. Upload, chờ validation và publish.
9. Dùng một consumer độc lập import BOM và resolve các module.
10. Ghi lại release matrix và bằng chứng.

Nếu BOM và các JAR được gửi trong cùng một bundle, Portal xử lý deployment như một đơn vị. Nếu phát hành riêng, hãy bảo đảm mọi tọa độ mà BOM quản lý đã tồn tại hoặc sẽ được công bố trước khi consumer dùng BOM. Không công bố BOM trỏ tới một version module chưa có trên repository.

### Khi module có version độc lập

Ví dụ BOM 2.0.0 quản lý:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-api</artifactId>
            <version>2.1.0</version>
        </dependency>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-core</artifactId>
            <version>2.0.3</version>
        </dependency>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-http</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

BOM có version 2.0.0 nhưng không bắt buộc mọi module phải cùng version 2.0.0. Release matrix cần chỉ rõ các version đã được kiểm thử cùng nhau. Khi API module thay đổi tương thích, nhóm có thể cập nhật BOM mà không nhất thiết phát hành lại mọi JAR, miễn là các tọa độ đã tham chiếu tồn tại và tương thích.

## 10. Gradle multi-project và Java Platform BOM

Trong Gradle, multi-project build được khai báo trong settings.gradle.kts:

~~~kotlin
rootProject.name = "retry-client"

include(
    ":retry-api",
    ":retry-core",
    ":retry-http",
    ":retry-bom"
)
~~~

Root project có thể chia sẻ group và version cho các subproject:

~~~kotlin
allprojects {
    group = "com.acme.platform"
    version = "1.6.0"
}
~~~

Module retry-core khai báo dependency project:

~~~kotlin
dependencies {
    api(project(":retry-api"))
}
~~~

Module retry-http có thể khai báo:

~~~kotlin
dependencies {
    implementation(project(":retry-core"))
}
~~~

Quan hệ project dependency vừa cung cấp classpath vừa giúp Gradle xác định task build cần chạy. Tọa độ được publish của các project sẽ chuyển thành Maven GAV theo group, name và version.

### Tạo BOM bằng Java Platform Plugin

Gradle cung cấp plugin **java-platform** để tạo một platform chỉ chứa dependency constraints. Platform không chứa source hoặc binary JAR; nó được dùng để quản lý version và có thể publish thành Maven BOM.

Ví dụ build.gradle.kts trong module retry-bom:

~~~kotlin
plugins {
    id("java-platform")
    id("maven-publish")
}

group = "com.acme.platform"
version = "1.6.0"

dependencies {
    constraints {
        api("com.acme.platform:retry-api:1.6.0")
        api("com.acme.platform:retry-core:1.6.0")
        api("com.acme.platform:retry-http:1.6.0")
        api("org.slf4j:slf4j-api:2.0.16")
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenBom") {
            from(components["javaPlatform"])
            artifactId = "retry-bom"
        }
    }
}
~~~

Java Platform Plugin tạo dependency constraints; các constraints chỉ điều chỉnh version nếu dependency tương ứng xuất hiện trong graph, không tự thêm mọi module vào graph. Khi publish component javaPlatform bằng maven-publish, Gradle tạo POM BOM có dependencyManagement tương ứng.

Không áp dụng đồng thời java-platform và java/java-library trong cùng một project. Một project platform đại diện tập constraints, còn project Java/Java Library tạo binary component.

Consumer Gradle:

~~~kotlin
dependencies {
    implementation(platform("com.acme.platform:retry-bom:1.6.0"))
    implementation("com.acme.platform:retry-http")
}
~~~

Có thể dùng **enforcedPlatform** khi muốn buộc version do platform quy định trong phạm vi phù hợp. Tuy nhiên, enforced constraints có thể ảnh hưởng mạnh tới dependency resolution của consumer; chỉ dùng khi chính sách tương thích yêu cầu và đã hiểu tác động bắc cầu. Thông thường platform() là lựa chọn mềm hơn.

### BOM và Gradle Version Catalog khác nhau

Version Catalog giúp build Gradle đặt alias và version trong file libs.versions.toml. Nó là cơ chế cấu hình build của Gradle; không tự tạo một BOM Maven công khai cho các dự án Maven khác.

Java Platform component có thể publish thành BOM để Maven và Gradle consumer cùng sử dụng. Gradle còn có thể phát hành Gradle Module Metadata bổ sung thông tin platform. Nếu mục tiêu là cung cấp version alignment cho nhiều dự án consumer, cần publish platform/BOM; không chỉ commit Version Catalog vào repository.

## 11. Kiểm tra POM và BOM được phát hành thực tế

Không chỉ kiểm tra POM nguồn. Cần xem POM sau khi Maven/Gradle tạo publication, sau khi flatten hoặc sau khi plugin staging bundle.

Các điểm cần xác minh:

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Parent | Tọa độ parent đúng; parent POM đã được công bố nếu consumer cần resolve. |
| GAV module | groupId, artifactId và version khớp release matrix. |
| Dependency nội bộ | POM tham chiếu đúng version module, không còn SNAPSHOT hoặc version cũ ngoài ý muốn. |
| Dependency management | BOM quản lý đúng GAV, type và classifier cần thiết. |
| BOM packaging | BOM có packaging pom và dependencyManagement; không mong BOM tạo JAR. |
| Dependency thật | Module có dependencies cho các thư viện mà source/runtime thực sự cần. |
| Plugin/build config | Không kỳ vọng consumer BOM import nhận pluginManagement hoặc build config của parent. |
| Namespace | Tất cả groupId nằm trong phạm vi namespace đã xác minh và account có quyền. |
| Bundle | Parent, BOM và module cần publish đều có mặt trong bundle đúng Maven Repository Layout. |
| Signature/checksum | Các tệp triển khai có chữ ký/checksum theo yêu cầu Central. |

Lệnh hữu ích:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
mvn -pl retry-http -am dependency:tree
mvn -pl retry-http -am verify
~~~

Đối với BOM, kiểm tra file POM sinh ra trong publication/bundle. Đừng chỉ dựa vào effective POM của parent; BOM xuất bản là một artifact riêng có tọa độ và nội dung dependencyManagement riêng.

## 12. Kiểm chứng bằng consumer độc lập

Một bộ multi-module có thể build thành công trong reactor nhờ các module nhìn thấy nhau trong workspace. Điều đó chưa chứng minh các POM đã publish đủ để consumer bên ngoài resolve.

Tạo một consumer project nằm ngoài repository của thư viện và import BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-bom</artifactId>
            <version>1.6.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>retry-http</artifactId>
    </dependency>
</dependencies>
~~~

Chạy với local repository Maven riêng:

~~~bash
mvn -B -ntp \
  -Dmaven.repo.local=.m2-acme-consumer \
  dependency:tree

mvn -B -ntp \
  -Dmaven.repo.local=.m2-acme-consumer \
  clean verify
~~~

Consumer độc lập phải tải được:

- BOM POM.
- Parent POM nếu POM module kế thừa parent đó.
- JAR và POM của module được khai báo.
- Các dependency bắc cầu và dependency runtime.

Nếu muốn kiểm tra Gradle consumer, khai báo platform:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation(platform("com.acme.platform:retry-bom:1.6.0"))
    implementation("com.acme.platform:retry-http")
}
~~~

Sau đó xem dependency graph:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew clean test
~~~

Nếu consumer chỉ chạy được khi dùng local Maven repository của publisher, có thể POM parent/BOM hoặc module dependency chưa được công bố đúng. Consumer sạch là phép thử quan trọng để phát hiện tham chiếu nội bộ hoặc artifact còn thiếu.

## 13. Các lỗi thường gặp khi phát hành multi-module và BOM

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Child POM không resolve parent | Parent POM chưa publish hoặc version trong parent reference sai. | Publish đúng parent GAV hoặc tạo POM phát hành độc lập có chủ đích. |
| BOM import thành công nhưng dependency không xuất hiện | BOM chỉ quản lý version, không thêm artifact vào dependencies. | Consumer khai báo dependency thực tế trong dependencies. |
| Dependency thiếu version dù đã import BOM | GAV/type/classifier không khớp entry trong dependencyManagement hoặc BOM không đúng version. | Kiểm tra BOM POM và identity của dependency. |
| Maven reactor build sai thứ tự | Module dependency thực tế chưa khai báo; chỉ có dependencyManagement. | Khai báo dependencies giữa module cần thiết. |
| Một module kéo version nội bộ cũ | POM module hoặc BOM đang tham chiếu version khác release matrix. | Kiểm tra POM thực tế, dependency tree và BOM. |
| Central validation báo component đã tồn tại | Bundle gửi lại version bất biến đã publish. | Dùng ignorePublishedComponents/skipPublishing có chủ đích và kiểm tra bundle. |
| BOM không có trong Central | Module BOM bị skip hoặc không được stage. | Kiểm tra reactor/module selection và bundle ZIP. |
| Consumer Maven dùng được nhưng Gradle không đúng version | Platform constraints/Gradle metadata hoặc enforcedPlatform chưa được hiểu đúng. | Kiểm tra POM BOM, Gradle Module Metadata và dependency insight. |
| Version Catalog hoạt động nội bộ nhưng Maven consumer không có BOM | Version Catalog không phải artifact BOM được publish. | Tạo và publish Maven BOM hoặc Gradle Java Platform. |
| Parent POM bị bỏ khỏi bundle | Parent đã được publish trước đó hoặc bị skip nhầm. | Xác nhận parent GAV có thể tải được từ repository công khai. |
| POM release chứa SNAPSHOT | Module/BOM dependency chưa được chuyển sang release version. | Kiểm tra dependencyManagement và dependency tree trước release. |
| BOM trỏ tới module chưa tồn tại | BOM được publish trước module hoặc version sai. | Publish module trước/cùng bundle và consumer-test sau release. |

## 14. Bài thực hành: phát hành bộ thư viện Acme 1.6.0

Nhóm Acme có các module:

~~~text
retry-api
retry-core
retry-http
retry-bom
~~~

Các module dùng groupId com.acme.platform. retry-core phụ thuộc retry-api; retry-http phụ thuộc retry-core. BOM cần quản lý version cho cả ba module. Parent POM acme-parent:1.6.0 cung cấp compiler config và dependencyManagement cho test.

Trong lần release, nhóm gặp các vấn đề:

- retry-core POM tham chiếu parent acme-parent:1.6.0, nhưng parent chưa có trên Maven Central.
- retry-bom đã khai báo retry-api/core/http trong dependencyManagement.
- Consumer import BOM nhưng quên khai báo retry-http trong dependencies.
- CI dùng -pl retry-http mà không có -am nên local build không có module phụ thuộc.
- Bundle release chứa retry-api:1.6.0 đã publish từ trước và Portal báo component đã tồn tại.

**Câu hỏi:**

1. Vì sao parent POM cần được publish?
2. Vì sao BOM import không tự đưa retry-http vào classpath?
3. Câu lệnh nào giúp build retry-http cùng các module phụ thuộc trong reactor?
4. Cần làm gì với retry-api đã publish?
5. Những gì cần kiểm tra trong consumer project sau release?

**Hướng giải:**

1. POM retry-core tham chiếu parent theo tọa độ. Consumer ngoài workspace phải tải được parent POM từ repository; relativePath không cung cấp parent cho người dùng bên ngoài.
2. dependencyManagement chỉ quản lý version/scope/exclusion. Consumer phải khai báo retry-http trong dependencies.
3. Dùng mvn -pl retry-http -am verify để build module được chọn và các module reactor mà nó cần.
4. Không ghi đè retry-api:1.6.0. Nếu component đã tồn tại và nội dung đúng, loại nó khỏi bundle mới bằng cơ chế phù hợp như ignorePublishedComponents; kiểm tra retry-core/retry-http/BOM vẫn tham chiếu đúng tọa độ đã tồn tại.
5. Import retry-bom:1.6.0, khai báo retry-http không cần version, dùng local repository sạch, kiểm tra parent/BOM/JAR/dependency bắc cầu tải được và chạy test compile/runtime.

## 15. Checklist nghiệm thu bộ multi-module/BOM

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Module graph | Quan hệ project dependency được khai báo đúng; reactor build đúng thứ tự. |
| Aggregator | Danh sách modules đúng với các project được build/release. |
| Parent | Parent GAV và version đúng; parent POM có thể resolve nếu child POM tham chiếu. |
| BOM | Packaging pom, dependencyManagement đầy đủ và tọa độ BOM được xác định rõ. |
| GAV | GroupId nằm trong namespace; artifactId ổn định; version tuân theo release matrix. |
| Module dependency | POM khai báo dependency thật, không chỉ dependencyManagement. |
| BOM entries | Mỗi entry trỏ tới module/version đã tồn tại hoặc được phát hành trong cùng deployment. |
| Release bundle | Có parent/BOM/module cần phát hành; không gửi lại component bất biến đã tồn tại. |
| Metadata và signature | POM, Sources/Javadoc, chữ ký và checksum đạt Central requirements. |
| Consumer Maven | Import BOM, resolve parent, module và dependency tree trong repository sạch. |
| Consumer Gradle | Import platform, resolve runtimeClasspath và chạy test. |
| Release record | Lưu GAV từng module, BOM version, deployment ID, checksum và kết quả consumer test. |

Một bộ multi-module được phát hành đúng khi mỗi tọa độ có vai trò rõ ràng, parent POM có thể resolve, dependency thực tế được khai báo trong module, và BOM quản lý chính xác version của các artifact mà consumer chọn dùng. Maven reactor giúp build theo quan hệ nội bộ; Central Publisher Portal phân phối từng component theo GAV; consumer độc lập xác nhận các quan hệ đó vẫn hoạt động sau khi rời workspace của nhà phát hành.

## Tài liệu chính thức

- [Apache Maven – Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html) — aggregator, reactor, build order và các lệnh chọn module.
- [Apache Maven – Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — dependencyManagement, transitive dependencies và BOM import.
- [Apache Maven – POM Reference](https://maven.apache.org/pom.html) — parent, packaging, modules và dependency management.
- [Sonatype – Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — phát hành multi-module, ignorePublishedComponents, skipPublishing và bundle Portal.
- [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) — GAV, POM metadata, chữ ký và checksum cần cho Central.
- [Gradle – The Java Platform Plugin](https://docs.gradle.org/current/userguide/java_platform_plugin.html) — tạo và publish Maven BOM bằng dependency constraints.
- [Gradle – Platforms](https://docs.gradle.org/current/userguide/platforms.html) — tạo, consume platform và quản lý version dependency.
- [Gradle – Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — MavenPublication, POM và publish artifacts.

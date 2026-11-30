# Phân biệt POM tổng hợp build với BOM dành cho người sử dụng

## 1. Vì sao hai loại POM dễ bị nhầm?

Trong một thư viện JVM có nhiều module, Maven thường có một POM gốc dùng để chạy build toàn bộ reactor. Khi phát hành thư viện, nhóm cũng có thể tạo một **BOM (Bill of Materials)** để người sử dụng chọn đồng bộ version của các module và dependency liên quan.

Cả POM tổng hợp build và BOM thường có:

- Packaging là `pom`.
- Không tạo JAR chứa bytecode như một module library thông thường.
- Có thể được lưu trong Maven repository và được tham chiếu bằng tọa độ GAV.

Nhưng chúng giải quyết hai nhu cầu khác nhau:

- **POM tổng hợp build (aggregator POM)** mô tả các module thuộc một lần build. Maven dùng nó để tạo reactor, sắp xếp thứ tự và chạy lifecycle trên nhiều project.
- **BOM dành cho người sử dụng** công bố tập version được quản lý trong `dependencyManagement`. Consumer import BOM để dùng các dependency của thư viện mà không phải lặp lại version ở từng khai báo.

Nếu coi hai POM là một, nhóm có thể vô tình công bố cấu trúc thư mục nội bộ như một hợp đồng cho consumer, hoặc nghĩ rằng import BOM sẽ tự thêm các thư viện vào classpath. Cả hai đều dẫn đến cách phát hành và sử dụng sai.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, việc phân biệt đúng vai trò POM giúp tổ chức GAV, quan hệ parent, module và BOM trước khi đóng gói, ký và xuất bản lên Maven Central.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của aggregator POM, parent POM và consumer BOM.
2. Phân biệt project aggregation với project inheritance.
3. Mô tả cách Maven Reactor thu thập và sắp xếp các module.
4. Tạo BOM với `dependencyManagement` và import BOM trong consumer.
5. Xác định POM nào cần publish để consumer resolve được artifact.
6. Kiểm tra effective POM và dependency tree để phát hiện version bị quản lý ngoài dự kiến.

## 2. Ba vai trò POM cần phân biệt

| Loại POM | Câu hỏi nó trả lời | Cơ chế chính | Ai sử dụng? |
| --- | --- | --- | --- |
| **Aggregator POM** | Những project nào được build cùng nhau? | `<modules>` và Maven Reactor | Nhóm phát triển/build pipeline |
| **Parent POM** | Các project con kế thừa cấu hình nào? | `<parent>` trong POM con | Module con và có thể cả consumer nếu parent được publish |
| **BOM POM** | Các dependency nên dùng version nào? | `<dependencyManagement>` và `scope=import` | Người sử dụng thư viện |

Một POM có thể đảm nhiệm nhiều vai trò. Ví dụ POM gốc vừa khai báo `<modules>` vừa được các module khai báo trong `<parent>`; khi đó nó vừa là aggregator vừa là parent. Tuy nhiên, **Maven không tự biến aggregator thành parent** chỉ vì POM đó có `<modules>`. Module con phải khai báo quan hệ `<parent>` riêng.

BOM cũng có thể nằm trong một multi-module build và được aggregator liệt kê như một module. Khi đó, BOM vẫn là một artifact POM có nhiệm vụ quản lý dependency version cho consumer; việc nó nằm trong reactor chỉ giúp nhóm build/release nó cùng các module khác.

## 3. Aggregator POM: tổ chức Maven Reactor

Aggregator POM thường có `packaging` là `pom` và liệt kê đường dẫn các module trong phần `<modules>`.

Ví dụ:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.build</groupId>
    <artifactId>acme-build</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>platform-parent</module>
        <module>acme-core</module>
        <module>acme-http</module>
        <module>acme-bom</module>
    </modules>
</project>
~~~

Khi chạy Maven tại thư mục chứa POM này, Maven Reactor:

1. Thu thập các project được khai báo trong reactor.
2. Phân tích quan hệ phụ thuộc và quan hệ project liên quan.
3. Sắp xếp build order để project cần thiết được build trước project phụ thuộc vào nó.
4. Chạy các goal/lifecycle được yêu cầu trên các project đã chọn.

Ví dụ lệnh:

~~~bash
mvn clean verify
~~~

Lệnh này chạy lifecycle trên các project trong reactor. Nếu module `acme-http` phụ thuộc `acme-core`, Maven sẽ sắp xếp `acme-core` trước `acme-http` theo quan hệ dependency; nhóm không nên dựa vào thứ tự tên thư mục để điều phối.

Có thể chọn một module và các module mà nó cần:

~~~bash
mvn -pl acme-http -am verify
~~~

`-pl` chọn project; `-am` yêu cầu Maven build thêm các project cần thiết trong reactor. Các tùy chọn này hữu ích khi phát triển hoặc kiểm tra một module riêng trong repository lớn.

### Aggregator không tự tạo dependency

Khai báo:

~~~xml
<modules>
    <module>acme-core</module>
    <module>acme-http</module>
</modules>
~~~

chỉ nói rằng hai project được quản lý trong cùng reactor. Nó không có nghĩa `acme-http` tự động phụ thuộc `acme-core`. Muốn dùng class/API của core, POM `acme-http` vẫn phải khai báo dependency tương ứng trong `<dependencies>`.

Tương tự, khai báo `<modules>` không làm module con kế thừa properties, plugin hay dependencyManagement. Muốn kế thừa, module con phải khai báo `<parent>`.

## 4. Parent POM: chia sẻ cấu hình qua inheritance

Parent POM giúp nhiều project dùng chung các thiết lập như:

- Properties và Java release level.
- `dependencyManagement` để quản lý version dependency.
- `pluginManagement` để quản lý version/cấu hình plugin.
- Thông tin license, developers, SCM và metadata chung.
- Cấu hình build dùng chung khi thực sự cần.

POM con khai báo parent bằng GAV:

~~~xml
<parent>
    <groupId>com.acme</groupId>
    <artifactId>acme-parent</artifactId>
    <version>2.4.0</version>
    <relativePath>../platform-parent/pom.xml</relativePath>
</parent>
~~~

Sau đó POM con có thể kế thừa `groupId` và `version` nếu không khai báo lại, cùng các phần cấu hình mà Maven hỗ trợ inheritance.

### Inheritance khác aggregation

| Quan hệ | POM nào khai báo? | Cú pháp | Kết quả |
| --- | --- | --- | --- |
| Aggregation | POM gốc | `<modules>` | POM gốc biết các project cần build cùng |
| Inheritance | POM con | `<parent>` | POM con kế thừa cấu hình từ parent |

Một repository có thể dùng:

- Một POM chỉ làm aggregator, không làm parent.
- Một parent POM được nhiều project tham chiếu, không cần tự aggregate chúng.
- Một POM vừa aggregate vừa làm parent.

Maven documentation phân biệt rõ hai quan hệ này: aggregation được khai báo từ POM gốc hướng tới module, còn inheritance được khai báo từ POM con hướng tới parent.

### Parent POM có nên chứa dependency trực tiếp?

Nếu khai báo dependency trong `<dependencies>` của parent, dependency đó có thể được kế thừa như dependency của các module con. Điều này có thể làm mọi module mang theo một thư viện dù chúng không cần.

Thông thường, parent POM nên dùng `dependencyManagement` để quản lý version và metadata mặc định; module nào thực sự cần dependency thì tự khai báo trong `<dependencies>`. Tương tự, dùng `pluginManagement` để quản lý version/cấu hình plugin, sau đó kích hoạt plugin ở project cần thiết.

## 5. BOM: công bố dependency version cho consumer

BOM là POM dành cho việc quản lý dependency. BOM thường dùng `packaging` là `pom` và khai báo danh sách dependency trong `<dependencyManagement>`.

Ví dụ BOM cho bộ thư viện Acme:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme</groupId>
    <artifactId>acme-bom</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <properties>
        <acme.version>2.4.0</acme.version>
        <jackson.version>2.18.2</jackson.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-core</artifactId>
                <version>${acme.version}</version>
            </dependency>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-http</artifactId>
                <version>${acme.version}</version>
            </dependency>
            <dependency>
                <groupId>com.fasterxml.jackson.core</groupId>
                <artifactId>jackson-databind</artifactId>
                <version>${jackson.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

Trong ví dụ:

- `acme-bom` là artifact POM độc lập với GAV `com.acme:acme-bom:2.4.0`.
- BOM quản lý version cho `acme-core`, `acme-http` và `jackson-databind`.
- BOM không tự thêm ba dependency này vào classpath của consumer.
- Consumer vẫn phải khai báo dependency mà ứng dụng thực sự sử dụng.

`dependencyManagement` định nghĩa version/metadata được áp dụng khi dependency được khai báo hoặc xuất hiện trong dependency graph. Nó không tương đương với `<dependencies>`.

## 6. Consumer import BOM như thế nào?

Consumer import BOM trong `dependencyManagement` bằng dependency có:

- `type` là `pom`.
- `scope` là `import`.

Ví dụ:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.customer</groupId>
    <artifactId>billing-service</artifactId>
    <version>1.0.0</version>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-bom</artifactId>
                <version>2.4.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>com.acme</groupId>
            <artifactId>acme-core</artifactId>
        </dependency>
        <dependency>
            <groupId>com.acme</groupId>
            <artifactId>acme-http</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

Consumer đã khai báo version của BOM là `2.4.0`. Hai dependency Acme không cần khai báo version vì Maven lấy version được quản lý từ BOM.

Nếu bỏ cả `<dependencies>`, việc import BOM không làm `acme-core` hoặc `acme-http` tự xuất hiện trên classpath. Đây là điểm khác biệt quan trọng nhất giữa dependency management và dependency declaration.

`scope=import` chỉ được hỗ trợ cho dependency có `type=pom` trong `dependencyManagement`. Khi import, Maven thay declaration đó bằng danh sách dependency được quản lý trong effective `dependencyManagement` của BOM.

## 7. BOM không phải Parent POM

Consumer có thể import một BOM mà không cần kế thừa parent của thư viện. Đây là lợi ích quan trọng khi dự án consumer đã có parent POM riêng.

| Khía cạnh | Parent POM | Imported BOM |
| --- | --- | --- |
| Cách sử dụng | Khai báo trong `<parent>` | Khai báo trong `<dependencyManagement>` |
| Quan hệ Maven | Inheritance | Import dependency management |
| Properties | Có thể kế thừa | Không được import như properties của consumer |
| `pluginManagement` | Có thể kế thừa | Không được import |
| Build/plugins | Có thể kế thừa các cấu hình POM liên quan | Không được import |
| Dependency versions | Có thể cung cấp qua `dependencyManagement` | Cung cấp qua danh sách managed dependencies |
| Dependencies trực tiếp | Dependency trong parent có thể được kế thừa | Không tự thêm dependency vào consumer |
| Phù hợp với | Dự án cùng tổ chức/cùng chuẩn build | Người dùng thư viện muốn đồng bộ version |

Import BOM chỉ đưa các dependency được quản lý vào dependency management của POM consumer. Nó không làm consumer kế thừa properties, build plugins, plugin executions hoặc metadata tùy ý từ BOM.

Vì vậy:

- Dùng parent POM khi các project cần chia sẻ cấu hình Maven.
- Dùng BOM khi consumer chỉ cần một tập version dependency tương thích.
- Một consumer có thể có parent riêng và import BOM của nhiều thư viện.

## 8. Một repository mẫu có aggregator, parent và BOM riêng

Để tránh trộn trách nhiệm, có thể tổ chức repository như sau:

~~~text
acme-platform/
├── pom.xml                 # Aggregator POM: chỉ điều phối reactor
├── platform-parent/
│   └── pom.xml             # Parent POM: cấu hình dùng chung, được publish
├── acme-core/
│   └── pom.xml             # JAR library
├── acme-http/
│   └── pom.xml             # JAR library, phụ thuộc acme-core
└── acme-bom/
    └── pom.xml             # BOM cho consumer
~~~

Aggregator `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.build</groupId>
    <artifactId>acme-platform-build</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>platform-parent</module>
        <module>acme-core</module>
        <module>acme-http</module>
        <module>acme-bom</module>
    </modules>
</project>
~~~

Parent `platform-parent/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme</groupId>
    <artifactId>acme-parent</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <acme.version>2.4.0</acme.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-core</artifactId>
                <version>${acme.version}</version>
            </dependency>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-http</artifactId>
                <version>${acme.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

POM `acme-core`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.acme</groupId>
        <artifactId>acme-parent</artifactId>
        <version>2.4.0</version>
        <relativePath>../platform-parent/pom.xml</relativePath>
    </parent>
    <artifactId>acme-core</artifactId>
    <packaging>jar</packaging>
</project>
~~~

POM `acme-http`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.acme</groupId>
        <artifactId>acme-parent</artifactId>
        <version>2.4.0</version>
        <relativePath>../platform-parent/pom.xml</relativePath>
    </parent>
    <artifactId>acme-http</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.acme</groupId>
            <artifactId>acme-core</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

POM `acme-bom` có thể kế thừa parent để dùng chung version property, nhưng cần nhớ rằng consumer import BOM sẽ phải resolve parent POM của BOM. Do đó, nếu BOM tham chiếu `acme-parent`, parent này cũng phải được publish và có thể tải từ repository công khai:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.acme</groupId>
        <artifactId>acme-parent</artifactId>
        <version>2.4.0</version>
        <relativePath>../platform-parent/pom.xml</relativePath>
    </parent>
    <artifactId>acme-bom</artifactId>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-core</artifactId>
                <version>${project.version}</version>
            </dependency>
            <dependency>
                <groupId>com.acme</groupId>
                <artifactId>acme-http</artifactId>
                <version>${project.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

Nếu không muốn BOM phụ thuộc một parent POM đã publish, có thể làm BOM độc lập và khai báo trực tiếp properties/managed dependencies cần thiết. Điều quan trọng là mọi parent được tham chiếu từ POM phát hành phải có thể resolve đối với consumer.

## 9. POM nào cần publish lên Maven Central?

Không phải mọi POM trong repository đều có cùng mục đích phân phối.

| Artifact | Có cần publish? | Lý do |
| --- | --- | --- |
| JAR `acme-core` | Có | Consumer khai báo dependency trực tiếp hoặc qua BOM |
| JAR `acme-http` | Có | Consumer khai báo dependency trực tiếp hoặc qua BOM |
| Parent POM `acme-parent` | Có nếu POM module đã publish tham chiếu nó | Maven cần parent để tạo effective model khi đọc POM của artifact |
| BOM `acme-bom` | Có nếu muốn consumer import BOM | Consumer cần tải BOM để quản lý version |
| Build aggregator `acme-platform-build` | Chỉ khi có chủ đích phân phối hoặc dùng làm parent | Nếu chỉ điều phối build nội bộ thì không phải consumer contract |

Một POM có `packaging=pom` vẫn là Maven artifact có tọa độ GAV và có thể được publish. Nó không tạo JAR chính như project `packaging=jar`. Không tạo JAR rỗng chỉ để làm cho parent/BOM giống library; hãy tuân thủ yêu cầu publishing áp dụng cho POM artifact.

### Vì sao parent POM phải có mặt?

POM của `acme-core` chứa phần tử `<parent>` tham chiếu `com.acme:acme-parent:2.4.0`. Khi consumer tải POM `acme-core`, Maven cần resolve parent để tạo effective POM. Nếu parent chỉ tồn tại trong workspace của producer mà không được publish, consumer có thể gặp lỗi không resolve được parent POM.

Tương tự, nếu `acme-bom` kế thừa `acme-parent`, consumer import BOM cũng cần resolve parent của BOM. Vì vậy, kiểm tra parent chain là một phần của release checklist.

### Build aggregator có nhất thiết phải publish?

Không nhất thiết. Nếu POM gốc chỉ có `<modules>` để chạy reactor và không được module con tham chiếu làm parent, consumer không cần nó để sử dụng JAR/BOM. Tuy nhiên, nếu release job deploy toàn bộ reactor, cần quyết định rõ POM aggregator có được đưa vào deployment bundle hay không; không nên vô tình tạo thêm một artifact công khai không có mục đích.

## 10. BOM quản lý dependency trực tiếp và bắc cầu ra sao?

`dependencyManagement` có thể cung cấp version cho dependency được khai báo trực tiếp mà thiếu version, đồng thời kiểm soát version của một số dependency xuất hiện gián tiếp trong dependency graph.

Ví dụ BOM quản lý:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.2</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Consumer chỉ khai báo dependency khi cần dùng:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
~~~

Maven áp dụng version do BOM quản lý. Nếu consumer khai báo version trực tiếp trong dependency, version đó được dùng cho dependency trực tiếp thay vì version mặc định được quản lý. Vì thế, để tận dụng BOM, nên tránh khai báo version lặp lại trừ khi có chủ đích override.

### Nhiều BOM cùng được import

Một consumer có thể import nhiều BOM trong `dependencyManagement`. Nếu cùng một dependency xuất hiện trong nhiều BOM, thứ tự import có ý nghĩa: theo ví dụ trong tài liệu Maven, BOM được khai báo trước cung cấp version khi dependency chưa được quản lý trực tiếp trong POM hiện tại. Khai báo trong `dependencyManagement` của POM hiện tại có thể override entry được import.

Ví dụ:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme</groupId>
            <artifactId>acme-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.4.1</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Nếu hai BOM quản lý cùng tọa độ dependency, hãy kiểm tra effective POM để biết version thực tế. Tránh để consumer phải đoán thứ tự ưu tiên; nếu cần một version khác, khai báo rõ entry đó trong `dependencyManagement` của POM consumer.

## 11. BOM không điều khiển plugin của consumer

BOM quản lý dependency của project. Nó không thay thế parent POM để quản lý:

- Maven Compiler Plugin.
- Surefire/Failsafe Plugin.
- Plugin đóng gói, kiểm tra style hoặc phân tích mã.
- Plugin execution và cấu hình build.
- Properties tùy chỉnh của project consumer.

Nếu tổ chức muốn chia sẻ plugin versions, hãy cung cấp parent POM hoặc tài liệu cấu hình plugin riêng. Import BOM không khiến `pluginManagement` trong BOM trở thành `pluginManagement` của consumer.

Ngược lại, consumer có thể import BOM mà không kế thừa parent của nhà cung cấp thư viện. Đây là cách giúp BOM hoạt động với nhiều dự án có parent khác nhau.

## 12. Kiểm tra effective POM và dependency tree

Không nên chỉ đọc file POM nguồn rồi giả định Maven đã áp dụng đúng mọi version. In effective POM để xem kết quả sau inheritance, profiles và BOM imports:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Trong `effective-pom.xml`, kiểm tra:

- BOM import có xuất hiện trong kết quả dependency management hay không.
- Version của `acme-core` và `acme-http` có đúng với BOM không.
- Parent POM có được resolve đúng không.
- DependencyManagement của POM hiện tại có override BOM ngoài ý muốn không.
- Có dependency/plugin version nào đến từ parent hoặc profile khác không.

Kiểm tra dependency graph:

~~~bash
mvn dependency:tree
~~~

Có thể lọc theo group/artifact khi dự án lớn:

~~~bash
mvn dependency:tree -Dincludes=com.acme
~~~

Nếu version không như dự kiến:

1. Xem dependency được khai báo trực tiếp hay đến từ dependency bắc cầu.
2. Xem consumer có version khai báo trực tiếp ghi đè managed version không.
3. Xem thứ tự các BOM được import.
4. Xem `dependencyManagement` của parent và POM hiện tại.
5. Kiểm tra effective POM để xác định nguồn version cuối cùng.

Maven Reactor cũng có quy tắc riêng: `dependencyManagement` và `pluginManagement` không tự quyết định thứ tự build module. Thứ tự reactor dựa trên quan hệ project được khởi tạo như dependency thực tế, parent module, plugin hoặc module declaration khi không có quy tắc khác.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nghĩ `<modules>` làm module con kế thừa parent | Module thiếu properties/plugin config dự kiến | Khai báo `<parent>` trong từng module cần inheritance |
| Nghĩ import BOM tự thêm library | Consumer không có dependency trên classpath | Khai báo dependency thực tế trong `<dependencies>` |
| Dùng BOM để chia sẻ compiler/plugin config | Consumer không nhận được pluginManagement mong muốn | Dùng parent POM hoặc cấu hình plugin riêng |
| Publish JAR nhưng quên parent POM được tham chiếu | Consumer không resolve được effective POM | Publish parent POM và kiểm tra parent chain |
| Publish BOM nhưng quên parent của BOM | Consumer không resolve được BOM model | Publish parent hoặc làm BOM độc lập |
| Đưa build aggregator vào làm parent mà không chủ đích | Consumer phụ thuộc vào POM chứa cấu trúc build nội bộ | Tách build aggregator khỏi published parent khi cần |
| Import nhiều BOM có version trùng mà không kiểm tra | Version thực tế khác dự kiến | Kiểm tra thứ tự import và effective POM |
| Ghi version trong mọi dependency dù BOM đã quản lý | Mất lợi ích đồng bộ; dễ drift | Bỏ version khỏi dependency được BOM quản lý |
| Đặt dependency trong `<dependencies>` của parent chỉ để quản lý version | Mọi module có thể kế thừa dependency không cần thiết | Chuyển sang `dependencyManagement` |
| Cho rằng thứ tự `<modules>` luôn là dependency order | Build dễ lỗi khi thay đổi cấu trúc | Để Reactor sắp xếp theo quan hệ project; khai báo dependency thật |

## 14. Quy trình release aggregator, parent và BOM lên Maven Central

Khi phát hành một bộ thư viện đa module, thực hiện theo trình tự:

1. **Chốt GAV và version:** xác nhận version của các module, parent và BOM theo chính sách release.
2. **Kiểm tra parent chain:** mọi POM được publish phải tham chiếu parent có thể resolve công khai hoặc dùng parent độc lập phù hợp.
3. **Kiểm tra aggregator:** danh sách module chính xác; không bỏ sót module cần phát hành.
4. **Kiểm tra BOM:** tất cả GAV/version được quản lý tồn tại trong release dự kiến; BOM không khai báo nhầm version SNAPSHOT.
5. **Build reactor:** chạy test và verify từ root; xác nhận module order và dependency thực tế.
6. **Kiểm tra consumer:** tạo project thử nghiệm chỉ import BOM, khai báo các dependency không có version, rồi compile/test.
7. **Đóng gói release:** tạo POM/JAR/sources/Javadoc, ký và checksum các artifact theo yêu cầu; các POM-only artifact được xử lý theo loại packaging.
8. **Upload và validation:** gửi deployment bundle, lưu deployment ID và đọc validation result.
9. **Publish:** chỉ công bố sau khi xác nhận parent, JAR và BOM đều nằm trong release đúng.
10. **Kiểm chứng sau publish:** dùng một consumer sạch resolve BOM, parent và các module từ Maven Central.

### Một lần release có thể chứa nhiều GAV

Một deployment bundle có thể chứa:

- Parent POM `com.acme:acme-parent:2.4.0`.
- Library JAR `com.acme:acme-core:2.4.0`.
- Library JAR `com.acme:acme-http:2.4.0`.
- BOM POM `com.acme:acme-bom:2.4.0`.

Các artifact vẫn có GAV và POM riêng. Bundle là đơn vị gửi lên Central Publisher Portal; nó không biến các module thành một JAR duy nhất. Cần xác minh từng tọa độ và dependency relationship sau khi publish.

### Consumer smoke test sau publish

Trong project consumer sạch, import BOM và khai báo dependency:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme</groupId>
            <artifactId>acme-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.acme</groupId>
        <artifactId>acme-http</artifactId>
    </dependency>
</dependencies>
~~~

Chạy:

~~~bash
mvn -U clean verify
~~~

Kiểm tra `acme-http`, `acme-core` và parent POM được resolve từ repository công khai; dependency graph có version mong muốn. Consumer test phải chạy trong môi trường không dựa vào file đã install từ workspace producer.

## 15. Maven 4 và packaging BOM

Trong mô hình POM Maven 3.x thông dụng, BOM thường khai báo:

~~~xml
<packaging>pom</packaging>
~~~

Tài liệu Maven hiện hành cũng mô tả packaging `bom` dành cho mô hình POM Maven 4 với model version 4.1.0. Khi install/deploy, Maven 4 chuyển nó thành dạng POM thông thường để duy trì khả năng tương thích với consumer Maven 3.x. Nếu cần hỗ trợ nhiều phiên bản Maven hoặc build tool khác nhau, không tự đổi `pom` sang `bom` chỉ vì thấy cú pháp mới; hãy xác nhận phiên bản Maven và yêu cầu tương thích của dự án trước.

## 16. Bài tập tự kiểm tra

**Câu 1.** POM có `<modules>` đã tự động trở thành parent của các module chưa?

*Đáp án:* Chưa. `<modules>` tạo quan hệ aggregation; module muốn kế thừa phải khai báo `<parent>`.

**Câu 2.** Maven Reactor làm gì với các project được aggregator liệt kê?

*Đáp án:* Thu thập, sắp xếp theo quan hệ project và build các module được chọn theo lifecycle/goal.

**Câu 3.** BOM có tự thêm `acme-core` vào classpath của consumer không?

*Đáp án:* Không. BOM quản lý version; consumer vẫn phải khai báo dependency trong `<dependencies>`.

**Câu 4.** Cú pháp import BOM cần hai thuộc tính nào?

*Đáp án:* `type=pom` và `scope=import`, nằm trong `dependencyManagement`.

**Câu 5.** Consumer đã có parent POM riêng. Có thể dùng BOM của thư viện khác không?

*Đáp án:* Có. BOM được import vào `dependencyManagement`, không chiếm vị trí parent POM duy nhất của consumer.

**Câu 6.** Nếu BOM kế thừa một parent POM, có cần publish parent đó không?

*Đáp án:* Có, nếu consumer cần resolve BOM đã publish. Parent phải có thể được tải từ repository công khai hoặc repository được cấu hình.

**Câu 7.** Import BOM có mang `pluginManagement` vào consumer không?

*Đáp án:* Không. BOM import chỉ đưa danh sách dependency được quản lý; cấu hình plugin cần parent POM hoặc cấu hình riêng.

**Câu 8.** Hai BOM quản lý cùng một dependency nhưng khác version. Cần kiểm tra gì?

*Đáp án:* Thứ tự import và `dependencyManagement` của POM hiện tại; dùng effective POM để xác nhận version thực tế.

**Câu 9.** Build aggregator có nhất thiết phải là artifact public trên Maven Central không?

*Đáp án:* Không. Chỉ publish khi có mục đích phân phối hoặc consumer cần tham chiếu nó, chẳng hạn dùng làm parent.

## 17. Tài liệu tham khảo chính thức

- Apache Maven — Introduction to the POM (Inheritance, Aggregation): https://maven.apache.org/guides/introduction/introduction-to-the-pom.html
- Apache Maven — POM Reference (Packaging, Dependency Management, Aggregation): https://maven.apache.org/pom.html
- Apache Maven — Introduction to the Dependency Mechanism (Importing Dependencies, BOM POMs): https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html
- Apache Maven — Guide to Working with Multiple Modules (Reactor): https://maven.apache.org/guides/mini/guide-multiple-modules.html
- Apache Maven — Maven Repository Layout: https://maven.apache.org/repositories/layout.html

**Điều cần ghi nhớ:** Aggregator POM dùng `<modules>` để tổ chức build reactor; parent POM dùng `<parent>` để chia sẻ cấu hình qua inheritance; BOM dùng `dependencyManagement` và `type=pom`/`scope=import` để quản lý version cho consumer. Chúng đều có thể là POM artifact, nhưng mục đích và người sử dụng khác nhau. Khi phát hành lên Maven Central, publish mọi parent/BOM mà consumer cần resolve, kiểm tra effective POM và thử một consumer sạch trước khi công bố release.

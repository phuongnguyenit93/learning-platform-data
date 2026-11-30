# Phân biệt POM cha, POM tổng hợp và POM dùng để quản lý phụ thuộc

Trong một hệ sinh thái Maven, nhiều dự án có thể chia sẻ cấu hình build, được xây dựng cùng trong một lần chạy hoặc dùng chung phiên bản của một nhóm thư viện. Maven cung cấp ba cơ chế POM thường xuất hiện trong các tình huống này: **POM cha (parent POM)**, **POM tổng hợp (aggregator POM)** và **POM quản lý phụ thuộc (BOM)**. Cả ba thường có `<packaging>pom</packaging>`, nhưng đảm nhiệm những vai trò khác nhau.

Hiểu nhầm ba vai trò này dễ dẫn đến những lỗi như module không nhận được cấu hình kế thừa, Maven không đưa module vào reactor, dependency không có version được quản lý hoặc consumer không tải được POM cha khi dùng thư viện đã phát hành. Trong quy trình phân phối thư viện JVM lên Maven Central, cần xác định rõ POM nào được kế thừa, POM nào điều phối build nhiều module và POM nào được nhập để quản lý phiên bản.

Sau bài học, bạn có thể:

- Giải thích quan hệ kế thừa từ parent POM và những thành phần Maven truyền xuống dự án con.
- Nhận diện aggregator POM qua thẻ `<modules>` và hiểu vai trò của Maven reactor.
- Dùng BOM trong `<dependencyManagement>` để quản lý version mà không tự thêm thư viện vào classpath.
- Phân biệt tác động của từng POM đối với dự án đang build và đối với consumer tải artifact từ Maven Central.
- Thiết kế POM cho dự án nhiều module và kiểm chứng mô hình hiệu lực trước khi xuất bản.

## 1. Ba POM, ba câu hỏi khác nhau

| Loại POM | Câu hỏi mà nó giải quyết | Cơ chế chính | Tác động điển hình |
|---|---|---|---|
POM cha (parent) | Các dự án con kế thừa cấu hình và quy ước nào? | Thẻ `<parent>` trong POM con | Chia sẻ properties, dependency management, plugin/build configuration và thông tin dự án |
POM tổng hợp (aggregator) | Những module nào được build trong cùng Maven reactor? | Thẻ `<modules>` trong POM tổng hợp | Maven tìm và điều phối các project thành viên trong một lần chạy |
POM quản lý phụ thuộc (BOM) | Những phiên bản dependency nào nên được quản lý thống nhất? | `<dependencyManagement>` và `<scope>import</scope>` | Consumer có thể nhập danh sách version để dùng cho các dependency được khai báo |

Ba vai trò này **không phải ba loại packaging khác nhau**. Cả parent POM, aggregator POM và BOM thường dùng `pom` vì artifact chính là tệp POM, không phải JAR bytecode. Một POM có thể đồng thời làm parent và aggregator; một POM có `dependencyManagement` cũng có thể được dùng như BOM. Tuy nhiên, cần phân biệt chức năng mà từng cơ chế đang cung cấp.

Có thể hình dung:

```text
POM cha        -> kế thừa cấu hình
POM tổng hợp   -> tập hợp module trong reactor
BOM            -> nhập quy tắc quản lý phiên bản dependency
```

## 2. POM cha: chia sẻ cấu hình bằng kế thừa

Một dự án con chỉ có **một parent trực tiếp**. POM con khai báo tọa độ parent bằng `groupId`, `artifactId`, `version` và tùy chọn `relativePath`:

```xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

Ví dụ này nói rằng project con kế thừa từ `com.example.build:platform-parent:1.0.0`. Maven tìm POM cha theo cơ chế tra cứu parent, trước hết có thể xét file tại `relativePath` trong cây mã nguồn; nếu không tìm thấy parent phù hợp, Maven tra cứu local/remote repository theo tọa độ. Với `relativePath` rỗng, có thể tắt việc tìm parent theo đường dẫn tương đối.

### Những gì thường được kế thừa

Parent POM có thể cung cấp:

- `properties` dùng chung, ví dụ phiên bản JDK hoặc phiên bản thư viện.
- `dependencyManagement` để quản lý version dependency cho các project con.
- `dependencies` khai báo ở cấp parent; các dependency này được kế thừa bởi project con theo quy tắc Maven.
- `build` và `plugins` đã khai báo, gồm cấu hình plugin dùng chung.
- `pluginManagement` để quản lý version/cấu hình mặc định của plugin khi project con khai báo sử dụng plugin.
- Thông tin dự án như `licenses`, `developers`, `scm` và các trường metadata phù hợp.

Điểm cần phân biệt: **`dependencyManagement` không tự thêm dependency vào classpath**. Nó chỉ cung cấp version và cấu hình quản lý khi dependency được khai báo ở nơi sử dụng. Tương tự, **`pluginManagement` không tự kích hoạt mọi plugin**; nó cung cấp cấu hình/version để plugin được khai báo trong `build/plugins` dùng theo.

### Ví dụ parent POM

Tệp `platform-parent/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.build</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.10.2</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.version}</version>
                <scope>test</scope>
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
```

POM con:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.build</groupId>
        <artifactId>platform-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../platform-parent/pom.xml</relativePath>
    </parent>

    <artifactId>date-utils</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

POM con kế thừa `groupId`, `version` và properties từ parent. Nó khai báo JUnit mà không cần ghi version vì parent đã quản lý version trong `dependencyManagement`. Tuy nhiên, module con **vẫn phải khai báo JUnit trong `dependencies`** mới thực sự sử dụng thư viện đó.

Nếu parent khai báo một dependency trực tiếp trong `<dependencies>`, dependency đó có thể được kế thừa bởi các module con ngay cả khi module con không khai báo lại. Với thư viện nền tảng dùng chung, hãy cân nhắc kỹ việc này; quản lý version trong `dependencyManagement` thường linh hoạt hơn việc buộc mọi module kéo cùng một thư viện vào classpath.

## 3. POM tổng hợp: tập hợp module trong Maven reactor

Aggregator POM khai báo danh sách module bằng thẻ `<modules>`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.build</groupId>
    <artifactId>platform-reactor</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>date-utils</module>
        <module>json-utils</module>
        <module>sample-app</module>
    </modules>
</project>
```

Với cấu trúc thư mục:

```text
platform-reactor/
├── pom.xml
├── date-utils/
│   └── pom.xml
├── json-utils/
│   └── pom.xml
└── sample-app/
    └── pom.xml
```

Khi chạy Maven từ thư mục aggregator, Maven nhận diện các module thành viên và xây dựng **reactor**:

```sh
mvn clean verify
```

Reactor giúp Maven điều phối thứ tự build theo quan hệ giữa các module. Nếu `sample-app` phụ thuộc `date-utils`, Maven có thể xây dựng module thư viện trước module ứng dụng dù thứ tự liệt kê không phải lúc nào cũng là thứ tự build cuối cùng. Maven reactor có quy tắc sắp xếp dựa trên quan hệ phụ thuộc và một số quan hệ plugin/extension khác; không nên coi danh sách `<modules>` là một kịch bản tuần tự đơn giản.

Có thể chỉ định một module và yêu cầu Maven build cả các module cần thiết trước nó:

```sh
mvn -pl :sample-app -am verify
```

`-pl` chọn project trong reactor, còn `-am` (*also make*) yêu cầu build các project mà module được chọn phụ thuộc vào. `-N` (*non-recursive*) có thể dùng khi muốn chỉ chạy trên project hiện tại, không đi vào module con.

### Aggregation không tự tạo quan hệ kế thừa

Một POM tổng hợp có thể liệt kê `date-utils` trong `<modules>`, nhưng điều đó **không khiến module tự động kế thừa** properties, dependency management hoặc plugin configuration của aggregator.

Muốn kế thừa, POM con vẫn phải khai báo:

```xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
</parent>
```

Ngược lại, một module có thể khai báo parent POM nhưng không cần nằm trong `<modules>` của parent. Quan hệ parent và quan hệ aggregator là hai quan hệ độc lập.

## 4. BOM: quản lý version mà không kế thừa toàn bộ cấu hình

**BOM (Bill of Materials)** là một POM được thiết kế để công bố tập version dependency đã được quản lý. BOM thường có `<packaging>pom</packaging>` và khai báo các dependency bên trong `<dependencyManagement>`.

Ví dụ `platform-bom/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>platform-bom</artifactId>
    <version>2.0.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
            </dependency>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.14.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

Consumer nhập BOM trong `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

Sau khi nhập BOM, consumer có thể bỏ version trong các dependency được BOM quản lý. Tuy nhiên, **import BOM không tự thêm JUnit hoặc Commons Lang vào classpath**. Các thư viện chỉ được dùng khi consumer khai báo chúng trong `<dependencies>` hoặc nhận chúng qua một dependency khác.

### `import` chỉ có ý nghĩa trong `dependencyManagement`

Khai báo BOM cần có:

- `<type>pom</type>` để chỉ artifact được nhập là một POM.
- `<scope>import</scope>` để yêu cầu Maven nhập các mục `dependencyManagement` của BOM.
- Vị trí khai báo bên trong `<dependencyManagement><dependencies>`.

Đặt một BOM với `scope import` trực tiếp trong `<dependencies>` không phải cách nhập BOM đúng. BOM cũng không truyền toàn bộ cấu hình build như parent: nó không làm consumer kế thừa properties, plugin configuration hoặc danh sách module của POM BOM.

## 5. So sánh chi tiết

| Tiêu chí | Parent POM | Aggregator POM | BOM |
|---|---|---|---|
Quan hệ chính | Kế thừa từ POM cha | Tập hợp module con trong reactor | Nhập dependency management |
Khai báo ở đâu | `<parent>` của POM con | `<modules>` trong POM tổng hợp | `<dependencyManagement>` của consumer |
Số lượng | Một parent trực tiếp cho mỗi POM | Một project có thể thuộc reactor được điều phối bởi aggregator phù hợp | Consumer có thể nhập nhiều BOM |
Chia sẻ properties/build/plugin config | Có, theo quy tắc kế thừa | Không tự có chỉ vì được liệt kê module | Không |
Quản lý version dependency | Có thể qua `dependencyManagement` | Không tự quản lý | Là mục đích chính |
Tự thêm dependency vào classpath | Dependency đặt trong `dependencies` của parent có thể được kế thừa; `dependencyManagement` thì không | Không | Không |
Điều phối build nhiều module | Không, trừ khi đồng thời là aggregator | Có | Không |
Thường có packaging | `pom` | `pom` | `pom` |
Mục tiêu consumer trên repository | Cung cấp mô hình cha cho POM con | Có thể là artifact POM, nhưng không tự trở thành dependency của module | Cung cấp tập version được quản lý |

## 6. Một POM có thể kiêm nhiều vai trò không?

**Có.** Trong dự án nhiều module, POM gốc thường vừa là parent vừa là aggregator:

```text
platform/
├── pom.xml                 (parent + aggregator)
├── core/
│   └── pom.xml             (child, kế thừa parent)
└── service/
    └── pom.xml             (child, kế thừa parent)
```

POM gốc có thể chứa `<modules>` để điều phối reactor, đồng thời cung cấp `properties`, `dependencyManagement` và `pluginManagement` cho các module khai báo `<parent>` trỏ về nó. Đây là cấu trúc phổ biến vì một POM trung tâm có thể điều phối build và thống nhất cấu hình.

Một POM cũng có thể được consumer khác nhập như BOM nếu nó có `dependencyManagement` phù hợp. Tuy nhiên, việc kết hợp nhiều vai trò cần được thiết kế rõ:

- Parent nên tập trung vào cấu hình build và quy ước dùng chung cho các dự án kế thừa.
- Aggregator nên mô tả chính xác các module thuộc reactor và đường dẫn của chúng.
- BOM nên công bố tập dependency version ổn định cho consumer.

Trong hệ sinh thái lớn, tách riêng `platform-parent`, `platform-reactor` và `platform-bom` có thể giúp consumer chỉ cần quản lý version mà không phải kế thừa plugin, profile hoặc cấu hình build không liên quan.

## 7. Tác động tới POM được phát hành và consumer Maven Central

Ba vai trò khác nhau sẽ tạo ra những yêu cầu khác nhau khi publish.

### Parent POM phải có thể được consumer tìm thấy

Khi POM của một thư viện con chứa:

```xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
</parent>
```

consumer tải thư viện con từ Maven Central cần giải quyết được POM cha để tạo effective model. Vì vậy, nếu POM phát hành vẫn tham chiếu parent này, **artifact parent POM cũng phải được publish vào repository mà consumer có thể truy cập**, với đúng GAV. Đường dẫn tương đối trong workspace của nhà phát hành không phải là giải pháp cho consumer bên ngoài.

Trước khi publish, kiểm tra POM cuối cùng của thư viện con để xác định parent có còn được tham chiếu hay đã được xử lý bằng cơ chế tạo POM phát hành phù hợp. Nếu dùng công cụ flatten POM, hãy kiểm tra chính file POM được deploy thay vì chỉ xem POM nguồn trong workspace.

### BOM là artifact để consumer nhập

BOM có thể được phát hành như một artifact POM độc lập. Consumer dùng tọa độ BOM trong `dependencyManagement` để thống nhất phiên bản dependency. Vì BOM chỉ quản lý version, consumer vẫn cần khai báo các thư viện muốn sử dụng.

Một BOM công khai cần:

- Tọa độ GAV ổn định và version phát hành cụ thể.
- Các version dependency đã được kiểm thử và tương thích với nhau.
- POM hợp lệ, metadata dự án phù hợp với quy trình Maven Central.
- Có thể được tải bởi consumer qua repository phát hành.

### Aggregator không tự động trở thành dependency của consumer

Thẻ `<modules>` phục vụ việc tổ chức build trong reactor của nhà phát hành. Khi publish một module con, danh sách module của aggregator không khiến các module còn lại tự động trở thành dependency của consumer. Quan hệ phụ thuộc vẫn phải được thể hiện bằng `<dependencies>` trong POM phát hành.

Nếu aggregator đồng thời là parent, cần publish parent POM khi POM của module con còn tham chiếu tới nó. Nếu aggregator chỉ dùng để điều phối build và không được module con tham chiếu làm parent, việc publish aggregator thường không phải điều kiện để consumer dùng các module con.

### POM-only artifact và Maven Central

Parent POM, aggregator POM và BOM thường dùng `packaging=pom`; artifact phát hành chính là tệp POM, không có JAR bytecode. POM-only artifact vẫn có thể được phát hành và tiêu thụ theo tọa độ Maven.

Khi chuẩn bị POM công khai, cần cung cấp metadata dự án theo yêu cầu phát hành áp dụng, ví dụ `name`, `description`, `url`, `licenses`, `developers` và `scm`. Quy trình phát hành còn có thể yêu cầu ký artifact, checksum và xác minh trạng thái publication. Việc một POM có packaging `pom` không miễn trừ nó khỏi yêu cầu metadata của một bản phát hành công khai.

## 8. Kiểm chứng POM bằng Maven

### Xem effective POM

Để biết child thực sự kế thừa những gì sau khi Maven kết hợp parent, properties, profiles và cấu hình khác:

```sh
mvn -f date-utils/pom.xml help:effective-pom
```

Effective POM hữu ích để xác minh:

- `groupId` và `version` được kế thừa từ parent.
- Version dependency được cung cấp bởi `dependencyManagement`.
- Plugin version và cấu hình nào có hiệu lực.
- Profile hoặc properties nào đã được áp dụng.

Nếu cần thông tin nguồn gốc của các phần tử trong effective POM và phiên bản Help Plugin hỗ trợ, có thể thêm `-Dverbose`:

```sh
mvn -f date-utils/pom.xml help:effective-pom -Dverbose
```

### Xem dependency graph

```sh
mvn -f date-utils/pom.xml dependency:tree
```

Lệnh này cho thấy dependency trực tiếp/bắc cầu và version thực tế Maven giải quyết. Nếu version thiếu, hãy kiểm tra parent/BOM và effective POM trước khi sửa POM con.

### Kiểm tra reactor

Ở thư mục aggregator:

```sh
mvn -pl :date-utils -am verify
```

Nếu Maven không tìm thấy project trong reactor, kiểm tra module đã được khai báo trong `<modules>`, đường dẫn có đúng tương đối với aggregator và POM của module có hợp lệ không. Nếu module không cần build cùng reactor, chạy trực tiếp từ thư mục module hoặc cài dependency cần thiết vào repository phù hợp.

## 9. Chọn đúng mô hình cho từng tình huống

| Nhu cầu | Cơ chế nên dùng | Lý do |
|---|---|---|
Nhiều module cần chung Java version, encoding, plugin version | Parent POM | Kế thừa properties và cấu hình build |
Muốn build `core`, `api`, `service` trong cùng một lệnh | Aggregator POM | Tạo Maven reactor chứa các module |
Các ứng dụng khác nhau muốn dùng cùng bộ version thư viện | BOM | Nhập dependency version mà không kế thừa build config |
Module cần vừa chia sẻ cấu hình vừa được build trong reactor | POM gốc kiêm parent và aggregator | Kết hợp hai quan hệ độc lập |
Consumer chỉ muốn dùng version đã được nhóm phát hành kiểm thử | BOM được publish | Consumer nhập BOM trong `dependencyManagement` |
Consumer dùng thư viện con có POM tham chiếu parent công khai | Publish parent POM hoặc phát hành POM đã được flatten phù hợp | Consumer cần resolve được mô hình POM của thư viện |

Tránh dùng parent chỉ để lấy một vài version nếu BOM đã đáp ứng nhu cầu; ngược lại, đừng dùng BOM với kỳ vọng chia sẻ plugin hoặc compiler configuration. Tránh thêm module vào aggregator với kỳ vọng module tự kế thừa parent.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
`Non-resolvable parent POM` | Sai GAV parent, parent chưa được publish/cài đặt hoặc repository không truy cập được | Kiểm tra tọa độ, POM phát hành, repository và `relativePath` |
Dependency thiếu `version` | Không có version trực tiếp hoặc không có mục quản lý phù hợp từ parent/BOM | Kiểm tra `dependencyManagement` trong effective POM và BOM đã import |
Thay parent nhưng child không nhận cấu hình mong muốn | Child không trỏ đúng parent hoặc cấu hình nằm trong `pluginManagement` mà plugin chưa được khai báo | Kiểm tra `<parent>`, effective POM và `build/plugins` |
Module không xuất hiện khi chạy từ root | Thiếu `<module>` hoặc đường dẫn module sai | Sửa danh sách module và kiểm tra POM tại đường dẫn tương đối |
Module được aggregate nhưng không kế thừa properties | Nhầm aggregation với inheritance | Khai báo `<parent>` trong POM con nếu cần kế thừa |
BOM được import nhưng dependency không có trên classpath | BOM chỉ quản lý version, không thêm dependency | Khai báo dependency cần dùng trong `<dependencies>` |
Consumer tải module con nhưng không resolve được parent | POM con phát hành tham chiếu parent chưa có trên repository consumer truy cập | Publish parent POM hoặc kiểm tra POM đã flatten được deploy |
Consumer dùng version khác dự kiến | Có direct version, parent/BOM khác hoặc quy tắc mediation | Kiểm tra effective POM và `dependency:tree` |

## 11. Bài tập tự kiểm tra

**Bài 1.** POM gốc khai báo `<modules><module>core</module></modules>`. Module `core` có tự động kế thừa `properties` của POM gốc không?

**Đáp án:** Không. `<modules>` chỉ đưa project vào reactor. Muốn kế thừa, `core/pom.xml` phải khai báo POM gốc trong `<parent>`.

**Bài 2.** Parent POM có `dependencyManagement` quản lý JUnit version `5.10.2`. Module con không khai báo JUnit trong `<dependencies>`. JUnit có tự được đưa vào compile/test classpath không?

**Đáp án:** Không. `dependencyManagement` chỉ quản lý version và cấu hình. Module cần khai báo JUnit trong `<dependencies>` để sử dụng.

**Bài 3.** Consumer muốn dùng bộ version đã được nhóm thư viện kiểm thử, nhưng không muốn kế thừa cấu hình Maven Compiler Plugin của nhóm đó. Nên dùng gì?

**Đáp án:** Dùng BOM trong `<dependencyManagement>`. BOM nhập tập version dependency mà không yêu cầu consumer kế thừa toàn bộ build configuration.

**Bài 4.** Một thư viện được phát hành với POM con tham chiếu `com.example.build:platform-parent:1.0.0`. Consumer bên ngoài tải thư viện từ Maven Central nhưng không tải được parent. Có thể chỉ publish JAR con không?

**Đáp án:** Không đủ. Maven cần resolve POM cha để tạo effective model. Hãy publish parent POM với đúng GAV lên repository consumer truy cập được hoặc xác minh POM phát hành đã được xử lý để không còn tham chiếu parent không thể resolve.

**Bài 5.** Một POM vừa có `<modules>` vừa được module con khai báo trong `<parent>`. POM đó đang làm những vai trò nào?

**Đáp án:** Nó vừa là aggregator điều phối reactor, vừa là parent cung cấp cấu hình kế thừa. Hai vai trò vẫn được thực hiện bởi hai cơ chế riêng.

## 12. Quy trình chuẩn bị POM trước khi phát hành

1. **Xác định vai trò POM.** Ghi rõ POM nào là parent, aggregator và BOM; một POM có thể kiêm vai trò nhưng không được dựa vào sự kiêm nhiệm để suy ra cơ chế khác.
2. **Kiểm tra quan hệ kế thừa.** Xác minh tọa độ parent, `relativePath`, cấu hình được kế thừa và parent POM có thể được consumer resolve nếu POM con còn tham chiếu.
3. **Kiểm tra reactor.** Xác minh các module trong `<modules>` tồn tại, build được theo dependency order và không nhầm aggregation với inheritance.
4. **Kiểm tra BOM.** Đảm bảo BOM chỉ quản lý version có chủ đích, consumer import đúng tọa độ và vẫn khai báo các dependency muốn sử dụng.
5. **Xem POM hiệu lực và dependency tree.** Dùng `help:effective-pom` và `dependency:tree` để xác nhận version, plugin, parent và dependency cuối cùng.
6. **Kiểm tra POM được phát hành.** Đối chiếu metadata công khai, parent reference, dependency scope và các mục quản lý version trong artifact POM thực tế.
7. **Hoàn tất quy trình release.** Khi POM và các artifact đúng, tiếp tục ký, upload và xác minh bản phát hành theo quy trình Maven Central.

Parent POM trả lời câu hỏi **dự án con kế thừa gì**, aggregator POM trả lời **những module nào được build cùng nhau**, còn BOM trả lời **các dependency nên dùng version nào**. Phân định đúng ba vai trò giúp cấu trúc dự án nhiều module dễ bảo trì và giúp consumer Maven Central giải quyết POM, dependency một cách rõ ràng.

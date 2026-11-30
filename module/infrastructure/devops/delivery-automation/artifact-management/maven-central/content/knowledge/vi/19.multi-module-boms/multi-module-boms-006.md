# Chọn phiên bản dùng chung hoặc độc lập và ghi rõ hệ quả

Một thư viện JVM có nhiều module cần một quy tắc version rõ ràng. Ví dụ hệ sinh thái **com.acme.libs** gồm **acme-core**, **acme-client**, **acme-adapter** và một BOM quản lý các module đó. Nhóm có thể phát hành tất cả module cùng version **4.2.0**, hoặc phát hành mỗi module theo nhịp riêng như **acme-core:2.4.1**, **acme-client:1.8.0**, **acme-adapter:3.1.2**. Cả hai cách đều hợp lệ, nhưng tác động tới dependency, kiểm thử tương thích, phát hành, hỗ trợ và cách người dùng nâng cấp rất khác nhau.

Trong chương **Đa mô-đun và BOM** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này giúp chọn giữa version dùng chung và version độc lập, đồng thời giải thích hệ quả của lựa chọn đó. Nội dung đi qua Maven multi-module, parent POM, BOM, Maven reactor, Gradle multi-project, **java-platform**, version catalog và quy trình phát hành lên Maven Central. Trọng tâm là phân biệt **version của module** với **version của bộ dependency được quản lý**, vì BOM có thể có version riêng và quản lý nhiều module mang các version khác nhau.

## 1. Trước tiên, phân biệt ba loại version

Trong một hệ thống đa module, từ “version” có thể nói tới ba thứ:

| Loại version | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Version của module/artifact | **com.acme.libs:acme-core:2.4.1** | Phiên bản của binary và API do module đó phát hành |
| Version của BOM/platform | **com.acme.libs:acme-bom:2026.11.0** | Phiên bản của bộ quy tắc chọn các module/dependency tương thích |
| Version của dependency bên thứ ba | **org.slf4j:slf4j-api:2.0.16** | Phiên bản thư viện ngoài mà các module dùng |

Ba loại này có thể trùng nhau, nhưng không có yêu cầu phải trùng. Ví dụ một BOM version **2026.11.0** có thể quản lý **acme-core:2.4.1**, **acme-client:1.8.0**, **acme-adapter:3.1.2** và **slf4j-api:2.0.16**.

BOM không đổi version của các module khi được import. Nó cung cấp quy tắc version cho những dependency mà consumer khai báo. Tương tự, parent POM có version riêng của artifact parent; việc module kế thừa cấu hình từ parent không bắt buộc module phải phát hành cùng version nếu child khai báo version riêng.

## 2. Ba chiến lược thường gặp

### 2.1. Dùng một version chung cho toàn bộ release train

Ví dụ:

~~~text
com.acme.libs:acme-parent:4.2.0
com.acme.libs:acme-core:4.2.0
com.acme.libs:acme-client:4.2.0
com.acme.libs:acme-adapter:4.2.0
com.acme.libs:acme-bom:4.2.0
~~~

Mọi module được kiểm thử và phát hành như một bộ. Khi một module có thay đổi cần phát hành, nhóm tạo release train mới và bump version của các module theo quy tắc đã thống nhất.

Cách này phù hợp khi:

- Các module phụ thuộc chặt vào nhau và thường được nâng cấp cùng lúc.
- API giữa module thay đổi đồng bộ.
- Nhóm muốn một tag, một release note tổng và một cửa sổ phát hành.
- Người dùng chủ yếu tiêu thụ cả bộ thư viện hoặc dùng BOM để chọn một bộ tương thích.
- Chi phí phát hành tất cả module cùng lúc thấp hơn chi phí quản lý nhiều nhánh version.

Hệ quả: thay đổi nhỏ ở một module cũng có thể làm các module còn lại nhận version mới dù binary của chúng không đổi về mặt chức năng. Đổi lại, người dùng dễ nhận diện một bộ module đã được nhóm kiểm thử cùng nhau. Nhóm cũng phải bảo đảm mọi artifact cần thiết trong release train đều được build, ký, publish và kiểm chứng.

### 2.2. Dùng version độc lập cho từng module

Ví dụ:

~~~text
com.acme.libs:acme-core:2.4.1
com.acme.libs:acme-client:1.8.0
com.acme.libs:acme-adapter:3.1.2
com.acme.libs:acme-bom:2026.11.0
~~~

Mỗi module tăng version khi chính module đó có thay đổi cần phát hành. Một module có thể có lịch release nhanh hơn module khác.

Cách này phù hợp khi:

- Module có API và vòng đời tương đối độc lập.
- Một số module thay đổi thường xuyên, module khác ổn định lâu dài.
- Người dùng chỉ cần một vài module, không cần nâng cấp toàn bộ bộ thư viện.
- Các module có nhóm bảo trì, mức độ tương thích hoặc nhịp phát hành khác nhau.
- Nhóm có năng lực quản lý dependency graph, compatibility matrix và release automation theo module.

Hệ quả: giảm số lần phát hành lại module không thay đổi, nhưng tăng số version cần theo dõi. Khi **acme-core** đổi API, nhóm phải xác định phiên bản **acme-client** và **acme-adapter** nào tương thích với core mới. BOM cần được cập nhật để mô tả một tập version đã được kiểm thử. Một release của **acme-core** không tự làm **acme-client** nhận version mới.

### 2.3. Dùng chiến lược lai

Không phải module nào trong hệ sinh thái cũng cần cùng mức độ gắn kết. Một nhóm có thể phát hành **acme-core**, **acme-api** và **acme-client** theo release train chung, trong khi adapter cho database hoặc cloud provider có version độc lập.

Ví dụ:

| Module | Version | Chính sách |
| --- | --- | --- |
| **acme-core** | **4.2.0** | Cùng release train |
| **acme-api** | **4.2.0** | Cùng release train |
| **acme-client** | **4.2.0** | Cùng release train |
| **acme-postgres-adapter** | **2.7.1** | Phát hành độc lập |
| **acme-cloud-adapter** | **1.9.3** | Phát hành độc lập |
| **acme-bom** | **2026.11.0** | Ghi nhận tập version đã kiểm thử |

Chiến lược lai hữu ích khi có một lõi API ổn định và nhiều integration tùy chọn. Tuy nhiên, phải viết rõ module nào thuộc release train nào, module nào có version riêng và BOM nào bảo đảm tập tương thích. Nếu không có quy tắc đó, chiến lược lai dễ biến thành nhiều cách đánh version không nhất quán.

## 3. So sánh hệ quả trước khi chọn

| Tiêu chí | Version dùng chung | Version độc lập |
| --- | --- | --- |
| Độ dễ hiểu với consumer | Dễ nhận diện một bộ release | Cần tra version từng module hoặc dùng BOM |
| Số lần phát hành | Có thể phát hành lại module không đổi | Chỉ phát hành module có thay đổi |
| Quản lý tương thích | Đơn giản hơn nếu module luôn được test cùng nhau | Cần compatibility matrix và kiểm thử tổ hợp |
| Dependency giữa module | Thường dùng cùng version | Phải ghi version module phụ thuộc rõ ràng |
| Release notes | Một bản tổng hợp cho release train | Có notes riêng, có thể thêm notes của BOM |
| Rollback/nâng cấp | Thường nâng cấp cả bộ | Có thể nâng cấp từng module nếu tương thích |
| CI/CD | Pipeline release theo một version/tag | Pipeline theo module hoặc tập module bị ảnh hưởng |
| BOM | Có thể mang cùng version release train | Thường đóng vai trò bản đồ version giữa các module |
| Rủi ro chính | Bump version lan rộng, phát hành nhiều artifact | Drift version, dependency mismatch, BOM lỗi thời |

Không có chiến lược nào luôn tốt hơn. Hãy chọn theo mức độ phụ thuộc và cam kết tương thích giữa các module. Nếu module được thiết kế, kiểm thử và hỗ trợ như một sản phẩm thống nhất, version chung thường dễ vận hành hơn. Nếu module có thể được tiêu thụ và phát hành độc lập, version riêng kết hợp BOM thường linh hoạt hơn.

## 4. Parent POM, aggregator POM và BOM không phải một khái niệm

Cả ba loại POM thường dùng **packaging=pom**, nhưng vai trò khác nhau:

| Loại POM | Làm gì? | Consumer sử dụng như thế nào? |
| --- | --- | --- |
| Parent POM | Cung cấp cấu hình kế thừa như properties, **dependencyManagement**, **pluginManagement**, plugin config | Khai báo trong phần **parent** |
| Aggregator POM | Khai báo **modules** để Maven Reactor build nhiều project trong một lần chạy | Thường dùng ở thư mục gốc khi build |
| BOM POM | Công bố các version được quản lý trong **dependencyManagement** | Import vào **dependencyManagement** bằng **type=pom**, **scope=import** |

Một POM có thể vừa là parent vừa là aggregator, hoặc parent đồng thời cung cấp dependency management. Tuy nhiên, BOM được thiết kế cho consumer quản lý dependency; nó không tự làm nhiệm vụ build reactor và cũng không cung cấp toàn bộ cấu hình build như một parent POM.

**Parent là quan hệ kế thừa; aggregator là quan hệ gom module để build; BOM là hợp đồng quản lý dependency version.** Đừng suy ra một POM làm đủ cả ba chỉ vì nó có **packaging=pom**.

Maven phân biệt rõ project inheritance và project aggregation trong [Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html). Maven Reactor thu thập module, sắp xếp thứ tự build và build các project theo thứ tự phù hợp; **dependencyManagement** và **pluginManagement** đơn thuần không tạo quan hệ sắp xếp reactor.

## 5. Maven: kế thừa version chung từ parent

Với chiến lược version chung, parent POM có thể đặt **groupId** và **version**; các module con kế thừa nếu không khai báo lại.

Ví dụ cấu trúc:

~~~text
acme-libraries/
├── pom.xml
├── acme-core/
│   └── pom.xml
├── acme-client/
│   └── pom.xml
└── acme-adapter/
    └── pom.xml
~~~

Parent/aggregator POM:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-parent</artifactId>
    <version>4.2.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>acme-core</module>
        <module>acme-client</module>
        <module>acme-adapter</module>
    </modules>
</project>
~~~

POM của **acme-core**:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.acme.libs</groupId>
        <artifactId>acme-parent</artifactId>
        <version>4.2.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>acme-core</artifactId>
</project>
~~~

Do child không khai báo lại **groupId** và **version**, tọa độ hiệu lực của nó là:

~~~text
com.acme.libs:acme-core:4.2.0
~~~

Các module con khác có thể dùng cùng parent và kế thừa version **4.2.0**. Khi module **acme-client** phụ thuộc **acme-core**, có thể ghi version bằng placeholder Maven **${project.version}** nếu hai module dùng chung version:

~~~xml
<dependency>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-core</artifactId>
    <version>${project.version}</version>
</dependency>
~~~

Cách này giúp version của dependency nội bộ đi cùng version module hiện tại. Chỉ dùng khi chính sách version chung thực sự áp dụng cho cả hai module.

## 6. Maven: version độc lập trong cùng một reactor

Maven cho phép child POM khai báo version riêng dù vẫn kế thừa cấu hình từ parent. Khi đó, version của parent và version của module là hai giá trị khác nhau.

Parent/aggregator:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-build-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>acme-core</module>
        <module>acme-client</module>
    </modules>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme.libs</groupId>
                <artifactId>acme-core</artifactId>
                <version>2.4.1</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

Child **acme-core**:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.acme.libs</groupId>
        <artifactId>acme-build-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>acme-core</artifactId>
    <version>2.4.1</version>
</project>
~~~

Child **acme-client** có thể dùng version riêng và khai báo dependency core không cần lặp version vì parent đã quản lý:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.acme.libs</groupId>
        <artifactId>acme-build-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>acme-client</artifactId>
    <version>1.8.0</version>

    <dependencies>
        <dependency>
            <groupId>com.acme.libs</groupId>
            <artifactId>acme-core</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

Tọa độ hiệu lực:

~~~text
com.acme.libs:acme-build-parent:1.0.0
com.acme.libs:acme-core:2.4.1
com.acme.libs:acme-client:1.8.0
~~~

Parent version **1.0.0** vẫn phải được khai báo trong quan hệ parent của child. Nếu parent POM được publish và child POM công khai tiếp tục tham chiếu parent đó, parent phải được consumer resolve trong repository; nếu dự án dùng Flatten Maven Plugin để tạo consumer POM, hãy kiểm tra POM đã flatten có còn yêu cầu parent hay không.

Với version độc lập, không dùng **${project.version}** một cách máy móc cho mọi dependency nội bộ. Nếu **acme-client:1.8.0** phụ thuộc **acme-core:2.4.1**, version phải phản ánh version core đã được kiểm thử. Có thể quản lý version qua **dependencyManagement**, properties riêng hoặc BOM. Khi core lên **2.5.0**, nhóm phải đánh giá client có tương thích không trước khi thay version quản lý.

## 7. BOM Maven: công bố một bộ version đã được kiểm thử

BOM thường là một POM có **packaging=pom** và phần **dependencyManagement**. BOM không chứa binary của **acme-core** hoặc **acme-client**; nó chỉ quản lý version của những artifact đó.

Ví dụ BOM cho chiến lược version độc lập:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-bom</artifactId>
    <version>2026.11.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme.libs</groupId>
                <artifactId>acme-core</artifactId>
                <version>2.4.1</version>
            </dependency>
            <dependency>
                <groupId>com.acme.libs</groupId>
                <artifactId>acme-client</artifactId>
                <version>1.8.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.libs</groupId>
                <artifactId>acme-adapter</artifactId>
                <version>3.1.2</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

Consumer Maven import BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.libs</groupId>
            <artifactId>acme-bom</artifactId>
            <version>2026.11.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.acme.libs</groupId>
        <artifactId>acme-core</artifactId>
    </dependency>
    <dependency>
        <groupId>com.acme.libs</groupId>
        <artifactId>acme-client</artifactId>
    </dependency>
</dependencies>
~~~

Consumer chỉ cần khai báo dependency; Maven lấy version từ BOM đã import. Nhưng **import BOM không tự thêm các module vào dependency graph**. Consumer vẫn phải khai báo **acme-core**, **acme-client** hoặc module cần dùng trong **dependencies**. BOM chỉ quản lý version cho các dependency được khai báo trực tiếp hoặc được kéo vào graph theo quy tắc Maven.

Version của BOM **2026.11.0** có thể tăng khi tập version tương thích thay đổi, ngay cả khi một số module không đổi. Khi BOM đã phát hành lên Maven Central, không ghi đè nội dung cùng GAV; hãy tạo version BOM mới. Tài liệu chính thức: [Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html).

## 8. BOM và release train dùng chung version

Nếu mọi module có cùng version, BOM có thể quản lý chúng bằng một version chung. Ví dụ:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.libs</groupId>
            <artifactId>acme-core</artifactId>
            <version>4.2.0</version>
        </dependency>
        <dependency>
            <groupId>com.acme.libs</groupId>
            <artifactId>acme-client</artifactId>
            <version>4.2.0</version>
        </dependency>
        <dependency>
            <groupId>com.acme.libs</groupId>
            <artifactId>acme-adapter</artifactId>
            <version>4.2.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

BOM có thể mang version **4.2.0** cùng release train. Consumer import một BOM là có được bộ version của release đó.

Điểm lợi là mapping đơn giản, nhưng BOM vẫn có giá trị riêng: nó ghi nhận chính thức các artifact được nhóm kiểm thử cùng nhau và giúp consumer tránh khai báo lặp version. Nếu hệ sinh thái có module tùy chọn hoặc adapter không phát hành trong mọi release train, BOM có thể chỉ quản lý những module đã được xác nhận tương thích.

## 9. Maven Reactor: build chung không có nghĩa version phải chung

Maven Reactor thu thập các module từ aggregator POM, sắp xếp chúng theo quan hệ phụ thuộc và build theo thứ tự. Reactor hỗ trợ build các module có version độc lập trong cùng một lần chạy; version chung không phải điều kiện để aggregator hoạt động.

Các lệnh hữu ích:

~~~bash
# Build tất cả module trong reactor
./mvnw -B -ntp verify

# Build client và các module mà client phụ thuộc
./mvnw -B -ntp -pl :acme-client -am verify

# Build core cùng các module phụ thuộc ngược lại
./mvnw -B -ntp -pl :acme-core -am -amd verify
~~~

**-pl** chọn project; **-am** thêm các project mà project được chọn cần; **-amd** thêm các project phụ thuộc vào project được chọn. Reactor sort dựa trên các quan hệ project dependency, parent và plugin/build extension theo quy tắc Maven. Chỉ khai báo một tọa độ trong **dependencyManagement** không tự tạo dependency hay bảo đảm thứ tự build.

Với version độc lập, hãy xác nhận dependency của module đang trỏ tới đúng version của module khác trong reactor. Nếu version dependency không khớp với artifact module hiện tại, build có thể resolve một artifact từ repository thay vì module đang được build, dẫn tới kiểm thử sai binary.

## 10. Maven CI-friendly versions khi dùng version chung

Maven hỗ trợ các placeholder CI-friendly có tên **revision**, **sha1** và **changelist** trong trường version. Ví dụ parent POM:

~~~xml
<version>${revision}</version>

<properties>
    <revision>4.2.0-SNAPSHOT</revision>
</properties>
~~~

Các child dùng cùng parent version:

~~~xml
<parent>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-parent</artifactId>
    <version>${revision}</version>
</parent>
~~~

Khi khai báo dependency giữa các module cùng version, Maven hướng dẫn dùng **${project.version}**, không thay bằng **${revision}**:

~~~xml
<dependency>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-core</artifactId>
    <version>${project.version}</version>
</dependency>
~~~

Với Maven 3, cấu hình CI-friendly version cần Flatten Maven Plugin để POM được cài hoặc deploy có thể được consumer sử dụng. Tài liệu Apache chỉ rõ nếu không flatten, POM được deploy có thể không consumable theo cách mong muốn. Maven 4 với model 4.1.0 có cơ chế automatic version resolution và không cần cùng cách dùng Flatten cho trường hợp đó; hãy kiểm tra phiên bản Maven và model POM đang sử dụng.

Không tự thay **revision** bằng tên property tùy ý trong trường version. Maven CI-friendly version chỉ hỗ trợ các tên placeholder được tài liệu quy định. Tham khảo [Maven — CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html).

## 11. Gradle multi-project: chia sẻ version cho toàn bộ subprojects

Gradle multi-project build có root project và các subprojects được khai báo trong **settings.gradle.kts**. Project dependency như **implementation(project(":core"))** cho phép Gradle xây module phụ thuộc trước module sử dụng nó.

Với release train chung, có thể đặt group/version tại root và áp dụng cho subprojects:

~~~kotlin
// Root build.gradle.kts
group = "com.acme.libs"

val releaseVersion = providers.gradleProperty("releaseVersion")
    .orElse("4.2.0-SNAPSHOT")

subprojects {
    group = rootProject.group
    version = releaseVersion.get()
}
~~~

Khai báo giá trị release khi chạy build:

~~~bash
./gradlew -PreleaseVersion=4.2.0 clean build
~~~

Các module khi publish sẽ dùng cùng group và version nếu không override. Cách quản lý thực tế có thể được đưa vào convention plugin để tránh lặp logic khi build lớn. Root project không nhất thiết phải được publish như một artifact; nó có thể chỉ điều phối build.

## 12. Gradle: version độc lập và project dependencies

Nếu module có vòng đời riêng, đặt version ở từng subproject:

~~~kotlin
// Root build.gradle.kts
group = "com.acme.libs"

project(":core") {
    version = "2.4.1"
}

project(":client") {
    version = "1.8.0"
}

project(":adapter") {
    version = "3.1.2"
}
~~~

Trong **client/build.gradle.kts**:

~~~kotlin
dependencies {
    implementation(project(":core"))
}
~~~

Project dependency trỏ tới project trong cùng build; Gradle điều phối thứ tự build và dùng variant phù hợp. Khi publish module, metadata sẽ phản ánh tọa độ/version của dependency theo mô hình publication. Kiểm tra POM và Gradle Module Metadata đã sinh để xác nhận version mà consumer nhận được.

Với version độc lập, khi **core** lên **2.5.0**, nhóm cần xác định **client:1.8.0** có tương thích không. Nếu cần thay đổi dependency hoặc API, có thể phát hành **client:1.8.1** hoặc version mới theo chính sách tương thích của dự án. Không tăng version của tất cả module một cách tự động nếu chúng không cùng release train.

## 13. Gradle Java Platform: tạo BOM từ dependency constraints

Gradle có plugin **java-platform** để tạo platform chứa dependency constraints. Platform không chứa source code hoặc binary; nó mô tả các module và version nên được dùng cùng nhau. Plugin này không được áp dụng đồng thời với **java** hoặc **java-library** trong cùng một project, vì một project là platform hoặc sản xuất binary.

Ví dụ module **platform**:

~~~kotlin
plugins {
    id("java-platform")
    id("maven-publish")
}

group = "com.acme.libs"
version = "2026.11.0"

dependencies {
    constraints {
        api(project(":core"))
        api(project(":client"))
        api(project(":adapter"))
        api("org.slf4j:slf4j-api:2.0.16")
    }
}

publishing {
    publications {
        create<MavenPublication>("bom") {
            from(components["javaPlatform"])
            artifactId = "acme-bom"
        }
    }
}
~~~

Các constraint **api(project(":core"))** và tương tự lấy tọa độ/version từ project được tham chiếu, rồi được biểu diễn trong metadata publication. Đây là cách thuận tiện để BOM theo kịp version độc lập của subprojects trong cùng build.

**maven-publish** cùng component **javaPlatform** tạo POM BOM có phần **dependencyManagement**. Gradle cũng có thể publish Gradle Module Metadata để consumer Gradle giữ được thông tin platform. Tài liệu: [Gradle — The Java Platform Plugin](https://docs.gradle.org/current/userguide/java_platform_plugin.html).

### 13.1. Dùng BOM trong Gradle consumer

~~~kotlin
dependencies {
    implementation(platform("com.acme.libs:acme-bom:2026.11.0"))

    implementation("com.acme.libs:core")
    implementation("com.acme.libs:client")
}
~~~

Với platform thông thường, constraints tham gia giải quyết version và giúp các module phối hợp. Nếu dùng **enforcedPlatform**, Gradle chuyển các constraints thành strict versions; các version đó có thể lan truyền tới consumer của library. Vì vậy, **enforcedPlatform** thường phù hợp hơn cho application cần pin một bộ dependency, còn library công khai nên cân nhắc kỹ tác động tới dependency graph của người dùng.

## 14. Version Catalog không thay thế BOM hoặc platform

Gradle version catalog trong **gradle/libs.versions.toml** giúp tập trung coordinates và version để build script có accessor an toàn kiểu:

~~~toml
[versions]
junit = "5.11.0"
slf4j = "2.0.16"

[libraries]
junit-api = { module = "org.junit.jupiter:junit-jupiter-api", version.ref = "junit" }
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }
~~~

Catalog hữu ích để các subprojects dùng cùng khai báo dependency. Nhưng version catalog chỉ chuẩn hóa các version được khai báo; nó không tự tạo một module platform, không tự publish BOM và không tự ép conflict resolution chọn version catalog nếu dependency graph có platform hoặc constraint khác.

Có thể kết hợp catalog với platform:

- Catalog giúp build script khai báo dependency thống nhất.
- Platform/BOM giúp quản lý version constraints trong dependency graph và chia sẻ quy tắc với consumer.
- Dependency locking ghi nhận kết quả resolve trong build khi cần reproducibility.

Không đưa nhầm **libs.versions.toml** vào vị trí BOM trong Maven Central. BOM là artifact POM được publish với GAV; version catalog là cấu hình của Gradle build. Tài liệu: [Gradle — Using Catalogs with Platforms](https://docs.gradle.org/current/userguide/centralizing_catalog_platform.html).

## 15. Hệ quả đối với phát hành Maven Central

Dù chọn version chung hay độc lập, mỗi module được công bố là một component có GAV riêng. BOM cũng là một component POM có GAV riêng. Parent POM được các child POM công khai tham chiếu cũng cần được consumer resolve, trừ khi POM đã được flatten theo cách loại bỏ quan hệ parent thích hợp.

Với version chung:

1. Chốt một release version và tag/commit cho toàn bộ release train.
2. Build/test tất cả module trong reactor hoặc Gradle multi-project.
3. Tạo POM, JAR, sources/Javadoc, chữ ký và checksum cho từng module cần phát hành.
4. Kiểm tra parent POM và BOM có đúng version release.
5. Tạo deployment bundle gồm đúng các component.
6. Validation và publish; sau đó thử consumer import BOM và resolve các module.

Với version độc lập:

1. Chốt version mới cho từng module thay đổi.
2. Xác nhận dependency nội bộ trỏ tới version đã được kiểm thử.
3. Build module thay đổi cùng các module phụ thuộc cần thiết.
4. Publish từng component mới và xác minh chúng đã có thể resolve.
5. Cập nhật BOM để trỏ tới tập version tương thích; tăng version BOM.
6. Publish BOM sau khi các module mà BOM tham chiếu đã sẵn sàng.
7. Tạo release notes/compatibility matrix mô tả tập version đã kiểm thử.

**Không publish BOM trước khi các artifact mà BOM tham chiếu có thể được consumer resolve.** Nếu BOM xuất hiện nhưng **acme-core:2.4.1** chưa có trên Central, người dùng import BOM rồi khai báo core sẽ gặp lỗi phân giải dependency. Khi phát hành nhiều module trong một deployment bundle, hãy kiểm tra tất cả component và validation của Portal theo quy trình đã cấu hình.

Maven Central không cho phép ghi đè tùy ý nội dung của cùng một tọa độ đã công khai. Một version sai cần được xử lý theo chính sách release bất biến; thông thường phát hành version sửa mới và cập nhật BOM, thay vì thay nội dung của GAV cũ.

## 16. Quản lý tương thích và thay đổi version

Version độc lập chỉ có ích khi nhóm biết module nào tương thích với module nào. Một compatibility matrix đơn giản có thể ghi:

| BOM version | **acme-core** | **acme-client** | **acme-adapter** | Kết quả kiểm thử |
| --- | --- | --- | --- | --- |
| **2026.10.0** | **2.4.0** | **1.7.2** | **3.1.1** | Bộ release trước |
| **2026.11.0** | **2.4.1** | **1.8.0** | **3.1.2** | Đã kiểm thử tích hợp |
| **2026.12.0** | **2.5.0** | **1.8.1** | **3.2.0** | Bộ release kế tiếp |

Ma trận phải phản ánh kết quả test thật, không phải chỉ những version mới nhất đang tồn tại. Với module có API public, hãy kiểm tra binary/API compatibility và behavior giữa các module. Nếu **acme-core** thay đổi API mà **acme-client** chưa hỗ trợ, không đưa cặp version đó vào BOM chỉ vì cả hai đã build thành công riêng lẻ.

Khi thay đổi một module:

- Xác định module phụ thuộc trực tiếp và bắc cầu.
- Kiểm tra API/behavior có tương thích ngược không.
- Chạy integration tests với các version dự kiến của module liên quan.
- Cập nhật dependency management và BOM.
- Phát hành notes ghi rõ version tối thiểu hoặc tập version được hỗ trợ nếu có.
- Giữ BOM cũ để người dùng hiện tại tiếp tục resolve bộ version cũ.

BOM là một hợp đồng về lựa chọn dependency, không phải bằng chứng tự động rằng mọi tổ hợp module đều tương thích. Chính sách kiểm thử và quy trình release mới tạo ra bằng chứng đó.

## 17. Những lỗi thường gặp khi quản lý version đa module

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Child POM dùng parent version không tồn tại | Parent version bị bump nhưng child chưa cập nhật | Đồng bộ parent reference và publish parent trước/đồng thời theo bundle |
| Module client resolve nhầm core cũ | Dependency version không khớp module trong reactor hoặc repository | Kiểm tra effective POM, dependency tree và GAV của reactor module |
| BOM import thành công nhưng dependency không được thêm | BOM chỉ quản lý version, không khai báo dependency thực tế cho consumer | Khai báo module cần dùng trong **dependencies** |
| BOM trỏ tới module chưa publish | Publish BOM trước hoặc thiếu component trong release | Publish/verify module trước rồi phát hành BOM mới |
| Version catalog không khóa version resolve | Catalog chỉ khai báo version requested | Dùng platform/constraints và locking phù hợp |
| **enforcedPlatform** gây conflict cho consumer library | Strict constraints lan truyền tới graph của consumer | Cân nhắc **platform** hoặc constraint mềm hơn cho library |
| Module không đổi vẫn bị bump version | Release train chung được áp dụng quá rộng | Xem xét version độc lập hoặc chiến lược lai |
| Module thay đổi API nhưng BOM không đổi | Compatibility mapping bị bỏ sót | Cập nhật BOM version và compatibility matrix |
| Maven CI-friendly POM không resolve sau deploy | Chưa flatten POM theo hướng dẫn Maven 3 | Cấu hình Flatten Maven Plugin hoặc dùng model Maven 4 phù hợp |
| **dependencyManagement** được kỳ vọng tự tạo reactor order | Quản lý version bị nhầm với dependency thực tế | Khai báo dependency thật và dùng **-am** khi cần |

## 18. Quy trình ra quyết định và release

~~~mermaid
flowchart TD
    A["Liệt kê module và quan hệ phụ thuộc"] --> B{"Các module có được release và hỗ trợ cùng nhau?"}
    B -->|"Có, gắn kết chặt"| C["Chọn version chung / release train"]
    B -->|"Không, vòng đời riêng"| D["Chọn version độc lập"]
    B -->|"Một phần"| E["Chọn chiến lược lai"]
    C --> F["Chốt GAV và version cho cả bộ"]
    D --> G["Chốt version cho từng module"]
    E --> H["Phân nhóm module theo release train"]
    F --> I["Tạo hoặc cập nhật BOM"]
    G --> I
    H --> I
    I --> J["Build và kiểm thử compatibility matrix"]
    J --> K["Publish module artifacts"]
    K --> L["Publish BOM đã kiểm tra"]
    L --> M["Kiểm tra consumer resolve"]
    M --> N["Ghi release notes và release record"]
~~~

Trước khi chốt chiến lược, trả lời các câu hỏi:

1. Người dùng thường nâng cấp một module hay cả bộ?
2. Các module có phụ thuộc API chặt và phải release cùng nhau không?
3. Có cần hỗ trợ nhiều version của một module trong cùng thời điểm không?
4. Nhóm có thể tự động xác định module bị ảnh hưởng và test các tổ hợp version không?
5. Ai chịu trách nhiệm cập nhật BOM và compatibility matrix?
6. Có quy tắc rõ ràng cho breaking changes, deprecation và version migration không?
7. Parent POM và BOM có version/lịch phát hành riêng hay dùng chung release train?

Nếu chưa có kiểm thử tương thích tự động và người dùng chủ yếu dùng trọn bộ thư viện, version chung thường dễ kiểm soát hơn. Khi module có vòng đời độc lập và nhóm có thể duy trì compatibility matrix, version độc lập kết hợp BOM đem lại quyền nâng cấp linh hoạt hơn.

## 19. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập.** Một thư viện có ba module:

~~~text
com.acme.libs:acme-core
com.acme.libs:acme-client
com.acme.libs:acme-adapter
~~~

**acme-client** phụ thuộc **acme-core**; **acme-adapter** phụ thuộc **acme-core** nhưng được phát hành theo lịch riêng. Nhóm muốn người dùng có thể import một BOM để nhận bộ version đã kiểm thử.

Hãy thiết kế hai phương án:

1. Phương án release train chung với version **4.2.0** cho cả ba module.
2. Phương án version độc lập với **acme-core:2.4.1**, **acme-client:1.8.0**, **acme-adapter:3.1.2** và BOM **2026.11.0**.

Với mỗi phương án:

- Xác định version của parent POM, aggregator và BOM.
- Viết phần dependency management/BOM.
- Mô tả cách **acme-client** tham chiếu **acme-core**.
- Chỉ ra module nào cần build/test khi core thay đổi.
- Xác định thứ tự publish module và BOM.
- Viết một compatibility matrix nhỏ và release notes cho BOM.
- Nêu ưu/nhược điểm với consumer chỉ muốn dùng **acme-core**.

**Câu 1.** Maven child POM có bắt buộc dùng cùng version với parent không?

**Đáp án:** Không. Child có thể kế thừa groupId/version khi không khai báo lại, hoặc override version của chính nó. Parent version vẫn là tọa độ của POM cha mà child tham chiếu.

**Câu 2.** Aggregator POM có tự động khiến các child kế thừa version không?

**Đáp án:** Không. Aggregation khai báo các module để Maven Reactor build cùng nhau. Inheritance yêu cầu child khai báo **parent** và có thể kế thừa groupId/version cùng cấu hình từ parent.

**Câu 3.** Import một BOM Maven có tự thêm tất cả module trong BOM vào dependency graph không?

**Đáp án:** Không. BOM quản lý version trong **dependencyManagement**. Consumer vẫn phải khai báo các dependency muốn sử dụng.

**Câu 4.** Khi các module dùng version độc lập, BOM nên ghi version nào?

**Đáp án:** Ghi version cụ thể của từng module đã được kiểm thử cùng nhau. Version của BOM là version riêng của bộ quy tắc đó và có thể tăng khi tập version tương thích thay đổi.

**Câu 5.** Gradle version catalog có thay thế **java-platform** không?

**Đáp án:** Không hoàn toàn. Catalog chuẩn hóa tọa độ/version khai báo trong build script; platform đưa dependency constraints vào graph và ảnh hưởng version resolution, có thể publish thành Maven BOM.

**Câu 6.** Vì sao cần cẩn trọng với **enforcedPlatform** trong thư viện công khai?

**Đáp án:** Nó biến constraints thành strict versions và có thể truyền các ràng buộc đó tới consumer, khiến dependency khác version bị conflict. Với library, nên cân nhắc platform thông thường hoặc constraints linh hoạt hơn.

**Câu 7.** Có thể publish BOM trước các module mà nó tham chiếu không?

**Đáp án:** Không nên. Consumer có thể import BOM nhưng không resolve được dependency version mà BOM chỉ định nếu artifact tương ứng chưa có trên repository. Hãy publish và xác minh module artifacts trước khi công bố BOM.

---

## Tài liệu tham khảo chính thức

- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Introduction to the POM: Inheritance and Aggregation](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Introduction to the Dependency Mechanism and BOM POMs](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Maven CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html)
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html)
- [Gradle — The Java Platform Plugin](https://docs.gradle.org/current/userguide/java_platform_plugin.html)
- [Gradle — Platforms and BOMs](https://docs.gradle.org/current/userguide/platforms.html)
- [Gradle — Declaring Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html)
- [Gradle — Using Catalogs with Platforms](https://docs.gradle.org/current/userguide/centralizing_catalog_platform.html)

Tài liệu Maven và Gradle có thể thay đổi theo phiên bản. Maven CI-friendly version có lưu ý riêng cho Maven 3 và Maven 4; Gradle platform và version catalog cũng có semantics khác nhau. Hãy dùng Maven/Gradle Wrapper của dự án và kiểm tra POM, Gradle Module Metadata cùng dependency graph thực tế trước khi phát hành.

**Nguyên tắc áp dụng:** Chọn version chung khi các module là một sản phẩm phát hành đồng bộ; chọn version độc lập khi module có vòng đời riêng và nhóm kiểm soát được tương thích; dùng BOM để công bố một tập version đã được kiểm thử. Ghi rõ quan hệ giữa module, parent, BOM và dependency để consumer biết chính xác mình đang nâng cấp thành phần nào.


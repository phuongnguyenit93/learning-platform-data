# Chọn phiên bản starter tương thích Spring Boot và JDK

Chọn MyBatis Spring Boot Starter là chọn một bộ thư viện cùng hoạt động, không chỉ chọn một số phiên bản riêng lẻ. Starter phải tương thích với dòng Spring Boot của ứng dụng; các thư viện MyBatis-Spring bên dưới phải tương thích với Spring Framework; toàn bộ thành phần phải chạy được trên JDK dùng ở môi trường triển khai.

Cách chọn đáng tin cậy là xác định Spring Boot và JDK trước, đối chiếu ma trận tương thích của dòng starter cụ thể, rồi kiểm tra dependency graph và chạy một kiểm thử tích hợp. Không suy ra tương thích chỉ vì số major giống nhau hoặc vì quá trình tải dependency thành công.

Bài học trình bày quy trình lựa chọn và kiểm chứng. Các giá trị như `BOOT_VERSION_DA_XAC_MINH` và `STARTER_VERSION_DA_XAC_MINH` trong ví dụ là chỗ cần thay bằng phiên bản đã được đối chiếu; chúng không phải tọa độ có thể tải từ repository. Bài không gán nhãn một phiên bản là mới nhất hoặc coi một ma trận chưa được xác minh là ma trận hiện hành.

## 1. Các lớp phiên bản trong một ứng dụng

```mermaid
flowchart TD
    A[Ứng dụng Spring Boot] --> B[Spring Boot và bộ thư viện được quản lý]
    A --> C[MyBatis Spring Boot Starter]
    C --> D[MyBatis Spring Boot Autoconfigure]
    C --> E[MyBatis-Spring]
    C --> F[MyBatis core]
    B --> G[Spring Framework]
    E --> G
    B --> H[Datasource và hạ tầng JDBC]
    H --> I[JDBC driver]
    G --> J[JDK build và runtime]
    E --> J
    F --> J
    I --> J
```

Mỗi lớp có một loại yêu cầu:

| Thành phần | Điều cần đối chiếu |
|---|---|
| Spring Boot | JDK hỗ trợ, Spring Framework và cơ chế tự cấu hình đi kèm |
| Starter MyBatis | Dòng Spring Boot được hỗ trợ, JDK tối thiểu, các dependency đi kèm |
| MyBatis-Spring | Tương thích API và vòng đời tài nguyên với Spring Framework |
| MyBatis core | Các API và hành vi mapper/executor được sử dụng |
| JDBC driver | JDK, phiên bản hệ quản trị và các tính năng JDBC cần dùng |
| Plugin build | JDK có thể dùng để chạy Maven/Gradle và plugin tương ứng |

Một dự án có thể biên dịch được với một bộ dependency nhưng lỗi khi Spring khởi tạo context, khi scan mapper hoặc khi thực thi SQL. Vì vậy, việc chọn phiên bản phải được kiểm chứng ở nhiều mức.

## 2. Bắt đầu từ nền tảng của dự án

Với dự án đang tồn tại, ghi lại ít nhất:

```text
Spring Boot đang dùng:
JDK chạy build:
Mức Java dùng để biên dịch mã ứng dụng:
JDK trong image hoặc máy triển khai:
Maven/Gradle và wrapper:
JDBC driver:
Các override thư viện Spring/MyBatis hiện có:
```

Không chỉ đọc `java.version` rồi kết luận JDK đã thống nhất. Giá trị đó có thể ảnh hưởng cấu hình compiler, nhưng JVM chạy IDE, Maven, Gradle daemon, test và ứng dụng triển khai vẫn có thể khác nhau.

Với dự án mới, hãy chọn dòng Spring Boot và JDK theo yêu cầu triển khai cùng chính sách hỗ trợ của tổ chức, sau đó chọn starter nằm trong vùng tương thích của bộ nền tảng đó. Không cần chọn starter trước rồi ép mọi thành phần khác chạy theo nó.

## 3. Cách sử dụng ma trận tương thích

Đối với dòng starter đang xem xét, cần tìm thông tin tương thích từ tài liệu hoặc release notes chính thức của chính dòng đó. Các thông tin cần ghi lại:

1. Dòng và phạm vi Spring Boot được hỗ trợ.
2. JDK tối thiểu và các yêu cầu liên quan.
3. Dòng MyBatis-Spring được sử dụng.
4. Thay đổi đáng chú ý về cấu hình, auto-configuration hoặc dependency.
5. Những hạn chế hoặc bước chuyển đổi giữa các dòng major.

Không coi một bảng dành cho dòng phát triển hiện tại là bằng chứng cho mọi bản phát hành cũ. Ngược lại, một ví dụ cũ từng chạy được cũng không chứng minh nó phù hợp với dòng Spring Boot đang nâng cấp.

Một bảng quyết định nên có dạng:

| Ràng buộc của ứng dụng | Yêu cầu đối với ứng viên starter |
|---|---|
| Dùng một phiên bản Boot cụ thể | Phiên bản đó nằm trong phạm vi hỗ trợ được công bố |
| Runtime chỉ có một mức JDK nhất định | Starter và toàn bộ dependency không yêu cầu JDK cao hơn |
| Có cấu hình datasource, mapper scan hoặc plugin riêng | Cơ chế tự cấu hình và API cần dùng vẫn tương thích |
| Có một bộ kiểm thử tích hợp hiện có | Bộ phiên bản phải vượt qua kiểm thử đó |
| Cần duy trì trong một khoảng thời gian | Chính sách hỗ trợ phải phù hợp với kế hoạch bảo trì |

Không chỉ nhìn tên file JAR. Một số artifact giữ nguyên tên qua nhiều dòng framework trong khi API bên trong đã thay đổi.

## 4. Số major không phải quy tắc ánh xạ tổng quát

Có thể tồn tại các dòng starter được phát hành cho một thế hệ Spring Boot cụ thể, nhưng không nên xây dựng quy tắc kiểu:

```text
major của starter phải bằng major của Spring Boot
```

Đây không phải một hợp đồng chung của Maven, Spring Boot hoặc MyBatis. Những dự án khác nhau có chu kỳ đánh số riêng; ngay trong một dòng major cũng có thể xuất hiện yêu cầu minor hoặc mức JDK mới cần xem xét.

Cũng không suy ra rằng một starter chạy trên Spring Boot minor A thì tự động được hỗ trợ trên mọi minor B về sau. Hãy xem phạm vi được công bố và kiểm tra bộ dependency thực sự được giải quyết.

## 5. JDK tối thiểu, JDK build và mức bytecode

Ba khái niệm thường bị gộp nhầm:

| Khái niệm | Ví dụ ý nghĩa |
|---|---|
| JDK chạy công cụ build | JVM dùng để chạy Maven hoặc Gradle |
| Mức `release`/target của mã ứng dụng | Mức API và bytecode mà compiler tạo cho source của ứng dụng |
| JDK chạy ứng dụng | JVM phải tải được bytecode của ứng dụng và mọi dependency |

Một số major version của class file:

| Mức Java | Major version của class file |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |

Nếu một dependency được biên dịch thành bytecode Java 17, đặt mã ứng dụng biên dịch xuống Java 11 không làm JAR dependency đó tự biến thành Java 11. Chạy trên runtime không đủ mức có thể gây `UnsupportedClassVersionError`.

Ví dụ lỗi có ý nghĩa tương tự:

```text
Dependency dùng class file version 61
Runtime chỉ nhận đến class file version 55
```

Đây là bất tương thích Java 17 với runtime Java 11, không phải lỗi XML mapper hay cấu hình datasource.

Cấu hình `--release` giúp kiểm soát mã do chính dự án biên dịch. Nó không thay thế việc kiểm tra yêu cầu JDK của thư viện bên ngoài.

## 6. Kiểm tra JDK thực tế trên từng đường chạy

Ví dụ lệnh trên Windows PowerShell:

```powershell
java -version
javac -version
.\mvnw.cmd -version
```

Với Gradle:

```powershell
.\gradlew.bat --version
```

Đối chiếu:

- `java` trên PATH có phải JVM ứng dụng sẽ dùng không?
- Maven báo Java home nào?
- Gradle daemon và Java toolchain đang dùng JDK nào?
- IDE chạy test bằng JDK của project hay JDK riêng trong run configuration?
- Container hoặc máy triển khai có cùng mức Java đã chọn không?

Một toolchain có thể dùng JDK khác để biên dịch trong khi JVM chạy build vẫn là một phiên bản khác. Việc đó có thể hợp lệ nếu được cấu hình có chủ đích, nhưng phải bảo đảm tất cả mức đều đáp ứng yêu cầu của công cụ và thư viện.

Nên dùng Maven Wrapper hoặc Gradle Wrapper để thống nhất công cụ build, đồng thời cấu hình JDK nhất quán trong CI. Wrapper không tự bảo đảm JDK của mọi môi trường giống nhau.

## 7. Khai báo starter trong Maven

Một cấu trúc minh họa:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>BOOT_VERSION_DA_XAC_MINH</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>mybatis-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
        <mybatis-spring-boot.version>STARTER_VERSION_DA_XAC_MINH</mybatis-spring-boot.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.mybatis.spring.boot</groupId>
            <artifactId>mybatis-spring-boot-starter</artifactId>
            <version>${mybatis-spring-boot.version}</version>
        </dependency>

        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
            <scope>runtime</scope>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

Trong ví dụ, `17` là một lựa chọn Java minh họa, chỉ dùng khi cả Boot, starter, driver và môi trường triển khai đã được xác nhận phù hợp. Không coi con số này là yêu cầu cho mọi dòng starter hoặc mọi ứng dụng.

Hai placeholder phiên bản phải được thay trước khi build. Tên version của parent được ghi trực tiếp trong ví dụ; không dựa vào một property tùy ý ở phần properties của chính POM để giải quyết parent trước khi Maven tải nó.

Driver PostgreSQL chỉ là ví dụ. Ứng dụng dùng hệ quản trị khác cần driver tương ứng và kiểm tra yêu cầu tương thích riêng.

## 8. BOM của Spring Boot không tự giải quyết mọi lựa chọn

Spring Boot quản lý phiên bản của nhiều dependency thông qua parent/BOM. Nhưng không nên mặc định mọi starter bên thứ ba đều đã được Boot BOM quản lý.

Cần kiểm tra effective POM hoặc dependency management thực tế để biết:

- Dependency nào đã có version được quản lý.
- Version nào do dự án khai báo trực tiếp.
- Version nào bị override bởi parent, BOM khác hoặc dependency management nội bộ.

Khai báo version cho starter ở một chỗ rõ ràng giúp việc nâng cấp có thể kiểm soát. Đồng thời, tránh thêm thủ công version cho MyBatis core hoặc MyBatis-Spring nếu starter đã cung cấp một bộ tương thích và dự án chưa có lý do được kiểm chứng để thay đổi.

Ví dụ cần xem xét kỹ:

```xml
<!-- Không thêm các override như thế này chỉ vì muốn số phiên bản lớn hơn. -->
<dependency>
    <groupId>org.mybatis</groupId>
    <artifactId>mybatis-spring</artifactId>
    <version>VERSION_OVERRIDE_CHUA_KIEM_CHUNG</version>
</dependency>
```

Một override có thể làm starter được chọn đúng nhưng runtime lại dùng một thư viện tích hợp Spring khác với bộ đã được kiểm chứng.

Nếu bắt buộc override để sửa một vấn đề cụ thể, hãy ghi rõ lý do, phạm vi tương thích và kết quả kiểm thử. Đừng coi việc dependency tree chỉ còn một version là bằng chứng đầy đủ cho tương thích API.

## 9. Kiểm tra dependency graph Maven

Các lệnh minh họa:

```powershell
.\mvnw.cmd dependency:tree "-Dincludes=org.mybatis:*,org.mybatis.spring.boot:*,org.springframework:*,org.springframework.boot:*"
```

```powershell
.\mvnw.cmd help:effective-pom
```

Cần xem phiên bản được **chọn thực sự**, không chỉ phiên bản viết trong file POM đầu tiên mở ra. Maven có thể loại một ứng viên do xung đột hoặc thay version theo dependency management.

Các artifact đáng chú ý:

```text
org.mybatis.spring.boot:mybatis-spring-boot-starter
org.mybatis.spring.boot:mybatis-spring-boot-autoconfigure
org.mybatis:mybatis-spring
org.mybatis:mybatis
org.springframework:spring-core
org.springframework:spring-context
org.springframework:spring-jdbc
org.springframework:spring-tx
```

Bộ Spring Framework cũng phải thống nhất theo cơ chế quản lý đã chọn. Không chỉ sửa riêng một JAR Spring để một lỗi linkage tạm biến mất rồi bỏ qua các JAR còn lại.

Nếu dùng parent/BOM nội bộ, kiểm tra cả những override ẩn ở tầng đó. Phiên bản starter đúng trong module con chưa chắc tạo ra bộ runtime đúng.

## 10. Cấu hình Gradle theo cùng nguyên tắc

Ví dụ Kotlin DSL sau là đoạn dependency minh họa; dự án cần có Java plugin và cơ chế quản lý dependency Spring Boot phù hợp:

```kotlin
val mybatisStarterVersion = "STARTER_VERSION_DA_XAC_MINH"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(
        "org.mybatis.spring.boot:mybatis-spring-boot-starter:$mybatisStarterVersion"
    )
    runtimeOnly("org.postgresql:postgresql")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Các dependency không ghi version trong đoạn này cần được quản lý bởi platform/BOM hoặc cơ chế dependency management đã cấu hình. Đoạn trích không tự cung cấp toàn bộ cấu hình build.

Kiểm tra runtime graph:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
```

```powershell
.\gradlew.bat dependencyInsight --dependency mybatis-spring --configuration runtimeClasspath
```

`dependencyInsight` giúp xác định vì sao một version được chọn hoặc bị thay thế. Nếu dự án dùng version catalog, dependency constraints hoặc resolution strategy, cần kiểm tra các nguồn đó cùng với khai báo trực tiếp.

Một thư viện chỉ xuất hiện ở test classpath có thể khiến test chạy được nhưng artifact triển khai thiếu lớp cần thiết. Hãy kiểm tra đúng classpath của runtime, không chỉ classpath của test hoặc IDE.

## 11. Dấu hiệu bất tương thích thường gặp

| Lỗi hoặc hiện tượng | Hướng kiểm tra |
|---|---|
| `UnsupportedClassVersionError` | JDK runtime thấp hơn bytecode của một thành phần |
| `NoSuchMethodError` | Runtime có lớp nhưng API nhị phân khác với lúc biên dịch; thường liên quan version bị trộn |
| `NoClassDefFoundError` hoặc `ClassNotFoundException` | Thiếu dependency, sai scope, bị exclude hoặc không tương thích dòng framework |
| Lỗi khi đăng ký mapper/bean factory | Tương thích giữa MyBatis-Spring, Spring Framework và cơ chế đăng ký bean |
| Không tạo được `SqlSessionFactory` | Có thể là cấu hình datasource/XML; không tự kết luận do version |
| Lỗi liên quan `javax.*` và `jakarta.*` | Kiểm tra thế hệ API/framework và dependency đang dùng; không sửa bằng thay tên package hàng loạt |
| Chạy trong IDE nhưng lỗi ở container | Khác JDK, classpath, artifact đóng gói hoặc cấu hình môi trường |

Không bắt đầu bằng cách thêm hàng loạt JAR hoặc đổi version ngẫu nhiên. Hãy đọc nguyên nhân gốc, xác định lớp thiếu hoặc phương thức không khớp, rồi lần theo dependency graph của artifact triển khai thật.

Cũng không quy mọi lỗi khởi động cho starter. Sai XML mapper, namespace, driver hoặc URL datasource vẫn có thể xảy ra với một bộ phiên bản hoàn toàn tương thích.

## 12. Kiểm thử tương thích phải vượt quá bước biên dịch

Sau khi chọn bộ phiên bản, cần một chuỗi kiểm chứng có ý nghĩa:

1. **Giải quyết dependency:** không có override ngoài dự kiến hoặc artifact thiếu.
2. **Biên dịch:** mã ứng dụng và plugin chạy được trên JDK build đã chọn.
3. **Khởi động context:** datasource, factory, template và mapper bean được tạo.
4. **Thực thi mapper:** chạy một truy vấn thật có tham số và ánh xạ kết quả.
5. **Giao dịch:** kiểm tra nhiều thao tác cùng rollback khi có lỗi.
6. **Đóng gói và chạy:** artifact triển khai hoạt động trên đúng JDK runtime.

Nếu ứng dụng dùng các tính năng cụ thể, kiểm tra thêm chính các tính năng đó:

- Generated keys.
- TypeHandler riêng.
- SQL động và ánh xạ quan hệ.
- BATCH executor.
- Cache cấp hai.
- Nhiều datasource hoặc factory.

Một test `contextLoads` trống có thể chưa thực thi mapper và chưa phát hiện lỗi linkage ở đường truy cập dữ liệu. Ngược lại, chỉ unit test service với mock mapper không kiểm tra được bộ thư viện tích hợp.

Không cần mở rộng thành mọi phép thử có thể có cho một thay đổi nhỏ. Hãy ưu tiên các đường MyBatis mà ứng dụng thực sự sử dụng và các điểm thay đổi được release notes nêu ra.

## 13. Nâng cấp theo từng bước có thể đánh giá

Một trình tự dễ kiểm soát:

```text
Chụp lại bộ phiên bản đang chạy
    -> chọn Boot/JDK mục tiêu
    -> chọn starter trong vùng tương thích
    -> gỡ các override không còn cần
    -> kiểm tra dependency graph
    -> chạy kiểm thử liên quan
    -> chạy artifact trên runtime mục tiêu
```

Không nâng đồng thời Boot, JDK, driver, plugin SQL, cấu trúc mapper và logic nghiệp vụ nếu không cần. Khi thay nhiều yếu tố cùng lúc, rất khó xác định nguồn lỗi hoặc đánh giá rollback.

Nếu nâng qua thế hệ framework lớn, hãy xem đó là một thay đổi nền tảng: đọc hướng dẫn chuyển đổi liên quan, xem thay đổi API và kiểm tra các thành phần tích hợp quanh MyBatis. Chỉ đổi một dòng version starter không luôn đủ.

Bản patch mới hơn trong một dòng là ứng viên để đánh giá, không phải bằng chứng rằng mọi override hoặc plugin hiện có đều tiếp tục tương thích. Tình trạng hỗ trợ và khuyến cáo bảo mật cần được kiểm tra tại thời điểm nâng cấp, không sao chép nguyên từ một bài học cố định.

## 14. Lưu quyết định phiên bản để lần sau không phải đoán lại

Nên ghi lại một bản quyết định ngắn cùng cấu hình build hoặc tài liệu bảo trì:

```text
Spring Boot đã chọn:
MyBatis starter đã chọn:
MyBatis-Spring thực tế trong runtime graph:
MyBatis core thực tế trong runtime graph:
JDK build và runtime:
Driver:
Nguồn tương thích đã đối chiếu và ngày đối chiếu:
Override có chủ đích:
Các kiểm thử đã chạy:
```

Các giá trị này mô tả bộ dependency đã được kiểm chứng, không chỉ mong muốn trong POM. Khi CI hoặc môi trường triển khai thay JDK, quyết định cần được xem lại ngay cả khi starter chưa đổi.

Có thể bổ sung kiểm tra build để yêu cầu mức Java phù hợp, phát hiện dependency ngoài phạm vi hoặc khóa phiên bản được giải quyết. Những cơ chế đó giúp giảm sai lệch môi trường, nhưng vẫn không thay thế kiểm thử tích hợp và việc đối chiếu hỗ trợ chính thức.

## 15. Quy tắc lựa chọn cần giữ

Hãy chọn một bộ Spring Boot, starter, JDK và driver có vùng tương thích rõ ràng, rồi kiểm tra đúng bộ thư viện runtime mà công cụ build đã giải quyết. Giữ version ở nơi dễ quản lý, hạn chế override riêng từng thư viện nền tảng và chạy ít nhất một đường mapper cùng một đường giao dịch thật.

Một cấu hình tương thích phải giải thích được vì sao phiên bản starter phù hợp với Boot, vì sao mọi dependency chạy được trên JDK triển khai và bằng chứng nào cho thấy ứng dụng hoạt động với bộ đó. Chọn được số phiên bản chỉ là bước đầu; khóa và kiểm chứng bộ phiên bản mới là kết quả cần đạt.
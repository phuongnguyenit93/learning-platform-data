# Đóng gói artifact chính, POM, sources, Javadoc và tệp đi kèm

Một thư viện JVM phát hành lên Maven Central không chỉ gồm một file JAR. Consumer cần artifact chính để sử dụng bytecode, POM để phân giải dependency và hiểu metadata, còn sources/Javadoc giúp đọc mã nguồn và tài liệu API. Tùy quy trình phát hành, bộ tệp còn có chữ ký số, checksum và những artifact đính kèm khác.

Ví dụ, thư viện com.example:order-client:2.1.0 có thể tạo ra:

~~~text
order-client-2.1.0.jar
order-client-2.1.0.pom
order-client-2.1.0-sources.jar
order-client-2.1.0-javadoc.jar
các chữ ký .asc và tệp kiểm chứng tương ứng
~~~

Nếu chỉ upload JAR chính mà thiếu POM hoặc metadata không khớp, consumer có thể tải được file nhưng không phân giải dependency đúng. Nếu thiếu sources/Javadoc theo yêu cầu phát hành của repository, bộ phát hành có thể không đáp ứng chính sách công bố hoặc trải nghiệm sử dụng của thư viện sẽ kém hơn.

Bài thuộc chương **Gói triển khai**, tập trung vào cách chuẩn bị và đóng gói một release hoàn chỉnh: artifact chính, POM, sources, Javadoc và tệp đi kèm; cách hiểu classifier; cách ký/kiểm tra bundle; và cách xác nhận bộ phát hành sau khi công bố.

## 1. Một deployment bundle gồm những gì?

**Artifact** là sản phẩm được build và phân phối. **Deployment bundle** là tập hợp các file phát hành được gom lại để gửi qua quy trình publish. Tùy công cụ, bundle có thể là một thư mục staging, một archive ZIP hoặc một cấu trúc nội bộ do plugin tạo. Hình thức archive cụ thể có thể khác nhau, nhưng các file bên trong phải đại diện đúng cho tọa độ và phiên bản được phát hành.

Với một thư viện Java thông thường, các thành phần thường gặp:

| Thành phần | Ví dụ | Vai trò với consumer |
|---|---|---|
| Artifact chính | order-client-2.1.0.jar | Bytecode và tài nguyên để ứng dụng sử dụng |
| POM | order-client-2.1.0.pom | GAV, metadata dự án, dependency và scope |
| Sources JAR | order-client-2.1.0-sources.jar | Mã nguồn gắn với artifact để IDE và developer tra cứu |
| Javadoc JAR | order-client-2.1.0-javadoc.jar | Tài liệu API HTML để IDE và người dùng tra cứu |
| Chữ ký detached | *.asc | Cho phép xác minh chữ ký số của file được ký |
| Checksum | Ví dụ SHA-256/SHA-512 | Hỗ trợ kiểm tra tính toàn vẹn của file |
| Artifact phụ | Ví dụ tests JAR hoặc BOM POM riêng | Phục vụ nhu cầu được công bố và tài liệu hóa cụ thể |

Không phải mọi dự án đều có cùng tập artifact phụ. Chỉ đưa vào bundle những thành phần có mục đích rõ ràng, được tạo từ cùng source revision và có tọa độ nhất quán. Với Maven Central, cần đáp ứng yêu cầu công bố hiện hành đối với artifact và chữ ký; công cụ/Portal có thể tạo hoặc kiểm tra một số tệp phụ trợ trong quá trình tiếp nhận.

### 1.1. Tách ba lớp: nội dung, metadata và kiểm chứng

Có thể nhóm các file thành ba lớp:

1. **Nội dung sử dụng:** JAR chính, sources, Javadoc và các artifact phụ được công bố.
2. **Metadata phân phối:** POM và các metadata liên quan để xác định GAV, dependency, classifier và mô tả dự án.
3. **Tệp kiểm chứng:** chữ ký số và checksum để hỗ trợ xác minh nguồn ký và tính toàn vẹn.

~~~mermaid
flowchart TD
    A["Source revision + release version"] --> B["Build artifact"]
    B --> C["JAR chính"]
    B --> D["Sources JAR"]
    B --> E["Javadoc JAR"]
    B --> F["POM metadata"]
    C --> G["Ký / tạo tệp kiểm chứng"]
    D --> G
    E --> G
    F --> G
    G --> H["Deployment bundle"]
    H --> I["Central Publishing Portal"]
    I --> J["Consumer tải GAV và file cần dùng"]
~~~

Điểm quan trọng là các file trong cùng bundle phải thuộc cùng một lần phát hành. Không ghép JAR từ commit mới với POM hoặc sources từ commit cũ.

## 2. Cấu trúc thư mục theo GAV

Maven repository tổ chức file theo tọa độ:

~~~text
groupId / artifactId / version
~~~

Ví dụ GAV com.example:order-client:2.1.0 thường ánh xạ thành đường dẫn:

~~~text
com/example/order-client/2.1.0/
  order-client-2.1.0.pom
  order-client-2.1.0.jar
  order-client-2.1.0-sources.jar
  order-client-2.1.0-javadoc.jar
  order-client-2.1.0.pom.asc
  order-client-2.1.0.jar.asc
  order-client-2.1.0-sources.jar.asc
  order-client-2.1.0-javadoc.jar.asc
  ...
~~~

Đây là cấu trúc minh họa. Tên và vị trí tệp chữ ký/checksum cụ thể phụ thuộc cách tạo bundle và repository tiếp nhận. Mỗi artifact phải gắn đúng GAV, extension và classifier.

### 2.1. Tên file theo artifact, version và classifier

Một file Maven thường được đặt theo mẫu:

~~~text
artifactId-version[-classifier].extension
~~~

Ví dụ:

| Tên file | Extension | Classifier | Ý nghĩa |
|---|---|---|---|
| order-client-2.1.0.jar | jar | Không có | Artifact chính |
| order-client-2.1.0.pom | pom | Không có | Metadata Maven |
| order-client-2.1.0-sources.jar | jar | sources | Mã nguồn |
| order-client-2.1.0-javadoc.jar | jar | javadoc | Javadoc |
| order-client-2.1.0-tests.jar | jar | tests | Test classes/resources nếu dự án chủ động công bố |

Classifier phân biệt các biến thể của cùng module và version. Nó không thay thế artifactId hoặc version. Ví dụ, sources và javadoc vẫn thuộc module com.example:order-client:2.1.0.

### 2.2. Một tọa độ có thể có nhiều file

Maven/Gradle consumer thường khai báo dependency GAV mà không nêu classifier:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>order-client</artifactId>
    <version>2.1.0</version>
</dependency>
~~~

Công cụ build sẽ chọn artifact chính theo packaging/type mặc định. IDE có thể tải sources/Javadoc riêng để hiển thị mã nguồn và tài liệu; chúng không tự động thay thế JAR chính trong classpath.

Nếu cần tham chiếu một artifact phụ theo classifier, có thể khai báo rõ, ví dụ:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>order-client</artifactId>
    <version>2.1.0</version>
    <classifier>tests</classifier>
    <type>test-jar</type>
</dependency>
~~~

Chỉ dùng ví dụ này nếu publisher thật sự công bố test JAR và có lý do hỗ trợ consumer dùng nó. Không nên phát hành test artifact một cách mặc định nếu nó kéo theo test framework hoặc nội dung nội bộ không dành cho người dùng.

## 3. Artifact chính: JAR mà consumer thực sự sử dụng

Với thư viện Java có packaging jar, Maven thường tạo artifact chính trong thư mục target:

~~~bash
mvn clean package
~~~

Ví dụ:

~~~text
target/
  classes/
  generated-sources/
  order-client-2.1.0.jar
~~~

Artifact chính thường chứa class đã biên dịch, resource được đóng gói, metadata nội bộ trong JAR nếu cấu hình, manifest và thông tin build cần thiết nếu được khai báo.

Trước khi đưa JAR vào bundle, kiểm tra:

1. Class và resource cần thiết có mặt.
2. File không chứa source, log, file cấu hình local hoặc secret ngoài ý muốn.
3. Bytecode tương thích Java baseline đã công bố.
4. Manifest và thông tin phiên bản không mâu thuẫn với GAV.
5. JAR được tạo từ commit/tag đã duyệt.
6. Nội dung không bị thay đổi sau bước ký.

Có thể xem nội dung JAR:

~~~bash
jar tf target/order-client-2.1.0.jar
~~~

Và kiểm tra manifest bằng tiện ích unzip:

~~~bash
unzip -p target/order-client-2.1.0.jar META-INF/MANIFEST.MF
~~~

Lệnh thứ hai cần tiện ích unzip; trên môi trường khác có thể dùng công cụ tương đương. Kiểm tra nội dung archive giúp phát hiện file bị đóng gói nhầm, nhưng không thay thế test chức năng hoặc kiểm tra bytecode.

### 3.1. Không đưa nhầm file build vào artifact chính

Các file sau thường không nên nằm trong JAR phát hành nếu không có chủ đích:

- log test hoặc báo cáo CI;
- file .env, settings.xml chứa credentials;
- private key, passphrase hoặc token;
- file cấu hình local trỏ tới máy developer;
- output debug, dump hoặc file tạm;
- mã nguồn/fixture kiểm thử nội bộ không thuộc API được công bố.

Kiểm tra nội dung archive trước khi ký và publish. Một khi release đã được công bố, việc thay đổi nội dung cùng GAV không phải cách cập nhật bình thường; cần phát hành version mới nếu phát hiện lỗi.

## 4. POM: thành phần bắt buộc để consumer hiểu artifact

POM đi cùng artifact chính, mô tả GAV và dependency graph. Nếu JAR tồn tại nhưng POM sai hoặc thiếu, consumer có thể tải được JAR nhưng không phân giải được parent/dependency hoặc nhận metadata không đúng.

Một POM rút gọn minh họa:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>order-client</artifactId>
    <version>2.1.0</version>
    <packaging>jar</packaging>

    <name>Order Client</name>
    <description>JVM client for order service APIs</description>
    <url>https://example.org/order-client</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        </license>
    </licenses>

    <scm>
        <connection>scm:git:https://example.org/order-client.git</connection>
        <url>https://example.org/order-client</url>
        <tag>order-client-2.1.0</tag>
    </scm>

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>http-core</artifactId>
            <version>4.0.0</version>
        </dependency>
    </dependencies>
</project>
~~~

Các tọa độ, URL và license trên chỉ minh họa. Publisher phải khai báo metadata thực tế, quyền sử dụng hợp lệ và dependency đã được kiểm thử. POM được đưa vào bundle phải là POM consumer-facing cuối cùng, đã xử lý parent/property/profile nội bộ theo quy trình dự án.

### 4.1. POM và JAR phải cùng tọa độ

Các giá trị GAV trong POM cần trùng với đường dẫn và tên artifact được publish. Ví dụ nếu bundle nằm trong thư mục version 2.1.0 nhưng POM khai báo 2.0.0, consumer có thể nhận metadata mâu thuẫn và dependency resolution không đáng tin cậy.

Hãy kiểm tra tối thiểu:

- groupId và artifactId khớp tọa độ đã duyệt;
- version là release cụ thể, không còn placeholder chưa resolve;
- packaging phù hợp artifact chính;
- dependency và scope đúng với API/runtime;
- parent/BOM có thể phân giải từ consumer;
- license, SCM, developers, URL và mô tả chính xác;
- không có local path, private repository không thể truy cập hoặc secret.

### 4.2. POM là một file cần được ký và kiểm chứng

POM cũng là một thành phần phát hành, không chỉ là file cấu hình build. Nếu quy trình yêu cầu chữ ký detached, POM cần có chữ ký tương ứng như những artifact khác. Không được chỉ ký JAR rồi mặc định metadata không cần kiểm chứng.

## 5. Sources JAR: đóng gói mã nguồn tương ứng với release

Sources JAR thường có tên:

~~~text
order-client-2.1.0-sources.jar
~~~

Nó chứa source files được liên kết với artifact chính. IDE có thể tải sources để hiển thị implementation khi developer điều hướng vào class hoặc debug.

Sources JAR có ích khi consumer cần đọc cách API hoạt động, developer debug hành vi thư viện, nhóm hỗ trợ người dùng cần đối chiếu source với bytecode hoặc quy trình phát hành yêu cầu phân phối source archive.

Sources phải đến từ **cùng source revision** với JAR chính. Không ghép source mới hơn hoặc cũ hơn vào cùng version. Nếu dùng generated sources, hãy xác định loại source nào thuộc API phân phối và bảo đảm quá trình tạo source có thể tái lập.

### 5.1. Tạo sources JAR với Maven

Có thể dùng Maven Source Plugin để attach sources:

~~~xml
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
~~~

Đây là ví dụ cấu hình. Phiên bản plugin cần được nhóm pin và kiểm tra theo chính sách build hiện tại. Goal jar-no-fork thường được dùng để tạo/attach sources JAR trong lifecycle phù hợp.

Sau build, kiểm tra file được tạo trong target và mở archive để xác nhận source đúng module, không chứa file nội bộ hoặc nội dung sinh ra ngoài dự kiến.

### 5.2. Sources không phải bản sao toàn bộ repository

Không đóng gói tùy tiện toàn bộ repository Git thành sources JAR. Các file như workflow CI, script phát hành, test secret fixture, file cấu hình local và tài liệu nội bộ thường không phải source archive mà consumer mong đợi.

Nếu module có nhiều source root hoặc generated source, hãy cấu hình Maven Source Plugin rõ ràng và kiểm tra kết quả. Tránh để sources JAR thiếu những class public được đóng gói trong JAR chính.

## 6. Javadoc JAR: tài liệu API có thể tải cùng thư viện

Javadoc JAR thường có tên:

~~~text
order-client-2.1.0-javadoc.jar
~~~

Đây là archive chứa tài liệu HTML được tạo từ Javadoc của API. IDE và các công cụ có thể sử dụng nó để hiển thị mô tả class, method, parameter, exception và ví dụ.

Javadoc tốt nên mô tả mục đích và hợp đồng của API công khai, nêu ý nghĩa parameter và giá trị trả về, giải thích exception có thể phát sinh, ghi điều kiện nullability/thread-safety khi liên quan, cung cấp ví dụ ở API phức tạp và tránh tiết lộ thông tin nội bộ.

### 6.1. Tạo Javadoc JAR với Maven

Có thể dùng Maven Javadoc Plugin:

~~~xml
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
~~~

Ví dụ trên minh họa cách attach Javadoc. Hãy pin phiên bản plugin đã được xác minh với JDK và dự án. Javadoc Plugin có thể thực thi Javadoc tool của JDK, vì vậy build JDK và cấu hình compiler/source compatibility có thể ảnh hưởng tới việc tạo tài liệu.

Nếu Javadoc build thất bại vì warning/error, ưu tiên sửa tài liệu hoặc cấu hình API thực tế. Không tắt toàn bộ kiểm tra tài liệu một cách máy móc chỉ để tạo được file rỗng. Nếu có warning được chấp nhận theo chính sách, ghi rõ phạm vi và kiểm tra Javadoc archive vẫn hữu ích.

### 6.2. Javadoc phải khớp API và version

Javadoc JAR được tạo từ source revision nào thì cần gắn với chính release đó. Nếu API trong JAR có method nhưng Javadoc không có, consumer có thể nhận tài liệu không đầy đủ. Nếu Javadoc mô tả method đã bị loại khỏi JAR, tài liệu gây hiểu nhầm.

Kiểm tra archive có index.html, package/class pages và tài liệu cho API public cần thiết. Đối với module không có API Java công khai hoặc có cấu trúc đặc biệt, xem xét chính sách phát hành và công cụ tạo docs phù hợp.

## 7. Artifact đính kèm khác: chỉ phát hành khi có mục đích

Ngoài JAR chính, POM, sources và Javadoc, dự án có thể có những artifact phụ:

| Artifact phụ | Mục đích | Lưu ý |
|---|---|---|
| Test JAR (classifier tests) | Chia sẻ fixture/test utilities giữa module | Tránh kéo test framework hoặc test nội bộ vào consumer không cần thiết |
| BOM POM | Quản lý tập version tương thích | BOM là artifact packaging pom, có GAV riêng |
| Native binary | Cung cấp thư viện native cho nền tảng cụ thể | Cần phân biệt OS/architecture và chính sách phân phối |
| Schema/config mẫu | Cho consumer tích hợp theo hợp đồng dữ liệu | Chỉ đưa vào nếu là tài nguyên public, có version và tài liệu |
| Module phụ | Phân tách API, implementation hoặc adapter | Mỗi module có tọa độ và POM riêng |
| SBOM/provenance | Cung cấp thông tin thành phần và nguồn gốc build | Định dạng, classifier/extension và nơi phân phối phải được tài liệu hóa |

Đừng tạo một classifier tùy tiện chỉ để đặt tên file. Consumer cần biết cách tham chiếu, ý nghĩa và tương thích của artifact phụ đó. Nếu một thành phần có vòng đời độc lập hoặc được tiêu thụ như module riêng, có thể phù hợp hơn khi phát hành thành GAV riêng thay vì classifier.

### 7.1. BOM không phải sources/Javadoc của module

BOM thường là một POM riêng với packaging pom. Nó quản lý version của các dependency trong dependencyManagement. Nó không chứa bytecode thư viện và không thay thế JAR chính.

Nếu phát hành một platform BOM cùng một nhóm module, bundle có thể chứa nhiều component/GAV:

~~~text
com/example/platform-bom/2.1.0/platform-bom-2.1.0.pom
com/example/order-client/2.1.0/order-client-2.1.0.jar
com/example/order-client/2.1.0/order-client-2.1.0.pom
com/example/http-core/2.1.0/http-core-2.1.0.jar
com/example/http-core/2.1.0/http-core-2.1.0.pom
...
~~~

Mỗi component cần POM và artifact tương ứng. Không gộp các file khác GAV vào một thư mục version chỉ vì chúng thuộc cùng một release sản phẩm.

## 8. Chữ ký và checksum cho các file trong bundle

### 8.1. Chữ ký detached

Chữ ký detached thường có đuôi .asc, ví dụ:

~~~text
order-client-2.1.0.jar.asc
order-client-2.1.0.pom.asc
order-client-2.1.0-sources.jar.asc
order-client-2.1.0-javadoc.jar.asc
~~~

Chữ ký được tạo bằng private key của publisher. Consumer hoặc hệ thống kiểm chứng dùng public key/fingerprint phù hợp để xác minh rằng file khớp với nội dung đã được ký và chữ ký gắn với khóa tương ứng.

Chữ ký **không mã hóa file**, không chứng minh mã nguồn không có lỗ hổng và không tự bảo đảm người ký có quyền pháp lý với mọi nội dung. Cần quản lý khóa, công bố public key và xác minh fingerprint qua nguồn tin cậy.

### 8.2. Ký sau khi hoàn tất nội dung

Thứ tự quan trọng:

1. Build JAR chính.
2. Tạo POM cuối cùng.
3. Tạo sources/Javadoc và artifact phụ.
4. Kiểm tra nội dung, tên file, classifier, version và metadata.
5. Ký đúng các file sẽ được phát hành.
6. Tạo/kiểm tra checksum theo quy trình.
7. Đóng gói và gửi bundle.
8. Không sửa nội dung file sau khi ký.

Nếu thay đổi dù chỉ một byte của JAR/POM sau khi ký, chữ ký cũ không còn hợp lệ. Khi cần sửa, build/chuẩn bị lại file, ký lại và tạo bundle mới trước publish.

### 8.3. Checksum và chữ ký giải quyết vấn đề khác nhau

| Cơ chế | Có thể giúp xác nhận | Không tự chứng minh |
|---|---|---|
| Checksum SHA-256/SHA-512 | File tải về có byte khớp giá trị checksum đã biết | Ai tạo file hoặc checksum đến từ nguồn tin cậy |
| Chữ ký số | Nội dung khớp chữ ký của private key tương ứng | Mã nguồn an toàn hoặc người ký được quyền phát hành |
| GAV + POM | Định danh module/version và dependency metadata | File không bị thay thế nếu thiếu kiểm chứng |
| Provenance/build record | Liên kết artifact với source revision và quy trình build theo mức thông tin có sẵn | Chất lượng chức năng nếu không có test/review |

Một checksum tải cùng từ đúng một nguồn không độc lập không tạo niềm tin mạnh như chữ ký được xác minh bằng public key tin cậy. Hãy sử dụng các cơ chế theo chính sách repository và supply-chain của tổ chức.

## 9. Tạo các artifact đính kèm trong Maven lifecycle

Maven lifecycle cho phép plugin tạo và attach nhiều artifact vào cùng lần build. Ví dụ một POM có thể cấu hình Source Plugin, Javadoc Plugin và plugin ký.

Một đoạn cấu hình rút gọn:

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
    </plugins>
</build>
~~~

Các phiên bản ở đây là ví dụ cấu hình. Hãy chọn và pin plugin version phù hợp với JDK, Maven và chính sách dự án. Việc attach artifact vào Maven project model giúp các phase cài đặt/publish xử lý chúng cùng lần phát hành; cần xác minh output thực tế chứ không chỉ dựa vào POM.

Có thể chạy:

~~~bash
mvn clean verify
~~~

để kiểm tra build và test trước khi tạo bundle. Tùy lifecycle/plugin, sources/Javadoc có thể được attach ở phase khác; hãy xem log và thư mục output để chắc chắn các file đã được tạo trước khi publish.

### 9.1. Ký artifact bằng Maven

Maven GPG Plugin có thể ký các artifact được tạo trong lifecycle. Cấu hình cụ thể phụ thuộc phiên bản plugin, cách cung cấp khóa và chính sách ký của tổ chức. Ví dụ minh họa goal ký:

~~~xml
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
~~~

Đây chỉ là ví dụ về gắn bước ký vào lifecycle. Cách cấu hình GPG executable, private key, passphrase, pinentry và secret injection phải theo môi trường build. Không ghi passphrase hoặc private key vào POM, source repository hay log. Với Central Publishing Portal, công cụ publishing có thể yêu cầu bundle đã có chữ ký theo định dạng của nó; kiểm tra quy trình thực tế đang sử dụng.

## 10. Bundle nhiều module: bảo đảm mỗi GAV có bộ file riêng

Một dự án multi-module có thể phát hành nhiều component trong cùng một lần release. Ví dụ:

~~~text
platform/
  platform-bom
  http-core
  order-client
  order-client-spring
~~~

Một deployment bundle có thể tập hợp nhiều component để công bố đồng bộ. Tuy nhiên, **mỗi GAV vẫn cần bộ artifact và POM tương ứng**. Không dùng một POM chung cho tất cả JAR nếu mỗi module có dependency hoặc metadata khác nhau.

| Module | GAV minh họa | Artifact chính | POM | Sources/Javadoc |
|---|---|---|---|---|
| BOM | com.example:platform-bom:2.1.0 | POM | Có | Thường không có JAR sources/Javadoc |
| HTTP Core | com.example:http-core:2.1.0 | JAR | Có | Theo chính sách phát hành |
| Order Client | com.example:order-client:2.1.0 | JAR | Có | Theo chính sách phát hành |
| Spring Adapter | com.example:order-client-spring:2.1.0 | JAR | Có | Theo chính sách phát hành |

Các module có thể dùng chung version hoặc version riêng tùy chiến lược. Nếu BOM quản lý module versions, hãy kiểm tra mọi version mà BOM khai báo đều tồn tại trong release tương ứng và có thể phân giải. Không công bố BOM trước khi các module mà nó tham chiếu sẵn sàng nếu quy trình consumer cần toàn bộ tập phiên bản.

### 10.1. Không trộn artifact từ các build khác nhau

Trong pipeline, hãy gắn mọi file với cùng release identifier:

- Git commit/tag;
- GAV từng component;
- build ID;
- checksum của file;
- trạng thái ký;
- deployment/bundle ID.

Nếu một module build lại từ commit khác sau khi bundle đã tạo, không thay file lẻ vào bundle cũ. Hãy tạo lại toàn bộ tập file có liên quan, kiểm tra và ký lại để bảo đảm provenance nhất quán.

## 11. Kiểm tra bundle trước khi gửi Central

Trước khi upload, nên có một bước audit tự động và một bước review có mục tiêu.

### 11.1. Kiểm tra danh sách file

Với mỗi component, xác nhận:

- Có artifact chính đúng extension và version.
- Có POM tương ứng, tên file và tọa độ khớp.
- Có sources/Javadoc nếu release policy yêu cầu.
- Các classifier có tên nhất quán và không trùng.
- Chữ ký tương ứng có mặt và xác minh được.
- Checksum phù hợp với quy trình.
- Không có file tạm, debug log, secret, file cấu hình local hoặc artifact không được duyệt.

### 11.2. Kiểm tra POM và GAV

Đọc POM đã chuẩn hóa, không chỉ source POM. Kiểm tra GAV trong POM khớp đường dẫn bundle; dependency có version và repository có thể phân giải; parent/BOM có thể truy cập được; không còn SNAPSHOT hoặc placeholder ngoài chủ đích; không chứa systemPath, file: repository, local path hoặc credentials; metadata SCM, license, URL và developers chính xác.

### 11.3. Kiểm tra nội dung JAR

Có thể dùng lệnh:

~~~bash
jar tf order-client-2.1.0.jar
~~~

Để kiểm tra archive có class và resource dự kiến. Với sources/Javadoc:

~~~bash
jar tf order-client-2.1.0-sources.jar
jar tf order-client-2.1.0-javadoc.jar
~~~

Nếu file Javadoc JAR không có index.html hoặc sources JAR thiếu source của API public, cần xem lại cấu hình plugin trước khi công bố.

### 11.4. Kiểm tra chữ ký và checksum

Ví dụ xác minh chữ ký detached với GPG:

~~~bash
gpg --verify order-client-2.1.0.jar.asc order-client-2.1.0.jar
gpg --verify order-client-2.1.0.pom.asc order-client-2.1.0.pom
~~~

Lệnh chỉ xác nhận chữ ký theo khóa đang có trong keyring; cần kiểm tra fingerprint của public key từ nguồn tin cậy. Có thể lặp lại cho sources/Javadoc và các file được yêu cầu ký.

Nếu checksum được cung cấp, tính lại checksum từ file thực tế và đối chiếu. Đừng chỉ xác nhận tên file checksum tồn tại; nội dung giá trị phải khớp file tương ứng.

## 12. Publish và kiểm chứng từ phía consumer

Sau khi bundle đạt kiểm tra, gửi qua công cụ/quy trình Maven Central Publishing đang được cấu hình. Central Portal có thể tiếp nhận deployment bundle, thực hiện xác minh và công bố theo trạng thái của deployment. Cần theo dõi kết quả trên Portal; việc tạo ZIP hoặc upload thành công chưa chắc có nghĩa release đã sẵn sàng để consumer tải.

Sau khi Central xác nhận phát hành:

1. Tải lại POM và artifact theo GAV từ repository công khai.
2. Đối chiếu kích thước/checksum và chữ ký với kết quả đã duyệt.
3. Tạo một dự án consumer Maven độc lập, không có module publisher trong reactor và không có artifact được cài thủ công.
4. Khai báo GAV release và chạy dependency:tree cùng clean verify.
5. Xác nhận dependency bắc cầu được phân giải.
6. Kiểm tra IDE/công cụ có thể tải sources/Javadoc nếu chúng đã được công bố.
7. Ghi nhận commit/tag, GAV, bundle ID và kết quả consumer test.

Ví dụ consumer POM:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>order-client</artifactId>
    <version>2.1.0</version>
</dependency>
~~~

Một consumer sạch quan trọng vì publisher có thể đã có artifact trong local Maven repository do mvn install. Cache local có thể che giấu việc sources/Javadoc/POM chưa được publish hoặc dependency bắc cầu chỉ tồn tại trong kho nội bộ.

## 13. Lỗi thường gặp khi đóng gói

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Có JAR nhưng consumer không resolve được GAV | Thiếu POM, sai tên/đường dẫn hoặc sai version | Kiểm tra GAV và POM trong bundle |
| JAR chính tải được nhưng thiếu dependency | POM thiếu hoặc khai báo sai dependency/scope | Sửa POM, kiểm tra dependency tree và phát hành version mới nếu đã publish |
| Sources JAR rỗng hoặc thiếu class | Source Plugin chưa attach đúng source root | Kiểm tra generated sources và cấu hình plugin |
| Javadoc JAR không tạo được | Javadoc error, API docs thiếu hoặc JDK/plugin không tương thích | Sửa docs, kiểm tra JDK/plugin, chạy lại build |
| Chữ ký không xác minh được | File bị sửa sau khi ký, ký sai file hoặc sai khóa | Tạo lại bundle và ký sau bước hoàn thiện nội dung |
| POM và JAR có version khác nhau | CI property/profile/flattening không nhất quán | Kiểm tra POM cuối cùng và tên artifact trước publish |
| Bundle có file nội bộ | Staging directory chứa output không được lọc | Dùng danh sách file cho phép và audit trước upload |
| Central nhận bundle nhưng consumer chưa tải được | Deployment đang xử lý/chưa publish hoặc đồng bộ chưa hoàn tất | Theo dõi Portal và thử lại sau khi trạng thái xác nhận |
| BOM tham chiếu module chưa tồn tại | Phát hành các component không đồng bộ | Kiểm tra tập GAV và điều kiện công bố |

Release đã công bố cần được xem là bất biến. Nếu bundle sai, không thay file lẻ dưới cùng GAV. Hãy sửa build, tạo version mới, ký lại và phát hành lại theo chính sách dự án.

## 14. Bài tập thực hành: kiểm tra bộ phát hành trước publish

Một nhóm chuẩn bị công bố com.example:order-client:2.1.0. Bundle hiện có:

~~~text
order-client-2.1.0.jar
order-client-2.1.0.pom
order-client-2.1.0-sources.jar
order-client-2.1.0-javadoc.jar
order-client-2.0.0.jar.asc
order-client-2.1.0.pom.asc
order-client-2.1.0-sources.jar.asc
order-client-2.1.0-javadoc.jar.asc
order-client-2.1.0-debug.log
~~~

Hãy xác định:

1. Vì sao chữ ký order-client-2.0.0.jar.asc không phù hợp với JAR chính 2.1.0?
2. debug.log có nên nằm trong deployment bundle không? Vì sao?
3. Làm thế nào kiểm tra POM có đúng GAV và dependency có thể phân giải?
4. Sources/Javadoc cần được tạo từ source revision nào?
5. Cần xác minh chữ ký và checksum theo cách nào?
6. Sau khi Portal báo tiếp nhận bundle, cần làm gì để xác nhận consumer thực sự tải được release?

**Gợi ý:** Tên chữ ký phải gắn với đúng file và đúng version; chữ ký của JAR 2.0.0 không xác minh JAR 2.1.0. Debug log không phải artifact public trừ khi có mục đích công bố rõ ràng. POM cần cùng GAV, parent/dependency truy cập được. Sources/Javadoc phải cùng commit với JAR. Ký lại sau khi hoàn thiện file, kiểm tra fingerprint và checksum, chờ trạng thái publish, sau đó thử một consumer sạch.

Một deployment bundle tốt là **một tập file nhất quán, có thể phân giải và có thể kiểm chứng**. JAR chính cung cấp chức năng, POM mô tả cách sử dụng và dependency, sources/Javadoc hỗ trợ người dùng, còn chữ ký/checksum giúp xác minh nội dung. Khi tất cả thành phần được tạo từ cùng source revision, gắn đúng GAV và được kiểm tra trước/sau publish, thư viện JVM sẽ dễ tích hợp hơn và có nguồn gốc phát hành rõ ràng.

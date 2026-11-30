# Kiểm tra tài nguyên, cấu hình và tệp không được phép đưa vào gói

Một thư viện JVM được build thành công chưa có nghĩa là có thể phát hành an toàn. Tệp JAR có thể thiếu resource mà API cần, chứa cấu hình dành riêng cho máy phát triển, đóng gói nhầm dữ liệu kiểm thử hoặc vô tình mang theo mật khẩu, token và khóa riêng. Những lỗi này thường chỉ xuất hiện sau khi người dùng tải thư viện từ Maven Central và chạy nó trong môi trường khác.

Trong chương **Chuẩn bị thư viện** của module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL`, bước kiểm tra gói phát hành nhằm xác nhận ba điều: **tài nguyên cần thiết có mặt**, **cấu hình có thể sử dụng ngoài máy tác giả**, và **không có dữ liệu hoặc tệp nội bộ không được phép phân phối**. Việc này cần thực hiện trước khi ký và xuất bản artifact để mọi tệp được phát hành đều đã qua kiểm tra.

## 1. Hiểu nội dung nào được đưa vào artifact

Với một dự án Maven dùng cấu trúc chuẩn, các thư mục nguồn thường có vai trò như sau:

| Đường dẫn | Mục đích | Có được đưa vào JAR chính? |
| --- | --- | --- |
| `src/main/java/` | Mã nguồn Java chính | Các lớp đã biên dịch được đưa vào JAR; file .java không mặc nhiên nằm trong JAR. |
| `src/main/resources/` | Resource chạy cùng ứng dụng/thư viện | Thông thường có; giữ nguyên đường dẫn tương đối bên trong JAR. |
| `src/test/java/` | Mã nguồn kiểm thử | Không đưa vào JAR chính. |
| `src/test/resources/` | Dữ liệu và cấu hình phục vụ kiểm thử | Không đưa vào JAR chính. |
| `target/classes/` | Kết quả biên dịch và resource đã xử lý | Là nguồn nội dung thường được Maven JAR Plugin đóng gói. |
| `target/test-classes/` | Kết quả biên dịch và resource kiểm thử | Không đưa vào JAR chính. |
| `target/` | Output build, báo cáo, artifact tạm | Không đóng gói toàn bộ thư mục này một cách tùy tiện. |

Maven mặc định xử lý `src/main/resources` như resource của main artifact và chép chúng vào output directory (thường là `target/classes`). Các resource trong `src/test/resources` được chép vào output riêng cho test. Khi tạo JAR, Maven JAR Plugin đóng gói nội dung phù hợp từ output main.

Ví dụ cấu trúc:

```text
library/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/
    │   │   └── dev/acme/report/ReportClient.java
    │   └── resources/
    │       ├── META-INF/
    │       │   └── services/
    │       │       └── dev.acme.report.spi.ReportFormatter
    │       └── dev/acme/report/
    │           └── default-template.json
    └── test/
        ├── java/
        │   └── dev/acme/report/ReportClientTest.java
        └── resources/
            └── fixtures/
                └── report-sample.json
```

Trong ví dụ này, `default-template.json` và file đăng ký Service Provider Interface (SPI) có thể cần cho thư viện khi chạy nên phải xuất hiện trong JAR. `report-sample.json` chỉ dùng trong test, do đó không nên xuất hiện trong artifact chính.

Đường dẫn resource bên trong JAR là một phần hợp đồng sử dụng của thư viện. Nếu mã nguồn đọc `/dev/acme/report/default-template.json`, file phải nằm đúng vị trí đó sau khi đóng gói. Đổi tên hoặc đặt resource nhầm thư mục có thể khiến thư viện build được nhưng lỗi `FileNotFoundException` hoặc trả về `null` khi người dùng chạy.

## 2. Phân loại resource và cấu hình trước khi đóng gói

Không phải mọi file nằm trong `src/main/resources` đều nên được phát hành nguyên trạng. Hãy phân loại theo mục đích và mức độ nhạy cảm:

| Nhóm | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Resource runtime công khai | Template mặc định, schema JSON, thông điệp lỗi, dữ liệu tra cứu nhỏ | Đóng gói nếu API/runtime cần; kiểm tra đúng path và encoding. |
| Đăng ký cơ chế mở rộng | `META-INF/services/*`, metadata framework, cấu hình logging mặc định | Giữ đúng tên và nội dung; kiểm tra framework yêu cầu merge metadata khi tạo shaded JAR. |
| Cấu hình mẫu | `application-example.yml`, `client-config.sample.properties` | Có thể phân phối nếu đã bỏ secret và ghi rõ cách người dùng tùy chỉnh. |
| Cấu hình môi trường phát triển | URL localhost, profile dev, cấu hình mock | Thường chỉ dành cho test/dev; không đưa vào runtime artifact nếu không có chủ đích. |
| Bí mật và thông tin xác thực | API token, password, private key, keystore, credential cloud | Không được đưa vào JAR, POM, source archive, log hoặc bất kỳ tệp phát hành nào. |
| Dữ liệu kiểm thử | Fixture, snapshot, file mẫu có dữ liệu thật | Để trong test source hoặc kho test riêng; chỉ đưa ví dụ công khai đã rà soát khi thực sự cần. |
| Tệp vận hành nội bộ | Log, dump, báo cáo coverage, cấu hình IDE, file tạm | Loại khỏi artifact. |
| Tài liệu phát triển | Hướng dẫn contributor, script nội bộ | Chọn kênh phân phối riêng; không mặc nhiên đưa vào JAR runtime. |

Cấu hình mẫu có thể là một phần API sử dụng hữu ích. Ví dụ, một thư viện kết nối có thể cung cấp `client-config.sample.properties` mô tả tên thuộc tính và giá trị mặc định không nhạy cảm. Người dùng sẽ tự tạo cấu hình thật trong ứng dụng của họ. Tuy nhiên, **file mẫu không được chứa token thật, mật khẩu thật hay endpoint nội bộ**.

Đối với thư viện, tránh đóng gói cấu hình môi trường của ứng dụng tiêu thụ. Thư viện nên nhận cấu hình qua constructor, builder, API hoặc cơ chế injection mà ứng dụng chủ động cung cấp. Nếu thư viện tự đọc một file cấu hình mặc định, cần ghi rõ tên và vị trí resource, thứ tự ưu tiên cấu hình, cách override và hành vi khi file vắng mặt.

## 3. Giữ cấu hình độc lập với máy người phát hành

Một thư viện được phân phối công khai cần hoạt động trong môi trường mà tác giả không kiểm soát. Vì vậy, không để các giá trị chỉ đúng trên máy phát triển bị cố định vào artifact.

Các dấu hiệu cần rà soát:

- Đường dẫn tuyệt đối như `C:\Users\...`, `/home/alice/...` hoặc thư mục workspace nội bộ.
- URL `localhost`, hostname staging/private, địa chỉ IP của mạng công ty.
- Tên profile như `dev`, `local`, `sandbox` bị bật mặc định trong bản phát hành.
- Token, mật khẩu, private key hoặc chuỗi kết nối có thông tin xác thực.
- Cờ debug, trace hoặc verbose logging không phù hợp với mặc định production.
- Giá trị phụ thuộc múi giờ, locale, encoding hoặc hệ điều hành của máy build.
- Placeholder build bị thay bằng chuỗi rỗng hoặc giá trị sai do filtering.

Một ví dụ cấu hình mẫu an toàn:

```properties
# client-config.sample.properties
service.base-url=https://api.example.invalid
service.connect-timeout-ms=3000
service.read-timeout-ms=10000
service.api-token=<set-in-consuming-application>
```

Tên miền `.invalid` dành cho ví dụ, không phải endpoint hoạt động. Ứng dụng tiêu thụ cần cung cấp token lúc chạy. Nếu thư viện cần biến môi trường, hãy mô tả tên biến và cách truyền chúng; đừng đóng gói giá trị biến môi trường vào JAR.

### Cấu hình build không đồng nghĩa cấu hình runtime

Phân biệt hai nhóm:

- **Build configuration**: plugin, compiler release, encoding, resource filtering, profile phát hành và tham số tạo artifact. Chúng điều khiển cách tạo gói.
- **Runtime configuration**: endpoint, timeout, feature flag, credential và các giá trị thư viện dùng khi chạy. Chúng cần được cung cấp hoặc override bởi ứng dụng tiêu thụ.

Không đưa `settings.xml`, credential của Maven repository hoặc cấu hình ký vào JAR. Những thông tin này thuộc môi trường build/CI và phải được quản lý bằng secret store hoặc cơ chế bảo mật phù hợp.

## 4. Kiểm soát resource filtering trong Maven

Maven Resources Plugin có thể thay thế placeholder trong resource bằng property. Điều này hữu ích cho những tệp văn bản thực sự cần version/build metadata, nhưng cũng có thể gây lỗi nếu áp dụng cho mọi file.

Ví dụ cấu hình chỉ định rõ encoding và bật filtering cho một thư mục cấu hình văn bản:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
</properties>

<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>false</filtering>
        </resource>
        <resource>
            <directory>src/main/resources-filtered</directory>
            <filtering>true</filtering>
            <includes>
                <include>**/*.properties</include>
                <include>**/*.yml</include>
            </includes>
        </resource>
    </resources>
</build>
```

Trong ví dụ, resource thường được sao chép nguyên trạng, còn các file văn bản được chọn trong `src/main/resources-filtered` mới được filtering. Hãy bảo đảm cấu hình phản ánh đúng thư mục thực tế của dự án; không khai báo cùng một file ở nhiều resource root với quy tắc khác nhau nếu không có chủ đích.

Nếu cần đưa version của dự án vào resource, có thể dùng placeholder như `${project.version}` trong file văn bản được filtering. Trước khi phát hành, kiểm tra nội dung đã được thay thế đúng. Tránh bật filtering trên:

- Ảnh, font, archive, PDF, file nhị phân và các resource không phải văn bản.
- Chứng chỉ, keystore hoặc dữ liệu mã hóa.
- Tệp có cú pháp chứa ký tự `${...}` riêng, dễ bị hiểu nhầm là placeholder Maven.
- Resource mà nội dung byte phải giữ nguyên.

Với một resource văn bản cần giữ nguyên placeholder của framework, hãy cấu hình delimiter/escape hoặc tách resource root hợp lý thay vì áp dụng filtering toàn cục. Luôn kiểm tra nội dung trong JAR sau build, không chỉ kiểm tra file nguồn.

## 5. Khai báo loại trừ cho JAR chính

Maven JAR Plugin thường đóng gói nội dung main output directory. Nếu dự án có lý do hợp lệ để đặt thêm tệp trong đó, có thể khai báo include/exclude cụ thể. Ví dụ:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>
            <configuration>
                <excludes>
                    <exclude>**/*.log</exclude>
                    <exclude>**/*.dump</exclude>
                    <exclude>internal/**</exclude>
                    <exclude>secrets/**</exclude>
                </excludes>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Đây là ví dụ phòng vệ, **không phải bộ lọc an toàn thay thế cho việc quản lý source tree**. Nếu secret đã nằm trong `src/main/resources`, giải pháp đúng là loại bỏ khỏi source, thu hồi/đổi credential nếu cần, và đưa cấu hình ra secret store. Exclude trong JAR Plugin không tự loại secret khỏi source archive, shaded artifact, attached artifact, POM, log hay các gói khác.

Cần cẩn thận với exclude rộng như `**/*.json` hoặc `**/*.yml`: chúng có thể loại nhầm schema, template và cấu hình mặc định cần cho runtime. Ưu tiên cấu trúc thư mục rõ ràng và danh sách file được phép phát hành; dùng exclude theo đường dẫn cụ thể, rồi kiểm tra gói thực tế.

Đối với một thư viện có nhiều loại artifact (JAR chính, sources, javadoc, shaded JAR, distribution ZIP), phải kiểm tra từng artifact riêng. Một tệp bị loại khỏi JAR chính vẫn có thể lọt vào source JAR hoặc gói ZIP nếu cấu hình tạo các artifact đó khác nhau.

## 6. Những tệp tuyệt đối không được đưa vào gói phát hành

Danh sách dưới đây là những loại nội dung cần loại trừ khỏi các artifact công khai. Không phải mọi tên file đều luôn nhạy cảm trong mọi dự án, nhưng nếu xuất hiện thì phải xác định rõ mục đích trước khi phát hành.

| Loại tệp/dữ liệu | Ví dụ tên hoặc dấu hiệu | Rủi ro |
| --- | --- | --- |
| Secret, token, password | `.env`, `credentials.json`, `application-prod.yml`, chuỗi `password=`, `api_key=` | Chiếm quyền truy cập hệ thống/dịch vụ. |
| Private key và keystore | `*.key`, `id_rsa`, `*.p12`, `*.jks`, `*.keystore` | Lộ danh tính ký, TLS hoặc khóa truy cập. |
| Maven/CI credentials | `settings.xml` có server password, token CI, file auth | Lộ quyền publish hoặc truy cập repository riêng. |
| Chứng thư nội bộ | CA nội bộ, client certificate riêng, truststore doanh nghiệp | Tiết lộ hạ tầng hoặc làm artifact phụ thuộc môi trường nội bộ. |
| Log và dump | `*.log`, `*.hprof`, heap dump, thread dump | Có thể chứa dữ liệu người dùng, request header, token và thông tin vận hành. |
| Dữ liệu test riêng tư | Fixture chứa email, số điện thoại, access token hoặc dữ liệu production | Rò rỉ dữ liệu cá nhân hoặc bí mật kinh doanh. |
| Output và cache | `target/`, `.gradle/`, `.m2/`, `.idea/`, `.classpath` | Làm gói sai cấu trúc, tăng dung lượng, lộ đường dẫn/môi trường nội bộ. |
| Mã nguồn hoặc test nội bộ ngoài chủ đích | `src/test/**`, script deploy, file cấu hình local | Công bố logic và công cụ không thuộc API phân phối. |
| Tệp hệ điều hành/editor | `.DS_Store`, `Thumbs.db`, swap/backup `*.bak`, `*~` | Nhiễu, rò rỉ tên người dùng hoặc dữ liệu cục bộ. |
| Bản sao artifact khác | JAR cũ, file `*-SNAPSHOT.jar`, artifact thử nghiệm | Gây nhầm lẫn về version và nguồn gốc. |

**Không được nhầm chữ ký công khai với khóa riêng.** Tệp chữ ký tách rời `.asc` được phát hành cùng artifact có thể là thành phần hợp lệ của quy trình xác minh. Khóa bí mật dùng để tạo chữ ký, file export secret key và passphrase thì tuyệt đối không được phân phối.

Tương tự, một file `LICENSE`, `NOTICE` hoặc metadata license không phải dữ liệu nội bộ cần loại bỏ. Đây có thể là nội dung quan trọng về quyền sử dụng và nghĩa vụ phân phối. Hãy đưa các thông tin license cần thiết vào POM và/hoặc gói phù hợp theo giấy phép áp dụng. Không xóa tài liệu pháp lý chỉ vì muốn giảm dung lượng.

## 7. Chuẩn bị metadata và tài nguyên đi kèm cho người tiêu thụ

Một bản phát hành thư viện JVM thường có nhiều artifact liên quan:

```text
retry-client-1.6.0.jar
retry-client-1.6.0.pom
retry-client-1.6.0-sources.jar
retry-client-1.6.0-javadoc.jar
retry-client-1.6.0.jar.asc
retry-client-1.6.0.pom.asc
...
```

JAR chính phải chứa đúng mã đã biên dịch và resource runtime. POM cần có tọa độ và metadata dự án, dependencies đúng với hành vi sử dụng. Sources và Javadoc là các artifact bổ trợ cho IDE/người dùng; cần tạo theo cấu hình phù hợp và kiểm tra yêu cầu phát hành hiện hành của repository. Chữ ký được tạo ở giai đoạn ký artifact sau khi nội dung đã ổn định.

### Kiểm tra POM

POM phát hành nên thể hiện đúng:

- `groupId`, `artifactId`, `version` và `packaging`.
- Tên, mô tả, URL dự án.
- Giấy phép áp dụng.
- Thông tin developer và SCM phù hợp.
- Dependency thực sự cần cho consumer, với scope và optional chính xác.
- Dependency management/BOM và exclusions nếu cần.
- Không có repository nội bộ, đường dẫn máy cá nhân, credential hoặc property bí mật.

Ví dụ phần metadata:

```xml
<name>Retry Client</name>
<description>Client library for retry-aware operations</description>
<url>https://example.org/retry-client</url>

<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        <distribution>repo</distribution>
    </license>
</licenses>

<scm>
    <connection>scm:git:https://example.org/acme/retry-client.git</connection>
    <url>https://example.org/acme/retry-client</url>
</scm>
```

Đây là đoạn trích minh họa. Chỉ khai báo license, SCM và thông tin tổ chức đúng với dự án thực tế; không sao chép giá trị ví dụ vào POM phát hành.

## 8. Kiểm tra nội dung JAR sau khi build

Không nên suy đoán nội dung JAR từ cây thư mục nguồn. Hãy build artifact rồi kiểm tra trực tiếp.

Các lệnh Maven thường dùng:

```bash
mvn clean verify
mvn package
jar tf target/retry-client-1.6.0.jar
```

Trong Windows PowerShell, có thể gọi `jar.exe` nếu JDK đã nằm trong PATH. Lệnh `jar tf` chỉ liệt kê entry; muốn kiểm tra nội dung file, có thể giải nén vào thư mục tạm riêng để xem. Không giải nén chồng lên source tree hoặc thư mục làm việc đang chứa dữ liệu quan trọng.

Một số dấu hiệu mong đợi:

```text
dev/acme/report/ReportClient.class
dev/acme/report/default-template.json
META-INF/services/dev.acme.report.spi.ReportFormatter
META-INF/MANIFEST.MF
```

Các dấu hiệu không mong đợi trong JAR runtime thông thường:

```text
dev/acme/report/ReportClientTest.class
fixtures/report-sample.json
.env
settings.xml
id_rsa
application-prod.yml
logs/publish.log
target/surefire-reports/...
```

Đây là ví dụ để định hướng kiểm tra, không phải danh sách cấm tuyệt đối áp dụng máy móc. Một file cấu hình có thể được thư viện yêu cầu ở runtime; hãy xác minh vai trò trước khi quyết định. Nhưng secret, private key, credential và dữ liệu riêng tư không được xuất bản.

### Dùng lệnh kiểm tra nhanh

Trên shell Unix-like, có thể liệt kê và lọc các entry đáng chú ý:

```bash
jar tf target/retry-client-1.6.0.jar > jar-contents.txt

grep -Ei '(^|/)(\.env|settings\.xml|id_rsa|secrets?/|logs?/|target/|\.idea/)|\.(log|dump|hprof|jks|p12|key|bak)$' jar-contents.txt
```

Lệnh trên chỉ là bộ lọc dấu hiệu, không phải công cụ phát hiện secret hoàn chỉnh. Secret có thể nằm trong file mang tên bình thường như `application.yml`, `config.properties` hoặc thậm chí trong bytecode. Hãy rà soát cả nội dung và lịch sử nguồn.

Có thể xem manifest:

```bash
unzip -p target/retry-client-1.6.0.jar META-INF/MANIFEST.MF
```

Kiểm tra các trường như `Implementation-Version`, `Automatic-Module-Name`, `Multi-Release` nếu dự án sử dụng. Manifest không nên chứa đường dẫn cá nhân, thông tin CI nhạy cảm hoặc thuộc tính không có ý nghĩa với người tiêu thụ.

## 9. Kiểm tra source JAR, Javadoc và artifact biến đổi

Nguồn và tài liệu có thể được tạo thành artifact riêng:

```xml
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
```

Cấu hình này minh họa việc attach hai artifact vào lifecycle build; phiên bản plugin, tùy chọn Javadoc và chính sách phát hành cần được kiểm tra theo JDK/dự án. Source JAR có thể chứa comment hoặc file nguồn không được biên dịch vào JAR chính; vì vậy phải rà soát nó riêng, không giả định rằng đã lọc JAR chính là đã lọc source JAR.

Nếu dùng Maven Shade Plugin hoặc một công cụ tạo fat JAR, kiểm tra thêm:

- Service descriptor dưới `META-INF/services/` có được merge đúng không.
- License và NOTICE của dependency được xử lý theo nghĩa vụ giấy phép như thế nào.
- File chữ ký `META-INF/*.SF`, `*.RSA`, `*.DSA` từ JAR phụ thuộc không bị mang nguyên vào shaded JAR nếu nội dung đã bị biến đổi.
- Resource cùng tên có bị ghi đè hay không.
- Package relocation có ảnh hưởng đến service loader, reflection, serialization hoặc module descriptor không.

Một shaded JAR là một artifact khác về nội dung so với JAR thường. Nếu phát hành cả hai, phải xác định rõ classifier/coordinate, kiểm tra nội dung riêng và tạo chữ ký sau khi đã tạo xong từng tệp cuối cùng.

## 10. Tự động kiểm tra trước khi ký và publish

Một bước pre-release nên kiểm tra gói ngay sau khi tạo artifact và trước khi ký. Trình tự tham khảo:

```mermaid
flowchart TD
    A[Chuẩn bị source và cấu hình build] --> B[Build sạch]
    B --> C[Tạo JAR, POM, sources và Javadoc]
    C --> D[Liệt kê nội dung từng artifact]
    D --> E{Resource runtime đủ và đúng path?}
    E -- Không --> F[Sửa resource hoặc cấu hình build]
    E -- Có --> G{Có secret, dữ liệu riêng tư hoặc tệp nội bộ?}
    G -- Có --> H[Loại bỏ, rà soát nguồn và xoay secret nếu đã lộ]
    G -- Không --> I[Kiểm tra POM, dependency và license]
    I --> J{Bundle hợp lệ?}
    J -- Không --> K[Sửa cấu hình và build lại]
    J -- Có --> L[Ký đúng các tệp cuối cùng]
    L --> M[Publish và kiểm chứng consumer]
```

Có thể dùng một script CI để kiểm tra tên entry đáng ngờ, nhưng không nên chỉ dựa vào blacklist tên file. Kết hợp các lớp kiểm tra:

1. **Danh sách file/entry:** tìm file không được phép theo quy ước dự án.
2. **Quét secret:** dùng secret scanner phù hợp cho source tree và các artifact đã build; kiểm tra cả token, private key, password và chuỗi kết nối.
3. **Kiểm tra dependency:** đọc POM đã sinh và dependency tree để phát hiện repository nội bộ hoặc dependency không thể truy cập công khai.
4. **Kiểm tra resource:** chạy test tải resource từ chính JAR đã đóng gói, không chỉ từ `target/classes`.
5. **Kiểm tra license/NOTICE:** xác nhận nội dung pháp lý đi kèm theo yêu cầu của các dependency được phân phối.
6. **Kiểm tra artifact bổ trợ:** quét JAR chính, source JAR, Javadoc JAR, shaded JAR và ZIP riêng biệt.
7. **Lưu bằng chứng:** ghi commit, version, checksum, log build và kết quả kiểm tra trước khi ký.

Nếu phát hiện credential đã được đưa vào một artifact hoặc commit, xóa file khỏi bản build tiếp theo **không thu hồi được credential đã lộ**. Cần thu hồi/rotate secret, xem xét lịch sử lưu trữ và xử lý bản phát hành theo chính sách incident của tổ chức. Không công bố lại artifact đã ký với cùng version như thể nội dung chưa từng thay đổi; release đã công bố cần được xử lý theo quy trình version mới và chính sách repository.

## 11. Bài thực hành: rà soát bundle trước phát hành

Một nhóm chuẩn bị phát hành `dev.acme:report-client:2.3.0`. Sau khi chạy `mvn clean verify`, nhóm nhận được các tệp:

```text
target/report-client-2.3.0.jar
target/report-client-2.3.0-sources.jar
target/report-client-2.3.0-javadoc.jar
target/report-client-2.3.0.pom
```

Khi liệt kê nội dung JAR chính, phát hiện:

```text
dev/acme/report/ReportClient.class
dev/acme/report/default-template.json
dev/acme/report/application-prod.yml
META-INF/services/dev.acme.report.spi.ReportFormatter
META-INF/MANIFEST.MF
```

Nội dung `application-prod.yml` có:

```yaml
service:
  base-url: https://internal-api.corp.example
  api-token: "prod-token-value"
```

Trong source tree, file này nằm ở `src/main/resources/dev/acme/report/`. File `default-template.json` là resource cần cho API, còn `ReportFormatter` được đăng ký bằng SPI.

**Câu hỏi:**

1. Những entry nào có thể là resource runtime hợp lệ? Entry nào cần xử lý trước khi publish?
2. Vì sao thêm `application-prod.yml` vào JAR có rủi ro, ngay cả khi file chỉ được dùng ở môi trường production?
3. Nếu dùng exclude trong Maven JAR Plugin để bỏ file này, cần rà soát thêm những artifact nào?
4. Test nào có thể chứng minh `default-template.json` và SPI vẫn hoạt động sau khi đóng gói?
5. Nếu token thật đã được publish công khai, chỉ xóa file và phát hành lại cùng version có giải quyết rủi ro không?

**Hướng giải:**

1. `ReportClient.class`, `default-template.json` và service descriptor có thể cần cho runtime. `application-prod.yml` chứa endpoint nội bộ và token thật nên không được phân phối.
2. Artifact công khai có thể được tải xuống và giải nén bởi bất kỳ người dùng nào. Token có thể bị lạm dụng; hostname nội bộ cũng tiết lộ thông tin hạ tầng và khiến thư viện phụ thuộc môi trường riêng.
3. Rà soát source JAR, Javadoc JAR, shaded JAR, ZIP phân phối và mọi artifact đính kèm. Tốt hơn là chuyển cấu hình production ra khỏi source/resources phát hành, chỉ truyền thông tin cần thiết từ môi trường tiêu thụ.
4. Chạy test trên classpath chỉ chứa JAR đã đóng gói: tải resource qua `Class.getResourceAsStream("/dev/acme/report/default-template.json")`, và dùng `ServiceLoader.load(ReportFormatter.class)` để xác nhận provider được tìm thấy. Không chỉ chạy test trên `target/classes`.
5. Không. Phải thu hồi/rotate token đã lộ, đánh giá ảnh hưởng và phát hành bản sửa với version mới theo quy trình. Artifact release đã công bố không nên bị ghi đè âm thầm.

## 12. Tiêu chí chấp nhận gói trước khi ký

Trước khi ký artifact và gửi lên Maven Central, nhóm có thể ghi lại kết quả theo bảng sau:

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Mã đã biên dịch | Đúng package/API, không chứa lớp test hoặc output tạm. |
| Resource runtime | Đủ file, đúng path, encoding và nội dung sau filtering. |
| Cấu hình mẫu | Không có credential; giá trị mặc định phù hợp môi trường công khai và có hướng dẫn override. |
| Cấu hình máy phát hành | Không có đường dẫn cá nhân, hostname nội bộ, token hoặc settings chứa credential. |
| Test và fixture | Không bị đưa vào artifact runtime; không chứa dữ liệu riêng tư. |
| POM | GAV, packaging, metadata dự án và dependencies chính xác; không lộ repository/credential nội bộ. |
| Sources/Javadoc | Đúng nội dung, không lẫn secret hoặc file nội bộ; build thành công theo yêu cầu dự án. |
| License/NOTICE | Được giữ và phân phối đúng nghĩa vụ giấy phép áp dụng. |
| Artifact biến đổi | Shaded/attached artifact đã được kiểm tra độc lập, metadata và service descriptor hợp lệ. |
| Secret scan | Không phát hiện secret trong source và toàn bộ artifact sẽ phát hành; phát hiện phải được xử lý trước publish. |
| Bằng chứng | Lưu checksum, log build, commit và kết quả rà soát theo version. |

Sau khi tất cả kiểm tra đạt, mới ký **đúng các tệp cuối cùng** sẽ phát hành. Bất kỳ thay đổi byte nào sau khi ký đều làm chữ ký không còn khớp. Khi đã publish, kiểm tra lại tệp công khai và thực hiện consumer test để bảo đảm người dùng nhận được cùng nội dung đã kiểm tra.

Việc chuẩn bị thư viện tốt bắt đầu từ việc kiểm soát nội dung ngay ở source tree, tiếp tục bằng kiểm tra trực tiếp từng artifact đã build, rồi mới chuyển sang ký và xuất bản. Một gói phát hành đáng tin cậy chứa đủ mã và resource cần thiết để người dùng sử dụng, có cấu hình phù hợp với môi trường tiêu thụ, giữ nguyên thông tin pháp lý cần thiết và không mang theo bí mật hay dấu vết nội bộ của máy người phát hành.

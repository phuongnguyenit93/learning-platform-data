# Quản lý phiên bản bằng BOM của API/SDK và BOM instrumentation

Một ứng dụng Java/Spring Boot có thể dùng nhiều thành phần OpenTelemetry cùng lúc: API để mã nghiệp vụ tạo spans hoặc metrics, SDK để thực thi các API đó, exporter để gửi telemetry, thư viện instrumentation để tự động theo dõi framework và thư viện, hoặc Spring Boot starter để cấu hình các thành phần này. Mỗi thư viện có thể kéo theo các dependency OpenTelemetry khác. Nếu khai báo phiên bản rời rạc, ứng dụng dễ gặp tình trạng các module không tương thích, một dependency bị nâng hoặc hạ ngoài ý muốn, hay classpath chứa nhiều phiên bản của cùng một thư viện.

OpenTelemetry Java cung cấp các Bill of Materials (BOM) để quản lý phiên bản theo nhóm. BOM dành cho API/SDK quản lý các artifact cốt lõi; BOM instrumentation quản lý các thư viện instrumentation. Import đúng BOM giúp dự án chọn các phiên bản tương thích mà không phải lặp lại version trong từng dependency. BOM chỉ cung cấp quy tắc quản lý phiên bản; lập trình viên vẫn phải khai báo rõ những dependency mà ứng dụng thực sự sử dụng.

## BOM giải quyết vấn đề gì?

BOM là một POM Maven có packaging là pom, chứa các quy tắc dependencyManagement cho một tập hợp artifact. Khi dự án import BOM, công cụ build có thể lấy phiên bản được quản lý cho các dependency thuộc tập hợp đó. Mục tiêu là giữ các module liên quan ở một bộ phiên bản đã được phát hành và kiểm thử cùng nhau.

Ví dụ, một ứng dụng có thể cần:

- **opentelemetry-api** để mã nguồn gọi API tạo span, đọc context hoặc ghi metric.
- **opentelemetry-sdk** để cung cấp implementation cho API.
- **opentelemetry-exporter-otlp** để xuất dữ liệu theo OTLP.
- Các thư viện instrumentation cho Spring MVC, JDBC, HTTP client hoặc thư viện khác.

Các module này thuộc những nhóm phát hành khác nhau. Một dependency khai báo phiên bản thủ công có thể kéo theo phiên bản API/SDK khác với phiên bản mà thư viện instrumentation đã kiểm thử. BOM giúp giảm sai lệch đó bằng cách quản lý các phiên bản trong phạm vi của nó.

Điều cần nhớ:

- Import BOM không tự thêm toàn bộ thư viện vào ứng dụng. Nó chỉ quản lý phiên bản khi dependency được khai báo.
- BOM chỉ quản lý các artifact nằm trong danh sách dependency management của BOM đó.
- Version được khai báo trực tiếp trên dependency có thể ghi đè version do BOM quản lý trong Maven.
- BOM không cấu hình endpoint, exporter, sampler, resource hay context propagation; đó là các cấu hình runtime riêng.
- BOM không thay thế việc kiểm tra tương thích giữa Java, Spring Boot, agent, SDK và các thư viện bên thứ ba.

## Phân biệt BOM API/SDK và BOM instrumentation

OpenTelemetry Java có hai nhóm dependency quan trọng:

| Nhóm | BOM thường dùng | Phạm vi quản lý |
|---|---|---|
| API/SDK và các thành phần cốt lõi | io.opentelemetry:opentelemetry-bom | Các artifact cốt lõi như API, SDK và exporter thuộc bộ OpenTelemetry Java |
| Thư viện instrumentation | io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom | Các thư viện instrumentation và tích hợp trong dự án OpenTelemetry Java Instrumentation ở nhánh ổn định |
| Thư viện instrumentation alpha | io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom-alpha | Các artifact được phát hành ở trạng thái alpha của dự án instrumentation |

Tên BOM phản ánh phạm vi quản lý, không phải loại telemetry. API/SDK BOM không chỉ dành cho traces; nó quản lý các thành phần cốt lõi dùng để tạo và xuất nhiều tín hiệu. Instrumentation BOM quản lý các thư viện tích hợp tự động hoặc thủ công với framework và thư viện Java.

Các BOM thuộc những nhánh version riêng. Ví dụ, version của OpenTelemetry API/SDK có thể thuộc nhánh 1.x, trong khi Java Instrumentation có thể thuộc nhánh 2.x. Không nên lấy cùng một chuỗi version cho tất cả BOM chỉ vì chúng cùng thuộc OpenTelemetry. Hãy chọn version của từng BOM theo tài liệu phát hành và ma trận tương thích của phiên bản instrumentation đang dùng.

Nếu dự án chỉ dùng artifact ổn định, thường chỉ cần BOM instrumentation ổn định. Chỉ import BOM alpha khi thực sự dùng artifact alpha. API alpha có thể thay đổi hoặc bị loại bỏ giữa các lần phát hành; cần chấp nhận và kiểm thử rủi ro nâng cấp tương ứng.

## Import BOM trong Maven

Trong Maven, import BOM ở phần dependencyManagement với type là pom và scope là import. Ví dụ sau minh họa cách đặt hai version stream riêng trong POM gốc của dự án:

~~~xml
<properties>
    <otel.version>1.x.y</otel.version>
    <otel.instrumentation.version>2.x.y</otel.instrumentation.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>${otel.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>io.opentelemetry.instrumentation</groupId>
            <artifactId>opentelemetry-instrumentation-bom</artifactId>
            <version>${otel.instrumentation.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Các chuỗi 1.x.y và 2.x.y là chỗ giữ chỗ để minh họa hai nhánh version, không phải version có thể dùng trực tiếp. Thay chúng bằng các bản phát hành đã chọn và đã xác minh tương thích.

Sau khi import BOM, dependency có thể bỏ phần version nếu artifact được BOM tương ứng quản lý:

~~~xml
<dependencies>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-api</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-sdk</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry.instrumentation</groupId>
        <artifactId>opentelemetry-spring-boot-starter</artifactId>
    </dependency>
</dependencies>
~~~

Scope runtime phù hợp khi mã nguồn không trực tiếp tham chiếu lớp exporter; nếu ứng dụng tự khởi tạo exporter trong mã Java, dependency cần có ở compile classpath. Đây là ví dụ cho ứng dụng tự quản lý SDK và dùng Spring Boot starter/instrumentation phù hợp với cấu hình đã chọn. Trong dự án thực tế, không nhất thiết phải khai báo đồng thời mọi artifact. Chỉ thêm API, SDK, exporter hoặc starter mà kiến trúc ứng dụng yêu cầu. Nếu starter đã tự cấu hình SDK và exporter, tránh khởi tạo một SDK độc lập thứ hai mà không có chủ đích.

Với dependency alpha, import thêm BOM alpha bằng version của nhánh instrumentation tương ứng:

Đặt phần tử dependency sau bên trong phần dependencies của dependencyManagement, cùng cấp với hai BOM ở ví dụ trước:

~~~xml
<dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-instrumentation-bom-alpha</artifactId>
    <version>${otel.instrumentation.version}</version>
    <type>pom</type>
    <scope>import</scope>
</dependency>
~~~

Sau đó chỉ khai báo artifact alpha cụ thể mà ứng dụng cần. Nếu một artifact được quản lý bởi nhiều BOM hoặc bởi BOM của Spring Boot, hãy kiểm tra POM hiệu lực để biết version cuối cùng được Maven chọn; không dựa vào suy đoán về thứ tự import.

## Đặt BOM trong dự án Maven nhiều module

Với dự án có nhiều module, đặt version properties và BOM imports trong POM cha hoặc POM quản lý chung để các module con dùng cùng một chính sách. Ví dụ:

~~~text
commerce-platform/
├── pom.xml
├── order-service/
│   └── pom.xml
├── inventory-service/
│   └── pom.xml
└── payment-service/
    └── pom.xml
~~~

POM gốc quản lý các BOM; mỗi module con chỉ khai báo dependency thực sự dùng. Cách này giúp các dịch vụ giữ cùng một bộ version đã được phê duyệt và đơn giản hóa việc nâng cấp. Nếu một module cần phiên bản khác vì ràng buộc tương thích, cần ghi nhận ngoại lệ có chủ đích và kiểm tra ảnh hưởng đến các module còn lại.

Không đặt dependency thực thi chỉ để “kích hoạt” BOM ở POM cha. Import BOM thuộc dependencyManagement; module con vẫn cần khai báo dependency trong phần dependencies của chính nó hoặc kế thừa dependency theo thiết kế dự án.

## Dùng BOM với Gradle

Gradle hỗ trợ BOM Maven thông qua platform(...). Ví dụ với Groovy DSL:

~~~groovy
def otelVersion = "1.x.y"
def otelInstrumentationVersion = "2.x.y"

dependencies {
    implementation platform('io.opentelemetry:opentelemetry-bom:' + otelVersion)
    implementation platform('io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom:' + otelInstrumentationVersion)

    implementation 'io.opentelemetry:opentelemetry-api'
    implementation 'io.opentelemetry:opentelemetry-sdk'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
    implementation 'io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter'
}
~~~

Với Kotlin DSL:

~~~kotlin
val otelVersion = "1.x.y"
val otelInstrumentationVersion = "2.x.y"

dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:$otelVersion"))
    implementation(platform("io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom:$otelInstrumentationVersion"))

    implementation("io.opentelemetry:opentelemetry-api")
    implementation("io.opentelemetry:opentelemetry-sdk")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
    implementation("io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter")
}
~~~

Thay các version giữ chỗ bằng version phát hành đã chọn. Nếu cần artifact alpha, thêm opentelemetry-instrumentation-bom-alpha như một platform và khai báo đúng artifact alpha. platform(...) thêm các dependency constraints từ BOM vào quá trình giải quyết dependency. enforcedPlatform(...) ép các version do BOM chỉ định mạnh hơn và có thể ảnh hưởng đến dependency graph của các project tiêu thụ module; chỉ dùng khi thực sự cần chính sách ép version và đã đánh giá tác động.

Nếu dự án dùng Spring Boot Gradle plugin hoặc một platform khác, có thể có nhiều constraint cùng quản lý một dependency. Hãy xem version Gradle thực sự chọn bằng dependencyInsight thay vì giả định rằng BOM OpenTelemetry luôn thắng.

## Java Agent và BOM của ứng dụng là hai việc khác nhau

OpenTelemetry Java Agent thường được triển khai như một file JAR độc lập và gắn vào tiến trình Java bằng tham số -javaagent. Ví dụ:

~~~bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Version của file agent được chọn khi đóng gói image, cấu hình container hoặc pipeline triển khai. Import BOM vào POM ứng dụng không tự tải, nâng cấp hay thay version file agent bên ngoài classpath đó. Cần quản lý version agent riêng và kiểm tra tương thích giữa agent, extension đi kèm, API mà mã ứng dụng compile và các thư viện instrumentation được thêm trực tiếp vào ứng dụng.

Khi ứng dụng dùng Java Agent, agent thường cung cấp runtime SDK và exporter theo cấu hình của agent. Nếu ứng dụng chỉ gọi API để tạo span hoặc metric thủ công, có thể cần dependency API ở compile time; không nên thêm SDK/exporter runtime trùng lặp một cách tùy tiện. Nếu ứng dụng tự quản lý SDK bằng Spring Boot starter hoặc cấu hình SDK thủ công, hãy chọn một mô hình sở hữu SDK rõ ràng và tránh để Agent cùng starter tạo hai pipeline telemetry ngoài ý muốn.

BOM instrumentation quản lý các artifact nằm trong phạm vi BOM. Không nên mặc định rằng nó quản lý mọi file phân phối agent, mọi extension nội bộ hoặc mọi dependency của bên thứ ba. Hãy kiểm tra tọa độ artifact và dependency graph của chính dự án.

## Phối hợp với Spring Boot dependency management

Spring Boot có BOM riêng để giữ các dependency trong hệ sinh thái Spring tương thích. Dự án có thể import cả spring-boot-dependencies và các BOM OpenTelemetry. Đây là cách làm bình thường, nhưng một dependency có thể được nhiều BOM hoặc quy tắc quản lý cùng đề xuất version.

Một số nguyên tắc thực hành:

- Dùng Spring Boot BOM để quản lý nhóm dependency Spring và các thư viện do Spring Boot quản lý.
- Dùng OpenTelemetry BOM để quản lý các artifact cốt lõi OpenTelemetry.
- Dùng instrumentation BOM để quản lý các thư viện instrumentation OpenTelemetry.
- Không thêm version trực tiếp vào dependency đã được BOM quản lý nếu không có lý do cụ thể.
- Khi có version override, ghi lại lý do và kiểm tra tương thích ở cả compile time lẫn runtime.
- Không cho rằng version Spring Boot, OpenTelemetry API/SDK và instrumentation phải có cùng số phiên bản.

Với Maven, kiểm tra effective-pom để biết quy tắc dependencyManagement sau khi kế thừa và import BOM. Với Gradle, xem constraints và kết quả giải quyết dependency. Nếu Spring Boot quản lý một thư viện mà instrumentation cũng kéo vào, cần xác minh version cuối cùng có nằm trong dải tương thích của cả hai bên hay không.

## Kiểm tra dependency graph

Khai báo BOM đúng mới là bước đầu. Cần xác minh build thực sự chọn phiên bản nào, đặc biệt khi dependency bắc cầu (transitive dependency) kéo theo một version khác.

Với Maven:

~~~bash
# Xem cây dependency liên quan đến OpenTelemetry
mvn dependency:tree -Dincludes=io.opentelemetry

# Xem POM sau khi kế thừa và import BOM
mvn help:effective-pom
~~~

Với Gradle:

~~~bash
# Xem cây dependency runtime
./gradlew dependencies --configuration runtimeClasspath

# Xem lý do một version cụ thể được chọn
./gradlew dependencyInsight --dependency opentelemetry-api --configuration runtimeClasspath
~~~

Khi đọc kết quả, kiểm tra:

1. Có nhiều version của cùng artifact OpenTelemetry xuất hiện trong dependency graph hay không.
2. API, SDK, exporter và instrumentation có nằm trong các version line đã chọn hay không.
3. Một dependency khai báo version trực tiếp có đang ghi đè BOM hay không.
4. BOM của Spring Boot, platform khác hoặc dependency bắc cầu có tạo constraint cạnh tranh hay không.
5. Dependency compile và runtime có cùng kỳ vọng về implementation hay không.

Nếu build dùng Maven Enforcer, có thể cân nhắc rule dependencyConvergence hoặc rule phù hợp với chính sách dự án để phát hiện nhiều version trong cây dependency. Rule này có thể báo lỗi với một số cây dependency vốn có ngoại lệ hợp lệ; cần đọc nguyên nhân và xử lý xung đột có chủ đích thay vì loại bỏ kiểm tra một cách máy móc.

## Những lỗi thường gặp khi quản lý BOM

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Maven báo thiếu version cho dependency | Artifact không nằm trong BOM đã import hoặc import BOM sai phạm vi | Kiểm tra tọa độ artifact, version BOM và effective-pom |
| ClassNotFoundException hoặc NoSuchMethodError | Classpath có version API/SDK/instrumentation không tương thích | Xem dependency tree, loại bỏ override không cần thiết và đồng bộ BOM |
| Gradle chọn version khác dự kiến | Có constraint, platform hoặc dependency khác tham gia resolution | Dùng dependencyInsight để xem nguồn version và lý do lựa chọn |
| Java Agent chạy khác với dependency trong ứng dụng | File agent có version riêng ngoài dependency management của BOM | Quản lý version agent riêng và kiểm tra compatibility |
| Spring Boot starter tạo telemetry trùng | Có nhiều cơ chế cùng khởi tạo SDK hoặc cùng instrument một thư viện | Chọn một mô hình cấu hình chính, rà soát Agent, starter và SDK thủ công |
| Import BOM alpha gây nâng cấp bất ngờ | Dependency alpha có version hoặc constraint khác nhánh ổn định | Chỉ import alpha BOM khi cần và kiểm tra các artifact bị ảnh hưởng |
| Nâng BOM làm thay đổi hành vi | Phiên bản mới thay đổi API, instrumentation hoặc semantic conventions | Đọc release notes, chạy kiểm thử tích hợp và quan sát dữ liệu sau nâng cấp |

Một BOM có thể quản lý version cho một artifact nhưng không đảm bảo mọi dependency bắc cầu bên ngoài OpenTelemetry tương thích. Cũng không nên thêm version vào mọi dependency để “chắc chắn”; làm vậy sẽ làm mất lợi ích tập trung và khiến việc nâng cấp khó kiểm soát hơn.

## Quy trình nâng cấp phiên bản an toàn

Khi nâng OpenTelemetry, nên thay đổi theo một quy trình có thể lặp lại:

1. **Ghi nhận trạng thái hiện tại:** lưu version API/SDK BOM, instrumentation BOM, Java Agent, Spring Boot và Java runtime.
2. **Đọc ghi chú phát hành:** kiểm tra thay đổi tương thích, artifact bị loại bỏ, thay đổi trạng thái alpha/stable và yêu cầu Java/Spring Boot.
3. **Chọn version theo từng nhánh:** cập nhật core BOM và instrumentation BOM theo ma trận tương thích; chọn version agent riêng nếu có sử dụng.
4. **Build và kiểm tra dependency:** chạy compile, test, xem dependency tree hoặc dependencyInsight, xác nhận không có version xung đột ngoài dự kiến.
5. **Kiểm thử instrumentation:** xác nhận spans, metrics và logs được tạo đúng, context được truyền qua các lời gọi và exporter gửi đến đúng đích.
6. **Triển khai thử nghiệm:** cập nhật một dịch vụ hoặc một nhóm nhỏ, so sánh telemetry trước và sau nâng cấp.
7. **Mở rộng và khóa phiên bản:** sau khi kiểm chứng, cập nhật các module còn lại, lưu dependency lock hoặc cấu hình build tái lập và ghi nhận version đã phê duyệt.

Không nên nâng đồng thời Java Agent, toàn bộ BOM, Spring Boot và các thư viện logging trong một thay đổi lớn nếu chưa có kiểm thử đủ rộng. Khi có lỗi, việc tách thay đổi theo nhóm giúp xác định nguồn gây ra khác biệt nhanh hơn.

## Ví dụ lựa chọn dependency theo mô hình triển khai

| Mô hình | Dependency thường cần | Cách quản lý |
|---|---|---|
| Ứng dụng tự tạo spans và tự cấu hình SDK | API, SDK, exporter và instrumentation cần thiết | Core BOM + instrumentation BOM |
| Ứng dụng dùng Spring Boot starter để cấu hình SDK | Starter và các instrumentation bổ sung cần thiết | Core BOM + instrumentation BOM; kiểm tra starter sở hữu SDK/exporter như thế nào |
| Ứng dụng dùng Java Agent và chỉ tạo span thủ công trong mã | API ở compile time; agent JAR khi chạy | Core BOM cho API; quản lý agent version độc lập |
| Ứng dụng dùng một instrumentation alpha | Dependency alpha cụ thể và các thành phần cốt lõi cần thiết | Core BOM + instrumentation BOM ổn định nếu cần + instrumentation BOM alpha |

Các bảng và đoạn cấu hình trên là mẫu tổ chức dependency, không phải danh sách bắt buộc cho mọi dự án. Hãy kiểm tra hướng dẫn của artifact được chọn, vì một starter hoặc agent có thể đã mang theo các thành phần mà ứng dụng không cần khai báo lại.

## Danh sách kiểm tra trước khi hợp nhất thay đổi dependency

- Core API/SDK BOM và instrumentation BOM đã được khai báo ở đúng version stream.
- Chỉ import BOM alpha khi có dependency alpha thực sự.
- Dependency đã khai báo bỏ version khi BOM tương ứng quản lý artifact đó.
- Version Java Agent được quản lý riêng nếu dùng file -javaagent.
- Spring Boot BOM và OpenTelemetry BOM không tạo ra version override ngoài dự kiến.
- Dependency graph không có nhiều version OpenTelemetry không tương thích.
- Build, unit test và integration test đều chạy với classpath cuối cùng.
- Telemetry thực tế có spans, metrics, logs và context đúng sau khi khởi động ứng dụng.
- Version được khóa hoặc ghi nhận để build và triển khai có thể tái lập.

Quản lý BOM giúp ứng dụng Java/Spring Boot giữ các thành phần OpenTelemetry tương thích và đơn giản hóa nâng cấp. Core BOM quản lý API/SDK và các thành phần cốt lõi; instrumentation BOM quản lý thư viện instrumentation; BOM alpha dành cho artifact alpha khi cần. Khi kết hợp các BOM với Spring Boot, Gradle platform hoặc Java Agent, phải xác minh dependency graph và version runtime thực tế. Làm được điều đó giúp tránh xung đột classpath và giữ pipeline telemetry ổn định khi dự án phát triển.

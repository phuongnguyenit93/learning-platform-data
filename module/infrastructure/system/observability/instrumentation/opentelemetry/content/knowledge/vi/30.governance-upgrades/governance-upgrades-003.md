# Quản lý dependency và tránh xung đột phiên bản

Ứng dụng Java/Spring Boot có thể nhận OpenTelemetry từ nhiều nguồn: API và SDK được khai báo trong ứng dụng, exporter OTLP, Java Agent, Spring Boot starter, instrumentation libraries và các thư viện kéo theo transitively. Nếu các thành phần này không được quản lý theo một chính sách phiên bản rõ ràng, ứng dụng có thể gặp lỗi runtime như NoSuchMethodError hoặc ClassNotFoundException, telemetry bị tạo trùng hoặc dữ liệu không tương thích với Collector/backend.

Quản lý dependency tốt bắt đầu bằng việc xác định mô hình instrumentation, sau đó đồng bộ các artifact thuộc cùng release line, kiểm tra dependency graph thực tế và nâng cấp theo từng bước có thể kiểm chứng. OpenTelemetry API, SDK, exporter và instrumentation libraries cần được xem như một hệ sinh thái có quan hệ tương thích; Java Agent là một gói runtime riêng cần được pin và kiểm tra cùng ứng dụng.

Trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, mục tiêu là tích hợp traces, metrics và logs có context thống nhất vào Java/Spring Boot, rồi chuyển telemetry qua Collector. Chính sách dependency phải bảo đảm các ứng dụng dùng cùng contract telemetry, không tạo nhiều provider ngoài ý muốn và có thể nâng cấp an toàn.

## 1. Nhận diện các nhóm dependency

Trước khi thêm thư viện, phân biệt rõ vai trò của từng nhóm:

| Nhóm | Vai trò | Ví dụ artifact hoặc gói |
|---|---|---|
| OpenTelemetry API | API mà code ứng dụng gọi | opentelemetry-api |
| OpenTelemetry SDK | Tạo, xử lý và export telemetry | opentelemetry-sdk |
| Exporter | Gửi telemetry tới OTLP hoặc backend khác | opentelemetry-exporter-otlp |
| Instrumentation libraries | Tự động instrument framework/thư viện | instrumentation modules |
| Spring Boot integration | Tích hợp SDK hoặc instrumentation vào Spring lifecycle | Starter tương ứng với giải pháp đã chọn |
| Java Agent | Instrument JVM từ lúc khởi động | opentelemetry-javaagent.jar |
| SDK testing | Công cụ kiểm thử telemetry trong memory | opentelemetry-sdk-testing |

Không phải ứng dụng nào cũng cần tất cả nhóm trên. Nếu dùng Java Agent để tự động cấu hình SDK và exporter, không nên thêm một SDK độc lập chỉ vì thấy ví dụ của embedded SDK. Nếu ứng dụng tự quản lý SDK, cần xác định rõ ai khởi tạo provider, exporter và lifecycle.

## 2. Chọn một mô hình instrumentation làm nguồn chính

Hai mô hình phổ biến:

**Java Agent:** JVM nạp agent khi khởi động. Agent instrument nhiều thư viện phổ biến, cấu hình SDK và export telemetry theo properties/environment variables. Đây thường là cách bắt đầu nhanh cho ứng dụng không cần tự kiểm soát sâu từng chi tiết.

**SDK trong ứng dụng:** ứng dụng khai báo API/SDK/exporter và khởi tạo OpenTelemetry provider. Cách này phù hợp khi cần kiểm soát resource, sampler, processor, exporter hoặc instrumentation tùy chỉnh trong code.

Có thể dùng API trong code cùng Java Agent để tạo custom spans, nhưng cần hiểu classloader và SDK ownership. Khi Agent đã cung cấp OpenTelemetry API/runtime cho instrumentation, tránh đóng gói một bộ SDK khác hoặc khởi tạo global provider thứ hai mà không có thiết kế rõ ràng.

| Quyết định | Java Agent | Embedded SDK |
|---|---|---|
| Instrument thư viện phổ biến | Agent cung cấp sẵn nhiều instrumentation | Cần thêm instrumentation phù hợp |
| Khởi tạo SDK | Agent quản lý qua cấu hình | Ứng dụng quản lý |
| Custom spans | Code có thể gọi API tương thích | Code gọi API của SDK đã inject |
| Nâng cấp instrumentation | Pin agent và extension | Pin SDK và instrumentation artifacts |
| Rủi ro trùng instrumentation | Có nếu thêm starter/agent khác cùng instrument | Có nếu nhiều interceptor/SDK cùng tạo spans |

Không chọn cả Agent và embedded SDK như hai hệ thống độc lập cùng instrument một boundary. Nếu cần phối hợp, xác định rõ API mà code dùng, provider nào authoritative và thành phần nào chịu trách nhiệm export.

## 3. Dùng OpenTelemetry BOM để đồng bộ phiên bản

OpenTelemetry BOM gom phiên bản cho các artifact Java thuộc cùng release line. Khi dùng nhiều module như API, SDK, exporter và SDK testing, BOM giúp tránh khai báo mỗi artifact một version khác nhau.

Với Gradle:

~~~kotlin
dependencies {
    implementation(platform("io.opentelemetry:opentelemetry-bom:OTEL_VERSION"))
    implementation("io.opentelemetry:opentelemetry-api")
    runtimeOnly("io.opentelemetry:opentelemetry-sdk")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")

    testImplementation(platform("io.opentelemetry:opentelemetry-bom:OTEL_VERSION"))
    testImplementation("io.opentelemetry:opentelemetry-sdk-testing")
}
~~~

Thay OTEL_VERSION bằng phiên bản đã được nhóm dự án phê duyệt. BOM chỉ quản lý các artifact có version được khai báo trong BOM; không giả định nó quản lý Java Agent distribution, mọi instrumentation extension hoặc thư viện bên thứ ba.

Nếu SDK chỉ được cung cấp bởi Java Agent, hãy đánh giá xem ứng dụng có thực sự cần runtime SDK riêng hay không. Việc khai báo API có thể cần cho compile-time custom instrumentation; cách đóng gói và version của API phải tương thích với Agent đang chạy.

## 4. Dùng dependencyManagement trong Maven

Maven có thể import OpenTelemetry BOM ở dependencyManagement để các module trong cùng project dùng version thống nhất:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>OTEL_VERSION</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

Trong Maven multi-module, đặt BOM ở parent POM hoặc corporate dependency management để các service dùng chung version. Tránh khai báo version riêng ở từng child module vì một service có thể vô tình lệch khỏi release line của phần còn lại.

## 5. Không nhầm BOM của SDK với phiên bản Java Agent

Java Agent thường được phát hành thành một distribution riêng, ví dụ một JAR độc lập. BOM của SDK không tự pin phiên bản JAR này.

Quản lý Agent bằng một biến/version catalog hoặc build/deploy manifest riêng:

~~~text
OTEL_JAVA_AGENT_VERSION=AGENT_VERSION
OTEL_SDK_BOM_VERSION=OTEL_VERSION
~~~

Pin Java Agent version trong Docker image build, deployment manifest hoặc artifact repository. Nếu dùng Java Agent extensions, kiểm tra extension được build cho đúng API/extension contract của Agent version đó.

Không dùng tag tải động kiểu latest trong production. Nếu build image, lưu checksum hoặc digest của agent JAR để xác định chính xác binary đã được triển khai.

## 6. Classloader và runtime boundary của Java Agent

Java Agent sử dụng cơ chế instrumentation và classloader riêng để instrument thư viện trong JVM. Một số API/runtime được Agent cung cấp qua classloader hoặc bridge để code ứng dụng có thể tương tác với OpenTelemetry.

Điều này có thể tạo lỗi nếu ứng dụng đồng thời đóng gói nhiều bản của cùng API/SDK:

- Class cùng tên được nạp bởi các classloader khác nhau có thể không tương thích khi cast.
- Provider toàn cục có thể bị khởi tạo hai lần hoặc bị code ứng dụng ghi đè.
- Instrumentation của Agent và starter có thể cùng tạo span cho một HTTP request.
- Extension biên dịch với API khác có thể không load hoặc gặp lỗi method/class.

Nếu dùng Agent, hãy bắt đầu từ hướng dẫn tích hợp custom instrumentation dành cho Agent version đã pin. Tránh thêm SDK runtime và exporter riêng cho tới khi xác định được Agent không thể đáp ứng yêu cầu cụ thể nào.

## 7. Tránh trùng instrumentation trong Spring Boot

Một Spring Boot application có thể có:

- Java Agent instrument Spring MVC/WebFlux và HTTP clients.
- Spring Boot starter tự cấu hình SDK hoặc instrumentation.
- Thư viện instrumentation riêng cho JDBC, messaging hoặc HTTP client.
- Custom filter, interceptor hoặc AOP aspect tạo spans.

Nếu hai nguồn cùng instrument một boundary, trace có thể có hai server spans hoặc hai client spans cho cùng một operation. Nếu hai SDK providers cùng hoạt động, một phần telemetry có thể được export qua endpoint khác hoặc không có Resource attributes đồng nhất.

Lập danh sách boundary và chỉ định một instrumentation owner cho mỗi boundary. Custom spans nên mô tả operation nghiệp vụ chưa được tự động instrument; không lặp lại span mà Agent/starter đã tạo.

## 8. Quản lý version cho Spring Boot và OpenTelemetry

Spring Boot có dependency management riêng thông qua BOM. OpenTelemetry có BOM riêng. Hai BOM có thể cùng quản lý một số thư viện phụ thuộc hoặc kéo các phiên bản transitive khác nhau.

Nguyên tắc:

1. Dùng Spring Boot BOM phù hợp với Spring Boot version của ứng dụng.
2. Dùng OpenTelemetry BOM cho các artifact OpenTelemetry được BOM quản lý.
3. Kiểm tra dependency graph sau khi import cả hai BOM.
4. Không ép phiên bản transitive chỉ để build qua nếu chưa kiểm tra binary compatibility.
5. Với starter bên thứ ba, kiểm tra version range và OpenTelemetry API/SDK mà starter hỗ trợ.

Nếu một starter đóng gói SDK hoặc tự quản lý OpenTelemetry bean, xác định xem ứng dụng có cần thêm SDK/exporter trực tiếp không. Đọc tài liệu starter và kiểm tra bean condition để tránh hai nguồn cấu hình cùng khởi tạo provider.

## 9. Đọc dependency graph thay vì chỉ xem file khai báo

File build cho biết dependency trực tiếp; dependency graph cho biết phiên bản thực sự được chọn sau khi giải quyết transitive dependencies.

Với Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency opentelemetry-api --configuration runtimeClasspath
./gradlew dependencyInsight --dependency opentelemetry-sdk --configuration runtimeClasspath
~~~

Với Maven:

~~~bash
mvn dependency:tree -Dincludes=io.opentelemetry
mvn dependency:tree -Dverbose
~~~

Tìm các dấu hiệu:

- Nhiều phiên bản của opentelemetry-api hoặc opentelemetry-sdk.
- Exporter kéo một phiên bản API khác với version dự kiến.
- Starter kéo SDK hoặc exporter ngoài ý muốn.
- Thư viện instrumentation cũ kéo API/runtime cũ.
- Một dependency bị loại khỏi graph do conflict resolution.

Kiểm tra cả runtimeClasspath/package output, không chỉ compileClasspath. Một ứng dụng có thể compile thành công nhưng khi chạy lại nạp một phiên bản khác từ fat JAR, container layer hoặc application server.

## 10. Hiểu cách Gradle và Maven giải quyết version conflict

Gradle và Maven có cơ chế resolution khác nhau. Không nên giả định kết quả của một build tool sẽ giống build tool còn lại.

Gradle thường chọn version theo conflict resolution strategy và constraints được khai báo. Có thể dùng dependency constraints hoặc platform để quản lý tập version. Maven dùng dependency mediation theo cây dependency, kết hợp dependencyManagement để quản lý version. Hai dependency cùng artifact có thể được chọn theo quy tắc gần nhất nếu không được quản lý tập trung.

Vì vậy:

- Không chỉ nhìn version trong khai báo trực tiếp.
- Xác nhận version được chọn trong graph.
- Kiểm tra dependencyManagement/platform có thực sự áp dụng cho module.
- Tránh thêm force/strict version một cách tùy tiện.
- Khi build multi-module, kiểm tra graph của từng module có runtime telemetry.

## 11. Dùng Gradle version catalog và constraints

Version catalog giúp tập trung khai báo version và alias trong một file:

~~~toml
[versions]
otel = "OTEL_VERSION"

[libraries]
otel-bom = { module = "io.opentelemetry:opentelemetry-bom", version.ref = "otel" }
otel-api = { module = "io.opentelemetry:opentelemetry-api" }
otel-sdk = { module = "io.opentelemetry:opentelemetry-sdk" }
otel-otlp = { module = "io.opentelemetry:opentelemetry-exporter-otlp" }
otel-testing = { module = "io.opentelemetry:opentelemetry-sdk-testing" }

[plugins]
~~~

Platform/BOM vẫn là cơ chế phù hợp để đồng bộ các artifact do OpenTelemetry quản lý. Version catalog tập trung alias và lựa chọn version của platform; nó không thay thế việc kiểm tra dependency graph.

Khai báo BOM qua alias trong Gradle:

~~~kotlin
dependencies {
    implementation(platform(libs.otel.bom))
    implementation(libs.otel.api)
    runtimeOnly(libs.otel.sdk)
    runtimeOnly(libs.otel.otlp)
}
~~~

Nếu cần constraint cho một dependency transitively được nhiều thư viện kéo vào, khai báo constraint có chủ đích và ghi rõ lý do. Tránh đặt strict version chỉ để che một xung đột chưa hiểu nguyên nhân.

## 12. Dùng Maven Enforcer để phát hiện dependency lệch

Maven Enforcer có thể giúp build thất bại khi dependency graph vi phạm chính sách. Ví dụ dưới đây bật kiểm tra dependency convergence:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-enforcer-plugin</artifactId>
  <version>ENFORCER_VERSION</version>
  <executions>
    <execution>
      <id>enforce-dependency-convergence</id>
      <goals>
        <goal>enforce</goal>
      </goals>
      <configuration>
        <rules>
          <dependencyConvergence/>
        </rules>
      </configuration>
    </execution>
  </executions>
</plugin>
~~~

Chọn Enforcer plugin version theo chính sách build của dự án. Dependency convergence có thể phát hiện nhiều đường kéo cùng artifact với version khác nhau; không phải mọi khác biệt đều gây lỗi runtime, nhưng chúng cần được giải thích thay vì bị bỏ qua.

Nếu rule thất bại, dùng dependency tree để tìm dependency kéo phiên bản khác, rồi nâng cấp thư viện gốc hoặc điều chỉnh dependency management. Không thêm exclusion hàng loạt chỉ để làm build xanh.

## 13. Exclude transitive dependency một cách có kiểm soát

Exclusion có thể cần thiết khi một starter kéo theo module không dùng hoặc một dependency xung đột với mô hình Agent/SDK đã chọn. Nhưng exclusion cũng có thể loại bỏ runtime class mà thư viện cần.

Ví dụ Gradle exclusion:

~~~kotlin
implementation("com.example:some-starter:STARTER_VERSION") {
    exclude(group = "io.opentelemetry", module = "opentelemetry-sdk")
}
~~~

Ví dụ Maven exclusion:

~~~xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>some-starter</artifactId>
  <version>STARTER_VERSION</version>
  <exclusions>
    <exclusion>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-sdk</artifactId>
    </exclusion>
  </exclusions>
</dependency>
~~~

Chỉ exclude sau khi xác nhận starter không cần module đó hoặc module được cung cấp từ một runtime khác. Sau exclusion, chạy unit, integration và startup test; kiểm tra classpath thực tế để phát hiện NoClassDefFoundError hoặc lỗi auto-configuration.

Ghi lý do exclusion trong build file hoặc dependency governance record. Khi nâng cấp starter, rà soát lại exclusion vì dependency graph của starter có thể đã thay đổi.

## 14. Không đóng gói nhầm Agent vào application dependencies

Java Agent là binary được gắn vào JVM bằng tùy chọn startup như javaagent. Nó không phải thư viện thông thường cần đưa vào compile classpath của ứng dụng.

Một deployment điển hình có thể:

- Lưu Agent JAR ở image layer hoặc artifact path được kiểm soát.
- Gắn JAR bằng JAVA_TOOL_OPTIONS hoặc command line.
- Khai báo OTEL_SERVICE_NAME, OTEL_EXPORTER_OTLP_ENDPOINT và Resource attributes qua environment/config.
- Giữ API compile-time cần thiết cho custom instrumentation theo mô hình tương thích.

Không thêm Java Agent JAR vào fat JAR như một dependency runtime thông thường. Không shade hoặc relocate các package OpenTelemetry mà Agent và application code cùng cần tương tác, trừ khi giải pháp có hướng dẫn chính thức cho trường hợp đó.

## 15. Shading, relocation và fat JAR

Một số ứng dụng đóng gói dependency vào uber/fat JAR hoặc dùng Maven Shade/Gradle Shadow. Việc đóng gói có thể làm thay đổi resource files, service loader metadata và class names.

Rủi ro với OpenTelemetry gồm:

- Service provider metadata không được merge đúng.
- Class bị relocate làm instrumentation không tìm thấy API/runtime mong đợi.
- Một bản SDK bị đóng gói trong thư viện nội bộ và bản khác trong ứng dụng.
- Agent instrumentation nhìn thấy class khác với class mà application code compile.
- Native image hoặc application server có classloader policy riêng.

Nếu phải shade một thư viện có dependency OpenTelemetry, cân nhắc giữ API ở dạng shared dependency thay vì relocate, hoặc cô lập toàn bộ integration theo contract đã được kiểm chứng. Kiểm tra service loader resources và classloader behavior trong packaged artifact.

Không kết luận build thành công là runtime tương thích. Chạy ứng dụng đóng gói thực tế với cùng cách khởi động và Agent flags như production.

## 16. Thiết lập compatibility matrix

Trước mỗi đợt nâng cấp, ghi lại các thành phần có liên quan và phiên bản đang được kiểm thử:

| Thành phần | Version cần ghi nhận | Điều cần xác nhận |
|---|---|---|
| Java runtime | JDK distribution/version | Bytecode, module access và agent compatibility |
| Spring Boot | Boot version | Auto-configuration và dependency management |
| OpenTelemetry BOM | SDK/API release line | Artifact alignment |
| Java Agent | Agent distribution version | Instrumentation và extension compatibility |
| Spring starter | Starter version | Provider ownership và auto-configuration |
| Custom instrumentation | Extension/library version | API/SDK compatibility |
| OTLP Collector | Collector distribution/version | OTLP protocol và component support |
| Backend | Version/edition | Signal support, semantic conventions và ingest behavior |

Không cần mọi thành phần có cùng số version. Điều quan trọng là các cặp có contract tương thích đã được xác nhận. Ví dụ Java Agent có version riêng; Collector có release cadence riêng; backend có thể hỗ trợ nhiều OTLP versions.

Giữ matrix cùng release record hoặc deployment metadata để có thể trả lời chính xác ứng dụng nào đang dùng Agent, SDK, Collector và backend version nào.

## 17. Nâng cấp theo từng lớp và có điểm rollback

Một lần nâng cấp có thể thay đổi API, instrumentation behavior, semantic conventions, exporter defaults hoặc Collector components. Nếu thay nhiều lớp cùng lúc, khi telemetry thay đổi sẽ khó xác định nguyên nhân.

Quy trình có thể chia:

1. Cập nhật dependency management/BOM và giải quyết graph.
2. Nâng SDK/API/exporter trong test branch nếu dùng embedded SDK.
3. Nâng Java Agent và custom extensions nếu dùng Agent.
4. Kiểm tra Spring starter/auto-configuration.
5. Nâng Collector sau khi xác nhận OTLP và component compatibility.
6. Kiểm tra backend ingest, query và retention.
7. Rollout canary rồi mở rộng theo service.

Giữ artifact/version cũ và manifest triển khai để rollback. Nếu thay đổi schema hoặc semantic conventions, xác định thời gian cần duy trì khả năng đọc dữ liệu cũ trong dashboard và query.

Không nâng SDK, Agent, starter và Collector cùng lúc nếu chưa có một compatibility test suite bao phủ toàn bộ các tương tác đó.

## 18. Quy trình kiểm tra trước khi nâng cấp

Trước khi merge một dependency update:

- Đọc release notes và migration notes của artifact được nâng.
- Xem breaking changes trong API, configuration và semantic conventions.
- Kiểm tra Java runtime và Spring Boot compatibility.
- So sánh dependency tree trước/sau.
- Xác nhận BOM vẫn quản lý đúng artifact.
- Kiểm tra dependency vulnerability và license policy.
- Xác nhận Java Agent extension tương thích.
- Kiểm tra Collector components được dùng còn tồn tại và có config tương thích.
- Chạy test instrumentation và integration test.

Đối với dependency transitive, xác định thư viện gốc kéo phiên bản mới. Nếu phiên bản mới đến từ một starter update, cần kiểm tra migration guide của starter chứ không chỉ OpenTelemetry BOM.

## 19. Kiểm thử sau nâng cấp

Test suite nên kiểm tra cả cấu trúc telemetry và hành vi runtime:

| Kiểm thử | Kết quả mong đợi |
|---|---|
| Application startup | Không có linkage/class loading error |
| Span instrumentation | Span name, kind, parent và attributes đúng |
| Context propagation | Trace ID đi qua HTTP, executor và messaging |
| Metrics | Instrument type, name, unit và dimensions đúng |
| Logs | Severity, body, Resource và trace context đúng |
| OTLP export | Collector nhận đúng signal |
| Collector pipeline | Processor/exporter hoạt động với config mới |
| Resource identity | service.name, version và environment chính xác |
| Sampling | Trace completeness và retention theo policy |
| Performance | Latency, CPU, memory và payload trong budget |

So sánh telemetry trước/sau bằng cùng một request fixture. Một bản nâng cấp có thể không làm test fail nhưng đổi span names hoặc attributes; dashboard và alert query có thể hỏng âm thầm nếu không có contract assertions.

## 20. Phát hiện lỗi dependency ở compile time và runtime

Các lỗi thường gặp:

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| NoSuchMethodError | Runtime nạp API/library version khác lúc compile | Xem runtime dependency graph và packaged JAR |
| NoClassDefFoundError | Thiếu artifact hoặc bị exclude/shade sai | Kiểm tra runtimeClasspath và service loader |
| ClassCastException với class cùng tên | Classloader nạp hai bản khác nhau | Kiểm tra Agent, app server và shaded JAR |
| Agent không instrument framework | Framework version chưa được agent hỗ trợ hoặc instrumentation bị disable | Kiểm tra Agent release notes và startup logs |
| Hai server spans cho một request | Agent và starter/custom filter cùng instrument | Xác định instrumentation owner |
| Không có telemetry sau startup | SDK provider/exporter không được khởi tạo hoặc bị ghi đè | Kiểm tra provider ownership và exporter config |
| Collector từ chối OTLP | Protocol/component/config không tương thích | Kiểm tra receiver version, protocol và exporter |
| Log mất trace context | Logging bridge hoặc context integration lệch version | Kiểm tra logging instrumentation và SDK |

Khi gặp lỗi runtime, thu thập dependency graph, Java command line, Agent version, application package contents và startup logs. Không giải quyết bằng cách thêm ngẫu nhiên một phiên bản API vào classpath; cách đó có thể che lỗi ban đầu và tạo thêm xung đột.

## 21. Quản lý dependency updates và security fixes

OpenTelemetry components và thư viện transitive có thể nhận bản vá bảo mật, sửa lỗi và cập nhật compatibility. Nhóm dự án nên có lịch rà soát định kỳ và quy trình xử lý advisory.

Chính sách gợi ý:

- Theo dõi security advisories của OpenTelemetry, Java runtime, Spring Boot và các exporter/instrumentation libraries.
- Ưu tiên bản vá bảo mật theo mức độ ảnh hưởng và exposure.
- Tự động tạo pull request dependency updates nhưng yêu cầu CI kiểm tra.
- Pin version của Agent và image/container artifact.
- Dùng checksum/digest cho binary tải ngoài Maven/Gradle.
- Lưu SBOM hoặc dependency inventory cho release.
- Ghi nhận exception nếu tạm thời phải giữ dependency có vulnerability.

Không tự động merge mọi bản cập nhật chỉ vì dependency bot tạo pull request. Một update có thể thay đổi instrumentation semantics hoặc transitive dependencies; cần kiểm tra graph và telemetry contract.

## 22. Version catalog và central policy cho nhiều service

Trong tổ chức có nhiều Spring Boot services, một platform convention hoặc version catalog chung giúp giảm drift:

- Định nghĩa OpenTelemetry BOM version ở một nơi.
- Định nghĩa Java Agent version riêng.
- Cung cấp dependency aliases và convention plugin.
- Chuẩn hóa Resource attributes và exporter configuration.
- Cung cấp test fixture hoặc shared instrumentation module.
- Công bố compatibility matrix đã kiểm thử.

Các service có thể nâng cấp theo từng wave, nhưng phải ghi rõ service nào đã chuyển sang release line mới và service nào còn ở version cũ. Không ép toàn bộ service nâng cấp cùng thời điểm nếu có khác biệt về JDK, Spring Boot hoặc runtime.

Shared instrumentation library cần có versioning và changelog riêng. Nếu library public API thay đổi, kiểm tra binary compatibility của ứng dụng tiêu thụ và cập nhật test fixtures tương ứng.

## 23. Dependency governance checklist

1. Xác định mô hình Java Agent hay embedded SDK và provider owner.
2. Dùng OpenTelemetry BOM cho API/SDK/exporter/testing artifacts thuộc BOM.
3. Pin Java Agent và extension version riêng.
4. Quản lý Spring Boot BOM và OpenTelemetry BOM có chủ đích.
5. Kiểm tra runtime dependency graph, không chỉ khai báo trực tiếp.
6. Phát hiện duplicate API/SDK và instrumentation trùng.
7. Chỉ exclude transitive dependencies khi hiểu tác động runtime.
8. Kiểm tra shading, service loader và classloader khi đóng gói fat JAR.
9. Lưu compatibility matrix cho JDK, Spring Boot, Agent, SDK, Collector và backend.
10. Đọc release notes, migration notes và security advisories trước khi nâng cấp.
11. Chạy unit, component, propagation, OTLP và Collector integration tests.
12. Canary rollout, quan sát telemetry contract và giữ điểm rollback.

Với **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, dependency governance cần xác định một nguồn chính quản lý SDK và instrumentation, đồng bộ API/SDK/exporter bằng BOM, pin Java Agent độc lập và kiểm tra graph thực tế của từng Spring Boot service. Khi có compatibility matrix, test sau nâng cấp và quy trình rollback, nhóm có thể cập nhật OpenTelemetry có kiểm soát mà không làm mất traces, metrics, logs hoặc tạo xung đột runtime.

# Quản lý dependency và phiên bản starter

Khi tích hợp OpenTelemetry vào ứng dụng Spring Boot, nhóm cần chọn đúng dependency, đồng bộ phiên bản giữa các thành phần OpenTelemetry và xác định thành phần nào chịu trách nhiệm khởi tạo SDK. Một starter có thể giúp cấu hình tự động và instrument các framework được hỗ trợ; API/SDK và exporter bổ sung khả năng tạo telemetry thủ công hoặc điều chỉnh pipeline. Nếu thêm dependency tùy tiện hoặc trộn nhiều release train, ứng dụng có thể gặp lỗi tương thích, classpath xung đột, thiếu instrumentation hoặc tạo span trùng.

Với module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, mục tiêu là đưa traces, metrics và logs có Resource thống nhất vào ứng dụng Java/Spring Boot. Việc quản lý dependency nên bắt đầu từ phiên bản Spring Boot và JDK thực tế, chọn một phiên bản OpenTelemetry Spring Boot starter tương thích, dùng BOM để quản lý các artifact cùng hệ sinh thái và kiểm tra runtime classpath trước khi triển khai.

## Phân biệt Spring Boot starter, API, SDK và exporter

Các dependency OpenTelemetry có vai trò khác nhau:

| Thành phần | Vai trò | Khi nào cần |
| --- | --- | --- |
| `opentelemetry-spring-boot-starter` | Tích hợp cấu hình SDK và instrumentation phù hợp với Spring Boot theo phiên bản starter. | Khi muốn dùng cơ chế tích hợp Spring Boot được đóng gói sẵn. |
| `opentelemetry-api` | API để mã ứng dụng tạo tracer, meter, logger và thao tác context. | Khi cần manual instrumentation hoặc gọi API OpenTelemetry trong mã nghiệp vụ. |
| `opentelemetry-sdk` | Triển khai API, quản lý provider, sampler, processor, reader và Resource. | Khi ứng dụng tự quản lý SDK hoặc cần cấu hình SDK tùy chỉnh. Starter có thể đã cung cấp phần này qua dependency bắc cầu. |
| OTLP exporter | Gửi traces, metrics hoặc logs tới OpenTelemetry Collector/backend tương thích. | Khi ứng dụng tự cấu hình exporter hoặc dependency tích hợp yêu cầu exporter riêng. |
| Instrumentation libraries | Tự động instrument một framework hoặc thư viện cụ thể. | Khi không dùng Java agent và cần bổ sung instrumentation qua dependency trong ứng dụng. |

Không phải ứng dụng nào cũng cần khai báo trực tiếp tất cả thành phần trên. Starter thường quản lý cấu hình và dependency nền cần thiết. Trước khi thêm `opentelemetry-sdk` hoặc exporter thủ công, hãy kiểm tra dependency tree của starter đã chọn và tài liệu cấu hình của đúng release. Thêm nhiều provider hoặc exporter không cần thiết có thể tạo pipeline song song, gửi dữ liệu trùng hoặc làm khó việc quản lý vòng đời.

## Chọn cơ chế tích hợp trước khi thêm dependency

Có hai hướng phổ biến để tích hợp auto-instrumentation:

1. **OpenTelemetry Java Agent:** nạp agent vào JVM bằng `-javaagent`; agent instrument framework và thư viện được hỗ trợ mà không cần đưa instrumentation dependency vào ứng dụng.
2. **OpenTelemetry Spring Boot starter:** khai báo starter trong ứng dụng; starter tích hợp cấu hình OpenTelemetry với Spring Boot và cung cấp instrumentation theo phạm vi hỗ trợ của release.

Hai hướng có thể cùng xuất hiện trong một tiến trình, nhưng nếu cả hai cùng instrument một ranh giới HTTP/JDBC/messaging thì trace có thể có span trùng. Chọn một cơ chế sở hữu auto-instrumentation cho từng ranh giới; chỉ kết hợp khi đã xác định rõ thành phần nào tạo span nào và đã kiểm thử không có duplicate.

Nếu dự án đã dùng Java Agent ở môi trường triển khai, không thêm starter chỉ vì muốn có một vài span nghiệp vụ. Có thể dùng API phù hợp cho manual instrumentation hoặc để agent cung cấp API theo cách được tài liệu agent hỗ trợ. Nếu nhóm muốn quản lý tích hợp từ dependency của ứng dụng, starter là một lựa chọn; cần kiểm tra ma trận tương thích và cách cấu hình của release đã chọn.

## Dùng BOM để đồng bộ phiên bản

OpenTelemetry gồm nhiều artifact được phát hành theo các release train. Nếu tự đặt version cho từng artifact, rất dễ tạo tổ hợp không tương thích giữa API, SDK, exporter, instrumentation và starter. Maven BOM hoặc Gradle platform cho phép khai báo phiên bản tập trung và bỏ version khỏi từng dependency.

Với Spring Boot starter, cần chú ý ít nhất hai nhóm phiên bản:

- **OpenTelemetry Instrumentation BOM:** quản lý starter và các instrumentation artifact thuộc cùng release train.
- **OpenTelemetry core BOM:** quản lý API, SDK và các artifact core khi ứng dụng khai báo trực tiếp.

Không suy ra version starter từ version Spring Boot. Đây là hai dự án có lịch phát hành và ma trận tương thích riêng. Chọn cặp version theo tài liệu của release, JDK và Spring Boot đang sử dụng; pin version cụ thể trong build để môi trường local, CI và production dùng cùng dependency graph.

## Cấu hình Maven

Ví dụ dưới đây minh họa cách khai báo BOM và starter. Thay các giá trị `REPLACE_WITH_TESTED_VERSION` bằng các phiên bản đã kiểm tra theo tài liệu release và ma trận hỗ trợ của dự án:

```xml
<properties>
    <otel.instrumentation.version>REPLACE_WITH_TESTED_VERSION</otel.instrumentation.version>
    <otel.core.version>REPLACE_WITH_COMPATIBLE_CORE_VERSION</otel.core.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry.instrumentation</groupId>
            <artifactId>opentelemetry-instrumentation-bom</artifactId>
            <version>${otel.instrumentation.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>${otel.core.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.opentelemetry.instrumentation</groupId>
        <artifactId>opentelemetry-spring-boot-starter</artifactId>
    </dependency>

    <!-- Chỉ cần API trực tiếp nếu mã ứng dụng tự tạo span/metric/log. -->
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-api</artifactId>
    </dependency>
</dependencies>
```

Ví dụ tách property cho instrumentation và core để thể hiện hai release train. Khi chọn phiên bản thật, xác minh hai BOM tương thích theo tài liệu của instrumentation release; nếu BOM instrumentation đã quản lý phiên bản core phù hợp, tránh ghi đè bằng một core BOM khác không tương thích. Thứ tự import BOM trong Maven có thể ảnh hưởng dependency management khi nhiều BOM quản lý cùng artifact; hãy kiểm tra effective POM và dependency tree thay vì dựa vào giả định.

Spring Boot BOM tiếp tục quản lý các dependency thuộc Spring Boot. Không thay thế BOM Spring Boot bằng BOM OpenTelemetry hoặc ngược lại. Mỗi BOM quản lý hệ sinh thái riêng; mục tiêu là tránh ép một BOM quản lý artifact ngoài phạm vi của nó.

## Cấu hình Gradle

Với Gradle, dùng `platform` để nhập BOM và khai báo starter không có version riêng:

```kotlin
val otelInstrumentationVersion = "REPLACE_WITH_TESTED_VERSION"
val otelCoreVersion = "REPLACE_WITH_COMPATIBLE_CORE_VERSION"

dependencies {
    implementation(platform(
        "io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom:$otelInstrumentationVersion"
    ))
    implementation(platform(
        "io.opentelemetry:opentelemetry-bom:$otelCoreVersion"
    ))

    implementation("io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter")

    // Chỉ thêm nếu mã ứng dụng cần gọi OpenTelemetry API trực tiếp.
    implementation("io.opentelemetry:opentelemetry-api")
}
```

Nếu dùng Spring Dependency Management plugin hoặc Spring Boot plugin, vẫn có thể dùng platform BOM cho OpenTelemetry. Hãy xem dependency insight để biết Gradle chọn version nào khi nhiều platform hoặc constraint cùng quản lý một module. Không thêm version trực tiếp vào từng artifact chỉ để che một xung đột chưa được hiểu rõ.

## Khi nào cần khai báo SDK và exporter trực tiếp?

Nếu starter đã tự cấu hình SDK và exporter theo tài liệu của release, thường không cần tạo một `SdkTracerProvider`, `SdkMeterProvider`, `SdkLoggerProvider` thứ hai. Khai báo trực tiếp API là đủ khi chỉ cần tạo span hoặc metric qua facade mà starter đã cấu hình.

Khai báo SDK/exporter trực tiếp khi có yêu cầu cụ thể, ví dụ:

- Tự xây dựng một provider riêng theo kiến trúc ứng dụng.
- Cần exporter hoặc processor chưa được starter tự cấu hình.
- Cần custom sampler, span processor, metric reader, log processor hoặc View.
- Cần đăng ký Resource hoặc instrumentation scope theo logic đặc thù.

Khi tự quản lý SDK, xác định rõ ai sở hữu provider và vòng đời đóng. Không để starter và mã cấu hình thủ công cùng tạo provider toàn cục mà không có thiết kế rõ ràng. Nếu cần mở rộng SDK do starter khởi tạo, ưu tiên cơ chế customizer hoặc extension point được tài liệu starter của đúng phiên bản công bố.

## Chọn starter theo JDK và Spring Boot

Không chọn starter chỉ dựa trên việc dependency có thể tải về từ Maven Central. Cần đối chiếu:

| Yếu tố | Việc cần xác minh |
| --- | --- |
| JDK | Phiên bản Java tối thiểu và runtime được hỗ trợ bởi release instrumentation. |
| Spring Boot | Dải phiên bản Spring Boot được starter/instrumentation release hỗ trợ. |
| Spring Framework | Phiên bản framework bắc cầu được quản lý bởi Spring Boot BOM và các module web thực tế. |
| Servlet/reactive runtime | Tomcat, Jetty, Undertow, Netty hoặc runtime khác có instrumentation tương ứng không. |
| Logging framework | Logback, Log4j hoặc bridge/appender có version và API tương thích không. |
| Build/runtime packaging | Maven/Gradle, executable JAR, WAR/EAR, class loader hoặc native image có nằm trong phạm vi hỗ trợ không. |

Spring Boot starter version không nhất thiết bằng Spring Boot version. Cũng không thể kết luận một ứng dụng Spring Boot được hỗ trợ đầy đủ nếu chỉ kiểm tra starter: HTTP server, HTTP client, JDBC driver, messaging client và logging bridge có thể có ma trận hỗ trợ riêng.

## Kiểm tra dependency graph sau khi thêm starter

Sau khi khai báo dependency, kiểm tra phiên bản được chọn thực sự trong runtime classpath. Với Maven:

```bash
mvn dependency:tree -Dincludes=io.opentelemetry
mvn dependency:tree -Dincludes=io.opentelemetry.instrumentation
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

Tìm các dấu hiệu:

- Có nhiều phiên bản `opentelemetry-api`, `opentelemetry-sdk` hoặc exporter cùng lúc.
- Starter và instrumentation module không cùng release train dự kiến.
- Một dependency bắc cầu kéo vào phiên bản core khác với BOM.
- Có cả starter và agent instrumentation cho cùng thư viện mà không có chủ đích.
- Có nhiều logging bridge/appender cùng chuyển một event sang OpenTelemetry.

Với Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency opentelemetry-api \
  --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency opentelemetry-spring-boot-starter \
  --configuration runtimeClasspath
```

`dependencyInsight` cho biết module nào yêu cầu version được chọn và rule nào quyết định kết quả. Nếu có conflict, sửa ở BOM, constraint hoặc dependency declaration có chủ đích; tránh dùng resolution force toàn cục trước khi hiểu nguồn xung đột.

## Tránh dependency trùng và nhiều SDK cùng sở hữu

Một số tổ hợp dễ gây vấn đề:

| Tổ hợp | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Java Agent + Spring Boot starter cùng auto-instrument HTTP/JDBC | Span trùng hoặc instrumentation chạy hai lần. | Chọn một cơ chế cho ranh giới đó hoặc disable phần trùng theo cấu hình được hỗ trợ. |
| Starter + `opentelemetry-sdk` khai báo thủ công không cần thiết | Hai đường khởi tạo SDK hoặc dependency version lệch. | Dùng provider starter quản lý; chỉ thêm SDK trực tiếp khi có nhu cầu custom rõ ràng. |
| Nhiều OTLP exporter version khác nhau | Lỗi `NoSuchMethodError`, `ClassNotFoundException` hoặc hành vi không nhất quán. | Dùng BOM tương thích và kiểm tra runtime graph. |
| Nhiều Logback appender/bridge xuất cùng event | Log record bị duplicate. | Chọn một đường chuyển đổi và một pipeline export cho mỗi nguồn log. |
| API từ một release, instrumentation từ release khác | API không tương thích hoặc thiếu method/class. | Căn chỉnh release train và chạy smoke test sau khi nâng cấp. |

Không loại bỏ dependency chỉ vì tên có chữ OpenTelemetry. Một số thư viện là API cần thiết cho mã ứng dụng; một số là SDK hoặc exporter; một số là instrumentation. Hãy xác định vai trò và ai sở hữu provider trước khi loại bỏ.

## Cấu hình exporter sau khi dependency đã đúng

Dependency chỉ cung cấp khả năng; endpoint, protocol và Resource vẫn cần được cấu hình. Với cấu hình dùng biến môi trường, ví dụ:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Tên biến và cách starter tiếp nhận cấu hình cần được kiểm tra theo đúng release. Không trộn cấu hình của Java Agent với cấu hình starter nếu tiến trình chỉ dùng một cơ chế. Với container, `otel-collector` phải là hostname có thể phân giải từ network của ứng dụng; `localhost` bên trong container chỉ trỏ tới chính container đó.

Khi ứng dụng tự cấu hình SDK, hãy xác minh exporter dependency tương ứng đã có trong runtime classpath. Nếu starter tự cấu hình exporter, kiểm tra tài liệu xem exporter nào được hỗ trợ và có cần khai báo artifact riêng không.

## Kiểm thử sau khi thay đổi dependency

Sau khi cập nhật BOM/starter, chạy các bước kiểm tra phù hợp trong CI hoặc staging:

1. Build ứng dụng để phát hiện lỗi compile và dependency resolution.
2. Khởi động Spring Boot với cấu hình telemetry của môi trường thử nghiệm.
3. Gửi request HTTP đại diện qua controller được hỗ trợ.
4. Gọi một dependency thực tế như HTTP client hoặc JDBC để kiểm tra instrumentation tương ứng.
5. Xác minh Collector nhận traces; nếu cấu hình metrics/logs, xác minh từng pipeline tương ứng.
6. Kiểm tra Resource (`service.name`, `service.namespace`, `service.version`) và context propagation.
7. Kiểm tra span trùng, log trùng, exporter error và shutdown.
8. Lưu lại phiên bản JDK, Spring Boot, starter, BOM và runtime dependency graph đã xác minh.

Không coi build thành công là bằng chứng instrumentation hoạt động. Một dependency có thể compile được nhưng instrumentation không nhận diện runtime module hoặc bị tắt bằng cấu hình. Smoke test phải đi qua đúng thư viện mà nhóm muốn instrument.

## Quản lý nâng cấp phiên bản

Khi nâng Spring Boot, JDK hoặc OpenTelemetry starter, kiểm tra lại cả dependency graph và hành vi telemetry. Các bước nên thực hiện:

- Đọc release notes của starter/instrumentation BOM và core BOM đích.
- Kiểm tra dải JDK và Spring Boot được hỗ trợ.
- Kiểm tra các instrumentation module ứng dụng đang dùng.
- Chạy dependency convergence hoặc kiểm tra dependency tree trong CI.
- Chạy smoke test trên staging và so sánh span/attributes trước-sau.
- Kiểm tra exporter, sampling, propagation và logging bridge.
- Pin phiên bản đã kiểm chứng thay vì dùng version động như `latest` hoặc range không kiểm soát.

Không nâng riêng một instrumentation artifact lên phiên bản mới hơn chỉ để lấy một bản sửa lỗi nếu nó kéo theo core API khác release train. Hãy kiểm tra BOM và hướng dẫn tương thích của release đó; nếu cần override, ghi nhận lý do và có kiểm thử xác nhận.

## Checklist dependency cho Spring Boot

- Xác định JDK và Spring Boot version đang chạy.
- Chọn một hướng auto-instrumentation chính: Java Agent hoặc Spring Boot starter.
- Đối chiếu ma trận hỗ trợ của starter/instrumentation release với JDK, Spring Boot và runtime modules.
- Dùng BOM để quản lý starter, instrumentation và core artifacts.
- Chỉ khai báo API/SDK/exporter trực tiếp khi mã ứng dụng hoặc cấu hình tùy chỉnh cần chúng.
- Không tạo SDK/provider thứ hai nếu starter đã sở hữu vòng đời SDK.
- Kiểm tra Maven effective POM/dependency tree hoặc Gradle runtimeClasspath/dependencyInsight.
- Xử lý version conflict ở BOM/constraint có chủ đích; không force version tùy tiện.
- Kiểm tra duplicate instrumentation và duplicate logging bridge.
- Chạy smoke test với HTTP, database/messaging và Collector trước khi triển khai.
- Pin phiên bản đã xác minh và lưu dependency graph làm cơ sở nâng cấp.

Quản lý dependency và phiên bản starter đúng cách giúp Spring Boot có một bộ OpenTelemetry nhất quán, dễ nâng cấp và dễ chẩn đoán. Hãy tách rõ vai trò của starter, API, SDK, exporter và instrumentation; chọn phiên bản theo JDK/Spring Boot cùng ma trận hỗ trợ; dùng BOM để đồng bộ; rồi xác minh runtime classpath và telemetry đầu cuối. Nhờ đó, ứng dụng có thể thu thập traces, metrics và logs mà không tạo provider hoặc instrumentation trùng lặp ngoài ý muốn.

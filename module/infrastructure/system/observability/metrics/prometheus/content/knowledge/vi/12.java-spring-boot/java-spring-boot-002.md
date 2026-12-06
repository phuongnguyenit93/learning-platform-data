# Chọn registry tương thích với phiên bản Spring Boot và quản lý phụ thuộc bằng BOM

## 1. Bài toán: cùng là Prometheus registry, nhưng phiên bản quyết định cách chạy

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, ứng dụng Java/Spring Boot là một nguồn cung cấp metrics dạng chuỗi thời gian. Prometheus sẽ scrape endpoint của từng instance, ghi dữ liệu vào TSDB để truy vấn PromQL, đánh giá recording/alerting rules và hiển thị trong Grafana. Phần tích hợp ở phía ứng dụng thường thông qua **Micrometer**, nền tảng instrumentation mà Spring Boot hỗ trợ.

Vấn đề thực tế: một ứng dụng nâng từ Spring Boot cũ lên mới, hoặc thêm registry vào một dự án đã có phụ thuộc Micrometer. Nếu chỉ tìm phiên bản mới nhất của từng thư viện rồi ghép chúng, có thể gặp `NoClassDefFoundError`, `NoSuchMethodError`, xung đột các loại Prometheus client, endpoint `/actuator/prometheus` không được tạo, hoặc dữ liệu scrape thay đổi tên/định dạng sau nâng cấp.

**Nguyên tắc xuyên suốt:** chọn **một phiên bản Spring Boot làm điểm xuất phát**, dùng BOM của chính Spring Boot quản lý phiên bản Micrometer và các phụ thuộc liên quan, sau đó chọn đúng artifact registry cho thế hệ Prometheus client mà BOM đó hỗ trợ. Chỉ ghi đè phiên bản khi có lý do kỹ thuật và đã kiểm tra tương thích bằng dependency tree cùng thử nghiệm endpoint thực tế.

Sau bài này, người học có thể:

1. Phân biệt `micrometer-core`, `micrometer-registry-prometheus` và `micrometer-registry-prometheus-simpleclient`.
2. Xác định registry phù hợp khi dùng các dòng Spring Boot 2.x, 3.0–3.2, 3.3+ và 4.x.
3. Cấu hình dependency management qua Maven parent/BOM hoặc Gradle platform/plugin.
4. Kích hoạt endpoint Spring Boot Actuator để Prometheus scrape và xác minh phiên bản thư viện thực sự được resolve.
5. Khoanh vùng lỗi phát sinh do lệch BOM, kéo hai thế hệ Prometheus client, hoặc thay đổi sau nâng cấp.

## 2. Hiểu ba lớp: instrumentation, registry và scrape

```mermaid
flowchart LR
    A[Code Spring Boot<br/>Micrometer MeterRegistry API] --> M[Micrometer meters / instrumentation]
    M --> R[PrometheusMeterRegistry<br/>adapter tương thích]
    R --> P[Prometheus Java client<br/>1.x hoặc legacy 0.x]
    P --> E[Actuator /actuator/prometheus]
    S[Prometheus server] -->|HTTP GET theo scrape_interval| E
    S --> TS[Prometheus TSDB]
    TS --> Q[PromQL, rules và Grafana]
```

| Thành phần | Vai trò | Cần khai báo riêng? |
| --- | --- | --- |
| `micrometer-core` | API và loại meter như `Counter`, `Gauge`, `Timer`; ứng dụng instrument thông qua `MeterRegistry` | Thường đã có thông qua Spring Boot Actuator/starter, tránh tự chọn bản riêng |
| `spring-boot-starter-actuator` | Khả năng vận hành Actuator, auto-configuration liên quan endpoint | **Có** nếu muốn dùng endpoint Actuator theo cách chuẩn |
| `micrometer-registry-prometheus` | Adapter từ Micrometer sang Prometheus; ở Micrometer hiện đại dùng Prometheus Java Client **1.x** | **Có**, phụ thuộc runtime cho Prometheus registry |
| `micrometer-registry-prometheus-simpleclient` | Adapter cho Prometheus Java Client **0.x** cũ | Chỉ dùng cho nhu cầu legacy có kiểm chứng; không chọn mặc định cho dự án mới |
| Spring Boot BOM `spring-boot-dependencies` | Quản lý tập phiên bản Spring, Micrometer và thư viện liên quan đã được Spring Boot kiểm thử | Dùng thông qua parent, import BOM hoặc Gradle dependency management |
| Prometheus server | Định kỳ gọi endpoint, ghi metric vào TSDB và cung cấp PromQL | Thành phần riêng, không phải JAR registry nằm trong ứng dụng |

Điểm dễ nhầm: **thêm `micrometer-core` không đồng nghĩa có endpoint Prometheus**, và **có endpoint `/actuator/health` không bảo đảm `/actuator/prometheus` đã sẵn sàng**. Registry tạo định dạng xuất metrics, còn Actuator cung cấp đường HTTP và cơ chế bảo vệ endpoint. Prometheus server nằm ngoài tiến trình ứng dụng.

## 3. Chọn registry theo dòng Spring Boot

Sự tương thích phụ thuộc vào **phiên bản Micrometer do BOM Spring Boot quản lý**, không chỉ vào số phiên bản của Spring Boot.

| Dòng dự án | Hướng chọn registry | Lý do / cảnh báo |
| --- | --- | --- |
| Spring Boot **2.x** | Theo registry `micrometer-registry-prometheus` thuộc BOM của phiên bản Boot đang dùng | Đây là thế hệ Micrometer cũ, không tự nâng Micrometer lên phiên bản mới hơn một cách độc lập |
| Spring Boot **3.0–3.2** | `micrometer-registry-prometheus` theo BOM; kiến trúc client vẫn thuộc thế hệ trước khi chuyển đổi 1.x | Không mặc định đổi sang artifact `-simpleclient` của dòng Micrometer mới khi BOM không quản lý nó |
| Spring Boot **3.3–3.4** | Ưu tiên `micrometer-registry-prometheus` dùng Prometheus Java Client **1.x** | Spring Boot 3.3 đưa vào hỗ trợ client 1.x; có đường chuyển tiếp legacy nhưng cần đánh giá riêng |
| Spring Boot **3.5+** | `micrometer-registry-prometheus` theo BOM | Ưu tiên đường client mới; không mặc định tin rằng hỗ trợ auto-configuration legacy còn giống Boot 3.3 |
| Spring Boot **4.x** | `micrometer-registry-prometheus` theo BOM Spring Boot 4.x, cùng Actuator và thành phần metrics tương ứng | Spring Boot 4 có cấu trúc module/starter thay đổi; phải dùng đúng tài liệu dòng 4.x và kiểm tra classpath |

**Lưu ý quan trọng:** `micrometer-registry-prometheus` có **cùng tên artifact** trong các dòng Micrometer khác nhau, nhưng phần triển khai client bên dưới đã thay đổi. Chỉ nhìn `groupId:artifactId` mà không kiểm tra phiên bản Micrometer có thể dẫn đến kết luận sai.

Spring Boot 3.3 release notes mô tả việc hỗ trợ Prometheus Client 1.x và khuyến nghị chuyển sang `micrometer-registry-prometheus-simpleclient` **nếu bắt buộc giữ** client 0.x ở thời điểm nâng cấp. Hỗ trợ legacy được đánh dấu deprecated và có lộ trình loại bỏ. Đối với Spring Boot 3.5/4.x, không áp dụng nguyên xi hướng dẫn migration của 3.3 mà không xác minh tự động cấu hình thực tế.

### 3.1. Registry “mới” và “legacy” khác nhau thế nào?

| Tiêu chí | Registry mới | Registry legacy |
| --- | --- | --- |
| Maven coordinate | `io.micrometer:micrometer-registry-prometheus` | `io.micrometer:micrometer-registry-prometheus-simpleclient` |
| Prometheus client phía dưới | `io.prometheus:prometheus-metrics-*` (1.x) | `io.prometheus:simpleclient_*` (0.x) |
| API thư viện Prometheus | Ví dụ `io.prometheus.metrics.model.registry.PrometheusRegistry` | Ví dụ `io.prometheus.client.CollectorRegistry` |
| Triển khai mới với Boot hiện đại | **Ưu tiên** | Không nên chọn chỉ vì ví dụ cũ trên internet |
| Khi nâng cấp | Kiểm tra tên metric, định dạng exposition, histogram/exemplar và tích hợp đặc thù | Chỉ duy trì khi có yêu cầu tương thích cụ thể, chính sách migration rõ ràng |

Đừng khai báo cả **hai registry** rồi kỳ vọng Spring Boot tự chọn cái “đúng hơn”. Hai lớp adapter sử dụng các API client khác nhau; sự hiện diện của cả hai có thể dẫn tới auto-configuration không mong muốn, bean trùng hoặc sự khác biệt khó chẩn đoán. Chọn một đường registry được BOM và Spring Boot đang sử dụng hỗ trợ.

## 4. BOM giải quyết điều gì — và không giải quyết điều gì?

**BOM** (*Bill of Materials*) là một POM khai báo các phiên bản được quản lý cho nhiều artifact. Khi dự án sử dụng BOM của Spring Boot, các dependency được BOM quản lý thường không cần chỉ rõ `<version>` trong từng khai báo:

```text
Spring Boot version (được chọn có chủ đích)
  └─ spring-boot-dependencies BOM
      ├─ spring-boot-starter-actuator → phiên bản cùng dòng Boot
      ├─ micrometer-core → phiên bản Micrometer do Boot chọn
      ├─ micrometer-registry-prometheus → phiên bản tương thích
      └─ các phụ thuộc khác mà BOM quản lý
```

Hai lợi ích rõ ràng:

- **Tính nhất quán:** các module Spring và thư viện quan sát có bộ phiên bản được kiểm thử cùng nhau; giảm nguy cơ lệch API ở runtime.
- **Nâng cấp có kiểm soát:** thay phiên bản Spring Boot/BOM theo một thay đổi có chủ đích; phần lớn phiên bản dependency quản lý theo đó.

Ba giới hạn cần hiểu:

1. BOM **chỉ quản lý phiên bản**, không tự kéo mọi dependency vào ứng dụng. Bạn vẫn phải khai báo Actuator và registry cần dùng.
2. BOM không bảo đảm mọi thư viện tùy ý đều tương thích, đặc biệt khi thêm dependencies **ngoài** danh sách hoặc trực tiếp override phiên bản.
3. BOM Maven độc lập không tự quản lý Maven plugin theo cách giống `spring-boot-starter-parent`; Gradle cũng cần cơ chế tiêu thụ BOM thích hợp để áp các ràng buộc.

### 4.1. Parent POM và BOM import

| Cách quản lý Maven | Ưu điểm | Điều cần nhớ |
| --- | --- | --- |
| Kế thừa `spring-boot-starter-parent` | Quản lý dependency và nhiều cấu hình plugin/build convention của Boot | Maven chỉ có một `parent`; không dùng được trực tiếp nếu dự án bắt buộc kế thừa corporate parent khác |
| Import `spring-boot-dependencies` trong `dependencyManagement` | Giữ được corporate parent | Chỉ quản lý dependency; cấu hình plugin, tài nguyên build và một số mặc định của parent phải quản lý riêng |
| Import trực tiếp `micrometer-bom` | Phù hợp ứng dụng không dựa vào Spring Boot BOM | Trong Spring Boot thông thường dễ tạo hai nguồn phiên bản; chỉ dùng khi có chủ đích và biết thứ tự ưu tiên BOM |

Với Spring Boot đã là framework chính, cách dễ quản trị nhất là **chỉ có một nguồn quản lý phiên bản Micrometer: Spring Boot BOM**. Không tùy tiện import thêm BOM Micrometer mới hơn hoặc đặt `micrometer.version` để sửa nhanh một lỗi mà chưa kiểm chứng.

## 5. Maven — cấu hình chuẩn bằng Spring Boot parent

Ví dụ ứng dụng web với **Spring Boot 3.5.16**, Java 17. Đây là **phiên bản ví dụ được chọn cố định** để minh họa cú pháp; khi áp dụng phải kiểm tra phiên bản đang hỗ trợ, JDK và yêu cầu dự án. Phần quan trọng nhất là **không khai báo phiên bản riêng cho registry**.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.16</version>
    <relativePath/>
  </parent>

  <groupId>example</groupId>
  <artifactId>checkout-service</artifactId>
  <version>0.0.1-SNAPSHOT</version>

  <properties>
    <java.version>17</java.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
      <groupId>io.micrometer</groupId>
      <artifactId>micrometer-registry-prometheus</artifactId>
      <scope>runtime</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
```

**Tại sao dùng `runtime` cho registry?** Trong trường hợp ứng dụng chỉ cần inject API `MeterRegistry`, code nghiệp vụ không cần phụ thuộc trực tiếp vào lớp `PrometheusMeterRegistry`. Spring Boot sẽ tìm registry trên runtime classpath và tự cấu hình. Nếu code của bạn trực tiếp dùng lớp registry cụ thể, phải điều chỉnh scope để compile được; tốt hơn nên phụ thuộc vào API Micrometer chung và để framework chọn adapter.

### 5.1. Xác minh phiên bản Maven thực sự resolve

Tại thư mục dự án chạy:

```bash
./mvnw dependency:tree -Dincludes=io.micrometer:*
```

```bash
./mvnw dependency:tree -Dincludes=io.prometheus:*
```

Nếu không có Maven Wrapper, dùng `mvn` tương ứng. Trên hệ Windows có thể dùng `mvnw.cmd`. Các lệnh cho biết phiên bản `micrometer-core`, registry và các JAR `io.prometheus` thực sự nằm trên dependency graph. Đối chiếu với **Managed Dependency Coordinates** của bản Spring Boot và xác minh một client chủ đạo.

Maven cũng hỗ trợ:

```bash
./mvnw help:effective-pom
```

Effective POM cho thấy các dependencyManagement và cấu hình được kế thừa sau khi Maven ghép parent, profile và import. Đây là công cụ quan trọng nếu dự án có nhiều cấp parent.

## 6. Maven — dự án có corporate parent: import BOM đúng cách

Giả sử một tổ chức bắt buộc dùng parent công ty. Có thể giữ parent đó và import `spring-boot-dependencies` trong `dependencyManagement`:

```xml
<properties>
  <!-- Một nguồn xác định dòng Boot cho toàn module -->
  <spring-boot.version>3.5.16</spring-boot.version>
</properties>

<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-dependencies</artifactId>
      <version>${spring-boot.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>

<build>
  <plugins>
    <plugin>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-maven-plugin</artifactId>
      <version>${spring-boot.version}</version>
    </plugin>
  </plugins>
</build>
```

Đây là **đoạn POM cần đặt vào dự án có corporate parent và các phần POM khác**, không phải POM độc lập đầy đủ. Nếu ứng dụng cần HTTP server mà corporate parent không kéo sẵn, phải khai báo starter web phù hợp. Khi không dùng Boot parent, cấu hình packaging/plugin có thể cần bổ sung; BOM chỉ quản lý dependencies. Nếu corporate parent cũng import BOM của nền tảng khác, phải kiểm tra **phiên bản được Maven chọn sau khi hợp nhất**, tránh giả định import sau luôn thắng.

**Lỗi hay gặp:** thêm `<version>1.x.y</version>` vào `micrometer-registry-prometheus`, trong khi `micrometer-core` vẫn do BOM Boot quản lý bản khác. Việc chạy `dependency:tree` và đối chiếu bảng compatibility phải diễn ra **trước** khi sửa triệu chứng bằng một override nữa.

## 7. Gradle — hai cách dùng BOM

Spring Boot Gradle plugin có thể làm việc với **Gradle native BOM support** hoặc plugin `io.spring.dependency-management`. Chọn một cách phù hợp với convention của dự án và tránh trộn các nền tảng ràng buộc phiên bản không cần thiết.

### 7.1. Cách A: Gradle native `platform()`

Ví dụ `build.gradle` theo cú pháp Groovy (Spring Boot 3.5.16):

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.16'
}

repositories {
    mavenCentral()
}

dependencies {
    // BOM có cùng phiên bản với Spring Boot Gradle plugin
    implementation platform(
        org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES
    )

    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

`platform()` chỉ tác động đến những configuration nhận dependency platform đó theo cơ chế Gradle. Với dự án có `testImplementation` hoặc custom configurations, cần kiểm tra rằng các dependency trong scope đó cũng được quản lý phù hợp. Một cách minh bạch là import BOM vào những configuration cần thiết; `java-platform` và convention plugin có thể giúp chuẩn hóa dự án nhiều module.

### 7.2. Cách B: plugin Spring Dependency Management

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.16'
    id 'io.spring.dependency-management' version '1.1.7'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Khi cùng áp dụng Spring Boot Gradle plugin và `io.spring.dependency-management`, plugin Spring Boot tự import BOM `spring-boot-dependencies` tương ứng với version của plugin. Do đó không cần khai báo `platform()` trong ví dụ cách B. Phiên bản `1.1.7` của dependency-management plugin là một giá trị minh họa; cần chọn phiên bản tương thích Gradle/Boot hiện tại. Nếu dự án đã quản lý phiên bản plugin qua `settings.gradle` hoặc convention plugin, đừng khai báo phiên bản lặp ở nhiều nơi.

### 7.3. Kiểm tra dependency graph của Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
```

```bash
./gradlew dependencyInsight \
  --dependency micrometer-registry-prometheus \
  --configuration runtimeClasspath
```

```bash
./gradlew dependencyInsight \
  --dependency micrometer-core \
  --configuration runtimeClasspath
```

Chạy `dependencyInsight` lần nữa cho các artifact `prometheus-metrics-*` hoặc `simpleclient_*` khi cần. Cơ chế resolve dependency của Gradle có thể chọn phiên bản theo ràng buộc và dependency yêu cầu; **việc khai báo BOM không thay thế kiểm tra runtimeClasspath thực tế**. Trong hệ Windows, dùng `gradlew.bat` thay cho `./gradlew`.

**Chú ý Gradle Kotlin DSL:** ví dụ trên dùng Groovy; cú pháp `build.gradle.kts` khác, nhất là dấu ngoặc, chuỗi và cách tham chiếu BOM coordinates. Không dán nguyên Groovy vào file Kotlin DSL.

## 8. Spring Boot 4.x và khi nào cần starter Micrometer riêng

Spring Boot 4 đưa ra một số starter tách chức năng rõ hơn, ví dụ `spring-boot-starter-micrometer-metrics` cho Micrometer Metrics. Điều này **không thay đổi vai trò của Prometheus registry**: muốn Prometheus scrape qua endpoint Actuator, ứng dụng vẫn phải có các thành phần cần thiết để expose endpoint và registry phù hợp trong runtime classpath.

Khi bắt đầu ứng dụng Boot 4, hãy dựa trên tài liệu và BOM **đúng dòng 4.x**; không sao chép toàn bộ dependencies của Boot 3.x rồi chỉ tăng số phiên bản plugin. Nếu ứng dụng đã có `spring-boot-starter-actuator`, hãy kiểm tra dependency tree trước khi thêm starter metrics khác để tránh khai báo dư thừa. Nếu chỉ cần dùng API Micrometer trong một module thư viện không chạy web/Actuator, chọn dependency tối thiểu theo thiết kế thư viện là một bài toán khác.

**Không trộn Boot 3.x và Boot 4.x trong cùng ứng dụng:** starter, auto-configuration và dependency graph cùng cần nâng theo dòng tương thích. Tên artifact có thể giữ nguyên nhưng gói class Java hoặc quy tắc auto-configuration đã thay đổi, nhất là với custom configuration.

## 9. Cấu hình endpoint `/actuator/prometheus`

Sau khi chọn đúng dependencies, ứng dụng Spring Boot vẫn cần expose endpoint qua HTTP. Một ví dụ `application.yml` thông dụng:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  prometheus:
    metrics:
      export:
        enabled: true
```

Các property này minh họa cấu hình Spring Boot có Micrometer integration. Theo thông lệ, endpoint Prometheus không được expose qua web theo mặc định, nên phải thêm `prometheus` vào danh sách exposure. Nếu có cấu hình `management.server.port` riêng hoặc `management.endpoints.web.base-path` đã thay đổi, URL thực tế cũng thay đổi.

Ví dụ chạy ứng dụng trên port 8080 theo mặc định:

```bash
curl -i http://localhost:8080/actuator/prometheus
```

Kết quả hợp lệ thường là một response text chứa những dòng metric, chẳng hạn:

```text
# HELP jvm_memory_used_bytes The amount of used memory
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{area="heap",id="G1 Eden Space",...} 123456.0
```

Ví dụ trên là **minh họa định dạng**, không phải đầu ra bắt buộc của mọi phiên bản JVM/Micrometer. Dấu `...` không phải label hợp lệ để dùng trong exporter thật. Hãy đọc tên metric và nhãn thực tế ở endpoint, vì chúng có thể khác giữa các bộ instrumentation và sau nâng cấp.

**An toàn vận hành:** chỉ cho phép Prometheus và những đối tượng giám sát được ủy quyền truy cập Actuator; dùng mạng nội bộ, firewall/NetworkPolicy, TLS hoặc chính sách security tương ứng. Việc expose `prometheus` không đồng nghĩa nên expose `env`, `heapdump` hoặc tất cả Actuator endpoints ra Internet.

### 9.1. Cấu hình Prometheus scrape Spring Boot

```yaml
scrape_configs:
  - job_name: checkout-spring
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /actuator/prometheus
    scheme: http
    static_configs:
      - targets:
          - 'checkout-1.internal:8080'
          - 'checkout-2.internal:8080'
        labels:
          service: checkout
          environment: staging
```

Mỗi target nên ánh xạ tới **một instance ứng dụng ổn định**. Đừng đặt load balancer chuyển vòng giữa nhiều Pod trước endpoint Prometheus: counter và histogram riêng của từng instance có thể bị trộn, trong khi metric `up` của địa chỉ chung có thể che giấu một replica lỗi.

### 9.2. Kiểm tra trạng thái scrape bằng PromQL

```promql
up{job="checkout-spring"}
```

```promql
scrape_duration_seconds{job="checkout-spring"}
```

```promql
scrape_samples_scraped{job="checkout-spring"}
```

`up=1` nghĩa là lần scrape gần nhất của target thành công; nó không bảo đảm API nghiệp vụ hoàn toàn khỏe. Nếu metric ứng dụng thiếu dù `up=1`, cần kiểm tra instrumentation, registry, filtering và nhãn truy vấn.

## 10. Kiểm chứng compatibility bằng một quy trình có thể lặp lại

Một kiểm tra “compile thành công” chưa đủ. Nên đi từ build graph đến runtime endpoint:

| Bước | Việc làm | Tiêu chí đạt |
| --- | --- | --- |
| 1 | Chốt Spring Boot version và BOM đang dùng | Cả team biết một nguồn phiên bản chính, không có BOM chồng chéo vô cớ |
| 2 | Xác định registry artifact | Registry mới `micrometer-registry-prometheus` với Boot hiện đại; legacy chỉ khi có yêu cầu rõ |
| 3 | Kiểm tra `dependency:tree`/`dependencyInsight` | `micrometer-core` và registry cùng dòng được BOM quản lý; Prometheus client phù hợp |
| 4 | Start ứng dụng | Không có lỗi `ClassNotFoundException`, `NoSuchMethodError`, bean duplicate hoặc auto-config lỗi |
| 5 | `curl /actuator/prometheus` | HTTP hợp lệ, đúng content-type/exposition, có metric thực tế |
| 6 | Scrape từng instance | `up=1` cho target mong đợi, sample count hợp lý |
| 7 | Kiểm tra dashboard và rules | Tên metric, nhãn và unit không bị thay đổi ngoài dự kiến |
| 8 | Theo dõi sau nâng cấp | Cardinality, samples/s, CPU, heap và ingest error trong vùng chấp nhận |

Nếu có thể, hãy cố định một số kiểm tra tích hợp trong CI hoặc staging: kiểm tra dependency tree, start ứng dụng và gọi endpoint thật. Việc “mock endpoint” chỉ kiểm tra controller giả lập không bắt được lỗi tạo registry hoặc định dạng exposition.

### 10.1. Phát hiện hai thế hệ client cùng xuất hiện

Khi xem dependency tree:

```text
io.micrometer:micrometer-registry-prometheus:...
  └── io.prometheus:prometheus-metrics-...       # thế hệ mới

io.micrometer:micrometer-registry-prometheus-simpleclient:...
  └── io.prometheus:simpleclient_...             # thế hệ cũ
```

Đây là **cây minh họa tên artifact**, không phải đầu ra Maven/Gradle theo một phiên bản cụ thể. Nếu cả hai nhánh xuất hiện, truy nguyên phụ thuộc trực tiếp hoặc transitive đã kéo legacy vào. Không chỉ loại bừa JAR bằng `exclude` rồi hy vọng hết lỗi; cần xác định thư viện nào đang phụ thuộc API client cũ và có cần migrate hoặc thay phiên bản thư viện đó không.

### 10.2. Cảnh báo khi sửa phiên bản bằng override

Ví dụ cấu hình đáng nghi:

```xml
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-core</artifactId>
  <version>1.X.Y</version> <!-- Chọn tùy ý, không theo BOM -->
</dependency>
```

Giả sử registry do BOM Boot quản lý bản khác với `micrometer-core` được override: code có thể compile nhưng lỗi khi auto-config hoặc lần đầu scrape. Thay vì tiếp tục cố định thêm các thư viện transitive, hãy gỡ override và quay lại BOM; nếu bản vá bảo mật buộc override, ghi rõ danh sách phiên bản được kiểm chứng, tác động đến Prometheus client và kế hoạch rollback.

## 11. Những lỗi thường gặp và cách khoanh vùng

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `/actuator/prometheus` trả **404** | Thiếu registry, thiếu Actuator, endpoint chưa expose, base path/management port khác | Xem runtime dependencies, `management.endpoints.web.exposure.include` và URL đang gọi |
| **401/403** | Spring Security hoặc proxy/network policy từ chối | Kiểm tra quyền scrape của Prometheus, cấu hình security và log |
| Endpoint trả 200 nhưng metric trống/thiếu | Instrumentation chưa tạo meter, registry disabled, meter filter hoặc dữ liệu chưa phát sinh | Xem `/actuator/metrics` nếu được expose an toàn, dependency graph và auto-config |
| `ClassNotFoundException` hoặc `NoSuchMethodError` | Lệch Micrometer core/registry/client hoặc thư viện custom dùng API client cũ | Dependency tree + stack trace + BOM version |
| Có cả `simpleclient_*` và `prometheus-metrics-*` | Kéo hai thế hệ Prometheus Java Client | Xác định phụ thuộc kéo mỗi nhánh; chọn một đường hỗ trợ |
| `up=0` dù curl từ laptop thành công | Prometheus không truy cập được target, timeout, TLS/auth hoặc endpoint trả lỗi tại thời điểm scrape | Xem Status → Targets, URL cuối cùng và last error |
| Dashboard trống sau nâng cấp | Tên metric hoặc nhãn/định dạng thay đổi giữa client/instrumentation versions | So sánh exposition trước/sau trên cùng kịch bản và cập nhật PromQL có kiểm soát |
| Cardinality, CPU hoặc TSDB tăng | Thêm nhãn có nhiều giá trị, histogram bucket thay đổi, nhiều target hơn | So sánh series, sample rate và label dimensions trước/sau |

**Không nhầm lỗi registry với lỗi scrape:** nếu ứng dụng không mở được `/actuator/prometheus` do thiếu dependency, cần sửa build/auto-configuration. Nếu endpoint có dữ liệu hợp lệ nhưng Prometheus báo DOWN, cần điều tra kết nối, cấu hình scrape và phản hồi HTTP. Hai loại vấn đề có dấu hiệu giống nhau ở Grafana nhưng nguyên nhân nằm ở hai phía khác nhau.

## 12. Nâng cấp theo từng giai đoạn để giảm rủi ro

### 12.1. Từ Boot 3.2 hoặc cũ hơn lên 3.3+

Spring Boot 3.3 đưa Prometheus Java Client 1.x vào hệ sinh thái mặc định của registry mới. Cần đọc release notes, vì một số tên metric/định dạng đã thay đổi; đối chiếu những biểu thức PromQL có liên quan với dữ liệu trong staging. Nếu từng sử dụng `CollectorRegistry`, `simpleclient_*` hoặc các API client legacy trong custom code, phần code đó cần được đánh giá khi chọn adapter mới.

Đừng chuyển qua `-simpleclient` chỉ để né thay đổi mà không ghi rõ mốc nâng cấp tiếp theo. Đây là một nhánh tương thích cũ có giới hạn hỗ trợ theo phiên bản framework.

### 12.2. Từ Boot 3.x lên 4.x

Kiểm tra trước các yêu cầu JDK, Spring Framework, module/starter, cấu trúc package và thay đổi cấu hình của Boot 4. Giữ cùng dòng version cho Boot plugin, BOM, starters và Micrometer registry. Các ví dụ trên dùng Boot 3.5 làm mốc; khi dùng 4.x cần thay version ở **toàn bộ điểm điều khiển phiên bản** và kiểm tra danh sách dependencies có hiệu lực, không chỉ sửa một dòng plugin rồi chạy.

### 12.3. Quy trình canary và dữ liệu đối chứng

Giữ hai môi trường chạy cùng workload mô phỏng: **control** dùng bộ phiên bản cũ, **candidate** dùng Boot/BOM mới. So sánh:

1. Danh sách metric và nhãn quan trọng tại `/actuator/prometheus`.
2. Các series JVM, HTTP và metric nghiệp vụ (tốc độ, histogram, unit).
3. Số lượng series, `scrape_samples_scraped`, thời lượng scrape và `up`.
4. Kết quả PromQL cho SLI cốt lõi, recording rules, alerting rules và dashboard Grafana.
5. Log ứng dụng và Prometheus về lỗi parse/duplicate/ingest.

Không so sánh giá trị raw counter giữa hai tiến trình như thể chúng có cùng lịch sử khởi động; hãy dùng workload tương đương và quan sát tốc độ, tỷ lệ, bucket hoặc xu hướng phù hợp.

## 13. Bài tập thực hành: chọn đúng registry và BOM

### Đề bài A — ứng dụng Spring Boot 3.5

Một dịch vụ dùng `spring-boot-starter-parent:3.5.16`, có `spring-boot-starter-web` và muốn mở endpoint cho Prometheus. Đồng nghiệp đề xuất:

```xml
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
  <version>1.13.0</version>
</dependency>
```

Hãy trả lời: có nên khai báo `version` của registry không? Cần thêm gì để expose endpoint? Cần kiểm tra điều gì trước khi triển khai?

**Lời giải:** Không nên cố định `1.13.0` khi dự án đã có BOM của Boot 3.5. Bỏ `<version>` để phiên bản do BOM quản lý, thêm `spring-boot-starter-actuator`, cấu hình expose `prometheus` và bảo vệ endpoint. Chạy `dependency:tree`, start ứng dụng, `curl /actuator/prometheus`, sau đó kiểm tra target scrape và số series với Prometheus.

### Đề bài B — corporate parent và Gradle

Team A dùng Maven với corporate parent; team B dùng Gradle. Cả hai cần cùng dòng Spring Boot, nhưng team A import `spring-boot-dependencies` trong `dependencyManagement` còn team B chỉ khai báo Spring Boot Gradle plugin **mà không có cơ chế quản lý BOM**.

Hãy mô tả điều kiện để bỏ phiên bản dependency trong mỗi dự án.

**Lời giải:** Maven phải có BOM import đúng trong `dependencyManagement` hoặc kế thừa parent có quản lý dependency; BOM độc lập không cấu hình plugin thay parent. Gradle cần plugin `io.spring.dependency-management` để Boot plugin tự import BOM tương ứng, hoặc khai báo Gradle `platform(...)` cho configuration phù hợp. Sau đó kiểm tra runtimeClasspath/effective POM vì phiên bản thực tế vẫn có thể bị ràng buộc khác thay đổi.

### Đề bài C — gặp lỗi sau nâng cấp

Ứng dụng Boot mới có `micrometer-registry-prometheus` trên classpath nhưng startup báo `NoClassDefFoundError` liên quan lớp Prometheus client cũ. Một thư viện nội bộ trước đây dùng `CollectorRegistry` và `simpleclient_*`.

**Lời giải:** Dùng dependency tree xác định thư viện nội bộ kéo client 0.x hoặc gọi trực tiếp legacy API; chọn phương án migrate thư viện sang API của client 1.x hoặc giữ bản framework/registry legacy được hỗ trợ trong giai đoạn chuyển tiếp. Không cố sửa bằng cách thêm cả hai registry vào runtime mà không thiết kế rõ auto-config. Kiểm tra lại endpoint và dashboard sau khi hợp nhất phiên bản.

## 14. Checklist triển khai

| Cần xác nhận | Kỳ vọng |
| --- | --- |
| Spring Boot có một version được chọn rõ? | Parent, BOM, plugin cùng dòng, không có phiên bản mâu thuẫn |
| Registry có phải artifact phù hợp? | Boot hiện đại ưu tiên `micrometer-registry-prometheus` |
| Phiên bản Micrometer có được BOM quản lý? | Không hardcode trừ khi có biên bản tương thích |
| Dependency tree sạch? | Không trộn hai thế hệ client vô ý; core và registry nhất quán |
| Có Actuator và exposure? | `/actuator/prometheus` trả exposition hợp lệ |
| Endpoint được bảo vệ? | Chỉ Prometheus và thành phần cần thiết truy cập được |
| Scrape từng instance? | Mỗi target đại diện một tiến trình/nguồn số liệu ổn định |
| Metric và rules đã kiểm chứng? | SLI, counter, histogram, nhãn và PromQL giữ đúng nghĩa |
| Kế hoạch nâng cấp/rollback rõ? | Có baseline, canary và kết quả thử nghiệm runtime |

## 15. Ghi nhớ

**BOM Spring Boot là nguồn quản lý phiên bản chính của Micrometer trong ứng dụng Spring Boot.** Ở dòng hiện đại, dùng `micrometer-registry-prometheus` theo BOM và cung cấp endpoint thông qua Actuator. Artifact `micrometer-registry-prometheus-simpleclient` phục vụ client 0.x legacy trong những bối cảnh tương thích riêng; không thay thế mặc định cho registry mới.

Chọn dependency đúng mới là bước đầu. Một tích hợp đáng tin cậy còn cần xác minh **cây phụ thuộc được resolve → ứng dụng start → endpoint scrape hợp lệ → target `up=1` → dashboard/rules đúng ngữ nghĩa**. Khi thay đổi Spring Boot, Micrometer hay Prometheus client, hãy đối chiếu dữ liệu thật trước và sau thay đổi thay vì chỉ dựa vào build thành công.

### Tham khảo chính thức

- [Spring Boot — Build Systems / Dependency Management](https://docs.spring.io/spring-boot/reference/using/build-systems.html): vai trò của `spring-boot-dependencies` và tập phiên bản được quản lý.
- [Spring Boot — Gradle Plugin / Managing Dependencies](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html): Gradle native BOM và `io.spring.dependency-management`.
- [Spring Boot 3.5 — Metrics / Prometheus](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html): Micrometer registry và endpoint Actuator theo dòng 3.5.
- [Spring Boot 4.0 — Metrics](https://docs.spring.io/spring-boot/4.0/reference/actuator/metrics.html): hướng dẫn cho cấu hình dòng Boot 4.
- [Spring Boot 4.0 — Build Systems](https://docs.spring.io/spring-boot/4.0/reference/using/build-systems.html): starter và thay đổi cấu trúc dependency ở dòng 4.
- [Micrometer — Prometheus implementation](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): client 1.x so với legacy 0.x, BOM và cách scrape.
- [Spring Boot 3.3 Release Notes — Prometheus Client 1.x](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.3-Release-Notes): bối cảnh chuyển đổi client và các lưu ý tương thích.
- [Spring Boot — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html): danh sách phiên bản thực tế theo bản Spring Boot.

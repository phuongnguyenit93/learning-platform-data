# Tương thích Spring Cloud release train với Spring Boot

Một dự án có thể build thành công với `spring-cloud-starter-openfeign` nhưng không thể khởi động vì dùng **Spring Boot 4.2** cùng **Spring Cloud release train chỉ hỗ trợ Boot 4.0/4.1**, hoặc kết hợp Spring Boot 3.5 với phiên bản OpenFeign được xây dựng cho Spring Framework 7. Lỗi `NoSuchMethodError`, `ClassNotFoundException`, `BeanCreationException` hoặc cảnh báo *Spring Cloud Compatibility Verifier* thường phản ánh **tập dependency không tương thích**, chứ không phải sai URL của Feign client.

Trong chương **Spring Cloud OpenFeign** thuộc module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, chúng ta thiết kế HTTP client tích hợp tin cậy từ URI, header, request/response, xác thực, timeout, retry đến kết nối, quan sát và kiểm thử mạng bất thường. Bài này tập trung vào cách chọn **Spring Boot ↔ Spring Cloud release train ↔ Spring Cloud OpenFeign**, quản lý phiên bản bằng BOM, chẩn đoán xung đột dependency và nâng cấp không làm thay đổi hành vi của HTTP client ngoài ý muốn.

> **Nguyên tắc:** Chọn phiên bản Spring Boot trước, xác nhận release train Spring Cloud nào **đã công bố hỗ trợ** Boot đó, rồi để **Spring Cloud BOM** chọn phiên bản OpenFeign starter. Không ghép các phiên bản chỉ vì chúng có số lớn hoặc cùng năm phát hành.

Thông tin về các bản phát hành cụ thể được đối chiếu đến **ngày 11/12/2026** theo thông báo của Spring. Với một đợt nâng cấp mới, luôn kiểm tra [Spring Cloud project](https://spring.io/projects/spring-cloud/), [release notes](https://github.com/spring-cloud/spring-cloud-release/releases) và [danh sách hỗ trợ](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions), vì trạng thái hỗ trợ và service release có thể thay đổi.

## 1. Ba tầng phiên bản: Boot, Cloud release train và OpenFeign

| Lớp | Ví dụ | Vai trò | Quản lý phiên bản |
| --- | --- | --- | --- |
| **Spring Boot** | `4.2.0`, `4.1.3`, `3.5.x` | Nền tảng Spring Framework, auto-configuration, starter và thư viện phụ thuộc | Boot parent/plugin hoặc Boot BOM |
| **Spring Cloud release train** | `2026.0.0` (Paddington), `2025.1.5` (Oakwood) | Nhóm phiên bản Spring Cloud được thử nghiệm và phát hành đồng bộ | Import `spring-cloud-dependencies` BOM |
| **Spring Cloud OpenFeign** | `5.1.x`, `5.0.x`, `4.3.x` | Tích hợp Feign, Spring MVC annotations, encoder/decoder, cấu hình client, load balancer | Dùng `spring-cloud-starter-openfeign` **không chỉ định version** |
| **Feign core và transport** | `feign-core`, `feign-hc5`, `feign-okhttp` | HTTP proxy, encoder/decoder, connection transport | Ưu tiên version do tập dependency được quản lý |

Một **release train** không phải một thư viện đơn lẻ. Nó tập hợp các phiên bản Spring Cloud Commons, LoadBalancer, CircuitBreaker, Config, OpenFeign và các dự án liên quan. Một ứng dụng chỉ sử dụng OpenFeign vẫn phải tôn trọng tương thích giữa **phần Cloud được tải vào classpath**, Spring Boot và Spring Framework.

Tên mã như *Oakwood* hoặc *Paddington* giúp phân biệt train; khi khai báo dependency thực tế ta dùng số BOM. **Không suy đoán** Boot 4.2 tương thích Cloud 2025.1 chỉ vì hai tên đều thuộc thời kỳ 2025–2026.

### BOM khác starter như thế nào?

- **Boot BOM** quản lý nhiều dependency nền tảng Spring Boot và thư viện thông dụng.
- **Cloud BOM** quản lý các artifact Spring Cloud thuộc một release train, gồm OpenFeign và các thành phần cộng tác.
- **OpenFeign starter** là dependency mang chức năng; nó **không phải BOM** và không tự quản lý phiên bản của cả Spring Cloud train.

Import BOM không tự bật Feign. Ngược lại, thêm một starter với phiên bản tự ghi nhưng không đồng bộ Cloud BOM có thể tải các artifact Cloud thuộc các dòng khác nhau.

## 2. Ma trận tương thích đã công bố

Bảng tổng hợp từ [Spring Cloud](https://spring.io/projects/spring-cloud), [Supported Versions](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions) và thông báo GA ngày 20/11/2026:

| Spring Boot | Spring Cloud train | Dòng Spring Cloud OpenFeign | Lưu ý |
| --- | --- | --- | --- |
| **4.2.x** | **2026.0.x — Paddington** | **5.1.x** | `2026.0.0` GA dựa trên Boot `4.2.0` |
| **4.1.x** | **2025.1.x — Oakwood** | **5.0.x** | Hỗ trợ Boot 4.1 từ Cloud `2025.1.2`; `2025.1.5` tiếp tục hỗ trợ |
| **4.0.x** | **2025.1.x — Oakwood** | **5.0.x** | Chọn patch Cloud phù hợp với Boot patch thực tế |
| 3.5.x | 2025.0.x — Northfields | 4.3.x | Dòng cũ; kiểm tra trạng thái support/EOL |
| 3.4.x | 2024.0.x — Moorgate | 4.2.x | Dòng cũ; không tự ghép với Boot 4 |
| 3.2.x/3.3.x | 2023.0.x — Leyton | 4.1.x | Boot 3.3 được hỗ trợ từ Cloud `2023.0.2` |
| 3.0.x/3.1.x | 2022.0.x — Kilburn | 4.0.x | Boot 3.1 được hỗ trợ từ Cloud `2022.0.3` |
| 2.6.x/2.7.x | 2021.0.x — Jubilee | 3.1.x | Dòng lịch sử |

**Hai điều kiện riêng biệt:** *đã từng tương thích* không đồng nghĩa *vẫn còn hỗ trợ bảo mật OSS*. Những release train cũ có thể đã EOL; trang Spring Cloud đánh dấu các train không còn được hỗ trợ. Trước triển khai production cần kiểm tra **ma trận kỹ thuật và lịch support**. Một gói extended/commercial support, nếu có, không tự biến một cặp phiên bản chưa được công bố thành tổ hợp được thử nghiệm.

### Mốc phát hành cuối năm 2026

- **19/11/2026:** Spring Boot `4.2.0` được phát hành.
- **20/11/2026:** Spring Cloud `2026.0.0` (*Paddington*) GA, dựa trên Boot `4.2.0`.
- **20/11/2026:** Spring Cloud `2025.1.5` (*Oakwood*) GA, tương thích Boot `4.0.x` và `4.1.x`.

Ví dụ hai tổ hợp có căn cứ:
**Boot 4.2.0 + Cloud 2026.0.0 + OpenFeign 5.1.x**; hoặc
**Boot 4.1.3 + Cloud 2025.1.5 + OpenFeign 5.0.x**.
Phiên bản cụ thể của OpenFeign trong mỗi trường hợp nên để Cloud BOM resolve, **không tự ghi cố định trong dependency starter**.

Nguồn: [thông báo Paddington 2026.0.0](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/), [thông báo Oakwood 2025.1.5](https://spring.io/blog/2026/11/20/spring-cloud-2025-1-5-has-been-released/).

### Vì sao phải chú ý cả patch của Cloud?

Cùng một train có thể thêm hỗ trợ Boot minor mới trong service release tiếp theo:

- Cloud `2023.0.x` hỗ trợ Boot `3.3.x` từ `2023.0.2`.
- Cloud `2025.1.x` hỗ trợ Boot `4.1.x` từ `2025.1.2`.
- Thay đổi ở Boot `4.0.1` và các bản 4.0 tiếp theo khiến Cloud `2025.1.1` phải bổ sung hỗ trợ. Không coi mọi Cloud `2025.1.0` tự động tương thích với mọi Boot 4.0 patch.

Vì thế “đúng major/minor” chưa đủ: **Cloud service release quá cũ** vẫn có thể lỗi. Khi gặp vấn đề, xác định đúng Boot patch + Cloud patch + phiên bản jar thực tế trên classpath.

## 3. Quy trình chọn phiên bản có thể lặp lại

```mermaid
flowchart TD
    A["Xác định Spring Boot version thật sự"] --> B["Tra ma trận Spring Cloud chính thức"]
    B --> C{"Cloud train hỗ trợ Boot line?"}
    C -->|Không| D["Đổi Boot hoặc Cloud train"]
    C -->|Có| E["Chọn Cloud service release tương thích Boot patch"]
    E --> F["Kiểm tra support/EOL, security"]
    F --> G["Import Cloud BOM và thêm starter"]
    G --> H["Kiểm tra resolved dependency tree"]
    H --> I["Chạy context startup và contract test"]
    I --> J["Kiểm thử timeout/retry/transport và khóa tổ hợp version"]
```

1. **Chốt Spring Boot version** trong Maven parent, Boot BOM hoặc Gradle plugin và xác nhận phiên bản đã resolve.
2. **Tra tài liệu Spring Cloud chính thức**, chọn train phù hợp Boot minor, không chỉ chọn một train mới nhất.
3. **Chọn service release có hỗ trợ** đúng Boot patch và còn trong thời gian được bảo trì.
4. **Import Cloud BOM**, để version của starter, Cloud Commons, OpenFeign và LoadBalancer được quản lý đồng bộ.
5. **Kiểm tra dependency graph** để tìm override ở `spring-cloud-*`, `spring-web`, Jackson, Feign và HTTP transport.
6. **Kiểm tra application context và một HTTP Call thật**; build xanh không chứng minh runtime tương thích.
7. **Khóa version** trong CI, theo dõi release notes, chạy lại integration tests trước khi nâng Boot hoặc Cloud.

Nếu tạo dự án mới, [Spring Initializr](https://start.spring.io/) thường là điểm khởi đầu tốt để chọn Boot/Cloud BOM tương ứng. Dù vậy, sau khi thêm third-party starters và override, phải xem resolved versions thực tế chứ không chỉ tin vào file sinh ban đầu.


## 4. Maven: khai báo Boot, Cloud BOM và OpenFeign starter

Một cấu hình Maven minh họa cho **Spring Boot 4.2.0 + Spring Cloud 2026.0.0**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example.integration</groupId>
    <artifactId>inventory-gateway</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>17</java.version>
        <spring-cloud.version>2026.0.0</spring-cloud.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.cloud</groupId>
                <artifactId>spring-cloud-dependencies</artifactId>
                <version>${spring-cloud.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-openfeign</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

Có bốn điểm cần giữ đúng:

1. **Spring Boot parent** xác định nền tảng Boot, bao gồm phiên bản plugin và dependency management tương ứng.
2. **Spring Cloud BOM** được khai báo trong `dependencyManagement` với `type=pom` và `scope=import`.
3. **OpenFeign starter** là một dependency bình thường, **không có version** để BOM quyết định.
4. Chỉ chọn **một tổ hợp** Boot/Cloud đã được xác minh, thay vì đổi Boot mà giữ nguyên Cloud BOM một cách máy móc.

Ví dụ cùng cấu trúc cho **Boot 4.1.3 + Cloud 2025.1.5**: đổi `<parent><version>` thành `4.1.3` và `<spring-cloud.version>` thành `2025.1.5`. Không thay riêng Cloud version trong khi Boot vẫn ở 4.2.

### Kiểu cấu hình dễ gây lỗi

```xml
<!-- Ví dụ anti-pattern, KHÔNG làm theo -->
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-openfeign</artifactId>
    <version>5.1.0</version>
</dependency>
```

Nếu Boot và các thư viện Spring Cloud khác thuộc train 2025.1, ép riêng starter lên 5.1.0 có thể kéo những API thuộc generation 2026.0 hoặc khiến core libraries lệch BOM. Tương tự, tự ghi version cho `spring-cloud-commons`, `spring-cloud-loadbalancer` và `spring-cloud-openfeign-core` có thể tạo một classpath kết hợp các dòng không được thử nghiệm.

Một BOM **không** phải thư viện thực thi; chỉ import BOM mà không khai báo starter thì không tự kích hoạt OpenFeign. Ngược lại, thêm starter với version tự do không đảm bảo dependency graph tương thích.

## 5. Gradle: dùng Spring Cloud BOM theo một cơ chế thống nhất

Với Gradle Groovy DSL và plugin dependency management, cấu hình tương ứng cho Boot 4.2 + Cloud 2026.0:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example.integration'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

ext {
    springCloudVersion = '2026.0.0'
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}"
    }
}

dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-openfeign'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Trong ví dụ này Spring Cloud BOM quản lý phiên bản Cloud modules, nên `implementation 'org.springframework.cloud:spring-cloud-starter-openfeign'` không cần hậu tố version. Đoạn mẫu dùng plugin `io.spring.dependency-management`, không phải mẫu bắt buộc cho mọi dự án; Gradle có cơ chế native `platform(...)` và `enforcedPlatform(...)`, nhưng **chỉ chọn một chiến lược quản lý dependency rõ ràng** và xem kết quả resolution thực tế nếu kết hợp nhiều BOM.

Với Kotlin DSL có thể dùng plugin và `dependencyManagement { imports { mavenBom(...) } }` tương ứng, hoặc dùng Gradle native platform BOM theo conventions của dự án. Không pha trộn các override mà không ghi rõ precedence; thứ tự và chiến lược resolve có thể khiến một artifact thuộc phiên bản khác với mong đợi.

### Multi-module build

Với nhiều module:

- Module tạo Feign interface có thể cần dependency OpenFeign starter/API; module chạy ứng dụng phải thực sự mang các cấu hình auto-configuration cần thiết.
- Các module nên **dùng cùng một version catalog/BOM strategy**, không khai báo Boot 4.2/Cloud 2026.0 ở module A nhưng Boot 4.1/Cloud 2025.1 ở module B rồi kết hợp cả hai vào một runtime.
- Không đưa hai phiên bản khác nhau của `spring-cloud-commons` hoặc `spring-web` vào classpath theo cách “jar nào đến trước thì chạy”.
- Kiểm tra dependency **runtimeClasspath** của module ứng dụng cuối cùng, không chỉ compile classpath của module chứa Feign interface.

Build thành công ở module thư viện không có nghĩa runtime ứng dụng đã nạp cùng tập jar. Cần kiểm tra final dependency graph và test ở module thực sự khởi động Spring Boot.

## 6. Kích hoạt Spring Cloud OpenFeign và xác minh smoke test

Sau khi thêm starter phù hợp, ứng dụng có thể khai báo Feign interface bằng annotation. Ví dụ minh họa:

```java
package com.example.integration;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients
public class InventoryGatewayApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryGatewayApplication.class, args);
    }
}
```

Và Feign interface:

```java
package com.example.integration;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(
        name = "inventory",
        url = "${clients.inventory.base-url}")
public interface InventoryClient {

    @GetMapping("/v1/stock/{sku}")
    StockDto getStock(@PathVariable("sku") String sku);
}

record StockDto(String sku, int available) {}
```

Cấu hình URL của upstream:

```yaml
clients:
  inventory:
    base-url: https://inventory.example

spring:
  cloud:
    openfeign:
      client:
        config:
          inventory:
            connectTimeout: 2000
            readTimeout: 3000
```

Ở đây `inventory.example` chỉ là endpoint minh họa, không phải dịch vụ có thật để chạy demo. Khi test cần thay bằng URL local/test server, cấu hình thông qua environment hoặc dynamic property mà không cần sửa mã nguồn.

**Kiểm tra bước khởi động:**

1. Application context có tạo bean `InventoryClient` hay không?
2. `@EnableFeignClients` có scan đúng package/interface không? Nếu interface ngoài package mặc định, dùng `basePackages` hoặc `clients` đúng phạm vi.
3. `clients.inventory.base-url` có được resolve thành URL đúng scheme/host/port không?
4. Client có dùng Jackson/encoder/decoder, request interceptors và transport cần thiết không?
5. Có khởi tạo được các bean `FeignClientFactoryBean`, `FeignClientsConfiguration`, `LoadBalancer` nếu dùng không?
6. Có thể gửi GET tới mock HTTP endpoint và deserialize response đúng kiểu `StockDto` không?

Tạo bean Feign thành công **chưa chứng minh** DNS/TCP, TLS, authentication, timeout, retry, connection pool và JSON mapping đều đúng. Cần thêm integration test thực sự gửi HTTP request tới server kiểm thử.

### Đừng lẫn `@FeignClient(name=...)` với một URL tự động được gán

Nếu bỏ `url`, client thường trông đợi resolution bằng service discovery hoặc Spring Cloud LoadBalancer dựa trên `name`. Nếu ghi `url` rõ, request đi tới URL được cung cấp và không dùng service-name load balancing theo cùng cách. Khi migrate release train, kiểm tra lại cách URL hoặc service discovery được cấu hình; một lỗi “No instances available” có thể là thiếu registry/LoadBalancer hoặc cấu hình name không đúng, **không nhất thiết** do Boot/Cloud mismatch.

## 7. Spring Cloud Compatibility Verifier: hiểu và xử lý

Spring Cloud Commons có cơ chế **Compatibility Verifier** để kiểm tra Spring Boot version so với yêu cầu của Spring Cloud release train. Khi cơ chế được kích hoạt ở tập phiên bản đang dùng, một tổ hợp Boot/Cloud không hợp lệ có thể khiến application **không khởi động**, kèm thông báo chỉ rõ Boot version hiện tại và những dòng được hỗ trợ.

Ví dụ thông điệp minh họa:

```text
APPLICATION FAILED TO START

Your project setup is incompatible with our requirements.
Spring Boot [4.2.x] is not compatible with this
Spring Cloud release train.

Action:
Choose a Spring Cloud release train supporting Boot 4.2.x,
or align Spring Boot with the selected Cloud train.
```

Thông báo trên chỉ là sơ đồ tình huống, không phải nguyên văn output được bảo đảm cho mọi phiên bản. Tùy thế hệ Spring Cloud, property `spring.cloud.compatibility-verifier.enabled` có thể có default khác; cần tra configuration metadata và startup behavior của **chính release** đang dùng, không mặc định mọi bản sẽ kích hoạt/verifier sẽ có cùng quy tắc.

Các property được tài liệu Spring Cloud Commons mô tả:

```yaml
spring:
  cloud:
    compatibility-verifier:
      enabled: true
      # compatible-boot-versions: 4.2.x
```

- `enabled`: bật/tắt cơ chế kiểm tra tương thích nếu phiên bản hỗ trợ.
- `compatible-boot-versions`: danh sách version pattern được verifier chấp nhận theo cấu hình.
- **Không dùng override để “sửa” một classpath thật sự không tương thích.**

Ví dụ cấu hình `enabled: false` có thể khiến verifier không báo nữa, **nhưng không thể sửa lỗi ABI**, chẳng hạn `NoSuchMethodError`, `ClassNotFoundException`, khác biệt Spring Framework/Jackson hoặc auto-configuration. Tương tự, ép `compatible-boot-versions: 4.2.x` khi dùng Cloud train 2025.1 không có nghĩa tổ hợp đó trở thành được hỗ trợ.

**Hướng xử lý chuẩn:** đọc diagnostic, kiểm tra BOM/resolved dependencies, chọn cặp Boot/Cloud đúng bảng chính thức, sau đó khởi động lại và chạy test. Chỉ thay đổi verifier properties cho nhu cầu đặc biệt có hiểu biết và với bằng chứng tương thích độc lập, không sử dụng chúng như phương pháp nâng cấp sản phẩm.


## 8. Kiểm tra phiên bản **đã resolve**, không chỉ phiên bản đã khai báo

Một dự án có thể có `pom.xml` nhìn đúng nhưng classpath runtime vẫn sai do một dependency khác kéo vào artifact không phù hợp, một BOM bị override hoặc plugin/configuration chọn phiên bản khác. Hãy kiểm tra resolved dependency graph **trên module thực sự chạy ứng dụng**.

### Maven

```powershell
# Xem những artifact Cloud và phiên bản đang được dùng.
mvn dependency:tree "-Dincludes=org.springframework.cloud"

# OpenFeign core và các transport.
mvn dependency:tree "-Dincludes=io.github.openfeign"

# Spring Boot và Framework.
mvn dependency:tree "-Dincludes=org.springframework"

# Xem cấu hình POM sau inheritance/dependencyManagement.
mvn help:effective-pom

# Thực thi bài kiểm thử dự án.
mvn test
```

Với ứng dụng multi-module, chạy ở module đúng hoặc dùng các flag `-pl`/`-am` phù hợp. `effective-pom` thể hiện kết quả inheritance/dependency management; `dependency:tree` thể hiện những module được chọn. Khi CI dùng Maven profile khác dev, phải kiểm tra cả dependency graph ứng với profile đó.

### Gradle

Trên Windows, dùng Gradle Wrapper:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath

.\gradlew.bat dependencyInsight --dependency spring-cloud-openfeign-core --configuration runtimeClasspath

.\gradlew.bat dependencyInsight --dependency spring-cloud-commons --configuration runtimeClasspath

.\gradlew.bat test
```

Trên Linux/macOS dùng `./gradlew`. `dependencyInsight` giải thích version được chọn bởi version constraint, platform, rule hoặc conflict resolution. Kiểm tra `runtimeClasspath` của ứng dụng, không chỉ compile classpath của module chứa Feign interface.

| Nhóm | Các artifact cần chú ý | Tại sao quan trọng |
| --- | --- | --- |
| Spring Boot | `spring-boot`, `spring-boot-autoconfigure` | Nền tảng runtime và auto-configuration |
| Spring Framework | `spring-core`, `spring-context`, `spring-web` | API/ABI mà Cloud/OpenFeign tương tác |
| Spring Cloud | `spring-cloud-commons`, `spring-cloud-context`, `spring-cloud-loadbalancer` | Cần đồng bộ thế hệ Cloud |
| OpenFeign integration | `spring-cloud-openfeign-core`, `spring-cloud-starter-openfeign` | Starter và bean/config integration |
| Feign core | `feign-core`, `feign-hc5`, `feign-okhttp` | Proxy, encoder/decoder và HTTP transport |
| Serialization | Jackson modules/HTTP message converters | JSON contract, ngày giờ, số tiền |
| Observability/resilience | Micrometer, CircuitBreaker và phụ thuộc liên quan | Instrumentation, retry/fallback |

**Không yêu cầu mọi jar có cùng số version**: Spring Framework, Spring Cloud, Feign và Jackson có cách đánh số độc lập. Điều cần kiểm tra là các phiên bản được BOM và release notes công bố phối hợp với nhau.

Checklist khi xem dependency graph: Boot plugin/parent đang dùng bản nào? Cloud BOM được import là bản nào? `spring-cloud-openfeign-core`, `spring-cloud-commons` có bị ép thuộc train khác không? Feign core/HTTP client có override? Có khác biệt giữa dev và production runtime classpath không? Một BOM khác có chi phối cùng artifact hay không?

**Không chữa sự cố bằng cách thêm version override tùy tiện.** Override có thể làm lỗi hiện tại biến mất nhưng gây lỗi kín hơn ở nơi khác. Hãy xác nhận root cause qua resolved tree và release notes.

## 9. Các triệu chứng dễ bị nhầm là lỗi cấu hình Feign

| Triệu chứng | Nguyên nhân nên kiểm tra | Hướng chẩn đoán |
| --- | --- | --- |
| Startup báo Boot không tương thích Cloud release train | Boot minor không thuộc danh sách của train, Cloud patch quá cũ | Đọc Compatibility Verifier, thay cặp Boot/Cloud đã công bố |
| `NoSuchMethodError` của Spring Framework hoặc Cloud | Jar runtime khác compile version; khác thế hệ API | Xem runtime dependency tree, bỏ override |
| `ClassNotFoundException` hoặc `NoClassDefFoundError` | Thiếu module, sai generation Framework/Cloud, third-party incompatible | Xem class thực sự bị thiếu và starter/transitive dependency |
| Không tạo được Feign bean | Chưa bật `@EnableFeignClients` hoặc scan sai package | Kiểm tra annotation, package, bean conditions |
| Placeholder URL không resolve | Property thiếu hoặc active profile khác | Kiểm tra config, environment, tên property |
| Có bean nhưng không tìm thấy service instance | Dùng `name` mà thiếu `url`/service discovery | Kiểm tra LoadBalancer/registry và architecture |
| HTTP `401`/`403` | Credential/token/header không đúng | Kiểm tra auth policy, interceptor, secret |
| HTTP `404` | Path/method/URI template hoặc upstream contract sai | So sánh request thực tế với contract |
| `DecodeException`/JSON mapping lỗi | DTO, media type, converter/Jackson thay đổi | Contract test response thực |
| Timeout, reset hoặc pool exhausted | Dependency chậm, proxy, timeout/pool config | Kiểm tra connect/read timeout, metrics, traces |
| Chỉ fail trên CI/prod | JDK, profile, dependency lock, proxy, TLS khác | Tái tạo môi trường và kiểm tra resolved versions |

Không thể quy mọi `NoSuchMethodError` cho Spring Cloud; một SDK bên thứ ba cũng có thể gọi API đã thay đổi. Không thể quy một HTTP `404` cho BOM; request có thể đến đúng server nhưng path sai. Bắt đầu từ **stack trace và vùng xảy ra lỗi**: lúc start context, lúc tạo bean hay lúc thực thi HTTP Call.

```mermaid
flowchart TD
    A["Feign client không hoạt động"] --> B{"Spring context khởi động?"}
    B -->|Không| C["Xem verifier, classpath, auto-configuration"]
    B -->|Có| D{"Feign bean tồn tại?"}
    D -->|Không| E["Xem annotation, package scan, URL config"]
    D -->|Có| F{"Request ra mạng thành công?"}
    F -->|Không| G["Xem DNS/TLS, service discovery, auth, timeout"]
    F -->|Có| H["Kiểm tra decode, status, retry, contract nghiệp vụ"]
```

Khi chạy ứng dụng thành công, chưa chắc Feign client từng được gọi. Startup test là cần thiết nhưng **không thay thế** integration test với HTTP server kiểm thử, nhất là nếu migration làm thay đổi encoder/decoder, retry policy hoặc transport.


## 10. Nâng Boot 3 → Boot 4 là nâng **cả một thế hệ tích hợp**

Spring Boot 4 dựa trên Spring Framework 7, còn Boot 3.x dựa trên Spring Framework 6.x. Chuyển từ Boot 3 sang 4 vì vậy không chỉ là đổi một số trong `pom.xml`: nhiều auto-configurations, starters, APIs và thư viện third-party có thể thay đổi thế hệ.

Ví dụ các lộ trình hợp lệ theo release train:

| Trạng thái ban đầu | Đích nâng cấp | Cần đối chiếu |
| --- | --- | --- |
| Boot 3.4 + Cloud 2024.0 + OpenFeign 4.2.x | Boot 4.1 + Cloud 2025.1 + OpenFeign 5.0.x | Boot/Framework major, Cloud train, Feign encoder/decoder, transports |
| Boot 3.5 + Cloud 2025.0 + OpenFeign 4.3.x | Boot 4.1 + Cloud 2025.1 + OpenFeign 5.0.x | Auto-configuration, Jakarta, logging, resilience, HTTP contract |
| Boot 3.5 + Cloud 2025.0 + OpenFeign 4.3.x | Boot 4.2 + Cloud 2026.0 + OpenFeign 5.1.x | Mức thay đổi lớn hơn; test đầy đủ Boot 4.2/Cloud 2026.0 |
| Boot 4.0 + Cloud 2025.1 + OpenFeign 5.0.x | Boot 4.2 + Cloud 2026.0 + OpenFeign 5.1.x | Tương thích Boot minor và API Cloud generation mới |

Không nhất thiết phải **triển khai từng phiên bản trung gian** nếu ứng dụng đã có test coverage phù hợp, nhưng phải đọc breaking changes và kiểm thử đầy đủ các chặng bị bỏ qua.

### Checklist migration theo lớp

1. **Build/runtime:** dùng JDK được Boot mục tiêu hỗ trợ, cập nhật Maven/Gradle plugin, xác minh dependency lock và các thư viện Jakarta.
2. **Spring Framework:** kiểm tra import, annotation, Spring MVC type, HttpMessageConverter, exception hierarchy và các API bị bỏ/deprecated.
3. **Cloud Commons:** kiểm tra service discovery, load balancing, property binding và compatibility verification.
4. **OpenFeign:** kiểm tra `@FeignClient`, `@EnableFeignClients`, `SpringMvcContract`, request interceptors, encoder/decoder, error decoder và fallback.
5. **Jackson:** test JSON request/response thật, ngày giờ, `BigDecimal`, null/omitted và unknown fields; Boot 4 có thay đổi nền tảng serialization so với Boot 3 tùy dependency.
6. **Transport:** xác minh có đang dùng Apache HttpClient 5, OkHttp hay Feign client khác; không suy đoán cấu hình connection pool/timeout sẽ tự giữ nguyên.
7. **Resilience:** kiểm tra retry, circuit breaker, time limiter và behavior khi upstream trả 429/503 hoặc bị reset.
8. **Observability:** đo được số Call, số attempt, request ID, thời gian chờ kết nối và lỗi mạng.
9. **Security:** xác minh TLS, proxy, OAuth2/credential propagation và việc redaction log.
10. **Thử nghiệm triển khai:** canary hoặc rollout có kiểm soát, theo dõi latency/error rate và kế hoạch rollback.

**Không đồng nhất “ứng dụng chạy” với “HTTP client tương thích toàn diện”.** Một Feign client có thể khởi tạo thành công nhưng chỉ lỗi khi thực thi `POST` có request body, khi nhận một error JSON, khi có redirect hoặc khi nhiều connection hoạt động đồng thời.

### Một tình huống migration cần đặc biệt chú ý

Trước khi nâng cấp, adapter thanh toán chỉ gửi một POST cho mỗi logical operation. Sau nâng cấp, một cấu hình retry hoặc transport bị thay đổi có thể phát thêm HTTP attempt trong tình huống mất kết nối. Nếu client sinh **idempotency key mới mỗi attempt**, cùng một đơn hàng có thể tạo hai khoản thu. Ma trận tương thích Boot/Cloud giải quyết **version compatibility**, không bảo đảm **business semantics**. Mọi đường retry cần có contract idempotency và đối soát trạng thái UNKNOWN.

## 11. Đúng BOM chưa đủ: kiểm tra hành vi HTTP của Feign client

Một release train tương thích giúp có nền tảng ổn định, nhưng các tầng dưới vẫn cần contract test:

| Thành phần | Điều cần kiểm tra sau khi đổi version |
| --- | --- |
| URL, URI template | Path variable, query encoding, service discovery và proxy |
| Headers | `Authorization`, `Accept`, `Content-Type`, correlation ID |
| Serialization | JSON property names, enum, time format, null/omitted, số tiền |
| Error handling | Phân biệt 400/404/409/429/500/503/504; đọc error body theo schema |
| Timeout | Connect timeout, read/response timeout, connection acquire và deadline tổng |
| Retry | Số lần gửi, backoff/jitter, `Retry-After`, khả năng lặp lại body, idempotency |
| Connection management | HTTP/1.1 vs HTTP/2, pooling, idle/TTL, proxy và TLS |
| Observability | Tracing, metrics, log không chứa token/payload nhạy cảm |
| Fallback | Không biến lỗi unknown thành nghiệp vụ thành công giả |
| Concurrency | Feign client được dùng đồng thời, cấu hình và interceptors thread-safe |

Spring Cloud OpenFeign không tự trở thành một **reactive HTTP client** chỉ vì ứng dụng sử dụng WebFlux. Nếu dịch vụ yêu cầu luồng phản ứng end-to-end, streaming dữ liệu lớn hoặc backpressure, cần chọn API thích hợp thay vì dựa vào tên Spring Cloud của Feign.

### Spring Cloud OpenFeign đã ở trạng thái feature-complete

Tài liệu [Spring Cloud OpenFeign](https://docs.spring.io/spring-cloud-openfeign/reference/index.html) nêu dự án được xem là **feature-complete**, tập trung bảo trì và sửa lỗi thay vì mở rộng lớn về tính năng. Spring khuyến khích cân nhắc **Spring HTTP Service Clients** cho định hướng dài hạn. Điều này **không có nghĩa** OpenFeign đã lập tức bị xóa khỏi các release train: nó vẫn xuất hiện trong các dòng 2025.1 và 2026.0 ở thời điểm viết bài.

Khi quyết định cho dự án:

- **Ứng dụng đang chạy ổn định với OpenFeign:** chọn train tương thích và được hỗ trợ, nâng cấp có kiểm thử, tránh rewrite thiếu lợi ích.
- **Hệ thống mới hoặc cần reactive:** đánh giá Spring HTTP Interface Clients trên `RestClient`/`WebClient` và nhu cầu thực tế.
- **Đang migrate Boot major:** cân nhắc cùng lúc chi phí chuyển HTTP client abstraction, nhưng không trộn một đợt đổi nền tảng với thay đổi nghiệp vụ quá lớn nếu không có khả năng test và rollback.

Chọn thư viện HTTP client và chọn release train là hai quyết định liên quan nhưng khác nhau. Một lựa chọn công nghệ tốt vẫn cần BOM chính xác, timeout, retry và observability đầy đủ.

## 12. Kiểm thử tương thích từ startup đến response thực

Một bộ test nên chia ít nhất ba lớp:

**Lớp 1 — Dependency resolution (build):** kiểm tra một cặp Boot/Cloud được hỗ trợ, không có override bất ngờ và tất cả artifact được tải từ repository mong muốn.

**Lớp 2 — Spring application context:** khởi động context, scan được Feign bean, resolve URL, inject interceptor/decoder và nạp được auto-configuration.

**Lớp 3 — HTTP behavior:** dùng local MockWebServer/WireMock hoặc server test, thực sự gửi request và kiểm tra request headers/body, response mapping, status errors, timeout, connection reset và retry.

### Ví dụ smoke test Spring Boot context

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        properties = "clients.inventory.base-url=http://127.0.0.1:18080")
class FeignContextSmokeTest {

    @Autowired
    private InventoryClient inventoryClient;

    @Test
    void createsFeignClientBean() {
        assertNotNull(inventoryClient);
    }
}
```

Test trên chỉ xác minh context và Feign bean được khởi tạo. Nó **không gọi** địa chỉ `127.0.0.1:18080`; vì vậy không cần server ở port này nếu bean không thực hiện I/O lúc khởi tạo. Nếu Feign config ứng dụng có bean eager hoặc kiểm tra kết nối trong startup, cần điều chỉnh test setup cho phù hợp. Đừng tuyên bố pass integration test mạng khi chỉ chạy smoke test này.

### Kiểm thử HTTP contract với server local

Dùng MockWebServer hoặc WireMock để mô phỏng:

1. Trả HTTP 200 và JSON `{"sku":"SKU-42","available":5}`; assert Feign decode thành `StockDto` đúng.
2. Kiểm tra URL path encoded, `Accept` và các headers xác thực được gửi theo contract.
3. Trả HTTP 404, 409, 429, 500; assert `ErrorDecoder` và domain error policy phân biệt đúng.
4. Giữ response quá thời gian chờ; assert timeout, ghi nhận attempt và không coi lỗi mạng là HTTP 500 giả.
5. Mô phỏng server **nhận POST rồi ngắt response**; xác minh client không tự tạo operation ID mới để retry.
6. Gửi song song để kiểm tra interceptors có thread-safe, pool/transport không rò rỉ kết nối.
7. Với OAuth2 hoặc proxy, kiểm tra token/sensitive headers không bị log hoặc gửi tới sai host.
8. Dùng đúng Boot/Cloud/transport version mục tiêu trong test, không dùng classpath của module cũ.

### Ma trận regression tối thiểu

| Mốc | Kỳ vọng |
| --- | --- |
| Resolve dependency graph | Boot/Cloud/OpenFeign thuộc một tập phiên bản đã công bố |
| Startup với `@EnableFeignClients` | Bean tạo thành công, không có verifier/version linkage error |
| GET hợp lệ | URL, query, headers, JSON decode đúng |
| POST JSON có null/omitted | Request body đúng hợp đồng, không bị Jackson tự đổi nghĩa |
| HTTP 202 | Client ghi nhận trạng thái đang xử lý, không báo hoàn tất |
| HTTP 404/409 | Ánh xạ theo contract cụ thể |
| HTTP 429/503 | Retry được kiểm soát theo deadline, `Retry-After` và idempotency |
| Read timeout và server commit | Client lưu UNKNOWN, đối soát bằng operation ID |
| Connection reset/proxy/TLS | Error category đúng, không rò rỉ connection |
| Load test | Latency, pool, retry attempts, memory, error rate đạt ngưỡng |
| AOT/native nếu sử dụng | Đăng ký hints, proxies và decode hoạt động với runtime đóng gói |

**Không nên dùng một test duy nhất để chứng minh tất cả**. Dependency graph sạch, startup thành công và một GET 200 chỉ là các mức bằng chứng khác nhau. Production cần test kịch bản mạng và business semantics của các lệnh ghi dữ liệu.


## 13. Release train, vòng đời hỗ trợ và chính sách vận hành

Có hai câu hỏi khác nhau khi chọn dependency:

1. **Compatibility:** train Cloud được công bố có thể chạy với Boot minor/patch nào?
2. **Supportability:** train và từng module còn được cung cấp bản vá theo chính sách hỗ trợ mà tổ chức sử dụng không?

Một cặp từng hoạt động năm 2024 vẫn có thể khởi động cuối năm 2026, nhưng nếu đã qua thời hạn hỗ trợ OSS thì việc giữ nó có rủi ro bảo mật/vận hành cao hơn. Mặt khác, một train mới nhất không mặc nhiên được hỗ trợ với **Boot line cũ**.

Các nguyên tắc:

- Chọn train dựa vào Boot version **và** support window; không chỉ chọn patch cao nhất của mọi project.
- Theo dõi thông báo bảo mật và release notes chính thức, đặc biệt các thay đổi ở Spring Cloud Commons, OpenFeign, Config, Gateway và HTTP transport thực sự dùng.
- Khi có bản **service release** mới trong cùng train, đánh giá cập nhật theo quy trình change management; chạy regression dù đó là patch.
- Kiểm tra cả **lifecycle Java runtime**, Spring Boot, Spring Framework, Feign core và các thư viện third-party; một train được hỗ trợ không tự bảo đảm mọi dependency phụ còn hỗ trợ.
- Với môi trường có hỗ trợ thương mại, xác minh **đúng sản phẩm, bản vá và điều khoản** tương ứng. Không suy diễn từ tình trạng support của một thư viện sang toàn bộ classpath.

Theo [Spring Cloud Supported Versions](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions), release train được tạo bởi nhiều project; tình trạng hỗ trợ của các component bên trong ảnh hưởng thời hạn chung. Vì thế, xem cả mục **Support** và hướng dẫn chính thức, không chỉ dựa vào việc một artifact còn nằm trên Maven Central.

### Kiểm tra khi tổ chức chưa thể nâng Boot major

Có những ứng dụng cần ở Boot 3.5 một thời gian vì dependency Java/ORM/security chưa sẵn sàng cho Boot 4. Trong trường hợp đó:

1. Đừng gắn Cloud 2026.0/OpenFeign 5.1 vào Boot 3.5.
2. Giữ một **train phù hợp Boot 3.5** (ví dụ 2025.0.x) trong ngắn hạn, đồng thời kiểm tra trạng thái EOL và các lựa chọn support có thực.
3. Giảm rủi ro bằng phân quyền, chính sách bảo mật, dependency scanning và một kế hoạch nâng cấp có deadline rõ.
4. Ưu tiên thực hiện test tương thích Boot 4 với những thành phần bên thứ ba đang chặn nâng cấp.
5. Không tắt Compatibility Verifier để đánh lừa ứng dụng rằng một tổ hợp chưa được hỗ trợ đã trở nên an toàn.

Sử dụng phiên bản cũ có thể là quyết định chuyển tiếp, nhưng không thể coi đó là cách duy trì bảo mật vô hạn.

## 14. Bài tập tình huống: chọn cặp nâng cấp cho Inventory Gateway

Một nhóm đang vận hành hệ thống Inventory Gateway:

- Spring Boot `3.5.x`; Spring Cloud `2025.0.x`; OpenFeign do BOM chọn thuộc `4.3.x`.
- Ứng dụng tạo các Feign client tới inventory, payment và customer APIs.
- Có cấu hình OAuth2, Apache HttpClient 5, timeout và retry theo từng dịch vụ.
- Dự kiến nâng cấp Spring Boot lên `4.2.0` để dùng thế hệ framework mới.
- Một thành viên đề xuất chỉ thay Boot parent thành `4.2.0`, giữ Cloud BOM `2025.0.x` vì code vẫn compile. Thành viên khác đề xuất ép `spring-cloud-starter-openfeign:5.1.0` nhưng giữ Cloud BOM cũ.

### Phân tích các lựa chọn

| Đề xuất | Đánh giá | Vì sao |
| --- | --- | --- |
| Boot 4.2 + Cloud 2025.0 | **Không phù hợp** | Cloud 2025.0 là train cho Boot 3.5, không phải Boot 4.2 |
| Boot 4.2 + Cloud 2025.1 | **Không phải tổ hợp được công bố cho Boot 4.2** | Cloud 2025.1 hỗ trợ Boot 4.0/4.1 theo release notes |
| Boot 4.2 + Cloud 2025.0 + ép starter OpenFeign 5.1 | **Nguy cơ cao, không nên** | Starter riêng không đồng bộ tất cả artifact Cloud/Framework |
| **Boot 4.2.0 + Cloud 2026.0.0, OpenFeign do BOM chọn** | **Tổ hợp có căn cứ chính thức** | Paddington 2026.0.0 được phát hành dựa trên Boot 4.2.0 |
| Boot 4.1.3 + Cloud 2025.1.5 | **Một phương án phù hợp khác** | Oakwood 2025.1.5 hỗ trợ Boot 4.0.x/4.1.x |

Lựa chọn cuối cùng còn phụ thuộc mục tiêu dự án, tình trạng hỗ trợ, thời gian thử nghiệm và các dependency khác. Bảng không khẳng định một tổ hợp tương thích sẽ đạt SLA production mà không cần integration/load test.

### Kế hoạch thực hiện cho phương án Boot 4.2

1. Chốt Boot `4.2.0` + Cloud BOM `2026.0.0`; xóa các override Spring Cloud/OpenFeign được thêm khi thử nâng cấp.
2. Kiểm tra release notes cho Boot 4.2, Cloud 2026.0 và các thư viện bảo mật, codec, transport.
3. Chạy Maven dependency tree/Gradle dependencyInsight, xuất danh sách các phiên bản cuối cùng đã resolve.
4. Chạy startup smoke test: khởi tạo được Feign clients, injection, properties, LoadBalancer nếu sử dụng.
5. Với **inventory GET**: test URI/query encoding, response JSON và retry GET khi lỗi tạm thời.
6. Với **payment POST**: test idempotency key, body null/omitted, `409`/`429`/`503`, timeout và mất response sau commit.
7. Với **customer API**: test 404 theo contract, xác thực token, fallback khi dependency không khả dụng.
8. Chạy thử nghiệm tải: connection pool, latency, số HTTP attempts và timeout; theo dõi sự khác biệt trước/sau nâng cấp.
9. Canary triển khai một phần, giám sát và rollback nếu số lỗi/latency tăng; không tự tiếp tục rollout chỉ vì health check ban đầu xanh.

### Câu hỏi tự kiểm tra

1. Vì sao không thể dùng Cloud train mới nhất với mọi Spring Boot version?
2. BOM Spring Cloud khác `spring-cloud-starter-openfeign` thế nào?
3. Nếu starter Feign không khai báo version, Maven/Gradle lấy version từ đâu?
4. Tại sao Cloud 2025.1.0 không tự bảo đảm tương thích mọi Boot 4.0 patch?
5. Khi thấy `NoSuchMethodError`, vì sao cần kiểm tra runtime dependency tree?
6. Vì sao tắt `spring.cloud.compatibility-verifier.enabled` không giải quyết ABI mismatch?
7. Khởi động ứng dụng thành công đã chứng minh Retryer, JSON decoder và TLS phù hợp chưa?
8. Trước khi nâng Boot 3.5 lên 4.2, cần kiểm tra những thư viện third-party nào?
9. Tại sao một lỗi timeout POST thanh toán sau nâng cấp có thể cần đối soát nghiệp vụ?
10. Khi nào nên đánh giá Spring HTTP Service Clients thay vì tiếp tục dùng OpenFeign?

**Gợi ý trả lời:**

1. Mỗi release train được xây dựng và kiểm thử với Boot line cụ thể; API/ABI, auto-config và dependency có thể thay đổi giữa các thế hệ.
2. BOM quản lý version, starter mang chức năng vào classpath.
3. Từ dependency management của Cloud BOM kết hợp cơ chế resolve của build tool.
4. Hỗ trợ Boot patch mới có thể được bổ sung trong service release sau của Cloud train.
5. Runtime có thể tải phiên bản khác bản đã dùng khi compile, hoặc một thư viện khác gọi API đã thay đổi.
6. Verifier chỉ phát hiện/nhắc vấn đề; tắt nó không thêm lớp/method đang thiếu.
7. Chưa; cần HTTP/contract/network tests.
8. Security, Jackson/serialization, servlet/Jakarta libraries, persistence, HTTP transport, monitoring, circuit breaker và custom starters.
9. Server có thể đã commit dù client mất response; retry trùng lệnh có thể gây side effect.
10. Khi xây API mới, cần reactive HTTP client hoặc khi kế hoạch hiện đại hóa phù hợp khuyến nghị của Spring.

## 15. Checklist chọn phiên bản trước khi phát hành

- [ ] Xác minh **Spring Boot version thực tế** từ parent/plugin/BOM và runtime.
- [ ] Tra bảng Spring Cloud chính thức, không dự đoán từ tên/năm phát hành.
- [ ] Chọn Cloud release train và **service release** được công bố hỗ trợ đúng Boot minor/patch.
- [ ] Kiểm tra support/EOL và thông báo bảo mật của Boot, Cloud và các thư viện liên quan.
- [ ] Import `spring-cloud-dependencies` BOM, không khai báo version tùy ý cho `spring-cloud-starter-openfeign`.
- [ ] Không ép `spring-cloud-commons`, `spring-cloud-openfeign-core` hoặc Feign dependencies trái BOM nếu chưa kiểm thử có căn cứ.
- [ ] Kiểm tra Maven dependency tree hoặc Gradle runtimeClasspath/dependencyInsight ở **module ứng dụng cuối**.
- [ ] Không dùng việc tắt Compatibility Verifier làm bằng chứng tổ hợp được hỗ trợ.
- [ ] Bảo đảm `@EnableFeignClients`, package scan, `@FeignClient`, URL/service discovery và properties đúng.
- [ ] Chạy Spring Boot context test và kiểm thử HTTP thực sự với local server.
- [ ] Xác nhận JSON encoder/decoder, date/time, null/omitted và media types theo contract.
- [ ] Xác nhận timeout, retry, backoff, HTTP status handling, idempotency và connection pooling sau khi nâng.
- [ ] Giữ log, traces, metrics và correlation ID đầy đủ nhưng không lộ token/PII.
- [ ] Với Boot major migration, đọc thay đổi Spring Framework, Jakarta, Spring Security và third-party starters.
- [ ] Có regression, load test, canary rollout và kế hoạch rollback.
- [ ] Ghi nhận chính xác combo phiên bản đã kiểm thử để các môi trường build tái lập được.

## 16. Tài liệu tham khảo

Các nguồn dưới đây giúp xác nhận phiên bản tại thời điểm cập nhật tài liệu và khi chuẩn bị một đợt nâng cấp trong tương lai:

- [Spring Cloud project — Compatibility/Release Trains](https://spring.io/projects/spring-cloud) — bảng tương thích Spring Boot và Cloud release train chính thức.
- [Spring Cloud release — Supported Versions](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions) — các train, component version, support policy và trạng thái vòng đời.
- [Spring Cloud 2026.0.0 (Paddington) GA, 20/11/2026](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/) — Cloud 2026.0.0 dựa trên Spring Boot 4.2.0.
- [Spring Cloud 2025.1.5 (Oakwood) GA, 20/11/2026](https://spring.io/blog/2026/11/20/spring-cloud-2025-1-5-has-been-released/) — Cloud 2025.1.5 hỗ trợ Boot 4.0.x và 4.1.x.
- [Spring Cloud 2025.1.2 (Oakwood) GA, 11/06/2026](https://spring.io/blog/2026/06/11/spring-cloud-2025-1-2-aka-oakwood-has-been-released/) — bước bổ sung hỗ trợ Spring Boot 4.1.
- [Spring Cloud 2025.1.1 GA, 29/01/2026](https://spring.io/blog/2026/01/29/spring-cloud-2025-1-1-aka-oakwood-has-been-released/) — tương thích với các patch Boot 4.0 về sau.
- [Spring Cloud Release — GitHub Releases](https://github.com/spring-cloud/spring-cloud-release/releases) — service release và changelog theo train.
- [Spring Cloud OpenFeign — Reference](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html) — `@FeignClient`, starter, encoder/decoder, cấu hình, tích hợp Spring.
- [Spring Cloud OpenFeign — Project Overview](https://docs.spring.io/spring-cloud-openfeign/reference/index.html) — thông báo feature-complete và định hướng Spring HTTP Service Clients.
- [Spring Cloud Commons — Compatibility Verification](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html) — cơ chế Compatibility Verifier và properties.
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html) — yêu cầu Java, Spring Framework và các build tool cho Boot hiện hành.
- [Spring Initializr](https://start.spring.io/) — khởi tạo dự án với dependency management tương thích ban đầu.

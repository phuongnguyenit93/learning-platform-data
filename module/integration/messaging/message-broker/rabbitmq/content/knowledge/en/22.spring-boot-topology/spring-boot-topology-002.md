# Thêm spring-boot-starter-amqp và quản lý phiên bản phụ thuộc

## Mục tiêu học tập

Trong module **Spring Boot và topology**, người học xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ: khai báo exchange, queue, binding, gửi nhận message bằng Spring AMQP, sau đó mở rộng với publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, bảo mật và vận hành. Bước chuẩn bị quan trọng là **chọn đúng starter và để một cơ chế duy nhất quản lý phiên bản của các thư viện tương thích**.

Sau bài học, bạn có thể:

1. Hiểu quan hệ giữa Spring Boot starter, Spring AMQP, RabbitMQ Java Client, BOM và build plugin.
2. Thêm dependency bằng Maven hoặc Gradle cho đúng **Spring Boot version** và **giao thức AMQP**.
3. Dùng Spring Boot parent/BOM để quản lý phiên bản nhất quán, không tự chốt version cho từng dependency bắc cầu.
4. Kiểm tra cây phụ thuộc và chẩn đoán lỗi thiếu bean, xung đột classpath hoặc thay đổi starter khi nâng cấp.
5. Xác nhận dependency hoạt động bằng `RabbitTemplate` và cấu hình topology của RabbitMQ AMQP 0-9-1.

> **Thay đổi quan trọng ngày 19/11/2026:** Spring Boot **4.2.0** chuyển `spring-boot-starter-amqp` sang **generic AMQP 1.0**. Với ứng dụng RabbitMQ dùng **AMQP 0-9-1**, `RabbitTemplate`, `@RabbitListener`, exchange/queue/binding quen thuộc, từ Boot **4.2+ phải dùng `spring-boot-starter-rabbitmq`**. Trên Boot **3.x và 4.0–4.1**, tên starter đúng vẫn là `spring-boot-starter-amqp`. Tham khảo [Spring Boot 4.2 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes) và [tài liệu AMQP hiện hành](https://docs.spring.io/spring-boot/reference/messaging/amqp.html).

## 1. Starter kéo những gì vào ứng dụng?

```mermaid
flowchart TD
    A["Ứng dụng Spring Boot<br/>RabbitTemplate, @RabbitListener, topology beans"] --> B["Starter RabbitMQ AMQP 0-9-1<br/>tên phụ thuộc vào Boot version"]
    B --> C["Spring AMQP<br/>spring-rabbit + spring-amqp"]
    C --> D["RabbitMQ Java Client<br/>com.rabbitmq:amqp-client"]
    D --> E["RabbitMQ broker"]
    F["Spring Boot BOM<br/>spring-boot-dependencies"] -.-> B
    F -.-> C
    F -.-> D
```

| Thành phần | Trách nhiệm | Cần khai báo số phiên bản thủ công? |
| --- | --- | --- |
| Spring Boot starter | Nhóm dependencies cần thiết cho một tính năng và kích hoạt auto-configuration khi điều kiện phù hợp | Thường không, nếu có Spring Boot BOM |
| `spring-amqp` | Mô hình trừu tượng AMQP, đối tượng `Queue`, `Exchange`, `Binding` | Để BOM quản lý |
| `spring-rabbit` | Tích hợp RabbitMQ 0-9-1, `RabbitTemplate`, listener container, `RabbitAdmin` | Để BOM quản lý |
| `com.rabbitmq:amqp-client` | Client Java cấp thấp, connection, channel, publish/consume | Thường được starter kéo theo và BOM quản lý |
| `spring-boot-dependencies` (BOM) | Danh mục phiên bản được Spring Boot chọn tương thích | Chọn theo nhánh Spring Boot đang dùng |
| Build plugin Maven/Gradle | Build, chạy, đóng gói ứng dụng | Quản lý tương thích với nhánh Spring Boot |

**Starter không cài RabbitMQ broker**. Broker là dịch vụ độc lập phải được chạy/cấp quyền; việc build thành công chỉ chứng minh dependency có thể resolve và compile, chưa chứng minh gửi/nhận được message.

## 2. Lựa chọn theo phiên bản và giao thức

| Spring Boot | Nếu dùng `RabbitTemplate` và RabbitMQ AMQP 0-9-1 | `spring-boot-starter-amqp` có ý nghĩa gì? |
| --- | --- | --- |
| **3.x** | `org.springframework.boot:spring-boot-starter-amqp` | Starter RabbitMQ classic |
| **4.0.x – 4.1.x** | `org.springframework.boot:spring-boot-starter-amqp` | Vẫn là starter RabbitMQ classic |
| **4.2.0+** | **`org.springframework.boot:spring-boot-starter-rabbitmq`** | Đổi sang **generic AMQP 1.0** |

Với Spring Boot 4.2+, ba starter phục vụ ba trường hợp khác nhau:

| Nhu cầu | Starter |
| --- | --- |
| RabbitMQ **AMQP 0-9-1** truyền thống, có `RabbitTemplate`, `@RabbitListener` | `spring-boot-starter-rabbitmq` |
| RabbitMQ-specific **AMQP 1.0** | `spring-boot-starter-amqp-rabbitmq` |
| Generic **AMQP 1.0** chạy qua các broker tương thích | `spring-boot-starter-amqp` |

Tên `spring-boot-starter-amqp` trong tiêu đề bài học xuất phát từ cách làm quen thuộc của Spring Boot 3.x/4.0–4.1. **Không copy nguyên dependency này vào project Boot 4.2+** nếu muốn dùng `RabbitTemplate`. Cần chọn đúng nhánh tài liệu: [Spring Boot 4.0 AMQP](https://docs.spring.io/spring-boot/4.0/reference/messaging/amqp.html) hoặc [Spring Boot AMQP phiên bản mới](https://docs.spring.io/spring-boot/reference/messaging/amqp.html).

## 3. Cấu hình Maven với Spring Boot parent

### Spring Boot 3.x: thêm spring-boot-starter-amqp

Ví dụ `pom.xml` tối thiểu dưới đây dùng **Spring Boot 3.5.0** để minh họa cấu hình thuộc nhánh cũ. Khi làm dự án mới, nên dùng bản vá được tổ chức lựa chọn trong nhánh được hỗ trợ; số phiên bản ở đây chỉ xác định hành vi trong ví dụ.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>orders-messaging</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-amqp</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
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

Chú ý starter **không có `<version>`**. `spring-boot-starter-parent` đưa vào dependency management từ `spring-boot-dependencies`, nên Maven lấy các phiên bản phù hợp do Spring Boot quản lý. Đừng gắn thêm phiên bản `spring-rabbit` hay `amqp-client` lấy từ một bài viết của nhánh khác.

### Spring Boot 4.2+: thay bằng spring-boot-starter-rabbitmq

Nếu cùng ứng dụng muốn tiếp tục dùng RabbitMQ **AMQP 0-9-1** trên Boot 4.2.0, phần cần thay trong POM là:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-rabbitmq</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Đây là **đoạn trích**, không phải một file `pom.xml` đầy đủ: phần `groupId`, `artifactId`, `version`, plugin và Java version của project vẫn phải được khai báo/phối hợp phù hợp. Đừng ghép cả hai `<parent>` vào cùng một POM. Việc thay starter là bắt buộc khi nâng từ Boot 4.1 lên 4.2 mà giữ nguyên giao thức AMQP 0-9-1.

## 4. Maven BOM khi dự án dùng parent riêng

Một dự án có thể kế thừa Maven parent nội bộ, không thể dùng thêm `spring-boot-starter-parent` vì mỗi module chỉ có một parent. Khi đó, import BOM vào `dependencyManagement`:

```xml
<properties>
    <spring-boot.version>4.2.0</spring-boot.version>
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
        <artifactId>spring-boot-starter-rabbitmq</artifactId>
    </dependency>
</dependencies>
```

**Phân biệt hai phần:**

- `dependencyManagement` quy định **version nào sẽ được chọn nếu dependency xuất hiện**; nó **không tự thêm** JAR vào ứng dụng. Bạn vẫn phải khai báo starter trong `dependencies`.
- Import BOM không tự quản lý **toàn bộ Maven plugins và thiết lập build** giống Spring Boot parent. Với parent doanh nghiệp, hãy quản lý Maven compiler, resources, test và Spring Boot Maven plugin theo chính sách build đã chọn.

Nếu project dùng Boot 3.x/4.0–4.1, đổi `spring-boot.version` sang đúng version tương ứng **và** đổi artifact thành `spring-boot-starter-amqp`. BOM của nhánh này phải đồng bộ với starter của chính nhánh đó.

## 5. Gradle: hai cách quản lý dependency

### Cách A — Groovy DSL với dependency-management plugin

Ví dụ `build.gradle` cho **Spring Boot 4.2.0 + RabbitMQ AMQP 0-9-1**:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Khi dùng plugin `io.spring.dependency-management` cùng Spring Boot Gradle plugin, Spring Boot tự import BOM cùng phiên bản với Boot plugin. Do đó dependency đã được BOM quản lý không cần khai báo version.

Đối với project **Spring Boot 3.x hoặc 4.0–4.1**, dependency phải là:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

Đồng thời phải dùng phiên bản `org.springframework.boot` Gradle plugin trong nhánh tương ứng, không chỉ thay artifact rồi giữ plugin 4.2.

### Cách B — Kotlin DSL với Gradle BOM native

Gradle hỗ trợ Maven BOM trực tiếp qua `platform(...)`, không cần thêm `io.spring.dependency-management`:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "4.2.0"
}

group = "com.example"
version = "0.0.1-SNAPSHOT"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    // Dùng đúng BOM gắn với version Spring Boot Gradle plugin.
    implementation(
        platform(
            org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES
        )
    )
    testImplementation(
        platform(
            org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES
        )
    )

    implementation("org.springframework.boot:spring-boot-starter-rabbitmq")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.test {
    useJUnitPlatform()
}
```

BOM native của Gradle tác động đến cấu hình dependency có khai báo platform, hoặc các cấu hình có liên hệ qua `extendsFrom`. Để dễ hiểu, ví dụ đặt platform ở cả `implementation` và `testImplementation`. Theo [hướng dẫn chính thức](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html), dependency-management plugin hỗ trợ override qua property, còn native BOM thường nhẹ và nhanh hơn.

| Cơ chế | Cách dùng | Điều cần nhớ |
| --- | --- | --- |
| `io.spring.dependency-management` | Import BOM tự động khi dùng với Spring Boot plugin | Phụ thuộc thêm plugin, hỗ trợ property override |
| Gradle `platform(...)` | Đưa BOM vào cấu hình Gradle cần dùng | Không tự áp dụng cho mọi configuration, cần hiểu dependency constraints |

Không cần áp dụng cả hai cơ chế cho ví dụ đơn giản. `enforcedPlatform(...)` có thể ép version mạnh hơn, nhưng dễ gây hiệu ứng không mong muốn trong project nhiều module; chỉ dùng khi đã đánh giá nguyên nhân thực tế.

## 6. Nguyên tắc quản lý phiên bản nhất quán

Spring Boot cung cấp `spring-boot-dependencies` BOM được chọn và kiểm thử theo từng release. BOM quản lý tập hợp các thư viện Spring AMQP, RabbitMQ Java Client, Spring Framework, Jackson, logging và nhiều thành phần khác.

```text
Nên dùng:
  Spring Boot 4.2.0
    -> spring-boot-dependencies 4.2.0
       -> spring-boot-starter-rabbitmq (không ghi version)
       -> spring-rabbit và spring-amqp (BOM quản lý)
       -> com.rabbitmq:amqp-client (BOM quản lý)

Tránh:
  Boot 4.2.0
    + starter-rabbitmq ép về 4.0.x
    + spring-rabbit ép một bản không tương thích
    + amqp-client copy version từ bài hướng dẫn cũ
```

**BOM quản lý nhưng không bất biến:** Maven có thể ưu tiên khai báo trực tiếp hoặc dependency management khác; Gradle có thuật toán chọn version khi các constraints khác nhau gặp nhau. Vì vậy phải kiểm tra **resolved dependencies**, không kết luận chỉ bằng cách đọc file build.

Quy trình nên áp dụng:

1. Chọn phiên bản Spring Boot mục tiêu, xác định JDK, Maven/Gradle plugin và nhánh được tổ chức hỗ trợ.
2. Chọn starter theo **giao thức** và phiên bản Spring Boot (chú ý khác biệt ở 4.2).
3. Tránh ghi version cho starter và các thư viện đã nằm trong Spring Boot BOM.
4. Nếu một advisory bảo mật đòi nâng `amqp-client` trước khi có bản vá Spring Boot, ghi rõ lý do, kiểm tra tương thích với Spring AMQP, chạy integration test và đánh giá tác động của override.
5. Khi có thể, ưu tiên nâng bản vá của Spring Boot để nhận tập dependency đã được kiểm thử cùng nhau.
6. Đối với build production yêu cầu tái lập, cân nhắc dependency locking và quy trình duyệt thay đổi transitive dependencies.

**Đừng nhầm các loại version:** Spring Boot, Spring AMQP, RabbitMQ Java Client và RabbitMQ **broker** có vòng đời release riêng. Hỗ trợ quorum queue, stream, TLS và các tính năng broker còn phụ thuộc version/configuration của RabbitMQ; xem [RabbitMQ Versions](https://www.rabbitmq.com/docs/versions).

## 7. Kiểm tra dependency thực tế

### Maven

```bash
# In dependency tree, tập trung vào Spring Boot, Spring AMQP và RabbitMQ.
./mvnw dependency:tree -Dincludes=org.springframework.boot,org.springframework.amqp,com.rabbitmq

# Kiểm tra POM sau kế thừa parent và áp dụng dependency management.
./mvnw help:effective-pom

# Chạy build/test của project.
./mvnw test
```

Nếu dùng PowerShell trên Windows, lệnh wrapper tương ứng là `.\mvnw.cmd`. Nếu không có wrapper thì dùng Maven đã cài (`mvn`). Trong cây dependency, xác minh nhánh AMQP 0-9-1 có `spring-rabbit` và `com.rabbitmq:amqp-client`, không bị kéo về version lạ qua một dependency khác.

### Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-rabbit --configuration runtimeClasspath
./gradlew dependencyInsight --dependency amqp-client --configuration runtimeClasspath
./gradlew test
```

Trong PowerShell trên Windows, dùng `.\gradlew.bat`. `dependencyInsight` cho biết version nào được chọn và vì sao; giúp tìm constraint, BOM hoặc dependency đang ép version. Kiểm tra `testRuntimeClasspath` nếu lỗi chỉ xuất hiện khi chạy test.

**Nhận biết đúng starter:** Boot 4.2 có cả `spring-boot-starter-amqp` và `spring-boot-starter-rabbitmq`, nhưng chúng phục vụ **AMQP 1.0** và **AMQP 0-9-1** tương ứng. Chỉ thấy cái tên `amqp` trong dependency tree chưa đủ để kết luận ứng dụng có `RabbitTemplate`.

## 8. Tạo một ví dụ Spring Boot để xác nhận dependency

Với starter AMQP 0-9-1 đúng nhánh, Spring Boot auto-configure `ConnectionFactory` và `RabbitTemplate` khi không bị các bean do người dùng định nghĩa ghi đè. Spring AMQP cho phép khai báo queue, exchange và binding bằng bean; `RabbitAdmin` có thể khai báo các bean topology lên broker theo cơ chế khai báo của Spring AMQP.

### Cấu hình kết nối RabbitMQ

Ví dụ `application.yml` dùng cho môi trường lab:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: /
```

`guest/guest` mặc định thường chỉ hợp lệ qua loopback. Với Docker, máy khác hoặc production, hãy dùng user/vhost riêng và cấp quyền đúng nhu cầu; không hardcode mật khẩu thật vào source.

### Khai báo topology

```java
package com.example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue,
                          DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange).with(ROUTING_KEY);
    }
}
```

`DirectExchange` định tuyến theo routing key khớp chính xác. `durable=true` giữ khai báo topology qua restart, nhưng không tự đảm bảo mọi message đều được lưu bền vững. Nếu broker đã có exchange/queue trùng tên nhưng khác tham số, khai báo có thể thất bại bằng `PRECONDITION_FAILED`; hãy dùng tên riêng cho môi trường học tập.

### Publish bằng RabbitTemplate

```java
package com.example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderTopology.EXCHANGE,
                OrderTopology.ROUTING_KEY,
                "OrderCreated:" + orderId);
    }
}
```

Biên dịch đoạn code trên cho thấy **Spring AMQP API và auto-configuration** đã có mặt đúng dạng. Muốn kiểm chứng thực tế, hãy khởi động RabbitMQ lab, gọi `publishCreated("DH-42")` từ integration test/endpoint thử nghiệm, kiểm tra queue có message và consumer đọc được. Lời gọi `convertAndSend` trả về bình thường **không** có nghĩa consumer đã xử lý thành công.

Thêm starter mới chỉ là nền tảng để lập trình. Publisher confirms, returns, ack, prefetch, retry/backoff, DLX, quorum queue, bảo mật và monitoring đều cần thiết kế/cấu hình riêng. Không được suy rằng starter tự mang lại exactly-once hoặc tránh duplicate side effect.

## 9. Checklist nâng cấp Spring Boot 4.1 → 4.2

Giả sử project đang dùng:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Để **tiếp tục sử dụng RabbitMQ AMQP 0-9-1** khi nâng cấp:

1. Cập nhật Spring Boot parent/BOM và build plugin sang version 4.2 được chọn.
2. **Thay `spring-boot-starter-amqp` bằng `spring-boot-starter-rabbitmq`**; loại bỏ starter generic AMQP 1.0 nếu ứng dụng không cần nó.
3. Kiểm tra các import **auto-configuration** của Spring Boot: module `spring-boot-amqp` đã đổi thành `spring-boot-rabbitmq`; package `org.springframework.boot.amqp` đổi thành `org.springframework.boot.rabbitmq`. Các API Spring Rabbit `org.springframework.amqp.rabbit.core.RabbitTemplate` là phần thư viện khác.
4. Giữ cấu hình kết nối **`spring.rabbitmq.*`** cho nhánh classic như tài liệu Spring Boot 4.2 quy định.
5. Kiểm tra dependency tree/effective POM hoặc dependencyInsight; loại các override Spring AMQP/amqp-client cũ đã hết lý do tồn tại.
6. Chạy integration test trên broker lab: declare exchange/queue/binding, publish, route, confirms, consume, retry/dead-letter nếu có dùng.
7. Theo dõi lỗi classpath và auto-configuration khi thử nghiệm staging; bổ sung test cho các tùy chỉnh tự viết.

Không nên thực hiện “upgrade version” bằng cách chỉ thay `4.1` thành `4.2` rồi giữ nguyên starter cũ: **tên phụ thuộc không thay đổi nhưng chức năng đã thay đổi**.

## 10. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| Boot 4.2 không tạo `RabbitTemplate` hoặc `@RabbitListener` không hoạt động như dự kiến | Vẫn dùng `spring-boot-starter-amqp`, nay là generic AMQP 1.0 | Dùng `spring-boot-starter-rabbitmq` cho classic |
| Maven báo thiếu version starter | Chưa kế thừa Boot parent hoặc import BOM | Sử dụng parent hoặc import `spring-boot-dependencies` |
| Gradle không resolve dependency version | BOM/platform chưa nằm trong cấu hình liên quan hoặc thiếu Maven Central | Kiểm tra platform/plugin và `repositories` |
| `ClassNotFoundException` hoặc `NoSuchMethodError` | Override các thư viện khác version BOM hoặc có dependency xung đột | Phân tích effective POM/dependencyInsight, đồng bộ phiên bản |
| Có `RabbitTemplate` nhưng không kết nối RabbitMQ | Broker tắt, host/port/user/vhost sai, thiếu quyền hoặc TLS sai | Kiểm tra `spring.rabbitmq.*` và log broker |
| Topology bean tồn tại nhưng queue không được tạo | Broker chưa kết nối, thiếu quyền hoặc tài nguyên đã tồn tại với tham số không tương thích | Kiểm tra RabbitAdmin, quyền và định nghĩa topology |
| Compile thành công nhưng queue không có message | Routing key/binding sai hoặc chưa xử lý confirms/returns | Kiểm tra broker, topology và kết quả publish |
| Sau nâng Boot 4.2 code import bị lỗi | Lớp auto-config thuộc package Spring Boot AMQP cũ | Cập nhật theo Spring Boot 4.2 release notes |
| App vô tình dùng hai starter cho hai giao thức | Sao chép dependency từ nhiều hướng dẫn thuộc nhiều nhánh | Xác định giao thức mục tiêu và kiểm tra dependency tree |

## 11. Bài tập thực hành

**Bài 1 — Maven nhánh cũ:** Tạo project Spring Boot 3.x với `spring-boot-starter-amqp`. Chạy `dependency:tree`, xác nhận có `spring-rabbit` và `amqp-client` dù không khai báo version trực tiếp.

**Bài 2 — Maven Boot 4.2:** Tạo project `spring-boot-starter-rabbitmq`. Biên dịch `OrderTopology` và `OrderEventPublisher` ở mục 8. Giải thích tại sao cùng project dùng `spring-boot-starter-amqp` lại mang ý nghĩa AMQP khác.

**Bài 3 — BOM và parent:** So sánh dùng Spring Boot parent với parent nội bộ + import BOM. Nêu phần nào quản lý version thư viện, phần nào quản lý plugin và build.

**Bài 4 — Gradle:** Dùng `platform(BOM_COORDINATES)` trong `build.gradle.kts`; chạy `dependencyInsight --dependency spring-rabbit` và `--dependency amqp-client`. Ghi lại version thực tế và nguồn constraints.

**Bài 5 — Kết nối broker lab:** Cấu hình `spring.rabbitmq.*`, tạo exchange/queue/binding rồi gửi một `OrderCreated:DH-42`. Kiểm tra queue qua consumer hoặc RabbitMQ Management UI.

**Bài 6 — Tình huống nâng cấp:** Đưa ví dụ POM Boot 4.1 có `spring-boot-starter-amqp` sang Boot 4.2 **mà vẫn dùng AMQP 0-9-1**. Chỉ ra thay đổi bắt buộc ở starter và những kiểm tra cần thực hiện trước deploy.

### Tiêu chí hoàn thành

- [ ] Phân biệt rõ tên `spring-boot-starter-amqp` trước và sau Spring Boot 4.2.
- [ ] Chọn đúng starter theo protocol và version Spring Boot.
- [ ] Quản lý dependencies qua parent/BOM, không tự trộn version của Spring AMQP và client.
- [ ] Kiểm tra version thực tế bằng dependency tree/dependencyInsight.
- [ ] Biên dịch được topology và publisher với `RabbitTemplate`.
- [ ] Chạy thử broker lab để phân biệt build thành công với publish/consume thành công.

## Câu hỏi tự kiểm tra

1. Vì sao Spring Boot 4.2 không thể giữ nguyên `spring-boot-starter-amqp` nếu ứng dụng cần `RabbitTemplate` classic?
2. Khi nào cần `spring-boot-starter-amqp-rabbitmq` thay vì `spring-boot-starter-rabbitmq`?
3. Vì sao có starter không đồng nghĩa broker RabbitMQ đã chạy?
4. Maven `dependencyManagement` khác gì `dependencies`? Import BOM có tự thêm `spring-rabbit` không?
5. Dùng `spring-boot-starter-parent` khác gì import BOM trong POM có parent nội bộ?
6. Spring Boot BOM có bảo đảm không bao giờ có xung đột version không? Tại sao vẫn cần xem dependency tree?
7. Khi nào nên override riêng `amqp-client` và cần kiểm thử gì?
8. Tại sao `RabbitTemplate.convertAndSend(...)` không bảo đảm consumer đã xử lý xong?

## Tài liệu tham khảo

- [Spring Boot 4.2 Release Notes — AMQP 0.9 Support Moved](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes)
- [Spring Boot AMQP — phân biệt AMQP 0-9-1 và 1.0](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot 4.0 AMQP — starter trước khi đổi tên](https://docs.spring.io/spring-boot/4.0/reference/messaging/amqp.html)
- [Spring Boot — Build Systems and Dependency Management](https://docs.spring.io/spring-boot/reference/using/build-systems.html)
- [Spring Boot Gradle Plugin — Managing Dependencies](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html)
- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
- [RabbitMQ — Versions](https://www.rabbitmq.com/docs/versions)

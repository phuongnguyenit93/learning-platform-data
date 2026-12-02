# Tích hợp Spring Boot với hợp đồng JSON có phiên bản

## 1. Mục tiêu thực hành và câu chuyện nghiệp vụ

Một hệ thống thương mại điện tử có `Order Service` ghi nhận đơn hàng và phát sự kiện `OrderCreated`. `Inventory Service` nhận sự kiện từ RabbitMQ để tạo bản chiếu đơn hàng phục vụ nghiệp vụ tồn kho. Hai dịch vụ được triển khai độc lập: trong một giai đoạn, producer có thể phát JSON phiên bản 2 trong khi consumer cũ vẫn đang chạy phiên bản hỗ trợ JSON phiên bản 1.

Một bản cập nhật API có thể khiến message không đọc được, ví dụ producer đổi tên `totalMinor` thành `totalAmount` hoặc đổi đơn vị tiền mà không thông báo. Tương tự, một consumer chỉ chấp nhận đúng một phiên bản sẽ thất bại khi phải xử lý messages cũ còn tồn đọng trong queue sau khi nâng cấp.

**Yêu cầu thực hành:** thiết kế một **hợp đồng JSON có phiên bản**, phát event qua Spring Boot/RabbitMQ, xác nhận broker đã xử lý publish, kiểm soát định tuyến, chuẩn hóa các phiên bản ở consumer và lưu kết quả **đúng một lần ở tầng nghiệp vụ** dù có redelivery.

Bài thuộc chương **Thực hành tổng hợp** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module tập trung vào hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-letter queues (DLQ), quorum queues, giới hạn tải, bảo mật và vận hành cluster.

### Kết quả cần đạt

1. Chạy một lab gồm RabbitMQ, PostgreSQL và ứng dụng Spring Boot.
2. Đọc/viết message `OrderCreated` theo **hợp đồng JSON v1 và v2** có version nằm trong envelope.
3. Giữ nguyên các trường bắt buộc, thêm trường tùy chọn theo nguyên tắc tương thích ngược; xử lý messages v1 sau khi consumer đã nâng cấp.
4. Khai báo topology gồm exchange, routing key, quorum main queue, DLX và DLQ.
5. Gửi JSON bytes với `contentType=application/json`; bật correlated publisher confirms và `mandatory` returns.
6. Consumer kiểm tra version/schema rồi chuẩn hóa về một domain model, commit DB và cho container ACK sau khi xử lý thành công.
7. Dùng unique constraint trong PostgreSQL chống xử lý trùng một logical event sau retry/redelivery.
8. Tái hiện schema không được hỗ trợ, sai routing key, DB failure, duplicate delivery, DLQ, sau đó điều tra bằng logs và metrics.
9. Viết test compatibility, integration test có timeouts và checklist rollout producer/consumer.

> **Phạm vi:** đây là lab độc lập. Ví dụ Docker Compose dùng một RabbitMQ node để dễ học; việc khai báo queue kiểu quorum không tự tạo ra độ sẵn sàng cao khi broker chỉ có một node. Không dùng lab làm mẫu production HA hoặc tuyên bố exactly-once delivery.

## 2. Kiến trúc mục tiêu: version nằm ở hợp đồng, không ở tên Java class

```mermaid
flowchart LR
    H["HTTP POST /lab/orders"] --> P["Spring Boot publisher"]
    P --> R["RabbitTemplate + CorrelationData"]
    R --> X["topic exchange: demo.orders.events"]
    X -->|"order.created"| Q["quorum queue: demo.inventory.order-created"]
    Q --> C["Spring @RabbitListener"]
    C --> V["EventCodec: validate v1/v2, normalize"]
    V --> DB["PostgreSQL: processed_event + inventory_order"]
    Q -->|"reject without requeue"| DX["DLX: demo.orders.dlx"]
    DX --> DQ["DLQ: demo.inventory.failed"]
    R -. "ACK/NACK/RETURN" .-> L["App logs + metrics"]
    C -. "received/committed/failed" .-> L
```

**Chú ý phân biệt sáu mốc:**

| Mốc | Bằng chứng | Không khẳng định |
| --- | --- | --- |
| HTTP trả `202 Accepted` | Ứng dụng đã chấp nhận lời gọi/attempt theo code. | Broker hoặc consumer đã hoàn thành nghiệp vụ. |
| `RabbitTemplate.send` trả về | Client gọi API gửi không ném exception đồng bộ. | Confirm ACK đã tới. |
| Publisher confirm ACK | Broker xác nhận xử lý publish theo semantics queue/exchange. | Message đã đến **đúng queue nghiệp vụ** hoặc DB đã commit. |
| `basic.return` khi `mandatory=true` | Không route tới queue phù hợp theo topology hiện tại. | Broker nhất thiết gửi confirm NACK; có thể ACK kèm return. |
| Consumer `@RabbitListener` nhận | Broker đã giao delivery. | DB đã commit, ACK đã gửi/đến broker. |
| PostgreSQL transaction commit | Business projection được lưu bền vững. | Broker đã nhận consumer ACK; message vẫn có thể redeliver. |

### 2.1. Một event logic có thể có nhiều lần phát

`eventId` là ID ổn định của sự kiện, còn `attemptId` là ID của **một lần publish**. Nếu connection mất trước khi confirm đến client, trạng thái là **UNKNOWN**: broker có thể đã ghi message, hoặc chưa. Một lần retry phải giữ cùng `eventId` nhưng có `attemptId` mới; phía consumer dùng database unique key để bỏ qua side effect trùng.

Ví dụ:

```text
eventId=80bc60e5-bab4-46c4-886c-af28147efac7
  attemptId=a1 -> confirm không tới client (UNKNOWN)
  attemptId=a2 -> confirm ACK

Queue có thể giao eventId đó một hoặc hai lần.
Processed-event ledger chỉ có một row cho (inventory, eventId).
```

## 3. Hợp đồng JSON: envelope ổn định, payload có version

Chọn message có hai lớp:

- **Envelope**: `eventId`, `eventType`, `schemaVersion`, `occurredAt`, `payload`. Những trường này không đổi tên trong cùng event family.
- **Payload**: fields thuộc nghiệp vụ, có thể phát triển theo phiên bản nhưng phải tuân quy tắc compatibility.

Không dùng tên Java package hoặc fully qualified class name như `com.company.orders.OrderCreatedV2` làm public cross-service contract. Producer và consumer có thể được viết ở ngôn ngữ khác Java; JSON schema/event definition phải đứng độc lập với object mapper.

### 3.1. Hợp đồng v1

```json
{
  "eventId": "80bc60e5-bab4-46c4-886c-af28147efac7",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T09:00:00Z",
  "payload": {
    "orderId": "ORD-1001",
    "totalMinor": 129900,
    "currency": "VND"
  }
}
```

`totalMinor` là **số nguyên ở đơn vị nhỏ nhất được hợp đồng quy định**. Bài dùng tên tổng quát `totalMinor` và ví dụ `VND`; không dùng `double`/`float` cho số tiền. Tiền VND không có phần thập phân trong đơn vị thông thường; nếu chọn currency khác cần thống nhất số chữ số thập phân theo bảng currency và accounting contract, **không** tùy ý chia mọi `totalMinor` cho 100.

### 3.2. Hợp đồng v2: thêm trường tùy chọn

```json
{
  "eventId": "8095da98-d3be-4dc1-9f8b-74b7f4e97e15",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "occurredAt": "2026-11-28T09:01:00Z",
  "payload": {
    "orderId": "ORD-1002",
    "totalMinor": 189000,
    "currency": "VND",
    "salesChannel": "MOBILE"
  }
}
```

v2 **giữ nguyên** `orderId`/`totalMinor`/`currency`, chỉ thêm `salesChannel` tùy chọn. Khi producer cũ chưa có trường này, consumer mới chuẩn hóa thành `UNKNOWN`. Từ “tùy chọn” phải có ý nghĩa nghiệp vụ: downstream không được dựa vào `salesChannel` để quyết định tính phí hoặc trừ kho nếu chưa định nghĩa trường hợp thiếu.

### 3.3. Bảng contract field

| JSON path | Type | Bắt buộc v1 | Bắt buộc v2 | Quy tắc |
| --- | --- | --- | --- | --- |
| `eventId` | UUID string | Có | Có | Sinh một lần cho event logic, giữ qua retries. |
| `eventType` | string | Có | Có | Giá trị cố định `OrderCreated`. |
| `schemaVersion` | integer | Có | Có | Chấp nhận 1 hoặc 2 trong consumer lab. |
| `occurredAt` | RFC 3339/ISO-8601 UTC timestamp | Có | Có | Thời điểm event nghiệp vụ được tạo, không phải lúc consumer ACK. |
| `payload.orderId` | nonblank string | Có | Có | ID đơn hàng, độ dài có giới hạn. |
| `payload.totalMinor` | nonnegative integer 64-bit | Có | Có | Đơn vị tiền đã thống nhất; không đổi semantic. |
| `payload.currency` | 3 chữ cái in hoa | Có | Có | Mã currency (ISO 4217 theo business contract). |
| `payload.salesChannel` | string | Không có | Không | Nếu thiếu: `UNKNOWN`; demo cho `WEB`, `MOBILE` hoặc `UNKNOWN`. |

### 3.4. Điều gì là tương thích và điều gì là phá vỡ?

| Thay đổi | Mức tương thích | Cách xử lý |
| --- | --- | --- |
| Thêm `salesChannel` **tùy chọn**, có default và old readers bỏ qua unknown fields. | Có thể backward-compatible **ở cấu trúc payload**. | Còn phải kiểm tra old consumer có cho phép `schemaVersion=2` không; reader v1 strict sẽ reject v2. |
| Thêm field bắt buộc mà old consumers không hiểu. | Có thể phá vỡ old consumers. | Phải thiết kế rollout/contract mới, không âm thầm đưa vào. |
| Đổi `totalMinor` từ integer thành chuỗi `"189000"`. | Breaking cho typed consumers. | Dùng version mới và migration/upcaster rõ ràng. |
| Đổi đơn vị từ minor units sang major units nhưng giữ tên field. | Breaking **ngữ nghĩa** ngay cả khi JSON type không đổi. | Không làm; tạo field/event contract mới có semantic khác. |
| Đổi `OrderCreated` thành `CreatedOrder`. | Breaking routing/dispatch. | Quản lý riêng event type/version và consumer contract tests. |
| Xóa `currency` khỏi payload. | Breaking vì là field bắt buộc. | Chỉ sau deprecation có lộ trình, hoặc phát event type/version khác. |
| Thay `occurredAt` từ UTC string thành epoch seconds. | Breaking về type/semantics. | Làm rõ và version hóa; test cả format lẫn timezone. |

Không mặc định tất cả JSON deserializers đều bỏ qua unknown fields. Với Jackson typed DTO, `FAIL_ON_UNKNOWN_PROPERTIES` phải được thiết lập/tương thích theo mục tiêu. Trong bài, consumer kiểm tra fields quan trọng qua `JsonNode`, do đó có thể bỏ qua fields chưa biết nhưng **không được bỏ qua phiên bản chưa hỗ trợ**.

**Phân biệt hai kiểu compatibility:** v2 có thể là phần mở rộng JSON an toàn khi chỉ xét fields, nhưng **old consumer chỉ hỗ trợ `schemaVersion=1` sẽ không tự chấp nhận `schemaVersion=2`**. Vì thế quy trình triển khai an toàn ở bài là **upgrade tất cả consumers hỗ trợ v1+v2 trước, rồi mới bật producer v2**; không dựa vào `additionalProperties:true` để che lấp version gating.

## 4. JSON Schema dùng trong code review và CI

JSON Schema làm hợp đồng độc lập với Java; dưới đây dùng draft 2020-12, ở mức minh họa cho validation và compatibility tests. Khi đưa vào pipeline nên lưu định nghĩa versioned trong contract repository/schema registry phù hợp, có cơ chế phát hành/giám sát breaking changes.

### 4.1. Schema v1

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/events/OrderCreated/v1.json",
  "type": "object",
  "required": ["eventId", "eventType", "schemaVersion", "occurredAt", "payload"],
  "properties": {
    "eventId": { "type": "string", "format": "uuid" },
    "eventType": { "const": "OrderCreated" },
    "schemaVersion": { "const": 1 },
    "occurredAt": { "type": "string", "format": "date-time" },
    "payload": {
      "type": "object",
      "required": ["orderId", "totalMinor", "currency"],
      "properties": {
        "orderId": { "type": "string", "minLength": 1, "maxLength": 120 },
        "totalMinor": { "type": "integer", "minimum": 0 },
        "currency": { "type": "string", "pattern": "^[A-Z]{3}$" }
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": true
}
```

### 4.2. Schema v2

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/events/OrderCreated/v2.json",
  "type": "object",
  "required": ["eventId", "eventType", "schemaVersion", "occurredAt", "payload"],
  "properties": {
    "eventId": { "type": "string", "format": "uuid" },
    "eventType": { "const": "OrderCreated" },
    "schemaVersion": { "const": 2 },
    "occurredAt": { "type": "string", "format": "date-time" },
    "payload": {
      "type": "object",
      "required": ["orderId", "totalMinor", "currency"],
      "properties": {
        "orderId": { "type": "string", "minLength": 1, "maxLength": 120 },
        "totalMinor": { "type": "integer", "minimum": 0 },
        "currency": { "type": "string", "pattern": "^[A-Z]{3}$" },
        "salesChannel": { "type": "string", "enum": ["WEB", "MOBILE", "UNKNOWN"] }
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": true
}
```

**Chi tiết quan trọng:** `format: "uuid"`/`"date-time"` có thể chỉ được validator coi là annotation nếu không bật **format assertion** theo JSON Schema implementation. Code consumer ở phần sau vẫn parse UUID/Instant và kiểm tra kiểu dữ liệu, không phụ thuộc duy nhất vào khai báo `format`. `https://schemas.example.test` là ID minh họa, không phải schema service thật.

### 4.3. Registry/versioning convention

Đề xuất quản lý:

```text
event family: OrderCreated
logical event type: OrderCreated
subject / contract key: orders.OrderCreated
schema versions:
  1 -> immutable v1 JSON Schema
  2 -> immutable v2 JSON Schema
compatibility policy:
  additive optional fields only for a compatible evolution
  breaking semantic change requires explicit migration/new contract
retention:
  support v1 until all old queues/backlogs/replay windows expire safely
owner:
  order domain team, consumer owners jointly approve
```

Không có schema registry built-in bắt buộc trong RabbitMQ AMQP 0-9-1. Nếu dùng Confluent/Apicurio/custom registry, phải chỉ rõ transport, auth, schema ID và caching/version compatibility; không giả định RabbitMQ sẽ validate JSON giúp ứng dụng.

## 5. Chuẩn bị môi trường: RabbitMQ và PostgreSQL riêng trong lab

**Yêu cầu:** JDK 17 trở lên, Maven 3.9+, Docker/Compose, công cụ `curl`, trình biên tập. Ví dụ dùng Spring Boot 3.5.x/Spring AMQP 3.x; chọn **một patch release cụ thể đã được tổ chức phê duyệt**. Trong `pom.xml` minh họa bên dưới pin `3.5.0` để cấu hình có tính tái lập, không có nghĩa đây là patch release mới nhất hoặc lựa chọn production.

### 5.1. `compose.yaml`

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-contract-lab
    environment:
      RABBITMQ_DEFAULT_USER: ${RABBITMQ_USER:?required}
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_PASSWORD:?required}
      RABBITMQ_DEFAULT_VHOST: orders
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbit-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "check_running"]
      interval: 10s
      timeout: 5s
      retries: 12

  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: rabbitdemo
      POSTGRES_USER: ${PG_USER:?required}
      POSTGRES_PASSWORD: ${PG_PASSWORD:?required}
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - pg-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 5s
      retries: 15

volumes:
  rabbit-data:
  pg-data:
```

Tất cả port bindings ở đây chỉ trên loopback của Docker host. Không mở `15672` public để tiện debug. Docker image `rabbitmq:4-management` là ví dụ thực hành, không phải image/digest đã được security scan/pin cho production. RabbitMQ chỉ có **một node**; queue có type quorum vẫn không có replica dự phòng.

Tạo file environment dành riêng cho lab, **không commit** vào Git:

```dotenv
RABBITMQ_USER=lab_operator
RABBITMQ_PASSWORD=replace-with-a-unique-local-secret
PG_USER=lab_user
PG_PASSWORD=replace-with-another-local-secret
```

Giữ `.env` trong `.gitignore`. Mật khẩu ví dụ phía trên là placeholder **phải thay thế**, không phải thông tin đăng nhập dùng chung. Với Docker volume đã tồn tại, thay các biến `RABBITMQ_DEFAULT_*` hoặc `POSTGRES_*` trong Compose không tự đổi account/password/database đã bootstrap.

### 5.2. Khởi động và kiểm tra

```bash
docker compose up -d
docker compose ps

# Read-only diagnostics trong container lab.
docker compose exec rabbitmq rabbitmq-diagnostics -q check_running
docker compose exec rabbitmq rabbitmqctl list_vhosts

# Dùng cùng biến môi trường từ terminal, hoặc nhập password an toàn.
# Quản trị UI local: http://127.0.0.1:15672
```

Nếu ứng dụng Spring Boot chạy trực tiếp trên host, AMQP là `localhost:5672` và PostgreSQL `localhost:5432`. Nếu chạy ứng dụng trong **cùng Compose network**, hostnames là `rabbitmq` và `postgres`, không dùng `localhost` để trỏ sang container khác.

**Không chạy** `docker compose down -v` trên môi trường chia sẻ: tùy lệnh đó có thể xóa volumes và dữ liệu RabbitMQ/PostgreSQL. Khi muốn làm mới lab, chỉ dọn volumes bạn sở hữu và đã xác nhận không cần dữ liệu nữa.

## 6. Tạo dự án Spring Boot

Một ứng dụng Spring Boot duy nhất đóng vai publisher và consumer trong lab để giảm cấu hình; production nên tách ownership, deployment và credentials cho từng service.

### 6.1. Cấu trúc thư mục minh họa

```text
rabbit-contract-lab/
  pom.xml
  compose.yaml
  .env                    # local only, gitignored
  src/main/resources/
    application.yml
    schema.sql
  src/main/java/com/example/rabbitcontract/
    RabbitContractApplication.java
    MessagingTopology.java
    OrderContract.java
    OrderEventCodec.java
    OrderPublisher.java
    OrderController.java
    InventoryProjectionService.java
    InventoryListener.java
  src/test/java/com/example/rabbitcontract/
    OrderEventCodecTest.java
    RabbitContractIntegrationTest.java
```

### 6.2. `pom.xml`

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
    <artifactId>rabbit-contract-lab</artifactId>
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
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-validation</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-jdbc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
            <scope>runtime</scope>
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
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>rabbitmq</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>postgresql</artifactId>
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

Nếu dùng Gradle, yêu cầu học thuật không thay đổi; cần các dependencies Spring AMQP, Jackson, JDBC, PostgreSQL, test và metrics tương ứng. Không hardcode một Jackson version khác BOM Spring Boot trừ khi đã xác minh compatibility.

### 6.3. `RabbitContractApplication.java`

```java
package com.example.rabbitcontract;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class RabbitContractApplication {
    public static void main(String[] args) {
        SpringApplication.run(RabbitContractApplication.class, args);
    }
}
```

### 6.4. `application.yml`

```yaml
server:
  port: 8080
spring:
  application:
    name: rabbit-contract-lab
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: orders
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
  datasource:
    url: jdbc:postgresql://${PG_HOST:localhost}:${PG_PORT:5432}/rabbitdemo
    username: ${PG_USER}
    password: ${PG_PASSWORD}
  sql:
    init:
      mode: always
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

**Giải thích cấu hình reliability:** `publisher-confirm-type: correlated` và `mandatory: true`/`publisher-returns: true` cho phép phân biệt broker ACK với unroutable. Spring `acknowledge-mode: auto` là ACK **do listener container quản lý sau handler thành công**, **không** phải AMQP `autoAck=true`; `default-requeue-rejected: false` tránh requeue vô hạn khi handler throw, với DLX phù hợp message sẽ được dead-letter. Phần lab cơ bản **chưa có retry backoff**; phần sau hướng dẫn bổ sung bounded retry.

Các secrets phải được cung cấp qua env hoặc secrets manager; các endpoints `/actuator/prometheus`/`/actuator/health` cần security policy riêng trong production. Khi chạy Spring application trên host và dùng Compose `.env`, Docker Compose **không tự export các biến đó vào shell đang chạy `mvn`**; phải export/cấp env vars cho process Spring theo cách an toàn của shell/IDE.

## 7. Khai báo RabbitMQ topology có exchange, quorum queue và DLQ

File `MessagingTopology.java`:

```java
package com.example.rabbitcontract;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MessagingTopology {
    public static final String EXCHANGE = "demo.orders.events";
    public static final String ROUTING_KEY = "order.created";
    public static final String MAIN_QUEUE = "demo.inventory.order-created";
    public static final String DLX = "demo.orders.dlx";
    public static final String DLQ = "demo.inventory.failed";
    public static final String DLQ_KEY = "order.created.failed";

    @Bean
    TopicExchange orderEvents() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    DirectExchange deadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue mainQueue() {
        return QueueBuilder.durable(MAIN_QUEUE)
                .quorum()
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DLQ_KEY)
                .build();
    }

    @Bean
    Queue failedQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding mainBinding(
            @Qualifier("mainQueue") Queue queue,
            @Qualifier("orderEvents") TopicExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(ROUTING_KEY);
    }

    @Bean
    Binding failedBinding(
            @Qualifier("failedQueue") Queue queue,
            @Qualifier("deadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DLQ_KEY);
    }
}
```

Spring AMQP `RabbitAdmin` có thể declare các `@Bean` khi app kết nối broker với quyền phù hợp. **Trong production**, topology owner/IaC/Operator nên quản lý definitions; producer không cần `configure` và tránh auto-declare bằng account runtime. Thay queue từ classic sang quorum **không thể** thực hiện bằng cách khai báo trùng tên với arguments mới; có thể gây `PRECONDITION_FAILED`, cần migration có kiểm soát.

### 7.1. Ý nghĩa của quorum queue trong lab

- `.quorum()` chọn queue type `quorum`; điều này khác với classic queue durable.
- Một RabbitMQ node trong Compose chỉ tạo **một quorum voting member**, không chịu được node failure.
- Quorum replicated majority chỉ có ý nghĩa với cluster đủ nodes và replica placement đúng; không suy từ `QueueBuilder.quorum()` là hệ thống production HA.
- Dead-letter exchange không tự bảo đảm message luôn được lưu trong DLQ khi đích hỏng. Quorum queue có hỗ trợ dead-lettering at-least-once theo **điều kiện version/policy/overflow strategy**, không bật mặc định bởi riêng `deadLetterExchange(...)`.
- `x-dead-letter-exchange` trong queue arguments giúp lab tự chứa. Production nên cân nhắc RabbitMQ policies/operator policies để quản trị linh hoạt, tránh hardcoded arguments khó đổi.

### 7.2. Kiểm tra topology chỉ đọc

```bash
docker compose exec rabbitmq rabbitmqctl list_queues -p orders \
  name type durable messages_ready messages_unacknowledged consumers

docker compose exec rabbitmq rabbitmqctl list_exchanges -p orders name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings -p orders
```

Những lệnh dùng sau khi app khởi tạo topology. Nếu lỗi `ACCESS_REFUSED`, kiểm tra account/vhost/permissions. Nếu queue/exchange tồn tại nhưng không đúng type/arguments, **không xóa resource để “fix cho nhanh”** vì có thể mất messages.

## 8. Xây dựng model và codec hỗ trợ JSON v1/v2

### 8.1. `OrderContract.java`

```java
package com.example.rabbitcontract;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.PositiveOrZero;
import java.time.Instant;

public final class OrderContract {
    private OrderContract() {}

    public record NewOrderRequest(
            @NotBlank String orderId,
            @PositiveOrZero long totalMinor,
            @Pattern(regexp = "[A-Z]{3}") String currency,
            @Min(1) @Max(2) int schemaVersion,
            String salesChannel) {}

    public record PayloadV1(String orderId, long totalMinor, String currency) {}

    public record PayloadV2(
            String orderId, long totalMinor,
            String currency, String salesChannel) {}

    public record Envelope(
            String eventId,
            String eventType,
            int schemaVersion,
            Instant occurredAt,
            JsonNode payload) {}

    public record NormalizedOrder(
            String eventId,
            String orderId,
            long totalMinor,
            String currency,
            String salesChannel,
            Instant occurredAt,
            int sourceSchemaVersion) {}
}
```

Đây là **wire contract model** và **normalized internal model** tách biệt. Consumer chỉ phụ thuộc `NormalizedOrder` sau khi parsing/validation; nó không tạo hai hệ thống xử lý nghiệp vụ riêng cho v1 và v2. Bean Validation tại HTTP boundary là tuyến đầu; **consumer vẫn phải validate JSON**, bởi messages có thể đến từ producer khác, DLQ replay hoặc nguồn không đi qua HTTP controller.

### 8.2. `OrderEventCodec.java`: tạo JSON, kiểm tra và chuẩn hóa

```java
package com.example.rabbitcontract;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
public class OrderEventCodec {
    private static final int MAX_BYTES = 64 * 1024;
    private static final Set<String> CHANNELS =
            Set.of("WEB", "MOBILE", "UNKNOWN");

    private final ObjectMapper mapper;

    public OrderEventCodec(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public OrderContract.Envelope create(
            OrderContract.NewOrderRequest request,
            String eventId, Instant occurredAt) {
        if (request.orderId() == null || request.orderId().isBlank()
                || request.orderId().length() > 120
                || request.totalMinor() < 0
                || request.currency() == null
                || !request.currency().matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid order contract");
        }

        JsonNode payload;
        if (request.schemaVersion() == 1) {
            if (request.salesChannel() != null) {
                throw new IllegalArgumentException(
                        "salesChannel is not defined in v1");
            }
            payload = mapper.valueToTree(new OrderContract.PayloadV1(
                    request.orderId(), request.totalMinor(), request.currency()));
        } else if (request.schemaVersion() == 2) {
            String channel = request.salesChannel() == null
                    ? "UNKNOWN" : request.salesChannel();
            if (!CHANNELS.contains(channel)) {
                throw new IllegalArgumentException("Invalid salesChannel");
            }
            payload = mapper.valueToTree(new OrderContract.PayloadV2(
                    request.orderId(), request.totalMinor(),
                    request.currency(), channel));
        } else {
            throw new IllegalArgumentException("Unsupported schemaVersion");
        }

        return new OrderContract.Envelope(
                eventId, "OrderCreated", request.schemaVersion(),
                occurredAt, payload);
    }

    public byte[] encode(OrderContract.Envelope envelope) {
        try {
            byte[] bytes = mapper.writeValueAsBytes(envelope);
            if (bytes.length > MAX_BYTES) {
                throw new IllegalArgumentException("Event exceeds size limit");
            }
            return bytes;
        } catch (JsonProcessingException error) {
            throw new IllegalArgumentException("Cannot encode event", error);
        }
    }

    public OrderContract.NormalizedOrder decode(byte[] body) {
        if (body == null || body.length == 0 || body.length > MAX_BYTES) {
            throw new InvalidContractException("Empty or oversized JSON event");
        }

        try {
            JsonNode root = mapper.readTree(body);
            if (root == null || !root.isObject()) {
                throw new InvalidContractException("JSON root must be object");
            }

            String eventId = text(root, "eventId", 36);
            UUID.fromString(eventId);
            String eventType = text(root, "eventType", 64);
            if (!"OrderCreated".equals(eventType)) {
                throw new InvalidContractException("Unsupported eventType");
            }

            JsonNode versionNode = root.get("schemaVersion");
            if (versionNode == null || !versionNode.isInt()) {
                throw new InvalidContractException("schemaVersion must be integer");
            }
            int version = versionNode.intValue();
            if (version != 1 && version != 2) {
                throw new InvalidContractException("Unsupported schemaVersion");
            }

            String timestamp = text(root, "occurredAt", 64);
            if (!timestamp.endsWith("Z")) {
                throw new InvalidContractException("occurredAt must use UTC Z");
            }
            Instant occurredAt = Instant.parse(timestamp);

            JsonNode payload = root.get("payload");
            if (payload == null || !payload.isObject()) {
                throw new InvalidContractException("payload must be object");
            }
            String orderId = text(payload, "orderId", 120);
            String currency = text(payload, "currency", 3);
            if (!currency.matches("[A-Z]{3}")) {
                throw new InvalidContractException("Invalid currency");
            }
            JsonNode amount = payload.get("totalMinor");
            if (amount == null || !amount.isIntegralNumber()
                    || !amount.canConvertToLong() || amount.longValue() < 0) {
                throw new InvalidContractException("Invalid totalMinor");
            }

            // Upcast v1 -> one normalized model.
            String channel = "UNKNOWN";
            if (version == 2 && payload.has("salesChannel")) {
                channel = text(payload, "salesChannel", 32);
                if (!CHANNELS.contains(channel)) {
                    throw new InvalidContractException("Invalid salesChannel");
                }
            }

            return new OrderContract.NormalizedOrder(
                    eventId, orderId, amount.longValue(), currency,
                    channel, occurredAt, version);
        } catch (InvalidContractException error) {
            throw error;
        } catch (Exception error) {
            // Không chép raw JSON/PII vào logs hoặc exception message.
            throw new InvalidContractException("Malformed event contract", error);
        }
    }

    private static String text(JsonNode parent, String field, int maxLength) {
        JsonNode value = parent.get(field);
        if (value == null || !value.isTextual()) {
            throw new InvalidContractException("Missing/invalid " + field);
        }
        String result = value.textValue();
        if (result.isBlank() || result.length() > maxLength) {
            throw new InvalidContractException("Invalid length: " + field);
        }
        return result;
    }

    public static class InvalidContractException extends RuntimeException {
        public InvalidContractException(String message) {
            super(message);
        }

        public InvalidContractException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

**Tại sao cần codec thay vì deserialize thẳng v2 DTO?**

- Messages v1 có thể nằm trong backlog, retry queue, DLQ hoặc được replay nhiều ngày sau rollout; consumer mới phải tiếp tục hiểu v1.
- `schemaVersion=3` chưa biết **không** được âm thầm parse như v2 hoặc bỏ qua; đưa vào terminal DLQ/quarantine và cảnh báo contract mismatch.
- Typed Java record v2 có thể đổi field/constructor; decode trực tiếp làm lỗi chuyển đổi xảy ra trước khi listener xử lý/log `eventId`. Raw `Message` + codec cho phép log lý do validation có kiểm soát.
- Checks về type, length, amount integer, timestamp UTC và payload size tránh chuyển dữ liệu sai ngữ nghĩa sâu vào database.
- `JsonNode` có thể bỏ qua **additional fields** theo cách có chủ đích; khi business cần field mới thì phải có kế hoạch version/migration chứ không đổi nghĩa các field cũ.

### 8.3. Một điểm quan trọng khi versioned schema có phần dư

Các schemas ở mục 4 cho phép `additionalProperties` để old readers có thể bỏ qua field mới. Đổi lại, nếu producer gõ nhầm `totalMniro`, validator phải báo **thiếu `totalMinor` bắt buộc**, không được tự coi là 0. Ở codec, `payload.get("totalMinor")` kiểm tra tồn tại và kiểu; đây là cách tránh silent semantic corruption.

Với trường `salesChannel` v2, nếu không có giá trị: normalize `UNKNOWN`; nếu giá trị có nhưng sai kiểu hoặc ngoài enum: reject. Sự khác biệt giữa **missing optional** và **invalid supplied value** phải được test.

### 8.4. Giữ source version để quan sát và deprecate

`NormalizedOrder.sourceSchemaVersion` không điều khiển business logic chính, nhưng hữu ích cho metrics và kế hoạch loại bỏ v1:

```text
consumed(OrderCreated, schemaVersion=1) -> normalized.salesChannel=UNKNOWN
consumed(OrderCreated, schemaVersion=2) -> normalized.salesChannel=MOBILE/WEB/UNKNOWN
consumed(OrderCreated, schemaVersion=3) -> contract error, terminal DLQ
```

Chỉ label `schemaVersion` là một tập giá trị nhỏ cho metrics; không đưa `eventId` vào Prometheus labels vì cardinality có thể tăng không giới hạn.

## 9. Publisher: phát JSON bytes và theo dõi broker confirm

Chọn gửi `Message` chứa **bytes JSON do chính codec tạo** thay vì gắn tên Java DTO vào RabbitMQ type headers. Cách này giúp consumer đọc payload độc lập với class name của producer và tránh lệ thuộc cách `Jackson2JsonMessageConverter` ánh xạ type. Có thể dùng converter JSON trong ứng dụng khác, nhưng phải thống nhất hợp đồng content type, schema version và trusted type mapping.

### 9.1. `OrderPublisher.java`

```java
package com.example.rabbitcontract;

import java.time.Instant;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private static final Logger log = LoggerFactory.getLogger(OrderPublisher.class);

    private final RabbitTemplate rabbitTemplate;
    private final OrderEventCodec codec;

    public OrderPublisher(RabbitTemplate rabbitTemplate, OrderEventCodec codec) {
        this.rabbitTemplate = rabbitTemplate;
        this.codec = codec;
    }

    public record PublishReceipt(String eventId, String attemptId) {}

    public PublishReceipt publish(OrderContract.NewOrderRequest request) {
        String eventId = UUID.randomUUID().toString();
        OrderContract.Envelope envelope =
                codec.create(request, eventId, Instant.now());
        return publishEnvelope(envelope, MessagingTopology.ROUTING_KEY);
    }

    // Public cho test fixture/replay: cùng eventId có thể có nhiều attempts.
    public PublishReceipt publishEnvelope(
            OrderContract.Envelope envelope, String routingKey) {
        String attemptId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(attemptId);

        // Đăng ký callback trước send: confirm có thể đến rất nhanh.
        correlation.getFuture().whenComplete((confirm, failure) -> {
            String outcome;
            if (failure != null || confirm == null) {
                outcome = "UNKNOWN";
            } else if (!confirm.isAck()) {
                outcome = "NACK";
            } else if (correlation.getReturned() != null) {
                outcome = "RETURNED";
            } else {
                outcome = "ACK_NO_RETURN";
            }
            log.info("rabbit.publish.outcome eventId={} attemptId={} outcome={}",
                    envelope.eventId(), attemptId, outcome);
        });

        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding("UTF-8");
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setMessageId(envelope.eventId());
        properties.setCorrelationId(envelope.eventId());
        properties.setHeader("eventType", envelope.eventType());
        properties.setHeader("schemaVersion", envelope.schemaVersion());

        Message message = new Message(codec.encode(envelope), properties);
        log.info("rabbit.publish.attempt eventId={} attemptId={} version={} " +
                        "exchange={} routingKey={}",
                envelope.eventId(), attemptId, envelope.schemaVersion(),
                MessagingTopology.EXCHANGE, routingKey);

        try {
            rabbitTemplate.send(
                    MessagingTopology.EXCHANGE, routingKey,
                    message, correlation);
        } catch (AmqpException error) {
            // Không giả định broker chắc chắn chưa nhận message.
            log.warn("rabbit.publish.send_error eventId={} attemptId={} type={}",
                    envelope.eventId(), attemptId,
                    error.getClass().getSimpleName());
            throw error;
        }

        // Đây là 'submitted attempt', KHÔNG phải confirmed/delivered.
        return new PublishReceipt(envelope.eventId(), attemptId);
    }
}
```

**Vì sao dùng cả `eventId` và `attemptId`?** Khi một lần publish không có confirm do connection bị cắt, phía publisher có thể gửi lại **cùng logical event** với attempt ID khác. Consumer phải chống trùng bằng `eventId`; không dùng `CorrelationData.id` làm khóa idempotency.

**Bốn outcome cần quan sát:**

| Outcome | Được phép kết luận | Cần làm tiếp |
| --- | --- | --- |
| `ACK_NO_RETURN` | Broker confirm ACK và không thấy returned message trong cấu hình mandatory/returns. | Không kết luận consumer đã commit; tiếp tục quan sát consumer/DB. |
| `RETURNED` | Publish không route tới queue phù hợp theo routing chain. | So exchange/key/binding/vhost/alternate exchange. |
| `NACK` | Broker không xác nhận publish thành công. | Giữ outbox pending, điều tra broker và retry có kiểm soát. |
| `UNKNOWN` | Confirm không tới client hoặc lỗi đồng bộ chưa đủ chứng minh outcome. | Không đánh dấu chắc chắn thất bại; đối soát và retry idempotent. |

Callback `whenComplete` ở đây minh họa cách đọc confirm; lab **chưa triển khai timeout cho pending confirms hoặc durable outbox**. Trong production, cần ghi attempt state, timeout, bounded outstanding confirms và retry workflow; callback không nên thực hiện DB/network I/O nặng trên thread thực hiện confirm.

### 9.2. HTTP endpoint lab không có business DB outbox

File `OrderController.java`:

```java
package com.example.rabbitcontract;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab/orders")
public class OrderController {
    private final OrderPublisher publisher;

    public OrderController(OrderPublisher publisher) {
        this.publisher = publisher;
    }

    public record AcceptedResponse(
            String eventId, String attemptId, String status) {}

    @PostMapping
    public ResponseEntity<AcceptedResponse> submit(
            @Valid @RequestBody OrderContract.NewOrderRequest request) {
        var receipt = publisher.publish(request);
        return ResponseEntity.accepted().body(
                new AcceptedResponse(receipt.eventId(),
                        receipt.attemptId(), "PUBLISH_ATTEMPT_SUBMITTED"));
    }
}
```

**HTTP 202 không phải broker confirm.** Controller này chỉ là đầu vào lab để phát sự kiện; nó không lưu order vào source DB và không giải quyết bài toán crash sau HTTP 202 nhưng trước khi event được broker xác nhận. Với hệ thống thật, hãy persist business transaction + **transactional outbox**, có background publisher xử lý confirms/returns, và cho client một cách kiểm tra trạng thái của order/event.

### 9.3. Vì sao không tự động “success” khi send trả về?

Một lỗi định tuyến có thể cho kết quả:

```text
HTTP POST      -> 202 PUBLISH_ATTEMPT_SUBMITTED
publish.send   -> method returns normally
basic.return   -> NO_ROUTE (routing key không match)
publisher ACK  -> ACK (broker đã xử lý publish)
consumer DB    -> không có event
```

Nếu chỉ quan sát HTTP 202 hoặc publisher ACK, sẽ tuyên bố giao thành công sai. Với `publisher-returns: true` + `mandatory: true`, phải kiểm tra returned message; nếu cần **end-to-end success**, vẫn phải đợi business consumer commit/ledger.

### 9.4. Bảo toàn message metadata

Ví dụ gắn:

- `content_type=application/json` để consumer biết body là JSON.
- `content_encoding=UTF-8` và body bytes chuẩn UTF-8.
- `delivery_mode=PERSISTENT`; queue durable/quorum cùng publisher confirms theo contract.
- `message_id=eventId` dùng cho logging/dedup; broker **không tự deduplicate** theo message ID.
- `headers.eventType/schemaVersion` phục vụ routing/metrics; body envelope là source of truth trong bài, consumer kiểm tra header khớp khi có.

Đừng cho phép header và body công bố hai `schemaVersion` khác nhau rồi chọn ngẫu nhiên một bên; đó là contract mismatch cần reject. Nếu producer dùng RabbitTemplate JSON converter, phải đồng bộ contentType, Java type mapping và schema/version headers giữa services.

## 10. Consumer lưu PostgreSQL transaction và chống duplicate

### 10.1. `schema.sql`

```sql
CREATE TABLE IF NOT EXISTS processed_event (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS inventory_order (
    order_id VARCHAR(120) PRIMARY KEY,
    event_id UUID NOT NULL,
    total_minor BIGINT NOT NULL,
    currency VARCHAR(3) NOT NULL,
    sales_channel VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Trong lab, `spring.sql.init.mode=always` chạy SQL khi ứng dụng khởi động; `IF NOT EXISTS` giúp tránh lỗi tạo bảng lặp. Production nên dùng **Flyway/Liquibase migration có version**, quyền DB tối thiểu và mô hình dữ liệu đã review; không để service runtime tự thay schema tùy ý.

### 10.2. `InventoryProjectionService.java`

```java
package com.example.rabbitcontract;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryProjectionService {
    private static final String CONSUMER = "inventory";
    private final JdbcTemplate jdbc;

    public InventoryProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnce(OrderContract.NormalizedOrder order) {
        UUID eventId = UUID.fromString(order.eventId());

        // PostgreSQL: atomic insert-if-absent, không check-then-insert race.
        int inserted = jdbc.update(
                "INSERT INTO processed_event(consumer_name, event_id) " +
                        "VALUES (?, ?) ON CONFLICT DO NOTHING",
                CONSUMER, eventId);
        if (inserted == 0) {
            return false; // Event đã commit trước đó, không lặp side effect.
        }

        int projected = jdbc.update(
                "INSERT INTO inventory_order(" +
                        "order_id, event_id, total_minor, currency, sales_channel) " +
                        "VALUES (?, ?, ?, ?, ?) ON CONFLICT (order_id) DO NOTHING",
                order.orderId(), eventId, order.totalMinor(),
                order.currency(), order.salesChannel());
        if (projected != 1) {
            // Cùng orderId nhưng eventId khác là conflict nghiệp vụ.
            // Throw khiến CẢ transaction rollback, kể cả processed_event.
            throw new IllegalStateException("Conflicting orderId projection");
        }

        return true; // Spring transaction commit trước khi proxy return.
    }
}
```

**Điểm bảo đảm:** `processed_event` và `inventory_order` được ghi trong **một transaction PostgreSQL**. Nếu bước projection thất bại, cả hai rollback; consumer không báo success rồi ACK. Nếu event ID đã được xử lý, code return `false` và listener có thể ACK delivery trùng mà không tạo projection mới.

**Không có distributed exactly-once transaction mặc định** giữa RabbitMQ ACK và PostgreSQL commit. Nếu DB đã commit nhưng connection đóng trước broker ghi ACK, message có thể **redeliver**. Unique key `(consumer_name,event_id)` là điểm chặn side effect trùng. Nếu consumer gọi payment API/HTTP ngoài DB transaction, cần idempotency key ở hệ thống ngoài hoặc outbox/saga; unique key trong DB local không tự bọc được side effect từ xa.

### 10.3. `InventoryListener.java`

```java
package com.example.rabbitcontract;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryListener {
    private static final Logger log = LoggerFactory.getLogger(InventoryListener.class);

    private final OrderEventCodec codec;
    private final InventoryProjectionService projection;

    public InventoryListener(
            OrderEventCodec codec, InventoryProjectionService projection) {
        this.codec = codec;
        this.projection = projection;
    }

    @RabbitListener(queues = MessagingTopology.MAIN_QUEUE)
    public void onEvent(Message message) {
        MessageProperties properties = message.getMessageProperties();

        if (!MessageProperties.CONTENT_TYPE_JSON.equals(
                properties.getContentType())) {
            throw new OrderEventCodec.InvalidContractException(
                    "Unexpected contentType");
        }

        OrderContract.NormalizedOrder event = codec.decode(message.getBody());

        if (properties.getMessageId() != null &&
                !properties.getMessageId().equals(event.eventId())) {
            throw new OrderEventCodec.InvalidContractException(
                    "messageId disagrees with JSON body");
        }
        Object headerVersion = properties.getHeaders().get("schemaVersion");
        if (headerVersion != null && (
                !(headerVersion instanceof Number) ||
                ((Number) headerVersion).intValue() != event.sourceSchemaVersion())) {
            throw new OrderEventCodec.InvalidContractException(
                    "schemaVersion header/body mismatch");
        }

        log.info("rabbit.consume.received eventId={} version={} " +
                        "redelivered={}",
                event.eventId(), event.sourceSchemaVersion(),
                properties.isRedelivered());

        try {
            boolean newlyProcessed = projection.applyOnce(event);
            log.info("inventory.business.committed eventId={} version={} " +
                            "newlyProcessed={} channel={}",
                    event.eventId(), event.sourceSchemaVersion(),
                    newlyProcessed, event.salesChannel());
            // Spring AUTO container ACK khi method return thành công.
        } catch (RuntimeException error) {
            log.error("inventory.business.failed eventId={} errorType={}",
                    event.eventId(), error.getClass().getSimpleName());
            throw error; // Không nuốt lỗi, để container reject/DLQ theo config.
        }
    }
}
```

**Giải thích:**

1. Kiểm tra content type, version, types và các field bắt buộc **trước** khi thay đổi DB.
2. Nếu version không hỗ trợ hoặc payload sai, throw exception; với `default-requeue-rejected=false`, container sẽ reject, broker dead-letter vào DLQ nếu routing hoạt động.
3. Với event hợp lệ, service transaction commit rồi listener return; Spring `AcknowledgeMode.AUTO` gửi ACK sau khi method thành công.
4. Nếu DB transaction lỗi, exception propagate; không ACK như thành công. Trong demo không retry transient lỗi ngay tại listener, nên chúng có thể vào DLQ — phần 14 mô tả cải tiến.
5. Nếu event đã xử lý trước đó, unique key làm `applyOnce` trả `false`; listener vẫn return bình thường để ACK duplicate delivery.

**Bẫy cần tránh:** đừng catch PostgreSQL exception, chỉ log rồi return. Khi đó Spring AUTO sẽ coi handler thành công và ACK dù business data không commit. Ngược lại, đổi sang `AcknowledgeMode.MANUAL` mà không có code `basicAck/basicNack` sẽ khiến deliveries tồn tại unacked; manual mode chỉ có ích nếu chủ động quản lý ACK đúng channel/deliveryTag.

### 10.4. Vì sao dùng một hàng projection thay vì thực hiện trừ kho thật?

Bài lab chỉ tạo `inventory_order` để minh họa event-driven projection/idempotency; nó **không** giữ tồn kho vật lý hoặc trừ số lượng. Trong thực tế, quản lý stock cần reservation/quantity semantics, concurrency control, cancellation/compensation, idempotent external calls và transaction boundaries. Không lấy demo làm implementation hoàn chỉnh cho payment/stock depletion.

## 11. Chạy end-to-end: phát v1, v2 và xác minh database

### 11.1. Khởi động ứng dụng

Khi RabbitMQ và PostgreSQL đã healthy, export env vars từ `.env` bằng phương pháp phù hợp cho shell/IDE của bạn. Ví dụ trên Bash **chỉ trong môi trường lab tin cậy**, với file env do chính bạn tạo:

```bash
set -a
. ./.env
set +a
mvn spring-boot:run
```

Trên Windows PowerShell, cú pháp `source .env` không áp dụng; dùng cấu hình Environment Variables của IDE/terminal hoặc secrets injection đã được duyệt. Không in các biến password bằng `echo` và không đưa credentials thật vào lệnh trên history. Nếu app chạy trong Docker Compose riêng, đảm bảo env vars và network names phù hợp.

Khi ứng dụng khởi động:

1. Spring Boot kết nối PostgreSQL, chạy `schema.sql`.
2. RabbitAdmin khai báo exchange/queues/bindings trong vhost `orders` bằng credentials lab.
3. `@RabbitListener` đăng ký consumer với queue `demo.inventory.order-created`.
4. Endpoint `POST /lab/orders` sẵn sàng nhận lệnh.

Nếu startup báo `PRECONDITION_FAILED inequivalent arg 'x-queue-type'`, queue cùng tên có thể đã tồn tại với type khác. Không purge/delete một queue có dữ liệu thật chỉ để chạy tiếp. Trong lab mới, dùng volume/schema sạch được sở hữu riêng hoặc tên queue mới.

### 11.2. Phát sự kiện phiên bản 1

```bash
curl --fail-with-body --silent --show-error \
  -X POST http://127.0.0.1:8080/lab/orders \
  -H 'Content-Type: application/json' \
  -d '{
    "orderId": "ORD-LAB-1001",
    "totalMinor": 129900,
    "currency": "VND",
    "schemaVersion": 1
  }'
```

Kết quả HTTP minh họa:

```json
{
  "eventId": "9d455ebf-a1ec-488f-8a55-856aecc8492e",
  "attemptId": "e4e95dd9-3820-43db-a8cb-7f96d9ea4f51",
  "status": "PUBLISH_ATTEMPT_SUBMITTED"
}
```

Các UUID là ví dụ; mỗi lần POST sinh UUID mới. **Đừng nhìn HTTP status=202 rồi kết luận message đã commit.** Kiểm tra log `rabbit.publish.outcome`, `rabbit.consume.received` và `inventory.business.committed` theo cùng event ID.

### 11.3. Phát sự kiện phiên bản 2

```bash
curl --fail-with-body --silent --show-error \
  -X POST http://127.0.0.1:8080/lab/orders \
  -H 'Content-Type: application/json' \
  -d '{
    "orderId": "ORD-LAB-1002",
    "totalMinor": 189000,
    "currency": "VND",
    "schemaVersion": 2,
    "salesChannel": "MOBILE"
  }'
```

Consumer mới hiểu cả hai phiên bản:

```text
OrderCreated v1 -> NormalizedOrder.salesChannel="UNKNOWN"
OrderCreated v2 -> NormalizedOrder.salesChannel="MOBILE"
```

### 11.4. Xem dữ liệu đã commit

Nếu terminal đã có biến `PG_USER` từ lab env:

```bash
docker compose exec postgres psql \
  -U "$PG_USER" -d rabbitdemo \
  -c 'SELECT order_id, total_minor, currency, sales_channel
      FROM inventory_order ORDER BY order_id;'

docker compose exec postgres psql \
  -U "$PG_USER" -d rabbitdemo \
  -c 'SELECT consumer_name, event_id, processed_at
      FROM processed_event ORDER BY processed_at;'
```

Kết quả projection về mặt ngữ nghĩa:

| order_id | total_minor | currency | sales_channel |
| --- | ---: | --- | --- |
| `ORD-LAB-1001` | 129900 | VND | UNKNOWN |
| `ORD-LAB-1002` | 189000 | VND | MOBILE |

Nếu kiểm tra quá nhanh, consumer có thể chưa commit: dùng polling có timeout thay vì kết luận lỗi từ một lần SELECT trả trống. Nếu bảng có rows cũ do Docker volume được giữ lại, lọc theo `order_id` của lần test hiện tại.

### 11.5. Xem queue và DLQ

```bash
docker compose exec rabbitmq rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

docker compose exec rabbitmq rabbitmqctl list_bindings -p orders
```

Khi consumer chạy nhanh, `messages_ready=0` và `messages_unacknowledged=0` là điều bình thường; chỉ có database rows/consumer logs mới chứng minh được hai events ở trên đã xử lý. Nếu `consumers=0`, điều tra app listener registration, Spring startup errors, user/vhost permissions và queue name.

### 11.6. Nhìn đường đi của một event

```text
08:00:00.000  HTTP POST /lab/orders
08:00:00.010  rabbit.publish.attempt eventId=E attemptId=A version=2
08:00:00.020  rabbit.publish.outcome eventId=E attemptId=A ACK_NO_RETURN
08:00:00.024  rabbit.consume.received eventId=E version=2
08:00:00.035  inventory.business.committed eventId=E newlyProcessed=true
08:00:00.036  Spring AUTO container requests consumer ACK
```

Các timestamps trên **minh họa**, không phải kết quả benchmark. Publisher confirm và consumer processing có thể diễn ra đồng thời hoặc callback logs xuất hiện khác thứ tự do scheduling; đừng buộc một thứ tự tuyệt đối không được protocol đảm bảo. Consumer ACK không có publisher-confirm-style response; log `business.committed` không có nghĩa broker ACK đã được xác nhận qua một confirm riêng.

## 12. Thử tương thích và dữ liệu sai có chủ đích

Các ca thay đổi message trực tiếp ở phần này **chỉ chạy trên vhost lab riêng**. Mọi kiểm thử schema không hợp lệ có thể tạo terminal DLQ messages; không đưa malformed message vào queue có consumer production.

### 12.1. Case A: producer v1, consumer đã nâng v2

Gửi request v1 như mục 11.2. Consumer phải decode `schemaVersion=1` và normalize:

```text
eventType       = OrderCreated
schemaVersion   = 1
salesChannel    = UNKNOWN
business commit = 1 row
```

**Đây là kiểm chứng tương thích ngược bắt buộc**: consumer mới vẫn đọc được event cũ ở main queue, retry/DLQ hoặc replay.

### 12.2. Case B: producer v2, consumer mới

Gửi request v2 như mục 11.3. Kiểm tra `MOBILE` được lưu trong DB. Nếu request v2 bỏ `salesChannel`, consumer dùng `UNKNOWN` theo contract. Nếu gửi `salesChannel: null` hoặc `"TABLET"` (chưa hỗ trợ), codec phải **reject**, không âm thầm đổi thành `UNKNOWN`.

### 12.3. Case C: event khai báo version 3 chưa hỗ trợ

Trong **test Java** có thể tạo một `Envelope` với `schemaVersion=3` và payload hợp lệ rồi gọi `publisher.publishEnvelope(...)` tới exchange lab. `OrderEventCodec.encode` thực hiện serialize envelope, còn consumer `decode` sẽ throw `InvalidContractException` vì v3 chưa được hỗ trợ.

Kỳ vọng:

- Publisher có thể nhận broker confirm ACK (broker không đọc hiểu business JSON schema).
- Consumer nhận delivery nhưng không commit `inventory_order`.
- Spring listener exception được reject (với `default-requeue-rejected=false`); RabbitMQ cố dead-letter vào DLQ.
- DLQ cần được giám sát; đừng giả định mọi dead-letter transfer đều được đảm bảo tuyệt đối khi đích hỏng.

Đây là lý do **schema version là trách nhiệm ứng dụng/contract validation**, không phải RabbitMQ mặc định.

### 12.4. Case D: đổi field bắt buộc

Tạo một JSON test v1 có `"totalAmount":129900` thay vì `"totalMinor":129900`. `decode` phải throw; không được coi field thiếu thành giá trị mặc định 0. Test khác gửi `"totalMinor":"129900"` dạng string, cũng phải bị reject vì contract yêu cầu integer.

### 12.5. Case E: sai exchange/binding/routing

Trong lab dùng `publishEnvelope(envelope, "order.created.v2")` nhưng binding chỉ có `order.created`. Topic exchange `demo.orders.events` chỉ match binding tương ứng; khi không có binding/alternate exchange khác, message có thể bị **returned** với `mandatory=true`.

**Lưu ý:** broker vẫn có thể gửi publisher confirm ACK cho unroutable publish. Cần quan sát `CorrelationData.getReturned()` trong callback, không tính ACK là queue delivered.

### 12.6. Case F: gửi lại cùng logical event

Trong test fixture giữ nguyên `Envelope` với cùng `eventId` rồi gọi:

```java
var envelope = codec.create(
        new OrderContract.NewOrderRequest(
                "ORD-LAB-RETRY-1", 10000, "VND", 2, "WEB"),
        "8ce60c5d-f220-40a9-b0b5-bfa4aa065fa1",
        java.time.Instant.now());

publisher.publishEnvelope(envelope, MessagingTopology.ROUTING_KEY);
publisher.publishEnvelope(envelope, MessagingTopology.ROUTING_KEY);
```

Đây là mảnh code test cần `codec` và `publisher` được inject. Broker có thể giao hai bản có cùng event ID; bảng `processed_event` và `inventory_order` chỉ tạo **một business projection**. Không dựa vào RabbitMQ tự deduplicate `messageId`.

### 12.7. Case G: producer mới trước khi consumer cũ được nâng cấp

Giả sử một consumer cũ chỉ cho phép `schemaVersion=1`. Ngay cả khi v2 chỉ thêm `salesChannel` tùy chọn, consumer cũ có thể **reject** toàn bộ v2 vì trường `schemaVersion=2`.

Vì vậy nếu trong cùng main queue còn các consumer instances chỉ đọc v1, **không bật producer v2**. Trong mô hình competing consumers, broker có thể giao v2 cho bất kỳ instance nào; một số bản có thể vào DLQ dù những instances v2 đã sẵn sàng. Giải pháp là rollout tất cả consumers hỗ trợ v1+v2 trước, hoặc tách routing/queues có kế hoạch nếu cần nhiều cohorts.

## 13. Unit tests kiểm tra contract (không cần broker)

Contract validation nên được test nhanh ở mức thuần Java, không đợi Docker. Ví dụ `OrderEventCodecTest.java`:

```java
package com.example.rabbitcontract;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OrderEventCodecTest {
    private OrderEventCodec codec;

    @BeforeEach
    void setUp() {
        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModule(new JavaTimeModule());
        mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
        codec = new OrderEventCodec(mapper);
    }

    @Test
    void versionOneNormalizesMissingChannel() {
        var envelope = codec.create(
                new OrderContract.NewOrderRequest(
                        "ORD-UT-V1", 12500, "VND", 1, null),
                UUID.randomUUID().toString(), Instant.now());

        var decoded = codec.decode(codec.encode(envelope));
        assertThat(decoded.sourceSchemaVersion()).isEqualTo(1);
        assertThat(decoded.salesChannel()).isEqualTo("UNKNOWN");
        assertThat(decoded.totalMinor()).isEqualTo(12500);
    }

    @Test
    void versionTwoPreservesSalesChannel() {
        var envelope = codec.create(
                new OrderContract.NewOrderRequest(
                        "ORD-UT-V2", 189000, "VND", 2, "MOBILE"),
                UUID.randomUUID().toString(), Instant.now());

        var decoded = codec.decode(codec.encode(envelope));
        assertThat(decoded.sourceSchemaVersion()).isEqualTo(2);
        assertThat(decoded.salesChannel()).isEqualTo("MOBILE");
    }

    @Test
    void rejectsUnsupportedVersion() {
        byte[] bad = """
            {
              "eventId":"80bc60e5-bab4-46c4-886c-af28147efac7",
              "eventType":"OrderCreated",
              "schemaVersion":3,
              "occurredAt":"2026-11-28T09:00:00Z",
              "payload":{"orderId":"ORD-1","totalMinor":100,"currency":"VND"}
            }
            """.getBytes(StandardCharsets.UTF_8);

        assertThatThrownBy(() -> codec.decode(bad))
                .isInstanceOf(OrderEventCodec.InvalidContractException.class)
                .hasMessageContaining("Unsupported schemaVersion");
    }

    @Test
    void rejectsStringInsteadOfIntegerMoney() {
        byte[] bad = """
            {
              "eventId":"80bc60e5-bab4-46c4-886c-af28147efac7",
              "eventType":"OrderCreated",
              "schemaVersion":1,
              "occurredAt":"2026-11-28T09:00:00Z",
              "payload":{"orderId":"ORD-1","totalMinor":"100","currency":"VND"}
            }
            """.getBytes(StandardCharsets.UTF_8);

        assertThatThrownBy(() -> codec.decode(bad))
                .isInstanceOf(OrderEventCodec.InvalidContractException.class)
                .hasMessageContaining("Invalid totalMinor");
    }

    @Test
    void rejectsNullOptionalValueWhenExplicitlyProvided() {
        byte[] bad = """
            {
              "eventId":"80bc60e5-bab4-46c4-886c-af28147efac7",
              "eventType":"OrderCreated",
              "schemaVersion":2,
              "occurredAt":"2026-11-28T09:00:00Z",
              "payload":{
                "orderId":"ORD-1","totalMinor":100,
                "currency":"VND","salesChannel":null
              }
            }
            """.getBytes(StandardCharsets.UTF_8);

        assertThatThrownBy(() -> codec.decode(bad))
                .isInstanceOf(OrderEventCodec.InvalidContractException.class);
    }
}
```

Test không dùng RabbitMQ; nó xác minh **wire format và business validation**. Vẫn cần integration test để chứng minh Spring RabbitTemplate, confirm/returns, topology, ACK/DLQ và database transaction phối hợp đúng. Khi JSON Schema được quản lý ngoài Java, bổ sung contract validation test cho **file schema của từng version** và kiểm tra breaking changes trong CI.

## 14. Integration test với RabbitMQ và PostgreSQL thực

Mục tiêu của integration test là chứng minh **hệ thống khép kín**, không dừng ở việc JSON serialize được. Testcontainers tạo broker và database riêng bằng Docker, không yêu cầu tác động vào RabbitMQ dùng chung của nhóm.

### 14.1. `RabbitContractIntegrationTest.java`

```java
package com.example.rabbitcontract;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class RabbitContractIntegrationTest {
    @Container
    static final RabbitMQContainer rabbit = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4-management"))
            .withEnv("RABBITMQ_DEFAULT_USER", "test_user")
            .withEnv("RABBITMQ_DEFAULT_PASS", "test_password")
            .withEnv("RABBITMQ_DEFAULT_VHOST", "orders");

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("rabbitdemo")
                    .withUsername("test_user")
                    .withPassword("test_password");

    @DynamicPropertySource
    static void registerProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", () -> "test_user");
        registry.add("spring.rabbitmq.password", () -> "test_password");
        registry.add("spring.rabbitmq.virtual-host", () -> "orders");

        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.sql.init.mode", () -> "always");
    }

    @Autowired
    OrderPublisher publisher;

    @Autowired
    InventoryProjectionService projection;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void consumerAcceptsV1AndV2() {
        String id1 = "ORD-IT-V1-" + UUID.randomUUID();
        String id2 = "ORD-IT-V2-" + UUID.randomUUID();

        publisher.publish(new OrderContract.NewOrderRequest(
                id1, 1000, "VND", 1, null));
        publisher.publish(new OrderContract.NewOrderRequest(
                id2, 2000, "VND", 2, "MOBILE"));

        await().atMost(Duration.ofSeconds(20))
                .pollInterval(Duration.ofMillis(200))
                .untilAsserted(() -> {
                    Integer count = jdbc.queryForObject(
                            "SELECT COUNT(*) FROM inventory_order " +
                                    "WHERE order_id IN (?, ?)",
                            Integer.class, id1, id2);
                    assertThat(count).isEqualTo(2);
                });

        String channel1 = jdbc.queryForObject(
                "SELECT sales_channel FROM inventory_order WHERE order_id=?",
                String.class, id1);
        String channel2 = jdbc.queryForObject(
                "SELECT sales_channel FROM inventory_order WHERE order_id=?",
                String.class, id2);
        assertThat(channel1).isEqualTo("UNKNOWN");
        assertThat(channel2).isEqualTo("MOBILE");
    }

    @Test
    void applicationLedgerIsIdempotent() {
        String eventId = UUID.randomUUID().toString();
        String orderId = "ORD-IT-IDEMP-" + UUID.randomUUID();
        var normalized = new OrderContract.NormalizedOrder(
                eventId, orderId, 5000, "VND",
                "WEB", Instant.now(), 2);

        // Test DB deterministically: một logical event xử lý hai lần.
        assertThat(projection.applyOnce(normalized)).isTrue();
        assertThat(projection.applyOnce(normalized)).isFalse();

        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM inventory_order WHERE order_id=?",
                Integer.class, orderId);
        assertThat(count).isEqualTo(1);
    }
}
```

Chạy từ dự án:

```bash
mvn test
```

**Lưu ý thực tế:** Docker daemon phải sẵn sàng cho Testcontainers; `rabbitmq:4-management` và `postgres:16-alpine` trong bài là image minh họa, CI/production nên pin digest/version và chính sách image registry. `@DynamicPropertySource` sử dụng cổng Docker được gán động; không dựa vào host port `5672/5432` của Compose đang chạy.

Các tests trên minh họa **happy-path v1/v2** và **idempotency database**. Test `applicationLedgerIsIdempotent` gọi service trực tiếp; nó **không phải** bằng chứng RabbitMQ đã giao hai deliveries và consumer đã ACK cả hai. Muốn xác nhận redelivery, cần fault injection/duplicate publish integration test riêng với message IDs, broker state và bounded wait.

### 14.2. Bổ sung các assertions quan trọng

Một bộ integration tests production-grade cần có:

1. **Publisher confirm:** đợi future với timeout, assert ACK; tách returned message.
2. **Wrong routing key:** mandatory return xuất hiện; broker có thể vẫn confirm ACK.
3. **Missing schemaVersion:** consumer reject và DB không có row.
4. **Unsupported v3:** message vào DLQ theo cấu hình lab và queue chính không kẹt redelivery loop.
5. **Duplicate publish:** hai attempts cùng event ID, chỉ một row projection/processed ledger.
6. **DB failure:** transaction rollback, không ACK business success; retry/DLQ theo strategy.
7. **Restart/reconnect:** unknown confirms và redeliveries không tạo duplicate side effect.
8. **V1 backlog after rollout:** consumer v2 vẫn xử lý được v1 ngay cả khi producer đã phát v2.

Trong kiểm thử bất đồng bộ, dùng Awaitility/polling với deadline thay vì một `Thread.sleep(5000)` cố định. Poll không nên gọi Management API quá dày hoặc consume message từ queue thật chỉ để assert.

## 15. Retry, DLQ và error classification

### 15.1. Bản lab cơ bản: reject không requeue

Trong cấu hình mục 6, `spring.rabbitmq.listener.simple.default-requeue-rejected=false` kết hợp main queue có DLX:

```text
JSON invalid / unsupported schemaVersion
  -> onEvent throws
  -> Spring container rejects without requeue
  -> RabbitMQ attempts dead-letter to demo.orders.dlx
  -> routing key order.created.failed
  -> demo.inventory.failed (DLQ)
```

Đường này minh bạch, tránh vòng lặp requeue nóng, nhưng **không phù hợp để xử lý mọi transient DB/network error**: một lỗi DB tạm thời cũng có thể đưa message ngay vào DLQ. Production nên phân loại **permanent vs transient** và cấu hình retry có giới hạn/thời gian trì hoãn.

### 15.2. Optional lab extension: bounded listener retry

Nếu muốn thử retry ba lần **cho các lỗi phù hợp** trong một lab riêng, thêm dependency (nếu chưa có):

```xml
<dependency>
    <groupId>org.springframework.retry</groupId>
    <artifactId>spring-retry</artifactId>
</dependency>
```

Một `SimpleRabbitListenerContainerFactory` tùy biến:

```java
package com.example.rabbitcontract;

import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LabRetryConfiguration {
    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setDefaultRequeueRejected(false);
        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(300L, 2.0, 2000L)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());
        return factory;
    }
}
```

**Không đưa class tùy chọn trên vào baseline mà không đổi test expectations.** Với interceptor này, lỗi JSON vĩnh viễn cũng có thể bị thử lại ba lần trước khi reject. Một thiết kế production nên **không retry** `InvalidContractException`/schema mismatch/authorization errors; chỉ retry các lỗi transient (DB timeout/network), có retry budget, backoff/jitter, DLQ, giám sát và operator replay. Có thể dùng `RetryTemplate` với exception classifier/recoverer riêng, hoặc delayed-retry queues theo kiến trúc được phê duyệt; tên API/behavior cần kiểm tra theo Spring AMQP version.

### 15.3. Dead-lettering không phải backup bảo đảm

Dead-lettering hoạt động qua exchange/binding và queue type/version. Nếu DLX/target queue không tồn tại, routing sai hoặc broker/target queue hỏng, đừng tự tin mọi message đều nằm trong DLQ. Quorum queue có các tùy chọn at-least-once dead-lettering theo điều kiện cụ thể, khác mặc định at-most-once; muốn bảo đảm RPO cao cần kiểm tra và test đúng RabbitMQ version. Với event bắt buộc không mất, transactional outbox + consumer idempotency + reconciliation vẫn là chiến lược quan trọng.

### 15.4. Triage DLQ theo hợp đồng version

| DLQ reason/ngữ cảnh | Ví dụ | Cách giải quyết |
| --- | --- | --- |
| `InvalidContractException` | v3 chưa biết, field sai type, thiếu orderId. | Đưa vào quarantine, thông báo contract owner; không replay tự động trước khi sửa producer/consumer. |
| DB outage | PostgreSQL timeout hoặc connection refused. | Khôi phục DB; replay bounded/idempotent sau kiểm tra transaction. |
| Domain conflict | Cùng orderId với eventId khác. | Điều tra duplicate source/semantic conflict; không xóa row để “cho chạy lại”. |
| Wrong binding/unroutable | Message mandatory được return trước khi tới queue. | Sửa exchange/key/binding; replay từ source/outbox vì DLQ consumer có thể không chứa event đó. |
| Quorum unavailable | Queue thiếu majority trong cluster. | Khôi phục voting members/leader theo playbook; không force reset. |
| Expired/overflow | TTL quá ngắn, queue chạm max-length. | Điều tra retention/capacity/policy, dữ liệu có còn hợp lệ để replay không. |

**Không thiết kế retry TTL/DLX loop vô hạn**. Với poison messages, repeated deliveries chỉ làm tăng tải và che khuất root cause. Khi replay DLQ, giữ `eventId`, record original schemaVersion, và lưu `attemptId` mới cho mỗi lần phát lại.

## 16. Rollout v1 → v2 mà không làm gián đoạn consumer

### 16.1. Sơ đồ các pha

```mermaid
flowchart TD
    A["Pha 0: producer v1, consumers v1"] --> B["Pha 1: deploy consumers hỗ trợ v1+v2"]
    B --> C["Kiểm thử v1 backlog và v2 synthetic event"]
    C --> D["Pha 2: bật producer v2 qua feature flag/canary"]
    D --> E["Theo dõi versions, DLQ, errors, business commits"]
    E --> F["Pha 3: v2 ổn định, ngừng phát v1"]
    F --> G["Pha 4: sau retention + replay window, xét bỏ parser v1"]
```

### 16.2. Pha 0 — Kiểm kê hợp đồng cũ

Ghi rõ:

- Những dịch vụ nào phát/đọc `OrderCreated` v1, dùng framework và phiên bản nào.
- Queue nào có backlog v1, TTL/retention/DLQ và khả năng replay từ nguồn.
- Java consumers có strict `schemaVersion==1`, custom converter, unknown field policy hoặc enum assumptions không.
- Contract tests hiện có và owner phê duyệt schema.
- `occurredAt`, `totalMinor`, `currency` có semantic ổn định hay không.

Không chỉ tìm các `@RabbitListener` trong một repository; có thể có consumers ở ngôn ngữ khác hoặc downstream bridge/Shovel/Federation.

### 16.3. Pha 1 — Nâng consumer trước

Triển khai consumer có `decode v1+v2` như mục 8. Thử:

1. Một message v1 tồn đọng vẫn commit vào DB với channel `UNKNOWN`.
2. Một synthetic message v2 đi qua đúng routing, được commit và không vào DLQ.
3. Trường v2 thiếu được xử lý theo default; sai type bị reject và có quan sát.
4. Callback ACK, transactions và idempotency vẫn đúng sau restart/redelivery.

**Chưa bật producer v2** nếu còn một consumer instance đọc chung queue nhưng chỉ chấp nhận v1; RabbitMQ competing consumers có thể giao v2 vào instance cũ khiến một phần traffic lỗi.

### 16.4. Pha 2 — Bật producer v2 từng bước

Dùng feature flag/canary **ở tầng ứng dụng**, không phải RabbitMQ cluster feature flags. Chạy một tỷ lệ nhỏ v2 rồi tăng sau khi theo dõi:

- Valid publisher confirm/return/NACK/unknown.
- Consumer decode success theo schemaVersion.
- DLQ/poison/retry rate, số events v1/v2.
- Business projection/currency/totalMinor correctness, idempotency.
- Oldest message age và backlog khi consumer versions trộn trong deployment.

Không dùng một new optional field làm lý do bỏ `schemaVersion` hoặc bỏ các trường bắt buộc cũ.

### 16.5. Pha 3–4 — Deprecate v1 an toàn

Chỉ bỏ parser v1 khi có đủ bằng chứng:

- Producers v1 đã ngừng phát và mọi connector/replay job đã được cập nhật.
- Main queues, retry queues, DLQ và long-term archives không còn messages v1 cần xử lý **hoặc đã có một migration/replay route khác**.
- Retention/quy định kiểm toán/business recovery window đã hết.
- Người sở hữu consumers xác nhận không còn rollback về producer v1.
- Contract registry/schema docs và consumer tests đã khóa deprecation.

Một queue `ready=0` tại một thời điểm **không** chứng minh không còn v1 trong DLQ hoặc dữ liệu sẽ replay từ outbox.

### 16.6. Khi thay đổi thực sự breaking

Nếu muốn đổi đơn vị tiền, xóa required field, thay event type hoặc splitting events, đừng lạm dụng cách “v2 thêm optional” để che thay đổi ngữ nghĩa. Các lựa chọn:

- Event type mới (`OrderCreatedVNext` hoặc một tên semantic tốt hơn) với routing/queue ownership rõ ràng.
- Song song hỗ trợ cả contract cũ và mới trong transition window, có canonical transform tại boundary.
- Version-aware bridge/upcaster có tests cho lịch sử và các trường hợp NULL/missing.
- Blue-green/cutover theo consumer cohorts nếu deployment chưa thể nâng đồng thời.

**Dual-publish** cùng logical event ở hai định dạng có thể gây duplicate business side effects nếu hai queues đến cùng một processor. Cần ID ổn định, route/consumer separation và reconciliation, không phát cả hai rồi tin rằng RabbitMQ sẽ deduplicate.

## 17. Logging, tracing và metrics theo version

### 17.1. Structured logs tối thiểu

| Nguồn | Event log | Trường cần có |
| --- | --- | --- |
| HTTP/producer | `order.event.accepted` | `eventId`, `schemaVersion`, order ID giả/đã ẩn danh, occurredAt. |
| Publisher | `rabbit.publish.attempt` | `eventId`, `attemptId`, exchange, routingKey, vhost, version. |
| Publisher | `rabbit.publish.outcome` | `eventId`, `attemptId`, ACK/RETURN/NACK/UNKNOWN, latency. |
| Consumer | `rabbit.consume.received` | `eventId`, version, queue, redelivered, traceId nếu có. |
| Consumer | `inventory.business.committed` | `eventId`, `newlyProcessed`/duplicate, version, duration. |
| Consumer | `inventory.business.failed` | `eventId`, errorType/category, version. |
| DLQ/quarantine | `contract.dlq.observed` | eventId nếu đọc được, original queue, death reason, schemaVersion. |

Lưu timestamp UTC, service identity và môi trường. Không log toàn bộ JSON payload nếu chứa PII hoặc dữ liệu khách hàng; dùng correlation IDs và các trường đã redacted. Nếu `decode` thất bại trước khi đọc được `eventId`, log message size, queue, contentType, reason và identifier từ AMQP properties nếu đáng tin, không đổ raw payload vào logs.

### 17.2. Micrometer counters hữu hạn cardinality

Ví dụ increment counter trong consumer sau khi decode thành công:

```java
// Mảnh minh họa với MeterRegistry được inject.
metrics.counter(
        "app.rabbit.contract.received",
        "eventType", "OrderCreated",
        "schemaVersion", Integer.toString(event.sourceSchemaVersion()))
    .increment();
```

Trong lab có thể báo các series:

```text
contract_received_total{eventType="OrderCreated",schemaVersion="1"}
contract_received_total{eventType="OrderCreated",schemaVersion="2"}
contract_rejected_total{reason="unsupported_version"}
publish_outcome_total{outcome="returned"}
consumer_commit_total{result="duplicate"}
dlq_messages_ready
outbox_oldest_pending_seconds
```

Những tên trên là **đề xuất custom metrics**, không phải tất cả đều tự có từ RabbitMQ/Micrometer. Khi Spring Actuator/Prometheus export metrics, tên series có thể được chuyển đổi theo naming conventions; xác minh endpoint thực tế. **Không gắn `eventId` hoặc `attemptId` làm metric label** vì cardinality sẽ tăng theo số message.

### 17.3. Những tín hiệu bắt buộc trước khi mở rộng v2

- Tỷ lệ decode thành công cho version 1 và 2, và số version 3/unknown bị reject.
- Publisher confirmed ACK nhưng **returned** phải được coi là routing failure.
- Oldest pending publisher confirm và số attempts UNKNOWN; histogram success p99 có thể bỏ qua attempts đang treo.
- Queue `messages_ready`/`messages_unacknowledged`, consumer count, delivery/ACK/redelivery.
- DLQ ready/oldest age và `x-death` reason; broker có thể dead-letter do rejected/expired/overflow khác nhau.
- PostgreSQL commit/s, duplicate detection, latency và DB pool saturation.
- Business projection correctness, không chỉ queue depth.
- Quorum member availability, disk/memory alarms khi load tăng.

### 17.4. Distributed tracing qua AMQP

Có thể truyền trace context `traceparent` qua AMQP headers với Micrometer Observation/OpenTelemetry instrumentation được cấu hình tương thích. Nhưng trace ID **không** thay cho event ID:

- Trace có thể bị sampling hoặc biến mất sau retention.
- Một event có thể được phát lại trong trace mới.
- Một workflow có nhiều events với correlation ID chung.
- Log IDs và database processed ledger vẫn cần để đối soát lâu dài.

Đồng bộ timestamp UTC; đo duration trong một process bằng monotonic clock. Không trừ hai wall-clock timestamps từ các VMs lệch giờ rồi công bố latency chính xác.

## 18. Bảo mật và hạn chế dữ liệu JSON

### 18.1. Validate trước khi deserialize/commit

Codec lab đã giới hạn body `64 KiB`, kiểm tra kiểu dữ liệu, UUID, ISO timestamp, currency, số tiền không âm, enum và schema version. Trong thực tế nên bổ sung:

- Giới hạn độ sâu JSON, cấu trúc nesting và số lượng items nếu schema v3 thêm danh sách.
- Chống quá tải từ payload lớn, decompression bomb và malicious JSON (nếu chấp nhận compression).
- Điều khiển clock skew/`occurredAt` quá xa tương lai hoặc quá cũ theo business policy.
- Versioned JSON Schema validation trong CI hoặc runtime khi cần.
- Allowlist event types/versions; không bật polymorphic default typing cho dữ liệu không tin cậy.
- Kiểm soát consumer access vào vhost/queue: producer chỉ cần quyền publish, consumer chỉ cần consume/ACK và quyền tương ứng.

### 18.2. Không tin header nếu mâu thuẫn body

RabbitMQ `headers.schemaVersion` chỉ là metadata do sender đặt. Consumer cần đối chiếu nó với `payload.schemaVersion` nếu cả hai được cung cấp. Đừng chọn “schemaVersion header luôn đúng” khi body nói khác; đó là một contract violation.

Trong lab, `InventoryListener` kiểm tra `messageId` và `schemaVersion` nếu header tồn tại. Production có thể yêu cầu các headers bắt buộc theo contract; nếu chọn policy đó, phải version hóa cả việc thiếu headers trong lịch sử messages.

### 18.3. Credentials và transport

| Môi trường | Lab | Production nên làm |
| --- | --- | --- |
| RabbitMQ AMQP | `5672` plaintext trên Docker loopback. | TLS/AMQPS, cert validation, hạn chế inbound mạng. |
| Management API | `15672` local-only trong Compose. | Private network/VPN, TLS, RBAC, least privilege; không expose public. |
| RabbitMQ user | Một lab account có quyền declare. | Phân tách topology admin, producer và consumer accounts. |
| PostgreSQL | Local user/password từ env. | Secrets manager, TLS, quyền schema/query tối thiểu, backup và migration. |
| Logs/metrics | Local stdout/Actuator. | Redaction, retention, scoped access, tránh metric high-cardinality. |
| Erlang cookie | Container tự quản lý trong lab. | Bảo vệ như cluster admin secret; không đưa vào repo/CI logs. |

Nếu ứng dụng chạy trên Kubernetes, cung cấp secrets qua Secret manager/External Secrets đã được tổ chức duyệt, dùng NetworkPolicy cho AMQP/Management/DB, và tránh lộ broker admin endpoint qua ingress không kiểm soát.

### 18.4. Chú ý JSON version và dữ liệu nhạy cảm

Thêm field v2 là một thay đổi **data classification** có thể ảnh hưởng privacy. Một field mới `salesChannel` ở đây không nhạy cảm như địa chỉ giao hàng, nhưng nếu mở rộng v3 thêm email, địa chỉ, token, phải đánh giá consumers nào được nhận field, logs có redact không, DLQ retention và quyền replay có còn phù hợp. Fanout binding có thể phát bản sao payload sang nhiều teams: versioning không thay được kiểm soát truy cập.

## 19. Bảng chẩn đoán khi lab hoặc production không chạy đúng

| Triệu chứng | Giả thuyết | Cách kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| Spring app không start vì `Connection refused` | RabbitMQ/PostgreSQL chưa healthy hoặc nhầm host. | `docker compose ps`; host vs Compose network. | Khởi động đúng services và addresses, không sửa schema. |
| `ACCESS_REFUSED` khi declare queue | User sai vhost/permissions. | `rabbitmqctl list_vhosts/list_permissions`; app env effective. | Cấp quyền tối thiểu cho topology lab hoặc dùng IaC admin. |
| `PRECONDITION_FAILED inequivalent arg` | Resource cùng tên có queue type/arguments khác. | `list_queues`/UI definitions. | Không xóa dữ liệu; migration hoặc queue lab mới. |
| HTTP POST trả `202` nhưng DB không có row | Broker confirm/consumer chưa xong. | Publish outcome, queue ready/unacked, listener logs, PostgreSQL. | Tách các tầng, không kết luận từ HTTP 202. |
| Publisher outcome `RETURNED` | Exchange/key/binding/vhost sai. | `list_exchanges/list_bindings` và routingKey; mandatory. | Sửa routing contract, replay idempotent từ nguồn. |
| Publisher timeout/UNKNOWN | Connection lost hoặc broker chậm/alarms. | Pending confirms, node/queue health, network, logs. | Không đánh dấu chắc chắn fail; bounded retry/outbox. |
| Queue ready tăng, consumers=0 | Listener không đăng ký, app auth/config lỗi. | `list_queues consumers`, Spring listener startup logs. | Sửa listener/credential và theo dõi xả backlog. |
| Ready thấp, unacked cao | Prefetch/DB chậm, ACK pending. | Processing p99, DB pool, listener concurrency, ACK mode. | Điều chỉnh capacity/DB, không purge. |
| Version 3 vào DLQ | Consumer chưa hỗ trợ version. | Contract exception, DLQ/`x-death`. | Nâng consumer/bridge theo kế hoạch, không bỏ qua version. |
| V2 `salesChannel=null` không được xử lý | Contract yêu cầu string nếu field hiện diện. | Codec test, JSON Schema, DLQ reason. | Sửa producer hoặc thay contract qua review. |
| v1 tồn đọng không xử lý sau release | Consumer mới vô tình chỉ đọc v2. | Decode logs, DLQ versions, contract tests. | Khôi phục v1 parser, replay idempotent. |
| Duplicate event làm projection x2 | Thiếu unique key/idempotency. | `processed_event` ledger, eventId/attemptId, DB. | Durable unique key, xử lý duplicate trước side effect. |
| DLQ không tăng dù consumer reject | DLX thiếu binding, destination unavailable hoặc dead-letter behavior. | `list_bindings`/policy/queue state. | Sửa topology; không mặc định DLX là guaranteed backup. |
| `totalMinor` là chuỗi bị reject | JSON type drift so với hợp đồng. | JSON Schema + decode exception. | Fix serializer/producer, không chuyển silently. |
| Quorum queue thiếu majority | Node/replica offline; single-node lab dừng. | Queue-specific status/cluster. | Khôi phục voting members; không force reset. |
| Spring consumer log committed nhưng ACK redelivery | Connection đóng sau DB commit trước broker ACK. | DB ledger, reconnect logs, redelivered flag. | Idempotent consume, không cố ngăn mọi duplicate delivery. |
| DB error nhưng queue trống | Có thể handler nuốt exception hoặc noAck. | Effective ACK mode, transactional code, DB. | Throw/reject đúng, không ACK trước commit. |
| v2 chỉ chạy khi bật mọi consumer | Old strict readers reject schemaVersion 2. | Version inventory, DLQ logs theo instance. | Consumer-first rollout, feature flag producer. |

**Đừng dùng** `rabbitmqctl reset`, `force_reset`, `forget_cluster_node`, `purge_queue` hoặc xóa DLQ chỉ vì bài lab không chạy; những lệnh này có thể làm mất dữ liệu/bằng chứng trong môi trường thật.

## 20. Ma trận kiểm thử trước khi cho phép rollout contract v2

Mỗi test ghi rõ `eventId`, `schemaVersion`, producer outcome, queue/consumer observation, DB transaction result, DLQ nếu có và timeout hữu hạn. Các ca fault injection chỉ chạy trong broker/DB lab hoặc staging độc lập.

| ID | Điều kiện thử | Điều cần chứng minh |
| --- | --- | --- |
| **T01** | Producer v1 → consumer đọc v1. | JSON hợp lệ, projection row được commit. |
| **T02** | Producer v2 → consumer đọc v2. | Field `salesChannel=MOBILE` được giữ, các field cũ không đổi nghĩa. |
| **T03** | Consumer v2 đọc message v1 tồn đọng. | Upcast thành `salesChannel=UNKNOWN`. |
| **T04** | V2 thiếu `salesChannel`. | Default `UNKNOWN` theo contract, không ném lỗi. |
| **T05** | V2 có `salesChannel=null`. | Reject vì supplied value không đúng string type. |
| **T06** | V2 có `salesChannel=TABLET`. | Reject enum chưa được hợp đồng cho phép. |
| **T07** | `schemaVersion=3` chưa hỗ trợ. | Consumer reject, DB không commit, DLQ có giám sát. |
| **T08** | Thiếu `schemaVersion`. | Không tự suy mặc định 1 hoặc 2. |
| **T09** | `schemaVersion` là chuỗi `"2"`. | Reject vì field phải là JSON integer. |
| **T10** | `eventType` khác `OrderCreated`. | Reject đúng event family, không deserialize bừa. |
| **T11** | `eventId` không phải UUID. | Reject; không tạo processed ledger với ID sai. |
| **T12** | `occurredAt` không có UTC `Z`. | Reject theo contract của bài. |
| **T13** | Thiếu `payload.orderId` hoặc chuỗi rỗng. | Reject, không insert projection. |
| **T14** | `totalMinor` là JSON string. | Reject type drift, không convert âm thầm. |
| **T15** | `totalMinor=-1` hoặc vượt signed 64-bit. | Reject, không overflow thành giá trị sai. |
| **T16** | Currency không đúng ba chữ cái in hoa. | Reject; không ngầm dùng currency khác. |
| **T17** | JSON event lớn hơn 64 KiB. | Codec chặn sớm; không chiếm heap không giới hạn. |
| **T18** | Header `schemaVersion` mâu thuẫn body. | Consumer reject hợp đồng không nhất quán. |
| **T19** | `messageId` header khác event ID body. | Consumer reject thay vì dedup sai key. |
| **T20** | Wrong routing key. | Mandatory return; confirm ACK không bị gọi là delivered success. |
| **T21** | Correct routing key/binding. | Confirm ACK/no return, queue receipt, DB commit. |
| **T22** | Publisher mất connection khi confirm pending. | UNKNOWN, giữ event ID và retry có kiểm soát. |
| **T23** | Publish cùng một event ID hai lần. | Hai attempts có thể có hai deliveries nhưng một projection. |
| **T24** | DB rollback trước commit. | Không đánh dấu business success; reject/retry/DLQ đúng policy. |
| **T25** | DB commit rồi connection đóng trước ACK. | Redelivery không tạo duplicate side effect. |
| **T26** | Không có consumer đăng ký. | Queue ready tăng, producer vẫn có thể confirm ACK. |
| **T27** | Prefetch cao và DB chậm. | Unacked tăng, không suy ready=0 nghĩa đã xử lý. |
| **T28** | DLX/binding missing. | Có alert về dead-letter failure/retention gap; không hứa DLQ luôn an toàn. |
| **T29** | Consumer v1 strict còn chạy khi producer v2 bật. | Rollout gate từ chối hoặc tests báo DLQ/schema mismatch. |
| **T30** | Restart app sau khi DB đã có processed ledger. | Duplicate delivery không tạo projection mới. |
| **T31** | Cùng `orderId` nhưng `eventId` khác. | Domain conflict rollback; không bị coi là duplicate cùng event. |
| **T32** | Fanout/alternate exchange thay đổi topology. | Consumer nhận đúng queue theo contract, không nhầm broker ACK với business routing. |
| **T33** | Broker quorum node unavailable. | Phân biệt queue majority với TCP listener/process alive. |
| **T34** | Observability thiếu một metric series. | Không hiểu `no data` thành success/zero. |
| **T35** | Canary v2 trong staging, rồi test v1 replay. | Cả hai versions có business commit, không DLQ spike bất thường. |

### 20.1. Những test phải có trong CI nhanh

Ít nhất:

```text
Contract unit tests:
  v1 -> normalized v2 model
  v2 -> normalized model
  null/invalid optional field -> reject
  unsupported schemaVersion -> reject
  missing/typed-wrong required fields -> reject
  timestamp UUID/ISO-8601 constraints -> reject

Integration tests:
  RabbitTemplate -> exchange -> quorum queue -> @RabbitListener -> Postgres
  publisher ACK and mandatory return outcomes
  v1/v2 producer-consumer compatibility
  DB transaction rollback and duplicate-event idempotency
  dead-letter path for unsupported schema
  bounded asynchronous assertions with deadline
```

Nếu CI bị giới hạn thời gian, tách test contract chạy mọi commit và integration/fault tests chạy theo pipeline. **Không bỏ integration tests trước khi đổi schemaVersion ở producer**, vì Jackson unit test không chứng minh exchange/binding/ACK/DB transaction.

### 20.2. Định nghĩa PASS/FAIL đúng tầng

- **PASS encode/decode:** codec đọc JSON đúng, nhưng broker chưa được thử.
- **PASS routing:** message đi đúng queue và không bị returned, nhưng DB chưa được thử.
- **PASS consumer:** listener đã gọi xử lý, nhưng transaction có thể rollback.
- **PASS business:** processed ledger và projection commit đúng, không duplicate side effect.
- **PASS reliability:** trong retry/failover, logical event cuối cùng đạt business outcome hoặc được phân loại terminal/quarantine rõ ràng; không yêu cầu RabbitMQ “không bao giờ redeliver”.

Không gộp tất cả thành một boolean `messageSentSuccessfully`.

## 21. Bài tập mở rộng

### Bài A — Viết consumer cho v1/v2 và giải thích default

Cho JSON:

```json
{
  "eventId": "95a4f57d-34b1-4a85-aa63-84dc88585440",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T09:00:00Z",
  "payload": {
    "orderId": "ORD-EXP-A",
    "totalMinor": 32000,
    "currency": "VND"
  }
}
```

Viết kết quả `NormalizedOrder` tương ứng và giải thích vì sao `salesChannel=UNKNOWN` không đồng nghĩa producer v1 đã gửi một giá trị `UNKNOWN`. Nêu rủi ro nếu business dùng default như một dữ kiện đã xác thực.

### Bài B — Breaking change dù JSON type vẫn hợp lệ

Một producer v3 vẫn phát `totalMinor` kiểu integer nhưng chuyển ngầm từ đơn vị tiền nhỏ nhất sang đơn vị tiền chính. JSON Schema có thể **không** phát hiện sự thay đổi ngữ nghĩa đó. Hãy thiết kế contract/version mới, migration rule và test cảnh báo sai số tiền trước khi consumer tính toán.

### Bài C — Replay cùng event ID sau confirm UNKNOWN

Producer publish `eventId=E`, broker nhận và lưu nhưng connection mất trước confirm đến. Producer retry với attempt ID mới. Hãy thiết kế bảng trạng thái outbox và kiểm thử:

- Unknown outcome phải được ghi thế nào?
- Consumer chặn duplicate bằng unique key nào?
- Nếu payment API đã được gọi ở attempt đầu, idempotency key của API ngoài phải là gì?
- Khi nào có thể đánh dấu logical event hoàn tất?

### Bài D — Schema v2 thêm list items

Đề xuất `schemaVersion=3` có `payload.items` chứa các line items. Thiết kế JSON Schema giới hạn `minItems/maxItems`, SKU, số lượng không âm, đơn vị/giá; nêu mối quan hệ giữa `totalMinor` và tổng các items. Nếu v3 required items, có thể upcast v1/v2 thành data hợp lệ không, hay cần một contract/event type mới?

### Bài E — Ưu tiên consumer-first rollout

Hệ thống có 20 consumers của cùng queue; 15 đã nâng parser v1+v2, 5 vẫn chỉ hỗ trợ v1. Có nên bật producer v2 5% không? Giải thích dựa trên competing consumers và cách chọn một trong hai phương án: hoàn thành rollout toàn bộ readers trước, hoặc tách route/queue cohort có kiểm soát.

### Bài F — DLQ schema mismatch

Sau rollout, DLQ tăng 3.000 messages với `schemaVersion=3` mà Inventory chưa hỗ trợ. Hãy lập runbook:

1. Cô lập nhóm messages và đếm affected event IDs.
2. Ngừng/rollback feature flag phát v3.
3. Kiểm tra payload semantics và version compatibility.
4. Cập nhật parser/schema/tests, thử trong staging.
5. Replay bounded/idempotent, kiểm tra processed ledger và backlog.
6. Khi nào phải dừng replay để tránh duplicate business side effects?

### Bài G — Đánh giá ý nghĩa của 202 và ACK

HTTP trả `202`, RabbitTemplate gửi không ném exception, publisher confirm ACK, nhưng consumer database không có row. Hãy liệt kê **ít nhất bốn** đường nguyên nhân khác nhau (routing sai, TTL, DLX, listener offline, ACK sớm, DB failure...) và phép quan sát tương ứng.

### Bài H — Thêm trường optional có dữ liệu nhạy cảm

Team Product muốn thêm `customerEmail` vào v3 để tiện báo cáo. Viết phân tích về quyền truy cập của mọi queue bindings, DLQ retention, redaction logs, encryption và data minimization. Vì sao hợp đồng “thêm optional field” vẫn có thể là thay đổi cần security review?

## 22. Checklist trước khi triển khai production

### 22.1. Hợp đồng và thiết kế dữ liệu

- [ ] Có owner của event family `OrderCreated` và schema v1/v2 bất biến.
- [ ] Envelope fields và eventId/occurredAt semantics được thống nhất.
- [ ] Trường `totalMinor` là integer, đơn vị tiền/currency đã được chuẩn hóa.
- [ ] v2 chỉ thêm field optional có default được business owner chấp thuận.
- [ ] Consumer validate types/lengths/enums/size và từ chối version chưa hỗ trợ.
- [ ] Có JSON Schema/contract tests (bao gồm semantic compatibility), format assertion nếu cần.
- [ ] Không dựa vào Java class FQCN hoặc automatic polymorphic deserialization như public contract.
- [ ] Có kế hoạch giữ parser v1 trong backlog/DLQ/replay retention window.

### 22.2. RabbitMQ topology và reliability

- [ ] Exchange/type/routing key/bindings/queue/vhost được khai báo và kiểm thử.
- [ ] Queue type và replication/majority phù hợp production SLO (không suy từ lab 1 node).
- [ ] Publisher correlated confirms và mandatory returns được bật/đo.
- [ ] HTTP 202/send returned/confirm ACK/business commit được phân biệt trong metrics.
- [ ] Pending confirms/unknown outcomes có deadline, bounded retry và durable outbox nếu cần RPO.
- [ ] Consumer ACK sau business commit; không nuốt exception.
- [ ] Transient retry có backoff, retry budget và terminal DLQ; poison schema không retry vô hạn.
- [ ] DLX/DLQ/permissions/dead-letter guarantees theo queue type/version đã test.
- [ ] Không xóa/redeclare queue chỉ vì arguments mismatch; có migration plan.

### 22.3. Database và idempotency

- [ ] Unique key `(consumer_name,event_id)` tồn tại và được bảo vệ bằng transaction.
- [ ] Projection write và processed-event row commit/rollback cùng nhau.
- [ ] Duplicate event không tạo double inventory/payment side effect.
- [ ] Cùng orderId nhưng eventId khác được phân loại thành domain conflict.
- [ ] External API side effects có idempotency keys hoặc saga/outbox.
- [ ] Có migration tool cho schema DB, không dùng `schema.sql` auto-init runtime production tùy ý.

### 22.4. Rollout v2 và observability

- [ ] Consumers v1+v2 đã triển khai **toàn bộ** trước khi bật v2 trên shared queue.
- [ ] Canary producer v2 đã chạy contract + E2E test và có rollback/feature flag.
- [ ] V1 backlog/retry/DLQ và long-term replay đã được kiểm kê.
- [ ] Metrics theo schemaVersion, decode success/reject, DLQ, ACK/return/unknown và business commits sẵn sàng.
- [ ] Logs có `eventId`/`attemptId`, timestamps UTC, không có payload nhạy cảm.
- [ ] No data trong dashboard được phân biệt với số 0 thật.
- [ ] Alert có owner/runbook và hard STOP khi unknown schema hoặc data corruption tăng.
- [ ] Không loại bỏ parser v1 chỉ vì một thời điểm queue ready=0.

### 22.5. Bảo mật

- [ ] TLS, certificate hostname verification, network restrictions và least-privilege user permissions.
- [ ] Secrets không nằm trong Git, Docker image, logs hoặc command-line history.
- [ ] Management API/Actuator/Prometheus không mở public không kiểm soát.
- [ ] JSON validation/size limits và trusted schema/version dispatch được áp dụng.
- [ ] PII/data classification, DLQ retention và replay access đã được review.

## 23. Câu hỏi tự kiểm tra

1. Vì sao contract JSON phải độc lập với tên class Java của producer?
2. Envelope `eventId` khác `attemptId` như thế nào?
3. Vì sao publisher confirm ACK không bằng consumer DB commit?
4. Vì sao một unroutable publish vẫn có thể nhận confirm ACK?
5. `mandatory` và publisher returns giải quyết vấn đề gì?
6. `schemaVersion` nên được đặt ở đâu, vì sao header và body không được mâu thuẫn?
7. Trong v2, `salesChannel` là optional; khi thiếu và khi `null` có cùng ý nghĩa không?
8. Vì sao việc thêm optional JSON field chưa đủ bảo đảm old consumer strict version vẫn đọc được?
9. Vì sao phải rollout consumers hỗ trợ v1+v2 trước producers v2?
10. `JsonNode`/version dispatcher khác deserialize thẳng DTO v2 thế nào?
11. Vì sao không được deserialize mọi unknown version như v2?
12. Format assertion trong JSON Schema có thể ảnh hưởng kiểm tra UUID/`date-time` thế nào?
13. Vì sao nên dùng integer `totalMinor` thay vì `double`?
14. Nếu đổi đơn vị tiền nhưng giữ nguyên JSON integer, đó có phải breaking change không?
15. `MessageProperties.CONTENT_TYPE_JSON` là gì; content type và payload bytes có thể mâu thuẫn không?
16. Tại sao một queue `.quorum()` trên broker single-node không có HA?
17. DLX có đảm bảo 100% lưu message vào DLQ trong mọi failure không?
18. Spring `acknowledge-mode: auto` có bằng RabbitMQ Java Client `autoAck=true` không?
19. Nếu DB commit xong nhưng ACK chưa tới broker, message có thể redeliver không?
20. Vì sao unique constraint phải nằm trong database bền vững thay vì memory `Set`?
21. `ON CONFLICT DO NOTHING` trong hai bảng ở lab có vai trò khác nhau thế nào?
22. Khi cùng orderId nhưng eventId khác, vì sao phải báo domain conflict?
23. Điều gì sai nếu controller coi HTTP 202 là event đã xử lý?
24. Tại sao unit test codec chưa chứng minh exchange/binding/consumer hoạt động?
25. Cách Testcontainers dùng dynamic host/port giúp giảm phụ thuộc vào máy dev thế nào?
26. Vì sao retry mọi loại lỗi liên tục có thể làm queue chậm và DLQ tăng?
27. Khi replay một event v1 từ DLQ sau deployment v2, cần giữ gì và kiểm tra gì?
28. Vì sao không dùng `eventId` làm Prometheus label?
29. Khi nào nên tạo event type mới thay vì mở rộng `OrderCreated`?
30. Điều kiện nào chứng minh rollout v2 thành công ở **tầng nghiệp vụ**?

## 24. Tài liệu tham khảo để kiểm tra theo phiên bản

- RabbitMQ **Exchanges**: https://www.rabbitmq.com/docs/exchanges
- RabbitMQ **Publishers, Routing and Mandatory**: https://www.rabbitmq.com/docs/publishers
- RabbitMQ **Consumer Acknowledgements and Publisher Confirms**: https://www.rabbitmq.com/docs/confirms
- RabbitMQ **Quorum Queues**: https://www.rabbitmq.com/docs/quorum-queues
- RabbitMQ **Dead Letter Exchanges**: https://www.rabbitmq.com/docs/dlx
- RabbitMQ **Monitoring**: https://www.rabbitmq.com/docs/monitoring
- Spring AMQP **Reference Documentation**: https://docs.spring.io/spring-amqp/reference/
- Spring Boot **Reference Documentation**: https://docs.spring.io/spring-boot/reference/
- JSON Schema **Draft 2020-12**: https://json-schema.org/draft/2020-12
- Testcontainers **RabbitMQ Module**: https://java.testcontainers.org/modules/rabbitmq/

RabbitMQ, Spring Boot, Spring AMQP, Jackson, Java và Testcontainers đều có phiên bản/cơ chế triển khai khác nhau. Trước khi dùng thật, đối chiếu tài liệu của **đúng phiên bản đang chạy** và release notes, đặc biệt là publisher callbacks, retry interceptors, quorum dead-lettering, Operator behavior, JSON Schema format assertions và security configuration. Những tên host/URL/data trong bài đều là dữ liệu minh họa.

**Tiêu chí hoàn thành:** người học dựng được RabbitMQ + PostgreSQL lab và Spring Boot publisher/consumer; xác định JSON contract `OrderCreated` v1/v2 với envelope/schemaVersion; phát v1/v2 qua AMQP với content type, correlated publisher confirms và mandatory returns; decode/validate/upcast v1 vào model chuẩn; commit PostgreSQL đúng transaction với unique event ledger để chống duplicate; quan sát reject/DLQ khi schema invalid; kiểm thử routing, unknown confirm, redelivery và retry có giới hạn; triển khai consumers hỗ trợ cả hai phiên bản **trước** producer v2; và nghiệm thu bằng publisher outcome, queue state **cùng business DB commit**, chứ không chỉ bằng HTTP 202 hoặc queue ready=0.

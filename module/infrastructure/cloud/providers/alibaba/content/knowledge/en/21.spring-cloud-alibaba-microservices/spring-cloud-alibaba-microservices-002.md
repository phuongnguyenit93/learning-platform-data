# Kiểm tra tương thích JDK, Spring Boot và Spring Cloud

## 1. Vì sao kiểm tra tương thích là bước đầu tiên của microservices?

Một nhóm phát triển ứng dụng bán hàng trên **Alibaba Cloud**: Spring Boot phục vụ API, Spring Cloud dùng service discovery/load balancing/gateway, **Spring Cloud Alibaba** tích hợp **Nacos**, **Sentinel**, **RocketMQ** và **Seata** theo nhu cầu. Ứng dụng chạy trên **Elastic Compute Service (ECS)** hoặc **Container Service for Kubernetes (ACK)**, kết nối **ApsaraDB RDS**, **OSS** và các dịch vụ mạng qua **VPC**.

Nhóm chuẩn bị nâng từ Java 8, Spring Boot 2.x lên Java 21, Spring Boot 3.5 hoặc 4.0. Nếu chỉ đổi `<java.version>`, có thể gặp lỗi:

- `UnsupportedClassVersionError` vì container chạy JDK cũ.
- `NoSuchMethodError` vì transitive dependency mang phiên bản Spring Framework không phù hợp.
- `ClassNotFoundException: javax.servlet...` do chuyển sang Jakarta EE trong Spring Boot 3+.
- `APPLICATION FAILED TO START` do Spring Cloud release train không hỗ trợ bản Spring Boot thực tế.
- Nacos không tải config vì app đời mới không còn dùng cùng đường `bootstrap.yml`.
- Discovery service không đăng ký được vì Nacos **client** đã nâng nhưng Nacos **server** trên môi trường chưa sẵn sàng.

Vì vậy, kiểm tra tương thích không chỉ là “Java version >= 17”. Cần khóa **một bộ phiên bản được công bố hỗ trợ**, kiểm resolved dependencies, xác thực runtime và thử tích hợp thật với Alibaba Cloud.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu thiết kế và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, RDS đến container/serverless và sự kiện, đồng thời kiểm soát an toàn, mở rộng, giám sát và chi phí. Bài nằm trong chương **Microservices với Spring Cloud Alibaba**, có đề bài trực tiếp **Kiểm tra tương thích JDK, Spring Boot và Spring Cloud**.

### Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Phân biệt **JDK build**, **Java bytecode target**, **JRE chạy ứng dụng**, **Spring Framework**, **Spring Boot**, **Spring Cloud release train** và **Spring Cloud Alibaba release**.
2. Tra **ma trận phiên bản chính thức** thay vì ghép các bản gần số với nhau.
3. Tạo `pom.xml`/`build.gradle.kts` dùng **Spring Boot dependency management + Spring Cloud BOM + Spring Cloud Alibaba BOM**.
4. Dùng Maven `help:effective-pom`/`dependency:tree` và Gradle `dependencies`/`dependencyInsight` để kiểm phiên bản **thực tế**.
5. Chẩn đoán lỗi JVM bytecode, package `javax`/`jakarta`, dependency convergence, Jackson, Nacos bootstrap/config import và cloud compatibility verifier.
6. Thiết kế CI/CD có **JDK toolchain, integration tests, SBOM, image runtime verification** và quy trình nâng cấp/canary rollback.
7. Giải thích vì sao build chạy local nhưng ECS/ACK không hoạt động, và lập checklist triển khai an toàn lên Alibaba Cloud.

> **Phạm vi và nguyên tắc:** Ví dụ Java dùng Spring Cloud Alibaba **2025.0.0.0** (Spring Boot **3.5.0**) hoặc **2025.1.0.0** (Spring Boot **4.0.0**) theo bảng phát hành **2025.x** được truy cập ngày **29/11/2026**. Đây là các **điểm tương thích được công bố**, không phải khuyến nghị dùng bản patch `.0` cũ cho production. Trong production hãy chọn bản vá bảo mật hiện hành **thuộc cùng nhánh được hỗ trợ**, xác minh release notes và kiểm thử lại. Mọi lệnh trong bài chỉ là hướng dẫn, **không chạy trên dự án/tài nguyên thật** ngoài lab được ủy quyền.

## 2. Bản đồ các tầng phiên bản trong một ứng dụng

```mermaid
flowchart TB
    JDK["JDK / JVM runtime<br/>17, 21, 25..."]
    FW["Spring Framework<br/>6.2.x hoặc 7.0.x"]
    BOOT["Spring Boot<br/>3.5.x hoặc 4.0.x"]
    CLOUD["Spring Cloud Release Train<br/>2025.0.x hoặc 2025.1.x"]
    SCA["Spring Cloud Alibaba<br/>2025.0.0.0 / 2025.1.0.0"]
    ST["Alibaba starters<br/>Nacos / Sentinel / RocketMQ / Seata"]
    SERVER["Managed services<br/>MSE Nacos / RocketMQ / RDS"]
    JDK --> FW --> BOOT --> CLOUD --> SCA --> ST
    ST -. "network + protocol + auth" .-> SERVER
```

**Đây là sơ đồ phụ thuộc về khả năng tương thích, không phải toàn bộ dependency tree Maven.** Spring Boot sử dụng Spring Framework; Spring Cloud modules có thể sử dụng cả Boot/Framework; Spring Cloud Alibaba starters mang các thư viện client bổ sung. Một `pom.xml` có thể **compile** dù bộ thư viện không tương thích **runtime**.

| Tầng | Có gì? | Chốt phiên bản bằng | Dấu hiệu lỗi điển hình |
|---|---|---|---|
**JDK build** | `javac`/toolchain, Maven/Gradle daemon | Toolchain, CI image, `JAVA_HOME` | Unsupported release, plugin không chạy |
**Java bytecode** | Class-file major version | `--release` / compiler options | Runtime JDK cũ hơn target |
**JVM runtime** | Java trong ECS/ACK image hoặc máy | Base image digest/JDK version | `UnsupportedClassVersionError` |
**Spring Framework** | Core/Beans/Web/Security integration | Boot BOM | `NoSuchMethodError`/`LinkageError` |
**Spring Boot** | Auto-config/starters/plugin | Parent/BOM | Starter/Actuator/Security API mismatch |
**Spring Cloud** | Gateway, LoadBalancer, OpenFeign, Commons | Release train BOM | Compatibility verification fail |
**Spring Cloud Alibaba** | Nacos/Sentinel/Seata/RocketMQ integrations | Alibaba BOM | Starter class/config/API mismatch |
**Middleware client** | Nacos Client, RocketMQ Client, Seata, etc. | SCA BOM theo nhánh | Registry/protocol/serialization fail |
**Managed server** | MSE Nacos, ApsaraMQ, database | Alibaba Cloud service version/edition | Handshake/auth/port/namespace mismatch |

### 2.1. “JDK 21” có thể chỉ một trong ba thứ

- **JDK 21 để chạy Maven:** `mvn -v` báo Java 21.
- **Java bytecode 17:** compiler dùng JDK 21 nhưng đặt `--release 17`.
- **Container runtime Java 17:** app được phát hành và chạy trên JRE/JDK 17.

Trường hợp này hợp lệ nếu mọi thư viện hỗ trợ 17. Ngược lại, nếu output class-file version 65 (Java 21) mà container chỉ có Java 17 (tối đa 61), ứng dụng **không thể chạy**, dù Maven build trên laptop thành công.

### 2.2. “Đang dùng Spring Cloud Alibaba” không có nghĩa cloud backend tự khớp

Spring Cloud Alibaba **client integration** chạy cùng Spring Boot, còn **MSE Nacos server**, **ApsaraMQ for RocketMQ** hay Seata server là những **đầu cuối mạng** với versions, ports, ACL và security modes riêng. Cặp Maven BOM đúng chưa chứng minh client tương thích với managed server hoặc IAM/network.

## 3. Ma trận chính thức Spring Cloud Alibaba – Cloud – Boot – JDK

### 3.1. Các bộ ba phiên bản được tài liệu 2025.x công bố

Nguồn gốc: [Spring Cloud Alibaba Release Notes – 2025.x](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/) và [Spring Cloud Alibaba GitHub releases](https://github.com/alibaba/spring-cloud-alibaba/releases).

| Spring Cloud Alibaba BOM | Spring Cloud train | Spring Boot được công bố căn chỉnh | JDK tối thiểu | Ghi chú |
|---|---|---|---|---|
**`2025.1.0.0`** | **`2025.1.0`** | **`4.0.0`**, nhánh `4.0.x` | **17+** | Spring Framework 7, Nacos 3.1.1 |
| **`2025.0.0.0`** | **`2025.0.0`** | **`3.5.0`**, nhánh `3.5.x` | **17+** | Spring Framework 6.2, Nacos 3.0.3 |
| Nhánh **`2023.x`** | `2023.x` | `3.2.x` theo bảng nhánh SCA | **17+** | Hệ cũ; kiểm release/patch cụ thể |
| Nhánh **`2022.x`** | `2022.x` | `3.0.x` theo bảng nhánh SCA | **17+** | Hệ cũ; không suy hỗ trợ 3.5 |
| Nhánh **`2021.x`** | `2021.x` | `2.6.x` theo bảng nhánh SCA | **8+** | Hệ Spring Boot 2, javax-era; kiểm hỗ trợ bảo mật |

**Điểm đọc bảng quan trọng:**

1. `2025.1.0.0` (Alibaba) **không** đồng nghĩa Spring Cloud `2025.1.0.0`; Spring Cloud train là `2025.1.0`.
2. JDK `17+` là **mốc tối thiểu** trong công bố, không bảo đảm mọi **JDK 25/26/27** và mọi native plugin/driver đã được test.
3. Thứ tự Spring Cloud Alibaba `2025.1` không có nghĩa tương thích tùy ý với **Spring Boot 4.1/4.2**.
4. `3.5.0` và `4.0.0` là **bản căn chỉnh ban đầu** trong Release Notes; cập nhật patch cần đọc bảng support Spring Cloud, Boot release notes, Alibaba release notes và chạy integration regression.
5. Với Boot 2.x/JDK 8, **không dùng BOM 2025.x** rồi tắt Compatibility Verifier để “ép chạy”.

### 3.2. Tại sao Spring Cloud train phải khớp Boot?

Spring Cloud team công bố release train theo **thế hệ Spring Boot**, không theo số nhỏ lẻ:

| Spring Cloud train | Spring Boot generation | Bằng chứng |
|---|---|---|
`2025.0.x` – Northfields | `3.5.x` | Bảng [Spring Cloud project](https://spring.io/projects/spring-cloud/) |
`2025.1.x` – Oakwood | `4.0.x`; `4.1.x` từ **Spring Cloud 2025.1.2** | Bảng Spring Cloud project theo release |
`2026.0.x` | Spring Boot thế hệ tiếp theo theo release train | **Không tự ghép SCA 2025.1.0.0** khi Alibaba chưa công bố tương thích |

**SCA và Spring Cloud có nhịp phát hành khác nhau.** Ví dụ Spring Cloud `2025.1.2` có thể hỗ trợ Boot `4.1.x`, nhưng **điều đó không chứng minh** SCA `2025.1.0.0` đã tích hợp được mọi Spring Boot 4.1 API. Phải kiểm từng Spring Cloud Alibaba starter, CI/release notes và test.

### 3.3. Bảng tương thích Boot không đồng nghĩa Support Lifecycle

Một bộ 3 bản compile được có thể đã hết **OSS support/security patch**. Cần kiểm đồng thời:

- Có thuộc **supported release train** tại ngày triển khai không?
- Có security fixes cho Spring Framework/Boot/Cloud/Netty/Jackson/Log4j không?
- Team có thể nâng patch mà không phải thay major APIs không?
- Alibaba Cloud MSE/Nacos/RocketMQ và JDBC drivers còn hỗ trợ client đó không?
- JDK vendor/distribution/version còn nhận bản vá bảo mật và tương thích container image không?

**Chọn đúng phiên bản tại thời điểm viết bài không thay chiến lược update hàng tháng/quý.**

## 4. Đọc quy tắc version: BOM, train, major, minor, patch

### 4.1. Spring Boot: version của framework runtime

Ví dụ `3.5.0`: 3 là major, 5 là minor, 0 là patch. Nhưng Spring Boot `4.0.0` không chỉ là đổi “3 → 4”: có cập nhật Spring Framework 7, Jakarta/Servlet generation, Jackson 3 và modularization; phải đọc migration guide.

### 4.2. Spring Cloud: release train

Tên `2025.0.0` là một **release train** quy tụ versions của **Spring Cloud Commons, Gateway, OpenFeign, LoadBalancer, Stream, CircuitBreaker**. Không thêm dependency `spring-cloud-openfeign-core:randomVersion` để “mới hơn” và mong BOM sửa mọi binary mismatch.

### 4.3. Spring Cloud Alibaba: release theo train Spring Cloud nhưng không trùng số

Ví dụ `2025.0.0.0` có **bốn thành phần số**. Đây là artifact BOM của nhà phát triển **com.alibaba.cloud**, quản lý versions của Alibaba starters và một số middleware clients theo tested line. Nếu copy Nacos starter version `2023.x` vào app dùng BOM `2025.0.x`, BOM không nhất thiết override version bạn đã ghi tường minh trên dependency.

### 4.4. Không được đoán “bản mới hơn” bằng số phiên bản đơn lẻ

Khi nâng **một thành phần** (ví dụ `nacos-client 3.0.3 → 3.1.1`), cần kiểm:

- SCA BOM của release mới có nâng client không?
- Nacos server/managed MSE endpoint có hỗ trợ giao thức và auth mới không?
- Java/Jackson/Netty/gRPC transitive dependencies có đổi API không?
- Network policies/ports/server TLS options có thay đổi không?
- Client startup/readiness graceful shutdown khác ra sao?

Do đó, nâng **một bộ version đã test** thường an toàn hơn ép từng jar ở layer thấp nhất.

## 5. Yêu cầu JDK và build tools cho Boot 3.5 và 4.0

Theo [Spring Boot 3.5 System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html) và [Spring Boot 4.0 System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html):

| Thuộc tính | Boot 3.5.x | Boot 4.0.x |
|---|---|---|
JDK tối thiểu | **Java 17** | **Java 17** |
Spring Framework | **6.2.x** | **7.0.x** |
Servlet generation | Jakarta Servlet **6.0** (ví dụ Tomcat 10.1) | Jakarta Servlet **6.1** (ví dụ Tomcat 11) |
Maven | **3.6.3+** | **3.6.3+** |
Gradle (khung docs nhánh) | 7.6.4+ hoặc 8.4+ | 8.14+ hoặc 9.x theo doc nhánh |
Một điểm căn chỉnh SCA | SCA `2025.0.0.0` | SCA `2025.1.0.0` |

**Không nhầm “JDK 17 minimum” với “build tooling nào cũng chạy trên 17”:** Một số Gradle plugins, annotation processors, Maven extensions hoặc build tool source có thể yêu cầu JDK build mới hơn. Nếu ứng dụng chạy Java 17 nhưng build tool plugin cần Java 21, đó là hai ràng buộc khác nhau. Ví dụ source branch SCA 2025.1.x có thể tự chạy Maven build bằng một JDK mới hơn, dù **artifact release** công bố Java target 17.

### 5.1. JDK LTS và lựa chọn thực tế

JDK **17**, **21** và **25** đều thuộc các nhánh LTS phổ biến giai đoạn 2026. Đối với dự án mới, ưu tiên JDK có lifecycle/patching phù hợp với tổ chức và được **tất cả** Spring Boot/Cloud/Alibaba starters, JDBC drivers, monitoring agents và base image xác nhận. Có thể chọn **Java 21** cho môi trường vận hành nếu toàn bộ stack đã được kiểm; không áp JDK 25 chỉ vì “bản LTS mới nhất” khi tooling chưa hỗ trợ.

### 5.2. Bảng class-file major version

| Java target | Class-file major | Kết quả nếu chạy JVM cũ |
|---|---|---|
Java 8 | **52** | Java 8+ đọc được target 8 nếu APIs tương thích |
Java 11 | **55** | Java 8 không đọc được |
Java 17 | **61** | Java 11 không đọc được |
Java 21 | **65** | Java 17 không đọc được |
Java 25 | **69** | Java 21 không đọc được |

Ví dụ `Unsupported class file major version 65` báo thư viện/class build cho Java 21 nhưng công cụ phân tích hoặc runtime chưa hỗ trợ. Không giả định lỗi luôn do JVM runtime: một bản Gradle/ASM/ByteBuddy cũ cũng có thể không đọc được class-file mới.

### 5.3. `sourceCompatibility` khác `--release`

Nếu build bằng JDK 21 nhưng `sourceCompatibility=17`/`targetCompatibility=17`, compiler có thể vẫn cho phép gọi API JDK 21 không tồn tại ở 17 nếu không cấu hình bootclasspath đúng. `--release 17` vừa giới hạn cú pháp/bytecode, vừa hạn chế **Java SE APIs theo target**. Dùng compiler release và toolchain thích hợp, không chỉ đổi IDE SDK.

## 6. Spring Boot 2 → 3 và 3 → 4 là hai cuộc nâng cấp khác nhau

### 6.1. Từ Spring Boot 2.x lên 3.x

Những thay đổi chính:

- Java 8/11 → tối thiểu Java 17.
- Spring Framework 5.x → 6.x.
- Nhiều APIs `javax.*` → **`jakarta.*`** (Servlet, Validation, Persistence...) theo Jakarta EE generation.
- Spring Security 5 → 6, cấu hình filter chain/authorization khác.
- Hibernate 5 → 6 ở JPA stack, thay đổi SQL/type/identifier semantics.
- Spring Boot configuration properties/Actuator/metrics có thay đổi.
- Spring Cloud train/Spring Cloud Alibaba starters cần **nâng đồng bộ**, không chỉ bump Boot.

**Không thay toàn bộ chuỗi `javax` bằng `jakarta` một cách máy móc**: `javax.sql.DataSource`, `javax.crypto` hoặc `javax.net` vẫn là Java SE và không đổi. Chỉ chuyển các APIs thuộc Jakarta EE migration, dựa trên dependency/import thực tế.

### 6.2. Từ Spring Boot 3.5 lên 4.0

Ngoài Spring Framework 7/Servlet 6.1, Boot 4 có thay đổi **modular starters và Jackson 3.x**. Một số thư viện/serializers, Security/custom filters, Spring MVC handlers, Actuator customization, Nacos/Sentinel/RocketMQ client glue có thể chịu tác động; các starters cần nhánh **SCA 2025.1.x** thay vì SCA `2025.0.x`.

Theo [GitHub release 2025.1.0.0](https://github.com/alibaba/spring-cloud-alibaba/releases), SCA:

- Bổ sung hỗ trợ **Boot 4.0 + Spring Cloud 2025.1.0**.
- Chuyển Nacos Config sang **`spring.config.import`**, không hỗ trợ bootstrap cách cũ trong nhánh 2025.1.
- Cập nhật Nacos Client lên **3.1.1**.
- Điều chỉnh Sentinel để làm việc với **Jackson 3**.
- Cập nhật RocketMQ integration, Seata/WebFlux compatibility.

**Khác biệt patch vẫn có thể quan trọng.** Không tự kết luận mọi ứng dụng Boot 3.5 + Alibaba 2025.0 đều nâng được 4.0 trong một commit: có thể cần sửa imports, generated code, security, tests và observability SDK.

### 6.3. Kiểm trùng transitive libraries ở thời điểm nâng

Một dependency cũ có thể kéo vào:

- `spring-core` hoặc `spring-web` khác major với Boot BOM.
- `spring-cloud-commons` hoặc `spring-cloud-gateway-server` khác train.
- `jackson-databind` (Jackson 2) và Jackson 3 cùng tồn tại với expectation khác nhau.
- `javax.servlet-api`/`javax.validation-api` theo code cũ.
- `grpc-`, `netty-`, `protobuf-java`, `nacos-client` với phiên bản không đúng.

Vì thế phải kiểm **resolved dependency graph, BOM conflicts, bytecode và runtime** chứ không chỉ dòng version trong file build.

## 7. Bảng phiên bản middleware do Spring Cloud Alibaba quản lý

Nguồn: [Spring Cloud Alibaba 2025.x Component Version Relationship](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/).

| SCA Release | Nacos Client | Sentinel | RocketMQ | Seata | SchedulerX |
|---|---|---|---|---|---|
**`2025.0.0.0`** | **`3.0.3`** | `1.8.9` | `5.3.1` | `2.5.0` | `1.13.1` |
**`2025.1.0.0`** | **`3.1.1`** | `1.8.9` | `5.3.1` | `2.5.0` | `1.13.3` |

Đây là **component compatibility versions do SCA công bố**, **không phải** version server của **MSE Nacos**, **ApsaraMQ RocketMQ instance** hoặc version của **Seata Server** trên Alibaba Cloud. Việc một BOM quản lý RocketMQ Client `5.3.1` không tự đảm bảo API 4.x tutorials/managed RocketMQ editions hoàn toàn tương thích.

### 7.1. Bảng kiểm hai phía client/server

| Hệ thống | Client side | Server/Managed side |
|---|---|---|
Nacos | `nacos-client` qua SCA starter | MSE Nacos server edition/version, auth, port, TLS |
RocketMQ | SCA integration + RocketMQ Java client/SDK | ApsaraMQ for RocketMQ instance version/protocol/topic type |
Sentinel | Sentinel core/starter/datasource | Sentinel dashboard/rules source, version/api support |
Seata | Seata client/starter | Seata Server cluster/transaction mode và DB schema |
Spring Cloud Gateway | Gateway artifact theo Cloud train | API Gateway managed (nếu dùng) là **sản phẩm riêng**, không tự trùng libraries |

Trong Alibaba Cloud, nên sử dụng **MSE Nacos/Sentinel-related managed integrations** theo hướng dẫn của dịch vụ và cấu hình **VPC, RAM/ACL, TLS, endpoint, namespaces/data IDs** phù hợp. Maven dependency version là điều kiện cần, chưa đủ.

## 8. Quy trình chọn phiên bản cho dự án mới và hệ thống cũ

```mermaid
flowchart TD
    START["Dự án cần Spring Cloud Alibaba"]
    Q{"Đã có Spring Boot/JDK cũ?"}
    E["Inventory hiện trạng: Boot, Cloud, Alibaba, Java, dependencies"]
    N["Định nghĩa yêu cầu JDK, support, middleware, SDK"]
    B{"Cần Spring Boot 4-specific features?"}
    V35["Candidate: Boot 3.5.x<br/>Cloud 2025.0.x<br/>Alibaba 2025.0.x"]
    V40["Candidate: Boot 4.0.x<br/>Cloud 2025.1.x<br/>Alibaba 2025.1.x"]
    CHECK["Kiểm release matrix, current patches,<br/>JDK runtime, managed services"]
    TEST["Build, integration, runtime, security scan"]
    GO{"Tất cả checks PASS?"}
    PROD["Release có canary / rollback"]
    REWORK["Chọn lại tested tuple / sửa dependencies"]
    START --> Q
    Q -- "Có" --> E --> N
    Q -- "Không" --> N
    N --> B
    B -- "Không" --> V35 --> CHECK
    B -- "Có" --> V40 --> CHECK
    CHECK --> TEST --> GO
    GO -- "Có" --> PROD
    GO -- "Không" --> REWORK --> CHECK
```

### 8.1. Dự án mới không cần tính năng Boot 4

Nếu hệ thống có nhiều third-party starters chưa được xác nhận chạy với Spring Framework 7/Jackson 3, **Spring Boot 3.5 + Spring Cloud 2025.0 + SCA 2025.0** là một candidate phù hợp theo ma trận. Tuy nhiên nên chọn patch versions còn hỗ trợ, cập nhật CVE, và kiểm MSE Nacos/Seata/RocketMQ integration; không khóa mãi Boot `3.5.0`.

### 8.2. Dự án muốn lên Boot 4

Chọn **Spring Cloud Alibaba 2025.1.x** đã công bố căn chỉnh Boot 4.0, đồng thời migration Spring Framework 7, Jackson 3, Servlet 6.1, các starter artifacts/observability configs thay đổi. Nếu dự định dùng **Boot 4.1.x**, Spring Cloud 2025.1.2+ có support theo bảng của Spring Cloud nhưng **phải xác minh riêng Alibaba 2025.1 release/client support**.

### 8.3. Dự án JDK 8 và Boot 2.6

Không “nhảy trực tiếp” toàn bộ dependencies mà bỏ qua migration Jakarta:

1. Lập dependency inventory/vulnerability report.
2. Viết integration tests cho API/database/Nacos/queues.
3. Nâng JDK ở môi trường build và CI theo lộ trình.
4. Di chuyển code `javax` sang Jakarta ở phạm vi cần thiết.
5. Chọn bộ **Boot 3.5 + Cloud 2025.0 + Alibaba 2025.0** nếu đi theo đường đã công bố.
6. Chỉ xem Boot 4 sau khi version 3.5 chạy ổn định và component compatibility được xác minh.

Có thể có đường nâng trung gian qua Spring Boot 2.7 → 3.x tùy hệ thống; **không phải mọi dự án bắt buộc đi qua toàn bộ minor versions**. Chọn migration plan theo kiến trúc, tài liệu chính thức và test evidence.

## 9. Thu thập thông tin phiên bản của dự án trước khi sửa

### 9.1. Bảng kiểm inventory

| Loại | Cần ghi | Lấy từ đâu |
|---|---|---|
JDK chạy terminal | `java -version` | Shell trong môi trường build |
JDK chạy Maven | `mvn -version` | Maven output/JAVA_HOME |
JDK chạy Gradle | `./gradlew --version` | Gradle daemon/JVM |
Java compiler target | `<maven.compiler.release>` hoặc Gradle toolchain | Build config/effective pom |
Spring Boot | Parent/Plugin/BOM và `SpringBootVersion` runtime | POM/Gradle + application log |
Spring Cloud | `spring-cloud-dependencies` BOM/train | POM/Gradle resolved graph |
Spring Cloud Alibaba | `spring-cloud-alibaba-dependencies` BOM | POM/Gradle resolved graph |
Nacos/Sentinel/Seata/RocketMQ | Resolved jar versions | Dependency tree |
Framework/Jackson/Netty | Transitive resolved artifacts | Dependency tree/lockfile |
Runtime container JDK | `java -version` trong **image/Pod** | Image digest/deployment/runtime |
Alibaba Cloud endpoints | MSE Nacos server version/region, TLS, auth | Cloud console/resource spec |
Support/security | Release notes, security advisories, SBOM | Official docs/security scan |

### 9.2. Lệnh quan sát chỉ đọc trong workspace được phép

```bash
# Lệnh này để NGƯỜI HỌC chạy trong bản sao LAB/project của mình.
java -version
javac -version
mvn -version

# Nếu dự án dùng Maven Wrapper:
./mvnw --version

# Nếu dự án dùng Gradle Wrapper:
./gradlew --version
```

Trên Windows PowerShell dùng `.\mvnw.cmd --version` / `.\gradlew.bat --version`, trên Linux/macOS dùng scripts tương ứng. Kiểm `JAVA_HOME` và PATH; một máy có nhiều JDK có thể chạy Maven bằng JDK khác với lệnh `java` do shell/path tùy hệ điều hành.

### 9.3. Không chỉ nhìn `pom.xml` gốc

POM có thể có parent corporate, BOM import, Maven profiles, environment overrides và child modules. Một dependency không khai version chưa chắc đã có đúng version bạn tưởng; một dependency có version trực tiếp có thể phá quản lý BOM. Cần đọc **effective POM** và **dependency tree** sau resolution.

## 10. Maven: một bộ phụ thuộc được căn chỉnh bằng BOM

### 10.1. Ví dụ `pom.xml` cho nhánh 2025.0 / Spring Boot 3.5

Đây là **mẫu học tập** bám bộ ba chính thức **Boot 3.5.0 / Cloud 2025.0.0 / Alibaba 2025.0.0.0**. Trước production hãy thay bằng patch versions đã được xác nhận trong cùng nhánh; **đổi cả bộ và chạy test**, không cập nhật từng số theo suy đoán.

```xml
<?xml version="1.0" encoding="UTF-8"?>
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

    <groupId>example.commerce</groupId>
    <artifactId>orders-service</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>17</java.version>
        <maven.compiler.release>17</maven.compiler.release>
        <spring-cloud.version>2025.0.0</spring-cloud.version>
        <spring-cloud-alibaba.version>2025.0.0.0</spring-cloud-alibaba.version>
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
            <dependency>
                <groupId>com.alibaba.cloud</groupId>
                <artifactId>spring-cloud-alibaba-dependencies</artifactId>
                <version>${spring-cloud-alibaba.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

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
            <groupId>com.alibaba.cloud</groupId>
            <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
        </dependency>
        <dependency>
            <groupId>com.alibaba.cloud</groupId>
            <artifactId>spring-cloud-starter-alibaba-nacos-config</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-loadbalancer</artifactId>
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

Các tính năng Nacos trong POM **cần Nacos server test để chạy tích hợp**, nhưng Maven vẫn có thể build/test các phần không phụ thuộc Nacos khi cấu hình phù hợp. Nếu chỉ muốn kiểm ma trận Spring Boot/Cloud, có thể **bỏ Nacos starters** cho một baseline test rồi thêm từng starter trong giai đoạn integration.

### 10.2. Tại sao import hai BOM?

- **Spring Boot parent/BOM:** quản lý Spring Framework, starter, Jackson, Logback, Tomcat và nhiều dependencies phổ biến.
- **Spring Cloud BOM:** quản lý các modules `spring-cloud-*` của train tương ứng.
- **SCA BOM:** quản lý các `spring-cloud-starter-alibaba-*` và client dependencies theo release.

Maven `dependencyManagement` import không phải “dependency được đóng gói vào app”: đó là **quy tắc chọn version**. Những modules chưa được khai báo trong `<dependencies>` không tự được đưa vào classpath.

### 10.3. Khi dùng corporate parent

Nếu project phải kế thừa `company-parent` thay vì `spring-boot-starter-parent`, có thể import **Spring Boot BOM** và hai BOM Cloud/Alibaba trong `dependencyManagement`, đồng thời khai báo rõ versions của **spring-boot-maven-plugin**, compiler, surefire/failsafe... Parent Boot mang nhiều plugin management defaults; **chỉ import BOM không đồng nghĩa có cùng Maven plugin behavior như Boot parent**.

### 10.4. Không tự ghi versions lên từng starter

Tránh:

```xml
<!-- Không nên: dễ kéo starter thuộc một release khác. -->
<dependency>
    <groupId>com.alibaba.cloud</groupId>
    <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
    <version>2023.0.1.3</version>
</dependency>
```

Khi dùng SCA BOM `2025.0.0.0`, để BOM quản lý version starter. Nếu phải override vì CVE, ghi ADR, kiểm transitives và thiết lập **expiry để quay về BOM-aligned version** sau bản vá.

## 11. Gradle Kotlin DSL: BOM bằng native platform

Với Gradle, có thể dùng native **platform dependencies** để quản lý BOM; không bắt buộc dùng `io.spring.dependency-management` plugin nếu đã chọn native dependency constraints. Mẫu dưới đây bám bộ ba `3.5.0 / 2025.0.0 / 2025.0.0.0`.

```kotlin
plugins {
    java
    id("org.springframework.boot") version "3.5.0"
}

group = "example.commerce"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.5.0"))
    implementation(platform("org.springframework.cloud:spring-cloud-dependencies:2025.0.0"))
    implementation(platform("com.alibaba.cloud:spring-cloud-alibaba-dependencies:2025.0.0.0"))

    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("com.alibaba.cloud:spring-cloud-starter-alibaba-nacos-discovery")
    implementation("com.alibaba.cloud:spring-cloud-starter-alibaba-nacos-config")
    implementation("org.springframework.cloud:spring-cloud-starter-loadbalancer")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.withType<Test> {
    useJUnitPlatform()
}
```

Lưu ý:

- Gradle **native platform** có quy tắc dependency constraints và version conflict resolution khác với Maven BOM import; hãy dùng `dependencyInsight` để kiểm version thực tế.
- Plugin `org.springframework.boot` dùng version cùng Boot runtime. Đừng cài plugin 4.x nhưng import BOM 3.5 mà không có mục tiêu migration được thử.
- Gradle Wrapper phải thuộc version **được Spring Boot plugin và JDK build hỗ trợ**; không suy từ `gradle --version` global, dùng `./gradlew --version`.
- Nếu bạn dùng `io.spring.dependency-management` plugin, chọn **một chiến lược BOM rõ ràng**, tránh khai trùng/override khó truy nguyên.

## 12. BOM precedence và xung đột transitive dependencies

### 12.1. Direct version có thể thắng BOM

Maven `dependencyManagement` đặt default khi không ghi version trực tiếp. Nếu project khai:

```xml
<dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-core</artifactId>
    <version>6.0.0</version>
</dependency>
```

trong Spring Boot 3.5 (Spring Framework 6.2.x), bạn có thể kéo classpath chứa **spring-core 6.0** cùng spring-web/spring-context **6.2**, gây lỗi liên kết binary. Không ép riêng một Spring Framework module như vậy; để Boot BOM quản lý cả bộ hoặc áp bản vá được tài liệu chính thức công bố.

### 12.2. Không chỉ nhìn “omitted for conflict”

Một cây Maven có thể cho thấy:

```text
com.alibaba.cloud:spring-cloud-starter-alibaba-nacos-discovery:...
  com.alibaba.nacos:nacos-client:3.0.3
    io.grpc:grpc-netty-shaded:...

org.springframework.cloud:spring-cloud-commons:...
  org.springframework:spring-core:6.2.x
```

Ví dụ diễn giải, **không phải output thực của một POM đã resolve**. Khi có `omitted for conflict`, phải tìm xem **version nào được chọn**, và tại sao. Hai phiên bản trong dependency tree không nhất thiết cùng được đóng gói; Maven thường chọn một version theo dependency mediation/management.

### 12.3. Maven BOM import order không phải “mới hơn thắng”

Khi hai BOM import quản lý cùng một artifact, **thứ tự khai báo và inheritance/override** ảnh hưởng effective version theo Maven. Nhiều dự án còn có dependencyManagement ở parent hoặc child module. Quy tắc không phải “artifact version lớn nhất luôn được chọn”. **Effective POM là bằng chứng**, không phải phỏng đoán dựa trên thứ tự chữ.

### 12.4. Gradle constraints có thể chọn version khác Maven

Gradle native BOM platform tạo constraints trong graph; Gradle có thể chọn phiên bản đáp ứng constraints và **conflict resolution** khác Maven. Một build Maven và Gradle có cùng ba BOM **không bảo đảm** 100% cùng transitives nếu còn dependency overrides. Cần so `resolved graphs` hoặc SBOM giữa CI builds.

## 13. Maven: dùng effective POM và dependency tree để chứng minh

Các lệnh sau chỉ chạy trong **project lab/có quyền**, không phải thao tác trong module bài học này.

```bash
# Xem Java thực sự chạy Maven và Maven version.
./mvnw --version

# Xem dependency management sau parent, profiles và BOM.
./mvnw -q help:effective-pom -Doutput=effective-pom.xml

# Xem đầy đủ resolved graph, bao gồm transitives.
./mvnw dependency:tree

# Lọc vào Spring Framework/Cloud và Alibaba starters.
./mvnw dependency:tree -Dincludes=org.springframework,org.springframework.cloud,com.alibaba.cloud

# Tập trung nhóm Nacos/Netty/gRPC/Jackson nếu có lỗi.
./mvnw dependency:tree -Dincludes=com.alibaba.nacos,io.netty,io.grpc,com.fasterxml.jackson.core
```

**Maven dependency plugin `-Dincludes` có ngữ nghĩa filter group/artifact theo pattern**, tùy phiên bản plugin; nếu output quá hẹp, chạy full tree và lọc sau. `help:effective-pom` có thể ghi file **vào project lab**, không phải target Markdown; trong workflow worker STEP 4 này chúng ta **chỉ trình bày lệnh**, không thực thi.

### 13.1. Lưu lại evidence

| Bằng chứng | Cần thấy |
|---|---|
`mvnw --version` | Maven chạy đúng JDK build |
Effective POM | Boot parent, Cloud/Alibaba BOM imports, compiler release |
Dependency tree | Không có framework/Cloud core module ngoài train được chấp nhận |
Jar manifest/build info | App build version/commit/Java target |
Runtime boot logs | Spring Boot version thực, Cloud starters khởi tạo |
Integration logs | Nacos registration/config và auth/network thành công |

### 13.2. Maven `dependency:tree` không thay runtime test

Một graph có vẻ đúng vẫn có thể lỗi khi auto-configuration chạy với JDBC driver, Nacos server có ACL mới, hoặc Spring Boot 4 Jackson module chưa tương thích. Dùng graph để **chứng minh resolved versions**, sau đó cần **runtime/integration tests** kiểm ngữ nghĩa.

## 14. Gradle: dependencyInsight, build environment và constraints

```bash
# Trong repo Gradle LAB.
./gradlew --version

# Xem dependencies của runtimeClasspath.
./gradlew dependencies --configuration runtimeClasspath

# Vì sao chọn version spring-core?
./gradlew dependencyInsight --dependency spring-core --configuration runtimeClasspath

# Vì sao chọn version Nacos client?
./gradlew dependencyInsight --dependency nacos-client --configuration runtimeClasspath

# Kiểm Gradle toolchains.
./gradlew -q javaToolchains
```

### 14.1. Giải thích DependencyInsight

`dependencyInsight` hiển thị **dependency path, constraints, requested version, selected version và lý do conflict resolution**. Nó giúp thấy một plugin/library yêu cầu Spring Framework khác với Boot BOM. Khi một module lớn dùng BOM mới nhưng một subproject chưa import BOM, **runtimeClasspath riêng subproject đó** có thể lệch.

### 14.2. Lock dependencies để tái lập

Gradle **dependency locking** và Maven reproducibility techniques (wrapper, repository mirror, checksum/allowlist) giúp CI/build đồng nhất. **Lockfile không làm một bộ phiên bản sai trở nên tương thích**; nó chỉ cố định bộ version đang resolve. Khi update bảo mật, cần update lockfile có review và chạy integration suite.

## 15. Khóa Java build/runtime bằng toolchain và compiler release

### 15.1. Maven compiler release và Java toolchain

Với Spring Boot parent, `<java.version>17</java.version>` thường được dùng để cấu hình target; nên ghi thêm `<maven.compiler.release>17</maven.compiler.release>` hoặc kiểm effective compiler options trong CI.

```xml
<properties>
    <java.version>17</java.version>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

Nếu team chạy Maven với **JDK 21** nhưng ứng dụng được thiết kế chạy Java 17, compiler `--release 17` giúp ngăn dùng Java 21 APIs trong source code. Tuy nhiên các **dependencies** được sử dụng cũng phải có class-file target ≤ Java 17; `--release` không tự down-compile bytecode của jar bên thứ ba.

### 15.2. Maven Enforcer trong dự án lab

```xml
<!-- Plugin chỉ minh họa trong lab: version cần thống nhất với parent/build policy. -->
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.6.2</version>
    <executions>
        <execution>
            <id>guard-build-environment</id>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <requireJavaVersion>
                        <version>[17,)</version>
                    </requireJavaVersion>
                    <requireMavenVersion>
                        <version>[3.6.3,)</version>
                    </requireMavenVersion>
                </rules>
            </configuration>
        </execution>
    </execut>
</plugin>
```

`requireJavaVersion` trong Enforcer kiểm **Java đang chạy Maven**, không phải Runtime Java nằm trong container cuối cùng. Nếu cần khóa vendor/JDK 21 trong CI, thêm Maven Toolchains/CI image pin và check container startup. `dependencyConvergence`/`requireUpperBoundDeps` có thể bổ sung tùy dependency management policy, nhưng có thể báo nhiều transitive conflicts hợp lệ cần review; không tự tắt toàn bộ violations bằng `skip`.

### 15.3. Gradle toolchain + release

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
}
```

Mẫu này cho Gradle dùng toolchain JDK 21 nhưng build class files target 17. Nó **không chứng minh mọi dependency hỗ trợ Java 17**; phải chạy integration test trong Java 17 runtime/image thật. Gradle toolchain còn có **Gradle daemon JVM**, **test launcher JVM** và IDE Gradle JVM có thể khác nhau; khi thấy `unsupported class-file major` trong Gradle plugin, kiểm Gradle version/JDK chạy daemon chứ không chỉ `options.release`.

### 15.4. Không cài plugin mới rồi để CI Java quá cũ

Một bản Maven plugin/Gradle plugin mới có thể được biên dịch cho Java cao hơn ứng dụng target. Khi build fail:

1. Xem `mvn -v` hoặc `gradlew --version`.
2. Xác định lỗi từ **build process** hay khi chạy **app artifact**.
3. Kiểm plugin version, plugin bytecode minimum, JDK runner.
4. Giữ compiler release/application runtime theo policy nhưng nâng **build JDK** khi cần.

## 16. Ba môi trường Java phải khớp: laptop, CI và ECS/ACK

### 16.1. Sai khác thường gặp

```text
Developer laptop:
  JAVA_HOME -> JDK 21
  ./mvnw test -> PASS

CI:
  Maven runs on JDK 21
  compiler target release 17
  package -> PASS

ACK container image:
  java -version -> Java 11
  startup -> UnsupportedClassVersionError, class file 61
```

Đây là **lỗi packaging/deployment runtime**, không phải lỗi Nacos service registry. Chạy test trong **cùng Java major version với production base image** và kiểm image digest.

### 16.2. Docker multi-stage build (mẫu Boot 3.5, Java 17)

```dockerfile
# MẪU HỌC TẬP. Với production, pin image digest và kiểm CVE/vendor.
FROM eclipse-temurin:17-jdk AS build
WORKDIR /workspace
COPY . .
RUN ./mvnw -B -DskipTests package

FROM eclipse-temurin:17-jre
WORKDIR /app
COPY --from=build /workspace/target/orders-service-1.0.0.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**Đây không phải Dockerfile hardened hoàn chỉnh.** Cần .dockerignore, non-root user, pinned digest, SBOM, container scan, immutable tags, limits, secrets via workload identity và test trong image. Mẫu `-DskipTests` chỉ dành cho ví dụ packaging khi test đã chạy ở **một bước CI riêng có gate**, không bỏ test trong release pipeline.

### 16.3. Trên ECS và ACK cần xác minh gì?

| Môi trường | Bằng chứng |
|---|---|
ECS VM process | `java -version` của user/process thực; systemd unit `ExecStart`/PATH |
ACK Pod | `kubectl describe pod`, image digest, `java -version` từ container test được phép |
CI build agent | JDK version, Maven/Gradle Wrapper version, effective POM |
Docker base image | Java runtime major, OS/architecture, image digest |
Spring Boot runtime | Started Boot version, Actuator build-info/info có giới hạn truy cập |
Metrics/agents | ARMS/OTel/javaagent tương thích Spring/JDK version |

Không dùng image `latest` không pin cho release; một tag có thể đổi runtime JDK làm production fail sau lần restart kế tiếp. Nếu ECS và ACK chạy hai base images khác nhau, **cùng một JAR** có thể có hành vi khác do locale, OS, TLS provider hoặc CPU architecture.

### 16.4. Architecture ARM/x86 và native dependencies

Alibaba Cloud ECS/ACK có lựa chọn CPU architecture. Java bytecode thường portable giữa AMD64/ARM64, nhưng các thư viện có JNI/native code (Netty tcnative, OpenSSL, compression, database driver native modules) có thể không. Kiểm **multi-arch image**, OS libc/musl, SSL và native library binary compatibility. `java -version` đúng chỉ là một bước.

## 17. Spring Cloud Compatibility Verifier: nên đọc, không nên vô hiệu hóa

Spring Cloud Commons có cơ chế kiểm tra Spring Boot version và có thể báo lỗi:

```text
APPLICATION FAILED TO START

Description:
Your project setup is incompatible with our requirements...
Spring Boot [x.y.z] is not compatible with this
Spring Cloud release train.
```

### 17.1. Cách xử lý đúng

1. Tìm **Spring Boot version thực tế** trong resolved graph/runtime.
2. Tìm **Spring Cloud release train** đã import và `spring-cloud-commons` selected version.
3. Tra [Spring Cloud compatibility table](https://spring.io/projects/spring-cloud/) và [SCA release notes](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/).
4. Đổi về **tested tuple** và kiểm build lại.
5. Kiểm Alibaba starters/transitives bị override.

### 17.2. Vì sao không nên đặt `enabled=false` để qua lỗi?

```properties
# CHỈ ĐỂ MINH HỌA, KHÔNG PHẢI CÁCH SỬA TƯƠNG THÍCH.
spring.cloud.compatibility-verifier.enabled=false
```

Tắt verifier **không biến binary APIs không khớp thành tương thích**; app vẫn có thể fail runtime vì `NoSuchMethodError`/`ClassNotFoundException` hoặc silently misbehave. Ngược lại, verifier **không phải kiểm định toàn bộ middleware clients**, và default enabled/disabled có thể thay đổi giữa release trains. Xem [Spring Cloud Commons compatibility verification](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html) cùng reference **đúng version**, không suy từ defaults của bản mới nhất.

### 17.3. CI gate tốt hơn startup-only warning

Trong CI, kiểm version matrix ở build time và chạy smoke startup với profile test. Nếu ứng dụng dùng verifier và CI policy yêu cầu nó chạy, cấu hình rõ trong test profile, đồng thời kiểm **resolved graph, Nacos integration, runtime image**. Không đổi property chỉ để giấu lỗi khi team cố kết hợp Boot 4.1 với một SCA 2025.1 jar chưa được kiểm chứng.

## 18. Nacos Config từ `bootstrap.yml` sang `spring.config.import`

Đây là **bẫy nâng cấp phổ biến nhất** khi chuyển Spring Cloud Alibaba cũ sang nhánh 2025.x.

### 18.1. Thay đổi quan trọng được SCA công bố

Theo [SCA Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/) và [Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/):

- Từ **SCA 2023.0.1.3**, các cách cũ `shared-configs`, `extension-configs` và implicit `application.name` load đã bị deprecate, nên dùng `spring.config.import`.
- Từ **SCA 2025.1.x**, **Nacos không còn hỗ trợ Spring Cloud Bootstrap `bootstrap.yml`/`bootstrap.properties`**; cấu hình qua `application.yml` và Spring Config Data API.
- Từ **SCA 2025.0.x**, khi dùng Nacos namespace **`public`/namespace ID rỗng**, tài liệu yêu cầu nâng **Nacos Server lên 3.x**.
- Từ **SCA 2025.0.x**, Nacos config/discovery **HealthIndicator mặc định bị tắt** theo quick-start; muốn dùng phải bật theo property phù hợp.

**Lưu ý:** `bootstrap.yml` và `bootstrap` trong các phiên bản cũ không phải file bị xóa ở mọi Spring Cloud module; thay đổi trên đây đặc biệt áp cho **Nacos integration của SCA 2025.1**. Trước khi migrate, kiểm các starters khác có còn yêu cầu bootstrap riêng không.

### 18.2. application.yml cho Nacos Config + Discovery

```yaml
spring:
  application:
    name: orders-service
  cloud:
    nacos:
      config:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: DEFAULT_GROUP
      discovery:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: DEFAULT_GROUP
  config:
    import:
      - nacos:orders-service.yaml?group=DEFAULT_GROUP

server:
  port: 8080
```

**Quan trọng:** `NACOS_SERVER_ADDR` và `NACOS_NAMESPACE_ID` được cung cấp bởi **environment/secret management** của lab; file này cố ý **không đặt default localhost** để app production không âm thầm connect sai. Dùng namespace **ID**, không nhầm với display name; kiểm format của MSE Nacos endpoint và auth ở console. Trước khi chạy, Nacos Config đã phải có Data ID `orders-service.yaml` trong đúng namespace/group; nếu không, **non-optional import có thể làm startup fail**, đây là hành vi “fail fast” chủ đích.

### 18.3. Optional import chỉ nên dùng khi chấp nhận fallback

```yaml
spring:
  config:
    import:
      - optional:nacos:orders-service.yaml?group=DEFAULT_GROUP
```

`optional:` cho phép thiếu resource config theo ngữ nghĩa import, nhưng **không bảo đảm** Nacos Discovery/Authentication cũng hoạt động khi server down. Nếu secret/feature flag bắt buộc phải lấy từ Nacos, dùng **fail fast**, không đặt optional để API chạy với cấu hình thiếu mà vẫn báo healthy.

### 18.4. Lỗi `spring.config.import property is missing a nacos: entry`

Khi có `spring-cloud-starter-alibaba-nacos-config` nhưng không import `nacos:`, SCA có thể từ chối startup. Không ưu tiên chữa bằng:

```properties
# KHÔNG khuyến nghị dùng để che thiếu Nacos import.
spring.cloud.nacos.config.import-check.enabled=false
```

Thay vào đó:

1. Nếu app **cần config center**, thêm `spring.config.import=nacos:...` vào `application.yml` theo đúng Data ID/group/namespace.
2. Nếu app **chỉ cần discovery**, bỏ **nacos-config starter** không cần thiết, giữ discovery starter.
3. Kiểm profile activation/order và PropertySource import.
4. Kiểm network, DNS, TLS/ACL credentials tới MSE Nacos endpoint.

### 18.5. Dynamic refresh không miễn phí và không thay restart mọi bean

Nacos config import có hỗ trợ refresh theo keys/trạng thái và `refreshEnabled` ở supported versions. Nhưng không phải mọi singleton/connection pool/Security filter chain sẽ tự làm mới đúng; cần tests cho `@RefreshScope`, Spring Cloud Refresh và business behavior. Không lưu secrets rồi kỳ vọng refresh tạo rotation an toàn tức thì nếu connections cũ còn giữ thông tin.

## 19. Nacos client tương thích không có nghĩa MSE Nacos server đã sẵn sàng

### 19.1. Bảng điều kiện client/server

| Điều kiện | Cần kiểm |
|---|---|
Client version | Theo SCA BOM (3.0.3 hoặc 3.1.1 trong bảng release) |
Server version | MSE Nacos edition/version, upgrade window |
Namespace | ID và group hợp lệ, public namespace compatibility |
Network | ECS/ACK cùng VPC hoặc private connectivity; DNS/port/firewall |
Auth | Username/password/ACL/token/TLS theo MSE service |
Service registration | Heartbeat/ephemeral instance policy, IP/port đúng |
Configuration | Data ID/group/content type, `spring.config.import` đúng |
Health | Startup/readiness, optional HealthIndicator explicitly enabled |
Shutdown | Graceful deregistration, configuration listeners close |

### 19.2. Nacos server trên localhost chỉ là lab

Tài liệu quick-start có thể dùng `127.0.0.1:8848` để minh họa Nacos server local. Trên **ACK/ECS production**, `localhost` thường trỏ **chính Pod/máy ứng dụng**, **không phải MSE Nacos endpoint**. Khi deployment chỉ có service app mà không có Nacos local sidecar, `127.0.0.1:8848` sẽ dẫn tới `Connection refused`.

### 19.3. Nacos SDK gặp lỗi auth/TLS khác với lỗi BOM

Khi `nacos-client 3.1.1` kết nối managed Nacos bị `401/403` hoặc `UNAVAILABLE`, ưu tiên xem:

- **Endpoint VPC/region**, DNS resolution, port và network policy.
- Server auth mode/credential, token/STS, TLS options được hỗ trợ.
- Namespace/group/tenant IDs.
- MSE Nacos server version/features.
- Client/server release matrix và gRPC behavior.

Đừng tự override `spring-core` hoặc tắt SSL vì Maven graph trông đúng nhưng kết nối bị chặn.

## 20. Sentinel, RocketMQ, Seata và các dependencies ngoài Nacos

### 20.1. Sentinel + Spring Cloud Gateway

Sentinel starter có thể tương tác với Spring Cloud Gateway, WebFlux, Jackson và metrics. Release SCA **2025.0.0.0** bổ sung hỗ trợ **Spring Cloud Gateway 2025**; SCA **2025.1.0.0** cập nhật Sentinel/Jackson 3. Khi dùng Boot 4, cần kiểm:

- Gateway artifact names và dependencies theo train 2025.1.
- Filter chain API, Spring WebFlux vs MVC, Jackson modules.
- Sentinel rules/datasource vs dashboard/server versions.
- Rate limiting/flow control/fallback behavior dưới load.

**Spring Cloud Gateway chạy trong ứng dụng** khác với **Alibaba Cloud managed API Gateway**; hai sản phẩm không tự chia sẻ BOM, config hoặc SDK semantics.

### 20.2. RocketMQ SDK và Alibaba Cloud managed instance

SCA BOM ghi một số RocketMQ client versions, nhưng ApsaraMQ for RocketMQ có **4.x/5.x managed editions**, TCP/gRPC SDKs và message types khác nhau. Spring Boot 4 support trong SCA 2025.1 **không** đồng nghĩa mọi tutorial `RocketMQTemplate` đời cũ đã tương thích mọi RocketMQ 5.x feature.

Kiểm riêng: broker endpoint, TLS/auth, topic message type, transaction/FIFO/delay, consumer group policies, retry/DLQ và SDK protocol. Trong CI, dùng **test instance đúng product edition** hoặc adapter/mock có integration contract.

### 20.3. Seata là protocol transaction phân tán, không thay transaction RDS

Seata client/starter, server cluster, DB schema/transaction group và TM/RM compatibility cần đối chiếu. Không chỉ đồng bộ phiên bản `seata-all` rồi giả định transaction giữa RDS, Kafka và external HTTP service đã ACID. Với microservices, xem cả **transactional outbox, Saga, idempotency và compensation**.

### 20.4. Các starters ngoài SCA cũng cần ma trận riêng

Ví dụ:

- Spring Security, Spring Data JPA, Hibernate, MyBatis.
- OpenFeign và LoadBalancer.
- Observability/ARMS/OTel/OpenTelemetry javaagent.
- Spring Cloud Gateway/Stream/CircuitBreaker.
- Database drivers (MySQL/PostgreSQL), JSON serializers Jackson.
- Cloud SDK OSS/RAM/KMS của Alibaba Cloud.

Một starter của bên thứ ba chỉ công bố support Boot 3.x không tự phù hợp Boot 4; vendor release notes là authoritative source, không chỉ SCA.

## 21. Tích hợp với môi trường ECS/ACK/VPC của Alibaba Cloud

### 21.1. Kiến trúc deployment

```mermaid
flowchart LR
    CLIENT["Web/API Client"]
    GW["API Gateway / Ingress"]
    ORD["Spring Boot Orders<br/>ACK Pods / ECS"]
    NAC["MSE Nacos private endpoint"]
    DB["RDS MySQL private"]
    RMQ["ApsaraMQ RocketMQ"]
    OBS["ARMS/SLS/CloudMonitor"]
    CLIENT --> GW --> ORD
    ORD -->|"Config + discovery"| NAC
    ORD --> DB
    ORD --> RMQ
    ORD -. "Metrics/traces/logs" .-> OBS
```

Nacos **client JAR đúng version** chưa làm mạng hoạt động. Đảm bảo:

- ACK/ECS có route tới MSE Nacos/RDS/RocketMQ private endpoints.
- Security group/ACL cho đúng destination ports, không mở rộng `0.0.0.0/0`.
- RAM role/KMS Secrets Manager/STS credentials được cấu hình theo workload identity.
- Kubernetes `ServiceAccount`, Pod readiness/liveness, rollout và Java memory limits phù hợp.
- Kết nối TLS/service authentication theo yêu cầu và namespace đúng.
- Mỗi môi trường dev/test/prod có namespace/registry/credentials tách biệt.

### 21.2. Java container startup ảnh hưởng resource usage

Trên ACK, Java 17/21 có container awareness nhưng heap/thread defaults, GC, CPU quota, direct memory và gRPC channels vẫn cần đo. Khi nâng Java major, p95/p99 latency/GC của Nacos clients/Netty/serialization có thể thay đổi dù app compile. Đo **RSS, heap, direct memory, startup time, readiness duration, GC pause và connection count** trước/sau.

### 21.3. Spring Cloud version và billing của cloud resources không liên quan trực tiếp

BOM mới không tự tạo chi phí Alibaba Cloud, nhưng việc **spin up test MSE Nacos, RDS, RocketMQ, ECS/ACK, ARMS/SLS** cho migration có thể phát sinh phí. Dùng lab account, tags, budget alert, TTL cleanup. Nếu nâng version làm retry storm với Nacos/Message broker, **network/CPU/logging costs** cũng tăng.

### 21.4. Canary và rollback không chỉ đổi Docker image tag

Rollback application JAR về bản trước có thể **không rollback được Nacos schema/config hoặc DB migrations**. Cần giữ:

- Version của Config Data ID và namespace, biết trạng thái refresh.
- Database schema compatible theo expand-contract.
- Message/event schema backward-compatible.
- Health/readiness and gateway route weight.
- Immutable image digests và SBOM/provenance.
- Plan khi consumers chạy song song hai API versions trong thời gian rollout.

## 22. Startup smoke test: xác định version thực tế trong ứng dụng

### 22.1. Một endpoint đơn giản không kiểm được toàn bộ stack

Trong dự án Spring Boot test, tạo một API chỉ trả bản ghi không chứa dữ liệu nhạy cảm:

```java
package example.commerce;

import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.SpringBootVersion;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.CommandLineRunner;
import org.springframework.core.SpringVersion;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@SpringBootApplication
public class OrdersApplication {
    private static final Logger log =
        LoggerFactory.getLogger(OrdersApplication.class);

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }

    @Bean
    CommandLineRunner logCompatibilityVersions() {
        return args -> {
            log.info("Runtime Java={}, Boot={}, Spring Framework={}",
                Runtime.version(),
                SpringBootVersion.getVersion(),
                SpringVersion.getVersion());
        };
    }
}
```

Code phù hợp API của Spring Boot 3.x trong lab; kiểm lại imports/autoconfiguration nếu dùng Boot 4. **Spring Cloud Alibaba BOM version không được đảm bảo có API runtime để truy vấn trực tiếp**. Muốn có release traceability, dùng **build-info** (generated by plugin), SBOM hoặc CI version manifest đã sign, thay vì in phiên bản giả định.

### 22.2. Controller cho smoke test

```java
package example.commerce;

import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CompatibilityController {
    @GetMapping("/compatibility/ping")
    public Map<String, String> ping() {
        return Map.of(
            "status", "ok",
            "service", "orders-service");
    }
}
```

Route trả 200 chỉ chứng minh Spring Web đã khởi tạo. **Không chứng minh** Nacos config import/discovery, load balancing, Seata transaction, RocketMQ broker, RDS hay Actuator endpoints có đúng behavior. Thêm **integration tests riêng** cho từng starter.

### 22.3. Ba mức xác minh

| Mức | Cách thử | Kết luận có thể |
|---|---|---|
**Build/static** | Compiler release, BOM, dependency graph, unit tests | Code có thể biên dịch với resolved artifacts |
**Runtime smoke** | Run JAR trong đúng JRE/container, ping + Actuator | Spring context/JVM startup tương thích cơ bản |
**Integration contract** | Kết nối MSE Nacos, RDS, RocketMQ/Seata trong lab | Client/protocol/auth/network/behavior thực sự hoạt động |

**Không dùng một health endpoint 200 để kết luận toàn bộ dependency tree an toàn.** Nacos 2025.0 HealthIndicator có thể mặc định tắt nên `/actuator/health` xanh chưa chứng minh registry connection healthy.

### 22.4. Chứng minh container runtime thay vì tin image tag

```bash
# Chỉ trên lab Docker/container có quyền.
docker image inspect <IMAGE_TAG_OR_DIGEST> --format '{{.Id}}'
docker run --rm --entrypoint java <IMAGE_TAG_OR_DIGEST> -version

# Trên ACK namespace test, chỉ khi RBAC cho phép:
kubectl get pods -n commerce-test
kubectl describe pod -n commerce-test <POD_NAME>
```

**Không cần exec vào Pod production** nếu chưa được quyền; có thể lấy runtime version qua build provenance, image registry scanning, deployment manifest và startup logs. Image tag có thể trỏ digest khác nhau ở hai thời điểm nên evidence phải ghi digest.

## 23. Các lỗi phiên bản và cách định vị nguyên nhân

### 23.1. Bảng chẩn đoán

| Lỗi | Tầng khả nghi | Cách xác minh | Sửa đúng |
|---|---|---|---|
`invalid target release: 21` | Build JDK quá cũ | `mvn -v`, `javac -version`, compiler config | Nâng build JDK/toolchain hoặc dùng release đã hỗ trợ |
`UnsupportedClassVersionError` | Runtime Java cũ | Class-file major, container `java -version` | Dùng runtime đủ mới hoặc build bytecode target phù hợp |
`Unsupported class file major version` trong Gradle | Gradle/Groovy/ASM/plugin cũ | Gradle version/daemon JDK | Nâng Gradle/plugin theo support matrix |
Spring Cloud compatibility failed | Boot và Cloud train lệch | BOM effective POM + Boot version | Chọn tested tuple, không tắt verifier |
`NoSuchMethodError` của Spring core | Spring Framework transitive mismatch | dependency tree, effective POM | Bỏ overrides, để Boot BOM căn chỉnh |
`NoClassDefFoundError: javax/servlet/...` | Boot 3+ nhưng starter/JAR cũ | `javax.servlet` dependency/imports | Nâng Jakarta-compatible starter và code |
`NoClassDefFoundError: jakarta/servlet/...` | Boot 2 stack nhưng Jakarta library | Resolved servlet API/versions | Căn chỉnh Boot/Framework/servlet |
`ClassNotFoundException` Spring Cloud Gateway | Artifact/version đổi theo train | Dependencies/bom + migration notes | Dùng Gateway starter đúng generation |
Jackson `NoSuchMethodError`/serialization fail | Jackson 2/3 mismatch | Dependency tree + DTO serialization tests | Căn chỉnh Boot 4/Sentinel/custom modules |
`spring.config.import property is missing a nacos: entry` | Nacos config import thiếu | POM và `application.yml` | Thêm `nacos:...` hoặc bỏ config starter |
Nacos config không tải, không báo lỗi | `optional:`, namespace/Data ID sai, import order | Nacos console, config debug logs | Sửa Data ID/group/namespace, fail fast cho config critical |
Nacos `UNAVAILABLE`/connection refused | Mạng/DNS/port/TLS/server | Private endpoint/SG/registry | Khắc phục connectivity hoặc auth, không đổi Spring core |
Nacos instance không xuất hiện | Discovery disabled, namespace mismatch, wrong advertised IP | Registry records/discovery logs | Kiểm discovery config và Pod IP |
`No qualifying bean` LoadBalancer | Thiếu starter hoặc auto-config lỗi | `spring-cloud-starter-loadbalancer` + conditions | Thêm đúng starter theo train |
HTTP 503 qua service name | Không discover instances, route/health/ACL | Nacos registry/LoadBalancer traces | Sửa service naming/namespace/health |
Sentinel config fail khi nâng Boot4 | Jackson/Gateway API mismatch | Sentinel version/resolved graph | SCA 2025.1 tested line và regression |
RocketMQ client handshake fail | Managed broker protocol/endpoint mismatch | RocketMQ instance edition + SDK docs | Dùng đúng SDK, TLS/auth/topic |
Seata rollback behavior bất thường | Client/server/DB schema/config mismatch | Seata service docs, transaction logs | Align client/server/group/mode, contract tests |
Local green, ACK CrashLoopBackOff | Java image/env/Nacos network/readiness | Pod events/logs/image digest | Chữa đúng JDK/config/network lớp |
Native `UnsatisfiedLinkError` | CPU arch/OS/JNI mismatch | Image platform/native binaries | Multi-arch compatible base image/libs |
Actuator health xanh nhưng discovery fail | HealthIndicator off/partial health | Nacos client logs + registry | Thêm readiness/integration check có giới hạn |
CI `Could not resolve artifact` | Repository/BOM artifact version sai | Maven Central/Artifactory credentials | Dùng release đã publish, mirror/repo chuẩn |
`BeanDefinitionOverrideException` | Multiple auto-config/starters xung đột | Conditions report/beans | Gỡ starter cũ, không bật override bừa |

### 23.2. Khi `NoSuchMethodError` xuất hiện

`NoSuchMethodError` thường nghĩa code được biên dịch chống lại API một phiên bản thư viện, nhưng class được load runtime lại không có method đó. Cách làm:

1. Xem **class/method trong stack trace** thuộc artifact nào.
2. Chạy Maven/Gradle resolved dependency graph cho artifact đó.
3. Tìm **direct version override**, exclusion, parent/BOM conflict.
4. Kiểm class loader/shaded jar, container classpath, duplicate JAR.
5. Căn chỉnh bằng BOM đã test, build sạch lại.
6. Chạy integration test tái hiện lỗi.

Đừng thêm “thư viện version mới nhất” vào POM để chữa mọi `NoSuchMethodError`; có thể khiến một method khác mất tiếp.

### 23.3. Khi `javax.*` sang `jakarta.*`

Ví dụ source code cũ:

```java
// Spring Boot 2.x / javax era (ví dụ cũ)
import javax.validation.constraints.NotNull;
import javax.servlet.http.HttpServletRequest;
```

Code cập nhật:

```java
// Spring Boot 3.x/4.x Jakarta EE APIs
import jakarta.validation.constraints.NotNull;
import jakarta.servlet.http.HttpServletRequest;
```

Đổi imports **cùng lúc** với Jakarta-compatible dependencies, Spring Security/Hibernate integration tests và runtime Servlet container. Nhưng **không** đổi Java SE imports như `javax.sql.DataSource` hay `javax.crypto.Cipher`.

### 23.4. Khi Nacos config vẫn còn `bootstrap.yml`

Trong SCA 2025.1, di chuyển config cần thiết từ `bootstrap.yml` sang `application.yml` / `spring.config.import`. Đừng chỉ rename file mà không xem:

- Property loading precedence/phases và profile activation.
- `nacos:DataId?group=...` syntax, optional semantics.
- Namespace ID, Nacos Server 3.x compatibility.
- Encrypted credentials/secret injection.
- Dynamic refresh của beans phụ thuộc config.

### 23.5. Khi SCA BOM version sai ngay cả khi Spring Cloud đúng

Ví dụ app chọn **Boot 4.0 + Cloud 2025.1**, nhưng import **SCA 2025.0.0.0**. Spring Cloud verifier có thể chỉ kiểm **Boot/Cloud** nên **không bắt được Alibaba mismatch**. Kết quả có thể fail ở Nacos, Jackson 3 hoặc classpath. Dùng **full three-way matrix**, không chỉ tin compatibility verifier pass.

## 24. CI/CD: một pipeline chặn lỗi version trước khi deploy

### 24.1. Pipeline nên gồm các gates

```mermaid
flowchart TB
    SRC["Commit + Dependency BOM changes"]
    MATRIX["Version matrix policy check"]
    BUILD["Pinned JDK + Wrapper clean build"]
    GRAPH["Resolved graph / SBOM / CVE scan"]
    UNIT["Unit + ApplicationContext tests"]
    IT["Integration tests: MSE Nacos + DB + broker"]
    IMAGE["Build pinned JRE image / scan"]
    SMOKE["Run image / readiness / version evidence"]
    CANARY["ACK/ECS canary + metrics / rollback"]
    SRC --> MATRIX --> BUILD --> GRAPH --> UNIT --> IT --> IMAGE --> SMOKE --> CANARY
```

### 24.2. Các bước command-line tham khảo

```bash
# Dự án Maven lab đã có Maven Wrapper, JDK theo toolchain.
java -version
./mvnw --version
./mvnw -B -ntp clean verify
./mvnw -B -ntp dependency:tree

# Optional quality gates / plugin nếu dự án đã cấu hình:
# ./mvnw -B -ntp org.cyclonedx:cyclonedx-maven-plugin:makeAggregateBom
# ./mvnw -B -ntp org.owasp:dependency-check-maven:check
```

**Không mặc định có sẵn mọi plugin/capability** hoặc chạy commands trên workspace của worker theo STEP 4. Trong CI thật, pin plugin versions, cập nhật vulnerability DB, dùng repository credentials có quyền hẹp và kiểm các false positives/waivers có thời hạn.

### 24.3. Unit tests và integration tests không thay nhau

- **Unit tests:** controller/service logic; không cần MSE/RDS thật.
- **Context smoke:** startup Spring Boot với SCA starters thật, có test profile.
- **Nacos integration:** kết nối MSE Nacos **test instance**, đọc Data ID/group, đăng ký/deregister service.
- **Gateway/LoadBalancer integration:** hai service instances, gọi bằng logical service ID, kiểm failover.
- **Database integration:** RDS test hoặc Testcontainers DB version tương ứng, SQL/JPA contract.
- **RocketMQ/Seata integration:** instance test đúng edition/protocol, transaction/retry handling.
- **Runtime-image test:** chạy Java **đúng major runtime**, private DNS/endpoint/STS/security.

Nếu unit tests đều pass nhưng không có tests với Nacos config import sau khi bỏ bootstrap, một lỗi khi startup production vẫn có thể lọt qua.

### 24.4. CI matrix không cần chạy mọi JDK trong mọi tổ hợp

Ví dụ một dự án chỉ định hỗ trợ **runtime JDK 17 và 21** cho SCA `2025.0.0.0`:

| Stage | JDK | Stack | Kỳ vọng |
|---|---|---|---|
Compile/build | JDK 21, `--release 17` | Boot 3.5/Cloud 2025.0/SCA 2025.0 | Build thành công |
Unit test | JDK 21 | Cùng graph | Test pass |
Runtime smoke | JRE 17 | JAR ở trên | Startup đúng |
Runtime smoke | JRE 21 | Cùng JAR | Startup đúng |
MSE integration | JRE 17 hoặc 21 | Nacos server test version thực | Config + discovery pass |
Canary | JRE production pinned digest | ACK/ECS region test | Metrics/latency/health pass |

Nếu tổ chức chỉ vận hành JDK 21, không cần tuyên bố support Java 17 chỉ vì bytecode target 17. Nhưng ít nhất phải chạy trên **runtime image được định dùng production**.

### 24.5. Kiểm bảo mật artifact và nguồn dependency

Khi download BOM/starters qua Maven Central/repository mirror:

- Không dùng snapshot versions từ nguồn không kiểm soát cho production.
- Kiểm checksum/signature/SBOM khi chính sách yêu cầu.
- Pin plugin versions và Maven/Gradle Wrapper.
- Scan CVE cho transitive dependencies, đặc biệt Framework/Netty/Jackson/gRPC.
- Xác thực base image digest và SBOM, patch JDK security updates.
- Không nhét **AccessKey**, Nacos password hoặc registry credentials vào `application.yml` commit lên Git.

### 24.6. Runtime readiness để phát hiện lỗi sau deploy

Một Pod có thể `Running` nhưng service registration chưa hoàn tất; một service đăng ký thành công nhưng downstream không hoạt động. Readiness test cần đo:

- Context khởi tạo xong.
- Required Config Data đã được nạp đúng version.
- MSE Nacos discovery register được nếu đó là dependency bắt buộc.
- DB/queue dependencies trong capacity phù hợp, không làm readiness phụ thuộc mọi remote call gây restart storm.
- p95/p99 latency, error rate, retry storm, auth failures, memory/GC.

## 25. Migration có kiểm soát giữa ba cụm phiên bản

### 25.1. Gợi ý lộ trình Boot 2.x/JDK 8 → Boot 3.5/JDK 17+

| Giai đoạn | Thao tác | Gate |
|---|---|---|
Inventory | Ghi versions, transitive graph, JDK, Nacos servers | Biết baseline và EOL risk |
Prepare | Thêm tests, outbox/DB contracts, versioned API | Chạy được baseline |
Java/Jakarta | Nâng JDK build/runtime và sửa APIs | Compiler/test pass |
Spring framework | Chọn Boot 3.5.x và Cloud 2025.0.x | BOM/compat pass |
Alibaba starters | Chọn SCA 2025.0.0.0 line, Nacos 3.x requirements | Nacos config/discovery pass |
Deploy | Test MSE/RDS, pin ACK images | Smoke/canary pass |
Closeout | Remove old bootstrap/JAR/config/credentials | Security scan/observability pass |

### 25.2. Gợi ý lộ trình Boot 3.5 → Boot 4.0

1. Chốt trên một **Boot 3.5 patch ổn định và được hỗ trợ**.
2. Đọc [Spring Boot 4 upgrading guide](https://docs.spring.io/spring-boot/4.0/upgrading.html) và [SCA 2025.1 release notes](https://github.com/alibaba/spring-cloud-alibaba/releases).
3. Dùng **Boot 4.0.x + Cloud 2025.1.x + SCA 2025.1.x** trong một PR migration được kiểm.
4. Sửa Boot starter modularization, Spring Framework 7/Jackson 3 integrations.
5. Chuyển Nacos Config sang `spring.config.import`, bỏ bootstrap strategy cũ.
6. Kiểm Nacos Client 3.1.1 với MSE Nacos server version/namespace.
7. Chạy tests Gateway/LoadBalancer/Seata/RocketMQ và custom filters.
8. Build image với runtime JDK đã chọn, smoke/canary/rollback.

Nếu một module/module service chưa được xác nhận Boot 4, giữ nó trên **version line 3.5 có patch bảo mật** trong thời gian migration; các services giao tiếp qua HTTP/events có thể ở **hai Boot major khác nhau** miễn **API/schema/protocol contracts** được duy trì. Không bắt mọi microservices nâng trong cùng một đêm.

### 25.3. Lên lịch thay đổi managed middleware độc lập

MSE Nacos server upgrade và application clients upgrade nên có **tài liệu backward/forward compatibility**. Tránh cùng một cửa sổ:

- Nâng Nacos server version/enable auth.
- Đổi Boot/Cloud/SCA BOM.
- Đổi discovery namespace.
- Sửa gateway routes, RDS schema, broker topic type.

Thay một lớp mỗi lần khi khả thi, có fallback/versioned configuration và log correlation; nếu buộc thực hiện đồng thời, dùng staging test giống production và rollback playbook.

## 26. Quản trị phiên bản như một chính sách kỹ thuật

### 26.1. Version bill of materials

```yaml
# File CHỈ LÀ VÍ DỤ trong tài liệu học, không yêu cầu tạo thêm file.
service: orders-service
runtime:
  java_major: 17
  image_digest: "<approved-immutable-digest>"
build:
  java_major: 21
  compiler_release: 17
  maven_wrapper: "<approved-wrapper-version>"
spring:
  boot: "3.5.x-tested-patch"
  cloud: "2025.0.x-tested-patch"
  cloud_alibaba: "2025.0.0.0"
components:
  nacos_client: "3.0.3"
  nacos_server: "<verified-MSE-server-version>"
verification:
  effective_pom: PASS
  dependency_tree: PASS
  java_17_runtime: PASS
  nacos_contract: PASS
  security_scan: PASS
```

Các giá trị `x-tested-patch` là **placeholder chính sách**, không phải phiên bản Maven/Gradle có thể resolve. Trong build thực phải ghi số **đúng patch** đang dùng và bằng chứng support release. Đừng đưa đoạn này vào POM hoặc kỳ vọng `3.5.x-tested-patch` tồn tại trên Maven Central.

### 26.2. Trách nhiệm owner

| Thành phần | Người chịu trách nhiệm | Khi nào review |
|---|---|---|
JDK build/runtime base images | Platform/SRE + Security | JDK security update, image rebuild |
Boot/Cloud/SCA BOM | App architect + platform | Mỗi patch/minor/major update |
Nacos/RocketMQ client → managed server | Middleware owner | Trước/ sau nâng managed service |
RDS/JDBC driver | DB team + app owner | DB upgrade/driver CVE |
Observability agents | SRE | Framework/JDK major upgrade |
API/event schemas | Service owners | Trước canary rollout |
SBOM/CVE waivers | Security | Theo chính sách vulnerability SLA |

### 26.3. Hệ số chi phí do sai phiên bản

Một mismatch có thể khiến **autoscaling Pods liên tục crash/restart**, tăng SLS log ingestion và ARMS traces; Nacos reconnect storm làm tăng network/CPU, circuit breaker retry làm quá tải RDS, và rollout rollback tiêu tốn giờ vận hành. Giảm **TCO** bằng **một tested version tuple, pinned images và regression gates**, thay vì cố tiết kiệm vài phút kiểm BOM.

### 26.4. Không lạm dụng parallel version matrices

Một công ty có 80 microservices nên đặt **platform-supported stack lines** (ví dụ “3.5.x-approved” và “4.0.x-preview/approved”) hơn là mỗi team tự quyết định:

```text
Team A: Boot 3.5 + Cloud 2025.1 + SCA 2023.x
Team B: Boot 4.0 + Cloud 2025.0 + SCA 2025.1
Team C: Boot 3.2 + Cloud 2025.1 + random Nacos 3 client
```

Các tổ hợp trên **không phải ma trận được công bố hỗ trợ**. Nên chuẩn hóa BOM parent/platform version catalog, CI policy và nâng theo canary. Không nhất thiết mọi service cùng patch chính xác nếu được hỗ trợ và test, nhưng phải nằm trong **supported train** và được ghi chép.

## 27. Bài thực hành: xác minh một stack Spring Cloud Alibaba trên Alibaba Cloud

### 27.1. Bối cảnh bài lab

Một ứng dụng `orders-service` gồm:

- Spring Boot HTTP service: `GET /compatibility/ping`.
- Nacos Discovery: đăng ký `orders-service` vào **MSE Nacos test**.
- Nacos Config: đọc Data ID `orders-service.yaml` của namespace/group test.
- Spring Cloud LoadBalancer: test consumer tìm được provider qua service ID.
- ECS/ACK image dùng JRE 17 hoặc JRE 21 theo matrix.

**Mục tiêu:** có bằng chứng rằng **JDK, Boot, Cloud, SCA BOM và Nacos Client/server** cùng hoạt động, không chỉ chạy được `mvn package`. Không triển khai lên production, không dùng MSE/RDS của hệ thống thật; thông tin bí mật và endpoints lấy từ **sandbox**.

### 27.2. Chọn hai tracks

| Track | Bộ ba baseline từ tài liệu | JDK | Mục tiêu |
|---|---|---|---|
**A – Baseline Boot 3.5** | Boot `3.5.0`, Cloud `2025.0.0`, SCA `2025.0.0.0` | Java 17 build/runtime (có thể thử thêm 21) | Khởi tạo app và MSE Nacos config/discovery |
**B – Migration Boot 4.0** | Boot `4.0.0`, Cloud `2025.1.0`, SCA `2025.1.0.0` | Java 17+ | Kiểm Spring Framework 7/Jackson 3 và bắt buộc config import |

**Chỉ cần hoàn thành Track A** để chứng minh quy trình; Track B là phần mở rộng sau khi chứng minh Boot 4 dependencies/starter changes phù hợp và có môi trường test. Cả hai baseline chứa các bản phát hành `.0` phục vụ **minh họa tương thích**, không thay nhu cầu **patch-security review** trước production.

### 27.3. Bước 1 – dựng môi trường thử nghiệm

Chuẩn bị:

| Tài nguyên | Điều kiện | Lý do |
|---|---|---|
Maven Wrapper hoặc Gradle Wrapper | Version tương thích Boot/JDK | Reproducibility |
JDK 17 (và tùy chọn JDK 21) | Đặt toolchain rõ | Bytecode/runtime checks |
Git branch lab/copy repo | Không chỉnh shared branch | Isolated migration |
MSE Nacos sandbox | Đúng region/VPC và edition Nacos hỗ trợ client | Integration contract |
MSE namespace/group | Namespace ID, Group `DEFAULT_GROUP`, Data ID `orders-service.yaml` | Config import |
ECS/ACK test resource | Không có public secret exposure | Image runtime test |
RAM/ACL credentials | Dedicated lab principal, least privilege | Auth/security |
CloudMonitor/ARMS/SLS (nếu có) | Giới hạn dữ liệu log/chi phí | Troubleshooting |
Budget/cleanup | Tag owner, TTL review, release test resources | Cost control |

Nếu tài khoản không có MSE Nacos, làm **bài thử Maven/Gradle/JDK + Spring Context** và mô tả **integration test bị thiếu**; không báo kết quả “MSE compatibility PASS” khi chưa có kiểm thử kết nối thật.

### 27.4. Bước 2 – dùng Maven POM đúng bộ ba

1. Tạo dự án Spring Boot 3.5 theo ví dụ ở **mục 10**, chọn parent/BOM tương ứng.
2. Thêm `spring-cloud-starter-alibaba-nacos-discovery` và `spring-cloud-starter-alibaba-nacos-config`, không khai version riêng.
3. Thêm `spring-cloud-starter-loadbalancer` theo nhu cầu.
4. Đặt `java.version=17`, `maven.compiler.release=17`.
5. Chạy Maven Wrapper trong project lab:

```bash
./mvnw --version
./mvnw -B -ntp validate
./mvnw -B -ntp clean verify
./mvnw -B -ntp help:effective-pom -Doutput=effective-pom.xml
./mvnw -B -ntp dependency:tree
```

Ghi lại Boot parent, Cloud BOM, SCA BOM và resolved versions Nacos/Sentinel/Jackson/Framework. Không xóa test failures chỉ để đạt xanh.

### 27.5. Bước 3 – cấu hình Nacos đúng cách

Trong **MSE Nacos test**, tạo:

```text
Namespace ID: <lab-namespace-id>
Group: DEFAULT_GROUP
Data ID: orders-service.yaml
Content type: YAML
Content:
  commerce:
    feature:
      label: "compat-test-2026"
```

Trong `application.yml` test:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    nacos:
      config:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
      discovery:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
  config:
    import:
      - nacos:orders-service.yaml?group=DEFAULT_GROUP
```

Trước startup, set biến môi trường bằng cách bảo mật của lab, **không commit password/AccessKey**. Nếu MSE dùng authentication, cấu hình SDK/extension/credentials URI theo [MSE Nacos authentication docs](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos) và đúng release; không mặc định mọi MSE instance dùng anonymous Nacos login.

### 27.6. Bước 4 – xác minh hoạt động

```bash
# Trong project lab có quyền, sau khi cấu hình Nacos test.
./mvnw -B -ntp spring-boot:run

# Từ terminal khác trên máy LAB được phép.
curl -i http://127.0.0.1:8080/compatibility/ping
```

Đối chiếu thêm:

1. Log runtime hiển thị Java và Boot/Framework versions đúng.
2. MSE Console có service `orders-service` ở đúng **namespace/group** và đúng endpoint/port.
3. Một consumer lab khác resolve provider bằng Nacos Discovery, request thành công.
4. App đọc field `commerce.feature.label` đúng từ Data ID test.
5. Thay config trong Nacos test, kiểm refresh behavior nếu đang dùng.
6. Restart Pod/ECS test, kiểm graceful deregistration và re-registration.
7. Log không chứa secrets hoặc raw auth tokens.

**Không suy từ Nacos HealthIndicator xanh/đỏ** khi chưa kiểm cấu hình health check, vì nhánh SCA 2025.0 có thể tắt mặc định.

### 27.7. Bước 5 – negative tests có kiểm soát

| Test | Thao tác trong bản sao lab | Kỳ vọng |
|---|---|---|
JDK thấp hơn target | Thử chạy class target 17 bằng JRE 11 test | `UnsupportedClassVersionError` rõ ràng |
Cloud train lệch | Dùng Boot 3.5 nhưng Spring Cloud 2025.1 trong nhánh phụ | Compatibility failure hoặc runtime/build failure được nhận diện |
SCA lệch | Boot 4.0/Cloud 2025.1 nhưng SCA 2025.0 trong nhánh phụ | Không coi build pass là tương thích; integration gate fail |
Nacos Config thiếu import | Có config starter nhưng bỏ `nacos:` | Fail startup khi import-check active |
Nacos namespace sai | Chỉ trong namespace test, trỏ sang namespace không có Data ID | Fail-fast/nonoptional import hoặc lỗi theo cấu hình |
Nacos server unreachable | Chặn đường **ở sandbox** hoặc dùng endpoint test không tồn tại | Connection failure, không tắt auth/TLS bừa |
Gradle/Maven resolved override | Ghi direct Spring core version cũ trong lab branch | DependencyInsight/tree phát hiện graph lệch |
Container image khác JDK | Build target 17, chạy image Java 11 test | Phát hiện trước khi lên ACK prod |
Secret missing | Bỏ env variable test | Startup không tiếp tục với credential giả |

**Không chạy phép thử chặn SG trên instance MSE production hoặc chung**, không tạo nhiều instances trả phí chỉ để chứng minh một negative test. Việc intentionally wrong BOM nên thực hiện ở **isolated branch** và rollback ngay sau test; không đưa tổ hợp lỗi lên môi trường người dùng.

### 27.8. Bước 6 – thử nâng sang Spring Boot 4 (track mở rộng)

1. Clone branch test của Track A, commit baseline.
2. Chọn bộ **Boot 4.0.x, Cloud 2025.1.x, SCA 2025.1.x** theo release compatibility.
3. Chỉnh Boot parent/plugin và hai BOM **cùng một pull request**.
4. Kiểm POM/Gradle starters phù hợp **Boot 4 modularization** và Jackson 3.
5. Đảm bảo Nacos Config **không còn bootstrap strategy**.
6. Chạy full build, dependency graph, config import, Nacos discovery, endpoint contract, runtime image smoke.
7. So sánh API JSON, HTTP 4xx/5xx, startup time, heap/GC và Nacos connection health.
8. Lưu evidence và quyết định có đủ điều kiện canary hay phải quay lại Boot 3.5 line.

### 27.9. Kết quả mẫu cần nộp

```text
LAB: SCA Compatibility Verification
Date:
Owner:
Environment: local/CI/ECS/ACK sandbox

JDK build:
Java compiler --release:
JRE runtime image + digest:
Maven/Gradle Wrapper version:
Spring Boot parent/plugin:
Spring Cloud BOM:
Spring Cloud Alibaba BOM:
Resolved Spring Framework:
Resolved Nacos client:
Resolved Jackson:
Resolved RocketMQ/Seata (if used):

MSE Nacos server version/edition:
MSE namespace ID, group, Data ID (non-sensitive):
Connectivity/auth method:

effective-pom/dependency-tree evidence:
Unit tests:
ApplicationContext smoke:
Nacos Config import:
Nacos registration:
Nacos service-to-service lookup:
Container runtime smoke:
Negative compatibility test:
Security/SBOM scan:
Cost/budget/cleanup:
Go/No-Go:
```

### 27.10. Tiêu chí đạt

Lab đạt khi:

- Bộ ba Boot/Cloud/SCA được lấy từ **ma trận phát hành** và không có override version bừa bãi.
- Có bằng chứng **JDK build/bytecode/runtime** và **resolved dependency graph**.
- Chạy ứng dụng trên **JRE version dự kiến** và xác minh Spring Context startup.
- Với bài có MSE, chứng minh **Config import + Discovery** thực sự hoạt động trong namespace đúng.
- Có **negative tests** xác định được nguyên nhân mismatch thay vì chỉ chụp ảnh log lỗi.
- Có **security/patch/version owner** và kế hoạch rollback/canary.

Chỉ có dòng `BUILD SUCCESS` nhưng không kiểm runtime/container/MSE Nacos **chưa chứng minh tương thích end-to-end**.

## 28. Checklist quyết định Go/No-Go cho một đợt nâng cấp

| Hạng mục | **GO** khi | **NO-GO** khi |
|---|---|---|
Support matrix | Bộ ba Boot/Cloud/SCA trong tested line | Ghép boot/cloud khác train không có evidence |
JDK | Build/toolchain/runtime image đồng nhất theo policy | JRE runtime thấp hơn bytecode target |
Build | Maven/Gradle Wrapper + graph/lock có thể tái lập | Dynamic/random JAR versions |
Jakarta/Jackson | Imports/serializers/gateway tests pass | Runtime `javax`/Jackson API failures |
Nacos Config | `spring.config.import`/Data ID/namespace đúng | Bootstrap cũ hoặc import thiếu |
MSE Nacos | Client/server/protocol/auth/network test PASS | Chưa kiểm server version/ACL |
Dependencies | Graph không có core framework mismatch | `spring-core` override khác Boot BOM |
Functional tests | API/DB/queue/contracts pass | Breaking behavior chưa phân tích |
Observability | Metrics/logs/traces/alerts sẵn sàng | Không có evidence phân biệt lỗi build/runtime/network |
Security | CVE scan/credentials/role/region PASS | Root AccessKey hoặc image unpatched |
Canary | Error/latency/registration stable | Throttling, crash loop, retry storm |
Rollback | Jar/image + config/data/schema rollback có kế hoạch | Only “redeploy old image” nhưng DB/Nacos đã breaking |
Cost | Lab resources có tag/budget/cleanup | Bỏ quên MSE/ACK/RDS test tính phí |

**Kết luận kiến trúc cho release:** Go/No-Go phải dựa vào **stack version evidence và integration behavior**, không chỉ số phiên bản “mới” hay dashboard Actuator `UP`.

## 29. Những nhầm lẫn phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
“JDK 17+ nghĩa mọi JDK mới nhất luôn hoạt động.” | Mới chỉ là minimum; tooling/JDBC/native agents/runtime cần support/test. |
“Bản Java chạy Maven luôn là Java của ACK container.” | Build JDK, compiler release và container JVM có thể khác. |
“Đặt `java.version=17` làm mọi dependency thành bytecode 17.” | Java release chỉ điều khiển code được biên dịch, không biến đổi third-party JAR. |
“JDK 21 build, JRE 17 chạy nhất định lỗi.” | Hợp lệ khi compiler `--release 17` và dependencies/runtime phù hợp. |
“`sourceCompatibility=17` luôn chặn gọi APIs JDK 21.” | Dùng `--release 17` để giới hạn Java SE APIs chuẩn. |
“Java version error trong Gradle luôn do app runtime.” | Gradle/ASM/Groovy/plugin có thể không đọc được bytecode. |
“Boot 3.5 và Cloud 2025.1 chỉ khác minor nên ghép được.” | Cloud 2025.1 chủ yếu thuộc Boot 4 generation; dùng matrix. |
“Spring Cloud 2025.0.0 tự dùng được Boot 4.0.” | Spring Cloud 2025.0 được căn chỉnh cho Boot 3.5.x. |
“Spring Cloud Alibaba 2025.1.0.0 phải dùng Cloud 2025.1.0.0.” | Cloud train được công bố là **2025.1.0**. |
“Boot 4.1 chạy Cloud 2025.1 tức Alibaba 2025.1 tự chạy không cần test.” | Spring Cloud/SCA phát hành độc lập; kiểm support và starters. |
“Nếu Boot 4.2 đã release thì SCA 2025.1 tự support.” | Không có bảo đảm khi thiếu SCA release matrix/CI evidence. |
“Spring Boot BOM quản lý tất cả Spring Cloud Alibaba starters.” | Cần SCA BOM riêng. |
“SCA BOM đã import thì mọi Alibaba module tự vào classpath.” | BOM chỉ quản lý versions, dependencies phải khai báo. |
“Maven và Gradle chọn cùng transitive versions khi import cùng BOM.” | Dependency resolution rules có thể khác; kiểm resolved graph. |
“Chỉ cần nhìn POM chưa chạy Maven là biết runtime version.” | Parent/profile/BOM/overrides thay graph; cần effective POM. |
“Version lớn nhất luôn thắng trong Maven dependency conflict.” | Maven dependency mediation/management khác quy tắc đó. |
“Dependency tree có hai dòng version nghĩa cả hai cùng loaded.” | Có thể một version bị omitted; kiểm selected artifact. |
“BOM làm direct dependency version override bị bỏ qua.” | Phiên bản khai trực tiếp thường có thể thắng default của BOM. |
“Cloud compatibility verifier xanh chứng minh SCA cũng tương thích.” | Verifier có phạm vi, có thể chỉ check Boot vs Cloud; Alibaba riêng. |
“Tắt `spring.cloud.compatibility-verifier.enabled` sẽ chữa mismatch.” | Chỉ tắt check, không sửa binary APIs. |
“Verifier luôn bật mặc định mọi Spring Cloud release.” | Defaults thay đổi; kiểm reference đúng train. |
“Build SUCCESS là app chạy được trên ACK.” | Container image có thể dùng Java cũ hoặc thiếu native libraries. |
“`NoSuchMethodError` có thể chữa bằng cách nâng mọi dependency lên latest.” | Cần định vị classpath mismatch và căn chỉnh theo BOM. |
“Boot 3 vẫn dùng javax Servlet APIs theo tutorials cũ.” | Jakarta migration ở Spring 6/Boot 3+, trừ Java SE `javax`. |
“Đổi mọi chuỗi javax thành jakarta là chuẩn.” | `javax.sql`/`javax.crypto` là Java SE, không đổi. |
“Boot 4 chỉ là tăng số version, Jackson không đổi.” | Boot 4 ưu tiên Jackson 3 và có starter/runtime changes. |
“Jackson 2 và 3 cùng classpath thì mọi plugin tự hoạt động.” | API/custom modules khác, phải test serializers và errors. |
“SCA 2025.1 Nacos vẫn đọc bootstrap.yml bình thường.” | 2025.1 không hỗ trợ bootstrap integration kiểu cũ; dùng Config Data import. |
“Chỉ thêm Nacos Config starter thì tự tải application.name theo cách cũ.” | Từ SCA 2023.0.1.3 thay đổi import/deprecation; cần explicit import. |
“`spring.config.import` thiếu thì chỉ là warning.” | Có thể khiến startup fail khi import check active. |
“Đặt `optional:nacos:` luôn an toàn cho mọi service.” | Có thể chạy thiếu config quan trọng và hành vi sai. |
“Nacos namespace name giống namespace ID.” | Namespace ID là key mà client dùng; không nhầm display name. |
“`127.0.0.1:8848` trong Pod chỉ tới MSE Nacos.” | Localhost là Pod/container đó, trừ khi có sidecar/proxy có chủ đích. |
“SCA Nacos Client 3.x chắc chạy được MSE server mọi edition/version.” | Server, auth, namespace, protocol và endpoints cần xác minh. |
“Nacos HealthIndicator UP chứng minh registry/discovery hoạt động.” | SCA 2025.0 có thể tắt HealthIndicator mặc định; cần integration test. |
“Thêm `@EnableDiscoveryClient` chắc chắn chữa mọi Nacos registration lỗi.” | Còn config/network/namespace/auth/service status. |
“MSE Nacos Console hướng dẫn Greenwich cũ là mẫu POM mới nhất.” | Một số hướng dẫn MSE mô tả legacy stacks; dùng SCA 2025.x matrix mới. |
“Bản RocketMQ Client BOM là version broker managed.” | Client/server/SDK protocol là ràng buộc riêng. |
“Sentinel 1.8.9 của SCA 2025.1 không cần kiểm Jackson 3.” | SCA có chỉnh tích hợp; custom code/plugins vẫn cần test. |
“Seata client mới nghĩa mọi transaction RDS–HTTP–MQ tự atomic.” | Cần đúng server/protocol và saga/outbox/compensation theo domain. |
“Spring Cloud Gateway chính là Alibaba Cloud API Gateway.” | Embedded Spring app library khác managed gateway. |
“Maven Enforcer requireJavaVersion kiểm Java ở ECS.” | Nó kiểm JVM chạy Maven, không phải deployed runtime. |
“Pin Docker tag `latest` đủ tái lập build.” | Cần image digest/SBOM/patch plan. |
“ARM64 và AMD64 dùng một image không cần xem native libs.” | JNI/Netty/OpenSSL/platform binaries có thể khác. |
“Spring actuator health xanh là chứng minh tất cả middleware hoạt động.” | Health indicators có thể disabled/missing; contract tests cần thêm. |
“Tất cả microservices phải nâng major cùng lúc.” | Có thể mixed Boot major nếu API/event/data contracts tương thích. |
“Rollback image cũ luôn đủ khi upgrade thất bại.” | DB/Nacos config/message schemas có thể đã breaking change. |
“Giữ lâu JDK/BOM version cũ là cách đảm bảo ổn định.” | EOL/CVEs/agents/managed services thay đổi; cần patch plan. |
“Có thể bỏ integration tests để tiết kiệm MSE phí mà vẫn báo PASS.” | Phải báo chính xác **chưa kiểm integration**, không giả lập thành công. |

## 30. Câu hỏi ôn tập

1. Vì sao phải kiểm tương thích trước khi thêm Nacos/Sentinel/RocketMQ starter vào Spring Boot?
2. Phân biệt JDK build, compiler bytecode target và runtime JVM bằng một ví dụ cụ thể.
3. `mvn -version` và `java -version` trả về các JDK khác nhau trong trường hợp nào?
4. Vì sao một JAR build trên JDK 21 có thể chạy được trên JRE 17?
5. Java class-file major 61, 65 và 69 lần lượt tương ứng version nào?
6. `UnsupportedClassVersionError` khác lỗi ASM/Gradle không đọc được bytecode ở đâu?
7. Spring Boot BOM, Spring Cloud BOM và SCA BOM quản lý những nhóm dependencies nào?
8. Viết bộ ba release căn chỉnh chính thức cho Spring Cloud Alibaba `2025.0.0.0`.
9. Viết bộ ba release căn chỉnh chính thức cho Spring Cloud Alibaba `2025.1.0.0`.
10. Spring Cloud `2025.0.x` hướng tới Boot thế hệ nào?
11. Spring Cloud `2025.1.x` hướng tới Boot thế hệ nào?
12. Vì sao hỗ trợ Boot 4.1 ở một patch Spring Cloud không đủ kết luận SCA đã hỗ trợ Boot 4.1?
13. Tại sao không tự dùng SCA 2025.1 với Spring Cloud 2026.0 khi thiếu release matrix?
14. Phân biệt **JDK minimum** với **JDK được test** và **JDK đang được tổ chức vá bảo mật**.
15. Có phải `java.version=17` đảm bảo mọi transitive dependency có bytecode Java 17 không?
16. `--release 17` khác `sourceCompatibility=17` thế nào?
17. Khi nào nên dùng Maven Toolchains, khi nào dùng Enforcer?
18. Gradle daemon JVM và Java toolchain phục vụ mục đích khác nhau như thế nào?
19. Spring Boot 3.5 và Boot 4.0 yêu cầu tối thiểu Maven/Gradle/JDK gì?
20. Vì sao Spring Boot 2 → 3 cần xem `javax.servlet`/`jakarta.servlet`?
21. Những package `javax.*` nào **không** chuyển sang `jakarta.*`?
22. Jackson 3 trong Boot 4 có thể tác động custom serializers/filters thế nào?
23. Vì sao thay parent version mà quên Cloud/Alibaba BOM có thể gây startup failure?
24. Trong Maven, dependency version ghi trực tiếp tương tác với BOM ra sao?
25. `help:effective-pom` giúp phát hiện điều gì mà `pom.xml` nguồn không thể hiện đầy đủ?
26. Tại sao `dependency:tree` cần đọc cả selected và omitted artifacts?
27. `dependencyInsight` hữu ích hơn `gradlew dependencies` trong tình huống nào?
28. Vì sao Gradle native platform và Maven BOM có thể resolve transitives khác nhau?
29. Spring Cloud Compatibility Verifier kiểm điều gì và **không** kiểm điều gì?
30. Vì sao tắt verifier không phải cách giải quyết Boot/Cloud mismatch?
31. Nếu `NoSuchMethodError` xuất hiện trong `spring-core`, bạn sẽ điều tra theo trình tự nào?
32. Nếu lỗi `ClassNotFoundException: javax.servlet.http.HttpServletRequest` sau Boot 3, nguyên nhân có thể là gì?
33. SCA phiên bản nào chấm dứt hỗ trợ Nacos `bootstrap.yml`?
34. Tại sao `spring.config.import` quan trọng cho Nacos Config từ SCA 2023.0.1.3?
35. Viết application.yml có `nacos:orders-service.yaml`, server address và namespace ID.
36. Phân biệt `nacos:` với `optional:nacos:`; dùng cái nào cho config critical?
37. Khi nào nên loại `spring-cloud-starter-alibaba-nacos-config` khỏi POM?
38. Vì sao SCA 2025.0 yêu cầu Nacos server 3.x trong một số tình huống namespace public?
39. Vì sao Nacos HealthIndicator có thể không hiện ra trong Actuator ở SCA 2025.0?
40. MSE Nacos client và managed server cần kiểm những loại tương thích nào ngoài jar version?
41. MSE Nacos ở VPC khác với `localhost:8848` trong ACK Pod như thế nào?
42. Khi Nacos báo `UNAVAILABLE`, tại sao không nên sửa BOM trước khi kiểm VPC/DNS/auth?
43. BOM SCA 2025.1 quản lý phiên bản Nacos, Sentinel, RocketMQ, Seata nào theo release notes?
44. Vì sao RocketMQ SDK, ApsaraMQ broker edition và message types phải kiểm riêng?
45. Khi Boot 4 thay đổi Jackson, Sentinel custom integrations cần test gì?
46. Một Boot 3.5 app chạy local nhưng ACK `CrashLoopBackOff`: hãy nêu các lớp cần kiểm.
47. Vì sao dependency tree PASS không đủ nếu chưa test Nacos server auth/namespace?
48. Đề xuất CI jobs để chứng minh một JAR target 17 chạy đúng trên JRE 17 và JRE 21.
49. Tại sao service registration vào MSE Nacos có thể thành công nhưng service-to-service call thất bại?
50. Khi nâng Boot 3.5 → 4.0, liệt kê năm nhóm breaking changes/clients cần kiểm.
51. Vì sao nên triển khai expand-contract DB schema khi có nhiều service versions?
52. Một Microservice A Boot 3.5 và Service B Boot 4.0 có thể giao tiếp HTTP với nhau không? Điều kiện?
53. Nếu image rollback nhưng Nacos config mới đã thay semantics, rủi ro gì?
54. Tại sao một số docs MSE còn minh họa Spring Cloud Greenwich không thể dùng làm matrix 2025.x?
55. Các tiêu chí nào để chọn JDK 17, 21 hoặc 25 khi chạy ECS/ACK?
56. Vì sao cần scan SBOM cho third-party starters và JNI/Netty libraries?
57. Một team thêm direct version `spring-core 6.0` vào Boot 3.5: có thể lỗi gì?
58. Tại sao cần tag/cleanup budget cho MSE Nacos, ECS/ACK và test RDS khi nâng version?
59. Hãy thiết kế một negative test “Boot 4 + Cloud 2025.1 + SCA 2025.0” trong sandbox.
60. Viết checklist Go/No-Go cho nâng microservice gồm version matrix, Java runtime, dependency graph, MSE integration, CVE, canary và rollback.

## 31. Tài liệu tham khảo chính thức

Các trang dưới đây là nguồn chính để kiểm ma trận phiên bản; thông tin được đối chiếu **29/11/2026**. Dữ liệu **được công bố cho một release cụ thể** không đồng nghĩa mọi patch versions/newer trains đã được SCA xác nhận. Khi release mới xuất hiện, xem **release notes và support lifecycle hiện hành**, không dựa vào bài học tĩnh.

### Spring Cloud Alibaba

- [Spring Cloud Alibaba 2025.x – Release Notes và version compatibility](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/)
- [Spring Cloud Alibaba – FAQ các nhánh](https://sca.aliyun.com/en/docs/2025.x/overview/faq/)
- [Spring Cloud Alibaba GitHub – Releases](https://github.com/alibaba/spring-cloud-alibaba/releases)
- [Spring Cloud Alibaba GitHub – README và BOM setup](https://github.com/alibaba/spring-cloud-alibaba/blob/2025.1.x/README.md)
- [Spring Cloud Alibaba – Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/)
- [Spring Cloud Alibaba – Nacos Advanced Guide / spring.config.import](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/)
- [Spring Cloud Alibaba – Mono Spring Boot to microservices best practice](https://sca.aliyun.com/en/docs/2025.x/best-practice/spring-boot-to-spring-cloud/)

### Spring Boot, Spring Cloud và Java

- [Spring Cloud – Release trains và Spring Boot compatibility](https://spring.io/projects/spring-cloud/)
- [Spring Cloud Release – Spring projects/versions](https://docs.spring.io/spring-cloud-release/reference/spring-projects.html)
- [Spring Cloud – Release train support history](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions)
- [Spring Boot 3.5 – System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot 4.0 – System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html)
- [Spring Boot 4.0 – Upgrading](https://docs.spring.io/spring-boot/4.0/upgrading.html)
- [Spring Boot 4.0 – JSON and Jackson 3 migration](https://docs.spring.io/spring-boot/4.0/reference/features/json.html)
- [Spring Cloud Commons – Compatibility Verifier](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html)
- [Spring Cloud Commons – Configuration properties](https://docs.spring.io/spring-cloud-commons/reference/configprops.html)
- [Java 21 javac – compiler --release documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html)

### Maven, Gradle và kiểm dependency

- [Apache Maven Compiler Plugin – Setting --release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Apache Maven Help Plugin – effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven Dependency Plugin – dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven Enforcer Plugin](https://maven.apache.org/enforcer/maven-enforcer-plugin/)
- [Gradle – Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html)
- [Gradle – Viewing and debugging dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Spring Boot – Maven Plugin documentation](https://docs.spring.io/spring-boot/maven-plugin/)

### Alibaba Cloud runtime và MSE Nacos

- [MSE – Register Spring Cloud applications with MSE Nacos](https://www.alibabacloud.com/help/en/mse/getting-started/create-a-service-registry-on-mse-for-spring-cloud-applications)
- [MSE – VPC/region and usage requirements](https://www.alibabacloud.com/help/en/mse/getting-started/usage-notes)
- [MSE – Supported Nacos editions and capabilities](https://www.alibabacloud.com/help/en/mse/product-overview/select-an-edition)
- [MSE – Access authentication for Nacos](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos)
- [MSE – Nacos server version upgrade](https://www.alibabacloud.com/help/en/mse/user-guide/update-a-nacos-version)
- [ECS – Official product documentation](https://www.alibabacloud.com/help/en/ecs/)
- [ACK – Official product documentation](https://www.alibabacloud.com/help/en/ack/)
- [Alibaba Cloud Container Registry – ACR documentation](https://www.alibabacloud.com/help/en/acr/)

### Nguyên tắc đọc nguồn khi có tài liệu cũ

Một số tài liệu MSE được cập nhật trong **2026** nhưng vẫn chứa **ví dụ Spring Cloud Greenwich/Finchley** để diễn giải tương thích legacy clients. **Không dùng chúng làm bộ ba phát hành mới.** Cần tách:

1. **SCA Version Release Document** cho Boot/Cloud/Alibaba BOM chính thức.
2. **Spring Cloud project table** cho release train và Boot generations.
3. **Spring Boot System Requirements** cho minimum JDK/Framework/Maven/Gradle của nhánh.
4. **MSE/Nacos documents** cho server edition, client/server protocol, VPC, authentication.
5. **Resolved dependency tree + runtime tests** để chứng minh tổ hợp đã chọn hoạt động ở ứng dụng thật.

**Kết luận:** Với microservices trên Alibaba Cloud, **tương thích phiên bản** phải được chứng minh ở **năm lớp**: **JDK build/bytecode/runtime**, **Spring Boot/Spring Framework**, **Spring Cloud release train**, **Spring Cloud Alibaba BOM/starters**, và **managed middleware như MSE Nacos/RocketMQ**. Theo ma trận SCA 2025.x, hai điểm căn chỉnh tiêu biểu là **Boot 3.5.0 ↔ Cloud 2025.0.0 ↔ SCA 2025.0.0.0** và **Boot 4.0.0 ↔ Cloud 2025.1.0 ↔ SCA 2025.1.0.0**, đều từ **Java 17**. Trong production, dùng **patch versions còn hỗ trợ**, khóa BOM/toolchains/image, kiểm effective dependencies, test Nacos Config/Discovery thật, giám sát và có rollback. Một ứng dụng chỉ được coi là sẵn sàng khi **khởi tạo và vận hành đúng trên JDK/container/Alibaba Cloud services thực tế**, không chỉ khi `BUILD SUCCESS`.

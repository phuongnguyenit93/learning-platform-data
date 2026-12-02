# Quản lý dependency bằng Spring AI BOM với Maven hoặc Gradle

> **Chương:** Chuẩn bị môi trường và cấu hình dự án  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI hỗ trợ xây dựng MCP Server và MCP Client, tích hợp các tools, resources, prompts vào ứng dụng AI qua `ChatClient`. Việc quản lý dependency thống nhất là bước đầu để cấu hình transport, quyền truy cập và kiểm thử lời gọi công cụ đáng tin cậy.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích BOM là gì, vì sao cần BOM khi dùng nhiều module Spring AI và BOM khác với starter như thế nào.
2. Import `org.springframework.ai:spring-ai-bom` trong **Maven** hoặc **Gradle** mà không gắn phiên bản cho từng starter Spring AI.
3. Chọn dependency cho MCP Server, MCP Client, model starter và ứng dụng dùng `ChatClient`.
4. Kiểm tra classpath thực tế bằng công cụ Maven/Gradle, tìm xung đột và version override.
5. Lập quy trình nâng cấp Spring AI BOM đồng thời kiểm tra tương thích Spring Boot và giao thức MCP.

## 1. BOM giải quyết vấn đề gì?

Một ứng dụng Spring AI MCP thường dùng nhiều thư viện: MCP Server công bố công cụ và tài nguyên; MCP Client khám phá, gọi tool; `ChatClient` tương tác với model; Spring Boot chịu trách nhiệm khởi chạy và cấu hình. Nếu mỗi module được gắn phiên bản tùy ý, các API và thư viện đi kèm có thể không tương thích.

Ví dụ, một module được biên dịch với API ở dòng Spring AI mới, nhưng lúc chạy Maven/Gradle lại giải quyết phiên bản cũ, có thể sinh `NoSuchMethodError`, `ClassNotFoundException` hoặc lỗi tạo bean. Một số lỗi chỉ xuất hiện khi MCP Client thực sự khởi tạo và gọi `tools/list`, `tools/call`.

**BOM (Bill of Materials)** là một POM khai báo bảng phiên bản cho các dependency liên quan. Artifact Spring AI BOM là:

~~~text
org.springframework.ai:spring-ai-bom:<spring-ai-version>
~~~

Khi import BOM đúng cách, bạn có thể khai báo dependency Spring AI được BOM quản lý **không cần chỉ rõ version riêng**. Bộ giải quyết dependency sẽ lấy phiên bản từ quy tắc quản lý đang có hiệu lực.

~~~mermaid
flowchart TD
    A["Dự án Spring Boot"] --> B["Spring Boot parent/BOM"]
    A --> C["Spring AI BOM"]
    B --> D["Quản lý thư viện Spring Boot"]
    C --> E["Quản lý version các module Spring AI"]
    E --> F["MCP Client / MCP Server"]
    E --> G["Model starter"]
    F --> H["Ứng dụng MCP"]
    G --> H
~~~

BOM **không tự thêm dependency** và **không phải thư viện chạy ở runtime**. Bạn vẫn phải khai báo MCP Client starter, MCP Server starter và model starter cần dùng.

### 1.1. Phân biệt các loại phiên bản

| Loại | Ví dụ | Vai trò |
| --- | --- | --- |
| Spring Boot | `spring-boot-starter-parent` hoặc `spring-boot-dependencies` | Quản lý nền tảng Spring Boot |
| Spring AI | `spring-ai-bom` | Quản lý nhóm thư viện Spring AI |
| MCP protocol | `protocolVersion` trong `initialize` | Phiên bản giao thức mà client và server thương lượng |
| Triển khai ứng dụng | `project.version` hoặc version Docker image | Xác định bản phát hành sản phẩm |

Cùng dùng JSON-RPC 2.0 hoặc cùng phiên bản BOM **không bảo đảm** hai MCP endpoint tương thích về method, capability hay schema công cụ. Ngược lại, một phiên bản Spring AI mới không đồng nghĩa một phiên bản MCP mới đã được thương lượng.

> Trong các ví dụ dưới đây, Spring Boot **3.5.0** và Spring AI **1.1.0** được dùng làm số phiên bản minh họa, không phải tuyên bố về bản mới nhất. Trước khi áp dụng vào dự án, hãy xác nhận cặp phiên bản, phiên bản Java và starter thực sự được hỗ trợ theo tài liệu của dòng Spring AI bạn chọn.

## 2. Chọn dependency theo vai trò

| Vai trò | Artifact Spring AI tiêu biểu | Cần khi nào? |
| --- | --- | --- |
| MCP Server | `org.springframework.ai:spring-ai-starter-mcp-server` | Công bố tools, resources, prompts |
| MCP Client | `org.springframework.ai:spring-ai-starter-mcp-client` | Kết nối và gọi MCP Server |
| Model cho `ChatClient` | `org.springframework.ai:spring-ai-starter-model-openai` | Dùng nhà cung cấp model OpenAI; có thể chọn starter khác |
| Kiểm thử Spring Boot | `org.springframework.boot:spring-boot-starter-test` | Viết kiểm thử của ứng dụng |

Tên starter và biến thể transport có thể thay đổi theo dòng phát hành Spring AI. Với các phiên bản có starter riêng theo WebMVC/WebFlux hoặc HTTP, phải đối chiếu artifact trong BOM và tài liệu chính xác của phiên bản đó.

**Ví dụ phân chia dịch vụ:**

- `orders-mcp-server` chỉ công bố tool lấy trạng thái đơn: thường cần **MCP Server starter** và các dependency nghiệp vụ của service.
- `support-chat-client` sử dụng `ChatClient` để trả lời người dùng và gọi tool qua MCP: cần **MCP Client starter**, model starter thích hợp và cấu hình tích hợp.
- Một ứng dụng có thể vừa làm server vừa làm client, nhưng không nên thêm cả hai nếu bài toán không yêu cầu.

Import BOM không tự chọn **stdio** hay **Streamable HTTP**, không tạo endpoint, không cấu hình API key và không thay thế kiểm soát quyền gọi tool.

## 3. Maven: import Spring AI BOM trong dependencyManagement

Dưới đây là cấu hình `pom.xml` của ứng dụng MCP Client sử dụng model và `ChatClient`:

~~~xml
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

    <groupId>com.example</groupId>
    <artifactId>support-mcp-client</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
        <spring-ai.version>1.1.0</spring-ai.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.ai</groupId>
                <artifactId>spring-ai-bom</artifactId>
                <version>${spring-ai.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-mcp-client</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-model-openai</artifactId>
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
~~~

Giải thích:

- `<dependencyManagement>` là nơi Maven nhận quy tắc quản lý phiên bản; không tự đưa các dependency vào runtime.
- `<type>pom</type>` kết hợp `<scope>import</scope>` giúp Maven import **BOM**.
- Property `spring-ai.version` gom phiên bản về một nơi để nâng cấp có kiểm soát.
- Các starter Spring AI không có thẻ `<version>` vì phiên bản được quản lý bởi Spring AI BOM.
- `spring-boot-starter-parent` cung cấp cấu hình và quy tắc quản lý dependency của Spring Boot. Nếu không kế thừa parent này, cần cấu hình Spring Boot BOM theo phương án riêng.

### 3.1. Thay dependency để tạo MCP Server

Một ứng dụng chỉ đóng vai trò MCP Server có thể dùng:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
~~~

Đặt đoạn này trong `<dependencies>`. Một server chỉ công bố công cụ Java thường không cần model starter; chỉ thêm nó nếu service thật sự gọi model. Cấu hình transport cần lựa chọn riêng theo phiên bản Spring AI.

### 3.2. Ví dụ cấu hình sai

~~~xml
<!-- Đặt BOM như dependency thường không import dependencyManagement -->
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-bom</artifactId>
        <version>1.1.0</version>
        <type>pom</type>
    </dependency>
</dependencies>
~~~

BOM cần được import trong `dependencyManagement` với `scope=import`. Nếu Maven báo thiếu version cho một starter, hãy kiểm tra vị trí import, artifact ID và BOM đã chọn.

### 3.3. Maven multi-module

Nếu ứng dụng gồm `mcp-server`, `mcp-client` và `shared-domain`, có thể quản lý `spring-ai.version` và import BOM trong **parent POM được các module con kế thừa**.

~~~text
parent-pom/
├── mcp-server/       dùng server starter
├── mcp-client/       dùng client starter và model starter
└── shared-domain/    DTO và quy tắc nghiệp vụ
~~~

Root POM chỉ liệt kê `<modules>` không đủ để tự truyền `dependencyManagement` cho module khác. Cần xác nhận quan hệ kế thừa `<parent>` thực sự.

## 4. Gradle: hai cách quản lý BOM

Gradle hỗ trợ import BOM bằng plugin Spring Dependency Management hoặc bằng cơ chế native `platform(...)`. Hãy chọn một chiến lược rõ ràng cho dự án để dễ hiểu kết quả giải quyết phiên bản.

### 4.1. Cách A: Spring Dependency Management plugin

File `build.gradle` (Groovy DSL):

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

ext {
    springAiVersion = '1.1.0'
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.ai:spring-ai-bom:${springAiVersion}"
    }
}

dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-mcp-client'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

Plugin `io.spring.dependency-management` import Spring AI BOM bằng `mavenBom`. Trong cấu hình Spring Boot thông thường kết hợp plugin này, Spring Boot BOM cũng được quản lý theo version của Spring Boot plugin. Ứng dụng thêm starter nào thì dependency tương ứng mới được tải.

### 4.2. Cách B: Gradle native platform

Nếu không dùng dependency-management plugin, có thể khai báo Spring Boot BOM và Spring AI BOM dưới dạng Gradle platforms:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.0'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:3.5.0')
    implementation platform('org.springframework.ai:spring-ai-bom:1.1.0')

    implementation 'org.springframework.ai:spring-ai-starter-mcp-client'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'

    testImplementation platform('org.springframework.boot:spring-boot-dependencies:3.5.0')
    testImplementation platform('org.springframework.ai:spring-ai-bom:1.1.0')
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

`platform(...)` đưa dependency constraints từ BOM vào **Gradle configuration** được khai báo. Trong ví dụ, khai báo platform cho test tường minh để không phụ thuộc giả định về quan hệ kế thừa các configurations. Ở dự án đã thiết kế quan hệ kế thừa, có thể rút gọn khi kiểm chứng được constraints được áp dụng.

Với Kotlin DSL, riêng phần Spring AI có thể viết:

~~~kotlin
val springAiVersion = "1.1.0"

dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:spring-ai-starter-mcp-client")
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
~~~

Đây là đoạn minh họa, cần bổ sung plugin, repository và Spring Boot BOM phù hợp cho `build.gradle.kts` hoàn chỉnh.

| Tiêu chí | Plugin dependency-management | Gradle native platform |
| --- | --- | --- |
| Cách import | `mavenBom "org.springframework.ai:spring-ai-bom:..."` | `implementation platform("org.springframework.ai:spring-ai-bom:...")` |
| Phạm vi | Theo cách plugin áp dụng dependency management | Theo configuration chứa platform |
| Quy tắc ưu tiên | Theo cơ chế của plugin | Theo Gradle dependency constraints và conflict resolution |
| Lưu ý | Tránh kết hợp tùy tiện hai chiến lược | `platform` không ép cứng mọi phiên bản |

`enforcedPlatform(...)` mạnh hơn `platform(...)` và có thể ép phiên bản vượt sang các thành phần khác. Không dùng nó như giải pháp mặc định cho mọi xung đột khi chưa hiểu hậu quả.

## 5. Ranh giới trách nhiệm của BOM

| Vấn đề | BOM giúp được gì? | Vẫn phải làm gì? |
| --- | --- | --- |
| Version các module Spring AI được quản lý | Cung cấp phiên bản theo bảng BOM | Thêm đúng starter, tránh override ngoài ý định |
| Version Spring Boot | Do Boot parent/BOM quản lý | Chọn cặp Boot/AI được hỗ trợ |
| Spring AI milestone/snapshot | Chỉ tham chiếu dependency theo bản chọn | Cấu hình repository tương ứng nếu cần |
| MCP protocol version | Không quản lý | Kiểm tra `initialize.protocolVersion` và capability |
| Tool name, `inputSchema`, kết quả `tools/call` | Không quản lý | Thiết kế và kiểm thử hợp đồng |
| Transport stdio hoặc Streamable HTTP | Không cấu hình | Chọn endpoint, session và cách kết nối |
| Token, scope và quyền gọi công cụ | Không cấp quyền | Xác thực và phân quyền tại server |
| Model và `ChatClient` | Không tự tạo instance | Thêm model starter và cấu hình tool integration |

Import BOM đúng không có nghĩa ứng dụng MCP tự động chạy. Khi một yêu cầu lỗi, cần xem đúng tầng: lớp thư viện, kết nối, JSON-RPC, MCP capabilities, quyền hoặc lỗi nghiệp vụ.

## 6. Xác minh phiên bản dependency đã resolve

### Maven

Thực hiện tại thư mục dự án:

~~~bash
mvn help:effective-pom
mvn dependency:tree -Dincludes=org.springframework.ai
mvn dependency:tree -Dverbose
~~~

`effective-pom` cho thấy cấu hình sau khi Maven kế thừa parent và áp dụng dependency management. `dependency:tree` cho thấy artifact/phiên bản đã được chọn và đường transitive.

Lưu ý: nếu một dependency khai báo **version trực tiếp**, Maven có thể ưu tiên version đó thay cho phiên bản mặc định của BOM. Không nên cho rằng việc import BOM sẽ loại bỏ mọi version override.

### Gradle

Linux/macOS:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency spring-ai --configuration runtimeClasspath
~~~

`dependencies` liệt kê các artifact ở configuration cần kiểm tra; `dependencyInsight` cho biết Gradle đã chọn version nào và vì sao. Có thể dùng tên artifact cụ thể thay vì từ khóa `spring-ai` để xác định nguồn xung đột.

### Ví dụ override không mong muốn

Bạn đã import BOM ở bản A nhưng Maven module khai báo:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
    <version>B</version>
</dependency>
~~~

Version `B` có thể được chọn cho dependency trực tiếp, tạo tổ hợp lệch khỏi BOM. Nếu không có yêu cầu đặc biệt, bỏ `<version>B</version>`, kiểm tra lại dependency tree và các thư viện transitive.

Trong Gradle, native `platform` cung cấp **constraints**, không phải bảo đảm tuyệt đối rằng không dependency nào có thể chọn bản khác. Hãy dùng `dependencyInsight` để tìm yêu cầu phiên bản mạnh hơn hoặc conflict resolution trước khi thay đổi cấu hình.

## 7. Nâng cấp BOM có kiểm soát

1. **Chụp baseline:** ghi phiên bản Spring Boot, Java, Spring AI BOM, dependency tree và trạng thái chạy của MCP Server/Client.
2. **Chọn phiên bản mục tiêu:** kiểm tra compatibility matrix, release notes, phiên bản Java, starter và các thay đổi transport; ưu tiên bản stable nếu không cần milestone/snapshot.
3. **Thay phiên bản ở một nơi:** property `spring-ai.version` của Maven hoặc cấu hình BOM/version catalog của Gradle.
4. **Kiểm tra classpath:** chạy `effective-pom`/`dependency:tree` hoặc `dependencyInsight`; giải quyết override và artifact không tồn tại.
5. **Kiểm thử runtime:** khởi động service, thực hiện `initialize`, `tools/list`, `tools/call`, kiểm tra callback trong `ChatClient` và luồng trả về.
6. **Kiểm tra tình huống lỗi:** truyền tham số sai, quyền không hợp lệ, timeout, công cụ trả `isError`, server/client khác phiên bản hoặc khác transport.
7. **Phát hành có giám sát:** theo dõi lỗi, độ trễ và tương thích với MCP Client cũ trước khi triển khai toàn bộ.

~~~mermaid
flowchart TD
    A["Chọn cặp Spring Boot và Spring AI được hỗ trợ"] --> B["Cập nhật version BOM"]
    B --> C["Kiểm tra dependency tree"]
    C --> D{"Version đúng kỳ vọng?"}
    D -- "Chưa" --> E["Gỡ override / xử lý conflict"]
    E --> C
    D -- "Rồi" --> F["Kiểm thử MCP Server và Client"]
    F --> G{"Protocol, tool và quyền hoạt động?"}
    G -- "Không" --> H["Sửa cấu hình hoặc hoãn nâng cấp"]
    H --> F
    G -- "Có" --> I["Triển khai có theo dõi"]
~~~

**Build pass chưa đủ** để chứng minh hệ thống hoạt động. `NoSuchMethodError` thường hướng tới classpath; HTTP `401`/`403` hướng tới xác thực/phân quyền; JSON-RPC `-32602` hướng tới tham số không hợp lệ; `result.isError: true` có thể biểu diễn lỗi nghiệp vụ của tool. Phân lớp đúng giúp tránh sửa BOM cho lỗi không liên quan.

## 8. Dự án nhiều module

Một hệ thống học hoặc sản phẩm có thể tổ chức:

~~~text
spring-ai-mcp-platform/
├── parent-pom.xml hoặc Gradle version catalog/convention
├── inventory-mcp-server/       MCP Server starter
├── support-mcp-client/         MCP Client starter + model starter
└── common-domain/              DTO và logic chung
~~~

**Maven:** đưa Spring AI BOM vào parent POM được kế thừa. **Gradle:** quản lý phiên bản chung bằng version catalog hoặc convention plugin, nhưng mỗi module vẫn cần áp dụng platform hoặc dependency management tương ứng. Chỉ khai báo alias BOM trong version catalog chưa khiến module sử dụng constraints của nó.

Cần cố định phiên bản có nguồn quản lý rõ ràng, không rải override tùy ý. Gradle dependency locking có thể giúp tái lập build, nhưng khóa dependency cũng không thay thế kiểm thử tương thích MCP.

## 9. Các lỗi cấu hình thường gặp

| Triệu chứng | Nơi cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Maven báo thiếu version của Spring AI starter | `dependencyManagement` và BOM có chứa artifact không | Import đúng BOM hoặc chọn artifact có sẵn |
| Gradle không tìm được starter | Repository, platform/plugin, tên artifact | Sửa dependency và repository cho dòng phát hành |
| Runtime `ClassNotFoundException` | Resolved dependency tree và version override | Căn chỉnh phiên bản module |
| Cập nhật BOM nhưng vẫn lấy version cũ | Version trực tiếp/constraint khác | Xem `dependencyInsight`, bỏ override |
| MCP Client không thể kết nối | Transport, endpoint, bảo mật | Kiểm tra cấu hình hai phía |
| `tools/list` không có tool | Server tool registration/capabilities | Kiểm tra cấu hình MCP Server |
| `ChatClient` không gọi tool | Tích hợp callback, model support | Kiểm tra tool discovery và model starter |
| HTTP trả 401/403 | Token và quyền truy cập | Sửa xác thực/phân quyền, không vô hiệu hóa bảo vệ |

## 10. Bài thực hành

Giả sử có `inventory-mcp-server` cung cấp tool `check_stock(sku: string)` và `support-chat-client` sử dụng `ChatClient` hỏi tồn kho.

Hãy thực hiện theo Maven **hoặc** Gradle:

1. Chọn tổ hợp Spring Boot/Spring AI được hỗ trợ, import Spring AI BOM vào cấu hình chung.
2. Thêm MCP Server starter ở `inventory-mcp-server`; không thêm model starter nếu service chỉ cung cấp tool.
3. Thêm MCP Client starter và model starter ở `support-chat-client`; giữ API key trong cấu hình bí mật/biến môi trường.
4. Xem dependency tree và ghi lại phiên bản thực tế của những artifact Spring AI được sử dụng.
5. Cấu hình transport phù hợp ở hai phía; xác nhận client khởi tạo được, thấy `check_stock` qua `tools/list` và gọi được bằng `tools/call`.
6. Thử SKU hợp lệ, SKU không tồn tại, thiếu tham số `sku`, thiếu quyền và timeout. Phân biệt lỗi nghiệp vụ với lỗi giao thức và dependency.
7. Nâng BOM trong môi trường thử nghiệm rồi chạy lại cùng các ca kiểm thử trước khi quyết định triển khai.

**Kết quả đạt yêu cầu:** không gắn version riêng cho Spring AI starter đã có trong BOM; classpath được giải thích rõ; MCP Server/Client hoạt động; lỗi được xử lý đúng tầng.

## 11. Tự kiểm tra

**Câu 1.** Import BOM có tự thêm MCP Client vào ứng dụng không?  
**Đáp án:** Không. Phải thêm client starter; BOM chỉ quản lý version.

**Câu 2.** Maven import Spring AI BOM ở vị trí nào?  
**Đáp án:** Trong `dependencyManagement` với `type=pom` và `scope=import`.

**Câu 3.** Gradle native dùng gì để áp dụng BOM?  
**Đáp án:** `platform("org.springframework.ai:spring-ai-bom:<version>")` tại configuration phù hợp.

**Câu 4.** Hai ứng dụng dùng cùng Spring AI BOM đã chắc chắn nói chuyện MCP được chưa?  
**Đáp án:** Chưa. Cần kiểm tra `protocolVersion`, capability, transport và hợp đồng tool.

**Câu 5.** Vì sao phải dùng `dependencyInsight` hay `dependency:tree` sau khi đổi BOM?  
**Đáp án:** Để xem version **thực tế** được chọn và tìm override/conflict.

**Câu 6.** Khi `tools/call` trả `result.isError: true`, có thể kết luận BOM sai không?  
**Đáp án:** Không. Đây có thể là lỗi khi công cụ thực thi. Cần phân biệt với lỗi classpath, giao thức, kết nối và quyền.

## Ghi nhớ

Spring AI BOM giúp các module Spring AI sử dụng phiên bản được quản lý nhất quán. Trong **Maven**, import BOM qua `dependencyManagement`; trong **Gradle**, dùng `mavenBom` của plugin hoặc `platform(...)`. Sau đó khai báo đúng starter theo vai trò MCP Client/Server, kết hợp model starter nếu ứng dụng sử dụng `ChatClient`, kiểm tra dependency đã resolve và chạy kiểm thử giao thức, transport, quyền và lỗi. **Đồng bộ dependency là điều kiện nền tảng; tương thích MCP thực tế vẫn phải được kiểm chứng khi chạy ứng dụng.**

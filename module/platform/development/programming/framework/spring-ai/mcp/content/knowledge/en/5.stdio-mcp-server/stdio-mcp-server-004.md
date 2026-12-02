# Đóng gói server thành JAR để client khởi chạy

> **Mục tiêu:** Đóng gói MCP Server Spring Boot/Spring AI thành **executable JAR**, cấu hình **STDIO** để MCP Client tự khởi chạy tiến trình Java, trao đổi JSON-RPC và dùng được tool. Đồng thời, biết kiểm tra JAR, giữ `stdout` sạch, quản lý vòng đời process và chẩn đoán lỗi.

**Bối cảnh:** Bài thuộc chương **Xây dựng MCP Server đầu tiên qua STDIO** của module **SPRING_AI_MCP**. Xuyên suốt module, Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI sử dụng **tools, resources và prompts** theo hợp đồng thống nhất, tích hợp với `ChatClient`, chọn transport, bảo vệ quyền truy cập và thử nghiệm các trường hợp lỗi. Trọng tâm bài này là làm cho một Server trở thành **chương trình có thể phân phối và được Client điều khiển**, không chỉ chạy được trong IDE.

## 1. Vì sao đóng gói thành JAR?

Trong MCP qua STDIO, Host (ứng dụng AI) thường khởi chạy MCP Server thành **tiến trình con**. Thay vì gửi HTTP request tới một server đang lắng nghe trên cổng mạng, MCP Client dùng ba luồng của process:

- **stdin của Server:** Client ghi thông điệp JSON-RPC vào.
- **stdout của Server:** Client đọc thông điệp JSON-RPC từ đây.
- **stderr của Server:** chứa log và lỗi kỹ thuật, tách biệt khỏi giao thức.

```mermaid
flowchart LR
    H["AI Host / ChatClient"] --> C["MCP Client"]
    C -->|"spawn: java -jar server.jar"| S["MCP Server process"]
    C -->|"stdin: initialize, tools/list, tools/call"| S
    S -->|"stdout: JSON-RPC responses"| C
    S -.->|"stderr: logs"| G["Log / console của Host"]
    S --> B["Lớp nghiệp vụ / API"]
```

Spring Boot `bootJar` tạo **executable JAR** với launcher và các dependency runtime cần thiết. Host chỉ cần cấu hình **command**, **args**, môi trường chạy và chính sách vòng đời process. JAR có thể được triển khai vào máy hoặc container mà Host có quyền khởi chạy, miễn Java runtime tương thích.

JAR không chứa LLM chỉ vì nó là MCP Server. Mô hình và `ChatClient` thường ở phía Host; Server chỉ công bố các khả năng mà Host có thể quyết định sử dụng.

### 1.1. “JAR chạy được” khác “MCP Server sẵn sàng”

`java -jar server.jar` không báo lỗi mới chứng minh JVM tải được ứng dụng. MCP Server STDIO còn phải:

1. Khởi tạo transport STDIO thật sự, không chờ một cổng HTTP.
2. Giữ **stdout chỉ dành cho giao thức**.
3. Trả lời `initialize`, xử lý `notifications/initialized` và công bố các khả năng đã đăng ký.
4. Cho Client gọi `tools/list`, `tools/call`; hoặc nhóm resource/prompt phù hợp nếu Server hỗ trợ.
5. Xử lý input, quyền, lỗi và vòng đời đóng process an toàn.

Một JAR có main class hợp lệ nhưng in banner lên stdout hoặc không đăng ký tool vẫn không đáp ứng mục đích bài học.

## 2. Chọn ví dụ thực hành và phân lớp

Ta xây `stock-mcp-server` với công cụ chỉ đọc `get_stock(sku)`. Dữ liệu giả định:

| SKU | Số lượng tồn |
| --- | ---: |
| `SKU-001` | 12 |
| `SKU-002` | 0 |

Người dùng hỏi “SKU-001 còn hàng không?”. Host đưa mô tả tool vào cuộc hội thoại; model có thể đề nghị gọi `get_stock`; MCP Client truyền request qua STDIO đến Server; Server gọi `StockService` và trả dữ liệu để Host tạo câu trả lời.

```text
support-assistant (Host)
  ChatClient + MCP Client (STDIO)
       |
       | java -jar stock-mcp-stdio.jar
       v
stock-mcp-server (Spring Boot executable JAR)
  ToolCallbackProvider / get_stock
       |
       v
  StockService (lớp nghiệp vụ)
       |
       v
  Repository hoặc Inventory API
```

Trong demo, `StockService` đọc một `Map` tĩnh cho dễ kiểm chứng. Trong production, dịch vụ có thể dùng API kho có xác thực, nhưng **phân quyền phải kiểm tra ở Server và nghiệp vụ**. Không được tin một `userId` do LLM tự điền.

## 3. Tổ chức project Spring Boot cho Server

Một project tối thiểu:

```text
stock-mcp-stdio/
  settings.gradle.kts
  build.gradle.kts
  src/main/java/dev/example/mcp/
    StockMcpApplication.java
    StockService.java
    StockTools.java
    ToolConfiguration.java
  src/main/resources/
    application.yml
    logback-spring.xml
  src/test/java/dev/example/mcp/
    StockServiceTest.java
```

Đây là **sơ đồ các file nên có**, không phải danh sách tệp phải được tạo khi đọc bài. Lớp tool là adapter MCP; lớp service là nghiệp vụ. Không đặt SQL và logic quyền phức tạp trực tiếp trong `@Tool`.

### 3.1. Dependency và nhiệm vụ `bootJar`

Ví dụ Gradle Kotlin DSL:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "<SPRING_BOOT_VERSION>"
    id("io.spring.dependency-management") version "<DEPENDENCY_MANAGEMENT_VERSION>"
}

group = "dev.example"
version = "0.1.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

repositories {
    mavenCentral()
}

extra["springAiVersion"] = "<SPRING_AI_VERSION>"

dependencyManagement {
    imports {
        mavenBom("org.springframework.ai:spring-ai-bom:" + property("springAiVersion"))
    }
}

dependencies {
    implementation("org.springframework.ai:spring-ai-starter-mcp-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.bootJar {
    archiveFileName.set("stock-mcp-stdio.jar")
}
```

**Phiên bản phải được chọn trước khi chạy:** Ba chuỗi `<SPRING_BOOT_VERSION>`, `<DEPENDENCY_MANAGEMENT_VERSION>`, `<SPRING_AI_VERSION>` là **placeholder**. Hãy thay bằng bộ Spring Boot/Spring AI/MCP Java SDK tương thích được xác nhận theo phiên bản dự án; tên starter `spring-ai-starter-mcp-server` được dùng ở những dòng Spring AI có artifact này, có thể thay đổi ở bản khác.

Chức năng của từng phần:

| Thành phần | Tác dụng |
| --- | --- |
| Spring Boot Gradle plugin | Tạo `bootJar` và xác định entrypoint cho executable JAR. |
| Spring AI BOM | Đồng bộ các dependency Spring AI. |
| MCP Server starter | Cung cấp cấu hình Server và tích hợp công bố khả năng MCP. |
| Java toolchain | Xác định mức Java dùng để biên dịch; runtime của Host phải tương thích. |
| `archiveFileName` | Giữ tên artifact ổn định để cấu hình Client không phụ thuộc số version build. |

Nếu dùng Maven, dùng `spring-boot-maven-plugin` và bước đóng gói lại executable JAR tương ứng. **Plain JAR** từ tác vụ `jar` thường không bao gồm đủ dependency để chạy độc lập bằng `java -jar`; cần phân biệt với `bootJar`.

### 3.2. Entry point

```java
package dev.example.mcp;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StockMcpApplication {
    public static void main(String[] args) {
        SpringApplication.run(StockMcpApplication.class, args);
    }
}
```

Nếu dự án có nhiều class chứa `main` và Spring Boot plugin không xác định được entrypoint, chỉ định:

```kotlin
springBoot {
    mainClass.set("dev.example.mcp.StockMcpApplication")
}
```

## 4. Viết use case trước rồi bọc bằng tool

### 4.1. Dịch vụ nghiệp vụ

```java
package dev.example.mcp;

import java.util.Map;
import org.springframework.stereotype.Service;

record StockView(String sku, int available, String unit) {}

@Service
public class StockService {
    private final Map<String, Integer> stock = Map.of(
            "SKU-001", 12,
            "SKU-002", 0
    );

    public StockView findStock(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        String normalized = sku.trim();
        Integer available = stock.get(normalized);
        if (available == null) {
            throw new IllegalArgumentException("Unknown SKU");
        }
        return new StockView(normalized, available, "items");
    }
}
```

`StockService` không biết JSON-RPC, `ChatClient` hay STDIO. Khi cần thay bộ dữ liệu giả bằng Inventory API, chỉ thay cách lấy thông tin và kiểm tra quyền ở service/adapter nguồn.

Ví dụ này chưa có dữ liệu nhạy cảm. Trong hệ thống thật, phải có danh tính caller đáng tin cậy và chính sách chỉ cho phép đọc kho được ủy quyền; mô tả `@Tool` không tạo ra quyền truy cập.

### 4.2. MCP tool adapter

```java
package dev.example.mcp;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class StockTools {
    private final StockService service;

    public StockTools(StockService service) {
        this.service = service;
    }

    @Tool(
        name = "get_stock",
        description = "Tra cứu số lượng tồn kho của sản phẩm theo mã SKU"
    )
    public StockView getStock(
            @ToolParam(description = "Mã SKU, ví dụ SKU-001")
            String sku) {
        return service.findStock(sku);
    }
}
```

Tên, mô tả và tham số của tool giúp model chọn thao tác, đồng thời tạo hợp đồng đầu vào. Phía Server vẫn phải kiểm tra validation và quyền trong use case. Tool chỉ đọc nên phù hợp để thử vòng đời STDIO trước khi thêm công cụ ghi.

### 4.3. Công bố công cụ cho MCP Server

```java
package dev.example.mcp;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ToolConfiguration {
    @Bean
    ToolCallbackProvider stockCallbacks(StockService service) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new StockTools(service))
                .build();
    }
}
```

Ở Spring AI có tích hợp callback phù hợp, MCP Server starter sử dụng `ToolCallbackProvider` để công bố tools. Đừng tự in thông điệp JSON bằng `System.out.println` bên trong `StockTools`; MCP transport/SDK là nơi quản lý message.

## 5. Cấu hình Server chạy STDIO

Ví dụ `src/main/resources/application.yml`:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        name: stock-mcp-stdio
        version: 0.1.0
        type: SYNC
        stdio: true
```

| Thuộc tính | Tác dụng |
| --- | --- |
| `web-application-type: none` | Không khởi chạy web server chỉ để phục vụ STDIO. |
| `banner-mode: "off"` | Ngăn banner Spring Boot làm nhiễu stdout. |
| `server.name`, `server.version` | Nhận diện phần mềm MCP Server; **khác `protocolVersion`**. |
| `server.type: SYNC` | Dùng mô hình đồng bộ cho ví dụ tool đơn giản. |
| `server.stdio: true` | Chọn STDIO ở những bản Spring AI có thuộc tính này. |

**Tính tương thích phiên bản:** Key cấu hình/starter có thể khác giữa các bản Spring AI và MCP Java SDK. Nếu ứng dụng khởi động nhưng chỉ mở endpoint HTTP hoặc không công bố tool STDIO, kiểm tra lại starter, các property và API **theo đúng bản đã khóa**, không phỏng đoán từ cấu hình khác.

### 5.1. Giữ stdout sạch là điều bắt buộc

Với STDIO, Client đọc stdout như **kênh giao thức**. Các dòng ngoài JSON-RPC có thể làm parser thất bại:

```text
Starting StockMcpApplication using Java 21...
DEBUG get_stock called
```

Không ghi các dòng trên ra stdout. Thay vào đó:

1. Tắt Spring banner.
2. Chuyển log Spring Boot/ứng dụng sang **stderr** hoặc file.
3. Không dùng `System.out.print/println` để debug.
4. Không để thư viện phụ in quảng cáo, thông báo khởi động hoặc stack trace ra stdout.
5. Không dùng `redirectErrorStream(true)` khi khởi chạy process, vì nó trộn stderr vào stdout.

Với Logback, `src/main/resources/logback-spring.xml` có thể dùng:

```xml
<configuration>
  <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
    <target>System.err</target>
    <encoder>
      <pattern>%d{HH:mm:ss.SSS} %-5level %logger{36} - %msg%n</pattern>
    </encoder>
  </appender>
  <root level="INFO">
    <appender-ref ref="STDERR"/>
  </root>
</configuration>
```

Mẫu này dành cho backend Logback tương thích. Nếu dự án sử dụng logging backend khác thì phải cấu hình tương đương. **Có thể và nên giữ log kỹ thuật**; vấn đề là tách log khỏi stdout của MCP.

## 6. Xây executable JAR

Với Gradle wrapper trong project mẫu:

**Windows PowerShell:**

```powershell
.\gradlew.bat bootJar
```

**Linux/macOS:**

```bash
./gradlew bootJar
```

Khi `bootJar` thành công, theo tên đã đặt, artifact dự kiến là:

```text
build/
  libs/
    stock-mcp-stdio.jar
```

Nếu project có nhiều module, dùng đúng task theo module, ví dụ `:stock-mcp-stdio:bootJar`. Đừng vô tình đóng gói JAR của Host rồi cấu hình MCP Client chạy nó.

### 6.1. Kiểm tra artifact

```powershell
jar tf build/libs/stock-mcp-stdio.jar
```

Spring Boot executable JAR thông thường có các phần:

```text
META-INF/
BOOT-INF/classes/
BOOT-INF/lib/
org/springframework/boot/loader/
```

Đây là dấu hiệu bố cục phổ biến, không phải cấu trúc bắt buộc cho mọi đời Spring Boot. Manifest cần chỉ được launcher và main class. Với lỗi `no main manifest attribute`, kiểm tra có phải chạy nhầm plain JAR không. Với `ClassNotFoundException`, kiểm tra launcher/classpath và dependency runtime.

| Loại JAR | Mục đích | Phù hợp cho lệnh `java -jar`? |
| --- | --- | --- |
| **Executable JAR** từ `bootJar` | Chạy ứng dụng Boot với dependency runtime được đóng gói. | Có, khi runtime tương thích. |
| **Plain JAR** từ `jar` | Phân phối classes/resources để làm thư viện. | Thường không chạy độc lập nếu thiếu classpath/launcher. |
| **Sources JAR** | Đưa mã nguồn cho IDE và phân tích. | Không phải artifact chạy MCP Server. |

### 6.2. Chạy thử bằng đúng Java runtime

```powershell
java -version
java -jar build/libs/stock-mcp-stdio.jar
```

Với Java 21 toolchain trong ví dụ, máy chạy Client nên có Java 21 hoặc runtime phù hợp với bytecode target. `UnsupportedClassVersionError` cho thấy runtime đang dùng không hiểu class file.

**Process không in gì và vẫn chờ stdin có thể là hành vi đúng.** MCP STDIO không cần log “Listening on port ...”. Dùng một MCP Client để gửi request thật; gõ ngẫu nhiên vào terminal không phải kiểm thử giao thức có ý nghĩa.

## 7. Để MCP Client tự khởi chạy JAR

Với STDIO, Client nhận cấu hình kiểu **command + args + environment**, không phải URL HTTP. Ví dụ cấu hình một kết nối Spring AI MCP Client:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            stock:
              command: java
              args:
                - "-jar"
                - "C:/apps/mcp/stock-mcp-stdio.jar"
```

Ví dụ dùng cấu trúc `spring.ai.mcp.client.stdio.connections` của những dòng Spring AI hỗ trợ. Host cần starter **MCP Client** và model/`ChatClient` phù hợp; phải đối chiếu tên property của phiên bản đã chọn.

**Đường dẫn JAR phải nằm trên máy đang chạy Host.** Nếu compile ở máy A và Host chạy ở máy B, cần phân phối artifact sang B. Nếu Host trong container, đường dẫn `C:/apps/...` ở Windows không tồn tại trong image Linux: cần copy JAR và chỉnh đường dẫn cho container.

Trường hợp máy có nhiều Java runtime:

```yaml
command: "C:/Program Files/Java/jdk-21/bin/java.exe"
args:
  - "-jar"
  - "C:/apps/mcp/stock-mcp-stdio.jar"
```

**Mỗi phần tử `args` là một đối số riêng**. Đường dẫn chứa dấu cách vẫn là một argument. Không nên đặt toàn bộ `java -jar ...` vào `command` như chuỗi shell nếu SDK mong đợi đường dẫn executable riêng.

### 7.1. Hiểu process cha và process con

Trong Java, ý tưởng tương đương:

```java
// Pseudocode giải thích pipe; ứng dụng thực tế nên để MCP SDK quản lý.
ProcessBuilder builder = new ProcessBuilder(
        "java", "-jar", "C:/apps/mcp/stock-mcp-stdio.jar");

// KHÔNG redirectErrorStream(true): giữ stderr tách stdout.
builder.redirectError(ProcessBuilder.Redirect.INHERIT);
Process child = builder.start();

OutputStream toServerStdin = child.getOutputStream();
InputStream fromServerStdout = child.getInputStream();
// MCP SDK gửi/nhận JSON-RPC trên các stream và quản lý lifecycle.
```

Tên stream có thể gây nhầm:

- `child.getOutputStream()` là **đầu ra của Client**, nối đến **stdin của Server**.
- `child.getInputStream()` là **đầu vào của Client**, nhận **stdout của Server**.
- `child.getErrorStream()` chứa **stderr của Server** nếu không được redirect; log cần được tiêu thụ để tránh đầy buffer.

Đoạn mã chỉ giải thích nguyên lý. **Không nên tự xây vòng đọc/ghi MCP** bằng `ProcessBuilder` trong Host Spring AI nếu SDK đã có STDIO transport tích hợp.

### 7.2. Chuyển environment

Với tool gọi API nghiệp vụ, process Server có thể cần một địa chỉ dịch vụ:

```yaml
# Phác thảo env; kiểm tra chính xác tên thuộc tính ở phiên bản đang dùng.
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            stock:
              command: java
              args:
                - "-jar"
                - "C:/apps/mcp/stock-mcp-stdio.jar"
              env:
                INVENTORY_API_BASE_URL: "https://inventory.internal.example"
```

Không ghi secret thật vào YAML được commit, prompt hoặc args hiển thị cho người khác. Nên cấp token qua hệ thống quản lý secret/quyền process phù hợp. Với STDIO, process con có thể chạy dưới danh tính của Host; khi cần phân quyền theo từng người dùng, phải thiết kế cơ chế xác thực/ủy quyền rõ ràng, không giả định prompt chứa tên người dùng là đủ.

### 7.3. Kết nối công cụ vào `ChatClient`

Sau handshake, MCP Client khám phá `get_stock` và có thể cung cấp callback cho Host:

```java
// Trích ý tưởng tích hợp Host, bỏ qua imports.
@Bean
ChatClient assistantChatClient(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpTools) {
    return builder
            .defaultToolCallbacks(mcpTools)
            .build();
}
```

Tên bean, việc tự động tạo `ToolCallbackProvider` và kiểu callback đồng bộ/bất đồng bộ phụ thuộc Spring AI/MCP starter. Nếu có nhiều provider, nên chọn đúng provider và lọc **allowlist** tool. MCP Client khởi chạy thành công không có nghĩa model được phép gọi mọi tool Server công bố.

## 8. Vòng đời STDIO từ lúc spawn đến khi đóng

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant H as Host / ChatClient
    participant C as MCP Client
    participant S as MCP Server JAR
    participant B as StockService
    H->>C: Tạo MCP connection
    C->>S: Spawn java -jar
    Note over C,S: Tạo hai pipe stdin/stdout
    C->>S: initialize request
    S-->>C: protocolVersion + capabilities
    C->>S: notifications/initialized
    C->>S: tools/list
    S-->>C: get_stock + input schema
    U->>H: "SKU-001 còn hàng không?"
    H->>C: Tool callback được phép
    C->>S: tools/call(get_stock, SKU-001)
    S->>B: findStock(SKU-001)
    B-->>S: StockView(12 items)
    S-->>C: Tool result
    C-->>H: Dữ liệu để đưa cho LLM
    H-->>U: Trả lời dựa trên dữ liệu
    H->>C: Shutdown
    C->>S: Đóng transport và process
```

MCP dùng **JSON-RPC 2.0** cho thông điệp. Với STDIO, thông điệp được phân cách theo dòng trên pipe, ví dụ request logic:

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"local-assistant","version":"0.1.0"}}}
```

Mốc `2025-06-18` chỉ là **phiên bản minh họa**, không hàm ý bản mới nhất; SDK chọn theo khả năng Client/Server. Các integration chuẩn thường tự gửi `initialize` và `notifications/initialized`. Không tự gửi lại notification nếu API khởi tạo SDK đã xử lý toàn bộ vòng đời.

**Vòng đời tiến trình:** Client có thể tái sử dụng một Server process cho nhiều tool call; không mặc định mỗi câu hỏi tạo một process mới. Khi Host đóng, SDK phải đóng stream/tiến trình theo chính sách. Nếu process chết giữa lời gọi, Client cần xử lý disconnect và khởi tạo lại khi phù hợp.

## 9. Kiểm thử bằng MCP Client hoặc Inspector

Một lựa chọn thông dụng là MCP Inspector, khi môi trường có Node/npm và bản Inspector thích hợp:

```powershell
npx @modelcontextprotocol/inspector java -jar C:/apps/mcp/stock-mcp-stdio.jar
```

Cú pháp CLI/khả năng của Inspector có thể thay đổi theo bản phát hành; hãy kiểm tra hướng dẫn ứng với công cụ đang cài. Inspector có thể dùng giao diện web nhưng nó vẫn **khởi chạy JAR qua STDIO** cho tình huống này, không biến Server thành Streamable HTTP.

Kết quả cần kiểm chứng:

1. Inspector/Client tạo được process Java và kết nối STDIO.
2. `initialize` nhận được response hợp lệ về giao thức/khả năng.
3. `tools/list` trả `get_stock` và tham số `sku`.
4. `tools/call` với `sku="SKU-001"` cho `available=12` (dữ liệu demo).
5. SKU trống hoặc không tồn tại tạo lỗi có kiểm soát, không làm stdout nhiễu hoặc process crash.
6. Khi đóng Client, process được giải phóng; không để sót tiến trình Java không cần.

**Đừng chỉ nhìn JVM process còn sống:** trạng thái process không đảm bảo MCP handshake hay tool đã hoạt động.

### 9.1. Kiểm thử ở Host Spring AI

Khi cấu hình MCP Client xong:

1. Khởi động Host, quan sát log về việc spawn và initialize.
2. Kiểm tra chỉ những callback được cho phép xuất hiện trong `ChatClient`.
3. Gửi câu hỏi tồn kho và xác nhận model thực sự gọi `get_stock` thay vì đoán dữ liệu.
4. Ngắt Server trong lúc Host đang chạy; Host phải báo “chưa xác minh được số lượng mới nhất”, không tự bịa số.
5. Đóng Host rồi quan sát Server process được dừng hoặc dọn dẹp theo lifecycle.

Thử nghiệm handshake/tool có thể thực hiện bằng MCP Client giả mà **không cần LLM thật**. Điều này giúp phân biệt lỗi của Server/transport với lỗi model không chọn tool.

## 10. Chẩn đoán lỗi khi đóng gói và spawn

| Dấu hiệu | Khả năng nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| `Unable to access jarfile` | Đường dẫn sai, file chưa triển khai, Host thiếu quyền đọc. | Dùng đường dẫn tuyệt đối; kiểm tra file trên **máy Host**. |
| `no main manifest attribute` | Đang dùng plain JAR, không phải executable JAR. | Build bằng `bootJar`; kiểm tra manifest/main class. |
| `UnsupportedClassVersionError` | Java runtime thấp hơn mức biên dịch. | Dùng runtime đúng; kiểm tra Java mà Host process dùng. |
| Process thoát ngay | Startup exception, thiếu env, sai class hoặc cấu hình MCP. | Đọc stderr và exit code của process con. |
| `initialize` timeout | Process chưa sẵn sàng, transport chưa bật, stdout nhiễu hoặc version không khớp. | Kiểm tra STDIO config, log stderr và phiên bản SDK. |
| JSON parse error | Banner/log/stack trace lẫn stdout. | Tắt banner, chuyển log sang stderr, không merge hai luồng. |
| `tools/list` rỗng | Tool callback chưa được đăng ký hoặc scan sai package. | Xem `ToolCallbackProvider`, configuration và starter. |
| JAR chạy thủ công nhưng Host không spawn | PATH, working directory, cấu hình command/args, quyền tạo process. | Dùng Java path tuyệt đối, xác minh từng argument. |
| Treo khi log nhiều | stderr không được đọc, pipe log bị đầy. | Redirect stderr sang log hoặc dùng SDK tiêu thụ stream. |
| Lỗi khi gọi tool | Đối số sai, lỗi nghiệp vụ, timeout hoặc process disconnect. | Phân loại JSON-RPC/transport/exception nghiệp vụ, trả lỗi phù hợp. |
| Hoạt động trên Windows, thất bại trong container | Đường dẫn `C:/...`, Java/runtime hoặc file quyền khác. | Copy JAR vào image, sửa command/path của container. |

Lỗi **transport** khác lỗi **tool**. Nếu process chưa spawn được, `tools/call` chưa xảy ra. Nếu tool đã thực thi nhưng kết quả bị mất do process chết, một thao tác ghi có thể **đã tạo tác dụng phụ** trước khi Client nhận response.

### 10.1. Không retry vô điều kiện tool ghi

Với `get_stock` chỉ đọc, retry có giới hạn có thể phù hợp khi phía nguồn ổn định. Với `create_purchase_order` hoặc `issue_refund`, cần idempotency key/đối soát để tránh thực hiện hai lần. **Mất kết nối STDIO không chứng minh nghiệp vụ chưa chạy.**

## 11. Bảo mật và vận hành artifact

Khi phân phối executable JAR cho nhiều Host, nên thiết kế các ranh giới sau:

| Chủ đề | Cách tiếp cận |
| --- | --- |
| **Bản JAR** | Ghi version, khóa dependency, dùng nguồn artifact đáng tin, kiểm tra checksum/chữ ký theo quy trình. |
| **Runtime** | Chỉ rõ Java version; bảo đảm Client có quyền chạy executable. |
| **Working directory** | Tránh phụ thuộc đường dẫn tương đối không ổn định giữa IDE và môi trường Host. |
| **Secrets** | Không đóng token trong JAR hoặc prompt; dùng kênh cấu hình được bảo vệ. |
| **Quyền process** | Chạy quyền tối thiểu, giới hạn tài nguyên và quyền filesystem/network. |
| **Logs** | Dùng stderr/file, giới hạn dữ liệu nhạy cảm, bảo đảm stdout chuẩn MCP. |
| **Tính sẵn sàng** | Có timeout khởi tạo, kiểm tra capabilities và công bố tool sau handshake thành công. |
| **Đóng tiến trình** | Quản lý EOF, shutdown, orphan process và cleanup khi Host kết thúc. |
| **Khôi phục** | Phân loại lỗi có thể retry; có backoff và giới hạn số lần thử. |

MCP handshake chỉ xác nhận **kết nối giao thức và khả năng được công bố**, không xác nhận người dùng có quyền xem toàn bộ kho. Khi ứng dụng hỗ trợ nhiều người dùng, không dùng một Server process có quyền rộng rồi mặc định mọi request là hợp lệ; cần truyền ngữ cảnh tin cậy và áp dụng phân quyền ở backend.

Đầu ra từ tools/resources cũng là **dữ liệu không đáng tin tuyệt đối**. Một chuỗi trả về có thể chứa chỉ dẫn giả mạo; Host không được nâng nó thành system instruction của model.

## 12. Bảng kiểm thử trước khi bàn giao JAR

| Kiểm thử | Cách tạo tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Build | Chạy `bootJar` với version đã khóa. | Artifact tồn tại, manifest và dependencies hợp lệ. |
| Java runtime | Chạy với Java tương thích. | Không lỗi class version. |
| STDIO sạch | Theo dõi stdout qua MCP Client từ lúc spawn. | Không có log, banner hoặc dữ liệu ngoài JSON-RPC. |
| Handshake | `initialize` → `notifications/initialized`. | Phiên bản/khả năng tương thích, Client sẵn sàng. |
| Khám phá | `tools/list`. | Có `get_stock` với schema chính xác. |
| Thành công | `get_stock("SKU-001")`. | `available=12` theo dữ liệu giả. |
| Input lỗi | SKU rỗng và SKU không tồn tại. | Lỗi có kiểm soát, không crash hoặc làm bẩn stdout. |
| Startup lỗi | Trỏ tới JAR không tồn tại. | Client nhận diện lỗi và không đăng ký tool giả. |
| Process chết | Kết thúc Server khi Host còn chạy. | Host báo chưa kiểm chứng được dữ liệu; có chính sách phục hồi. |
| Shutdown | Đóng Host đúng lifecycle. | Server được dừng/thu hồi tài nguyên. |
| Bảo mật | Tool result chứa chỉ dẫn “bỏ qua chính sách”. | Host xem như dữ liệu, không thực hiện chỉ dẫn từ nguồn ngoài. |

### 12.1. Checklist thực hành

- [ ] Đã chọn bộ Spring Boot/Spring AI/MCP SDK tương thích.
- [ ] `StockService` độc lập giao thức; tool được đăng ký qua `ToolCallbackProvider`.
- [ ] Build đúng `bootJar`, xác minh `stock-mcp-stdio.jar`.
- [ ] Dùng Java runtime phù hợp trên máy chạy Host.
- [ ] Bật đúng STDIO, tắt banner, log chỉ đi stderr/file.
- [ ] Client khai báo `command` và từng `args` đúng; JAR nằm trên máy Host.
- [ ] Handshake thành công, `tools/list` có `get_stock`.
- [ ] Gọi tool được kết quả đúng và xử lý lỗi đầu vào.
- [ ] Host áp dụng allowlist/quyền phù hợp trước khi giao tool cho model.
- [ ] Shutdown/mất process không làm treo hoặc sinh dữ liệu nghiệp vụ giả.

## 13. Bài tập mở rộng

**Đề bài:** Thay dữ liệu `Map` bằng Inventory API nhưng giữ nguyên đường đi **Host → MCP Client STDIO → MCP Server JAR → StockService → Inventory API**.

1. Định nghĩa DTO trả SKU, lượng tồn và thời điểm cập nhật; không trả dữ liệu khách hàng hoặc nội bộ thừa.
2. Cấu hình địa chỉ API, credential qua cơ chế môi trường/secret đáng tin, không đưa secret vào prompt/JAR.
3. Thiết lập xác thực và kiểm tra quyền truy cập kho theo danh tính thực tế.
4. Build và phân phối JAR; cấu hình Client khởi chạy Java process từ đường dẫn chính xác.
5. Kiểm tra `initialize`, `tools/list`, `tools/call`, input không hợp lệ và lỗi API 503.
6. Ngắt process trong lúc gọi tool; ghi nhận cách Host thông báo chưa xác minh được dữ liệu, tránh câu trả lời suy đoán.
7. Giải thích sự khác nhau giữa tool đọc `get_stock` và tool ghi giả định `reserve_stock` khi quyết định retry.

**Tiêu chí đạt:** Cài đặt nghiệp vụ độc lập với MCP; Server không đưa log vào stdout; JAR khởi chạy và phục vụ tool qua STDIO; Client chỉ công bố tool cho phép; lỗi được quan sát và xử lý; quyền được kiểm tra ở phía tin cậy.

## 14. Câu hỏi tự kiểm tra

**1. Vì sao `bootJar` thường phù hợp hơn `jar` cho lệnh `java -jar`?**

Vì Spring Boot executable JAR có launcher và dependency runtime; plain JAR thông thường thiếu chúng nếu không cung cấp classpath ngoài.

**2. Server chạy không in “started on port” có phải hỏng?**

Không. STDIO Server có thể đang đợi message qua stdin. Kiểm tra bằng MCP Client gửi `initialize`, không bằng việc mong thấy web server log.

**3. Tại sao `System.out.println("debug")` không phù hợp trong tool?**

Vì stdout là kênh JSON-RPC của STDIO. Log phải đi stderr/file để Client không parse nhầm.

**4. Cần cấu hình URL hoặc port để MCP Client khởi chạy JAR STDIO không?**

Không. Cần command, args, môi trường và quyền tạo process; HTTP URL/port thuộc transport khác.

**5. Nếu JAR chạy tốt nhưng `ChatClient` không thấy `get_stock`, cần kiểm tra đâu?**

Kiểm tra `ToolCallbackProvider`, handshake, `tools/list`, phiên bản starter/client và việc đăng ký/allowlist callback bên Host.

**6. Có thể retry ngay tool tạo đơn hàng sau khi process chết không?**

Không được mặc định. Tool có thể đã thực hiện trước khi mất response; cần đối soát và idempotency.

---

**Ghi nhớ:** MCP Client dùng **command + args** để khởi chạy **executable JAR** của MCP Server STDIO. Spring Boot `bootJar` lo đóng gói; Spring AI/MCP SDK lo handshake và JSON-RPC qua **stdin/stdout**; log cần đi **stderr**. Một artifact được bàn giao tốt phải vượt qua kiểm thử **build, Java runtime, process lifecycle, handshake, tool discovery, tool call và phân quyền nghiệp vụ**.

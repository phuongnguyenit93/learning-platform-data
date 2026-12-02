# Khởi tạo MCP Server tối thiểu bằng Spring Boot starter

## Mục tiêu bài học

Trong chương **Xây dựng MCP Server đầu tiên qua STDIO** của module **SPRING_AI_MCP**, chúng ta sẽ tạo một ứng dụng Spring Boot đóng vai trò **Model Context Protocol (MCP) Server**. Server công bố một công cụ đơn giản, chạy như tiến trình cục bộ, nhận yêu cầu MCP từ `stdin` và trả thông điệp qua `stdout`. Một MCP Client có thể khởi chạy chương trình này, khám phá công cụ và gọi công cụ từ ứng dụng AI, chẳng hạn khi tích hợp với `ChatClient` của Spring AI.

Sau bài học, bạn có thể:

- Xác định vai trò của **Spring Boot starter**, **MCP Server**, **tool callback** và **STDIO transport**.
- Tạo cấu trúc dự án Spring Boot với dependency MCP Server phù hợp.
- Khai báo một phương thức nghiệp vụ thành MCP tool bằng annotation `@Tool` và đăng ký qua `MethodToolCallbackProvider`.
- Thiết lập ứng dụng chạy **không có HTTP server**, tắt banner và giữ `stdout` sạch cho JSON-RPC.
- Đóng gói ứng dụng thành executable JAR và cấu hình một MCP Client chạy JAR này như tiến trình con.
- Phân biệt lỗi khởi tạo, lỗi giao thức, lỗi schema và lỗi nghiệp vụ khi kiểm thử.
- Xác định những giới hạn bảo mật cơ bản trước khi nối công cụ với hệ thống thật.

**Kết quả mong đợi:** một MCP Server nhỏ tên `hello-mcp-server` công bố tool `say_hello`. Khi client gọi tool với `{"name":"Lan"}`, server trả lời bằng lời chào. Chúng ta chọn nghiệp vụ không có dữ liệu nhạy cảm để tập trung học cách dựng server; khi đưa vào ứng dụng thực tế, vẫn cần kiểm soát quyền, tài nguyên và dữ liệu.

## 1. MCP Server tối thiểu gồm những gì?

MCP cung cấp một hợp đồng giao tiếp chung để ứng dụng AI truy cập **tools**, **resources** và **prompts**. Ở ví dụ đầu tiên, chỉ cần công bố **một tool**. Một MCP Server đầy đủ không bắt buộc phải có cả ba loại khả năng ngay từ đầu.

Có thể nhìn kiến trúc như sau:

```mermaid
flowchart LR
    U["Người dùng"] --> H["Ứng dụng AI / ChatClient"]
    H --> C["MCP Client<br/>quản lý kết nối STDIO"]
    C -->|"stdin: initialize, tools/list, tools/call"| S["Spring Boot MCP Server<br/>tiến trình con"]
    S -->|"stdout: JSON-RPC response"| C
    S --> T["ToolCallbackProvider"]
    T --> F["Tool say_hello"]
    S -. "stderr: nhật ký vận hành" .-> L["Log / chẩn đoán"]
```

**Bốn phần cần phân biệt:**

| Thành phần | Vai trò trong bài | Lưu ý |
| --- | --- | --- |
| **Spring Boot application** | Khởi tạo ApplicationContext, quản lý bean, cấu hình và vòng đời ứng dụng. | Chạy dưới dạng tiến trình riêng; không cần giao diện web. |
| **Spring AI MCP Server starter** | Tự cấu hình MCP Server và transport theo thuộc tính của ứng dụng. | Phải chọn artifact và phiên bản tương thích với Spring Boot và Spring AI. |
| **Tool callback** | Biến một phương thức Java thành tool có tên, mô tả và schema để MCP Server công bố. | Mô tả tool giúp mô hình chọn đúng chức năng nhưng không cấp quyền. |
| **STDIO transport** | Nhận thông điệp MCP qua standard input, ghi phản hồi qua standard output. | `stdout` chỉ chứa thông điệp giao thức; log chuyển sang `stderr`. |

Trong mô hình này, **MCP Client thường là bên khởi chạy tiến trình MCP Server** và giữ các pipe để giao tiếp. Việc gọi tool không có nghĩa mỗi lần sẽ tạo tiến trình mới: một kết nối có thể tái sử dụng cùng tiến trình cho nhiều request.

Một ứng dụng Spring AI sử dụng `ChatClient` có thể nằm ở tiến trình host, còn server tool chạy riêng. LLM đề xuất gọi tool, nhưng **host quyết định cung cấp tool nào và server quyết định có thực thi lời gọi hay không**.

## 2. Chuẩn bị môi trường và dependency

### Điều kiện ban đầu

Bạn cần có JDK phù hợp phiên bản Spring Boot/Spring AI được chọn (các dòng Spring AI hiện đại sử dụng Java 17 trở lên), Maven hoặc Maven Wrapper và một IDE để viết Java. Máy chạy MCP Client cũng cần tìm được executable Java và file JAR server.

Để tránh cấu hình không tương thích, hãy chọn **một cặp phiên bản Spring Boot và Spring AI được tài liệu phát hành của dự án xác nhận hỗ trợ**. Ví dụ `spring-ai.version` trong `pom.xml` phải tương ứng với starter thực tế có trong repository. Phiên bản Maven của thư viện **khác** với chuỗi `protocolVersion` được thương lượng trong MCP.

### Tổ chức dự án tối thiểu

```text
hello-mcp-server/
├── pom.xml
└── src/
    └── main/
        ├── java/com/example/hellomcp/
        │   ├── HelloMcpServerApplication.java
        │   ├── GreetingTools.java
        │   └── ToolConfiguration.java
        └── resources/
            ├── application.yml
            └── logback-spring.xml
```

Với Spring Boot, phần mã cần ít lớp vì starter đảm nhận việc thiết lập MCP Server. Chúng ta không cần tự viết vòng lặp đọc từng dòng `stdin`, tự serialize JSON-RPC hay tạo `@RestController`.

### Maven: thêm Spring AI MCP Server starter

Một dự án Spring Boot sử dụng Maven có thể khai báo các phần chính sau (đặt trong `pom.xml`):

```xml
<properties>
    <java.version>17</java.version>
    <spring-ai.version>REPLACE_WITH_COMPATIBLE_SPRING_AI_VERSION</spring-ai.version>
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
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-mcp-server</artifactId>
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
```

Đây là **phần trích của POM**, không phải file POM hoàn chỉnh. Hãy tạo dự án Spring Boot có `spring-boot-starter-parent` hoặc quản lý phiên bản Boot tương ứng, rồi thêm các phần trên. Thay `REPLACE_WITH_COMPATIBLE_SPRING_AI_VERSION` bằng phiên bản thực tế trước khi build.

Với dòng Spring AI có artifact `spring-ai-starter-mcp-server`, starter này phù hợp cho server chạy STDIO. Ở các dòng thư viện khác, tên starter và thuộc tính có thể được điều chỉnh; khi đó cần đối chiếu với tài liệu của **phiên bản đang dùng**, tránh trộn ví dụ giữa các release.

**Không cần thêm `spring-boot-starter-web`** cho một server thuần STDIO. Nếu bạn thêm web starter theo nhu cầu khác, vẫn phải vô hiệu hóa web application khi tiến trình này chỉ dùng STDIO.

## 3. Tạo ứng dụng Spring Boot

Tạo lớp main tại `src/main/java/com/example/hellomcp/HelloMcpServerApplication.java`:

```java
package com.example.hellomcp;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class HelloMcpServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(HelloMcpServerApplication.class, args);
    }
}
```

`@SpringBootApplication` kích hoạt cơ chế quét component và auto-configuration của Spring Boot. Khi starter MCP Server có mặt cùng cấu hình phù hợp, ứng dụng sẽ có các bean cần thiết để phục vụ MCP qua STDIO.

Không phải tạo `ServerSocket`, đăng ký HTTP route hoặc viết code nhận JSON-RPC thủ công. Nếu ứng dụng khởi tạo được nhưng MCP Client không thấy tool, vấn đề thường nằm ở **đăng ký tool callback**, **tên/config starter** hoặc **cơ chế kết nối**, không phải thiếu REST endpoint.

## 4. Viết tool nghiệp vụ đầu tiên

Một tool MCP mô tả **hành động mà ứng dụng được phép yêu cầu server thực hiện**. Ở bước đầu, chọn hàm thuần để dễ xác minh kết quả. Tạo `GreetingTools.java`:

```java
package com.example.hellomcp;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Service;

@Service
public class GreetingTools {

    @Tool(
        name = "say_hello",
        description = "Tạo lời chào tiếng Việt cho một người theo tên được cung cấp"
    )
    public String sayHello(
            @ToolParam(description = "Tên người cần chào") String name) {

        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Tên không được để trống");
        }

        String normalized = name.strip();

        if (normalized.length() > 80) {
            throw new IllegalArgumentException("Tên quá dài");
        }

        return "Xin chào, " + normalized + "!";
    }
}
```

Ba chi tiết đáng chú ý:

1. **`@Tool`** công bố tên và mô tả cho công cụ. Với MCP Client, tên `say_hello` là định danh dùng trong `tools/call`. Khi đổi tên này, những client đang gọi tên cũ có thể bị lỗi.
2. **`@ToolParam`** mô tả tham số `name`, giúp tạo schema đầu vào để phía client/mô hình hiểu cách gọi. Mô tả không thay thế kiểm tra giá trị ở method.
3. **Kiểm tra đầu vào** vẫn nằm trong code nghiệp vụ. Tham số từ mô hình hoặc client có thể thiếu, sai định dạng hay vượt giới hạn.

Tool này không gọi cơ sở dữ liệu và không có tác động bên ngoài. Nếu sau này thay bằng `deleteCustomer` hoặc `refundOrder`, server phải bổ sung phân quyền và quy tắc chống gọi lặp phù hợp; không được coi lời gọi do LLM đề xuất là bằng chứng quyền hợp lệ.

### Tool sẽ được MCP Client nhìn thấy như thế nào?

Khi được đăng ký đúng, `say_hello` được công bố qua danh sách tools. Một hình dạng schema đầu vào **minh họa** có thể là:

```json
{
  "name": "say_hello",
  "description": "Tạo lời chào tiếng Việt cho một người theo tên được cung cấp",
  "inputSchema": {
    "type": "object",
    "properties": {
      "name": {
        "type": "string",
        "description": "Tên người cần chào"
      }
    },
    "required": ["name"]
  }
}
```

Schema thực tế do Spring AI/MCP SDK sinh ra theo kiểu Java, annotation và phiên bản thư viện. Khi triển khai, nên **kiểm tra trực tiếp kết quả `tools/list`** thay vì giả định sơ đồ JSON trên luôn trùng khớp đến từng trường.

## 5. Đăng ký tool với MCP Server

Chỉ khai báo `@Service` và `@Tool` chưa chắc đã đủ để starter công bố tool, nếu chưa có callback provider tương ứng. Tạo `ToolConfiguration.java`:

```java
package com.example.hellomcp;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ToolConfiguration {

    @Bean
    ToolCallbackProvider greetingToolCallbackProvider(GreetingTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

`MethodToolCallbackProvider` tạo các tool callbacks dựa trên method đã gắn `@Tool`. Spring AI MCP Server starter có thể lấy các provider được đăng ký trong Spring context để công bố chúng theo giao thức MCP.

Luồng đăng ký:

```mermaid
flowchart TD
    A["GreetingTools bean"] --> B["@Tool sayHello(name)"]
    B --> C["MethodToolCallbackProvider"]
    C --> D["Spring AI MCP Server starter"]
    D --> E["MCP tools/list: say_hello + schema"]
    E --> F["MCP Client khám phá tool"]
    F --> G["tools/call: say_hello"]
    G --> B
```

**Dấu hiệu thành công** là MCP Client đọc được danh sách có `say_hello` và gọi được tool. Việc ứng dụng Spring Boot báo “Started” chỉ xác nhận quá trình bootstrap của Spring, chưa khẳng định schema tool đã được đăng ký đúng.

Về sau có thể thêm resource, prompt hoặc nhiều tool callback khác. Với bài đầu tiên, chỉ giữ một tool để quan sát rõ tác dụng của cấu hình.

## 6. Bật transport STDIO, không mở web server

Tạo `src/main/resources/application.yml`:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        name: hello-mcp-server
        version: 1.0.0
        stdio: true
```

Các thuộc tính trên biểu thị:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `spring.main.web-application-type: none` | Khởi tạo Spring Boot dưới dạng ứng dụng không có web server. |
| `spring.main.banner-mode: "off"` | Không in banner khi khởi động; cần thiết để bảo vệ stdout. |
| `spring.ai.mcp.server.name` | Tên server được công bố trong thông tin khởi tạo MCP. |
| `spring.ai.mcp.server.version` | Phiên bản phần mềm server hiển thị cho client; không phải `protocolVersion` của MCP. |
| `spring.ai.mcp.server.stdio: true` | Chọn MCP Server transport STDIO ở dòng starter hỗ trợ thuộc tính này. |

Ở các bản Spring AI khác nhau, có thể có thêm thuộc tính như chế độ server đồng bộ/bất đồng bộ và lựa chọn capabilities. Trước khi đưa vào production, cần xác nhận tên property và giá trị mặc định theo **release thực tế**. Trong cấu hình tối thiểu này, không khai báo endpoint HTTP vì client sẽ giao tiếp trực tiếp qua pipe của tiến trình.

### Vì sao banner tắt vẫn chưa đủ?

Transport STDIO yêu cầu:

- `stdin`: MCP Server **đọc** thông điệp JSON-RPC gửi từ client.
- `stdout`: MCP Server **chỉ ghi** thông điệp JSON-RPC mà client có thể parse.
- `stderr`: kênh thích hợp cho log và thông tin chẩn đoán.

Log khởi động Spring Boot thường được ghi vào console. Nếu logger vẫn ghi sang `stdout`, dòng log có thể xen giữa các thông điệp JSON-RPC và làm hỏng phiên, dù banner đã tắt.

Vì vậy, với Logback, có thể thêm `src/main/resources/logback-spring.xml` để chuyển toàn bộ console logging về stderr:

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

Ví dụ này áp dụng khi ứng dụng đang dùng Logback. Nếu dùng một logging backend khác, phải cấu hình tương đương. Tránh `System.out.println(...)` trong code server, listener khởi động, thư viện hoặc script launcher. Việc chuyển log sang stderr không có nghĩa có thể ghi secret thoải mái: **vẫn phải che token, credential và dữ liệu nhạy cảm trong nhật ký**.

Đối với bài lab, bạn cũng có thể giảm log để dễ quan sát, nhưng không nên để việc tắt log che mất lỗi khởi tạo hoặc lỗi quyền.

## 7. Build JAR và để MCP Client khởi chạy

Sau khi thay đúng các phiên bản Maven, dùng lệnh build thông thường của dự án:

```bash
./mvnw package
```

Trên Windows, dự án Maven Wrapper thường có `mvnw.cmd` để gọi tương ứng. Tên JAR đầu ra phụ thuộc `artifactId` và `version` của POM, chẳng hạn `target/hello-mcp-server-0.0.1-SNAPSHOT.jar`.

Server STDIO được chạy theo dạng:

```text
java -jar /absolute/path/to/hello-mcp-server-0.0.1-SNAPSHOT.jar
```

Nếu tự chạy lệnh trên từ terminal, chương trình có thể **đứng chờ dữ liệu `stdin`**. Điều này có thể là bình thường: nó đang chờ MCP Client gửi thông điệp hợp lệ, chứ không phải đang chờ người dùng gõ một câu lệnh shell.

**Không cần chạy server ở một terminal rồi mở client ở terminal khác** nếu bạn sử dụng đúng transport STDIO kiểu spawn: MCP Client sẽ tự tạo tiến trình con bằng command và args mà bạn cấu hình. Nếu bạn chạy JAR thủ công trước, client mới sẽ không tự nối vào stdin/stdout của tiến trình đang chạy ấy.

### Cấu hình MCP Client minh họa

Một ứng dụng Spring AI MCP Client hỗ trợ STDIO có thể khai báo kết nối tới JAR server như sau:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            hello:
              command: java
              args:
                - "-jar"
                - "/absolute/path/to/hello-mcp-server-0.0.1-SNAPSHOT.jar"
```

Đây là **cấu hình phía client**, đặt trong một ứng dụng client khác; không thêm nó vào server rồi mong server tự kết nối tới chính nó. Cần có Spring AI MCP Client starter phù hợp ở host. Khi client được khởi tạo, transport sẽ gọi chương trình Java và nối các luồng chuẩn để giao tiếp.

Trên Windows, hãy dùng đường dẫn tuyệt đối phù hợp, chẳng hạn `C:/work/hello-mcp-server/target/hello-mcp-server-0.0.1-SNAPSHOT.jar`. Đảm bảo máy chạy client có Java trên PATH, JAR có thể truy cập và working directory không làm hỏng việc tìm file cấu hình/tài nguyên.

### Có thể dùng MCP Inspector không?

Có thể dùng một **MCP client kiểm thử**, chẳng hạn MCP Inspector phù hợp với giao thức của server, để quan sát `initialize`, `tools/list` và `tools/call`. Cần chọn chế độ STDIO và nhập:

- **Command**: chương trình Java.
- **Arguments**: `-jar`, tiếp theo đường dẫn tuyệt đối tới JAR.
- **Environment**: chỉ các biến thật sự cần thiết; bài ví dụ không yêu cầu secret.

Cách kiểm thử qua client có ích hơn việc gõ JSON thủ công vào terminal vì công cụ kiểm thử sẽ quản lý vòng đời và những thông điệp MCP phải có khi khởi tạo phiên.

## 8. Một lượt giao tiếp MCP thực tế trông thế nào?

Giả sử client đã khởi chạy JAR. Luồng thông thường:

```mermaid
sequenceDiagram
    participant C as MCP Client / Host
    participant P as Spring Boot MCP Server
    participant T as Tool say_hello
    C->>P: stdin: initialize
    P-->>C: stdout: version và capabilities
    C->>P: stdin: notifications/initialized
    C->>P: stdin: tools/list
    P-->>C: stdout: say_hello và inputSchema
    C->>P: stdin: tools/call(name=say_hello, name=Lan)
    P->>T: sayHello("Lan")
    T-->>P: "Xin chào, Lan!"
    P-->>C: stdout: kết quả tool
```

Các thông điệp trong một phiên MCP tuân theo JSON-RPC và hợp đồng phiên bản đã thương lượng. Ví dụ sau chỉ minh họa **lời gọi sau khi phiên đã được khởi tạo**:

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"say_hello","arguments":{"name":"Lan"}}}
```

Một dạng phản hồi tool minh họa:

```json
{"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"Xin chào, Lan!"}],"isError":false}}
```

Khi chạy thật, nội dung `content`, dạng biểu diễn kết quả và metadata có thể khác tùy MCP SDK và cách convert Java result. Điều quan trọng là client nhận được **kết quả cho đúng `id` của request**, đọc được nội dung tool và server không in dòng nào ngoài thông điệp giao thức vào stdout.

### Framing của STDIO

MCP STDIO sử dụng JSON-RPC messages phân tách bằng newline: **mỗi message là một dòng JSON riêng**. Nếu nội dung chuỗi có xuống dòng, nó phải được escape trong JSON, ví dụ `"line1\nline2"`. In một JSON nhiều dòng với indent trực tiếp lên stdout có thể làm parser STDIO hiểu sai ranh giới message.

Một dòng như:

```text
INFO Starting HelloMcpServerApplication
```

trên **stdout** là sai vì nó không phải JSON-RPC. Cùng nội dung log trên **stderr** không được xem như thông điệp MCP; client có thể thu hoặc hiển thị log đó riêng.

## 9. Từ MCP Server sang ChatClient trong ứng dụng AI

MCP Server không tự gọi LLM và cũng không bắt buộc dùng `ChatClient`. Nó **công bố khả năng**. Một ứng dụng host dùng Spring AI `ChatClient` có thể kết nối tới server qua MCP Client, lấy tool callbacks rồi đưa các tool được duyệt cho mô hình sử dụng.

Sơ đồ trách nhiệm:

```text
User → Host/ChatClient → LLM đề xuất gọi tool
                     → MCP Client → STDIO → MCP Server
                                                → GreetingTools.sayHello
                     ← kết quả tool ← stdout ←
       Host/ChatClient → LLM tạo câu trả lời → User
```

Ở host, đoạn code minh họa điểm tích hợp:

```java
// Biến approvedTools do host tạo từ các MCP callbacks đã được phép dùng.
ChatClient chatClient = chatClientBuilder
        .defaultToolCallbacks(approvedTools)
        .build();

String response = chatClient.prompt()
        .user("Hãy chào Lan bằng công cụ có sẵn")
        .call()
        .content();
```

Đây là **ví dụ về luồng tích hợp**, không phải mã hoàn chỉnh để dựng MCP Client. Cách tạo `approvedTools` phụ thuộc Spring AI MCP Client starter và chính sách ứng dụng. Khi có nhiều tools, host nên chọn danh sách phù hợp người dùng và ngữ cảnh thay vì cấp tất cả tool nhạy cảm mà server quảng bá.

**Phân biệt rõ:** server “đã đăng ký tool” không đồng nghĩa mô hình “chắc chắn sẽ gọi tool”. Mô hình có thể trả lời trực tiếp hoặc lựa chọn một công cụ khác; muốn kiểm tra phía server, hãy dùng MCP Inspector hoặc lời gọi `tools/call` trực tiếp qua MCP Client.

## 10. Kiểm thử tối thiểu trước khi xem server hoàn thành

Đừng chỉ kiểm tra ứng dụng “không báo lỗi khi start”. Bài lab nên chứng minh đủ ba lớp: **tiến trình**, **hợp đồng MCP** và **nghiệp vụ**.

| Ca kiểm thử | Hành động | Kết quả mong đợi |
| --- | --- | --- |
| Khởi chạy tiến trình | Client spawn JAR bằng command và args đúng. | Tiến trình sống, không thoát ngay, stderr phản ánh trạng thái khởi tạo. |
| Khởi tạo MCP | Client gửi `initialize` theo SDK. | Hai phía thống nhất phiên bản/capabilities có thể hỗ trợ. |
| Khám phá tool | Client gọi `tools/list`. | Có `say_hello` với mô tả và schema chứa `name`. |
| Gọi hợp lệ | `tools/call` với `name=Lan`. | Trả lời `Xin chào, Lan!`. |
| Dữ liệu rỗng | `name` rỗng hoặc chỉ có khoảng trắng. | Lỗi đầu vào được xử lý an toàn, không crash toàn server. |
| Dữ liệu quá dài | `name` dài hơn 80 ký tự sau khi chuẩn hóa. | Tool từ chối theo validation. |
| Tool không tồn tại | Gọi tên `tool_unknown`. | Phản hồi lỗi giao thức/tool phù hợp, không thực thi sai method. |
| stdout nhiễm log | Cố tình in câu chào startup vào stdout trong môi trường thử nghiệm. | Client phát hiện dữ liệu sai JSON-RPC; sửa về stderr. |
| Process chết | Dừng tiến trình khi client đang gửi request. | Host nhận lỗi mất kết nối hoặc timeout, không coi tool thành công. |
| Nhiều lần gọi | Cùng kết nối gọi lần lượt hai tên hợp lệ. | Server phục vụ nhiều request theo vòng đời mà SDK cho phép. |

Một pseudotest nhỏ:

```text
Given  server JAR được MCP Client chạy qua STDIO
When   client hoàn tất initialize
And    gọi tools/list
Then   danh sách chứa "say_hello"

When   client gọi say_hello(name="Lan")
Then   kết quả chứa "Xin chào, Lan!"

When   client gọi say_hello(name="")
Then   lỗi đầu vào được báo an toàn
And    server vẫn có thể phục vụ lời gọi tiếp theo
```

Nếu cần tự động hóa, một integration test thực sự phải tạo MCP Client dùng transport STDIO để chạy đúng JAR đã đóng gói và xác minh kết quả. Unit test gọi trực tiếp `GreetingTools.sayHello` chỉ kiểm tra logic Java, **không xác nhận STDIO, JSON-RPC hay đăng ký tool hoạt động**.

## 11. Lỗi thường gặp và cách tìm nguyên nhân

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Maven không tải được starter. | Sai artifact hoặc phiên bản Spring AI không có starter tương ứng. | Kiểm tra dependency management, repository và phiên bản release thống nhất. |
| Spring Boot chạy nhưng không thấy tool. | Chưa đăng ký `ToolCallbackProvider`, bean không được quét hoặc starter không phù hợp. | Kiểm tra cấu hình component scan, provider bean và `tools/list`. |
| Client báo lỗi parse JSON ngay lúc mở kết nối. | Banner hoặc log đang ghi vào stdout. | Tắt banner, chuyển logging sang stderr, loại bỏ `System.out.println`. |
| Client báo `process exited` hoặc không spawn được. | Sai executable, path JAR, quyền chạy, biến môi trường hoặc dependency. | Kiểm tra command/args và thông tin lỗi ở stderr. |
| Client chờ mãi khi chạy tool. | Tool bị chặn bởi API/DB, thiếu timeout hoặc pipe không được đọc/ghi đúng. | Giới hạn timeout, kiểm tra backend, luồng dữ liệu và tài nguyên. |
| `tools/call` báo unknown tool. | Tên truyền lên khác `@Tool(name=...)` hoặc client dùng schema cũ. | Đọc `tools/list` từ server đang chạy và dùng đúng tên tool. |
| Argument không hợp lệ. | Tên/kiểu tham số sai, thiếu trường bắt buộc hoặc thất bại validation. | Đối chiếu `inputSchema` và xử lý lỗi tool rõ ràng. |
| Hoạt động từ IDE nhưng lỗi khi client chạy JAR. | Working directory, Java runtime, môi trường hoặc đường dẫn tương đối khác. | Sử dụng đường dẫn tuyệt đối và kiểm thử trong đúng môi trường client. |
| Tool gọi được nhưng mô hình không sử dụng. | Host chưa cung cấp callbacks, tên/mô tả không rõ hoặc mô hình không chọn tool. | Kiểm tra tool ở MCP Client trước, sau đó kiểm tra cấu hình `ChatClient`. |
| Hai bản server cùng chạy gây nhầm lẫn. | Một JAR đã mở thủ công và một JAR do MCP Client spawn. | Theo dõi đúng tiến trình mà MCP Client khởi chạy; không dựa vào log của phiên khác. |

### Cách chẩn đoán có thứ tự

**Đầu tiên**, xác định client có spawn được tiến trình hay không. Nếu chưa có process, kiểm tra command, arguments, file JAR và Java runtime; đừng tìm lỗi trong `@Tool`.

**Tiếp theo**, xác nhận `initialize` và `tools/list` thành công. Nếu parse lỗi, kiểm tra stdout trước khi nghi ngờ nghiệp vụ.

**Sau đó**, gọi `say_hello` trực tiếp bằng MCP Client/Inspector. Nếu hoạt động, đường MCP Server đã đúng; khi đó mới kiểm tra cách host tích hợp các callbacks vào `ChatClient` và cách LLM chọn công cụ.

**Cuối cùng**, khi thay tool mẫu bằng dịch vụ nghiệp vụ, kiểm tra quyền và dữ liệu tại server/service; kết nối MCP thành công **không chứng minh caller được phép xem mọi dữ liệu**.

## 12. Bảo mật và giới hạn của server STDIO đầu tiên

Dù chỉ là tool chào hỏi, thiết kế này đặt ra các nguyên tắc sẽ trở nên quan trọng khi thêm tài nguyên và prompt hoặc kết nối cơ sở dữ liệu.

### Ranh giới tin cậy

**STDIO là transport, không phải cơ chế phân quyền.** Tiến trình server thường chạy dưới quyền hệ điều hành và môi trường mà client cung cấp. Trong một ứng dụng nhiều người dùng, server STDIO không tự biết người chat hiện tại là ai chỉ nhờ pipe đã kết nối. Khi xử lý dữ liệu cá nhân, cần thiết kế cách gắn **danh tính đáng tin cậy và tenant** tới dịch vụ nghiệp vụ, hoặc tách tiến trình/phạm vi quyền phù hợp.

- Chỉ cho phép host chạy **executable và JAR đã được xác minh**; tránh tải chương trình không rõ nguồn.
- Cấp cho tiến trình con quyền filesystem, API và biến môi trường **tối thiểu**.
- Không chuyển toàn bộ secret của host sang tiến trình con chỉ vì thuận tiện.
- Kiểm tra tham số ở server; không tin mọi đối số do mô hình gợi ý đều an toàn.
- Không để kết quả tool, nội dung resource hoặc prompt từ bên ngoài tự trở thành chỉ thị cấp hệ thống.
- Với tool có tác động ghi, cần phân quyền, xác nhận theo nghiệp vụ, timeout và chống thực thi trùng lặp.

### Ràng buộc vận hành

STDIO server thường gắn vòng đời với một MCP Client/transport. Nếu ứng dụng khởi tạo nhiều client, có thể sinh nhiều tiến trình con. Vì vậy cần giới hạn số process, thời gian khởi tạo, thời gian gọi tool, dung lượng kết quả, lượng log và cơ chế thu hồi tài nguyên khi đóng ứng dụng.

Không có HTTP endpoint không có nghĩa server không thể truy cập mạng: một tool vẫn có thể gọi API ngoài. Hãy giới hạn truy cập mạng và quyền ứng dụng theo nhu cầu thực.

## 13. Bài tập mở rộng

Từ ứng dụng `hello-mcp-server` đã tạo, hãy bổ sung tool `add_numbers` nhận hai số nguyên và trả tổng. Giữ tool `say_hello` hoạt động, sau đó thực hiện:

1. Công bố cả hai tools bằng cùng `MethodToolCallbackProvider` hoặc một provider được tổ chức hợp lý.
2. Kiểm tra `tools/list` có hai tên và inputSchema đúng kiểu dữ liệu.
3. Gọi từng tool qua MCP Client STDIO và ghi nhận kết quả.
4. Thử đối số thiếu, kiểu sai, số ngoài phạm vi cho phép; giải thích việc xử lý lỗi nên nằm ở đâu.
5. Bảo đảm log debug không xuất hiện trên stdout và không lẫn với JSON-RPC.
6. Đưa hai tool vào một host có `ChatClient`, kiểm tra mô hình chọn tool theo nội dung người dùng, rồi hạn chế host chỉ cho phép một tool trong một tình huống cụ thể.

Câu hỏi thảo luận: nếu một tool mới được thêm vào server nhưng ứng dụng host chưa phê duyệt tool này, nó có nên tự xuất hiện trong danh sách mà mô hình được quyền gọi không? Vì sao việc **server công bố khả năng** và **host cấp quyền gọi khả năng** cần tách biệt?

## Ghi nhớ

Một **MCP Server tối thiểu bằng Spring Boot starter** chỉ cần ứng dụng Boot, dependency MCP Server, một tool nghiệp vụ, callback provider và cấu hình transport STDIO phù hợp. MCP Client khởi chạy tiến trình con và trao đổi JSON-RPC qua `stdin/stdout`; log thuộc về `stderr`. Để xác nhận hoạt động, hãy kiểm thử **initialize → tools/list → tools/call** qua client thật trước khi nối với `ChatClient`. Mở rộng server cần giữ ranh giới giữa **khả năng được công bố**, **quyền được phép sử dụng** và **thao tác nghiệp vụ thực sự được thực thi**.

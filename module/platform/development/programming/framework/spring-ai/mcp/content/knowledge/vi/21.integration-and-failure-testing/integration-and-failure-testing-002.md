# Kiểm thử STDIO với tiến trình con và stdout không bị nhiễu

> **Mục tiêu:** Tự thiết kế và kiểm thử một **Spring AI MCP Client** khởi chạy MCP Server bằng **STDIO child process**; phân biệt chính xác `stdin`, `stdout` và `stderr`; kiểm chứng luồng JSON-RPC từ `initialize` đến `tools/list` và `tools/call`; nhận diện việc banner, logger, stack trace hoặc thông báo khởi động làm **nhiễu stdout**; xử lý timeout, lỗi tiến trình, việc đóng pipe và cleanup không để process mồ côi.

**Ngữ cảnh bài học:** Đây là bài của chương **Kiểm thử tích hợp và các tình huống lỗi** thuộc module **SPRING_AI_MCP**. Spring AI tích hợp Model Context Protocol (MCP) để ứng dụng AI truy cập **tools, resources và prompts** theo một hợp đồng chung, xây MCP Server/Client, tích hợp `ChatClient`, chọn transport, bảo vệ quyền và kiểm thử lỗi. Trọng tâm ở đây là **kiểm chứng thực sự đường truyền STDIO khi Server chạy như tiến trình con**, không phải chỉ test một Java method trả về đúng dữ liệu.

**Phạm vi phiên bản:** Ví dụ dùng MCP JSON-RPC và Java/JUnit 5 theo nguyên tắc tổng quát. Tên property, API `McpSyncClient`/`McpAsyncClient`, quản lý vòng đời và hỗ trợ giao thức trong Spring AI/MCP Java SDK **phụ thuộc phiên bản**. Các giá trị đường dẫn, command và protocol version trong bài là **minh họa**, cần điều chỉnh theo ứng dụng. Không có yêu cầu chạy lệnh hay khởi tạo tệp ngoài hai tệp bài học được giao.

## 1. Lỗi dễ gặp nhất: Server chạy được nhưng MCP Client không initialize được

Giả sử Host cấu hình:

```text
Spring AI Host
  └─ MCP Client (STDIO)
       └─ java -jar inventory-mcp-stdio.jar
```

Khi chạy trực tiếp bằng terminal, Server in:

```text
Starting Spring Boot 3.x ...
INFO  ... Started InventoryMcpApplication
Inventory MCP Server ready!
```

Nhìn bằng mắt, chương trình có vẻ khởi động tốt. Tuy nhiên, nếu các dòng này được ghi vào **stdout**, MCP Client có thể cố đọc chúng như **thông điệp MCP** và báo lỗi trước khi gọi được bất cứ tool nào.

Nguyên nhân nằm ở **hợp đồng transport**: trong MCP qua STDIO, `stdout` không phải nơi để ghi lời chào hay log vận hành, mà là **đường dữ liệu giao thức** từ Server tới Client.

### 1.1. Tách ba kênh ngay từ đầu

| Kênh | Hướng dữ liệu | Chức năng |
| --- | --- | --- |
| **stdin** của tiến trình Server | MCP Client → Server | Mang các thông điệp JSON-RPC do Client gửi. |
| **stdout** của tiến trình Server | Server → MCP Client | Mang **chỉ thông điệp MCP/JSON-RPC hợp lệ**. |
| **stderr** của tiến trình Server | Server → Host/log collector | Chẩn đoán khởi động, log, warning, stack trace, progress/debug nếu cần. |

Một chương trình STDIO có thể **ghi nhiều log lên stderr** mà không làm hỏng giao thức. Ngược lại, chỉ một dòng `System.out.println("Ready")` đặt sai chỗ đã đủ làm Client không thể parse.

### 1.2. Một yêu cầu test cần chứng minh hai điều riêng

1. **Chức năng:** Client khởi tạo, khám phá và gọi được một MCP tool.
2. **Tính sạch của transport:** Mọi dòng từ `stdout` đều tuân theo định dạng thông điệp MCP. Không có log/banners ngoài giao thức cả lúc startup, trong request, khi lỗi và lúc shutdown.

Test chỉ kiểm tra trạng thái process **exit code = 0** hoặc cổng hoạt động **không đủ** chứng minh hai điều này.

## 2. Hợp đồng MCP STDIO thực chất là gì?

Trong STDIO transport của MCP, Server đọc từ `stdin` và viết ra `stdout` các thông điệp **JSON-RPC 2.0** được **phân cách bằng ký tự newline**. Mỗi thông điệp nên được serialize thành **một dòng JSON duy nhất**. Những newline nằm trong nội dung string phải được escape theo JSON, không phát thành line break thô làm tách thông điệp.

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant C as MCP Client transport
    participant P as Server process
    participant E as stderr log collector
    H->>C: Cấu hình child process
    C->>P: Spawn process
    Note over C,P: stdin/stdout = JSON-RPC lines
    C->>P: initialize request (stdin)
    P-->>C: initialize response (stdout)
    P-->>E: "Server initialized" (stderr)
    C->>P: notifications/initialized (stdin)
    C->>P: tools/list (stdin)
    P-->>C: tools/list result (stdout)
    C->>P: tools/call echo_text (stdin)
    P-->>C: CallToolResult (stdout)
    H->>C: close / shutdown
    C->>P: Close pipes / terminate per lifecycle
```

**Điều không nên làm:** Gắn `Content-Length: ...` giống một số giao thức JSON-RPC khác hoặc tự thêm HTTP headers vào STDIO stream nếu MCP SDK đang dùng **newline-delimited JSON-RPC**. MCP STDIO **không phải HTTP** và không thể test bằng HTTP `POST /mcp`.

### 2.1. Request, response và notification

**Request** có `id` và yêu cầu response:

```json
{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
```

**Response** trả về ID tương ứng:

```json
{"jsonrpc":"2.0","id":1,"result":{"tools":[]}}
```

**Notification** không có `id` ở cấp ngoài và **không đòi response**:

```json
{"jsonrpc":"2.0","method":"notifications/initialized"}
```

Trong quá trình initialize, SDK có thể gửi `initialize` với capabilities và version mà cả hai bên thương lượng. Test dùng **request ID cố định** có lợi cho fixture, nhưng ứng dụng thực có thể dùng ID số hoặc string theo JSON-RPC.

### 2.2. Trường hợp response không đến theo đúng thứ tự

Nếu Client cho phép nhiều request đồng thời, response có thể về không theo thứ tự gửi. Test không nên luôn giả định “dòng thứ 2 là `tools/list`” sau khi bật concurrency; thay vào đó, **đối chiếu bằng `id`** và xác minh mọi message đều hợp lệ.

Các notification của Server có thể xuất hiện xen giữa các response. Chúng vẫn là JSON-RPC hợp lệ, không phải “stdout noise”. Cần phân biệt:

```text
Hợp lệ: {"jsonrpc":"2.0","method":"notifications/...","params":{...}}
Không hợp lệ: 2026-11-28 INFO Starting...
Không hợp lệ: Inventory MCP started
Không hợp lệ: DEBUG handled tools/list
```

### 2.3. Unicode và line framing

JSON-RPC có thể chứa tiếng Việt:

```json
{"jsonrpc":"2.0","id":5,"result":{"content":[{"type":"text","text":"Đã tìm thấy sản phẩm"}]}}
```

Đường truyền phải thống nhất UTF-8. Khi một JSON string muốn chứa dấu xuống dòng, serializer phải escape:

```json
{"jsonrpc":"2.0","id":6,"result":{"text":"dòng 1\ndòng 2"}}
```

Đây là **một dòng trên wire**, vì `\n` bên trong string JSON là chuỗi escape, không phải xuống dòng vật lý.

## 3. Đường đi thật của Spring AI MCP Client và child process

Ở phía Host, cấu hình STDIO tạo ra một connection tới một tiến trình riêng:

```mermaid
flowchart LR
    U["Người dùng"] --> H["ChatClient"]
    H --> T["MCP ToolCallbackProvider"]
    T --> C["MCP Client"]
    C -->|"process stdin"| S["Child MCP Server"]
    S -->|"process stdout"| C
    S -->|"process stderr"| L["Log/diagnostic drain"]
    S --> B["Business service"]
    C --> T
    T --> H
```

Một lỗi ở stdout có thể xảy ra **trước khi tool nào được gọi**. Vì vậy cần có test **transport contract** riêng, không chỉ integration test sau khi `ToolCallbackProvider` đã khởi tạo.

### 3.1. Ví dụ cấu hình Spring AI Host

```yaml
# application-test.yml
# Tên property phản ánh các dòng Spring AI hỗ trợ stdio.connections;
# cần kiểm tra chính xác bằng dependency version đang dùng.
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        stdio:
          connections:
            echo-fixture:
              command: java
              args:
                - "-jar"
                - "/opt/tests/echo-mcp-stdio.jar"
              env:
                MCP_TEST_MODE: "true"
```

Giá trị `command: java` phải là executable hợp lệ trong môi trường **chạy Host**. `args` là các phần tử arguments riêng, không nên gộp tất cả thành chuỗi để chạy qua shell.

**Tránh:**

```yaml
# Chống ví dụ: có thể bị coi là tên một executable duy nhất.
command: "java -jar /opt/tests/echo-mcp-stdio.jar"
```

### 3.2. Khác biệt khi chạy Windows và Linux

| Vấn đề | Windows | Linux/container |
| --- | --- | --- |
| Lệnh Java | `java.exe`, đường dẫn có thể chứa dấu cách. | `/usr/bin/java` hoặc `JAVA_HOME/bin/java`. |
| File JAR | `C:/tests/mcp/echo.jar`. | `/opt/tests/echo.jar`. |
| Phân cách đường dẫn | `\` hoặc `/` theo API/path; cần quote đúng. | `/`. |
| Working directory | Có thể khác terminal đang mở. | Có thể là thư mục app/container. |
| Quyền chạy | ACL, antivirus, file locks. | User/execute bit, mount, SELinux/AppArmor. |
| Encoding | Console code page có thể khác UTF-8. | Locale cũng cần xác minh UTF-8. |

Nếu Host chạy trong container, đường dẫn JAR phải **tồn tại trong container**. Không suy ra JAR trên laptop sẽ xuất hiện trong image.

### 3.3. Đừng tự đổi transport khi test thất bại

Nếu STDIO fail do stdout nhiễu, chuyển sang HTTP có thể che giấu lỗi thay vì sửa. Mục tiêu bài này là chứng minh **STDIO contract** thật sự đúng. Test HTTP riêng không thay được test STDIO.

## 4. Những nguồn làm nhiễu stdout thường gặp

| Nguồn | Dấu hiệu | Hướng khắc phục |
| --- | --- | --- |
| `System.out.println` trong Server | Dòng `Ready`, `debug` xuất hiện trước JSON. | Dùng `System.err` hoặc logger cấu hình stderr. |
| Spring Boot console logging | Banner, INFO/WARN trên stdout. | Tắt banner console; chuyển ConsoleAppender sang stderr. |
| Thư viện bên thứ ba | Dòng tiến độ hoặc cảnh báo không phải JSON-RPC. | Cấu hình output, dùng wrapper/adapter có kiểm soát. |
| Script launcher | `echo Starting...` trước khi chạy Java. | Chuyển `echo` sang stderr hoặc bỏ. |
| Build tool được dùng làm launcher | Gradle/Maven in task logs. | Chạy artifact/executable đã build; không dùng output build làm MCP stdout. |
| Stack trace | Exception được in vào stdout. | Chuyển log sang stderr; giữ response/lỗi protocol hợp lệ nếu có thể. |
| Shell prompt/terminal profile | Thông điệp profile hoặc lỗi shell. | Không khởi chạy MCP qua interactive shell nếu không cần. |
| ANSI progress/colors | Escape sequences hoặc ký tự điều khiển. | Tắt màu/progress trên protocol channel. |
| Startup BOM/encoding | JSON parser báo ký tự lạ trước `{`. | Chuẩn hóa encoding UTF-8, không ghi BOM ngoài JSON. |
| Shutdown hook | `Goodbye` được in ra stdout khi kết thúc. | Log sang stderr, kiểm thử cả giai đoạn shutdown. |

**Lưu ý:** Một logging statement hợp lệ về nghiệp vụ vẫn là **noise** nếu nó được ghi lên stdout. Tách kênh là yêu cầu của transport, không phụ thuộc log “có hữu ích hay không”.

### 4.1. Spring Boot banner

Với Spring Boot MCP Server chạy theo STDIO, hãy cấu hình banner và console logging sao cho stdout sạch:

```yaml
spring:
  main:
    banner-mode: off
    web-application-type: none
```

`web-application-type: none` chỉ phù hợp khi đây là **Server STDIO không chạy web server**. Bật/tắt web application type không tự đảm bảo mọi thư viện sẽ im lặng trên stdout.

Ví dụ Logback console appender gửi log tới stderr:

```xml
<configuration>
  <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
    <target>System.err</target>
    <encoder>
      <pattern>%d{HH:mm:ss.SSS} %-5level [%thread] %logger - %msg%n</pattern>
    </encoder>
  </appender>
  <root level="INFO">
    <appender-ref ref="STDERR"/>
  </root>
</configuration>
```

Đây là **đoạn nội dung minh họa cho cấu hình Logback**, không phải một tệp phụ cần tạo ở bước Knowledge. Khi dùng Log4j2/Jul hoặc logging tự định nghĩa, phải chỉnh đúng appender/handler tương ứng.

**Không được** dùng `redirectErrorStream(true)` ở phía Client để “đỡ mất log”: làm vậy trộn stderr vào stdout và **chính bạn đã biến log hợp lệ thành protocol noise**.

## 5. Thiết kế chiến lược kiểm thử theo lớp

Đừng bắt đầu bằng LLM thật. Khi test STDIO, hãy tách tầng để lỗi có nguồn gốc rõ:

| Tầng | Đối tượng test | Điều cần chứng minh |
| --- | --- | --- |
| **A – Fixture/process** | Chương trình Server khởi chạy thật bằng `ProcessBuilder`. | Spawn được, đúng args/env/cwd, exit/timeout/cleanup rõ ràng. |
| **B – Wire contract** | `stdin`/`stdout`/`stderr`. | Mọi dòng stdout là MCP JSON-RPC; stderr riêng; không có banner/log. |
| **C – MCP handshake** | `initialize` / `notifications/initialized`. | Version/capabilities và vòng đời khởi tạo hợp lệ. |
| **D – MCP tool discovery/execution** | `tools/list` / `tools/call`. | Tool contract và callback result đúng schema. |
| **E – Spring AI integration** | MCP Client starter/SDK, `ToolCallbackProvider`, `ChatClient`. | Tool thực sự được đưa tới Host và gọi đúng process. |
| **F – Failure injection** | Exit sớm, noise, EOF, malformed JSON, timeout, stderr flood. | Thất bại rõ và đóng tài nguyên, không treo test suite. |

Một test ở tầng E có thể fail vì model provider hoặc network unrelated. Tầng A–D giúp xác định nhanh lỗi STDIO, **không cần dùng model thật**.

### 5.1. Vì sao nên có một MCP Server fixture nhỏ?

Nếu dùng MCP Server sản xuất để test transport, test có thể phụ thuộc database, OAuth, tài nguyên bên ngoài, cache hay phiên bản business schema. Một **fixture Server** chỉ nhận `initialize`, `tools/list` và `tools/call echo_text` giúp:

- Test nhanh và không cần hệ thống ngoài.
- Cố ý phát nhiễu stdout để đảm bảo detector hoạt động.
- Mô phỏng startup delay, process exit và malformed frames.
- Đối chiếu JSON-RPC ID và thứ tự lifecycle.
- Giảm false failure do mô hình hoặc backend.

Fixture phải là **process riêng**, không chỉ một object Java gọi trực tiếp trong cùng JVM. Nếu không khởi chạy process thật, bạn sẽ bỏ sót lỗi CLI, pipe, env, working directory, logging và shutdown.

## 6. Chuẩn bị một fixture MCP STDIO tối giản

Ở đây dùng Java 17+ và Jackson cho JSON; lớp `EchoMcpStdioServer` minh họa một MCP Server fixture **chỉ phục vụ integration tests**, không phải một MCP SDK Server chính thức. Nó cho phép kiểm tra wire contract mà không phải dùng Spring AI auto-configuration của ứng dụng thật.

### 6.1. Hợp đồng fixture

| Phương thức | Trả về |
| --- | --- |
| `initialize` | Version đã chọn, capabilities có tools và serverInfo. |
| `notifications/initialized` | Không gửi response. |
| `tools/list` | Một tool `echo_text` với `inputSchema`. |
| `tools/call` với `echo_text` | `content` có text được echo, `isError:false`. |
| Method không biết | JSON-RPC error `-32601` nếu là request. |

Test dùng version ví dụ `2025-06-18`. Khi tích hợp SDK cụ thể, cần chọn phiên bản giao thức mà **hai bên thực sự cùng hỗ trợ**; fixture không phải một máy chủ tương thích vô điều kiện với mọi release MCP.

### 6.2. Source fixture Java

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

/**
 * TEST FIXTURE ONLY: một process MCP STDIO thu nhỏ.
 * Cố ý không khởi chạy Spring Boot và không mở HTTP port.
 */
public final class EchoMcpStdioServer {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final String VERSION = "2025-06-18";

    public static void main(String[] args) throws Exception {
        boolean badStdout = Arrays.asList(args).contains("--pollute-stdout");

        // Dòng này hợp lệ vì chỉ ghi vào stderr.
        System.err.println("[fixture] starting MCP STDIO process");

        if (badStdout) {
            // CHỈ cho negative test: vi phạm giao thức có chủ đích.
            System.out.println("Starting MCP fixture...");
            System.out.flush();
        }

        try (BufferedReader input = new BufferedReader(
                new InputStreamReader(System.in, StandardCharsets.UTF_8))) {
            String line;
            while ((line = input.readLine()) != null) {
                JsonNode request = JSON.readTree(line);
                if (request == null || !request.isObject()) {
                    System.err.println("[fixture] invalid JSON-RPC object");
                    continue;
                }

                String method = request.path("method").asText("");
                JsonNode id = request.get("id");

                switch (method) {
                    case "initialize" -> {
                        if (id == null) break;
                        ObjectNode result = JSON.createObjectNode();
                        result.put("protocolVersion", VERSION);
                        result.putObject("capabilities")
                                .putObject("tools")
                                .put("listChanged", false);
                        result.putObject("serverInfo")
                                .put("name", "echo-stdio-fixture")
                                .put("version", "1.0.0");
                        reply(id, result);
                    }
                    case "notifications/initialized" -> {
                        // Notification: KHÔNG trả JSON-RPC response.
                    }
                    case "tools/list" -> {
                        if (id == null) break;
                        ObjectNode schema = JSON.createObjectNode();
                        schema.put("type", "object");
                        schema.putObject("properties")
                                .putObject("text").put("type", "string");
                        schema.putArray("required").add("text");

                        ObjectNode tool = JSON.createObjectNode();
                        tool.put("name", "echo_text");
                        tool.put("description", "Trả lại văn bản để test STDIO");
                        tool.set("inputSchema", schema);
                        ObjectNode result = JSON.createObjectNode();
                        result.putArray("tools").add(tool);
                        reply(id, result);
                    }
                    case "tools/call" -> {
                        if (id == null) break;
                        JsonNode params = request.path("params");
                        if (!"echo_text".equals(params.path("name").asText())) {
                            error(id, -32602, "Unknown tool");
                            break;
                        }
                        String text = params.path("arguments")
                                .path("text").asText("");
                        ObjectNode result = JSON.createObjectNode();
                        result.put("isError", false);
                        result.putArray("content")
                                .addObject()
                                .put("type", "text")
                                .put("text", text);
                        reply(id, result);
                    }
                    default -> {
                        // Bỏ qua unknown notifications; request nhận error.
                        if (id != null) {
                            error(id, -32601, "Method not found");
                        }
                    }
                }
            }
        }
        System.err.println("[fixture] stdin EOF; stopping");
    }

    private static void reply(JsonNode id, JsonNode result) throws Exception {
        ObjectNode response = JSON.createObjectNode();
        response.put("jsonrpc", "2.0");
        response.set("id", id);
        response.set("result", result);
        wire(response);
    }

    private static void error(JsonNode id, int code, String message)
            throws Exception {
        ObjectNode response = JSON.createObjectNode();
        response.put("jsonrpc", "2.0");
        response.set("id", id);
        response.putObject("error")
                .put("code", code)
                .put("message", message);
        wire(response);
    }

    private static void wire(ObjectNode jsonRpcMessage) throws Exception {
        byte[] bytes = JSON.writeValueAsBytes(jsonRpcMessage);
        System.out.write(bytes);         // Chỉ JSON-RPC, không logging.
        System.out.write('\n');          // Ranh giới một message.
        System.out.flush();              // Client không chờ buffer mãi.
    }
}
```

**Ghi chú về fixture:**

- Có thể biên dịch bằng một test classpath chứa Jackson Databind; điều chỉnh build setup theo dự án.
- Fixture chỉ thực hiện *happy path tối thiểu*. Nó chưa validate toàn bộ client capabilities, protocol version negotiation, session, JSON-RPC batch, payload size hay cancellation.
- Với test tương thích giao thức nghiêm ngặt, bổ sung kiểm tra version/handshake và dùng SDK Server thực tế ở lớp tích hợp tiếp theo.
- `System.out` ở `wire` chỉ ghi bytes JSON-RPC; mọi chẩn đoán đi `System.err`.
- Tùy chọn `--pollute-stdout` **chỉ tồn tại để kiểm thử phát hiện vi phạm**, tuyệt đối không bật trong hoạt động bình thường.
- Các message Serialize bằng Jackson một dòng; `flush()` bảo đảm bên Client có cơ hội đọc response ngay.

## 7. Spawn process đúng cách bằng Java ProcessBuilder

Một bài kiểm thử chỉ chạy cùng JVM không kiểm tra được stdout/stderr thật. Dùng `ProcessBuilder` để tạo một **child JVM**:

```java
String javaExecutable = java.nio.file.Path.of(
        System.getProperty("java.home"),
        "bin",
        System.getProperty("os.name").toLowerCase().contains("win")
                ? "java.exe" : "java"
).toString();

ProcessBuilder builder = new ProcessBuilder(
        javaExecutable,
        "-cp",
        System.getProperty("java.class.path"),
        EchoMcpStdioServer.class.getName()
);

builder.redirectErrorStream(false); // RẤT quan trọng cho STDIO.
Process process = builder.start();
```

**Ý nghĩa:** `ProcessBuilder` nhận từng argument riêng. Nó không mở shell để diễn giải một chuỗi lệnh, do đó giảm lỗi quote và tránh vô tình chạy shell profile.

### 7.1. Lưu ý test classpath

`System.getProperty("java.class.path")` có thể hoạt động với một số runner/IDE, nhưng các build tools khác có thể chạy JUnit bằng classpath JAR, module path, hoặc manifest JAR tạm. Trong dự án thật:

- Xác minh forked JVM nhìn thấy class fixture và Jackson dependency.
- Có thể đóng gói fixture thành test JAR riêng hoặc dùng classpath do test framework cung cấp.
- Không sửa `PATH` của hệ thống máy chỉ để test chạy.
- Không gộp `java -cp ...` thành một chuỗi gửi cho `ProcessBuilder`.
- Đối với JDK/module path, cấu hình `--module-path`/`--module` theo cách build thực tế.

### 7.2. Ba stream của `Process`

```java
process.getOutputStream();  // Host GHI vào stdin của Server.
process.getInputStream();   // Host ĐỌC stdout của Server.
process.getErrorStream();   // Host ĐỌC stderr của Server.
```

Tên API hơi ngược trực giác vì nhìn từ **tiến trình cha**:

- `getOutputStream()` là stream mà **Host ghi**; nó trở thành `stdin` của child.
- `getInputStream()` là stream mà **Host đọc**; nó nhận `stdout` của child.
- `getErrorStream()` là stream mà **Host đọc**; nó nhận `stderr` của child.

### 7.3. Không đọc stdout và stderr nối tiếp

Một tiến trình có thể bị treo nếu:

1. Host đợi `stdout.readLine()` để có response;
2. Child ghi log stderr rất nhiều;
3. OS pipe stderr đầy;
4. Child bị block khi ghi stderr nên chưa trả JSON-RPC response;
5. Host vẫn chờ stdout.

**Giải pháp:** Đọc stderr bằng một consumer độc lập (hoặc redirect stderr tới file log có giới hạn) trong khi stdout được parse như MCP. Không trộn hai stream.

## 8. JUnit 5 integration test: kiểm tra protocol mà không gọi LLM

Test dưới đây thể hiện một cách kiểm tra **tiến trình thật, ba pipe, timeout và JSON-RPC**. Đây là một **mẫu test contract** cho fixture `EchoMcpStdioServer` ở trên; import và build configuration cần phù hợp môi trường.

### 8.1. Test handshake, list tools và call tool

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.junit.jupiter.api.Test;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.*;

import static org.junit.jupiter.api.Assertions.*;

class McpStdioWireIT {
    private final ObjectMapper json = new ObjectMapper();

    @Test
    void stdoutMustContainOnlyMcpMessages() throws Exception {
        String executable = Path.of(
                System.getProperty("java.home"), "bin",
                System.getProperty("os.name").toLowerCase().contains("win")
                        ? "java.exe" : "java").toString();

        ProcessBuilder builder = new ProcessBuilder(
                executable,
                "-cp", System.getProperty("java.class.path"),
                EchoMcpStdioServer.class.getName());
        builder.redirectErrorStream(false);

        Process child = builder.start();
        ExecutorService readers = Executors.newFixedThreadPool(2);

        BufferedWriter toServer = new BufferedWriter(
                new OutputStreamWriter(
                        child.getOutputStream(), StandardCharsets.UTF_8));
        BufferedReader fromServer = new BufferedReader(
                new InputStreamReader(
                        child.getInputStream(), StandardCharsets.UTF_8));
        BufferedReader diagnostic = new BufferedReader(
                new InputStreamReader(
                        child.getErrorStream(), StandardCharsets.UTF_8));

        try {

            // Không để stderr pipe đầy làm deadlock child process.
            Future<?> stderrDrain = readers.submit(() -> {
                try {
                    while (diagnostic.readLine() != null) {
                        // Test có thể thu thập các dòng stderr với giới hạn.
                    }
                } catch (Exception ignored) {
                    // Trong test thực tế hãy ghi failure context đã lọc.
                }
            });

            ObjectNode initialize = request(1, "initialize");
            ObjectNode params = initialize.putObject("params");
            params.put("protocolVersion", "2025-06-18");
            params.putObject("capabilities");
            params.putObject("clientInfo")
                    .put("name", "stdio-test")
                    .put("version", "1.0.0");

            send(toServer, initialize);
            JsonNode first = receive(readers, fromServer, Duration.ofSeconds(3));
            assertEquals("2.0", first.path("jsonrpc").asText());
            assertEquals(1, first.path("id").asInt());
            assertEquals("2025-06-18",
                    first.path("result").path("protocolVersion").asText());

            ObjectNode initialized = json.createObjectNode();
            initialized.put("jsonrpc", "2.0");
            initialized.put("method", "notifications/initialized");
            send(toServer, initialized);

            ObjectNode listRequest = request(2, "tools/list");
            listRequest.set("params", json.createObjectNode());
            send(toServer, listRequest);
            JsonNode listed = receive(
                    readers, fromServer, Duration.ofSeconds(3));
            assertEquals(2, listed.path("id").asInt());
            assertEquals("echo_text",
                    listed.path("result").path("tools").get(0)
                            .path("name").asText());

            ObjectNode call = request(3, "tools/call");
            call.putObject("params")
                    .put("name", "echo_text")
                    .putObject("arguments")
                    .put("text", "Xin chào MCP");
            send(toServer, call);

            JsonNode result = receive(
                    readers, fromServer, Duration.ofSeconds(3));
            assertEquals(3, result.path("id").asInt());
            assertFalse(result.path("result").path("isError").asBoolean(true));
            assertEquals("Xin chào MCP",
                    result.path("result").path("content").get(0)
                            .path("text").asText());

            // Đến đây đã xác minh 3 phản hồi stdout đều là JSON-RPC.
            // Cần test thêm startup/shutdown và request lỗi (bên dưới).
        } finally {
            // Không đóng BufferedReader đang bị readLine() giữ khóa
            // trước khi dừng process: có thể treo chính cleanup path.
            try {
                toServer.close();       // Child thấy stdin EOF nếu hợp tác.
            } catch (Exception ignored) {
                // Process vẫn phải được giải phóng.
            }
            if (child.isAlive()) {
                if (!child.waitFor(2, TimeUnit.SECONDS)) {
                    child.destroy();
                    if (!child.waitFor(2, TimeUnit.SECONDS)) {
                        child.destroyForcibly();
                        child.waitFor(2, TimeUnit.SECONDS);
                    }
                }
            }
            try {
                fromServer.close();
            } catch (Exception ignored) {
            }
            try {
                diagnostic.close();
            } catch (Exception ignored) {
            }
            readers.shutdownNow();
        }
    }

    private ObjectNode request(int id, String method) {
        ObjectNode req = json.createObjectNode();
        req.put("jsonrpc", "2.0");
        req.put("id", id);
        req.put("method", method);
        return req;
    }

    private void send(BufferedWriter out, JsonNode message)
            throws Exception {
        out.write(json.writeValueAsString(message));
        out.write('\n');
        out.flush();
    }

    private JsonNode receive(ExecutorService pool, BufferedReader in,
                             Duration timeout) throws Exception {
        Future<String> line = pool.submit(in::readLine);
        String raw = line.get(timeout.toMillis(), TimeUnit.MILLISECONDS);
        assertNotNull(raw, "Server closed stdout before response");
        JsonNode data = json.readTree(raw);
        assertTrue(data != null && data.isObject(),
                "stdout must be one JSON-RPC object per line");
        assertEquals("2.0", data.path("jsonrpc").asText());
        assertTrue(data.has("id") || data.has("method"),
                "No valid JSON-RPC response/notification fields");
        return data;
    }
}
```

**Lưu ý thực thi:**

- Test dùng `receive` với `Future.get(timeout)` để không đợi stdout vô hạn.
- Nếu timeout, cần **đóng/destroy process trước khi đóng reader** để giải phóng một `readLine` có thể vẫn bị block; `future.cancel(true)` không nhất thiết ngắt được I/O của pipe.
- Consumer stderr chạy song song. Production/test nghiêm ngặt nên **giữ một ring buffer có giới hạn** để in khi test fail, thay vì bỏ toàn bộ diagnostic.
- Hàm `receive` trong mẫu dành cho luồng **tuần tự**. Nếu Server có notifications xen kẽ hoặc concurrency, phải có **một stdout reader duy nhất** đẩy các message đã parse vào dispatcher phân biệt `id` và `method`.
- Khi tool trả nội dung tiếng Việt, test khẳng định UTF-8 được truyền và decode đúng.
- Ví dụ không chạy tác vụ hoặc ghi file trong bước tài liệu này; mã được trình bày để người học áp dụng trong dự án thực hành. Một class mang hậu tố `IT` có thể cần cấu hình test runner/Failsafe riêng để được chạy trong CI.

### 8.2. Vì sao tạo request trước khi gửi?

Khi thêm trường `params` vào request, cách viết `ObjectNode.set` nối trực tiếp với phương thức `send` có thể khó đọc hoặc dẫn tới dùng nhầm giá trị trả về. Test nên tách rõ tạo đối tượng, gắn tham số và gửi:

```java
ObjectNode listRequest = request(2, "tools/list");
listRequest.set("params", json.createObjectNode());
send(toServer, listRequest);
```

Đây là cách nên dùng trong source thực tế thay cho biểu thức nối `request(...).set(...)`; giữ test đơn giản để khi lỗi dễ biết lỗi thuộc fixture/transport hay chỉ do cú pháp Java.

## 9. Thiết kế một harness kiểm soát stdout/stderr chặt hơn

Ở mức tích hợp lớn, nên có một lớp `StdioProcessHarness` bọc lifecycle:

```text
StdioProcessHarness
  spawn(command, args, env, cwd)
  sendJsonRpc(message)
  awaitJsonRpcResponse(requestId, deadline)
  awaitNotification(method, deadline)
  recordStderrBounded(maxBytes)
  assertNoNonProtocolStdout()
  closeStdinGracefully()
  waitForExit(timeout)
  destroyIfStillAlive()
```

Đây là **interface/mô hình test do dự án tự viết**, không phải MCP SDK API.

### 9.1. Chỉ một consumer được đọc stdout

Nếu có hai thread cùng gọi `process.getInputStream().read` hoặc cùng đọc `BufferedReader` của stdout, chúng có thể chia cắt bytes và gây lỗi không tái hiện được. Một cấu trúc tốt:

```mermaid
flowchart LR
    P["Process stdout"] --> R["Single reader thread"]
    R --> J{"JSON-RPC parser + frame validation"}
    J -->|"response id"| D["Response dispatcher by id"]
    J -->|"notification method"| N["Notification queue"]
    J -->|"non-JSON / malformed"| F["Fail contract test"]
    D --> T["Test waiting by request ID"]
    N --> T
```

**Không bao giờ silently skip dòng stdout lỗi** để tìm “response hợp lệ tiếp theo”. Nếu có banner, test phải **fail ngay** với thông tin đủ chẩn đoán. Việc bỏ qua các dòng đầu vô tình tạo ra một Client “tolerant” che giấu vi phạm của Server.

### 9.2. Parse JSON-RPC thay vì chỉ kiểm tra `startsWith("{")`

Dòng này trông giống JSON nhưng không phải response hợp lệ:

```text
{"timestamp":"2026-11-28T10:00:00Z","level":"INFO","message":"Ready"}
```

Nó là **JSON log** chứ không phải MCP message. Một parser phải kiểm tra:

- `jsonrpc == "2.0"`.
- Có `id` khi là response, hoặc `method` khi là request/notification.
- Response không đồng thời có `result` và `error`.
- `id` khớp request đang chờ trên connection.
- `result` có hình dạng mong đợi cho method (`initialize`, `tools/list`, `tools/call`).
- Không có bytes/ký tự ngoài framing hợp lệ.

Đừng cho phép JSON log trên stdout chỉ vì nó parse được JSON. **Đúng cú pháp JSON chưa chắc đúng JSON-RPC.**

### 9.3. Giới hạn dung lượng message

Mẫu `BufferedReader.readLine()` rất dễ hiểu nhưng có thể phải cấp phát một dòng cực lớn trước khi test có cơ hội chặn. Một harness bền vững cần:

- **Max bytes mỗi message** khi đang đọc từ `InputStream`.
- Timeout/idle timeout.
- Số messages đang chờ không vượt giới hạn.
- Giới hạn kích thước stderr ring buffer.
- Giới hạn tổng duration của test.
- Cleanup ngay cả khi message không hợp lệ.

Không chỉ kiểm tra length **sau khi đã parse toàn bộ JSON**, vì process có thể đã làm Host hết bộ nhớ.

## 10. Test âm tính: cố ý in banner lên stdout

Fixture `EchoMcpStdioServer` có chế độ:

```text
--pollute-stdout
```

Trong chế độ đó, dòng đầu tiên của stdout là:

```text
Starting MCP fixture...
```

Một test contract đúng phải **thất bại**, không tự bỏ qua banner rồi chấp nhận JSON-RPC tiếp theo.

### 10.1. Mô tả test

```text
Given: Child process started with --pollute-stdout
And  : It writes "Starting MCP fixture..." to stdout
When : Client sends initialize and awaits first JSON-RPC message
Then : STDIO contract validation must reject the non-JSON frame
And  : Diagnostic must identify stdout pollution
And  : Process is terminated/cleaned up
```

Một số MCP SDK có thể báo `JsonParseException`, `Invalid JSON-RPC message`, handshake timeout hoặc transport closed tùy cách parser xử lý. **Không assert exact exception message** nếu SDK không cam kết; nên assert lỗi loại transport/protocol và kiểm tra không có tool execution thành công.

### 10.2. Pseudocode kiểm tra

```java
// PSEUDOCODE: harness là lớp test riêng do ứng dụng định nghĩa.
try (var harness = StdioProcessHarness.start(
        "java", "-cp", testClasspath,
        "EchoMcpStdioServer", "--pollute-stdout")) {

    harness.sendInitialize();

    assertThrows(InvalidStdioFrameException.class,
            () -> harness.awaitAnyJsonRpcMessage(Duration.ofSeconds(2)));

    assertTrue(harness.diagnostics().contains("stdout"));
}
```

`InvalidStdioFrameException` và `StdioProcessHarness` là **kiểu ứng dụng minh họa**, không phải class bắt buộc của Spring AI.

### 10.3. Test đối chứng: stderr noise vẫn hợp lệ

```text
Given: Child emits 100 diagnostic lines to stderr
And  : stdout still contains only JSON-RPC
When : Client sends initialize + tools/list + tools/call
Then : All MCP requests succeed
And  : stderr is consumed independently
And  : No stderr bytes are injected into stdout
```

Đây là test quan trọng vì nhiều người “chữa stdout noise” bằng cách bỏ mọi logging. Thực tế, log vẫn cần thiết; vấn đề là **đúng kênh** và không làm đầy pipe.

## 11. Test Spring Boot MCP Server thật

Fixture Java thuần xác minh wire. Bước tiếp theo là chạy **MCP Server Spring Boot thật** như một tiến trình con, không gọi service bean trực tiếp.

### 11.1. Điều kiện xây dựng process

Kiểm tra:

1. Artifact build tồn tại và có entrypoint đúng.
2. Chạy dưới đúng `java`/JDK, đúng `workingDirectory` và profile test.
3. STDIO transport được bật, không bật một HTTP MCP endpoint ngoài ý định.
4. Banner/loggers không ghi stdout.
5. Server không đòi input tương tác từ terminal.
6. Server có thể đọc và trả JSON-RPC qua pipe ngay sau khi khởi tạo.
7. Khi Parent đóng stdin/đóng connection, Server cleanup và exit đúng chính sách.

### 11.2. Ví dụ launch config

```yaml
# application-integration-test.yml ở phía Host:
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        stdio:
          connections:
            catalog-test:
              command: java
              args:
                - "-jar"
                - "/opt/mcp-test/catalog-mcp-server.jar"
              env:
                SPRING_PROFILES_ACTIVE: "test,stdio"
```

**Chú ý:** `env` chỉ truyền biến môi trường vào process. Cách Spring AI starter quản lý stderr, lifecycle và timeout phải được đối chiếu version hiện tại. Không giả định một `spring.ai.mcp.client.stdio.stdout-clean=true` tồn tại nếu không có trong tài liệu.

### 11.3. Spring Boot log phải đi stderr

Một startup log hợp lệ:

```text
stderr: INFO Started CatalogMcpApplication in 2.6 seconds
stdout: {"jsonrpc":"2.0","id":1,"result":{...}}
```

Một startup log vi phạm:

```text
stdout: INFO Started CatalogMcpApplication in 2.6 seconds
stdout: {"jsonrpc":"2.0","id":1,"result":{...}}
```

Test phải bắt trường hợp vi phạm. Tắt banner Spring Boot **chưa chắc đủ** nếu logger hoặc thư viện phụ vẫn ghi `System.out`.

### 11.4. Test tool contract qua SDK, không chỉ text

Khi dùng MCP SDK Client thực sự, test nên xác minh:

- `initialize` hoàn tất với protocol version/capabilities tương thích.
- Server công bố `tools` capability đúng dự kiến.
- `tools/list` trả metadata tool đúng tên, `inputSchema` và mô tả.
- `tools/call` trả `CallToolResult` với `content`/`isError` theo API version.
- Tool không tồn tại trả lỗi rõ ràng thay vì process crash.
- Khi Host đóng connection, không còn process/pipe đang chạy ngoài dự kiến.

Nếu Spring AI Host thêm `ToolCallbackProvider`, test thêm việc provider nhìn thấy đúng tool, không có callbacks trùng hoặc tool nhạy cảm ngoài allowlist.

## 12. Test thứ tự initialize và readiness

Một MCP Server không nên giả định rằng việc process đã spawn hoặc in `Ready` ra stderr có nghĩa Client đã hoàn tất handshake.

### 12.1. Các bước cần xác minh

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as Server STDIO
    C->>S: spawn child process
    C->>S: initialize (id=1)
    S-->>C: result(protocolVersion, capabilities, serverInfo)
    C->>S: notifications/initialized
    C->>S: tools/list (id=2)
    S-->>C: tools metadata (id=2)
    C->>S: tools/call (id=3)
    S-->>C: tool result (id=3)
```

Mục tiêu là một lifecycle hợp lệ. Không đưa `tools/call` vào test quá sớm rồi coi lỗi khởi tạo chưa xong là lỗi tool.

### 12.2. Startup chậm

Fixture có thể thêm chế độ `--startup-delay-ms=...` (chỉ nếu được tự hiện thực trong fixture) để mô phỏng:

- Khởi động dưới timeout → handshake thành công.
- Khởi động vượt timeout → Host báo không sẵn sàng và cleanup.
- Process treo mãi trước initialize → Host không chờ vô hạn.

**Khuyến nghị:** Dùng **deadline hữu hạn** cho cả startup, initialize và tool calls. Đừng dùng `Thread.sleep(5000)` rồi hy vọng mọi máy CI khởi động trước 5 giây; đo trạng thái thông qua protocol hoặc readiness event có kiểm soát.

### 12.3. Version negotiation

Nếu Client và Server không thống nhất protocol version, test cần báo đúng **compatibility/handshake failure**. Không lẫn lỗi này với stdout pollution.

```text
stdout sạch + initialize version mismatch
    ≠
stdout có dòng log không hợp lệ
```

Một hệ thống có thể sửa sạch stdout nhưng vẫn không tương thích giao thức. Vì vậy cần test độc lập **transport validity** và **protocol capability negotiation**.

## 13. Process exit, EOF, exit code và signal

Một STDIO child process có thể:

1. Thoát trước khi nhận initialize.
2. Thoát khi đang trả response.
3. Thoát do exception trong `tools/call`.
4. Bị Host terminate khi timeout.
5. Kết thúc bình thường khi stdin EOF hoặc lifecycle đóng.

### 13.1. Đọc đúng tín hiệu EOF

`BufferedReader.readLine()` trả `null` khi stdout kết thúc (EOF). Cần phân biệt:

- EOF sau một lần đóng connection hợp lệ.
- EOF trước response đang chờ.
- EOF giữa JSON line (message bị cắt).
- EOF vì process crash.

Khi còn pending request mà stdout đã EOF, đó không phải `CallToolResult.isError=false`, mà là **transport/connection failure**.

### 13.2. Exit code cần được ghi nhưng không đủ

`exitCode=0` có thể là shutdown hợp lệ; cũng có thể process vô tình thoát sớm mà không trả MCP response. Ngược lại, non-zero exit code có thể xuất hiện sau exception hoặc signal. Test nên ghi:

```text
command/args (đã lọc secret)
workingDirectory
processId (nếu API hỗ trợ)
exitCode hoặc timeout
stdout protocol errors
stderr tail (giới hạn)
pending MCP request IDs
cleanup result
```

Không log credentials trong args/env. `ProcessBuilder.environment()` có thể chứa secret; log toàn map môi trường là rủi ro.

## 14. Shutdown và cleanup: không để child process mồ côi

Một test có thể “đạt chức năng” nhưng vẫn để JVM/Node process chạy sau test. Điều này tích lũy tài nguyên trên máy phát triển và CI.

### 14.1. Quy trình dọn dẹp có giới hạn

```mermaid
flowchart TD
    T["Test hoàn tất hoặc lỗi"] --> C["Đóng nguồn ghi stdin / SDK close"]
    C --> W{"Child exit trong timeout?"}
    W -->|"Có"| R["Wait/reap process + kiểm tra outcome"]
    W -->|"Không"| D["destroy() / terminate mềm"]
    D --> W2{"Exit trong timeout?"}
    W2 -->|"Có"| R
    W2 -->|"Không"| K["destroyForcibly() + wait"]
    K --> R
    R --> F["Gỡ reader tasks, pipes,<br/>temp resources, registry"]
```

Ở test harness, nên sử dụng `try/finally` để cleanup chạy ngay cả khi `assertEquals` thất bại hoặc `Future.get` timeout.

### 14.2. Ví dụ `Process` cleanup

```java
static void stopChild(Process child) throws InterruptedException {
    if (!child.isAlive()) {
        return;
    }
    child.destroy();
    if (!child.waitFor(2, java.util.concurrent.TimeUnit.SECONDS)) {
        child.destroyForcibly();
        if (!child.waitFor(2, java.util.concurrent.TimeUnit.SECONDS)) {
            throw new IllegalStateException("Child process did not exit");
        }
    }
}
```

**Giới hạn:**

- `destroy()`/`destroyForcibly()` có khác biệt theo OS và không tự giải quyết tác vụ con mà Server đã spawn.
- Nếu Server có child processes riêng, cần một cơ chế quản lý **process tree** hoặc job/container lifecycle an toàn.
- Đừng dùng tên process chung để kill tất cả `java.exe` trên máy người dùng.
- Với Client/Server singleton trong ứng dụng thật, không được kill connection dùng chung chỉ vì một người dùng dừng một lời gọi; quản lý per-request cancellation riêng.

### 14.3. Kiểm thử trạng thái cuối

Sau khi đóng:

```text
assert child.isAlive() == false
assert stderr drain has terminated / been cleaned
assert stdout reader is no longer blocked
assert no test-owned temp output remains
assert MCP client lifecycle reports closed/terminated as supported
```

Nếu dùng `ProcessHandle.descendants()` để kiểm tra descendants, cần chú ý child có thể đã reparent hoặc process handle không còn sẵn; môi trường CI/container có thể khác hệ điều hành local.

## 15. Lỗi “đường dẫn đúng nhưng process không spawn được”

Không phải mọi failure khi initialize đều do stdout.

| Dấu hiệu | Nguyên nhân thường gặp | Cách phân biệt |
| --- | --- | --- |
| `Cannot run program "java"` | `java` không có trong PATH; JDK thiếu. | Process chưa được tạo, chưa có stdout. |
| `Unable to access jarfile` | Đường dẫn sai/cwd khác. | stderr có lỗi từ JVM, process exit sớm. |
| `UnsupportedClassVersionError` | JDK runtime quá cũ. | stderr stack trace, stdout có thể trống. |
| `ClassNotFoundException` trong fixture | Classpath test fork không chứa class/dependency. | stderr phản ánh class loading. |
| Process chạy, không trả response | Không đọc stdin, chưa flush stdout, handshake treo. | Kiểm tra pipe, version, reader thread. |
| `JsonParseException` ngay khi initialize | Có banner/log/bytes không hợp lệ trên stdout. | Inspect **chỉ** stdout dòng đầu + stderr tách riêng. |
| Version mismatch | Client/Server hỗ trợ version khác nhau. | stdout vẫn JSON-RPC hợp lệ, response version không tương thích. |
| `tools/list` rỗng | Tool chưa đăng ký hoặc không công bố capability. | Initialize đã thành công; kiểm tra Server tool registry. |
| Tool báo `isError=true` | Lỗi thực thi nghiệp vụ. | Transport có thể hoàn toàn khỏe mạnh. |

**Nguyên tắc chẩn đoán:** Trước khi sửa cấu hình protocol, hãy xác nhận process **thực sự đã spawn**; trước khi sửa business handler, hãy xác nhận **stdout chứa JSON-RPC hợp lệ** và initialize đã hoàn tất.

## 16. Phân loại lỗi theo tầng

Một câu hỏi “Tại sao tool không chạy?” cần được phân loại:

```mermaid
flowchart TD
    A["Tool call thất bại"] --> B{"Process đã spawn?"}
    B -->|"Không"| P["Command/path/permission/JDK"]
    B -->|"Có"| C{"stdout là MCP JSON-RPC?"}
    C -->|"Không"| N["Banner/log/noise/encoding/framing"]
    C -->|"Có"| D{"initialize thành công?"}
    D -->|"Không"| V["Version/capability/handshake"]
    D -->|"Có"| E{"tools/list có tool?"}
    E -->|"Không"| R["Server tool registration/catalog"]
    E -->|"Có"| F{"tools/call có response?"}
    F -->|"Không"| T["Timeout/transport/exit/EOF"]
    F -->|"Có, isError"| X["Tool/business error"]
    F -->|"Có, success"| S["PASS; kiểm tra semantics/output"]
```

### 16.1. Ba loại lỗi không được gộp

**Transport error:** Process chết, pipe bị đóng, stdout malformed, framing lỗi, read timeout.

**Protocol error:** JSON-RPC method invalid, response ID không khớp, capability/handshake không tương thích.

**Tool execution error:** `tools/call` trả `isError:true` theo semantics của tool, hoặc backend ném exception được adapter chuyển thành error response.

Không báo “mạng lỗi” khi Server STDIO in banner; cũng không báo “Server không có tool” nếu `initialize` còn chưa hoàn tất.

## 17. Test tool discovery và callback Spring AI

Sau khi fixture wire pass, kiểm tra tầng Spring AI:

1. Spring Boot Host nạp đúng `stdio.connections`.
2. MCP Client initializer chạy và thiết lập kết nối tới child process.
3. Server công bố `echo_text` trong `tools/list`.
4. Provider/adaptor của Spring AI tạo ra `ToolCallback` tương ứng, nếu version/starter hỗ trợ tự động.
5. Host lọc theo allowlist/use case trước khi đưa callback vào `ChatClient`.
6. Gọi callback **trực tiếp** với input hợp lệ để chứng minh tool thực thi qua STDIO.
7. Chỉ sau đó mới test `ChatClient` với model có tool calling (khi cần).

### 17.1. Mẫu kiểm tra provider

```java
// Ví dụ pattern phía Host. Chỉnh class và inject theo Spring AI version.
ToolCallback[] callbacks = mcpToolCallbackProvider.getToolCallbacks();

List<String> toolNames = Arrays.stream(callbacks)
        .map(callback -> callback.getToolDefinition().name())
        .toList();

assertTrue(toolNames.contains("echo_text"));
assertEquals(1L, toolNames.stream()
        .filter("echo_text"::equals)
        .count());
```

Đoạn này chỉ chứng minh callback có trong tập provider. Để chứng minh **STDIO invocation** thành công, cần gọi callback và đối chiếu output/Server trace, không chỉ kiểm tra metadata.

### 17.2. Khi có nhiều MCP Servers

Nếu cùng Host có:

```text
inventory-local -> inventory_get_stock
policy-local    -> policy_search_documents
echo-fixture    -> echo_text
```

Test phải kiểm tra **connection nào** tạo tool nào, tránh collision callback names. Một Server chết không nhất thiết làm mọi Server khác chết; chính sách Host quyết định có fail startup toàn bộ hay hoạt động degraded.

**Không nhận `serverInfo.name` tự khai là bằng chứng quyền/trusted origin.** Mapping cần dựa vào cấu hình connection và danh tính process/endpoint được quản trị.

## 18. Failure injection: các cách làm Server hỏng có kiểm soát

Một bộ test tốt cần chủ động tạo lỗi, thay vì chỉ mong lỗi xuất hiện ngoài production.

### 18.1. Chế độ fixture đề xuất

| Chế độ (tự bổ sung vào fixture) | Hành vi | Điều test |
| --- | --- | --- |
| `--pollute-stdout` | In banner plain text vào stdout. | Phải phát hiện protocol violation. |
| `--log-to-stderr` | In chẩn đoán nhiều dòng vào stderr. | MCP vẫn hoạt động, không deadlock. |
| `--exit-before-init` | Process exit ngay sau spawn. | Client báo EOF/exit, cleanup đúng. |
| `--no-flush` | Viết response nhưng không flush. | Deadline phát hiện treo, không chờ vô hạn. |
| `--malformed-json` | Trả một dòng JSON thiếu dấu đóng. | Parser từ chối, báo transport/protocol error. |
| `--wrong-id` | Response dùng ID khác request. | Dispatcher phát hiện lệch ID. |
| `--wrong-version` | Initialize trả version không hỗ trợ. | Compatibility failure rõ ràng. |
| `--slow-init` | Trì hoãn initialize. | Startup timeout và cleanup. |
| `--crash-on-tool` | Server exit trong `tools/call`. | Pending request thất bại rõ, không hang. |
| `--partial-output` | Gửi một nửa JSON rồi đóng pipe. | Không parse thành success; phát hiện truncation. |
| `--stderr-flood` | In rất nhiều stderr. | Async drain không gây deadlock. |
| `--oversized-message` | Response vượt max bytes. | Bounded reader từ chối an toàn. |
| `--bad-encoding` | Gửi bytes không hợp UTF-8. | Decoder/transport từ chối hoặc xử lý theo policy. |

**Lưu ý:** Chỉ `--pollute-stdout` được hiện thực trong mẫu fixture ở mục 6. Các flag khác là **ý tưởng mở rộng để người học tự bổ sung**, không có sẵn trong class đã trình bày.

### 18.2. Negative test không được làm treo toàn test suite

Một test cố ý tạo process không flush hoặc treo phải có:

- Timeout cho thao tác chờ.
- Timeout toàn bộ test ở JUnit/framework.
- Cleanup `finally` và kill escalation.
- Số process/connection đồng thời có giới hạn.
- Diagnostic buffer có giới hạn.
- Không thực thi child process bằng quyền admin nếu không cần.

JUnit `@Timeout` là lớp bảo vệ **bổ sung**, không phải thay cho cleanup process. Nếu một method timeout nhưng child còn sống, CI vẫn có thể bị giữ tài nguyên.

## 19. Tránh flaky tests trên CI và Windows

STDIO integration tests dễ không ổn định do khởi động JVM chậm, I/O buffering, antivirus, container CPU throttling hoặc khác biệt encoding.

### 19.1. Không dùng sleep cố định làm readiness

Chống ví dụ:

```java
Process child = builder.start();
Thread.sleep(2000);
assertTrue(child.isAlive());
```

Process còn sống không chứng minh đã sẵn sàng trả MCP. Ở CI chậm, 2 giây có thể quá ngắn; ở máy nhanh, test đợi lãng phí.

Thay vào đó, đợi **response `initialize` hợp lệ** với deadline. Nếu timeout, chẩn đoán stdout/stderr riêng.

### 19.2. Dùng thời hạn hữu hạn, không quá thấp

Một số thời hạn minh họa:

```text
Process spawn + initialize: 5-15 s (tùy runner)
tools/list:                 3-5 s
tool echo_text:             3-5 s
Graceful shutdown:          2-5 s
Force kill fallback:        2 s
```

Các số trên là **điểm khởi đầu minh họa**, không phải chuẩn. Chọn theo SLA thực tế, máy CI, cold start JVM và độ tin cậy mạng/backend. Không tăng timeout vô hạn để “chữa” lỗi stdout nhiễu.

### 19.3. Cẩn thận với line endings

Một số môi trường dùng `\r\n`; nếu protocol parser dùng `readLine()` đúng, dấu kết thúc dòng thường được bỏ. Tuy nhiên không tự nối thêm dòng trắng vào stdout và không tạo pretty-printed JSON với nhiều newline vật lý.

Khi test bytes trực tiếp, xác nhận **mỗi JSON-RPC message kết thúc đúng một framing newline** theo SDK đang dùng, không có BOM hoặc ký tự kiểm soát bất thường.

### 19.4. Working directory và path

Nếu fixture yêu cầu đọc cấu hình/test file tương đối, working directory của process có thể khác current working directory của IDE. Nên đặt `builder.directory(...)` rõ ràng khi cần; tránh dựa vào `user.dir` vô thức.

Trong Windows, đường dẫn có dấu cách:

```text
C:\Program Files\Java\jdk-21\bin\java.exe
```

vẫn là **một argument executable** của `ProcessBuilder`; không tự chèn dấu ngoặc kép vào chuỗi path như trong shell.

## 20. Bảo mật khi chạy MCP child process trong test

Một STDIO process có quyền hệ điều hành của tài khoản chạy Host/test. Đừng nghĩ vì đây là “chỉ test” mà nó không thể đọc file hoặc gọi API thật.

### 20.1. Chính sách chạy fixture

- Chạy dưới tài khoản có đặc quyền thấp, không mount secret production.
- Chỉ dùng credentials/endpoint giả lập; tách profile integration-test.
- Không nhận `command`/`args` từ text model hoặc dữ liệu không tin cậy.
- Tránh chạy `npm install`/build/dependency resolution làm một bước startup của MCP Server nếu không cần.
- Giới hạn stdout/stderr, CPU, RAM, thời hạn và số process.
- Không tự dùng `inheritIO()`, vì stdout/stderr có thể trộn với terminal và mất khả năng kiểm chứng riêng.
- Không log đầy đủ process environment.

### 20.2. Test không được phát sinh side effect thật

Với MCP Server chỉ echo, yêu cầu này đơn giản. Khi chuyển sang Server nghiệp vụ:

1. Dùng backend test có dữ liệu cố định.
2. Disable hoặc mock những tool ghi nhạy cảm.
3. Dùng allowlist tool cho `ChatClient`.
4. Nếu test tool có side effect, dùng idempotency/test transaction/cleanup đúng business semantics.
5. Đừng retry một `tools/call` ghi chỉ vì child process mất kết nối — request có thể đã được xử lý trước khi pipe bị đóng.

### 20.3. Dữ liệu log stderr cũng có thể nhạy cảm

`stderr` được phép ghi log, nhưng **không có nghĩa được ghi access token, environment secret hay nội dung PII**. Một test harness lưu stderr cần redaction và giới hạn dung lượng khi đưa vào báo cáo CI.

## 21. Test ngừng request và cancellation qua STDIO

Trong những phiên bản MCP hỗ trợ cancellation, Client có thể gửi `notifications/cancelled` cho request đang chạy, tham chiếu đúng `requestId` trên connection đó.

```json
{"jsonrpc":"2.0","method":"notifications/cancelled","params":{"requestId":9,"reason":"Test requested cancellation"}}
```

**Đây là notification, không có response riêng.** Server có thể đã xử lý xong trước khi nhận hoặc không có cơ chế dừng tác vụ. Một bài test sâu phải phân biệt:

- Đã **gửi notification** qua pipe.
- Server đã **nhận** và ghi nhận yêu cầu hủy.
- Backend thực sự **dừng**.
- Tài nguyên được **giải phóng**.
- Với tool ghi, trạng thái nghiệp vụ cuối đã **đối soát**.

### 21.1. Hủy không có nghĩa kill toàn process

Nếu process phục vụ hai tool calls cùng lúc, hủy request A **không được** kill Server làm hỏng request B. Kill process là biện pháp escalation ở cấp connection/process sau khi xác định đúng ownership và ảnh hưởng.

### 21.2. Timeout không chứng minh chưa có side effect

Một Server có thể ghi xong đơn hàng nhưng Client không đọc được response vì child crash. Test phải ghi trạng thái `UNKNOWN` cho kết quả chưa xác minh và không tự retry thao tác ghi. Cần idempotency key/job status ở backend.

## 22. Ma trận kiểm thử STDIO theo các tình huống lỗi

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Fixture process spawn bằng lệnh đúng. | Process chạy, handshake thành công. |
| T02 | `initialize` hợp lệ. | Response đúng `id`, `protocolVersion`, capabilities. |
| T03 | `notifications/initialized` gửi. | Server không phát response cho notification. |
| T04 | `tools/list` sau initialize. | Nhận danh sách tool và schema hợp lệ. |
| T05 | `tools/call echo_text` với UTF-8 tiếng Việt. | Nhận nội dung đúng, `isError:false`. |
| T06 | Server ghi log vào stderr khi startup. | Client vẫn đọc stdout MCP hợp lệ. |
| T07 | Server ghi banner plain text vào stdout. | Test fail ngay vì protocol violation. |
| T08 | Server in một JSON log vào stdout. | Test fail vì thiếu fields JSON-RPC. |
| T09 | `redirectErrorStream(true)` được bật. | Test phát hiện log stderr làm nhiễu protocol; sửa lại false. |
| T10 | Server xuất pretty JSON nhiều dòng. | Framing/parser test phát hiện. |
| T11 | Message chứa `\n` escaped trong JSON string. | Vẫn là một frame hợp lệ, decode đúng. |
| T12 | Server trả response `id` không khớp. | Dispatcher từ chối/ghi mismatch. |
| T13 | Server gửi notification hợp lệ xen giữa responses. | Dispatcher phân loại, không coi là noise. |
| T14 | Process exit trước initialize. | Báo exit/EOF rõ ràng, cleanup. |
| T15 | Process exit khi đang trả `tools/call`. | Không giả định tool success; không hang. |
| T16 | Server không flush stdout. | Timeout hữu hạn, cleanup child. |
| T17 | Server trả JSON bị cắt giữa chừng. | Parser từ chối, không nhận partial success. |
| T18 | Server output rất lớn. | Byte limit và bounded buffer hoạt động. |
| T19 | Stderr viết nhiều hơn pipe capacity. | Async stderr drain ngăn deadlock. |
| T20 | Stderr có stack trace chứa PII/secret. | Redaction/log policy hoạt động. |
| T21 | Java command không tồn tại. | Lỗi spawn được phân biệt với MCP handshake. |
| T22 | Sai đường dẫn JAR hoặc working directory. | Ghi process stderr/exit code, không đổ cho tool. |
| T23 | Runtime JDK không tương thích bytecode. | Bắt startup/class version error. |
| T24 | Test classpath thiếu Jackson. | Process exit; chẩn đoán dependency load. |
| T25 | Spring Boot banner bật. | Test phát hiện khi banner đi stdout, không giả định tự sửa. |
| T26 | Một request bị cancel, request khác vẫn chạy. | Không kill process dùng chung vô cớ. |
| T27 | Notification cancel đến sau response. | Server/Client xử lý an toàn, không đổi kết quả đã xác minh. |
| T28 | Tool ghi timeout/crash sau backend commit. | Outcome UNKNOWN/đối soát, không retry mù. |
| T29 | Host shutdown. | STDIO child được đóng theo lifecycle, không mồ côi. |
| T30 | Force kill fallback. | Có deadline; không kill mọi Java process trên máy. |
| T31 | Hai MCP Servers cùng dùng tên tool. | Host xử lý collision, không định tuyến sai. |
| T32 | Server không quảng bá tools capability. | Host không tự giả định `tools/list` hỗ trợ. |
| T33 | Model không gọi tool dù câu trả lời đúng. | E2E test không coi đó là bằng chứng MCP hoạt động. |
| T34 | Nhiều requests đồng thời trên một STDIO connection. | Dispatcher match `id`, không đọc stdout bằng nhiều consumer. |
| T35 | JSON `error` cho unknown method. | Test phân loại protocol error đúng tầng. |
| T36 | `CallToolResult.isError=true`. | Test phân biệt business/tool error với framing. |
| T37 | Client nhận JSON có BOM/encoding không hợp lệ. | Decoder/contract test phát hiện theo policy. |
| T38 | Launch script in `echo Starting` trước Java. | Test từ chối; chuyển log sang stderr. |
| T39 | Process được chạy qua shell profile. | Xác minh profile không in stdout, ưu tiên direct executable. |
| T40 | CI chạy song song nhiều integration tests. | Các child processes có lifecycle riêng, không đụng cwd/temp paths. |

## 23. Bài thực hành: kiểm thử hai tiến trình Server sạch và nhiễu

**Bối cảnh:** Tạo một bộ test trong dự án Spring AI MCP hiện có. Dùng fixture `EchoMcpStdioServer` cho một kết nối test và MCP Server Spring Boot thật cho một kết nối khác. Không dùng API model thật trong phần kiểm chứng STDIO.

### 23.1. Các bước thực hiện

**Bước 1 — Xác định transport:** Cấu hình Spring AI Host kết nối STDIO, không dùng HTTP/SSE. Ghi rõ executable, args và test profile.

**Bước 2 — Tách kênh:** Dùng `ProcessBuilder.redirectErrorStream(false)` hoặc cấu hình tương đương. Đọc stdout bằng JSON-RPC parser, đọc stderr bằng consumer riêng.

**Bước 3 — Khởi chạy fixture:** Spawn process Java có classpath chứa fixture/Jackson. Đặt deadline initialize và chắc chắn process không in gì ra stdout trước response.

**Bước 4 — Handshake:** Gửi `initialize` với version/capabilities được test hỗ trợ. Kiểm tra response và gửi `notifications/initialized`.

**Bước 5 — Khám phá tool:** Gửi `tools/list`, xác minh chỉ có `echo_text` và input schema đúng.

**Bước 6 — Thực thi tool:** Gửi `tools/call` với `"Xin chào MCP"`, so sánh response text, `id`, `isError` và encoding.

**Bước 7 — Tạo noise:** Khởi chạy cùng fixture với `--pollute-stdout`. Test **phải thất bại** vì dòng `Starting...` không phải JSON-RPC.

**Bước 8 — Log hợp lệ:** Bật nhiều log stderr, chứng minh transport vẫn hoạt động và reader stderr không làm child treo.

**Bước 9 — Server Spring Boot thật:** Cấu hình banner off và logger stderr. Chạy như child process, kiểm tra initialize/tools/list/tools/call. Không tin chỉ nhìn log “Started application”.

**Bước 10 — Kiểm thử lỗi:** Cho Server exit trước response, crash giữa tool call, không flush và gửi JSON sai; tất cả test phải timeout hữu hạn, có diagnostic và cleanup.

**Bước 11 — Tích hợp Spring AI:** Khi wire pass, dùng MCP Client starter/SDK để khám phá `ToolCallbackProvider` và gọi callback trực tiếp, kiểm tra kết quả từ process.

**Bước 12 — E2E nếu cần:** Gắn callback đã được duyệt cho `ChatClient` với model có hỗ trợ tool calling; quan sát **lời gọi MCP thực**, không chỉ câu trả lời cuối.

**Bước 13 — Cleanup:** Đóng stdin, chờ process exit, dùng `destroy()` rồi `destroyForcibly()` nếu cần. Bảo đảm mọi stdout/stderr reader task kết thúc.

**Bước 14 — CI portability:** Chạy bộ test trên hệ điều hành/JDK mục tiêu, không phụ thuộc sleep cố định hay thư mục riêng trên máy cá nhân.

### 23.2. Tiêu chí đạt

| Tiêu chí | Bằng chứng hoàn thành |
| --- | --- |
| Spawn process thật | JUnit tạo child JVM bằng `ProcessBuilder` hoặc SDK. |
| stdout sạch | Mọi dòng là JSON-RPC MCP hợp lệ, không banner/log. |
| stderr tách | Log có thể xuất hiện mà Client vẫn handshake/gọi tool thành công. |
| Khởi tạo MCP | `initialize` + `notifications/initialized` đúng lifecycle. |
| Tool contract | `tools/list` và `tools/call` có schema/response đúng. |
| Negative tests | Có test noise, malformed JSON, exit, timeout, EOF. |
| Không deadlock | stdout/stderr được tiêu thụ, queue/bytes có giới hạn. |
| Cleanup | Child process, pipe, futures, temporary resources được dọn. |
| Portability | Không hardcode command/cwd sai OS. |
| Spring AI | Provider/ChatClient integration chỉ được đánh giá sau khi wire pass. |

## 24. Câu hỏi tự kiểm tra

**1. Vì sao `System.out.println("Server ready")` có thể làm MCP Client lỗi?**

Vì STDIO dùng stdout làm kênh giao thức JSON-RPC. Dòng plain text không phải MCP message, phá quá trình parse/handshake.

**2. Nếu Server vẫn cần log, ghi ở đâu?**

Ghi qua **stderr** hoặc logging sink riêng không trộn vào stdout. Vẫn cần redact secret/PII và giới hạn kích thước log.

**3. `redirectErrorStream(true)` có giúp tránh treo do stderr pipe đầy không?**

Nó có thể trộn hai stream để chỉ cần một consumer, nhưng đối với MCP STDIO, điều đó **làm hỏng kênh protocol** nếu stderr có log. Cần đọc stderr riêng thay vì merge.

**4. MCP STDIO có dùng `Content-Length` như một số giao thức JSON-RPC khác không?**

Không theo framing STDIO MCP được mô tả trong bài. Mỗi message là một dòng JSON-RPC, phân cách bằng newline.

**5. Vì sao cần chạy một process riêng trong integration test?**

Để test đúng command/args, working directory, environment, stdin/stdout/stderr pipes, buffering, exit code và lifecycle cleanup — những thứ unit test gọi Java method trực tiếp không thấy.

**6. Process `isAlive()` trả true đã đủ chứng minh initialize xong chưa?**

Chưa. Cần nhận response `initialize` hợp lệ, kiểm tra version/capabilities và tiếp tục discovery.

**7. Một dòng JSON log `{"level":"INFO"}` trên stdout có hợp lệ không?**

Không. Đây là JSON đúng cú pháp nhưng **không phải JSON-RPC 2.0/MCP message**.

**8. Vì sao không dùng hai thread cùng đọc stdout?**

Vì bytes/lines có thể bị phân chia khiến response mất hoặc hỏng. Nên có một reader duy nhất và dispatcher theo `id`/`method`.

**9. Nếu JUnit timeout, child process có tự chắc chắn bị kill không?**

Không. Test phải có `finally`/resource ownership để đóng stdin/streams, chờ exit và terminate theo deadline.

**10. Một response UTF-8 có newline trong text có phải tách thành hai message không?**

Không nếu serializer encode newline bằng escape `\n` trong JSON string. Newline vật lý chỉ dùng ngăn các JSON-RPC messages.

**11. Nếu Server exit code 0 trước khi trả `tools/list`, có coi test thành công không?**

Không. Response cần thiết chưa nhận được; đây là EOF/transport failure dù exit code 0.

**12. `tools/list` đúng nhưng `tools/call` có `isError=true`, nguyên nhân luôn là stdout nhiễu?**

Không. Tool execution error là một tầng khác; transport có thể hoàn toàn hợp lệ.

**13. Nếu response của request 2 đến trước response request 1 thì sao?**

Trong hệ hỗ trợ concurrency, dispatcher phải ghép response theo **`id`**, không chỉ dựa trên vị trí dòng.

**14. Dùng model thật để hỏi và nhận đúng câu trả lời có chứng minh STDIO sạch không?**

Không. Model có thể trả lời mà không gọi tool hoặc dựa vào ngữ cảnh. Cần wire contract test và quan sát lời gọi MCP thực.

**15. Khi một request MCP bị cancel, có nên kill Server process dùng chung không?**

Không mặc định. Hủy đúng request bằng cơ chế giao thức khi hỗ trợ; process termination là escalation có đánh giá ảnh hưởng tới request khác.

**16. Vì sao stderr cần được đọc đồng thời với stdout?**

Vì stderr pipe có thể đầy và làm Server bị block, khiến Host chờ stdout vô hạn dù protocol code không sai.

**17. Nếu Spring Boot banner đã tắt, stdout chắc chắn sạch?**

Không. Logger, thư viện, script launcher, exception hoặc shutdown hook vẫn có thể in stdout. Phải đo/kiểm tra **toàn bộ kênh**.

**18. Khi test nhận một JSON-RPC notification xen giữa responses, có phải stdout bị nhiễu?**

Không. Notification JSON-RPC hợp lệ là thông điệp giao thức; test cần phân loại thay vì mặc định dòng nào không có `id` cũng sai.

---

**Ghi nhớ:** Kiểm thử MCP STDIO với Spring AI phải kiểm tra **một tiến trình con thật và cả ba pipe**. `stdin` nhận JSON-RPC từ Client; `stdout` chỉ chứa **các thông điệp JSON-RPC hợp lệ, mỗi message một dòng UTF-8**; `stderr` dành cho log/chẩn đoán. Bắt đầu từ **spawn → initialize → tools/list → tools/call → failure injection → cleanup**, dùng một stdout reader/dispatcher, stderr drain riêng, timeout hữu hạn và process lifecycle có chủ sở hữu. Nếu Server in banner/log ra stdout, hãy sửa nguồn ghi log — **không bỏ qua dòng lỗi, không merge stderr vào stdout và không che lỗi bằng cách chuyển transport**. Chỉ sau khi wire contract đạt mới kết luận phần tích hợp `ToolCallbackProvider`/`ChatClient` hoạt động ổn định.

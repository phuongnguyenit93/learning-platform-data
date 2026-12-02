# Khám phá và gọi công cụ bằng MCP Inspector tương thích

## Mục tiêu và bối cảnh

**MCP Inspector** là công cụ giúp người phát triển kết nối, khám phá và kiểm thử một **Model Context Protocol (MCP) Server** mà chưa cần tích hợp mô hình ngôn ngữ. Trong chương **Xây dựng MCP Server đầu tiên qua STDIO**, Inspector đóng vai một **MCP Client để chẩn đoán**: nó khởi chạy tiến trình Spring AI MCP Server, đàm phán giao thức, xem các tools/resources/prompts được công bố và thực hiện thử `tools/call` với tham số cụ thể.

Sau bài học, bạn có thể:

1. Giải thích cách Inspector UI, local proxy, tiến trình server và pipe STDIO phối hợp.
2. Tạo một Spring AI MCP Server tối giản với tool và JSON input schema rõ ràng.
3. Kết nối Inspector tương thích, kiểm tra `initialize`, `tools/list` và gọi tool bằng `tools/call`.
4. Xác định lỗi ở tầng khởi chạy tiến trình, stdout, protocol, schema hay nghiệp vụ.
5. Kiểm thử công cụ an toàn, kể cả trường hợp sai tham số hoặc cần quyền truy cập.
6. Ghi lại bằng chứng tương thích trước khi đưa MCP Client vào `ChatClient`.

> **Lưu ý phiên bản:** Spring AI, MCP Java SDK, MCP Inspector và MCP protocol có thể thay đổi độc lập. Tên starter/property và các bước UI bên dưới là mẫu thường gặp; hãy đối chiếu tài liệu **đúng phiên bản đang chạy**. Các JSON-RPC response được trình bày để giải thích hợp đồng, không phải log đã thu thập từ một lần chạy thực tế. Inspector không bảo đảm tương thích với mọi bản server chỉ vì cả hai cùng có chữ “MCP”.

## 1. Vai trò của Inspector trong kết nối STDIO

**STDIO transport** là cách client và server trao đổi thông điệp MCP qua **stdin/stdout của một tiến trình**. Nó không tạo HTTP endpoint và không cần `server.port`. Khi dùng Inspector, thành phần proxy/runtime cục bộ của Inspector có thể thực hiện lệnh `java -jar ...` để chạy server và truyền dữ liệu qua pipes. Giao diện browser chỉ là lớp điều khiển phía trên proxy.

~~~mermaid
flowchart LR
    Dev["Người phát triển"] --> UI["MCP Inspector UI"]
    UI <-->|"Kết nối local"| Proxy["Inspector proxy / runtime"]
    Proxy -->|"Khởi chạy java -jar"| Server["Spring AI MCP Server"]
    Proxy -->|"JSON-RPC qua stdin"| Server
    Server -->|"JSON-RPC qua stdout"| Proxy
    Server -.->|"Log trên stderr"| Logs["Terminal / log"]
    Server --> Tool["ToolCallbackProvider"]
~~~

Ba ranh giới quan trọng:

- **Inspector UI ↔ proxy local:** giao diện và cơ chế truy cập proxy do bản Inspector đang sử dụng quy định. Có thể cần URL chứa token hoặc cấu hình cho phép phiên UI truy cập proxy.
- **Proxy ↔ server STDIO:** một đầu chạy Java child process, sau đó gửi/nhận thông điệp MCP. Không nhập URL HTTP của server vào chế độ STDIO.
- **MCP Server ↔ nghiệp vụ:** Spring AI chuyển `tools/call` thành lời gọi tool; service nghiệp vụ chịu trách nhiệm validate, phân quyền, truy vấn dữ liệu và trả kết quả.

Inspector chỉ là client để thử trực tiếp giao thức. Nó **không cần ChatClient hoặc khóa API của model** cho phép thử một tool thuần MCP. Khi Inspector gọi thành công tool, điều đó chứng minh đường giao thức hoạt động; cách model lựa chọn tool là một chủ đề khác.

## 2. Chuẩn bị môi trường

| Thành phần | Mục đích | Kiểm tra |
| --- | --- | --- |
| Java/JDK tương thích Spring Boot và Spring AI đã chọn | Chạy server JAR | `java -version` |
| Maven hoặc Maven Wrapper | Đóng gói ứng dụng Java | `mvn -version` hoặc wrapper của dự án |
| Node.js, npm, npx tương thích Inspector | Chạy MCP Inspector | `node --version`, `npm --version` |
| Browser local và terminal | Truy cập UI/quan sát log Inspector | Mở URL Inspector cung cấp |
| Spring AI MCP Server có tool đã đăng ký | Đối tượng để khám phá và thử | Server khởi động và có thể hoàn tất MCP handshake |

Hãy khóa Spring AI BOM, Spring Boot và JDK thành một bộ tương thích trước khi tạo ứng dụng. Với Inspector, cố định một phiên bản đã thử trong quy trình kiểm thử lặp lại để tránh giao diện hoặc hành vi mới làm sai kết quả so sánh.

### 2.1. Dependency cho MCP Server STDIO

Trong họ Spring AI starter, phụ thuộc thường gặp cho MCP Server độc lập qua STDIO là:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
~~~

Đây là **một dependency trong POM đã khai báo Spring AI BOM**, không phải POM hoàn chỉnh. Không thêm starter HTTP WebMVC/WebFlux chỉ vì cần Inspector kiểm thử STDIO. Nếu đang dùng phiên bản Spring AI khác, hãy xác nhận đúng artifact và cơ chế auto-configuration của nhánh đó.

### 2.2. Cấu hình Spring Boot

Ví dụ `src/main/resources/application.yml`:

~~~yaml
spring:
  application:
    name: packing-mcp
  main:
    web-application-type: none
    banner-mode: off
  ai:
    mcp:
      server:
        enabled: true
        name: packing-mcp
        version: 1.0.0
        type: SYNC
        stdio: true
        capabilities:
          tool: true
          resource: false
          prompt: false
~~~

Mục đích là bật MCP Server đồng bộ có tools, chạy như ứng dụng không có HTTP server và sử dụng STDIO. Những property như `stdio`, `type`, `capabilities` có thể khác theo phiên bản; phải xác nhận qua Spring AI documentation và quan sát phản hồi `initialize` thay vì chỉ tin rằng YAML đã được bind.

**Không nhầm** `version: 1.0.0` trong metadata của server với `protocolVersion` của MCP. Phiên bản giao thức được trao đổi ở bước `initialize` và phải được hai phía hỗ trợ.

### 2.3. STDOUT sạch là yêu cầu của giao thức

Với STDIO, mọi dữ liệu do server ghi ra **stdout** phải là thông điệp giao thức hợp lệ. Dòng banner Spring Boot, log `INFO`, `System.out.println` hoặc stacktrace bất kỳ có thể khiến Inspector cố parse log như JSON-RPC và kết nối thất bại.

`spring.main.banner-mode: off` chỉ tắt banner. Logback console appender thông thường còn có thể viết ra stdout; nên cấu hình chuyển log application sang **stderr**. Ví dụ nội dung `src/main/resources/logback-spring.xml` trong dự án thực hành:

~~~xml
<configuration>
    <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.err</target>
        <encoder>
            <pattern>%d{HH:mm:ss.SSS} %-5level %logger{32} - %msg%n</pattern>
        </encoder>
    </appender>
    <root level="INFO">
        <appender-ref ref="STDERR"/>
    </root>
</configuration>
~~~

Cấu hình này chuyển các log do Logback quản lý sang stderr. Vẫn phải kiểm tra những thư viện tự ghi trực tiếp ra stdout. Phản hồi giao thức MCP phải tiếp tục đi qua stdout, không chuyển tất cả output sang stderr.

## 3. Tạo công cụ đầu tiên để kiểm tra

Ta sẽ xây tool **`calculate_boxes`**: tính số thùng tối thiểu để chứa một số lượng món hàng, mỗi thùng có sức chứa xác định. Tool thuần tính toán giúp xác minh khả năng khám phá, binding JSON và kết quả mà không cần kết nối database hoặc cấp quyền tác động đến dữ liệu thật.

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class PackingTools {

    @Tool(name = "calculate_boxes",
          description = "Tính số thùng tối thiểu để đóng gói hàng")
    public String calculateBoxes(
            @ToolParam(description = "Số món hàng, từ 1 đến 10000")
            int itemCount,
            @ToolParam(description = "Sức chứa mỗi thùng, từ 1 đến 10000")
            int itemsPerBox) {

        if (itemCount < 1 || itemCount > 10_000) {
            throw new IllegalArgumentException(
                    "itemCount phải nằm trong khoảng 1..10000");
        }
        if (itemsPerBox < 1 || itemsPerBox > 10_000) {
            throw new IllegalArgumentException(
                    "itemsPerBox phải nằm trong khoảng 1..10000");
        }

        int boxes = (itemCount + itemsPerBox - 1) / itemsPerBox;
        return "Cần " + boxes + " thùng.";
    }
}
~~~

Spring AI MCP Server cần một provider đăng ký callback từ phương thức đã đánh dấu `@Tool`:

~~~java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class McpToolConfiguration {

    @Bean
    ToolCallbackProvider packingCallbacks(PackingTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
~~~

Hai lớp cần nằm trong vùng component scan của Spring. Với Spring AI/MCP Java SDK có API đăng ký tool khác, sử dụng provider tương đương của **đúng phiên bản**. Nếu ứng dụng chạy nhưng `tools/list` rỗng, nguyên nhân hay gặp là đăng ký bean, component scan hoặc auto-configuration chứ không phải do Inspector “không hiểu” phép tính.

### 3.1. JSON input schema mà client cần nhìn thấy

Một mô tả tool hợp lệ gồm tên, mô tả và schema tham số. Ví dụ rút gọn:

~~~json
{
  "name": "calculate_boxes",
  "description": "Tính số thùng tối thiểu để đóng gói hàng",
  "inputSchema": {
    "type": "object",
    "properties": {
      "itemCount": {
        "type": "integer",
        "description": "Số món hàng, từ 1 đến 10000"
      },
      "itemsPerBox": {
        "type": "integer",
        "description": "Sức chứa mỗi thùng, từ 1 đến 10000"
      }
    },
    "required": ["itemCount", "itemsPerBox"]
  }
}
~~~

Schema thực tế do tool adapter tạo có thể chứa thêm metadata, `title` hoặc cấu trúc chi tiết khác. Điều cần kiểm tra là **tên tool đúng, hai trường thuộc kiểu integer và cả hai đều bắt buộc**. Nếu schema chỉ kiểm tra kiểu mà chưa có giới hạn `minimum`, phần code nghiệp vụ vẫn chặn giá trị `0` hoặc âm.

## 4. Đóng gói server và chạy Inspector

Giả sử ứng dụng Spring Boot đã được đóng gói thành executable JAR tại `target/packing-mcp-0.0.1-SNAPSHOT.jar`. Tên file chỉ là minh họa; phải dùng file JAR thực tế của dự án.

Nếu dự án có Maven Wrapper, lệnh đóng gói trên Windows PowerShell:

~~~powershell
.\mvnw.cmd -DskipTests package
~~~

Trên Linux/macOS, dùng lệnh wrapper tương ứng `./mvnw -DskipTests package`. Trong bước viết bài này, đó là lệnh **hướng dẫn người học tự chạy**, không phải kết quả thực thi đã được xác nhận.

### 4.1. Khởi động Inspector với server qua STDIO

Lệnh CLI thường gặp của MCP Inspector:

~~~powershell
npx @modelcontextprotocol/inspector java -jar ./target/packing-mcp-0.0.1-SNAPSHOT.jar
~~~

Ở các bản hỗ trợ cú pháp trên, thành phần sau tên package Inspector là **command** và **arguments** cho tiến trình MCP Server, không phải endpoint HTTP và cũng không phải một method JSON-RPC.

Để kiểm thử hồi quy nhất quán, thay bằng phiên bản Inspector đã chốt:

~~~powershell
# Đổi VERSION_DA_KIEM_TRA thành một phiên bản phát hành npm có thật.
npx @modelcontextprotocol/inspector@VERSION_DA_KIEM_TRA java -jar ./target/packing-mcp-0.0.1-SNAPSHOT.jar
~~~

Lần đầu, `npx` có thể cần tải package qua mạng. Nếu JAR nằm ở đường dẫn có dấu cách, đặt toàn bộ đường dẫn đó trong dấu nháy kép. Bảo đảm Java runtime, working directory và biến môi trường mà child process sử dụng đúng với nơi Inspector được khởi chạy.

Inspector sẽ cung cấp địa chỉ truy cập giao diện và các thông tin phiên/proxy tương ứng. **Sử dụng địa chỉ/token in ra từ phiên Inspector đang chạy**, không tự đoán port giao diện hay tắt xác thực proxy. Port UI/proxy (nếu có) khác với port MCP Server; server STDIO không cần mở HTTP port.

### 4.2. Kiểm tra kết nối trong giao diện Inspector

Giao diện thay đổi tùy phiên bản, nhưng quy trình là:

1. Chọn transport **STDIO**.
2. Kiểm tra command là `java`, arguments gồm `-jar` và đúng đường dẫn JAR nếu UI yêu cầu điền riêng.
3. Nếu lệnh CLI đã truyền command, xác nhận UI dùng lại cấu hình đó; tránh khởi chạy thêm một bản server không chủ đích.
4. Nhấn **Connect** hoặc thao tác tương đương.
5. Quan sát thông tin server, capabilities và status; khi có lỗi, xem terminal của Inspector và stderr của server.

**Không khởi chạy JAR thủ công trước rồi chờ Inspector “kết nối vào” stdin/stdout của một tiến trình không do nó quản lý**, trừ khi bạn có cơ chế kết nối pipes được hỗ trợ rõ ràng. Cách thường gặp là Inspector proxy **tự khởi chạy** JAR với command đã khai báo.

## 5. Bước khởi tạo: `initialize` và capabilities

Sau khi kết nối STDIO, Inspector đóng vai MCP Client và thực hiện lifecycle khởi tạo. Một request JSON-RPC minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "mcp-inspector",
      "version": "example"
    }
  }
}
~~~

Với server hỗ trợ tools, phản hồi có thể là:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": false
      }
    },
    "serverInfo": {
      "name": "packing-mcp",
      "version": "1.0.0"
    }
  }
}
~~~

Sau khi hoàn tất đàm phán, client gửi thông báo:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
~~~

**Phiên bản `2025-06-18` chỉ được chọn để minh họa dạng JSON.** Inspector và Spring AI có thể đàm phán phiên bản khác mà chúng cùng hỗ trợ. Đừng tự sửa thông điệp phiên bản trên wire nếu không hiểu cơ chế của SDK; hãy chọn bộ Inspector, Spring AI/MCP Java SDK có điểm giao protocol.

| Thành phần trong handshake | Ý nghĩa |
| --- | --- |
| `protocolVersion` | Phiên bản hợp đồng giao thức mà phiên kết nối sử dụng |
| `clientInfo` | Metadata ứng dụng Inspector/client |
| `serverInfo` | Metadata server Spring AI; giúp nhận ra JAR/ứng dụng đang chạy |
| `capabilities.tools` | Server hỗ trợ nhóm thao tác tools |
| `tools.listChanged` | Nếu được công bố `true` thì server có thể phát thông báo thay đổi catalog tương ứng |

**Có `capabilities.tools` không có nghĩa đã có một tool được đăng ký.** Muốn biết danh sách tool cụ thể, client phải gọi `tools/list`. Inspector thường tự quản lý bước `initialize` và `notifications/initialized`; người học không cần gửi handshake lại mỗi lần bấm gọi tool.

## 6. Khám phá bằng `tools/list`

Sau khi Inspector kết nối:

1. Mở mục **Tools**.
2. Chọn **List Tools**, **Refresh** hoặc thao tác liệt kê tương ứng của bản UI.
3. Tìm công cụ **`calculate_boxes`**.
4. Mở mô tả và kiểm tra `inputSchema`, đặc biệt tên và kiểu dữ liệu hai tham số.
5. Nếu Inspector cho phép xem raw messages, đối chiếu nội dung với hợp đồng JSON-RPC.

Request tương ứng:

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
~~~

Response rút gọn:

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "calculate_boxes",
        "description": "Tính số thùng tối thiểu để đóng gói hàng",
        "inputSchema": {
          "type": "object",
          "properties": {
            "itemCount": {"type": "integer"},
            "itemsPerBox": {"type": "integer"}
          },
          "required": ["itemCount", "itemsPerBox"]
        }
      }
    ]
  }
}
~~~

Nếu kết quả rỗng, không nên vội sửa câu lệnh prompt hay tích hợp ChatClient. Kiểm tra lại bean `ToolCallbackProvider`, annotation `@Tool`, package component scan, feature capabilities và lỗi khởi động. Nếu danh sách nhiều trang, MCP cho phép một số method list dùng `cursor`/`nextCursor`; client phải xử lý đủ trang khi server thực sự phân trang.

Server có thể công bố khả năng thay đổi danh sách tools thông qua `listChanged`. Trong trường hợp có notification `notifications/tools/list_changed`, làm mới catalog trước khi thử tool mới hoặc schema đã thay đổi. Thông báo và cơ chế refresh phụ thuộc capabilities phiên hiện tại.

## 7. Gọi công cụ bằng `tools/call`

Trong Inspector, chọn `calculate_boxes` và nhập:

| Tên trường | Giá trị ví dụ | Kiểu JSON |
| --- | ---: | --- |
| `itemCount` | 23 | Integer |
| `itemsPerBox` | 10 | Integer |

Nhấn **Call Tool**. Nội dung truyền qua STDIO tương ứng:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "calculate_boxes",
    "arguments": {
      "itemCount": 23,
      "itemsPerBox": 10
    }
  }
}
~~~

Với 23 món và sức chứa 10 món mỗi thùng, kết quả là **3 thùng**. Một response MCP hợp lệ có thể có dạng:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Cần 3 thùng."
      }
    ],
    "isError": false
  }
}
~~~

Adapter Spring AI có thể thêm metadata hoặc thể hiện content khác theo phiên bản. Kiểm tra **tên tool đúng, tham số được bind, kết quả là 3 thùng và không có lỗi**. Trường `isError` có thể bị lược khi thành công, tùy server.

### 7.1. Sơ đồ tương tác

~~~mermaid
sequenceDiagram
    participant User as Người thử nghiệm
    participant Insp as MCP Inspector
    participant Server as Spring AI MCP Server
    User->>Insp: Connect với STDIO command
    Insp->>Server: initialize
    Server-->>Insp: protocolVersion + tools capability
    Insp->>Server: notifications/initialized
    Insp->>Server: tools/list
    Server-->>Insp: calculate_boxes + inputSchema
    User->>Insp: itemCount=23, itemsPerBox=10
    Insp->>Server: tools/call(calculate_boxes)
    Server-->>Insp: "Cần 3 thùng."
    Insp-->>User: Hiển thị content
~~~

Inspector gọi trực tiếp tool mà không cần LLM. Khi kết nối `ChatClient` sau này, model sẽ chọn tool và MCP Client sẽ thực thi qua cùng method `tools/call`; đó là bước tích hợp riêng.

## 8. Kiểm thử lỗi đầu vào có chủ đích

Đừng chỉ kiểm tra happy path. Cùng một tool có thể phân biệt lỗi schema, binding và business:

| Trường hợp | `itemCount` | `itemsPerBox` | Kỳ vọng |
| --- | ---: | ---: | --- |
| Hợp lệ | 23 | 10 | 3 thùng |
| Chia hết | 20 | 10 | 2 thùng |
| Một món | 1 | 10 | 1 thùng |
| Sức chứa bằng 0 | 10 | 0 | Từ chối có kiểm soát |
| Số hàng âm | -2 | 10 | Từ chối có kiểm soát |
| Vượt giới hạn | 10001 | 10 | Từ chối có kiểm soát |
| Sai kiểu dữ liệu | "abc" | 10 | Binding/schema lỗi |
| Thiếu field | 10 | Không gửi | Báo thiếu tham số bắt buộc |
| Không có tool | Gọi `does_not_exist` | — | Báo tool không tồn tại |

Một lỗi business trong tool có thể được biểu diễn:

~~~json
{
  "jsonrpc": "2.0",
  "id": 4,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "itemsPerBox phải nằm trong khoảng 1..10000"
      }
    ],
    "isError": true
  }
}
~~~

Đây là ví dụ *dạng lỗi tool có thể trả*, không phải lời hứa rằng exception trong ví dụ Java sẽ tự động được Spring AI chuyển đúng JSON này. Tùy SDK và error handler, bạn có thể thấy lỗi protocol khác hoặc kết quả tool dạng khác. Phải kiểm tra response thực tế.

### 8.1. Ba lớp lỗi phải phân biệt

- **Process/transport:** JAR không chạy, EOF, connection tới proxy thất bại, stdout bị nhiễu khiến Inspector không đọc được thông điệp MCP.
- **JSON-RPC:** ví dụ lỗi parse `-32700`, method chưa có `-32601`, tham số không hợp lệ `-32602` khi server trả ở tầng RPC.
- **Tool execution:** method `tools/call` có thật nhưng công cụ xử lý lỗi, có thể có `isError: true` trong response.

**Tên tool không tồn tại không nhất thiết là lỗi `-32601`**: mã đó có ý nghĩa *method JSON-RPC không tìm thấy*. Tên tool thuộc tham số của method `tools/call` đã tồn tại; cách adapter biểu diễn lỗi tên tool phụ thuộc implementation.

## 9. Tương thích phiên bản: cần kiểm chứng những gì?

MCP Inspector tương thích với server khi **runtime**, **transport**, **giao thức** và **hợp đồng tool** cùng hoạt động được. Chỉ chạy được hai chương trình chưa đủ chứng minh tương thích end-to-end.

| Lớp | Inspector cần đáp ứng | Spring AI MCP Server cần đáp ứng | Dấu hiệu đúng |
| --- | --- | --- | --- |
| Runtime | Node/npm phù hợp package Inspector | JVM phù hợp Spring Boot/Spring AI | Hai tiến trình khởi động |
| STDIO transport | Spawn command và đọc/ghi pipes | STDIN/STDOUT dùng đúng framing | Không có parse/EOF error |
| Lifecycle | Thực hiện initialize/initialized | Chọn protocolVersion hỗ trợ | Handshake hoàn tất |
| Capabilities | Biết liệt kê tool | Server quảng bá tools và có provider | `tools/list` trả catalog |
| Tool schema | Gửi JSON arguments đúng tên/kiểu | Adapter bind và validate được | `tools/call` cho kết quả đúng |
| Catalog đổi | Inspector có refresh tương ứng | Server thông báo theo capability | Client tải lại khi cần |
| Bảo mật | UI/proxy local được bảo vệ | Server kiểm quyền theo trust model | Không thực thi trái quyền |

Nếu Inspector mới hơn Spring AI MCP Server, **không mặc nhiên lỗi**: phiên vẫn có thể hoạt động nếu hai bên đàm phán được một `protocolVersion` chung và chỉ sử dụng các method được hỗ trợ. Ngược lại, nếu một bên đòi một tính năng không có trong giao thức/extension mà server triển khai, sẽ phải thay phiên bản, giới hạn tính năng hoặc chọn phương án tương thích.

### 9.1. Thứ tự xử lý khi báo không tương thích

1. Ghi lại phiên bản Node, Inspector, Java, Spring Boot, Spring AI và MCP Java SDK của bộ đang thử.
2. Kiểm tra STDIO command, stderr và stdout trước; nhiều “lỗi MCP” thực tế là JAR không chạy hoặc log làm nhiễu pipes.
3. Kiểm tra kết quả `initialize`, đặc biệt `protocolVersion`. Nếu không có phiên bản chung, dùng bộ SDK/Inspector đã được kiểm chứng.
4. Kiểm tra server capabilities, xác nhận tools được hỗ trợ.
5. Gọi `tools/list` và đối chiếu tool name, schema, pagination.
6. Thử `tools/call` với tham số hợp lệ và sai; ghi lại lớp lỗi thực tế.
7. Cố định bộ phiên bản sau khi thành công để tái lập trong CI hoặc tài liệu vận hành.

## 10. Lỗi thường gặp khi dùng Inspector trên STDIO

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy Java/JAR | `java` không thuộc PATH hoặc sai đường dẫn | Kiểm tra runtime và đường dẫn từ môi trường của Inspector |
| Tiến trình thoát sớm | JAR không executable, thiếu dependency, Spring context lỗi | Kiểm tra stderr, cấu hình đóng gói Spring Boot |
| Inspector báo parse error ngay khi Connect | Spring Boot banner/log ghi ra stdout | Tắt banner và chuyển log sang stderr |
| Kết nối đứt giữa chừng | Child process chết, EOF, lỗi proxy | Xem stderr và tình trạng tiến trình |
| Không có serverInfo | `initialize` không hoàn tất | Kiểm protocolVersion và transport |
| Có capability tools nhưng danh sách trống | Thiếu bean callback, sai component scan | Kiểm đăng ký `@Tool` và `ToolCallbackProvider` |
| Form nhập tham số sai | Schema do adapter tạo không đúng hoặc UI cần refresh | Kiểm raw `tools/list` và version |
| Tool chạy nhưng kết quả sai | Binding args sai, phép tính/business logic lỗi | So input raw và code, test trường hợp chuẩn |
| Tool treo hoặc quá thời gian | Blocking I/O, deadlock, timeout chưa đúng | Đo thời gian thực thi, kiểm downstream |
| Browser mở nhưng Connect không được | Proxy local/token/port chưa đúng | Sử dụng URL, token và chỉ dẫn của chính Inspector |
| Hai lần chạy Inspector gây nhầm | Port Inspector bị chiếm hoặc mở nhiều child processes | Kiểm phiên đang hoạt động và đóng đúng phiên cũ |
| Lỗi do khác transport | Dùng URL Streamable HTTP với chế độ STDIO | Chọn đúng transport và thông tin kết nối |

Phương pháp gỡ lỗi hiệu quả là đi **từ ngoài vào trong**: Inspector UI/proxy → process STDIO → MCP handshake → tools/list → tools/call → code nghiệp vụ. Đừng sửa source tool nếu còn chưa nhận được response `initialize`.

### 10.1. Kiểm tra stdout và stderr

Với STDIO, log sinh ra trên stdout có thể trở thành một dòng mà Inspector cố đọc như JSON-RPC. Nên tránh mọi dòng kiểu `Started application...` hoặc `INFO ...` trên stdout. Các thông điệp MCP là JSON-RPC được transport STDIO đóng khung theo quy tắc phiên bản của SDK (thường là từng JSON message trên một dòng); không tự đưa `Content-Length` của một transport khác vào STDIO.

Để chẩn đoán, ưu tiên log stderr có mức độ vừa đủ, tập trung vào lifecycle và tool name; không ghi access token, dữ liệu nhạy cảm hoặc arguments của người dùng nếu không có nhu cầu đã kiểm soát.

## 11. Phân quyền và an toàn khi gọi tool thật

Tool tính toán `calculate_boxes` chỉ thay đổi dữ liệu trong bộ nhớ cục bộ; việc gọi thử tương đối đơn giản. Với tool có side effect như `approve_refund` hoặc tool đọc dữ liệu khách hàng, nhấn **Call Tool** trong Inspector **có thể thực thi nghiệp vụ thật**.

Trước khi chuyển sang công cụ sản xuất:

1. Dùng môi trường test, dữ liệu kiểm thử và account/service identity có phạm vi quyền tối thiểu.
2. Xác định **trust boundary của STDIO**: tiến trình server chạy dưới quyền tài khoản hệ điều hành/child process, không tự có một HTTP principal khác nhau cho mỗi lần bấm tool.
3. Kiểm quyền thực thi tool và quyền trên tài nguyên cụ thể ở phía server nếu nghiệp vụ yêu cầu; không tin vào `userId` hoặc `tenantId` do form Inspector/model tự truyền.
4. Không đưa bí mật vào command line, stdout hoặc tài liệu chụp màn hình nếu không cần; đưa secret qua cơ chế môi trường/secret manager an toàn và đúng quyền.
5. Nếu sau này phục vụ nhiều user qua Streamable HTTP, bổ sung TLS, xác thực token/ủy quyền theo request và ràng buộc tenant ở service.

### 11.1. Trường hợp không thể kiểm trực tiếp trong Inspector STDIO đơn giản

Với nghiệp vụ `get_order_status(orderId)`, muốn chứng minh không truy cập chéo tenant:

~~~text
Actor A / tenant A + orderId=ORD-A1
    -> Cho phép nếu actor có orders:read và sở hữu quyền truy cập ORD-A1

Actor A / tenant A + orderId=ORD-B1
    -> Từ chối vì ORD-B1 thuộc tenant B

Thu hồi scope orders:read
Actor A + orderId=ORD-A1
    -> Lời gọi sau phải bị từ chối, kể cả đã thấy tool trong tools/list
~~~

Một STDIO pipe với một child process thường không tự mô phỏng được nhiều principal. Để kiểm thử quyền theo từng user, bạn cần **fixture xác thực đáng tin cậy** hoặc một transport và cơ chế identity hỗ trợ phân biệt các request. Không thể coi việc thêm field `userId` trong arguments là xác thực thật.

## 12. Bài thực hành hoàn chỉnh

**Yêu cầu:** Công bố `calculate_boxes(itemCount, itemsPerBox)` qua Spring AI MCP Server STDIO. Sử dụng MCP Inspector để phát hiện tool, gọi thử trường hợp hợp lệ và lỗi đầu vào, sau đó ghi lại bằng chứng tương thích.

### Các bước

1. **Chuẩn bị:** chọn JDK, Spring Boot và Spring AI BOM tương thích; cài Node/npm có thể chạy phiên bản Inspector đã chọn.
2. **Tạo server:** thêm starter MCP Server STDIO; cấu hình `spring.ai.mcp.server`, tắt web application/banner và bảo đảm stdout sạch.
3. **Đăng ký tool:** triển khai `PackingTools` và `MethodToolCallbackProvider` theo API của Spring AI đang dùng.
4. **Đóng gói:** tạo executable JAR, xác nhận đường dẫn thực.
5. **Kết nối:** chạy Inspector với `java -jar`, đặt STDIO, mở UI và nhấn Connect.
6. **Khám phá:** kiểm `initialize` thành công; ở Tools liệt kê `calculate_boxes` cùng JSON schema.
7. **Gọi hợp lệ:** nhập 23 và 10, nhận kết quả 3 thùng.
8. **Gọi không hợp lệ:** thử số 0, âm, sai kiểu và thiếu tham số; xác định lỗi ở tầng nào.
9. **Thử lỗi khởi chạy:** dùng đường dẫn JAR sai trong môi trường test, kiểm Inspector báo lỗi có thể chẩn đoán; sau đó khôi phục đúng.
10. **Đối chiếu version:** ghi phiên bản Inspector, Spring AI, SDK, Java, `protocolVersion` và kết quả để tái hiện.

### Phiếu kiểm thử

| Test | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | Connect qua STDIO | Nhận `serverInfo.name=packing-mcp` |
| T02 | `tools/list` | Có `calculate_boxes`, hai tham số integer bắt buộc |
| T03 | `calculate_boxes(23, 10)` | `Cần 3 thùng.` |
| T04 | `calculate_boxes(20, 10)` | `Cần 2 thùng.` |
| T05 | `calculate_boxes(10, 0)` | Từ chối có kiểm soát |
| T06 | Không gửi `itemsPerBox` | Lỗi input/binding |
| T07 | Chuyển log qua stderr | Inspector không gặp parse error do log |
| T08 | Đường dẫn JAR sai | Lỗi startup rõ ràng, không có kết quả giả |
| T09 | Protocol version tương thích | Handshake hoàn tất |

**Tiêu chí hoàn thành:** Inspector khởi chạy được MCP Server qua STDIO, danh sách tools phản ánh đúng công cụ đã đăng ký, `tools/call` trả phép tính đúng, đầu vào không hợp lệ bị xử lý và log không phá giao thức. Đây là tiền đề để đưa tool vào MCP Client và `ChatClient`.

## 13. Ghi nhớ

- **Inspector kiểm tra trực tiếp hợp đồng MCP**, không cần model hoặc ChatClient để gọi một tool.
- Trong STDIO, **Inspector proxy là bên quản lý tiến trình**, giao tiếp JSON-RPC qua stdin/stdout; log cần ở stderr.
- **`initialize`** xác nhận phiên bản và capabilities; **`tools/list`** cho biết tool và input schema; **`tools/call`** thực thi tool với arguments.
- **Có capability tools không đảm bảo có tool đăng ký**, và **thấy tool không đảm bảo có quyền thực thi**.
- Phân loại lỗi theo **UI/proxy, process/transport, JSON-RPC, input/binding và business** trước khi sửa code.
- Chỉ kết luận tương thích khi đã chạy thành công handshake, liệt kê và gọi tool trên bộ version thực tế.
- Khi chuyển từ demo STDIO sang ứng dụng AI có nhiều người dùng, **server luôn phải kiểm tra quyền theo danh tính và tài nguyên của request**.

**Nguồn tra cứu khi triển khai:** MCP Inspector — https://github.com/modelcontextprotocol/inspector; MCP Specification — https://modelcontextprotocol.io/specification; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html. Luôn dùng tài liệu tương ứng với phiên bản đã chọn.

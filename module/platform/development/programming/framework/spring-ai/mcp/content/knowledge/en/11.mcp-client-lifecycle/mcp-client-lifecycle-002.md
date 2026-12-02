# Kết nối tới tiến trình STDIO bằng cấu hình trực tiếp hoặc JSON

> **Mục tiêu bài học:** Tạo và kiểm soát một kết nối MCP Client tới **MCP Server chạy như tiến trình con qua STDIO**, bằng hai phương án: khai báo `command`/`args` ngay trong cấu hình Spring AI hoặc nạp danh sách server từ **tệp JSON**. Người học hiểu ai khởi chạy process, hai chiều pipe hoạt động ra sao, cách Client thực hiện `initialize`/`tools/list` và cách kiểm thử lỗi khi lệnh, đường dẫn, môi trường, phiên bản Java hoặc vòng đời tiến trình không đúng.

**Ngữ cảnh:** Bài thuộc chương **Xây dựng MCP Client và quản lý vòng đời** của module **SPRING_AI_MCP**. Trong module, Spring AI tích hợp Model Context Protocol (MCP) để ứng dụng AI truy cập **tools, resources, prompts** qua hợp đồng thống nhất; kết nối với `ChatClient`, lựa chọn STDIO/HTTP và kiểm soát quyền cũng như lỗi gọi công cụ. Bài này chỉ đi sâu vào **cấu hình và vận hành phía MCP Client dùng STDIO**. Server có thể viết bằng Spring AI hoặc công nghệ khác, miễn tuân thủ hợp đồng MCP và chạy được như một chương trình.

## 1. Vì sao MCP Client có thể “kết nối” mà không có URL?

Với **Streamable HTTP**, Client gửi request tới một endpoint mạng. Với **STDIO**, Client thường **tạo tiến trình Server cục bộ** rồi truyền thông điệp JSON-RPC qua pipe của hệ điều hành:

| Chiều dữ liệu | Đường đi thực tế | Nội dung |
| --- | --- | --- |
| Client → Server | `stdin` của tiến trình Server | `initialize`, `tools/list`, `tools/call`, `resources/read`, notification… |
| Server → Client | `stdout` của tiến trình Server | JSON-RPC response, request hoặc notification hợp lệ. |
| Server → log | `stderr` của tiến trình Server | Log khởi động, chẩn đoán và stack trace (không phải giao thức). |

```mermaid
flowchart LR
    U["Người dùng"] --> H["Ứng dụng Host<br/>Spring AI ChatClient"]
    H --> C["MCP Client / STDIO Transport"]
    C -->|"Spawn: java -jar stock-mcp.jar"| P["MCP Server process"]
    C -->|"stdin: JSON-RPC"| P
    P -->|"stdout: JSON-RPC"| C
    P -.->|"stderr: log"| L["Log của Host / hệ thống"]
    P --> B["Tool / Resource / Prompt handlers"]
```

Từ “kết nối” ở đây không phải mở TCP socket đến `localhost`. Nó có nghĩa thiết lập **process và các stream đọc/ghi**, sau đó thực hiện handshake giao thức MCP. Một Java process đang chạy chưa đủ để kết luận MCP Client đã sẵn sàng.

### 1.1. Ai là bên khởi động?

Trong mô hình STDIO thông dụng:

1. Host tạo MCP Client theo cấu hình đã chọn.
2. Client hoặc thư viện transport gọi lệnh `command` kèm `args`, tạo Server process.
3. Client giữ handle để ghi stdin, đọc stdout và tiêu thụ/điều hướng stderr.
4. Client thực hiện `initialize`, gửi `notifications/initialized` và khám phá capabilities.
5. Client dùng tool/resource/prompt qua kết nối đã sẵn sàng.
6. Khi Host/Client đóng, transport giải phóng các stream và xử lý kết thúc Server process.

**Không mặc định** mỗi câu hỏi của người dùng sẽ tạo một process mới. Một Client có thể duy trì kết nối và tái sử dụng Server cho nhiều lời gọi; vòng đời cụ thể tùy Spring AI starter, MCP SDK và cấu hình ứng dụng.

## 2. Ví dụ xuyên suốt: Host gọi Server tồn kho

Giả sử ta có một MCP Server được đóng gói thành executable JAR:

```text
C:/apps/mcp/stock-mcp-stdio.jar
```

Server công bố tool:

```text
get_stock(sku: string)
  -> {"sku":"SKU-001","available":12}
```

Ứng dụng Host là Spring Boot/Spring AI có `ChatClient`. Host cần tự tạo process:

```powershell
java -jar C:/apps/mcp/stock-mcp-stdio.jar
```

Sau đó MCP Client gửi `tools/list`, chuyển tool được cho phép thành callback để model có thể đề nghị gọi `get_stock`. **Model không trực tiếp quyết định câu lệnh hệ điều hành dùng để khởi chạy JAR.** Lệnh spawn phải do cấu hình đáng tin cậy của Host kiểm soát.

### 2.1. Những giả định của ví dụ

- Máy chạy Host đã có Java runtime tương thích với bytecode của JAR.
- JAR thực sự chạy MCP Server qua **STDIO**, không phải chỉ khởi động web server HTTP.
- Server ghi **JSON-RPC vào stdout** và ghi log vào stderr hoặc file, không in banner/log lên stdout.
- Spring AI MCP Client starter và MCP Server sử dụng bộ phiên bản SDK/giao thức tương thích.
- `get_stock` chỉ trả dữ liệu demo; hệ thống thực phải kiểm soát danh tính và quyền đọc.

Nếu một giả định không đúng, thay `application.yml` thành JSON cũng **không tự khắc phục** được lỗi.

## 3. Hai cách khai báo cùng một kết nối

Spring AI ở một số dòng phiên bản cung cấp hai đường cấu hình STDIO phổ biến:

1. **Cấu hình trực tiếp** trong `application.yml` hoặc `application.properties` dưới nhóm `spring.ai.mcp.client.stdio.connections`.
2. **Cấu hình từ tệp JSON** chứa danh sách MCP Servers, được trỏ tới bằng thuộc tính tương ứng, thường mang tên `spring.ai.mcp.client.stdio.servers-configuration`.

Cả hai cách nhằm tạo cùng một loại transport: **Client khởi chạy process bằng command + args và dùng stdin/stdout**. JSON **không biến** kết nối thành HTTP.

| Tiêu chí | Trực tiếp trong Spring config | Tệp JSON |
| --- | --- | --- |
| Vị trí khai báo | Cấu hình ứng dụng Spring Boot. | File độc lập chứa các server entries. |
| Hợp với tình huống | Ít server, cấu hình gắn chặt một ứng dụng. | Muốn nhập danh sách server từ hệ sinh thái MCP hoặc quản lý danh sách riêng. |
| Cách truyền lệnh | `command`, `args`, `env` theo property. | `mcpServers` → mỗi tên server có `command`, `args`, `env`. |
| Đường dẫn file | Không cần file JSON. | Cần `classpath:` hoặc `file:` phù hợp và file thực có thể đọc. |
| Tính bảo mật | Cần bảo vệ cấu hình và command. | Cần bảo vệ cả file JSON, không cho đầu vào không tin cậy sửa. |
| Bảo trì | Theo hệ cấu hình Spring profiles/overrides. | Theo file JSON và chính sách nạp/cập nhật của SDK. |

**Quan trọng:** Tên property chính xác, cấu trúc JSON được hỗ trợ, cơ chế trộn hai nguồn cấu hình và thời điểm Client khởi tạo **phụ thuộc phiên bản Spring AI/MCP Java SDK**. Các ví dụ dưới đây dùng cấu trúc phổ biến để giảng giải; khi chạy dự án phải đối chiếu tài liệu của phiên bản starter được khóa, không sao chép thuộc tính giữa nhiều đời thư viện.

## 4. Phương án A — Khai báo trực tiếp trong `application.yml`

Ví dụ Host kết nối tới một JAR:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        stdio:
          connections:
            stock:
              command: java
              args:
                - "-jar"
                - "C:/apps/mcp/stock-mcp-stdio.jar"
```

Trong những phiên bản Spring AI hỗ trợ cấu trúc trên:

- `spring.ai.mcp.client.enabled` bật tích hợp MCP Client theo starter.
- `type: SYNC` minh họa lựa chọn kiểu Client đồng bộ; Client bất đồng bộ cần API/bean tương ứng.
- `stdio.connections.stock` là **tên connection trong cấu hình Host**, không nhất thiết là `serverInfo.name` mà Server trả về sau handshake.
- `command: java` là **program executable** để chạy.
- `args` là **mảng đối số** đưa tới process, theo đúng thứ tự.

Đoạn YAML không chứa tên tool `get_stock`. Tool được Server công bố qua `tools/list` sau khi kết nối MCP được khởi tạo.

### 4.1. Tại sao `command` và `args` phải tách biệt?

Đúng:

```yaml
command: java
args:
  - "-jar"
  - "C:/apps/mcp/stock-mcp-stdio.jar"
```

Không nên dùng nếu SDK mong command là executable:

```yaml
# Chống ví dụ: thường bị hiểu thành một đường dẫn executable không tồn tại
command: "java -jar C:/apps/mcp/stock-mcp-stdio.jar"
```

Các SDK dùng cơ chế tương tự `ProcessBuilder` nhận **tên lệnh và từng đối số**, không mặc định đi qua shell. Một chuỗi gồm cả lệnh và tham số có thể dẫn tới lỗi `CreateProcess error=2` hoặc “program not found”.

**Đường dẫn có dấu cách:** Mỗi phần tử trong `args` vẫn là một đối số, không cần bọc thêm dấu nháy như trong lệnh shell:

```yaml
command: "C:/Program Files/Java/jdk-21/bin/java.exe"
args:
  - "-jar"
  - "C:/Program Files/My MCP/stock-mcp-stdio.jar"
```

Các dấu nháy YAML chỉ để biểu diễn chuỗi; chúng **không phải** ký tự quote bổ sung chuyển vào JVM.

### 4.2. Viết tương đương với `application.properties`

Một số dự án dùng properties thay YAML:

```properties
spring.ai.mcp.client.enabled=true
spring.ai.mcp.client.type=SYNC
spring.ai.mcp.client.stdio.connections.stock.command=java
spring.ai.mcp.client.stdio.connections.stock.args[0]=-jar
spring.ai.mcp.client.stdio.connections.stock.args[1]=C:/apps/mcp/stock-mcp-stdio.jar
```

Không cần đồng thời khai báo cả YAML và properties cho cùng connection. Nếu có nhiều property sources (profiles, environment, command-line arguments), hãy kiểm tra **giá trị hiệu lực cuối cùng** theo quy tắc cấu hình Spring Boot.

### 4.3. Thêm môi trường chạy cho tiến trình Server

Nếu Server cần chế độ demo hoặc URL API backend:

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
              env:
                STOCK_DATA_MODE: demo
                INVENTORY_API_BASE_URL: "https://inventory.internal.example"
```

`env` là **môi trường của process con**, không phải MCP request parameters và không phải prompt. Cần kiểm tra SDK đang dùng có kế thừa biến môi trường từ Host theo mặc định, ghi đè một số key hay thay thế toàn bộ tập biến. Đặc biệt lưu ý `PATH`, `JAVA_HOME` và locale.

Trong production, **không commit token thật vào cấu hình**, không đưa secret vào `args` (có thể bị lộ qua danh sách process), và không in secret ra stderr/stdout. Dùng secret manager hoặc cơ chế cung cấp môi trường của nền tảng triển khai với quyền tối thiểu.

### 4.4. Nhiều kết nối trực tiếp

Ví dụ một Host dùng hai MCP Server độc lập:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            stock:
              command: java
              args: ["-jar", "C:/apps/mcp/stock-mcp-stdio.jar"]
            documents:
              command: java
              args: ["-jar", "C:/apps/mcp/docs-mcp-stdio.jar"]
```

Mỗi entry có thể tương ứng một process riêng và một lifecycle kết nối riêng. **Không đồng nhất** hai tên connection `stock` và `documents` với hai namespace bảo đảm không trùng tool name: nếu hai Server cùng công bố `search`, Host phải xử lý sự va chạm khi tổng hợp callbacks.

Mỗi Server có thể công bố tools/resources/prompts khác nhau. Chỉ cấp đúng quyền và tài nguyên cần thiết cho process từng Server.

## 5. Phương án B — Nạp danh sách Server từ tệp JSON

Nhiều MCP Client trong hệ sinh thái sử dụng cấu trúc JSON với khóa `mcpServers`. Thay vì khai báo từng connection trực tiếp trong YAML, Host có thể chỉ định vị trí file JSON để starter nạp:

```yaml
# application.yml — ví dụ một dòng Spring AI hỗ trợ property này
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        stdio:
          servers-configuration: classpath:mcp-servers.json
```

File `src/main/resources/mcp-servers.json` trong **dự án Host**:

```json
{
  "mcpServers": {
    "stock": {
      "command": "java",
      "args": [
        "-jar",
        "C:/apps/mcp/stock-mcp-stdio.jar"
      ],
      "env": {
        "STOCK_DATA_MODE": "demo"
      }
    },
    "documents": {
      "command": "java",
      "args": [
        "-jar",
        "C:/apps/mcp/docs-mcp-stdio.jar"
      ]
    }
  }
}
```

Đây là **ví dụ format JSON cấu hình MCP servers thông dụng**. Ở phiên bản Spring AI cụ thể, cần kiểm tra khóa gốc `mcpServers`, cách parser xử lý `env`, thuộc tính `servers-configuration` và hỗ trợ tài nguyên Spring (`classpath:`/`file:`). **Đừng giả định** mọi format JSON mà ứng dụng MCP desktop hiểu sẽ được mọi bản Spring AI hiểu nguyên vẹn.

### 5.1. Khi nào dùng `classpath:` và `file:`?

Hai cách triển khai:

```yaml
# File được đóng gói cùng Host application (ví dụ trong JAR của Host).
servers-configuration: classpath:mcp-servers.json
```

```yaml
# File ngoài artifact để cấu hình theo môi trường triển khai.
servers-configuration: file:/opt/app/config/mcp-servers.json
```

**Chọn theo chính môi trường chạy Host:**

- `classpath:` thích hợp cho cấu hình mẫu/được duyệt và ít thay đổi, khi starter phiên bản đó hỗ trợ cách resolve.
- `file:` thích hợp khi Server list khác nhau giữa môi trường và được quản trị bên ngoài artifact.
- Đường dẫn `C:/...` trong JSON là **đường dẫn JAR Server trên máy Host**, không phải đường dẫn tới JSON.
- Trong container Linux, cần copy JAR Server vào image/mount và thay các đường dẫn `C:/...` bằng đường dẫn Linux hợp lệ.

Một file JSON trên ổ đĩa của máy người lập trình **không tự xuất hiện** ở container hoặc máy production. Sơ đồ triển khai phải bao gồm cả **Host JAR**, **Server JAR** và **file JSON nếu đặt ngoài artifact**.

### 5.2. Khác nhau giữa tên file JSON và vị trí JAR Server

```text
Host Spring AI project:
  src/main/resources/mcp-servers.json

Host runtime:
  /opt/app/assistant-host.jar
  /opt/app/config/mcp-servers.json     (nếu dùng file:)
  /opt/mcp/stock-mcp-stdio.jar
  /opt/mcp/docs-mcp-stdio.jar
```

JSON là **danh mục những process có thể được khởi chạy**. Nó không chứa mã nguồn Server. JAR Server phải tồn tại và có quyền thực thi `java -jar` trên môi trường của Host.

### 5.3. Đổi đường dẫn theo môi trường

Một file JSON dùng ở Windows với `C:/apps/mcp/...` sẽ không hoạt động nguyên trạng trong container Linux. Ví dụ JSON triển khai Linux:

```json
{
  "mcpServers": {
    "stock": {
      "command": "/usr/bin/java",
      "args": [
        "-jar",
        "/opt/mcp/stock-mcp-stdio.jar"
      ]
    }
  }
}
```

Khi không biết vị trí Java runtime, nên kiểm tra `java -version` và đường dẫn executable mà **chính process Host** nhìn thấy, không dựa vào terminal cá nhân. Trong môi trường Linux, file có thể cần quyền đọc cho service account; còn executable Java cần quyền chạy.

### 5.4. Không nạp JSON tùy ý do model hoặc người dùng gửi

Một cấu hình:

```json
{
  "mcpServers": {
    "anything": {
      "command": "some-program",
      "args": ["some-argument"]
    }
  }
}
```

có thể yêu cầu Host **chạy chương trình trên hệ điều hành**. Vì vậy, JSON config là **cấu hình đặc quyền**, không phải dữ liệu không tin cậy để nhập tự do từ prompt hoặc tool result.

**Không nên:** lấy một khối JSON do model sinh, đưa thẳng vào `servers-configuration` rồi khởi chạy mọi `command` bên trong. Chỉ nạp file từ nguồn được duyệt, kiểm soát quyền sửa file và đặt chính sách allowlist executable/đường dẫn Server.

## 6. Có thể khai báo cả cấu hình trực tiếp và JSON không?

Về lý thuyết, một ứng dụng có thể có nhiều nguồn cấu hình. Nhưng đừng dựa vào giả định rằng Spring AI sẽ:

- tự hợp nhất các connection có cùng tên theo ý muốn;
- ưu tiên JSON hay YAML cố định;
- tự loại bỏ process trùng tên;
- chỉ khởi chạy một Server khi hai nguồn khai báo cùng entry;
- ánh xạ cùng tool name từ hai Server mà không xảy ra va chạm.

**Khuyến nghị thực hành:** Chọn **một nguồn chính cho mỗi tập connection**; nếu cần phối hợp, kiểm tra quy tắc cụ thể của starter đang dùng và tự kiểm thử số process thật được spawn, tên connection cũng như danh sách `tools/list`.

| Tình huống | Cách xử lý |
| --- | --- |
| Một JAR, cấu hình theo profile Spring | Chọn YAML/properties trực tiếp cho dễ quan sát. |
| Cần nhập một catalog đã được quản trị theo format MCP JSON | Chọn file JSON khi SDK hỗ trợ rõ ràng. |
| Một server xuất hiện trong cả YAML và JSON | Loại bỏ một khai báo hoặc xác nhận cơ chế dedupe bằng kiểm thử; không đoán precedence. |
| JSON file không tìm thấy khi deploy | Dừng/đánh dấu lỗi connection theo chính sách; không âm thầm coi đó là server sẵn sàng. |
| Muốn đổi cấu hình runtime | Kiểm tra khả năng reload của starter; nếu không hỗ trợ thì cập nhật file và restart Host có kiểm soát. |

## 7. Các bước MCP Client thực hiện sau khi spawn

Dù khai báo bằng YAML hay JSON, luồng logic giống nhau:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant H as Spring AI Host / ChatClient
    participant C as MCP Client
    participant P as STDIO Server process
    participant B as Business Service
    H->>C: Tạo connection từ YAML hoặc JSON
    C->>P: Spawn command + args
    Note over C,P: Đã nối stdin/stdout, stderr riêng
    C->>P: initialize (JSON-RPC request)
    P-->>C: protocolVersion + capabilities + serverInfo
    C->>P: notifications/initialized
    C->>P: tools/list
    P-->>C: get_stock + input schema
    H->>H: Áp allowlist tool cho ChatClient
    U->>H: "SKU-001 còn hàng không?"
    H->>C: Tool callback được phép
    C->>P: tools/call get_stock
    P->>B: Đọc tồn kho sau kiểm tra quyền
    B-->>P: available=12 (demo)
    P-->>C: Tool result
    C-->>H: Dữ liệu để ChatClient sử dụng
    H-->>U: Trả lời dựa trên nguồn
    H->>C: Shutdown
    C->>P: Đóng kết nối và thu hồi process
```

### 7.1. Handshake

Sau khi Server khởi chạy, MCP Client gửi `initialize` theo phiên bản giao thức SDK hỗ trợ. Request minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "stock-assistant",
      "version": "1.0.0"
    }
  }
}
```

`2025-06-18` là **mốc phiên bản minh họa**, không hàm ý mới nhất. Một implementation thực tế cần dùng phiên bản mà Client/Server thương lượng và MCP Java SDK hiện hành hỗ trợ.

Client nhận response chứa `serverInfo` và `capabilities`, rồi gửi notification `notifications/initialized`. Sau đó Client mới thực hiện các request tương ứng capability, chẳng hạn `tools/list` hoặc `resources/list`.

MCP SDK thường tự làm handshake khi khởi tạo Client; **không tự gửi notification `initialized` lần nữa** nếu API starter đã xử lý vòng đời. Không tự đưa request JSON-RPC giả vào process khi một transport SDK khác đang đồng thời quản lý pipe.

### 7.2. Tại sao process tồn tại nhưng Client vẫn lỗi?

Process còn sống không đồng nghĩa:

- stdout đang phát đúng JSON-RPC;
- Server đã chọn STDIO thay vì HTTP;
- Server đã hỗ trợ phiên bản giao thức Client yêu cầu;
- có tool `get_stock`;
- người dùng có quyền dùng tool;
- kết nối không bị kẹt do stderr buffer/timeout.

Tiêu chí **ready** cần dựa vào handshake và khả năng công bố công cụ, không chỉ kiểm tra PID Java.

### 7.3. Vai trò của `tools/list`, `resources/list` và `prompts/list`

Một Server MCP có thể công bố:

| Capability | Request để khám phá | Cách Host có thể dùng |
| --- | --- | --- |
| Tools | `tools/list` | Gắn callback phù hợp vào `ChatClient`. |
| Resources | `resources/list` và đọc bằng `resources/read` | Cung cấp ngữ cảnh/tài liệu đã kiểm soát quyền. |
| Prompts | `prompts/list` và lấy bằng `prompts/get` | Lấy mẫu prompt được công bố theo hợp đồng. |

Không giả định mọi Server đều hỗ trợ cả ba. SDK nên kiểm tra `capabilities` và xử lý thiếu khả năng một cách phù hợp. Một công cụ có mặt trong `tools/list` **không tự động bảo đảm** Server sẽ cấp quyền gọi nó cho mọi principal.

## 8. Spring AI Host: đưa callback được phép vào `ChatClient`

Khi tích hợp thành công, một MCP Client có thể cung cấp `ToolCallbackProvider` cho Host. Mã sau minh họa **hình thức kết nối ở tầng Host**:

```java
// Ví dụ rút gọn; imports, bean selection và SDK version cần bổ sung.
@Bean
ChatClient assistantChatClient(
        ChatClient.Builder builder,
        ToolCallbackProvider approvedMcpTools) {
    return builder
            .defaultToolCallbacks(approvedMcpTools)
            .build();
}
```

Trong dự án có nhiều MCP Clients và providers, cần chọn đúng bean hoặc tự tạo danh sách callback được phép. Tên bean, việc tự động tạo `ToolCallbackProvider` và signature của `defaultToolCallbacks` có thể thay đổi theo Spring AI version.

### 8.1. Host allowlist khác Server authorization

```text
MCP Server tool catalog
  get_stock
  reserve_stock
  delete_stock_record
         |
         v
MCP Client đọc tools/list
         |
         v
Host allowlist cho nhân viên hỗ trợ
  get_stock
         |
         v
ChatClient chỉ trình tool được duyệt cho model
```

Host không nên giao hết công cụ nhạy cảm cho model chỉ vì kết nối STDIO đã khởi động được. Đặc biệt với tool ghi, Server vẫn phải xác thực caller và kiểm tra quyền/đối tượng/nghiệp vụ. Với STDIO, thiết kế ngữ cảnh danh tính có thể khác HTTP: process thường chạy dưới tài khoản Host; không mặc định principal của từng người dùng cuối được tự động truyền sang Server.

### 8.2. Tránh nhầm lẫn giữa “đường dẫn JAR” và “tool argument”

`command`/`args` trong cấu hình Client dùng để tạo process. Trong khi đó:

```json
{
  "jsonrpc": "2.0",
  "id": 8,
  "method": "tools/call",
  "params": {
    "name": "get_stock",
    "arguments": {
      "sku": "SKU-001"
    }
  }
}
```

là một lời gọi **giao thức sau handshake**. `sku` không được đưa vào `java -jar` như một process argument. Phân biệt này giúp tránh việc cấu hình Client bị ghép từ nội dung prompt không tin cậy.

## 9. Quản lý vòng đời process và tài nguyên

### 9.1. Đóng đúng cách

Một Host có thể giữ connection qua nhiều request của người dùng. Khi Host shutdown hoặc connection không còn dùng:

1. Ngừng tạo tool calls mới trên connection đang đóng.
2. Hủy/hoàn tất những request đang chờ theo chính sách.
3. Đóng MCP Client/transport theo API SDK, bao gồm stream và process được SDK quản lý.
4. Nếu process không thoát, có chính sách giới hạn thời gian và thu hồi cưỡng bức khi cần.
5. Ghi nguyên nhân đóng cho quan sát vận hành, tránh lộ credential và nội dung tool nhạy cảm.

Đừng tạo một process mới mỗi lần model phát token hay mỗi câu hỏi nếu không có lý do kiến trúc. Việc spawn JVM thường có chi phí CPU/bộ nhớ và startup riêng.

### 9.2. Khác nhau giữa lỗi khởi động và lỗi đang chạy

| Giai đoạn | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Spawn** | `java` không tìm thấy, JAR path sai. | Chưa tạo Server process hợp lệ. |
| **Bootstrap** | JVM bị lỗi class version, Spring context khởi động thất bại. | Process có thể thoát trước khi sẵn sàng STDIO. |
| **Handshake** | Version/capability không tương thích hoặc timeout. | Process có thể còn sống nhưng MCP connection chưa ready. |
| **Discovery** | `tools/list` rỗng/khác dự kiến. | MCP chạy được nhưng Server chưa công bố tool mong muốn. |
| **Invocation** | Tool error, input sai, quyền bị từ chối. | Giao thức đã hoạt động, lỗi thuộc lời gọi/nghiệp vụ. |
| **Disconnect** | Server chết khi Client đang đọc. | Kết quả có thể không rõ; cần xử lý EOF/reinitialize phù hợp. |
| **Shutdown** | Orphan Java process còn chạy sau Host. | Lỗi lifecycle/cleanup hoặc SDK bị bỏ qua. |

### 9.3. Retry khi Server chết

Một reconnect có thể tạo **process mới** và khởi tạo lại MCP Client, nhưng không chứng minh tool call trước đó chưa thực thi. Nếu `reserve_stock` hoặc `send_email` đã tạo tác dụng phụ rồi process chết trước khi gửi response, retry mù có thể làm hai lần.

**Nguyên tắc:** Dựa trên loại operation, idempotency, cơ chế đối soát và giới hạn retry. Với thao tác ghi, có thể cần idempotency key và kiểm tra trạng thái nghiệp vụ trước khi gọi lại. Không suy ra “STDIO là local nên không mất kết quả”.

### 9.4. Timeout và backpressure

Phân biệt:

- **Startup timeout:** Giới hạn thời gian spawn + handshake.
- **Request timeout:** Giới hạn cho `tools/list`, `tools/call`, `resources/read`.
- **Shutdown timeout:** Giới hạn thời gian dừng process và dọn tài nguyên.
- **Resource limits:** Số process, bộ nhớ JVM, concurrency và dữ liệu trả về.

Một Server chậm do tải dữ liệu lớn có thể làm request timeout dù process khỏe. Không tăng timeout vô hạn để che lỗi triển khai. Cần giám sát latency, số process/pipe mở và stderr log.

## 10. Chi tiết vận hành: stdout, stderr và mã hóa

### 10.1. stdout là kênh giao thức

Trong MCP STDIO, message JSON-RPC được truyền **theo dòng trên stdout/stdin**. Một dòng log xen vào có thể làm parser Client thất bại:

```text
2026-11-28 10:30:00 INFO Server started successfully
{"jsonrpc":"2.0","id":1,"result":{"...":"..."}}
```

Dòng đầu là **log sai kênh**, không phải message MCP. Nên:

- Tắt Spring Boot banner ở Server.
- Đưa log kỹ thuật và exception tới **stderr** hoặc file.
- Không gọi `System.out.println` trong tool, static initializer hoặc thư viện khởi tạo.
- Đảm bảo Client/SDK đọc stdout liên tục và tiêu thụ stderr để không nghẽn buffer.
- Không dùng `redirectErrorStream(true)` khi nó trộn log vào stdout của MCP.

Trong ứng dụng Java, tên stream nhìn từ process cha dễ gây nhầm:

```java
// Giải thích nguyên lý, KHÔNG thay thế implementation MCP Client của SDK.
Process child = new ProcessBuilder(
        "java", "-jar", "C:/apps/mcp/stock-mcp-stdio.jar")
        .redirectError(ProcessBuilder.Redirect.INHERIT)
        .start();

OutputStream toChildStdin = child.getOutputStream();
InputStream fromChildStdout = child.getInputStream();
// MCP transport/SDK chịu trách nhiệm JSON-RPC framing, lifecycle và cleanup.
```

`getOutputStream()` của process cha ghi **vào stdin của con**; `getInputStream()` của cha đọc **từ stdout của con**. Đừng tự mở song song một vòng đọc `stdout` bên ngoài MCP SDK, vì sẽ tranh giành thông điệp với transport.

### 10.2. UTF-8 và newline

MCP STDIO kỳ vọng thông điệp JSON-RPC được đóng gói theo framing của transport, thường là **một message JSON trên một dòng** và có dấu kết thúc dòng. Với text Unicode tiếng Việt, cần dùng encoding phù hợp (thường UTF-8) ở cả hai bên. Không dùng định dạng `Content-Length` của một giao thức khác để thay thế framing mà MCP SDK mong đợi.

**Không bao giờ** tự gửi một JSON message thử nghiệm vào stdin của process Server đồng thời để SDK quản lý cùng luồng. Dùng MCP Client/Inspector riêng để chẩn đoán một server độc lập.

## 11. Các lỗi cấu hình trực tiếp và JSON thường gặp

| Dấu hiệu | Nguyên nhân khả dĩ | Kiểm tra/cách sửa |
| --- | --- | --- |
| `CreateProcess error=2`, executable not found | `command` gồm cả chuỗi lệnh, `java` không nằm trên PATH hoặc path sai. | Tách `command`/`args`; dùng Java path tuyệt đối nếu cần. |
| `Unable to access jarfile` | JAR không tồn tại hoặc không đọc được ở **máy Host**. | Kiểm tra artifact và quyền file; dùng absolute path. |
| `UnsupportedClassVersionError` | Runtime Java thấp hơn bytecode build. | Dùng runtime tương thích và kiểm tra Java thực tế của Host. |
| `no main manifest attribute` | Dùng plain JAR thay vì executable JAR. | Build Spring Boot Server bằng `bootJar` hoặc cơ chế đóng gói đúng. |
| JSON parser báo syntax error | Dấu phẩy thừa, comment, escape backslash không hợp lệ. | JSON chuẩn không cho comment/trailing comma; kiểm tra encoding và cú pháp. |
| `servers-configuration` không được nạp | Property không hỗ trợ ở version hiện tại, file/resource URI sai. | Kiểm tra starter/property theo phiên bản, `classpath:`/`file:` và path thật. |
| Một Server xuất hiện hai lần | Hai nguồn cấu hình trùng connection hoặc tự tạo Client và bật autoconfigure. | Chỉ dùng một đường quản lý lifecycle hoặc xác nhận cơ chế merge. |
| Process thoát ngay | Lỗi cấu hình Server, thiếu env, sai Java/JAR. | Đọc stderr và exit code; không quy ngay về cấu hình Client. |
| `initialize` timeout | Server không chạy STDIO, stdout nhiễu, startup chậm hoặc SDK không tương thích. | Kiểm tra transport, log stderr, handshake và thời gian startup. |
| JSON-RPC parse error | Server in log/banner ra stdout. | Chuyển log sang stderr; không trộn hai pipe. |
| Client kết nối được nhưng `tools/list` rỗng | Server chưa đăng ký tool hoặc capability thiếu. | Xem MCP Server config, danh sách công cụ thật. |
| `ChatClient` không gọi tool | Callback chưa được tích hợp, model không chọn tool hoặc policy Host lọc. | Tách lỗi MCP discovery và lỗi model/tool selection. |
| Tool ghi chạy hai lần sau restart | Client retry khi không rõ lần trước đã thực thi chưa. | Idempotency và đối soát tại Server/nguồn. |
| Đóng Host còn process Java | Bỏ qua `close`/shutdown hook, orphan process. | Xem lifecycle SDK, shutdown và giới hạn dừng. |

### 11.1. JSON trên Windows: cẩn thận dấu `\`

Trong JSON, đường dẫn Windows có backslash phải escape:

```json
{
  "mcpServers": {
    "stock": {
      "command": "C:\\Program Files\\Java\\jdk-21\\bin\\java.exe",
      "args": ["-jar", "C:\\apps\\mcp\\stock-mcp-stdio.jar"]
    }
  }
}
```

Để dễ đọc, bạn cũng có thể dùng dấu `/` trong nhiều đường dẫn Java/Windows như `C:/apps/mcp/stock-mcp-stdio.jar`, nếu môi trường/runtime sử dụng hỗ trợ. **Không sao chép chuỗi JSON vào YAML rồi giữ nguyên double escaping**: quy tắc escape của hai định dạng có thể khác nhau.

### 11.2. Working directory không phải thư mục chứa JAR

Một process khi được Client spawn thường có **working directory** phụ thuộc cách SDK/Host khởi chạy, không nhất thiết là thư mục của JAR. Nếu Server đọc:

```java
Path.of("data/stock.csv")
```

thì file tương đối có thể trỏ tới vị trí khác khi chạy từ IDE, Windows service, container hoặc CI. Dùng cấu hình đường dẫn tuyệt đối/working directory được quản lý theo chính sách; tránh hardcode đường dẫn suy đoán.

### 11.3. Không cài package bất ngờ khi Host khởi động

Một số server trong hệ sinh thái dùng lệnh `npx`/`uvx` để tải và chạy chương trình. Đây cũng là STDIO khi command khởi chạy process và giao tiếp qua pipe, nhưng có rủi ro:

- Lần chạy đầu có thể tải mã từ mạng và gây startup chậm.
- Phiên bản package có thể thay đổi nếu không ghim.
- Quyền process và supply chain cần được quản trị.
- Máy production có thể không có Node/Python hoặc không cho truy cập mạng.

Ưu tiên artifact đã kiểm duyệt, version cố định và cài sẵn ở môi trường Host. Cấu hình JSON **không tự đảm bảo** command được mô tả an toàn.

## 12. Kỹ thuật kiểm thử hai cấu hình cùng một hợp đồng

Một kế hoạch test tốt sẽ tách **cấu hình** khỏi **hành vi giao thức**. Đối với cùng Server demo, làm hai lượt:

**Lượt A — Direct configuration:** Bật connection `stock` bằng `application.yml`.

**Lượt B — JSON configuration:** Bỏ connection trực tiếp, trỏ đến `mcp-servers.json` có entry `stock` tương đương.

Ở mỗi lượt, xác minh kết quả giống nhau ở các tiêu chí chính:

1. Host có thể spawn Java process.
2. Server không gửi log sai kênh stdout.
3. Client `initialize` thành công và nhận được capabilities/serverInfo.
4. `tools/list` công bố `get_stock` đúng schema.
5. `tools/call` với `SKU-001` trả `available=12` của dữ liệu demo.
6. Host chỉ cho `ChatClient` dùng callback được phép.
7. Đóng Host không để lại process Server ngoài ý muốn.

**Lưu ý:** Cần dùng **môi trường thử nghiệm cô lập** để tránh hai Host instance cùng khởi chạy process khi đang so sánh; với các tool ghi, dùng dữ liệu test và kiểm tra tác dụng phụ.

### 12.1. Ma trận kiểm thử mở rộng

| ID | Tình huống | Điều cần đạt |
| --- | --- | --- |
| T01 | Direct YAML hợp lệ, Java/JAR có mặt. | Spawn + handshake + `tools/list` thành công. |
| T02 | JSON `mcpServers` tương đương. | Cùng tool và kết quả `tools/call` với T01. |
| T03 | `command` chứa toàn chuỗi `java -jar ...`. | Client báo lỗi tạo process; chỉ ra cần tách args. |
| T04 | Java executable không có trên PATH. | Báo lỗi spawn; cấu hình đường dẫn tuyệt đối sửa được. |
| T05 | JAR path có dấu cách. | Một phần tử `args` giữ nguyên đường dẫn. |
| T06 | JAR bị xóa/đổi đường dẫn. | Kết nối thất bại rõ ràng, Host không tuyên bố tool sẵn sàng. |
| T07 | Java version không tương thích. | Phát hiện lỗi từ stderr/exit code. |
| T08 | Server ghi banner/log ra stdout. | Client phát hiện lỗi parse; lỗi được xác định đúng nguồn. |
| T09 | File JSON sai cú pháp. | Không bỏ qua im lặng; có log cấu hình và tình trạng connection rõ ràng. |
| T10 | JSON dùng path Windows trong container. | Thất bại có nguyên nhân; thay bằng path Linux hợp lệ. |
| T11 | Hai nguồn cùng tên `stock`. | Kiểm tra số process, không xuất tool trùng vô ý. |
| T12 | Server chậm startup. | Timeout phù hợp, không treo Host vô hạn. |
| T13 | Server không hỗ trợ `tools`. | Host không tự bịa tool; capability được xử lý đúng. |
| T14 | Tool trả lỗi nghiệp vụ. | MCP hoạt động, Host phân biệt tool error và lỗi process. |
| T15 | Server chết khi đang trả kết quả. | Host báo chưa xác minh được; không retry thao tác ghi mù. |
| T16 | Nhiều người dùng chung Host. | Chính sách callback/credential không làm lộ quyền chéo. |
| T17 | Shutdown hoặc restart Host. | Process cũ được giải phóng, process mới handshake lại. |
| T18 | JSON bị sửa command thành chương trình lạ. | Kiểm soát quyền file/allowlist ngăn chạy lệnh ngoài danh sách phê duyệt. |

### 12.2. Kiểm thử không nhất thiết cần model thật

MCP Inspector hoặc một MCP Client test có thể kiểm tra riêng `initialize`, `tools/list`, `tools/call` mà không gọi LLM. Sau khi xác minh transport và hợp đồng Server, mới chạy end-to-end với `ChatClient` để đánh giá tool selection của model.

Một câu hỏi “SKU-001 còn hàng không?” có thể được model trả lời bằng suy đoán nếu callback chưa được cấu hình. Vì vậy, test end-to-end phải **quan sát tool call thực tế**, không chỉ kiểm tra chuỗi câu trả lời cuối.

## 13. Bảo mật khi Host được phép khởi chạy lệnh

Cấu hình STDIO tạo quyền khởi chạy **process cục bộ**, có thể mạnh hơn nhiều so với gọi một API mạng.

### 13.1. Ranh giới tin cậy

| Đầu vào | Mức tin cậy phù hợp | Kiểm soát |
| --- | --- | --- |
| `command`/`args` trong YAML đã duyệt | Cấu hình quản trị | Code review, allowlist executable, artifact provenance. |
| `mcp-servers.json` | Cấu hình đặc quyền của Host | Chỉ quản trị viên/systems pipeline được sửa; kiểm tra quyền file. |
| `env` | Có thể chứa cấu hình nhạy cảm | Secret management, tách quyền, không log. |
| JSON/URI do người dùng hoặc model gửi | Dữ liệu không đáng tin | Không chuyển thành command hay file config tự chạy. |
| Tool output/resource content | Dữ liệu bên ngoài | Không dùng làm chỉ thị hệ thống hoặc yêu cầu spawn process. |

### 13.2. Không giải quyết kết nối bằng cách tắt kiểm soát

Nếu một MCP Server không khởi động do quyền thư mục hoặc Java path sai, không nên:

- Chạy Host với tài khoản quản trị toàn hệ thống chỉ để “cho chạy được”.
- Cho phép cấu hình `command` lấy trực tiếp từ prompt.
- Bỏ qua xác thực/authorization của tool.
- Ghi credential trong args hoặc log để tiện debug.
- Tắt giám sát/timeout rồi để process chạy không giới hạn.

Hãy sửa cấu hình, artifact, quyền tối thiểu và chính sách vận hành đúng nơi gây lỗi.

### 13.3. STDIO không chuyển danh tính người dùng cuối tự động

Một Host có thể phục vụ hàng nghìn người dùng trên cùng process và kết nối tới một MCP Server STDIO qua service account. MCP Server **không tự biết** người nào đang hỏi chỉ nhờ pipe stdin/stdout. Nếu cần phân quyền theo người dùng, phải thiết kế cơ chế ngữ cảnh tin cậy, cô lập process/kết nối khi cần, hoặc chọn mô hình transport/identity phù hợp. **Không tin `userId` do LLM tự tạo** trong tool arguments.

## 14. Bài thực hành: chuyển từ cấu hình trực tiếp sang JSON

**Bối cảnh:** Một Spring AI Host dùng `ChatClient` tra cứu tồn kho qua `get_stock`. Nhóm muốn hỗ trợ hai cách cấu hình MCP Client mà không sửa Java business code.

### 14.1. Yêu cầu

**Bước 1 — Chuẩn bị Server:** Đảm bảo JAR `stock-mcp-stdio.jar` chạy MCP STDIO và chỉ ghi JSON-RPC trên stdout, log ra stderr. Kiểm tra Java runtime.

**Bước 2 — Dùng cấu hình trực tiếp:** Khai báo `spring.ai.mcp.client.stdio.connections.stock` với `command` và `args`; khởi động Host, kiểm tra `initialize` và `tools/list`.

**Bước 3 — Xác minh callback:** Chỉ gắn `get_stock` cho `ChatClient`. Gọi `SKU-001`, xác minh model dùng kết quả tool `available=12` thay vì tự đoán.

**Bước 4 — Chuyển sang JSON:** Di chuyển định nghĩa command/args/env sang `mcp-servers.json`, trỏ cấu hình `servers-configuration` tới file đó. **Bỏ entry trực tiếp** trong profile test để tránh cấu hình trùng.

**Bước 5 — Chạy cùng bộ kiểm thử:** `initialize`, `tools/list`, `tools/call`, cleanup. Kết quả nghiệp vụ phải tương đương với cấu hình trực tiếp.

**Bước 6 — Thử lỗi:** Đổi path JAR thành đường dẫn không tồn tại; thêm một dấu phẩy sai JSON; đổi `java` sang executable không có; cho Server in log lên stdout. Ghi rõ lỗi thuộc config/spawn/transport hay tool.

**Bước 7 — Bảo mật:** Thử thay `command` trong JSON bằng chương trình không được phê duyệt. Đề xuất chính sách quyền file/allowlist; không cho người dùng cuối hay model cập nhật file trực tiếp.

**Bước 8 — Kiểm tra vòng đời:** Restart Host, quan sát không còn process mồ côi; xác nhận Server mới handshake lại và callback được tạo đúng.

### 14.2. Tiêu chí hoàn thành

| Tiêu chí | Dấu hiệu đạt |
| --- | --- |
| Direct config | Host spawn đúng JAR từ YAML/properties, handshake thành công. |
| JSON config | Host nạp đúng file và có cùng tool catalog được mong đợi. |
| Hiểu command/args | Không ghép chuỗi shell khi SDK yêu cầu đối số riêng. |
| STDIO transport | stdout sạch, stderr riêng, JSON-RPC được parse đúng. |
| MCP lifecycle | `initialize` → `initialized` → discovery → invocation → close. |
| Tích hợp `ChatClient` | Model chỉ nhìn thấy tool đã được cho phép. |
| Phân loại lỗi | Phân biệt spawn, SDK handshake, tool và nghiệp vụ. |
| Bảo mật | Không khởi chạy lệnh từ JSON không tin cậy, không lộ credential. |
| Cleanup | Tiến trình được quản lý khi Host shutdown/reconnect. |

## 15. Câu hỏi tự kiểm tra

**1. MCP Client STDIO cần URL `http://localhost` để gọi tool không?**

Không. Client khởi chạy Server process và trao đổi MCP JSON-RPC qua stdin/stdout. HTTP URL thuộc transport qua mạng.

**2. Hai cấu hình trực tiếp và JSON khác nhau ở điểm cốt lõi nào?**

Khác **nguồn định nghĩa các connection**. Cả hai vẫn dẫn tới command/args để spawn STDIO Server và cùng vòng đời MCP. Việc hỗ trợ định dạng/property cần xác minh theo version.

**3. Nếu file JSON có `mcpServers.stock.command`, tên `stock` có phải tool name không?**

Không. `stock` là tên cấu hình server connection; tools được Server công bố riêng trong `tools/list` sau handshake.

**4. Vì sao không nên dùng `command: "java -jar server.jar"`?**

Vì SDK có thể hiểu đó là tên executable duy nhất. Cần `command: java` và `args: ["-jar","server.jar"]`, trừ khi SDK của bản cụ thể có cơ chế shell command khác được ghi rõ.

**5. Tại sao không được đưa log Spring Boot ra stdout của Server?**

Vì stdout là kênh MCP JSON-RPC; một dòng log có thể làm parser Client mất đồng bộ. Dùng stderr hoặc file log.

**6. Một Java process còn chạy nhưng `initialize` timeout có nghĩa gì?**

Chưa xác định duy nhất: Server có thể không bật STDIO, stdout nhiễu, startup lâu, SDK không tương thích hoặc pipe bị tắc. Cần kiểm tra stderr, framing và handshake.

**7. Nếu JSON cùng khai báo `stock` với YAML, có thể tin framework tự gộp đúng không?**

Không. Hành vi merge/override/dedupe phụ thuộc Spring AI version. Nên chọn một nguồn chủ đạo và kiểm thử process/tool catalog thực tế.

**8. Có nên cho model sinh JSON config rồi dùng nó khởi chạy chương trình không?**

Không. JSON MCP Server configuration có thể chứa executable và args, là cấu hình đặc quyền. Chỉ chấp nhận từ nguồn quản trị đáng tin cậy.

**9. Sau khi MCP Client khởi tạo, mọi tool trong `tools/list` có tự động an toàn cho mọi người dùng không?**

Không. Host cần allowlist theo trường hợp sử dụng; Server vẫn phải kiểm tra xác thực và quyền nghiệp vụ theo tài nguyên.

**10. Nếu Server chết sau khi thực thi một tool ghi nhưng trước response, Client có nên gọi lại ngay không?**

Không. Có thể đã có tác dụng phụ. Cần idempotency, đối soát và chính sách retry an toàn.

---

**Điểm cần nhớ:** Khi dùng MCP qua **STDIO**, Spring AI MCP Client có thể cấu hình Server process bằng **connection trực tiếp** trong `application.yml`/`application.properties` hoặc **tệp JSON** với cấu trúc `mcpServers` khi phiên bản starter hỗ trợ. Dù chọn cách nào, Client vẫn phải quản lý `command`/`args`, stdin/stdout, `initialize`, khám phá tools/resources/prompts và vòng đời tiến trình. Hãy kiểm thử cả cấu hình, giao thức, callback của `ChatClient`, chính sách quyền và dọn dẹp process — không chỉ xác minh rằng lệnh `java -jar` chạy được.

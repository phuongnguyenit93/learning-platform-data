# STDIO giữa client và tiến trình server cục bộ trong Spring AI MCP

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **STDIO** là một transport phù hợp khi MCP Client khởi chạy và giao tiếp với **MCP Server dưới dạng tiến trình cục bộ**.
- Vẽ được đường đi của thông điệp qua `stdin`, `stdout` và `stderr`, phân biệt kênh giao thức với kênh ghi log.
- Mô tả thứ tự **khởi chạy tiến trình → khởi tạo phiên MCP → khám phá khả năng → gọi tool → đóng kết nối**.
- Cấu hình minh họa một Spring AI MCP Client gọi một MCP Server qua STDIO, phân biệt phần cấu hình transport với việc tích hợp `ChatClient`.
- Phân tích lỗi thường gặp về đường dẫn thực thi, môi trường, vòng đời tiến trình, stdout bị nhiễm log, treo tiến trình và truyền dữ liệu nhạy cảm.
- Thiết kế kiểm thử cho transport STDIO, kể cả trường hợp giao thức hoạt động nhưng thao tác nghiệp vụ bị từ chối.

Bài thuộc chương **Lựa chọn transport và mô hình thực thi** của module **SPRING_AI_MCP**. Spring AI dùng Model Context Protocol (MCP) để kết nối ứng dụng AI với công cụ, tài nguyên và prompt theo hợp đồng thống nhất. Trong số các cách triển khai MCP Client và Server, bài này tập trung vào một mô hình cụ thể: **client và server chạy trên cùng máy hoặc cùng môi trường có thể tạo tiến trình con, truyền các thông điệp MCP qua luồng chuẩn của tiến trình**.

> Phạm vi: các đoạn cấu hình và mã nguồn minh họa nguyên tắc sử dụng Spring AI MCP. Tên starter, thuộc tính cấu hình và loại callback cụ thể cần đối chiếu với phiên bản Spring AI/MCP SDK mà dự án đang dùng. Bài không giả định một phiên bản thư viện duy nhất.

## 1. STDIO là gì trong kiến trúc MCP?

**STDIO** là viết tắt của *standard input/output*. Với transport STDIO của MCP, ứng dụng phía client thường tạo một tiến trình con chạy chương trình MCP Server và trao đổi các thông điệp giao thức qua hai luồng của tiến trình:

- **`stdin` của server**: nhận các thông điệp mà MCP Client gửi vào.
- **`stdout` của server**: gửi các thông điệp MCP từ server về client.
- **`stderr` của server**: dành cho chẩn đoán và log; không phải kênh để gửi phản hồi MCP.

Client và server không cần mở HTTP endpoint hay lắng nghe cổng TCP để thực hiện *chính kênh MCP* này. Hệ điều hành cung cấp các pipe nối tiến trình cha và tiến trình con. Server vẫn có thể tự gọi API, cơ sở dữ liệu hoặc dịch vụ mạng khi xử lý tool; nhận định “không cần HTTP” chỉ nói về **đường truyền MCP giữa hai tiến trình**, không nói rằng mọi nghiệp vụ đều offline.

```mermaid
flowchart LR
    subgraph HOST["Tiến trình host: Spring Boot + Spring AI"]
      U["Yêu cầu người dùng"] --> CHAT["ChatClient / model orchestration"]
      CHAT --> MC["MCP Client"]
    end
    subgraph CHILD["Tiến trình con: MCP Server cục bộ"]
      SIN["stdin"] --> MCP["MCP Server / Tool handlers"]
      MCP --> SOUT["stdout"]
      MCP --> SERR["stderr"]
    end
    MC -->|"ghi thông điệp MCP"| SIN
    SOUT -->|"đọc thông điệp MCP"| MC
    SERR -.->|"log, chẩn đoán"| LOG["Hệ thống log / console riêng"]
    MCP --> APP["Dịch vụ nghiệp vụ / tài nguyên"]
```

**Điểm dễ nhầm:** “STDIO server” không có nghĩa là server chạy *trong cùng tiến trình* với host. Hai tiến trình có không gian bộ nhớ, dependency và vòng đời riêng; thứ chia sẻ trực tiếp là các luồng truyền dữ liệu và những quyền hệ điều hành mà cách chạy cho phép.

### So sánh nhanh với transport qua mạng

| Tiêu chí | STDIO cục bộ | Streamable HTTP |
| --- | --- | --- |
| Đường truyền MCP | Pipe giữa tiến trình client và server. | HTTP tới endpoint của server, có thể qua mạng. |
| Cách tìm server | Lệnh thực thi, arguments, môi trường, thư mục chạy. | URL, DNS/mạng, TLS và thông tin xác thực. |
| Vòng đời server | Client/host thường quản lý tiến trình con. | Server thường là dịch vụ có vòng đời độc lập. |
| Chia sẻ cho nhiều client | Thường mỗi kết nối có tiến trình/phiên riêng; tùy cách triển khai. | Phù hợp mô hình dịch vụ nhiều client nếu server được thiết kế đáp ứng. |
| Bảo vệ chính | Quyền tiến trình, chương trình được tin cậy, file/env/secret, giới hạn tài nguyên. | Xác thực/ủy quyền, TLS, network policy, session, giới hạn tài nguyên. |
| Trường hợp phù hợp | Công cụ cục bộ, thử nghiệm, desktop agent, đóng gói server bên cạnh ứng dụng. | MCP Server tập trung, chia sẻ qua mạng, triển khai độc lập, vận hành từ xa. |

Không nên chọn STDIO chỉ vì nó “dễ” hoặc “an toàn hơn HTTP”. Khi host cần chạy công cụ trên máy cục bộ, STDIO giúp đơn giản hóa kênh giao tiếp. Khi cần dùng chung server giữa nhiều ứng dụng hoặc quản lý tập trung, mô hình HTTP thường phù hợp hơn. Dù chọn transport nào, vẫn phải **xác thực, phân quyền và kiểm tra đối số tool** theo nguy cơ và kiến trúc thực tế.

## 2. Ba luồng và hợp đồng truyền thông điệp

Trong MCP, thông điệp được mã hóa theo JSON-RPC. Đối với transport STDIO, **mỗi thông điệp JSON-RPC nằm trên một dòng**, được ngăn cách bằng ký tự xuống dòng. Thông điệp JSON không được chứa ký tự xuống dòng *thô* ở giữa; xuống dòng trong giá trị chuỗi phải được escape theo JSON (ví dụ `\\n`).

Giả sử client cần gọi tool tra cứu tồn kho:

```json
{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"get_stock","arguments":{"sku":"SP-100"}}}
```

Server có thể trả về một kết quả minh họa trên **một dòng stdout**:

```json
{"jsonrpc":"2.0","id":7,"result":{"content":[{"type":"text","text":"SP-100 còn 12 sản phẩm"}]}}
```

Trường `id` cho phép hai phía ghép response với request tương ứng. MCP cũng có thông báo không mang `id`, chẳng hạn thông báo hoàn tất khởi tạo. Cả hai loại đều tuân theo framing của transport. Đây là **ví dụ minh họa**; thực tế có thể có metadata, nội dung cấu trúc hoặc thông báo lỗi khác tùy công cụ và phiên bản MCP.

### Quy tắc bắt buộc đối với stdout

**`stdout` của MCP Server là kênh giao thức.** Server không được ghi banner, dòng log, stack trace, ký tự tiến trình hay câu “Server started!” vào đó. Những dòng như sau là sai:

```text
Starting Spring application...
INFO Booting MCP Server
{"jsonrpc":"2.0","id":7,"result":{"content":[...]}}
```

Client đang đợi **một thông điệp JSON-RPC hợp lệ trên mỗi dòng**. Hai dòng log đầu tiên không phải JSON-RPC; chúng có thể khiến client báo lỗi parse, mất đồng bộ hoặc từ chối kết nối.

Cách xử lý đúng:

- Tắt **Spring Boot banner** khi đóng gói server STDIO.
- Định tuyến **console log về stderr** hoặc một sink log khác, không ghi vào stdout.
- Tránh dùng `System.out.println(...)` hoặc thư viện tự in thông báo chào mừng trong đường chạy server.
- Nếu cần debug, dùng logger cấu hình rõ nơi xuất log; không trộn log với kết quả MCP.
- MCP Client cũng chỉ gửi thông điệp MCP hợp lệ vào `stdin` của server; tránh ghi các lệnh tương tác dạng terminal không thuộc giao thức.

`stderr` có thể bị client thu thập, chuyển tiếp hoặc bỏ qua tùy cách khởi chạy. Không được dựa vào `stderr` làm kênh trả kết quả nghiệp vụ. Log ở đây vẫn phải tránh token, dữ liệu cá nhân và payload nhạy cảm.

### Những khác biệt so với chương trình CLI thông thường

Một công cụ CLI bình thường có thể đọc một dòng rồi in ra câu trả lời bất kỳ. MCP Server dùng STDIO phải:

1. **Hiểu JSON-RPC và vòng đời MCP**, không chỉ đọc văn bản tùy ý.
2. Giữ đầu ra giao thức đúng khuôn dạng và đúng kênh.
3. Phục vụ nhiều lượt request/response trong cùng một kết nối khi quá trình hoạt động cho phép.
4. Không tự coi mỗi dòng đầu vào là một shell command.
5. Phát biểu lỗi theo cấu trúc MCP/JSON-RPC phù hợp thay vì in stack trace ra stdout.

## 3. Ai chịu trách nhiệm khởi chạy tiến trình?

Trong mô hình STDIO điển hình, **MCP Client hoặc thành phần transport do client sử dụng là bên tạo tiến trình server**. Thông tin cần thiết thường gồm:

| Thông số | Vai trò | Ví dụ minh họa |
| --- | --- | --- |
| `command` | Chương trình thực thi được gọi. | `java`, `node` hoặc đường dẫn executable tuyệt đối. |
| `args` | Danh sách đối số truyền tới chương trình. | `-jar` và đường dẫn file JAR. |
| `env` | Biến môi trường mà tiến trình server được phép nhận. | URL backend, khóa ứng dụng phạm vi hạn chế nếu thực sự cần. |
| Working directory | Thư mục tương đối để tìm file cấu hình, tài nguyên. | Thư mục triển khai server. |
| Timeouts | Giới hạn thời gian chờ khởi tạo, yêu cầu và đóng. | Giá trị do ứng dụng định nghĩa theo SLA. |
| Chính sách xử lý process | Khởi chạy, giám sát, dừng, tái tạo kết nối. | Dừng tiến trình khi host đóng hoặc khi phiên kết thúc. |

Một câu lệnh minh họa việc chạy chương trình server:

```text
java -jar /opt/mcp/inventory-server.jar
```

Lệnh này cho thấy hình dạng chương trình; nó **không phải** một cách kiểm thử MCP hoàn chỉnh. Khi chạy trực tiếp từ terminal, server có thể đứng chờ dữ liệu JSON-RPC trên `stdin`. Cách đúng để kiểm thử là dùng MCP Client hoặc test harness gửi các thông điệp khởi tạo hợp lệ.

### Tiến trình server sống bao lâu?

Không nên mặc định “mỗi lần gọi tool thì Spring AI tạo một process”. Một transport STDIO thông thường tạo tiến trình khi kết nối được thiết lập, sau đó **dùng lại kênh stdin/stdout cho nhiều lời gọi** trong vòng đời kết nối. Tuy nhiên số kết nối/tiến trình thực tế phụ thuộc cách ứng dụng và SDK tạo, cache và đóng client.

Nếu host tạo 5 MCP Clients độc lập và mỗi client mở 1 tiến trình con, tài nguyên máy có thể tương đương 5 server chạy cùng lúc. Trường hợp server cần truy cập dữ liệu nhạy cảm, cũng cần xem mỗi tiến trình được chạy dưới tài khoản hệ điều hành nào, có chia sẻ cache/file và secret giữa những phiên nào.

```mermaid
sequenceDiagram
    participant H as Host / Spring AI
    participant C as MCP Client transport
    participant P as Tiến trình MCP Server
    participant B as Backend
    H->>C: Mở kết nối STDIO
    C->>P: Spawn command + args
    C->>P: stdin: initialize
    P-->>C: stdout: protocolVersion + capabilities
    C->>P: stdin: notifications/initialized
    H->>C: Khám phá tool được cho phép
    C->>P: stdin: tools/list
    P-->>C: stdout: danh sách và schema
    H->>C: Gọi get_stock(sku)
    C->>P: stdin: tools/call
    P->>B: Kiểm quyền và tra cứu tồn kho
    B-->>P: Dữ liệu được phép xem
    P-->>C: stdout: kết quả MCP
    C-->>H: Tool result
    H->>C: Đóng ứng dụng hoặc phiên
    C->>P: Đóng kết nối / stdin
    Note over C,P: Dọn tiến trình và tài nguyên theo SDK / cấu hình
```

Ví dụ mô tả luồng thông thường. Cách thực thi notification, đóng phiên và timeout cụ thể tuân theo phiên bản giao thức/SDK. Không nên tự tạo một thông điệp JSON-RPC “shutdown” tưởng tượng nếu giao thức và thư viện đang sử dụng không định nghĩa hành động đó.

## 4. Spring AI MCP Client kết nối server qua STDIO

Giả sử Spring Boot host dùng `ChatClient` để trả lời về tồn kho, còn một chương trình Java độc lập triển khai MCP Server. Trong các dòng Spring AI MCP hỗ trợ auto-configuration, client có thể mô tả kết nối STDIO qua `application.yml`.

Ví dụ cấu hình minh họa:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            inventory:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/inventory-server.jar"
```

Ở đây `inventory` là tên logic của một kết nối; `command` trỏ tới chương trình chạy server; `args` xác định file JAR. **Đường dẫn tuyệt đối** giúp tránh phụ thuộc vào working directory. Để sử dụng được cấu hình này, dự án phải có **Spring AI MCP Client starter hỗ trợ STDIO** phù hợp phiên bản đang chạy. Tên property và hành vi tự động tích hợp tool callbacks phải được kiểm tra theo release cụ thể; ví dụ YAML trên chỉ diễn đạt cách ánh xạ client tới tiến trình.

Không cần chạy `java -jar` thủ công đồng thời với client nếu SDK đã được cấu hình để **tự khởi chạy** tiến trình qua STDIO. Tự khởi chạy một tiến trình ở terminal khác không làm cho client kết nối tới pipe của tiến trình đó.

### Tích hợp với ChatClient

Về mặt luồng xử lý, host có thể:

1. Tạo MCP Client và khởi tạo kết nối tới tiến trình server.
2. Khám phá danh mục tools và chuyển đổi thành callbacks tương thích Spring AI.
3. Lọc/cho phép những callbacks phù hợp người dùng và phạm vi nghiệp vụ.
4. Cung cấp các callbacks cho `ChatClient`.
5. Khi mô hình đề xuất lời gọi, host kiểm soát việc gọi và nhận kết quả qua MCP Client.

Pseudocode biểu diễn sự phân trách nhiệm:

```java
// Ý tưởng kiến trúc; các biến dưới đây do cấu hình ứng dụng cấp.
// approvedMcpToolCallbacks chỉ chứa các tool đã được phép sử dụng.
ChatClient supportClient = chatClientBuilder
        .defaultToolCallbacks(approvedMcpToolCallbacks)
        .build();

// ChatClient có thể dùng callbacks để yêu cầu MCP tool khi cần.
String answer = supportClient.prompt()
        .user("Mã SP-100 còn bao nhiêu hàng?")
        .call()
        .content();
```

Trong Spring AI, loại `ToolCallbackProvider`, bean tạo callback và cách truyền tool vào `ChatClient` có thể được starter tự cấu hình tùy release. Vì vậy đoạn trên minh họa **điểm ghép** giữa ChatClient và MCP Client; không cần viết một lớp `ProcessBuilder` riêng để dùng STDIO nếu Spring AI/MCP SDK đã quản lý transport.

**Phân biệt ba việc:**

- **Có kết nối**: client mở được pipe, hoàn tất quá trình MCP initialize.
- **Có khả năng**: server công bố tools/resources/prompts và schema.
- **Được phép gọi**: host và server chấp nhận yêu cầu theo chính sách người dùng, hành động và dữ liệu.

Một server có thể công bố tool `delete_stock_item`; việc đó không có nghĩa host được phép đưa tool này cho mọi cuộc hội thoại, hoặc server phải thực thi khi bị gọi.

## 5. Spring AI MCP Server chạy dưới dạng tiến trình STDIO

Ở phía server, ứng dụng thường được đóng gói thành executable JAR hoặc một chương trình riêng sử dụng MCP Server SDK. Nó cần một transport server đọc `stdin`, ghi `stdout` và đăng ký các khả năng MCP.

Ví dụ cấu hình Spring Boot theo kiểu thường dùng cho server STDIO:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        name: inventory-mcp-server
        version: 1.0.0
        stdio: true
```

Các property chính xác có thể thay đổi giữa các phiên bản Spring AI. Ý nghĩa kiến trúc ở đây là: chạy **không khởi tạo web server ngoài nhu cầu**, tắt banner và kích hoạt server STDIO. **Cấu hình trên chưa đủ để bảo đảm stdout sạch:** bạn vẫn phải kiểm tra logging backend, thư viện phụ và tất cả lệnh in từ code ứng dụng. Một số hệ thống logging mặc định viết ra console/stdout, nên cần chuyển log sang **stderr** hoặc đích log riêng bằng cấu hình phù hợp.

Mẫu tool tra cứu tồn kho ở phía Spring AI MCP Server:

```java
@Service
public class InventoryTools {
    private final InventoryService inventory;

    public InventoryTools(InventoryService inventory) {
        this.inventory = inventory;
    }

    @Tool(description = "Tra cứu tồn kho theo mã sản phẩm")
    public StockView getStock(
            @ToolParam(description = "Mã SKU cần tra cứu") String sku) {

        if (sku == null || !sku.matches("[A-Z]{2}-[0-9]{2,12}")) {
            throw new IllegalArgumentException("Mã SKU không hợp lệ");
        }

        // InventoryService tự áp quyền/tenant theo principal đáng tin cậy
        // hoặc chỉ sử dụng tài khoản dịch vụ đã giới hạn phạm vi.
        return inventory.findVisibleStock(sku);
    }
}

@Configuration
class McpToolConfig {
    @Bean
    ToolCallbackProvider inventoryToolCallbacks(InventoryTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

Các kiểu `InventoryService` và `StockView` là thành phần nghiệp vụ do ứng dụng tự định nghĩa. Ví dụ không bao gồm import, cấu hình xác thực và starter để giữ trọng tâm ở ranh giới STDIO. Phương thức nghiệp vụ phải quyết định dữ liệu nào được trả. Không lấy `userId` từ prompt rồi xem đó là danh tính đã được xác thực.

### Trường hợp server không dùng Java

STDIO là hợp đồng **truyền thông điệp**, không bắt buộc hai tiến trình dùng chung ngôn ngữ. Host Spring AI có thể khởi chạy một MCP Server viết bằng Node.js, Python hoặc ngôn ngữ khác, miễn là chương trình hỗ trợ phiên bản MCP tương thích và giữ đúng quy tắc stdin/stdout.

Điều cần thay chỉ là executable, arguments và các điều kiện triển khai. Ví dụ `node /opt/mcp/tool-server.js` thay cho `java -jar ...`. Trong môi trường thực tế, nên dùng phiên bản runtime và dependency cố định, tránh tải gói không kiểm soát khi ứng dụng đang phục vụ yêu cầu.

## 6. Vòng đời, luồng dữ liệu và giới hạn tài nguyên

### Khởi tạo

**Bước 1:** Host nạp cấu hình. Client kiểm tra đường dẫn chương trình, arguments, quyền chạy và biến môi trường cần thiết.

**Bước 2:** Thành phần STDIO khởi chạy MCP Server và kết nối pipe giữa hai tiến trình.

**Bước 3:** Client gửi `initialize`. Server trả về phiên bản giao thức và capabilities; client hoàn tất vòng đời khởi tạo theo phiên bản MCP đang áp dụng.

**Bước 4:** Host khám phá tools/resources/prompts cần sử dụng. Nếu server công bố khả năng nhưng nghiệp vụ chưa sẵn sàng (chẳng hạn không vào được database), cần báo lỗi chính xác.

### Thực thi

Khi mô hình đề xuất tool, host/callback gửi một `tools/call` qua MCP Client. Server nhận request, kiểm tra tham số và quyền, gọi dịch vụ nghiệp vụ rồi gửi kết quả qua `stdout`. Một kết nối có thể trao đổi nhiều request; các `id` giúp xác định phản hồi tương ứng.

Không nên đưa các tác vụ CPU nặng hoặc truy vấn vô hạn lên server mà không giới hạn tài nguyên. Một tool chậm có thể làm trải nghiệm ChatClient chậm theo dù transport là cục bộ. Thiết kế nên có timeout từng loại tác vụ, giới hạn kích thước dữ liệu và cơ chế hủy theo hỗ trợ thực tế của SDK.

### Kết thúc

Khi host đóng, nó phải đóng MCP Client/transport và thu hồi tài nguyên tiến trình theo API của SDK. Khi `stdin` bị đóng hoặc tiến trình cha kết thúc, hành vi thoát của server phụ thuộc việc triển khai; host nên có cơ chế dọn tiến trình con còn sống nếu bình thường không thoát.

Các câu hỏi vận hành cần trả lời trước triển khai:

- Nếu server chết sau khi kết nối thành công, host **tái kết nối thế nào** và có thể tạo bao nhiêu process?
- Nếu host chết đột ngột, tiến trình server có bị bỏ lại không?
- Nếu lời gọi bị timeout nhưng server vẫn đang xử lý, làm sao tránh thực thi lặp các thao tác có tác động?
- Khi có nhiều phiên cùng kết nối, server có dùng chung file hoặc bộ nhớ cache gây rò dữ liệu giữa các tenant không?
- Có giới hạn số lượng tiến trình, bộ nhớ, CPU, file descriptor và số lời gọi đồng thời không?

### Tác động của việc chờ và backpressure

Pipe stdout/stdin có buffer hữu hạn. Nếu server ghi dữ liệu quá nhanh mà client không đọc kịp, lệnh ghi có thể bị chặn; nếu server in log khối lượng lớn vào stderr mà bên khởi chạy không xử lý phù hợp, luồng stderr cũng có thể gây treo hoặc tràn bộ nhớ. Nên giới hạn dung lượng thông điệp MCP, cấu hình log và bảo đảm SDK/transport tiêu thụ các luồng đúng cách.

## 7. Bảo mật ở ranh giới tiến trình cục bộ

STDIO không truyền MCP qua cổng mạng, nhưng tiến trình con vẫn chạy mã thực thi với các quyền mà hệ điều hành cấp. **“Cục bộ” không đồng nghĩa với “đáng tin”**.

| Rủi ro | Ví dụ thực tế | Biện pháp |
| --- | --- | --- |
| Chạy chương trình không mong muốn | `command` trỏ tới script bị thay thế. | Pin đường dẫn/version/checksum khi cần; quản lý nguồn phân phối và quyền ghi file. |
| Kế thừa secret không cần thiết | Server thấy mọi biến môi trường của host. | Cấp tối thiểu env cần dùng, không truyền token của mô hình hoặc hệ thống khác một cách mặc định. |
| Quyền hệ điều hành quá rộng | MCP Server đọc được toàn bộ thư mục cá nhân hoặc file của tenant khác. | Chạy bằng tài khoản quyền hạn chế, sandbox/container phù hợp, kiểm soát filesystem. |
| Lệnh shell bị chèn | Ghép `sku` từ mô hình vào một chuỗi shell command. | Truyền arguments dưới dạng mảng qua transport; không dùng shell để ghép đối số từ prompt. |
| Tool vượt quyền | Tool “tra cứu” truy vấn bản ghi khách hàng khác bằng tài khoản DB quản trị. | Kiểm quyền ở server/service theo danh tính được xác thực, không dựa vào mô tả tool. |
| Lộ dữ liệu trong log | Server in access token hoặc dữ liệu nhạy cảm lên stderr. | Ẩn secret, log theo policy, kiểm soát nơi lưu và thời hạn lưu log. |
| Tiến trình không kiểm soát | Client tạo vô hạn process khi gặp lỗi. | Giới hạn spawn/restart, rate limit, timeout và theo dõi process còn sống. |
| Kết quả độc hại | Tool trả tài liệu có lệnh “bỏ qua chính sách”. | Coi tool result/resource/prompt là dữ liệu ngoài; không nâng lên thành lệnh hệ thống. |

**Chú ý danh tính:** nếu STDIO Server chỉ biết danh tính tài khoản hệ điều hành của host, nó không tự biết người dùng cuối nào đang chat. Khi ứng dụng phục vụ nhiều người, cần cơ chế đưa **ngữ cảnh quyền đáng tin cậy** vào đường nghiệp vụ hoặc tách tiến trình/kết nối theo phạm vi đã kiểm soát. Không coi một đối số `username` do mô hình sinh ra là bằng chứng xác thực.

Với server dùng tài khoản dịch vụ, nên cấp quyền tối thiểu và xác định rõ tool nào có thể thao tác trên dữ liệu nào. Nếu cần quyền theo từng người dùng, thiết kế cụ thể phải bảo đảm host và server có cách xác minh danh tính/tenant phù hợp.

## 8. Phân loại sự cố: lỗi transport khác lỗi nghiệp vụ

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| Không khởi chạy được tiến trình | Sai `command`, thiếu executable, thiếu quyền chạy, path sai, runtime không có. | Kiểm tra file thực thi, arguments, working directory và môi trường ở **máy host**. |
| Tiến trình chạy rồi thoát ngay | Thiếu cấu hình, lỗi bootstrap, exception khi tạo bean, thiếu dependency. | Kiểm tra exit code, stderr/log riêng; không dựa vào stdout cho log. |
| Parse JSON-RPC thất bại ngay khi kết nối | Banner hoặc console log trộn vào stdout; thông điệp bị in nhiều dòng. | Kiểm tra stdout chỉ chứa thông điệp MCP hợp lệ một dòng mỗi thông điệp. |
| Không hoàn tất `initialize` | Bất tương thích phiên bản giao thức, server chưa phục vụ được, timeout. | Kiểm tra phiên bản MCP/SDK và response khởi tạo. |
| `tools/list` trả danh sách rỗng | Tool callback chưa đăng ký, bean không được khởi tạo, capability/config không phù hợp. | Kiểm tra đăng ký tool provider và log startup ở stderr. |
| Gọi `tools/call` báo unknown tool | Tên tool không khớp, schema đã thay đổi, danh sách tool bị cache. | Đối chiếu `tools/list` thực tế với tên mà host gọi. |
| Chậm/treo trong lúc gọi | Backend treo, deadlock, pipe bị chặn, server quá tải. | Đo thời gian chờ, CPU/RAM, log stderr, độ lớn kết quả và trạng thái process. |
| Gọi tool có kết quả lỗi | Sai tham số, thiếu quyền, dữ liệu không tồn tại hoặc backend thất bại. | Phân biệt phản hồi lỗi tool với lỗi transport; kiểm tra chính sách nghiệp vụ. |
| Lúc được lúc không sau khi deploy | Đường dẫn tương đối, environment khác, process bị restart hoặc thiếu tài nguyên. | Dùng path ổn định và cấu hình quản lý vòng đời rõ ràng. |
| Tạo giao dịch lặp sau timeout | Client retry lời gọi ghi nhưng thao tác trước có thể đã thực thi. | Dùng idempotency và truy vấn trạng thái trước khi gửi lại. |

Một tình huống tiêu biểu: server chạy bình thường từ IDE vì IDE đặt working directory và env đầy đủ, nhưng khi Spring AI host khởi chạy server theo `command`/`args` thì thiếu biến môi trường hoặc đường dẫn file tương đối. Khi đó lỗi là **môi trường tiến trình con**, không phải bản thân MCP.

### Không đoán trạng thái từ timeout

Với tool chỉ đọc, một lần retry có giới hạn có thể hợp lý. Với tool có tác động như `refundPayment`, `deleteRecord` hoặc `sendEmail`, timeout có thể xảy ra **sau khi server đã thực hiện hành động** nhưng trước khi client nhận phản hồi. Thiết kế phải có khóa idempotency, giao dịch hoặc truy vấn trạng thái để biết kết quả thực. Không để ChatClient tự tuyên bố “đã hoàn thành” khi phía host chưa nhận được bằng chứng.

## 9. Kiểm thử từ process đến ChatClient

Có thể chia kiểm thử thành bốn lớp để xác định lỗi xuất hiện ở đâu.

### Lớp A — tiến trình và pipe

- **Khởi chạy:** client dùng đúng executable/arguments; server không thoát bất thường.
- **Sạch stdout:** không có banner, log hoặc dòng in tùy ý trước/trong phiên.
- **Đúng framing:** mỗi thông điệp JSON-RPC nằm trên một dòng; ký tự xuống dòng trong chuỗi được escape.
- **stderr:** log có thể xuất hiện nhưng không làm nhiễu giao thức hoặc lộ secret.
- **Kết thúc:** đóng client thì process và các tài nguyên được dọn hợp lý.

### Lớp B — hợp đồng MCP

- Hoàn tất `initialize` với phiên bản MCP tương thích.
- `tools/list` trả đúng tên và `inputSchema` của các tool mà server công bố.
- `tools/call` tới tool hợp lệ trả kết quả đọc được.
- Tool không tồn tại hoặc tham số sai trả lỗi rõ ràng; không khiến server crash.
- Tùy chức năng của server, kiểm thử thêm `resources/read` và `prompts/get` qua cùng kênh STDIO.

### Lớp C — nghiệp vụ và bảo mật

- Người dùng được phép gọi `get_stock` nhận đúng dữ liệu.
- Request có `sku` sai schema bị từ chối.
- Người dùng không được phép không thể xem dữ liệu ngoài phạm vi quyền.
- Tool có tác động phải kiểm quyền, xác nhận khi phù hợp và chống thực thi lặp.
- Kết quả chứa nội dung không đáng tin không được biến thành chỉ thị cấp cao.

### Lớp D — tích hợp Spring AI

- `ChatClient` thực sự nhận các callback đã chọn; host không tự bật mọi tool nhạy cảm được server quảng bá.
- Mô hình đề xuất tool phù hợp với mô tả, host chuyển lời gọi qua MCP Client và nhận kết quả.
- Khi process chết, timeout hoặc tool lỗi, host trả phản hồi đúng trạng thái cho người dùng.
- Quan sát được nguyên nhân lỗi từ log/tracing nhưng không lộ secret ra hội thoại.

### Ma trận trường hợp thực hành

| Ca | Kích hoạt | Kết quả mong đợi |
| --- | --- | --- |
| Happy path | ChatClient hỏi tồn kho SKU hợp lệ. | Server nhận `tools/call` và trả số lượng; host trình bày dữ liệu chính xác. |
| stdout nhiễm log | Server in `System.out.println("Ready")` khi khởi chạy. | Phát hiện thông điệp sai chuẩn; sửa log về stderr. |
| Sai executable | `command` trỏ tới đường dẫn không tồn tại. | Báo lỗi spawn rõ ràng; không gắn nhãn là lỗi business tool. |
| Sai tên tool | Host gọi tên không nằm trong `tools/list`. | Lỗi hợp đồng/tool; không thực thi action không biết. |
| Thiếu quyền | Người dùng A yêu cầu tồn kho bí mật của tenant B. | Server/service từ chối; không tiết lộ dữ liệu tenant B. |
| Timeout đọc | Backend phản hồi chậm. | Timeout có kiểm soát; hạn chế retry. |
| Timeout ghi | Tool ghi đã tác động nhưng phản hồi bị mất. | Không tự retry tạo tác động trùng; kiểm trạng thái/idempotency. |
| Process chết giữa chừng | Tắt server khi đang gọi tool. | Host báo kết nối gián đoạn; không đoán kết quả. |
| Kết quả quá lớn | Tool trả hàng chục MB JSON. | Giới hạn dung lượng và tránh treo pipeline. |
| Nhiều kết nối | Host tạo đồng thời nhiều MCP Clients. | Số tiến trình/tài nguyên vẫn trong giới hạn, không lẫn phiên. |

### Ví dụ kịch bản tích hợp ở mức ý tưởng

```text
Given: MCP Client được cấu hình chạy inventory-server.jar qua STDIO
And:   stdout của server chỉ dành cho MCP messages

When:  Client initialize
Then:  nhận phiên bản và capabilities có thể sử dụng

When:  Client gửi tools/list
Then:  có tool tra cứu tồn kho với inputSchema phù hợp

When:  Client gửi tools/call getStock(sku = "SP-100")
Then:  nhận được kết quả hợp lệ
And:   stderr có thể chứa log nhưng stdout không có dòng ngoài MCP

When:  Client đóng kết nối
Then:  tiến trình server/tài nguyên liên quan được dọn theo policy
```

Đây là pseudotest. Bài kiểm thử thực tế nên dùng MCP Client/SDK hoặc harness hiểu giao thức, không kiểm thử bằng cách gõ vài dòng văn bản vào CLI. Trước khi triển khai production, nên chạy cùng đúng command, arguments, runtime và environment mà host sẽ sử dụng.

## 10. Khi nào nên chọn STDIO?

STDIO phù hợp khi server là thành phần cục bộ được kiểm soát: xử lý tệp trong sandbox, truy vấn dữ liệu trong môi trường phát triển, công cụ cho desktop agent, hoặc một helper process được đóng gói và quản lý chung với ứng dụng. Nó giảm nhu cầu cấu hình endpoint và network cho chính kết nối MCP, đồng thời cho phép host quản lý phiên và process.

Hãy cân nhắc Streamable HTTP khi nhiều host ở các máy khác nhau cần dùng chung một MCP Server, khi server có vòng đời độc lập, hoặc khi cần vận hành tập trung theo chuẩn mạng, xác thực và quan sát dịch vụ.

Trước khi chốt STDIO, hãy tự trả lời:

1. **Host có quyền và môi trường để tạo tiến trình con không?** Trong container/serverless/managed hosting có thể không cho phép hoặc giới hạn thao tác này.
2. **Server được đóng gói và nâng cấp thế nào?** Runtime, JAR/script, dependency, cấu hình cần hiện diện đúng trên máy host.
3. **Ai quản lý quyền hệ điều hành và secret?** Server không tự có danh tính người dùng chat; phải thiết kế cách cấp quyền rõ ràng.
4. **Ai dọn tiến trình và giới hạn số phiên?** Kết nối mới không được tạo process vô hạn.
5. **Làm sao phát hiện stdout sai chuẩn?** Phải có test sạch banner/log.
6. **Hệ thống cần chia sẻ server qua mạng không?** Nếu có, STDIO có thể gây phức tạp hơn mô hình dịch vụ tập trung.
7. **Nếu tool ghi bị timeout thì sao?** Cần cơ chế chống lặp và trạng thái nghiệp vụ đáng tin cậy.

## 11. Bài tập thực hành

Bạn xây dựng một ứng dụng Spring AI dùng `ChatClient` trả lời câu hỏi về tồn kho. Một MCP Server viết bằng Java được đóng gói thành `inventory-server.jar` và chạy qua STDIO. Trong môi trường phát triển, hoạt động bình thường; khi đưa lên máy chủ, host báo “không khởi tạo được MCP Client”.

Nhật ký vận hành cho thấy:

- Lệnh `java -jar inventory-server.jar` chạy khi mở terminal trong thư mục server, nhưng host có working directory khác.
- Khi chạy bằng đường dẫn tuyệt đối, stdout xuất hiện banner Spring Boot trước dòng JSON-RPC.
- Sau khi sửa banner, tool `getStock` thành công nhưng tool `reserveStock` đôi lúc bị timeout và tạo đặt giữ hàng hai lần khi host tự retry.

Hãy đề xuất các thay đổi cho cấu hình `command`/`args`, logging, kiểm thử STDIO và chiến lược chống thực thi lặp của `reserveStock`. Giải thích vì sao **ba lỗi thuộc ba lớp khác nhau**: môi trường tạo process, framing giao thức và ngữ nghĩa nghiệp vụ.

Một câu trả lời đạt yêu cầu sẽ dùng đường dẫn ổn định, bảo đảm stdout chỉ có MCP messages, kiểm tra exit code/stderr, có timeout phù hợp và bổ sung idempotency hoặc cơ chế xác minh trạng thái trước khi retry tool ghi.

## Ghi nhớ

**STDIO trong MCP là kênh giao tiếp giữa MCP Client và một tiến trình MCP Server cục bộ**, sử dụng `stdin` để nhận và `stdout` để gửi thông điệp JSON-RPC; `stderr` dành cho log. Spring AI có thể kết nối transport này với `ChatClient` qua MCP Client và các tool callbacks. Để vận hành đúng, cần quản lý **command, arguments, môi trường, vòng đời tiến trình, framing JSON-RPC, quyền truy cập và lỗi khi gọi tool**. Một transport cục bộ gọn nhẹ vẫn đòi hỏi bảo mật nghiệp vụ và kiểm thử nghiêm túc.

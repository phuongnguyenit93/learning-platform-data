# Khai báo tên, phiên bản và capabilities của server

Khi xây dựng **MCP Server đầu tiên qua STDIO** bằng **Spring AI MCP**, việc viết một phương thức Java có thể gọi từ AI chỉ mới là một phần công việc. Ngay khi kết nối, MCP Client phải biết **đang giao tiếp với server nào, server chạy phiên bản implementation nào, hai phía sử dụng phiên bản giao thức MCP nào và server thực sự cung cấp những khả năng gì**. Những thông tin này được trao đổi qua bước **initialize**.

Bài học thuộc chương **Xây dựng MCP Server đầu tiên qua STDIO**, tập trung vào cách khai báo và kiểm tra **tên (name)**, **phiên bản implementation (version)** và **capabilities** của MCP Server. Ví dụ xuyên suốt dùng Spring AI để công bố một công cụ tra cứu tồn kho; ứng dụng AI có thể khám phá tool đó qua MCP Client và sử dụng trong **ChatClient**. Tư duy tương tự áp dụng cho resources và prompts, dù bài thực hành này dùng transport STDIO.

Điểm cần ghi nhớ ngay từ đầu: **serverInfo.version không phải protocolVersion; một capability được quảng cáo là cam kết về tính năng do server triển khai, không phải một nhãn trang trí trong cấu hình**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **tên server**, **phiên bản implementation**, **phiên bản giao thức MCP** và **phiên bản Spring AI/MCP SDK**.
2. Mô tả thông điệp **initialize**, phản hồi **InitializeResult** và trình tự **notifications/initialized** trên STDIO.
3. Hiểu ý nghĩa của các server capabilities: **tools**, **resources**, **prompts**, **logging**, **completions** và các thuộc tính tùy chọn như **listChanged**, **subscribe**.
4. Cấu hình danh tính và khả năng server qua các cơ chế được phiên bản Spring AI sử dụng hỗ trợ.
5. Biết cách đăng ký tool Java, bảo đảm capability công bố khớp handler thực tế và kiểm tra bằng MCP Client.
6. Phát hiện những lỗi làm client không khởi tạo được STDIO MCP Server, đặc biệt là **log/banners ghi ra stdout**.
7. Xây dựng kịch bản kiểm thử handshake, kiểm tra metadata, khả năng tương thích và tính chính xác của lời gọi tool.

## 2. Các thành phần tham gia kết nối STDIO

Giả sử bạn tạo dịch vụ **inventory-stdio-mcp** để công bố tool **get_stock**. Một trợ lý Spring AI đóng vai trò **MCP Host**; trong host có MCP Client giao tiếp với tiến trình MCP Server và có ChatClient điều phối hội thoại với mô hình.

~~~mermaid
flowchart LR
    U["Người dùng"] --> CHAT["Spring AI ChatClient"]
    CHAT <--> LLM["Mô hình AI"]
    CHAT --> PROVIDER["MCP ToolCallbackProvider"]
    subgraph HOST["Host / ứng dụng trợ lý"]
        PROVIDER --> CLIENT["MCP Client"]
    end
    CLIENT <-->|"stdin / stdout: JSON-RPC"| SERVER["Inventory MCP Server"]
    subgraph PROC["Tiến trình MCP Server"]
        SERVER --> TOOLS["get_stock handler"]
        TOOLS --> SERVICE["InventoryService"]
    end
    SERVER -.->|"stderr: log"| LOG["Log / giám sát"]
~~~

**MCP Server** là thành phần xử lý giao thức và công bố khả năng. **MCP Client** khởi tạo phiên, đọc danh sách tool và gửi request. **ChatClient** không trực tiếp viết dữ liệu vào stdin của server; nó thực thi **ToolCallback** đã được tích hợp với MCP Client.

Với STDIO, host thường **khởi chạy server như một tiến trình con**, cấp cho server luồng stdin và đọc stdout. Không cần một HTTP endpoint để thực hiện phần giao tiếp MCP này. Việc server gọi một API hoặc cơ sở dữ liệu bên ngoài là kết nối nghiệp vụ riêng, không làm STDIO thành transport HTTP.

## 3. Ba khái niệm thường bị nhập làm một

| Trường/khái niệm | Thuộc về đâu? | Công dụng | Ví dụ |
|---|---|---|---|
| **Server name** | **serverInfo.name** trong initialize response | Nhận diện implementation/server đối tác để hiển thị, theo dõi và chẩn đoán. | **inventory-stdio-mcp** |
| **Server version** | **serverInfo.version** trong initialize response | Đánh dấu phiên bản phần mềm MCP Server do nhóm phát triển phát hành. | **1.2.0** |
| **Protocol version** | **protocolVersion** trong initialize request và response | Xác định phiên bản hợp đồng MCP mà phiên giao tiếp sử dụng. | **2025-06-18** (chỉ là phiên bản minh họa) |
| **Spring AI version** | Dependency/build của ứng dụng | Quyết định những API, starter và cơ chế cấu hình Spring AI hiện có. | Phiên bản được khóa bởi dự án |
| **MCP Java SDK version** | Dependency/build của ứng dụng | Quyết định khả năng triển khai giao thức, transport, schema và handler. | Phiên bản tương thích với Spring AI |

**Không dùng server version để suy ra protocol version.** Một server phiên bản **2.0.0** có thể vẫn giao tiếp theo một protocol version cũ, nếu SDK và cấu hình cho phép. Ngược lại, server version **1.0.0** có thể hỗ trợ protocol version mới mà không cần một quy tắc đặt số trùng nhau.

Tên server cũng khác **tên tool**. Ví dụ:

~~~text
Server:
    name    = inventory-stdio-mcp
    version = 1.2.0

Tools do server công bố:
    get_stock
    get_reorder_threshold
~~~

Client có thể kết nối nhiều MCP Server; hai server khác nhau đều có thể công bố tool tên **get_stock**. Host phải duy trì ánh xạ tool đến đúng server, tránh nhầm kết quả hoặc cấp quyền theo tên mà không xét nguồn gốc.

### 3.1. Đặt tên và quản lý phiên bản server

Tên server nên ngắn, có ý nghĩa miền nghiệp vụ và ổn định qua các lần triển khai. Chẳng hạn **inventory-stdio-mcp** diễn đạt phạm vi rõ hơn **server1**. Tránh chứa khóa bí mật, danh tính người dùng, token, địa chỉ nội bộ nhạy cảm hoặc dữ liệu thay đổi theo mỗi request.

Phiên bản implementation có thể sử dụng quy ước phát hành như **1.2.0**. Khi đổi contract của tool (xóa tool, đổi schema bắt buộc, sửa ngữ nghĩa), đội phát triển nên ghi nhận thay đổi trong quy trình versioning của sản phẩm; riêng MCP **không ép mọi server phải dùng SemVer**. Cũng không nên tự động xem số phiên bản implementation là bằng chứng tương thích: khả năng thực tế được xác nhận bằng initialize, danh sách tool và kiểm thử hợp đồng.

## 4. Handshake: metadata được trao đổi như thế nào?

Sau khi host tạo process STDIO và nối các stream, MCP Client bắt đầu vòng đời protocol.

1. **Client gửi initialize**, kèm phiên bản MCP đề xuất, thông tin client và capabilities do **client** cung cấp.
2. **Server trả lời InitializeResult** gồm **protocolVersion** được chọn, **serverInfo** và **capabilities** của server.
3. **Client kiểm tra phản hồi**: phiên bản có được hỗ trợ không, metadata có hợp lệ không, những nhóm tính năng nào khả dụng.
4. **Client gửi notifications/initialized** để báo hoàn thành giai đoạn khởi tạo.
5. **Client gọi tính năng phù hợp**, ví dụ **tools/list** khi server đã công bố **tools**, rồi có thể **tools/call** theo định nghĩa của công cụ được liệt kê.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client (host)
    participant S as MCP Server (STDIO)
    participant B as InventoryService
    C->>S: stdin: initialize
    S-->>C: stdout: protocolVersion, serverInfo, capabilities
    C->>C: Xác minh protocol/capabilities
    C->>S: stdin: notifications/initialized
    C->>S: stdin: tools/list
    S-->>C: stdout: get_stock + inputSchema
    C->>S: stdin: tools/call(get_stock, sku)
    S->>B: getStock(sku)
    B-->>S: StockSnapshot
    S-->>C: stdout: tool result
~~~

**Trình tự trên là logic giao thức**, còn cách chạy process, buffer, timeout và xử lý lỗi phụ thuộc STDIO transport của MCP SDK. Nếu initialize không hoàn tất, host không nên gửi tool request như thể đã có một phiên hợp lệ.

### 4.1. Initialize request minh họa

Một MCP Client có thể gửi:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "warehouse-assistant",
      "version": "1.0.0"
    }
  }
}
~~~

Ở đây:

- **jsonrpc** phải tuân thủ hợp đồng JSON-RPC 2.0.
- **id** phân biệt request với response tương ứng.
- **protocolVersion** là phiên bản giao thức do client đề xuất, **không phải server version**.
- **capabilities** của request là những tính năng **client** cung cấp, ví dụ khả năng cung cấp roots hoặc sampling nếu có.
- **clientInfo** nhận diện client implementation.

Giá trị **2025-06-18** được dùng để giải thích hình dạng thông điệp, **không khẳng định đó là phiên bản mới nhất**. Khi triển khai cần để SDK chọn/đàm phán phiên bản được hỗ trợ, đồng thời kiểm tra hai phía có tương thích thật hay không.

### 4.2. Initialize response minh họa

Một server chỉ công bố tool có thể trả:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {}
    },
    "serverInfo": {
      "name": "inventory-stdio-mcp",
      "version": "1.2.0"
    }
  }
}
~~~

Từ phản hồi có thể kết luận:

- Server tự giới thiệu là **inventory-stdio-mcp**, phiên bản implementation **1.2.0**.
- Phiên này công bố capability **tools**.
- Server **không** công bố **resources**, **prompts**, **logging**, **completions** trong ví dụ.
- **tools** không chứng minh có một tool tên **get_stock**; client còn phải gửi **tools/list** và kiểm tra danh sách.
- **tools: {}** có nghĩa nhóm capability **tools** đã được công bố nhưng không công bố thuộc tính tùy chọn **listChanged**. Đừng tự suy ra server sẽ phát notification khi danh sách tool thay đổi.

Trong STDIO thực tế, mỗi thông điệp protocol được transport tuần tự hóa phù hợp lên stream. Các khối JSON nhiều dòng trong tài liệu chỉ để dễ đọc; khi thử ghi trực tiếp vào stdin, phải dùng định dạng khung thông điệp mà SDK/transport yêu cầu, thông thường **mỗi message JSON-RPC nằm trên một dòng**.

## 5. Capabilities là hợp đồng công bố, không phải danh sách tool

**Capability** cho biết **một nhóm phương thức MCP có thể được phía tương ứng hỗ trợ**. Đối với server, nhiều nhóm capability xuất hiện trong **serverCapabilities** của initialize result.

| Server capability | Các thao tác liên quan | Điều phải có ở server |
|---|---|---|
| **tools** | **tools/list**, **tools/call** | Danh sách tool, schema tham số và handler thực thi tool hợp lệ. |
| **resources** | **resources/list**, **resources/read**, tài nguyên qua URI/template tùy thiết kế | Cơ chế mô tả, đọc và kiểm soát quyền đối với resources. |
| **prompts** | **prompts/list**, **prompts/get** | Danh sách và handler trả nội dung prompt/template, kiểm tra arguments. |
| **logging** | **logging/setLevel** và các thông điệp log phù hợp | Chức năng nhận mức log và cơ chế gửi log qua MCP tương ứng. |
| **completions** | **completion/complete** | Handler tạo gợi ý completion khi phiên bản giao thức/SDK hỗ trợ. |
| **experimental** | Phần mở rộng được thỏa thuận | Hợp đồng riêng, namespace và handler mở rộng đã triển khai rõ ràng. |

**Không có capability** nghĩa client không được mặc định tính năng có mặt. **Có capability** nghĩa server hứa hẹn nhóm chức năng nhưng vẫn có thể bị giới hạn bởi quyền, tài nguyên hiện có hoặc tình huống runtime. Vì vậy một lời gọi vẫn phải kiểm tra schema và xử lý lỗi.

### 5.1. Các thuộc tính tùy chọn cần kiểm tra riêng

Một số nhóm capability có trường con:

~~~json
{
  "capabilities": {
    "tools": {
      "listChanged": true
    },
    "resources": {
      "subscribe": true,
      "listChanged": true
    },
    "prompts": {
      "listChanged": true
    }
  }
}
~~~

Các trường có ý nghĩa khác nhau:

- **tools.listChanged: true**: server có thể thông báo cho client khi danh sách tool thay đổi, qua notification tương ứng.
- **resources.subscribe: true**: server hỗ trợ client đăng ký theo dõi cập nhật tài nguyên, thường dùng **resources/subscribe** và **resources/unsubscribe**.
- **resources.listChanged: true**: server có thể phát notification khi danh sách resource đổi.
- **prompts.listChanged: true**: server có thể phát notification khi danh sách prompt đổi.

Nếu không có **listChanged**, client không được kỳ vọng tự động nhận thông báo thay đổi danh sách. Nếu chỉ có **resources: {}**, **resources/subscribe** chưa được công bố. **Đăng ký một resource có sẵn** và **đăng ký nhận thông báo thay đổi danh sách tất cả resources** là hai chức năng khác nhau.

Việc bật một thuộc tính con cần có **đường thực thi hoàn chỉnh**: handler thích hợp, nguồn sự kiện nếu cần, khả năng gửi notification, quản lý vòng đời subscription và xử lý lỗi. Không nên để **listChanged: true** chỉ để “metadata trông đầy đủ”.

### 5.2. Client capabilities khác server capabilities

Các khả năng do client/host công bố có thể gồm:

- **roots**: client cung cấp thông tin vùng thư mục có thể truy cập cho server; server có thể yêu cầu **roots/list** khi phía client đã công bố hỗ trợ.
- **sampling**: server có thể yêu cầu host hỗ trợ tạo nội dung bằng mô hình qua **sampling/createMessage** nếu client quảng cáo và cho phép.
- **elicitation**: ở những phiên bản MCP hỗ trợ, server có thể yêu cầu client tổ chức tương tác bổ sung với người dùng.
- **experimental**: các extension được cả hai phía hiểu theo thỏa thuận cụ thể.

Không đặt **sampling** vào **serverCapabilities** với ý định làm server nhận model tokens. **Sampling** là khả năng thường do **client/host** cung cấp để server có thể gọi ngược. Những request chiều ngược này còn phải tuân thủ chính sách xác nhận của người dùng, chi phí và bảo mật dữ liệu.

### 5.3. Mối quan hệ giữa capabilities và implementation

Để công bố **tools**, bạn cần có đường đi từ **tools/list** đến định nghĩa tool và từ **tools/call** đến handler. Ví dụ:

~~~mermaid
flowchart TD
    A["Ứng dụng khởi động"] --> B["Khởi tạo MCP Server"]
    B --> C["Đăng ký ToolCallback / handler"]
    C --> D{"Handlers hoạt động và được phép công bố?"}
    D -- Có --> E["Advertise tools trong initialize"]
    D -- Không --> F["Không advertise tools / fail startup phù hợp"]
    E --> G["Client initialize"]
    G --> H["Client tools/list"]
    H --> I["Client tools/call"]
    I --> J["Kiểm tra quyền và gọi business service"]
~~~

**Một server có tools: {} không đồng nghĩa mọi tool đã sẵn sàng**. Client cần lấy danh sách, kiểm tra tool cụ thể và xử lý trường hợp tool bị xóa hoặc đổi quyền sau bước khám phá.

## 6. Chọn capabilities cho MCP Server STDIO đầu tiên

Với ví dụ tra cứu tồn kho chỉ có một tool đọc dữ liệu, bộ capability tối thiểu có thể là:

~~~json
{
  "tools": {}
}
~~~

Các nhóm **resources**, **prompts**, **logging**, **completions** không nhất thiết phải công bố nếu chưa có handler. Bộ tối thiểu giúp client hiểu đúng phạm vi và tránh lời gọi vào những phương thức không được triển khai.

Trường hợp mở rộng:

| Kịch bản server | Capabilities nên cân nhắc | Lưu ý |
|---|---|---|
| Chỉ có **get_stock** | **tools** | Có tool list và call; chưa cần **listChanged** nếu danh sách cố định. |
| Thêm tài liệu hướng dẫn đọc qua URI | **tools**, **resources** | Đăng ký resource list/read và kiểm tra quyền đọc. |
| Thêm prompt template cho quy trình kiểm kê | **tools**, **prompts** | Đăng ký prompt list/get; kiểm soát arguments và nội dung. |
| Tool được bật/tắt theo cấu hình runtime | **tools.listChanged** nếu có phát notification | Đảm bảo server thông báo thay đổi và client có cách refresh. |
| Tài liệu được cập nhật và cho theo dõi | **resources.subscribe** nếu có subscription thật | Quản lý subscription và phát notifications/resources/updated. |
| Cung cấp gợi ý completion | **completions** nếu SDK/handler hỗ trợ | Không bật chỉ vì ChatClient có chức năng autocomplete của UI. |

Một service có thể khai báo capability rộng hơn cho nhiều loại nội dung; nhưng **khả năng cần dựa trên handler được cấu hình**, không dựa trên mong muốn sản phẩm tương lai.

## 7. Khai báo trong ứng dụng Spring AI MCP

Các starter, thuộc tính cấu hình và API của Spring AI/MCP Java SDK có thể thay đổi theo phiên bản. Với bài học này, cần nắm **hai lớp thiết lập**:

1. **Metadata server**: tên, phiên bản implementation, transport STDIO và chế độ thực thi.
2. **Tính năng được công bố**: những tool, resource, prompt, completion handler thực sự đã được đăng ký cùng thông tin capability nhất quán.

### 7.1. Cấu trúc ứng dụng

~~~text
inventory-stdio-mcp/
├── src/main/java/.../
│   ├── InventoryMcpApplication.java
│   ├── InventoryTools.java
│   ├── InventoryService.java
│   └── ToolRegistration.java
├── src/main/resources/
│   ├── application.yml
│   └── logback-spring.xml
└── build configuration
~~~

Đây là cấu trúc minh họa để nhận diện trách nhiệm, không yêu cầu đặt đúng tên package hoặc lớp như ví dụ. Khi tạo dự án thật, chọn **MCP Server starter có hỗ trợ STDIO** và đồng bộ phiên bản Spring AI/MCP SDK. Dependency cụ thể cần tra theo release đang dùng, thay vì ghép tùy tiện các artifact của nhiều phiên bản.

### 7.2. Ví dụ cấu hình danh tính và STDIO

Một hình thức cấu hình thường gặp trong các phiên bản Spring AI hỗ trợ MCP server có thể như sau:

~~~yaml
spring:
  main:
    web-application-type: none
    banner-mode: off
  ai:
    mcp:
      server:
        name: inventory-stdio-mcp
        version: 1.2.0
        stdio: true
        type: SYNC
        capabilities:
          tool: true
          resource: false
          prompt: false
          completion: false
~~~

**Lưu ý về tính áp dụng:** đây là ví dụ mô tả ý định cấu hình. Tên property, cách bật/tắt capability, khả năng tự suy luận từ handler, loại server starter và giá trị mặc định có thể khác giữa các phiên bản. Trước khi dùng trong dự án, hãy đối chiếu tài liệu và thuộc tính cấu hình của **phiên bản Spring AI cụ thể**. Đặc biệt, nhóm cấu hình **capabilities.tool/resource/prompt/completion** (nếu được starter hỗ trợ) không giống hoàn toàn dạng **server.capabilities.tools/resources/prompts/completions** trong JSON-RPC; một bên là thuộc tính ứng dụng, bên kia là hợp đồng protocol.

Ý nghĩa thiết kế:

- **name**: trở thành tên implementation trong **serverInfo**.
- **version**: trở thành phiên bản implementation trong **serverInfo**.
- **stdio: true**: chọn kênh truyền qua stdin/stdout.
- **type: SYNC**: ví dụ về kiểu thực thi đồng bộ trong một số starter, không phải tên transport.
- **capabilities**: giới hạn những nhóm chức năng server dự định công bố và phải đồng bộ với handlers thực tế.

Giá trị **web-application-type: none** phù hợp khi chương trình không cần web server. **banner-mode: off** giúp tránh banner Spring Boot in vào stdout. Tuy nhiên, tắt banner **chưa đủ**: logging mặc định, thư viện bên thứ ba hoặc lệnh **System.out.print** vẫn có thể làm hỏng luồng protocol.

### 7.3. Đăng ký tool Java cho server

Ví dụ phần nghiệp vụ đơn giản:

~~~java
// InventoryService.java
import org.springframework.stereotype.Service;

@Service
public class InventoryService {
    public StockSnapshot getStock(String sku) {
        // Dữ liệu giả để minh họa.
        // Production: xác thực/ủy quyền, kiểm tra SKU và truy vấn repository.
        if (!"SKU-18".equals(sku)) {
            throw new IllegalArgumentException("Không tìm thấy SKU");
        }
        return new StockSnapshot(sku, 42);
    }

    public record StockSnapshot(String sku, int available) {}
}
~~~

Định nghĩa tool dùng annotation Spring AI:

~~~java
// InventoryTools.java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class InventoryTools {
    private final InventoryService inventoryService;

    public InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Tool(
        name = "get_stock",
        description = "Tra cứu số lượng khả dụng của SKU trong kho"
    )
    public InventoryService.StockSnapshot getStock(
        @ToolParam(description = "Mã hàng, ví dụ SKU-18")
        String sku
    ) {
        return inventoryService.getStock(sku);
    }
}
~~~

Và khai báo callback provider:

~~~java
// ToolRegistration.java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ToolRegistration {
    @Bean
    ToolCallbackProvider inventoryCallbacks(InventoryTools inventoryTools) {
        return MethodToolCallbackProvider.builder()
            .toolObjects(inventoryTools)
            .build();
    }
}
~~~

Các đoạn Java minh họa cách nối **method Java → tool callback → MCP Server tool**, phù hợp với hướng triển khai Spring AI hỗ trợ annotation **@Tool**. Khi sử dụng, cần đối chiếu đúng tên kiểu/import ở phiên bản đã khóa; trong một số bản API đăng ký provider hoặc cách export tool có thể khác.

**@Tool cung cấp định nghĩa công cụ, không tự động bảo đảm server công bố mọi capability.** Cần xác minh cả bean wiring, SDK server, transport và initialize response. Với hệ thống thật, service phải kiểm tra quyền dữ liệu theo danh tính được xác thực; không tin một tham số **userId** do mô hình tự sinh trong arguments.

### 7.4. Nếu chưa có resource/prompt handler thì sao?

Đừng bật capability **resources** chỉ vì dự án có thư mục **resources/** trong Spring Boot; đó là hai khái niệm khác nhau. **MCP resources** là các nội dung được công bố qua giao diện MCP, thường có URI và handler **resources/read**. Tương tự, một **system prompt** viết trực tiếp trong ChatClient không tự biến MCP Server thành server có capability **prompts**.

Khi bổ sung tài nguyên hoặc prompt sau này, đăng ký handler đúng kiểu API của starter, kiểm tra các phương thức **resources/list/resources/read** hay **prompts/list/prompts/get** và xác nhận JSON trả về trong initialize đã phản ánh việc công bố.

## 8. Nguyên tắc đặc biệt của STDIO: stdout chỉ dành cho MCP

STDIO sử dụng luồng chuẩn làm kênh giao thức. Một thông điệp JSON-RPC hợp lệ có thể bị phá vỡ nếu chương trình in thêm văn bản tự do:

~~~text
[SAI - stdout]
Starting Spring Boot...
Inventory MCP Server started!
{"jsonrpc":"2.0","id":1,"result":{...}}
~~~

MCP Client đọc stdout như dữ liệu protocol và có thể báo lỗi parse hoặc đóng kết nối ngay khi gặp dòng không đúng định dạng. Vì vậy, với STDIO:

- Không sử dụng **System.out.println** cho log nghiệp vụ, startup hoặc debug.
- Tắt banner hoặc bất kỳ output khởi động tự do nào trên stdout.
- Cấu hình logger ghi **stderr** hoặc file, không ghi stdout.
- Giữ **stdin** cho protocol input; không dùng **Scanner(System.in)** để hỏi người vận hành.
- Nếu chạy bằng script wrapper, script cũng không được in banner ra stdout trước khi chuyển quyền cho server.
- Bảo đảm encoding phù hợp và không pha trộn nhiều định dạng vào stream.

### 8.1. Ví dụ cấu hình Logback ghi stderr

Nếu dự án dùng Logback, một cấu hình **minh họa** cho file **logback-spring.xml**:

~~~xml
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
~~~

Đây chỉ là ví dụ khi Logback là hệ logging được chọn; nếu dự án dùng logging framework khác, cấu hình tương đương phải hướng output chẩn đoán sang **stderr**. Không thay đổi cấu hình logging chỉ với mục tiêu “ẩn lỗi”: vẫn cần thu log để chẩn đoán, nhưng không để log làm hỏng JSON-RPC.

### 8.2. Thông điệp thực tế khác ví dụ JSON nhiều dòng

Để dễ đọc, JSON trong bài được định dạng nhiều dòng. Nhưng với STDIO transport có khung thông điệp phân định theo dòng, payload cần được serialization chính xác. Ví dụ **hình dạng một message trên một dòng**:

~~~json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"warehouse-assistant","version":"1.0.0"}}}
~~~

Không nên tự dùng **println** tùy ý để gửi command; MCP SDK cần quản lý đọc/ghi, flush, request ID và lifecycle. Trong thử nghiệm thủ công, một dòng rỗng, dữ liệu Unicode sai encoding hoặc output không hợp lệ cũng có thể gây lỗi khó đoán.

## 9. Kiểm tra serverInfo và capability bằng MCP Client

Sau khi khởi chạy MCP Server STDIO, cách kiểm tra đúng là dùng một MCP Client/host tương thích để:

1. Khởi chạy process với **command + arguments** đúng.
2. Nhận initialize result và đọc **serverInfo.name**, **serverInfo.version**, **protocolVersion**, **capabilities**.
3. So sánh với metadata/config dự định xuất bản.
4. Gửi **notifications/initialized** theo vòng đời.
5. Nếu có **tools**, gọi **tools/list** và xác nhận tool **get_stock** cùng **inputSchema**.
6. Gửi **tools/call** với đối số hợp lệ, đọc kết quả và quan sát log ở stderr.
7. Thử yêu cầu không hợp lệ và xác nhận không có dữ liệu nhạy cảm rò qua lỗi.

### 9.1. Ví dụ cấu hình khởi chạy từ một host

Một số MCP Host có thể mô tả server STDIO bằng khối JSON tương tự:

~~~json
{
  "mcpServers": {
    "inventory": {
      "command": "java",
      "args": [
        "-jar",
        "/absolute/path/inventory-stdio-mcp.jar"
      ]
    }
  }
}
~~~

**Đây là cấu hình của một kiểu host thường gặp, không phải định dạng bắt buộc của Spring AI MCP Client starter.** Với Spring AI, cần kiểm tra các thuộc tính cấu hình MCP Client STDIO hoặc API tạo client của phiên bản đang dùng. Những nơi chạy Windows/Linux có quy tắc đường dẫn, dấu phân cách và môi trường process khác nhau; nên cấu hình đường dẫn tuyệt đối phù hợp với máy triển khai.

### 9.2. Tool discovery phải kiểm tra cả tên và schema

Ví dụ kết quả **tools/list** tối giản:

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "get_stock",
        "description": "Tra cứu số lượng khả dụng của SKU trong kho",
        "inputSchema": {
          "type": "object",
          "properties": {
            "sku": {
              "type": "string",
              "description": "Mã hàng"
            }
          },
          "required": ["sku"]
        }
      }
    ]
  }
}
~~~

Một tool có thể có metadata/schema khác tùy cách Spring AI suy luận Java method. Cần đối chiếu **schema thực sự trả về** và bảo đảm model có thể tạo arguments đúng kiểu; mô tả tool quá mơ hồ thường làm model chọn sai tool hoặc sai đối số.

### 9.3. Gọi tool sau khi khám phá

Request:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "get_stock",
    "arguments": {
      "sku": "SKU-18"
    }
  }
}
~~~

Kết quả minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"sku\":\"SKU-18\",\"available\":42}"
      }
    ],
    "isError": false
  }
}
~~~

**42** là số liệu giả. Tùy phiên bản giao thức/SDK, tool result có thể có thêm nội dung có cấu trúc. Quan trọng là request được xử lý bởi tool **get_stock** của **đúng server**, chứ không phải model tự suy luận số lượng hàng từ kiến thức có sẵn.

## 10. Kiểm soát tính đúng đắn giữa metadata và handler

Một MCP Server tốt không chỉ khởi động được mà còn phải **khai báo đúng khả năng thực sự hỗ trợ**.

| Tình huống | Vấn đề | Cách xử lý |
|---|---|---|
| **serverInfo.name** rỗng hoặc không ổn định | Khó nhận diện server và phân tích log. | Đặt tên cố định, có ý nghĩa nghiệp vụ. |
| **serverInfo.version** không khớp bản đang triển khai | Gây nhầm lẫn khi rollback hoặc tìm lỗi. | Đồng bộ với metadata phát hành/build. |
| Bật **tools** nhưng không đăng ký tool handler | Client nhìn thấy capability nhưng không gọi được tool. | Đăng ký provider và kiểm thử **tools/list/tools/call**. |
| Bật **resources** nhưng không có resource reader | Phương thức đọc tài nguyên có thể trả lỗi. | Chỉ công bố khi có handler và cơ chế kiểm soát quyền. |
| Bật **prompts** nhưng không có prompt provider | Client kỳ vọng **prompts/list/get** hoạt động. | Đăng ký đúng provider hoặc bỏ capability. |
| Bật **tools.listChanged** nhưng không phát notification | Client có thể tin danh sách được cập nhật tự động. | Triển khai notification hoặc không quảng cáo thuộc tính này. |
| Đăng ký tool nhưng **tools** không được công bố | Host có thể bỏ qua khám phá tool. | Kiểm tra cấu hình server/SDK và initialize response. |
| Server version thay đổi nhưng tool schema bị sửa không tương thích | Client cache tool cũ gọi sai arguments. | Versioning hợp đồng, kiểm thử client cũ, refresh discovery. |
| Client dùng protocol version không tương thích | Handshake hoặc các lời gọi sau đó lỗi. | Dùng SDK tương thích, kiểm tra initialize result trước thao tác. |

Cũng cần chú ý rằng **server capabilities không có chức năng phân quyền**. Khi **tools** được công bố, không có nghĩa mọi user đều được gọi tool, hoặc mọi SKU đều đọc được. Phải kiểm tra danh tính và quyền tại server/service theo ngữ cảnh đã xác thực, đồng thời giới hạn tập tool mà host cung cấp cho ChatClient.

### 10.1. Danh tính không phải bí mật xác thực

**serverInfo.name** có thể nói “inventory-stdio-mcp”; bất kỳ chương trình nào cũng có thể tự công bố tên đó. Tên/version **không chứng minh binary đáng tin, nguồn phát hành đúng hay server có quyền thực thi**. Với STDIO, host phải kiểm soát chính xác lệnh được khởi chạy, binary/script được phép chạy, hash/chữ ký khi có chính sách, quyền hệ điều hành, môi trường và secret cấp cho process.

Tên/version chủ yếu phục vụ **nhận diện và quan sát**. Chúng không thay thế kiểm tra trust của chương trình hoặc kiểm tra quyền ở service nghiệp vụ.

### 10.2. Không gửi bí mật qua metadata

Không đặt token, password, thông tin tài khoản hoặc nội dung cá nhân vào server name, server version, mô tả tool hay schema. Những thông tin này được trao đổi giữa các thành phần và có thể xuất hiện trong telemetry/debug log. Đối với server STDIO, cấu hình secret cần theo cơ chế vận hành an toàn của môi trường; không truyền dữ liệu bí mật qua stdout ngoài các tool results được kiểm soát và được phép.

## 11. Khả năng tương thích theo phiên bản

Khi nói “nâng cấp phiên bản”, phải chỉ rõ đang nâng cấp lớp nào:

- **Nâng Spring AI/MCP SDK**: có thể thay đổi starter, annotation, phương thức đăng ký provider, cơ chế capability tự động hoặc schema.
- **Nâng implementation version**: thay đổi phiên bản chương trình; không tự thay protocol version.
- **Nâng protocol version**: có thể thêm phương thức mới hoặc khác hợp đồng/điều kiện capability.
- **Nâng schema tool**: thay đổi loại dữ liệu/đối số của **get_stock**; ảnh hưởng các client đã khám phá và cache tool cũ.

Ví dụ, server implementation **1.2.0** hỗ trợ đúng một tool **get_stock(sku)**. Sau khi phát hành **1.3.0**, đội phát triển bổ sung tool **get_reorder_threshold**. Nếu danh sách tool chỉ thay đổi khi restart process, client sẽ khám phá lại ở phiên mới. Nếu tool có thể thay đổi khi process đang chạy và server thực sự phát sự kiện, server mới nên công bố **tools.listChanged: true**.

Không quyết định “version >= 1.3.0 thì chắc chắn có get_reorder_threshold” nếu không sở hữu một hợp đồng phân phối đồng nhất. Cách an toàn là đọc **capabilities**, sau đó đọc **tools/list** của phiên hiện tại và xác thực quyền.

## 12. Chẩn đoán lỗi khi initialize qua STDIO

Các lỗi handshake rất dễ bị quy về “MCP Server không chạy” dù nguyên nhân nằm ở dữ liệu stream hoặc metadata.

| Triệu chứng | Nguyên nhân phổ biến | Cách xác minh/sửa |
|---|---|---|
| Client báo JSON parse error ngay khi mở process | Banner Spring Boot, logger hoặc script in ra stdout. | Quan sát stdout thô; chuyển log sang stderr, tắt banner và output tự do. |
| Client không nhận được initialize response | Process thoát, lỗi đường dẫn, sai command/args hoặc chờ sai input. | Xem exit code, stderr và cách host tạo process. |
| Initialize response thiếu tên/version hoặc cấu trúc sai | Metadata/config không được map đúng, dùng SDK không tương thích. | Kiểm tra **serverInfo** thực nhận; đối chiếu cấu hình và dependency. |
| Client không nhìn thấy tool | **tools** không công bố, provider chưa đăng ký, tool discovery chưa chạy. | Kiểm tra initialize, bean registration, **tools/list**. |
| **tools/list** có tên nhưng **tools/call** lỗi | Handler không thực thi, schema arguments sai, quyền bị từ chối. | Kiểm tra tool callback, service và log stderr có correlation ID. |
| Client gửi **resources/read** nhưng server không hỗ trợ | Server không công bố **resources**. | Kiểm tra capability trước khi gọi; có fallback hoặc báo không khả dụng. |
| Lời gọi chạy được nhưng tool result không về | Process treo, stdout bị hỏng, lỗi serialization, timeout hoặc backend chậm. | Kiểm tra stderr, giới hạn thời gian và luồng protocol. |
| Chạy trực tiếp bằng terminal được nhưng host không chạy được | Khác thư mục làm việc, biến môi trường, PATH, quyền hoặc đường dẫn runtime. | Kiểm tra command/args và môi trường process do host tạo. |
| Đổi JAR nhưng client vẫn thấy serverInfo cũ | Đang chạy process cũ, đường dẫn binary cũ hoặc phiên chưa restart. | Xác minh process/binary và tạo lại session. |

### 12.1. Phân biệt lỗi giao thức và lỗi nghiệp vụ

- **Lỗi tạo process/transport**: không kết nối được stdin/stdout, EOF, lỗi encoding hoặc timeout.
- **Lỗi handshake/giao thức**: initialize sai cấu trúc, version không tương thích, JSON-RPC không hợp lệ, gọi method không hỗ trợ.
- **Lỗi tool execution**: **get_stock** nhận SKU không tồn tại, người dùng không được phép truy cập hoặc backend dữ liệu không khả dụng.

Một tool báo không tìm thấy SKU **không** có nghĩa serverInfo hoặc tools capability sai. Ngược lại, initialize lỗi **không** nên biến thành câu trả lời “SKU hết hàng”. Các lớp lỗi phải được phân biệt rõ trong logging và trong phản hồi cuối của ChatClient.

## 13. Kiểm thử để xác nhận khai báo đúng

Bộ kiểm thử tối thiểu cho một server STDIO có thể tổ chức như sau:

| Mã | Điều kiện thử | Dấu hiệu đạt |
|---|---|---|
| **T01 – Process startup** | Host khởi chạy JAR/executable. | Process sống, có thể nhận initialize; stdout không có banner/log tự do. |
| **T02 – Identity** | Client gửi initialize. | **serverInfo.name = inventory-stdio-mcp**, **serverInfo.version = 1.2.0**. |
| **T03 – Protocol** | Client gửi protocol version được hỗ trợ. | Server trả phiên bản tương thích và hoàn tất vòng đời initialize. |
| **T04 – Unsupported version** | Dùng client/server có version không tương thích. | Client xử lý rõ lỗi/không tiếp tục gọi tool với giả định sai. |
| **T05 – Tools capability** | Server cấu hình tool handler. | Initialize có **tools**; **tools/list** liệt kê **get_stock**. |
| **T06 – Tool schema** | Kiểm tra **get_stock.inputSchema**. | Có đối số **sku** kiểu chuỗi và ràng buộc cần thiết. |
| **T07 – Tool execution** | Gửi **get_stock(sku = SKU-18)**. | Có tool result đúng từ service; không có log trộn stdout. |
| **T08 – Invalid arguments** | Gửi SKU sai/thiếu. | Có lỗi hợp lệ, không thực thi với dữ liệu không hợp lệ. |
| **T09 – Missing capability** | Chạy server chỉ có tools. | Không công bố **resources/prompts**; host không gọi nhóm thiếu. |
| **T10 – Handler consistency** | Bật capability nhưng cố ý không đăng ký handler trong môi trường thử nghiệm. | Kiểm thử phát hiện lời hứa capability không được đáp ứng. |
| **T11 – Crash/restart** | Dừng process khi đang chờ tool. | Client báo lỗi và giải phóng phiên; không treo hoặc retry thao tác ghi mù quáng. |
| **T12 – Security** | Người dùng không có quyền đọc SKU thuộc kho khác. | Server/service từ chối; metadata và tool availability không vượt qua ủy quyền. |
| **T13 – Logging** | Phát log INFO/WARN/ERROR từ service. | Log nằm trên stderr hoặc sink riêng; stdout chỉ chứa thông điệp MCP. |
| **T14 – Version change** | Thay JAR bằng release có thêm tool. | Phiên mới nhận **serverInfo.version** và danh sách tool cập nhật. |

### 13.1. Kiểm thử bắt tay không phụ thuộc vào LLM

Để biết **serverInfo** và **capabilities** đúng, hãy kiểm tra trực tiếp bằng MCP Client/Inspector hoặc integration test sử dụng MCP SDK. Không cần đặt câu hỏi tự nhiên qua ChatClient để xác thực initialize; hành vi mô hình chọn tool có thể biến động.

Ngược lại, để kiểm tra đường tích hợp **ChatClient → ToolCallback → MCP Client → MCP Server**, có thể dùng fake model phản hồi tool call xác định hoặc mô hình thật trong kiểm thử end-to-end với mức chấp nhận phù hợp. Bằng cách tách lớp, lỗi metadata không bị nhầm với lỗi prompt/tool selection.

### 13.2. Cấu trúc kết quả kiểm thử cần ghi

Một báo cáo kiểm thử có thể ghi:

~~~text
Server process:          inventory-stdio-mcp
Server implementation:   1.2.0
Transport:               STDIO
Protocol (negotiated):   [giá trị thực từ initialize]
Server capabilities:     tools
Discovered tools:        get_stock
Initialize:              PASS
Stdout protocol purity:  PASS
Tool call get_stock:     PASS
Authorization negative:  PASS
Unexpected output:       NONE
~~~

Dấu ngoặc **[giá trị thực từ initialize]** nhấn mạnh rằng không nên hardcode protocol version theo server name/version. Những thông tin như token, API key, nội dung khách hàng hoặc log nhạy cảm không cần đưa vào biên bản kiểm thử.

## 14. Bài tập thực hành

Hãy tạo một ứng dụng **Spring AI MCP Server qua STDIO** mang tên **inventory-stdio-mcp**, phiên bản implementation **1.2.0**, công bố tool **get_stock** với tham số chuỗi **sku**. Nguồn dữ liệu thử nghiệm có SKU **SKU-18** với tồn kho **42**. Chưa cần resource hoặc prompt.

### Yêu cầu triển khai

1. Chọn starter MCP Server có STDIO transport tương thích với phiên bản Spring AI của dự án.
2. Khai báo name/version của server; tắt banner và đưa log sang stderr.
3. Tạo service trả kết quả tra tồn kho và callback tool phù hợp.
4. Chỉ công bố **tools** nếu đó là khả năng đã được đăng ký; không bật thêm resources, prompts hoặc completions khi chưa có handler.
5. Dùng MCP Client/Inspector khởi chạy process, initialize rồi đọc **serverInfo**, **protocolVersion** và **capabilities**.
6. Gọi **tools/list** và **tools/call**, kiểm tra kết quả.
7. Ghi nhận hai lỗi thử nghiệm: một lần cố ý bật banner trên stdout để quan sát parse failure và một lần gọi SKU không tồn tại.
8. Phác thảo cách bổ sung **prompts** trong lần phát hành tiếp theo, gồm handler cần có và điều kiện cập nhật capability.

### Câu hỏi tự kiểm tra

**Câu 1.** Tại sao đổi **serverInfo.version** từ **1.2.0** thành **2.0.0** không có nghĩa server tự động hỗ trợ protocol version mới?

**Đáp án gợi ý:** server version chỉ là metadata của implementation. Protocol version được đề xuất, lựa chọn và kiểm tra trong initialize theo các phiên bản SDK/protocol hai bên hỗ trợ.

**Câu 2.** Server trả **capabilities: {tools: {}}**. Có thể gọi **get_stock** ngay không?

**Đáp án gợi ý:** cần xác nhận server đã initialize, gọi **tools/list** để biết **get_stock** có tồn tại/schema thế nào và kiểm tra quyền. Capability tools chỉ nói server công bố nhóm công cụ.

**Câu 3.** Server bật **resources: {}** nhưng chưa có handler **resources/read**. Vấn đề gì xảy ra?

**Đáp án gợi ý:** metadata và implementation mâu thuẫn, khiến client hợp lệ gọi một chức năng được quảng cáo nhưng không có xử lý. Phải đăng ký đúng handler hoặc không công bố capability.

**Câu 4.** Một dòng “Spring Boot started” xuất hiện trên stdout của server STDIO có thể gây hậu quả gì?

**Đáp án gợi ý:** client tưởng đó là thông điệp protocol, gặp lỗi parse/framing và có thể không hoàn tất handshake. Dùng stderr cho log, tắt banner và kiểm tra wrapper script.

**Câu 5.** Trong initialize request, client công bố **sampling**. Điều đó có làm MCP Server tự động có **tools** hoặc **prompts** không?

**Đáp án gợi ý:** không. Sampling thuộc khả năng client/host cung cấp để server có thể yêu cầu model; tools/prompts thuộc khả năng server công bố và phải có handler riêng.

## 15. Ghi nhớ khi xây dựng MCP Server đầu tiên

- **serverInfo.name và serverInfo.version** nhận diện implementation MCP Server; **protocolVersion** biểu thị phiên bản hợp đồng MCP của phiên giao tiếp.
- **Capabilities** là lời cam kết về nhóm chức năng đã có: **tools**, **resources**, **prompts**, **logging**, **completions** và phần mở rộng tương ứng.
- Các thuộc tính **listChanged** và **subscribe** là khả năng tùy chọn, không tự xuất hiện chỉ vì bật capability nhóm.
- **Đăng ký handler rồi công bố capability nhất quán**; client vẫn phải khám phá tool cụ thể, kiểm tra quyền và xử lý lỗi runtime.
- Với **STDIO**, **stdin/stdout là kênh protocol**, **stderr dành cho log**; output tự do trên stdout có thể phá hỏng kết nối MCP.
- **Spring AI ChatClient** sử dụng tool đã được MCP Client khám phá thông qua callback; ChatClient không tự quyết định danh tính hay khả năng của server.
- Cấu hình và API thay đổi theo phiên bản Spring AI/MCP SDK: kiểm tra initialize response và các lời gọi thật là cách xác nhận implementation đã công bố đúng.

Khi tên, phiên bản và capabilities được khai báo chính xác, MCP Client có cơ sở an toàn hơn để kết nối, khám phá công cụ và chuyển kết quả nghiệp vụ cho ChatClient. Đây là bước nền để mở rộng một **SPRING_AI_MCP** STDIO Server từ một tool đọc tồn kho sang resources, prompts và nhiều tác vụ nghiệp vụ có kiểm soát.

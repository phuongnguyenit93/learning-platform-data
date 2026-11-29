# Phân biệt MCP với REST API, tool calling và tích hợp trực tiếp

> **Chương:** Tổng quan và kiến trúc Spring AI MCP  
> **Phạm vi:** Cách Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI khám phá và sử dụng công cụ, tài nguyên, prompt qua một hợp đồng chung; phân biệt MCP với những kỹ thuật tích hợp vốn đã có trong hệ thống.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **MCP**, **REST API**, **tool calling** và **tích hợp trực tiếp** đang giải quyết những vấn đề khác nhau ở tầng nào.
- Mô tả đường đi của một lời gọi công cụ từ người dùng qua `ChatClient`, mô hình, MCP Client, MCP Server đến hệ thống nghiệp vụ.
- Quyết định khi nào nên dùng adapter trực tiếp, khi nào nên đóng gói khả năng thành MCP Server và khi nào cần phối hợp cả REST API lẫn MCP.
- Nhận diện tác động của transport, phân quyền, kiểm soát tham số, lỗi mạng và độ trễ đối với một ứng dụng Spring AI sử dụng MCP.
- Tránh các nhầm lẫn như “MCP thay thế REST”, “mô hình tự gọi MCP Server” hoặc “khai báo `@Tool` tức là đã có một MCP Server”.

## 1. Bài toán: ứng dụng AI cần thao tác với dữ liệu và chức năng bên ngoài

Giả sử người dùng hỏi trợ lý bán hàng:

> “Mã SP-42 còn bao nhiêu sản phẩm trong kho? Nếu còn hàng thì cho biết ngày dự kiến giao.”

Mô hình ngôn ngữ có thể hiểu câu hỏi, nhưng bản thân nó không biết tồn kho mới nhất hay lịch giao từ hệ thống nội bộ. Ứng dụng cần truy cập một hoặc nhiều dịch vụ nghiệp vụ: kho, đơn hàng, vận chuyển. Có nhiều cách nối các thành phần này:

1. Ứng dụng Spring Boot gọi thẳng service hoặc SDK đang có.
2. Ứng dụng gọi REST API của hệ thống kho.
3. Ứng dụng khai báo một `tool` cho mô hình; khi mô hình yêu cầu dùng tool, ứng dụng thực thi logic tương ứng.
4. Ứng dụng kết nối MCP Server đã công bố công cụ tra cứu kho; MCP Client thực hiện việc khám phá và gọi công cụ theo giao thức MCP.

Bốn mô tả trên **không cùng một tầng trừu tượng**, cũng không loại trừ nhau. Ví dụ, một lần tool calling có thể được thực thi qua MCP; MCP Server lại có thể dùng REST API để truy vấn kho.

## 2. Bốn khái niệm, bốn vai trò

### 2.1. Tích hợp trực tiếp: ứng dụng biết chính xác đối tác cần gọi

Tích hợp trực tiếp nghĩa là mã ứng dụng phụ thuộc vào một service, thư viện, SDK, DAO hoặc adapter cụ thể:

```java
// Ví dụ giản lược: ứng dụng tự quyết định lúc nào gọi service.
InventoryResult result = inventoryService.lookup("SP-42");
```

Điểm mạnh là đường thực thi ngắn, kiểu dữ liệu rõ ràng, dễ debug và dùng lại logic nghiệp vụ hiện có. Đổi lại, nếu ứng dụng phải truy cập nhiều hệ thống của nhiều nhóm phát triển, nó thường cần những adapter và cách cấu hình riêng. Việc chuyển công cụ sang một ứng dụng AI khác cũng đòi hỏi tích hợp lại.

“Tích hợp trực tiếp” nói về **mức độ gắn kết trong mã ứng dụng**; nó không tự quy định HTTP, JSON-RPC hay cơ chế mà mô hình yêu cầu công cụ.

### 2.2. REST API: hợp đồng HTTP cho hệ thống tiêu thụ dữ liệu và chức năng

REST API thường công bố tài nguyên hoặc thao tác qua HTTP, sử dụng các phương thức như `GET`, `POST`, `PATCH`, `DELETE`, mã trạng thái HTTP và payload JSON.

```http
GET /api/inventory/SP-42 HTTP/1.1
Host: inventory.internal
Authorization: Bearer <access-token>
```

Một REST API dùng tốt cho frontend, mobile, dịch vụ nội bộ lẫn MCP Server. Nó không mặc định diễn đạt “đây là một tool phù hợp để mô hình gọi”, không có quy trình chung ở cấp MCP để liệt kê `tools`, `resources`, `prompts`, và không tự biến mô hình ngôn ngữ thành tác nhân gọi API.

OpenAPI có thể mô tả REST endpoint, tham số và schema; từ đó có thể xây adapter tool calling hoặc MCP. Tuy nhiên, **OpenAPI/REST và MCP là các hợp đồng khác nhau**. Chúng có thể bổ trợ, không bắt buộc thay thế nhau.

### 2.3. Tool calling: mô hình đề nghị một thao tác có cấu trúc

Tool calling (thường còn gọi function calling) là cơ chế ở tầng **mô hình và bộ điều phối ứng dụng**:

1. Ứng dụng cung cấp cho mô hình tên tool, mô tả và schema của tham số.
2. Mô hình, tùy ngữ cảnh, trả về một yêu cầu gọi tool cùng đối số.
3. **Ứng dụng thực thi** tool được chọn, nhận kết quả và thường gửi kết quả trở lại mô hình để mô hình soạn câu trả lời.

Ví dụ payload mang ý nghĩa yêu cầu gọi công cụ (cú pháp thực tế phụ thuộc nhà cung cấp mô hình):

```json
{
  "name": "check_stock",
  "arguments": {
    "sku": "SP-42"
  }
}
```

Tool calling **không định nghĩa cách kết nối với hệ thống nghiệp vụ**. Phần thực thi có thể là một phương thức Java, REST client, truy vấn cơ sở dữ liệu, hàng đợi thông điệp hoặc MCP Client. Mô hình đưa ra yêu cầu; mã ứng dụng cùng chính sách của ứng dụng mới quyết định có thực hiện hay không.

Trong Spring AI, `ChatClient` và các `ToolCallback` / `ToolCallbackProvider` giúp mô tả, đăng ký và thực thi tool trong vòng tương tác với mô hình.

### 2.4. MCP: giao thức chung giữa ứng dụng AI và nhà cung cấp khả năng

**Model Context Protocol (MCP)** chuẩn hóa cách một ứng dụng có MCP Client tương tác với MCP Server. Các đối tượng quan trọng gồm:

| Đối tượng MCP | Vai trò chính | Ví dụ trong hệ thống kho |
|---|---|---|
| **Tool** | Một thao tác có tên, mô tả, schema đầu vào để client có thể gọi | `check_stock(sku)`, `estimate_delivery(zipCode)` |
| **Resource** | Dữ liệu hoặc nội dung được công bố để client đọc theo URI | `inventory://policy/reservation` |
| **Prompt** | Mẫu prompt có tên và có thể có tham số, cho client lấy và sử dụng | `explain_low_stock(sku)` |
| **MCP Server** | Công bố và thực thi các khả năng MCP | Tiến trình hoặc dịch vụ bọc hệ thống kho |
| **MCP Client** | Thiết lập phiên, khám phá và yêu cầu khả năng từ một server | Thành phần trong ứng dụng Spring AI |
| **Host** | Ứng dụng quản lý trải nghiệm AI và một hay nhiều MCP Client | Trợ lý nội bộ sử dụng Spring AI |

Các thông điệp MCP dùng mô hình yêu cầu/phản hồi dựa trên **JSON-RPC 2.0**, cùng quá trình khởi tạo, thương lượng khả năng và những thao tác như `tools/list`, `tools/call`. MCP cũng quy định các cơ chế thông báo/thay đổi tùy khả năng hai phía công bố.

MCP chuẩn hóa **hợp đồng giữa client và server**, trong khi REST chuẩn hóa cách một dịch vụ HTTP bộc lộ giao diện tài nguyên; còn tool calling mô tả **quyết định gọi công cụ ở phía mô hình**.

Không phải server nào cũng hỗ trợ cả tools, resources và prompts. Việc MCP Client kết nối thành công không có nghĩa mọi loại khả năng đều tồn tại hoặc được tự động đưa vào `ChatClient`.

## 3. Bảng so sánh theo góc nhìn kiến trúc

| Tiêu chí | Tích hợp trực tiếp | REST API | Tool calling | MCP |
|---|---|---|---|---|
| Câu hỏi chính | “Ứng dụng gọi mã nào?” | “Client HTTP gọi endpoint nào?” | “Mô hình đề nghị gọi thao tác nào?” | “Ứng dụng AI khám phá và sử dụng khả năng bên ngoài theo hợp đồng nào?” |
| Tầng chính | Mã ứng dụng/adapter | Giao diện dịch vụ | Tương tác mô hình–ứng dụng | Giao thức client–server cho ngữ cảnh và công cụ AI |
| Đơn vị giao diện | Phương thức, SDK, lớp | URI, HTTP method, request/response | Tên tool, mô tả, schema tham số | Tools, resources, prompts và các khả năng đã thương lượng |
| Khám phá | Theo mã/config của ứng dụng | Có thể dùng tài liệu hoặc OpenAPI | Ứng dụng khai báo công cụ cho mô hình | Client có thể gọi các phương thức liệt kê khả năng |
| Thực thi | Ứng dụng gọi trực tiếp | HTTP server xử lý request | Runtime của ứng dụng chạy tool | MCP Client yêu cầu MCP Server chạy tool |
| Phụ thuộc | Cao vào API/thư viện cụ thể | Vào hợp đồng HTTP | Vào API tool calling của mô hình và runtime | Vào phiên bản giao thức, khả năng và transport của MCP |
| Tình huống nổi bật | Một hệ thống, ít điểm tích hợp | Dịch vụ phục vụ nhiều loại consumer | Cần mô hình lựa chọn thao tác theo ngữ cảnh | Muốn nhiều ứng dụng AI tái sử dụng bộ công cụ nhất quán |
| Bảo mật | Theo service/account trong ứng dụng | HTTP auth, authorization, API gateway | Kiểm soát việc mô hình được phép yêu cầu tool nào | Xác thực/kênh kết nối, phân quyền từng công cụ, bảo vệ dữ liệu và downstream |
| Chi phí tích hợp | Thấp ban đầu, tăng theo số đối tác | Cần client HTTP và mapping | Cần schema, bộ điều phối và handler | Cần server/client MCP, lifecycle và quản trị khả năng |

Cột “tool calling” là lớp **có thể đặt bên trên** ba cơ chế còn lại. Trong thực tế, một ứng dụng AI thường dùng **tool calling + MCP + REST** trong cùng một yêu cầu.

## 4. Một luồng yêu cầu, nhiều lớp phối hợp

```mermaid
flowchart LR
    U["Người dùng"] --> A["Ứng dụng Spring AI<br/>ChatClient + chính sách"]
    A -->|"Prompt + khai báo tool"| M["Mô hình ngôn ngữ"]
    M -->|"Đề nghị tool call"| A
    A -->|"Gọi ToolCallback"| C["MCP Client"]
    C <-->|"JSON-RPC<br/>stdio / Streamable HTTP"| S["MCP Server"]
    S -->|"SDK hoặc HTTP REST"| B["Hệ thống kho"]
    B --> S
    S --> C
    C --> A
    A -->|"Kết quả tool"| M
    M -->|"Câu trả lời"| A
    A --> U
```

Với câu hỏi “SP-42 còn hàng không?”, diễn tiến cụ thể có thể là:

1. MCP Client kết nối MCP Server, hoàn thành khởi tạo và khám phá tool `check_stock`. Trong ứng dụng Spring AI, một adapter `ToolCallbackProvider` khiến tool được mô hình nhìn thấy qua `ChatClient`.
2. Mô hình nhận câu hỏi, tên tool, mô tả và schema, rồi đề nghị `check_stock({"sku":"SP-42"})`.
3. Runtime của `ChatClient` xác định tool tương ứng; chính sách ứng dụng kiểm tra quyền và tính hợp lệ của tham số; `ToolCallback` chuyển yêu cầu sang MCP Client.
4. MCP Client gửi yêu cầu `tools/call`; MCP Server kiểm tra, thực thi nghiệp vụ thông qua service/REST API và trả kết quả.
5. Kết quả trở lại runtime và có thể được gửi vào ngữ cảnh mô hình; mô hình diễn đạt câu trả lời bằng ngôn ngữ tự nhiên.

**Ba ranh giới cần nhớ:**

- **Mô hình → ứng dụng:** tool calling là một *đề xuất thao tác có cấu trúc*; không trao quyền cho mô hình tự nối vào cơ sở dữ liệu.
- **Ứng dụng → MCP Server:** MCP Client giao tiếp theo giao thức MCP qua transport đã cấu hình.
- **MCP Server → hệ thống nghiệp vụ:** server có thể dùng REST, JDBC, SDK hoặc logic Java; phần này không bị MCP bắt buộc phải theo công nghệ nào.

Với ứng dụng chỉ gọi một service nội bộ ổn định, bạn có thể bỏ MCP Client/MCP Server và đăng ký `@Tool` trực tiếp trên service adapter. Khi nhiều host AI cùng dùng bộ công cụ, MCP giúp đặt giao diện công cụ tại một nơi.

## 5. MCP có thay REST API hay tool calling không?

### MCP và REST có thể cùng tồn tại

Giả sử hệ thống kho đã có `GET /api/inventory/{sku}`. MCP Server có thể giữ nguyên REST API ấy và công bố tool `check_stock`. Client gọi tool ở mức ngữ nghĩa phù hợp cho AI, còn MCP Server dịch request thành lời gọi REST và xử lý response.

```mermaid
flowchart LR
    H["Trợ lý AI A"] --> C1["MCP Client A"]
    J["Trợ lý AI B"] --> C2["MCP Client B"]
    C1 --> S["MCP Server: inventory"]
    C2 --> S
    S --> R["REST API kho hiện hữu"]
    W["Web / mobile / ERP"] --> R
```

Lợi ích: ứng dụng AI A và B có thể dùng cùng schema tool và mô tả; frontend/ERP vẫn sử dụng REST như trước. MCP cũng có thể expose resource/prompt mà REST API trước đó chưa cấu trúc theo cách tiện cho AI.

Chi phí: phát sinh một lớp triển khai, kết nối và quản trị. Nếu chỉ có một ứng dụng nhỏ, cách tích hợp trực tiếp có thể đơn giản và phù hợp hơn.

### MCP và tool calling làm hai việc nối tiếp

Một MCP Server có thể công bố `check_stock`, nhưng **MCP không buộc mô hình phải gọi tool ấy**. Runtime quyết định công bố những tool nào cho mô hình, mô hình chọn hoặc không chọn và ứng dụng quyết định yêu cầu có hợp lệ để thực thi không.

Tương tự, `@Tool` trong Spring AI có thể phục vụ tool calling trực tiếp trong cùng JVM. Khi cung cấp tool đó qua MCP Server, ứng dụng khác mới khám phá/gọi nó bằng MCP. **Có `@Tool` không đồng nghĩa đã triển khai MCP transport và server**.

### “MCP là REST dành cho AI” chỉ là cách nói gần đúng

MCP thường dùng schema đầu vào có cấu trúc và có thể chạy qua HTTP, nhưng không được đồng nhất với tập endpoint REST. Các phương thức khám phá, vòng đời phiên, capabilities, resources/prompts và transport như `stdio` khiến cách vận hành khác một REST API thông thường.

## 6. Khi xây bằng Spring AI, đặt trách nhiệm đúng chỗ

Spring AI cung cấp hai nhóm hỗ trợ liên quan:

- **Spring AI tool calling:** cho phép đăng ký các callback và để `ChatClient` điều phối yêu cầu tool của mô hình. Tool có thể chạy trong cùng ứng dụng.
- **Spring AI MCP:** hỗ trợ triển khai MCP Server và MCP Client, đưa các công cụ MCP được khám phá vào cơ chế tool calling của Spring AI thông qua adapter tương thích.

Một ví dụ công cụ Java được tái sử dụng tại MCP Server:

```java
// Đoạn mã minh họa; các import và InventoryService là thành phần dự án.
record StockResult(String sku, int available) {}

public class InventoryTools {
    private final InventoryService inventory;

    public InventoryTools(InventoryService inventory) {
        this.inventory = inventory;
    }

    @Tool(description = "Tra cứu số lượng tồn kho khả dụng theo mã SKU; chỉ đọc.")
    public StockResult checkStock(String sku) {
        if (sku == null || !sku.matches("[A-Z0-9-]{2,32}")) {
            throw new IllegalArgumentException("SKU không hợp lệ");
        }
        return inventory.findStock(sku);
    }
}

@Configuration
class ToolConfiguration {
    @Bean
    ToolCallbackProvider inventoryCallbacks(InventoryService inventory) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new InventoryTools(inventory))
                .build();
    }
}
```

Trong ứng dụng thông thường, provider trên có thể được truyền thẳng cho `ChatClient`; khi chạy cùng starter MCP Server phù hợp, Spring AI có thể công bố các callback đó thành MCP tools. Chọn starter server theo cách triển khai, ví dụ `spring-ai-starter-mcp-server` cho stdio hoặc dòng starter `spring-ai-starter-mcp-server-webmvc` cho tích hợp web. Tên artifact, thuộc tính transport và API adapter cụ thể cần đối chiếu **phiên bản Spring AI/MCP SDK đang khóa trong dự án**.

Ví dụ cấu hình danh tính server (mang tính minh họa):

```yaml
spring:
  ai:
    mcp:
      server:
        name: inventory-mcp-server
        version: 1.0.0
```

Phía ứng dụng tiêu thụ, MCP Client được cấu hình tới server, thực hiện discovery và tạo `ToolCallbackProvider`/adapter tương ứng. `ChatClient` vẫn sử dụng giao diện tool calling thông thường:

```java
// mcpToolCallbacks: provider được tạo từ các MCP Client đã kết nối.
// Cách tạo/wiring provider phụ thuộc phiên bản Spring AI và starter.
@Bean
ChatClient inventoryAssistant(ChatClient.Builder builder,
                              ToolCallbackProvider mcpToolCallbacks) {
    return builder
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
}
```

Mẫu trên cho thấy vai trò của adapter, **không phải dự án Spring Boot hoàn chỉnh để copy chạy ngay**: còn phải khai báo dependency, kết nối model, cấu hình MCP client, xác thực và định nghĩa `InventoryService`. Một MCP Client có thể gom tool từ nhiều server; cần tránh trùng tên tool hoặc công bố tool không phù hợp với quyền của người dùng.

### Bài thực hành đối chiếu trực tiếp và MCP

Dùng cùng nghiệp vụ “tra cứu tồn kho” để so sánh hai cấu hình:

| Cách A: tool tại chỗ | Cách B: tool qua MCP |
|---|---|
| Đăng ký `InventoryTools` thành `ToolCallbackProvider` ngay trong ứng dụng có `ChatClient` | Chạy `InventoryTools` trong MCP Server; cấu hình MCP Client tại ứng dụng có `ChatClient` |
| Khi mô hình yêu cầu `checkStock`, callback gọi `InventoryService` tại chỗ | Khi mô hình yêu cầu tool đã khám phá, callback adapter chuyển sang `tools/call` |
| Không cần kết nối MCP hay transport | Phải xử lý khởi tạo kết nối, danh sách tool, kết quả và lỗi giao thức |
| Phù hợp logic nội bộ, triển khai đơn giản | Phù hợp tái sử dụng tool cho nhiều host AI, có ranh giới triển khai riêng |

Để so sánh công bằng, giữ **cùng câu hỏi, schema và dữ liệu kho**, rồi quan sát log số lần gọi và kết quả. Với cách B, lần lượt kiểm chứng server công bố tool, client liệt kê được tool và `ChatClient` thực sự gọi nó. Đừng suy ra MCP đã chạy chỉ vì mô hình trả lời có vẻ hợp lý.

## 7. Chọn transport là quyết định triển khai, không phải quyết định của mô hình

MCP định nghĩa giao tiếp client–server; transport quyết định thông điệp đi qua môi trường nào.

| Transport | Đặc điểm | Dùng khi | Lưu ý vận hành |
|---|---|---|---|
| **stdio** | MCP Client chạy/kết nối một tiến trình và trao đổi thông điệp qua stdin/stdout | Tool cục bộ, developer tool, tác vụ trong cùng máy hoặc môi trường kiểm soát | Phải quản lý tiến trình, môi trường và phân quyền hệ điều hành; không in log tùy ý lên stdout của protocol |
| **Streamable HTTP** | Client và server giao tiếp qua HTTP theo đặc tả MCP hiện đại, có thể dùng luồng khi cần | MCP Server chạy độc lập, cần triển khai mạng, cân bằng tải, bảo vệ bằng gateway | Cần cấu hình endpoint, auth, timeout, session/cơ chế kết nối đúng phiên bản |
| **HTTP + SSE kiểu cũ** | Cơ chế transport xuất hiện trong các triển khai MCP đời trước | Tương thích với hệ thống/SDK chưa chuyển đổi | Không giả định các endpoint cũ tương đương Streamable HTTP; kiểm tra độ tương thích client/server |

MCP **không mặc định là WebSocket**, cũng không bắt buộc một MCP Server phải chạy qua Internet. Khi triển khai với Spring AI, lựa chọn starter (cục bộ/web), cấu hình protocol/transport và phiên bản SDK phải tương thích ở hai đầu.

Đừng nhầm transport với tool calling: một mô hình có thể yêu cầu `check_stock` theo cùng schema dù callback tại chỗ, truyền qua stdio hay gửi tới MCP Server ở xa.

## 8. Phân quyền, dữ liệu và độ tin cậy: phần MCP không tự làm thay

Một hợp đồng giao thức chung tạo khả năng tương tác, nhưng **không tự cấp quyền an toàn**. Một triển khai thực tế cần bảo vệ ít nhất bốn ranh giới:

1. **Ứng dụng ↔ mô hình:** chỉ đăng ký tool được phép theo người dùng/ngữ cảnh; mô tả tool không phải cơ chế phân quyền. Với thao tác ghi/xóa/gửi, cân nhắc bước xác nhận và giới hạn tác vụ.
2. **MCP Client ↔ MCP Server:** xác thực kết nối phù hợp transport, giới hạn server được tin cậy, bảo vệ token/bí mật và kiểm tra chứng chỉ khi kết nối HTTP. Với HTTP remote, áp dụng cơ chế xác thực/ủy quyền mà phiên bản MCP và hạ tầng hỗ trợ.
3. **MCP Server ↔ backend:** xác thực người gọi, kiểm tra phạm vi quyền đối với từng tool và từng bản ghi; tuyệt đối không dựa vào việc mô hình đã “chọn đúng tool” để cho phép truy cập dữ liệu.
4. **Kết quả tool/resource ↔ prompt mô hình:** coi nội dung từ hệ thống ngoài là dữ liệu **không đáng tin cậy về mặt chỉ thị**; tránh để câu chữ trong nội dung đó trở thành lệnh vượt chính sách (prompt injection).

Ví dụ: một tool `getOrder(orderId)` không được trả đơn hàng của người khác chỉ vì AI gửi đúng mã đơn. MCP Server hoặc backend phải xác thực danh tính người dùng và kiểm tra quyền trên đơn hàng đó. Nếu một MCP Server chỉ có quyền của tài khoản service chung, ứng dụng cần quy tắc rõ ràng để truyền và áp dụng danh tính/quyền của người dùng cuối, hoặc chỉ công bố công cụ trong phạm vi dữ liệu cho phép.

Ngoài ra, giới hạn kích thước kết quả, làm sạch dữ liệu nhạy cảm trước khi đưa vào mô hình, kiểm soát số lần gọi, ghi audit log với mã tương quan và ẩn token/PII trong log.

## 9. Lựa chọn phương án theo bài toán

| Bối cảnh | Phương án phù hợp | Lý do |
|---|---|---|
| Một ứng dụng Spring AI, vài thao tác Java nội bộ, không cần chia sẻ | `@Tool` / `ToolCallback` trực tiếp | Ít thành phần, dễ theo dõi và kiểm thử |
| Nhiều dịch vụ truyền thống cần gọi nhau qua HTTP | REST API và client/SDK | Đáp ứng các consumer ngoài AI và tận dụng hợp đồng HTTP |
| Ứng dụng muốn mô hình tự quyết định lúc nào tra cứu kho | Tool calling, handler có thể gọi Java/REST/MCP | Đây là năng lực điều phối mô hình, độc lập cách gọi backend |
| Nhiều host AI cùng cần bộ công cụ kho, tài liệu và prompt | MCP Server + MCP Client | Chia sẻ giao diện, khám phá khả năng và giảm số adapter riêng theo từng host |
| Đã có REST API ổn định, muốn thêm kênh dành cho AI | MCP Server bọc REST API | Tận dụng hệ thống cũ và thêm hợp đồng công cụ dành cho AI |
| Tool chạy trên máy người dùng/CI được cô lập | MCP stdio | Không cần chạy dịch vụ HTTP riêng |
| Tool chia sẻ giữa nhiều ứng dụng từ các máy khác nhau | MCP qua HTTP tương thích | Thuận tiện vận hành mạng, phân quyền và quan sát tập trung |

Các quyết định cần cân nhắc thêm: thời gian phản hồi, mức chịu lỗi, quyền của người gọi, vòng đời triển khai, ngôn ngữ/kỹ thuật đã dùng, khả năng tái sử dụng, và chi phí quản trị server/client. “Dùng MCP ở mọi chỗ” không phải mục tiêu thiết kế.

## 10. Kiểm thử và xử lý lỗi theo đúng tầng

Một chatbot có thể thất bại dù mỗi thành phần riêng lẻ vẫn chạy. Phân loại triệu chứng giúp tránh debug nhầm chỗ:

| Triệu chứng | Tầng cần kiểm tra trước | Kiểm chứng đề xuất |
|---|---|---|
| MCP Client không kết nối | Transport, tiến trình/HTTP, auth, tương thích phiên bản | Kiểm tra khởi tạo phiên, endpoint, log server, timeout, chứng chỉ |
| MCP Client kết nối nhưng không thấy `check_stock` | MCP discovery và cấu hình server | Kiểm tra server khai báo tools, gọi `tools/list`; xem adapter đã export provider chưa |
| Tool xuất hiện nhưng mô hình không chọn | Tool calling, mô tả/schema, prompt và chính sách ứng dụng | Ghi nhận tool definitions gửi tới model; thử yêu cầu rõ ràng; không coi câu trả lời tự suy đoán là bằng chứng gọi tool |
| Model đề nghị tool nhưng không thực thi | Runtime callback, allowlist, validation, mapping tên | Theo dõi việc runtime nhận tool call và ánh xạ sang callback |
| `tools/call` lỗi tham số | Schema, validation, chuyển kiểu dữ liệu | Thử input hợp lệ, thiếu trường, sai kiểu, giá trị biên |
| Tool trả `403` hoặc lỗi quyền | MCP Server/backend authorization | Kiểm tra quyền người dùng, quyền service account, phạm vi tài nguyên |
| Chậm hoặc timeout | Mạng/transport, số lần gọi tool, downstream | Đo thời gian theo từng chặng; đặt timeout, retry có kiểm soát và circuit breaker khi thích hợp |
| Mô hình diễn đạt sai kết quả tool | Dữ liệu đầu ra, cách đưa kết quả lại vào prompt | So sánh kết quả `tools/call` với câu trả lời; hiển thị nguồn hoặc dữ liệu gốc khi cần |

### Bộ ca thử tối thiểu cho `check_stock`

- **Happy path:** SKU tồn tại, người dùng có quyền; kết quả số lượng đúng với backend.
- **Validation:** SKU rỗng, định dạng lạ, tham số thiếu hoặc sai kiểu; tool từ chối có thông báo rõ.
- **Authorization:** tài khoản không có quyền kho/chi nhánh không lấy được dữ liệu thuộc phạm vi khác.
- **Không khả dụng:** MCP Server ngắt kết nối hoặc REST backend trả lỗi; `ChatClient` thông báo không tra cứu được, không bịa số lượng.
- **Timeout và retry:** giả lập dịch vụ phản hồi chậm; với thao tác có tác dụng phụ, chỉ retry khi đã thiết kế chống thực thi lặp (ví dụ idempotency key).
- **An toàn nội dung:** dữ liệu kho chứa nội dung giả mạo chỉ dẫn cho AI; bộ điều phối không xem chỉ dẫn ấy là yêu cầu hợp lệ.
- **Không gọi nhầm:** câu hỏi thuần giải thích không cần lấy tồn kho thì tool không bị gọi vô ích.

Đo riêng thời gian mô hình suy luận, thời gian MCP Client/Server và thời gian backend; tổng độ trễ sẽ tăng theo số lần mô hình gọi công cụ. Với dữ liệu thay đổi thường xuyên, tránh cache mù quáng kết quả tool nếu chưa có quy tắc hết hạn.

## 11. Các ngộ nhận thường gặp

**“MCP thay được REST API của hệ thống nghiệp vụ.”** Không nhất thiết. MCP cung cấp giao diện AI có cấu trúc; REST vẫn có thể là nền tảng phục vụ web/mobile/backend và chính MCP Server.

**“Tool calling chính là MCP.”** Tool calling là quá trình mô hình đề nghị thao tác và ứng dụng xử lý. MCP là một trong các cách mà ứng dụng thực thi hoặc truy cập thao tác đó.

**“Đã khai báo `@Tool` thì client bất kỳ sẽ thấy.”** Với tool tại chỗ, chỉ ứng dụng đã đăng ký callback sử dụng được. Muốn client khác khám phá qua MCP, cần MCP Server hoạt động và công bố tool qua transport tương thích.

**“Mô hình gọi thẳng MCP Server.”** Thông thường mô hình chỉ tạo yêu cầu tool; ứng dụng host/runtime phối hợp với MCP Client thực hiện lời gọi thực tế.

**“MCP đã chuẩn hóa nên không cần kiểm tra quyền.”** Giao thức không thay thế kiểm soát truy cập tại server và backend. Khám phá được tool không có nghĩa người dùng được phép gọi mọi tham số hay đọc mọi dữ liệu.

**“Resource và prompt của MCP tự động là tool gọi được.”** Chúng là các loại khả năng riêng. Cách host tải và sử dụng resources/prompts tùy thiết kế ứng dụng; không mặc định xuất hiện dưới dạng `ToolCallback`.

## 12. Ghi nhớ bằng một tình huống

Người dùng yêu cầu: “Kiểm tra tồn kho SP-42.”

- **Tool calling** trả lời: *Khi nào mô hình đề nghị kiểm tra và gửi những tham số gì?*
- **MCP** trả lời: *Ứng dụng AI tìm thấy tool ở đâu và gọi nó qua hợp đồng chung thế nào?*
- **REST API** trả lời: *Dịch vụ kho hiện hữu nhận và xử lý yêu cầu HTTP theo giao diện nào?*
- **Tích hợp trực tiếp** trả lời: *Nếu ứng dụng không dùng MCP, mã Java sẽ gọi service/SDK nào?*

Trong Spring AI, `ChatClient` đứng ở phía điều phối tương tác với mô hình; `ToolCallback` là điểm thực thi công cụ; MCP Client có thể chuyển lời gọi ấy sang MCP Server; còn MCP Server tự quyết cách kết nối hệ thống nghiệp vụ. Chọn các lớp cần thiết dựa trên phạm vi tái sử dụng, yêu cầu phân quyền, transport và khả năng vận hành của hệ thống.

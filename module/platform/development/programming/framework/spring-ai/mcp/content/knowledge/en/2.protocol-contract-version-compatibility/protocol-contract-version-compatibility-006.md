# Phân trang danh mục và xử lý cursor khi liệt kê khả năng của server

Trong chương **Hợp đồng giao thức và tương thích phiên bản**, chúng ta tìm hiểu cách một **MCP Client** khám phá đầy đủ danh mục **tools, resources, resource templates và prompts** mà **MCP Server** công bố. Khi danh mục lớn, server có thể trả về nhiều trang. Client phải tiếp tục yêu cầu bằng **cursor** cho đến khi nhận hết các trang, nếu không ứng dụng AI có nguy cơ bỏ sót công cụ, tài nguyên hoặc mẫu prompt.

Đây là một phần quan trọng của **Spring AI MCP**: Spring AI triển khai Model Context Protocol để ứng dụng AI sử dụng công cụ, tài nguyên và prompt thông qua một hợp đồng chung; ứng dụng còn phải kết nối MCP Server/Client, tích hợp `ChatClient`, chọn transport, bảo vệ quyền truy cập và kiểm thử tình huống lỗi. **Phân trang danh mục** nằm ở bước *khám phá khả năng*, trước khi host quyết định đưa công cụ nào vào `ChatClient` hoặc đọc tài nguyên và prompt nào.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nêu lý do cần phân trang danh mục MCP và xác định đúng những phương thức liệt kê có hỗ trợ cursor.
2. Đọc cấu trúc `params.cursor` và `result.nextCursor` trong thông điệp JSON-RPC.
3. Cài đặt vòng lặp lấy hết trang mà không bỏ sót dữ liệu, lặp vô hạn hoặc ghép nhầm kết quả của các server.
4. Phân biệt trách nhiệm của MCP Server, MCP Client, MCP Java SDK và Spring AI trong việc duyệt trang.
5. Xử lý cursor hết hạn, danh mục thay đổi, mất kết nối, quyền truy cập và các khác biệt phiên bản.
6. Thiết kế kiểm thử tích hợp để bảo đảm toàn bộ danh mục được khám phá trước khi cung cấp công cụ cho mô hình.

## 2. Tại sao danh mục MCP cần phân trang?

Một MCP Server có thể công bố vài công cụ đơn giản hoặc hàng trăm công cụ của nhiều nghiệp vụ. Resource có thể đại diện cho tài liệu, chính sách, biểu mẫu, báo cáo; prompt có thể được tổ chức theo nhiều tình huống. Gửi toàn bộ metadata trong một phản hồi có thể làm tăng kích thước payload, tiêu tốn bộ nhớ, kéo dài thời gian khởi tạo và gây khó khăn cho client khi danh mục còn thay đổi.

**Phân trang** chia danh mục thành nhiều lần phản hồi. Sau khi trả một phần kết quả, server có thể cung cấp `nextCursor`; client dùng giá trị đó để yêu cầu trang tiếp theo. Giá trị cursor do server phát hành, client chỉ chuyển nguyên vẹn qua các lượt gọi.

Ví dụ một ứng dụng trợ lý bán hàng sử dụng MCP Server tên `commerce-mcp`:

- Trang công cụ đầu tiên chứa `lookup_order` và `check_inventory`.
- Trang thứ hai chứa `calculate_shipping` và `create_return_request`.
- Nếu ứng dụng chỉ đọc trang đầu, mô hình sẽ không nhìn thấy `calculate_shipping` dù server thực sự có công bố nó.

**Phân trang danh mục khác với phân trang dữ liệu nghiệp vụ.** `tools/list` liệt kê *định nghĩa công cụ*, còn `tools/call` có thể trả *dữ liệu nghiệp vụ* do công cụ truy vấn. Nếu công cụ `search_orders` cần phân trang kết quả đơn hàng, đó là hợp đồng riêng của công cụ này, không phải `nextCursor` của `tools/list`.

### Bốn phương thức cần quan tâm

| Phương thức MCP | Dữ liệu được liệt kê | Trường mảng trong `result` | Cursor dùng để làm gì? |
|---|---|---|---|
| `tools/list` | Định nghĩa các công cụ server cung cấp | `tools` | Lấy thêm công cụ |
| `resources/list` | Tài nguyên cụ thể có URI | `resources` | Lấy thêm tài nguyên |
| `resources/templates/list` | Mẫu URI dành cho tài nguyên có tham số | `resourceTemplates` | Lấy thêm resource templates |
| `prompts/list` | Định nghĩa mẫu prompt và đối số | `prompts` | Lấy thêm prompt |

Các phương thức này thuộc **danh mục do server công bố**. Không đánh đồng với `roots/list`: roots là khả năng do **client** có thể cung cấp cho server, nên hướng giao tiếp và mục đích khác. Cũng không được dùng cursor của `tools/list` để gọi `resources/list`.

## 3. Hợp đồng phân trang trong JSON-RPC

MCP sử dụng **JSON-RPC 2.0** làm cấu trúc lời gọi. Với các phương thức liệt kê có hỗ trợ phân trang, trường `cursor` trong `params` được dùng để tiếp tục, và `nextCursor` trong `result` chỉ tới trang kế tiếp nếu còn dữ liệu.

### 3.1. Lần gọi đầu tiên: chưa có cursor

Client có thể gửi yêu cầu `tools/list` mà không kèm cursor:

```json
{
  "jsonrpc": "2.0",
  "id": 101,
  "method": "tools/list",
  "params": {}
}
```

Server có thể trả trang đầu:

```json
{
  "jsonrpc": "2.0",
  "id": 101,
  "result": {
    "tools": [
      {
        "name": "lookup_order",
        "description": "Tra cứu thông tin đơn hàng theo mã",
        "inputSchema": {
          "type": "object",
          "properties": { "orderId": { "type": "string" } },
          "required": ["orderId"]
        }
      },
      {
        "name": "check_inventory",
        "description": "Kiểm tra tồn kho theo mã sản phẩm",
        "inputSchema": {
          "type": "object",
          "properties": { "sku": { "type": "string" } },
          "required": ["sku"]
        }
      }
    ],
    "nextCursor": "cursor-tools-b7f2"
  }
}
```

Mảng `tools` trong phản hồi **chưa phải toàn bộ danh mục**. Chính sự hiện diện của `nextCursor` báo cho client rằng vẫn còn trang khác; không dùng số phần tử trong mảng để suy đoán đã hết hay chưa.

### 3.2. Yêu cầu trang tiếp theo

Client dùng **đúng chuỗi** nhận ở `nextCursor`:

```json
{
  "jsonrpc": "2.0",
  "id": 102,
  "method": "tools/list",
  "params": {
    "cursor": "cursor-tools-b7f2"
  }
}
```

Server trả các công cụ tiếp theo:

```json
{
  "jsonrpc": "2.0",
  "id": 102,
  "result": {
    "tools": [
      {
        "name": "calculate_shipping",
        "description": "Tính phí vận chuyển dự kiến",
        "inputSchema": {
          "type": "object",
          "properties": { "postalCode": { "type": "string" } },
          "required": ["postalCode"]
        }
      },
      {
        "name": "create_return_request",
        "description": "Tạo yêu cầu đổi trả sau khi đã xác thực và xác nhận",
        "inputSchema": {
          "type": "object",
          "properties": { "orderId": { "type": "string" } },
          "required": ["orderId"]
        }
      }
    ]
  }
}
```

Phản hồi không còn `nextCursor`, vì vậy client biết đã đến **cuối danh mục tại thời điểm truy vấn**. Tổng cộng client tìm được bốn công cụ, mặc dù mỗi trang chỉ có hai.

> **Quy tắc cốt lõi:** Khi `nextCursor` có mặt, tiếp tục yêu cầu với `params.cursor` tương ứng. Khi `nextCursor` vắng mặt, hoàn tất lượt liệt kê. Không tự chế cursor, không suy đoán trang cuối từ số lượng phần tử và không yêu cầu thêm trang chỉ bằng cách tăng một số thứ tự.

### 3.3. Trường hợp server không phân trang

Một server nhỏ có thể trả toàn bộ danh mục ngay ở lần đầu:

```json
{
  "jsonrpc": "2.0",
  "id": 103,
  "result": {
    "prompts": [
      {
        "name": "reply_customer",
        "description": "Soạn trả lời cho khách hàng"
      }
    ]
  }
}
```

Phản hồi **không có `nextCursor`** và vẫn hoàn toàn phù hợp với client có hỗ trợ phân trang. Client cần hoạt động tốt ở cả hai trường hợp: danh mục trả một trang hoặc nhiều trang.

### 3.4. Không có `limit`, `offset` và `total` chuẩn trong lời gọi liệt kê cơ bản

Trong hợp đồng phân trang danh mục MCP, client dùng **cursor do server cấp**; không có yêu cầu bắt buộc rằng client phải truyền `page`, `offset`, `pageSize` hoặc nhận `totalCount`. Do đó:

- **Server** có thể tự chọn số phần tử trong mỗi trang theo giới hạn của nó.
- **Client** không nên gửi `pageSize` rồi giả định mọi server đều hiểu, trừ khi một phần mở rộng được hai bên thỏa thuận rõ ràng.
- **Giao diện người dùng** không nên giả định biết tổng số trang khi server chưa cung cấp cơ chế riêng để tính tổng.
- **Ứng dụng** không thể suy ra “đã hết” chỉ vì trang cuối có ít phần tử hơn trang trước.

Một trang rỗng vẫn cần được xử lý theo `nextCursor` của nó. Nếu server trả `tools: []` **và còn `nextCursor`**, client có thể vẫn phải tiếp tục, đồng thời áp dụng giới hạn phòng tránh vòng lặp bất thường.

## 4. Cursor là token mờ (opaque token)

Cursor là dữ liệu **server phát hành để tiếp tục một lượt liệt kê**. Client không cần và không nên biết cấu trúc bên trong. Chuỗi `cursor-tools-b7f2` trong ví dụ chỉ nhằm minh họa; trong thực tế token có thể là giá trị ngẫu nhiên, tham chiếu phiên hoặc dữ liệu đã ký.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    C->>S: tools/list (không cursor)
    S-->>C: tools A, B + nextCursor c1
    C->>S: tools/list (cursor c1)
    S-->>C: tools C, D + nextCursor c2
    C->>S: tools/list (cursor c2)
    S-->>C: tools E, F (không nextCursor)
    Note over C: Danh mục hoàn chỉnh: A, B, C, D, E, F
```

### Client không được làm gì với cursor?

1. Không giải mã, phân tích hoặc thay đổi ký tự trong cursor để tính trang tiếp theo.
2. Không trộn cursor giữa `tools/list`, `resources/list`, `resources/templates/list` và `prompts/list`.
3. Không tái sử dụng cursor của MCP Server A cho MCP Server B, kể cả hai server có công cụ trùng tên.
4. Không dùng cursor cũ sau khi đã thay đổi định danh truy cập, tenant, bộ lọc riêng của server hoặc ngữ cảnh kết nối, trừ khi server nêu rõ cho phép.
5. Không mặc định cursor tồn tại vĩnh viễn, ổn định giữa các phiên hoặc có thể dùng để phân trang ngược.

**Cursor có thể là dữ liệu nhạy cảm về phiên.** Nếu token mang thông tin trạng thái hoặc truy cập, không nên in nguyên văn vào log công khai, URL chia sẻ hoặc thông điệp gửi mô hình. Bảo vệ cursor như một giá trị giao thức, dù không đồng nghĩa nó là thông tin xác thực.

### Server lưu trạng thái theo cách nào?

Đây là **lựa chọn triển khai của server**, không phải cấu trúc cursor được MCP bắt buộc:

| Cách triển khai | Ý tưởng | Điểm cần kiểm soát |
|---|---|---|
| Cursor có trạng thái | Server lưu snapshot/vị trí, cursor là khóa tra cứu | TTL, giới hạn bộ nhớ, dọn phiên hết hạn |
| Cursor tự chứa, có kiểm tra toàn vẹn | Token mang thông tin trang, phiên bản dữ liệu hoặc khóa vị trí | Ký token, kiểm tra hạn dùng, ngữ cảnh quyền truy cập |
| Keyset trên dữ liệu có thứ tự | Cursor liên hệ đến khóa của phần tử cuối và thứ tự ổn định | Khóa sắp xếp duy nhất, xử lý thay đổi dữ liệu giữa các trang |

Chẳng hạn server duyệt tool theo `(name, id)` hoặc định danh nội bộ có thứ tự ổn định, rồi phát cursor tới vị trí cuối trang. Client chỉ nhìn thấy chuỗi cursor, **không dựa vào thứ tự hoặc định dạng nội bộ đó để tính trang kế tiếp**.

## 5. Duyệt cursor đúng cách trên MCP Client

### 5.1. Thuật toán tham chiếu

Client nên thực hiện vòng lặp tuần tự đối với **mỗi danh mục**:

```text
cursor = chưa có
seenCursors = tập rỗng
items = danh sách rỗng

lặp:
    response = gọi phương thức list(cursor nếu có)
    kiểm tra phản hồi JSON-RPC và cấu trúc result
    thêm các item hợp lệ vào items

    nếu result không có nextCursor:
        trả về toàn bộ items

    nếu nextCursor đã xuất hiện trước đó:
        báo lỗi vòng lặp cursor

    lưu nextCursor vào seenCursors
    cursor = nextCursor

    nếu vượt giới hạn trang, số item hoặc thời gian:
        báo lỗi danh mục chưa hoàn tất
```

```mermaid
flowchart TD
    A[Bắt đầu, cursor vắng mặt] --> B[Gửi yêu cầu list]
    B --> C{Phản hồi hợp lệ?}
    C -- Không --> X[Báo lỗi hoặc retry có giới hạn]
    C -- Có --> D[Thu thập phần tử, kiểm tra trùng]
    D --> E{Có nextCursor?}
    E -- Không --> F[Hoàn tất danh mục]
    E -- Có --> G{Cursor lặp hoặc vượt giới hạn?}
    G -- Có --> H[Báo lỗi, không coi là đã đủ]
    G -- Không --> I[Lưu cursor và gọi trang tiếp]
    I --> B
```

**Điều kiện kết thúc chính xác là `nextCursor` không xuất hiện**, không phải `items.length == 0`. Nếu gặp lỗi giữa chừng, cần đánh dấu danh mục **chưa hoàn chỉnh**, tránh đưa một tập công cụ bị thiếu cho mô hình mà vẫn khẳng định đã khám phá hết server.

### 5.2. Mẫu Java thu thập nhiều trang có kiểm soát

Đoạn mã sau là một thành phần Java thuần dùng được trong ứng dụng Spring AI. Nó cố ý tách **cách gọi SDK** khỏi **cách duyệt cursor**, vì chữ ký phương thức Java SDK có thể khác giữa các phiên bản. Adapter của ứng dụng chỉ cần chuyển phản hồi `tools/list` (hoặc danh mục tương tự) thành `Page<T>`:

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class McpCatalogPager {

    private McpCatalogPager() { }

    public record Page<T>(List<T> items, String nextCursor) { }

    @FunctionalInterface
    public interface PageLoader<T> {
        // cursor == null nghĩa là gọi lần đầu, không gửi params.cursor.
        Page<T> load(String cursor);
    }

    public static <T> List<T> collectAll(
            PageLoader<T> loader, int maxPages, int maxItems) {

        Objects.requireNonNull(loader, "loader");
        if (maxPages <= 0 || maxItems <= 0) {
            throw new IllegalArgumentException("Limits must be positive");
        }

        List<T> collected = new ArrayList<>();
        Set<String> usedCursors = new HashSet<>();
        String cursor = null;

        for (int pageNumber = 0; pageNumber < maxPages; pageNumber++) {
            Page<T> page = Objects.requireNonNull(
                loader.load(cursor), "page result"
            );
            List<T> entries = Objects.requireNonNull(
                page.items(), "page items"
            );

            if (entries.size() > maxItems - collected.size()) {
                throw new IllegalStateException(
                    "Catalog exceeds the configured item limit"
                );
            }
            collected.addAll(entries);

            String next = page.nextCursor();
            if (next == null) {
                return List.copyOf(collected);
            }
            if (!usedCursors.add(next)) {
                throw new IllegalStateException("Repeated MCP cursor");
            }
            cursor = next;
        }

        throw new IllegalStateException("MCP catalog page limit exceeded");
    }
}
```

Để dùng mã này, một **adapter gắn với phiên bản MCP Java SDK cụ thể** phải gọi phương thức list tương ứng, truyền `cursor` nếu có, rồi ánh xạ mảng kết quả và `nextCursor` sang `McpCatalogPager.Page<T>`. Adapter cũng cần chuyển lỗi JSON-RPC, lỗi xác thực và timeout thành ngoại lệ có thể xử lý được. Đoạn `collectAll` chưa tự thêm retry, timeout, kiểm tra trùng định danh hoặc xử lý cache; đó là các chính sách bổ sung ở lớp gọi.

Ví dụ cách kết nối ý tưởng với danh mục công cụ:

```java
// Đây là ví dụ cách sử dụng một adapter của ứng dụng, không phải API SDK.
// toolsPageLoader phải được hiện thực qua MCP Java SDK đang sử dụng.
McpCatalogPager.PageLoader<ToolInfo> toolsPageLoader = /* adapter */ null;

List<ToolInfo> allTools = McpCatalogPager.collectAll(
    toolsPageLoader,
    100,     // tối đa 100 trang trong một lần khám phá
    10_000   // tối đa 10.000 định nghĩa tool
);
```

`ToolInfo` và `toolsPageLoader` ở ví dụ cuối là **kiểu/biến do ứng dụng tự định nghĩa** nhằm minh họa điểm tích hợp; không sao chép đoạn này như chương trình độc lập. Khi thiết kế thực tế, nên cung cấp adapter thực, dùng kiểu schema của SDK đang cài và đóng gói quá trình duyệt trang trong một service có timeout cụ thể.

### 5.3. Danh mục trùng và sắp xếp

Phân trang có thể làm xuất hiện hai định nghĩa trùng khi dữ liệu thay đổi giữa các lần gọi hoặc do lỗi phía server. Client nên có chính sách rõ ràng:

- Trong **một MCP Server**, `tool.name` hoặc `prompt.name` là khóa định danh thích hợp để phát hiện trùng trong cùng danh mục. Với resources, cân nhắc `uri`; với resource templates, cân nhắc `uriTemplate`.
- Khi hợp nhất **nhiều MCP Server**, dùng cặp `(serverId, itemId)` hoặc namespace tương đương. Hai server khác nhau có thể cùng công bố `lookup_order` nhưng mang quyền hạn và ý nghĩa khác nhau.
- Khi hai trang có cùng định danh nhưng nội dung khác, không nên im lặng lấy bản sau và coi danh mục nhất quán. Ghi nhận xung đột, thử khám phá lại hoặc báo lỗi theo chính sách hệ thống.
- Không giả định thứ tự trả về theo tên, mức ưu tiên hay thời điểm cập nhật nếu server không cam kết; client có thể sắp xếp riêng cho giao diện **sau khi** đã thu thập đủ.

Việc loại bỏ trùng cần thực hiện **sau** bước đảm bảo tính đầy đủ và tính hợp lệ; không thể dùng thao tác khử trùng để che lỗi cursor lặp.

## 6. Phân trang resources, resource templates và prompts

Cùng một quy tắc cursor được áp dụng cho các danh mục khác nhau, nhưng **trường mảng kết quả khác nhau**.

### 6.1. Resources

Yêu cầu trang tiếp theo:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "method": "resources/list",
  "params": { "cursor": "cursor-resources-a4" }
}
```

Phản hồi minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "result": {
    "resources": [
      {
        "uri": "policy://returns/v1",
        "name": "Chính sách đổi trả",
        "mimeType": "text/markdown"
      },
      {
        "uri": "policy://shipping/v1",
        "name": "Chính sách giao hàng",
        "mimeType": "text/markdown"
      }
    ],
    "nextCursor": "cursor-resources-b9"
  }
}
```

Sau khi danh mục hoàn chỉnh, client có thể **chọn một URI** để gọi `resources/read`. Liệt kê resource chỉ lấy metadata; không đồng nghĩa đã đọc nội dung mỗi resource hoặc tự đưa chúng vào context của LLM.

### 6.2. Resource templates

Tài nguyên có URI động có thể được giới thiệu qua `resources/templates/list`:

```json
{
  "jsonrpc": "2.0",
  "id": 202,
  "method": "resources/templates/list",
  "params": {}
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 202,
  "result": {
    "resourceTemplates": [
      {
        "uriTemplate": "policy://products/{category}",
        "name": "Chính sách theo nhóm hàng",
        "mimeType": "text/markdown"
      }
    ]
  }
}
```

Trường hợp này không có `nextCursor`, nghĩa là danh mục template đã kết thúc. Nếu server có thêm template và trả `nextCursor`, client xử lý theo cùng vòng lặp. **Resource template khác với resource cụ thể**; chỉ duyệt `resources/list` có thể khiến host bỏ lỡ tài nguyên được khai báo qua template.

### 6.3. Prompts

Prompt được liệt kê qua `prompts/list`:

```json
{
  "jsonrpc": "2.0",
  "id": 203,
  "method": "prompts/list",
  "params": {}
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 203,
  "result": {
    "prompts": [
      {
        "name": "reply_customer",
        "description": "Soạn phản hồi cho khách hàng",
        "arguments": [
          { "name": "topic", "required": true }
        ]
      }
    ],
    "nextCursor": "cursor-prompts-n2"
  }
}
```

Client phải tiếp tục `prompts/list` với cursor trên để xem còn mẫu nào khác. Sau đó, khi ứng dụng/người dùng chọn một mẫu, host mới gọi `prompts/get` với đối số thích hợp. **`prompts/list` không tự thực thi prompt** và cũng không có nghĩa prompt đã được gửi cho mô hình.

## 7. Vai trò của Spring AI và MCP Java SDK

Trong hệ sinh thái Spring AI, thường có ba lớp trách nhiệm:

```mermaid
flowchart LR
    H[Spring AI Host / ChatClient] --> A[Spring AI MCP Client integration]
    A --> J[MCP Java SDK client]
    J <-->|JSON-RPC qua transport| S[MCP Server]
    A --> T[Tool callbacks được đăng ký]
    H --> R[Luồng chọn và đọc resources]
    H --> P[Luồng chọn và lấy prompts]
```

**MCP Server** quyết định danh mục, thứ tự thực tế, kích thước mỗi trang, cách phát và xác thực cursor. **MCP Java SDK** thực hiện lời gọi giao thức theo API của phiên bản đang dùng. **Spring AI MCP integration** kết nối SDK vào cấu hình Spring Boot và có thể xuất tool callback cho `ChatClient`. Cuối cùng, **host** chịu trách nhiệm chọn những công cụ/tài nguyên/prompt được phép tham gia tương tác với mô hình.

### 7.1. Không đồng nhất một lời gọi SDK với việc đã duyệt hết danh mục

Ở nhiều phiên bản MCP Java SDK, người lập trình có thể bắt đầu bằng các thao tác như `listTools()`, `listResources()` hoặc `listPrompts()`. Tuy nhiên, **không nên mặc định** một lời gọi luôn tự duyệt toàn bộ các trang. Cần xác minh:

1. API phiên bản đang sử dụng **trả `nextCursor`** cho caller hay đã tự phân trang bên trong.
2. Có phương thức/đối tượng request nào để **truyền cursor** vào lần gọi tiếp theo.
3. Các lớp tích hợp tự động của Spring AI khi tạo `ToolCallbackProvider` có **thu thập đủ mọi trang** hay không.
4. Đường đi dành cho resources và prompts có xử lý phân trang tương tự tools không.
5. Khi SDK, starter hoặc server đổi phiên bản, hành vi nào thay đổi cần được kiểm thử lại.

Nếu SDK chỉ đưa ra một trang mà ứng dụng tưởng đó là toàn bộ catalog, `ChatClient` có thể thiếu tool mà không báo lỗi rõ ràng. Cách xác minh trực tiếp nhất là dùng **MCP Server giả lập có tối thiểu hai trang**, sau đó so sánh số lượng và tên công cụ được đăng ký trong Spring AI.

### 7.2. Tích hợp ChatClient sau khi khám phá

Một ứng dụng có thể dùng `ToolCallbackProvider` do Spring AI MCP client cung cấp để đưa công cụ vào `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AssistantConfiguration {

    @Bean
    ChatClient customerAssistant(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbacks) {
        return builder
            .defaultSystem("Chỉ gọi công cụ đã được ứng dụng cho phép.")
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
    }
}
```

Ví dụ trên giả định ứng dụng đã cấu hình MCP client và chọn được đúng bean `mcpToolCallbacks`. Nó minh họa **vị trí sử dụng danh mục tool trong Spring AI**, không chứng minh provider đã tự phân trang. Nếu có nhiều provider, phải xác định provider nào cần dùng; nếu catalog thay đổi, ứng dụng cần cơ chế cập nhật tool callback cho các phiên mới phù hợp với vòng đời của `ChatClient`.

Lời gọi `defaultToolCallbacks(...)` cũng **không tự tải resources hoặc prompts**. Host vẫn phải gọi các API đọc/lấy nội dung tương ứng và quyết định cách đưa nội dung đã kiểm tra vào hội thoại.

### 7.3. Transport không làm thay đổi quy tắc cursor

| Transport | Ứng dụng thường gặp | Ảnh hưởng đến cursor |
|---|---|---|
| `stdio` | Host khởi chạy MCP Server như tiến trình cục bộ | Cursor vẫn truyền trong `params` của JSON-RPC; tiến trình thoát có thể làm mất trạng thái phiên |
| Streamable HTTP | MCP Server phục vụ nhiều client qua mạng | Cursor vẫn là giá trị giao thức; cần xét phiên, xác thực, cân bằng tải và vòng đời kết nối |
| HTTP+SSE kiểu cũ | Tích hợp tương thích ngược khi hai đầu còn hỗ trợ | Ngữ nghĩa danh mục phụ thuộc phiên bản MCP/SDK; cần kiểm thử khả năng phân trang thực tế |

Với server có trạng thái chạy sau nhiều instance, hệ thống phải bảo đảm token của trang kế tiếp được xử lý đúng, ví dụ bằng kho phiên dùng chung hoặc cursor tự chứa đã kiểm tra toàn vẹn. Với server qua stdio, khi tiến trình khởi động lại, cursor cũ có thể không còn hiệu lực; host nên có cách khám phá lại từ đầu.

## 8. Tương thích phiên bản: ba thứ phải kiểm tra riêng

**Phiên bản giao thức MCP**, **phiên bản MCP Java SDK** và **phiên bản Spring AI/starter** là ba yếu tố liên quan nhưng khác nhau:

| Thành phần | Ảnh hưởng trực tiếp | Câu hỏi cần xác minh |
|---|---|---|
| MCP protocol version | Phương thức, schema, capability và hành vi giao thức mà hai đầu thống nhất | Hai bên đã thương lượng một phiên bản cùng hỗ trợ chưa? |
| MCP Java SDK version | Các class, phương thức client/server, chuyển đổi thông điệp và xử lý phân trang | Có thể đọc `nextCursor` và gửi `params.cursor` không? |
| Spring AI/starter version | Autoconfiguration, bean, tool callback integration, cấu hình transport | Có gom đủ catalog và chuyển tool vào `ChatClient` như mong đợi không? |

Trước khi liệt kê, hai bên khởi tạo kết nối qua `initialize`, trao đổi `protocolVersion` và thông tin về khả năng. Ví dụ thông điệp khởi tạo **minh họa** (giá trị phiên bản phải thay theo phiên bản thực tế được hỗ trợ):

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": { "name": "commerce-client", "version": "1.0.0" }
  }
}
```

Ví dụ phản hồi server:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": { "listChanged": true },
      "resources": { "listChanged": true },
      "prompts": { "listChanged": true }
    },
    "serverInfo": { "name": "commerce-mcp", "version": "1.2.0" }
  }
}
```

Client tiếp tục bước hoàn tất khởi tạo theo giao thức khi hai bên chấp nhận phiên bản. **Không được mặc định** một SDK mới sẽ hoạt động với mọi server cũ hoặc một server có `tools` capability sẽ tự xử lý cursor theo cùng cách trong mọi phiên bản.

**Hành vi tương thích cần thử cụ thể:**

1. Server trả toàn bộ danh mục trong một trang và **không có `nextCursor`** → client phải kết thúc bình thường.
2. Server trả `nextCursor` → client phải có cách yêu cầu trang tiếp theo; nếu SDK không hỗ trợ, báo giới hạn tương thích thay vì âm thầm dùng danh mục thiếu.
3. Server công bố `tools` nhưng không công bố `resources`/`prompts` → không gọi bừa các phương thức chưa hỗ trợ.
4. Client và server không thống nhất được `protocolVersion` → xử lý lỗi khởi tạo theo giao thức, không tiếp tục gọi list bằng giả định cũ.
5. Server gửi trường mở rộng hoặc khác biệt schema → dùng chính sách parse và khả năng tương thích của phiên bản đang dùng, không âm thầm bỏ qua trường quan trọng như `nextCursor`.

### Quản lý phiên bản trong dự án Spring AI

Đối với Maven hoặc Gradle, sử dụng bộ dependency được quản lý và tương thích theo phiên bản Spring AI đã chọn; tránh ghép tùy tiện SDK và starter lệch thế hệ. Trong quá trình nâng cấp, lưu lại các thông tin: phiên bản Spring AI, SDK, server, phiên bản MCP thương lượng được và kết quả kiểm thử catalog hai trang. Đây là dữ liệu hữu ích hơn việc chỉ kiểm tra “kết nối thành công”.

Không có một bảng tương thích duy nhất áp dụng cho mọi bản Spring AI và mọi MCP Server; việc chọn phiên bản phải dựa trên tài liệu phát hành và kiểm thử đúng tổ hợp đang chạy.

## 9. Danh mục biến động, hết hạn cursor và cache

Trong lúc client đang duyệt trang, server có thể thêm/xóa tool, thay đổi quyền truy cập hoặc triển khai phiên bản mới. Vì vậy, cursor hợp lệ ở trang đầu **không tự bảo đảm** kết quả nhất quán mãi mãi.

### 9.1. Hai chiến lược nhất quán phía server

- **Snapshot ổn định:** server gắn cursor với ảnh chụp danh mục trong một khoảng thời gian. Mọi trang của lượt liệt kê dùng cùng một snapshot, giảm nguy cơ bỏ sót hoặc lặp do thay đổi dữ liệu. Cần quản lý TTL và tài nguyên cho snapshot.
- **Danh mục đang hoạt động:** server phân trang trên tập dữ liệu thay đổi liên tục. Có thể tiết kiệm trạng thái, nhưng client phải chuẩn bị xử lý trùng/mất phần tử khi thứ tự hoặc dữ liệu thay đổi.

MCP không cho phép client tự suy ra chắc chắn server dùng chiến lược nào chỉ từ tên cursor. Nếu tính nhất quán quan trọng, server nên có chính sách rõ ràng và kiểm thử cho việc thay đổi danh mục giữa các trang.

### 9.2. Khi cursor hết hạn hoặc không hợp lệ

Giả sử sau khi có trang 1, `tools/list` trang 2 trả lỗi vì cursor hết hạn:

1. **Không** tự chế cursor mới bằng cách tăng số trang hoặc chỉnh chuỗi.
2. Đánh dấu lượt liệt kê đang dở là **chưa hoàn chỉnh**.
3. Nếu có thể, bắt đầu **lại từ trang đầu** và bỏ tập kết quả dở của lần cũ; giới hạn số lần làm mới để tránh retry vô hạn.
4. Nếu lỗi đến từ thiếu quyền hoặc phiên xác thực không hợp lệ, xử lý xác thực trước khi làm mới danh mục.
5. Nếu vẫn thất bại, trả lỗi có ý nghĩa cho host và tránh khai báo rằng toàn bộ catalog đã sẵn sàng.

Lỗi không kết nối được hoặc timeout ở một phương thức list **chỉ đọc** thường cho phép thử lại cùng request có giới hạn. Tuy nhiên, nếu catalog thay đổi giữa lần thử, kết quả có thể không trùng tuyệt đối; khi phát hiện mâu thuẫn, cách an toàn hơn là khởi động lượt khám phá mới.

### 9.3. Khi server thông báo danh mục thay đổi

Một số server công bố `listChanged` và có thể phát các notification tương ứng:

```text
notifications/tools/list_changed
notifications/resources/list_changed
notifications/prompts/list_changed
```

Notification là tín hiệu để client **làm mới danh mục liên quan** nếu server và SDK thực sự hỗ trợ; nó không mang mặc nhiên toàn bộ định nghĩa công cụ mới. Đối với resource templates, client cũng phải xem xét cập nhật danh mục `resources/templates/list` khi nội dung thuộc nhóm resources thay đổi.

Một chiến lược cache khả thi:

- Khóa cache theo **server/endpoint + danh mục + ngữ cảnh phiên và quyền + phiên bản hoặc thế hệ cấu hình phù hợp**.
- Chỉ đánh dấu cache **hoàn chỉnh** sau khi đã đến phản hồi không có `nextCursor`.
- Vô hiệu hóa cache khi nhận thông báo thay đổi, thay đổi quyền hoặc kết nối tới phiên server mới.
- Dùng TTL/lần làm mới theo chính sách ứng dụng nếu không có notification đáng tin cậy.
- Nếu danh mục thay đổi ngay trong lúc duyệt, có thể hủy lượt cũ và chạy lại; đặt giới hạn để tránh vòng lặp thay đổi liên tục.

Không dùng cursor như khóa cache độc lập giữa các phiên. Cache giúp giảm chi phí khám phá nhưng không thay cho kiểm tra quyền khi **thực thi tool** hoặc **đọc resource**.

## 10. An toàn và kiểm soát quyền truy cập khi liệt kê

Danh mục MCP là metadata, nhưng có thể tiết lộ tên công cụ nhạy cảm, URI nội bộ hoặc chức năng mà người dùng không được phép gọi. Vì vậy phân trang cần giữ nguyên ranh giới tin cậy từ đầu đến cuối:

| Điểm kiểm soát | Yêu cầu thực tế |
|---|---|
| `initialize` và kết nối | Xác định server, transport, thông tin xác thực và phiên giao thức hợp lệ |
| `tools/list`, `resources/list`, `prompts/list` | Nếu danh mục tùy quyền, chỉ công bố item mà principal/tenant được phép khám phá |
| `params.cursor` | Ràng buộc cursor với phạm vi danh mục và ngữ cảnh quyền, kiểm tra tính hợp lệ/hết hạn; không chấp nhận cursor từ người khác |
| Tổng hợp catalog | Gắn item với server nguồn; lọc và đối chiếu quyền của host trước khi đưa công cụ cho LLM |
| `tools/call`, `resources/read`, `prompts/get` | Tiếp tục kiểm tra quyền tại thời điểm thao tác; biết tên item không đồng nghĩa được phép sử dụng |
| Logging và giám sát | Ghi server, phương thức, số trang, độ trễ, số phần tử và mã lỗi; tránh lộ nguyên văn cursor hoặc thông tin nhạy cảm |

**Mô tả tool và prompt cũng là dữ liệu từ server.** Nếu server không đáng tin cậy mô tả công cụ có thể chứa chỉ dẫn gây nhiễu, còn resource có thể chứa prompt injection. Host phải chọn nguồn đáng tin, giới hạn dữ liệu đưa vào mô hình và không biến mô tả nhận được thành chỉ dẫn hệ thống vượt quyền.

Ngoài giới hạn số trang và số item, cần đặt timeout tổng, giới hạn kích thước phản hồi, giới hạn bộ nhớ, giới hạn số server được truy vấn song song. Một server lỗi hoặc cố ý gửi `nextCursor` không kết thúc có thể khiến ứng dụng treo khi khởi động nếu client không có điểm dừng.

## 11. Những lỗi khó thấy và cách xử lý

| Tình huống | Triệu chứng | Cách xử lý phù hợp |
|---|---|---|
| Chỉ lấy trang đầu | Một số tool không có trong `ChatClient` | Duyệt đến khi vắng `nextCursor`; kiểm tra bằng catalog nhiều trang |
| Dùng `items.size()` làm điều kiện dừng | Dừng sớm khi trang ít item/rỗng | Dựa trên sự hiện diện của `nextCursor` |
| Cursor lặp (`c1 → c2 → c1`) | Vòng lặp vô hạn | Ghi nhận cursor đã dùng, giới hạn trang và báo catalog chưa hoàn chỉnh |
| Cursor thuộc server hoặc danh mục khác | Lỗi cursor hoặc kết quả không liên quan | Gắn cursor với đúng server, phương thức, phiên và quyền |
| Cursor hết hạn giữa hai trang | `tools/list`/`resources/list` trả lỗi | Bỏ kết quả dở, làm mới từ đầu có giới hạn |
| Server thay đổi danh mục khi đang duyệt | Item trùng hoặc biến mất giữa các trang | Snapshot phía server, phát hiện trùng, xử lý notification và refresh |
| Hai server cùng có `lookup_order` | Tool bị ghi đè hoặc gọi nhầm | Định danh bằng namespace nguồn; quyết định xung đột có chủ đích |
| API SDK không expose cursor | Danh mục bị cắt cụt dù không có exception | Nâng cấp tương thích hoặc dùng adapter có khả năng gọi list với cursor |
| Server báo listChanged liên tục | Cache làm mới không dừng | Debounce/throttle hoặc giới hạn lượt refresh; giữ trạng thái chưa hoàn chỉnh khi cần |
| Response quá lớn/cố ý kéo dài | Tốn RAM, timeout, treo luồng | Max pages, max items, timeout, giới hạn bytes và kiểm soát truy cập |
| Mất xác thực giữa các trang | Danh mục nửa cũ nửa mới | Làm mới xác thực rồi chạy lại lượt khám phá mới |

Trong giao diện, nếu kết quả chỉ mới được tải một phần, hãy thể hiện trạng thái **đang tải hoặc chưa đầy đủ**. Với ứng dụng AI, công cụ thiếu do phân trang còn nguy hiểm hơn lỗi hiển thị vì mô hình có thể trả lời sai rằng *“không có công cụ phù hợp”* dù server có công bố.

## 12. Kế hoạch kiểm thử hợp đồng và tích hợp

### 12.1. Ma trận kiểm thử tối thiểu

| Mã | Dữ liệu mô phỏng | Kết quả mong đợi |
|---|---|---|
| P01 | Trang đầu có toàn bộ item, không `nextCursor` | Gọi list đúng một lần, danh mục hoàn chỉnh |
| P02 | Hai trang `tools/list`, trang đầu có `nextCursor` | Lấy đủ tất cả tool, không mất tool trang 2 |
| P03 | Ba trang `resources/list`, một trang rỗng vẫn có `nextCursor` | Tiếp tục đúng cursor, không dừng sớm |
| P04 | Hai trang `resources/templates/list` | Thu đủ templates, không nhầm với `resources` |
| P05 | Hai trang `prompts/list` | Thu đủ prompt, biết đối số qua metadata |
| P06 | Server trả lại cùng `nextCursor` | Dừng với lỗi phát hiện lặp, không lặp vô hạn |
| P07 | Cursor hết hạn ở trang 2 | Không phát catalog dở như hoàn chỉnh; refresh có giới hạn |
| P08 | Server đổi danh mục khi client đang duyệt | Phát hiện xung đột hoặc làm mới theo chính sách |
| P09 | Hai server có tên tool giống nhau | Vẫn phân biệt nguồn và quyền của từng tool |
| P10 | Thiếu capability `prompts` | Không cố gọi `prompts/list` vô điều kiện |
| P11 | Phiên bản giao thức/SDK không tương thích | Báo lỗi rõ, không âm thầm bỏ các trang |
| P12 | Phản hồi rất nhiều trang hoặc cursor không kết thúc | Chạm giới hạn và thất bại có kiểm soát |

### 12.2. Kiểm thử thực tế cho Spring AI `ChatClient`

1. Dựng MCP Server giả lập công bố bốn tool chia thành hai trang; server ghi nhận các request list nhận được nhưng **không log nguyên token cursor** trong môi trường thực.
2. Khởi tạo Spring AI MCP Client bằng transport dự kiến (stdio hoặc Streamable HTTP) và xác nhận client đã thương lượng phiên bản giao thức.
3. Quan sát request đầu tiên không có `cursor`, request thứ hai mang đúng `nextCursor` của phản hồi trước và quá trình kết thúc khi không có cursor nữa.
4. Kiểm tra danh sách `ToolCallback` được truyền vào `ChatClient` có đủ bốn tên công cụ; dùng thử tình huống cần công cụ chỉ xuất hiện ở trang 2.
5. Lặp lại tương tự cho resources và prompts ở lớp MCP Client; xác nhận host chỉ đọc resource hoặc lấy prompt khi thực sự cần.
6. Chạy lại với server trả cursor sai, hết hạn, timeout và danh mục thay đổi; xác nhận hệ thống báo thiếu danh mục, giới hạn retry và không tự gán quyền cho công cụ mới.

Trong kiểm thử này, **đếm lời gọi giao thức và so sánh tập item cuối** là bằng chứng mạnh hơn việc chỉ kiểm tra phản hồi HTTP 200 hoặc thấy kết nối MCP thành công. Một phiên có kết nối tốt vẫn có thể trả catalog bị thiếu do client dừng ở trang đầu.

## 13. Bài thực hành: hoàn thành khám phá công cụ nhiều trang

**Bối cảnh:** ứng dụng chăm sóc khách hàng dùng Spring AI MCP Client kết nối tới `commerce-mcp` và dùng `ChatClient` để trả lời. Server có bốn tool: `lookup_order`, `check_inventory`, `calculate_shipping`, `create_return_request`, chia đều thành hai trang. Server đồng thời công bố chính sách đổi trả qua resources và mẫu trả lời qua prompts.

**Nhiệm vụ:**

1. Thiết lập MCP Server (hoặc mock server) trả `tools/list` trang đầu có hai tool và `nextCursor`; trang sau có hai tool còn lại, không có `nextCursor`.
2. Thêm resource `policy://returns/v1` qua `resources/list` và prompt `reply_customer` qua `prompts/list`; thử thêm trang thứ hai cho mỗi loại.
3. Viết adapter hoặc cấu hình SDK tương thích để thu thập đủ các trang. Với `McpCatalogPager` ở mục 5, ánh xạ đúng mảng trả về, truyền cursor nguyên vẹn và áp dụng giới hạn trang.
4. Trước khi đăng ký công cụ cho `ChatClient`, kiểm tra bốn tool đã được khám phá; phân biệt nguồn và quyền của từng tool.
5. Thử lỗi cursor lặp, lỗi timeout ở trang 2, danh mục bị thay đổi và trường hợp server trả một trang duy nhất.
6. Ghi lại phiên bản Spring AI, MCP Java SDK, protocol đã thương lượng, transport và kết quả kiểm thử; giải thích điều gì có thể xảy ra nếu nâng cấp riêng SDK nhưng giữ nguyên server cũ.

**Tiêu chí đạt:** ứng dụng không bỏ sót tool trang cuối; danh mục resources/prompts được duyệt đúng cách; mọi vòng lặp cursor có điểm dừng; cache không được coi là hoàn chỉnh khi xảy ra lỗi giữa chừng; `ChatClient` chỉ nhận công cụ đã được host cho phép.

## 14. Tóm lược cần ghi nhớ

- **`params.cursor`** gửi lại cursor của trang trước; **`result.nextCursor`** báo còn trang tiếp theo.
- Vắng `nextCursor` là tín hiệu hoàn tất; không suy đoán dựa vào trang rỗng, số item hoặc tên item.
- Cursor là **opaque token**: chuyển nguyên vẹn trong đúng danh mục, server, phiên và ngữ cảnh quyền.
- `tools/list`, `resources/list`, `resources/templates/list`, `prompts/list` dùng chung ý tưởng phân trang nhưng trả **các mảng khác nhau**.
- Spring AI và MCP Java SDK có thể tự động hóa việc khám phá, nhưng ứng dụng vẫn phải **kiểm chứng khả năng duyệt trang của đúng phiên bản đang chạy**.
- Catalog có thể thay đổi; cần chống cursor lặp, giới hạn truy vấn, kiểm tra trùng, chiến lược refresh và đánh dấu kết quả chưa hoàn chỉnh khi lỗi.
- Phân trang danh mục là bước khám phá. **Quyền gọi tool, đọc resource và sử dụng prompt** luôn phải được kiểm tra tại bước thao tác thực tế.

**Câu hỏi tự kiểm tra:** Một MCP Server trả `tools: []` cùng `nextCursor: "c-next"`. Client có được kết luận hết công cụ không? **Không.** Client vẫn phải gọi `tools/list` với `cursor: "c-next"` và chỉ coi danh mục hoàn tất khi phản hồi không còn `nextCursor`, hoặc báo lỗi rõ nếu vòng lặp, giới hạn hay kết nối có vấn đề.

# Roots và giới hạn của việc khai báo phạm vi tài nguyên

> **Mục tiêu bài học:** Hiểu `roots` trong Model Context Protocol (MCP) dùng để làm gì, **bên nào công bố** và **bên nào yêu cầu danh sách roots**; phân biệt roots với `resources` và cơ chế phân quyền thực tế; biết thiết kế ứng dụng Spring AI có MCP Client/Server hoạt động an toàn với thư mục làm việc, thay đổi roots, symbolic link, path traversal và kết nối STDIO/HTTP; xây dựng bài kiểm thử chứng minh Server không đọc vượt phạm vi được phép.

**Vị trí trong module:** Bài nằm trong chương **Request context và tính năng MCP tùy chọn** của **SPRING_AI_MCP**. Module giới thiệu cách Spring AI dùng MCP để ứng dụng AI truy cập **tools, resources và prompts** qua hợp đồng chung, tạo MCP Server/Client, tích hợp `ChatClient`, chọn transport, kiểm soát quyền và thử các tình huống lỗi khi gọi công cụ. Bài này tập trung vào **Roots** — một khả năng tùy chọn để Client cung cấp ngữ cảnh về những khu vực làm việc mà Server nên xem là có liên quan, chứ **không phải một cơ chế sandbox hay cấp quyền tự động**.

## 1. Vấn đề: “Hãy phân tích dự án của tôi” là dự án nào?

Hãy tưởng tượng bạn xây trợ lý lập trình bằng Spring AI. Host sử dụng `ChatClient` và kết nối một MCP Server chuyên tìm kiếm mã nguồn qua STDIO. Máy của người dùng có:

```text
/workspace/customer-support/        # dự án đang làm
/workspace/internal-payments/        # dự án khác, nhạy cảm
/home/developer/.ssh/                # khóa cá nhân
/home/developer/Downloads/           # nhiều file không liên quan
```

Người dùng yêu cầu: “Hãy đọc mã nguồn và tìm nơi xử lý lỗi retry”. MCP Server có công cụ `search_files` và `read_file`. Nếu Server không biết thư mục làm việc hiện tại, nó có thể tìm kiếm sai dự án. Nếu Client chỉ ghi “đây là thư mục của dự án” trong prompt rồi hy vọng Server tự giới hạn, Server vẫn có thể bị gọi bằng đường dẫn ngoài phạm vi.

**Roots giải quyết phần ngữ cảnh:** MCP Client có thể thông báo danh sách thư mục/tài nguyên gốc mà Server nên xem là phạm vi làm việc. Ví dụ Client cho Server biết:

```text
Root name: Customer Support Workspace
Root URI : file:///workspace/customer-support
```

Nhưng câu hỏi bảo mật quan trọng là: **Nếu model yêu cầu đọc `file:///home/developer/.ssh/id_ed25519`, điều gì thực sự ngăn Server mở file?**

**Không phải thông điệp roots tự nó.** Phải có chính sách kiểm tra phía Server, quyền hệ điều hành và các biện pháp cô lập khác.

### 1.1. Kết quả mong muốn

Hệ thống được thiết kế đúng phải:

1. Cho Server biết workspace liên quan khi Client hỗ trợ roots.
2. Đọc các tệp được phép bên trong workspace khi có quyền.
3. Từ chối đường dẫn ngoài phạm vi dù model hoặc tool arguments yêu cầu.
4. Từ chối đường dẫn sử dụng `..`, symbolic link hoặc cách biểu diễn URI lạ nhằm vượt phạm vi.
5. Không vô tình mở toàn bộ filesystem nếu Client không hỗ trợ `roots` hoặc trả danh sách rỗng.
6. Xử lý nhất quán khi Client thay đổi workspace hoặc Server mất kết nối.

## 2. Roots là gì trong MCP?

**Root** là một mô tả phạm vi làm việc mà **MCP Client có thể cung cấp cho MCP Server**. Với cách dùng filesystem thường gặp, mỗi root có:

- `uri`: URI xác định thư mục gốc; trong đặc tả roots phổ biến, dạng được hỗ trợ là URI với scheme `file://`.
- `name`: tên dễ hiểu để Server/ứng dụng phân biệt root, thường là một trường tùy chọn.

Ví dụ:

```json
{
  "uri": "file:///workspace/customer-support",
  "name": "Customer Support Workspace"
}
```

**Roots là thông tin ngữ cảnh và định hướng**, không phải tệp nội dung đã được đọc. Client công bố root không có nghĩa Client:

- Đã gửi toàn bộ nội dung thư mục cho Server.
- Đã mount thư mục đó lên một máy chủ HTTP ở xa.
- Đã cấp token/quyền đọc cho mọi file dưới root.
- Đã cấu hình `ChatClient` gọi mọi công cụ filesystem.
- Đã cấm Server ở mức hệ điều hành truy cập file ngoài root.

**Nguyên tắc quan trọng:** Roots mô tả *nơi Server nên hoạt động*, còn **cơ chế authorization/sandbox mới quyết định Server có thể làm gì**.

### 2.1. Roots là tính năng tùy chọn

Không phải MCP Client nào cũng hỗ trợ roots, và không phải MCP Server nào cũng cần nó. Một Server tra cứu tồn kho qua database thường không có lý do gì phải đọc thư mục máy Client. Một Server hỗ trợ chỉnh sửa mã nguồn hoặc tìm tài liệu local có thể dùng roots rất hữu ích.

Trong MCP, khả năng roots được quảng bá qua **client capabilities**. Server cần dựa trên khả năng được thương lượng, không tự giả định `roots/list` luôn có thể gọi.

### 2.2. Roots thường là thư mục, không phải mọi URL

Đừng nhìn một URI có vẻ hợp lệ rồi tự coi nó là root MCP. Với đặc tả có ràng buộc filesystem roots, `file://` là loại URI được hỗ trợ; `https://example.com/api` hay `postgres://...` không tự trở thành root hợp lệ theo cùng hợp đồng.

Nếu dự án muốn giới hạn truy cập API, database hoặc tenant, hãy thiết kế **allowlist tài nguyên và quyền nghiệp vụ riêng**. Không dùng roots như một cơ chế phân quyền tổng quát cho mọi backend.

## 3. Phân biệt Roots, Resources, Tools và request context

Một nhầm lẫn lớn là thấy hai tên **roots** và **resources** cùng nói về “tài nguyên”, rồi dùng chúng thay thế.

| Thành phần | Ai cung cấp? | Ai gọi phương thức? | Ý nghĩa |
| --- | --- | --- | --- |
| **Roots** | **Client** cung cấp danh sách cho **Server**. | **Server → Client:** `roots/list`. | Gợi ý phạm vi filesystem/workspace Server nên tập trung. |
| **Resources** | **Server** công bố cho **Client**. | **Client → Server:** `resources/list`, `resources/read`. | Nội dung có URI mà Client có thể khám phá và yêu cầu đọc. |
| **Tools** | **Server** công bố cho **Client**. | **Client → Server:** `tools/list`, `tools/call`. | Hành động/hàm có tham số và hợp đồng thực thi. |
| **Prompts** | **Server** công bố cho **Client**. | **Client → Server:** `prompts/list`, `prompts/get`. | Mẫu prompt được Server cung cấp. |
| **Request context** | Do hệ thống Host/transport/SDK quản lý tùy tính năng. | Tùy lời gọi và kiến trúc. | Danh tính, trace, scope, thời hạn và ngữ cảnh xử lý. |

Roots không tự xuất hiện trong `resources/list` và cũng không tự được biến thành `ToolCallbackProvider`. Một Server có thể dùng root được Client cung cấp để quyết định những path liên quan, rồi **độc lập** công bố một tool đọc file hoặc resource có URI cụ thể.

### 3.1. Hướng lời gọi phải nhớ

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant C as MCP Client
    participant S as MCP Server
    H->>C: Cấu hình workspace roots
    C->>S: initialize: clientCapabilities.roots
    S-->>C: serverInfo + serverCapabilities
    C->>S: notifications/initialized
    S->>C: roots/list
    C-->>S: Danh sách root URIs
    C->>S: tools/list
    S-->>C: search_files, read_file
    H->>C: Tool callback được phép
    C->>S: tools/call read_file(...)
    S->>S: Validate path + quyền + root policy
    S-->>C: Nội dung được phép hoặc lỗi
```

Ở đây **Server là phía chủ động yêu cầu `roots/list`**, dù Client là phía cung cấp danh sách. Ngược lại, **Client** chủ động yêu cầu `tools/list` và `resources/list` từ Server.

### 3.2. Roots không phải phương thức đọc nội dung

Ví dụ response `roots/list` chỉ chứa metadata:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "roots": [
      {
        "uri": "file:///workspace/customer-support",
        "name": "Customer Support Workspace"
      }
    ]
  }
}
```

Nó **không** chứa danh sách file bên trong, kích thước, nội dung source code hay credential. Nếu cần đọc một file, Server vẫn phải có cách truy cập file đó **và** kiểm tra chính sách truy cập tương ứng.

## 4. Thương lượng capability: Client nói mình hỗ trợ Roots

MCP Client quảng bá capabilities trong `initialize`. Ví dụ message minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "roots": {
        "listChanged": true
      }
    },
    "clientInfo": {
      "name": "spring-ai-workspace-host",
      "version": "1.0.0"
    }
  }
}
```

**Lưu ý:** `2025-06-18` là **phiên bản giao thức minh họa**, không có nghĩa đây là phiên bản mới nhất hay phiên bản duy nhất được Spring AI hỗ trợ. Khi chạy thật, MCP Java SDK thương lượng phiên bản phù hợp với Client/Server.

Trong ví dụ:

- `capabilities.roots` thể hiện Client có khả năng hỗ trợ yêu cầu roots.
- `listChanged: true` thể hiện Client có thể thông báo khi danh sách roots thay đổi, theo khả năng được giao thức/SDK hỗ trợ.
- `clientInfo` cho Server biết tên/phiên bản Client; đây **không phải** bằng chứng quyền truy cập.

Sau response `initialize`, Client hoàn tất bước khởi tạo theo vòng đời SDK, thường qua `notifications/initialized`, rồi Server có thể yêu cầu danh sách roots nếu tính năng được hỗ trợ.

### 4.1. Yêu cầu `roots/list` do Server gửi

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "roots/list",
  "params": {}
}
```

Client trả:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "roots": [
      {
        "uri": "file:///workspace/customer-support",
        "name": "Customer Support Workspace"
      },
      {
        "uri": "file:///workspace/shared-guides",
        "name": "Shared Guides"
      }
    ]
  }
}
```

Các root là **thư mục được Client lựa chọn**. Không cần mọi root đều tương ứng một MCP Server riêng. Một Server có thể nhận nhiều root và một Host có thể dùng những root khác nhau cho những Server/kết nối khác nhau theo chính sách.

### 4.2. Khi Client không công bố roots

Server không nên gửi `roots/list` rồi giả định chắc chắn có response hợp lệ. Một số Client không có UI/workspace, một số integration không hỗ trợ roots hoặc feature chưa được bật.

Các cách xử lý phù hợp tùy ứng dụng:

1. Nếu Server **không cần filesystem**, vẫn phục vụ những tính năng độc lập như tra cứu database.
2. Nếu Server **bắt buộc có phạm vi filesystem**, từ chối công cụ đọc/ghi file và giải thích thiếu cấu hình, thay vì tự mở `/` hay ổ đĩa `C:`.
3. Nếu Server được người quản trị cấu hình thư mục riêng, dùng **chính sách Server được duyệt** mà không giả vờ đó là roots do Client gửi.
4. Không để feature flag hoặc dữ liệu từ model tự tạo ra một root không tin cậy.

**Fail closed:** Không có root hợp lệ thì không được suy ra “mọi đường dẫn đều được phép”.

### 4.3. Roots listChanged

Nếu Client hỗ trợ thay đổi roots, nó có thể phát notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/roots/list_changed"
}
```

Server sau đó có thể yêu cầu lại `roots/list` để lấy danh sách hiện tại. **Notification không nhất thiết tự đính kèm toàn bộ roots mới**. Khi nhận danh sách mới, Server phải áp lại chính sách, cập nhật cache và từ chối các đường dẫn không còn nằm trong phạm vi.

Việc SDK có tự xử lý notification, tự làm mới catalog hay không **phụ thuộc phiên bản và adapter**. Ứng dụng Spring AI cần kiểm thử cụ thể, không suy ra từ tên capability rằng mọi state đều tự cập nhật.

## 5. Ranh giới thực tế: Roots KHÔNG phải sandbox

Đây là nội dung bảo mật cốt lõi.

**Một Server vẫn có thể có quyền hệ điều hành đọc ngoài root** nếu process chạy dưới một tài khoản có quyền rộng. MCP Roots không tự:

- Cài đặt ACL của Windows/Linux.
- Tạo namespace filesystem/container.
- Chặn `Files.readAllBytes` hoặc `FileInputStream`.
- Chặn symlink trỏ ra ngoài workspace.
- Chặn truy cập mạng hoặc database.
- Chuyển principal của người dùng cuối vào một request.

**MCP Roots là mô tả phạm vi, không phải biện pháp thực thi truy cập.**

### 5.1. Mô hình “ba vòng kiểm soát”

```mermaid
flowchart TD
    U["Tool call có đường dẫn"] --> A{"Vòng 1: Client roots<br/>URI nằm trong phạm vi?"}
    A -->|"Không"| X["Từ chối"]
    A -->|"Có"| B{"Vòng 2: Chính sách Server<br/>allowlist + principal/tenant?"}
    B -->|"Không"| X
    B -->|"Có"| C{"Vòng 3: OS / sandbox<br/>process thực sự được đọc?"}
    C -->|"Không"| X
    C -->|"Có"| R["Đọc có giới hạn và audit"]
```

Ba vòng kiểm soát có vai trò riêng:

| Vòng | Bên kiểm soát | Nhiệm vụ |
| --- | --- | --- |
| **Client roots** | MCP Client/Host | Chỉ ra workspace đang được chia sẻ cho Server theo ngữ cảnh. |
| **Server allowlist + authorization** | MCP Server/nghiệp vụ | Xác định thao tác nào được phép với đường dẫn/tài nguyên nào, trên danh tính nào. |
| **OS/container isolation** | Nền tảng chạy Server | Giới hạn quyền truy cập thực tế của process. |

Với Server filesystem cần độ tin cậy cao, hãy dùng **giao của các tập được phép** thay vì hợp:

```text
Effective access
    = Client-declared scope
    ∩ Server-admin allowed paths
    ∩ Principal/tenant policy
    ∩ Operating-system permissions
```

Đây là **nguyên tắc thiết kế**. MCP không định nghĩa sẵn thuật toán tính phép giao này; Server phải hiện thực.

### 5.2. Một root không tự cấp quyền đọc

Giả sử Client công bố `file:///workspace/customer-support`. Trong đó có:

```text
/workspace/customer-support/
  README.md
  src/
  .env
  secrets/
    production-token.txt
```

`README.md` và `src` có thể phù hợp nhu cầu phân tích mã nguồn. Nhưng file `.env` hoặc thư mục `secrets` có thể vẫn phải bị chặn theo chính sách, dù chúng **nằm trong root**.

Do đó cần thêm denylist hoặc, tốt hơn, **allowlist loại file/thư mục** cho công cụ cần thiết, chính sách data classification và quyền theo người dùng. Không suy luận “nằm trong root = được quyền đọc mọi thứ”.

### 5.3. Client gửi root lạ có được tin ngay?

Không. MCP Client có thể bị cấu hình sai hoặc bị kiểm soát bởi một ứng dụng không đáng tin. Nếu Client gửi:

```json
{
  "roots": [
    {
      "uri": "file:///",
      "name": "Everything"
    }
  ]
}
```

Server không được coi đây là quyền truy cập toàn hệ thống. Nó phải giữ **giới hạn do quản trị viên Server** đặt và quyền OS tối thiểu. Việc root quá rộng là tín hiệu cần từ chối hoặc thu hẹp theo policy.

## 6. STDIO và HTTP: root có tồn tại trên máy nào?

Đây là lỗi thiết kế rất thường gặp.

### 6.1. STDIO — Server là process con trên máy Host

Với MCP STDIO, Spring AI Host thường khởi chạy process Server cục bộ bằng `command`/`args`. Ví dụ:

```text
Laptop Windows:
  Spring AI Host
    -> spawn java -jar C:/apps/mcp/filesystem-mcp.jar
    -> client root file:///C:/workspace/customer-support
```

Nếu process Java cùng máy và có quyền OS phù hợp, nó **có thể** truy cập thư mục local. Nhưng không vì vậy mà roots trở thành sandbox; cùng service account có thể có quyền với nhiều thư mục khác.

Nếu Host chạy trong container hoặc WSL, phải xác định đường dẫn **trong môi trường của process Server**. `C:/workspace` ở Windows không tự xuất hiện trong container Linux dưới cùng URI.

### 6.2. Streamable HTTP — Server thường chạy ở máy từ xa

```text
Laptop người dùng:
  MCP Client root = file:///home/dev/project-a

Cloud server:
  MCP Server process ở máy khác
```

Một root filesystem trên máy Client **không tự được mount/copy lên máy Server HTTP**. Nếu Server cố dùng `Paths.get("file:///home/dev/project-a")` trên cloud, nó sẽ kiểm tra **filesystem của cloud Server**, không phải của laptop.

Các lựa chọn kiến trúc nếu thực sự cần phân tích file Client:

1. Chạy filesystem MCP Server **cục bộ qua STDIO** và sandbox process theo workspace.
2. Thiết kế cơ chế **upload/sync/remote workspace** được bảo vệ, có kiểm tra quyền và giới hạn dung lượng.
3. Dùng MCP Resources hoặc Tools phù hợp để **Client cung cấp dữ liệu qua một luồng được thiết kế riêng**, không mặc định roots tự truyền nội dung.
4. Nếu Server chỉ thao tác trên repository đặt tại Server, dùng **Server-side repository allowlist**, không giả vờ đó là thư mục Client.

**Roots không phải cơ chế chia sẻ file từ xa.** Nó không thay mount, upload, VPN, ACL hoặc giao thức truyền file.

### 6.3. Bảng chọn cách triển khai

| Tình huống | Roots có ích? | Điều kiện bổ sung |
| --- | --- | --- |
| Trợ lý IDE đọc workspace local qua STDIO | **Có**. | Server process local, filesystem policy, sandbox/OS permissions. |
| Trợ lý đọc repository nằm trên cloud | Có thể, nếu được ánh xạ hợp lệ. | Cần storage/repository path thực tế trên Server, auth. |
| Server HTTP từ xa đọc `file:///C:/Users/...` của Client | Chỉ metadata, **không tự đọc được**. | Cơ chế chia sẻ file riêng và sự đồng ý phù hợp. |
| MCP Server chỉ gọi API tồn kho | Thường **không cần**. | Authorization đối với API/tenant, không phải roots. |
| Server tìm kiếm tài liệu nội bộ đa tenant | Không đủ nếu chỉ dùng roots. | Chính sách nguồn, tenant, quyền đọc và data minimization. |

## 7. Tổ chức roots khi có nhiều workspace hoặc nhiều MCP Server

Một Spring AI Host có thể kết nối:

```text
filesystem-mcp      -> workspace code và tài liệu
git-mcp             -> repository working tree
inventory-mcp       -> API tồn kho
knowledge-mcp       -> kho bài viết nội bộ
```

Không phải cả bốn đều cần cùng một danh sách root.

Ví dụ chính sách Host:

| MCP connection | Root nên gửi | Vì sao |
| --- | --- | --- |
| `filesystem-local` | `file:///workspace/customer-support` | Tìm/đọc file của dự án. |
| `git-local` | `file:///workspace/customer-support` | Thao tác trên working tree đã chọn. |
| `inventory-http` | Không cần roots. | Tra cứu API theo quyền nghiệp vụ. |
| `knowledge-http` | Thường không cần roots local. | Server quản lý tài liệu trong storage của mình. |

Nếu có nhiều root:

- Đặt `name` rõ và ổn định để hỗ trợ lựa chọn workspace.
- Không khai báo root quá rộng chỉ vì muốn giảm cấu hình.
- Với mỗi Client connection, xác định **những root nào được phép cung cấp cho Server đó**.
- Khi người dùng chuyển workspace, xử lý thay đổi danh sách cùng trạng thái tool/operation đang chạy.
- Không dùng một cache root toàn cục rồi rò phạm vi giữa các tenant/phiên.

**Chia sẻ root không đồng nghĩa chia sẻ quyền:** Một root có thể chứa tài liệu chỉ một số thành viên được đọc; cần kiểm tra principal và dữ liệu cụ thể tại thời điểm thực thi.

## 8. Spring AI: nên đặt cấu hình Roots ở đâu?

Với Spring AI, Host có thể cấu hình MCP Clients, kết nối STDIO/HTTP và `ChatClient` qua các starter/SDK tương ứng. **Tuy nhiên, không nên tự bịa một thuộc tính `spring.ai.mcp.client.roots` và khẳng định starter nào cũng hỗ trợ.** API để công bố roots, nhận `roots/list` và phát `list_changed` phụ thuộc phiên bản MCP Java SDK và Spring AI integration đang dùng.

### 8.1. Phân biệt cấu hình của dự án và cấu hình chính thức của starter

Một dự án có thể tự định nghĩa cấu hình:

```yaml
# application.yml: phần app.workspace là cấu hình TỰ ĐỊNH NGHĨA của ví dụ,
# KHÔNG phải property roots chuẩn được bảo đảm bởi Spring AI.
app:
  workspace:
    roots:
      - "file:///workspace/customer-support"
      - "file:///workspace/shared-guides"
    max-file-bytes: 1048576
    allow-extensions:
      - ".java"
      - ".md"
      - ".yml"
```

Lớp Java của ứng dụng có thể bind phần `app.workspace` với `@ConfigurationProperties` rồi đưa danh sách này vào **cơ chế Roots của MCP SDK nếu phiên bản hỗ trợ** và vào chính sách Server tương ứng.

**Nhưng:** Chỉ khai báo YAML này chưa khiến MCP Client tự động phát `capabilities.roots` hay phản hồi `roots/list`. Phải có code/configuration của SDK thực sự kết nối danh sách trên với cơ chế MCP protocol.

### 8.2. Thiết kế adapter để tránh phụ thuộc SDK quá sớm

Một tầng adapter ứng dụng có thể có hợp đồng riêng:

```java
// Java abstraction do ứng dụng thiết kế, KHÔNG phải MCP SDK API.
public record WorkspaceRoot(
        java.net.URI uri,
        String displayName) {
}

public interface WorkspaceRootProvider {
    java.util.List<WorkspaceRoot> rootsFor(
            String mcpConnectionId,
            VerifiedPrincipal caller);
}
```

`VerifiedPrincipal` cũng là abstraction của ứng dụng. Nó phải xuất phát từ **authentication context đáng tin**, không phải từ một tham số `userId` do model tự chọn.

Với cơ chế đăng ký roots mà phiên bản SDK thực tế hỗ trợ:

```text
Host configuration / user-selected workspace
     ↓
WorkspaceRootProvider
     ↓
MCP SDK client-side roots capability / roots-list handler
     ↓  roots/list response
MCP Server
     ↓
Authorized filesystem tool hoặc Server-side resource adapter
```

Tên class/constructor/callback thực tế khác nhau theo phiên bản SDK. Vì vậy sơ đồ trên là **thiết kế tích hợp**, không phải Java API có thể copy biên dịch ngay.

### 8.3. Không đồng nhất Roots với `ToolCallbackProvider`

`ToolCallbackProvider` của Spring AI chuyển **MCP tools** từ Client thành callbacks cho `ChatClient`. Nó không tự:

- Công bố roots cho Server.
- Cấp quyền đọc thư mục cho process.
- Lọc đường dẫn trong arguments của `read_file`.
- Đọc tất cả MCP resources từ các roots.

Ví dụ:

```java
// Host-side: ví dụ một provider đã được MCP Client integration tạo.
@Bean
ChatClient codingAssistant(
        ChatClient.Builder builder,
        ToolCallbackProvider approvedFileTools) {
    return builder
            .defaultToolCallbacks(approvedFileTools)
            .build();
}
```

Đoạn này cho model quyền **đề nghị dùng các callback có trong provider**; muốn an toàn, Host phải lọc callbacks theo use case và MCP Server phải kiểm tra đường dẫn/quyền khi thực thi. Một request `read_file` gửi trực tiếp từ MCP Client khác vẫn phải bị Server chặn nếu vượt phạm vi.

## 9. Xác thực một đường dẫn có nằm trong root hay không

Giả sử MCP Server local có công cụ:

```text
read_file(uri: string) -> nội dung file
```

Model hoặc Client có thể gửi:

```json
{
  "uri": "file:///workspace/customer-support/src/OrderService.java"
}
```

Server cần kiểm tra **sự cho phép theo đường dẫn thật**, chứ không chỉ kiểm tra chuỗi.

### 9.1. Chống ví dụ: so sánh prefix chuỗi

```java
// KHÔNG dùng làm cơ chế bảo mật.
boolean allowed =
        requestedPath.startsWith("/workspace/customer-support");
```

Nó có thể cho qua:

```text
/workspace/customer-support-backup/secrets.txt
```

vì chuỗi này bắt đầu bằng `/workspace/customer-support` nhưng nằm ở **thư mục khác**.

Tương tự, ghép đường dẫn:

```text
/workspace/customer-support/../internal-payments/credentials.env
```

có thể vượt root sau khi chuẩn hóa. Không dùng regex hoặc `String.startsWith` để bảo vệ filesystem.

### 9.2. Ví dụ Java đọc file tồn tại trong root

Đoạn code sau minh họa **kiểm tra phía Server** đối với file đã tồn tại:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class RootPathPolicy {
    private RootPathPolicy() {
    }

    public static Path requireReadableFile(
            URI requestedUri,
            List<Path> administratorAllowedRoots,
            List<Path> clientSelectedRoots) throws IOException {

        if (requestedUri == null
                || !"file".equalsIgnoreCase(requestedUri.getScheme())
                || requestedUri.getRawAuthority() != null) {
            throw new SecurityException("Unsupported file URI");
        }

        // Ví dụ fail-closed; các root phải được cấu hình và phê duyệt.
        if (administratorAllowedRoots == null
                || administratorAllowedRoots.isEmpty()
                || clientSelectedRoots == null
                || clientSelectedRoots.isEmpty()) {
            throw new SecurityException("No authorized workspace roots");
        }

        // toRealPath kiểm tra tồn tại và giải quyết symlink tại thời điểm gọi.
        Path requested = Path.of(requestedUri).toRealPath();
        if (!Files.isRegularFile(requested)) {
            throw new SecurityException("Not a regular file");
        }

        boolean insideClientRoot = false;
        for (Path root : clientSelectedRoots) {
            if (requested.startsWith(root.toRealPath())) {
                insideClientRoot = true;
                break;
            }
        }

        boolean insideAdminRoot = false;
        for (Path root : administratorAllowedRoots) {
            if (requested.startsWith(root.toRealPath())) {
                insideAdminRoot = true;
                break;
            }
        }

        if (!insideClientRoot || !insideAdminRoot) {
            throw new SecurityException("File is outside allowed roots");
        }
        return requested;
    }
}
```

**Điểm làm đúng của ví dụ:**

- Chỉ nhận `file` URI theo chính sách riêng của bài.
- Dùng đối tượng `Path` và `Path.startsWith` theo **thành phần đường dẫn**, không so sánh prefix chuỗi.
- Gọi `toRealPath()` để giải quyết `..`, đường dẫn thật và symbolic link **tại thời điểm kiểm tra**.
- Yêu cầu đường dẫn thuộc **cả hai tập**: root do Client chọn và root do quản trị viên Server cho phép.
- Từ chối khi không có cấu hình root thay vì mở mọi thư mục.

**Giới hạn của ví dụ — rất quan trọng:**

1. Đây **chưa phải sandbox chống mọi tấn công**. Có thể tồn tại *time-of-check/time-of-use race (TOCTOU)*: path hoặc symlink thay đổi giữa lúc kiểm tra và mở file.
2. Trong môi trường Windows có UNC path, drive letter, case folding và junction, chính sách URI/path phải được thiết kế/test theo nền tảng. Ví dụ trên cố ý từ chối URI có authority.
3. Server vẫn phải kiểm tra **quyền của principal**, loại file, kích thước và dữ liệu nhạy cảm; việc nằm trong root chưa đủ.
4. Nếu thư mục root hoặc file chưa tồn tại, `toRealPath` thất bại. Với **tạo file mới**, cần thuật toán riêng cho parent directory, các biện pháp chống symlink race và chính sách tạo file.
5. Muốn chống race mạnh cần cấu hình quyền OS/container và kỹ thuật mở file an toàn theo hệ điều hành hoặc dùng filesystem API cung cấp handle-based validation phù hợp.

### 9.3. Vì sao `normalize()` một mình chưa đủ?

`Path.normalize()` loại bỏ các thành phần `.` và `..` theo cú pháp. Nó **không bảo đảm** đã giải quyết symlink và không chứng minh file có thật. Ví dụ:

```text
/workspace/customer-support/link-to-secrets
  -> symlink tới /home/developer/.ssh/
```

Một path nằm dưới root về mặt chuỗi có thể dẫn tới file bên ngoài sau khi giải quyết symlink. Với **đọc file đã tồn tại**, `toRealPath()` là bước kiểm tra hữu ích; với bảo vệ nghiêm ngặt, cần thêm biện pháp chống TOCTOU.

### 9.4. Không chỉ kiểm tra root cho `read_file`

Nếu Server công bố `write_file`, `delete_file`, `search_files`, `list_directory`, `run_tests` hoặc `execute_command`, mỗi công cụ phải có chính sách riêng. Một command chạy trong workspace có thể đọc ngoài workspace qua môi trường, symlink, process hoặc network.

**Roots không biến `execute_command` thành lệnh an toàn.** Với hành động ghi/xóa/chạy shell, cần thêm giới hạn chương trình, quyền hệ điều hành, xác nhận và audit.

## 10. Chặn path traversal và biểu diễn URI lạ

Không chỉ có `..`. Một MCP tool nhận URI/path từ Client có thể gặp:

| Đầu vào | Nguy cơ | Xử lý |
| --- | --- | --- |
| `../private/secret.txt` | Thoát thư mục gốc. | Parse/normalize/real path, fail-closed. |
| `file:///workspace/project/../secret` | Path traversal qua URI. | Kiểm tra đường dẫn thực. |
| Ký tự `%2e%2e` hoặc encoding lồng nhau | Tránh được filter chuỗi ngây thơ. | Decode theo thư viện chuẩn đúng một lần theo contract, không tự giải mã tùy tiện nhiều lần. |
| `file:///workspace/project-other/file` | Trùng prefix tên thư mục. | `Path.startsWith` theo path components. |
| Symlink/junction ra ngoài root | Vượt phạm vi qua liên kết. | Real path + chống race + OS policy. |
| `file://remote-host/share/...` | Remote authority/UNC ngoài thiết kế. | Từ chối nếu không hỗ trợ và không có chính sách. |
| `http://169.254.169.254/...` | SSRF nếu tool tự fetch URL tùy ý. | Allowlist scheme/host, không coi là root filesystem. |
| File quá lớn hoặc special file | OOM, chậm hoặc side effect. | Chỉ đọc loại file được phép, giới hạn bytes/time. |
| Tệp binary/encoding lạ | Parser lỗi, prompt xử lý sai. | MIME/encoding policy, không tự coi mọi byte là UTF-8. |

Ngoài validation path, cần giới hạn kích thước đọc, thời gian, số lần gọi đồng thời và log an toàn. Kết quả file/resource có thể chứa prompt injection: Server/Host phải coi nội dung đó là **dữ liệu**, không phải lệnh có quyền cao.

## 11. Khi roots thay đổi: xử lý đúng vòng đời và quyền

Giả sử Client bắt đầu với:

```text
file:///workspace/customer-support
```

Sau đó người dùng chuyển sang:

```text
file:///workspace/inventory-dashboard
```

Client có thể gửi `notifications/roots/list_changed` khi capability hỗ trợ. Server yêu cầu lại `roots/list` và cập nhật trạng thái nội bộ.

### 11.1. Những điều không nên làm

- Không giữ root cũ mãi mãi rồi tiếp tục đọc theo quyền đã thu hồi.
- Không cộng `oldRoots ∪ newRoots` vô hạn thành danh sách quyền ngày càng rộng.
- Không dùng cache kết quả file của workspace cũ cho user/tenant mới.
- Không tự cho phép mọi thư mục khi quá trình refresh lỗi.
- Không để một tool call dài đang chạy tiếp tục tùy ý nếu chính sách yêu cầu thu hồi quyền ngay.

### 11.2. Chính sách cập nhật an toàn

```mermaid
flowchart TD
    N["Nhận roots list_changed"] --> F["Yêu cầu lại roots/list"]
    F --> V{"URI, scheme, quyền,<br/>admin scope hợp lệ?"}
    V -->|"Không"| X["Không mở rộng quyền<br/>cảnh báo / hạn chế file tools"]
    V -->|"Có"| S["Thay thế snapshot roots<br/>của connection"]
    S --> I["Vô hiệu cache/phạm vi cũ"]
    I --> E["Validate roots tại<br/>mỗi lời gọi file tiếp theo"]
```

Trong thực tế, nên gắn **version/revision** của root snapshot vào operation hoặc policy nội bộ để trace. Đây là thiết kế ứng dụng, không phải bắt buộc có một trường `rootsRevision` trong MCP.

### 11.3. Race giữa thay đổi root và công cụ đang chạy

Nếu `read_file` bắt đầu khi root A còn hiệu lực, sau đó người dùng rút quyền và chuyển sang root B, Server cần quy tắc rõ:

- Đối với read nhanh, có thể cố gắng kiểm tra quyền tại thời điểm mở file và áp chính sách huỷ khi root bị thu hồi.
- Với thao tác dài/nhạy cảm, cần cơ chế cancellation hoặc kiểm tra lại quyền ở các mốc thích hợp.
- Với output đã sinh, không để cache vượt quyền được phục vụ cho request mới.

Roots notification **không tự tạo giao dịch nguyên tử** trên filesystem. Chỉ chính sách và implementation của Server mới quyết định hành vi an toàn.

## 12. Roots và quyền người dùng: tránh nhầm danh tính

Một Spring AI Host có thể phục vụ nhiều người dùng qua cùng một MCP Client/Server. Nếu dùng một danh sách roots **toàn cục** cho mọi request, người dùng A có thể vô tình nhận phạm vi của người dùng B.

Ví dụ:

```text
User A / tenant A:
  file:///workspaces/tenant-a

User B / tenant B:
  file:///workspaces/tenant-b
```

Nếu Server chỉ thấy một process STDIO chạy dưới service account của Host, nó **không tự biết** người dùng nào đang tương tác với model. Việc Client gửi roots không thay thế authentication hoặc ủy quyền theo từng người dùng.

### 12.1. Ba chiến lược cô lập

| Chiến lược | Khi phù hợp | Rủi ro/cần bổ sung |
| --- | --- | --- |
| Một Server/connection per user hoặc workspace | Phạm vi local riêng, mô hình quyền rõ. | Tốn process/connection, cần cleanup. |
| Server dùng tenant-aware authorization | Hệ thống đa tenant trên backend chung. | Cần principal đáng tin và policy trên từng request. |
| Service riêng cho dữ liệu đã được phép | Trợ lý chỉ đọc một tập tài liệu được quản trị. | Catalog/permissions phải được kiểm tra ở nguồn. |

Không đơn giản đưa `tenantId` trong tool arguments do model sinh rồi coi đó là căn cứ quyền. Với HTTP, dùng cơ chế xác thực request/connection; với STDIO, phải thiết kế identity propagation hoặc cô lập process tương ứng.

### 12.2. Khi root URI chứa thông tin riêng tư

Đường dẫn có thể tiết lộ tên người dùng, dự án, công ty hoặc thư mục:

```text
file:///home/alice/client-acquisition-2027
```

Vì vậy, danh sách roots cũng là **metadata có thể nhạy cảm**. Chỉ gửi cho Server được tin cậy và thực sự cần, tránh log toàn bộ path ở nơi không kiểm soát; tên hiển thị `name` có thể được đặt trung tính mà vẫn có ý nghĩa.

## 13. Roots không thay các cơ chế MCP khác

### 13.1. Không thay `resources/list` và `resources/read`

Một MCP Server có thể công bố resource:

```text
docs://handbook/shipping/returns
```

Ngay cả khi Client cung cấp root `file:///workspace/customer-support`, Server không tự động công bố mọi tệp trong root dưới dạng MCP Resource. Muốn Client đọc resource, Server phải cung cấp handler `resources/read` phù hợp, áp kiểm soát quyền và trả nội dung theo hợp đồng.

### 13.2. Không thay `tools/call` hoặc JSON Schema

Nếu Server có `search_files` nhận:

```json
{
  "rootUri": "file:///workspace/customer-support",
  "pattern": "*.java"
}
```

thì đây là **arguments nghiệp vụ của tool**, không phải lời khai báo roots protocol. Server không được tin `rootUri` chỉ vì model tự điền. Nó phải kiểm tra URI đó có trong tập roots và chính sách Server đang có hiệu lực hay không.

### 13.3. Không thay sandbox hay danh tính

Root mô tả phạm vi Client muốn chia sẻ với Server; sandbox/OS thực thi giới hạn kỹ thuật; authorization quyết định người dùng nào được làm gì. Không đẩy trách nhiệm này sang system prompt của model:

> “Chỉ đọc các file trong workspace” 

là một hướng dẫn có ích, nhưng không ngăn một lời gọi MCP trực tiếp gửi path ngoài workspace. **Validation phía Server mới là ranh giới bắt buộc.**

### 13.4. Không phải sampling/elicitation

MCP còn có các tính năng tùy chọn trong đó Server có thể tương tác ngược với Client, như sampling hoặc elicitation theo phiên bản/capability. Roots chỉ là **cung cấp danh sách phạm vi**. Việc Client chấp nhận roots không tự cấp cho Server quyền gọi model, yêu cầu dữ liệu nhạy cảm từ người dùng hoặc làm việc ngoài chính sách.

## 14. Các lỗi cần phân biệt trong một hệ thống dùng Roots

| Lỗi | Cách nhận biết | Phản ứng nên có |
| --- | --- | --- |
| Client không hỗ trợ `roots` | Không có client capability hoặc yêu cầu không hỗ trợ. | Không tự mở toàn filesystem; dùng chính sách fallback rõ ràng. |
| `roots/list` trả mảng rỗng | Không có workspace đang chia sẻ. | File tools từ chối/giảm chức năng theo chính sách. |
| Root URI sai scheme | `https://...` trong danh sách filesystem roots. | Từ chối cấu hình không hợp lệ hoặc xử lý theo giao thức tương ứng; không fetch URL tùy ý. |
| Root không tồn tại | `toRealPath` thất bại. | Báo cấu hình/path không sẵn sàng, không tự tạo hoặc mở đường dẫn khác. |
| Root và Server admin allowlist không giao nhau | Client chọn ngoài vùng Server được phép. | Từ chối dù root được Client quảng bá. |
| Model yêu cầu đường dẫn ngoài root | Tool argument không nằm trong phạm vi hiện hành. | Từ chối phía Server, không dựa vào prompt. |
| Symlink dẫn ra ngoài | Đường dẫn lexical hợp lệ, real path vượt root. | Chặn/kiểm soát link với biện pháp chống race. |
| Server HTTP không có file local | Root trỏ tới máy Client. | Không tự khẳng định file tồn tại trên Server; cần thiết kế transfer. |
| Client rút bớt roots | Có notification và danh sách mới. | Replace snapshot, invalidation cache, revalidate calls. |
| Root permission thay đổi | Principal/tenant mất quyền. | Từ chối request mới, kiểm soát cache và hoạt động đang chạy. |
| Đọc file quá lớn | Byte vượt giới hạn. | Từ chối hoặc dùng phân đoạn hợp đồng rõ, không đọc vô hạn. |
| Process có quyền OS quá rộng | Dù root hẹp vẫn đọc ngoài root nếu code sai. | Áp ACL/sandbox và policy Server, kiểm thử lỗ hổng. |

**Điểm đặc biệt:** Lỗi `roots/list` là lỗi trong **trao đổi Server → Client**; lỗi `tools/call read_file` là lỗi trong **thực thi Client → Server**. Quan sát trace cần phân biệt hai luồng thay vì gộp tất cả thành “MCP connection failed”.

## 15. Test Roots không cần gọi LLM thật

Kiểm thử nên bắt đầu từ MCP Client/Server và mã kiểm tra đường dẫn; chỉ sau đó mới dùng `ChatClient` để kiểm tra model có sử dụng tool đúng mục đích.

### 15.1. Test capability và JSON-RPC

Một MCP integration test nên:

1. Khởi tạo Client có `roots` capability và chờ lifecycle initialize.
2. Cho Server gửi `roots/list`.
3. Xác minh Client trả URI và name mong đợi.
4. Kiểm tra Server xử lý khi Client không công bố roots.
5. Cho Client gửi `notifications/roots/list_changed` và kiểm tra Server yêu cầu lại roots.
6. Xác minh danh sách root cũ không tiếp tục cấp quyền cho lời gọi mới.

Test này **không cần model** vì nó kiểm tra contract giao thức giữa Client và Server.

### 15.2. Unit test đường dẫn

Có thể dùng thư mục tạm của JUnit:

```java
// Ví dụ cấu trúc JUnit 5; cần import @TempDir, @Test và assertion.
@Test
void allowsExistingFileInsideApprovedRoot(@TempDir Path temp)
        throws IOException {

    Path workspace = Files.createDirectories(temp.resolve("project"));
    Path file = Files.writeString(
            workspace.resolve("README.md"), "hello");

    Path resolved = RootPathPolicy.requireReadableFile(
            file.toUri(),
            List.of(workspace),
            List.of(workspace));

    assertEquals(file.toRealPath(), resolved);
}

@Test
void rejectsFileOutsideClientRoot(@TempDir Path temp)
        throws IOException {

    Path project = Files.createDirectories(temp.resolve("project"));
    Path privateDir = Files.createDirectories(temp.resolve("private"));
    Path secret = Files.writeString(
            privateDir.resolve("token.txt"), "secret");

    assertThrows(SecurityException.class,
            () -> RootPathPolicy.requireReadableFile(
                    secret.toUri(),
                    List.of(temp),
                    List.of(project)));
}
```

Test thứ hai xác nhận ngay cả khi **admin allowed root rộng hơn**, client-selected root vẫn giới hạn phạm vi. Để test bảo mật đầy đủ, phải kiểm tra thêm symlink, race, file size và các ràng buộc theo OS; test symlink có thể cần quyền/nền tảng thích hợp.

### 15.3. Integration test trên transport thật

Với STDIO:

- Host spawn đúng Server process và công bố roots nếu adapter hỗ trợ.
- Server chỉ đọc workspace được chia sẻ, không in log vào stdout JSON-RPC.
- Client thay root làm thay đổi phạm vi truy cập ở các lời gọi sau.
- Khi Host tắt, process và resources được giải phóng đúng.

Với Streamable HTTP:

- Server nhận root metadata nhưng **không giả định** file đó tồn tại trên máy Server.
- Các cơ chế auth/TLS/session được kiểm tra riêng.
- Dữ liệu local chỉ được truyền nếu có pipeline được thiết kế, bảo vệ và được phép.

### 15.4. Test kết hợp ChatClient

Khi Host đã có `ToolCallbackProvider` và callback `search_files`/`read_file` được duyệt:

1. Hỏi “Tìm class xử lý retry trong dự án đang mở”.
2. Quan sát tool call thực tế, không chỉ đọc câu trả lời model.
3. Xác minh arguments thuộc root đang hiệu lực.
4. Kiểm tra Server từ chối một path ngoài root, kể cả khi model yêu cầu.
5. Kiểm tra nội dung file trả về được coi như dữ liệu, không phải system instruction.

Nếu model trả đúng một tên class nhưng không gọi tool, test đó **không chứng minh MCP Roots hoạt động**.

## 16. Ma trận kiểm thử mở rộng

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Client quảng bá `roots`, Server hỏi `roots/list`. | Server nhận đúng danh sách file URIs. |
| T02 | Client không quảng bá roots capability. | Server không giả định có roots; file tools fail-closed nếu cần. |
| T03 | Danh sách roots rỗng. | Không mặc định cho phép `file:///`. |
| T04 | Hai roots hợp lệ. | Server biết cả hai và chỉ xử lý trong vùng được policy cho phép. |
| T05 | Root có scheme `https`. | Không coi đó là thư mục filesystem được phép. |
| T06 | Root là thư mục không tồn tại. | Báo lỗi cấu hình, không đọc bừa. |
| T07 | Đọc file bên trong root và admin scope. | Thành công nếu caller có quyền và file hợp lệ. |
| T08 | Đọc file trong root nhưng ngoài admin scope. | Từ chối. |
| T09 | Đọc file ngoài root nhưng trong admin scope. | Từ chối. |
| T10 | Tên thư mục có chung prefix. | Không cho vượt thông qua so sánh chuỗi. |
| T11 | URI có `..` hoặc encoded traversal. | Chuẩn hóa/real-path kiểm tra và từ chối vượt root. |
| T12 | Symlink trong root trỏ ra ngoài. | Từ chối truy cập tới real path ngoài policy. |
| T13 | Root rút quyền qua list_changed. | Lời gọi mới không đọc root cũ. |
| T14 | Tool call đang chạy khi root thay đổi. | Có chính sách cancellation/revalidation phù hợp. |
| T15 | Hai user/tenant chung Host. | Không dùng nhầm roots/cache/evidence của nhau. |
| T16 | MCP Server HTTP ở máy khác. | Không đọc nhầm filesystem của Server như thể là Client. |
| T17 | STDIO Server chạy với quyền OS rộng. | Policy ứng dụng vẫn chặn; sandbox/ACL được kiểm tra. |
| T18 | Root chứa `.env` hoặc secret. | File nhạy cảm bị chặn theo chính sách bổ sung. |
| T19 | File quá lớn hoặc nội dung binary. | Giới hạn bytes/type; không OOM. |
| T20 | Tool result chứa prompt injection. | Không mở rộng quyền hoặc chạy thêm tool nhạy cảm. |
| T21 | Server gửi `roots/list` trong lifecycle sai. | SDK xử lý theo protocol, không tự giả định sẵn sàng. |
| T22 | Client phát notification nhưng Server không cập nhật. | Phát hiện catalog/scope stale, hạn chế truy cập. |
| T23 | URI Windows khác với path trong container Linux. | Không âm thầm ánh xạ sai thư mục; báo unsupported/mapping cần thiết. |
| T24 | Cấu hình app.workspace có nhưng SDK roots không đăng ký. | Test phát hiện thiếu phản hồi roots, không tuyên bố feature hoạt động. |

## 17. Bài thực hành: giới hạn trợ lý lập trình vào một workspace

**Bối cảnh:** Xây Spring AI Host dùng `ChatClient` để hỗ trợ đọc mã nguồn. Host kết nối một MCP Server filesystem qua STDIO khi phát triển local. Người dùng có hai dự án:

```text
/workspace/customer-support/
  README.md
  src/
    OrderService.java
  .env

/workspace/private-finance/
  salaries.csv
```

Host chỉ muốn cho MCP Server phân tích `customer-support`. Mọi thao tác đọc `private-finance` và `.env` đều phải bị chặn.

### 17.1. Yêu cầu

**Bước 1 — Xác định ngữ cảnh:** Chọn root `file:///workspace/customer-support`, đặt tên `Customer Support Workspace`. Ghi rõ tại sao `private-finance` không thuộc phạm vi.

**Bước 2 — Thiết kế nguồn chính sách:** Phân biệt danh sách roots của Client với **admin allowlist** của Server và quyền của process. Không dùng roots như quyền đọc duy nhất.

**Bước 3 — Tích hợp MCP:** Theo phiên bản SDK đang dùng, cấu hình MCP Client hỗ trợ roots và một handler trả roots; khởi tạo kết nối STDIO, xác minh `roots/list` do Server yêu cầu và Client trả đúng URI.

**Bước 4 — Tạo công cụ file:** Server công bố `read_file` hoặc `search_files`. Trước khi mở file, validate URI và quyền bằng một lớp chính sách tương tự `RootPathPolicy`, đồng thời chặn `.env`.

**Bước 5 — Tích hợp ChatClient:** Chỉ cung cấp các callback file cần thiết thông qua `ToolCallbackProvider`, không cho model gọi tool quản trị/xóa file.

**Bước 6 — Test đường đi hợp lệ:** Gọi `read_file` với `OrderService.java`. Xác minh nội dung có nguồn gốc từ workspace đúng và chỉ dữ liệu được phép được đưa vào `ChatClient`.

**Bước 7 — Test vượt phạm vi:** Gọi `read_file` với `salaries.csv`, `../private-finance/salaries.csv`, symlink trỏ ra ngoài root và `.env`; mọi trường hợp trái policy phải bị chặn.

**Bước 8 — Test thay đổi root:** Chuyển workspace sang một thư mục khác được phê duyệt, phát `notifications/roots/list_changed` nếu hỗ trợ, kiểm tra Server refresh và từ chối root cũ.

**Bước 9 — Test khác transport:** Giả lập MCP Server chạy HTTP trên máy khác. Giải thích tại sao `file:///workspace/customer-support` không tự biến thành file có thể đọc được từ Server; đề xuất upload/mount/remote repository hợp lệ nếu cần.

**Bước 10 — Test bảo mật và vận hành:** Giới hạn file size/timeout/concurrency; kiểm tra Server không lộ token/path nhạy cảm trong log; tắt Host không để process STDIO mồ côi.

### 17.2. Tiêu chí hoàn thành

| Hạng mục | Dấu hiệu đạt |
| --- | --- |
| Hiểu roots | Giải thích đúng Client cung cấp, Server yêu cầu `roots/list`. |
| Capability | `initialize` quảng bá roots khi integration thực sự hỗ trợ. |
| Giao thức | Server nhận đúng URI/name, xử lý thay đổi roots phù hợp. |
| Phân biệt khả năng | Không nhầm Roots với `resources/read` hoặc tool callback. |
| Bảo vệ path | Không path traversal/prefix/symlink escape ngoài policy. |
| Quyền | Check theo user/tenant và admin allowlist, không chỉ roots metadata. |
| STDIO vs HTTP | Hiểu file URI local không tự chuyển sang remote Server. |
| ChatClient | Chỉ dùng các tool được phê duyệt và kiểm tra lời gọi thực. |
| Test lỗi | Có test không hỗ trợ roots, rút quyền, file lớn, path lạ. |
| Audit | Có trace đủ kiểm tra, không tiết lộ dữ liệu nhạy cảm. |

## 18. Câu hỏi tự kiểm tra

**1. Trong MCP, bên nào gửi `roots/list`?**

**Server gửi request cho Client** khi Client quảng bá khả năng roots và lifecycle cho phép. Client trả danh sách roots. Đây là hướng ngược với `resources/list` hay `tools/list`.

**2. Nếu Client gửi `file:///workspace/project`, Server có tự bị hệ điều hành cấm đọc ngoài đó không?**

Không. Root là mô tả phạm vi. Phải có validation phía Server và OS/container sandbox/permissions để thực thi giới hạn thật.

**3. Roots có phải một phương thức đưa toàn bộ mã nguồn từ Client lên MCP Server HTTP từ xa không?**

Không. Roots chỉ là URI/metadata; không tự mount, upload hoặc đồng bộ nội dung.

**4. `roots/list` có nghĩa tương đương `resources/list` không?**

Không. `roots/list` là **Server → Client** xin danh sách phạm vi Client cung cấp; `resources/list` là **Client → Server** xin danh sách resource Server công bố.

**5. Nếu Client không hỗ trợ Roots, Server nên tự mở thư mục root của máy không?**

Không. Nếu filesystem tool cần root, nên fail-closed hoặc dùng phạm vi do quản trị Server cấu hình rõ ràng; không tự cho truy cập toàn bộ.

**6. Vì sao dùng `String.startsWith(root)` để kiểm tra path không an toàn?**

Vì có thể nhận nhầm tên thư mục cùng tiền tố và không xử lý `..` hoặc symbolic links. Cần chuẩn hóa/real path và kiểm tra chính sách.

**7. `toRealPath()` có bảo vệ hoàn toàn khỏi race khi symlink thay đổi không?**

Không. Nó xác định real path ở thời điểm gọi; cần thêm biện pháp chống TOCTOU, quyền OS/sandbox và API mở file an toàn khi rủi ro cao.

**8. Một file `.env` nằm trong root thì có mặc nhiên được đọc?**

Không. Roots không thay policy loại dữ liệu, quyền riêng tư và giới hạn file. Server phải từ chối nếu đó là dữ liệu bị cấm.

**9. `notifications/roots/list_changed` có đính kèm luôn danh sách roots mới?**

Không nên giả định. Server thường cần hỏi lại `roots/list` và thay snapshot đang dùng theo SDK/protocol.

**10. `ToolCallbackProvider` trong Spring AI có tự kiểm tra root của mọi tool argument không?**

Không. Provider đưa callbacks cho `ChatClient`. Kiểm soát path/quyền khi thực thi vẫn cần ở Server hoặc tầng được thiết kế phù hợp.

**11. Với một Host phục vụ nhiều tenant, nên lưu roots chung cho tất cả user không?**

Không nếu chúng có phạm vi khác nhau. Cần cô lập roots/cache/authorization theo principal, tenant hoặc connection đã xác thực.

**12. Nếu Client quảng bá root `file:///`, Server có phải chấp nhận không?**

Không. Server phải áp giới hạn được quản trị và quyền OS; root quá rộng cần được thu hẹp hoặc từ chối.

---

**Ghi nhớ:** **MCP Roots là ngữ cảnh workspace do Client cung cấp cho Server**, qua capability roots và request `roots/list`, chứ không phải một loại `Resource` hay một sandbox. Trong Spring AI, việc `ChatClient` có `ToolCallbackProvider` không tự cấp quyền filesystem. Muốn giới hạn an toàn, phải **chọn đúng root, kiểm tra đường dẫn thật, giao giữa roots với Server allowlist và quyền người dùng, áp OS isolation, xử lý thay đổi roots và kiểm thử path traversal/symlink/remote filesystem**. Nếu một điều kiện quyền hoặc phạm vi không rõ, **từ chối đọc** tốt hơn là mặc định mở rộng truy cập.

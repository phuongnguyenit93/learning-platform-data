# Quản lý đăng ký động và thông báo thay đổi danh mục khi được hỗ trợ

Khi xây dựng **MCP Server** bằng Spring AI, cách triển khai ban đầu thường là khai báo một vài phương thức `@Tool`, đưa chúng vào `ToolCallbackProvider` và để ứng dụng Spring Boot khởi động. Cách này phù hợp khi danh mục công cụ ổn định. Nhưng ở hệ thống thực tế, một công cụ có thể cần được bật sau khi dịch vụ phụ thuộc sẵn sàng, tắt khi bảo trì, thay schema khi phát hành phiên bản mới hoặc chỉ được công bố cho những Client có quyền phù hợp.

Bài học thuộc chương **Hiện thực và đăng ký công cụ phía server** trong module **SPRING_AI_MCP**. Chúng ta sẽ thiết kế **đăng ký công cụ động (dynamic tool registration)**, tìm hiểu thông báo thay đổi danh mục `notifications/tools/list_changed` khi phiên bản và triển khai hỗ trợ, rồi kiểm tra tương tác với **MCP Java SDK**, **Spring Boot Starters**, MCP Client và Spring AI `ChatClient`. Mục tiêu là để ứng dụng AI truy cập đúng tool qua hợp đồng MCP, có thể cập nhật danh mục mà không bị lệch schema, lộ quyền hoặc thực hiện nhầm công cụ đã bị thu hồi.

**Giới hạn phiên bản:** khái niệm tools và khả năng thông báo thay đổi danh sách thuộc giao thức MCP; việc thêm/xóa tool trong lúc Server chạy, cách phát notification và cách Client làm mới callback phụ thuộc **phiên bản MCP Java SDK, Spring AI Starter, transport và cấu hình thực tế**. Ví dụ Java trong bài minh họa kiến trúc registry của ứng dụng; các bước kết nối registry vào SDK được ghi rõ là pseudocode khi không có API ổn định giữa các phiên bản. Không mặc định một bean `ToolCallbackProvider` tĩnh sẽ tự cập nhật danh sách tool sau khi ứng dụng khởi động.

## 1. Hiểu sự khác nhau giữa tool tĩnh và tool động

Một MCP tool thường có **tên**, **mô tả**, **JSON Schema cho arguments**, có thể có schema đầu ra tùy phiên bản, và một **handler thực thi**. Trong MCP, Client có thể khám phá các tool qua `tools/list` rồi gọi một tool qua `tools/call`.

| Kiểu đăng ký | Cách hoạt động | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Tĩnh** | Danh sách công cụ được xây dựng lúc khởi động, giữ ổn định trong vòng đời Server | `lookup_order_status` luôn tồn tại | Bean đã được đăng ký và tool xuất hiện trong `tools/list` |
| **Động** | Danh sách có thể thêm, thay thế hoặc loại bỏ khi Server đang chạy | Chỉ bật `create_support_ticket` khi hệ thống ticket sẵn sàng | Client nhìn thấy thay đổi đúng thời điểm, tool cũ không còn được gọi |
| **Danh mục thay đổi theo phiên/người gọi** | Danh sách có thể được lọc theo capability, quyền hoặc ngữ cảnh đã xác thực | Client đọc đơn được xem tool đọc; nhân viên hỗ trợ được xem thêm tool tạo ticket | Mỗi Client chỉ thấy tool được công bố hợp lệ và Server vẫn kiểm tra quyền khi gọi |

Đăng ký tool không đồng nghĩa với cấp quyền. Dù `tools/list` đã ẩn một tool, Server vẫn phải từ chối `tools/call` trực tiếp nếu người gọi không có quyền. Ngược lại, chỉ vì danh mục được cập nhật tại Server cũng không có nghĩa một Client đang chạy đã làm mới metadata hay Spring AI `ChatClient` đã dùng callback mới.

### Khi nào cần đăng ký động?

- **Feature rollout:** phát hành tool theo nhóm người dùng hoặc nhóm Client.
- **Phụ thuộc dịch vụ:** tắt tool tạo phiếu khi hệ thống ticket bảo trì, giữ tool tra cứu đơn hàng.
- **Quản trị vận hành:** thêm tool khi cài một module nghiệp vụ mới.
- **Phân quyền:** chỉ công bố những công cụ mà một Client/phiên có thể truy cập, nếu implementation hỗ trợ danh mục theo phiên.
- **Nâng schema:** đưa vào phiên bản tool mới mà không phải khởi động lại toàn hệ thống trong một số kiến trúc.
- **Thu hồi khẩn cấp:** ngừng cho gọi một tool đang có lỗi hoặc không còn được phép hoạt động.

Không phải mọi tình huống trên đều nên giải quyết bằng thay đổi danh mục trong cùng tiến trình. Nếu starter hoặc Client thiếu hỗ trợ làm mới, **triển khai phiên bản Server mới và tái kết nối Client** có thể là cách dễ kiểm chứng hơn.

## 2. Hợp đồng MCP: hai thao tác có vai trò khác nhau

Điểm cốt lõi của cập nhật động là phân biệt **khám phá danh sách** và **thông báo danh sách có thể đã thay đổi**.

### 2.1. Danh sách thực tế đến từ `tools/list`

Client gửi request:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/list",
  "params": {}
}
```

Server có thể trả về:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "tools": [
      {
        "name": "lookup_order_status",
        "description": "Tra cứu trạng thái đơn trong phạm vi được cấp quyền",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "minLength": 1
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

Đây là phản hồi minh họa; một số phiên bản/hợp đồng có thể hỗ trợ phân trang `tools/list` bằng cursor. Nếu response có `nextCursor`, Client phải đọc hết các trang phù hợp và không suy diễn rằng trang đầu là toàn bộ danh mục.

### 2.2. Capability `listChanged` được công bố khi Server thực sự hỗ trợ

Trong quá trình `initialize`, Server có thể công bố:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-03-26",
    "capabilities": {
      "tools": {
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "1.0.0"
    }
  }
}
```

`"tools": {"listChanged": true}` thể hiện Server **tuyên bố có thể thông báo danh sách tools thay đổi**. Nó **không** tự đăng ký tool nào và không bảo đảm Client đã nhận được thông báo. Server không nên khai báo `listChanged: true` nếu thực tế không có cơ chế phát notification hợp lệ.

Mẫu trên có `protocolVersion` mang tính **minh họa theo một phiên bản cụ thể**, không phải giá trị bắt buộc cố định cho mọi ứng dụng.

### 2.3. `notifications/tools/list_changed` chỉ là tín hiệu cần làm mới

Khi danh mục công cụ của một phiên thay đổi, Server hỗ trợ khả năng này có thể gửi:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
```

Đây là **JSON-RPC notification**:

- Không có `id`; Client không gửi JSON-RPC response tương ứng với một notification.
- Không chứa bản sao đầy đủ của danh sách tool hoặc schema mới.
- Client nên thực hiện `tools/list` để lấy lại danh mục hiện hành, sau khi kiểm tra phiên/capability và lifecycle.
- Không đồng nghĩa tất cả Client đều nhận được sự kiện, đặc biệt khi kết nối đã đóng hoặc transport không còn đường nhận message.
- Không thay thế kiểm soát quyền khi Server nhận `tools/call`.

**Một thay đổi ở registry phải được nhìn thấy qua `tools/list` trước hoặc muộn nhất khi Client làm mới sau notification.** Nếu Server gửi thông báo rồi trả danh mục cũ, Client có thể tiếp tục dùng metadata lỗi thời.

## 3. Luồng cập nhật danh mục đúng kỳ vọng

```mermaid
sequenceDiagram
    participant O as Quản trị viên / cấu hình
    participant R as ToolRegistry
    participant S as MCP Server
    participant C as MCP Client
    participant H as Spring AI Host / ChatClient

    C->>S: initialize
    S-->>C: capabilities.tools.listChanged=true
    C->>S: tools/list
    S->>R: Lấy snapshot hiện tại
    R-->>S: revision 5, tool đọc đơn
    S-->>C: tools=[lookup_order_status]
    C->>H: Tạo/cập nhật tool callbacks
    O->>R: Bật create_support_ticket
    R->>R: Kiểm tra -> commit revision 6
    R-->>S: Danh mục đã thay đổi
    S-->>C: notifications/tools/list_changed
    C->>S: tools/list
    S->>R: Lấy snapshot revision 6
    R-->>S: Hai công cụ
    S-->>C: tools=[lookup_order_status, create_support_ticket]
    C->>H: Đồng bộ danh mục/callback theo cơ chế host hỗ trợ
    H->>C: tools/call(create_support_ticket) nếu được phép
    C->>S: tools/call
    S->>S: Kiểm tra đăng ký hiện tại + quyền
    S-->>C: Kết quả hoặc lỗi hợp lệ
```

**Sơ đồ thể hiện luồng mong muốn**, không phải bảo đảm rằng mọi Spring AI Client Starter tự cập nhật `ToolCallbackProvider` hoặc mọi `ChatClient` đang tồn tại tự thay đổi tool callbacks. Việc cập nhật danh sách **ở MCP Client** và việc đưa danh sách mới vào **cấu hình gọi model** là hai bước riêng phải được kiểm thử.

### Những bất biến cần giữ

1. Tool chỉ được phát hiện sau khi đã có handler sẵn sàng.
2. Khi công cụ đã bị thu hồi, request mới phải bị từ chối theo policy của Server.
3. `tools/list` trả danh mục nhất quán tại một thời điểm; không trộn schema từ nhiều lần cập nhật.
4. Nếu có thông báo thay đổi, Client làm mới để nhận trạng thái hiện hành, không tự suy ra nội dung thay đổi từ notification.
5. Quyền và tenant được kiểm tra ở **cả bước công bố khi cần** và **bước thực thi**, đặc biệt với công cụ ghi dữ liệu.
6. Mọi cập nhật, notification và yêu cầu đang chạy có cơ chế theo dõi phiên bản hoặc correlation để chẩn đoán.

## 4. Thiết kế ToolRegistry: nguồn sự thật duy nhất

Một ứng dụng có thể triển khai registry riêng để lưu trạng thái những tool đang được công bố. Đặt registry ở phía **Server** và để một lớp adapter chuyển đổi nó thành định nghĩa/handler MCP theo API của SDK đang dùng.

```mermaid
flowchart TB
    F["Feature flag / admin action<br/>Service health / deployment"] --> M["RegistryManager<br/>Validate + authorize update"]
    M --> R["ToolRegistry<br/>Atomic snapshot + revision"]
    R --> L["MCP tools/list handler<br/>Danh mục theo quyền"]
    R --> I["MCP tools/call dispatcher<br/>Kiểm tra quyền + handler"]
    R --> N["Notification coordinator<br/>list_changed nếu được hỗ trợ"]
    N --> C["MCP Client<br/>refresh tools/list"]
    L --> C
    C --> A["Spring AI host<br/>ToolCallback / ChatClient"]
```

Lớp registry nên có:

| Thành phần | Trách nhiệm |
| --- | --- |
| **ToolDefinition** | Tên ổn định, mô tả, schema, quyền yêu cầu và handler |
| **Snapshot** | Danh mục bất biến tại một thời điểm và một revision tăng dần |
| **Update API** | Đăng ký, thay thế, thu hồi có validation và quyền quản trị |
| **Dispatcher** | Chọn handler từ trạng thái được phép, xác thực arguments và principal |
| **Notification coordinator** | Thông báo cho các phiên cần làm mới sau khi cập nhật đã commit |
| **Audit/metrics** | Ghi người thay đổi, revision, số phiên được thông báo, lỗi |
| **Lifecycle manager** | Dừng đăng ký khi Server shutdown, thu hồi các handler/tài nguyên tương ứng |

Một **snapshot bất biến** giúp xử lý yêu cầu `tools/list` cùng lúc với thao tác đăng ký/xóa mà không trả danh sách bị cập nhật một nửa. Một **revision tăng dần** giúp xác định thứ tự cập nhật nội bộ, dù MCP notification chuẩn trong ví dụ không mang revision đó.

### Tên tool và hợp đồng phải có kiểm soát

- Tên tool cần duy nhất trong danh mục được công bố cho một Client/phiên. Tránh hai module cùng đăng ký `search` với schema khác nhau.
- Không dùng tên được tạo ngẫu nhiên ở mỗi lần khởi động; Client/LLM cần metadata nhất quán.
- Description phải ngắn, đúng thực tế, không chứa secret hoặc chỉ dẫn dành riêng cho nội bộ.
- `inputSchema` phải phản ánh chính xác handler; giới hạn byte, độ dài, số lượng, enum và quyền phải được Server thực thi.
- Với thay đổi phá vỡ input/output, cân nhắc tên tool mới như `lookup_order_status_v2` hoặc giai đoạn chuyển tiếp có phiên bản.

## 5. Ví dụ Java: registry với snapshot nguyên tử

Đoạn code dưới đây là **hạ tầng ứng dụng tự định nghĩa**, không sử dụng API đăng ký động cụ thể của MCP Java SDK. Nó minh họa cách thêm/bỏ tool bằng một snapshot đồng nhất, giữ revision và trả về thông tin cập nhật cho lớp phát notification.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class DynamicToolRegistry {

    public record ToolDefinition(
            String name,
            String description,
            String inputSchemaJson,
            String requiredScope,
            ToolHandler handler) {

        public ToolDefinition {
            Objects.requireNonNull(name);
            Objects.requireNonNull(description);
            Objects.requireNonNull(inputSchemaJson);
            Objects.requireNonNull(requiredScope);
            Objects.requireNonNull(handler);
            if (name.isBlank()) {
                throw new IllegalArgumentException("Tool name is required");
            }
        }
    }

    @FunctionalInterface
    public interface ToolHandler {
        Object invoke(Map<String, Object> arguments, Caller caller);
    }

    public record Caller(String tenantId, java.util.Set<String> scopes) {
        public boolean hasScope(String scope) {
            return scopes != null && scopes.contains(scope);
        }
    }

    public record Update(long revision, boolean changed) {}

    private record Snapshot(long revision,
                            Map<String, ToolDefinition> tools) {}

    private final AtomicReference<Snapshot> current =
            new AtomicReference<>(new Snapshot(0, Map.of()));

    public Update upsert(ToolDefinition tool) {
        for (;;) {
            Snapshot before = current.get();
            Map<String, ToolDefinition> copy =
                    new LinkedHashMap<>(before.tools());
            ToolDefinition previous = copy.put(tool.name(), tool);

            // Bài thực hành luôn xem upsert thành công là thay đổi.
            // Có thể thêm so sánh schema/identity nếu muốn bỏ no-op.
            Snapshot after = new Snapshot(
                    before.revision() + 1,
                    Collections.unmodifiableMap(copy));

            if (current.compareAndSet(before, after)) {
                return new Update(after.revision(), true);
            }
        }
    }

    public Update remove(String name) {
        for (;;) {
            Snapshot before = current.get();
            if (!before.tools().containsKey(name)) {
                return new Update(before.revision(), false);
            }

            Map<String, ToolDefinition> copy =
                    new LinkedHashMap<>(before.tools());
            copy.remove(name);

            Snapshot after = new Snapshot(
                    before.revision() + 1,
                    Collections.unmodifiableMap(copy));

            if (current.compareAndSet(before, after)) {
                return new Update(after.revision(), true);
            }
        }
    }

    public List<ToolDefinition> visibleTools(Caller caller) {
        Snapshot snapshot = current.get();
        List<ToolDefinition> result = new ArrayList<>();
        for (ToolDefinition tool : snapshot.tools().values()) {
            if (caller.hasScope(tool.requiredScope())) {
                result.add(tool);
            }
        }
        return List.copyOf(result);
    }

    public Object call(
            String name, Map<String, Object> args, Caller caller) {

        Snapshot snapshot = current.get();
        ToolDefinition tool = snapshot.tools().get(name);
        if (tool == null) {
            throw new IllegalArgumentException("Tool unavailable");
        }
        if (!caller.hasScope(tool.requiredScope())) {
            throw new SecurityException("Tool unavailable");
        }
        // Bước triển khai thật phải validate args theo inputSchema
        // và kiểm tra tenant/quyền tài nguyên trong handler.
        return tool.handler().invoke(args, caller);
    }

    public long revision() {
        return current.get().revision();
    }
}
```

**Những giới hạn cố ý của ví dụ:**

- `inputSchemaJson` mới chỉ là trường mô tả. Registry **chưa parse/validate JSON Schema**. Trong ứng dụng thật, phải kiểm tra schema lúc đăng ký và validate arguments trước dispatch; không dựa vào mô hình tự làm đúng.
- `Caller` là kiểu minh họa. Danh tính và scopes phải đến từ **ngữ cảnh xác thực được tin cậy**, không được lấy trực tiếp từ một argument của tool.
- `upsert` thay thế tool cùng tên; nếu thay schema phá vỡ hợp đồng, Client có thể vẫn giữ metadata cũ cho tới khi refresh.
- Đoạn code chưa gửi MCP notification và chưa có shutdown/cleanup cho tài nguyên của handler.
- `call` chọn handler từ một snapshot tại thời điểm bắt đầu. Nếu tool bị thu hồi trong khi handler đang chạy, request đã nhận có thể vẫn tiếp tục. Với thu hồi vì lý do bảo mật, cần kiểm tra quyền **ngay trước tác động phụ** và hỗ trợ cancellation khi khả thi.
- `Update.revision` phục vụ điều phối nội bộ; không nên tự thêm trường revision vào notification MCP chuẩn mà không có hợp đồng mở rộng được hai đầu chấp nhận.

Code trên giải quyết **tính nguyên tử ở cấp registry**. Nó không tự bảo đảm thứ tự của notification do nhiều thread phát song song; phần đó cần một coordinator riêng.

## 6. Kết nối registry với MCP Java SDK và Spring AI

Có hai tầng phải nối đúng: **nơi Server công bố tool** và **nơi Spring AI sử dụng tool qua Client**.

### 6.1. Trường hợp danh mục tĩnh dùng Spring AI `@Tool`

Một Spring Boot Server có thể khai báo:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    @Tool(description = "Tra cứu trạng thái đơn theo quyền người gọi")
    public String lookupOrderStatus(
            @ToolParam(description = "Mã đơn hàng") String orderId) {
        return "IN_TRANSIT"; // Chỉ là dữ liệu mẫu.
    }
}
```

Sau đó tạo `ToolCallbackProvider`:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ToolConfiguration {

    @Bean
    ToolCallbackProvider orderToolProvider() {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new OrderTools())
                .build();
    }
}
```

Đây là cách đăng ký thuận tiện cho **tool đã biết từ lúc khởi động**. Chỉ thay đổi một field của `OrderTools` hoặc thêm object mới vào danh sách nội bộ của ứng dụng **không bảo đảm** `MethodToolCallbackProvider` và MCP Server đã tái công bố schema hoặc tự gửi `list_changed`.

### 6.2. Danh mục động cần một cầu nối thực sự

Khi triển khai động, hãy kiểm tra MCP Java SDK/Starter phiên bản được khóa có hỗ trợ:

1. Thêm, thay thế hoặc xóa tool specification/handler trong Server lúc runtime.
2. Công bố `tools.listChanged` khi Server thực sự có khả năng này.
3. Gửi `notifications/tools/list_changed` tới các phiên Client hợp lệ.
4. Xử lý `tools/list` bằng snapshot mới, kể cả trường hợp danh mục được lọc theo quyền.
5. Giữ tài nguyên/transport đúng lifecycle và không phát notification sau khi session đã đóng.

Có hai cách triển khai hợp lý, tùy phiên bản:

- **SDK hỗ trợ API đăng ký động:** dùng đúng API `add/remove/update`, callback và hàm notification mà SDK công bố; không giữ một registry riêng không đồng bộ với registry SDK.
- **SDK chỉ đọc danh sách khi khởi động:** sử dụng tầng adapter Server tùy biến nhận `tools/list`/`tools/call` từ registry của ứng dụng khi SDK/Starter cho phép, hoặc chọn **khởi động lại Server/tái kết nối Client**. Không tuyên bố hỗ trợ động khi mới chỉ thêm vào một `List` Java bên ngoài.

Pseudocode mô tả luồng ở tầng thiết kế:

```text
onAdminRegisterTool(spec):
    requireAdminPermission()
    validateNameAndJsonSchema(spec)
    validateHandlerAndDependencies(spec)
    update = registry.upsert(spec)
    if update.changed:
        notificationQueue.enqueue(update.revision)

onNotificationWork(revision):
    for each activeEligibleMcpSession:
        if sessionSupportsToolListChanged(session):
            sendToolsListChangedNotificationUsingSdk(session)
        else:
            markRefreshRequiredForNextConnection(session)

onMcpToolsList(requestContext):
    principal = authenticateRequestOrSession(requestContext)
    return registry.visibleTools(principal)
           .map(toMcpToolMetadata)

onMcpToolsCall(name, args, requestContext):
    principal = authenticateRequestOrSession(requestContext)
    validateToolArgumentsAndAuthorization(name, args, principal)
    return registry.call(name, args, principal)
```

Đây là **pseudocode**, các tên `notificationQueue.enqueue`, `sendToolsListChangedNotificationUsingSdk` và `toMcpToolMetadata` **không phải API mặc định của MCP Java SDK**. Khi code thật cần dùng đúng lớp đồng bộ/bất đồng bộ và lifecycle mà phiên bản SDK cho phép.

### 6.3. Spring Boot Starter không phải cơ chế hot reload mặc định

Starter thường thực hiện auto-configuration: tạo MCP Server, transport và kết nối với các bean tool callback khi ứng dụng khởi động. Việc thay đổi bean definition tại runtime hoặc refresh một Spring context **không đồng nghĩa** Server đã gửi notification hay Client đã cập nhật metadata.

Một số khả năng phụ thuộc version gồm cách SDK nạp tool specifications, cách Server gửi notification, và cách Client adapter tạo callback. Cần ghi rõ trong tài liệu dự án:

| Câu hỏi | Cách chứng minh |
| --- | --- |
| Server có hỗ trợ runtime add/remove? | Sau đăng ký/xóa, `tools/list` thay đổi mà không restart |
| Server có phát notification? | Client thật nhận `notifications/tools/list_changed` |
| Client có làm mới tool metadata? | Sau notification, thấy request `tools/list` mới |
| Spring AI dùng tool mới? | `ChatClient` nhận callback mới theo cơ chế cụ thể và có `tools/call` thật |
| Tool bị thu hồi có dừng gọi được? | Gọi trực tiếp `tools/call` sau thu hồi bị từ chối |
| Bảo mật vẫn đúng? | Client không đủ quyền không thấy hoặc không thực thi được tool |

## 7. Phát notification sau commit, xử lý thứ tự và lỗi gửi

Việc phát notification **không nên thực hiện khi registry vẫn đang cập nhật dở**. Quy trình đúng:

1. Xác thực thao tác quản trị và kiểm tra tool/schema/handler mới.
2. Commit snapshot mới trong registry; revision tăng.
3. Đưa sự kiện thay đổi vào hàng đợi điều phối nội bộ có thứ tự.
4. Gửi `notifications/tools/list_changed` tới những session đang kết nối và tương thích.
5. Client nhận notification và làm mới bằng `tools/list`.
6. Theo dõi timeout, session đóng hoặc sự kiện bị mất; có cơ chế hội tụ lại qua refresh định kỳ/chủ động khi cần.

Một vấn đề đồng thời thường gặp:

```text
T0: revision = 10, tools = [lookup]
T1: Admin A thêm create_ticket -> revision = 11
T2: Admin B xóa create_ticket -> revision = 12
T3: Notification của revision 12 đến Client trước revision 11
T4: Client refresh tools/list -> chỉ có [lookup]
T5: Notification revision 11 đến trễ -> Client refresh thêm lần nữa
```

Đây không nhất thiết là lỗi dữ liệu, vì notification chỉ báo **danh mục có thay đổi**, không chứa nội dung và không mang revision trong payload chuẩn. Nhưng sự kiện gửi sai thứ tự có thể gây **refresh dư thừa**, tăng tải. Tốt hơn là dùng dispatcher tuần tự hoặc coalesce nhiều thay đổi thành một notification theo khoảng ngắn.

**Không coi notification là hàng đợi sự kiện nghiệp vụ bền vững.** MCP notification không phải cơ chế event sourcing; một Client bị ngắt có thể bỏ lỡ sự kiện. Client cần lấy lại danh mục hiện hành sau khi kết nối lại, và host có thể thiết lập refresh chủ động khi có bằng chứng metadata đã cũ.

### Khi nào không nên phát?

- Chưa commit được thay đổi.
- Thao tác “xóa tool” không thay đổi danh mục thực tế.
- Session đã đóng hoặc Server đang shutdown.
- Phiên không có cơ chế nhận message cần thiết, hoặc implementation không công bố `listChanged`.
- Thay đổi nội bộ không ảnh hưởng danh mục/schema/quyền của phiên đang xét; có thể coalesce hoặc bỏ gửi cho phiên đó theo thiết kế.

Nếu danh mục theo tenant khác nhau, cần cẩn trọng: thông báo cho tất cả phiên có thể làm lộ **sự kiện** về việc có tool mới, dù `tools/list` vẫn lọc quyền. Tùy yêu cầu bảo mật, chỉ thông báo cho các phiên liên quan; mọi kết quả danh mục và quyền gọi vẫn phải được kiểm tra tại Server.

## 8. Client phải làm gì khi nhận thay đổi?

Thông báo `notifications/tools/list_changed` không đưa danh sách mới cho Client. Một vòng làm mới đúng có thể gồm:

```mermaid
flowchart TD
    A["Client nhận list_changed"] --> B{"Phiên còn hoạt động<br/>và hỗ trợ refresh?"}
    B -->|Không| C["Đánh dấu stale / xử lý reconnect"]
    B -->|Có| D["Debounce/coalesce sự kiện"]
    D --> E["Gọi tools/list<br/>đọc đủ trang khi có cursor"]
    E --> F{"Kết quả hợp lệ?"}
    F -->|Không| G["Giữ trạng thái an toàn,<br/>ghi lỗi và retry có hạn"]
    F -->|Có| H["So sánh tên, schema,<br/>mô tả và quyền"]
    H --> I["Cập nhật cache/adapter<br/>cho lần gọi model kế tiếp"]
    I --> J["Gọi tools/call<br/>Server kiểm tra quyền lần nữa"]
```

Một vài lưu ý:

- **Không ghép danh mục mới vào danh mục cũ một cách mù quáng.** `tools/list` trả snapshot thực tế; công cụ không còn trong danh sách cần được bỏ khỏi phần trình bày ở Client.
- Nếu `tools/list` hỗ trợ phân trang, phải thu đủ dữ liệu mới xem danh mục là hoàn chỉnh. Đừng xóa công cụ chỉ vì nó nằm ở trang sau.
- Nếu không lấy được danh mục mới, định nghĩa chính sách **fail closed** cho công cụ nhạy cảm hoặc buộc xác minh Server trước lần gọi tiếp.
- Tool đang được model đề xuất có thể bị xóa trước `tools/call`. Server phải xử lý yêu cầu với trạng thái hiện hành, không kỳ vọng model gọi đúng theo cache cũ.
- Khi tool được đổi input schema, những tool calls model đã chuẩn bị từ metadata cũ có thể bị validation từ chối; host phải giải thích hoặc cập nhật ngữ cảnh theo policy.

### Tác động riêng tới Spring AI `ChatClient`

`ChatClient` cung cấp tool callbacks cho model theo cấu hình ứng dụng. Một `ChatClient` đã được xây với tập callback tĩnh không chắc thay đổi được chỉ vì MCP Client refresh `tools/list`. Các cách triển khai cần đánh giá gồm:

1. **Provider cập nhật động được phiên bản hỗ trợ:** xác minh callback mới xuất hiện trong lời gọi model ở lượt tiếp theo.
2. **Xây lại cấu hình cho lượt chat tiếp theo:** lấy tập callback mới từ MCP Client/adapter và cung cấp cho từng request bằng API phù hợp.
3. **Tái khởi tạo MCP Client hoặc ChatClient ở điểm kiểm soát:** dùng khi Starter không hỗ trợ refresh runtime; cần xử lý hội thoại và các lời gọi đang chạy.

Hãy kiểm thử **một phiên hội thoại đang tồn tại** và **một phiên mới**. Một số ứng dụng chỉ đồng bộ metadata khi tạo session; nếu vậy phải mô tả rõ giới hạn này cho người sử dụng.

## 9. Đồng thời: thêm/xóa tool khi `tools/call` đang chạy

Dynamic registry là vấn đề quản lý **trạng thái và tác động phụ**, không chỉ là thay đổi danh sách trong UI.

Giả sử có tình huống:

```text
T0: Client gọi create_support_ticket(requestId="req-19").
T1: Server xác thực quyền và bắt đầu tạo ticket.
T2: Admin vô hiệu hóa tool create_support_ticket.
T3: Client khác gọi lại create_support_ticket.
T4: Lời gọi ở T0 commit ticket rồi chuẩn bị gửi kết quả.
```

Thiết kế mong muốn:

- Request đến **sau khi thu hồi có hiệu lực** như T3 phải bị từ chối.
- Request đã bắt đầu như T0 được xử lý theo chính sách **drain** hoặc **cancel** của Server; không mặc định xóa handler là đã rollback thao tác.
- Với tool ghi, cần bảo đảm **idempotency**, transaction và kiểm tra quyền tại điểm tác động phụ phù hợp.
- Nếu response bị mất, Client không biết liệu ticket đã tạo hay chưa. Không thử lại với khóa mới.
- Nếu thu hồi do **sự cố bảo mật nghiêm trọng**, cần chặn cả yêu cầu đang chạy trước tác động phụ khi có thể; có thể hủy và đánh dấu trạng thái chưa xác định nếu backend đã thực hiện một phần.

### Các chiến lược thu hồi

| Chiến lược | Cách hoạt động | Trường hợp phù hợp |
| --- | --- | --- |
| **Graceful drain** | Dừng nhận call mới, chờ số in-flight về 0 rồi giải phóng handler | Bảo trì, chuyển phiên bản bình thường |
| **Immediate reject + cooperative cancellation** | Từ chối call mới và phát tín hiệu hủy call đang chạy | Thu hồi khẩn, nhưng không bảo đảm rollback |
| **Versioned coexistence** | Giữ `tool_v1` và `tool_v2` trong giai đoạn chuyển đổi | Thay schema phá vỡ hợp đồng |
| **Restart và reconnect** | Dừng Server có kiểm soát rồi khởi động danh mục mới | SDK/Starter không hỗ trợ registry động |

Để hỗ trợ drain, có thể dùng bộ đếm in-flight theo tên tool và một trạng thái `ACTIVE`/`QUIESCING`/`REMOVED` do ứng dụng sở hữu. Phải phối hợp nguyên tử bước **chấp nhận call và tăng bộ đếm** với bước chuyển sang `QUIESCING`; chỉ kiểm tra boolean rồi tăng count riêng rẽ có thể gây race.

**Tránh deadlock:** không đóng Spring ApplicationContext đồng bộ ngay trong handler của tool đang được framework chờ trả kết quả. Dùng bộ điều phối lifecycle phù hợp, deadline và shutdown từ tầng có quyền sở hữu.

## 10. Bảo mật: danh sách tool và quyền thực thi

Một danh sách tool có thể chứa tên và mô tả tiết lộ chức năng nội bộ. Nếu MCP Server phục vụ nhiều tenant hoặc nhiều role, cần thiết kế **tool discovery policy** cùng **execution policy**.

Ví dụ quyền:

| Principal giả lập | `lookup_order_status` | `create_support_ticket` | `admin_disable_tool` |
| --- | --- | --- | --- |
| `alice` — tenant `alpha`, `orders:read` | Có | Không | Không |
| `ops-alpha` — `orders:read`, `tickets:write` | Có | Có | Không |
| `platform-admin` — quyền quản trị tool | Theo quyền nghiệp vụ được cấp riêng | Theo quyền nghiệp vụ được cấp riêng | Có quyền quản trị khi được xác thực |

**Không** coi việc có quyền quản trị danh mục là quyền tự động đọc/sửa dữ liệu nghiệp vụ. Điều khiển bật/tắt tool nên đi qua kênh quản trị được xác thực/kiểm toán, không đặt mặc định thành một MCP tool ai cũng có thể yêu cầu model gọi.

Các nguyên tắc:

1. Lấy tenant và scope từ danh tính được xác thực bởi Server/gateway. Không tin `tenantId` do model đưa vào tool arguments.
2. Lọc danh sách ở `tools/list` nếu policy hoặc implementation hỗ trợ; vẫn kiểm tra quyền **mỗi lần** `tools/call`.
3. Quyền có thể thay đổi mà registry chung không thay đổi; Client cần cách refresh hoặc reinitialize thích hợp, không mặc định chỉ dựa vào notification của registry.
4. Không lưu schema có secret, token, URL nội bộ nhạy cảm hay mô tả chứa dữ liệu khách hàng.
5. Quản trị cập nhật tool phải có audit trail: ai thực hiện, khi nào, vì sao, revision nào, policy nào.
6. Công cụ được load từ plugin ngoài phải được kiểm định source, schema, hành vi và quyền trước khi công bố; metadata trả về cho LLM là dữ liệu có thể bị lợi dụng để chèn chỉ dẫn.

### Chú ý khi Server phục vụ nhiều Client

Trong STDIO, một Server thường chạy dưới tiến trình con gắn với một host. Trong Streamable HTTP, một Server có thể phục vụ nhiều phiên với quyền khác nhau. Vì vậy, danh mục động có thể cần được lọc theo **từng phiên**; không dùng cache danh sách tool của tenant `alpha` cho tenant `beta`.

Nếu thay đổi schema cho một tool toàn cục, thông báo cập nhật nên hướng tới các phiên liên quan. Nếu chỉ thay đổi role của một principal, cần có cơ chế vô hiệu metadata cũ hoặc dựa vào việc tái xác thực ở request mới. Đừng coi `listChanged` là hệ thống phân quyền hoàn chỉnh.

## 11. STDIO và HTTP ảnh hưởng đến thông báo thế nào?

| Thuộc tính | STDIO | Streamable HTTP | HTTP+SSE legacy |
| --- | --- | --- | --- |
| Kênh trao đổi | `stdin/stdout` của process | HTTP POST; JSON hoặc SSE response; GET SSE tùy hỗ trợ | GET SSE + POST message endpoint riêng |
| Gửi notification từ Server | Qua transport khi session còn sống và SDK hỗ trợ | Phụ thuộc luồng Server→Client hợp lệ của spec/SDK và lifecycle | Theo SSE và cơ chế phiên legacy |
| Số phiên phổ biến | Thường một host gắn một subprocess | Có thể nhiều phiên/client | Theo implementation cũ |
| Rủi ro mất thông báo | Host đóng stdin, process chết, EOF | Proxy/stream đứt, session hết hạn, reconnect | SSE ngắt, endpoint/session bị lỗi |
| Cách khôi phục | Khởi tạo lại và gọi `tools/list` | Reinitialize/refresh theo contract và version | Reconnect legacy theo SDK và gọi lại danh mục |
| Log chẩn đoán | Gửi log thường qua `stderr`, không làm nhiễu `stdout` | Quan sát HTTP status, headers, SSE, JSON-RPC | Quan sát GET SSE và POST message |
| Nguy cơ hiểu sai | Tưởng đổi List Java là Client biết ngay | Tưởng HTTP hỗ trợ mọi notification không cần stream | Tưởng sự kiện SSE là list_changed mặc định |

**Capability của MCP không đồng nghĩa với tính năng transport đã được triển khai.** Ví dụ một Server HTTP công bố `tools.listChanged=true` nhưng không có đường phát notification phù hợp đến Client là cấu hình/hành vi cần sửa, hoặc phải bỏ công bố khả năng cho tới khi thực sự hỗ trợ.

Khi Client **không** hỗ trợ nghe hoặc phản ứng với notification, cách thực dụng là refresh tool catalog ở điểm lifecycle đã xác định (kết nối lại, khởi tạo session mới, hoặc yêu cầu người dùng), đồng thời Server vẫn phải bảo vệ các call với danh mục cũ.

## 12. Phân biệt thông báo và lỗi trong quá trình đổi tool

Một số trạng thái dễ bị gộp chung:

| Hiện tượng | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| Server phát `notifications/tools/list_changed` | Danh mục có thể đã thay đổi | Gọi lại `tools/list`; không chờ JSON-RPC response của notification |
| Client gọi tool bị xóa, Server trả JSON-RPC `error` | Request bị từ chối ở mức protocol/dispatch theo contract | Đối chiếu tên tool và danh mục mới |
| Tool vẫn tồn tại nhưng handler trả `result.isError=true` | Công cụ thực thi thất bại có kiểm soát | Áp dụng mã lỗi nghiệp vụ/retry policy |
| Client mất kết nối trước khi nhận notification | Transport/lifecycle failure | Tái kết nối và khám phá lại |
| `tools/list` trả danh mục rỗng | Có thể không có tool, hoặc quyền/đăng ký sai | Kiểm tra capability, principal và registry |
| Client có metadata cũ nhưng gọi tool mới không được | Cache/adapter chưa refresh hoặc Server chặn quyền | Làm mới schema, kiểm tra quyền và revision |
| Đăng ký tool mới lỗi do schema sai | Update chưa được commit | Không phát notification; báo lỗi quản trị có cấu trúc |
| Registry đã thay đổi nhưng gửi notification thất bại | Trạng thái Server đúng, Client có thể stale | Log, giám sát, refresh qua reconnect; không rollback mù |

Đối với lỗi tool không tồn tại, không nên gán một **mã JSON-RPC cụ thể** cho mọi Server nếu không có bằng chứng từ phiên bản SDK. JSON-RPC chuẩn có các mã như `-32601` cho **method không tồn tại** và `-32602` cho **tham số không hợp lệ**, nhưng một tên tool không tồn tại bên trong `tools/call` là tình huống cần xử lý theo contract MCP/SDK thực tế.

Thông báo thay đổi không tự bảo đảm thứ tự thực thi tool đã gọi. Một Client có thể đã đưa tool cũ cho LLM trước khi notification tới; Server là nơi quyết định call đó có được chạy tiếp hay không.

## 13. Quan sát và kiểm thử việc thay đổi danh mục

Nên ghi những sự kiện vận hành sau theo định dạng có cấu trúc:

```text
registry_update_requested
registry_update_rejected
registry_revision_committed
tool_catalog_notification_queued
tool_catalog_notification_sent
tool_catalog_notification_failed
client_catalog_refresh_started
client_catalog_refresh_succeeded
client_catalog_refresh_failed
tool_call_rejected_unavailable
tool_call_denied_unauthorized
tool_call_completed
```

Mỗi sự kiện có thể kèm `timestamp`, `serverInstance`, `revision` nội bộ, `sessionId` đã được ẩn nếu nhạy cảm, tên tool, correlation ID và outcome. Không ghi token, mật khẩu, toàn bộ arguments chứa dữ liệu cá nhân hoặc nội dung resource nhạy cảm.

### Ma trận kiểm thử

| Test ID | Tình huống | Kỳ vọng PASS |
| --- | --- | --- |
| `REG-01` | Khởi động với một tool mặc định | `tools/list` có `lookup_order_status`, schema đúng |
| `REG-02` | Thêm tool khi Server đang chạy | `tools/list` xuất hiện tool mới, không restart |
| `REG-03` | Xóa tool đang có | `tools/list` không còn tool đó; call mới bị từ chối |
| `REG-04` | Thêm tool trùng tên/schema khác | Bị chặn theo policy hoặc update rõ ràng; không có hai định nghĩa xung đột |
| `REG-05` | Tool mới có JSON Schema không hợp lệ | Không commit registry và không phát thông báo thay đổi |
| `REG-06` | Hai cập nhật đồng thời | Snapshot nhất quán; revision không mất thay đổi |
| `REG-07` | Thay đổi cùng tên qua nhiều revision | Catalog cuối cùng có một schema xác định |
| `NOTIF-01` | Server công bố `listChanged=true` | Client nhận notification khi catalog thay đổi |
| `NOTIF-02` | Client nhận notification | Client gọi lại `tools/list` và đồng bộ danh mục |
| `NOTIF-03` | Nhiều cập nhật liên tiếp | Client cuối cùng nhìn thấy trạng thái mới, không lặp vô hạn |
| `NOTIF-04` | Session ngắt trong lúc gửi notification | Server không treo; Client reconnect rồi refresh |
| `NOTIF-05` | Server không hỗ trợ listChanged | Không công bố capability sai; có phương án refresh/reconnect |
| `NOTIF-06` | Tool đổi metadata nhưng handler giữ tên | Client nhận schema/mô tả mới sau refresh |
| `AUTH-01` | `alice` không có `tickets:write` | Không thấy hoặc không gọi được `create_support_ticket` theo policy |
| `AUTH-02` | `ops-alpha` có `tickets:write` | Thấy và gọi được tool trong tenant `alpha` |
| `AUTH-03` | Client giả mạo tên tool bị ẩn | Server kiểm tra quyền và từ chối |
| `AUTH-04` | Role bị thu hồi trong phiên | Call sau thu hồi bị chặn dù Client giữ metadata cũ |
| `AUTH-05` | Hai tenant cùng kết nối HTTP | Không chia sẻ metadata/quyền sai tenant |
| `CALL-01` | Tool bị xóa khi một call chỉ đọc đang chạy | Call đã nhận được xử lý theo chính sách drain/cancel |
| `CALL-02` | Tool ghi bị thu hồi khi đang commit | Không tạo tác động phụ trùng; trạng thái được xác minh |
| `CALL-03` | Model đề xuất tool theo metadata cũ | Server từ chối an toàn, host làm mới khi phù hợp |
| `CHAT-01` | Thêm tool và hỏi bằng `ChatClient` | Có bằng chứng callback mới được model gọi |
| `CHAT-02` | Xóa tool rồi hỏi bằng `ChatClient` | Tool đã xóa không còn được host quảng bá hoặc call bị từ chối |
| `TRANS-01` | STDIO process disconnect | Client khởi tạo lại, danh mục mới đúng |
| `TRANS-02` | HTTP stream/session ngắt | Client phục hồi theo version và làm mới catalog |
| `COMP-01` | Upgrade SDK/Starter | Luồng đăng ký/notification/refresh vẫn đáp ứng test |
| `SHUT-01` | Server shutdown khi còn hàng đợi notification | Không gửi vào session đã đóng, không rò thread/tài nguyên |

Nếu implementation **không** có hỗ trợ runtime add/remove, đừng đánh dấu `REG-02`/`REG-03` là PASS khi chỉ cập nhật một registry bên ngoài SDK. Hãy ghi rõ **N/A — SDK/Starter không cung cấp API runtime theo thiết kế hiện tại**, và kiểm chứng lựa chọn thay thế là **restart/reconnect**. Nếu đề bài bắt buộc cập nhật động không restart, N/A nghĩa là **chưa đạt yêu cầu**.

### Phép thử song song tối thiểu

Một tình huống có giá trị là tạo các luồng:

```text
Worker A: gọi tools/list 100 lần.
Worker B: thêm và bỏ một tool theo 20 revision.
Worker C: gọi tools/call vào tool vừa bị bỏ.
Worker D: nhận list_changed, refresh tools/list.
```

Kết quả cần quan sát:

- Không có response `tools/list` bị lỗi cấu trúc JSON.
- Không có hai tool trùng tên trong cùng snapshot.
- Tool đã bị xóa không nhận thêm request mới sau mốc thu hồi có hiệu lực.
- Client cuối cùng hội tụ về danh sách hiện hành.
- Không có data race, deadlock hoặc lỗi concurrent modification.
- Những lời gọi đang chạy được xử lý theo policy đã công bố.
- Log xác định được revision gây thay đổi và lý do từ chối call.

Mốc “sau khi thu hồi có hiệu lực” phải được xác định rõ, chẳng hạn khi snapshot mới đã commit; các yêu cầu chạy đồng thời tại ranh giới này được quyết định bằng chính sách nhận request của dispatcher.

## 14. Bài thực hành hoàn chỉnh: bật/tắt tool tạo phiếu

Giả sử Server ban đầu chỉ công bố `lookup_order_status` cho người dùng có `orders:read`. Hệ thống ticket đã sẵn sàng và đội vận hành muốn bật `create_support_ticket` cho `ops-alpha` có `tickets:write`.

**Bước 1 — Thiết lập baseline:** Client kết nối MCP, gọi `initialize` và `tools/list`, ghi tên, input schema và capability `listChanged` thực tế.

**Bước 2 — Đăng ký tool:** Server xác thực yêu cầu quản trị, kiểm tra schema tool mới, endpoint backend và chính sách idempotency, rồi commit snapshot mới.

**Bước 3 — Phát thay đổi khi được hỗ trợ:** Nếu Server và transport hỗ trợ, coordinator phát `notifications/tools/list_changed` tới những phiên liên quan. Nếu không, sử dụng cơ chế refresh/reconnect được thiết kế trước.

**Bước 4 — Làm mới Client:** Client nhận thông báo, truy vấn `tools/list` và xây lại tập công cụ dùng cho `ChatClient` theo cơ chế của phiên bản ứng dụng. Người dùng `alice` vẫn không có quyền tạo ticket.

**Bước 5 — Gọi tool:** `ops-alpha` yêu cầu tạo ticket với `requestId` do host quản lý, được xác nhận theo policy. MCP Server xác thực quyền, argument và idempotency trước khi ghi.

**Bước 6 — Thu hồi:** Admin tắt tool. Server commit snapshot mới; call mới bị chặn, call đang chạy được drain/hủy theo loại thao tác. Client nhận tín hiệu làm mới khi có hỗ trợ.

**Bước 7 — Xác minh:** `tools/list` không còn công cụ đối với phiên tương ứng; gọi trực tiếp tool cũ phải bị từ chối. `ChatClient` không được tiếp tục thực thi thành công công cụ bị thu hồi chỉ vì metadata đã cache.

### Phiếu nghiệm thu

```markdown
# Dynamic MCP Tool Catalog — Acceptance Report

Environment:
Spring Boot version:
Spring AI version:
MCP Java SDK version:
Negotiated MCP protocol version:
Transport / endpoint:
Tool catalog implementation:
Supports dynamic add/remove: YES / NO
Advertised tools.listChanged: true / false
Client refresh strategy:
ChatClient callback refresh strategy:
Authorization policy:

| Group | Test IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| Registry | REG-01..REG-07 | | |
| Notification | NOTIF-01..NOTIF-06 | | |
| Authorization | AUTH-01..AUTH-05 | | |
| In-flight calls | CALL-01..CALL-03 | | |
| Chat integration | CHAT-01..CHAT-02 | | |
| Transport | TRANS-01..TRANS-02 | | |
| Compatibility | COMP-01 | | |
| Shutdown | SHUT-01 | | |

Evidence:
- Before/after tools/list responses:
- Received list_changed notification:
- Client refresh trace:
- ToolCallback/ChatClient invocation trace:
- Registry revision and audit event:
- Unauthorized-call rejection:
- In-flight outcome and idempotency result:

Decision: COMPLETED / NEEDS_WORK
```

Những test không phù hợp với phiên bản SDK phải được ghi rõ lý do; không dùng “không hỗ trợ” để che một yêu cầu bắt buộc của bài thực hành. Nếu mục tiêu là **đăng ký động có thông báo**, cần bằng chứng cập nhật tại runtime, notification đã tới Client và `ChatClient` đã sử dụng danh mục mới.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Thêm vào một `List<ToolCallback>` Java và cho rằng MCP đã biết | `tools/list` vẫn trả catalog cũ | Kết nối đúng registry/SDK runtime API hoặc restart |
| Khai báo `listChanged=true` mà không phát notification | Client giữ metadata cũ | Chỉ công bố khi tính năng thực sự hoạt động |
| Gửi `list_changed` trước khi commit | Client refresh nhận danh mục cũ | Commit snapshot trước, rồi phát |
| Gửi nguyên danh sách tools trong notification chuẩn | Client không xử lý payload tùy biến, tạo hiểu lầm protocol | Chỉ gửi tín hiệu và gọi lại `tools/list` |
| Xóa tool nhưng để handler tiếp tục nhận call mới | Tool bị thu hồi vẫn được dùng | Cùng nguồn sự thật cho discovery và dispatch |
| Chỉ ẩn tool khỏi danh sách | Người gọi tự gửi `tools/call` vẫn có thể thực thi | Kiểm tra authorization ở handler |
| Thay input schema mà không quản lý compatibility | Client/LLM dùng arguments cũ | Version tool, kiểm thử và refresh metadata |
| Xóa handler ngay khi đang có call ghi | Giao dịch có thể ở trạng thái không xác định | Drain/cancel với deadline, transaction và idempotency |
| Cho toàn bộ phiên HTTP dùng chung cache metadata theo tenant đầu tiên | Lộ tool hoặc quyền tenant | Lọc theo principal/session và kiểm tra tại call |
| Coi SSE ngắt là chắc chắn mất notification vĩnh viễn | Client bị kẹt catalog cũ | Reconnect và truy vấn `tools/list` để hội tụ |
| Tưởng `ChatClient` tự refresh theo MCP Client | Model vẫn thấy tool cũ hoặc không thấy tool mới | Kiểm chứng callback provider và cấu hình từng lần gọi |

## 16. Câu hỏi tự kiểm tra

1. `tools/list` và `notifications/tools/list_changed` có vai trò khác nhau như thế nào?
2. Vì sao notification chuẩn không nên được xem như một danh sách tool mới đầy đủ?
3. Khi Server công bố `tools.listChanged=true`, bạn cần quan sát điều gì để chứng minh tính năng thật sự hoạt động?
4. Vì sao snapshot bất biến giúp `tools/list` nhất quán khi một thread khác cập nhật registry?
5. Nếu hai admin cập nhật đồng thời, làm thế nào để tránh mất thay đổi và thông báo sai thứ tự?
6. Một Client đã cache schema cũ gọi tool vừa bị xóa. Server và host nên xử lý thế nào?
7. Vì sao `@Tool` và `MethodToolCallbackProvider` không tự bảo đảm hot reload runtime?
8. Khi tool bị thu hồi trong lúc một giao dịch ghi đang commit, tại sao không thể mặc định rollback thành công?
9. Cần kiểm tra quyền ở đâu khi danh mục tool thay đổi theo tenant?
10. Lỗi EOF trên STDIO và lỗi `result.isError=true` trong tool có gì khác nhau?
11. Khi Client HTTP bỏ lỡ `list_changed` vì ngắt stream, làm thế nào để nhận danh mục hiện hành?
12. Những bằng chứng nào chứng minh `ChatClient` thật sự nhận tool mới và dừng dùng tool bị thu hồi?

**Ghi nhớ:** **đăng ký tool động** là thay đổi nguồn sự thật về tên, schema và handler của MCP Server; **`notifications/tools/list_changed`** là tín hiệu để Client lấy lại danh sách qua **`tools/list`**, khi phiên và implementation hỗ trợ. Spring AI `ChatClient` chỉ sử dụng danh mục mới khi ứng dụng thực sự cập nhật tool callbacks theo lifecycle phù hợp. Với mọi transport, Server vẫn phải kiểm soát quyền, concurrency, lời gọi đang chạy và lỗi trước khi có thể coi thay đổi danh mục là hoàn thành an toàn.

# Tái sử dụng @Tool và ToolCallback qua cơ chế chuyển đổi được hỗ trợ

Trong chương **Hiện thực và đăng ký công cụ phía server** của module **SPRING_AI_MCP**, chúng ta tìm hiểu cách tái sử dụng công cụ đã có trong ứng dụng Spring AI để **công bố thành MCP tools**. Ý tưởng trung tâm là: một phương thức Java được đánh dấu `@Tool` có thể được Spring AI chuyển thành `ToolCallback`; một `ToolCallback` đã được xây dựng sẵn cũng có thể được đăng ký cho MCP Server bằng cơ chế mà starter hỗ trợ. Nhờ vậy, cùng logic nghiệp vụ có thể phục vụ ứng dụng Java nội bộ và MCP Client qua một hợp đồng tools thống nhất.

**Model Context Protocol (MCP)** cho phép ứng dụng AI khám phá và gọi tools, đọc resources, lấy prompts từ server qua các phương thức tiêu chuẩn. Khi một ứng dụng host tích hợp **MCP Client** với **`ChatClient`**, mô hình có thể đề xuất gọi tool, nhưng chính ứng dụng và server phải kiểm tra đối số, quyền truy cập và trạng thái nghiệp vụ. Trong bài này, ta tập trung vào **tầng công cụ phía MCP Server**, đặc biệt là đường đi `@Tool → ToolCallback → ToolCallbackProvider → MCP tool`, cách tránh đăng ký trùng và cách xác minh kết quả chuyển đổi.

> **Phạm vi triển khai:** Ví dụ Java dựa trên các API quen thuộc của **Spring AI 1.x**, gồm `@Tool`, `@ToolParam`, `ToolCallback` và `MethodToolCallbackProvider`. Tên starter, cách tự động đăng ký, chữ ký `FunctionToolCallback` hoặc cấu hình server có thể thay đổi theo Spring AI và MCP Java SDK. Hãy đối chiếu bộ dependency đang sử dụng, rồi **kiểm chứng `tools/list` và `tools/call` trên server thật**. Các dữ liệu đơn hàng trong bài đều là dữ liệu giả lập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **`@Tool`**, **`ToolCallback`**, **`ToolCallbackProvider`**, **MCP tool specification** và **MCP protocol handler**.
2. Giải thích cơ chế chuyển đổi công cụ Spring AI sang hợp đồng MCP, gồm tên, mô tả, `inputSchema`, tham số và kết quả.
3. Tạo `@Tool` trong một service Java, đăng ký bằng `MethodToolCallbackProvider`, rồi công bố qua MCP Server.
4. Tái sử dụng một `ToolCallback` được xây dựng trước, thay vì viết lại logic nghiệp vụ thành một handler MCP mới.
5. Chọn phạm vi công cụ được công bố, tránh trùng tên, tránh đăng ký lặp và không để mô hình nhìn thấy tool ngoài quyền.
6. Phân biệt lỗi chuyển đổi/ánh xạ, lỗi giao thức JSON-RPC, lỗi thực thi tool và lỗi backend.
7. Kiểm tra cơ chế đăng ký trên `stdio` hoặc Streamable HTTP, rồi sử dụng công cụ qua một MCP Client và `ChatClient`.
8. Thiết kế kiểm thử, quản lý thay đổi phiên bản và bảo vệ các thao tác có tác dụng phụ.

## 2. Vì sao cần tái sử dụng công cụ?

Trước khi áp dụng MCP, nhiều ứng dụng Spring AI đã có những phương thức như `lookup_order`, `calculate_shipping` hoặc `check_inventory` được khai báo bằng `@Tool` để model gọi trực tiếp. Khi triển khai một MCP Server, nếu viết lại từng phương thức thành handler JSON-RPC riêng, đội phát triển sẽ phải duy trì hai cách gọi, hai bộ kiểm tra dữ liệu và hai định nghĩa schema.

Thay vào đó, Spring AI cung cấp hệ thống **tool callbacks**: cách biểu diễn công cụ độc lập tương đối với cách công cụ được sử dụng. Khi starter MCP Server hỗ trợ đăng ký `ToolCallbackProvider`, nó có thể lấy callbacks, chuyển metadata thành danh mục MCP và chuyển lời gọi `tools/call` về callback tương ứng.

```mermaid
flowchart LR
    A[Đối tượng Java có @Tool] --> B[MethodToolCallbackProvider]
    B --> C[ToolCallback]
    D[ToolCallback đã có sẵn] --> P[ToolCallbackProvider]
    C --> P
    P --> E[Spring AI MCP Server integration]
    E --> F[MCP tools/list và tools/call]
    F <-->|stdio hoặc HTTP| G[MCP Client]
    G --> H[Ứng dụng host / ChatClient]
```

**“Tái sử dụng” có hai nghĩa quan trọng:**

- **Tái sử dụng code nghiệp vụ:** hai cách cung cấp công cụ cùng gọi một service chứa validation và quy tắc nghiệp vụ; tránh nhân bản logic.
- **Tái sử dụng đối tượng callback:** có thể chuyển một `ToolCallback` đã được tạo trong Spring AI vào tập callbacks xuất qua MCP Server, nếu starter/cơ chế đăng ký đang dùng hỗ trợ.

Cơ chế chuyển đổi chỉ đảm nhận **mô tả và điều phối lời gọi công cụ**. Nó không làm mất đi trách nhiệm bảo mật, xác thực, quản lý transaction và kiểm soát lỗi ở backend.

## 3. Các khái niệm trong đường chuyển đổi

| Khái niệm | Vai trò | Đối tượng thường thấy |
|---|---|---|
| `@Tool` | Đánh dấu phương thức Java là công cụ; khai báo tên/mô tả theo annotation | `OrderTools.lookupOrder(...)` |
| `@ToolParam` | Bổ sung metadata cho tham số và tình trạng bắt buộc | `@ToolParam(description = "...")` |
| `ToolCallback` | Đại diện có thể thực thi của công cụ với định nghĩa và cách gọi | Callback do Spring AI tạo hoặc callback tự xây dựng |
| `ToolCallbackProvider` | Cung cấp một tập `ToolCallback` cho hệ thống khác sử dụng | `getToolCallbacks()` |
| `MethodToolCallbackProvider` | Tạo callbacks từ các phương thức `@Tool` trên đối tượng Java | `builder().toolObjects(...).build()` |
| MCP tool definition | Thông tin client thấy khi gọi `tools/list` | `name`, `description`, `inputSchema` |
| MCP tool invocation | Lời gọi từ MCP Client tới server | `tools/call` với `name` và `arguments` |
| Spring AI MCP Server integration | Cầu nối callback và MCP handler; đăng ký tool với server runtime | Starter MCP Server tương thích |

Một `ToolCallback` thường cung cấp một **tool definition** (tên, mô tả, JSON Schema đầu vào) và cơ chế **gọi tool**. `ToolCallbackProvider` thu thập các callback để hệ thống gọi công cụ có thể khám phá và dùng chúng. Khi Spring AI MCP Server integration được bật, callback được ánh xạ sang **khả năng tools của MCP Server**.

Điểm khác biệt cần nhớ:

- `@Tool` **không tự động là một MCP endpoint**. Nó chỉ đánh dấu phương thức Java.
- `ToolCallback` **không phải JSON-RPC request**. Đó là đối tượng gọi công cụ trong ứng dụng Spring AI.
- `ToolCallbackProvider` **không phải MCP Client**. Nó cung cấp callback nội bộ; MCP Client là thành phần duy trì kết nối tới server khác.
- `tools/list` chỉ **liệt kê công cụ**; `tools/call` mới **thực hiện một công cụ**.
- **Resources** và **prompts** là hai khả năng MCP khác; chúng không được tạo tự động từ `@Tool`.

## 4. Đường đi từ phương thức Java tới một MCP tool

Giả sử server công bố `lookup_order`. Các bước phổ biến:

1. Lập trình viên viết một lớp Java có phương thức `@Tool`.
2. `MethodToolCallbackProvider` duyệt các phương thức được hỗ trợ và tạo `ToolCallback` tương ứng.
3. `ToolCallback` giữ định nghĩa công cụ và có khả năng gọi phương thức Java với đối số đã được chuyển đổi.
4. MCP Server starter thu thập provider/callback đã đăng ký theo cơ chế của phiên bản Spring AI đang dùng.
5. Cầu nối Spring AI/MCP chuyển tên, mô tả và schema của callback thành định nghĩa MCP tool.
6. Client gọi `tools/list` và nhận định nghĩa; khi gọi `tools/call`, server tìm tool theo tên và thực thi callback tương ứng.
7. Kết quả hoặc lỗi thực thi được chuyển về hình dạng phản hồi MCP thích hợp.

```mermaid
sequenceDiagram
    participant Client as MCP Client
    participant Server as MCP Server runtime
    participant Adapter as Spring AI tool bridge
    participant Callback as ToolCallback
    participant Service as OrderService

    Client->>Server: tools/list
    Server->>Adapter: Danh mục callbacks
    Adapter-->>Server: name, description, inputSchema
    Server-->>Client: MCP tool definitions
    Client->>Server: tools/call(lookup_order, arguments)
    Server->>Adapter: Dispatch theo tên tool
    Adapter->>Callback: Gọi callback với đầu vào
    Callback->>Service: lookupOrder(orderId)
    Service-->>Callback: Kết quả nghiệp vụ
    Callback-->>Adapter: Kết quả công cụ
    Adapter-->>Server: Nội dung MCP tool result
    Server-->>Client: JSON-RPC result / lỗi
```

**Không phải tự viết bộ chuyển JSON-RPC** khi sử dụng starter và cầu nối chính thức đã hỗ trợ. Việc tự ánh xạ JSON-RPC, session hoặc transport chỉ cần khi tích hợp đặc biệt ngoài các khả năng có sẵn và đã được kiểm thử.

## 5. Chuẩn bị một service nghiệp vụ dùng lại được

Thiết kế nghiệp vụ bên ngoài lớp adapter MCP để có thể thử độc lập. Ví dụ Java sau dùng dữ liệu giả:

```java
package example.orders;

import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final Map<String, String> statuses = Map.of(
        "DH-1001", "DELIVERED",
        "DH-1002", "IN_TRANSIT"
    );

    public OrderStatus findStatus(String orderId) {
        if (orderId == null || !orderId.matches("^DH-[0-9]{4}$")) {
            throw new IllegalArgumentException(
                "Mã đơn phải có dạng DH-1001"
            );
        }

        String status = statuses.get(orderId);
        return new OrderStatus(
            orderId,
            status == null ? "NOT_FOUND" : status
        );
    }

    public record OrderStatus(String orderId, String status) {}
}
```

Ví dụ giữ **validation tối thiểu trong service**, cho phép sử dụng lại ở một REST controller, một công cụ Spring AI nội bộ hoặc một MCP Server. Dữ liệu giả không chứa thông tin cá nhân; trong production, service cần lấy principal/tenant đã được xác thực và kiểm tra quyền đối với mỗi đơn hàng.

Nếu trong kiến trúc thật `OrderService` có JDBC/HTTP client, cần cấu hình timeout, transaction và kiểm soát tài nguyên ngay tại service. Một `ToolCallback` không tự biến lệnh blocking thành non-blocking.

## 6. Khai báo công cụ bằng @Tool

Tạo lớp giao tiếp công cụ riêng để mô tả cách model/MCP Client được sử dụng service:

```java
package example.orders;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(
        name = "lookup_order",
        description = "Tra cứu trạng thái đơn hàng theo mã; chỉ đọc"
    )
    public OrderService.OrderStatus lookupOrder(
        @ToolParam(description = "Mã đơn dạng DH-1001")
        String orderId
    ) {
        return orderService.findStatus(orderId);
    }
}
```

Các điểm thiết kế:

- `name` nên mô tả một hành động cụ thể và **duy nhất** trong phạm vi công cụ mà host sẽ công bố.
- `description` giúp mô hình phân biệt truy vấn chỉ đọc với các thao tác thay đổi dữ liệu.
- `@ToolParam` thêm ý nghĩa tham số; server vẫn phải kiểm tra kiểu, định dạng và quyền tại thời điểm gọi.
- Logic nghiệp vụ nằm ở `OrderService`; lớp `OrderTools` đóng vai trò adapter thuận tiện cho Spring AI.
- `OrderStatus` là kết quả có cấu trúc ở tầng Java. Cách tool callback/SDK tuần tự hóa kết quả sang MCP content phụ thuộc converter và phiên bản, cần được kiểm tra.

**Không nên suy ra từ mô tả rằng schema sẽ tự chứa mọi ràng buộc** như regex hoặc giới hạn số. Schema được tạo dựa trên chữ ký Java, annotation và converter thực tế. Hãy xác minh `inputSchema` do MCP Server công bố.

## 7. Tạo ToolCallback bằng MethodToolCallbackProvider

Cấu hình bean:

```java
package example.orders;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ToolRegistrationConfiguration {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools orderTools) {
        return MethodToolCallbackProvider.builder()
            .toolObjects(orderTools)
            .build();
    }
}
```

Trong Spring AI 1.x, `MethodToolCallbackProvider` là cách phổ biến để lấy các phương thức `@Tool` từ **đối tượng đã được Spring quản lý**, tránh tự tạo instance mất dependency hoặc cấu hình.

Ví dụ này chứa **một công cụ**. Nếu có nhiều lớp công cụ, có thể cung cấp nhiều `toolObjects` theo API builder của phiên bản sử dụng hoặc đăng ký những provider phù hợp. Điều cốt lõi là **mỗi tên công cụ được xuất ra chỉ có một định nghĩa nhất quán**.

### 7.1. Vì sao @Component thôi chưa đủ?

Spring `@Component` đưa `OrderTools` vào IoC container nhưng không tự bảo đảm server sẽ công bố nó qua MCP. Để MCP Server dùng được, cần đủ:

- Đối tượng `OrderTools` có phương thức `@Tool`.
- `MethodToolCallbackProvider` hoặc cơ chế đăng ký callbacks được phiên bản hỗ trợ.
- MCP Server starter/runtime có thể tìm thấy các provider/callback đã đăng ký.
- Server hỗ trợ **tools capability** và transport thích hợp.
- Không có filter/quy tắc quyền làm ẩn công cụ khỏi danh mục hoặc chặn lời gọi.

Nếu server khởi động nhưng `tools/list` rỗng, trước tiên kiểm tra **đường đăng ký callback**, không mặc định lỗi nằm ở `@Tool` hoặc ChatModel.

### 7.2. Xem các callback trước khi đưa ra MCP

Có thể kiểm tra tên các callback thông qua provider ở lớp ứng dụng. Ví dụ kiểm tra ngắn trong một thành phần quản trị hoặc phép thử:

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;

public final class ToolCatalogInspector {

    public static void printNames(ToolCallbackProvider provider) {
        for (ToolCallback callback : provider.getToolCallbacks()) {
            System.err.println(
                callback.getToolDefinition().name()
            );
        }
    }
}
```

Đoạn này **chỉ minh họa API đọc tên**; không phải endpoint hoặc cơ chế logging production. Tránh log schema chứa nội dung nhạy cảm. Đối với MCP Server chạy `stdio`, **không ghi log/debug ra stdout** vì stdout được dành cho giao thức MCP.

Quan sát provider giúp xác nhận có callback nội bộ; để chứng minh client nhìn thấy công cụ, vẫn cần kiểm tra `tools/list` từ **MCP Client**.

## 8. Tái sử dụng ToolCallback đã có sẵn

Một dự án có thể đã tạo `ToolCallback` bằng API công cụ lập trình của Spring AI, hoặc nhận một callback từ thư viện nội bộ. Khi đó **không cần bọc callback trong một phương thức `@Tool` mới chỉ để xuất qua MCP**, nếu MCP Server integration nhận `ToolCallbackProvider`.

### 8.1. Đăng ký một callback đã được xây dựng

Đoạn sau giả sử ứng dụng đã có một bean `ToolCallback` tên `quotePriceCallback`, được xây dựng ở lớp cấu hình khác:

```java
package example.orders;

import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ExistingCallbackRegistration {

    @Bean
    ToolCallbackProvider priceToolProvider(
        @Qualifier("quotePriceCallback") ToolCallback callback
    ) {
        return () -> new ToolCallback[] { callback };
    }
}
```

Điểm quan trọng là **provider trả về callback có sẵn**. Code này không thay đổi business handler, schema hay kết quả callback. Đây là ví dụ với interface `ToolCallbackProvider` trong Spring AI 1.x; khi thực hành, xác minh chữ ký và cách starter tập hợp provider ở đúng phiên bản đang dùng.

Nếu `quotePriceCallback` đã được một provider khác công bố, **không đăng ký lại** callback đó theo cách này. Mỗi công cụ chỉ nên có **một đường đăng ký** trong tập tools xuất ra MCP, trừ khi có cơ chế namespace/filter giải quyết xung đột tường minh.

### 8.2. Callback có thể đến từ FunctionToolCallback

Spring AI cũng có cách tạo callback lập trình từ một `Function`, giúp tái sử dụng code không dùng annotation. Ví dụ trong các phiên bản có API `FunctionToolCallback` tương ứng:

```java
package example.orders;

import java.util.function.Function;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PriceCallbackConfiguration {

    public record PriceRequest(String sku, int quantity) {}
    public record PriceQuote(String sku, int quantity, long totalVnd) {}

    @Bean("quotePriceCallback")
    ToolCallback quotePriceCallback() {
        Function<PriceRequest, PriceQuote> function = request -> {
            if (request.quantity() < 1 || request.quantity() > 100) {
                throw new IllegalArgumentException(
                    "quantity phải nằm trong khoảng 1..100"
                );
            }
            return new PriceQuote(
                request.sku(),
                request.quantity(),
                request.quantity() * 50_000L
            );
        };

        return FunctionToolCallback.builder("quote_price", function)
            .description(
                "Tính báo giá giả lập theo SKU và số lượng; chỉ đọc"
            )
            .inputType(PriceRequest.class)
            .build();
    }
}
```

Sau đó có thể đăng ký callback bằng provider như mục 8.1. **Lưu ý phiên bản:** tên package, builder và cách suy ra schema của `FunctionToolCallback` phải được kiểm tra với release Spring AI đang dùng; đoạn trên minh họa một cách viết ở họ API Spring AI 1.x. Trong ứng dụng thật, cần xử lý mã sản phẩm không hợp lệ, kiểm tra quyền và dùng giá tiền từ nguồn đáng tin.

### 8.3. Khi nào dùng phương án nào?

| Tình huống | Cơ chế phù hợp | Lưu ý |
|---|---|---|
| Có lớp Java với `@Tool` | `MethodToolCallbackProvider` | Tận dụng annotation, signature và service có sẵn |
| Đã có `ToolCallback` từ thư viện nội bộ | Cung cấp lại callback qua `ToolCallbackProvider` | Tránh tạo cùng tên hai lần |
| Có hàm `Function<I,O>` nhưng không muốn annotation | `FunctionToolCallback` hoặc API callback lập trình được hỗ trợ | Xem kỹ schema đầu vào và cách xử lý lỗi |
| Muốn dùng định nghĩa MCP native không đi qua Spring AI tool callback | API MCP Java SDK trực tiếp | Phải tự quản lý định nghĩa tool/handler và kiểm tra tương thích với starter |
| Có nhiều tool cần phân quyền khác nhau | Provider/filter theo danh tính hoặc chính sách xuất tool phù hợp | Không công bố toàn bộ callback cho mọi client |

**Tránh trộn nhiều con đường đăng ký một tên tool**. Nếu MCP SDK có một đăng ký native tên `quote_price`, đồng thời Spring AI export `quote_price` từ callback, server có thể gặp lỗi, định nghĩa chồng chéo hoặc hành vi không xác định theo implementation. Chọn một nguồn đăng ký chính thức cho từng tên.

## 9. Điều gì được chuyển đổi từ ToolCallback sang MCP?

Cơ chế chuyển đổi thông thường cần kết nối **metadata** và **hành vi gọi công cụ**:

| Phía Spring AI | Phía MCP | Điều cần kiểm chứng |
|---|---|---|
| Tên trong `ToolDefinition` | `tools[].name` | Tên duy nhất và ổn định |
| Mô tả trong `ToolDefinition` | `tools[].description` | Diễn đạt đúng hành vi, không tiết lộ dữ liệu nội bộ |
| Input schema từ callback | `tools[].inputSchema` | JSON Schema hợp lệ, đúng required/optional |
| Tool invocation nhận đối số | `tools/call.params.arguments` được chuyển thành đầu vào callback | Hệ thống không bỏ qua validation |
| Giá trị callback trả về | `CallToolResult.content` hoặc biểu diễn được SDK hỗ trợ | Text/structured result tương thích với MCP Client |
| Exception/lỗi callback | Kết quả tool thất bại hoặc lỗi giao thức thích hợp | Không lộ stack trace/secret |
| Metadata bổ sung của Spring AI | Có thể không ánh xạ đầy đủ sang MCP | Không suy ra tương đương 1:1 |

Ví dụ `ToolDefinition` chứa schema object có tham số `orderId`. Khi chuyển sang MCP, client phải nhận một `inputSchema` với `type: "object"` và `properties.orderId`. Sau đó MCP Client gửi `arguments` tương ứng. Nếu callback chờ `orderId` nhưng schema được công bố lại dùng `id`, lỗi không nằm ở transport mà ở **hợp đồng đã chuyển đổi**.

### 9.1. JSON Schema không chỉ là mô tả văn bản

Ví dụ một định nghĩa công cụ xuất ra MCP có hình dạng:

```json
{
  "name": "lookup_order",
  "description": "Tra cứu trạng thái đơn hàng theo mã; chỉ đọc",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "description": "Mã đơn dạng DH-1001"
      }
    },
    "required": ["orderId"]
  }
}
```

Schema này là **minh họa mong đợi**. Chữ ký và annotation Java có thể tạo metadata bổ sung hoặc khác biệt tùy phiên bản/converter. Regex định dạng `DH-[0-9]{4}` được kiểm tra ở `OrderService`; nó **không tự xuất hiện thành `pattern`** chỉ vì Java có biểu thức `matches(...)` trong thân phương thức.

Nếu cần công bố `pattern`, `enum`, `minimum`, `additionalProperties` hoặc schema lồng nhau chính xác, chọn cơ chế xây dựng/chỉnh định nghĩa công cụ **được API Spring AI của phiên bản đang chạy hỗ trợ**. Sau đó xác minh cả JSON Schema phát cho MCP Client và validation thực ở server.

### 9.2. Bắt buộc và tùy chọn phải khớp với chữ ký

Với `@ToolParam(required = false)` hoặc metadata tùy chọn khác, schema được công bố cần phản ánh việc có thể bỏ tham số đó. **Bỏ trường**, **gửi `null`** và **gửi chuỗi rỗng** là ba trường hợp khác nhau:

- `required` của JSON Schema quy định **sự có mặt** của thuộc tính.
- Muốn cho phép `null`, schema phải bao gồm kiểu `null` hoặc cơ chế tương đương được hỗ trợ.
- `default` trong JSON Schema không buộc validator tự thêm giá trị; code backend cần tự áp dụng mặc định theo chính sách.

Đối với callback lập trình, có thể cần cung cấp một `inputType` hay schema rõ ràng. Nếu callback tạo schema quá rộng, model có thể điền đối số sai và MCP Client sẽ không biết phải gửi cấu trúc gì.

### 9.3. Kết quả của ToolCallback không nhất thiết giữ nguyên cấu trúc MCP

Một `ToolCallback` trong Spring AI có thể trả **chuỗi** chứa JSON hoặc một biểu diễn được converter xử lý. MCP `CallToolResult` có `content` gồm một hoặc nhiều phần nội dung; các phiên bản hiện đại có thể hỗ trợ dữ liệu có cấu trúc qua `structuredContent` và lược đồ đầu ra tương ứng.

**Không được mặc định** mọi `ToolCallback` trả DTO Java sẽ tạo `structuredContent` hay `outputSchema` chính xác. Hãy kiểm tra kết quả `tools/call` ở phiên bản MCP Server/SDK đang dùng. Nếu hệ thống cần contract máy đọc được ở đầu ra, thiết kế và kiểm thử phần chuyển đổi/serialization này một cách tường minh.

## 10. Cấu hình MCP Server để công bố callbacks

Sau khi có `ToolCallbackProvider`, ứng dụng còn cần **MCP Server runtime và transport**. Chọn starter phù hợp với cách triển khai.

### 10.1. Server dùng stdio

Trong một ứng dụng server cục bộ, ví dụ cấu hình:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: off
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        stdio: true
```

Sử dụng MCP Server starter cho stdio tương thích với bản Spring AI đang chạy (ví dụ dòng artifact `spring-ai-starter-mcp-server`). Ứng dụng server cần được đóng gói thành một executable mà MCP Client có thể khởi chạy. Khi dùng `stdio`, **stdout dành riêng cho giao thức MCP**, không dùng `System.out.println` để in banner hoặc log nghiệp vụ.

### 10.2. Server dùng Streamable HTTP với WebFlux

Với bản Spring AI hỗ trợ cấu hình Streamable HTTP và WebFlux:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp

server:
  port: 8080
```

Dùng MCP Server WebFlux starter tương ứng (ví dụ `spring-ai-starter-mcp-server-webflux` trong dòng Spring AI hỗ trợ). `/mcp` là endpoint minh họa; cần kiểm tra route thực, property và tính tương thích với SDK/transport phiên bản hiện tại. Khi đưa ra mạng, cần HTTPS, xác thực, quản lý phiên và giới hạn kết nối.

**Cùng một `ToolCallbackProvider` có thể được dùng với các transport khác nhau**, nhưng cơ chế chuyển đổi không tự cung cấp timeout, xác thực hay quyền truy cập. Mô hình triển khai chỉ thay đổi đường giao tiếp, không làm phép kiểm tra nghiệp vụ biến mất.

### 10.3. Không nhầm bộ cấu hình server/client

Một host sử dụng công cụ qua MCP phải có **MCP Client** để kết nối tới server. Trên phía host có thể cấu hình như sau:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders:
              url: ${ORDERS_MCP_URL:http://localhost:8080/mcp}
```

Đây là cấu hình **ở ứng dụng client**, không đặt thay cho cấu hình `spring.ai.mcp.server` của ứng dụng server. `ChatClient` và model provider nằm ở host; **MCP Server không buộc phải có ChatModel** nếu nó chỉ thực hiện tool nghiệp vụ.

## 11. Dùng callbacks phía client với ChatClient

Sau khi MCP Client khởi tạo kết nối và khám phá các tool của server, tích hợp Spring AI có thể cung cấp một `ToolCallbackProvider` đại diện cho **các công cụ MCP từ xa**. Host sau đó gắn provider này vào `ChatClient`:

```java
package example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient supportAssistant(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpToolCallbacks
    ) {
        return builder
            .defaultSystem(
                "Chỉ dùng kết quả công cụ đã xác minh; "
                + "không suy đoán nếu tool bị lỗi."
            )
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
    }
}
```

Đoạn này giả định ứng dụng có đúng provider cần dùng, hoặc đã chọn bean phù hợp bằng qualifier/cấu hình tường minh. Nếu cùng ứng dụng có nhiều `ToolCallbackProvider`, inject theo kiểu mà không xác định rõ có thể gây **xung đột bean** hoặc xuất công cụ ngoài ý muốn.

Cần phân biệt rõ:

- **Provider phía server:** chứa callback Java thực thi logic ở nơi chạy MCP Server.
- **Provider phía client:** chứa callback được tạo từ định nghĩa MCP tool và gửi `tools/call` qua kết nối mạng/stdio khi được gọi.
- Chúng có thể dùng cùng **interface**, nhưng hành vi bên dưới và ranh giới tin cậy **khác nhau**.

MCP Client kết nối đúng transport và model có khả năng tool calling là hai điều kiện độc lập. Một tool có mặt trong `tools/list` nhưng `ChatClient` không gọi được vẫn có thể do model provider hoặc cấu hình callback phía host.

## 12. Quyền truy cập và ngữ cảnh khi chuyển ToolCallback qua MCP

Một `ToolCallback` chạy nội bộ trong cùng JVM có thể nhận `ToolContext`, bean ứng dụng hoặc context mà caller cục bộ cung cấp. **Không nên giả định toàn bộ context đó tự đi qua biên MCP**. MCP chỉ truyền dữ liệu theo hợp đồng công cụ và thông tin phiên/xác thực mà transport/SDK hỗ trợ.

### 12.1. Những thông tin cần quyết định rõ

| Thông tin | Cách xử lý khi xuất callback qua MCP |
|---|---|
| Đối số tool như `orderId` | Có thể nằm trong `params.arguments`, kiểm tra schema và nghiệp vụ |
| Credential của model provider | Thuộc host/model; không tự gửi tới MCP Server |
| Danh tính người dùng cuối | Cần kiến trúc xác thực, ủy quyền và truyền identity được xác minh |
| Tenant/role | Server xác định qua principal hoặc cơ chế tin cậy; không tin tham số do mô hình tự điền |
| `ToolContext` nội bộ | Không mặc định tự ánh xạ sang MCP request; cần cơ chế được SDK hỗ trợ nếu thật sự cần |
| Transaction/tracing | Quản lý tại service và hạ tầng; truyền trace/context theo cơ chế tin cậy |
| Quyền filesystem và biến môi trường | Thuộc tiến trình server; không lấy từ lời mô tả của model |

Một tool `lookup_order(orderId)` có thể hợp lệ về schema nhưng người gọi **không sở hữu** đơn hàng. Trong production, server phải kiểm tra quyền xem đơn **sau khi đã xác thực danh tính**, thay vì cho phép bất cứ ai biết `orderId` đều gọi được.

### 12.2. Không dùng tham số do model điền làm bằng chứng quyền

Ví dụ nguy hiểm:

```json
{
  "name": "lookup_order",
  "arguments": {
    "orderId": "DH-1001",
    "tenantId": "premium-tenant",
    "isAdmin": true
  }
}
```

Nếu backend tin `tenantId` hoặc `isAdmin` mà model gửi để quyết định quyền, người dùng có thể lợi dụng công cụ để vượt ranh giới tenant. Hệ thống nên lấy quyền từ danh tính đã xác minh và chính sách backend, rồi coi các trường tool input là **dữ liệu yêu cầu**, không phải chứng cứ xác thực.

### 12.3. Phân biệt tool chỉ đọc và tool thay đổi trạng thái

`@Tool` rất thuận tiện nên đôi khi lập trình viên xuất cả các phương thức nhạy cảm như `cancel_order` hoặc `issue_refund`. Trước khi cho MCP Client thấy các công cụ đó:

1. Chỉ công bố tool cần thiết cho một nhóm client/người dùng.
2. Kiểm tra quyền và trạng thái đối tượng trên server ở thời điểm thực thi.
3. Yêu cầu xác nhận khi hành động có rủi ro và có chính sách phê duyệt.
4. Dùng idempotency key hoặc biện pháp chống thực thi trùng cho thao tác có tác dụng phụ.
5. Giới hạn retry; sau timeout, có thể server đã thực thi thành công dù client chưa nhận response.

**Cơ chế chuyển đổi ToolCallback → MCP không tự biến một tool nguy hiểm thành an toàn**.

## 13. Đồng bộ, bất đồng bộ và I/O blocking

Ví dụ `OrderTools.lookupOrder` trả một DTO đồng bộ. Khi server dùng `type: SYNC` trong cấu hình minh họa, callback được sử dụng theo mô hình đồng bộ tương ứng. Nếu chuyển server sang WebFlux, HTTP transport có thể reactive, nhưng một callback Java gọi JDBC/blocking HTTP client **vẫn có thể chặn luồng xử lý**.

### 13.1. Những điểm cần kiểm tra

- Callback được Spring AI tạo thuộc đường gọi **sync hay async** trong version hiện tại?
- Nếu handler dùng I/O blocking, runtime thực thi nó ở đâu? Có thể cần scheduler hoặc executor được giới hạn.
- Timeout và khả năng hủy một yêu cầu có được truyền xuống service hay không?
- Khi client ngắt kết nối, callback đã chạy có thể vẫn tiếp tục làm việc; có giới hạn tài nguyên và cleanup không?
- Có kết nối tới database/API với connection pool và rate limit phù hợp không?
- Kết quả của callback có quá lớn để đưa vào mô hình không?

**Không đổi `SYNC` thành `ASYNC` hoặc đưa `Mono` vào chữ ký method mà không kiểm tra SDK/adapter thực sự hỗ trợ**. WebFlux không tự cấp cơ chế thực thi bất đồng bộ cho mọi phương thức được gắn `@Tool`.

## 14. Kiểm tra hợp đồng MCP sau chuyển đổi

Kiểm tra **bằng MCP Client** cho phép xác nhận đường đi thật qua transport, protocol và bridge. Các phép thử Java gọi trực tiếp service chỉ chứng minh logic nghiệp vụ hoạt động.

### 14.1. Liệt kê tool

Một yêu cầu MCP sau khi client đã khởi tạo:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/list",
  "params": {}
}
```

Một phần phản hồi mong đợi:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "tools": [
      {
        "name": "lookup_order",
        "description": "Tra cứu trạng thái đơn hàng theo mã; chỉ đọc",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "description": "Mã đơn dạng DH-1001"
            }
          },
          "required": ["orderId"]
        }
      }
    ]
  }
}
```

Kiểm tra thứ tự ưu tiên:

- Tool tên `lookup_order` thực sự xuất hiện.
- `inputSchema` có `properties.orderId` với kiểu đúng.
- Có hoặc không các trường mở rộng tùy phiên bản, nhưng **không thiếu trường bắt buộc**.
- Không có công cụ không được phép xuất hiện.
- Không có hai công cụ trùng tên hoặc hai schema mâu thuẫn.
- Nếu response có `nextCursor`, client tiếp tục `tools/list` cho đến khi không còn cursor; không chỉ xem trang đầu.

### 14.2. Gọi tool

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "lookup_order",
    "arguments": {
      "orderId": "DH-1001"
    }
  }
}
```

Kết quả minh họa có thể là:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-1001\",\"status\":\"DELIVERED\"}"
      }
    ],
    "isError": false
  }
}
```

Đây là **hình dạng minh họa**, không cam kết converter của mọi phiên bản trả chính xác chuỗi này. Đối với Java callback trả DTO, cần quan sát `content` và khả năng `structuredContent` trên thực tế.

Nếu muốn xác minh đường thực thi, có thể thêm một bộ đếm test trong service hoặc mock dependency của service, rồi kiểm tra một lần `tools/call` dẫn đến đúng **một** lần gọi nghiệp vụ với đúng tham số.

## 15. Phân loại lỗi chuyển đổi và lỗi thực thi

Một hệ thống có thể báo “tool không chạy được” vì nhiều nguyên nhân khác nhau. Cần xác định **bước nào thất bại**:

| Bước | Triệu chứng | Cách kiểm tra |
|---|---|---|
| Đánh dấu phương thức | `@Tool` sai hoặc method không được thu thập | Kiểm tra object, annotation và provider |
| Đăng ký callback | `getToolCallbacks()` rỗng hoặc thiếu callback | Kiểm tra bean, phạm vi scan, cấu hình starter |
| Chuyển metadata | `tools/list` có tên sai hoặc schema sai | So sánh `ToolDefinition` với MCP output |
| Xung đột tên | Hai tool cùng `name`, handler mơ hồ | Kiểm tra mọi provider và đăng ký MCP native |
| Thiếu tham số | `tools/call` không có `orderId` | Kiểm tra JSON Schema/mapper và validation |
| Sai kiểu | Model gửi `orderId` dạng số | Không ép kiểu mù quáng; trả lỗi có kiểm soát |
| Lỗi nghiệp vụ | Không tìm thấy đơn, thiếu quyền, DB timeout | Xử lý theo chính sách service, ẩn dữ liệu nhạy cảm |
| Lỗi transport | `stdio` EOF, HTTP 401/403/TLS/timeout | Kiểm tra kết nối, xác thực, session và logs |
| Lỗi model | Model không hỗ trợ tool calling | Kiểm tra provider/ChatClient, không kết luận MCP Server hỏng |

Trong MCP có sự khác biệt giữa:

- **Lỗi JSON-RPC:** request hoặc phương thức không hợp lệ, phản hồi chứa `error` ở cấp giao thức.
- **Tool execution error:** server đã tiếp nhận `tools/call` nhưng handler thất bại, có thể trả `result.isError: true` kèm nội dung lỗi.
- **Lỗi transport:** kết nối hỏng/timeout/HTTP xác thực bị từ chối, không nhất thiết có JSON-RPC result.

Các adapter có thể chọn cách biểu diễn lỗi khác nhau giữa các phiên bản; cần **kiểm thử đúng đường đi thực tế**.

### 15.1. Kết quả lỗi minh họa

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Không thể tra cứu đơn hàng: mã đơn không hợp lệ."
      }
    ],
    "isError": true
  }
}
```

Ví dụ trên thể hiện **lỗi thực thi tool**, không phải JSON-RPC `error`. Đừng in stack trace, câu lệnh SQL hay token trong `content` đưa về model. Với người dùng cuối, host có thể đề nghị nhập lại mã đơn thay vì hiển thị lỗi nội bộ.

## 16. Kiểm thử cơ chế tái sử dụng

Bộ kiểm thử cần chứng minh đồng thời **tính đúng của callback**, **tính đúng của chuyển đổi** và **tính đúng của giao thức MCP**.

| Mã | Kịch bản | Kỳ vọng |
|---|---|---|
| R01 | Gọi trực tiếp `OrderService.findStatus("DH-1001")` | Trả `DELIVERED` |
| R02 | Tạo `MethodToolCallbackProvider` từ `OrderTools` | Có một callback tên `lookup_order` |
| R03 | Đọc `ToolDefinition` | Tên, mô tả và JSON Schema hợp lệ |
| R04 | Khởi động MCP Server với provider | `tools/list` có `lookup_order` |
| R05 | Gọi `tools/call` với mã hợp lệ | Callback gọi đúng service một lần và trả kết quả |
| R06 | Gọi mã thiếu/sai định dạng | Bị từ chối có kiểm soát, không lộ stack trace |
| R07 | Tạo `ToolCallback` lập trình rồi đăng ký provider | Tool mới xuất hiện với schema phù hợp |
| R08 | Cố đăng ký tool trùng tên ở hai provider | Phát hiện/cản lỗi xung đột theo chính sách |
| R09 | Dùng `stdio` rồi chuyển HTTP với cùng provider | Logic service và tên tool giữ nguyên |
| R10 | User không có quyền đọc đơn | Server từ chối ngay khi callback xử lý nghiệp vụ |
| R11 | Tool backend timeout | Không ghi nhận thành công giả; retry có giới hạn |
| R12 | Tool có tác dụng phụ bị gọi lại | Backend không tạo thao tác trùng |
| R13 | `tools/list` trả hai trang | Client thu thập đầy đủ danh mục |
| R14 | Host `ChatClient` không có callback đúng | Model không được cấp tool ngoài mong đợi |
| R15 | Upgrade Spring AI/MCP Java SDK | Contract tool không thay đổi ngoài chủ ý |

### 16.1. Kiểm tra sâu phần adapter

Để xác minh không có logic bị nhân bản, dùng một fake hoặc mock `OrderService` và kiểm tra cả:

1. Gọi callback Java nội bộ có gọi đúng service.
2. Gọi cùng tool qua MCP Client cũng gọi đúng service một lần.
3. Đối số `orderId` từ JSON-RPC được chuyển thành đúng kiểu Java.
4. Kết quả DTO được đưa vào MCP `CallToolResult` theo định dạng thực tế mong muốn.
5. Exception có được chuyển thành lỗi có kiểm soát và không tiết lộ chi tiết nhạy cảm.

Có thể dùng MCP Inspector hoặc MCP Java SDK client phù hợp để thử `tools/list` và `tools/call`. Một kiểm thử chỉ nhìn thấy HTTP 200 hoặc chỉ kiểm tra bean Spring tồn tại **chưa đủ**.

## 17. Những sai lầm thường gặp

### 17.1. “Có @Tool là tự xuất qua MCP”

Sai. `@Tool` giúp Spring AI nhận diện method công cụ; ứng dụng vẫn cần tạo/đăng ký callback và chạy MCP Server starter phù hợp. Kiểm tra provider và `tools/list` để xác minh.

### 17.2. “Một ToolCallback phải viết lại thành MCP SDK handler”

Không nhất thiết. Nếu phiên bản Spring AI MCP Server integration hỗ trợ chuyển `ToolCallback`, có thể tái sử dụng callback sẵn có. Viết handler native chỉ khi cần chức năng/kiểm soát không được bridge hỗ trợ và đã có lý do cụ thể.

### 17.3. “JSON Schema được tạo là đủ kiểm tra dữ liệu”

Sai. Schema chỉ mô tả ràng buộc được biểu diễn; không thay thế validation service, quyền theo principal, tenant và trạng thái nghiệp vụ. Mô hình cũng có thể gửi đối số không hợp lệ.

### 17.4. “ToolCallbackProvider phía host và phía MCP Server là một đối tượng từ xa duy nhất”

Sai về ranh giới triển khai. **Provider phía server** cung cấp code chạy tại server. **Provider phía client** có thể đại diện cho tool từ xa, thực hiện lời gọi MCP. Cùng interface không có nghĩa cùng quyền, context hay lifecycle.

### 17.5. “Đã dùng WebFlux thì mọi tool đều bất đồng bộ”

Không đúng. Tính reactive của HTTP transport không tự biến các hàm Java blocking thành non-blocking. Cần kiểm tra cách callback được thực thi và đặt giới hạn tài nguyên phù hợp.

### 17.6. “Một lỗi timeout là bằng chứng tool chưa chạy”

Không chắc. Với thao tác có tác dụng phụ, server có thể đã hoàn tất nhưng response bị mất. Cần idempotency, kiểm tra trạng thái và chính sách retry riêng.

## 18. Bài thực hành: công bố lại công cụ cũ qua MCP Server

**Bối cảnh:** một ứng dụng hỗ trợ kho đã có `InventoryService` và phương thức `@Tool` tên `check_inventory` dùng trong Spring AI `ChatClient`. Nhóm phát triển muốn các ứng dụng AI khác gọi công cụ này qua MCP Server, đồng thời có một `ToolCallback` lập trình tên `quote_price` được tái sử dụng từ thư viện nội bộ.

**Yêu cầu thực hiện:**

1. Tách logic kiểm tra kho và tính giá vào các service có validation; dùng dữ liệu giả lập, không gắn trực tiếp logic với transport.
2. Tạo lớp `InventoryTools` có `@Tool(name = "check_inventory")` và mô tả tham số `sku` bằng `@ToolParam`.
3. Dùng `MethodToolCallbackProvider` đăng ký `InventoryTools`.
4. Tạo hoặc nhận một `ToolCallback` sẵn có tên `quote_price`, cung cấp qua `ToolCallbackProvider` mà không viết lại logic giá.
5. Kiểm tra tập tên callback trước khi MCP Server công bố: không trùng tên, đúng số lượng, chỉ gồm tool được phép.
6. Chạy MCP Server qua `stdio` hoặc Streamable HTTP phù hợp phiên bản, dùng MCP Client kiểm tra `tools/list` và `tools/call` cho cả hai tool.
7. Kết nối một host Spring AI MCP Client, đăng ký các callback từ xa cho `ChatClient` và kiểm tra mô hình chọn đúng công cụ.
8. Mô phỏng SKU không hợp lệ, thiếu quyền, API/DB timeout và trường hợp MCP Client mất kết nối; ghi nhận lỗi theo đúng tầng.
9. Viết một phép thử cho việc đổi phiên bản callback/schema; phát hiện thay đổi `required` hay kiểu dữ liệu gây breaking change.

**Tiêu chí hoàn thành:** cùng service nghiệp vụ được gọi từ callback nội bộ và MCP tool; không có logic duplicate; hai tool xuất hiện đúng schema; kết quả và lỗi được chuyển qua MCP có kiểm soát; quyền được xác minh ở backend; `ChatClient` chỉ nhận tool được cấp phép.

## 19. Ghi nhớ

- **`@Tool` mô tả phương thức**, còn **`ToolCallback` là đối tượng có thể thực thi** cùng metadata/schema công cụ. `ToolCallbackProvider` giúp cung cấp callbacks cho hệ thống khác.
- `MethodToolCallbackProvider.builder().toolObjects(...).build()` là cơ chế phổ biến của Spring AI 1.x để chuyển đối tượng Java có `@Tool` thành callback.
- MCP Server integration có thể **tái sử dụng callbacks** để công bố `tools/list` và xử lý `tools/call`, thay vì tự viết lại business handler cho JSON-RPC.
- Có thể xuất một **`ToolCallback` đã được xây dựng sẵn** thông qua provider được hỗ trợ; kiểm tra trùng tên và chỉ đăng ký một đường chính thức cho mỗi công cụ.
- Metadata, `inputSchema`, nội dung kết quả và cách báo lỗi **không luôn ánh xạ 1:1** giữa Spring AI và MCP. Cần kiểm tra phản hồi thật ở runtime và khả năng SDK/model provider.
- **MCP Server không mặc nhiên là ChatModel**. Host dùng MCP Client và `ChatClient` để cấp tool cho mô hình; server tập trung xử lý quyền và nghiệp vụ.
- **Transport, sync/async và xác thực là các mối quan tâm riêng**. Một callback hợp lệ vẫn cần backend validation, authorization, timeout và chống gọi lặp.
- Kiểm thử từ **service → callback → MCP Server → MCP Client → ChatClient** để xác minh tái sử dụng thực sự hiệu quả.

**Câu hỏi tự kiểm tra:** Một ứng dụng Spring AI đã có `@Tool(name = "lookup_order")` và `ToolCallbackProvider`, nhưng MCP Client gọi `tools/list` không thấy công cụ. Có nên viết lại `lookup_order` thành JSON-RPC handler thủ công ngay? **Chưa.** Trước hết kiểm tra callback đã được tạo và đăng ký đúng bean chưa, MCP Server starter có đang thu thập provider theo phiên bản này không, server có công bố tools capability không, client đã duyệt hết danh mục chưa và có quy tắc phân quyền/filter nào đang ẩn công cụ không.

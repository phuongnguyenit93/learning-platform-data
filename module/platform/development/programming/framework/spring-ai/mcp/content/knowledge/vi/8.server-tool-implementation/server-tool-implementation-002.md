# Kết nối công cụ với Spring bean và lớp dịch vụ nghiệp vụ

> **Chương:** Hiện thực và đăng ký công cụ phía server  
> **Module:** `SPRING_AI_MCP`  
> **Phạm vi:** Xây MCP Server bằng Spring AI để ứng dụng AI có thể khám phá và gọi công cụ qua Model Context Protocol (MCP), trong đó công cụ là một lớp Spring được quản lý và ủy quyền nghiệp vụ cho `@Service` hiện có. Bài học sử dụng ví dụ tra cứu trạng thái đơn hàng, kết nối tới `ChatClient` qua MCP Client, quản lý transport, kiểm soát quyền và thử các tình huống lỗi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả ranh giới trách nhiệm giữa **tool adapter**, **Spring service**, **repository/gateway** và **MCP Server**.
2. Tạo Spring bean mang phương thức `@Tool`, dùng `@ToolParam` để mô tả đầu vào, rồi đăng ký bằng `ToolCallbackProvider`.
3. Giải thích vì sao nên **inject service thật** vào tool bean thay vì viết truy vấn database hoặc HTTP client trực tiếp trong method tool.
4. Hiểu cách Spring DI, bean lifecycle và AOP proxy ảnh hưởng đến `@Transactional`, bảo mật, caching và các thao tác qua MCP.
5. Thiết kế xác thực, phân quyền theo người dùng/tài nguyên, validation và lỗi nghiệp vụ tại đúng ranh giới.
6. Kiểm tra từng tầng: unit test logic nghiệp vụ, kiểm tra schema tool, MCP `tools/list`/`tools/call` và việc `ChatClient` thực thi tool.
7. Nhận diện các lỗi phổ biến: bean không được quét, provider không đăng ký, hai tool trùng tên, thiếu security context, kết quả rò dữ liệu hoặc callback chặn thread.

## 1. Từ công cụ AI tới lớp nghiệp vụ Spring

Giả sử có một hệ thống đơn hàng Spring Boot đã cung cấp chức năng đọc trạng thái đơn. Nhóm phát triển muốn để trợ lý trả lời câu hỏi:

> “Đơn hàng DH-42 đã giao chưa?”

Ta không cần xây lại logic đọc đơn trong MCP. Nên giữ nó trong service nghiệp vụ đang dùng và thêm một lớp **adapter** giải thích chức năng ấy cho MCP.

```mermaid
flowchart LR
    U["Người dùng"] --> H["Ứng dụng trợ lý<br/>ChatClient"]
    H --> M["Mô hình ngôn ngữ"]
    M -->|"Tool request"| H
    H --> C["MCP Client / ToolCallback"]
    C <-->|"MCP / stdio hoặc HTTP"| S["MCP Server Spring AI"]
    S --> T["Spring bean OrderMcpTools<br/>@Tool"]
    T --> V["OrderQueryService<br/>@Service, @Transactional"]
    V --> R["OrderReadRepository / Gateway"]
    R --> D[("Cơ sở dữ liệu / API")]
    D --> R
    R --> V
    V --> T
    T --> S
    S --> C
    C --> H
```

Các thành phần có nhiệm vụ khác nhau:

| Thành phần | Chịu trách nhiệm | Không nên chịu trách nhiệm |
|---|---|---|
| **MCP Server / transport** | Thiết lập kết nối, công bố capabilities, nhận `tools/list` và `tools/call` | Quyết định quyền xem từng đơn chỉ bằng việc client kết nối được |
| **`ToolCallbackProvider`** | Biến các Java tool methods thành callbacks có tên và schema để starter xuất ra MCP | Tự tạo transaction hay bảo mật cho toàn bộ nghiệp vụ |
| **Tool adapter `OrderMcpTools`** | Diễn đạt hợp đồng cho AI, kiểm tra tham số cơ bản, gọi service, chuyển lỗi thành kết quả phù hợp | Chứa SQL, logic hoàn tiền, chính sách giá dài hoặc chia sẻ token toàn cục |
| **`OrderQueryService`** | Thực hiện quy tắc nghiệp vụ, kiểm tra quyền trên tài nguyên, xác định transactional boundary | Phụ thuộc vào prompt của mô hình hoặc một transport MCP cụ thể |
| **Repository / gateway** | Truy vấn DB hoặc REST backend, ánh xạ dữ liệu | Ra quyết định có nên cho mô hình gọi công cụ hay không |
| **MCP Client và `ChatClient` phía tiêu thụ** | Khám phá tool, cung cấp tool definition cho mô hình, điều phối tool call | Tự thay thế authorization của server/backend |

Tư duy chính: **Spring AI MCP là một kênh gọi vào nghiệp vụ**, còn service nghiệp vụ vẫn là nguồn quyết định tính đúng và quyền truy cập. Cách này giúp chức năng tương tự được dùng từ REST controller, batch job, màn hình web và MCP mà không cần sao chép logic.

## 2. Thiết kế bean graph trước khi viết annotation

Một thiết kế dễ bảo trì thường gồm bốn lớp:

```text
MCP transport / auto-configuration
    └── ToolCallbackProvider (Spring @Bean)
          └── OrderMcpTools (Spring @Component)
                ├── OrderQueryService (Spring @Service)
                │     └── OrderReadRepository (Spring bean)
                └── AuthenticatedActorProvider (Spring bean)
```

Trong đó:

- Spring container quản lý lifecycle của adapter, service và repository.
- Constructor injection làm dependencies rõ ràng, giúp mock/test từng lớp.
- Logic nghiệp vụ có thể được Spring bọc bằng proxy, ví dụ `@Transactional` hoặc các interceptor khác.
- `ToolCallbackProvider` đăng ký **instance bean do Spring đã tạo**, không tự `new OrderQueryService(...)` hoặc tự lấy một singleton tùy tiện.
- MCP SDK/starter xử lý giao thức và dispatch lệnh gọi; lớp Java tool chỉ là một ranh giới nhận tham số rồi ủy quyền.

Giữa các phiên bản Spring AI, cơ chế tự động thu thập tool provider có thể khác. Vì vậy sau khi tạo bean phải **đọc `tools/list` thực tế** để xác nhận công cụ đã được công bố.

### Tránh hai mô hình triển khai dễ gây rối

**Phương án 1 — adapter mỏng (khuyến nghị cho service có sẵn):**

```text
@Tool method → @Service → Repository/API
```

**Phương án 2 — đặt @Tool ngay trên service nghiệp vụ:**

```text
@Service + @Tool → Repository/API
```

Phương án 2 đôi khi phù hợp cho ví dụ rất nhỏ, nhưng làm metadata dành cho mô hình dính vào service dùng bởi nhiều kênh. Phương án 1 giữ được hợp đồng MCP riêng, giúp thay đổi tên tool/mô tả/schema mà không ảnh hưởng API Java của service.

## 3. Chuẩn bị dự án MCP Server

Ví dụ cấu trúc một dự án Spring Boot dùng MCP HTTP Server:

```text
orders-mcp-server/
  pom.xml
  src/main/java/com/example/ordersmcp/
    OrdersMcpApplication.java
    domain/OrderRow.java
    domain/OrderStatusView.java
    repository/OrderReadRepository.java
    service/OrderQueryService.java
    security/AuthenticatedActorProvider.java
    tool/OrderMcpTools.java
    config/McpToolsConfiguration.java
  src/main/resources/
    application.yml
    application-dev.yml
    application-prod.yml
  src/test/java/com/example/ordersmcp/
    ...
```

Đường dẫn chỉ minh họa cách chia trách nhiệm, không yêu cầu mọi dự án tạo đúng số file. Với giao thức `stdio`, cấu trúc lớp nghiệp vụ giữ nguyên; chỉ transport/server starter và cách chạy khác.

### 3.1. Chọn starter và BOM phù hợp

Maven ví dụ cho WebMVC MCP Server:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
    </dependency>
</dependencies>
```

`spring-ai.version` phải được đặt thành bản Spring AI thực tế, tương thích với Spring Boot/Java của dự án. Đây là **đoạn trích dependency**, chưa phải `pom.xml` hoàn chỉnh. Nếu dùng Spring Data/JPA, Spring Security hoặc client REST, thêm các starter tương ứng theo kiến trúc.

Không tự trộn các bản MCP Java SDK khác BOM nếu chưa xác minh tương thích API/binary. Tên artifact, package và thuộc tính server có thể thay đổi giữa các dòng release.

### 3.2. Cấu hình transport

Ví dụ chọn WebMVC Streamable HTTP theo dòng Spring AI hỗ trợ `protocol: STREAMABLE`:

```yaml
spring:
  application:
    name: orders-mcp-server
  ai:
    mcp:
      server:
        name: orders-mcp-server
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
server:
  port: 8081
```

Đây là một **cấu hình minh họa**, cần xác nhận tên properties và endpoint với Spring AI release đã khóa. Chế độ `STREAMABLE` legacy, `STATELESS` legacy và `MODERN` trong những bản hỗ trợ là các lựa chọn khác nhau; không đổi một giá trị rồi kỳ vọng hai phía tự tương thích. `name`/`version` của server không phải MCP protocol revision.

Ứng dụng chỉ có MCP Server starter **không cần chạy mô hình** để công bố tool. `ChatClient` và model có thể nằm ở một ứng dụng khác sử dụng MCP Client.

## 4. Định nghĩa dữ liệu nghiệp vụ độc lập MCP

Để tách hợp đồng bên ngoài với dữ liệu DB, ta dùng một kiểu đọc nội bộ và một kiểu kết quả công bố.

```java
// domain/OrderRow.java
package com.example.ordersmcp.domain;

import java.time.Instant;

public record OrderRow(
        String orderId,
        String ownerId,
        String deliveryStatus,
        Instant updatedAt
) {}
```

```java
// domain/OrderStatusView.java
package com.example.ordersmcp.domain;

import java.time.Instant;

public record OrderStatusView(
        String orderId,
        String deliveryStatus,
        Instant updatedAt
) {}
```

Tách `OrderRow` và `OrderStatusView` giúp đảm bảo không vô tình xuất `ownerId` hoặc các trường cơ sở dữ liệu nhạy cảm vào tool result. Nếu entity JPA còn chứa địa chỉ, email hoặc mã thanh toán, không nên trả nguyên entity đó qua MCP.

Một repository interface có chức năng truy vấn **đúng đơn thuộc phạm vi người dùng**:

```java
// repository/OrderReadRepository.java
package com.example.ordersmcp.repository;

import java.util.Optional;
import com.example.ordersmcp.domain.OrderRow;

public interface OrderReadRepository {
    Optional<OrderRow> findVisibleById(
            String orderId, String authenticatedOwnerId
    );
}
```

Trong dự án thật, có thể triển khai interface bằng Spring Data/JPA, JDBC hoặc adapter REST. Điều kiện `findVisibleById` phải được thực hiện bằng truy vấn/scoped API có kiểm tra quyền thay vì chỉ lọc kết quả hiển thị ở chatbot.

> **Chú ý:** Các file Java trong bài là từng mảnh mã thuộc một dự án ví dụ. Những thành phần như repository implementation, actor provider và cấu hình bảo mật được trình bày ở mức ranh giới; cần triển khai đầy đủ khi xây ứng dụng chạy thực tế.

## 5. Tạo Spring `@Service` chứa nghiệp vụ

Service cần phân biệt rõ quyền, truy vấn và cách tạo kết quả:

```java
// service/OrderQueryService.java
package com.example.ordersmcp.service;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.example.ordersmcp.domain.OrderRow;
import com.example.ordersmcp.domain.OrderStatusView;
import com.example.ordersmcp.repository.OrderReadRepository;

@Service
public class OrderQueryService {

    private final OrderReadRepository repository;

    public OrderQueryService(OrderReadRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderStatusView getVisibleStatus(
            String orderId, String authenticatedOwnerId
    ) {
        OrderRow row = repository
                .findVisibleById(orderId, authenticatedOwnerId)
                .orElseThrow(OrderNotVisibleException::new);

        return new OrderStatusView(
                row.orderId(),
                row.deliveryStatus(),
                row.updatedAt()
        );
    }
}
```

`OrderNotVisibleException` là exception nghiệp vụ do dự án định nghĩa. Có thể dùng chung thông điệp “không tìm thấy đơn hợp lệ” cho hai trường hợp **không tồn tại** và **không có quyền**, nhằm tránh cho người gọi dò sự tồn tại của tài nguyên.

### Vì sao đặt `@Transactional` ở service?

- Nghiệp vụ có thể được gọi từ nhiều kênh, không riêng MCP.
- Transaction áp dụng tại một ranh giới ổn định, kể cả khi tool adapter đổi transport.
- Spring proxy có thể xử lý `@Transactional` khi method được gọi **qua bean proxy** do container cấp.
- Nếu đặt transaction trên private method hoặc gọi nội bộ `this.someTransactionalMethod()` trong cùng bean với proxy mode mặc định, transaction advice có thể không chạy như mong đợi.

Dùng constructor injection để tool adapter gọi bean `OrderQueryService` do Spring cung cấp, thay vì `new OrderQueryService(repository)`. Khi chạy thử, xác nhận project đã có transaction manager phù hợp; thêm annotation không đủ nếu thiếu hạ tầng transaction.

**Giới hạn:** `@Transactional(readOnly=true)` là lời gợi ý cho transaction manager và driver; không phải một cơ chế bảo mật cứng và không đảm bảo mọi database cấm câu lệnh ghi. Authorization vẫn là một kiểm tra độc lập.

## 6. Tạo tool adapter bằng Spring bean và `@Tool`

Adapter chuyển các ý định AI thành lời gọi service cụ thể, với một hợp đồng dễ hiểu cho mô hình.

```java
// security/AuthenticatedActorProvider.java
package com.example.ordersmcp.security;

public interface AuthenticatedActorProvider {
    String currentActorId();
}
```

Interface trên đại diện cho nguồn danh tính **đã được server xác thực**. Trong một triển khai HTTP, nó có thể dựa trên Spring Security principal/claims hoặc một cơ chế xác thực phù hợp MCP transport. Chỉ có interface chưa tạo ra một bean hoạt động; ứng dụng phải cung cấp implementation và kiểm thử việc truyền danh tính tới đúng tool call.

```java
// tool/OrderMcpTools.java
package com.example.ordersmcp.tool;

import com.example.ordersmcp.domain.OrderStatusView;
import com.example.ordersmcp.security.AuthenticatedActorProvider;
import com.example.ordersmcp.service.OrderQueryService;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderMcpTools {

    private final OrderQueryService orders;
    private final AuthenticatedActorProvider actorProvider;

    public OrderMcpTools(
            OrderQueryService orders,
            AuthenticatedActorProvider actorProvider
    ) {
        this.orders = orders;
        this.actorProvider = actorProvider;
    }

    @Tool(
        name = "get_order_status",
        description = """
            Chỉ đọc trạng thái giao hàng của một đơn hàng có mã orderId.
            Dùng khi người dùng hỏi đơn cụ thể đang vận chuyển đến đâu,
            đã giao chưa hoặc trạng thái mới nhất là gì.
            Không tạo, sửa, hủy hoặc hoàn tiền cho đơn hàng.
            Yêu cầu người dùng có quyền xem chính đơn được tra cứu.
            """
    )
    public OrderStatusView getOrderStatus(
            @ToolParam(
                description = "Mã đơn chính xác, ví dụ DH-42; không phải mã vận đơn."
            )
            String orderId
    ) {
        if (orderId == null || !orderId.matches("DH-[0-9]{1,8}")) {
            throw new IllegalArgumentException("orderId không hợp lệ");
        }

        String actorId = actorProvider.currentActorId();
        return orders.getVisibleStatus(orderId, actorId);
    }
}
```

Điểm đáng chú ý:

1. `@Component` làm `OrderMcpTools` trở thành Spring bean để container inject dependencies.
2. `@Tool` mô tả tên và chức năng mà MCP Client/mô hình có thể nhìn thấy.
3. `@ToolParam` diễn giải ý nghĩa tham số, giúp sinh metadata/schema rõ hơn.
4. Tool method chỉ kiểm tra định dạng đơn giản, lấy **danh tính đã xác thực**, rồi ủy quyền cho service.
5. `OrderQueryService` thực hiện nghiệp vụ và quyền trên tài nguyên, tạo một DTO giới hạn thông tin.
6. Không truyền tham số `userId` do mô hình tự tạo để chọn dữ liệu thuộc người dùng; identity phải xuất phát từ hệ thống xác thực.

**Ranh giới tin cậy quan trọng:** Không mặc định `SecurityContextHolder` của HTTP request sẽ hiện diện trong thread thực thi MCP callback, đặc biệt khi SDK/server xử lý bất đồng bộ hoặc chuyển scheduler. `AuthenticatedActorProvider` phải được xây dựa trên cơ chế truyền context đã kiểm chứng theo từng request/call. Nếu không giữ được danh tính, tool phải **từ chối an toàn** thay vì chạy bằng quyền quá rộng của service account.

## 7. Đăng ký bean tool với `ToolCallbackProvider`

`@Tool` chỉ đánh dấu phương thức có thể dùng làm tool. Spring AI cần một provider để chuyển các phương thức ấy thành `ToolCallback` mà MCP Server starter có thể công bố.

```java
// config/McpToolsConfiguration.java
package com.example.ordersmcp.config;

import com.example.ordersmcp.tool.OrderMcpTools;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolsConfiguration {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderMcpTools orderMcpTools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(orderMcpTools)
                .build();
    }
}
```

`MethodToolCallbackProvider` đọc metadata từ những phương thức `@Tool` của object được cung cấp. Nhờ truyền **`OrderMcpTools` đã được Spring quản lý**, các dependencies, proxy và cấu hình của adapter được giữ nhất quán.

### 7.1. MCP Server starter có tự công bố provider không?

Trong các dòng Spring AI hỗ trợ công bố tool callbacks qua MCP starter, auto-configuration thu thập bean `ToolCallbackProvider` phù hợp và đăng ký chúng cho server. Tuy nhiên tên thuộc tính, API và cơ chế auto discovery có thể thay đổi giữa các phiên bản.

**Cần xác minh bằng thực tế:**

- Spring context có bean `orderMcpTools` và `orderToolCallbacks` hay không?
- Bean provider có callback tên `get_order_status` hay không?
- MCP Server đã khởi tạo với capabilities `tools` hay chưa?
- Một MCP Client đúng revision/transport gọi `tools/list` có nhận công cụ và input schema đúng không?

Một chương trình khởi động thành công không đảm bảo provider đã được MCP Server sử dụng. Nếu tool không xuất hiện, kiểm tra **wiring của Spring** trước rồi mới xét lỗi mô hình.

### 7.2. Tránh đăng ký trùng và tên trùng

Có thể vô tình công bố cùng tool hai lần khi:

- Một provider thủ công và một cấu hình khác cùng quét một object.
- Cùng phương thức được đưa vào nhiều bean providers.
- Hai server/nhóm tool dùng cùng tên `get_order_status` nhưng semantics khác nhau.

Tùy runtime, tên trùng có thể gây lỗi, bị loại hoặc định tuyến ngoài mong đợi. Giữ danh sách tool rõ ràng, chỉ đăng ký một lần và phân biệt tên khi hai thao tác nghiệp vụ khác nhau. Khi nối nhiều MCP Servers vào một `ChatClient`, kiểm tra quy tắc namespace/alias mà adapter áp dụng.

## 8. Spring bean lifecycle và phạm vi bean

Tool adapter phần lớn có thể là singleton vì nó **không giữ trạng thái người dùng** và chỉ phụ thuộc vào các service có thiết kế thread-safe. Nhưng không nên lưu:

```java
// Anti-pattern: token và userId mutable trong singleton dùng chung.
class UnsafeToolState {
    private String currentUserId;
    private String bearerToken;
}
```

Khi nhiều người dùng gọi MCP Server đồng thời, request này có thể ghi đè giá trị của request khác. Thay vào đó:

- Nhận context đã xác thực theo từng call.
- Dùng immutable local variables/DTO và cơ chế context propagation phù hợp transport.
- Tránh giữ entity JPA, transaction hoặc request-scoped dependencies lâu hơn thời gian call.
- Nếu cần `@RequestScope`, xác minh MCP callback được thực thi trong đúng request context; với stdio hoặc xử lý sau khi HTTP request kết thúc, request scope có thể không tồn tại.
- Nếu SDK quản lý server/client beans qua Spring, để framework đóng connection/process khi context shutdown; không tự tạo phiên hoặc bean MCP mới mỗi lần tool được gọi.

### Ví dụ ranh giới transaction proxy

```java
@Service
class OrderUpdateService {

    @Transactional
    public void updateOrder(String orderId) {
        // Ghi dữ liệu qua repository
    }

    public void updateViaSelfCall(String orderId) {
        updateOrder(orderId); // Gọi nội bộ; có thể bỏ qua Spring proxy.
    }
}
```

Ví dụ trên mô tả một lỗi AOP phổ biến: `@Transactional` trên method được gọi nội bộ bằng `this` không nhất thiết kích hoạt advice trong cơ chế proxy mặc định. Tool adapter nên gọi trực tiếp **method public trên service bean được inject**, và test transaction/rollback ở tầng service riêng.

## 9. Kết quả tool: DTO rõ ràng và schema có ích

MCP tool trả về dữ liệu mà host có thể đưa lại vào mô hình. Vì vậy output cần:

- Cấu trúc ổn định, tên trường thể hiện nghiệp vụ.
- Giá trị rõ nghĩa (`IN_TRANSIT`, `DELIVERED`), kèm timestamp hoặc trạng thái freshness nếu cần.
- Không chứa trường bí mật, entity proxy, stack trace, token, dữ liệu riêng tư ngoài phạm vi.
- Phân biệt “không có dự kiến giao” với “dự kiến chắc chắn ngày X”.
- Giới hạn kích thước; nếu dữ liệu nhiều, nên trả pagination/summary phù hợp.

Ví dụ một kết quả tool có cấu trúc:

```json
{
  "orderId": "DH-42",
  "deliveryStatus": "IN_TRANSIT",
  "updatedAt": "2026-11-28T08:00:00Z"
}
```

MCP SDK/adapter có thể chuyển giá trị Java sang các khối nội dung trong `CallToolResult`; cách hỗ trợ structured content và `outputSchema` thay đổi theo protocol revision/SDK. Không giả định một Java `record` sẽ tự sinh output schema hoàn chỉnh trong mọi bản.

### Kiểm tra input schema thật

Java method nhận `String orderId` và có `@ToolParam`. Spring AI có thể suy ra đối số cần dùng và mô tả; tuy nhiên regex trong thân method **không tự động trở thành `pattern` JSON Schema**. Nếu cần schema ràng buộc chặt, dùng cơ chế sinh/customize schema mà phiên bản Spring AI đang dùng hỗ trợ, rồi kiểm tra metadata từ `tools/list`. Server vẫn cần validation runtime.

Ví dụ kỳ vọng tối thiểu đối với `inputSchema`:

```json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "description": "Mã đơn hàng, ví dụ DH-42."
    }
  },
  "required": ["orderId"]
}
```

Đây là **mẫu minh họa**, không phải cam kết từng thuộc tính của schema do provider tự sinh. Tên property phải nhất quán với tham số mà tool nhận, không dùng tên `id` ở schema nhưng đòi `orderId` trong code.

## 10. Validation và phân quyền là hai kiểm tra khác nhau

Validation kiểm tra **hình dạng và tính hợp lệ** của input. Authorization kiểm tra **ai được làm gì với tài nguyên nào**.

| Kiểm tra | Ví dụ | Lớp chịu trách nhiệm |
|---|---|---|
| JSON Schema | `orderId` là string, bắt buộc | Tool definition / client / server validator |
| Định dạng | `DH-42` hợp lệ, `abc` không hợp lệ | Tool adapter hoặc service |
| Nghiệp vụ | Đơn có trạng thái phù hợp yêu cầu | `OrderQueryService` / domain |
| Xác thực | Người gọi hiện tại là ai? | Hạ tầng auth/transport + actor resolver |
| Phân quyền | Người này được xem DH-42 không? | Service/backend/repository theo owner/tenant |
| Rate limit | Một user gọi `get_order_status` quá nhiều lần | Gateway/server policy |
| Giới hạn dữ liệu | Chỉ trả trường cần thiết | DTO/serializer/server policy |

Không coi metadata `@Tool(description = "chỉ dành cho quản trị viên")` là bảo vệ quyền. Mô hình có thể đề nghị tool call sai; MCP Client khác cũng có thể gọi trực tiếp `tools/call`. **MCP Server phải cưỡng chế quyền**, kể cả khi một câu trả lời mô hình nghe có vẻ hợp lệ.

### Truyền danh tính qua HTTP MCP

Với MCP Server chạy HTTP, có thể dùng Spring Security để xác thực token tại endpoint. Một request MCP có thể được dispatch tới callback trên executor khác thread Servlet. Không nên viết actor resolver chỉ đọc một `ThreadLocal` nếu chưa xác nhận propagation.

Các chiến lược cần cân nhắc:

1. Truyền token hoặc principal đã xác thực theo context có scope rõ cho **mỗi MCP request**.
2. Tại callback, lấy context qua cơ chế SDK/Spring Security mà bản đang dùng hỗ trợ hoặc qua adapter được xác minh.
3. Phía service/backend kiểm tra quyền theo danh tính và tài nguyên, không tin tham số do mô hình cung cấp.
4. Khi thiếu context hoặc không thể kiểm chứng user, trả lỗi truy cập.
5. Với multi-tenant, mọi truy vấn cần tenant scope; không chỉ kiểm tra `orderId`.

Với `stdio`, client/server thường chạy trong môi trường local và không mặc định có bearer identity của người dùng cuối. Phải xác định rõ trust boundary và cách cấp quyền; không xem quyền của process như quyền đọc vô hạn mọi đơn hàng.

## 11. Xử lý lỗi từ service lên tool result

Một lời gọi MCP có nhiều tầng lỗi:

```text
Client -> Transport -> MCP JSON-RPC -> Tool adapter -> Service -> Backend
```

Bảng phân loại:

| Nguồn lỗi | Ví dụ | Hành vi mong muốn |
|---|---|---|
| Transport | Mất kết nối HTTP, timeout, process stdio chết | Client thấy lỗi kết nối; host thông báo chưa lấy được dữ liệu |
| Protocol | Sai tên method, sai revision hoặc message không hợp lệ | Lỗi MCP/JSON-RPC theo hợp đồng |
| Input validation | Thiếu `orderId` hoặc sai định dạng | Tool không chạy backend; trả lỗi có thể hiểu |
| Authorization | Người gọi không được xem đơn | Từ chối không lộ chi tiết đơn thuộc người khác |
| Business | Đơn không còn ở trạng thái cho phép hành động | Trả mã/thông điệp nghiệp vụ phù hợp |
| Backend | DB lỗi, REST API không sẵn sàng | Lỗi tạm thời, không bịa thông tin, không lộ stack trace |
| Serialization | DTO không chuyển được thành tool result | Ghi log kỹ thuật đã làm sạch; trả lỗi ổn định |

Một JSON-RPC request `tools/call` có thể xử lý thành công ở mức giao thức nhưng `CallToolResult` biểu thị **lỗi thực thi công cụ** (ví dụ `isError`). Điều đó khác với lỗi transport hoặc lỗi JSON-RPC. Việc exception Java được ánh xạ thành `CallToolResult` hay lỗi khác phụ thuộc SDK/adapter; hãy kiểm tra cách starter đang dùng chuyển exception.

### Phân loại exception trong ứng dụng

Có thể định nghĩa các loại:

```java
public class InvalidToolInputException extends RuntimeException {
    public InvalidToolInputException(String message) {
        super(message);
    }
}

public class OrderNotVisibleException extends RuntimeException {
    public OrderNotVisibleException() {
        super("Không tìm thấy đơn hàng phù hợp với quyền truy cập");
    }
}
```

Các class trên thuộc **từng file Java riêng** trong dự án thật. Adapter có thể chuẩn hóa thông điệp đầu ra cho client; tuy nhiên **không bắt tất cả exception rồi trả string “OK”**. Cần phân biệt lỗi, đảm bảo tool không báo thành công giả và giữ thông tin kỹ thuật chi tiết ở log nội bộ (không chứa bí mật).

Ví dụ không nên làm:

```java
@Tool(name = "get_order_status", description = "Tra cứu trạng thái đơn")
public String unsafeGetStatus(String orderId) {
    try {
        return service.readStatus(orderId);
    } catch (Exception ex) {
        return "DELIVERED"; // Sai: biến mọi lỗi thành kết quả thành công giả.
    }
}
```

Khi backend không sẵn sàng, phải nói “chưa tra cứu được” thay vì suy ra `DELIVERED`. Khi retry, chỉ retry lỗi tạm thời an toàn; với thao tác ghi, cần idempotency hoặc đối soát trạng thái.

## 12. Tái sử dụng service cho REST và MCP mà không lặp logic

Cùng `OrderQueryService` có thể được dùng từ REST controller truyền thống và tool adapter:

```mermaid
flowchart TD
    W["Frontend / mobile"] --> R["REST Controller"]
    A["AI Host / MCP Client"] --> T["@Tool OrderMcpTools"]
    R --> S["OrderQueryService"]
    T --> S
    S --> X["OrderReadRepository"]
```

Nguyên tắc chia lớp:

- REST controller xử lý hợp đồng HTTP của frontend, ví dụ path/query parameters, status code và HTTP representation.
- MCP tool adapter xử lý hợp đồng dành cho mô hình: tên, mô tả, tham số và tool result.
- Service thực thi quy tắc nghiệp vụ duy nhất.
- Repository/adapter downstream chịu trách nhiệm truy xuất dữ liệu.

Không cho MCP tool gọi nội bộ một REST controller cùng JVM chỉ để tái sử dụng logic. Điều đó tạo vòng HTTP/serialization không cần thiết và làm nhòe ranh giới trách nhiệm. Nếu backend thực sự nằm ở service khác, dùng REST client/gateway trong service adapter là hợp lý.

### Cảnh giác khi dùng Spring Cache và transaction

Cache chỉ có ích nếu dữ liệu cho phép dùng lại. Với thông tin theo người dùng/tenant, cache key phải bao gồm phạm vi danh tính hoặc chỉ cache dữ liệu đã được phép chia sẻ; tránh trả kết quả user A cho user B.

Transaction và security annotations thông qua Spring AOP cần được gọi qua bean proxy phù hợp. Tool method có thể được SDK thực thi bằng reflection; nên **đặt transaction/rule nghiệp vụ ở service được inject** và kiểm tra cách proxies vận hành thay vì gắn mọi annotation AOP lên method tool.

## 13. MCP Client khám phá tool và `ChatClient` sử dụng kết quả

Sau khi MCP Server hoạt động, MCP Client phía ứng dụng AI có thể:

1. Kết nối đúng transport và protocol revision.
2. Khám phá tools bằng `tools/list`.
3. Chuyển tool definitions thành `ToolCallback`/`ToolCallbackProvider` để đưa vào `ChatClient`.
4. Khi mô hình yêu cầu `get_order_status({"orderId":"DH-42"})`, gọi MCP `tools/call`.
5. Đưa kết quả vào cuộc hội thoại để mô hình trả lời.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as ChatClient
    participant L as Mô hình
    participant C as MCP Client
    participant S as MCP Server
    participant T as OrderMcpTools
    participant B as OrderQueryService
    C->>S: tools/list
    S-->>C: get_order_status + inputSchema
    U->>A: DH-42 đã giao chưa?
    A->>L: Prompt + tool definitions
    L-->>A: get_order_status(orderId=DH-42)
    A->>C: ToolCallback
    C->>S: tools/call
    S->>T: getOrderStatus("DH-42")
    T->>B: getVisibleStatus(orderId, actorId)
    B-->>T: OrderStatusView
    T-->>S: DTO
    S-->>C: CallToolResult
    C-->>A: Tool result
    A->>L: Dữ liệu công cụ
    L-->>A: Trả lời có căn cứ
    A-->>U: Trạng thái đã xác minh
```

Trên ứng dụng AI, có thể cấu hình `ChatClient` nhận provider:

```java
// Ví dụ wiring ở ứng dụng tiêu thụ, nơi MCP Client đã tạo provider phù hợp.
@Bean
ChatClient assistant(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpToolCallbacks
) {
    return builder
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
}
```

Nếu `tools/list` chạy được nhưng chatbot không gọi tool, kiểm tra việc provider **được đăng ký ở ứng dụng tiêu thụ**, model đã nhận tool schema chưa, và mô hình có chọn tool không. Việc Spring bean `OrderMcpTools` tồn tại ở server không tự đưa nó sang một `ChatClient` ở tiến trình khác.

### Tools khác resources và prompts

MCP Server cũng có thể công bố resources và prompts. Tuy nhiên:

- `@Tool` và `ToolCallbackProvider` phục vụ **tools**.
- Resource (ví dụ `orders://policies/return`) dùng cơ chế resource registration/read phù hợp SDK.
- Prompt template có cơ chế prompt registration/get riêng.

Không suy rằng đăng ký tool bean sẽ tự công bố resource hoặc prompt. Khi ứng dụng cần cả ba khả năng, kiểm tra riêng `tools/list`, `resources/list`, `prompts/list` và các method thực thi tương ứng.

## 14. Chọn sync hoặc async cho tool bean và service

Với WebMVC/Spring AI MCP Server `type: SYNC`, một tool Java đơn giản như `getOrderStatus` là sync và có thể gọi service JDBC blocking. Cần cấu hình timeout, thread pool và giới hạn đồng thời thích hợp.

Nếu MCP Server/SDK sử dụng API async hoặc WebFlux:

- Không chạy JDBC/REST client blocking ngay trên event loop.
- Có thể tách blocking operation sang scheduler/worker pool có giới hạn, hoặc dùng backend reactive phù hợp.
- Một method trả `Mono` không chứng minh nội dung bên trong non-blocking.
- Không gọi `block()` trên event loop chỉ để ép kết quả cho adapter.
- Xác nhận Spring Security/request context được truyền đúng qua scheduler và callbacks.

Ví dụ ở tầng gateway ứng dụng:

```java
Mono<OrderStatusView> readOrderAsync(String id, String actorId) {
    return Mono.fromCallable(() -> orders.getVisibleStatus(id, actorId))
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(3));
}
```

Đây là **mẫu phối hợp Reactor cho một service blocking**, không phải API đăng ký tool chính thức của MCP Java SDK. Một SDK async client và server sync vẫn có thể giao tiếp qua MCP nếu transport/revision tương thích; execution model ở hai phía là quyết định Java độc lập.

## 15. Kiểm thử theo lớp: từ Spring bean tới MCP tool call

Một test giá trị phải chứng minh đúng **business rule, tool metadata, kết nối và error handling**.

### 15.1. Unit test service nghiệp vụ

Mock `OrderReadRepository` và kiểm tra:

- Đơn thuộc user được phép trả DTO đúng.
- Đơn không tồn tại hoặc ngoài phạm vi user báo `OrderNotVisibleException`.
- Không trả `ownerId` hoặc trường nhạy cảm.
- Repository được gọi đúng phạm vi user/tenant.

Ví dụ test bằng Mockito/JUnit (minh họa):

```java
@Test
void returnsOnlyVisibleOrderStatus() {
    OrderReadRepository repository = mock(OrderReadRepository.class);
    OrderRow row = new OrderRow(
        "DH-42", "user-1", "IN_TRANSIT",
        Instant.parse("2026-11-28T08:00:00Z")
    );
    when(repository.findVisibleById("DH-42", "user-1"))
            .thenReturn(Optional.of(row));

    OrderQueryService service = new OrderQueryService(repository);

    OrderStatusView result = service.getVisibleStatus("DH-42", "user-1");

    assertEquals("DH-42", result.orderId());
    assertEquals("IN_TRANSIT", result.deliveryStatus());
    verify(repository).findVisibleById("DH-42", "user-1");
}
```

Test này không tạo Spring context, do đó không kiểm thử `@Transactional`. Nếu cần xác nhận proxy/transaction behavior, thêm integration test với Spring context và transaction manager thật.

### 15.2. Unit test tool adapter

Mock service và `AuthenticatedActorProvider`:

```java
@Test
void validatesInputBeforeCallingService() {
    OrderQueryService service = mock(OrderQueryService.class);
    AuthenticatedActorProvider actors = mock(AuthenticatedActorProvider.class);
    OrderMcpTools tools = new OrderMcpTools(service, actors);

    assertThrows(IllegalArgumentException.class,
            () -> tools.getOrderStatus("not-an-order-id"));

    verifyNoInteractions(service, actors);
}
```

Bổ sung ca hợp lệ để xác nhận adapter lấy actor đã xác thực và gọi service với **cùng actor của request**, không đưa một user ID do mô hình truyền vào.

### 15.3. Spring context test kiểm tra bean provider

Trong môi trường test, kiểm chứng:

- `OrderMcpTools` và `OrderQueryService` được Spring quản lý.
- `ToolCallbackProvider` tồn tại và có callback tên `get_order_status`.
- Nếu dùng AOP proxy, method service được gọi qua proxy trong đường xử lý thật.
- Bean không bị bỏ qua vì package nằm ngoài component scan, `@Profile` sai, qualifier sai hoặc nhiều implementation không được phân giải.
- Không có provider/tool được đăng ký lặp.

Một test có thể lấy `ToolCallbackProvider` từ context và đối chiếu tool definition, nhưng API để lấy `ToolCallback[]` cùng tên method có thể khác theo phiên bản Spring AI. Viết assertion theo API đã khóa.

### 15.4. MCP integration test

Khởi chạy MCP Server test (HTTP với port ngẫu nhiên hoặc stdio process fixture) và một MCP Client thực, theo đúng version/transport. Quy trình:

1. Client kết nối và hoàn thành lifecycle theo revision.
2. `tools/list` trả `get_order_status` với schema có `orderId`.
3. `tools/call` với `DH-42` và identity hợp lệ trả kết quả mong đợi.
4. Input thiếu/sai định dạng bị từ chối; repository không bị gọi.
5. Actor không có quyền không nhận được trạng thái đơn của người khác.
6. Backend timeout/lỗi trả thông báo đúng, không bịa kết quả.
7. Nếu server dùng HTTP, kiểm tra endpoint, auth headers, session và TLS/test gateway khi có.
8. Với nhiều người dùng đồng thời, không lẫn quyền, session hoặc token.
9. Khi MCP Client disconnect, kiểm tra server tài nguyên được giải phóng.

Không để integration test sử dụng URL hoặc credential production. Dùng fixture database/backend, model giả và actor có danh tính test.

### 15.5. End-to-end qua `ChatClient`

Dùng một fake ChatModel có thể phát tool call xác định hoặc môi trường model test được kiểm soát:

- Prompt “DH-42 đã giao chưa?” kích hoạt `get_order_status`.
- Tool callback thật gửi `tools/call` sang MCP Server.
- Kết quả chính xác được đưa lại vào model; câu trả lời phản ánh `deliveryStatus` đã xác minh.
- Khi backend lỗi hoặc trả thiếu dữ liệu, chatbot nói **chưa thể xác minh**, không đoán trạng thái.
- Câu hỏi khái niệm không cần tool thì không gọi `get_order_status` vô ích.

**Chỉ nhìn câu trả lời chatbot không đủ để khẳng định đã gọi MCP.** Cần trace/counter ở callback, MCP Client/Server hoặc mock có kiểm soát để xác thực thực thi.

## 16. Lỗi thường gặp khi kết nối tool với Spring beans

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra/xử lý |
|---|---|---|
| `NoSuchBeanDefinitionException` cho service | Class thiếu `@Service`, nằm ngoài component scan hoặc bean điều kiện không thỏa | Kiểm tra package root, bean definitions, profiles |
| `NoUniqueBeanDefinitionException` | Nhiều implementation cùng interface | Dùng `@Qualifier`/`@Primary` hoặc cấu hình rõ |
| Tool Java chạy trực tiếp nhưng `tools/list` rỗng | Provider chưa được server thu thập | Kiểm tra bean `ToolCallbackProvider`, starter và cấu hình server |
| Tool xuất hiện nhưng tên không đúng | Tên `@Tool` khác kỳ vọng hoặc adapter chuẩn hóa | Đọc tool definitions từ `tools/list` |
| Tool có tên nhưng gọi lỗi parameter | `@ToolParam`/schema và Java signature không khớp | So JSON inputSchema, tên property và validation |
| DB transaction không hoạt động | Service được tạo bằng `new`, self-invocation hoặc thiếu transaction manager | Dùng Spring bean được inject; test proxy/transaction |
| HTTP client đã auth nhưng tool thiếu identity | Security context không được propagate vào callback | Kiểm tra per-call principal và luồng thực thi |
| Hai user thấy chung kết quả | Cache key thiếu tenant/user hoặc singleton giữ mutable identity | Sửa scope/cache/authorization và test concurrency |
| Tool gọi backend chậm | Timeout/pool/transport, thread bị giữ | Đo từng chặng, giới hạn concurrent calls |
| MCP Client kết nối nhưng `ChatClient` không gọi tool | Client provider chưa được đăng ký với model runtime | Kiểm tra tool definitions và callback wiring phía host |
| Exception thành HTTP 500 khó hiểu | Tool lỗi chưa được ánh xạ ở adapter/SDK | Phân loại lỗi transport, protocol và tool execution |
| Một thao tác ghi bị thực thi hai lần | Retry sau timeout, thiếu idempotency | Thiết kế operation ID, đối soát và transaction |

### Một trình tự chẩn đoán dễ áp dụng

**Spring context → provider callbacks → MCP `tools/list` → MCP `tools/call` → service/backend → `ChatClient` → câu trả lời cuối.**

Nhờ kiểm tra từng ranh giới, ta tránh mất thời gian chỉnh prompt khi nguyên nhân thật là bean chưa được tạo, hoặc chỉnh YAML transport khi lỗi thật nằm ở authorization.

## 17. Bài thực hành: chuyển một service hiện có thành MCP tool

**Bối cảnh:** Nhóm đã có một `OrderQueryService` phục vụ REST API và muốn bổ sung khả năng để chatbot hỏi trạng thái đơn hàng. Không thay đổi cách REST sử dụng nghiệp vụ.

**Yêu cầu triển khai:**

1. Tạo DTO `OrderStatusView` chỉ có các trường cần cung cấp.
2. Giữ quy tắc truy vấn và phân quyền trong `OrderQueryService`, với repository/gateway đã được inject.
3. Tạo `OrderMcpTools` làm Spring bean riêng, inject service và actor provider.
4. Gắn `@Tool(name = "get_order_status")` và mô tả nêu rõ khi dùng/không dùng; mô tả `orderId` bằng `@ToolParam`.
5. Đăng ký adapter vào `ToolCallbackProvider`.
6. Bật MCP Server starter qua HTTP Streamable hoặc stdio, chọn đúng protocol revision với MCP Client.
7. Dùng `tools/list` để xác nhận metadata và `tools/call` để đọc đơn `DH-42` bằng một danh tính test có quyền.
8. Thử input sai, đơn của user khác, lỗi backend và timeout; không lộ dữ liệu hoặc chi tiết stack trace.
9. Kết nối MCP Client từ ứng dụng `ChatClient`, đảm bảo model nhận tool definition và lời gọi thực sự đi tới server.
10. Thêm test chứng minh REST controller và MCP tool đều đi qua **cùng service** nhưng giữ hợp đồng response riêng.

### Tiêu chí nghiệm thu

| Kiểm chứng | Điều kiện đạt |
|---|---|
| Bean graph | Spring tạo tool adapter, service, repository, actor provider và provider chính xác |
| Tách lớp | Tool không chứa SQL/REST client và service không phụ thuộc `ChatClient` hoặc metadata prompt |
| Metadata | `tools/list` trả đúng name, description, inputSchema |
| Kết quả | `tools/call` trả dữ liệu của đơn có quyền và DTO đúng |
| Phân quyền | Không thể xem đơn người khác dù biết `orderId` |
| Xử lý lỗi | Không bịa trạng thái khi backend lỗi; input sai bị từ chối |
| Tích hợp AI | Có dấu vết `ChatClient` → MCP Client → MCP Server → service |
| Vận hành | Timeout, auth, transport và log được cấu hình phù hợp môi trường |

## 18. Những nguyên tắc nên giữ khi mở rộng nhiều tools

Khi công bố thêm `search_orders`, `get_return_policy` hoặc `request_order_cancellation`:

- Chia tool adapter theo miền nghiệp vụ hoặc nhóm hành động; giữ tên, mô tả và schema nhất quán.
- Cho service quyết định chính sách, transaction và quyền, không lặp code trong từng tool.
- Dùng DTO riêng cho kết quả; không cho mô hình thấy entity nội bộ.
- Tool đọc và tool ghi cần ranh giới khác nhau. Tool ghi có thể đòi xác nhận, khóa/idempotency và ghi audit.
- Nếu có tool hoạt động với hệ thống bên ngoài, bảo vệ credential và giới hạn retry theo tính chất thao tác.
- Tái sử dụng Spring beans singleton khi chúng stateless/thread-safe; không tích lũy identity hay request state trong fields.
- Với nhiều MCP Servers, quản lý tool name collisions và cơ chế chọn server.
- Khi service thay đổi hợp đồng, đánh giá tác động tới tool schema, output và các client đã tích hợp.
- Thay đổi metadata có thể khiến mô hình chọn tool khác; nên chạy lại bộ thử nghiệm chọn tool sau mỗi lần chỉnh tên/mô tả.

## Checklist trước khi bàn giao MCP Server tool

- [ ] `@Tool` nằm trên object được Spring quản lý hoặc được cấu hình chủ đích, không tạo tùy tiện ngoài DI.
- [ ] `ToolCallbackProvider` đăng ký đúng object và không trùng tên callback.
- [ ] Tool chỉ làm adapter; logic nghiệp vụ, transaction và quyền nằm trong service/backend.
- [ ] Dependency của adapter/service được inject bằng constructor rõ ràng.
- [ ] `@ToolParam` và JSON input schema được kiểm tra từ `tools/list`.
- [ ] Method tool xác minh đầu vào, server/backend xác thực danh tính và phân quyền theo tài nguyên.
- [ ] Không lưu principal/token của từng request trong singleton bean.
- [ ] Kết quả trả DTO không chứa entity/PII/bí mật ngoài phạm vi.
- [ ] Error mapping không biến lỗi thành kết quả thành công giả.
- [ ] Tên tool ổn định, không xung đột với công cụ khác trong host.
- [ ] MCP Client tương thích protocol revision và transport với server.
- [ ] `ChatClient` có provider phù hợp và log/traces xác nhận callback thật sự chạy.
- [ ] Unit test/service test, MCP integration test và trường hợp thiếu quyền/timeout đã được thiết kế.
- [ ] Transaction, cache, context propagation và hành vi cạnh tranh đã được kiểm tra khi cần.
- [ ] Không ghi access token, thông tin đơn hàng nhạy cảm hoặc stack trace nội bộ ra tool result/log công khai.

## Kết luận

Để kết nối công cụ với Spring bean và lớp dịch vụ nghiệp vụ trong `SPRING_AI_MCP`, hãy dùng **tool adapter mỏng** nhận metadata từ `@Tool`/`@ToolParam` và được đăng ký qua `ToolCallbackProvider`. Tool adapter ủy quyền cho **Spring service do container quản lý**, nơi đặt business rule, transaction và authorization; repository/gateway truy cập dữ liệu. MCP Server đảm nhận giao thức và transport, còn MCP Client/`ChatClient` phía host điều phối việc mô hình chọn tool.

Bằng cách kiểm chứng lần lượt Spring beans, tool metadata, `tools/list`, `tools/call`, quyền tài nguyên và vòng `ChatClient`, đội phát triển có thể tái sử dụng nghiệp vụ hiện có để xây công cụ AI đúng hợp đồng, có thể bảo trì và đủ căn cứ để triển khai.

### Tài liệu tham khảo

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `@Tool`, `@ToolParam`, `ToolCallbackProvider` và đăng ký tool.
- [Spring AI — MCP Overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html): MCP Server/Client và khả năng tương tác.
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): cấu hình và công bố MCP tools.
- [Spring Framework — Dependency Injection](https://docs.spring.io/spring-framework/reference/core/beans/dependencies/factory-collaborators.html): Spring beans và constructor injection.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): proxy và `@Transactional`.
- [MCP Specification — Tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools): tool metadata, listing và calling.
- [MCP Java SDK](https://java.sdk.modelcontextprotocol.io/): Java APIs và transport theo phiên bản.

**Ghi chú phiên bản:** Tên annotation, builder, starter, schema handling và transport properties cần đối chiếu Spring AI BOM, MCP Java SDK và MCP protocol revision thực tế. Các đoạn code trong bài trình bày ranh giới tích hợp và các mảnh cần thiết; muốn chạy hoàn chỉnh phải bổ sung implementation repository, authenticated actor provider, dependency security/transaction và cấu hình phù hợp hệ thống.

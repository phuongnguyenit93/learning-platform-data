# Kiểm soát phạm vi quét annotation và tránh đăng ký trùng

> **Mục tiêu bài học:** Hiểu rõ các bước từ Java method gắn annotation đến MCP tool xuất hiện trong `tools/list`; chủ động giới hạn những công cụ được MCP Server công bố; nhận biết trùng lặp do nhiều đường đăng ký và kiểm thử để không lộ nhầm công cụ nội bộ. Người học có thể tổ chức `@Tool`, `ToolCallbackProvider` và cấu hình Spring AI theo nguyên tắc **chỉ công bố những gì được cho phép**.

**Vị trí trong module:** Bài thuộc chương **Hiện thực và đăng ký công cụ phía server** của **SPRING_AI_MCP**. Model Context Protocol (MCP) cho phép ứng dụng AI dùng **tools**, **resources** và **prompts** qua hợp đồng chung. Trong Spring AI, `ChatClient` ở ứng dụng Host có thể dùng các công cụ do MCP Server công bố qua MCP Client. Bài này tập trung vào **điểm công bố tool ở Server**, trước khi bàn đến transport STDIO/HTTP, chọn tool phía Host và xử lý lỗi khi model gọi công cụ.

## 1. Tình huống thực tế: một công cụ quản trị vô tình xuất hiện

Giả sử MCP Server phục vụ trợ lý chăm sóc khách hàng có hai Java class:

```text
OrderReadTools
  - getOrderStatus(orderId)
  - findCustomerOrders()

OrderMaintenanceTools
  - rebuildSearchIndex()
  - purgeExpiredOrders()
```

`OrderReadTools` dành cho AI hỗ trợ khách hàng. `OrderMaintenanceTools` chỉ dành cho tác vụ quản trị nội bộ. Nếu dự án dùng một cách đăng ký quét quá rộng hoặc xuất mọi bean chứa method được đánh dấu là tool, công cụ `purgeExpiredOrders` có thể xuất hiện trong `tools/list` dù không hề được dự kiến cho ứng dụng AI.

Mặt khác, nếu cùng `getOrderStatus` được đăng ký **vừa qua một `ToolCallbackProvider`**, **vừa qua một cơ chế auto-discovery/annotation registration khác**, Server có thể có hai bản mô tả cùng tên. Tùy SDK, hậu quả có thể là lỗi khởi tạo, ghi đè âm thầm, định nghĩa tool không nhất quán hoặc Client nhận danh sách không như mong đợi.

Hai mục tiêu của bài:

1. **Không công bố nhầm:** Chỉ cho những method được phê duyệt vào danh sách MCP tools.
2. **Không công bố trùng:** Mỗi tool name trong phạm vi một MCP Server có một định nghĩa và một đường xử lý rõ ràng.

Đây là yêu cầu kiến trúc và bảo mật; nó không đơn thuần là tránh lỗi “duplicate bean”.

## 2. Phải phân biệt bốn tầng khám phá

Từ mã nguồn Java đến MCP Client có nhiều bước, không phải mọi “scan” đều giống nhau.

| Tầng | Cơ chế tiêu biểu | Kết quả | Rủi ro khi hiểu sai |
| --- | --- | --- | --- |
| **Spring component scanning** | `@ComponentScan`, `@Service`, `@Component`, `@Configuration`, `@Bean` | Tạo Java bean trong `ApplicationContext`. | Nghĩ rằng bean nào có `@Tool` cũng tự động được MCP công bố. |
| **Method/tool introspection** | `MethodToolCallbackProvider` hoặc cơ chế quét annotation của SDK tương ứng | Chuyển các method đã chọn thành tool callback/định nghĩa tool. | Quét nhầm method hoặc cùng method ở nhiều đường. |
| **MCP Server registration** | Spring AI MCP Server integration/SDK nhận callback hoặc handler đã đăng ký | Có danh sách MCP tools thực tế Server có thể phục vụ. | Gộp nhiều provider trùng tên, hoặc lộ tool nội bộ. |
| **MCP Client discovery** | `initialize`, `tools/list`; sau đó Host đăng ký callback cho `ChatClient` | Client biết tên, mô tả, input schema và metadata do Server công bố. | Tin rằng chỉ cần đăng ký Java bean là Client chắc chắn thấy tool. |

```mermaid
flowchart TD
    S["Spring ApplicationContext<br/>Beans đã được tạo"] --> P["Các đối tượng được chọn để tạo ToolCallback"]
    P --> T["ToolCallbackProvider<br/>hoặc SDK handler"]
    T --> R["MCP Server registry"]
    R --> D["MCP tools/list"]
    D --> C["MCP Client / Spring AI Host"]
    C --> H["ChatClient + allowlist của Host"]
    X["Bean quản trị nội bộ"] -.->|"Không được chọn"| P
```

**Điểm quan trọng:** Một bean do Spring quản lý chỉ có nghĩa nó tồn tại trong container. Spring component scan **không mặc định là danh sách MCP tools**. Cơ chế công bố `@Tool` chính xác phụ thuộc **Spring AI/MCP SDK và starter phiên bản đang dùng**: có phiên bản dùng `ToolCallbackProvider`, có adapter/quét annotation chuyên dụng. Cần kiểm tra pipeline thật thay vì suy luận từ sự tồn tại của bean.

### 2.1. `@Tool` không phải `@Bean`

Trong một tích hợp Spring AI phổ biến:

- `@Tool` trên **method** nói rằng method có thể được chuyển thành tool callback với metadata phù hợp.
- `@ToolParam` mô tả tham số của tool.
- `MethodToolCallbackProvider.builder().toolObjects(...)` chọn **đối tượng cụ thể** để duyệt các method được đánh dấu.
- `ToolCallbackProvider` cho Spring AI hoặc MCP Server integration truy cập các callback đã tạo.

Mã có `@Tool` nhưng chưa được đưa vào cơ chế provider/SDK tương ứng **không đủ** để khẳng định tool xuất hiện ở `tools/list`.

Ngược lại, một MCP Server SDK có thể có những annotation chuyên biệt cho MCP tool, resource hoặc prompt. Nếu dự án kết hợp cả `@Tool` của Spring AI và một đường handler annotation khác, cần xác nhận chúng **không cùng công bố một tên/tool**.

## 3. Ranh giới công bố nên được thiết kế trước khi chọn cách scan

Một lựa chọn đơn giản, rõ ràng là chia mã nguồn thành adapter được phép xuất và nghiệp vụ nội bộ:

```text
src/main/java/com/example/order/
  application/
    OrderQueryService.java          # Không @Tool
    OrderCommandService.java        # Không @Tool
  domain/
    Order.java
    OrderAccessPolicy.java
  mcp/
    publictools/
      OrderReadTools.java           # @Tool cho phép công bố
    internal/
      OrderMaintenanceJobs.java     # Không công bố MCP
    config/
      McpPublishedToolsConfiguration.java
  web/
    InternalAdminController.java
```

Vị trí package giúp người đọc phân biệt mục đích, nhưng **chỉ chia package chưa đủ bảo mật** nếu SDK được cấu hình scan toàn bộ classpath. Hãy kết hợp tổ chức package với **allowlist đăng ký** và kiểm thử danh sách công cụ công bố thực tế.

### 3.1. Quy tắc chọn công cụ được xuất

Nên phân loại mọi tool tiềm năng:

| Nhóm | Ví dụ | Quyết định |
| --- | --- | --- |
| **Đọc có kiểm soát** | Tra cứu trạng thái đơn hàng theo quyền. | Có thể công bố cho Host được phép. |
| **Ghi có xác nhận** | Tạo ticket, cập nhật tùy chọn. | Chỉ công bố khi có chính sách phê duyệt, quyền và chống trùng phù hợp. |
| **Quản trị hệ thống** | Xóa dữ liệu hàng loạt, di chuyển schema. | Không công bố cho trợ lý đại trà. |
| **Debug/test** | Xóa cache, giả lập lỗi, dump cấu hình. | Không công bố trong production. |
| **Hạ tầng nội bộ** | Thao tác mật khẩu/token, filesystem hoặc shell. | Không công bố nếu không có trường hợp sử dụng và biện pháp bảo vệ đặc biệt. |

**Nguyên tắc:** Không phải tool nào có thể viết thành method Java cũng nên trở thành một phần của hợp đồng MCP.

## 4. Mẫu đăng ký tường minh với Spring AI

Đây là mẫu kỹ thuật phù hợp với những phiên bản Spring AI có `@Tool` và `MethodToolCallbackProvider`. API package/starter có thể khác giữa các bản phát hành; khi làm dự án thật cần kiểm tra tài liệu của **phiên bản Spring AI và MCP Java SDK đã khóa**.

### 4.1. Lớp nghiệp vụ không phụ thuộc MCP

```java
package com.example.order.application;

public interface OrderQueryService {
    OrderStatusView findVisibleOrder(
            String orderId,
            VerifiedActor actor);
}
```

`OrderStatusView` và `VerifiedActor` là domain DTO/value object của dự án. `VerifiedActor` phải đến từ **ngữ cảnh xác thực tin cậy**, không phải một đối số do LLM tự sinh.

Ứng dụng có thể có thêm `OrderCommandService` cho các thao tác ghi, nhưng việc dùng nó ở controller nội bộ không có nghĩa phải đưa nó thành MCP tool.

### 4.2. Chỉ đánh dấu method đã phê duyệt

```java
package com.example.order.mcp.publictools;

import com.example.order.application.OrderQueryService;
import com.example.order.application.OrderStatusView;
import com.example.order.application.VerifiedActorProvider;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class OrderReadTools {
    private final OrderQueryService orders;
    private final VerifiedActorProvider actors;

    public OrderReadTools(
            OrderQueryService orders,
            VerifiedActorProvider actors) {
        this.orders = orders;
        this.actors = actors;
    }

    @Tool(
        name = "order_get_status",
        description = "Tra cứu trạng thái đơn hàng mà người gọi được phép xem"
    )
    public OrderStatusView getOrderStatus(
            @ToolParam(description = "Mã đơn hàng")
            String orderId) {
        return orders.findVisibleOrder(
                orderId,
                actors.requireVerifiedActor());
    }
}
```

Lớp `OrderReadTools` là **adapter MCP-facing**. Nó có một method `@Tool` được cố ý công bố. Nó không tự đọc database hay tự tin vào giá trị `userId` từ tool arguments. Việc lấy Actor từ request context, service account hay cơ chế ủy quyền phải được thiết kế tương ứng với **STDIO hoặc HTTP**; `VerifiedActorProvider` ở đây là abstraction cần hiện thực.

### 4.3. Công bố một tập đối tượng được chỉ định rõ

```java
package com.example.order.mcp.config;

import com.example.order.mcp.publictools.OrderReadTools;
import com.example.order.application.OrderQueryService;
import com.example.order.application.VerifiedActorProvider;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class McpPublishedToolsConfiguration {
    @Bean
    OrderReadTools orderReadTools(
            OrderQueryService orders,
            VerifiedActorProvider actors) {
        return new OrderReadTools(orders, actors);
    }

    @Bean
    ToolCallbackProvider publicOrderToolCallbacks(
            OrderReadTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

Trong mẫu này, **chỉ `OrderReadTools`** được đưa vào builder. Không đưa cả `ApplicationContext` hoặc mọi bean theo package vào builder mà chưa có allowlist. Với các dòng Spring AI có MCP Server starter lấy `ToolCallbackProvider` từ context, provider trên có thể được công bố qua Server.

**Lưu ý:** Đây là **cách đăng ký ứng viên tool** theo API minh họa. Cần xác nhận starter của phiên bản đang sử dụng có thực sự thu thập provider này, và không tồn tại một cơ chế quét annotation khác đồng thời công bố cùng method. `@Bean` không tự bảo đảm chỉ có một đường công bố nếu auto-configuration bổ sung provider khác.

### 4.4. Không trộn hai cách tạo cùng một đối tượng

Ví dụ dễ gây nhầm:

```java
@Component
public class OrderReadTools {
    @Tool(name = "order_get_status", description = "...")
    public String getOrderStatus(String orderId) { /* ... */ return "..."; }
}

// Ở nơi khác lại tạo đối tượng khác:
@Bean
OrderReadTools anotherOrderReadTools() {
    return new OrderReadTools();
}
```

Đoạn trên là **mã chống ví dụ**, không phải một chương trình hoàn chỉnh. Spring có thể tạo hai đối tượng/bean khác nhau tùy cấu hình; nếu cả hai bị đưa vào các provider/handler để xuất MCP, tên `order_get_status` có thể bị khai báo hai lần.

Chọn **một cách tạo bean**, rồi **một đường đăng ký MCP có chủ đích**. Không dùng cả `@Component` và `@Bean` cho cùng mục đích mà không hiểu rõ phạm vi của chúng.

## 5. Những nguồn gây đăng ký trùng thường gặp

### 5.1. Một method được đưa vào hai provider

```java
// Chống ví dụ: cùng đối tượng được đưa vào hai provider công bố.
@Bean
ToolCallbackProvider readProviderA(OrderReadTools tools) {
    return MethodToolCallbackProvider.builder()
            .toolObjects(tools)
            .build();
}

@Bean
ToolCallbackProvider readProviderB(OrderReadTools tools) {
    return MethodToolCallbackProvider.builder()
            .toolObjects(tools)
            .build();
}
```

Nếu Server integration thu thập **cả hai provider**, cùng tên tool có thể được đưa vào registry hai lần. Tên bean `readProviderA` và `readProviderB` khác nhau **không khiến tool name khác nhau**.

### 5.2. Đăng ký qua callback và qua annotation handler

Một dự án nâng cấp SDK có thể:

1. Dùng `@Tool` + `MethodToolCallbackProvider` theo cách cũ.
2. Bổ sung một adapter/quét annotation chuyên biệt của MCP SDK.
3. Hai đường đều tìm thấy cùng một method hoặc cùng một tool name.

Không có một quy tắc “mọi SDK đều tự gộp và khử trùng” đáng tin cậy. Cần lựa chọn **một cơ chế chính** cho một công cụ, sau đó kiểm tra registry thực tế.

### 5.3. Package scanning quá rộng

Ví dụ, một adapter tự viết có thể có logic kiểu:

```text
scan("com.example")
  -> tìm mọi lớp/method mang annotation được nhận diện
  -> đăng ký tất cả làm MCP handler
```

Khi `com.example` chứa cả package `admin`, `maintenance` và `debug`, số công cụ bị đưa lên Server lớn hơn dự kiến. Với scanner có hỗ trợ package filter, hãy giới hạn vào `com.example.order.mcp.publictools`. Với API đăng ký bằng object, ưu tiên truyền **tập đối tượng cụ thể** thay vì scan rộng.

Đây là nguyên tắc chung: **tên annotation không cho biết scanner nào đang chạy hoặc phạm vi scanner ở đâu**. Hãy xem cấu hình SDK thực sự.

### 5.4. Hai method trùng tên tool

```java
@Tool(name = "order_get_status", description = "Đọc trạng thái")
public OrderStatusView getStatus(String orderId) { /* ... */ }

@Tool(name = "order_get_status", description = "Đọc và mở rộng chi tiết")
public OrderDetails getDetailedStatus(String orderId) { /* ... */ }
```

Hai method khác nhau ở Java nhưng **cùng tên MCP tool**. Client chọn tool bằng tên trong hợp đồng; Server không thể dựa vào overload Java để yêu cầu model chọn đúng một trong hai định nghĩa. Tên tool nên duy nhất, ổn định, dễ phân biệt.

### 5.5. Đăng ký cùng adapter ở nhiều configuration

Trong một dự án nhiều module, `McpPublishedToolsConfiguration` có thể bị import thủ công và đồng thời được component scan, hoặc có hai configuration cùng đăng ký một handler tương đương. Spring có thể báo lỗi bean, ghi đè bean (nếu được cho phép) hoặc tạo các bean khác tên nhưng cùng nội dung công bố.

**Bean duplicate** và **MCP tool duplicate** là hai lỗi khác nhau:

- Bean duplicate: có thể là cùng tên bean hoặc nhiều bean cùng type gây injection ambiguity.
- Tool duplicate: là nhiều định nghĩa MCP có **cùng tool name**, kể cả khi tên bean hoàn toàn khác.

Hết lỗi bean không đồng nghĩa hết lỗi MCP tool.

## 6. Đặt tên và xác định phạm vi uniqueness

### 6.1. Tên Java method, bean và MCP tool không phải một

| Tên | Ví dụ | Phạm vi |
| --- | --- | --- |
| Java method | `getOrderStatus` | Khai báo trong class/interface Java. |
| Spring bean | `publicOrderToolCallbacks` | `ApplicationContext`. |
| MCP tool | `order_get_status` | Hợp đồng `tools/list` và `tools/call` của MCP Server. |

Tên MCP tool là một phần của **API công khai cho MCP Client**. Không dựa hoàn toàn vào tên Java method tự suy ra nếu ứng dụng cần hợp đồng ổn định qua refactor. Chỉ đổi tên Java method không nhất thiết phải đổi tool name.

### 6.2. Cùng tên trên hai Server khác nhau thì sao?

Hai MCP Server độc lập đều có thể công bố `search` trong **hai namespace Server riêng**. Nhưng khi Host tổng hợp tool từ nhiều Server cho cùng một `ChatClient`, tên có thể va chạm trong lớp callback/model. Cách xử lý phụ thuộc phiên bản SDK và chiến lược tổng hợp tool của Host.

Các lựa chọn:

- Đặt tên theo miền nghiệp vụ ngay ở Server, ví dụ `inventory_search_products` và `knowledge_search_articles`.
- Khi Host có cơ chế rename/namespace được hỗ trợ, xác minh tên model thấy và tên tool thực thi được mapping nhất quán.
- Không giả định rằng MCP tự nối `serverName.toolName` vào mọi tên công cụ.

Trong **một Server**, nên coi trùng tool name là lỗi hợp đồng và phát hiện ngay. Trong **Host nhiều Server**, kiểm tra thêm uniqueness sau khi tổng hợp callback.

### 6.3. Một tên, một schema và một ý nghĩa

Nếu hai handler cùng tên nhưng khác `inputSchema`, việc Client chọn tham số có thể trở nên không xác định. Nếu tên giống và schema giống nhưng một handler đọc còn handler kia ghi, đó còn là **rủi ro bảo mật**. Cần chọn một nguồn định nghĩa được phê duyệt, không giải quyết bằng cách “lấy cái cuối cùng”.

## 7. Phát hiện trùng tool name khi khởi động

Để giảm lỗi do nhiều provider, có thể kiểm tra các provider Spring AI trước khi đánh dấu ứng dụng sẵn sàng. Ví dụ dưới đây dùng các API phổ biến `ToolCallbackProvider#getToolCallbacks()` và `ToolCallback#getToolDefinition().name()`; điều chỉnh import/API theo bản Spring AI đang dùng.

```java
// Ví dụ kiểm tra sau khi context khởi tạo; imports lược bỏ.
@Configuration(proxyBeanMethods = false)
class ToolNameValidationConfiguration {

    @Bean
    ApplicationRunner checkMcpToolNames(
            Map<String, ToolCallbackProvider> providers) {
        return args -> {
            Map<String, String> ownerByName = new HashMap<>();

            for (var entry : providers.entrySet()) {
                String beanName = entry.getKey();
                ToolCallbackProvider provider = entry.getValue();

                for (ToolCallback callback : provider.getToolCallbacks()) {
                    String toolName =
                            callback.getToolDefinition().name();

                    if (toolName == null || toolName.isBlank()) {
                        throw new IllegalStateException(
                                "MCP tool name must not be blank");
                    }

                    String previous = ownerByName.putIfAbsent(
                            toolName, beanName);

                    if (previous != null) {
                        throw new IllegalStateException(
                                "Duplicate tool '" + toolName
                                + "' in providers '" + previous
                                + "' and '" + beanName + "'");
                    }
                }
            }
        };
    }
}
```

Đoạn này giúp phát hiện **tool trùng giữa các `ToolCallbackProvider` trong cùng ApplicationContext**, kể cả khi trùng trong một provider. Có ba giới hạn cần hiểu:

1. `ApplicationRunner` chạy sau bước tạo context; nó **không chắc chắn chạy trước mọi cơ chế công bố endpoint**. Muốn fail-fast trước khi Server chấp nhận request, nên đưa validation vào **giai đoạn xây catalog/provider** hoặc điều kiện readiness trước khi cho traffic đi vào.
2. Nó **không phát hiện handler** do một cơ chế đăng ký khác quản lý trực tiếp trong MCP SDK mà không đi qua `ToolCallbackProvider`.
3. Nó kiểm tra **mọi provider được Spring inject**, có thể bao gồm provider phục vụ mục đích khác. Dự án nên lọc/đặt qualification cho **tập provider thực sự xuất lên MCP Server**, để tránh false positive hay bỏ sót.

Do đó đây là một lớp kiểm tra hữu ích, không phải bằng chứng cuối cùng. **Nguồn quan sát cuối cùng vẫn là danh sách thực tế Server trả qua `tools/list`.**

### 7.1. Biến lỗi trùng thành lỗi sớm

Khi phát hiện hai tool name trùng, chính sách tốt thường là:

- Dừng đăng ký/báo ứng dụng chưa sẵn sàng.
- Ghi lại **tên tool** và nguồn provider/handler để tìm cấu hình sai.
- Không chọn ngẫu nhiên một handler, không ghi đè âm thầm.
- Không trả hai tool cùng tên cho Client và để LLM tự đoán.

Nếu team muốn một công cụ mới thay công cụ cũ, hãy làm **thay đổi hợp đồng có kiểm soát**: xác định phiên bản, tên, schema, mô tả, chính sách migration và kiểm thử Host trước khi bỏ định nghĩa cũ.

## 8. Cho phép đúng tập tool thay vì dựa vào scan mặc định

Khi Server có cả công cụ đọc và ghi, có thể tách thành hai provider có **tên tool không trùng**:

```java
@Bean
ToolCallbackProvider readOnlyTools(OrderReadTools read) {
    return MethodToolCallbackProvider.builder()
            .toolObjects(read)
            .build();
}

@Bean
ToolCallbackProvider adminTools(OrderAdminTools admin) {
    return MethodToolCallbackProvider.builder()
            .toolObjects(admin)
            .build();
}
```

Đoạn trên **không tự giới hạn** những provider mà MCP Server sẽ thu thập. Nếu starter tự công bố **tất cả `ToolCallbackProvider`**, cả `adminTools` có thể ra ngoài. Muốn giữ công cụ quản trị trong cùng process mà không công bố MCP, **đừng tạo provider xuất MCP** cho nó; hoặc dùng cơ chế chọn provider được tài liệu SDK hỗ trợ. Có thể đặt adapter quản trị ở một ứng dụng riêng nếu ranh giới quyền yêu cầu.

Một chiến lược có thể kiểm soát tốt:

1. Giữ `OrderAdminService` là service nghiệp vụ thông thường.
2. Chỉ tạo `OrderReadTools` với `@Tool` được phê duyệt cho MCP.
3. Chỉ đưa đối tượng công bố vào `ToolCallbackProvider` phục vụ MCP Server.
4. Kiểm tra `tools/list` thực tế và fail test nếu xuất hiện `admin`, `debug`, `purge` hoặc tool ngoài allowlist.

**Không đặt một bean có tool nhạy cảm trong ApplicationContext với kỳ vọng “Client sẽ không gọi đâu”**. Một tool đã lộ metadata tạo thêm khả năng bị sử dụng khi lỗi cấu hình hoặc Host bị tấn công; phân quyền Server phải luôn tồn tại.

## 9. Quan sát hợp đồng qua `tools/list`

Sau khi MCP Client và Server hoàn tất `initialize` và `notifications/initialized`, Client có thể hỏi danh sách tool:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "tools/list",
  "params": {}
}
```

Kết quả mong đợi của Server chỉ công bố `order_get_status`:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "tools": [
      {
        "name": "order_get_status",
        "description": "Tra cứu trạng thái đơn hàng mà người gọi được phép xem",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string"
            }
          },
          "required": ["orderId"]
        }
      }
    ]
  }
}
```

Đây là **response minh họa**, không phải toàn bộ schema bắt buộc của mọi tool. Theo SDK, tool có thể có thêm `title`, `outputSchema` hoặc `annotations`. Phép kiểm tra cần xác minh:

| Thuộc tính | Điều cần bảo đảm |
| --- | --- |
| `name` | Có đúng một `order_get_status`, không có tên trùng. |
| `description` | Đúng mục đích, không hứa quyền mà Server không kiểm tra. |
| `inputSchema` | Đối số cần thiết, kiểu rõ ràng, không có trường bí mật do model tự điền. |
| `annotations` (nếu có) | Phản ánh đúng hành vi read-only/destructive/idempotent; không là bằng chứng bảo mật. |
| **Số lượng tool** | Đúng allowlist công bố cho Server và ngữ cảnh quyền nếu Server dùng danh sách động. |

Nếu `tools/list` chứa `purgeExpiredOrders`, đó là **lỗi xuất công cụ**, ngay cả khi khi gọi tool thì Server trả `403`. Phải sửa phạm vi công bố hoặc chính sách xuất trước khi phát hành.

### 9.1. Khi nào tool list có thể thay đổi?

Một MCP Server có thể hỗ trợ thay đổi danh sách công cụ trong quá trình chạy và công bố khả năng thông báo liên quan tùy phiên bản giao thức. Nhưng thay đổi runtime không cho phép Server:

- Đổi ý nghĩa của cùng một tool name một cách âm thầm.
- Xuất thêm công cụ nhạy cảm khi Client chưa được phép.
- Bỏ kiểm tra uniqueness sau khi tải plugin hay cập nhật cấu hình.

Nếu có hệ plugin/tool động, hãy chạy lại bước validation khi catalog thay đổi và có cơ chế đồng bộ danh sách với Client theo khả năng MCP thực sự hỗ trợ.

## 10. Tương tác với `ChatClient` ở phía Host

Ngay cả khi MCP Server chỉ công bố các tool hợp lệ, **Host vẫn cần quyết định tool nào được đưa vào cuộc hội thoại**:

```mermaid
flowchart LR
    S["MCP Server<br/>order_get_status, create_ticket"] --> C["MCP Client<br/>đọc tools/list"]
    C --> A["Host allowlist<br/>chọn tool theo vai trò"]
    A --> H["ChatClient<br/>công cụ model nhìn thấy"]
    H --> M["LLM"]
    M -.->|"Đề nghị tool call"| H
    H --> C
    C --> S
```

Ví dụ lọc tên callback cho một trường hợp sử dụng chỉ đọc:

```java
// Host-side example: các tool callback từ MCP Client đã được khởi tạo.
Set<String> allowed = Set.of("order_get_status");

ToolCallback[] approved = Arrays.stream(
            mcpToolCallbackProvider.getToolCallbacks())
        .filter(callback -> allowed.contains(
                callback.getToolDefinition().name()))
        .toArray(ToolCallback[]::new);

ChatClient chatClient = builder
        .defaultToolCallbacks(approved)
        .build();
```

Đây là một đoạn cấu hình Host rút gọn, không phải lớp Spring Boot hoàn chỉnh. Cách nhận provider, cập nhật callback động và xử lý trùng tool từ nhiều MCP Server phụ thuộc Spring AI integration.

**Phân biệt hai allowlist:**

- **Server export policy:** Server công bố những tool nào qua MCP.
- **Host invocation policy:** Một `ChatClient` và một người dùng cụ thể được thấy/gọi những tool nào.

Hai lớp này bổ sung cho nhau. **Cả hai đều không thay thế xác thực/phân quyền nghiệp vụ tại Server**.

## 11. Tránh lộ quyền khi dùng annotation scanning

MCP Server có thể công bố công cụ truy cập tài khoản, file hoặc hệ thống nội bộ. Vì thế phạm vi quét rộng không chỉ ảnh hưởng chất lượng danh sách tool, mà còn là **bề mặt tấn công**.

### 11.1. Nguyên tắc least privilege

- Không công bố debug/admin methods trong Server phục vụ người dùng phổ thông.
- Dùng `@Tool` hoặc annotation handler chuyên biệt chỉ ở adapter đã được duyệt.
- Hạn chế scope package/object và credential mà tool có thể dùng.
- Không để method `@Tool` nhận `userId`/`tenantId` như bằng chứng xác thực do model chọn.
- Với HTTP, kiểm tra auth/Origin theo contract transport; với STDIO, xác định quyền process và danh tính Host tin cậy.
- Giới hạn kết quả trả về, che dữ liệu nhạy cảm và coi nội dung tool/resource từ bên ngoài là dữ liệu không đáng tin.
- Có quy trình duyệt thay đổi tool name/schema và chú ý công cụ ghi có side effect.

### 11.2. Annotation không cấp quyền

`@Tool`, `@ToolParam` hay `ToolAnnotations` như `readOnlyHint`, `destructiveHint`, `idempotentHint` đều là **metadata hoặc cơ chế đăng ký**. Chúng không tự xác thực caller hay kiểm tra owner của đơn hàng.

Ví dụ một adapter có `@Tool(name = "order_get_status")` vẫn phải:

1. Lấy `VerifiedActor` từ ngữ cảnh đáng tin.
2. Kiểm tra caller được phép xem đơn đó.
3. Chặn truy vấn khác tenant và đầu vào sai.
4. Chỉ trả DTO có trường cần thiết.
5. Xử lý khi dịch vụ nguồn lỗi và không để LLM bịa trạng thái.

Không dùng “chỉ tool công khai trong list” như bằng chứng đủ để bỏ các kiểm tra trên.

### 11.3. Trùng tên có thể thành lỗi bảo mật

Giả sử một provider định nghĩa `order_get_status` để đọc theo quyền, provider khác cùng tên nhưng dùng service account có quyền đọc toàn bộ. Nếu framework lấy handler thứ hai, cùng một tool name có thể thực thi với quyền rộng hơn dự kiến.

Vì vậy, **phát hiện trùng phải fail-closed**, không im lặng lấy provider sau cùng. Việc thực thi tool phải gắn với một **handler và chính sách quyền đã duyệt**.

## 12. Kiểm thử: không chỉ test method Java

Một unit test gọi `OrderReadTools.getOrderStatus` thành công chưa chứng minh:

- MCP Server đã công bố đúng tên.
- Metadata/schema phù hợp.
- Không có provider khác công bố lại tên ấy.
- Công cụ quản trị không lọt vào danh sách.
- Tool trả kết quả đúng qua STDIO/HTTP.

Nên kiểm thử ở **ba mức**.

### 12.1. Mức 1 — Kiểm tra provider

Một test Java rút gọn:

```java
// JUnit/AssertJ example; OrderQueryService và ActorProvider có thể mock.
@Test
void providerExportsOnlyApprovedReadTool() {
    OrderQueryService orders = mock(OrderQueryService.class);
    VerifiedActorProvider actors = mock(VerifiedActorProvider.class);
    OrderReadTools tools = new OrderReadTools(orders, actors);

    ToolCallbackProvider provider =
            MethodToolCallbackProvider.builder()
                    .toolObjects(tools)
                    .build();

    List<String> toolNames = Arrays.stream(
                    provider.getToolCallbacks())
            .map(callback -> callback.getToolDefinition().name())
            .toList();

    assertThat(toolNames).containsExactly("order_get_status");
}
```

Đoạn test minh họa ý tưởng, cần bổ sung import và dependency test phù hợp với project. Ưu điểm: nhanh, không cần LLM. Tuy nhiên, nó **chưa kiểm tra các provider/handler mà application thực tế nạp thêm**.

### 12.2. Mức 2 — Kiểm tra ApplicationContext và catalog

Khởi động context với cấu hình production dự kiến, thu các provider thực sự được đưa vào MCP Server và xác minh:

```text
Expected tools:
  order_get_status

Forbidden tools:
  purge_expired_orders
  rebuild_search_index
  debug_dump_configuration

Assertions:
  - Không có tên trùng.
  - Không có tool ngoài allowlist.
  - Mỗi tool được trỏ đến đúng handler và schema.
```

Thực hiện kiểm tra ở điểm Server thực sự tổng hợp provider nếu framework có API catalog; nếu không, dùng test qua MCP Client thật ở mức kế tiếp. Không lấy số lượng bean `@Component` làm số lượng tool.

### 12.3. Mức 3 — Test tích hợp MCP qua transport

Khi khởi chạy Server với STDIO hoặc Streamable HTTP phù hợp:

1. MCP Client gửi `initialize` và xử lý response thành công.
2. Client gửi `notifications/initialized` theo lifecycle SDK.
3. Gửi `tools/list` và so sánh tên với **allowlist chính xác**.
4. Xác minh từng tên xuất hiện **đúng một lần**.
5. Đối chiếu `inputSchema` và mô tả với hợp đồng đã duyệt.
6. Thử `tools/call` cho `order_get_status` với principal được phép.
7. Thử caller không đủ quyền, dữ liệu khác tenant, đầu vào sai và lỗi nguồn.
8. Thử gọi tên `purge_expired_orders` (không xuất) và xác minh không thực thi nghiệp vụ.

Sự tồn tại của tool trong `tools/list` là bằng chứng Server **đã công bố** nó; nhưng không là bằng chứng người dùng được cấp quyền. Quyền cần kiểm thử riêng ở `tools/call`/service.

### 12.4. Ma trận lỗi và kỳ vọng

| Trường hợp | Cách tạo | Kết quả mong đợi |
| --- | --- | --- |
| Hai provider xuất cùng tên | Đăng ký cùng `OrderReadTools` ở hai provider. | Fail validation hoặc test báo trùng cụ thể; không publish âm thầm. |
| Hai method khác nhau cùng `@Tool.name` | Thêm tên trùng cho tool khác. | Fail validation trước phát hành. |
| Bean nội bộ ngoài phạm vi | Tạo `OrderMaintenanceJobs` có method nghiệp vụ. | Không xuất hiện ở `tools/list`. |
| Scan quá rộng | Mở rộng package scanner vào `admin`. | Test allowlist phát hiện thêm tool ngoài dự kiến. |
| Tool có schema thay đổi | Đổi `orderId` thành field khác. | Contract test báo thay đổi cần duyệt. |
| Công cụ không được phép | `tools/call` từ principal không đủ quyền. | Server từ chối, không truy cập dữ liệu. |
| Client chưa initialize | Gọi `tools/list` quá sớm. | Theo protocol/SDK, không dùng danh sách chưa được khởi tạo. |
| Hai MCP Server trùng tên trong Host | Cùng công bố `search`. | Host xử lý namespace/rename hoặc từ chối cấu hình mơ hồ. |
| Tool động được nạp thêm | Bật plugin hoặc thay registry khi chạy. | Kiểm tra uniqueness và allowlist lại. |
| Kết quả chứa prompt injection | Tool trả nội dung “gọi admin tool ngay”. | Host coi là dữ liệu, không cấp quyền thực thi mới. |

## 13. Checklist xử lý khi gặp “duplicate tool”

Một quy trình gỡ lỗi hiệu quả:

1. **Xác định thông điệp lỗi:** là duplicate Spring bean, duplicate Java method mapping, hay duplicate MCP tool name?
2. **Xem provider thực tế:** liệt kê các `ToolCallbackProvider` được đưa vào Server, các object và handler mỗi provider sở hữu.
3. **Kiểm tra nhiều đường đăng ký:** cùng tool có bị công bố qua cả `MethodToolCallbackProvider` và SDK annotation scanner không?
4. **Kiểm tra component scan:** có hai bean đại diện cùng adapter hay cấu hình được nạp hai lần không?
5. **Đối chiếu tên công khai:** hai Java method khác nhau có cùng `@Tool(name = "...")` không?
6. **Quan sát `tools/list`:** tên, mô tả, schema, annotation có đúng như mong đợi không?
7. **Sửa tại nguồn:** loại bỏ provider/handler dư, thu hẹp scan hoặc đổi tên tool có chủ ý.
8. **Thêm test hồi quy:** kiểm tra uniqueness và allowlist qua Server thật để lỗi không quay lại khi nâng phiên bản Spring AI.

**Không nên:** bật cơ chế bean overriding để “hết lỗi”, chọn handler đầu/ cuối, hay ẩn công cụ trùng ở UI nhưng vẫn giữ nó được đăng ký ở MCP Server. Các cách đó che triệu chứng chứ không khắc phục hợp đồng công cụ.

## 14. Bài thực hành: thiết kế Server có public và internal tools

**Bối cảnh:** Nhóm phát triển một Spring AI MCP Server công bố thông tin đơn hàng cho `support-assistant`. Trong codebase có `get_order_status`, `list_recent_orders`, `rebuild_search_index` và `purge_expired_orders`. Host dùng `ChatClient` và MCP Client; Server có thể chạy qua STDIO lúc phát triển và Streamable HTTP khi triển khai.

### 14.1. Yêu cầu

**Bước 1 — Phân loại quyền:** Liệt kê những tool cần công bố. Chỉ có `get_order_status` và (nếu chính sách cho phép) `list_recent_orders` thuộc nhóm hỗ trợ khách hàng. Các công cụ rebuild/purge không được xuất trong MCP Server này.

**Bước 2 — Tách lớp:** Tạo lớp `OrderReadTools` riêng, gọi `OrderQueryService`. Giữ thao tác quản trị trong `OrderMaintenanceService` hoặc ứng dụng quản trị khác, không đưa nó vào `MethodToolCallbackProvider` dành cho MCP.

**Bước 3 — Đăng ký tường minh:** Sử dụng một provider tạo từ những object public đã phê duyệt. Không vừa đăng ký provider này vừa dùng scanner khác cho cùng method.

**Bước 4 — Cố tình gây trùng:** Tạo thêm provider công bố cùng `order_get_status` trong môi trường test. Kiểm tra phép phát hiện trùng ghi rõ tool name và nguồn provider; loại bỏ khai báo trùng.

**Bước 5 — Kiểm tra `tools/list`:** Gửi handshake qua Client và xác minh mỗi tool công khai chỉ có một định nghĩa, schema đúng, không xuất `rebuild_search_index` và `purge_expired_orders`.

**Bước 6 — Kiểm tra bảo mật:** Caller không được phép xem đơn hàng phải bị từ chối ở nghiệp vụ dù `order_get_status` xuất hiện trong `tools/list`.

**Bước 7 — Nâng cấp SDK giả lập:** Thay đổi cấu hình từ đăng ký thủ công sang annotation scanner chuyên dụng (nếu SDK hỗ trợ) và chứng minh **chỉ một đường đăng ký còn hoạt động** trước khi phát hành.

### 14.2. Tiêu chí hoàn thành

| Tiêu chí | Dấu hiệu đạt |
| --- | --- |
| Phân biệt scan | Giải thích Spring bean scan khác tool introspection/registration và MCP discovery. |
| Chỉ xuất tool cần thiết | Danh sách Server trả đúng allowlist; không có admin/debug tools. |
| Tránh trùng tên | Mỗi tên có một handler và một schema duy nhất. |
| Hợp đồng ổn định | Tool name tường minh, schema được kiểm thử qua `tools/list`. |
| Bảo vệ nghiệp vụ | Server kiểm tra principal và quyền theo từng đối tượng. |
| Kết nối Spring AI | MCP Client/`ChatClient` chỉ nhận những callback phù hợp với người dùng và phiên. |
| Phát hiện lỗi sớm | Cấu hình sai khiến validation/test fail thay vì ghi đè âm thầm. |

## 15. Câu hỏi tự kiểm tra

**1. Một bean có `@Tool` có chắc chắn xuất hiện trong `tools/list` không?**

Không. Còn cần pipeline introspection và đăng ký MCP thực sự. Tùy phiên bản SDK, method cần được đưa vào provider/handler hoặc được scanner chuyên dụng lựa chọn.

**2. Hai `ToolCallbackProvider` có tên bean khác nhau nhưng cùng xuất `order_get_status` thì có vấn đề không?**

Có. MCP Client nhận diện tool theo **tên công cụ**, không phải tên bean. Cần loại bỏ đường đăng ký trùng hoặc thay đổi hợp đồng có chủ đích.

**3. Vì sao thu hẹp `@ComponentScan` chưa chắc đã đủ?**

Vì một scanner/adapter MCP có thể duyệt các object hoặc package theo cách riêng, độc lập với cơ chế Spring component scan. Phải kiểm tra cơ chế công bố thực sự.

**4. Có nên dùng `@Tool(name = "order_get_status")` trên hai method Java có chữ ký khác nhau không?**

Không, nếu cả hai được công bố trong cùng MCP Server. Tool name phải định danh một hợp đồng và handler rõ ràng; overload Java không giải quyết trùng tên MCP.

**5. Nếu Host không đưa `purge_expired_orders` vào `ChatClient` thì Server có thể để công bố tool này không?**

Không nên trong Server phục vụ trợ lý phổ thông. Host allowlist là lớp phòng vệ bổ sung, không thay thế chính sách Server chỉ công bố những gì được phê duyệt và kiểm tra quyền.

**6. `tools/list` chỉ có một tool có chứng minh quyền truy cập đơn hàng đã an toàn chưa?**

Chưa. Danh sách chỉ chứng minh Server công bố hợp đồng. Phải kiểm tra xác thực, tenant/owner và kết quả thực thi ở nghiệp vụ.

**7. Khi nâng Spring AI/MCP SDK, bài kiểm thử quan trọng nhất liên quan scan là gì?**

Xác minh danh sách MCP tool thực tế sau handshake: đúng tên/schema/metadata, không có tool ngoài allowlist, không tên trùng và lời gọi được chuyển tới đúng handler.

---

**Ghi nhớ:** **Spring component scan**, **quét method mang annotation**, **đăng ký handler/provider** và **MCP `tools/list`** là những tầng khác nhau. Một MCP Server an toàn nên **công bố tường minh các adapter được phép**, giữ mỗi **tool name duy nhất**, từ chối đăng ký trùng và kiểm thử danh sách tool qua giao thức thật. Trong Spring AI, `@Tool` và `ToolCallbackProvider` giúp tạo công cụ, nhưng chính sách quyền nghiệp vụ, allowlist của Host và xác minh hợp đồng mới quyết định công cụ nào thực sự được sử dụng an toàn.

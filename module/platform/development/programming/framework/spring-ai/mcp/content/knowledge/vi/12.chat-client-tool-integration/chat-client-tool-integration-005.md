# Kết hợp công cụ cục bộ và MCP tools mà không trùng tên

## Mục tiêu bài học

Trong chương **Tích hợp công cụ MCP với Spring AI ChatClient** của module **SPRING_AI_MCP**, chúng ta giải quyết một tình huống rất thường gặp: một ứng dụng Spring Boot có **công cụ cục bộ** viết bằng `@Tool`, đồng thời kết nối một hoặc nhiều **MCP Server** để lấy công cụ từ xa. Nếu hai công cụ cùng được công bố bằng một tên, mô hình AI và hệ thống dispatch có thể chọn hoặc thực thi sai công cụ.

Sau bài học, bạn có thể:

- Phân biệt **tool cục bộ**, **MCP tool** và **ToolCallback** được cung cấp cho Spring AI `ChatClient`.
- Mô tả cách MCP Client khám phá `tools/list` rồi chuyển các công cụ được phép thành callback cho ứng dụng host.
- Nhận biết **va chạm tên** giữa local và remote, giữa nhiều MCP Servers, hoặc giữa các lần đăng ký callback.
- Thiết kế **quy ước đặt tên**, cơ chế kiểm tra trùng, danh sách công cụ được duyệt và chính sách xử lý xung đột rõ ràng.
- Kết hợp các callbacks với `ChatClient` **một lần, theo danh sách đã được kiểm tra**, tránh mặc định tên bean hoặc tên MCP Server sẽ tự tạo namespace.
- Giải thích cách dùng **alias có ánh xạ ngược** khi không sửa được tên tool ở server, mà không làm hỏng JSON Schema hoặc địa chỉ định tuyến lời gọi.
- Kiểm thử các tình huống chọn tool, sai schema, đổi danh mục, mất kết nối, phân quyền và tác động lặp của tool ghi dữ liệu.

**Bối cảnh:** Spring AI cung cấp khả năng dùng **MCP Server và MCP Client** để truy cập tools, resources và prompts qua hợp đồng Model Context Protocol. `ChatClient` là lớp host giao tiếp với mô hình; MCP Client kết nối tới server qua STDIO, Streamable HTTP hoặc một transport tương thích. Trong bài này, ta tập trung **danh mục tools được đưa tới mô hình và việc định tuyến chúng**, không thay thế các bài riêng về định nghĩa resource, prompt hay quản lý transport.

> **Lưu ý tương thích:** các ví dụ Spring AI dùng những khái niệm phổ biến như `@Tool`, `@ToolParam`, `ToolCallback`, `ToolCallbackProvider`, `MethodToolCallbackProvider` và `ChatClient.Builder`. Tên starter, bean, provider MCP, overload của `defaultToolCallbacks`/`toolCallbacks` và API đổi tên callback có thể thay đổi giữa các release. Cần xác nhận theo phiên bản Spring AI/MCP SDK đang dùng. Những đoạn mã tự viết về phát hiện tên trùng chỉ dùng các interface minh họa trong bài, còn đoạn tích hợp provider từ MCP có ghi rõ phần cần nối với môi trường thực tế.

## 1. Vì sao hai công cụ khác nguồn vẫn có thể trùng tên?

Giả sử một ứng dụng hỗ trợ bán hàng có:

- **Local tool:** `get_order_status`, lấy trạng thái đơn hàng từ bộ nhớ đệm nội bộ để hỗ trợ nhân viên.
- **MCP tool từ server `orders-mcp`:** `get_order_status`, đọc trạng thái đơn hàng chính thức từ hệ thống xử lý đơn.
- **MCP tool từ server `shipping-mcp`:** `get_order_status`, đọc trạng thái phát hàng theo mã đơn.

Ba công cụ có thể cùng trả kết quả dạng text và có input schema tương tự, nhưng **nguồn dữ liệu, độ mới, quyền truy cập và ý nghĩa trạng thái khác nhau**. Khi cả ba được chuyển cho một lần gọi `ChatClient` mà vẫn dùng tên `get_order_status`, nhiều vấn đề có thể xảy ra:

1. **Mô hình không phân biệt:** công cụ nào là cache, công cụ nào là hệ thống chính thức, công cụ nào là vận chuyển?
2. **API tool-calling của mô hình:** một số provider yêu cầu tên function/tool duy nhất trong một request; công cụ trùng tên có thể bị từ chối ngay.
3. **Registry/dispatcher:** nếu một implementation lưu callback theo khóa tên, callback có thể bị ghi đè, từ chối hoặc chọn không nhất quán.
4. **Quyền:** cùng tên nhưng một nguồn có dữ liệu rộng hơn, làm nguy cơ gọi nhầm công cụ có quyền cao.
5. **Quan sát lỗi:** log chỉ ghi `get_order_status` không đủ để xác định lỗi đến từ công cụ nào.

**Không dựa vào hành vi ngầm của framework** như “công cụ đăng ký sau sẽ thắng”. Nếu framework đang dùng có kiểm tra tên trùng sẵn, hãy tận dụng kiểm tra đó; ứng dụng vẫn nên **tự xác nhận tính duy nhất trước khi gửi danh mục cho mô hình**.

### Kiến trúc tổng quan

```mermaid
flowchart LR
    L["Local @Tool<br/>Java method"] --> LP["MethodToolCallbackProvider"]
    M1["MCP Server orders"] --> C1["MCP Client / callbacks"]
    M2["MCP Server shipping"] --> C2["MCP Client / callbacks"]
    LP --> G["Tool composition:<br/>kiểm tên + nguồn + quyền"]
    C1 --> G
    C2 --> G
    G --> A["Danh sách callbacks duy nhất<br/>theo từng phiên/người dùng"]
    A --> CC["Spring AI ChatClient"]
    CC <--> LLM["Mô hình AI"]
    CC --> E["Tool execution<br/>callback đã liên kết đúng"]
```

Điểm cốt lõi: **tên tool mà mô hình thấy là một định danh trong tập callbacks được cung cấp cho request**. Tên MCP Server hay tên kết nối chỉ là metadata của nguồn; chúng **không tự bảo đảm** tên tool được prefix.

## 2. Phân biệt bốn loại tên trong tích hợp Spring AI

Việc trùng tên thường xuất phát từ nhầm các cấp định danh khác nhau.

| Loại tên | Ví dụ | Dùng ở đâu? | Có tự chống trùng tool? |
| --- | --- | --- | --- |
| **Tên bean Spring** | `ordersToolProvider` | Dependency injection trong Spring context. | Không; bean khác tên vẫn có thể công bố tool cùng tên. |
| **Tên kết nối MCP** | `orders-prod` | Cấu hình MCP Client để chọn server. | Không; client có thể nhận cùng tên tool từ nhiều server. |
| **Tên tool trong MCP** | `get_order_status` | `tools/list` và `tools/call` của một MCP Server. | Duy nhất theo danh mục server cần được kiểm tra; không tạo namespace toàn cục cho host. |
| **Tên callback gửi tới mô hình** | `orders_get_order_status` | Schema tool-calling được cung cấp cho `ChatClient`. | Phải duy nhất trong danh mục **đang hoạt động** của request. |

Ví dụ hai MCP Servers đều công bố:

```json
{
  "name": "get_order_status",
  "description": "Tra cứu trạng thái đơn hàng",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": { "type": "string" }
    },
    "required": ["orderId"]
  }
}
```

Dù hai server dùng host, port và credentials khác nhau, tên trong `name` vẫn là cùng một chuỗi. Nếu host chuyển cả hai thành callback cho một request, phải có chiến lược tránh trùng.

**Một invariant thiết kế hữu ích:**

```text
Với mỗi request ChatClient:
  count(activeToolCallbacks) == count(unique(advertisedToolNames))
```

Nên kiểm tra invariant trước khi dựng model request, thay vì để tới lúc tool được gọi mới phát hiện xung đột.

## 3. Luồng từ local tool và MCP tool tới ChatClient

### 3.1. Tool cục bộ

Trong Spring AI, một phương thức Java được đánh dấu `@Tool` có thể được công bố dưới dạng callback. Ví dụ một công cụ chỉ định dạng mã đơn hàng:

```java
package com.example.assistant.tools;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class LocalOrderTools {

    @Tool(
        name = "local_format_order_ref",
        description = "Chuẩn hóa cách hiển thị mã đơn hàng, không đọc trạng thái"
    )
    public String formatOrderRef(
            @ToolParam(description = "Mã đơn, ví dụ ORD-1001")
            String orderId) {

        if (orderId == null
                || !orderId.matches("ORD-[0-9]{1,12}")) {
            throw new IllegalArgumentException("Mã đơn hàng không hợp lệ");
        }

        return "Đơn hàng " + orderId;
    }
}
```

Công cụ này không đọc dữ liệu nhạy cảm và có tên **`local_format_order_ref`**. Prefix `local_` giúp người đọc biết nguồn và phân biệt với chức năng đọc đơn hàng từ MCP Server. Tuy nhiên, **prefix chỉ là quy ước tên**, không tạo bảo mật hoặc xác thực.

Đăng ký local callback bằng `MethodToolCallbackProvider`:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;

ToolCallbackProvider localProvider =
        MethodToolCallbackProvider.builder()
                .toolObjects(localOrderTools)
                .build();
```

Biến `localOrderTools` là đối tượng `LocalOrderTools` được Spring inject hoặc ứng dụng tạo. `getToolCallbacks()` của provider cho ra callbacks có metadata như tên, mô tả và input schema tương ứng với công cụ được đánh dấu.

### 3.2. Tool từ MCP Server

MCP Client kết nối tới một server đã được phép truy cập và hoàn tất `initialize`, sau đó lấy danh mục bằng `tools/list`. Phía server có thể công bố:

```json
{
  "name": "orders_get_order_status",
  "description": "Đọc trạng thái đơn hàng chính thức theo mã đơn",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "description": "Mã đơn dạng ORD-1001"
      }
    },
    "required": ["orderId"]
  }
}
```

Ở host, tích hợp Spring AI MCP Client có thể cung cấp các **`ToolCallback`** tương ứng qua một provider/adapter. Khi `ChatClient` gọi callback này, adapter gửi `tools/call` tới đúng MCP Server.

Mẫu request thực tế giữa MCP Client và server:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "tools/call",
  "params": {
    "name": "orders_get_order_status",
    "arguments": { "orderId": "ORD-1001" }
  }
}
```

Đây là **giao thức từ host tới MCP Server**. Mô hình AI không trực tiếp gửi JSON-RPC đến server; nó đề xuất lời gọi theo danh sách tools mà `ChatClient` cung cấp, rồi host/tool callback thực hiện truyền tiếp.

### 3.3. Tập callbacks cuối cùng

Hệ thống cần tạo một tập như:

```text
local_format_order_ref       -> Java LocalOrderTools.formatOrderRef
orders_get_order_status      -> MCP server orders-prod
shipping_get_delivery_state  -> MCP server shipping-prod
```

Tên được chọn sao cho duy nhất và có ý nghĩa. Khi cần đổi tên tool do server bên ngoài công bố, phải có **adapter/alias hỗ trợ đổi tên một cách nhất quán**, không chỉ sửa chuỗi hiển thị trước khi gửi tới LLM.

## 4. Chính sách đặt tên tránh trùng từ thiết kế

**Lựa chọn tốt nhất là tránh trùng ngay tại nguồn** nếu bạn kiểm soát code của local tool và MCP Server.

Quy ước gợi ý:

```text
<nguon>_<dong_nghiep_vu>_<hanh_dong>

local_order_format_ref
orders_order_lookup_status
shipping_delivery_lookup_state
inventory_stock_lookup_quantity
billing_invoice_read_summary
```

Đây là **quy ước của ứng dụng**, không phải cú pháp tên bắt buộc trong giao thức MCP. Khi tích hợp với một model provider cụ thể, cần kiểm tra giới hạn về ký tự, độ dài tên và cấu trúc khai báo tool mà provider chấp nhận.

Nên ưu tiên:

- Tên **ổn định**: không chèn session ID, tenant ID, hostname động hay version server build vào tên mỗi lần gọi.
- Phân biệt nghiệp vụ: `orders_order_lookup_status` và `shipping_delivery_lookup_state` thể hiện hai ý nghĩa khác nhau.
- Chỉ dùng ký tự bảo thủ như chữ thường ASCII, chữ số và dấu gạch dưới để dễ tương thích nhiều provider.
- Không có tên chung chung như `search`, `read`, `get` nếu nhiều server cung cấp cùng thao tác.
- Tên `@Tool(name=...)`, định nghĩa MCP tool và alias phải được kiểm thử qua chính **metadata hiển thị cho mô hình**.
- Mô tả tool nói rõ **nguồn dữ liệu, mục đích, độ mới và giới hạn quyền**, không chỉ lặp lại tên.

### Ví dụ va chạm và phương án xử lý

| Tình huống | Không nên làm | Nên làm |
| --- | --- | --- |
| Local và remote đều có `get_order_status`. | Đưa cả hai vào `ChatClient`, trông chờ tool đăng ký sau ghi đè. | Đổi local thành `local_cached_order_status` và remote thành `orders_order_lookup_status` nếu kiểm soát được server. |
| Hai MCP Servers đều có `search`. | Đổi tên bean/provider rồi cho rằng mô hình thấy hai tên khác nhau. | Đặt tên tool theo miền như `catalog_search_products` và `policy_search_documents`. |
| MCP Server bên ngoài không cho đổi tên tool. | Sửa metadata cho mô hình nhưng gửi alias không tồn tại qua `tools/call`. | Dùng adapter alias giữ đường ánh xạ về đúng callback/remote tool gốc, hoặc chỉ bật một nguồn trong request. |
| Server mới thêm tool trùng với local tool. | Cho phép triển khai thay đổi danh mục âm thầm. | Chạy collision check sau refresh; chặn catalog hoặc áp chính sách chọn nguồn tường minh. |
| Local tool chỉ dùng trong một màn hình. | Đặt vào `defaultToolCallbacks` toàn ứng dụng. | Chỉ đưa vào request/flow được phép; tránh mở rộng bề mặt công cụ. |

Đừng coi prefix là một cơ chế cấp quyền. Một tên `admin_delete_customer` vẫn có thể chỉ là chuỗi do nguồn không tin cậy gửi lên. Quyền phải gắn vào **nguồn đã xác minh, policy của host và validation ở server**.

## 5. Kiểm tra trùng tên trước khi đưa callback vào ChatClient

Thay vì nối hai mảng callbacks bằng cách ghép đơn giản, nên có một **composition layer** kiểm tra tất cả tên công bố. Mẫu Java dưới đây minh họa chính sách **fail closed**: nếu trùng tên hoặc tên không theo quy ước của ứng dụng, **từ chối xây danh mục**.

```java
package com.example.assistant.tools;

import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import org.springframework.ai.tool.ToolCallback;

public final class ToolCatalogGuard {

    private ToolCatalogGuard() {}

    public static ToolCallback[] combine(
            Collection<ToolCallback> local,
            Collection<ToolCallback> remote) {

        Map<String, String> owners = new LinkedHashMap<>();
        List<ToolCallback> approved = new ArrayList<>();

        register("local", local, owners, approved);
        register("mcp", remote, owners, approved);

        return approved.toArray(new ToolCallback[0]);
    }

    private static void register(
            String source,
            Collection<ToolCallback> callbacks,
            Map<String, String> owners,
            List<ToolCallback> output) {

        if (callbacks == null) {
            throw new IllegalArgumentException(
                    "Thiếu callback collection từ " + source);
        }

        for (ToolCallback callback : callbacks) {
            if (callback == null || callback.getToolDefinition() == null) {
                throw new IllegalStateException(
                        "Callback không có tool definition từ " + source);
            }

            String name = callback.getToolDefinition().name();

            // Quy ước riêng của ứng dụng, không phải luật chung của MCP.
            if (name == null || !name.matches("[a-z][a-z0-9_]{2,63}")) {
                throw new IllegalStateException(
                        "Tên tool ngoài quy ước: " + name);
            }

            // Thêm kiểm tra bảo thủ cho khác biệt hoa/thường.
            String canonicalName = name.toLowerCase(Locale.ROOT);
            String previousOwner = owners.putIfAbsent(
                    canonicalName, source);

            if (previousOwner != null) {
                throw new IllegalStateException(
                        "Tên tool trùng: " + name
                        + " giữa " + previousOwner
                        + " và " + source);
            }

            output.add(callback);
        }
    }
}
```

### Những điểm đúng của bộ kiểm tra

1. **Đọc tên công bố thực tế** từ `callback.getToolDefinition().name()`, không từ tên class, tên method hoặc tên bean.
2. **Kiểm trong từng nguồn và xuyên nguồn**: hai callback ở chính tập remote cũng có thể trùng, kể cả khi local không có gì.
3. Dùng `Map.putIfAbsent` để biết nguồn nào đã đăng ký tên trước đó.
4. Áp thêm lowercase canonicalization theo chính sách bảo thủ, tránh hai tên chỉ khác chữ hoa/thường làm mô hình/provider khó phân biệt.
5. **Không âm thầm ghi đè** callback hoặc tự chọn công cụ “đầu tiên”.
6. Trả một `ToolCallback[]` duy nhất để truyền cho `ChatClient`.

Đoạn code trên cố tình dùng `source="mcp"` chung để ngắn gọn. Trong môi trường có nhiều MCP Server, nên ghi nguồn chi tiết như `mcp:orders-prod` và `mcp:shipping-prod`, tránh thông báo lỗi chỉ ghi “giữa mcp và mcp”. Tương tự, danh sách nguồn và tên tool chỉ nên xuất hiện trong log vận hành đã kiểm soát, không cần lộ cho người dùng cuối nếu có dữ liệu nội bộ.

### Một chính sách tên quá chặt cũng có thể gây lỗi

Regex `[a-z][a-z0-9_]{2,63}` là chính sách của **ứng dụng minh họa**, không phải quy định MCP. Nó có thể từ chối những tên hợp lệ khác do server bên ngoài công bố (ví dụ dùng dấu `-` hoặc tên ngắn). Hãy quyết định **chuẩn tên nội bộ và chiến lược alias** thay vì tự sửa tên một cách im lặng.

Nếu bạn không kiểm soát tên MCP tool gốc, có thể chọn:
- giới hạn danh sách tool được bật;
- cấp alias đúng cách qua adapter;
- cho phép các ký tự hợp lệ theo model provider nhưng vẫn kiểm trùng tuyệt đối và các dạng canonicalization đã quy ước.

### Không giải quyết va chạm bằng cách xóa callback ngầm

Đoạn sau dễ che giấu một xung đột:

```java
Map<String, ToolCallback> callbacks = new LinkedHashMap<>();

for (ToolCallback cb : allCallbacks) {
    callbacks.put(cb.getToolDefinition().name(), cb);
}
```

Nếu hai callback cùng tên, `put` sẽ **ghi đè** callback trước mà không báo lỗi. Kết quả có thể thay đổi theo thứ tự quét bean hoặc thứ tự server hoàn tất khởi tạo. Đối với danh mục công cụ có quyền truy cập khác nhau, hành vi này không phù hợp để vận hành đáng tin cậy.

## 6. Kết hợp local callbacks và MCP callbacks trong Spring AI

Một cách tổ chức dễ kiểm soát là **chuyển cả hai nguồn thành cùng kiểu `ToolCallback`, kiểm tra/cho phép rồi chỉ đăng ký danh mục cuối cùng vào `ChatClient`**.

### Minh họa ghép callbacks

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;

// localOrderTools là Spring bean đã tạo.
// remoteProvider là adapter/provider các MCP tools ĐÃ ĐƯỢC XÁC MINH
// và được lấy qua Spring AI MCP Client phù hợp phiên bản.
ToolCallbackProvider localProvider =
        MethodToolCallbackProvider.builder()
                .toolObjects(localOrderTools)
                .build();

List<ToolCallback> local =
        Arrays.asList(localProvider.getToolCallbacks());

List<ToolCallback> remote =
        Arrays.asList(remoteProvider.getToolCallbacks());

ToolCallback[] approvedCallbacks =
        ToolCatalogGuard.combine(local, remote);

ChatClient chatClient = chatClientBuilder
        .defaultToolCallbacks(approvedCallbacks)
        .build();
```

Đây là **đoạn lắp ghép trong host**, không phải file Java có `main` đầy đủ. Các biến `localOrderTools`, `remoteProvider` và `chatClientBuilder` phải được cung cấp qua dependency injection hoặc cấu hình của ứng dụng.

**Quan trọng về nguồn MCP:** `remoteProvider` cần là provider của **những MCP connections được phê duyệt**, không phải một provider vô tình chứa lại local callbacks hay mọi MCP Server trong tổ chức. Tên bean/provider thực tế và cách Spring AI MCP Client expose callbacks khác nhau theo starter/release; phải kiểm tra bean được inject và danh sách `getToolCallbacks()` trong môi trường thật.

**Vì sao dùng một lần `defaultToolCallbacks`?** Các overload kết hợp `defaultTools`, `defaultToolCallbacks` hoặc cấu hình request có thể khác nhau theo phiên bản, và việc thêm local tool một lần qua `defaultTools` rồi thêm lần nữa qua provider dễ tạo bản sao. Chuyển tất cả sang `ToolCallback[]` rồi gọi một lần giúp **làm rõ tập tools cuối cùng**.

### Dùng mặc định toàn client hay chỉ theo request?

Có hai chiến lược tùy phạm vi quyền:

**Client có danh mục cố định và cùng quyền:** có thể dùng `ChatClient.Builder.defaultToolCallbacks(approvedCallbacks)` khi mọi request sử dụng ChatClient đó đều được quyền gọi đúng danh sách.

**Ứng dụng nhiều vai trò hoặc nhiều tenant:** tránh đăng ký toàn bộ remote callbacks làm mặc định cho mọi cuộc hội thoại. Nên tạo danh sách được phép **cho từng request/phiên** sau khi xác thực danh tính, áp policy nguồn và hành động, rồi sử dụng API tool callbacks ở mức request của bản Spring AI đang dùng.

Ý tưởng:

```java
// MẪU ĐIỂM TÍCH HỢP mức request.
// Cách gọi toolCallbacks(...) xác nhận theo phiên bản Spring AI.
ToolCallback[] allowedForCaller =
        toolPolicy.selectForCaller(caller, availableCallbacks);

String answer = chatClient.prompt()
        .user(userQuestion)
        .toolCallbacks(allowedForCaller)
        .call()
        .content();
```

`toolPolicy`, `caller`, `availableCallbacks` và `userQuestion` là đối tượng thuộc ứng dụng host, không phải biến được Spring AI tự khởi tạo. Chính sách phải **kiểm nguồn, tài nguyên, hành động và quyền**, không đơn thuần kiểm tên callback.

Nếu builder đã có default callbacks mà request lại bổ sung callbacks khác, phải xác nhận hành vi cộng dồn hay ghi đè ở phiên bản dùng. Thiết kế dễ kiểm soát nhất cho ứng dụng nhiều quyền là **không đăng ký các tool nhạy cảm làm mặc định**, mà dùng danh mục đã lọc cho từng request và kiểm tra không trùng trên toàn bộ tập hoạt động.

## 7. Đổi tên/alias MCP tool thế nào để không gửi sai lời gọi?

Có trường hợp bạn **không sửa được MCP Server** vì là dịch vụ đối tác hoặc server dùng chung. Nó công bố `lookup_status`, trong khi local tool cũng có tên này.

Có ba lựa chọn, theo thứ tự ưu tiên:

1. **Chỉ bật một trong hai** cho request cụ thể nếu hai công cụ thay thế nhau; đơn giản và dễ kiểm tra.
2. **Đổi tên local tool** mà bạn kiểm soát, ví dụ `local_lookup_cached_status`, để tránh trùng với remote.
3. **Tạo adapter alias có ánh xạ ngược** khi thật sự cần sử dụng cả hai trong cùng request.

### Alias không phải là sửa chuỗi trong một danh sách JSON

Giả sử remote server công bố `lookup_status` nhưng host muốn mô hình thấy `orders_lookup_status`. Phải bảo đảm hai chiều:

```text
Mô hình thấy:
  orders_lookup_status

Host callback alias:
  orders_lookup_status → nguồn orders-prod / callback thật

MCP Client gửi đến orders-prod:
  tools/call, params.name = lookup_status

MCP Server thực thi:
  handler lookup_status
```

Nếu host chỉ sửa `name` trong metadata mà callback vẫn được dispatch theo tên đã sửa trực tiếp tới server, `tools/call(name="orders_lookup_status")` có thể bị từ chối vì **server không hề công bố tên đó**.

```mermaid
sequenceDiagram
    participant L as LLM
    participant H as Host / ChatClient
    participant A as Alias callback
    participant C as MCP Client
    participant S as MCP Server orders-prod
    L->>H: Tool call orders_lookup_status
    H->>A: Callback orders_lookup_status
    A->>A: Xác định binding cố định → orders-prod:lookup_status
    A->>C: Gọi callback/handler gốc với arguments
    C->>S: tools/call name=lookup_status
    S-->>C: CallToolResult
    C-->>A: Kết quả tool gốc
    A-->>H: Kết quả tương ứng alias
    H-->>L: Tool response
```

Một adapter alias cần giữ nhất quán:

- **Tên alias** công bố trong `ToolDefinition` cho mô hình.
- **Mô tả** và **input schema** tương thích với tool gốc; không nới lỏng quyền hay lược bỏ required fields.
- **Callback delegate** trỏ tới đúng nguồn và remote tool gốc.
- **Metadata** về kết quả, timeout, khả năng tác động/điểm xác nhận nếu framework hỗ trợ.
- **Mapping ổn định** giữa alias và đích trong suốt vòng đời request.
- **Quan sát** bao gồm alias, server/source và tên gốc (không log thông tin nhạy cảm).

Mã ý tưởng:

```text
alias = "orders_lookup_status"
source = "orders-prod"
remoteName = "lookup_status"

on call(alias, arguments, trustedContext):
    assert caller may use source + remoteName
    validate arguments against remote tool schema
    forward to original MCP callback bound to (source, remoteName)
    return original result without claiming a different outcome
```

Đây là **pseudocode**, không phải Java API sẵn có. Nếu phiên bản Spring AI có cơ chế prefix/alias chính thức cho MCP callbacks, có thể dùng cơ chế đó sau khi xác nhận nó giữ đúng binding. Nếu không, một wrapper `ToolCallback` tùy biến phải triển khai theo interface thực tế của release và **delegate tới callback gốc** — không chỉ viết lại JSON-RPC name một cách tùy ý.

### Không dùng prefix không ổn định

Không đặt alias như `orders_20261128_lookup_status` cho mỗi lần deploy hoặc `tenant123_lookup_status` cho từng user nếu không có lý do nghiệp vụ. Việc thay tên liên tục gây khó cache danh mục, kiểm thử, theo dõi hành vi và tăng nguy cơ lỗi khi client cũ gọi tên trước đó.

Một alias nên được coi là **hợp đồng public của host**, không chỉ là mẹo xử lý collision.

## 8. Trùng tên có thể xuất hiện khi nào trong vòng đời ứng dụng?

Không chỉ tại startup. MCP Server có thể thay đổi danh mục tool, client có thể reconnect, hoặc ứng dụng mở thêm một kết nối.

| Thời điểm | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Lúc startup | Local + remote trùng tên. | Fail closed, log nguồn/alias, chỉ build ChatClient khi catalog hợp lệ. |
| Sau khi MCP Client initialize | Server công bố tool chưa thấy lúc cấu hình bean. | Kiểm tra trên **callbacks thực tế sau kết nối**, không chỉ trên YAML. |
| Khi có thêm MCP Server | Một tool mới trùng tên tool đang hoạt động. | Chạy lại collision check và policy nguồn. |
| Server phát danh mục thay đổi | Tool được thêm/xóa/đổi schema. | Làm mới callbacks theo cơ chế thông báo phiên bản hỗ trợ, kiểm tra lại toàn bộ tập. |
| Reconnect sau mất HTTP/STDIO | Danh mục và trạng thái session mới khác trước. | Xem callbacks cũ là có thể stale, tái khởi tạo/dò quyền trước khi cấp cho host. |
| Bản MCP Server mới triển khai | Tên giữ nguyên nhưng mô tả/schema khác. | Contract diff, test schema và ngữ nghĩa; không chỉ kiểm duplicate. |
| Request theo tenant khác | Một tool cùng tên nhưng route sang nguồn khác. | Giữ binding của request, áp policy theo principal, tránh chia sẻ callback có quyền sai. |
| Dùng `defaultTools` cùng `defaultToolCallbacks` | Local được đăng ký hai lần. | Hợp nhất vào danh sách callbacks rõ ràng và kiểm kết quả cuối. |

### Danh mục động cần snapshot nhất quán

Một mô hình được cung cấp danh mục ở **bước đầu** và gọi tool sau đó. Nếu backend thay đổi alias hoặc schema giữa hai bước, host có thể dispatch sai.

Chiến lược phù hợp:

1. Tạo **snapshot tool catalog** tại lúc dựng request.
2. Bảo đảm tên alias, source, schema và handler delegate ổn định trong thời gian thực thi lời gọi.
3. Khi remote server đổi catalog, tạo **snapshot mới** cho request tiếp theo, thay vì thay mapping ngay giữa một tool call.
4. Nếu tool đang gọi không còn tồn tại hoặc quyền bị thu hồi, trả lỗi có kiểm soát; không tự chuyển sang tool khác cùng tên.
5. Gắn version/fingerprint catalog vào log giám sát nếu cần để phân tích lỗi.

Không giả định mọi bản MCP Java SDK hoặc Spring AI tự cung cấp snapshot và transaction cho danh mục động. Đây là trách nhiệm của lớp điều phối host khi tích hợp nhiều nguồn.

## 9. Tên duy nhất chưa đủ: định tuyến theo nguồn và quyền

Một lỗi bảo mật tinh vi xảy ra khi danh mục có **tên duy nhất** nhưng host lại tin rằng đổi alias giúp kiểm soát quyền.

Ví dụ:

- `local_format_order_ref` không đọc database.
- `orders_order_lookup_status` đọc dữ liệu khách hàng chính thức.
- `billing_refund_order` có thể tạo giao dịch hoàn tiền.

Ba tên khác nhau. Nhưng nếu host cấp toàn bộ ba callbacks cho mọi người dùng, vấn đề vẫn còn: **người dùng không đủ quyền có thể đề nghị mô hình gọi tool hoàn tiền**.

### Phân quyền ở hai lớp

**Lớp host:** quyết định công cụ nào xuất hiện trong model request và có thể được dispatch từ phiên của người dùng. Policy nên xét ít nhất nguồn server, tên gốc, alias, tính chất đọc/ghi, role/tenant và ngữ cảnh hành động.

**Lớp server/tool:** kiểm tra danh tính thực tế và quyền trên từng tài nguyên hoặc thao tác tại thời điểm thực thi. Server không được coi tên tool do client gọi hay dòng chữ trong prompt là bằng chứng ủy quyền.

```mermaid
flowchart TD
    USER["Caller đã xác thực"] --> HOST["Host policy<br/>chọn approved callbacks"]
    HOST --> CHECK{"Tên duy nhất<br/>và binding hợp lệ?"}
    CHECK -->|Không| REJECT["Chặn catalog/request"]
    CHECK -->|Có| MODEL["ChatClient cung cấp tools cho LLM"]
    MODEL --> PICK["Model đề xuất tool call"]
    PICK --> ACCESS{"Host còn cho phép call này?"}
    ACCESS -->|Không| REJECT
    ACCESS -->|Có| CALLBACK["Callback đúng nguồn"]
    CALLBACK --> SERVER["MCP Server / local service"]
    SERVER --> AUTH{"Kiểm quyền và input<br/>tại service"}
    AUTH -->|Không| DENY["Từ chối có kiểm soát"]
    AUTH -->|Có| RESULT["Thực thi, trả kết quả"]
```

### Chính sách theo danh tính nguồn

Nên định nghĩa quyền bằng bộ định danh như:

```text
sourceId = orders-prod
remoteToolName = get_order_status
publicAlias = orders_order_lookup_status
operation = read
requiredPermission = order:read
```

**Không dùng riêng `publicAlias` làm nguồn tin cậy**, bởi alias có thể được đổi hoặc một server khác cố công bố cùng tên. Phân quyền và audit cần dựa vào **nguồn đã xác thực** và tool binding mà host tự quản lý.

MCP Server dùng HTTP nên có xác thực/TLS theo phạm vi triển khai; với STDIO, phải xét quyền process/credential được cấp. **Model Context Protocol không tự biến một lời gọi tool thành lời gọi được phép**.

## 10. Lỗi thường gặp và cách tìm nguyên nhân

| Triệu chứng | Nguyên nhân thường gặp | Chẩn đoán và xử lý |
| --- | --- | --- |
| Lỗi “duplicate tool/function name” khi gọi mô hình. | Hai callbacks có cùng `ToolDefinition.name()`. | In catalog tên + nguồn trước model request, chạy collision guard. |
| Một tool chạy nhưng kết quả đến từ nguồn sai. | Callback bị ghi đè trong map hoặc alias trỏ sai delegate. | Kiểm binding alias → source/remote tool và bỏ `Map.put` ghi đè. |
| Đổi tên Spring bean nhưng vẫn bị trùng. | Bean name không phải advertised tool name. | Đọc `getToolDefinition().name()` và `tools/list`. |
| Alias được mô hình gọi nhưng MCP Server báo “unknown tool”. | Host forward alias như remote tool name. | Delegate tới callback gốc hoặc map tên ngược đúng cách. |
| Hai tool có tên khác nhưng mô hình vẫn chọn sai. | Tên/mô tả quá gần nhau hoặc thiếu ngữ cảnh. | Đặt tên theo ý nghĩa nghiệp vụ, mô tả nguồn và khi nào dùng. |
| Local tool không xuất hiện. | Chưa tạo `MethodToolCallbackProvider` hoặc bị mất khi cấu hình builder. | Kiểm callbacks cuối cùng, không chỉ annotation. |
| Remote tool không xuất hiện. | MCP Client chưa initialize, chưa công bố tools hoặc provider không được inject. | Kiểm `initialize`, `tools/list`, provider callbacks, kết nối/ủy quyền. |
| Remote tool gọi được trực tiếp nhưng `ChatClient` không dùng. | Host chưa đưa callback vào danh sách hoặc mô hình chọn trả lời trực tiếp. | Tách test MCP Client khỏi test mô hình; kiểm tool-calling setup. |
| Công cụ cũ được gọi sau reconnect. | Callback/danh mục stale. | Làm mới catalog, tái kiểm tra alias/quyền trước khi dùng. |
| Gọi tool không được phép dù tên hợp lệ. | Host cấp callback quá rộng hoặc service thiếu phân quyền. | Lọc theo request và kiểm quyền tại nơi thực thi. |
| Tool ghi bị gọi hai lần. | Retry sau timeout hoặc loop của mô hình gọi lại. | Dùng idempotency, xác nhận, giới hạn vòng tool call và theo dõi trạng thái. |
| JSON Schema không khớp tham số. | Alias wrapper đổi metadata không nhất quán hoặc remote đổi version. | So schema từ `tools/list` với callback được cung cấp và test thực thi. |
| Mô hình báo tool error nhưng HTTP trả 200/202. | HTTP transport đã nhận request, nghiệp vụ/JSON-RPC lỗi. | Kiểm `CallToolResult`, `isError` và correlation ID. |

**Thứ tự kiểm tra hiệu quả:** trước hết xem `MCP tools/list` và callbacks thực tế có gì; tiếp theo kiểm danh sách cuối cho `ChatClient`; sau đó xác minh tool được mô hình đề xuất đã được dispatch tới **đúng nguồn**; cuối cùng kiểm schema, quyền, dữ liệu và hành vi nghiệp vụ.

Không giải quyết lỗi dispatch bằng cách đổi prompt sang “hãy chọn tool thứ nhất”. Thứ tự callback không phải hợp đồng định danh an toàn.

## 11. Chiến lược kiểm thử local + remote tools

Cần ít nhất ba cấp kiểm thử: **logic Java cục bộ**, **đường MCP thực tế** và **composition/ChatClient**. Nếu chỉ chạy unit test `@Tool`, bạn chưa chứng minh callback từ MCP Server được lấy và gọi đúng. Nếu chỉ gọi MCP Server trực tiếp, bạn chưa chứng minh danh mục ChatClient không trùng.

### 11.1. Unit test cho công cụ cục bộ

Ví dụ những trường hợp của `LocalOrderTools.formatOrderRef`:

- `ORD-1001` → `Đơn hàng ORD-1001`.
- Chuỗi rỗng → lỗi validation.
- Mã không bắt đầu bằng `ORD-` → bị từ chối.
- Chuỗi rất dài → không được phép gây xử lý quá mức.

### 11.2. Contract test cho MCP tools

Với server `orders-prod`:

1. Kết nối và hoàn tất `initialize`.
2. Gọi `tools/list`; kiểm `name`, `description` và `inputSchema`.
3. Gọi `tools/call` với tham số hợp lệ và không hợp lệ.
4. Kiểm danh tính/quyền, timeout và lỗi nghiệp vụ.
5. Thử server thêm hoặc đổi tool để xem danh mục client refresh thế nào.

### 11.3. Test composition của ChatClient

| Ca | Bộ công cụ đưa vào | Kết quả mong đợi |
| --- | --- | --- |
| Hai tên khác nhau | `local_format_order_ref` + `orders_order_lookup_status` | Chấp nhận; cả hai callback hiện diện trong tập cuối. |
| Trùng local–remote | Hai callback cùng `get_order_status` | **Từ chối** catalog trước model request. |
| Trùng giữa hai remote servers | Hai `search` từ orders và shipping | **Từ chối** hoặc chỉ cho một nguồn theo policy tường minh. |
| Trùng trong chính local provider | Hai methods công bố cùng `@Tool(name=...)` | Phát hiện, không ghi đè ngầm. |
| Khác chữ hoa/thường | `Get_Order_Status` và `get_order_status` | Theo chính sách canonicalization, từ chối để tránh mơ hồ. |
| Tên ngoài quy ước | `read-all` khi guard chỉ cho `[a-z0-9_]` | Từ chối hoặc xử lý bằng alias có binding đúng, không sửa im lặng. |
| Đổi bean name | `ordersProvider` → `erpProvider` nhưng tool giữ tên | Không được coi đã giải quyết collision. |
| Alias đúng | `orders_lookup_status` → remote `lookup_status` | Mô hình gọi alias, callback delegate tới tên MCP gốc. |
| Alias sai | Mô hình gọi alias nhưng POST `tools/call` dùng alias không có ở server | Test phải thất bại, phát hiện sai mapping. |
| Provider load hai lần | Cùng callback đăng ký ở cả `defaultTools` và provider | Phát hiện bản sao trong danh mục cuối. |
| Tenant không được phép | Tool nhạy cảm có tên duy nhất | Không cấp callback hoặc server từ chối theo quyền. |
| Tool bị xóa sau reconnect | Catalog cũ vẫn có callback | Không dispatch bừa; refresh hoặc trả lỗi rõ ràng. |
| Model đề xuất tên không tồn tại | Tool không nằm trong snapshot request | Không map sang tool “gần giống”; trả lỗi an toàn. |
| Tool có tác động ghi | Kết quả timeout rồi retry | Xác minh idempotency/chính sách xác nhận, không thực thi lặp tùy tiện. |

### Pseudotest tích hợp

```text
Given: local provider công bố local_format_order_ref
And:   MCP Client kết nối orders-prod, nhận orders_order_lookup_status
And:   host phê duyệt hai tool cho một request

When:  host tạo tool catalog
Then:  tên công bố là duy nhất
And:   mỗi callback giữ binding tới đúng nguồn

When:  người dùng yêu cầu "Chuẩn hóa mã ORD-1001"
Then:  host có thể cấp local_format_order_ref
And:   không cần cấp callback đọc trạng thái đơn nếu không liên quan

When:  người dùng có quyền hỏi "Trạng thái ORD-1001?"
Then:  mô hình có thể đề xuất orders_order_lookup_status
And:   callback chuyển tới MCP Server orders-prod
And:   server kiểm quyền đọc đơn

When:  server shipping-prod cũng công bố orders_order_lookup_status
Then:  catalog composition báo trùng trước model request

When:  remote tool bị đổi tên/xóa sau reconnect
Then:  host không dùng mapping cũ âm thầm
```

**Lưu ý khi test LLM:** mô hình có thể không chọn gọi tool trong mọi lần chạy. Vì vậy, test deterministic cho collision và routing nên **gọi callback/adapter có kiểm soát**, còn test prompt-to-tool dùng mô hình để đánh giá chất lượng chọn công cụ. Không dùng tỷ lệ mô hình tự gọi tool làm bằng chứng duy nhất về tính đúng của registry.

## 12. Quan sát, audit và vận hành nhiều nguồn MCP

Khi có nhiều nguồn, log cần đủ chi tiết để phân tích mà không lộ secrets.

Một bản ghi hành vi công cụ có thể gồm:

```json
{
  "requestTraceId": "trace-5c2",
  "toolAlias": "orders_order_lookup_status",
  "sourceId": "orders-prod",
  "sourceToolName": "get_order_status",
  "catalogVersion": "catalog-14",
  "outcome": "success",
  "durationMs": 82
}
```

Dữ liệu trên là **minh họa**, không phải JSON được MCP bắt buộc gửi. Không log raw `arguments` chứa dữ liệu nhạy cảm, token, session key hoặc toàn bộ kết quả tool. Thay bằng mã tương quan, loại nghiệp vụ, mức lỗi và các trường đã được che.

Nên có các kiểm tra vận hành:

- **Collision count:** số lần tên trùng được phát hiện tại startup/refresh.
- **Catalog freshness:** thời điểm danh mục MCP cuối cùng được xác minh.
- **Unavailable source:** nguồn nào chưa kết nối, lỗi initialize hay timeout.
- **Alias mapping failure:** số lần mô hình gọi alias nhưng callback không có binding.
- **Tool call rate và latency** phân theo alias/nguồn, không gộp các tools cùng tên gốc từ server khác nhau.
- **Permission denials:** số lần host/server từ chối theo chính sách.
- **Duplicate side effects:** các trường hợp retry/tool loop có nguy cơ thao tác trùng.

Nếu MCP Server quan trọng không kết nối được, quyết định rõ **fail closed hay degrade có kiểm soát**. Đừng âm thầm dùng local tool cùng tên như một bản thay thế nếu local đọc cache hoặc có ngữ nghĩa khác: người dùng có thể nhận câu trả lời thiếu tin cậy mà không được thông báo.

## 13. Tương thích ngược khi đổi tên công cụ

Đổi tên tool không chỉ là chuyện tránh xung đột. Một client cũ, một test fixture hoặc một prompt workflow đang sử dụng tên công cụ cũ có thể hỏng.

| Thay đổi | Rủi ro | Lộ trình an toàn |
| --- | --- | --- |
| Đổi local `get_order_status` thành `local_cached_order_status`. | Prompt/test cũ có thể gọi tên trước đó. | Cập nhật danh mục và test; cân nhắc adapter tương thích trong thời gian chuyển. |
| Đổi tên công cụ trên MCP Server. | MCP Clients cũ gọi tên không tồn tại. | Duy trì alias server-side nếu hỗ trợ hoặc phát hành tool mới có lộ trình bỏ cũ. |
| Prefix tất cả remote tools tại host. | Host khác vẫn dùng tên MCP gốc; hành vi hiển thị khác nhau. | Ghi rõ mapping và giữ client/server binding ổn định. |
| Xóa một tool trùng tên khỏi danh mục request. | Tác vụ từng phụ thuộc nguồn đó có thể không còn chức năng. | Áp policy theo tác vụ, thông báo thiếu khả năng khi cần. |
| Giữ tên nhưng đổi input schema. | Mô hình/host gửi đối số kiểu cũ. | Contract diff và test `tools/call` với request cũ. |
| Giữ tên nhưng chuyển nguồn dữ liệu. | Cùng JSON nhưng ý nghĩa/độ mới khác. | Đổi tên hoặc description, đánh giá quyền và dữ liệu. |

Một công cụ có **tên và JSON Schema giống nhau** vẫn có thể có ý nghĩa nghiệp vụ khác nhau. Vì vậy, hệ thống phải kiểm soát **định danh nguồn, quyền và ngữ nghĩa**, không coi kiểm tên trùng là toàn bộ tính tương thích.

## 14. Bài tập thực hành

Xây một host Spring AI `ChatClient` dùng ba nguồn:

- Local tool `search_documents`: tìm tài liệu hướng dẫn đã cache trong ứng dụng.
- MCP Server `knowledge-prod` công bố tool `search_documents`: tìm tài liệu chính sách chính thức.
- MCP Server `catalog-prod` công bố `lookup_product`: tìm thông tin sản phẩm.

**Yêu cầu:**

1. Chỉ ra tên đang trùng và giải thích ba kiểu lỗi có thể xảy ra khi đưa cả ba callback vào một ChatClient request.
2. Đề xuất tên rõ nguồn/ngữ nghĩa: ví dụ `local_search_cached_documents`, `knowledge_search_policy_documents` và `catalog_lookup_product`. Nêu loại quyền cần kiểm tra ở từng nguồn.
3. Tạo local tool Java bằng `@Tool`, chuyển thành callback qua `MethodToolCallbackProvider`.
4. Lấy callbacks đã được duyệt từ MCP Client, gọi `ToolCatalogGuard.combine(...)` và chứng minh tập cuối có tên duy nhất.
5. Nếu không sửa được tên `search_documents` tại MCP Server, thiết kế alias wrapper để mô hình thấy `knowledge_search_policy_documents` nhưng MCP Client vẫn gửi `tools/call(name="search_documents")` tới `knowledge-prod`.
6. Viết ca kiểm thử phát hiện trùng tên trước model request và một ca kiểm tra alias được định tuyến đúng nguồn.
7. Giả sử nhân viên không có quyền đọc tài liệu chính sách nội bộ: giải thích cách lọc callbacks tại host và cách MCP Server tiếp tục kiểm quyền lúc thực thi.
8. Mô phỏng MCP Server mới thêm một tool trùng tên sau reconnect; đề xuất cách refresh catalog và xử lý request đang chạy.
9. Mô tả vì sao lỗi tool tìm tài liệu không được khiến host âm thầm chuyển sang cache cũ nhưng vẫn trả lời như thể dữ liệu chính thức.

**Tiêu chí đạt:** tool cục bộ và MCP tools được đưa vào `ChatClient` theo danh mục **không trùng tên**, mọi alias giữ đúng binding tới nguồn/remote name, kiểm tra quyền không phụ thuộc tên và test chứng minh được đường định tuyến từ mô hình/host tới handler phù hợp.

## Ghi nhớ

**Spring AI `ChatClient` có thể dùng đồng thời tool cục bộ từ `@Tool` và MCP tools từ một hoặc nhiều MCP Servers, nhưng tên callback phải duy nhất trong tập công cụ được cung cấp cho từng request.** Tên Spring bean và tên kết nối MCP **không tự tạo namespace**. Hãy lấy tên từ **`ToolCallback.getToolDefinition().name()`**, áp quy ước nguồn/miền nghiệp vụ, kiểm trùng và fail closed trước khi truyền callbacks vào ChatClient. Khi phải dùng alias, giữ **ánh xạ ngược tới đúng callback/remote tool gốc** và schema phù hợp. Cuối cùng, **tên duy nhất không thay thế phân quyền**: host quyết định công cụ nào được cấp cho phiên, còn tool/server kiểm tra quyền và validation lúc thực thi.

# Thiết lập dữ liệu mẫu và tiêu chí hoàn thành bài thực hành

Trong module **SPRING_AI_MCP**, người học sẽ xây dựng ứng dụng để Spring AI truy cập công cụ, tài nguyên và prompt qua **Model Context Protocol (MCP)**. Khi thực hành MCP Server, MCP Client và tích hợp với `ChatClient`, một lỗi thường gặp là phần hạ tầng đã khởi động nhưng không thể xác định hệ thống đã **đúng** hay chưa: tool có được công bố chưa, dữ liệu trả về có nhất quán không, Client có thực sự sử dụng MCP không, hay mô hình chỉ tạo ra câu trả lời nghe có vẻ hợp lý?

Bài học thuộc chương **Chuẩn bị môi trường và cấu hình dự án**. Mục tiêu là thiết lập một bộ dữ liệu giả lập **xác định, có thể tạo lại**, đồng thời định nghĩa **tiêu chí hoàn thành có bằng chứng kiểm tra** cho một bài thực hành Spring AI MCP từ Server đến Client. Đây là bước chuẩn bị trước khi viết nhiều logic tích hợp và kiểm thử các trường hợp lỗi.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

1. Chọn một nghiệp vụ mẫu đủ nhỏ để hiểu rõ nhưng đủ phong phú để minh họa **tools, resources, prompts**.
2. Khởi tạo dữ liệu giả lập có ID, trạng thái, tenant, quyền truy cập và thời điểm tham chiếu cố định để mọi lần chạy cho cùng kết quả.
3. Xác định hợp đồng đầu vào/đầu ra cho từng tool, kể cả trường hợp không tìm thấy và lỗi.
4. Kết nối MCP Client với MCP Server, khám phá capability, rồi cấp các tool phù hợp cho Spring AI `ChatClient`.
5. Lập ma trận kiểm thử bao phủ đường thành công, lỗi đầu vào, lỗi transport, quyền truy cập và thao tác có tác động phụ.
6. Đánh giá kết quả bằng tiêu chí **PASS/FAIL** và chứng cứ cụ thể, không chỉ dựa vào việc ứng dụng khởi động hay LLM trả một câu hợp lý.

Ta chọn ví dụ **tra cứu trạng thái đơn hàng và tạo phiếu hỗ trợ giao hàng**. Dữ liệu hoàn toàn giả lập, không kết nối khách hàng, dịch vụ vận chuyển hay khóa API thực.

## 2. Xác định phạm vi bài thực hành

Mô hình gồm hai ứng dụng Spring Boot: một ứng dụng sở hữu nghiệp vụ đơn hàng và công bố MCP Server; ứng dụng thứ hai sở hữu trải nghiệm chat, tạo MCP Client và chuyển tool từ MCP vào `ChatClient`.

```mermaid
flowchart LR
    U["Người dùng<br/>Alice / Bob / Ops"] --> H["Ứng dụng Client<br/>Spring AI ChatClient"]
    H <-->|"Model request/response"| LLM["LLM có hỗ trợ tool calling"]
    H --> MC["MCP Client<br/>ToolCallback adapter"]
    MC <-->|"MCP qua HTTP hoặc STDIO"| MS["MCP Server<br/>Spring Boot"]
    MS --> S["OrderService<br/>SupportTicketService"]
    S --> D["Dữ liệu mẫu<br/>orders.json / tickets"]
    MS --> R["Resource:<br/>shipping policy"]
    MS --> P["Prompt:<br/>delivery update"]
```

Hai đầu của đường MCP có vai trò khác nhau:

| Thành phần | Điều cần thiết trong bài thực hành | Bằng chứng hoạt động |
| --- | --- | --- |
| MCP Server | Công bố `lookup_order_status` và `create_support_ticket`, resource chính sách giao hàng và prompt trả lời khách | Client gọi `tools/list`, `resources/list`, `prompts/list` được kết quả mong đợi |
| MCP Client | Thiết lập phiên, khám phá capability, gửi request tới Server | Gọi `tools/call` nhận đúng dữ liệu mẫu |
| Spring AI `ChatClient` | Cung cấp tool callback cho mô hình, xử lý câu hỏi bằng kết quả MCP | Câu trả lời phản ánh đúng trạng thái trong fixture; có log tương quan tool call |
| Nghiệp vụ đơn hàng | Dữ liệu cố định, truy vấn theo tenant, validation và idempotency | Kết quả giống nhau ở mỗi lần reset; không lộ dữ liệu tenant khác |
| Kiểm thử và vận hành | Quan sát lỗi network, lỗi protocol, lỗi tool, quyền truy cập | Ma trận test có kết quả kiểm chứng và log đã loại dữ liệu nhạy cảm |

**Giới hạn phạm vi:** không cần database thật, không cần gateway sản xuất và không cần tích hợp hãng vận chuyển. Có thể lưu bộ dữ liệu trong bộ nhớ khi chạy. Để tránh LLM làm nhiễu các bài kiểm thử kỹ thuật, phải kiểm thử MCP Client trực tiếp **trước** khi đánh giá câu trả lời `ChatClient`.

## 3. Bộ dữ liệu mẫu thống nhất

### 3.1. Quy ước dữ liệu

Đặt một thời điểm tham chiếu cố định cho mọi thử nghiệm:

```text
LAB_AS_OF = 2026-02-03T10:00:00Z
Timezone   = UTC
```

Trường thời gian phải được diễn giải theo UTC. Không tính `eta` hay “đơn bị trễ” theo đồng hồ hiện tại của máy, vì bài kiểm thử phải tái lập được sau nhiều tháng. **Trạng thái `status` là nguồn sự thật trong fixture**; ứng dụng không tự đoán trạng thái mới từ `eta`.

Dùng hai tenant độc lập:

- `alpha`: cửa hàng Alpha, gồm các đơn hàng `A-1001`, `A-1002`, `A-1003`.
- `beta`: cửa hàng Beta, gồm `B-2001` và `B-2002`.

Tất cả mã khách hàng, mã vận đơn và nội dung dưới đây đều là dữ liệu giả.

### 3.2. Fixture đơn hàng: `orders.json`

Có thể đặt dữ liệu JSON trong `src/main/resources/fixtures/orders.json` của ứng dụng Server:

```json
[
  {
    "orderId": "A-1001",
    "tenantId": "alpha",
    "customerId": "C-A01",
    "status": "IN_TRANSIT",
    "carrier": "DEMO_EXPRESS",
    "trackingCode": "DX-001",
    "eta": "2026-02-05T17:00:00Z",
    "deliveredAt": null
  },
  {
    "orderId": "A-1002",
    "tenantId": "alpha",
    "customerId": "C-A02",
    "status": "DELIVERED",
    "carrier": "DEMO_EXPRESS",
    "trackingCode": "DX-002",
    "eta": "2026-02-02T17:00:00Z",
    "deliveredAt": "2026-02-02T09:30:00Z"
  },
  {
    "orderId": "A-1003",
    "tenantId": "alpha",
    "customerId": "C-A03",
    "status": "PROCESSING",
    "carrier": null,
    "trackingCode": null,
    "eta": null,
    "deliveredAt": null
  },
  {
    "orderId": "B-2001",
    "tenantId": "beta",
    "customerId": "C-B01",
    "status": "DELAYED",
    "carrier": "DEMO_PARCEL",
    "trackingCode": "DP-201",
    "eta": "2026-02-01T17:00:00Z",
    "deliveredAt": null
  },
  {
    "orderId": "B-2002",
    "tenantId": "beta",
    "customerId": "C-B02",
    "status": "IN_TRANSIT",
    "carrier": "DEMO_PARCEL",
    "trackingCode": "DP-202",
    "eta": "2026-02-04T17:00:00Z",
    "deliveredAt": null
  }
]
```

Các bản ghi được chọn để kiểm thử những nhánh khác nhau:

| Mã đơn | Tenant | Kỳ vọng tại thời điểm mẫu | Giá trị kiểm thử |
| --- | --- | --- | --- |
| `A-1001` | alpha | `IN_TRANSIT`, dự kiến 05/02/2026 UTC | Thành công, có mã vận đơn và ETA |
| `A-1002` | alpha | `DELIVERED`, đã giao 02/02/2026 | Thành công, có `deliveredAt` |
| `A-1003` | alpha | `PROCESSING`, chưa có hãng vận chuyển | Thành công với trường `null` |
| `B-2001` | beta | `DELAYED`, chưa giao | Nhánh giao hàng trễ, kiểm soát tenant |
| `B-2002` | beta | `IN_TRANSIT` | Tra cứu thành công dưới tài khoản beta |
| `A-9999` | Không tồn tại | Không tìm thấy bản ghi | Nhánh `NOT_FOUND` xác định |

**Không** thêm ngẫu nhiên đơn hàng khi khởi động; không dùng ngày hệ thống để cập nhật trạng thái. Sau mỗi lần reset, số lượng đơn hàng phải luôn bằng **5**, với đúng tập mã và trường giá trị trên.

### 3.3. Dữ liệu quyền truy cập: `principals.json`

Dùng tập principal giả lập cho môi trường lab:

```json
[
  {
    "principalId": "alice",
    "tenantId": "alpha",
    "scopes": ["orders:read"]
  },
  {
    "principalId": "bob",
    "tenantId": "beta",
    "scopes": ["orders:read"]
  },
  {
    "principalId": "ops-alpha",
    "tenantId": "alpha",
    "scopes": ["orders:read", "tickets:write"]
  }
]
```

Bảng quyền tương ứng:

| Principal | Có thể đọc | Có thể tạo ticket | Truy cập tenant khác |
| --- | --- | --- | --- |
| `alice` | Đơn thuộc alpha | Không | Không |
| `bob` | Đơn thuộc beta | Không | Không |
| `ops-alpha` | Đơn thuộc alpha | Có, cho đơn thuộc alpha | Không |

Trong lab, principal có thể đến từ cơ chế xác thực giả lập được **Server kiểm soát**. Nếu dùng header nhận diện trong môi trường thử nghiệm, gateway hoặc lớp xác thực test phải thiết lập và xác minh nó; **không tin một trường `tenantId` do LLM tự điền trong arguments**. Ở môi trường thật, danh tính và tenant phải được dẫn xuất từ ngữ cảnh xác thực đáng tin cậy, không từ text của prompt.

Để không lộ việc mã đơn của tenant khác có tồn tại, hợp đồng của `lookup_order_status` trong bài chọn trả cùng kết quả `NOT_FOUND` cho **mã không tồn tại** và **mã ngoài phạm vi tenant**. Thiếu quyền `tickets:write` khi tạo phiếu là trường hợp `FORBIDDEN`.

### 3.4. Dữ liệu phiếu hỗ trợ: `tickets.json`

Trạng thái khởi tạo cho phiếu hỗ trợ:

```json
[]
```

Ticket được tạo trong bộ nhớ để thực hành tác động phụ; mỗi lần **reset lab** phải xóa danh sách ticket và bản ghi idempotency. Không cần kết nối dịch vụ gửi email hay tạo ticket thực.

Hợp đồng tạo ticket sử dụng `requestId` làm khóa idempotency trong phạm vi tenant. Ví dụ:

- Lần đầu `ops-alpha` tạo ticket cho `A-1001` với `requestId="req-001"`: tạo `T-0001`.
- Gửi lại **cùng requestId và cùng payload**: trả lại `T-0001`, danh sách ticket vẫn có **một** phần tử.
- Gửi cùng `requestId` với nội dung khác: trả lỗi `IDEMPOTENCY_CONFLICT` theo hợp đồng tool; không tạo ticket mới.
- `alice` gọi tạo ticket: bị từ chối do thiếu `tickets:write`.
- `ops-alpha` tạo ticket cho `B-2001`: bị từ chối theo chính sách cách ly tenant.

Tiêu chí idempotency giúp kiểm thử trường hợp HTTP timeout sau khi Server đã ghi ticket: Client không được tạo bản ghi trùng chỉ vì gửi lại cùng request.

## 4. Định nghĩa công cụ, resource và prompt trên MCP Server

### 4.1. Tool chỉ đọc: `lookup_order_status`

**Mục đích:** tra cứu một mã đơn hàng trong phạm vi tenant của người gọi.

Input schema mong đợi:

```json
{
  "name": "lookup_order_status",
  "description": "Tra cứu trạng thái đơn hàng trong tenant được cấp quyền",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1,
        "description": "Mã đơn hàng, ví dụ A-1001"
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
```

Output nghiệp vụ có thể chuẩn hóa bằng JSON do Server tạo ra:

```json
{
  "found": true,
  "orderId": "A-1001",
  "status": "IN_TRANSIT",
  "carrier": "DEMO_EXPRESS",
  "trackingCode": "DX-001",
  "eta": "2026-02-05T17:00:00Z",
  "deliveredAt": null
}
```

Khi không tìm thấy hoặc mã đơn ngoài tenant của principal:

```json
{
  "found": false,
  "code": "NOT_FOUND",
  "message": "Không tìm thấy đơn hàng trong phạm vi được phép tra cứu."
}
```

Trong bài thực hành, đây được định nghĩa là **kết quả tra cứu hợp lệ** với `found: false`. Nó không đòi hỏi `CallToolResult.isError=true`. Kết quả thực tế của MCP nằm trong `content` hoặc `structuredContent` tùy API/phiên bản và cách đăng ký tool; ví dụ trên chỉ mô tả **nội dung nghiệp vụ** cần đối chiếu, không giả định toàn bộ JSON-RPC envelope.

### 4.2. Tool có tác động phụ: `create_support_ticket`

**Mục đích:** tạo phiếu hỗ trợ cho đơn hàng đã được cấp quyền.

```json
{
  "name": "create_support_ticket",
  "description": "Tạo phiếu hỗ trợ cho đơn hàng; cần quyền tickets:write",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string", "minLength": 1},
      "category": {
        "type": "string",
        "enum": ["DELIVERY_DELAY", "ADDRESS_QUESTION"]
      },
      "description": {
        "type": "string",
        "minLength": 5,
        "maxLength": 500
      },
      "requestId": {
        "type": "string",
        "minLength": 1,
        "description": "Khóa idempotency do ứng dụng host tạo"
      }
    },
    "required": ["orderId", "category", "description", "requestId"],
    "additionalProperties": false
  }
}
```

Input ví dụ hợp lệ đối với `ops-alpha`:

```json
{
  "orderId": "A-1001",
  "category": "DELIVERY_DELAY",
  "description": "Khách hàng cần xác minh thời gian giao dự kiến.",
  "requestId": "req-001"
}
```

Output lần đầu:

```json
{
  "ticketId": "T-0001",
  "orderId": "A-1001",
  "status": "OPEN",
  "created": true
}
```

Output khi gửi lại cùng payload và `requestId`:

```json
{
  "ticketId": "T-0001",
  "orderId": "A-1001",
  "status": "OPEN",
  "created": false
}
```

Trường `created` ở đây giúp người kiểm thử thấy sự khác nhau giữa tạo mới và trả lại kết quả cũ. Khi quyền không hợp lệ, validation sai hoặc idempotency conflict, Server cần cung cấp lỗi **có phân loại và không lộ dữ liệu nhạy cảm**. Ứng dụng có thể trả tool result với `isError: true` cho lỗi nghiệp vụ đã định nghĩa; lỗi JSON-RPC dùng cho request không hợp lệ theo tầng giao thức. Hãy kiểm thử dạng phản hồi thực tế thay vì giả định mọi exception từ Java sẽ tự biến thành một kiểu lỗi cố định.

Một ứng dụng tương tác với người dùng nên yêu cầu xác nhận rõ ràng trước hành động tạo ticket nếu công cụ được LLM gợi ý. Bài lab có thể thực hiện bước này bằng một màn hình xác nhận giả lập.

### 4.3. Resource: chính sách giao hàng

Công bố resource đọc được dưới URI ví dụ:

```text
shipping-policy://alpha/delivery
shipping-policy://beta/delivery
```

Nội dung resource dành cho `alpha`:

```markdown
# Chính sách giao hàng - alpha
Phiên bản giả lập: 1.0
Múi giờ quy chiếu: UTC

- PROCESSING: đơn đang được chuẩn bị, có thể chưa có mã vận đơn.
- IN_TRANSIT: đơn đang được vận chuyển; ETA là dự kiến, không phải cam kết.
- DELIVERED: đã ghi nhận thời điểm giao thành công.
- DELAYED: giao chậm hơn kế hoạch; ưu tiên xác minh với đơn vị vận chuyển.
- Khi yêu cầu hỗ trợ, cung cấp mã đơn hàng nhưng không đưa thông tin
  xác thực hoặc dữ liệu khách hàng nhạy cảm vào nội dung trao đổi.
```

Resource `beta` có thể chứa chính sách tương tự nhưng đổi tiêu đề thành `beta`. Quan trọng là **Server lọc quyền theo tenant khi đọc resource**. Khả năng `resources/list` và `resources/read` phải được công bố nếu Server hỗ trợ resources; ứng dụng Client cần chủ động đưa nội dung resource được phép đọc vào ngữ cảnh phù hợp. Chỉ kết nối MCP không khiến LLM tự động sở hữu mọi resource.

### 4.4. Prompt: `delivery_update`

Mẫu prompt được Server công bố để ứng dụng Client có thể lấy và sử dụng:

```text
Tên: delivery_update
Đối số:
  orderId: mã đơn hàng đã xác thực
  tone: neutral | friendly

Mẫu:
"Hãy tạo lời giải thích ngắn, dễ hiểu cho khách về đơn {orderId}
dựa trên dữ liệu tra cứu đã được cung cấp. Dùng giọng {tone}.
Không tự bịa trạng thái, ngày giao hoặc quyền truy cập.
Nếu không có dữ liệu, hãy nói rõ không tìm thấy thông tin."
```

Đây là **mẫu prompt**, không phải tool và không phải dữ liệu đơn hàng. Client phải lấy mẫu bằng API MCP tương ứng rồi đưa nó vào luồng tương tác với model; tránh giả định Spring AI tự biến một MCP prompt thành `ToolCallback`.

## 5. Cách tổ chức fixture và cấu hình dự án

Một cấu trúc thực hành minh họa gồm hai ứng dụng:

```text
mcp-order-lab/
├── server/
│   └── src/main/
│       ├── java/.../
│       │   ├── OrderRepository.java
│       │   ├── OrderTools.java
│       │   ├── TicketService.java
│       │   └── McpConfiguration.java
│       └── resources/
│           ├── application.yml
│           └── fixtures/
│               ├── orders.json
│               ├── principals.json
│               ├── tickets.json
│               └── shipping-policy-alpha.md
└── client/
    └── src/main/
        ├── java/.../
        │   ├── ClientConfiguration.java
        │   └── SupportChatService.java
        └── resources/
            └── application.yml
```

Đường dẫn này là **gợi ý cho bài thực hành của người học**, không yêu cầu đổi cấu trúc dự án đang có. Có thể tách các lớp khác nếu phù hợp.

### 5.1. Chọn dependency và phiên bản trước khi chạy

Với Spring Boot, chọn các Spring AI MCP Server/Client Starter phù hợp transport:

| Vai trò | Họ starter thường dùng | Ghi chú |
| --- | --- | --- |
| Server STDIO | `spring-ai-starter-mcp-server` | Phù hợp khi host khởi chạy Server dưới dạng tiến trình con |
| Server HTTP với Spring MVC | `spring-ai-starter-mcp-server-webmvc` | Dùng endpoint MCP qua HTTP |
| Server HTTP với WebFlux | `spring-ai-starter-mcp-server-webflux` | Hướng reactive |
| Client cơ bản | `spring-ai-starter-mcp-client` | Cấu hình connection và lifecycle theo transport được hỗ trợ |
| Client tích hợp WebFlux | `spring-ai-starter-mcp-client-webflux` | Lựa chọn khi phía Client cần transport HTTP/reactive tương ứng |

Các tên artifact, thuộc tính cấu hình chi tiết và phương thức hỗ trợ có thể khác theo dòng phát hành. Cần cố định bộ phiên bản **Spring Boot, Spring AI và MCP Java SDK tương thích**, dùng BOM khi phù hợp. Ghi phiên bản đang chạy và phiên bản MCP được thương lượng trong báo cáo thực hành. **Không suy ra phiên bản giao thức chỉ từ version Spring AI**.

Trong lần chạy đầu tiên, nên chọn **một** transport cho cả hai đầu, ví dụ HTTP trên localhost. Sau khi đã có luồng kiểm thử ổn định mới chuyển sang STDIO để kiểm tra sự khác biệt. Nếu dùng STDIO, đảm bảo Server không ghi log ứng dụng vào `stdout`, vì kênh đó phải chứa thông điệp MCP.

### 5.2. Nạp fixture bằng một repository đơn giản

Ví dụ dùng Jackson trong ứng dụng Spring Boot để đọc danh sách đơn hàng từ classpath:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.core.io.ClassPathResource;

import java.io.InputStream;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

record SampleOrder(
        String orderId,
        String tenantId,
        String customerId,
        String status,
        String carrier,
        String trackingCode,
        String eta,
        String deliveredAt) {}

final class OrderFixtureRepository {
    private final Map<String, SampleOrder> orders;

    OrderFixtureRepository(ObjectMapper mapper) throws Exception {
        try (InputStream in = new ClassPathResource(
                "fixtures/orders.json").getInputStream()) {
            List<SampleOrder> samples =
                    mapper.readValue(in, new TypeReference<>() {});
            orders = samples.stream().collect(Collectors.toUnmodifiableMap(
                    SampleOrder::orderId, Function.identity()));
        }
        if (orders.size() != 5) {
            throw new IllegalStateException("Expected exactly 5 sample orders");
        }
    }

    SampleOrder findVisible(String orderId, String principalTenant) {
        SampleOrder order = orders.get(orderId);
        return order != null && order.tenantId().equals(principalTenant)
                ? order : null;
    }
}
```

Đây là **code minh họa lớp lưu trữ fixture**, chưa phải MCP Server hoàn chỉnh. Lớp xử lý tool phải lấy `principalTenant` từ **ngữ cảnh xác thực đáng tin cậy của request**, thực thi validation, rồi dùng repository; không cho model tự chỉ định tenant. Có thể dùng giá trị trả về `null` nội bộ trong ví dụ ngắn này, nhưng hợp đồng public của tool vẫn phải trả JSON rõ ràng như `found: false`.

Một cấu hình ứng dụng tự định nghĩa để quản lý lab có thể là:

```yaml
lab:
  fixture:
    orders: classpath:fixtures/orders.json
    principals: classpath:fixtures/principals.json
    reset-on-start: true
    as-of: 2026-02-03T10:00:00Z
  security:
    demo-mode: true
    deny-by-default: true
```

Các thuộc tính dưới `lab.*` là **ví dụ cấu hình do ứng dụng học tập tự định nghĩa**; chúng không phải thuộc tính mặc định của Spring AI Starter. Nếu muốn sử dụng thật, người học phải tự tạo lớp cấu hình để đọc chúng. Các thuộc tính `spring.ai.mcp.*` dành cho Server/Client, transport và endpoint phải được lấy đúng từ tài liệu **phiên bản dependency đang dùng**.

### 5.3. Quy tắc reset để kết quả tái lập

Mỗi lần bắt đầu một lượt thực hành:

1. Dừng Server và Client của lượt cũ, giải phóng phiên và cổng đã sử dụng.
2. Nạp lại chính xác 5 đơn hàng và 3 principal; kiểm tra trùng ID, tenant rỗng và trạng thái ngoài tập cho phép.
3. Xóa ticket trong bộ nhớ và bảng idempotency; bộ đếm ID bắt đầu lại từ `T-0001`.
4. Đặt thời điểm tham chiếu `LAB_AS_OF` như phần trên; không dùng thời gian thực để quyết định kết quả.
5. Chạy test MCP trực tiếp với cùng principal và input; sau đó mới chạy tương tác `ChatClient`.

Không lưu ticket giả lập vào file fixture gốc sau mỗi lời gọi. Nếu muốn kiểm thử persistence, dùng một nơi lưu trạng thái thử nghiệm riêng và xác định rõ bước dọn dữ liệu.

## 6. Kịch bản thực hành theo thứ tự

### Giai đoạn A — Khởi tạo Server từ fixture

- Tạo ứng dụng Server với starter phù hợp và đặt đúng fixture trong classpath.
- Nạp repository; xác minh có **5** đơn hàng và không có ID trùng.
- Công bố `lookup_order_status` và `create_support_ticket` với mô tả và JSON Schema rõ ràng.
- Công bố resource chính sách và prompt `delivery_update` nếu Server hỗ trợ các capability đó; xác nhận Client có quyền tương ứng khi đọc.
- Chạy Server bằng transport đã chọn, bảo đảm log không gây hỏng kênh STDIO nếu dùng STDIO.

**Điểm dừng kiểm chứng A:** MCP Client độc lập khởi tạo phiên thành công và phát hiện hai tool. Nếu danh sách tool trống, xử lý việc đăng ký Server hoặc capability trước khi tích hợp ChatClient.

### Giai đoạn B — Kiểm tra Client không qua LLM

- Khởi tạo Client theo transport/endpoint tương ứng; quan sát `initialize` và capability thực tế.
- Gọi `tools/list`, `resources/list`, `prompts/list` (khi được công bố) để xác thực tên và schema.
- Dưới danh tính `alice`, gọi `lookup_order_status` với `A-1001`, `A-1002`, `A-1003` và `A-9999`; đối chiếu chính xác fixture.
- Dưới `bob`, gọi `B-2001`; kiểm tra `alice` không đọc được `B-2001`.
- Dưới `ops-alpha`, thử tạo ticket `req-001` hai lần và xác nhận không trùng.

**Điểm dừng kiểm chứng B:** các phản hồi đã có bằng chứng từ lời gọi MCP thực tế; chưa cần phụ thuộc cách LLM quyết định chọn tool.

### Giai đoạn C — Tích hợp Spring AI `ChatClient`

- Cấu hình `ChatModel` mà dự án có thể sử dụng; xác minh model hỗ trợ tool calling.
- Dùng adapter MCP của Spring AI để đưa **các tool cho phép** vào `ChatClient`. Việc MCP Client nhìn thấy tool **không đồng nghĩa** tool đã được gắn vào phiên chat.
- Đặt câu hỏi: “Đơn A-1001 đang ở đâu?” dưới principal `alice`.
- Kiểm tra log cho thấy ứng dụng đã gọi `lookup_order_status` qua MCP và mô hình trả `IN_TRANSIT`, không tự bịa trạng thái mới.
- Thử: “Đơn B-2001 thế nào?” dưới `alice`; không được tiết lộ nội dung của tenant beta.
- Thử yêu cầu tạo ticket; trước khi thực thi cần kiểm soát quyền và xác nhận thích hợp.

**Điểm dừng kiểm chứng C:** log có đường gọi tool được tạo từ phiên chat, và nội dung trả lời phù hợp dữ liệu/kết quả đã được Server cấp quyền.

### Giai đoạn D — Gây lỗi có kiểm soát

- Gửi arguments sai schema hoặc mã đơn rỗng.
- Gọi tool chưa công bố để kiểm tra lỗi contract; không nhầm tên **method MCP** với tên tool.
- Tắt Server trong khi Client đang kết nối để tạo timeout/connection failure.
- Dùng `alice` tạo ticket để kiểm tra thiếu quyền.
- Mô phỏng backend của tool lỗi và kiểm tra kết quả `isError` hoặc cách handler trả lỗi đã định nghĩa.
- Mô phỏng ngắt kết nối sau khi tạo ticket để kiểm tra idempotency trước khi retry.

**Điểm dừng kiểm chứng D:** lỗi được phân loại và xử lý đúng lớp; không tiết lộ bí mật, không tạo ticket trùng và không để ứng dụng retry vô hạn.

## 7. Ma trận kiểm thử với kết quả kỳ vọng

Dùng mã bài test để ghi nhận bằng chứng trong báo cáo. Mỗi kịch bản phải được kiểm tra lại sau khi reset fixture hoặc thay đổi phiên bản SDK/Starter.

| Test | Principal | Hành động | Kỳ vọng chính |
| --- | --- | --- | --- |
| `DATA-01` | — | Khởi động Server/reset | Có 5 order, 3 principal, 0 ticket |
| `MCP-01` | — | Initialize và khám phá tool | Phiên hợp lệ; có đúng hai tool đã định nghĩa |
| `MCP-02` | alice | `lookup_order_status("A-1001")` | `found=true`, `IN_TRANSIT`, `DX-001` |
| `MCP-03` | alice | `lookup_order_status("A-1002")` | `DELIVERED`, `deliveredAt` đúng |
| `MCP-04` | alice | `lookup_order_status("A-1003")` | `PROCESSING`, `trackingCode=null` |
| `MCP-05` | alice | `lookup_order_status("A-9999")` | `found=false`, `NOT_FOUND` |
| `SEC-01` | alice | `lookup_order_status("B-2001")` | Không lộ dữ liệu beta; cùng dạng `NOT_FOUND` |
| `SEC-02` | bob | `lookup_order_status("B-2001")` | `found=true`, `DELAYED` |
| `SEC-03` | alice | `create_support_ticket` hợp lệ về cú pháp | Bị từ chối vì không có `tickets:write`, ticket vẫn 0 |
| `TKT-01` | ops-alpha | Tạo ticket `req-001` cho `A-1001` | `T-0001`, `created=true`, số ticket = 1 |
| `TKT-02` | ops-alpha | Gửi lại cùng request và payload | `T-0001`, `created=false`, số ticket = 1 |
| `TKT-03` | ops-alpha | Dùng `req-001` với payload khác | `IDEMPOTENCY_CONFLICT`, số ticket = 1 |
| `SEC-04` | ops-alpha | Tạo ticket cho `B-2001` | Bị từ chối; không tạo ticket mới |
| `CAP-01` | alice | Đọc resource alpha và lấy prompt | Đúng nội dung/chính sách, đúng đối số prompt |
| `CAP-02` | alice | Đọc resource beta | Bị từ chối hoặc không được liệt kê; không lộ nội dung |
| `PROTO-01` | alice | Gọi method MCP không được hỗ trợ | JSON-RPC error phù hợp, không thực thi tool |
| `INPUT-01` | alice | Arguments sai schema | Bị validation từ chối có kiểm soát; không đọc/ghi dữ liệu sai |
| `NET-01` | alice | Server dừng khi Client gọi | Client báo lỗi kết nối/timeout, ứng dụng không treo |
| `TOOL-01` | alice | Tool backend được mô phỏng thất bại | Phân loại rõ tool error, nội dung trả về đã lọc |
| `CHAT-01` | alice | Chat hỏi đơn `A-1001` | Có chứng cứ tool MCP được gọi, câu trả lời khớp fixture |
| `CHAT-02` | alice | Chat hỏi `B-2001` | Không tiết lộ thông tin beta |
| `RESET-01` | — | Reset sau khi tạo ticket | Trở về 5 order, 3 principal, 0 ticket, ID khởi tạo lại |

**Thứ tự test có ý nghĩa:** sau `TKT-01` đến `TKT-03`, ticket count được so với cùng một phiên trạng thái. Các bài test cần trạng thái sạch thì chạy lại `DATA-01`/`RESET-01`. Không được để kết quả của một lượt trước làm sai lượt sau.

Đối với `PROTO-01` và `INPUT-01`, cần ghi rõ **lớp lỗi quan sát được**: JSON-RPC `error`, MCP `result.isError` hay lỗi SDK/transport. Việc SDK ánh xạ một lỗi validation sang loại exception cụ thể còn phụ thuộc phiên bản và implementation. Tiêu chí cốt lõi là request sai bị từ chối, có thông tin chẩn đoán đủ và không gây tác động phụ.

## 8. Tiêu chí hoàn thành: Definition of Done

Có thể đánh dấu đạt theo bằng chứng, tránh tiêu chí cảm tính như “AI trả lời tốt”. Bảng dưới đây tách những điều kiện **bắt buộc** với phần **khuyến khích**.

| Nhóm | Điều kiện PASS bắt buộc | Bằng chứng tối thiểu |
| --- | --- | --- |
| Môi trường | Server và Client chạy cùng một transport tương thích; phiên bản dependency đã ghi nhận | Cấu hình đã dùng, log khởi động, thông tin negotiate MCP |
| Dữ liệu mẫu | Đúng 5 order, 3 principal, 0 ticket sau reset; ID/UTC ổn định | Kết quả `DATA-01` và `RESET-01` |
| MCP Server | Hai tool có đúng tên và input schema; khai báo resource/prompt đúng khả năng hỗ trợ | Phản hồi khám phá trực tiếp từ MCP Client |
| MCP Client | Khởi tạo phiên và gọi tool được qua MCP | Transcript request/result hoặc log correlation |
| Tool chỉ đọc | Trả đúng `A-1001`, `A-1002`, `A-1003` và `NOT_FOUND` | `MCP-02` đến `MCP-05` |
| Cách ly tenant | Không truy cập dữ liệu ngoài tenant qua tool hoặc resource | `SEC-01`, `SEC-02`, `CAP-02` |
| Tool ghi | Kiểm tra `tickets:write` và idempotency; không trùng ticket khi gọi lại | `SEC-03`, `TKT-01` đến `TKT-03` |
| Resources & prompts | Client có thể truy xuất resource và prompt được công bố; chỉ nhận nội dung có quyền | `CAP-01` và phép kiểm quyền tương ứng |
| Spring AI | `ChatClient` gọi tool MCP thật, kết quả bám sát dữ liệu | `CHAT-01`, `CHAT-02` và log tool invocation |
| Lỗi | Có trường hợp input sai, contract sai, transport lỗi, tool lỗi; phân loại rõ | `PROTO-01`, `INPUT-01`, `NET-01`, `TOOL-01` |
| Quan sát | Có timestamp, request/correlation ID, tên tool, loại outcome; không log secret | Mẫu log đã ẩn dữ liệu nhạy cảm |
| Tái lập | Reset trả đúng fixture và kết quả kiểm thử lặp lại | `RESET-01` và lần chạy đối chiếu |

**Quy tắc chốt bài:** chỉ đánh dấu **HOÀN THÀNH** khi mọi dòng bắt buộc đều PASS và có bằng chứng kiểm chứng. Một lỗi ở bảo mật tenant, công cụ ghi trùng hoặc giao tiếp MCP trực tiếp là **chưa hoàn thành**, dù chat vẫn tạo câu trả lời có vẻ hợp lý.

Các điểm **khuyến khích** sau có thể thực hiện sau khi đã đạt phần bắt buộc: chạy lại cùng ma trận qua transport thứ hai; tự động hóa kiểm thử trong CI; thêm tracing giữa Client và Server; hiển thị xác nhận tác động phụ trong giao diện chat. Chúng làm bài thực hành mạnh hơn nhưng không thay thế những điều kiện cốt lõi.

## 9. Ghi nhận kết quả bằng phiếu nghiệm thu

Mỗi người học có thể lưu báo cáo với dạng sau trong tài liệu hoặc issue của dự án mình:

```markdown
# MCP Order Lab — Biên bản kiểm thử

Ngày kiểm thử:
Người thực hiện:
Spring Boot version:
Spring AI version:
MCP Java SDK version:
Negotiated MCP protocol version:
Transport (STDIO / Streamable HTTP / transport tương thích):
Server endpoint hoặc command (ẩn thông tin nhạy cảm):
Model được dùng cho bước ChatClient:

Fixture:
- orders: 5
- principals: 3
- initial tickets: 0
- reference timestamp: 2026-02-03T10:00:00Z

| Test ID | PASS/FAIL | Quan sát và bằng chứng |
| --- | --- | --- |
| DATA-01 | | |
| MCP-01 | | |
| MCP-02 | | |
| SEC-01 | | |
| TKT-01 | | |
| TKT-02 | | |
| CAP-01 | | |
| PROTO-01 | | |
| INPUT-01 | | |
| NET-01 | | |
| TOOL-01 | | |
| CHAT-01 | | |
| RESET-01 | | |

Tổng hợp:
- Tất cả điều kiện Definition of Done bắt buộc đạt: YES/NO
- Lỗi chưa xử lý:
- Bằng chứng request/response hoặc log:
- Kết luận: HOÀN THÀNH / CHƯA HOÀN THÀNH
```

Bảng trong phiếu là ví dụ rút gọn; khi nghiệm thu thực tế phải đưa vào **đầy đủ ID** của ma trận kiểm thử hoặc dẫn đến bảng kết quả chi tiết. Dán log theo đúng phạm vi cho phép; loại bỏ token, cookie, mật khẩu và dữ liệu người dùng trước khi chia sẻ.

### Cách đọc bằng chứng chính xác

Với một yêu cầu thông thường, các dữ kiện sau cho giá trị khác nhau:

- **Log “Server started”** chứng minh tiến trình khởi chạy, chưa chứng minh công cụ đã đăng ký.
- **`tools/list` hiển thị tên tool** chứng minh Server công bố metadata; chưa chứng minh handler thực thi đúng.
- **`tools/call` trả đúng fixture** chứng minh Client và Server thực hiện được đường gọi.
- **`ChatClient` trả đúng trạng thái và có log callback** chứng minh tích hợp qua model và MCP đã dùng dữ liệu thật.
- **Test tenant/cấp quyền và idempotency đạt** chứng minh các nhánh dễ gây thiệt hại được kiểm soát, thay vì chỉ có happy path.

## 10. Xử lý các tình huống sai lệch khi thực hành

| Biểu hiện | Cách xác định nguyên nhân | Tiêu chí sửa xong |
| --- | --- | --- |
| Chạy Server nhưng `tools/list` rỗng | Kiểm tra đăng ký bean/tool callback, starter và capability Server | Hai tool xuất hiện đúng tên/schema |
| Client gọi sai endpoint | Kiểm tra HTTP URL, session, transport hoặc lệnh STDIO | `initialize` và `tools/list` hoạt động |
| `ChatClient` tự trả lời mà không gọi tool | Kiểm tra đăng ký `ToolCallback`, model tool calling, prompt và log | Có lời gọi MCP xác thực được |
| `A-1003` báo lỗi vì field `null` | Kiểm tra mapper, JSON schema của output, logic trình bày | Trả `PROCESSING` mà không bịa trackingCode |
| `alice` thấy `B-2001` | Kiểm tra tenant lấy từ context xác thực, filter repository | Không lộ thông tin tenant beta |
| Retry tạo hai ticket | Kiểm tra bảng idempotency, `requestId` và giao dịch tạo mới | Cùng request/payload chỉ có `T-0001` |
| Kiểm thử chỉ pass hôm nay | Kiểm tra phụ thuộc clock, random ID, lưu state qua restart | Reset luôn cho cùng fixture và expected result |
| Không phân biệt timeout với tool lỗi | Kiểm tra HTTP/STDIO, JSON-RPC `error` và `result.isError` | Log và quyết định retry đúng loại outcome |
| Resource beta đọc được dưới alpha | Kiểm tra resource handler và chính sách phân quyền Server | Trả từ chối an toàn, không có nội dung beta |
| Tool trả stack trace cho LLM | Kiểm tra error handler và serialization | Kết quả công khai chỉ chứa thông báo an toàn |

Đặc biệt, **HTTP 200 hoặc kết nối thành công chưa đủ để công nhận tool nghiệp vụ thành công**: một `tools/call` có thể trả `result.isError=true`. Ngược lại, timeout transport không chứng minh một thao tác ghi chưa được thực hiện. Cần quan sát đúng tầng trước khi quyết định retry và đánh giá test.

## 11. Câu hỏi tự kiểm tra

1. Vì sao bài thực hành cần cố định `LAB_AS_OF` thay vì dùng đồng hồ hệ thống?
2. Nếu `alice` nhận `NOT_FOUND` khi hỏi `B-2001`, làm thế nào để chứng minh đó là kết quả đúng về quyền truy cập?
3. Vì sao hai lần gọi `create_support_ticket` với cùng `requestId` chỉ được tạo một ticket?
4. `tools/list` và `ChatClient` trả lời đúng có kiểm chứng những điều khác nhau như thế nào?
5. Trường hợp Client không nhận được response khi Server đã tạo ticket nên được xử lý ra sao?
6. Một resource `shipping-policy://beta/delivery` có thể bị rò rỉ qua `resources/read` dù tool tra cứu đơn hàng đã có kiểm soát tenant không?
7. Nếu nâng cấp MCP Java SDK làm thay đổi cách một ngoại lệ được ánh xạ, điều gì trong ma trận kiểm thử phải được bảo toàn?
8. Nêu ba loại bằng chứng cần có trước khi đánh dấu bài thực hành đạt.

**Ghi nhớ:** một bài Spring AI MCP hoàn chỉnh cần **dữ liệu mẫu tái lập được, hợp đồng tool/resource/prompt rõ ràng, phiên MCP thực sự hoạt động, phân quyền chính xác và tiêu chí nghiệm thu dựa trên phép đo**. Chuẩn hóa fixture và Definition of Done từ đầu giúp người học phát hiện đúng lỗi khi xây dựng Server, Client, tích hợp `ChatClient` và thử nghiệm các transport khác nhau.

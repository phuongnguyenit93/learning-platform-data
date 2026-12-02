# Phân biệt CORS, kiểm tra Origin và xác thực phía server

> **Mục tiêu bài học:** Phân biệt ba cơ chế thường bị nhầm khi đưa MCP Server lên HTTP: **CORS** điều khiển quyền truy cập phản hồi từ JavaScript trong trình duyệt; **kiểm tra Origin** giúp phía Server từ chối yêu cầu xuất phát từ nguồn web không được cho phép; **xác thực và phân quyền** quyết định ai được kết nối, xem tài nguyên và thực thi từng công cụ. Biết áp dụng chúng khi tích hợp Spring AI MCP Server/Client và kiểm thử cả thành công lẫn lỗi bảo mật.

**Phạm vi:** Bài thuộc chương **Triển khai MCP Server qua HTTP** của module **SPRING_AI_MCP**. Module hướng đến việc dùng Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI khám phá **tools**, **resources**, **prompts** qua một hợp đồng thống nhất, tích hợp với `ChatClient`, lựa chọn transport và bảo vệ các thao tác nghiệp vụ. Nội dung tập trung vào MCP chạy qua **Streamable HTTP**; nguyên tắc bảo mật HTTP cũng có thể áp dụng với endpoint HTTP+SSE đời trước, nhưng đường dẫn và vòng đời kết nối không giống nhau.

## 1. Một ví dụ có ba câu hỏi bảo mật khác nhau

Giả sử nhóm phát triển triển khai MCP Server tại:

```text
https://mcp.example.com/mcp
```

Server công bố công cụ `get_order_status(orderId)` để đọc trạng thái đơn hàng và `create_refund(orderId)` để tạo yêu cầu hoàn tiền. Hai loại MCP Client cần truy cập:

- **Ứng dụng Spring Boot/Spring AI ở backend:** Client Java chạy cùng hệ thống trợ lý, dùng `ChatClient` để gọi công cụ.
- **Ứng dụng chạy trong trình duyệt:** JavaScript tại `https://assistant.example.com` muốn gửi HTTP request trực tiếp tới MCP Server.

Ba câu hỏi không thể gộp thành một:

1. **Trình duyệt có cho JavaScript đọc response từ `mcp.example.com` không?** Đây là vấn đề **CORS**.
2. **MCP Server có muốn chấp nhận yêu cầu mang `Origin: https://other.example` không?** Đây là vấn đề **kiểm tra Origin ở Server** và chính sách nguồn được phép.
3. **Request có đến từ một danh tính được xác thực, và danh tính đó có quyền xem đơn hàng hoặc tạo hoàn tiền không?** Đây là vấn đề **authentication/authorization**.

Ngay cả khi CORS đã cho phép trình duyệt đọc response, Server vẫn phải kiểm tra quyền đối với dữ liệu thật. Và một Client Java có thể gọi endpoint mà không chịu cơ chế CORS của trình duyệt; nó cũng phải qua xác thực và phân quyền.

## 2. CORS là gì và thực sự bảo vệ điều gì?

**Cross-Origin Resource Sharing (CORS)** là cơ chế dựa trên các HTTP header để **trình duyệt** quyết định có cho một trang web đọc response từ một origin khác hay không. Một *origin* được xác định bởi **scheme + host + port**.

| URL | So với `https://assistant.example.com` | Lý do |
| --- | --- | --- |
| `https://assistant.example.com/api` | Cùng origin | Cùng scheme, host và port mặc định. |
| `https://mcp.example.com/mcp` | Khác origin | Host khác. |
| `http://assistant.example.com` | Khác origin | Scheme `http` khác `https`. |
| `https://assistant.example.com:8443` | Khác origin | Port khác. |

Một trang đang chạy tại `https://assistant.example.com` dùng `fetch` gọi `https://mcp.example.com/mcp` sẽ chịu các quy tắc CORS. Trình duyệt có thể thực hiện **preflight request** để hỏi Server có cho phép method và header dự kiến không.

### 2.1. Preflight là gì?

Trong trường hợp điển hình, JavaScript gửi `POST` với `Content-Type: application/json` và `Authorization: Bearer ...`. Trình duyệt có thể gửi trước một request `OPTIONS`:

```http
OPTIONS /mcp HTTP/1.1
Host: mcp.example.com
Origin: https://assistant.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type,mcp-protocol-version
```

Nếu origin, method và headers được cho phép, Server có thể trả:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://assistant.example.com
Access-Control-Allow-Methods: GET, POST, DELETE, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, Accept, MCP-Protocol-Version, Mcp-Session-Id, Last-Event-ID
Vary: Origin
```

Đây là **ví dụ chính sách**, không phải danh sách method/header mà mọi MCP Server bắt buộc hỗ trợ. `DELETE` có thể xuất hiện nếu phiên bản Streamable HTTP/Server có cơ chế kết thúc session tương ứng; GET SSE là khả năng tùy chọn. Cấu hình chỉ nên cho phép những method và header thực tế cần dùng.

Browser nhận được phản hồi preflight phù hợp mới tiếp tục gửi request POST thực tế. **Preflight không xác thực người dùng và không phải lời gọi MCP**: nó không chứa `initialize`, `tools/list` hay `tools/call`. Trong thiết kế dùng bearer token, preflight thường không có bearer token của lời gọi thật, nên phải xử lý bằng CORS trước khi yêu cầu xác thực POST.

### 2.2. Response POST cũng cần CORS

Khi request POST hợp lệ được xử lý, response cần header cho phép nguồn web tương ứng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://assistant.example.com
Vary: Origin

{"jsonrpc":"2.0","id":7,"result":{"tools":[]}}
```

Nếu Server dùng **Streamable HTTP** và trả `text/event-stream` ngay trong response của POST, việc JavaScript có đọc được luồng response đó vẫn chịu chính sách CORS. Nếu Server hỗ trợ GET SSE tại cùng MCP endpoint, GET từ một trang khác origin cũng phải được áp dụng chính sách nhất quán.

### 2.3. Một số header dễ nhầm

| Header | Chiều truyền | Ý nghĩa |
| --- | --- | --- |
| `Origin` | Request của browser hoặc Client tự gửi | Origin của trang/ngữ cảnh tạo request. |
| `Access-Control-Allow-Origin` | Response của Server | Origin được phép đọc response theo quy tắc CORS. |
| `Access-Control-Allow-Methods` | Response preflight | Những HTTP method được phép đối với yêu cầu CORS. |
| `Access-Control-Allow-Headers` | Response preflight | Những request header phi mặc định được phép. |
| `Access-Control-Expose-Headers` | Response của Server | Những response header mà JavaScript có thể đọc thêm. |
| `Access-Control-Allow-Credentials` | Response của Server | Cho phép response được chia sẻ với request ở chế độ credentials phù hợp. |
| `Vary: Origin` | Response của Server | Giúp cache phân biệt response theo `Origin`. |

Một MCP Server có quản lý session HTTP có thể trả `Mcp-Session-Id` ở response `initialize`. Nếu JavaScript cần đọc header này, CORS cần **expose header** tương ứng, ví dụ:

```http
Access-Control-Expose-Headers: Mcp-Session-Id
```

Việc cho phép đọc session header **không cấp quyền nghiệp vụ**. Session ID cũng không phải token xác thực.

## 3. Tại sao CORS không phải tường lửa và không phải authentication?

CORS được **trình duyệt** thực thi. `curl`, ứng dụng Java, Node.js chạy ở server hoặc một client HTTP tự viết có thể gửi request trực tiếp mà không tuân theo quyết định CORS của browser.

Ví dụ:

```bash
curl -i https://mcp.example.com/mcp
```

Đây không phải phép thử xác thực MCP hoàn chỉnh; nó chỉ minh họa rằng một HTTP client ngoài trình duyệt **không bị chặn chỉ bởi quy tắc JavaScript CORS**. Server sẽ nhận và tự quyết định trả lỗi phương thức, thiếu xác thực, phiên không hợp lệ hoặc kết quả khác.

CORS cũng không bảo đảm rằng request đã không được gửi. Một số request cross-origin đơn giản có thể được trình duyệt gửi đi nhưng JavaScript bị chặn đọc response. Vì vậy:

- Không dùng “browser báo CORS error” làm bằng chứng công cụ ghi không được thực thi.
- Không tin `Access-Control-Allow-Origin` như chứng nhận người dùng.
- Không biến việc thêm `Access-Control-Allow-Origin: *` thành cách sửa mọi lỗi bảo mật/kết nối.
- Không kết luận một Java MCP Client thất bại vì CORS nếu nó gọi Server từ backend: hãy kiểm tra HTTP status, auth, transport và MCP handshake.

Trong thực tế, Client chạy trong backend Spring AI thường **không cần CORS** để gọi MCP Server. Tuy nhiên, chính MCP Server vẫn phải thực thi xác thực, phân quyền và chính sách chấp nhận nguồn request phù hợp.

## 4. Kiểm tra Origin ở phía Server là lớp bảo vệ riêng

**Origin validation** nghĩa là Server nhận request, đọc header `Origin` nếu được gửi và so sánh với danh sách nguồn được cho phép. Với Streamable HTTP, kiểm tra này đặc biệt quan trọng để giảm nguy cơ **DNS rebinding** khi MCP Server chạy trên máy nội bộ hoặc loopback.

### 4.1. DNS rebinding liên quan gì tới MCP?

Giả sử người dùng chạy một MCP Server có khả năng đọc tệp hoặc gọi hệ thống nội bộ tại `127.0.0.1`. Một trang web độc hại có thể tìm cách khiến trình duyệt gửi request tới địa chỉ nội bộ thông qua cách điều khiển phân giải DNS và tên host. Nếu Server nhận mọi request mà không kiểm tra `Origin` và quyền, một công cụ nhạy cảm có thể bị lạm dụng.

Kiểm tra `Origin` giúp Server nhận diện và từ chối các request mang origin không được tin tưởng. Với MCP HTTP, đặc tả transport hiện đại nhấn mạnh việc xác minh `Origin` khi có header này; đồng thời Server cục bộ nên chỉ bind vào địa chỉ loopback khi không có nhu cầu truy cập qua mạng.

**Nhưng Origin không phải danh tính mật mã.** Client ngoài browser có thể tự đặt hoặc giả mạo header `Origin`. Vì vậy, Origin check hữu ích như một lớp phòng vệ đối với browser/DNS rebinding, nhưng không được dùng thay token và phân quyền.

### 4.2. Chính sách Origin đúng cách

Một chính sách cho phép ứng dụng web nội bộ:

```text
ALLOWED_ORIGINS:
  https://assistant.example.com
  https://admin.example.com
```

Các lưu ý thiết kế:

1. So sánh **origin đầy đủ**: scheme, hostname và port. Không kiểm tra theo chuỗi `contains("example.com")`.
2. Dùng một tập nguồn cố định hoặc cấu hình do quản trị viên kiểm soát; không phản chiếu mọi giá trị `Origin` thành `Access-Control-Allow-Origin`.
3. Với request có `Origin` nhưng không thuộc allowlist, trả lỗi ngay tại Server trước khi công cụ nghiệp vụ có thể chạy.
4. Với **Client không gửi Origin** (thường gặp ở Java backend), quyết định chấp nhận theo chính sách ứng dụng và xác thực của request. Không tự coi “vắng Origin” là có quyền.
5. Khi chạy sau reverse proxy, kiểm tra cấu hình `Host`, `Forwarded` và `X-Forwarded-*` từ các proxy đáng tin; không tin header do Internet tùy ý gửi.

Một Client Java có thể tự viết `Origin: https://assistant.example.com`; điều đó không chứng minh nó chính là trang web được cho phép. Danh tính người gọi cần cơ chế xác thực riêng.

### 4.3. Origin check và CORS có thể phối hợp thế nào?

| Tình huống | Trách nhiệm |
| --- | --- |
| Browser `OPTIONS` từ origin hợp lệ | CORS middleware trả preflight thích hợp. |
| Browser `POST` từ origin hợp lệ | Origin được chấp nhận, sau đó vẫn kiểm tra auth và quyền. |
| Browser `POST` từ origin không được phép | Server từ chối và không thực thi MCP tool. |
| Java MCP Client không gửi `Origin` | Áp dụng chính sách dành cho non-browser client; vẫn kiểm tra auth. |
| Client tùy ý gửi `Origin` giả | Origin check một mình không phát hiện danh tính giả; auth phải bảo vệ endpoint. |

Một số CORS middleware đã kiểm tra `Origin` và từ chối request không hợp lệ phía Server. Khi yêu cầu bảo vệ DNS rebinding và những client ngoài browser, cần **xác nhận hành vi middleware thực tế** trên tất cả method và endpoint, hoặc đặt thêm filter rõ ràng thay vì chỉ tin rằng browser tự áp dụng quy tắc.

## 5. Authentication và authorization mới quyết định ai được dùng công cụ

Hai khái niệm cần tách:

- **Authentication (xác thực):** Request đến từ principal nào? Ví dụ token bearer hợp lệ đại diện một dịch vụ hoặc người dùng.
- **Authorization (phân quyền):** Principal ấy có được gọi tool này và truy cập đúng tài nguyên đó không?

Giả sử Server có tool:

```json
{
  "name": "get_order_status",
  "description": "Đọc trạng thái đơn hàng mà người gọi được phép xem",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string"}
    },
    "required": ["orderId"]
  }
}
```

Schema kiểm tra hình dạng đối số, không xác minh ai sở hữu `orderId`. Dù request có origin hợp lệ, token hợp lệ và tool tồn tại, Server vẫn phải xác định người gọi có quyền xem **đúng đơn hàng đó** hay không.

### 5.1. Một chuỗi kiểm soát an toàn

```mermaid
flowchart TD
    R["HTTP request tới MCP endpoint"] --> O{"Origin có mặt?"}
    O -->|"Có"| V{"Trong allowlist?"}
    V -->|"Không"| F["403: từ chối trước nghiệp vụ"]
    V -->|"Có"| A["Xác thực request"]
    O -->|"Không"| A
    A --> K{"Credential hợp lệ?"}
    K -->|"Không"| U["401 hoặc lỗi xác thực phù hợp"]
    K -->|"Có"| M["MCP: initialize / tools/call"]
    M --> Z{"Principal được phép<br/>dùng tool và xem dữ liệu?"}
    Z -->|"Không"| D["Từ chối, không lộ dữ liệu"]
    Z -->|"Có"| B["Thực thi nghiệp vụ<br/>và trả kết quả tối thiểu"]
```

Sơ đồ trên mô tả **request nghiệp vụ**; request preflight `OPTIONS` được CORS middleware xử lý riêng và thường không mang token. Mã trạng thái ở từng trường hợp có thể khác tùy tầng HTTP, giao thức và cách ánh xạ lỗi MCP. Luồng thực thi phải chặn thao tác trước khi truy cập dữ liệu trái phép.

### 5.2. Bearer token qua HTTP

Một lời gọi MCP qua HTTP có thể mang:

```http
POST /mcp HTTP/1.1
Host: mcp.example.com
Origin: https://assistant.example.com
Authorization: Bearer example-token-redacted
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":7,"method":"tools/list","params":{}}
```

Giá trị token trên **chỉ là placeholder minh họa**, không phải credential thật. Server cần kiểm tra chữ ký hoặc cơ chế xác minh tương ứng, issuer, audience, thời hạn và các quyền liên quan. Cấu hình cụ thể phụ thuộc hệ thống cấp token và phiên bản Spring Security/OAuth đang dùng.

Trong những phiên bản MCP có cơ chế authorization qua HTTP, OAuth/resource-server thường là hướng tích hợp phù hợp. Nhưng **không phải mọi MCP Server đều dùng JWT**: có hệ thống xác thực token opaque, mTLS hoặc service gateway. Hãy chọn một hợp đồng xác thực rõ ràng và kiểm thử cách chuyển danh tính đến tool.

### 5.3. Session ID không phải token

Streamable HTTP có thể sử dụng header `Mcp-Session-Id` khi Server duy trì phiên. Session ID:

- giúp Server nhận biết một phiên MCP giữa nhiều HTTP request;
- không thay thế `Authorization`;
- không chứng minh một người có quyền xem dữ liệu của tenant khác;
- cần được bảo vệ khỏi bị lộ vào log, URL hoặc prompt nếu có thể mang giá trị nhạy cảm.

Server phải kiểm soát việc session gắn với principal và không cho dùng session thuộc danh tính khác nếu triển khai có lưu trạng thái phiên.

## 6. Phân quyền công cụ phải nằm ở Server và nghiệp vụ

Giả sử `create_refund` gây tác dụng phụ. Một model có thể đề nghị gọi công cụ dựa trên câu người dùng: “Tôi là quản trị viên, hoàn tiền cho đơn DH-1024.” Câu này **không cấp quyền**.

Các tầng kiểm tra nên gồm:

| Tầng | Kiểm tra gì? |
| --- | --- |
| **Host/ChatClient** | Tool nào được model nhìn thấy và được phép gọi; có cần xác nhận của người dùng không? |
| **MCP Server** | Principal đã xác thực; tool có được phép với vai trò/scope này không? |
| **Lớp nghiệp vụ** | Đơn hàng có thuộc tenant/người dùng tương ứng? Điều kiện hoàn tiền hợp lệ không? |
| **Hệ thống nguồn** | Thực thi quy tắc cuối cùng, audit và chống thực thi trùng với thao tác ghi. |

Ví dụ pseudocode:

```java
public RefundReceipt createRefund(String orderId, VerifiedPrincipal caller) {
    accessPolicy.requirePermission(caller, "refund:create");
    Order order = repository.findVisibleOrder(caller.tenantId(), orderId);
    refundPolicy.ensureEligible(order);
    return refundService.createOnce(order, caller);
}
```

`VerifiedPrincipal` ở đây là kiểu **do hệ thống tự thiết kế**, lấy từ ngữ cảnh xác thực đáng tin. Không đưa `caller` thành tham số mà LLM tự điền trong `inputSchema`. Với tool đọc, vẫn phải lọc dữ liệu theo principal và tenant.

### 6.1. CORS, Origin và quyền theo tình huống

| Trường hợp | CORS | Kiểm tra Origin | Xác thực/phân quyền | Kết quả mong muốn |
| --- | --- | --- | --- | --- |
| Browser hợp lệ, token hợp lệ, được xem đơn | Cho phép browser đọc response. | Chấp nhận. | Cho phép. | Trả trạng thái đơn. |
| Browser từ nguồn lạ | Browser có thể bị chặn đọc response. | **Server từ chối.** | Không được thực thi tool. | Không có tác dụng nghiệp vụ. |
| Browser hợp lệ nhưng thiếu token | Có thể qua preflight. | Chấp nhận origin. | **Từ chối** request thật. | Không trả dữ liệu. |
| Browser hợp lệ, token của người khác | CORS vẫn hợp lệ. | Origin hợp lệ. | **Từ chối** truy cập đơn không thuộc quyền. | Không lộ dữ liệu. |
| Java MCP Client hợp lệ, không có Origin | CORS không chi phối Java client. | Chính sách non-browser phù hợp. | Cho phép nếu credential và quyền hợp lệ. | Trả dữ liệu được phép. |
| `curl` giả mạo Origin được phép, thiếu token | CORS không chặn `curl`. | Có thể qua Origin check. | **Từ chối**. | Không được gọi công cụ. |

## 7. Những ranh giới cần chú ý riêng với Streamable HTTP

Streamable HTTP không phải chỉ có một lời gọi REST thông thường. Một MCP Client có thể dùng:

- **POST** tới MCP endpoint để gửi JSON-RPC request/notification/response; response của POST có thể là `application/json` hoặc `text/event-stream`.
- **GET** tới cùng endpoint để nhận stream SSE nếu Server hỗ trợ.
- **DELETE** tới endpoint để kết thúc session nếu Server và phiên bản transport hỗ trợ cơ chế tương ứng.

Chính sách Origin và xác thực cần áp dụng nhất quán cho các **method được triển khai**. Không chỉ bảo vệ `POST /mcp` rồi để `GET /mcp` hoặc endpoint legacy `/sse` mở tự do nếu chúng có thể trả dữ liệu.

### 7.1. Tại sao CORS phải hiểu SSE?

Nếu response `tools/call` là SSE, trình duyệt vẫn phải có quyền đọc luồng response qua CORS. Một SSE stream có thể kéo dài nên proxy cần xử lý streaming, idle timeout và buffer phù hợp.

SSE không tự tạo quyền truy cập mới. Cookie, bearer token, session và các yêu cầu xác thực vẫn chịu chính sách của hệ thống. Nếu Server dùng header riêng như `Mcp-Session-Id`, phải xem xét `Access-Control-Allow-Headers` cho request và `Access-Control-Expose-Headers` cho response trong trường hợp trình duyệt cần truy cập chúng.

### 7.2. Phân biệt transport với authentication

Một kết nối MCP hoàn tất `initialize` và `notifications/initialized` chứng minh Client/Server đã tiến hành handshake giao thức, **không phải người dùng cuối đã được cấp toàn bộ quyền**. Server có thể chỉ công bố một tập tool, trong khi chính sách cấp quyền còn hạn chế hơn nữa.

```mermaid
sequenceDiagram
    participant W as Browser App
    participant S as MCP HTTP Server
    participant A as Auth Service
    participant B as Business Service
    W->>S: OPTIONS /mcp (Origin + requested headers)
    S-->>W: CORS preflight cho nguồn hợp lệ
    W->>S: POST /mcp (Origin + Bearer + initialize)
    S->>S: Kiểm tra Origin
    S->>A: Xác minh token
    A-->>S: Principal + scopes
    S-->>W: initialize response
    W->>S: POST /mcp (initialized)
    S-->>W: HTTP 202 nếu notification được chấp nhận
    W->>S: POST /mcp (tools/call)
    S->>S: Kiểm tra Origin + auth cho request
    S->>B: Kiểm tra quyền với đúng đối tượng
    B-->>S: Result hoặc từ chối
    S-->>W: MCP result hoặc lỗi phù hợp
```

Sơ đồ mô tả một ví dụ Browser Client dùng bearer token; SDK có thể tự quản lý handshake và quá trình trao đổi metadata. Thứ tự và HTTP status cụ thể cần được xác nhận theo phiên bản MCP Java SDK và transport đang chạy.

## 8. Cấu hình Spring Boot / Spring Security

Ví dụ này dùng **Spring WebMVC, Spring Security và OAuth2 Resource Server** để thể hiện những ranh giới cấu hình. Nó là **mẫu áp dụng**, không phải dự án hoàn chỉnh chạy ngay: còn cần dependency, `issuer-uri` hoặc cách xác minh token, endpoint MCP thật, cấu hình model và phiên bản Spring AI tương thích.

Giả sử MCP Server chạy ở `/mcp`, chỉ cho ứng dụng web tại `https://assistant.example.com` truy cập từ browser, còn Client Java cần mang token hợp lệ. Nếu framework công bố một endpoint khác, phải đổi mapping tương ứng.

### 8.1. CORS allowlist rõ ràng

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class McpCorsConfiguration {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://assistant.example.com"));
        cors.setAllowedMethods(List.of("POST", "GET", "DELETE", "OPTIONS"));
        cors.setAllowedHeaders(List.of(
                "Authorization",
                "Content-Type",
                "Accept",
                "MCP-Protocol-Version",
                "Mcp-Session-Id",
                "Last-Event-ID"));
        cors.setExposedHeaders(List.of("Mcp-Session-Id"));
        cors.setAllowCredentials(false);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/mcp", cors);
        return source;
    }
}
```

Ý nghĩa:

- `setAllowedOrigins` chỉ chấp nhận **origin chính xác**. Không dùng `"*"` như bản vá chung cho hệ thống có dữ liệu riêng.
- `setAllowedHeaders` phục vụ preflight khi Browser Client muốn gửi header cụ thể. Chỉ giữ header thực tế được dùng.
- `setExposedHeaders` cho JavaScript đọc session header khi hợp đồng transport cần.
- `setAllowCredentials(false)` phù hợp ví dụ **không dùng cookie/session browser gửi tự động**. Nếu dùng cookie hoặc credentials mode tương ứng, phải thiết kế lại cả CORS lẫn CSRF, đồng thời **không dùng wildcard origin**.
- `registerCorsConfiguration("/mcp", ...)` chỉ áp dụng đường dẫn ví dụ; không tự bao phủ những endpoint MCP khác nếu có.

Để Browser Client hoạt động, response thật và response SSE cũng cần CORS header do filter/configuration phát ra. Nếu có reverse proxy thêm hoặc thay header CORS, phải tránh chính sách mâu thuẫn giữa proxy và Spring Boot.

### 8.2. Bắt buộc xác thực trên endpoint MCP

Giả sử API chỉ dùng **bearer token** và không xác thực bằng cookie, có thể cấu hình Security Filter Chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class McpSecurityConfiguration {
    @Bean
    SecurityFilterChain mcpSecurity(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/mcp")
                .cors(Customizer.withDefaults())
                .csrf(csrf -> csrf.ignoringRequestMatchers("/mcp"))
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.OPTIONS, "/mcp")
                        .permitAll()
                        .anyRequest().authenticated())
                .oauth2ResourceServer(oauth2 ->
                        oauth2.jwt(Customizer.withDefaults()))
                .build();
    }
}
```

**Giới hạn và điều kiện quan trọng:**

1. Đoạn mã giả định **JWT bearer token** đã được cấu hình xác minh đúng issuer, signature, expiration và audience theo chính sách hệ thống. Đăng ký resource server không tự tạo issuer hay cấp token.
2. `.csrf(...ignoringRequestMatchers("/mcp"))` chỉ thích hợp khi endpoint MCP **không dựa vào cookie/session browser tự gửi để xác thực**, và mô hình chống CSRF của ứng dụng được đánh giá phù hợp. Không copy đoạn tắt CSRF này sang endpoint dùng cookie.
3. `.securityMatcher("/mcp")` chỉ bao phủ đúng endpoint cấu hình. Nếu framework còn endpoint SSE legacy, session, discovery hoặc actuator, phải xác định và bảo vệ từng endpoint theo mục đích.
4. `OPTIONS` được cho phép để preflight hoạt động; **điều này không cấp quyền** cho POST/GET/DELETE thật.
5. `authenticated()` chỉ chứng minh có principal được xác thực. Quyền xem đơn hàng hoặc hoàn tiền vẫn phải kiểm tra trong lớp nghiệp vụ.

Nếu Spring Security đang có nhiều filter chain, xem xét thứ tự khớp đường dẫn và chain áp dụng cho các request MCP. Đừng để chain mặc định rộng hơn vô tình bỏ qua yêu cầu xác thực ở MCP endpoint.

### 8.3. Kiểm tra Origin ngay trên Server

Một filter minh họa chính sách từ chối origin không thuộc allowlist:

```java
import java.io.IOException;
import java.util.Set;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.filter.OncePerRequestFilter;

public final class McpOriginGuard extends OncePerRequestFilter {
    private static final Set<String> ALLOWED_ORIGINS =
            Set.of("https://assistant.example.com");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String origin = request.getHeader("Origin");
        if (origin != null && !ALLOWED_ORIGINS.contains(origin)) {
            response.sendError(
                    HttpServletResponse.SC_FORBIDDEN,
                    "Origin not allowed");
            return;
        }
        chain.doFilter(request, response);
    }
}
```

Đây là **filter minh họa**, chưa được đăng ký vào Spring Security filter chain hay giới hạn path. Khi tích hợp thực tế, hãy đăng ký đúng vị trí để kiểm tra áp dụng cho các request MCP cần thiết và không làm hỏng preflight hợp lệ; tránh đăng ký hai lần nếu đã có cơ chế origin guard tương đương.

Nếu không có `Origin`, ví dụ cho phép request đi qua **để bước xác thực quyết định tiếp**. Hệ thống muốn bắt buộc mọi request có Origin phải quy định rõ chính sách riêng cho Client không chạy browser; không nên gán `Origin: null` hoặc header vắng mặt là một nguồn đáng tin.

Trong nhiều ứng dụng, CORS middleware chính là nơi thực thi so sánh Origin ở phía Server. Filter riêng hữu ích khi muốn có chính sách từ chối bổ sung/nhất quán; phải kiểm thử cả tình huống Java Client không có Origin và Browser Client có Origin.

### 8.4. Bảo vệ theo quyền nghiệp vụ

```java
// Pseudocode nghiệp vụ — VerifiedActor lấy từ auth context đáng tin.
public OrderStatusView getOrderStatus(
        String orderId,
        VerifiedActor actor) {
    Order order = orderRepository.getById(orderId);
    accessPolicy.requireCanRead(actor, order);
    return new OrderStatusView(
            order.id(), order.status(), order.updatedAt());
}
```

Lớp nghiệp vụ không nên phụ thuộc CORS, JSON-RPC hay nội dung prompt. Adapter MCP chỉ chuyển `orderId` do model cung cấp và `VerifiedActor` được xác thực vào service. Tool có tác dụng ghi còn cần kiểm tra điều kiện nghiệp vụ, xác nhận khi phù hợp và idempotency.

## 9. Khi nào dùng Client browser, khi nào để Host gọi MCP?

**Mô hình phổ biến với Spring AI:** trình duyệt gọi API của **Host Spring Boot**, Host sở hữu `ChatClient` và MCP Client, rồi Host gọi MCP Server qua HTTP.

```mermaid
flowchart LR
    U["Browser"] -->|"HTTPS + auth của ứng dụng"| H["Spring AI Host<br/>ChatClient + MCP Client"]
    H <-->|"Model API"| L["LLM"]
    H -->|"MCP HTTP + service/user credential"| M["MCP Server"]
    M --> B["Nghiệp vụ + phân quyền"]
```

Ở mô hình này, CORS trên **MCP Server** có thể không cần thiết cho Host vì Host là Java HTTP Client, không chịu browser CORS. Browser chỉ cần CORS nếu nó gọi **Host** cross-origin. MCP Server vẫn cần **bảo vệ HTTP endpoint, xác thực, phân quyền và chính sách Origin/Host phù hợp**, kể cả khi không có browser trực tiếp.

Trường hợp browser kết nối trực tiếp MCP Server đòi hỏi xem xét thêm:

- Client-side code có quyền gì và token được cấp/quản lý ra sao?
- CORS chỉ cho những nguồn web nào?
- Preflight và POST/GET SSE có được bảo vệ nhất quán không?
- Có phát tán session ID hoặc token trong URL, browser storage, log hay không?
- Server có kiểm tra Origin để giảm nguy cơ DNS rebinding không?
- Hành động nhạy cảm có cần xác nhận ở Host/ứng dụng không?

Nếu Server dùng credential có quyền truy cập nhiều hệ thống nội bộ, tránh cấp quyền rộng cho browser hoặc tin rằng origin hợp lệ là đủ. Server phải giới hạn quyền theo danh tính và tài nguyên thực tế.

## 10. Các lỗi phổ biến khi cấu hình

| Dấu hiệu | Điều có thể xảy ra | Cách phân biệt |
| --- | --- | --- |
| Browser hiển thị **CORS error** | Thiếu/không khớp `Access-Control-Allow-Origin`, headers hoặc methods. | Xem Network tab, preflight OPTIONS và response header; kiểm tra request thật có được gửi không. |
| `OPTIONS /mcp` trả 401 | Auth filter chặn preflight trước khi CORS xử lý. | Cho phép xử lý OPTIONS qua CORS; vẫn bắt auth cho request thật. |
| Browser qua CORS nhưng POST trả 401 | Chưa có token hoặc token không hợp lệ. | Kiểm tra xác thực, không nới CORS. |
| Browser qua CORS nhưng `tools/call` bị từ chối | Token hợp lệ nhưng thiếu quyền dữ liệu/tool. | Kiểm tra authorization nghiệp vụ. |
| Java MCP Client gọi được dù browser bị CORS | Java không bị browser CORS áp đặt. | Phân biệt quy tắc trình duyệt với auth Server. |
| Origin không được phép nhưng Server vẫn thực thi tool | Chỉ dựa vào việc browser chặn response, không từ chối Server-side. | Thử HTTP client gửi Origin lạ; xác minh không có side effect. |
| `Access-Control-Allow-Origin: *` cùng credentials | CORS credentialed request không chấp nhận wildcard theo quy tắc trình duyệt. | Dùng allowlist cụ thể và chính sách cookie/CSRF phù hợp. |
| `POST /mcp` trả 403 nhưng GET SSE được | Security/filter không áp dụng nhất quán hoặc method khác nhau. | Kiểm tra mapping và auth cho từng method thực sự được Server hỗ trợ. |
| Tool lộ dữ liệu của tenant khác | Chỉ xác thực request, chưa phân quyền đối tượng. | Kiểm tra `tenantId`/owner theo principal đáng tin. |
| Spring AI `ChatClient` không thấy tool | MCP handshake, capability hoặc callback mapping lỗi. | Kiểm tra `initialize`, `tools/list` và allowlist; không quy mọi lỗi về CORS. |
| Local MCP Server bị web origin lạ truy cập | Thiếu Origin validation hoặc cấu hình network quá rộng. | Giới hạn loopback, kiểm tra Origin/Host và auth. |

### 10.1. Tại sao thay mọi lỗi 401/403 bằng “CORS error” là nguy hiểm?

Khi browser không đọc được một response lỗi vì thiếu CORS header, console có thể chỉ hiển thị thông báo chung về CORS, dù nguyên nhân gốc là xác thực hoặc từ chối quyền. Hệ thống cần log kỹ thuật phía Server (không lộ token) và phân biệt **lỗi preflight**, **authentication**, **authorization**, **Origin policy** và **MCP protocol**.

Không thêm wildcard CORS để làm mọi request “thành công” khi chưa xác định vì sao request bị từ chối.

## 11. Quy trình kiểm thử CORS, Origin và xác thực

Các phép thử có thể được chạy với HTTP client, browser và MCP Client thật. Ví dụ dưới đây dùng endpoint giả định `https://mcp.example.com/mcp`. Không cần chạy chúng trên dịch vụ thật của người học nếu chưa có môi trường.

### 11.1. Kiểm tra preflight từ nguồn được phép

```bash
curl -i -X OPTIONS "https://mcp.example.com/mcp" \
  -H "Origin: https://assistant.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: authorization,content-type"
```

Kỳ vọng: status phù hợp (thường `200` hoặc `204`), `Access-Control-Allow-Origin` khớp nguồn, method và header được cho phép. **Không kết luận token đã hợp lệ**, vì đây chỉ là preflight.

### 11.2. Kiểm tra Origin lạ

```bash
curl -i -X POST "https://mcp.example.com/mcp" \
  -H "Origin: https://untrusted.example" \
  -H "Authorization: Bearer test-token" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
```

**Kỳ vọng:** Server từ chối Origin không được phép trước khi thực thi MCP request. `test-token` chỉ là chuỗi giả để mô tả cấu trúc; khi làm test tích hợp, phải dùng credential thử hợp lệ để chứng minh riêng Origin guard, nếu không sẽ không phân biệt được lỗi origin với lỗi token.

### 11.3. Kiểm tra xác thực không phụ thuộc Origin

Thử một request tới đúng endpoint **không có Origin** và không có token. Server phải từ chối khi chính sách yêu cầu authentication. Sau đó dùng token hợp lệ của người dùng A để gọi tool đọc đơn của người dùng B; lớp nghiệp vụ phải từ chối dù request đã được xác thực.

### 11.4. Bảng kiểm thử đầy đủ

| ID | Client / đầu vào | Kiểm tra chính | Kỳ vọng |
| --- | --- | --- | --- |
| T1 | Browser, origin hợp lệ, preflight POST | CORS | Preflight cho phép method/header cần thiết. |
| T2 | Browser, origin lạ | CORS + Origin guard | Preflight từ chối; request thực không được thực thi. |
| T3 | Client giả Origin lạ và token hợp lệ | Origin guard ở Server | Server từ chối dù HTTP client không áp dụng CORS. |
| T4 | Java Client, không Origin, không token | Authentication | Từ chối request thật. |
| T5 | Java Client, không Origin, token hợp lệ | Auth + MCP | `initialize` và capabilities hoạt động nếu quyền được cấp. |
| T6 | Browser hợp lệ nhưng token hết hạn | Authentication | Từ chối, không trả công cụ/dữ liệu nhạy cảm. |
| T7 | Token của A đọc đơn của B | Authorization | Không trả dữ liệu của B. |
| T8 | Token chỉ đọc yêu cầu `create_refund` | Tool authorization | Từ chối trước thao tác ghi. |
| T9 | Streamable POST trả SSE | CORS + streaming | Browser đọc được khi được phép; auth vẫn bắt buộc. |
| T10 | GET SSE tùy chọn, Origin lạ | Origin + auth | Không cung cấp dữ liệu cho nguồn bị từ chối. |
| T11 | `Origin` vắng mặt, Client gửi token giả | Auth | Không coi thiếu Origin là đủ quyền. |
| T12 | Header `Mcp-Session-Id` thuộc principal khác | Session binding | Không dùng lại phiên trái phép. |
| T13 | Browser có cookie session, POST không có CSRF token | CSRF | Bị chặn theo cơ chế bảo vệ CSRF đã chọn. |
| T14 | MCP tool result chứa chỉ dẫn giả | Prompt injection | Host coi nội dung như dữ liệu, không làm theo chỉ thị ngoài. |

Trong môi trường thử nghiệm, cần kiểm tra **side effect thực tế** của công cụ ghi, không chỉ nhìn HTTP status. Một response bị browser chặn đọc không đảm bảo nghiệp vụ chưa chạy.

## 12. Thiết kế an toàn khi Server chạy trên máy cục bộ hoặc sau proxy

### 12.1. Server cục bộ

Khi MCP Server chạy phục vụ riêng một ứng dụng trên máy người dùng:

- Bind vào `127.0.0.1` hoặc loopback tương đương khi phù hợp, tránh mở `0.0.0.0` không cần thiết.
- Kiểm tra Origin, Host và chính sách ứng dụng nhằm giảm khả năng DNS rebinding.
- Nếu có endpoint HTTP và tools đọc tệp/lệnh nội bộ, vẫn dùng xác thực/ủy quyền phù hợp với mức rủi ro.
- Giới hạn quyền filesystem, network và tài khoản process.

STDIO Server không dùng CORS vì không có browser HTTP request ở kênh này; điều đó không có nghĩa tool STDIO mặc định an toàn. Phân quyền và xác minh đầu vào vẫn cần thiết.

### 12.2. Server sau reverse proxy

Với MCP Server sau ingress/load balancer:

1. Áp dụng TLS ở ranh giới phù hợp và kiểm soát kết nối proxy → app.
2. Đảm bảo proxy giữ hoặc chuyển `Origin`, `Authorization` và các header MCP cần thiết theo chính sách.
3. Chỉ tin `Forwarded` hoặc `X-Forwarded-*` từ proxy được cấu hình tin cậy; không nhận tùy ý từ Internet.
4. Không để proxy và Spring Boot thêm các giá trị CORS mâu thuẫn.
5. Với SSE, kiểm tra buffering, timeout, đóng kết nối và header response.
6. Nếu cần session, quản lý `Mcp-Session-Id` và cách ghép session với principal/tenant, đặc biệt khi chạy nhiều instance.

CORS/Origin ở gateway có thể bổ sung cho kiểm tra trong ứng dụng, nhưng phải biết **thành phần nào chịu trách nhiệm cuối cùng** để tránh tình huống proxy bỏ qua một method/đường dẫn.

## 13. Bài thực hành thiết kế: bảo vệ MCP HTTP Server đơn hàng

**Tình huống:** Đội dự án có `support-assistant` viết bằng Spring AI, `order-mcp-server` dùng Streamable HTTP và công bố `get_order_status`, `create_refund`. Ứng dụng web nằm tại `https://assistant.example.com`; Server nằm tại `https://mcp.example.com/mcp`. Các nhân viên có scope `orders:read`; chỉ nhóm được ủy quyền có scope `refunds:create`.

**Yêu cầu thực hiện:**

1. Vẽ luồng browser → Spring AI Host → MCP Server và một biến thể browser gọi trực tiếp MCP Server. Xác định **ở mỗi ranh giới HTTP** bên nào cần CORS.
2. Đặt allowlist origin rõ ràng, trình bày preflight cho `POST` có `Authorization` và `Content-Type: application/json`; nói rõ vì sao preflight không phải authentication.
3. Thiết kế Origin guard để từ chối `https://evil.example` nhưng không tự xem request thiếu Origin là được phép thực thi tool.
4. Cấu hình kiểm tra bearer token, scope và principal ở Server; truyền principal đã xác thực vào service nghiệp vụ.
5. Với `get_order_status`, xác minh người gọi được xem đúng đơn hàng và tenant. Với `create_refund`, thêm kiểm tra scope, điều kiện nghiệp vụ, xác nhận khi cần và idempotency.
6. Kiểm thử một request có Origin hợp lệ nhưng không token; một request có token hợp lệ nhưng đọc đơn sai quyền; một request từ Java không Origin; một response MCP dạng SSE.
7. Giả lập response bị browser chặn đọc sau khi tool ghi được gọi. Chứng minh cách đối soát để không tạo hoàn tiền hai lần.

**Tiêu chí đạt:** Người học phân biệt được CORS, Origin và xác thực/phân quyền bằng hành vi cụ thể; Server từ chối origin không hợp lệ; Client không có quyền không đọc/ghi dữ liệu; Spring AI `ChatClient` chỉ được cung cấp những tool đã được Host cho phép; HTTP/SSE và MCP handshake hoạt động trong phạm vi chính sách an toàn.

## 14. Tự kiểm tra kiến thức

**1. Nếu trình duyệt không cho đọc response vì CORS, thao tác `create_refund` chắc chắn chưa chạy đúng không?**

Không. CORS có thể chặn JavaScript đọc response trong khi request đã được gửi hoặc thao tác đã xử lý. Cần chặn trên Server và kiểm tra trạng thái nghiệp vụ.

**2. Tại sao Java MCP Client có thể gọi Server dù Browser Client bị CORS chặn?**

Vì CORS là quy tắc được trình duyệt thực thi. Java HTTP Client không bị browser áp dụng quy tắc đó; nhưng vẫn phải tuân theo chính sách HTTP, xác thực và phân quyền Server.

**3. Kiểm tra `Origin` đã đủ chứng minh danh tính người dùng chưa?**

Chưa. Origin có thể bị Client ngoài browser giả mạo. Server cần xác thực credential và phân quyền tài nguyên/công cụ.

**4. Vì sao `OPTIONS /mcp` thường không yêu cầu bearer token?**

Vì đây là CORS preflight do trình duyệt gửi để hỏi method và header. Request thật cần token và được kiểm tra riêng. Mở preflight không có nghĩa mở endpoint nghiệp vụ.

**5. Token JWT hợp lệ có đủ để xem đơn hàng của bất cứ ai không?**

Không. JWT hợp lệ chỉ xác thực principal và claims; service phải kiểm tra scope, owner/tenant và chính sách của đúng đơn hàng.

**6. `Mcp-Session-Id` có thể thay header `Authorization` không?**

Không. Nó định danh phiên MCP nếu Server sử dụng session, không tự chứng minh danh tính và quyền.

**7. Khi chuyển MCP Server từ STDIO sang Streamable HTTP, có thể giữ nguyên mọi giả định bảo mật không?**

Không. HTTP tạo thêm bề mặt mạng, header, origin, CORS và cơ chế xác thực/ủy quyền tương ứng. Logic nghiệp vụ vẫn cần bảo vệ dữ liệu, nhưng cấu hình biên giao vận phải được thiết kế lại.

---

**Điều cần nhớ:** **CORS** là cơ chế để **browser** quyết định JavaScript có đọc được response cross-origin; **kiểm tra Origin** là chính sách **Server** nhằm từ chối nguồn web không được phép, đặc biệt quan trọng với MCP HTTP và DNS rebinding; **authentication/authorization** mới quyết định **ai** được sử dụng tool và **dữ liệu nào** được truy cập. Khi triển khai MCP Server bằng Spring AI, hãy cấu hình ba lớp đúng nhiệm vụ, kiểm tra riêng preflight, request thật, SSE và quyền nghiệp vụ — không dùng một cơ chế để thay thế hai cơ chế còn lại.
